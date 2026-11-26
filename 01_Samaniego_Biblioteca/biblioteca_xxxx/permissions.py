from rest_framework.permissions import BasePermission, SAFE_METHODS


def is_library_staff(user):
    return bool(
        user
        and user.is_authenticated
        and (
            user.is_staff
            or user.groups.filter(name="Bibliotecario").exists()
        )
    )


class IsLibraryStaff(BasePermission):
    def has_permission(self, request, view):
        return is_library_staff(request.user)


class IsLibrarianOrAdmin(BasePermission):
    def has_permission(self, request, view):
        return is_library_staff(request.user)


class CanCreateLoan(BasePermission):
    def has_permission(self, request, view):
        if getattr(view, "action", None) != "create":
            return is_library_staff(request.user)

        if is_library_staff(request.user):
            return True

        user_id = request.data.get("usuario")
        if not user_id:
            return False

        from .models import Usuario

        usuario = Usuario.objects.filter(pk=user_id).first()
        return bool(usuario and usuario.user_id == request.user.pk)


class IsOwnerOrAdminReadOnly(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True

        if is_library_staff(request.user):
            return True

        owner = getattr(obj, "user", None)
        if owner is None and hasattr(obj, "usuario"):
            owner = obj.usuario.user
        return bool(request.user.is_authenticated and owner == request.user)


class IsOwnerOrAdmin(BasePermission):
    def has_object_permission(self, request, view, obj):
        if not request.user.is_authenticated:
            return False
        if is_library_staff(request.user):
            return True

        owner = getattr(obj, "user", None)
        if owner is None and hasattr(obj, "usuario"):
            owner = obj.usuario.user
        return owner == request.user
