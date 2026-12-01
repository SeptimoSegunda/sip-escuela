# SIP-Escuela API — Documentación

API REST para gestionar una biblioteca escolar: libros, ejemplares, préstamos, daños, socios y auditoría.

```
Cliente (Next.js) → HTTP → FastAPI → SQLAlchemy → PostgreSQL
```

El **contrato JSON es el del frontend** (`frontend/src/types/index.ts`):

- Nombres en **camelCase** (`fechaPublicacion`, `inventarioNum`, `libroTitulo`).
- IDs públicos **con prefijo**: `S-1` socio, `L-1` libro, `C-1` copia, `A-1` autor,
  `E-1` editorial, `#P-1` préstamo, `#D-1` daño, `LOG-1` auditoría.
  También se acepta el número pelado (`1`) en cualquier ruta o body.
- El identificador numérico interno nunca sale de la API.

---

## Modelo de datos

| Tabla | Descripción |
|---|---|
| `usuarios` | Los 2 turnos fijos: `mañana` y `tarde`, con `username` y `password_hash` (PBKDF2). |
| `socios` | Personas que piden préstamos. `dni` obligatorio y único; `email` opcional. |
| `autor` | Catálogo de autores (único por nombre, case-insensitive). |
| `editorial` | Catálogo de editoriales (único por nombre, case-insensitive). |
| `libros` | Metadatos del título (AGUAPEY). Autor principal y editorial por FK. |
| `libro_autor` | Autores secundarios/institucionales y su rol. |
| `copias` | Ejemplares físicos: inventario, clasificación, signatura, modalidad y estado. |
| `prestamo` | Préstamo de **una copia concreta** a un socio. |
| `danos` | Daño registrado sobre **una copia concreta**, con `estado_posterior`. |
| `auditoria` | Log **semántico** de acciones (categoría + acción + descripción). |

### Relaciones

```
libros.id_autor        → autor.id
libros.id_editorial    → editorial.id
libro_autor.libro_id   → libros.id
libro_autor.autor_id   → autor.id
copias.libro_id        → libros.id      (ON DELETE CASCADE)
prestamo.copia_id      → copias.id      (el libro se obtiene desde la copia)
prestamo.id_socio      → socios.id
prestamo.id_usuario    → usuarios.id
danos.copia_id         → copias.id
danos.socio_id         → socios.id
danos.id_usuario       → usuarios.id
auditoria.id_usuario   → usuarios.id    (ON DELETE SET NULL)
```

### Reglas de negocio

- Un préstamo y un daño siempre apuntan a un **ejemplar** (`copiaId`), no a un título.
- Al crear un préstamo la copia pasa a `prestado`; al devolverlo vuelve a `disponible`.
- No se puede prestar una copia que no esté `disponible`.
- Límite de préstamos activos por tipo de socio: **estudiante 1**, **docente 3**, **otro 1**.
- Plazo por defecto: **7 días** (`fechaLimite` se calcula en el servidor).
- Un préstamo vencido se sirve como `moroso` aunque en la base siga `prestado`.
- Al registrar un daño con `estadoPosterior: "mantenimiento"` la copia pasa a `dañado`;
  al borrar el daño la copia vuelve a `disponible`.
- Eliminar un libro borra sus copias **solo si no tienen préstamos ni daños**; si los tienen, responde `409`.
- Un socio con préstamos activos no se puede eliminar (`409`).
- Un autor en uso (libro o `libro_autor`) no se puede eliminar (`409`).
- `turno` **no se guarda** en préstamos, daños ni auditoría: se deriva del usuario.
- El usuario responsable se obtiene del header `X-Active-Shift`
  (acepta `mañana`, `manana`, `Turno Mañana`, `tarde`, `Turno Tarde`).

---

## Autenticación

`POST /api/auth/login` valida las credenciales contra la base y devuelve el turno.

```http
POST /api/auth/login
Content-Type: application/json

{
  "usuario": "mañana",
  "contrasena": "1234"
}
```

Respuesta:

```json
{
  "usuario": {
    "id": 1,
    "nombre": "Turno Mañana",
    "username": "mañana",
    "turno": "mañana",
    "activo": true,
    "turnoAdmin": "Turno Mañana"
  },
  "turno": "mañana",
  "turnoAdmin": "Turno Mañana"
}
```

- Credenciales por defecto: `mañana / 1234` y `tarde / 1234`.
- El usuario acepta mayúsculas y `manana` sin ñ (`Turno Mañana` también sirve).
- Credenciales inválidas → `401`.
- La contraseña se guarda **hasheada** (PBKDF2-HMAC-SHA256 con salt), nunca en texto plano.
- El login no emite token: el cliente guarda el turno y lo envía en `X-Active-Shift`,
  igual que antes. Proteger cada endpoint requeriría una segunda etapa (JWT).

---

## Auditoría

La API ya no registra requests técnicos. El frontend registra cada acción de negocio:

```http
POST /api/auditoria/
X-Active-Shift: tarde
Content-Type: application/json

{
  "categoria": "Préstamos",
  "accion": "Nuevo Préstamo Registrado",
  "descripcion": "Préstamo #P-12 de \"Rayuela\" otorgado a González, Lucía.",
  "admin": "Turno Tarde"
}
```

`GET /api/auditoria/` devuelve `{ id, fecha, admin, categoria, accion, descripcion }`.

---

## Endpoints

| Método | Ruta | Qué hace |
|---|---|---|
| `GET` | `/api/health` | Estado de la API |
| `POST` | `/api/auth/login` | Valida usuario/contraseña y devuelve el turno |
| `GET` | `/api/socios/` | Lista socios (`?q=` opcional) con `prestamosActivos` |
| `GET` | `/api/socios/{id}` | Obtiene un socio |
| `POST` | `/api/socios/` | Crea un socio |
| `PUT` | `/api/socios/{id}` | Actualiza un socio |
| `DELETE` | `/api/socios/{id}` | Elimina un socio (409 si tiene préstamos activos) |
| `GET` | `/api/autores/` | Lista autores (`?q=` opcional) |
| `GET` | `/api/autores/{id}` | Obtiene un autor |
| `POST` | `/api/autores/` | Crea o reutiliza un autor (idempotente: 201 nuevo / 200 existente) |
| `PUT` | `/api/autores/{id}` | Actualiza un autor |
| `DELETE` | `/api/autores/{id}` | Elimina un autor (409 si está en uso) |
| `GET` | `/api/editoriales/` | Lista editoriales (`?q=` opcional) |
| `GET` | `/api/editoriales/{id}` | Obtiene una editorial |
| `POST` | `/api/editoriales/` | Crea o reutiliza una editorial (201/200) |
| `PUT` | `/api/editoriales/{id}` | Actualiza una editorial |
| `DELETE` | `/api/editoriales/{id}` | Elimina una editorial (409 si está en uso) |
| `GET` | `/api/libros/` | Lista libros con autores y copias (`?q=` por título, autor, ISBN, temas) |
| `GET` | `/api/libros/{id}` | Obtiene un libro con autores, editorial y copias |
| `POST` | `/api/libros/` | Crea un libro (con `autores` y `copias` opcionales) |
| `PUT` | `/api/libros/{id}` | Actualiza un libro; `copias` reemplaza el conjunto de ejemplares |
| `DELETE` | `/api/libros/{id}` | Elimina un libro y sus copias libres |
| `GET` | `/api/copias/` | Lista copias (`?libroId=` opcional) |
| `POST` | `/api/copias/` | Crea una copia |
| `PUT` | `/api/copias/{id}` | Actualiza una copia |
| `DELETE` | `/api/copias/{id}` | Elimina una copia (409 si tiene préstamos o daños) |
| `GET` | `/api/prestamos/` | Lista préstamos (`?estado=`, `?socioId=`) |
| `GET` | `/api/prestamos/{id}` | Obtiene un préstamo |
| `POST` | `/api/prestamos/` | Crea un préstamo (aplica límite y plazo) |
| `PUT` | `/api/prestamos/{id}` | Actualiza / devuelve un préstamo |
| `DELETE` | `/api/prestamos/{id}` | Elimina un préstamo y libera la copia |
| `GET` | `/api/danos/` | Lista daños |
| `POST` | `/api/danos/` | Registra un daño y ajusta el estado de la copia |
| `PUT` | `/api/danos/{id}` | Actualiza un daño |
| `DELETE` | `/api/danos/{id}` | Elimina un daño y restaura la copia |
| `GET` | `/api/usuarios/` | Lista usuarios/turnos |
| `GET` | `/api/auditoria/` | Lista el log semántico (`?skip=&limit=`) |
| `POST` | `/api/auditoria/` | Registra una acción de negocio |
| `GET` | `/api/turno/actual` | Devuelve el turno del header |
| `GET` | `/api/turno/validar` | Valida un cambio de turno |

---

## Ejemplos

### Crear socio

```bash
curl -X POST http://localhost:8000/api/socios/ \
  -H "Content-Type: application/json" \
  -d '{
    "nombre": "Lucía",
    "apellido": "González",
    "dni": "40123456",
    "email": "lucia@edu.ar",
    "tipo": "estudiante"
  }'
```

### Crear libro con autores y copias

```bash
curl -X POST http://localhost:8000/api/libros/ \
  -H "Content-Type: application/json" \
  -d '{
    "titulo": "Rayuela",
    "subtitulo": "Novela",
    "isbn": "978-950-511-356-9",
    "autores": [
      { "nombre": "Cortázar, Julio", "rol": "principal" },
      { "nombre": "Instituto Cervantes", "rol": "institucional" }
    ],
    "editorial": "Sudamericana",
    "categoria": "NOVELA",
    "ubicacion": "Estante A",
    "fechaPublicacion": "1963",
    "extension": "600",
    "idioma": "español",
    "copias": [
      { "inventarioNum": "007242", "estado": "disponible" },
      { "inventarioNum": "007243", "estado": "disponible" }
    ]
  }'
```

`autor` y `editorial` también se aceptan como texto; el backend crea o reutiliza
los registros del catálogo. `fechaPublicacion` y `extension` son texto.

### Crear préstamo

```bash
curl -X POST http://localhost:8000/api/prestamos/ \
  -H "Content-Type: application/json" \
  -H "X-Active-Shift: Turno Mañana" \
  -d '{
    "socioId": "S-1",
    "copiaId": "C-1"
  }'
```

### Devolver préstamo

```bash
curl -X PUT "http://localhost:8000/api/prestamos/%23P-1" \
  -H "Content-Type: application/json" \
  -d '{"estado": "devuelto"}'
```

> Los IDs con `#` deben URL-encodearse como `%23` (el cliente HTTP del frontend lo hace con `encodeURIComponent`).

### Registrar daño

```bash
curl -X POST http://localhost:8000/api/danos/ \
  -H "Content-Type: application/json" \
  -H "X-Active-Shift: mañana" \
  -d '{
    "copiaId": "C-1",
    "socioId": "S-1",
    "severidad": "leve",
    "descripcion": "Rastro de agua en la página 10",
    "estadoPosterior": "mantenimiento"
  }'
```

---

## Puesta en marcha

```powershell
cd backend

# 1. Recrear el esquema (borra todos los datos)
..\venv\Scripts\python.exe reset_db.py

# 2. Crear los 2 usuarios de turno con credenciales (mañana/1234, tarde/1234)
..\venv\Scripts\python.exe crear_usuarios.py

# 3. Importar el Excel AGUAPEY (709 libros, 2200 ejemplares)
..\venv\Scripts\python.exe import_aguapey.py --force

# 4. Levantar la API
..\venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# 5. En otra terminal: tests
..\venv\Scripts\python.exe test_api.py
```

Frontend:

```powershell
cd frontend
npm install
npm run dev      # http://localhost:3000
```

`NEXT_PUBLIC_API_URL` permite apuntar a otra URL de API (por defecto `http://localhost:8000`).

Swagger UI: `http://localhost:8000/docs`

---

## Nota sobre migraciones

El esquema se crea desde `models.py` con `reset_db.py`, **no** con Alembic.
`import_aguapey.py --force` reimporta el catálogo; las copias sin inventario único
reciben un código `INV-<id>` para que el frontend siempre muestre un número.
