from rest_framework import serializers
from .models import User
from core.serializers import CompanySerializer # Usamos CompanySerializer aquí
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

# 1. Serializer para la información del usuario autenticado (GET /api/users/me/)
# --------------------------------------------------------------------------------

class UserMeSerializer(serializers.ModelSerializer):
    # Incluimos la compañía asociada (nested serializer)
    company = CompanySerializer(read_only=True)
    branch_id = serializers.IntegerField(source='branch.id', read_only=True, allow_null=True)
    branch_name = serializers.CharField(source='branch.name', read_only=True, allow_null=True)

    class Meta:
        model = User
        fields = ('id', 'username', 'first_name', 'last_name', 'email', 'rut', 'role', 'is_active', 'company', 'branch', 'branch_id', 'branch_name')
        read_only_fields = fields


# 2. Serializer para crear nuevos usuarios (POST /api/users/)
# -------------------------------------------------------------

class UserCreateSerializer(serializers.ModelSerializer):
    # Los super_admin crearán admin_cliente, que necesitan compañía y rol.
    # Password debe ser de solo escritura y hasheado en el método create
    password = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'password', 'rut', 'role', 'company', 'branch')
    
    def create(self, validated_data):
        # Aseguramos que la contraseña se guarde hasheada
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password'],
            rut=validated_data['rut'],
            first_name=validated_data.get('first_name', ''),
            last_name=validated_data.get('last_name', ''),
            role=validated_data.get('role', User.ROLE_CLIENTE_FINAL),
            company=validated_data.get('company'),
            branch=validated_data.get('branch')
        )
        return user


class UserUpdateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'password', 'rut', 'role', 'company', 'branch', 'is_active')

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        
        if password:
            instance.set_password(password)
        
        instance.save()
        return instance


# 3. Serializer Custom para JWT (Opcional, si quieres campos extra en el token)
# ------------------------------------------------------------------------------

class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)

        # Añadir información custom al token (útil para el frontend y control de roles)
        token['username'] = user.username
        token['role'] = user.role
        token['is_active'] = user.is_active
        if user.company:
            token['company_id'] = user.company.id
            
        return token