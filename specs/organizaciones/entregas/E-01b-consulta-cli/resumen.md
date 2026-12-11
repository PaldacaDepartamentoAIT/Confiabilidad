# E-01b Consulta de organizaciones desde CLI (`company show`)

Rama: `feat/organizaciones-consulta-cli` → `feat/organizaciones`
PR: pendiente

## Qué se hizo

- Servicio `get_company_detail(user, company_id)`: devuelve el detalle de la empresa y sus miembros
  ordenados con `owner` primero y luego por antigüedad (`created_at`, `id`), o `None` si la empresa
  no existe o el usuario no es miembro.
- Subcomando `manage.py company show --id <id>`: imprime el nombre de la empresa y la lista de sus
  miembros con su rol (`<email> role=<role>`). Si el id no existe, devuelve `CommandError`.

## Tareas

| ID | Título | Commit |
|----|--------|--------|
| T-002 | Servicio `get_company_detail` (parte diferida de E-01) | `5bcfee5` |
| T-003 | CLI `company show` sobre el servicio (cierra T-003) | `5bcfee5` |

## Cómo ejecutarlo y probarlo

Levanta los servicios si aún no están activos:

```bash
docker compose -f docker/docker-compose.yml up -d
```

Si aún no tienes una empresa de prueba, créala con una cuenta activa existente (`<EMAIL>` es su correo):

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py company create --email <EMAIL> --name "Planta Norte"
```

Deberías ver `id=<ID> name=Planta Norte owner=<EMAIL>`.

Consulta su detalle con el `<ID>` obtenido:

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py company show --id <ID>
```

Deberías ver `id=<ID> name=Planta Norte`, seguido de `members:` y `<EMAIL> role=owner`. Con un id
inexistente, el comando falla con `Unknown company id`.

Tests:

```bash
docker compose -f docker/docker-compose.yml exec backend pytest apps/companies
```

## Líneas

90 (código y tests, sin `specs/` ni `.md`).

## Pendiente

- Validación estricta: falta el test de mutación de T-002 (detalle) y T-003 (`show`) porque esta
  máquina no tiene entorno Docker.
