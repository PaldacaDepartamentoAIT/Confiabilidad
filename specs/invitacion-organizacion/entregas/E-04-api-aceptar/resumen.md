# E-04 API dual de comprobación previa y aceptación de invitaciones

Rama: `feat/invitacion-organizacion-api-aceptar` → `feat/invitacion-organizacion`
PR: pendiente

## Qué se hizo

- Mensajes localizados (`es`, `pt-BR`, `en`) para enlace inválido/caducado (`invitation_invalid`) y
  conflicto de correo (`invitation_email_mismatch`), junto al validador
  `validate_invitation_token_payload` (`serializers.py`, `messages.py`).
- Endpoints duales `POST /api/{browser,app}/v1/companies/invitations/check` (público, con CSRF en
  `browser/v1`) que responden `200 {"valid": true}` si la invitación está vigente sin revelar correo
  ni datos de cuenta, o `404 invitation_invalid` si no existe, caducó, fue sustituida o consumida.
- Endpoints duales `POST /api/{browser,app}/v1/companies/invitations/accept` que exigen sesión y
  términos aceptados (`401` / `403 terms_required`), devuelven `403 invitation_email_mismatch` si el
  correo de la sesión difiere del invitado, devuelven `200` con `company_id`, `company_name`,
  `role` y `already_member` al incorporar o al reabrir un enlace ya aceptado por el mismo miembro,
  y `404` si la invitación es inválida, caducada o sustituida.

## Tareas

| ID | Título | Commit |
|----|--------|--------|
| T-009 | Mensajes y serializadores de comprobación previa y aceptación de invitaciones | `c45a7c75` |
| T-010 | API dual `POST /api/{browser,app}/v1/companies/invitations/{check,accept}` | `35c8400f` |

## Cómo ejecutarlo y probarlo

Levanta o reinicia los servicios:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d
```

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml restart backend
```

Comprueba el puerto real publicado para `backend` (`<PORT>`, normalmente `8001`):

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml port backend 8000
```

Deberías ver `127.0.0.1:<PORT>`.

Emite una invitación por CLI para obtener `<TOKEN>` (`<COMPANY_ID>`, `<OWNER_EMAIL>` e
`<INVITED_EMAIL>` son tus datos):

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend python manage.py company invite --company-id <COMPANY_ID> --owner <OWNER_EMAIL> --email <INVITED_EMAIL>
```

Deberías ver `id=<INVITE_ID> company_id=<COMPANY_ID> email=<INVITED_EMAIL> token=<TOKEN>`.

Comprueba el token sin iniciar sesión (`<PORT>` y `<TOKEN>` salen de los pasos anteriores):

```bash
curl -i -X POST http://127.0.0.1:<PORT>/api/app/v1/companies/invitations/check -H "Content-Type: application/json" -d '{"token":"<TOKEN>"}'
```

Deberías ver `HTTP/1.1 200 OK` y `{"valid":true}` (y `404` con `invitation_invalid` si envías un
token inventado o caducado).

Inicia sesión como `<INVITED_EMAIL>` para obtener `<SESSION_TOKEN>` (`<INVITED_PASSWORD>` es su
contraseña):

```bash
curl -i -X POST http://127.0.0.1:<PORT>/api/app/v1/auth/login -H "Content-Type: application/json" -d '{"email":"<INVITED_EMAIL>","password":"<INVITED_PASSWORD>","language":"es"}'
```

Deberías ver `HTTP/1.1 200 OK` y el campo `session_token` (`<SESSION_TOKEN>`).

Acepta la invitación (`<SESSION_TOKEN>` y `<TOKEN>` salen de los pasos anteriores):

```bash
curl -i -X POST http://127.0.0.1:<PORT>/api/app/v1/companies/invitations/accept -H "Content-Type: application/json" -H "X-Session-Token: <SESSION_TOKEN>" -d '{"token":"<TOKEN>"}'
```

Deberías ver `HTTP/1.1 200 OK` con `company_id`, `company_name`, `"role":"member"` y
`"already_member":false` (si lo repites con la misma sesión verás `"already_member":true`; con la
sesión de otra cuenta antes de aceptarla verás `403 Forbidden` con `invitation_email_mismatch`).

Tests automatizados:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend pytest apps/companies
```

## Líneas

383 (código y tests, sin `specs/` ni `.md`).
