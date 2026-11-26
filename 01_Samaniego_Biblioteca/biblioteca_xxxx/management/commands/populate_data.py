from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from biblioteca_xxxx.models import Autor, Libro, Prestamo, Usuario


class Command(BaseCommand):
    help = "Crea los datos de demostración de la biblioteca de forma repetible."

    @transaction.atomic
    def handle(self, *args, **options):
        user_model = get_user_model()
        today = timezone.localdate()
        authors = []
        for index in range(10):
            author, _ = Autor.objects.update_or_create(
                nombre=f"Autor de muestra {index + 1}",
                defaults={
                    "nacionalidad": "Peruana",
                    "biografia": "Autor incluido para la demostración de la API.",
                },
            )
            authors.append(author)

        books = []
        for index in range(50):
            book, _ = Libro.objects.update_or_create(
                isbn=f"978-612-{index + 1:06d}",
                defaults={
                    "titulo": f"Libro de muestra {index + 1}",
                    "autor": authors[index % len(authors)],
                    "editorial": "Editorial UNCP",
                    "anio": 2000 + index % 27,
                    "categoria": (
                        "ingenieria" if index % 2 == 0 else "literatura"
                    ),
                    "stock": 4,
                    "estante": f"A-{index % 10 + 1}",
                    "piso": index % 3 + 1,
                },
            )
            books.append(book)

        students = []
        for index in range(10):
            username = f"estudiante{index + 1}"
            if index == 0:
                first_name, last_name = "SAMANIEGO", "Y CASTILLO"
                email = "samaniego@demo.edu.pe"
            else:
                first_name, last_name = "Estudiante", str(index + 1)
                email = f"{username}@demo.edu.pe"

            user, _ = user_model.objects.get_or_create(
                username=username,
                defaults={
                    "first_name": first_name,
                    "last_name": last_name,
                    "email": email,
                },
            )
            user.first_name = first_name
            user.last_name = last_name
            user.email = email
            user.set_password("demo12345")
            user.save(
                update_fields=["first_name", "last_name", "email", "password"]
            )

            profile, _ = Usuario.objects.update_or_create(
                user=user,
                defaults={
                    "tipo": "estudiante",
                    "carrera": "Ingeniería de Sistemas",
                    "telefono": f"9000000{index + 1:02d}",
                },
            )
            students.append(profile)

        librarian, _ = user_model.objects.get_or_create(
            username="bibliotecario",
            defaults={
                "first_name": "Personal",
                "last_name": "Bibliotecario",
                "email": "bibliotecario@demo.edu.pe",
            },
        )
        librarian.set_password("demo12345")
        librarian.save(update_fields=["password"])
        group, _ = Group.objects.get_or_create(name="Bibliotecario")
        librarian.groups.add(group)

        admin_user, _ = user_model.objects.get_or_create(
            username="admin",
            defaults={
                "first_name": "Administrador",
                "email": "admin@demo.edu.pe",
            },
        )
        admin_user.first_name = "Administrador"
        admin_user.last_name = ""
        admin_user.email = "admin@demo.edu.pe"
        admin_user.is_staff = True
        admin_user.is_superuser = True
        admin_user.set_password("admin12345")
        admin_user.save(
            update_fields=[
                "first_name",
                "last_name",
                "email",
                "is_staff",
                "is_superuser",
                "password",
            ]
        )

        for student_index, student in enumerate(students):
            for loan_index in range(3):
                book = books[student_index * 3 + loan_index]
                loan_status = ("activo", "vencido", "devuelto")[loan_index]
                due_date = (
                    today - timedelta(days=3)
                    if loan_status == "vencido"
                    else today + timedelta(days=14)
                    if loan_status == "activo"
                    else today - timedelta(days=1)
                )
                Prestamo.objects.update_or_create(
                    usuario=student,
                    libro=book,
                    defaults={
                        "fecha_devolucion": due_date,
                        "estado": loan_status,
                    },
                )

        for book in books:
            active_count = book.prestamos.exclude(estado="devuelto").count()
            book.stock = max(0, 4 - active_count)
            book.save(update_fields=["stock"])

        self.stdout.write(
            self.style.SUCCESS(
                "Datos listos: "
                f"{Libro.objects.count()} libros, "
                f"{Usuario.objects.count()} usuarios con perfil, "
                f"{Prestamo.objects.count()} préstamos. "
                "Cuenta de prueba: estudiante1 / demo12345 "
                "(SAMANIEGO Y CASTILLO), bibliotecario / demo12345, "
                "admin / admin12345."
            )
        )
