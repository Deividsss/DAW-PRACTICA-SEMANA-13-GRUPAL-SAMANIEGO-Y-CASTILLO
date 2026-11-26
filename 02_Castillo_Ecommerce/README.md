# TecnoMarket Perú — API REST

API de e-commerce tecnológico para la Práctica Grupal Semana 13. Implementa catálogo, carrito, órdenes, reseñas, autenticación por token y documentación OpenAPI.

## Inicio rápido

En Windows PowerShell, ejecuta desde la carpeta del proyecto. Usa siempre el Python del entorno `.venv` para evitar errores de módulos faltantes en el Python global:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py populate_data
.\.venv\Scripts\python.exe manage.py runserver
```

Si `.venv` ya existe, no es necesario recrearlo; ejecuta los comandos a partir de instalación. Para otros sistemas operativos, activa el entorno virtual y ejecuta los comandos equivalentes con su `python`.

La tienda web está en `/`. El índice `/api/` y `/api/docs/` abren Swagger UI; ReDoc está en `/api/redoc/`; administración, en `/admin/`.

Credenciales Demo: `admin / admin12345`; `cliente1` a `cliente20 / demo12345`. Obtén un token DRF con `POST /api/token/` y envíalo como `Authorization: Token <token>`. JWT es opcional: si `djangorestframework-simplejwt` está instalado, se habilitan `POST /api/jwt/token/` y `POST /api/jwt/refresh/`; sin ese paquete, la API sigue funcionando con tokens DRF. Cambia las credenciales de demostración antes de publicar o desplegar el proyecto.

Para despliegue configura `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=false` y `DJANGO_ALLOWED_HOSTS` mediante variables de entorno.

## Rutas principales

- **Productos:** `GET /api/productos/` y `GET /api/productos/{id}/`. Filtra con `?categoria=laptops&marca=dell&precio_min=500&precio_max=2000&disponible=true`; busca con `?search=gaming laptop`; ordena con `?ordering=-precio`, `?ordering=fecha_creacion` o `?ordering=rating_promedio`. Paginación de 24 productos. Los administradores y vendedores autenticados crean productos; el vendedor solo modifica sus productos y solo el administrador los elimina.
- **Reseñas de producto:** `GET /api/productos/{id}/resenas/`.
- **Carrito:** `GET /api/carrito/`; `POST /api/carrito/agregar/` con `{"producto_id":1,"cantidad":1}`; también `eliminar/`, `actualizar/`, `vaciar/` y `checkout/`. Checkout requiere `direccion_envio` y `metodo_pago`; comprueba stock, registra el precio descontado como snapshot y descuenta existencias.
- **Órdenes:** `POST /api/ordenes/` crea la orden desde el carrito; `GET /api/ordenes/` lista las órdenes propias; `GET /api/ordenes/mis-ordenes/`; `POST /api/ordenes/{id}/cancelar/`. Listado con paginación Limit/Offset de hasta 50.
- **Reseñas:** `GET/POST /api/resenas/`; eliminar con `DELETE /api/resenas/{id}/`. Solo pueden reseñar usuarios que compraron el producto en una orden no cancelada.
- **Vendedores:** `GET /api/vendedores/` y `/api/vendedores/{id}/`.
- **Autenticación/documentación:** `POST /api/token/` (DRF), `/api/jwt/token/` y `/api/jwt/refresh/` (JWT con expiración), `/api/schema/`, `/api/docs/` y `/api/redoc/`.

## Vendedores

El comando de datos crea el grupo `Vendedor` y una cuenta `vendedor_demo / demo12345`. Los productos creados por un vendedor se asocian automáticamente a su cuenta. También puedes crear vendedores desde Django Admin. Las integraciones con pasarelas de pago y logística son demostrativas; no se realizan cargos ni envíos reales.

## Arquitectura

`Django → DefaultRouter → ViewSets/acciones → serializers/validaciones → modelos SQLite`. La app se llama `ecommerce_xxxx` y el proyecto incluye una colección Postman en `POSTMAN_COLLECTION.json`. CORS permite los dominios oficiales TecnoMarket y `localhost:3000` para desarrollo.

## Datos de demostración

`python manage.py populate_data` genera 100 productos, 20 clientes, 50 órdenes y 100 reseñas. Es idempotente para poder ejecutarse más de una vez.
