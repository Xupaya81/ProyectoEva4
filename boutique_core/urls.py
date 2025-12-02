# eva4_temuco_boutique/urls.py

from django.contrib import admin
from django.urls import path, include
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # 1. Rutas de Autenticación JWT requeridas [cite: 111]
    # POST /api/token/ (Obtener JWT) [cite: 113]
    path('api/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'), 
    # POST /api/token/refresh/ (Refrescar JWT) [cite: 115]
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'), 
    
    # 2. Rutas de la API (incluye views de users y core)
    path('api/', include('users.urls')),
    path('api/', include('core.urls')),
    
    # 3. Rutas de Templates/UX (Shop)
    path('', include('core.urls_templates')),
]