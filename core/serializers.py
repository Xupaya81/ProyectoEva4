from django.utils import timezone
from django.db import transaction
from rest_framework import serializers
from django.core.validators import MinValueValidator
from .models import Product, Branch, Inventory, Sale, SaleItem, Order, OrderItem, CustomAttribute, ProductAttributeValue
from rest_framework import serializers
from permissions.object_permissions import IsOwnerOfTenant
from .models import (
    Company, 
    Subscription, 
    Branch, 
    Supplier, 
    Product, 
    Inventory, 
    Sale,
    SaleItem,
    Order,
    OrderItem,
    DevelopmentTeam,
    SupportTicket,
    TicketComment,
    CustomAttribute,
    ProductAttributeValue
)
from users.validators import validate_rut_chileno

# 1. Serializers de Gestión (Company y Subscription)
# -----------------------------------------------------

class CompanySerializer(serializers.ModelSerializer):
    user_count = serializers.SerializerMethodField()

    class Meta:
        model = Company
        fields = ('id', 'name', 'is_active', 'created_at', 'user_count')
        read_only_fields = ('created_at', 'user_count')

    def get_user_count(self, obj):
        return obj.users.count()


class SubscriptionSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source='company.name', read_only=True)

    class Meta:
        model = Subscription
        fields = ('id', 'company', 'company_name', 'plan_name', 'start_date', 'end_date', 'active')
        read_only_fields = ('company',) 


# 2. Serializers de Productos, Inventario y Proveedores
# -----------------------------------------------------

class BranchSerializer(serializers.ModelSerializer):
    class Meta:
        model = Branch
        fields = ('id', 'company', 'name', 'address', 'phone')
        read_only_fields = ('company',) 


# === SERIALIZERS DE ATRIBUTOS PERSONALIZADOS ===

class CustomAttributeSerializer(serializers.ModelSerializer):
    """Serializer para gestionar atributos personalizados por empresa."""
    options_list = serializers.SerializerMethodField()
    
    class Meta:
        model = CustomAttribute
        fields = (
            'id', 'company', 'name', 'attribute_type', 'unit', 
            'options', 'options_list', 'is_required', 'is_active', 'display_order', 'created_at'
        )
        read_only_fields = ('company', 'created_at')
    
    def get_options_list(self, obj):
        return obj.get_options_list()


class ProductAttributeValueSerializer(serializers.ModelSerializer):
    """Serializer para valores de atributos en productos."""
    attribute_name = serializers.CharField(source='attribute.name', read_only=True)
    attribute_type = serializers.CharField(source='attribute.attribute_type', read_only=True)
    attribute_unit = serializers.CharField(source='attribute.unit', read_only=True)
    
    class Meta:
        model = ProductAttributeValue
        fields = ('id', 'product', 'attribute', 'attribute_name', 'attribute_type', 'attribute_unit', 'value')
        read_only_fields = ('product',)


class ProductSerializer(serializers.ModelSerializer):
    """Serializer de productos con atributos personalizados incluidos."""
    custom_attributes = ProductAttributeValueSerializer(source='custom_values', many=True, read_only=True)
    
    class Meta:
        model = Product
        fields = (
            'id', 'company', 'sku', 'name', 'description', 'price', 'cost', 'category',
            'brand', 'color', 'size', 'material', 'gender', 'stock', 'image_url', 
            'is_active', 'created_at', 'updated_at', 'custom_attributes'
        )
        read_only_fields = ('company', 'created_at', 'updated_at')


class InventorySerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)
    branch_name = serializers.CharField(source='branch.name', read_only=True)

    class Meta:
        model = Inventory
        fields = ('id', 'branch', 'branch_name', 'product', 'product_name', 'stock', 'reorder_point')


class SupplierSerializer(serializers.ModelSerializer):
    # Aplicamos la validación de RUT aquí también
    rut = serializers.CharField(
        max_length=12,
        validators=[validate_rut_chileno]
    )

    class Meta:
        model = Supplier
        fields = ('id', 'company', 'name', 'rut', 'contact')
        read_only_fields = ('company',)


# 3. Serializers de Ventas (POS)
# -----------------------------------------------------------

class SaleItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)
    
    class Meta:
        model = SaleItem
        fields = ('product', 'product_name', 'quantity', 'price')

class SaleSerializer(serializers.ModelSerializer):
    # Para lectura: Incluimos el detalle de los ítems de la venta (nested serializer)
    items = SaleItemSerializer(many=True, read_only=True)
    vendedor = serializers.CharField(source='user.username', read_only=True)
    sucursal = serializers.CharField(source='branch.name', read_only=True)
    date = serializers.DateTimeField(source='created_at', read_only=True)

    class Meta:
        model = Sale
        # Incluimos 'branch' y 'user' para la creación, pero deben ser de sólo lectura en la respuesta
        fields = ('id', 'sucursal', 'branch', 'vendedor', 'user', 'items', 'total', 'payment_method', 'date', 'created_at')
        read_only_fields = ('created_at', 'total',) 
        # Nota: 'user' y 'branch' se asignarán en la vista para la venta POS, no se espera que el cliente lo envíe.


# 4. Serializers de Órdenes (E-commerce)
# -----------------------------------------------------------

class OrderItemSerializer(serializers.ModelSerializer):
     product_name = serializers.CharField(source='product.name', read_only=True)
     
     class Meta:
        model = OrderItem
        fields = ('product', 'product_name', 'quantity', 'price')
        # Total se calcula al momento del checkout/guardar

class OrderSerializer(serializers.ModelSerializer):
    # Incluimos los ítems de la orden como serializador anidado
    items = OrderItemSerializer(many=True, read_only=True)
    
    class Meta:
        model = Order
        fields = ('id', 'cliente_final_name', 'cliente_final_email', 'status', 'total', 'created_at', 'items', 'company', 'user')
        read_only_fields = ('company', 'created_at', 'total', 'user')
        # 'user' puede ser asignado si el cliente está autenticado

# --- Nuevo Serializer para Compras (Purchases) ---
class PurchaseItemSerializer(serializers.Serializer):
    """Serializer para los ítems dentro de una compra."""
    product_id = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.all()
    )
    quantity = serializers.IntegerField(
        validators=[MinValueValidator(1)]
    )
    cost = serializers.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        validators=[MinValueValidator(0)]
    )

class PurchaseCreateSerializer(serializers.Serializer):
    """Serializer principal para registrar una compra a un proveedor."""
    supplier_id = serializers.PrimaryKeyRelatedField(
        queryset=Supplier.objects.all(),
        label="Proveedor"
    )
    branch_id = serializers.PrimaryKeyRelatedField(
        queryset=Branch.objects.all(),
        label="Sucursal de destino"
    )
    purchase_date = serializers.DateField(
        # CAMBIO CLAVE: Usar CreateOnlyDefault para obtener la fecha de hoy
        default=serializers.CreateOnlyDefault(lambda: timezone.now().date()), 
        label="Fecha de Compra"
    )
    items = PurchaseItemSerializer(many=True)

    def validate_purchase_date(self, value):
        # Validación: Purchase.date no mayor a hoy
        if value > timezone.now().date():
            raise serializers.ValidationError("La fecha de compra no puede ser futura.")
        return value
        
    def create(self, validated_data):
        return validated_data

# Serializer anidado para los ítems de VENTA (POS)
class SaleItemCreateSerializer(serializers.Serializer):
    product_id = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.all(),
        label="Producto"
    )
    quantity = serializers.IntegerField(
        validators=[MinValueValidator(1)],
        label="Cantidad"
    )
    # El precio se toma del producto, pero se puede enviar si el rol lo permite (no el vendedor)


# Serializer principal para registrar una VENTA (POS)
class SaleCreateSerializer(serializers.Serializer):
    branch_id = serializers.PrimaryKeyRelatedField(
        queryset=Branch.objects.all(),
        label="Sucursal de Venta"
    )
    payment_method = serializers.CharField(
        max_length=20,
        label="Método de Pago"
    )
    items = SaleItemCreateSerializer(many=True)

    def validate_branch_id(self, branch):
        # Validación de Tenant (seguridad). Asegurar que la sucursal pertenece al usuario
        user = self.context['request'].user
        if not user.company:
            raise serializers.ValidationError("Tu usuario no tiene una empresa asignada. Contacta al administrador.")
        if branch.company != user.company:
            raise serializers.ValidationError("La sucursal no pertenece a su empresa.")
        return branch
    
    def validate_items(self, items):
        if not items or len(items) == 0:
            raise serializers.ValidationError("Debe incluir al menos un producto en la venta.")
        return items

    @transaction.atomic
    def create(self, validated_data):
        request = self.context['request']
        branch = validated_data['branch_id']
        items_data = validated_data.pop('items')
        
        total_sale = 0
        
        # 1. Crear el registro de Venta (Sale) con total=0 inicialmente
        sale = Sale.objects.create(
            branch=branch,
            user=request.user,
            payment_method=validated_data['payment_method'],
            total=0  # Se actualizará después de calcular los items
        )

        inventory_updates = {} # Para hacer una sola consulta de actualización de stock

        # 2. Procesar ítems, calcular total y descontar stock
        for item_data in items_data:
            product = item_data['product_id']
            quantity = item_data['quantity']
            
            # El precio de venta lo tomamos del producto (vendedor no puede cambiarlo)
            price_at_sale = product.price 
            subtotal = price_at_sale * quantity
            total_sale += subtotal
            
            # 2a. Descontar Stock: Buscar el ítem de Inventario
            try:
                inventory_item = Inventory.objects.get(branch=branch, product=product)
            except Inventory.DoesNotExist:
                raise serializers.ValidationError(f"Producto {product.name} no encontrado en el inventario de la sucursal.")
            
            if inventory_item.stock < quantity:
                 raise serializers.ValidationError(f"Stock insuficiente ({inventory_item.stock}) para {product.name}.")
                 
            # 2b. Registrar el SaleItem
            SaleItem.objects.create(
                sale=sale,
                product=product,
                quantity=quantity,
                price=price_at_sale # Precio al momento de la venta
            )
            
            # 2c. Preparar la actualización de stock
            inventory_updates[inventory_item] = quantity

        # 3. Aplicar descuentos de stock y calcular total
        for item, quantity_to_subtract in inventory_updates.items():
            item.stock -= quantity_to_subtract
            item.save() # Se puede optimizar con F() expressions, pero save() es más legible.
        
        sale.total = total_sale
        sale.save()
        
        return sale
        

# Serializer para E-commerce (Checkout)
class OrderCreateSerializer(serializers.ModelSerializer):
    # Aquí se simula la data que vendría del Carrito (CartItem)
    items = SaleItemCreateSerializer(many=True, write_only=True) # Reutilizamos el item serializer
    
    class Meta:
        model = Order
        fields = ('id', 'cliente_final_name', 'cliente_final_email', 'items')
        read_only_fields = ('company', 'total', 'status', 'user') # Total y Status se calculan

    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop('items')
        
        # 1. Crear la Orden (Order)
        # Asumimos que la compañía del E-commerce se obtiene del dominio o de un parámetro
        # Por ahora, la obtenemos de la compañía del usuario (Super Admin o Admin Cliente)
        # En un sistema real, el e-commerce sabría su propio tenant_id.
        company_id = self.context['request'].user.company
        
        order = Order.objects.create(
            company=company_id,
            user=self.context['request'].user if self.context['request'].user.is_authenticated else None,
            **validated_data
        )

        # La lógica de stock y total es similar a la venta POS
        total_order = 0
        
        # ... (La lógica de descuento de stock es similar a SaleCreateSerializer, 
        # asumiendo que el e-commerce está vinculado a un inventario/sucursal por defecto)
        
        # Por simplicidad de la guía, aquí solo registramos los ítems:
        for item_data in items_data:
            product = item_data['product_id']
            quantity = item_data['quantity']
            
            price_at_order = product.price 
            total_order += price_at_order * quantity
            
            OrderItem.objects.create(
                order=order,
                product=product,
                quantity=quantity,
                price=price_at_order
            )
        
        order.total = total_order
        order.save()
        
        return order


# 5. Serializers de Sistema de Tickets
# -----------------------------------------------------

class DevelopmentTeamSerializer(serializers.ModelSerializer):
    tickets_count = serializers.SerializerMethodField()
    
    class Meta:
        model = DevelopmentTeam
        fields = ('id', 'name', 'specialty', 'is_active', 'created_at', 'tickets_count')
        read_only_fields = ('created_at',)
    
    def get_tickets_count(self, obj):
        return obj.tickets.exclude(status=SupportTicket.STATUS_DELIVERED).count()


class TicketCommentSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source='author.username', read_only=True)
    author_role = serializers.CharField(source='author.role', read_only=True)
    
    class Meta:
        model = TicketComment
        fields = ('id', 'ticket', 'author', 'author_name', 'author_role', 'message', 'is_internal', 'created_at')
        read_only_fields = ('author', 'created_at')
    
    def create(self, validated_data):
        validated_data['author'] = self.context['request'].user
        return super().create(validated_data)


class SupportTicketListSerializer(serializers.ModelSerializer):
    """Serializer para listar tickets (vista resumida)."""
    company_name = serializers.CharField(source='company.name', read_only=True)
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)
    assigned_team_name = serializers.CharField(source='assigned_team.name', read_only=True)
    assigned_to_name = serializers.CharField(source='assigned_to.username', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    type_display = serializers.CharField(source='get_ticket_type_display', read_only=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    comments_count = serializers.SerializerMethodField()
    
    class Meta:
        model = SupportTicket
        fields = (
            'id', 'title', 'ticket_type', 'type_display', 'status', 'status_display',
            'priority', 'priority_display', 'company', 'company_name',
            'created_by', 'created_by_name', 'assigned_team', 'assigned_team_name',
            'assigned_to', 'assigned_to_name', 'created_at', 'updated_at', 'comments_count'
        )
    
    def get_comments_count(self, obj):
        user = self.context['request'].user
        # Si es cliente, solo contar comentarios públicos
        if user.role == 'admin_cliente':
            return obj.comments.filter(is_internal=False).count()
        return obj.comments.count()


class SupportTicketDetailSerializer(serializers.ModelSerializer):
    """Serializer para ver detalle completo del ticket."""
    company_name = serializers.CharField(source='company.name', read_only=True)
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)
    assigned_team_name = serializers.CharField(source='assigned_team.name', read_only=True)
    assigned_to_name = serializers.CharField(source='assigned_to.username', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    type_display = serializers.CharField(source='get_ticket_type_display', read_only=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    comments = serializers.SerializerMethodField()
    
    class Meta:
        model = SupportTicket
        fields = (
            'id', 'title', 'description', 'attachment', 'ticket_type', 'type_display',
            'status', 'status_display', 'priority', 'priority_display',
            'company', 'company_name', 'created_by', 'created_by_name',
            'assigned_team', 'assigned_team_name', 'assigned_to', 'assigned_to_name',
            'estimated_hours', 'deadline', 'created_at', 'updated_at', 'completed_at',
            'comments'
        )
    
    def get_comments(self, obj):
        user = self.context['request'].user
        # Si es cliente, solo mostrar comentarios públicos
        if user.role == 'admin_cliente':
            comments = obj.comments.filter(is_internal=False)
        else:
            comments = obj.comments.all()
        return TicketCommentSerializer(comments, many=True, context=self.context).data


class SupportTicketCreateSerializer(serializers.ModelSerializer):
    """Serializer para que el cliente cree tickets (campos limitados)."""
    
    class Meta:
        model = SupportTicket
        fields = ('id', 'ticket_type', 'title', 'description', 'attachment')
    
    def create(self, validated_data):
        user = self.context['request'].user
        validated_data['created_by'] = user
        validated_data['company'] = user.company
        return super().create(validated_data)


class SupportTicketUpdateSerializer(serializers.ModelSerializer):
    """Serializer para que super_admin actualice tickets (gestión)."""
    
    class Meta:
        model = SupportTicket
        fields = (
            'status', 'priority', 'assigned_team', 'assigned_to',
            'estimated_hours', 'deadline'
        )