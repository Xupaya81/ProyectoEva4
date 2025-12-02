from django.urls import path
from .views import (
    login_view, logout_view, dashboard_view, users_list_view, 
    inventory_view, sales_report_view, products_list_view, 
    branches_list_view, companies_list_view, pos_view, reports_global_view,
    tickets_list_view, ticket_detail_view, ticket_create_view, teams_list_view,
    register_demo_view, tienda_demo_view
)

urlpatterns = [
    path('login/', login_view, name='login'),
    path('logout/', logout_view, name='logout'),
    path('register/', register_demo_view, name='register_demo'),
    path('tienda/', tienda_demo_view, name='tienda_demo'),
    path('dashboard/', dashboard_view, name='dashboard'),
    path('users/', users_list_view, name='users_list'),
    path('companies/', companies_list_view, name='companies_list'),
    path('inventory/', inventory_view, name='inventory_list'),
    path('sales/', sales_report_view, name='sales_report'),
    path('pos/', pos_view, name='pos'),
    path('products/', products_list_view, name='products_list'),
    path('branches/', branches_list_view, name='branches_list'),
    path('reports/', reports_global_view, name='reports_global'),
    # Sistema de Tickets
    path('tickets/', tickets_list_view, name='tickets_list'),
    path('tickets/new/', ticket_create_view, name='ticket_create'),
    path('tickets/<int:ticket_id>/', ticket_detail_view, name='ticket_detail'),
    path('teams/', teams_list_view, name='teams_list'),
    path('', login_view, name='home'), # Redirigir root a login por defecto
]
