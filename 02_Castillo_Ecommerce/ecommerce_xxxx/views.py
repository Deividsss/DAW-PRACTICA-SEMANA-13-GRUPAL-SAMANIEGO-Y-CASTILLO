from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Avg, Q
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework import filters, permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.pagination import LimitOffsetPagination

from .models import Carrito, ItemCarrito, ItemOrden, Orden, Producto, Resena
from .filters import ProductoFilter
from .serializers import (
    CarritoSerializer,
    ActualizarCarritoInputSerializer,
    AgregarCarritoInputSerializer,
    CheckoutInputSerializer,
    EliminarCarritoInputSerializer,
    OrdenSerializer,
    ProductoSerializer,
    ResenaSerializer,
)
from .throttles import (
    CatalogAnonRateThrottle,
    CatalogUserRateThrottle,
    CheckoutRateThrottle,
    SearchRateThrottle,
)

User = get_user_model()


class OrdenPagination(LimitOffsetPagination):
    default_limit = 50
    max_limit = 100


class ProductoFilterBackend(filters.OrderingFilter):
    def get_ordering(self, request, queryset, view):
        requested = request.query_params.get(self.ordering_param)
        if not requested:
            return self.get_default_ordering(view)
        valid_fields = {field for field, _ in self.get_valid_fields(queryset, view, {'request': request})}
        ordering = []
        for field in requested.split(','):
            descending = field.startswith('-')
            name = field[1:] if descending else field
            name = 'rating_promedio_calculado' if name == 'rating_promedio' else name
            if name in valid_fields:
                ordering.append(f'-{name}' if descending else name)
        return ordering or self.get_default_ordering(view)


class ProductoViewSet(viewsets.ModelViewSet):
    serializer_class = ProductoSerializer
    filterset_class = ProductoFilter
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, ProductoFilterBackend]
    search_fields = ['nombre', 'descripcion', 'marca']
    ordering_fields = ['precio', 'fecha_creacion', 'nombre', 'rating_promedio', 'rating_promedio_calculado']
    ordering = ['id']

    def get_queryset(self):
        return (
            Producto.objects.select_related('categoria', 'vendedor')
            .annotate(rating_promedio_calculado=Avg('resenas__calificacion'))
        )

    def get_permissions(self):
        if self.action in ('list', 'retrieve', 'resenas'):
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    def get_throttles(self):
        throttles = (
            [CatalogAnonRateThrottle()]
            if not self.request.user.is_authenticated
            else [CatalogUserRateThrottle()]
        )
        if 'search' in self.request.query_params:
            throttles.append(SearchRateThrottle())
        return throttles

    def perform_create(self, serializer):
        if not self.request.user.is_staff and not self.request.user.groups.filter(name='Vendedor').exists():
            raise PermissionDenied('Solo administradores y vendedores pueden publicar productos.')
        if not self.request.user.is_staff:
            serializer.save(vendedor=self.request.user)
        else:
            serializer.save()

    def perform_update(self, serializer):
        producto = self.get_object()
        if not self.request.user.is_staff and producto.vendedor_id != self.request.user.id:
            raise PermissionDenied('Solo puedes actualizar tus propios productos.')
        serializer.save()

    def perform_destroy(self, instance):
        if not self.request.user.is_staff:
            raise PermissionDenied('Solo un administrador puede eliminar productos.')
        instance.delete()

    @action(detail=True, methods=['get'])
    def resenas(self, request, pk=None):
        producto = self.get_object()
        page = self.paginate_queryset(producto.resenas.select_related('usuario').all())
        data = ResenaSerializer(page if page is not None else producto.resenas.all(), many=True, context={'request': request}).data
        return self.get_paginated_response(data) if page is not None else Response(data)


class CarritoViewSet(viewsets.ViewSet):
    serializer_class = CarritoSerializer
    permission_classes = [permissions.IsAuthenticated]

    def _cart(self, user):
        return Carrito.objects.get_or_create(usuario=user)[0]

    def list(self, request):
        cart = self._cart(request.user)
        return Response(CarritoSerializer(cart, context={'request': request}).data)

    def _validate_item_input(self, request, include_item=False):
        input_class = ActualizarCarritoInputSerializer if include_item else AgregarCarritoInputSerializer
        input_serializer = input_class(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        return input_serializer.validated_data

    @extend_schema(
        request=AgregarCarritoInputSerializer,
        responses=CarritoSerializer,
        examples=[OpenApiExample(
            'Agregar un producto',
            value={'producto_id': 1, 'cantidad': 1},
            request_only=True,
        )],
    )
    @action(detail=False, methods=['post'])
    def agregar(self, request):
        data = self._validate_item_input(request)
        producto = get_object_or_404(Producto, pk=data['producto_id'])
        cart = self._cart(request.user)
        item, _ = ItemCarrito.objects.get_or_create(
            carrito=cart, producto=producto, defaults={'cantidad': 0}
        )
        if item.cantidad + data['cantidad'] > producto.stock:
            return Response({'detail': 'Cantidad total supera el stock disponible.'}, status=400)
        item.cantidad += data['cantidad']
        item.save()
        return Response(CarritoSerializer(cart, context={'request': request}).data)

    @extend_schema(
        request=EliminarCarritoInputSerializer,
        responses={200: OpenApiTypes.OBJECT},
        examples=[OpenApiExample(
            'Eliminar un producto',
            value={'producto_id': 1},
            request_only=True,
        )],
    )
    @action(detail=False, methods=['post'])
    def eliminar(self, request):
        input_serializer = EliminarCarritoInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        producto_id = input_serializer.validated_data['producto_id']
        self._cart(request.user).items.filter(producto_id=producto_id).delete()
        return Response({'detail': 'Producto eliminado del carrito.'})

    @extend_schema(
        request=ActualizarCarritoInputSerializer,
        responses=CarritoSerializer,
        examples=[OpenApiExample(
            'Actualizar cantidad',
            value={'item_id': 1, 'cantidad': 2},
            request_only=True,
        )],
    )
    @action(detail=False, methods=['post'])
    def actualizar(self, request):
        data = self._validate_item_input(request, include_item=True)
        item = get_object_or_404(self._cart(request.user).items.select_related('producto'), pk=data['item_id'])
        if data['cantidad'] > item.producto.stock:
            return Response({'detail': 'Cantidad supera el stock disponible.'}, status=400)
        item.cantidad = data['cantidad']
        item.save(update_fields=['cantidad'])
        return Response(CarritoSerializer(item.carrito, context={'request': request}).data)

    @action(detail=False, methods=['post'])
    def vaciar(self, request):
        self._cart(request.user).items.all().delete()
        return Response({'detail': 'Carrito vacío.'})

    @extend_schema(
        request=CheckoutInputSerializer,
        responses=OrdenSerializer,
        examples=[OpenApiExample(
            'Confirmar una compra',
            value={'direccion_envio': 'Av. Arequipa 123, Lima', 'metodo_pago': 'demo'},
            request_only=True,
        )],
    )
    @action(detail=False, methods=['post'], throttle_classes=[CheckoutRateThrottle])
    def checkout(self, request):
        return create_order_from_cart(request)


def create_order_from_cart(request):
    input_serializer = CheckoutInputSerializer(data=request.data)
    input_serializer.is_valid(raise_exception=True)
    address = input_serializer.validated_data['direccion_envio']
    payment_method = input_serializer.validated_data['metodo_pago']
    with transaction.atomic():
        cart, _ = Carrito.objects.get_or_create(usuario=request.user)
        cart = Carrito.objects.select_for_update().get(pk=cart.pk)
        items = list(cart.items.select_for_update().select_related('producto'))
        if not items:
            return Response({'detail': 'El carrito está vacío.'}, status=status.HTTP_400_BAD_REQUEST)
        if any(item.cantidad > item.producto.stock for item in items):
            return Response({'detail': 'Stock insuficiente para completar la compra.'}, status=400)
        total = sum(
            (
                item.producto.precio
                * Decimal(100 - item.producto.descuento)
                / Decimal(100)
                * item.cantidad
                for item in items
            ),
            Decimal('0'),
        ) * Decimal('1.18')
        order = Orden.objects.create(
            usuario=request.user,
            direccion_envio=address,
            metodo_pago=payment_method,
            total=total.quantize(Decimal('.01')),
        )
        for item in items:
            purchase_price = (
                item.producto.precio
                * Decimal(100 - item.producto.descuento)
                / Decimal(100)
            ).quantize(Decimal('.01'))
            ItemOrden.objects.create(
                orden=order,
                producto=item.producto,
                nombre_snapshot=item.producto.nombre,
                precio_unitario=purchase_price,
                cantidad=item.cantidad,
            )
            item.producto.stock -= item.cantidad
            item.producto.save(update_fields=['stock'])
        cart.items.all().delete()
    return Response(
        OrdenSerializer(order, context={'request': request}).data,
        status=status.HTTP_201_CREATED,
    )


class OrdenViewSet(viewsets.ModelViewSet):
    queryset = Orden.objects.all()
    serializer_class = OrdenSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ['get', 'post', 'patch', 'head', 'options']
    pagination_class = OrdenPagination

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Orden.objects.none()
        queryset = Orden.objects.prefetch_related('items__producto')
        if self.request.user.is_staff:
            return queryset
        if self.action in ('partial_update', 'update'):
            return queryset.filter(
                Q(usuario=self.request.user)
                | Q(items__producto__vendedor=self.request.user)
            ).distinct()
        return queryset.filter(usuario=self.request.user)

    def get_throttles(self):
        return [CheckoutRateThrottle()] if self.action == 'create' else []

    @extend_schema(
        request=CheckoutInputSerializer,
        responses=OrdenSerializer,
        examples=[OpenApiExample(
            'Crear orden desde carrito',
            value={'direccion_envio': 'Av. Arequipa 123, Lima', 'metodo_pago': 'demo'},
            request_only=True,
        )],
    )
    def create(self, request, *args, **kwargs):
        return create_order_from_cart(request)

    def partial_update(self, request, *args, **kwargs):
        order = get_object_or_404(
            Orden.objects.prefetch_related('items__producto'),
            pk=kwargs.get('pk'),
        )
        if set(request.data) - {'estado'}:
            raise serializers.ValidationError('Solo se puede actualizar el estado de la orden.')
        can_update = request.user.is_staff or (
            order.items.exists()
            and not order.items.exclude(producto__vendedor=request.user).exists()
            and request.user.groups.filter(name='Vendedor').exists()
        )
        if not can_update:
            raise PermissionDenied('Solo el administrador o el vendedor de la orden puede cambiar su estado.')
        if request.data.get('estado') == 'enviada' and not order.numero_seguimiento:
            order.numero_seguimiento = f'TM-{order.pk:06d}'
        serializer = self.get_serializer(order, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @action(detail=False, methods=['get'], url_path='mis-ordenes')
    def mis_ordenes(self, request):
        return Response(self.get_serializer(self.get_queryset().filter(usuario=request.user), many=True).data)

    @extend_schema(responses=OrdenSerializer)
    @action(detail=True, methods=['post'])
    def cancelar(self, request, pk=None):
        with transaction.atomic():
            order = get_object_or_404(
                Orden.objects.select_for_update().prefetch_related('items__producto'),
                pk=pk,
                usuario=request.user,
            )
            if order.estado != 'pendiente':
                return Response({'detail': 'Solo se cancelan órdenes pendientes.'}, status=400)
            for item in order.items.all():
                item.producto.stock += item.cantidad
                item.producto.save(update_fields=['stock'])
            order.estado = 'cancelada'
            order.save(update_fields=['estado'])
        return Response(self.get_serializer(order).data)


class ResenaViewSet(viewsets.ModelViewSet):
    queryset = Resena.objects.select_related('producto', 'usuario').all()
    serializer_class = ResenaSerializer
    http_method_names = ['get', 'post', 'delete', 'head', 'options']

    def get_permissions(self):
        return [permissions.AllowAny()] if self.action in ('list', 'retrieve') else [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        serializer.save(usuario=self.request.user)

    def get_queryset(self):
        queryset = super().get_queryset()
        product = self.request.query_params.get('producto')
        return queryset.filter(producto_id=product) if product else queryset

    def destroy(self, request, *args, **kwargs):
        review = self.get_object()
        if review.usuario_id != request.user.id and not request.user.is_staff:
            raise PermissionDenied('Solo el autor o un administrador puede eliminar la reseña.')
        return super().destroy(request, *args, **kwargs)


class VendedorViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = None
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        return User.objects.filter(groups__name='Vendedor').distinct()

    def get_serializer_class(self):
        return VendedorSerializer


class VendedorSerializer(serializers.HyperlinkedModelSerializer):
    class Meta:
        model = User
        fields = ['url', 'id', 'username', 'first_name']
