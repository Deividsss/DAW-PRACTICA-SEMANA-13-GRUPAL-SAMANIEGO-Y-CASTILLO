from datetime import timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from drf_spectacular.types import OpenApiTypes
from .models import Categoria, Producto, Carrito, ItemCarrito, Orden, ItemOrden, Resena

User = get_user_model()

class CategoriaSerializer(serializers.ModelSerializer):
    class Meta: model = Categoria; fields = ['id','nombre','descripcion','imagen']

class ProductoSerializer(serializers.ModelSerializer):
    categoria = CategoriaSerializer(read_only=True)
    categoria_id = serializers.PrimaryKeyRelatedField(
        queryset=Categoria.objects.all(), source='categoria', write_only=True
    )
    disponible = serializers.SerializerMethodField()
    precio_con_descuento = serializers.SerializerMethodField()
    rating_promedio = serializers.SerializerMethodField()
    vendedor = serializers.HyperlinkedRelatedField(
        read_only=True, view_name='vendedor-detail', allow_null=True
    )
    resenas = serializers.HyperlinkedRelatedField(
        many=True, read_only=True, view_name='resena-detail'
    )
    resenas_url = serializers.SerializerMethodField()
    class Meta:
        model = Producto
        fields = ['id','sku','nombre','descripcion','marca','categoria','categoria_id','precio','descuento','precio_con_descuento','rating_promedio','disponible','stock','imagenes','especificaciones','vendedor','resenas','resenas_url','fecha_creacion']
        read_only_fields = ['fecha_creacion']
    @extend_schema_field(OpenApiTypes.BOOL)
    def get_disponible(self, obj) -> bool: return obj.stock > 0
    @extend_schema_field(OpenApiTypes.STR)
    def get_precio_con_descuento(self, obj) -> str: return str((obj.precio * (100-obj.descuento) / 100).quantize(Decimal('.01')))
    @extend_schema_field(OpenApiTypes.FLOAT)
    def get_rating_promedio(self, obj) -> float:
        if hasattr(obj, 'rating_promedio_calculado'):
            rating = obj.rating_promedio_calculado
        else:
            from django.db.models import Avg
            rating = obj.resenas.aggregate(value=Avg('calificacion'))['value']
        return round(rating, 2) if rating is not None else 0
    @extend_schema_field(OpenApiTypes.URI)
    def get_resenas_url(self, obj) -> str:
        request = self.context.get('request')
        url = reverse('producto-resenas', kwargs={'pk': obj.pk})
        return request.build_absolute_uri(url) if request else url

class ItemCarritoSerializer(serializers.ModelSerializer):
    producto = ProductoSerializer(read_only=True)
    producto_id = serializers.PrimaryKeyRelatedField(queryset=Producto.objects.all(), source='producto', write_only=True)
    class Meta: model = ItemCarrito; fields = ['id','producto','producto_id','cantidad']
    def validate(self, data):
        if data.get('cantidad', 1) > data['producto'].stock:
            raise serializers.ValidationError('Cantidad supera el stock disponible.')
        return data

class AgregarCarritoInputSerializer(serializers.Serializer):
    producto_id = serializers.IntegerField(min_value=1)
    cantidad = serializers.IntegerField(min_value=1, required=False, default=1)

class ActualizarCarritoInputSerializer(serializers.Serializer):
    item_id = serializers.IntegerField(min_value=1)
    cantidad = serializers.IntegerField(min_value=1)

class EliminarCarritoInputSerializer(serializers.Serializer):
    producto_id = serializers.IntegerField(min_value=1)

class CheckoutInputSerializer(serializers.Serializer):
    direccion_envio = serializers.CharField(max_length=250)
    metodo_pago = serializers.CharField(max_length=40)

class CarritoSerializer(serializers.ModelSerializer):
    items = ItemCarritoSerializer(many=True, read_only=True)
    subtotal = serializers.SerializerMethodField()
    impuestos = serializers.SerializerMethodField()
    total = serializers.SerializerMethodField()
    cantidad_items = serializers.SerializerMethodField()
    total_con_descuento = serializers.SerializerMethodField()
    class Meta:
        model = Carrito
        fields = ['id','usuario','items','subtotal','impuestos','total','total_con_descuento','cantidad_items','actualizado']
        read_only_fields = fields
    def _sum(self, obj, discount=False):
        total = Decimal('0')
        for item in obj.items.select_related('producto'):
            price = item.producto.precio
            if discount: price *= Decimal(100-item.producto.descuento)/Decimal(100)
            total += price * item.cantidad
        return total
    @extend_schema_field(OpenApiTypes.STR)
    def get_subtotal(self, obj): return str(self._sum(obj).quantize(Decimal('.01')))
    @extend_schema_field(OpenApiTypes.STR)
    def get_impuestos(self, obj): return str((self._sum(obj)*Decimal('.18')).quantize(Decimal('.01')))
    @extend_schema_field(OpenApiTypes.STR)
    def get_total(self, obj): return str((self._sum(obj)*Decimal('1.18')).quantize(Decimal('.01')))
    @extend_schema_field(OpenApiTypes.STR)
    def get_total_con_descuento(self, obj): return str((self._sum(obj,True)*Decimal('1.18')).quantize(Decimal('.01')))
    @extend_schema_field(OpenApiTypes.INT)
    def get_cantidad_items(self, obj): return sum(i.cantidad for i in obj.items.all())

class ItemOrdenSerializer(serializers.ModelSerializer):
    class Meta: model = ItemOrden; fields = ['producto','nombre_snapshot','precio_unitario','cantidad']

class OrdenSerializer(serializers.ModelSerializer):
    items = ItemOrdenSerializer(many=True, read_only=True)
    tiempo_estimado_entrega = serializers.SerializerMethodField()
    class Meta:
        model = Orden
        fields = ['id','usuario','items','direccion_envio','metodo_pago','estado','total','fecha_creacion','tiempo_estimado_entrega','numero_seguimiento']
        read_only_fields = [
            'usuario', 'items', 'direccion_envio', 'metodo_pago', 'total',
            'fecha_creacion', 'numero_seguimiento',
        ]
    @extend_schema_field(OpenApiTypes.DATE)
    def get_tiempo_estimado_entrega(self, obj) -> str: return (obj.fecha_creacion+timedelta(days=4)).date().isoformat()
    def validate_estado(self, value):
        if value not in dict(Orden.ESTADOS):
            raise serializers.ValidationError('Estado de orden no válido.')
        return value

class ResenaSerializer(serializers.ModelSerializer):
    es_compra_verificada = serializers.SerializerMethodField()
    class Meta:
        model = Resena
        fields = ['id','usuario','producto','calificacion','titulo','comentario','fecha_creacion','es_compra_verificada']
        read_only_fields = ['usuario','fecha_creacion','es_compra_verificada']
    def validate_calificacion(self, value):
        if not 1 <= value <= 5: raise serializers.ValidationError('La calificación debe estar entre 1 y 5.')
        return value
    def validate(self, data):
        from .models import ItemOrden
        producto = data.get('producto', getattr(self.instance, 'producto', None))
        if not producto or not ItemOrden.objects.filter(
            orden__usuario=self.context['request'].user,
            orden__estado__in=['pagada', 'enviada', 'entregada'],
            producto=producto,
        ).exists():
            raise serializers.ValidationError('Solo puedes reseñar productos comprados.')
        return data
    @extend_schema_field(OpenApiTypes.BOOL)
    def get_es_compra_verificada(self, obj) -> bool:
        return ItemOrden.objects.filter(orden__usuario=obj.usuario, producto=obj.producto).exists()
