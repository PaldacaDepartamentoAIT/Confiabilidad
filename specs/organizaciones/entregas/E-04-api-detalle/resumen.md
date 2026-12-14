# E-04 API de detalle de organización

Rama: `feat/organizaciones-api-detalle` → `feat/organizaciones`
PR: pendiente

## Qué se hizo

- Nuevos endpoints duales en `apps/companies/api/`:
  - `GET /api/browser/v1/companies/<id>` y `GET /api/app/v1/companies/<id>`: devuelven `200` con
    `{id, name, properties, members}` (miembros con `name`, `email`, `role`, `owner` primero), o
    `404` si el usuario no es miembro o el id no existe (sin revelar existencia de empresas
    ajenas).
- Autenticación con `_require_auth(..., require_terms=True)` (`401` sin sesión, `403 terms_required`
  sin términos vigentes).
- Tests en ambos clientes (`browser/v1` y `app/v1`) en `apps/companies/tests/test_companies_api.py`.

## Tareas

| ID | Título | Commit |
|----|--------|--------|
| T-007 | API dual de detalle de organización | `c4e1683` |

## Cómo ejecutarlo y probarlo

Levanta los servicios si aún no están activos:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d
```

Inicia sesión en el cliente `app` usando el puerto publicado del servicio `backend` (`<BACKEND_PORT>`, por ejemplo `8002`) con una cuenta activa que tenga términos aceptados (`<EMAIL>` y `<PASSWORD>` son sus credenciales) y anota el `session_token`:

```bash
curl -sS -X POST http://127.0.0.1:<BACKEND_PORT>/api/app/v1/auth/login -H "Content-Type: application/json" -d '{"email":"<EMAIL>","password":"<PASSWORD>","language":"es"}'
```

Deberías ver un JSON con `"session_token": "<SESSION_TOKEN>"`.

Lista tus organizaciones para obtener un `<COMPANY_ID>`:

```bash
curl -sS http://127.0.0.1:<BACKEND_PORT>/api/app/v1/companies -H "X-Session-Token: <SESSION_TOKEN>"
```

Consulta el detalle de esa organización:

```bash
curl -sS http://127.0.0.1:<BACKEND_PORT>/api/app/v1/companies/<COMPANY_ID> -H "X-Session-Token: <SESSION_TOKEN>"
```

Deberías ver `200` con `"id"`, `"name"`, `"properties"` y `"members"`. Si consultas un id que no existe o de otro usuario (`999999`), devuelve `404`.

Tests:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend pytest apps/companies
```

## Líneas

89 (código y tests, sin `specs/` ni `.md`).

## Pendiente

- Validación estricta: falta el test de mutación de T-007 (no hay entorno con Docker en esta
  máquina).
