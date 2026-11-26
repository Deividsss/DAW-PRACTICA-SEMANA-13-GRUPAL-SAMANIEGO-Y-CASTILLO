from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from drf_spectacular.utils import OpenApiExample, extend_schema
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.response import Response

from .filters import LibroFilter
from .models import Libro, Prestamo, Usuario
from .permissions import (
    CanCreateLoan,
    IsLibrarianOrAdmin,
    is_library_staff,
)
from .serializers import LibroSerializer, PrestamoSerializer, UsuarioSerializer


class LibroViewSet(viewsets.ModelViewSet):
    queryset = Libro.objects.select_related("autor").all()
    serializer_class = LibroSerializer
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_class = LibroFilter
    search_fields = ["titulo", "autor__nombre"]
    ordering_fields = ["anio", "titulo"]
    ordering = ["id"]
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update"):
            return [IsLibrarianOrAdmin()]
        if self.action == "destroy":
            return [permissions.IsAdminUser()]
        return super().get_permissions()


class PrestamoViewSet(viewsets.ModelViewSet):
    queryset = Prestamo.objects.select_related("usuario__user", "libro").all()
    serializer_class = PrestamoSerializer
    pagination_class = LimitOffsetPagination

    def get_permissions(self):
        if self.action == "create":
            return [permissions.IsAuthenticated(), CanCreateLoan()]
        if self.action in ("devolver",):
            return [permissions.IsAuthenticated()]
        if self.action in ("list", "retrieve", "vencidos"):
            return [permissions.IsAuthenticated()]
        return [permissions.IsAdminUser()]

    def get_queryset(self):
        queryset = super().get_queryset()
        if is_library_staff(self.request.user):
            return queryset
        return queryset.filter(usuario__user=self.request.user)

    def perform_create(self, serializer):
        usuario = serializer.validated_data["usuario"]
        libro = serializer.validated_data["libro"]

        with transaction.atomic():
            locked_book = Libro.objects.select_for_update().get(pk=libro.pk)
            active_loans = usuario.prestamos.exclude(estado="devuelto").count()
            if active_loans >= 5:
                raise ValidationError(
                    {"usuario": "El usuario alcanzó el límite de 5 préstamos activos."}
                )
            if locked_book.stock < 1:
                raise ValidationError({"libro": "El libro no tiene stock disponible."})

            locked_book.stock -= 1
            locked_book.save(update_fields=["stock"])
            serializer.save(libro=locked_book)

    def perform_update(self, serializer):
        loan = serializer.instance
        previous_book_id = loan.libro_id
        next_book = serializer.validated_data.get("libro", loan.libro)
        is_out = loan.estado != "devuelto"

        with transaction.atomic():
            if is_out and next_book.pk != previous_book_id:
                previous_book = Libro.objects.select_for_update().get(
                    pk=previous_book_id
                )
                next_book = Libro.objects.select_for_update().get(pk=next_book.pk)
                if next_book.stock < 1:
                    raise ValidationError(
                        {"libro": "El libro no tiene stock disponible."}
                    )
                previous_book.stock += 1
                next_book.stock -= 1
                previous_book.save(update_fields=["stock"])
                next_book.save(update_fields=["stock"])

            serializer.save()

    def perform_destroy(self, instance):
        with transaction.atomic():
            loan = Prestamo.objects.select_for_update().get(pk=instance.pk)
            if loan.estado != "devuelto":
                book = Libro.objects.select_for_update().get(pk=loan.libro_id)
                book.stock += 1
                book.save(update_fields=["stock"])
            loan.delete()

    @action(detail=True, methods=["post"])
    @extend_schema(
        responses=PrestamoSerializer,
        examples=[
            OpenApiExample(
                "Préstamo devuelto",
                value={
                    "id": 1,
                    "usuario": 1,
                    "libro": 1,
                    "fecha_prestamo": "2026-11-26",
                    "fecha_devolucion": "2026-12-03",
                    "estado": "devuelto",
                    "dias_restantes": 7,
                    "multa": 0,
                },
                response_only=True,
            )
        ],
    )
    def devolver(self, request, pk=None):
        loan = self.get_object()
        with transaction.atomic():
            loan = Prestamo.objects.select_for_update().select_related("libro").get(
                pk=loan.pk
            )
            if loan.estado == "devuelto":
                return Response(
                    {"detail": "El préstamo ya fue devuelto."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            book = Libro.objects.select_for_update().get(pk=loan.libro_id)
            loan.estado = "devuelto"
            loan.save(update_fields=["estado"])
            book.stock += 1
            book.save(update_fields=["stock"])

        return Response(self.get_serializer(loan).data)

    @action(detail=False, methods=["get"])
    @extend_schema(responses=PrestamoSerializer(many=True))
    def vencidos(self, request):
        queryset = self.get_queryset().filter(
            estado__in=["activo", "vencido"],
            fecha_devolucion__lt=timezone.localdate(),
        )
        page = self.paginate_queryset(queryset)
        if page is not None:
            return self.get_paginated_response(
                self.get_serializer(page, many=True).data
            )
        return Response(self.get_serializer(queryset, many=True).data)


class UsuarioViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = UsuarioSerializer
    queryset = Usuario.objects.select_related("user").prefetch_related(
        "prestamos__libro"
    )
    permission_classes = [permissions.IsAuthenticated]

    def get_permissions(self):
        if self.action == "list":
            return [permissions.IsAdminUser()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        queryset = super().get_queryset().annotate(
            prestamos_activos_count=Count(
                "prestamos",
                filter=~Q(prestamos__estado="devuelto"),
            )
        )
        if self.action == "list":
            return queryset
        if is_library_staff(self.request.user):
            return queryset
        return queryset.filter(user=self.request.user)

    @action(detail=False, methods=["get"])
    @extend_schema(responses=UsuarioSerializer)
    def perfil(self, request):
        usuario = self.get_queryset().filter(user=request.user).first()
        if usuario is None:
            return Response(
                {"detail": "Perfil no registrado."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(self.get_serializer(usuario).data)
