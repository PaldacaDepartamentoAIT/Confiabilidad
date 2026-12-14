# E-03 API de lista y creación de organizaciones (dual browser/app)

Rama: `feat/organizaciones-api` → `feat/organizaciones`
PR: pendiente

## Qué se hizo

- Nuevos endpoints duales en `apps/companies/api/`:
  - `GET /api/browser/v1/companies` y `GET /api/app/v1/companies`: devuelven `{"companies": [{id, name, role}]}` solo con las organizaciones donde el usuario autenticado es miembro, ordenadas por nombre.
  - `POST /api/browser/v1/companies` y `POST /api/app/v1/companies`: validan `{name, language}` (rechazan claves desconocidas con `unknown_field`, vacío con `blank` y > 100 caracteres con `name_too_long`), crean la empresa y su membresía `owner` y devuelven `201` con `{id, name, properties, members}`.
- Autenticación con `_require_auth(..., require_terms=True)` (`401` sin sesión, `403 terms_required` sin términos vigentes), CSRF obligatorio en `browser/v1` y `X-Session-Token` en `app/v1`.
- Catálogo de mensajes en `es`, `pt-BR` y `en` en `apps/companies/api/messages.py`.
- Al medir la implementación completa con propiedades daba 610 líneas, así que se dividió: la validación y creación de propiedades dinámicas desde la API pasan a **E-03b**.

## Tareas

| ID | Título | Commit |
|----|--------|--------|
| T-006 | API dual de lista y creación de organizaciones (lista y alta por nombre; propiedades en E-03b) | `ec0d19c` |

## Cómo ejecutarlo y probarlo

Levanta los servicios si aún no están activos:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d
```

Inicia sesión en el cliente `app` con una cuenta activa que tenga los términos aceptados (`<EMAIL>` y `<PASSWORD>` son sus credenciales) y anota el `session_token` de la respuesta:

```bash
curl -s -X POST http://localhost:8000/api/app/v1/auth/login -H "Content-Type: application/json" -d '{"email":"<EMAIL>","password":"<PASSWORD>","language":"es"}'
```

Deberías ver un JSON con `"session_token": "<SESSION_TOKEN>"`.

Crea una organización usando el `<SESSION_TOKEN>` obtenido:

```bash
curl -s -X POST http://localhost:8000/api/app/v1/companies -H "Content-Type: application/json" -H "X-Session-Token: <SESSION_TOKEN>" -d '{"name":"Planta Este"}'
```

Deberías ver un JSON con `"id"`, `"name": "Planta Este"`, `"properties": []` y `"members"` con el usuario como `"owner"`.

Lista tus organizaciones:

```bash
curl -s http://localhost:8000/api/app/v1/companies -H "X-Session-Token: <SESSION_TOKEN>"
```

Deberías ver `{"companies": [...]}` incluyendo `"Planta Este"`.

Tests:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend pytest apps/companies
```

## Líneas

361 (código y tests, sin `specs/` ni `.md`).

## Pendiente

- Validación estricta: falta el test de mutación de esta parte de T-006 (no hay entorno con Docker en esta máquina).
