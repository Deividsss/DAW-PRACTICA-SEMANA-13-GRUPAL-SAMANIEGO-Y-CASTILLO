from django.utils import timezone
from rest_framework import serializers
from drf_spectacular.utils import OpenApiExample, extend_schema_serializer

from .models import Autor, Libro, Prestamo, Usuario


@extend_schema_serializer(
    examples=[
        OpenApiExample(
            "Autor completo",
            value={
                "nombre": "Ada Lovelace",
                "nacionalidad": "Británica",
                "biografia": "Matemática y pionera de la programación.",
            },
            response_only=True,
        )
    ]
)
class AutorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Autor
        fields = ["nombre", "nacionalidad", "biografia"]


@extend_schema_serializer(
    examples=[
        OpenApiExample(
            "Libro (respuesta)",
            value={
                "url": "http://localhost:8000/api/libros/1/",
                "id": 1,
                "isbn": "978-612-000001",
                "titulo": "Fundamentos de algoritmos",
                "autor": {
                    "nombre": "Ada Lovelace",
                    "nacionalidad": "Británica",
                    "biografia": "Matemática y pionera de la programación.",
                },
                "editorial": "Editorial UNCP",
                "anio": 2024,
                "categoria": "ingenieria",
                "stock": 3,
                "estante": "A-1",
                "piso": 1,
                "disponible": True,
            },
            response_only=True,
        ),
        OpenApiExample(
            "Libro (solicitud)",
            value={
                "isbn": "978-612-000001",
                "titulo": "Fundamentos de algoritmos",
                "autor_id": 1,
                "editorial": "Editorial UNCP",
                "anio": 2024,
                "categoria": "ingenieria",
                "stock": 3,
                "estante": "A-1",
                "piso": 1,
            },
            request_only=True,
        ),
    ]
)
class LibroSerializer(serializers.HyperlinkedModelSerializer):
    autor = AutorSerializer(read_only=True)
    autor_id = serializers.PrimaryKeyRelatedField(
        source="autor",
        queryset=Autor.objects.all(),
        write_only=True,
    )
    disponible = serializers.SerializerMethodField()

    class Meta:
        model = Libro
        fields = [
            "url",
            "id",
            "isbn",
            "titulo",
            "autor",
            "autor_id",
            "editorial",
            "anio",
            "categoria",
            "stock",
            "estante",
            "piso",
            "disponible",
        ]
        read_only_fields = ["url", "id", "disponible"]
        extra_kwargs = {"url": {"view_name": "libro-detail"}}

    def get_disponible(self, obj) -> bool:
        return obj.stock > 0

    def validate(self, attrs):
        if self.instance is None and "autor" not in attrs:
            raise serializers.ValidationError(
                {"autor_id": "Este campo es obligatorio."}
            )
        return attrs


@extend_schema_serializer(
    examples=[
        OpenApiExample(
            "Préstamo (respuesta)",
            value={
                "id": 1,
                "usuario": 1,
                "libro": 1,
                "fecha_prestamo": "2026-11-26",
                "fecha_devolucion": "2026-12-03",
                "estado": "activo",
                "dias_restantes": 7,
                "multa": 0,
            },
            response_only=True,
        ),
        OpenApiExample(
            "Crear préstamo",
            value={"usuario": 1, "libro": 1, "fecha_devolucion": "2026-12-03"},
            request_only=True,
        ),
    ]
)
class PrestamoSerializer(serializers.ModelSerializer):
    libro_titulo = serializers.CharField(source="libro.titulo", read_only=True)
    dias_restantes = serializers.SerializerMethodField()
    multa = serializers.SerializerMethodField()

    class Meta:
        model = Prestamo
        fields = [
            "id",
            "usuario",
            "libro",
            "libro_titulo",
            "fecha_prestamo",
            "fecha_devolucion",
            "estado",
            "dias_restantes",
            "multa",
        ]
        read_only_fields = ["id", "fecha_prestamo", "estado"]

    def validate(self, attrs):
        instance = self.instance
        usuario = attrs.get("usuario", instance.usuario if instance else None)
        libro = attrs.get("libro", instance.libro if instance else None)

        if usuario:
            loans = usuario.prestamos.exclude(estado="devuelto")
            if instance:
                loans = loans.exclude(pk=instance.pk)
            if loans.count() >= 5:
                raise serializers.ValidationError(
                    {"usuario": "El usuario alcanzó el límite de 5 préstamos activos."}
                )

        changing_book = instance is None or (
            libro and libro.pk != instance.libro_id
        )
        if changing_book and libro and libro.stock < 1:
            raise serializers.ValidationError(
                {"libro": "El libro no tiene stock disponible."}
            )
        return attrs

    def get_dias_restantes(self, obj) -> int:
        return (obj.fecha_devolucion - timezone.localdate()).days

    def get_multa(self, obj) -> int:
        if obj.estado != "devuelto" and obj.fecha_devolucion < timezone.localdate():
            return (timezone.localdate() - obj.fecha_devolucion).days * 2
        return 0


@extend_schema_serializer(
    examples=[
        OpenApiExample(
            "Perfil privado",
            value={
                "id": 1,
                "nombre": "Samaniego y Castillo",
                "tipo": "estudiante",
                "carrera": "Ingeniería de Sistemas",
                "email": "samaniego@demo.edu.pe",
                "telefono": "900000000",
                "prestamos_activos": 2,
                "historial_prestamos": [],
            },
            response_only=True,
        )
    ]
)
class UsuarioSerializer(serializers.ModelSerializer):
    nombre = serializers.CharField(source="user.get_full_name", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    prestamos_activos = serializers.SerializerMethodField()
    historial_prestamos = serializers.SerializerMethodField()

    class Meta:
        model = Usuario
        fields = [
            "id",
            "nombre",
            "tipo",
            "carrera",
            "email",
            "telefono",
            "prestamos_activos",
            "historial_prestamos",
        ]
        read_only_fields = fields

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            for name in ("id", "email", "telefono", "prestamos_activos", "historial_prestamos"):
                fields.pop(name, None)
        return fields

    def get_prestamos_activos(self, obj) -> int:
        annotated_count = getattr(obj, "prestamos_activos_count", None)
        if annotated_count is not None:
            return annotated_count
        return obj.prestamos.exclude(estado="devuelto").count()

    def get_historial_prestamos(self, obj) -> list[dict[str, object]]:
        return [
            {
                "id": loan.pk,
                "libro": loan.libro.titulo,
                "fecha_prestamo": loan.fecha_prestamo,
                "fecha_devolucion": loan.fecha_devolucion,
                "estado": loan.estado,
            }
            for loan in obj.prestamos.select_related("libro").all()
        ]
