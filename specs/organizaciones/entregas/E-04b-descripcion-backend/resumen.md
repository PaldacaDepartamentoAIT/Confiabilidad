# E-04b Sustitución de propiedades por descripción Markdown en backend

Rama: `feat/organizaciones-descripcion-backend` → `feat/organizaciones`
PR: pendiente

## Qué se hizo

- Actualizados `specs/organizaciones/spec.md`, `plan.md` y `tasks.md` tras la aprobación del
  cambio de alcance (`sdd-cambio`): `RF-009` y `RF-011` marcados como `OBSOLETO`; añadidos
  `RF-017`, `RF-018` y `RF-019`.
- Modelo `Company`: nuevo campo `description` (`TextField`, opcional, valor por defecto `""`,
  máx. 5 000 caracteres con `strip` en `save`). Retirado el modelo `CompanyProperty` mediante la
  migración `0004_company_description_remove_property`.
- Servicios (`apps/companies/services.py`): nuevo validador `validate_description` (máx. 5 000
  caracteres), `create_company(user, *, name, description="")` y `get_company_detail` sin
  propiedades dinámicas.
- CLI (`manage.py company`): `create` admite `--description` opcional y `show` imprime
  `description:` junto a `members:`.
- API dual (`/api/browser/v1/companies` y `/api/app/v1/companies`, más `.../companies/<id>`):
  acepta y devuelve `description` (por defecto `""`), valida `description_too_long` en `es`,
  `pt-BR` y `en`, y rechaza `properties` con `unknown_field`.

## Tareas

| ID | Título | Commit |
|----|--------|--------|
| T-017 | Sustituir `CompanyProperty` por `Company.description` en dominio, CLI y API dual | `pendiente` |

## Cómo ejecutarlo y probarlo

Levanta los servicios si aún no están activos:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d
```

Aplica la migración `0004_company_description_remove_property`:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend python manage.py migrate
```

Prueba desde CLI creando una organización con descripción en Markdown (`<EMAIL>` es el correo de una cuenta activa):

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend python manage.py company create --email <EMAIL> --name "Planta Markdown" --description "# Planta\n\n- Linea **principal**"
```

Deberías ver `id=<ID> name=Planta Markdown owner=<EMAIL>`.

Consulta el detalle por CLI con el `<ID>` obtenido:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend python manage.py company show --id <ID>
```

Deberías ver `id=<ID> name=Planta Markdown`, la línea `description: ...` y `members:`.

Prueba también vía HTTP iniciando sesión contra `<BACKEND_PORT>` (por ejemplo `8002`):

```bash
curl -sS -X POST http://127.0.0.1:<BACKEND_PORT>/api/app/v1/auth/login -H "Content-Type: application/json" -d '{"email":"<EMAIL>","password":"<PASSWORD>","language":"es"}'
```

Crea una organización con `description` usando `<SESSION_TOKEN>`:

```bash
curl -sS -X POST http://127.0.0.1:<BACKEND_PORT>/api/app/v1/companies -H "Content-Type: application/json" -H "X-Session-Token: <SESSION_TOKEN>" -d '{"name":"Planta API","description":"# Titulo\n\nTexto **en negrita**"}'
```

Deberías ver `201` con `"description": "# Titulo\n\nTexto **en negrita**"` y sin campo `"properties"`.

Tests:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend pytest apps/companies
```

## Líneas

848 en total (`158` añadidas + `690` borradas de código y tests, sin `specs/` ni `.md`), debido a
la retirada completa de `CompanyProperty`, su validador, sus comandos y `test_properties.py` tras
el cambio de alcance.

## Pendiente

- Validación estricta: falta el test de mutación de T-017 (no hay entorno con Docker en esta
  máquina).
