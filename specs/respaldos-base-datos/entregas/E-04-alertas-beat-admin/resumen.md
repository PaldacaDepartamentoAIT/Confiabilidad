# Entrega E-04 · Alertas operativas, trazabilidad de ejecuciones y vigilancia de ventanas

Rama: `feat/respaldos-base-datos-alertas-beat-admin` · PR:
[PaldacaDepartamentoAIT/Confiabilidad#197](https://github.com/PaldacaDepartamentoAIT/Confiabilidad/pull/197) ·
Líneas de código y tests: 436 (límite: 400; excepción hasta 500 justificada en `tasks.md` por conectar alertas en servicios/retención y exponer `status`/`check-windows` en CLI).

## Qué se hizo
- **Motor de trazabilidad, alertas y vigilancia de ventanas** (`RF-007`): se creó `backend/apps/backups/alerts.py`:
  - `sanitize_error()` resume excepciones redactando contraseñas en URLs PostgreSQL antes de truncar.
  - `track_operation()`, `record_operation_success()` y `record_operation_failure()` actualizan `BackupExecution`, crean registros en `BackupAlert` y emiten notificación por correo (`BACKUP_ALERT_EMAILS`) únicamente al abrirse la alerta (suprimiendo correos repetidos mientras siga abierta). Si falla la persistencia en BD al registrar un error, lo registra en logs y omite el correo.
  - `check_overdue_windows()` evalúa si venció el RPO (`BACKUP_SCHEDULE_INTERVAL_SECONDS + BACKUP_RPO_GRACE_SECONDS`) o la ventana periódica de verificación (`BACKUP_RESTORE_TEST_INTERVAL_SECONDS + BACKUP_RESTORE_TEST_GRACE_SECONDS`), abriendo o resolviendo `rpo_overdue` y `restore_verify_overdue`.
- **Conexión en servicios, retención y CLI** (`RF-007`, `RF-008`): se conectó `track_operation` en `create_backup()`, `apply_retention()` y `run_restore_verification()`, y se añadieron `manage.py db_backup status` y `manage.py db_backup check-windows`.
- **Tests añadidos**: `backend/apps/backups/tests/test_alerts_and_windows.py` cubre sanitización de credenciales, supresión de correos repetidos, resiliencia ante caída de BD, apertura/resolución de ventanas con margen de gracia y comandos `status`/`check-windows`.

## Tareas
El detalle de cada tarea, con su «Hecho cuando», está en [`tasks.md`](../../tasks.md).

| Tarea | Título | Commit |
|---|---|---|
| T-008 | Implementar trazabilidad de ejecuciones, alertas operativas, vigilancia de ventanas y supresión/resolución automática | `d4c52df` |

## Cómo ejecutarlo y probarlo
Desde la raíz del repositorio (`~/Confiabilidad` en el VPS con `COMPOSE_FILE` configurado según [README.md](../../../../README.md)).

### Verificación real en consola (estado de ejecuciones y vigilancia de ventanas)
Consulta el estado actual de ejecuciones, cobertura verificada y alertas abiertas:
```bash
docker compose exec backend python manage.py db_backup status
```
Deberías ver el resumen de cada operación (`backup`, `restore_verify`, `retention`), `Verified backups: <N> / <TOTAL>` y `Open alerts: <N>`.

Evalúa las ventanas de RPO y de verificación de restauración:
```bash
docker compose exec backend python manage.py db_backup check-windows
```
Deberías ver `RPO overdue: <True|False> | Restore verify overdue: <True|False>`.

Ejecuta un respaldo y una verificación real y vuelve a consultar `db_backup status`:
```bash
docker compose exec backend python manage.py db_backup backup && docker compose exec backend python manage.py db_backup verify-restore && docker compose exec backend python manage.py db_backup status
```
Deberías ver `backup: success`, `restore_verify: success`, `retention: success` y `Open alerts: 0` (cualquier alerta previa queda resuelta automáticamente).

### Tests automatizados, tipos y lint
Ejecuta los tests de alertas y ventanas y la suite de backups:
```bash
docker compose exec backend pytest --no-cov apps/backups/tests
```
Deberías ver todos los tests de `apps/backups/tests` en verde.

Comprueba tipos, lint y formato:
```bash
docker compose exec backend sh -c "mypy . && ruff check . && black --check ."
```
Deberías ver la salida limpia sin errores.
