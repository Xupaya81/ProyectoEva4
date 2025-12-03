# core/urls.py (Modificado)

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    CompanyViewSet, 
    SubscriptionViewSet, 
    ProductViewSet,
    BranchViewSet,
    SupplierViewSet,
    InventoryViewSet,
    PurchaseViewSet,
    SaleViewSet,
    OrderViewSet,
    ReporteStockAPIView,
    ReporteSalesOverviewAPIView,
    ReporteInventoryHealthAPIView,
    DevelopmentTeamViewSet,
    SupportTicketViewSet,
    TicketCommentViewSet,
    CustomAttributeViewSet,
)

router = DefaultRouter()
# Gestión Central
router.register(r'companies', CompanyViewSet)
router.register(r'subscriptions', SubscriptionViewSet)
# Productos / Inventario
router.register(r'products', ProductViewSet)
router.register(r'branches', BranchViewSet)
router.register(r'suppliers', SupplierViewSet)
router.register(r'inventory', InventoryViewSet, basename='inventory')
router.register(r'purchases', PurchaseViewSet, basename='purchase')
# Atributos Personalizados
router.register(r'custom-attributes', CustomAttributeViewSet, basename='custom-attribute')
# Transacciones
router.register(r'sales', SaleViewSet, basename='sale')
router.register(r'cart', OrderViewSet, basename='cart')
# Sistema de Tickets
router.register(r'teams', DevelopmentTeamViewSet, basename='team')
router.register(r'tickets', SupportTicketViewSet, basename='ticket')
router.register(r'ticket-comments', TicketCommentViewSet, basename='ticket-comment')

urlpatterns = [
    # Incluye rutas ViewSet
    path('', include(router.urls)),
    
    # Rutas API de Reportes
    path('reports/stock/', ReporteStockAPIView.as_view(), name='reporte-stock'),
    path('reports/sales-overview/', ReporteSalesOverviewAPIView.as_view(), name='reporte-sales-overview'),
    path('reports/inventory-health/', ReporteInventoryHealthAPIView.as_view(), name='reporte-inventory-health'),
]