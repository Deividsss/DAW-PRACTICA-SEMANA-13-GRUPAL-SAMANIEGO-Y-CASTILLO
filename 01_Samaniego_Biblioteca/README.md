# Samaniego — Biblioteca UNCP

API REST de gestión bibliotecaria para el Caso 1 de la Práctica Grupal Semana 13.
Está implementada con Django REST Framework y expone documentación OpenAPI.

## Inicio rápido

Requiere Python 3.10 o superior. En PowerShell, desde la raíz del proyecto:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py populate_data
python manage.py runserver 127.0.0.1:8000
```

La carga de muestra es repetible y deja 50 libros, 10 estudiantes con perfil,
30 préstamos, una cuenta del grupo Bibliotecario y un superusuario para entrar
al admin de Django. El primer estudiante se identifica como
**SAMANIEGO Y CASTILLO**, no como Carlos Mendoza.

| Cuenta | Usuario | Contraseña | Permisos |
|---|---|---|---|
| Estudiante principal | `estudiante1` | `demo12345` | Samaniego y Castillo; consultar libros y gestionar sus propios préstamos |
| Estudiantes demo | `estudiante2` a `estudiante10` | `demo12345` | Consultar libros y gestionar sus propios préstamos |
| Bibliotecario | `bibliotecario` | `demo12345` | Gestionar libros y préstamos |
| Administrador Django | `admin` | `admin12345` | Acceso completo a `/admin/` y administración de la API |

Ejecuta `python manage.py populate_data` después de migrar para crear/restablecer
estas cuentas demo. **Son credenciales públicas de práctica: no las uses en un
servidor desplegado.**

## Interfaz web

Abre `http://127.0.0.1:8000/` para iniciar sesión. La navegación autenticada
incluye Catálogo con búsqueda/filtros, detalle de libro, solicitud de préstamo,
devolución, Favoritos y Perfil. Los favoritos se guardan por cuenta en el
navegador utilizado. El enlace Admin aparece para la cuenta administradora y
abre `/admin/`.

Para obtener un token de estudiante:

```http
POST /api/token/
Content-Type: application/json

{"username":"estudiante1","password":"demo12345"}
```

Enviar el token en las rutas protegidas como `Authorization: Token <token>`.
Las credenciales de muestra son solo para desarrollo local.

## API

- `GET /api/libros/` y `GET /api/libros/{id}/`: consulta pública, paginada.
- Filtros de libros: `categoria`, `anio`, `anio__gte`, `anio__lte`, `stock` y
  `disponible`; búsqueda con `?search=` y ordenamiento con `?ordering=`.
- Crear o editar libros: bibliotecario o administrador. Eliminar libros:
  administrador.
- `GET/POST /api/prestamos/`: cada estudiante solo consulta sus préstamos y
  solo puede crear préstamos para su propio perfil; el bibliotecario ve todos.
- `POST /api/prestamos/{id}/devolver/`: registrar la devolución. La operación
  devuelve el stock una sola vez. Se limita a cinco préstamos activos por usuario.
- `GET /api/prestamos/vencidos/`: préstamos vencidos visibles según permisos.
- `GET /api/usuarios/perfil/`: perfil del usuario autenticado.
- `GET /api/usuarios/` y `GET /api/usuarios/{id}/`: administración/listado
  restringidos; usuarios no autorizados no pueden consultar perfiles ajenos.
- `POST /api/token/`: autenticación por token.
- Swagger: `/api/docs/`; ReDoc: `/api/redoc/`; esquema OpenAPI: `/api/schema/`.

Los préstamos y devoluciones actualizan el stock dentro de transacciones. El
throttling registra los rechazos en el log de Django. CORS permite el origen del
campus configurado y `localhost:3000` para desarrollo; ajustar los orígenes antes
de desplegar.

## Validación

```powershell
python manage.py check
python manage.py test biblioteca_xxxx
```

La colección [POSTMAN_COLLECTION.json](./POSTMAN_COLLECTION.json) incluye
solicitudes de autenticación, filtros, perfil y flujo de préstamos.
