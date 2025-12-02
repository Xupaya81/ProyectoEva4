from rest_framework import permissions

class IsOwnerOfTenant(permissions.BasePermission):
    """
    Permite el acceso a un objeto solo si el objeto pertenece a la misma
    Compañía (Tenant) del usuario solicitante.

    Asume que el objeto (queryset) tiene un campo 'company'.
    """
    def has_object_permission(self, request, view, obj):
        # El Super Admin (TemucoSoft) puede ver todo
        if request.user.role == 'super_admin':
            return True
            
        # Otros usuarios solo pueden ver objetos de su propia compañía
        if hasattr(obj, 'company') and obj.company:
            return obj.company == request.user.company
        
        # Si el objeto no tiene el atributo 'company', denegar (medida de seguridad)
        return False