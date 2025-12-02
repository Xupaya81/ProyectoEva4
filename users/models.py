from django.db import models
from django.contrib.auth.models import AbstractUser
# Importar la validación de RUT (es una importación local y es segura)
from .validators import validate_rut_chileno

# NOTA IMPORTANTE: Se elimina la línea 'from core.models import Company'
# y se usa una cadena de texto 'core.Company' en el ForeignKey para 
# romper el ciclo de importación.

class User(AbstractUser):
    # Roles mínimos requeridos en la evaluación
    ROLE_SUPER_ADMIN = 'super_admin' 
    ROLE_ADMIN_CLIENTE = 'admin_cliente' 
    ROLE_GERENTE = 'gerente' 
    ROLE_VENDEDOR = 'vendedor' 
    ROLE_CLIENTE_FINAL = 'cliente_final' # Opcional/Publico [cite: 25]

    ROLES_CHOICES = [
        (ROLE_SUPER_ADMIN, 'Super Administrador (TemucoSoft)'),
        (ROLE_ADMIN_CLIENTE, 'Administrador Cliente (Dueño/Suscriptor)'),
        (ROLE_GERENTE, 'Gerente'),
        (ROLE_VENDEDOR, 'Vendedor'),
        (ROLE_CLIENTE_FINAL, 'Cliente Final (E-commerce)'),
    ]

    # Campo requerido: rut (RUT chileno) [cite: 39]
    rut = models.CharField(
        max_length=12,
        unique=True,
        validators=[validate_rut_chileno],
        verbose_name="RUT Chileno"
    )
    
    # Campo requerido: role (choices) [cite: 39]
    role = models.CharField(
        max_length=20,
        choices=ROLES_CHOICES,
        default=ROLE_CLIENTE_FINAL,
        verbose_name="Rol"
    )
    
    # Campo requerido: company (cliente/tenant). Usa cadena de texto para evitar el ciclo. [cite: 39]
    company = models.ForeignKey(
        'core.Company', # <--- ¡CAMBIO CLAVE! Usa string de referencia
        on_delete=models.CASCADE, 
        null=True, 
        blank=True,
        related_name='users',
        verbose_name="Empresa/Tenant"
    )
    
    # Sucursal asignada al usuario (para gerentes y vendedores)
    branch = models.ForeignKey(
        'core.Branch',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_users',
        verbose_name="Sucursal Asignada"
    )
    
    # Otros campos: username, email, password, is_active, created_at ya están en AbstractUser [cite: 39]

    class Meta:
        verbose_name = 'Usuario'
        verbose_name_plural = 'Usuarios'

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"