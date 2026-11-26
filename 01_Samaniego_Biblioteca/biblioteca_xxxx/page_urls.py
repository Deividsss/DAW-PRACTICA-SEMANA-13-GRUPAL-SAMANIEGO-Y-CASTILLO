from django.urls import path

from . import page_views


urlpatterns = [
    path("", page_views.home, name="biblioteca_home"),
    path("login/", page_views.login_view, name="biblioteca_login"),
    path("logout/", page_views.logout_view, name="biblioteca_logout"),
    path("catalogo/", page_views.catalogo, name="biblioteca_catalogo"),
    path("libros/<int:book_id>/", page_views.libro_detalle, name="biblioteca_libro"),
    path("prestamos/", page_views.prestamos, name="biblioteca_prestamos"),
    path("favoritos/", page_views.favoritos, name="biblioteca_favoritos"),
    path("perfil/", page_views.perfil, name="biblioteca_perfil"),
]
