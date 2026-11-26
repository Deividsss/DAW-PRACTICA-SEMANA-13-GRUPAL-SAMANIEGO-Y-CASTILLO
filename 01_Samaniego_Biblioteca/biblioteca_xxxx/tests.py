from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Autor, Libro, Prestamo, Usuario


class PrestamoApiTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username="student",
            password="test-password",
        )
        self.profile = Usuario.objects.create(
            user=self.user,
            tipo="estudiante",
            carrera="Ingeniería de Sistemas",
        )
        self.other_user = user_model.objects.create_user(
            username="other",
            password="test-password",
        )
        self.other_profile = Usuario.objects.create(
            user=self.other_user,
            tipo="estudiante",
            carrera="Ingeniería de Sistemas",
        )
        self.author = Autor.objects.create(
            nombre="Autora de prueba",
            nacionalidad="Peruana",
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def create_book(self, index, stock=5):
        return Libro.objects.create(
            isbn=f"test-isbn-{index}",
            titulo=f"Libro {index}",
            autor=self.author,
            editorial="Editorial de prueba",
            anio=2024,
            categoria="ingenieria",
            stock=stock,
            estante="A-1",
        )

    def test_student_can_create_own_loan_and_stock_decreases(self):
        book = self.create_book(1, stock=1)

        response = self.client.post(
            "/api/prestamos/",
            {
                "usuario": self.profile.pk,
                "libro": book.pk,
                "fecha_devolucion": (timezone.localdate() + timedelta(days=7)).isoformat(),
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["libro_titulo"], book.titulo)
        book.refresh_from_db()
        self.assertEqual(book.stock, 0)

    def test_student_cannot_create_loan_for_another_user(self):
        book = self.create_book(2)

        response = self.client.post(
            "/api/prestamos/",
            {
                "usuario": self.other_profile.pk,
                "libro": book.pk,
                "fecha_devolucion": (timezone.localdate() + timedelta(days=7)).isoformat(),
            },
            format="json",
        )

        self.assertEqual(response.status_code, 403)

    def test_returning_loan_twice_does_not_increase_stock_twice(self):
        book = self.create_book(3, stock=0)
        loan = Prestamo.objects.create(
            usuario=self.profile,
            libro=book,
            fecha_devolucion=timezone.localdate() + timedelta(days=7),
        )

        first_response = self.client.post(
            f"/api/prestamos/{loan.pk}/devolver/"
        )
        second_response = self.client.post(
            f"/api/prestamos/{loan.pk}/devolver/"
        )

        book.refresh_from_db()
        self.assertEqual(first_response.status_code, 200)
        self.assertEqual(second_response.status_code, 400)
        self.assertEqual(book.stock, 1)

    def test_user_cannot_have_more_than_five_active_loans(self):
        for index in range(5):
            Prestamo.objects.create(
                usuario=self.profile,
                libro=self.create_book(index + 10),
                fecha_devolucion=timezone.localdate() + timedelta(days=7),
            )
        book = self.create_book(20)

        response = self.client.post(
            "/api/prestamos/",
            {
                "usuario": self.profile.pk,
                "libro": book.pk,
                "fecha_devolucion": (timezone.localdate() + timedelta(days=7)).isoformat(),
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        book.refresh_from_db()
        self.assertEqual(book.stock, 5)

    def test_student_cannot_read_another_users_profile_or_user_list(self):
        profile_response = self.client.get(
            f"/api/usuarios/{self.other_profile.pk}/"
        )
        list_response = self.client.get("/api/usuarios/")

        self.assertEqual(profile_response.status_code, 404)
        self.assertEqual(list_response.status_code, 403)

    def test_book_filters_return_available_books_in_year_range(self):
        available_book = self.create_book(30, stock=2)
        unavailable_book = self.create_book(31, stock=0)

        response = self.client.get(
            "/api/libros/?disponible=true&anio__gte=2020&anio__lte=2024"
        )

        self.assertEqual(response.status_code, 200)
        book_ids = [item["id"] for item in response.data["results"]]
        self.assertIn(available_book.pk, book_ids)
        self.assertNotIn(unavailable_book.pk, book_ids)


class WebInterfaceTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username="webstudent",
            password="test-password",
            first_name="SAMANIEGO",
            last_name="Y CASTILLO",
            email="student@example.edu",
        )
        self.profile = Usuario.objects.create(
            user=self.user,
            tipo="estudiante",
            carrera="Ingeniería de Sistemas",
        )

    def test_library_pages_require_authentication(self):
        paths = [
            "/catalogo/",
            "/libros/1/",
            "/prestamos/",
            "/favoritos/",
            "/perfil/",
        ]
        for path in paths:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response.url.startswith("/login/"))

    def test_login_opens_catalog_and_api_uses_session_user(self):
        response = self.client.post(
            "/login/",
            {"username": "webstudent", "password": "test-password"},
        )

        self.assertRedirects(response, "/catalogo/")
        page_response = self.client.get("/catalogo/")
        profile_response = self.client.get("/api/usuarios/perfil/")

        self.assertContains(page_response, "Catálogo de libros")
        self.assertEqual(profile_response.status_code, 200)
        self.assertEqual(profile_response.json()["nombre"], "SAMANIEGO Y CASTILLO")
        self.assertEqual(profile_response.json()["id"], self.profile.pk)

    def test_invalid_login_displays_error(self):
        response = self.client.post(
            "/login/",
            {"username": "webstudent", "password": "wrong-password"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Usuario o contraseña incorrectos.")


class ThrottleTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = get_user_model().objects.create_user(
            username="throttle-user",
            password="test-password",
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_burst_limit_returns_429_and_logs_without_server_error(self):
        for _ in range(20):
            self.assertEqual(self.client.get("/api/libros/").status_code, 200)

        with self.assertLogs("biblioteca_xxxx.throttling", level="WARNING") as logs:
            response = self.client.get("/api/libros/")

        self.assertEqual(response.status_code, 429)
        self.assertIn("scope=burst", logs.output[0])
        self.assertIn("path=/api/libros/", logs.output[0])
