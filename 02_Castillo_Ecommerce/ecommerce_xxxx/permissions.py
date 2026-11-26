from rest_framework.permissions import BasePermission, SAFE_METHODS
class IsOwnerOrAdmin(BasePermission):
 def has_object_permission(self, request, view, obj):
  return bool(request.user and request.user.is_authenticated and (request.user.is_staff or getattr(obj,'user_id',None)==request.user.id))
class IsLibrarianOrAdmin(BasePermission):
 def has_permission(self, request, view): return bool(request.user and request.user.is_authenticated and (request.user.is_staff or request.user.groups.filter(name='Bibliotecario').exists()))
