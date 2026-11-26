import importlib.util
from decimal import Decimal
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Carrito, Categoria, ItemCarrito, ItemOrden, Orden, Producto

User = get_user_model()


class EcommerceApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.seller_group = Group.objects.create(name='Vendedor')
        self.seller = User.objects.create_user(username='seller', password='pass12345')
        self.seller.groups.add(self.seller_group)
        self.customer = User.objects.create_user(username='customer', password='pass12345')
        self.category = Categoria.objects.create(nombre='Laptops', descripcion='Computadoras portátiles')
        self.product = Producto.objects.create(
            sku='TEST-001',
            nombre='Laptop Gaming',
            descripcion='Laptop para pruebas',
            marca='Dell',
            categoria=self.category,
            vendedor=self.seller,
            precio=Decimal('100.00'),
            descuento=10,
            stock=10,
        )

    def test_root_renders_storefront(self):
        response = self.client.get('/', HTTP_HOST='localhost')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'TecnoMarket')
        self.assertContains(response, 'storefront.js')

    def test_api_root_redirects_to_swagger(self):
        response = self.client.get('/api/', HTTP_HOST='localhost')
        self.assertRedirects(response, '/api/docs/', fetch_redirect_response=True)

    def test_product_filters_and_seller_can_create_product(self):
        response = self.client.get('/api/productos/?categoria=laptops&precio_min=50', HTTP_HOST='localhost')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)

        self.client.force_authenticate(self.seller)
        response = self.client.post('/api/productos/', {
            'sku': 'TEST-002',
            'nombre': 'Laptop Oficina',
            'descripcion': 'Otro producto de prueba',
            'marca': 'Dell',
            'categoria_id': self.category.pk,
            'precio': '75.00',
            'stock': 3,
            'imagenes': [],
            'especificaciones': {},
        }, format='json', HTTP_HOST='localhost')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(Producto.objects.get(sku='TEST-002').vendedor, self.seller)

    def test_invalid_product_filter_returns_validation_error(self):
        response = self.client.get('/api/productos/?precio_min=no-es-numero', HTTP_HOST='localhost')
        self.assertEqual(response.status_code, 400)

    @skipUnless(
        importlib.util.find_spec('rest_framework_simplejwt') is not None,
        'SimpleJWT is an optional dependency.',
    )
    def test_jwt_token_endpoint_returns_expiring_token_pair(self):
        response = self.client.post('/api/jwt/token/', {
            'username': 'customer',
            'password': 'pass12345',
        }, format='json', HTTP_HOST='localhost')
        self.assertEqual(response.status_code, 200)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)

    def test_checkout_with_missing_cart_returns_empty_cart_error(self):
        self.client.force_authenticate(self.customer)
        response = self.client.post('/api/ordenes/', {
            'direccion_envio': 'Av. Lima 123',
            'metodo_pago': 'demo',
        }, format='json', HTTP_HOST='localhost')
        self.assertEqual(response.status_code, 400)

    def test_checkout_applies_discount_snapshots_price_and_decrements_stock(self):
        cart = Carrito.objects.create(usuario=self.customer)
        ItemCarrito.objects.create(carrito=cart, producto=self.product, cantidad=2)
        self.client.force_authenticate(self.customer)

        response = self.client.post('/api/carrito/checkout/', {
            'direccion_envio': 'Av. Lima 123',
            'metodo_pago': 'demo',
        }, format='json', HTTP_HOST='localhost')

        self.assertEqual(response.status_code, 201, response.data)
        order = Orden.objects.get(usuario=self.customer)
        self.assertEqual(order.total, Decimal('212.40'))
        self.assertEqual(
            ItemOrden.objects.get(orden=order).precio_unitario,
            Decimal('90.00'),
        )
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 8)
