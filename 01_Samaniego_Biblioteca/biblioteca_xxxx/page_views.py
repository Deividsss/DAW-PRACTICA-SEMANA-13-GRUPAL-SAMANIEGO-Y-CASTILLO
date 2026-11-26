from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST

from .permissions import is_library_staff


@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        return redirect("biblioteca_catalogo")

    error = ""
    next_url = request.POST.get("next") or request.GET.get("next", "")
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            if url_has_allowed_host_and_scheme(
                next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return redirect(next_url)
            return redirect("biblioteca_catalogo")
        error = "Usuario o contraseña incorrectos."

    return render(
        request,
        "biblioteca_xxxx/login.html",
        {"error": error, "next": next_url},
    )


@require_POST
@login_required
def logout_view(request):
    logout(request)
    return redirect("biblioteca_login")


def home(request):
    if request.user.is_authenticated:
        return redirect("biblioteca_catalogo")
    return redirect("biblioteca_login")


@login_required
def catalogo(request):
    return library_page(request, "catalogo")


@login_required
def libro_detalle(request, book_id):
    return library_page(request, "libro", book_id)


@login_required
def prestamos(request):
    return library_page(request, "prestamos")


@login_required
def favoritos(request):
    return library_page(request, "favoritos")


@login_required
def perfil(request):
    return library_page(request, "perfil")


def library_page(request, page, book_id=None):
    if request.user.is_superuser:
        account_type = "Administrador"
    elif is_library_staff(request.user):
        account_type = "Bibliotecario"
    else:
        account_type = "Estudiante"
    return render(
        request,
        "biblioteca_xxxx/library.html",
        {
            "page": page,
            "book_id": book_id,
            "account_type": account_type,
        },
    )
