# Entrega E-03 · Equivalencia estricta entre solicitud y plaza, y limpieza automática programada

Rama: `feat/cambio-contrasena-flujo-equivalencia-y-purga` · PR: pendiente ·
Líneas de código y tests: 328 (límite: 400).

## Qué se hizo
- **Suite de equivalencia estricta en la API** (`RF-003`, `RF-016`, `RF-017`): se añadió `backend/apps/accounts/tests/test_password_reset_flow_equivalence.py` comprobando que una solicitud real cuyo código no se acierta, una plaza de correo inexistente y una plaza de cuenta inactiva devuelven exactamente el mismo código HTTP, cuerpo JSON, cabeceras, cookies y realizan el mismo número de consultas a la base de datos (`CaptureQueriesContext`) en `status`, `verify`, `resend`, `complete`, bloqueo tras 5 intentos, tope de 5 reenvíos y reemplazo por solicitud repetida.
- **Limpieza programada a las 24 h** (`RF-017`, `RF-020`, `RF-023`): se implementó `password_reset.purge_stale()` en `backend/apps/accounts/password_reset.py` (borrando en una sola transacción `PasswordResetRequest` y `PhantomProcess(purpose="password_reset")` cuyo código caducó hace al menos `conf.purge_after()`), junto con la tarea `purge_stale_password_resets` en `backend/apps/accounts/tasks.py` y sus tests en `backend/apps/accounts/tests/test_password_reset_purge_stale.py`.
- **Integración con mantenimiento y Beat** (`RF-020`): se añadió `PURGE_STALE_PASSWORD_RESETS` a `MaintenanceTaskName` en `backend/apps/core/models.py`, su migración `backend/apps/core/migrations/0004_alter_maintenance_task_name_choices.py`, su registro en `backend/apps/core/management/commands/maintenance_tasks.py`, su programación horaria en `CELERY_BEAT_SCHEDULE` (`backend/config/settings.py`) y los casos correspondientes en `backend/apps/core/tests/test_maintenance_tasks.py` y `backend/apps/core/tests/test_maintenance_worker_e2e.py`.

## Tareas
El detalle de cada tarea, con su «Hecho cuando», está en [`tasks.md`](../../tasks.md).

| Tarea | Título | Commit |
|---|---|---|
| T-007 | Suite de equivalencia estricta entre solicitud real y plaza en la API | `5aabab9` |
| T-008 | Servicio y tarea Celery de limpieza programada de solicitudes y plazas | `c862521` |
| T-009 | Registro en mantenimiento, migración de `core` y programación horaria en Beat | `0f627d6` |

## Cómo ejecutarlo y probarlo
Desde la raíz del repositorio, en un entorno con Docker, PostgreSQL y Redis disponibles (usando `docker-compose.remote.yml` para evitar el puerto `8000`).

Levanta PostgreSQL y Redis y aplica la nueva migración de `core`:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d db redis
```
Deberías ver `db` y `redis` en marcha.

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml run --rm backend python manage.py migrate
```
Deberías ver `Applying core.0004_alter_maintenance_task_name_choices... OK`.

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml run --rm backend python manage.py makemigrations --check --dry-run
```
Deberías ver `No changes detected`.

Ejecuta los tests de equivalencia, purga y mantenimiento (sin umbral global por ser una ejecución parcial) y comprueba tipos, lint y formato:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml run --rm backend pytest --no-cov apps/accounts/tests/test_password_reset_flow_equivalence.py apps/accounts/tests/test_password_reset_purge_stale.py apps/core/tests/test_maintenance_tasks.py apps/core/tests/test_maintenance_command.py
```
Deberías ver todos los tests en verde.

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml run --rm backend sh -c "mypy . && ruff check . && black --check ."
```
Deberías ver la salida limpia sin errores.

Ejecuta manualmente la tarea de mantenimiento desde consola y consulta su estado registrado:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml run --rm backend python manage.py maintenance_tasks run purge_stale_password_resets
```
Deberías ver `completed purge_stale_password_resets: deleted=<N>`.

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml run --rm backend python manage.py maintenance_tasks status
```
Deberías ver `purge_stale_password_resets: status=success deleted=<N> ...` en la sección `CURRENT STATUS`.
