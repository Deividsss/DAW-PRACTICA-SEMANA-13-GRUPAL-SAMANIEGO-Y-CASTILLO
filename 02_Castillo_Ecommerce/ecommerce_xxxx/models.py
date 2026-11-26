from django.conf import settings
from django.db import models
from django.core.validators import MaxValueValidator, MinValueValidator
from decimal import Decimal

class Categoria(models.Model):
    nombre = models.CharField(max_length=80, unique=True)
    descripcion = models.TextField(blank=True)
    imagen = models.URLField(blank=True)
    def __str__(self): return self.nombre

class Producto(models.Model):
    sku = models.CharField(max_length=24, unique=True)
    nombre = models.CharField(max_length=180)
    descripcion = models.TextField()
    marca = models.CharField(max_length=80)
    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT, related_name='productos')
    vendedor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='productos',
    )
    precio = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    descuento = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(100)])
    stock = models.PositiveIntegerField(default=0)
    imagenes = models.JSONField(default=list, blank=True)
    especificaciones = models.JSONField(default=dict, blank=True)
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    def __str__(self): return self.nombre

class Carrito(models.Model):
    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='carrito')
    actualizado = models.DateTimeField(auto_now=True)

class ItemCarrito(models.Model):
    carrito = models.ForeignKey(Carrito, on_delete=models.CASCADE, related_name='items')
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT)
    cantidad = models.PositiveIntegerField(default=1)
    class Meta: unique_together = [('carrito', 'producto')]

class Orden(models.Model):
    ESTADOS = [('pendiente','Pendiente'),('pagada','Pagada'),('enviada','Enviada'),('entregada','Entregada'),('cancelada','Cancelada')]
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='ordenes')
    direccion_envio = models.CharField(max_length=250)
    metodo_pago = models.CharField(max_length=40)
    estado = models.CharField(max_length=12, choices=ESTADOS, default='pendiente')
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    numero_seguimiento = models.CharField(max_length=30, blank=True)
    def __str__(self): return f'Orden #{self.pk}'

class ItemOrden(models.Model):
    orden = models.ForeignKey(Orden, on_delete=models.CASCADE, related_name='items')
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT)
    nombre_snapshot = models.CharField(max_length=180)
    precio_unitario = models.DecimalField(max_digits=10, decimal_places=2)
    cantidad = models.PositiveIntegerField()

class Resena(models.Model):
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='resenas')
    calificacion = models.PositiveSmallIntegerField()
    titulo = models.CharField(max_length=120)
    comentario = models.TextField()
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    def __str__(self): return f'{self.producto} ({self.calificacion}/5)'
