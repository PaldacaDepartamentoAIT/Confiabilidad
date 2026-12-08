# Entrega E-02b · Tarea de reenvío y endpoints públicos de estado, verificación, reenvío y compleción

Rama: `feat/cambio-contrasena-flujo-endpoints-flujo` · PR: pendiente ·
Líneas de código y tests: 391 (límite: 400).

## Qué se hizo
- **Tarea de reenvío del flujo y generalización de `_FlowView`** (`RF-010`, `RF-019`): se añadió `reissue_password_reset_flow_code` en `backend/apps/accounts/tasks.py` invocando `password_reset.reissue_code(..., keep_deadline=True)`, y se extrajo `check_ip_limit(ip)` en `_FlowView` (`backend/apps/accounts/api/flow_views.py`) para parametrizar el limitador por IP sin duplicar validaciones de cuerpo ni comprobación de `public_id`.
- **Endpoints públicos del flujo de restablecimiento** (`RF-006`…`RF-010`, `RF-012`…`RF-014`, `RF-016`, `RF-019`, `RF-021`, `RF-022`): se añadieron `status`, `verify`, `resend` y `complete` en variantes `browser/v1/` (con CSRF) y `app/v1/` (sin CSRF) en `backend/apps/accounts/api/password_reset_views.py` y `backend/apps/accounts/api/urls.py`, con límite independiente de 60 peticiones/hora por IP (excluyendo `status`), soporte en `es`/`pt-BR`/`en`, conservación del código ante fallo de política de contraseña, `404` para IDs desconocidos o de registro y revocación inmediata de todas las sesiones web y de aplicación al completar.
- **Tests añadidos**: `backend/apps/accounts/tests/test_password_reset_flow_tasks.py` (3 tests) y `backend/apps/accounts/tests/test_password_reset_flow_api.py` (8 tests cubriendo CSRF, bloqueo tras 5 fallos en 3 idiomas, reenvío inmediato inicial + espera de 60 s + tope 5, compleción exigiendo código validado y cerrando sesiones cookie + `X-Session-Token`, IDs inválidos/de registro y límite de flujo IP).

## Tareas
El detalle de cada tarea, con su «Hecho cuando», está en [`tasks.md`](../../tasks.md).

| Tarea | Título | Commit |
|---|---|---|
| T-005 | Tarea de reenvío del flujo y generalización del límite en `_FlowView` | `886a6bb` |
| T-006 | Endpoints públicos de estado, verificación, reenvío y compleción (web y app) | `7e4e13d` |

## Cómo ejecutarlo y probarlo
Desde la raíz del repositorio, en un entorno con Docker, PostgreSQL y Redis disponibles (usando `docker-compose.remote.yml` y `BACKEND_PORT=8002` para no ocupar el puerto `8000`).

Levanta los servicios necesarios:
```bash
BACKEND_PORT=8002 docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d db redis backend worker
```
Deberías ver los cuatro servicios en marcha con `backend` en `127.0.0.1:8002`.

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend pytest --no-cov apps/accounts/tests/test_password_reset_flow_tasks.py apps/accounts/tests/test_password_reset_flow_api.py apps/accounts/tests/test_registration_flow_api.py
```
Deberías ver todos los tests en verde.

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend sh -c "mypy . && ruff check . && black --check ."
```
Deberías ver la salida limpia sin errores.

Recorre el flujo completo por HTTP con `curl`, comprobando también que una sesión activa queda invalidada al completar:

1. Crea (o reutiliza) el usuario de prueba e inicia sesión como cliente de app (sustituye `<SESSION_TOKEN>` por el campo `session_token` devuelto):
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend python manage.py seed_test_user
```
```bash
curl -s -X POST http://127.0.0.1:8002/api/app/v1/auth/login -H "Content-Type: application/json" -d '{"email":"test@example.com","password":"test-password-123"}'
```
Deberías ver `200 OK` con `session_token`.

2. Solicita el restablecimiento (guarda `<PUBLIC_ID>` de la respuesta) y lee `<CODE>` en la salida del `worker`:
```bash
curl -s -X POST http://127.0.0.1:8002/api/app/v1/password-reset -H "Content-Type: application/json" -d '{"email":"test@example.com","language":"es"}'
```
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml logs --tail=60 worker
```
Deberías ver el `public_id` devuelto y el código de 6 dígitos en el correo del `worker`.

3. Consulta el estado, verifica el código y completa el cambio de contraseña:
```bash
curl -s -X POST http://127.0.0.1:8002/api/app/v1/password-reset/status -H "Content-Type: application/json" -d '{"public_id":"<PUBLIC_ID>"}'
```
Deberías ver `code_expires_in` (~900 s), `resend_in: 0`, `resends_left: 5`, `locked: false`, `expired: false`.

```bash
curl -s -X POST http://127.0.0.1:8002/api/app/v1/password-reset/verify -H "Content-Type: application/json" -d '{"public_id":"<PUBLIC_ID>","code":"<CODE>"}'
```
Deberías ver `{"result":"verified"}`.

```bash
curl -s -X POST http://127.0.0.1:8002/api/app/v1/password-reset/complete -H "Content-Type: application/json" -d '{"public_id":"<PUBLIC_ID>","code":"<CODE>","password":"NuevaClaveSegura#2026"}'
```
Deberías ver `{"result":"password_reset"}`.

4. Comprueba que el `<SESSION_TOKEN>` anterior quedó invalidado (`401`) y que puedes iniciar sesión con la nueva contraseña:
```bash
curl -i -s http://127.0.0.1:8002/api/app/v1/auth/session -H "X-Session-Token: <SESSION_TOKEN>"
```
Deberías ver `HTTP/1.1 401 Unauthorized`.

```bash
curl -s -X POST http://127.0.0.1:8002/api/app/v1/auth/login -H "Content-Type: application/json" -d '{"email":"test@example.com","password":"NuevaClaveSegura#2026"}'
```
Deberías ver `200 OK` con un nuevo `session_token`.
