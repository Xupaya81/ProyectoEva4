from rest_framework import viewsets, mixins, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from .models import User
from .serializers import UserCreateSerializer, UserMeSerializer, UserUpdateSerializer
from permissions.base_permissions import IsAdminClienteOrSuperAdmin

class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all()
    
    # Serializer para la creación de usuarios
    def get_serializer_class(self):
        if self.action == 'create':
            return UserCreateSerializer
        elif self.action in ['update', 'partial_update']:
            return UserUpdateSerializer
        return UserMeSerializer # Para list, retrieve, me

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return User.objects.none()
            
        if user.role == User.ROLE_SUPER_ADMIN:
            return User.objects.all()
        # Si es admin_cliente, solo ve usuarios de su empresa
        if user.company:
            return User.objects.filter(company=user.company)
        
        # Si es otro rol, solo se ve a sí mismo (o nada, según reglas de negocio)
        return User.objects.filter(id=user.id)

    # Permisos para las acciones
    def get_permissions(self):
        if self.action == 'me':
            # GET /api/users/me/: Requiere estar autenticado [cite: 122]
            permission_classes = [IsAuthenticated]
        else:
            # create, list, retrieve, update, destroy: Solo admins
            permission_classes = [IsAuthenticated, IsAdminClienteOrSuperAdmin]
        return [permission() for permission in permission_classes]

    # POST /api/users/ - Crear usuario
    def create(self, request, *args, **kwargs):
        # La lógica de creación (hashing de password) está en UserCreateSerializer
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        
        # Devolver una respuesta simplificada sin la contraseña
        headers = self.get_success_headers(serializer.data)
        return Response(
            {'id': serializer.instance.id, 'username': serializer.instance.username, 'role': serializer.instance.role},
            status=status.HTTP_201_CREATED,
            headers=headers
        )

    def perform_create(self, serializer):
        """
        Asigna automáticamente la compañía del creador al nuevo usuario,
        a menos que sea super_admin (que debería especificarla, o se deja null).
        """
        user = self.request.user
        if user.company:
            serializer.save(company=user.company)
        else:
            serializer.save()

    # GET /api/users/me/ - Información del usuario autenticado [cite: 122]
    @action(detail=False, methods=['get'])
    def me(self, request):
        serializer = UserMeSerializer(request.user)
        return Response(serializer.data)