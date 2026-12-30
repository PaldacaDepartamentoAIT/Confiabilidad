# E-01 Emisión y reemplazo de invitaciones desde dominio y CLI

Rama: `feat/invitacion-organizacion-dominio-cli` → `feat/invitacion-organizacion`
PR: pendiente

## Qué se hizo

- Nuevo modelo `CompanyInvitation` (`0005_company_invitation`) con rol `member`, estados `pending`,
  `accepted` y `replaced`, caducidad de 7 días por defecto, huella HMAC-SHA256 del token sin guardar
  el token en claro, e índice único condicional por `(company, Lower(email))` para invitaciones
  pendientes.
- Servicio atómico `create_invitation` que restringe el envío al dueño de la organización, rechaza
  correos con formato inválido o que ya pertenecen a un miembro actual (incluido el dueño), sustituye
  la invitación pendiente previa si existía y devuelve el token opaco generado.
- Nuevo subcomando `manage.py company invite` que permite emitir invitaciones desde consola
  (P-03).
- Al medir la entrega completa con comprobación y aceptación sumaba 823 líneas (> 500), por lo que
  se dividió en `E-01` (emisión y reemplazo) y `E-01b` (comprobación y aceptación en servicio y
  CLI `check-invite` / `accept-invite`).

## Tareas

| ID | Título | Commit |
|----|--------|--------|
| T-001 | Modelo `CompanyInvitation`, migración y huella HMAC de token | `232f0def` |
| T-002 | Servicios de creación, reemplazo, comprobación y aceptación de invitaciones (`create_invitation` en E-01; `e8d0012e` acota a emisión) | `20137a09` |
| T-003 | Subcomandos CLI `invite`, `check-invite` y `accept-invite` en `manage.py company` (`invite` en E-01; `e8d0012e` acota a `invite`) | `cf23f434` |

## Cómo ejecutarlo y probarlo

Levanta los servicios (en el VPS añade `-f docker/docker-compose.remote.yml`):

```bash
docker compose -f docker/docker-compose.yml up -d
```

Aplica las migraciones:

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py migrate
```

Crea una organización con una cuenta activa existente (`<OWNER_EMAIL>` es el correo de la cuenta dueña):

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py company create --email <OWNER_EMAIL> --name "Planta Demo"
```

Deberías ver `id=<COMPANY_ID> name=Planta Demo owner=<OWNER_EMAIL>`.

Emite una invitación para otro correo (`<COMPANY_ID>` sale del paso anterior y `<INVITED_EMAIL>` es el correo al que quieres invitar):

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py company invite --company-id <COMPANY_ID> --owner <OWNER_EMAIL> --email <INVITED_EMAIL>
```

Deberías ver `id=<INVITE_ID> company_id=<COMPANY_ID> email=<INVITED_EMAIL> token=<TOKEN>`. Si repites el comando con el mismo correo, genera un token distinto y marca la invitación anterior como `replaced`; si intentas invitar al propio `<OWNER_EMAIL>` o con un correo no dueño, falla con error sin crear invitación.

Tests automatizados y comprobaciones estáticas:

```bash
docker compose -f docker/docker-compose.yml exec backend pytest apps/companies
```

## Líneas

478 (código y tests, sin `specs/` ni `.md`; excepción ≤ 500 por incluir la migración autogenerada `0005_company_invitation.py` de 100 líneas junto al modelo, servicio y CLI `invite`).
