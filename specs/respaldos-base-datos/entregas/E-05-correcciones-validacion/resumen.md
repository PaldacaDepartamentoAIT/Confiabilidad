# Entrega E-05 · Correcciones de validación (alertas, verificación real en BD temporal y cobertura de requisitos)

Rama: `feat/respaldos-base-datos-correcciones-validacion` · PR:
[PaldacaDepartamentoAIT/Confiabilidad#199](https://github.com/PaldacaDepartamentoAIT/Confiabilidad/pull/199) ·
Líneas de código y tests: 379 (límite: 400).

## Qué se hizo
- **Sanitización, registro en logs y referencia estable de último éxito RPO** (`RF-007`): en [`backend/apps/backups/services.py`](../../../../backend/apps/backups/services.py) `run_restore_verification` pasó a usar `sanitize_error` en lugar de `summarize_error`; en [`backend/apps/backups/alerts.py`](../../../../backend/apps/backups/alerts.py) `_evaluate_deadline` emite `logger.error` al vencer una ventana y `check_overdue_windows` toma la marca más reciente entre `BackupExecution(status="success")` y el último `BackupRecord` activo no fallido para no perder el último respaldo exitoso tras un fallo puntual posterior.
- **Verificación real de restauración en BD temporal e integridad referencial** (`RF-006`): [`backend/apps/backups/tests/test_e2e_postgres.py`](../../../../backend/apps/backups/tests/test_e2e_postgres.py) ejecuta `manage.py db_backup verify-restore` contra PostgreSQL real comprobando la destrucción de la base temporal `restore_verify_*`, y [`backend/apps/backups/tests/test_restore_verify.py`](../../../../backend/apps/backups/tests/test_restore_verify.py) cubre `_check_restored_integrity` (tablas faltantes, restricciones `NOT VALID` y lectura con 0 filas) y el fallo tras agotar candidatos.
- **Cobertura de requisitos pendientes en tests** (`RF-001`, `RF-004`, `RF-008`): se verificó la serialización mediante bloqueo compartido entre `create_backup` y `apply_retention`, la sobrescritura de `BACKUP_SCHEDULE_INTERVAL_SECONDS` por entorno, los cubos GFS `weekly`/`monthly` con copias independientes, la conservación sin respaldo `verified` previo ante copias recientes fallidas, el disparo automático de retención tras `create_backup()`, las confirmaciones explícitas `--confirm-target-not-empty` / `--confirm-production-overwrite` y `db_backup list --source all`.

## Tareas
El detalle de cada tarea, con su «Hecho cuando», está en [`tasks.md`](../../tasks.md).

| Tarea | Título | Commit |
|---|---|---|
| T-011 | Corrección: Sanitizar errores en verificación, registrar logs en vencimientos y consultar último respaldo exitoso para RPO | `790604e` |
| T-012 | Corrección: Probar verificación real de restauración en BD temporal e integridad referencial sin mockear `_check_restored_integrity` | `0448f82` |
| T-013 | Corrección: Verificar en tests la exclusión mutua en `create_backup` y la frecuencia RPO configurable por entorno | `4f795b3` |
| T-014 | Corrección: Verificar en tests los cubos semanal/mensual, conservación sin verificado previo y retención automática tras respaldo | `3a2d4ad` |
| T-015 | Corrección: Verificar en tests la confirmación explícita de salvaguardas en restauración y el listado `--source all` | `db069ea` |

## Cómo ejecutarlo y probarlo
Desde la raíz del repositorio con Docker Compose levantado.

### Verificación real en consola operativa (`db_backup`)
Ejecuta una verificación real de restauración en base de datos temporal limpia, lista el estado combinado y evalúa ventanas RPO/verificación:
```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py db_backup verify-restore
```
Deberías ver `Verified restore for backup <BACKUP_ID> (key=<KEY_ID>).`.

Consulta el inventario combinado (`external` + estado en BD) y el estado de las ventanas:
```bash
docker compose -f docker/docker-compose.yml exec backend sh -c "python manage.py db_backup list --source all && python manage.py db_backup check-windows"
```
Deberías ver el listado con `status=verified` / `status=pending_verification`, la línea `Verified backups: <N> / <TOTAL>` y `RPO overdue: False | Restore verify overdue: False`.

### Tests automatizados, tipos y lint
Ejecuta los tests de `apps/backups` y la verificación de tipos, lint y formato dentro del contenedor `backend`:
```bash
docker compose -f docker/docker-compose.yml exec backend sh -c "pytest --no-cov apps/backups/tests/ && ruff check . && black --check . && mypy ."
```
Deberías ver `37 passed` en `apps/backups/tests/` y la salida limpia de `ruff`, `black` y `mypy` sin errores.
