from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import UserViewSet

router = DefaultRouter()
# Registrar la ruta base para /api/users/
router.register(r'users', UserViewSet, basename='user')

urlpatterns = [
    # Incluye las rutas generadas por el router (POST /api/users/ y GET/POST /api/users/{id}/)
    path('', include(router.urls)), 
    # La ruta GET /api/users/me/ se crea con el decorador @action en UserViewSet
]