# Entrega E-04b · Tareas Celery Beat, disparo asíncrono CLI y panel Admin de solo lectura

Rama: `feat/respaldos-base-datos-celery-y-admin` · PR:
[PaldacaDepartamentoAIT/Confiabilidad#198](https://github.com/PaldacaDepartamentoAIT/Confiabilidad/pull/198) ·
Líneas de código y tests: 397 (límite: 400).

## Qué se hizo
- **Tareas Celery de respaldos y vigilancia** (`RF-001`, `RF-006`, `RF-007`): se creó `backend/apps/backups/tasks.py` con `run_scheduled_backup`, `run_scheduled_restore_verification` y `check_backup_windows`.
- **Panel Django Admin de solo lectura** (`RF-005`, `RF-006`, `RF-007`, `RF-008`): se creó `backend/apps/backups/admin.py` registrando `BackupRecordAdmin`, `BackupExecutionAdmin` y `BackupAlertAdmin` en solo lectura, con filtro `VerifiedRecoveryFilter` (`verified_for_recovery` excluyendo respaldos nunca verificados o ya purgados) y `AlertStateFilter` (`open` / `resolved`).
- **Programación en Celery Beat y disparo asíncrono por CLI** (`RF-001`, `RF-006`, `RF-007`, `RF-008`): se registraron `backups-run-automatic`, `backups-run-restore-verify` y `backups-check-overdue-windows` en `CELERY_BEAT_SCHEDULE` dentro de `backend/config/settings.py` y se añadió `--async` a `manage.py db_backup backup` y `manage.py db_backup verify-restore`.
- **Tests añadidos**: `backend/apps/backups/tests/test_tasks_and_admin.py` y `backend/apps/backups/tests/test_beat_and_cli_status.py`.

## Tareas
El detalle de cada tarea, con su «Hecho cuando», está en [`tasks.md`](../../tasks.md).

| Tarea | Título | Commit |
|---|---|---|
| T-009 | Implementar tareas Celery (`run_scheduled_backup`, `run_scheduled_restore_verification`, `check_backup_windows`) y panel Admin de solo lectura | `97e1294` |
| T-010 | Registrar tareas en `CELERY_BEAT_SCHEDULE` y completar subcomandos CLI (`status`, `check-windows`, `--async`) | `f70e461` |

## Cómo ejecutarlo y probarlo
Desde la raíz del repositorio (`~/Confiabilidad` en el VPS con `COMPOSE_FILE` configurado según [README.md](../../../../README.md)).

### Verificación real con Celery Worker/Beat y CLI `--async`
Recarga `backend`, `worker` y `beat` para cargar las nuevas tareas y el calendario Beat:
```bash
docker compose up -d --build backend worker beat
```
Deberías ver los tres servicios reconstruidos y en estado running/healthy.

Encola un respaldo asíncrono y una verificación asíncrona mediante Celery:
```bash
docker compose exec backend python manage.py db_backup backup --async && docker compose exec backend python manage.py db_backup verify-restore --async
```
Deberías ver `Enqueued backup task: <TASK_ID>` y `Enqueued restore verification task: <TASK_ID>`.

Consulta las trazas recientes del worker para confirmar su ejecución en segundo plano y revisa `db_backup status`:
```bash
docker compose logs --tail=30 worker && docker compose exec backend python manage.py db_backup status
```
Deberías ver ambas tareas completadas (`succeeded`) en `worker` y los estados actualizados en `status`.

### Verificación real de programación Beat y panel Django Admin
Verifica en Django que `CELERY_BEAT_SCHEDULE` contiene las tres tareas periódicas:
```bash
docker compose exec backend python manage.py shell -c "from django.conf import settings; print([k for k in settings.CELERY_BEAT_SCHEDULE if k.startswith('backups-')])"
```
Deberías ver `['backups-run-automatic', 'backups-run-restore-verify', 'backups-check-overdue-windows']`.

Para consultar el panel administrativo en el navegador con un usuario `is_staff=True` y permisos `view_backup*` (o superusuario):
1. Abre `http://127.0.0.1:8001/admin/backups/` en tu navegador (o mediante túnel SSH).
2. Deberías ver las tres secciones (`Backup records`, `Backup executions`, `Backup alerts`) sin botones para añadir, editar ni eliminar, distinguiendo `Verified for recovery` de los respaldos no verificados o purgados y las alertas abiertas/resueltas.

### Tests automatizados, tipos y lint
Ejecuta los tests de tareas, Admin y Beat junto con toda la suite de `backups`:
```bash
docker compose exec backend pytest --no-cov apps/backups/tests
```
Deberías ver todos los tests en verde (sin fallos ni omitidos inesperados).

Ejecuta tipos, lint y formato desde el contenedor:
```bash
docker compose exec backend sh -c "mypy . && ruff check . && black --check ."
```
Deberías ver la salida limpia sin errores.
