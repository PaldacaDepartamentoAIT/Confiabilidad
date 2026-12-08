# Entrega E-01b · Endpoint público de solicitud de restablecimiento (web y app)

Rama: `feat/cambio-contrasena-flujo-endpoint-solicitud` · PR: pendiente ·
Líneas de código y tests: 267 (límite: 400).

## Qué se hizo
- **Serializador y vistas públicas de solicitud** (`RF-002`, `RF-003`, `RF-018`, `RF-021`, `RF-022`): se añadieron `PasswordResetStartSerializer`, `AppPasswordResetStartView` y `BrowserPasswordResetStartView` en `backend/apps/accounts/api/password_reset_views.py` y se registraron `/api/browser/v1/password-reset` (con protección CSRF) y `/api/app/v1/password-reset` (sin CSRF) en `backend/apps/accounts/api/urls.py`.
- **Respuesta neutra y protección de cuota**: el endpoint comprueba primero el límite por IP sin gastar cuota si la petición es rechazada, valida únicamente el formato sintáctico del correo (sin consultar cuentas), aplica después el límite por pareja correo+IP y devuelve siempre `202 Accepted` con `public_id` y el mensaje neutro traducido (`es`, `pt-BR`, `en`), sin crear `PasswordResetRequest` para correos inexistentes o cuentas inactivas.
- **Tests añadidos**: `backend/apps/accounts/tests/test_password_reset_start_api.py` (14 tests cubriendo cuenta activa, correo inexistente, cuenta inactiva, CSRF en navegador sin gastar cuota IP, exención de CSRF en app, errores de validación en el idioma de la petición, cuerpos ilegibles y límites de frecuencia independientes del registro).

## Tareas
El detalle de cada tarea, con su «Hecho cuando», está en [`tasks.md`](../../tasks.md).

| Tarea | Título | Commit |
|---|---|---|
| T-003 | Endpoint público de solicitud de restablecimiento (web y app) | `c5e2de0` |

## Cómo ejecutarlo y probarlo
Desde la raíz del repositorio, en un entorno con Docker, PostgreSQL y Redis disponibles (usando `docker-compose.remote.yml` y `BACKEND_PORT=8002` para no ocupar el puerto `8000`).

Levanta los servicios necesarios y aplica migraciones:
```bash
BACKEND_PORT=8002 docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d db redis backend worker
```
Deberías ver los cuatro servicios en marcha, con `backend` escuchando en `127.0.0.1:8002`.

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend python manage.py migrate
```
Deberías ver las migraciones aplicadas sin errores.

Ejecuta los tests de esta entrega (sin umbral global de cobertura por ser una ejecución parcial) y las comprobaciones de tipos, lint y formato:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend pytest --no-cov apps/accounts/tests/test_password_reset_start_api.py
```
Deberías ver los 14 tests en verde.

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend sh -c "mypy . && ruff check . && black --check ."
```
Deberías ver la salida limpia sin errores.

Crea (o reutiliza) el usuario de prueba `test@example.com` y prueba la solicitud real con `curl` tanto para un correo existente como para uno inexistente:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend python manage.py seed_test_user
```
Deberías ver `Usuario de prueba creado: test@example.com` (o que ya existía).

```bash
curl -i -s -X POST http://127.0.0.1:8002/api/app/v1/password-reset -H "Content-Type: application/json" -d '{"email":"test@example.com","language":"es"}'
```
Deberías ver `HTTP/1.1 202 Accepted` con un JSON `{"public_id": "...", "message": "Si existe una cuenta activa con este correo..."}`.

```bash
curl -i -s -X POST http://127.0.0.1:8002/api/app/v1/password-reset -H "Content-Type: application/json" -d '{"email":"noexiste@example.com","language":"es"}'
```
Deberías ver el mismo `HTTP/1.1 202 Accepted`, `public_id` y el mismo mensaje neutro.

Revisa la salida del `worker` para comprobar que el código de 6 dígitos solo se emitió para `test@example.com`:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml logs --tail=60 worker
```
Deberías ver el correo saliente con el código de 6 dígitos y el enlace `/password-reset/continue#<PUBLIC_ID>` para `test@example.com`, y ningún correo para `noexiste@example.com`.

Comprueba que no se creó `PasswordResetRequest` para el correo inexistente y que repetir la petición antes de 60 segundos devuelve `429`:
```bash
curl -i -s -X POST http://127.0.0.1:8002/api/app/v1/password-reset -H "Content-Type: application/json" -d '{"email":"noexiste@example.com","language":"es"}'
```
Deberías ver `HTTP/1.1 429 Too Many Requests` con cabecera `Retry-After` y el mensaje de espera.

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend python manage.py shell -c "from apps.accounts.models import PasswordResetRequest; print('reset_requests_noexiste:', PasswordResetRequest.objects.filter(user__email='noexiste@example.com').count())"
```
Deberías ver `reset_requests_noexiste: 0`.
