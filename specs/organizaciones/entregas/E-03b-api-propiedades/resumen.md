# E-03b Propiedades dinámicas en `POST companies`

Rama: `feat/organizaciones-api-propiedades` → `feat/organizaciones`
PR: pendiente

## Qué se hizo

- Soporte completo de `properties` (lista opcional de `{name, type, value}`) en
  `POST /api/browser/v1/companies` y `POST /api/app/v1/companies`:
  - Validación por campo delegando el valor a `validate_property_value` (`services.py`).
  - Rechazo de claves desconocidas dentro de cada propiedad (`properties.<índice>.<campo>` con
    `unknown_field`), nombres duplicados (`duplicate_property_name`), tipos desconocidos
    (`unknown_property_type`) y valores inválidos por tipo (`invalid_int`, `int_out_of_range`,
    `invalid_float`, `invalid_email`, `invalid_url`, `url_scheme_not_allowed`, `value_too_long`).
  - Catálogo de mensajes traducidos a `es`, `pt-BR` y `en` en `apps/companies/api/messages.py`.
- Tests de validación y traducción en `apps/companies/tests/test_companies_api.py`.

## Tareas

| ID | Título | Commit |
|----|--------|--------|
| T-006 | API dual de lista y creación de organizaciones (cierre con propiedades dinámicas) | `07fa2d8` |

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

Crea una organización con propiedades dinámicas usando `<SESSION_TOKEN>`:

```bash
curl -sS -X POST http://127.0.0.1:<BACKEND_PORT>/api/app/v1/companies -H "Content-Type: application/json" -H "X-Session-Token: <SESSION_TOKEN>" -d '{"name":"Planta Oeste","properties":[{"name":"ubicacion","type":"string","value":"Valencia"},{"name":"empleados","type":"int","value":25},{"name":"web","type":"link","value":"https://planta.example.com"}]}'
```

Deberías ver `201` con el JSON de detalle incluyendo las tres propiedades en `"properties"`.

Envía una propiedad con URL prohibida para comprobar el error por campo:

```bash
curl -sS -X POST http://127.0.0.1:<BACKEND_PORT>/api/app/v1/companies -H "Content-Type: application/json" -H "X-Session-Token: <SESSION_TOKEN>" -d '{"name":"Planta Invalida","language":"es","properties":[{"name":"web","type":"link","value":"javascript:alert(1)"}]}'
```

Deberías ver `{"errors":{"properties.0.value":[{"code":"url_scheme_not_allowed","message":"La URL debe usar el esquema http o https."}]}}` y la empresa no se habrá creado.

Tests:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend pytest apps/companies
```

## Líneas

333 (código y tests, sin `specs/` ni `.md`).

## Pendiente

- Validación estricta: falta el test de mutación de T-006 (no hay entorno con Docker en esta
  máquina).
