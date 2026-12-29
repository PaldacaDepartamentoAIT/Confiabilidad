# E-01b Comprobación y aceptación de invitaciones desde dominio y CLI

Rama: `feat/invitacion-organizacion-aceptar-cli` → `feat/invitacion-organizacion`
PR: pendiente

## Qué se hizo

- Servicios `check_invitation` (validación previa sin revelar correo ni existencia de cuenta,
  rechazando enlaces inexistentes, caducados, sustituidos o consumidos) y `accept_invitation`
  (incorporación atómica con rol `member`, comprobación insensible a mayúsculas del correo invitado,
  conflicto ante otro correo, e idempotencia si el usuario autenticado vuelve a abrir un enlace ya
  aceptado por él mismo mientras siga siendo miembro).
- Nuevos subcomandos `manage.py company check-invite` y `manage.py company accept-invite` para
  ejercitar el flujo completo desde consola (P-03).

## Tareas

| ID | Título | Commit |
|----|--------|--------|
| T-002b | Servicios de comprobación (`check_invitation`) y aceptación (`accept_invitation`) de invitaciones | `f7bab82e` |
| T-003b | Subcomandos CLI `check-invite` y `accept-invite` en `manage.py company` | `bb402c76` |

## Cómo ejecutarlo y probarlo

Levanta los servicios (en el VPS añade `-f docker/docker-compose.remote.yml`):

```bash
docker compose -f docker/docker-compose.yml up -d
```

Emite una invitación con una cuenta dueña hacia una segunda cuenta activa (`<COMPANY_ID>`,
`<OWNER_EMAIL>` e `<INVITED_EMAIL>` corresponden a tus datos):

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py company invite --company-id <COMPANY_ID> --owner <OWNER_EMAIL> --email <INVITED_EMAIL>
```

Deberías ver `id=<INVITE_ID> company_id=<COMPANY_ID> email=<INVITED_EMAIL> token=<TOKEN>`.

Comprueba el token recibido antes de aceptarlo (`<TOKEN>` sale del paso anterior):

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py company check-invite --token <TOKEN>
```

Deberías ver `valid=true company_id=<COMPANY_ID>`.

Acepta la invitación con el usuario invitado:

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py company accept-invite --token <TOKEN> --email <INVITED_EMAIL>
```

Deberías ver `company_id=<COMPANY_ID> role=member already_member=false` (y `already_member=true` si
repites el comando con el mismo usuario; con otro correo distinto falla por conflicto de correo).

Comprueba la lista de miembros de la organización:

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py company show --id <COMPANY_ID>
```

Deberías ver al usuario `<INVITED_EMAIL>` listado con `role=member`.

Tests automatizados:

```bash
docker compose -f docker/docker-compose.yml exec backend pytest apps/companies
```

## Líneas

239 (código y tests, sin `specs/` ni `.md`).
