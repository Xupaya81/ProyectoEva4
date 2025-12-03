from django.db import models
from django.core.validators import MinValueValidator
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.conf import settings

# Importar validador de RUT. Asegúrate que este archivo exista en users/validators.py
from users.validators import validate_rut_chileno

# --- Gestión de Cuentas / Suscripciones (Tenant) ---

class Company(models.Model):
    """Modelo para representar al cliente (Tenant) de TemucoSoft."""
    name = models.CharField(max_length=100, unique=True, verbose_name="Nombre de la Empresa")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Empresa Cliente (Tenant)'
        verbose_name_plural = 'Empresas Clientes (Tenants)'
        
    def __str__(self):
        return self.name

class Subscription(models.Model):
    """Modelo de suscripción a un plan por parte de una Company."""
    PLAN_BASICO = 'Básico'
    PLAN_ESTANDAR = 'Estándar'
    PLAN_PREMIUM = 'Premium'

    PLAN_CHOICES = [
        (PLAN_BASICO, 'Básico'),
        (PLAN_ESTANDAR, 'Estándar'),
        (PLAN_PREMIUM, 'Premium'),
    ]

    company = models.OneToOneField(
        Company, 
        on_delete=models.CASCADE, 
        related_name='subscription', 
        verbose_name="Empresa Suscriptora"
    )
    plan_name = models.CharField(
        max_length=20, 
        choices=PLAN_CHOICES, 
        verbose_name="Nombre del Plan"
    )
    start_date = models.DateField(verbose_name="Fecha de Inicio")
    end_date = models.DateField(verbose_name="Fecha de Fin")
    active = models.BooleanField(default=True, verbose_name="Activa")

    # Validación requerida: end_date > start_date
    def clean(self):
        if self.end_date and self.start_date and self.end_date <= self.start_date:
            raise ValidationError("La fecha de fin de la suscripción debe ser posterior a la fecha de inicio.")
        super().clean()

    class Meta:
        verbose_name = 'Suscripción'
        verbose_name_plural = 'Suscripciones'

    def __str__(self):
        return f"{self.company.name} - {self.plan_name}"


# --- Productos / Inventario / Sucursales / Proveedores ---

class Branch(models.Model):
    """Modelo para representar las sucursales del cliente (Company)."""
    company = models.ForeignKey(
        Company, 
        on_delete=models.CASCADE, 
        related_name='branches', 
        verbose_name="Empresa"
    )
    name = models.CharField(max_length=100, verbose_name="Nombre")
    address = models.CharField(max_length=255, verbose_name="Dirección")
    phone = models.CharField(max_length=20, blank=True, null=True, verbose_name="Teléfono")

    class Meta:
        verbose_name = 'Sucursal'
        verbose_name_plural = 'Sucursales'
        unique_together = ('company', 'name')

    def __str__(self):
        return f"{self.name} ({self.company.name})"

class Supplier(models.Model):
    """Modelo para representar a los proveedores."""
    company = models.ForeignKey(
        Company, 
        on_delete=models.CASCADE, 
        related_name='suppliers', 
        verbose_name="Empresa Cliente"
    )
    name = models.CharField(max_length=100, verbose_name="Nombre")
    rut = models.CharField(
        max_length=12, 
        unique=True, 
        validators=[validate_rut_chileno], # Validar RUT del proveedor
        verbose_name="RUT Chileno"
    )
    contact = models.CharField(max_length=100, blank=True, null=True, verbose_name="Contacto")

    class Meta:
        verbose_name = 'Proveedor'
        verbose_name_plural = 'Proveedores'

    def __str__(self):
        return self.name

class Product(models.Model):
    """Modelo para los productos que vende la Company."""
    
    # Opciones de género
    GENDER_CHOICES = [
        ('hombre', 'Hombre'),
        ('mujer', 'Mujer'),
        ('unisex', 'Unisex'),
        ('nino', 'Niño'),
        ('nina', 'Niña'),
    ]
    
    # Opciones de talla
    SIZE_CHOICES = [
        ('XS', 'XS'),
        ('S', 'S'),
        ('M', 'M'),
        ('L', 'L'),
        ('XL', 'XL'),
        ('XXL', 'XXL'),
        ('UNICA', 'Talla Única'),
    ]
    
    company = models.ForeignKey(
        Company, 
        on_delete=models.CASCADE, 
        related_name='products', 
        verbose_name="Empresa Cliente"
    )
    sku = models.CharField(max_length=50, unique=True, verbose_name="SKU")
    name = models.CharField(max_length=255, verbose_name="Nombre")
    description = models.TextField(blank=True, verbose_name="Descripción")
    
    # Validación requerida: price >= 0
    price = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        validators=[MinValueValidator(0)], 
        verbose_name="Precio de Venta"
    )
    
    # Validación requerida: cost >= 0 (asumida, similar a precio)
    cost = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        validators=[MinValueValidator(0)], 
        verbose_name="Costo"
    )
    category = models.CharField(max_length=50, blank=True, verbose_name="Categoría")
    
    # === NUEVOS CAMPOS PARA TIENDA DE ROPA ===
    brand = models.CharField(max_length=100, blank=True, verbose_name="Marca")
    color = models.CharField(max_length=50, blank=True, verbose_name="Color")
    size = models.CharField(max_length=10, blank=True, choices=SIZE_CHOICES, verbose_name="Talla")
    material = models.CharField(max_length=100, blank=True, verbose_name="Material")
    gender = models.CharField(max_length=10, blank=True, choices=GENDER_CHOICES, verbose_name="Género")
    stock = models.PositiveIntegerField(default=0, verbose_name="Stock Disponible")
    image_url = models.URLField(max_length=500, blank=True, verbose_name="URL de Imagen")
    is_active = models.BooleanField(default=True, verbose_name="Activo")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Fecha de Creación")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Última Actualización")

    class Meta:
        verbose_name = 'Producto'
        verbose_name_plural = 'Productos'

    def __str__(self):
        return f"{self.name} ({self.sku})"


# === SISTEMA DE ATRIBUTOS PERSONALIZADOS ===

class CustomAttribute(models.Model):
    """
    Atributos personalizados que cada empresa puede definir.
    Ej: "Largo manga", "Tipo de cuello", "Peso (kg)", "Ancho cintura (cm)"
    """
    ATTRIBUTE_TYPES = [
        ('text', 'Texto'),
        ('number', 'Número'),
        ('select', 'Lista de opciones'),
        ('boolean', 'Sí/No'),
    ]
    
    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name='custom_attributes',
        verbose_name="Empresa"
    )
    name = models.CharField(max_length=100, verbose_name="Nombre del Atributo")
    attribute_type = models.CharField(
        max_length=20, 
        choices=ATTRIBUTE_TYPES, 
        default='text',
        verbose_name="Tipo de Dato"
    )
    unit = models.CharField(
        max_length=20, 
        blank=True, 
        verbose_name="Unidad de Medida",
        help_text="Ej: cm, kg, mm, pulgadas"
    )
    options = models.TextField(
        blank=True,
        verbose_name="Opciones (para tipo Lista)",
        help_text="Opciones separadas por coma. Ej: Cuello redondo, Cuello V, Cuello polo"
    )
    is_required = models.BooleanField(default=False, verbose_name="¿Es obligatorio?")
    is_active = models.BooleanField(default=True, verbose_name="Activo")
    display_order = models.PositiveIntegerField(default=0, verbose_name="Orden de visualización")
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = 'Atributo Personalizado'
        verbose_name_plural = 'Atributos Personalizados'
        ordering = ['display_order', 'name']
        unique_together = ['company', 'name']  # Nombre único por empresa
    
    def __str__(self):
        return f"{self.name} ({self.company.name})"
    
    def get_options_list(self):
        """Retorna las opciones como lista."""
        if self.options:
            return [opt.strip() for opt in self.options.split(',')]
        return []


class ProductAttributeValue(models.Model):
    """
    Valores de atributos personalizados para cada producto.
    Relaciona Product con CustomAttribute y guarda el valor.
    """
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='custom_values',
        verbose_name="Producto"
    )
    attribute = models.ForeignKey(
        CustomAttribute,
        on_delete=models.CASCADE,
        related_name='values',
        verbose_name="Atributo"
    )
    value = models.TextField(verbose_name="Valor")
    
    class Meta:
        verbose_name = 'Valor de Atributo'
        verbose_name_plural = 'Valores de Atributos'
        unique_together = ['product', 'attribute']  # Un valor por atributo por producto
    
    def __str__(self):
        return f"{self.product.name} - {self.attribute.name}: {self.value}"


class Inventory(models.Model):
    """Inventario por sucursal y producto (relación Branch x Product)."""
    branch = models.ForeignKey(
        Branch, 
        on_delete=models.CASCADE, 
        related_name='inventory_items', 
        verbose_name="Sucursal"
    )
    product = models.ForeignKey(
        Product, 
        on_delete=models.CASCADE, 
        related_name='inventory_items', 
        verbose_name="Producto"
    )
    # Validación requerida: stock >= 0
    stock = models.IntegerField(
        default=0,
        validators=[MinValueValidator(0)], 
        verbose_name="Stock"
    )
    reorder_point = models.IntegerField(
        default=0,
        validators=[MinValueValidator(0)],
        verbose_name="Punto de Reorden"
    )

    class Meta:
        verbose_name = 'Inventario'
        verbose_name_plural = 'Inventarios'
        unique_together = ('branch', 'product')

    def __str__(self):
        return f"{self.product.name} en {self.branch.name} - Stock: {self.stock}"

# --- Ventas (POS) y Órdenes (E-commerce) ---

class Sale(models.Model):
    """Venta registrada en el Punto de Venta (POS)."""
    
    PAYMENT_METHODS = [
        ('cash', 'Efectivo'),
        ('card', 'Tarjeta'),
        ('transfer', 'Transferencia'),
    ]

    branch = models.ForeignKey(
        Branch, 
        on_delete=models.PROTECT, 
        verbose_name="Sucursal"
    )
    
    # Referencia al vendedor (User)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, # Referencia segura a User
        on_delete=models.PROTECT, 
        related_name='pos_sales',
        verbose_name="Vendedor"
    )
    
    total = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        validators=[MinValueValidator(0)], 
        verbose_name="Total de la Venta"
    )
    
    payment_method = models.CharField(
        max_length=20, 
        choices=PAYMENT_METHODS, 
        verbose_name="Método de Pago"
    )
    
    created_at = models.DateTimeField(
        default=timezone.now, 
        verbose_name="Fecha y Hora de Venta"
    )

    class Meta:
        verbose_name = 'Venta POS'
        verbose_name_plural = 'Ventas POS'

    def __str__(self):
        return f"POS Sale #{self.id} on {self.created_at.strftime('%Y-%m-%d')}"

    # Validación requerida: created_at no puede estar en el futuro
    def clean(self):
        if self.created_at and self.created_at > timezone.now():
            raise ValidationError("La fecha de venta no puede estar en el futuro.")
        super().clean()


class SaleItem(models.Model):
    """Detalle de los productos en una venta POS."""
    sale = models.ForeignKey(
        Sale, 
        on_delete=models.CASCADE, 
        related_name='items', 
        verbose_name="Venta"
    )
    product = models.ForeignKey(
        Product, 
        on_delete=models.PROTECT, 
        verbose_name="Producto"
    )
    # Validación requerida: quantity >= 1
    quantity = models.IntegerField(
        validators=[MinValueValidator(1)], 
        verbose_name="Cantidad"
    )
    price = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        validators=[MinValueValidator(0)], 
        verbose_name="Precio Unitario"
    )

    class Meta:
        verbose_name = 'Ítem de Venta POS'
        verbose_name_plural = 'Ítems de Ventas POS'

# ----------------------------------------------------------------------

class Order(models.Model):
    """Orden de compra generada por E-commerce (cliente final)."""
    
    STATUS_PENDIENTE = 'pendiente'
    STATUS_ENVIADO = 'enviado'
    STATUS_ENTREGADO = 'entregado'
    
    STATUS_CHOICES = [
        (STATUS_PENDIENTE, 'Pendiente'),
        (STATUS_ENVIADO, 'Enviado'),
        (STATUS_ENTREGADO, 'Entregado'),
    ]

    cliente_final_name = models.CharField(max_length=100, verbose_name="Nombre Cliente")
    cliente_final_email = models.EmailField(verbose_name="Email Cliente")

    # Usuario cliente_final (opcional)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='ecommerce_orders',
        verbose_name="Usuario (Cliente Final)"
    )

    status = models.CharField(
        max_length=20, 
        choices=STATUS_CHOICES, 
        default=STATUS_PENDIENTE, 
        verbose_name="Estado del Pedido"
    )
    
    total = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        validators=[MinValueValidator(0)], 
        verbose_name="Total del Pedido"
    )
    
    created_at = models.DateTimeField(
        auto_now_add=True, 
        verbose_name="Fecha de Creación"
    )
    
    company = models.ForeignKey(
        'core.Company', 
        on_delete=models.CASCADE, 
        verbose_name="Empresa (Tenant)"
    )


    class Meta:
        verbose_name = 'Orden E-commerce'
        verbose_name_plural = 'Órdenes E-commerce'

    def __str__(self):
        return f"Order #{self.id} ({self.status})"

class OrderItem(models.Model):
    """Detalle de los productos en una orden E-commerce."""
    order = models.ForeignKey(
        Order, 
        on_delete=models.CASCADE, 
        related_name='items', 
        verbose_name="Orden"
    )
    product = models.ForeignKey(
        Product, 
        on_delete=models.PROTECT, 
        verbose_name="Producto"
    )
    # Validación requerida: quantity >= 1
    quantity = models.IntegerField(
        validators=[MinValueValidator(1)], 
        verbose_name="Cantidad"
    )
    price = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        validators=[MinValueValidator(0)], 
        verbose_name="Precio Unitario"
    )

    class Meta:
        verbose_name = 'Ítem de Orden'
        verbose_name_plural = 'Ítems de Órdenes'


# --- Sistema de Tickets de Soporte ---

class DevelopmentTeam(models.Model):
    """Equipos de desarrollo para asignar tickets."""
    name = models.CharField(max_length=100, verbose_name="Nombre del Equipo")
    specialty = models.CharField(
        max_length=100, 
        blank=True, 
        verbose_name="Especialidad",
        help_text="Ej: Frontend, Backend, UI/UX, Integraciones"
    )
    is_active = models.BooleanField(default=True, verbose_name="Activo")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Equipo de Desarrollo'
        verbose_name_plural = 'Equipos de Desarrollo'

    def __str__(self):
        return f"{self.name} ({self.specialty})" if self.specialty else self.name


class SupportTicket(models.Model):
    """Solicitudes de soporte/personalización de los clientes."""
    
    # Tipos de solicitud
    TYPE_CUSTOMIZATION = 'customization'
    TYPE_FEATURE = 'feature'
    TYPE_REPORT = 'report'
    TYPE_BUG = 'bug'
    TYPE_SUPPORT = 'support'
    TYPE_OTHER = 'other'
    
    TYPE_CHOICES = [
        (TYPE_CUSTOMIZATION, 'Personalización Visual'),
        (TYPE_FEATURE, 'Nueva Funcionalidad'),
        (TYPE_REPORT, 'Reporte Personalizado'),
        (TYPE_BUG, 'Reporte de Error'),
        (TYPE_SUPPORT, 'Soporte Técnico'),
        (TYPE_OTHER, 'Otro'),
    ]
    
    # Estados del ticket
    STATUS_NEW = 'new'
    STATUS_REVIEWING = 'reviewing'
    STATUS_ASSIGNED = 'assigned'
    STATUS_IN_PROGRESS = 'in_progress'
    STATUS_TESTING = 'testing'
    STATUS_COMPLETED = 'completed'
    STATUS_DELIVERED = 'delivered'
    
    STATUS_CHOICES = [
        (STATUS_NEW, '📥 Nueva'),
        (STATUS_REVIEWING, '👀 En Revisión'),
        (STATUS_ASSIGNED, '👷 Asignada'),
        (STATUS_IN_PROGRESS, '🔨 En Desarrollo'),
        (STATUS_TESTING, '🧪 En Testing'),
        (STATUS_COMPLETED, '✅ Completada'),
        (STATUS_DELIVERED, '📦 Entregada'),
    ]
    
    # Prioridades
    PRIORITY_LOW = 'low'
    PRIORITY_MEDIUM = 'medium'
    PRIORITY_HIGH = 'high'
    PRIORITY_URGENT = 'urgent'
    
    PRIORITY_CHOICES = [
        (PRIORITY_LOW, 'Baja'),
        (PRIORITY_MEDIUM, 'Media'),
        (PRIORITY_HIGH, 'Alta'),
        (PRIORITY_URGENT, 'Urgente'),
    ]
    
    # Campos que llena el cliente
    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name='tickets',
        verbose_name="Empresa"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='created_tickets',
        verbose_name="Creado por"
    )
    ticket_type = models.CharField(
        max_length=20,
        choices=TYPE_CHOICES,
        default=TYPE_SUPPORT,
        verbose_name="Tipo de Solicitud"
    )
    title = models.CharField(max_length=200, verbose_name="Título")
    description = models.TextField(verbose_name="Descripción")
    attachment = models.FileField(
        upload_to='ticket_attachments/',
        blank=True,
        null=True,
        verbose_name="Archivo Adjunto"
    )
    
    # Campos que gestiona el super_admin
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_NEW,
        verbose_name="Estado"
    )
    priority = models.CharField(
        max_length=20,
        choices=PRIORITY_CHOICES,
        default=PRIORITY_MEDIUM,
        verbose_name="Prioridad"
    )
    assigned_team = models.ForeignKey(
        DevelopmentTeam,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tickets',
        verbose_name="Equipo Asignado"
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_tickets',
        verbose_name="Desarrollador Asignado"
    )
    estimated_hours = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name="Horas Estimadas"
    )
    deadline = models.DateField(
        null=True,
        blank=True,
        verbose_name="Fecha Límite"
    )
    
    # Campos automáticos
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Fecha de Creación")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Última Actualización")
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name="Fecha de Completado")

    class Meta:
        verbose_name = 'Ticket de Soporte'
        verbose_name_plural = 'Tickets de Soporte'
        ordering = ['-created_at']

    def __str__(self):
        return f"#{self.id} - {self.title}"
    
    def save(self, *args, **kwargs):
        # Marcar fecha de completado automáticamente
        if self.status == self.STATUS_COMPLETED and not self.completed_at:
            self.completed_at = timezone.now()
        super().save(*args, **kwargs)


class TicketComment(models.Model):
    """Comentarios en los tickets (comunicación cliente-equipo)."""
    ticket = models.ForeignKey(
        SupportTicket,
        on_delete=models.CASCADE,
        related_name='comments',
        verbose_name="Ticket"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        verbose_name="Autor"
    )
    message = models.TextField(verbose_name="Mensaje")
    is_internal = models.BooleanField(
        default=False,
        verbose_name="Comentario Interno",
        help_text="Si es interno, solo lo ven los administradores y desarrolladores"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Fecha")

    class Meta:
        verbose_name = 'Comentario de Ticket'
        verbose_name_plural = 'Comentarios de Tickets'
        ordering = ['created_at']

    def __str__(self):
        return f"Comentario de {self.author.username} en #{self.ticket.id}"