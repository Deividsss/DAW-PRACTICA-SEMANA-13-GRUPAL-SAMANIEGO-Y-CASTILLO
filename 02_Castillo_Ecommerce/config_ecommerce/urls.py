import importlib.util

from django.contrib import admin
from django.urls import include, path
from django.views.generic.base import RedirectView
from rest_framework.routers import DefaultRouter
from rest_framework.authtoken.views import obtain_auth_token
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView, SpectacularRedocView
from ecommerce_xxxx.views import (
    CarritoViewSet,
    OrdenViewSet,
    ProductoViewSet,
    ResenaViewSet,
    VendedorViewSet,
)
from ecommerce_xxxx.web_views import storefront

router = DefaultRouter()
router.register(r'productos', ProductoViewSet, basename='producto')
router.register(r'carrito', CarritoViewSet, basename='carrito')
router.register(r'ordenes', OrdenViewSet, basename='orden')
router.register(r'resenas', ResenaViewSet, basename='resena')
router.register(r'vendedores', VendedorViewSet, basename='vendedor')

urlpatterns = [
    path('', storefront, name='storefront'),
    path('admin/', admin.site.urls),
    path('api/', RedirectView.as_view(pattern_name='swagger-ui', permanent=False)),
    path('api/', include(router.urls)),
    path('api/token/', obtain_auth_token, name='api_token'),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
]

if importlib.util.find_spec('rest_framework_simplejwt') is not None:
    from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

    urlpatterns += [
        path('api/jwt/token/', TokenObtainPairView.as_view(), name='jwt_token_obtain_pair'),
        path('api/jwt/refresh/', TokenRefreshView.as_view(), name='jwt_token_refresh'),
    ]
