from rest_framework import permissions

# --- Clases Base de Roles ---

class IsSuperAdmin(permissions.BasePermission):
    """Permite el acceso solo a usuarios con el rol 'super_admin'."""
    def has_permission(self, request, view):
        # Verifica si el usuario está autenticado y si su rol es 'super_admin'
        return bool(request.user and request.user.is_authenticated and request.user.role == 'super_admin')

class IsAdminCliente(permissions.BasePermission):
    """Permite el acceso solo a usuarios con el rol 'admin_cliente'."""
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == 'admin_cliente')

class IsGerente(permissions.BasePermission):
    """Permite el acceso solo a usuarios con el rol 'gerente'."""
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == 'gerente')

class IsVendedor(permissions.BasePermission):
    """Permite el acceso solo a usuarios con el rol 'vendedor'."""
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == 'vendedor')

# --- Clases Compuestas (para vistas con múltiples roles) ---

class IsAdminClienteOrGerente(permissions.BasePermission):
    """Permite el acceso a 'admin_cliente' o 'gerente'."""
    def has_permission(self, request, view):
        # Reutiliza las funciones de las clases base para simplificar
        is_admin = IsAdminCliente().has_permission(request, view)
        is_gerente = IsGerente().has_permission(request, view)
        
        return is_admin or is_gerente

class IsAdminClienteOrSuperAdmin(permissions.BasePermission):
    """Permite el acceso a 'admin_cliente' o 'super_admin'."""
    def has_permission(self, request, view):
        is_admin_cliente = IsAdminCliente().has_permission(request, view)
        is_super_admin = IsSuperAdmin().has_permission(request, view)
        
        return is_admin_cliente or is_super_admin

class CanPerformPOSSale(permissions.BasePermission):
    """Permite el acceso a 'vendedor', 'gerente' o 'admin_cliente' para ventas POS."""
    def has_permission(self, request, view):
        role = request.user.role
        return bool(
            request.user.is_authenticated and 
            role in ['vendedor', 'gerente', 'admin_cliente']
        )

class CanAccessPOSData(permissions.BasePermission):
    """Permite lectura de inventario/productos para POS (vendedor, gerente, admin_cliente)."""
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        role = request.user.role
        # Permitir lectura para vendedor, gerente, admin_cliente
        if request.method in permissions.SAFE_METHODS:
            return role in ['vendedor', 'gerente', 'admin_cliente', 'super_admin']
        # Para escritura, solo gerente y admin
        return role in ['gerente', 'admin_cliente', 'super_admin']

class CanViewOwnSales(permissions.BasePermission):
    """Permite ver ventas propias (vendedor) o todas (gerente/admin)."""
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        role = request.user.role
        return role in ['vendedor', 'gerente', 'admin_cliente', 'super_admin']