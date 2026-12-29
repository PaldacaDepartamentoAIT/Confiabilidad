# E-02 Envío asíncrono de correo de invitación localizado (`es`, `pt-BR`, `en`)

Rama: `feat/invitacion-organizacion-correo` → `feat/invitacion-organizacion`
PR: pendiente

## Qué se hizo

- Plantillas de correo de invitación en `es`, `pt-BR` y `en` (`invitation_emails.py`) que incluyen
  el nombre de la organización (sin saltos de línea en el asunto) y el enlace
  `${FRONTEND_BASE_URL}/companies/invite#<TOKEN>`.
- Tarea Celery `apps.companies.tasks.send_invitation_email` con verificación previa de estado
  `pending`, vigencia y huella HMAC del token, reintentos con espera exponencial ante fallos
  temporales y descarte en rechazos SMTP permanentes 5xx sin registrar nunca el token en claro en
  los logs.
- Conexión con `transaction.on_commit` en `create_invitation` para que el correo solo se encole al
  confirmarse la transacción, más la opción `--locale` en `manage.py company invite`.

## Tareas

| ID | Título | Commit |
|----|--------|--------|
| T-004 | Plantillas de correo localizadas (`es`, `pt-BR`, `en`) y tarea Celery de entrega | `3804b76c` |
| T-005 | Despacho asíncrono tras commit al emitir invitación y opción `--locale` en CLI | `9caaccef` |

## Cómo ejecutarlo y probarlo

Levanta o reinicia los servicios incluido el worker de Celery (si ya estaba corriendo antes de
cambiar de rama, reiniciar `worker` carga el nuevo módulo `apps.companies.tasks`; fuera del VPS
omite `-f docker/docker-compose.remote.yml`):

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d
```

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml restart worker
```

Emite una invitación indicando el idioma deseado (`<COMPANY_ID>`, `<OWNER_EMAIL>` e
`<INVITED_EMAIL>` corresponden a tus datos):

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend python manage.py company invite --company-id <COMPANY_ID> --owner <OWNER_EMAIL> --email <INVITED_EMAIL> --locale es
```

Deberías ver `id=<INVITE_ID> company_id=<COMPANY_ID> email=<INVITED_EMAIL> token=<TOKEN>`.

Consulta los logs del worker (o la bandeja del proveedor de correo configurado en el entorno):

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml logs --tail 40 worker
```

Deberías ver la ejecución de `apps.companies.tasks.send_invitation_email` y el correo entregado
para `<INVITED_EMAIL>` con el nombre de la organización y el enlace `/companies/invite#<TOKEN>`
(sin enviar ningún correo si sustituyes la invitación antes de que salga).

Tests automatizados:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend pytest apps/companies/tests/test_invitation_emails.py
```

## Líneas

265 (código y tests, sin `specs/` ni `.md`).
