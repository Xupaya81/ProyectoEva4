# 🏪 Temuco Boutique - Sistema POS + E-commerce

Sistema completo de Punto de Venta (POS) y tienda web e-commerce desarrollado con Django REST Framework. Arquitectura multi-tenant para gestión de múltiples empresas.

---

## 📋 Características

### 🛒 Tienda Web (E-commerce)
- Catálogo de productos con filtros y búsqueda
- Carrito de compras persistente
- Registro y login de clientes
- Diseño responsive estilo urbano/streetwear

### 💼 Panel de Administración
- Gestión de productos, inventario y ventas
- Roles: Super Admin, Admin Cliente, Gerente, Vendedor
- Reportes de ventas
- Sistema de tickets de soporte

### 🔐 Seguridad
- Autenticación JWT + Sesiones
- Permisos por rol
- Variables de entorno para credenciales

---

## 🚀 Instalación Local (Desarrollo)

### Requisitos
- Python 3.9+
- Git

### Pasos

```bash
# 1. Clonar repositorio
git clone https://github.com/tu-usuario/temuco-boutique.git
cd temuco-boutique

# 2. Crear entorno virtual
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Linux/Mac

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Configurar variables de entorno
copy .env.example .env  # Windows
# cp .env.example .env  # Linux/Mac
# Editar .env con tus valores

# 5. Ejecutar migraciones
python manage.py migrate

# 6. Cargar datos de ejemplo (opcional)
python manage.py loaddata data_backup.json

# 7. Iniciar servidor
python manage.py runserver
```

**Acceder a:** http://127.0.0.1:8000/

---

## 🌐 Despliegue en Producción

### Arquitectura de 2 Instancias

```
┌─────────────────────────────────────────────────────────┐
│              INSTANCIA 1 - BACKEND/ADMIN                │
│  URL: https://admin.tu-dominio.com                      │
│  - Dashboard administrativo                             │
│  - API REST                                             │
│  - POS (Punto de Venta)                                 │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────────┐
│            BASE DE DATOS PostgreSQL                             │
│  (AWS RDS / Supabase / Railway / Render)                        │
└─────────────────────────────────────────────────────────────────┘
                          ▲
                          │
┌─────────────────────────────────────────────────────────┐
│              INSTANCIA 2 - TIENDA WEB                   │
│  URL: https://tienda.tu-dominio.com                     │
│  - Tienda pública para clientes                         │
│  - Registro de usuarios                                 │
│  - Carrito de compras                                   │
└─────────────────────────────────────────────────────────┘
```

### Variables de Entorno (.env)

```env
# Django
SECRET_KEY=tu-clave-secreta-muy-segura
DEBUG=False
ALLOWED_HOSTS=tu-dominio.com,www.tu-dominio.com

# Base de datos PostgreSQL
DATABASE_URL=postgresql://user:pass@host:5432/dbname

# O variables separadas:
# DB_NAME=temuco_boutique
# DB_USER=postgres
# DB_PASSWORD=password
# DB_HOST=localhost
# DB_PORT=5432

# CSRF
CSRF_TRUSTED_ORIGINS=https://tu-dominio.com
```

### Despliegue con Gunicorn + Nginx

```bash
# 1. Clonar y configurar
git clone https://github.com/tu-usuario/temuco-boutique.git
cd temuco-boutique
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. Configurar .env
cp .env.example .env
nano .env  # Configurar valores de producción

# 3. Migraciones y estáticos
python manage.py migrate
python manage.py collectstatic --noinput

# 4. Cargar datos
python manage.py loaddata data_backup.json

# 5. Ejecutar con Gunicorn
gunicorn boutique_core.wsgi:application --bind 0.0.0.0:8000
```

### Servicios Recomendados

| Servicio | PostgreSQL Gratis | Hosting | Notas |
|----------|-------------------|---------|-------|
| **Railway** | ✅ $5 crédito | ✅ | Fácil de usar |
| **Render** | ✅ 90 días | ✅ | PostgreSQL incluido |
| **Supabase** | ✅ 500MB | ❌ | Solo base de datos |
| **AWS EC2** | ❌ | ✅ | Más control, más complejo |

---

## 👥 Usuarios por Defecto

| Usuario | Rol | Acceso |
|---------|-----|--------|
| `tsa_admin` | super_admin | Todo el sistema |
| `administradorDeTienda1` | admin_cliente | Temuco Boutique |
| `gerente1` | gerente | Inventario, ventas |

---

## 📁 Estructura del Proyecto

```
temuco-boutique/
├── boutique_core/          # Configuración Django
│   ├── settings.py         # Configuración principal
│   ├── urls.py             # URLs principales
│   └── wsgi.py             # WSGI para producción
├── core/                   # App principal
│   ├── models.py           # Modelos: Product, Sale, etc.
│   ├── views.py            # Vistas y API
│   └── urls.py             # URLs de la app
├── users/                  # App de usuarios
│   ├── models.py           # Modelo User personalizado
│   └── validators.py       # Validador RUT chileno
├── templates/              # Templates HTML
│   ├── login.html
│   ├── tienda_demo.html    # Tienda e-commerce
│   └── ...
├── static/                 # Archivos estáticos
├── requirements.txt        # Dependencias Python
├── .env.example            # Ejemplo de variables
├── .gitignore              # Archivos ignorados
├── Procfile                # Para Railway/Heroku
└── data_backup.json        # Datos de ejemplo
```

---

## 🔧 Comandos Útiles

```bash
# Crear superusuario
python manage.py createsuperuser

# Exportar datos
python manage.py dumpdata --natural-foreign --natural-primary -e contenttypes -e auth.Permission --indent 2 > backup.json

# Importar datos
python manage.py loaddata backup.json

# Recolectar estáticos
python manage.py collectstatic

# Verificar configuración
python manage.py check --deploy
```

---

## 📄 Licencia

Proyecto desarrollado para TemucoSoft - Eva 4
