# E-01 Alta de organizaciones desde CLI

Rama: `feat/organizaciones-alta-cli` → `feat/organizaciones`
PR: pendiente

## Qué se hizo

- `Company.name` se limita a 100 caracteres (migración `AlterField`).
- Nuevo modelo `CompanyMembership` (empresa, usuario, rol `owner`/`admin`/`member`), único por
  `(company, user)`, con migración de datos que crea la membresía `owner` de las empresas previas.
- Servicios `create_company` (empresa + membresía owner en una transacción), `list_companies`
  (solo las empresas del usuario, ordenadas por nombre) e `is_member`.
- `manage.py company create` usa el servicio; `company list --email` lista las empresas de las que
  la cuenta es miembro, con su rol.
- Al medirla dio 430 líneas, así que se dividió: `company show` y `get_company_detail` pasan a
  E-01b.

## Tareas

| ID | Título | Commit |
|----|--------|--------|
| T-001 | Modelo `Company` a 100 caracteres y `CompanyMembership` con migración de datos | `5bb8baa` |
| T-002 | Servicios de creación, listado y membresía (detalle en E-01b) | `72d7417` |
| T-003 | CLI `company` create/list sobre el servicio (show en E-01b) | `ddc6905` |

## Cómo ejecutarlo y probarlo

Levanta los servicios:

```bash
docker compose -f docker/docker-compose.yml up -d
```

Aplica las migraciones:

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py migrate
```

Crea una empresa con una cuenta activa que ya exista (`<EMAIL>` es su correo):

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py company create --email <EMAIL> --name "Planta Norte"
```

Deberías ver `id=<ID> name=Planta Norte owner=<EMAIL>`.

Lista las empresas de esa cuenta:

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py company list --email <EMAIL>
```

Deberías ver `id=<ID> name=Planta Norte role=owner`. Con un nombre de más de 100 caracteres,
`company create` falla con un error y no crea nada.

Tests:

```bash
docker compose -f docker/docker-compose.yml exec backend pytest apps/companies
```

## Líneas

348 (código y tests, sin `specs/` ni `.md`).

## Pendiente

- Validación estricta: falta el test de mutación de T-001 a T-003 (no hay entorno con Docker en esta
  máquina).
