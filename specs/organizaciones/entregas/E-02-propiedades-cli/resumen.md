# E-02 Propiedades dinámicas en dominio y CLI

Rama: `feat/organizaciones-propiedades-cli` → `feat/organizaciones`
PR: pendiente

## Qué se hizo

- Nuevo modelo `CompanyProperty` (`company`, `name` hasta 100 caracteres, `type` en
  `string`/`int`/`float`/`email`/`link`, `value` en `JSONField`, `created_at`), ordenado por `id` y
  con restricción única `(company, name)` (migración `0003_company_property`).
- Validador `validate_property_value` en `apps/companies/services.py`:
  - `string` y `email`: texto no vacío de hasta 500 caracteres (con `validate_email` para correo).
  - `int`: entero de 32 bits con signo (`-2147483648` a `2147483647`), rechazando booleanos.
  - `float`: decimal finito (rechaza `NaN`, `Infinity` y booleanos).
  - `link`: URL absoluta con esquema `http` o `https` (rechaza `javascript:` u otros esquemas).
- `create_company` valida nombres (no vacío, ≤ 100, sin duplicados) y valores de propiedades en la
  misma transacción: si una falla, no persiste ni la empresa ni la membresía ni otras propiedades.
- `get_company_detail` devuelve también `properties` ordenadas por `id`.
- `manage.py company create` admite `--property "nombre:tipo:valor"` repetible y `company show`
  imprime las propiedades con su tipo y valor.

## Tareas

| ID | Título | Commit |
|----|--------|--------|
| T-004 | `CompanyProperty` con validación por tipo y creación con propiedades | `0a19d20` |
| T-005 | CLI `company` con `--property` y `show` con propiedades | `b78d174` |

## Cómo ejecutarlo y probarlo

Levanta los servicios si aún no están activos:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d
```

Aplica la nueva migración (`0003_company_property`):

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend python manage.py migrate
```

Crea una empresa con propiedades dinámicas usando una cuenta activa existente (`<EMAIL>` es su
correo):

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend python manage.py company create --email <EMAIL> --name "Planta Sur" --property "ubicacion:string:Valencia" --property "empleados:int:25" --property "web:link:https://planta.example.com"
```

Deberías ver `id=<ID> name=Planta Sur owner=<EMAIL>`.

Consulta su detalle con el `<ID>` obtenido:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend python manage.py company show --id <ID>
```

Deberías ver `id=<ID> name=Planta Sur`, la sección `properties:` con
`ubicacion (string)=Valencia`, `empleados (int)=25` y `web (link)=https://planta.example.com`,
seguida de `members:` con `<EMAIL> role=owner`. Si intentas crear otra con
`--property "web:link:javascript:alert(1)"`, el comando falla y no crea la empresa.

Tests:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend pytest apps/companies
```

## Líneas

490 (código y tests, sin `specs/` ni `.md`; excepción ≤ 500 documentada en `tasks.md` por ser la
migración, los 5 tipos de validación, la matriz de tests y su verificación CLI en un único corte
vertical).

## Pendiente

- Validación estricta: falta el test de mutación de T-004 y T-005 (no hay entorno con Docker en esta
  máquina).
