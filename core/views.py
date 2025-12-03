from django.shortcuts import render, redirect
from rest_framework import viewsets, status, mixins
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db import transaction
from django.db.models import Sum, F, Count, Q
from django.shortcuts import get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from users.models import User
from .models import (
    Company, Subscription, Branch, Supplier, Product, Inventory, 
    Sale, SaleItem, Order, OrderItem,
    DevelopmentTeam, SupportTicket, TicketComment
)
# Asegúrate de que estos modelos de ventas estén importados arriba, si no, el próximo paso fallará.

from .serializers import (
    CompanySerializer, 
    SubscriptionSerializer, 
    BranchSerializer, 
    SupplierSerializer, 
    ProductSerializer, 
    InventorySerializer,
    PurchaseCreateSerializer,
    DevelopmentTeamSerializer,
    SupportTicketListSerializer,
    SupportTicketDetailSerializer,
    SupportTicketCreateSerializer,
    SupportTicketUpdateSerializer,
    TicketCommentSerializer,
    CustomAttributeSerializer,
    ProductAttributeValueSerializer,
)
from .models import CustomAttribute, ProductAttributeValue
from permissions.base_permissions import (
    IsSuperAdmin, 
    IsAdminCliente, 
    IsAdminClienteOrSuperAdmin,
    IsAdminClienteOrGerente
)
from permissions.object_permissions import IsOwnerOfTenant # Para asegurar pertenencia al tenant

# --- A. Gestión de Tenant (Company) ---

class CompanyViewSet(viewsets.ModelViewSet):
    """
    Gestión de Empresas/Tenants.
    Funcionalidad principal para Super Admin (TemucoSoft).
    Endpoint: /api/companies/
    """
    queryset = Company.objects.all().order_by('name')
    serializer_class = CompanySerializer

    def get_permissions(self):
        """Define permisos según la acción (CRUD)."""
        if self.action in ['create', 'destroy', 'update', 'partial_update', 'subscribe']:
            permission_classes = [IsSuperAdmin] # [cite: 129, 130]
        elif self.action in ['list', 'retrieve']:
            permission_classes = [IsAuthenticated] 
        else:
            permission_classes = [IsAuthenticated]
        
        # Corrección: Usa el formato permission() para instanciar la clase si no lo haces en la lista
        return [permission() for permission in permission_classes]

    def get_queryset(self):
        """Filtra el queryset para que Admin Cliente solo vea su compañía."""
        user = self.request.user
        
        # Super Admin ve todas las compañías
        if user.role == 'super_admin':
            return Company.objects.all().order_by('name')
        
        # Admin Cliente solo ve su propia compañía
        if user.role == 'admin_cliente' and user.company:
            return Company.objects.filter(pk=user.company.pk)
        
        return Company.objects.none()

    # [cite_start]POST /api/companies/{id}/subscribe/ - Activar plan [cite: 130]
    @action(detail=True, methods=['post'], url_path='subscribe')
    def subscribe(self, request, pk=None):
        company = self.get_object()
        plan_name = request.data.get('plan_name')
        start_date = request.data.get('start_date')
        end_date = request.data.get('end_date')

        if not all([plan_name, start_date, end_date]):
            return Response({"error": "Faltan plan_name, start_date o end_date."}, status=status.HTTP_400_BAD_REQUEST)
        
        # Crea o actualiza la suscripción (ejemplo simplificado)
        subscription, created = Subscription.objects.update_or_create(
            company=company,
            defaults={
                'plan_name': plan_name,
                'start_date': start_date,
                'end_date': end_date,
                'active': True
            }
        )
        serializer = SubscriptionSerializer(subscription)
        return Response(serializer.data, status=status.HTTP_200_OK)


# --- B. Gestión de Suscripciones (Subscription) ---

class SubscriptionViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Vista de sólo lectura para que Admin Cliente o Super Admin vean el plan activo.
    Endpoint: /api/subscriptions/
    """
    queryset = Subscription.objects.all()
    serializer_class = SubscriptionSerializer
    
    def get_permissions(self):
        # Corrección: Usa el formato permission() para instanciar la clase
        return [permission() for permission in [IsAuthenticated, IsAdminClienteOrSuperAdmin]]

    def get_queryset(self):
        """Filtra para que Admin Cliente solo vea su propia suscripción."""
        user = self.request.user
        
        # Super Admin ve todas las suscripciones
        if user.role == 'super_admin':
            return Subscription.objects.all().order_by('company__name')
        
        # Admin Cliente solo ve la suscripción de su compañía
        if user.role == 'admin_cliente' and user.company:
            return Subscription.objects.filter(company=user.company).select_related('company')
        
        return Subscription.objects.none()


# --- C. Vistas de Productos, Sucursales y Proveedores ---

class ProductViewSet(viewsets.ModelViewSet):
    """Gestión de Productos."""
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    
    def get_permissions(self):
        from permissions.base_permissions import CanAccessPOSData
        # Lectura: vendedor, gerente, admin | Escritura: gerente, admin
        if self.action in ['list', 'retrieve']:
            permission_classes = [IsAuthenticated, CanAccessPOSData]
        else:
            permission_classes = [IsAuthenticated, IsAdminClienteOrGerente]
        return [permission() for permission in permission_classes]

    def perform_create(self, serializer):
        # Asignar automáticamente la compañía del usuario autenticado (tenant)
        serializer.save(company=self.request.user.company)
        
    def get_queryset(self):
        # Filtro: Solo productos de la compañía del usuario (para roles internos)
        user = self.request.user
        if user.role == 'super_admin':
            return Product.objects.all()
        if user.company:
            return Product.objects.filter(company=user.company)
        return Product.objects.none()
    
    @action(detail=True, methods=['post'], url_path='set-attributes')
    def set_attributes(self, request, pk=None):
        """
        Endpoint para guardar/actualizar atributos personalizados de un producto.
        POST /api/products/{id}/set-attributes/
        Body: { "attributes": [{"attribute_id": 1, "value": "42 cm"}, ...] }
        """
        product = self.get_object()
        attributes_data = request.data.get('attributes', [])
        
        for attr_data in attributes_data:
            attr_id = attr_data.get('attribute_id')
            value = attr_data.get('value', '')
            
            try:
                attribute = CustomAttribute.objects.get(
                    id=attr_id, 
                    company=request.user.company,
                    is_active=True
                )
                ProductAttributeValue.objects.update_or_create(
                    product=product,
                    attribute=attribute,
                    defaults={'value': value}
                )
            except CustomAttribute.DoesNotExist:
                continue
        
        # Retornar producto actualizado
        serializer = self.get_serializer(product)
        return Response(serializer.data)


class CustomAttributeViewSet(viewsets.ModelViewSet):
    """
    Gestión de Atributos Personalizados por Empresa.
    Permite al admin_cliente crear campos personalizados para sus productos.
    """
    queryset = CustomAttribute.objects.all()
    serializer_class = CustomAttributeSerializer
    permission_classes = [IsAuthenticated, IsAdminClienteOrGerente]
    
    def get_queryset(self):
        user = self.request.user
        if user.role == 'super_admin':
            return CustomAttribute.objects.all()
        if user.company:
            return CustomAttribute.objects.filter(company=user.company, is_active=True)
        return CustomAttribute.objects.none()
    
    def perform_create(self, serializer):
        serializer.save(company=self.request.user.company)


class BranchViewSet(viewsets.ModelViewSet):
    """Gestión de Sucursales."""
    queryset = Branch.objects.all()
    serializer_class = BranchSerializer
    # [cite_start]Permiso: Admin Cliente [cite: 143]
    permission_classes = [IsAuthenticated, IsAdminClienteOrSuperAdmin, IsOwnerOfTenant]

    def perform_create(self, serializer):
        if self.request.user.role == 'super_admin':
            # Para facilitar pruebas, si es super admin asignamos la primera compañía
            # Ojo: En producción esto no debería ser así.
            first_company = Company.objects.first()
            if first_company:
                serializer.save(company=first_company)
            else:
                serializer.save() # Fallará si no hay company
        else:
            serializer.save(company=self.request.user.company)
        
    def get_queryset(self):
        user = self.request.user
        if user.role == 'super_admin':
            return Branch.objects.all()
        if user.company:
            return Branch.objects.filter(company=user.company)
        return Branch.objects.none()
        
        
class SupplierViewSet(viewsets.ModelViewSet):
    """Gestión de Proveedores."""
    queryset = Supplier.objects.all()
    serializer_class = SupplierSerializer
    # [cite_start]Permiso: Admin Cliente/Gerente [cite: 154]
    permission_classes = [IsAuthenticated, IsAdminClienteOrGerente, IsOwnerOfTenant]

    def perform_create(self, serializer):
        serializer.save(company=self.request.user.company)
        
    def get_queryset(self):
        user = self.request.user
        if user.company:
            return Supplier.objects.filter(company=user.company)
        return Supplier.objects.none()


# --- D. Gestión de Inventario (Inventory) ---

class InventoryViewSet(viewsets.GenericViewSet, mixins.ListModelMixin, mixins.CreateModelMixin):
    """
    Gestión y consulta del Inventario.
    Permite listar inventario, crear registros iniciales y realizar ajustes manuales.
    [cite_start]Endpoints: GET /api/inventory/?branch=... y POST /api/inventory/adjust/ [cite: 148, 149]
    """
    queryset = Inventory.objects.all()
    serializer_class = InventorySerializer
    
    def get_permissions(self):
        from permissions.base_permissions import CanAccessPOSData
        # Lectura: vendedor, gerente, admin | Escritura: gerente, admin
        if self.action == 'list':
            permission_classes = [IsAuthenticated, CanAccessPOSData]
        else:
            permission_classes = [IsAuthenticated, IsAdminClienteOrGerente]
        return [permission() for permission in permission_classes]
    
    def create(self, request, *args, **kwargs):
        # Verificar si ya existe el inventario para evitar duplicados
        branch_id = request.data.get('branch')
        product_id = request.data.get('product')
        
        if Inventory.objects.filter(branch_id=branch_id, product_id=product_id).exists():
            return Response(
                {"error": "Este producto ya está registrado en esta sucursal."},
                status=status.HTTP_400_BAD_REQUEST
            )
            
        return super().create(request, *args, **kwargs)

    def get_queryset(self):
        user = self.request.user
        branch_id = self.request.query_params.get('branch')
        
        # Filtro por compañía del usuario (tenant)
        if user.company:
            queryset = Inventory.objects.filter(branch__company=user.company)
            
            # Filtro opcional por sucursal
            if branch_id:
                queryset = queryset.filter(branch__id=branch_id)
                
            return queryset.select_related('product', 'branch')
            
        return Inventory.objects.none()

    # [cite_start]POST /api/inventory/adjust/ - Ingreso/salida manual [cite: 149]
    @action(detail=False, methods=['post'], url_path='adjust')
    @transaction.atomic # Asegura que si falla un ajuste, se deshaga todo.
    def adjust_inventory(self, request):
        branch_id = request.data.get('branch_id')
        product_id = request.data.get('product_id')
        adjustment = request.data.get('adjustment') # Puede ser positivo (ingreso) o negativo (salida)

        if not all([branch_id, product_id, adjustment is not None]):
            return Response({"error": "Faltan branch_id, product_id o adjustment."}, status=status.HTTP_400_BAD_REQUEST)

        # 1. Asegurar que el usuario tiene permiso sobre la sucursal/producto
        try:
            # Aseguramos el filtro por compañía del usuario (Seguridad de Tenant)
            inventory_item = get_object_or_404(
                Inventory.objects.select_related('branch'),
                branch_id=branch_id,
                product_id=product_id,
                branch__company=request.user.company 
            )
        except Exception:
             return Response({"error": "Ítem de inventario no encontrado o acceso denegado."}, status=status.HTTP_404_NOT_FOUND)
             
        # La conversión a int puede fallar si el adjustment no es un número.
        try:
            adjustment = int(adjustment)
        except ValueError:
            return Response({"error": "Adjustment debe ser un número entero."}, status=status.HTTP_400_BAD_REQUEST)
            
        new_stock = inventory_item.stock + adjustment
        
        # [cite_start]Validación: stock >= 0 (no permitir stock negativo excepto por ajustes con justificación) [cite: 202]
        if new_stock < 0:
            return Response({"error": f"El ajuste resultaría en stock negativo ({new_stock})."}, status=status.HTTP_400_BAD_REQUEST)
            
        # 3. Aplicar ajuste
        inventory_item.stock = new_stock
        inventory_item.save()

        return Response(InventorySerializer(inventory_item).data, status=status.HTTP_200_OK)


# --- E. Compras (Purchases / Ingreso de Stock) ---

class PurchaseViewSet(viewsets.GenericViewSet, mixins.ListModelMixin):
    """
    Registrar una compra a proveedor e incrementar stock.
    [cite_start]Endpoint: POST /api/purchases/ [cite: 157]
    """
    serializer_class = PurchaseCreateSerializer
    permission_classes = [IsAuthenticated, IsAdminClienteOrGerente] # Admin o Gerente pueden registrar compras

    # [cite_start]POST /api/purchases/registrar compra a proveedor e incrementar stock [cite: 157]
    @transaction.atomic
    def create(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated_data = serializer.validated_data
        
        branch = validated_data['branch_id']
        supplier = validated_data['supplier_id']
        purchase_items = validated_data['items']
        
        # 1. Seguridad: Asegurar que la sucursal y proveedor pertenecen al tenant del usuario
        if branch.company != request.user.company or supplier.company != request.user.company:
            return Response({"error": "Sucursal o proveedor no pertenecen a su empresa."}, status=status.HTTP_403_FORBIDDEN)

        # 2. Procesar ítems e incrementar stock
        for item in purchase_items:
            product = item['product_id']
            quantity = item['quantity']
            
            # 2a. Encontrar o crear el ítem de Inventario (Inventory: relación Branch x Product)
            inventory_item, created = Inventory.objects.get_or_create(
                branch=branch,
                product=product,
                defaults={'stock': 0}
            )
            
            # 2b. Incrementar stock
            inventory_item.stock += quantity
            inventory_item.save()
            
            # 2c. Opcional: Actualizar el costo del producto (costo promedio, etc.)

        return Response({"message": f"Compra registrada con éxito. Stock incrementado en {len(purchase_items)} productos."}, 
                        status=status.HTTP_201_CREATED)
    
# core/views.py (Continuación, después de PurchaseViewSet)

from rest_framework import mixins
from rest_framework.views import APIView
from django.db.models import Sum, F
from datetime import datetime
from permissions.base_permissions import CanPerformPOSSale
from .serializers import SaleSerializer, SaleCreateSerializer, OrderSerializer, OrderCreateSerializer


# --- F. Ventas (POS) ---

class SaleViewSet(viewsets.GenericViewSet, mixins.ListModelMixin, mixins.CreateModelMixin):
    """
    Gestión de Ventas POS y Reportes.
    Endpoints: POST /api/sales/ (Registrar Venta) y GET /api/sales/?branch=&date_from=... (Reportes)
    """
    queryset = Sale.objects.all().order_by('-created_at')
    
    def get_serializer_class(self):
        if self.action == 'create':
            return SaleCreateSerializer
        # Usamos SaleSerializer (con items anidados) para la lectura/reportes
        return SaleSerializer 
        
    def get_permissions(self):
        from permissions.base_permissions import CanViewOwnSales
        # POST /api/sales/ (Crear): Vendedor, Gerente o Admin
        # GET /api/sales/ (Reportes): Vendedor (sus ventas), Gerente o Admin (todas)
        if self.action == 'create':
            permission_classes = [IsAuthenticated, CanPerformPOSSale]
        elif self.action == 'list':
            permission_classes = [IsAuthenticated, CanViewOwnSales]
        else:
            permission_classes = [IsAuthenticated]
        return [permission() for permission in permission_classes]

    def create(self, request, *args, **kwargs):
        """Sobreescribir create para devolver SaleSerializer con los items en la respuesta."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        sale = serializer.save()
        
        # Devolver la venta creada con el SaleSerializer (incluye items)
        response_serializer = SaleSerializer(sale)
        headers = self.get_success_headers(response_serializer.data)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED, headers=headers)

    def get_queryset(self):
        user = self.request.user
        
        if not user.company:
            return Sale.objects.none()
        
        # Vendedor solo ve sus propias ventas, admin/gerente ven todas de su empresa
        if user.role == 'vendedor':
            queryset = Sale.objects.filter(user=user)
        else:
            queryset = Sale.objects.filter(branch__company=user.company)
        
        # Reporte: Filtrado por sucursal y rango de fechas
        branch_id = self.request.query_params.get('branch')
        date_from = self.request.query_params.get('date_from')
        date_to = self.request.query_params.get('date_to')
        
        if branch_id:
            queryset = queryset.filter(branch_id=branch_id)
        if date_from:
            try:
                # Filtrar por fecha de inicio (>=)
                date_from_dt = datetime.strptime(date_from, '%Y-%m-%d')
                queryset = queryset.filter(created_at__gte=date_from_dt)
            except ValueError:
                pass # Manejo de error de formato de fecha
        if date_to:
            try:
                # Filtrar por fecha de fin (<=)
                date_to_dt = datetime.strptime(date_to, '%Y-%m-%d')
                # Añadir 23:59:59 para incluir todo el día
                queryset = queryset.filter(created_at__lte=date_to_dt.replace(hour=23, minute=59, second=59)) 
            except ValueError:
                pass
                
        return queryset.select_related('branch', 'user').prefetch_related('items')
        
    # El método create() usa SaleCreateSerializer, que maneja la lógica de descuento de stock en su create().

# --- G. E-commerce (Cart y Order) ---

class OrderViewSet(viewsets.GenericViewSet, mixins.CreateModelMixin):
    """
    Gestión de Órdenes de E-commerce (Checkout).
    Endpoint: POST /api/cart/checkout/ (Convertir carrito en orden)
    """
    queryset = Order.objects.all()
    
    def get_serializer_class(self):
        if self.action == 'checkout':
            return OrderCreateSerializer
        return OrderSerializer

    # POST /api/cart/checkout/ - Convertir carro en Order y vaciar stock
    # Note: La evaluación pide POST /api/cart/checkout/, lo mapeamos con @action en el router.
    @action(detail=False, methods=['post'], url_path='checkout')
    def checkout(self, request):
        # 1. Creación de Orden y Descuento de Stock (gestionado por OrderCreateSerializer)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = serializer.save()
        
        # 2. Respuesta
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


# --- H. Reportes (API) ---

class ReporteStockAPIView(APIView):
    """
    GET /api/reports/stock/ - Reporte de stock por sucursal.
    """
    permission_classes = [IsAuthenticated, IsAdminClienteOrGerente]
    
    def get(self, request):
        user = request.user
        
        if not user.company:
            return Response({"error": "Usuario sin compañía asignada."}, status=status.HTTP_403_FORBIDDEN)

        # 1. Filtrar inventario de la compañía
        stock_query = Inventory.objects.filter(branch__company=user.company)
        
        # 2. Agrupar por sucursal y sumar stock
        report_data = stock_query.values(
            'branch__name', 
            'product__name', 
            'stock'
        ).annotate(
             branch_name=F('branch__name'),
             product_name=F('product__name'),
        ).order_by('branch__name', 'product__name')
        
        # 3. Formatear la salida para la respuesta
        results = {}
        for item in report_data:
            branch_name = item['branch__name']
            if branch_name not in results:
                results[branch_name] = []
            results[branch_name].append({
                'product': item['product__name'],
                'stock': item['stock']
            })

        return Response(results, status=status.HTTP_200_OK)


class ReporteSalesOverviewAPIView(APIView):
    """
    GET /api/reports/sales-overview/ - Resumen de ventas agregadas.
    Parámetros: ?period=month|quarter|year (default: month)
    """
    permission_classes = [IsAuthenticated, IsAdminClienteOrSuperAdmin]
    
    def get(self, request):
        user = request.user
        
        # Super admin puede ver todas las ventas, otros solo su compañía
        if user.role == User.ROLE_SUPER_ADMIN:
            company_filter = {}  # Sin filtro de compañía
        elif user.company:
            company_filter = {'branch__company': user.company}
        else:
            return Response({"error": "Usuario sin compañía asignada."}, status=status.HTTP_403_FORBIDDEN)

        # Determinar período
        period = request.query_params.get('period', 'month')
        today = timezone.now().date()
        
        if period == 'year':
            date_from = today.replace(month=1, day=1)
        elif period == 'quarter':
            quarter_month = ((today.month - 1) // 3) * 3 + 1
            date_from = today.replace(month=quarter_month, day=1)
        else:  # month
            date_from = today.replace(day=1)

        # Ventas del período
        sales = Sale.objects.filter(
            created_at__date__gte=date_from,
            **company_filter
        )

        # 1. Venta Total
        total_sales = sales.aggregate(total=Sum('total'))['total'] or 0

        # 2. Número de transacciones
        total_transactions = sales.count()

        # 3. Margen de Ganancia Bruta (Ventas - Costo)
        sale_items = SaleItem.objects.filter(sale__in=sales)
        total_cost = 0
        for item in sale_items.select_related('product'):
            total_cost += item.product.cost * item.quantity
        gross_margin = float(total_sales) - float(total_cost)

        # 4. Ventas por Sucursal
        sales_by_branch = sales.values('branch__name').annotate(
            total=Sum('total'),
            transactions=Count('id')
        ).order_by('-total')

        # 5. Top 5 Productos más vendidos
        top_products = sale_items.values('product__name').annotate(
            quantity_sold=Sum('quantity'),
            revenue=Sum(F('quantity') * F('price'))
        ).order_by('-quantity_sold')[:5]

        # 6. Flop 5 Productos menos vendidos (que tienen al menos 1 venta)
        flop_products = sale_items.values('product__name').annotate(
            quantity_sold=Sum('quantity'),
            revenue=Sum(F('quantity') * F('price'))
        ).order_by('quantity_sold')[:5]

        # 7. Ventas por método de pago
        sales_by_payment = sales.values('payment_method').annotate(
            total=Sum('total'),
            count=Count('id')
        )

        return Response({
            'period': period,
            'date_from': date_from.isoformat(),
            'date_to': today.isoformat(),
            'total_sales': float(total_sales),
            'total_transactions': total_transactions,
            'total_cost': float(total_cost),
            'gross_margin': gross_margin,
            'margin_percentage': round((gross_margin / float(total_sales) * 100), 2) if total_sales > 0 else 0,
            'sales_by_branch': list(sales_by_branch),
            'top_products': list(top_products),
            'flop_products': list(flop_products),
            'sales_by_payment': list(sales_by_payment),
            'average_ticket': round(float(total_sales) / total_transactions, 2) if total_transactions > 0 else 0
        }, status=status.HTTP_200_OK)


class ReporteInventoryHealthAPIView(APIView):
    """
    GET /api/reports/inventory-health/ - Salud del inventario y stock crítico.
    """
    permission_classes = [IsAuthenticated, IsAdminClienteOrSuperAdmin]
    
    def get(self, request):
        user = request.user
        
        # Super admin puede ver todo el inventario, otros solo su compañía
        if user.role == User.ROLE_SUPER_ADMIN:
            inventory = Inventory.objects.all().select_related('product', 'branch')
        elif user.company:
            inventory = Inventory.objects.filter(
                branch__company=user.company
            ).select_related('product', 'branch')
        else:
            return Response({"error": "Usuario sin compañía asignada."}, status=status.HTTP_403_FORBIDDEN)

        # 1. Valor Total del Inventario (Stock * Costo)
        total_inventory_value = 0
        total_inventory_retail = 0  # Valor a precio de venta
        
        # 2. Productos con Stock Bajo (stock <= reorder_point)
        low_stock_items = []
        
        # 3. Productos sin stock
        out_of_stock_items = []
        
        for item in inventory:
            item_cost_value = item.stock * float(item.product.cost)
            item_retail_value = item.stock * float(item.product.price)
            total_inventory_value += item_cost_value
            total_inventory_retail += item_retail_value
            
            if item.stock == 0:
                out_of_stock_items.append({
                    'product': item.product.name,
                    'branch': item.branch.name,
                    'stock': item.stock,
                    'reorder_point': item.reorder_point
                })
            elif item.stock <= item.reorder_point:
                low_stock_items.append({
                    'product': item.product.name,
                    'branch': item.branch.name,
                    'stock': item.stock,
                    'reorder_point': item.reorder_point,
                    'units_needed': item.reorder_point - item.stock + 10  # Sugerir comprar hasta reorder + 10
                })

        # 4. Stock por categoría
        stock_by_category = inventory.values('product__category').annotate(
            total_stock=Sum('stock'),
            total_value=Sum(F('stock') * F('product__cost'))
        ).order_by('-total_value')

        # 5. Stock por sucursal
        stock_by_branch = inventory.values('branch__name').annotate(
            total_stock=Sum('stock'),
            total_value=Sum(F('stock') * F('product__cost')),
            products_count=Count('product', distinct=True)
        ).order_by('branch__name')

        return Response({
            'total_inventory_value': round(total_inventory_value, 2),
            'total_inventory_retail': round(total_inventory_retail, 2),
            'potential_profit': round(total_inventory_retail - total_inventory_value, 2),
            'low_stock_count': len(low_stock_items),
            'low_stock_items': low_stock_items,
            'out_of_stock_count': len(out_of_stock_items),
            'out_of_stock_items': out_of_stock_items,
            'stock_by_category': list(stock_by_category),
            'stock_by_branch': list(stock_by_branch)
        }, status=status.HTTP_200_OK)

# --- Vistas de Frontend (Templates) ---

def login_view(request):
    # Si el usuario ya está autenticado y llega al login, hacer logout primero
    if request.user.is_authenticated and request.method == 'GET':
        logout(request)
    
    if request.method == 'POST':
        # La autenticación real se hace via API en el JS, pero aquí hacemos login de sesión
        # para que funcionen los templates.
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            # Redirigir clientes finales a la tienda, otros al dashboard
            if user.role == 'cliente_final':
                return redirect('tienda_demo')
            return redirect('dashboard')
        else:
            messages.error(request, 'Credenciales inválidas')
    
    return render(request, 'login.html')

def logout_view(request):
    logout(request)
    return redirect('login')

@login_required
def dashboard_view(request):
    user = request.user
    # Clientes finales van directo a la tienda
    if user.role == 'cliente_final':
        return redirect('tienda_demo')
    
    if user.role == User.ROLE_ADMIN_CLIENTE or user.role == User.ROLE_SUPER_ADMIN:
        return render(request, 'dashboard_admin.html')
    elif user.role == User.ROLE_GERENTE:
        return render(request, 'dashboard_gerente.html')
    elif user.role == User.ROLE_VENDEDOR:
        return render(request, 'dashboard_vendedor.html')
    else:
        # Sin rol definido
        return render(request, 'base.html')

@login_required
def users_list_view(request):
    # Solo permitir acceso a admins
    if request.user.role not in [User.ROLE_SUPER_ADMIN, User.ROLE_ADMIN_CLIENTE]:
        return redirect('dashboard')
    return render(request, 'users_list.html')

@login_required
def inventory_view(request):
    # Permitir acceso a Gerente, Admin Cliente y Super Admin
    allowed_roles = [User.ROLE_GERENTE, User.ROLE_ADMIN_CLIENTE, User.ROLE_SUPER_ADMIN]
    if request.user.role not in allowed_roles:
        return redirect('dashboard')
    return render(request, 'inventory_list.html')

@login_required
def sales_report_view(request):
    # Permitir acceso a Gerente, Admin Cliente y Super Admin
    allowed_roles = [User.ROLE_GERENTE, User.ROLE_ADMIN_CLIENTE, User.ROLE_SUPER_ADMIN]
    if request.user.role not in allowed_roles:
        return redirect('dashboard')
    return render(request, 'sales_report.html')

@login_required
def pos_view(request):
    # Permitir acceso a Vendedor, Gerente, Admin Cliente y Super Admin
    allowed_roles = [User.ROLE_VENDEDOR, User.ROLE_GERENTE, User.ROLE_ADMIN_CLIENTE, User.ROLE_SUPER_ADMIN]
    if request.user.role not in allowed_roles:
        return redirect('dashboard')
    return render(request, 'pos.html')

@login_required
def products_list_view(request):
    # Permitir acceso a Gerente, Admin Cliente y Super Admin
    allowed_roles = [User.ROLE_GERENTE, User.ROLE_ADMIN_CLIENTE, User.ROLE_SUPER_ADMIN]
    if request.user.role not in allowed_roles:
        return redirect('dashboard')
    return render(request, 'products_list.html')

@login_required
def branches_list_view(request):
    # Permitir acceso a Admin Cliente y Super Admin (Gerente no gestiona sucursales)
    allowed_roles = [User.ROLE_ADMIN_CLIENTE, User.ROLE_SUPER_ADMIN]
    if request.user.role not in allowed_roles:
        return redirect('dashboard')
    return render(request, 'branches_list.html')

@login_required
def companies_list_view(request):
    # Solo Super Admin
    if request.user.role != User.ROLE_SUPER_ADMIN:
        return redirect('dashboard')
    return render(request, 'companies_list.html')

@login_required
def reports_global_view(request):
    # Solo Admin Cliente y Super Admin
    allowed_roles = [User.ROLE_ADMIN_CLIENTE, User.ROLE_SUPER_ADMIN]
    if request.user.role not in allowed_roles:
        return redirect('dashboard')
    return render(request, 'reports_global.html')


# --- Sistema de Tickets de Soporte ---

class DevelopmentTeamViewSet(viewsets.ModelViewSet):
    """
    ViewSet para gestionar equipos de desarrollo.
    Solo super_admin puede CRUD de equipos.
    """
    queryset = DevelopmentTeam.objects.all()
    serializer_class = DevelopmentTeamSerializer
    permission_classes = [IsAuthenticated, IsSuperAdmin]
    
    def get_queryset(self):
        queryset = DevelopmentTeam.objects.all()
        if self.request.query_params.get('active_only'):
            queryset = queryset.filter(is_active=True)
        return queryset


class SupportTicketViewSet(viewsets.ModelViewSet):
    """
    ViewSet para gestionar tickets de soporte.
    - admin_cliente: Crea tickets, ve solo los suyos
    - super_admin: Ve todos, asigna equipos, cambia estados
    - desarrollador: Ve los asignados a él
    """
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        
        if user.role == User.ROLE_SUPER_ADMIN:
            # Super admin ve todos los tickets
            return SupportTicket.objects.all()
        elif user.role == User.ROLE_ADMIN_CLIENTE:
            # Admin cliente ve solo los de su empresa
            return SupportTicket.objects.filter(company=user.company)
        elif user.role == 'desarrollador':
            # Desarrollador ve los asignados a él
            return SupportTicket.objects.filter(assigned_to=user)
        else:
            return SupportTicket.objects.none()
    
    def get_serializer_class(self):
        if self.action == 'create':
            return SupportTicketCreateSerializer
        elif self.action in ['update', 'partial_update']:
            # Solo super_admin puede actualizar campos de gestión
            if self.request.user.role == User.ROLE_SUPER_ADMIN:
                return SupportTicketUpdateSerializer
            return SupportTicketCreateSerializer  # Cliente solo puede editar título/descripción
        elif self.action == 'retrieve':
            return SupportTicketDetailSerializer
        return SupportTicketListSerializer
    
    def perform_create(self, serializer):
        # El serializer ya asigna company y created_by
        serializer.save()
    
    @action(detail=True, methods=['post'])
    def add_comment(self, request, pk=None):
        """Agregar comentario a un ticket."""
        ticket = self.get_object()
        serializer = TicketCommentSerializer(data={
            'ticket': ticket.id,
            'message': request.data.get('message'),
            'is_internal': request.data.get('is_internal', False)
        }, context={'request': request})
        
        # Solo super_admin y desarrolladores pueden hacer comentarios internos
        if request.data.get('is_internal') and request.user.role == 'admin_cliente':
            return Response(
                {'error': 'No puede crear comentarios internos'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'])
    def change_status(self, request, pk=None):
        """Cambiar estado del ticket (solo super_admin)."""
        if request.user.role != User.ROLE_SUPER_ADMIN:
            return Response(
                {'error': 'Solo administradores pueden cambiar el estado'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        ticket = self.get_object()
        new_status = request.data.get('status')
        
        if new_status not in dict(SupportTicket.STATUS_CHOICES):
            return Response(
                {'error': 'Estado inválido'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        ticket.status = new_status
        ticket.save()
        
        return Response({
            'message': f'Estado actualizado a {ticket.get_status_display()}',
            'status': ticket.status
        })
    
    @action(detail=True, methods=['post'])
    def assign(self, request, pk=None):
        """Asignar equipo y/o desarrollador (solo super_admin)."""
        if request.user.role != User.ROLE_SUPER_ADMIN:
            return Response(
                {'error': 'Solo administradores pueden asignar tickets'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        ticket = self.get_object()
        team_id = request.data.get('team_id')
        dev_id = request.data.get('developer_id')
        
        if team_id:
            ticket.assigned_team_id = team_id
        if dev_id:
            ticket.assigned_to_id = dev_id
        
        # Cambiar estado a asignado si estaba en nuevo o revisión
        if ticket.status in [SupportTicket.STATUS_NEW, SupportTicket.STATUS_REVIEWING]:
            ticket.status = SupportTicket.STATUS_ASSIGNED
        
        ticket.save()
        
        return Response({
            'message': 'Ticket asignado correctamente',
            'assigned_team': ticket.assigned_team.name if ticket.assigned_team else None,
            'assigned_to': ticket.assigned_to.username if ticket.assigned_to else None
        })


class TicketCommentViewSet(viewsets.ModelViewSet):
    """ViewSet para comentarios de tickets."""
    serializer_class = TicketCommentSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        ticket_id = self.request.query_params.get('ticket')
        
        queryset = TicketComment.objects.all()
        
        if ticket_id:
            queryset = queryset.filter(ticket_id=ticket_id)
        
        # Clientes solo ven comentarios públicos
        if user.role == 'admin_cliente':
            queryset = queryset.filter(is_internal=False)
        
        return queryset


# --- Vistas de Templates para Tickets ---

@login_required
def tickets_list_view(request):
    """Vista de lista de tickets."""
    allowed_roles = [User.ROLE_ADMIN_CLIENTE, User.ROLE_SUPER_ADMIN, 'desarrollador']
    if request.user.role not in allowed_roles:
        return redirect('dashboard')
    return render(request, 'tickets_list.html')

@login_required
def ticket_detail_view(request, ticket_id):
    """Vista de detalle de ticket."""
    allowed_roles = [User.ROLE_ADMIN_CLIENTE, User.ROLE_SUPER_ADMIN, 'desarrollador']
    if request.user.role not in allowed_roles:
        return redirect('dashboard')
    return render(request, 'ticket_detail.html', {'ticket_id': ticket_id})

@login_required
def ticket_create_view(request):
    """Vista para crear ticket (solo admin_cliente)."""
    if request.user.role != User.ROLE_ADMIN_CLIENTE:
        return redirect('dashboard')
    return render(request, 'ticket_create.html')

@login_required
def teams_list_view(request):
    """Vista de gestión de equipos (solo super_admin)."""
    if request.user.role != User.ROLE_SUPER_ADMIN:
        return redirect('dashboard')
    return render(request, 'teams_list.html')


# --- Registro de Clientes y Tienda Web ---

import uuid

def generate_web_client_rut():
    """Genera un identificador único para clientes web (no es un RUT real)."""
    # Formato: WEB-XXXXXXXX (8 caracteres únicos)
    unique_id = uuid.uuid4().hex[:8].upper()
    return f"WEB-{unique_id}"

def register_demo_view(request):
    """Vista de registro para clientes que quieren acceder a la tienda web de Temuco Boutique."""
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        password_confirm = request.POST.get('password_confirm', '')
        
        errors = []
        
        # Validaciones
        if not username or len(username) < 3:
            errors.append('El nombre de usuario debe tener al menos 3 caracteres')
        if not email or '@' not in email:
            errors.append('Ingresa un email válido')
        if not password or len(password) < 6:
            errors.append('La contraseña debe tener al menos 6 caracteres')
        if password != password_confirm:
            errors.append('Las contraseñas no coinciden')
        if User.objects.filter(username=username).exists():
            errors.append('Este nombre de usuario ya está en uso')
        if User.objects.filter(email=email).exists():
            errors.append('Este email ya está registrado')
        
        if errors:
            return render(request, 'register_demo.html', {'errors': errors, 'username': username, 'email': email})
        
        # Obtener la empresa Temuco Boutique (debe existir)
        try:
            company = Company.objects.get(name='Temuco Boutique')
        except Company.DoesNotExist:
            errors.append('Error de configuración: No se encontró la empresa.')
            return render(request, 'register_demo.html', {'errors': errors})
        
        # Obtener la primera sucursal de la empresa
        branch = Branch.objects.filter(company=company).first()
        if not branch:
            errors.append('Error de configuración: No hay sucursales disponibles.')
            return render(request, 'register_demo.html', {'errors': errors})
        
        # Generar un identificador único para el cliente web
        web_rut = generate_web_client_rut()
        
        # Crear usuario con rol cliente_final (solo puede ver la tienda web)
        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            rut=web_rut,  # RUT especial para clientes web
            role='cliente_final',
            company=company,
            branch=branch
        )
        
        # Loguear automáticamente
        login(request, user)
        
        messages.success(request, f'¡Bienvenido {username}! Ya puedes explorar nuestra tienda.')
        return redirect('tienda_demo')
    
    return render(request, 'register_demo.html')


@login_required
def tienda_demo_view(request):
    """Vista de la tienda web - solo para clientes registrados de Temuco Boutique."""
    # Solo clientes pueden acceder a la tienda
    if request.user.role != 'cliente_final':
        messages.warning(request, 'Esta sección es solo para clientes.')
        return redirect('dashboard')
    
    # Obtener productos de la empresa del usuario (Temuco Boutique)
    products = Product.objects.filter(
        company=request.user.company
    )
    
    # Filtrar por categoría si se proporciona
    category = request.GET.get('category', '').strip()
    if category:
        products = products.filter(category__icontains=category)
    
    # Filtrar por búsqueda
    search = request.GET.get('search', '').strip()
    if search:
        products = products.filter(
            Q(name__icontains=search) | 
            Q(description__icontains=search) |
            Q(category__icontains=search)
        )
    
    # Filtrar por precio mínimo y máximo
    min_price = request.GET.get('min_price', '')
    max_price = request.GET.get('max_price', '')
    if min_price:
        try:
            products = products.filter(price__gte=float(min_price))
        except ValueError:
            pass
    if max_price:
        try:
            products = products.filter(price__lte=float(max_price))
        except ValueError:
            pass
    
    # Ordenamiento
    sort = request.GET.get('sort', 'name')
    if sort == 'price_asc':
        products = products.order_by('price')
    elif sort == 'price_desc':
        products = products.order_by('-price')
    elif sort == 'name_asc':
        products = products.order_by('name')
    elif sort == 'name_desc':
        products = products.order_by('-name')
    else:
        products = products.order_by('name')
    
    # Obtener categorías únicas para el menú
    all_categories = Product.objects.filter(
        company=request.user.company
    ).values_list('category', flat=True).distinct()
    categories = [c for c in all_categories if c]  # Filtrar vacíos
    
    return render(request, 'tienda_demo.html', {
        'products': products,
        'company_name': request.user.company.name if request.user.company else 'Tienda',
        'user': request.user,
        'categories': categories,
        'current_category': category,
        'current_search': search,
        'current_sort': sort,
        'min_price': min_price,
        'max_price': max_price,
    })

