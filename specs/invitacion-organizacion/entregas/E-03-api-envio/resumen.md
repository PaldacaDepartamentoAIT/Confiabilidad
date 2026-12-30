# E-03 API dual (`browser/v1` y `app/v1`) de envío de invitaciones y límite por IP

Rama: `feat/invitacion-organizacion-api-envio` → `feat/invitacion-organizacion`
PR: pendiente

## Qué se hizo

- Nuevas variables configurables `COMPANY_INVITATION_EXPIRY_DAYS` (7 por defecto) y
  `COMPANY_INVITE_RATE_IP_PER_HOUR` (60 por defecto) junto al limitador deslizante en caché
  `check_invite_ip` (`throttling.py`).
- Validación y normalización de correo (`validate_invitation_create_payload`) y catálogo de mensajes
  localizados en `es`, `pt-BR` y `en` (`messages.py`).
- Endpoints duales `POST /api/browser/v1/companies/<company_id>/invitations` (cookie + CSRF) y
  `POST /api/app/v1/companies/<company_id>/invitations` (`X-Session-Token`): exigen sesión con
  términos aceptados, restringen al dueño (`403 company_owner_required`), rechazan correos que ya son
  miembros (`400 already_member`), aplican el límite por IP (`429` con `Retry-After`) y devuelven
  `201` neutro sin revelar si el destinatario tiene cuenta registrada.

## Tareas

| ID | Título | Commit |
|----|--------|--------|
| T-006 | Configuración de vigencia/límite por IP y limitador deslizante en caché para invitaciones | `2d8e51e7` |
| T-007 | Mensajes localizados (`es`, `pt-BR`, `en`) y serializador de emisión de invitaciones | `2f401101` |
| T-008 | API dual `POST /api/{browser,app}/v1/companies/<company_id>/invitations` | `c2f10839` |

## Cómo ejecutarlo y probarlo

Levanta o reinicia los servicios del VPS:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d
```

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml restart backend worker
```

Inicia sesión por API como dueño para obtener `<SESSION_TOKEN>` (`<OWNER_EMAIL>` y
`<OWNER_PASSWORD>` son las credenciales del dueño):

```bash
curl -s -X POST http://127.0.0.1:8001/api/app/v1/auth/login -H "Content-Type: application/json" -d '{"email":"<OWNER_EMAIL>","password":"<OWNER_PASSWORD>","language":"es"}'
```

Deberías ver un JSON con `session_token` (`<SESSION_TOKEN>`).

Envía una invitación para una organización de la que seas dueño (`<COMPANY_ID>` es su ID y
`<INVITED_EMAIL>` el correo destino):

```bash
curl -i -X POST http://127.0.0.1:8001/api/app/v1/companies/<COMPANY_ID>/invitations -H "Content-Type: application/json" -H "X-Session-Token: <SESSION_TOKEN>" -d '{"email":"<INVITED_EMAIL>","language":"es"}'
```

Deberías ver `HTTP/1.1 201 Created` y `{"message":"La invitación fue enviada."}` (idéntico tenga o
no cuenta ese correo). Si envías el correo de un miembro actual verás `400 Bad Request` con código
`already_member`; si usas la sesión de un miembro que no es dueño verás `403 Forbidden` con
`company_owner_required`.

Tests automatizados:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend pytest apps/companies
```

## Líneas

412 (código y tests, sin `specs/` ni `.md`; excepción ≤ 500 por reunir en una sola entrega
verificable el limitador por IP, los mensajes en 3 idiomas, el serializador y las vistas duales con
sus pruebas).
