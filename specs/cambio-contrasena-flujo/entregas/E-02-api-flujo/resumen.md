# Entrega E-02 · Operaciones de flujo en el servicio `password_reset` y helpers compartidos

Rama: `feat/cambio-contrasena-flujo-api-flujo` · PR: pendiente ·
Líneas de código y tests: 390 (límite: 400).

## Qué se hizo
- **Helpers compartidos de flujo** (`RF-006`, `RF-007`, `RF-008`, `RF-009`, `RF-010`, `RF-013`): se añadieron en `backend/apps/accounts/processes.py` `ProcessStatus`, `FlowResendRefusal`, `PasswordRejected`, `read_status`, `can_flow_resend` y `verify_flow_code` para compartir las reglas comunes de estado, espera de reenvío y reaceptación de códigos validados sin duplicar lógica.
- **Operaciones de flujo en `password_reset.py`** (`RF-006`…`RF-010`, `RF-012`…`RF-014`, `RF-017`): se implementaron `status`, `verify_code`, `resend_code` (con `keep_deadline` en `reissue_code`), `complete_with_code` (bloqueo en orden `slot -> user -> request` idéntico al de plaza, exigiendo código validado y conservándolo ante error de política de contraseña, cerrando todas las sesiones vía `password_reset_completed`), e inicialización uniforme `last_sent_at=None` tanto en solicitud real (`_issue`) como en plaza (`_leave_as_issued`) para que el primer reenvío sea inmediato. Se preservó intacto el contrato de consola (`verify`, `resend`, `complete` de `manage.py password_reset`).
- **Tests añadidos**: `backend/apps/accounts/tests/test_password_reset_flow_service.py` (7 tests cubriendo estado inicial en solicitud y plaza, reaceptación de código validado, bloqueo tras 5 fallos, reenvío con espera/tope/`keep_deadline`, compleción exigiendo código validado, conservación del código ante política débil, periodo de gracia, cuenta deshabilitada e IDs desconocidos).

## Tareas
El detalle de cada tarea, con su «Hecho cuando», está en [`tasks.md`](../../tasks.md).

| Tarea | Título | Commit |
|---|---|---|
| T-004 | Helpers compartidos de flujo y servicio API en `password_reset.py` | `797e93e` |

## Cómo ejecutarlo y probarlo
Desde la raíz del repositorio, en un entorno con Docker, PostgreSQL y Redis disponibles (usando `docker-compose.remote.yml` para evitar el puerto `8000`).

Levanta PostgreSQL y Redis:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d db redis
```
Deberías ver ambos servicios en marcha.

Ejecuta los tests nuevos junto a los de servicio, consola y registro existentes (sin umbral global por ser una ejecución parcial):
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml run --rm backend pytest --no-cov apps/accounts/tests/test_password_reset_flow_service.py apps/accounts/tests/test_password_reset_service.py apps/accounts/tests/test_password_reset_command.py
```
Deberías ver todos los tests en verde.

Comprueba tipos, lint y formato en el backend:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml run --rm backend sh -c "mypy . && ruff check . && black --check ."
```
Deberías ver la salida limpia sin errores.

Prueba manualmente desde `manage.py shell` que el flujo de servicio verifica el código, lo reacepta, valida contraseña débil sin consumir intentos, completa el cambio y cierra todas las sesiones (`UserSession`):
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml run --rm backend python manage.py seed_test_user
```
Deberías ver creado (o existente) el usuario `test@example.com`.

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml run --rm backend python manage.py shell -c "from django.core.management import call_command; from apps.accounts import password_reset; from apps.accounts.models import User, UserSession; from apps.emails.models import OutboundEmail; from apps.core import fingerprints; call_command('seed_test_user'); u = User.objects.get(email='test@example.com'); UserSession.objects.create(user=u, session_key='demo-session-key-hash', ip='127.0.0.1'); s = password_reset.start(email=u.email); password_reset.resolve_password_reset(s.public_id); mail = OutboundEmail.objects.filter(public_id=s.public_id, masked_code__isnull=False).latest('pk'); code = fingerprints.unmask_code(mail.masked_code, mail.code_nonce); print('status:', password_reset.status(public_id=s.public_id)); print('verify1:', password_reset.verify_code(public_id=s.public_id, code=code)); print('verify2:', password_reset.verify_code(public_id=s.public_id, code=code)); print('weak:', password_reset.complete_with_code(public_id=s.public_id, code=code, password='short')); print('complete:', type(password_reset.complete_with_code(public_id=s.public_id, code=code, password='NuevaClaveSegura#2026')).__name__); print('sessions_left:', UserSession.objects.filter(user=u).count())"
```
Deberías ver `resend_in=0` en `status`, `verify1: VerifyResult.VERIFIED`, `verify2: VerifyResult.VERIFIED`, `weak: PasswordRejected(...)`, `complete: Completed` y `sessions_left: 0`.
