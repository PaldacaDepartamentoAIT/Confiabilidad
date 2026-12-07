# Entrega E-03b · Prueba periódica automática de restauración en entorno limpio con fallback

Rama: `feat/respaldos-base-datos-verificacion-restauracion` · PR:
[PaldacaDepartamentoAIT/Confiabilidad#196](https://github.com/PaldacaDepartamentoAIT/Confiabilidad/pull/196) ·
Líneas de código y tests: 361 (límite: 400).

## Qué se hizo
- **Verificación de restauración en entorno temporal limpio con fallback** (`RF-005`, `RF-006`): se implementó `run_restore_verification()` y `_check_restored_integrity()` en `backend/apps/backups/services.py`:
  - Opera sobre copias finalizadas en el almacenamiento externo sin bloquear nuevos respaldos.
  - Crea una base de datos vacía temporal única (`restore_verify_<id>`), descifra y restaura con `restore_backup`, valida la existencia de todas las tablas de `expected_tables`, comprueba restricciones referenciales (`pg_constraint WHERE NOT convalidated`) y ejecuta una lectura básica por tabla (`SELECT EXISTS`) admitiendo 0 filas en tablas vacías.
  - Destruye siempre la base temporal en `finally` (`DROP DATABASE IF EXISTS ... WITH (FORCE)`).
  - Si la copia más reciente falla, la marca como `failed` en `BackupRecord` y continúa automáticamente probando copias anteriores hasta verificar una sana (`verified`) o agotar el inventario.
- **Subcomandos CLI `verify-restore` y `list --source db|all`** (`RF-005`, `RF-008`): se añadió `manage.py db_backup verify-restore` (opcional `--backup-id`) y la distinción de estado (`pending_verification` / `failed` vs. `verified`) con conteo de cobertura válida en `manage.py db_backup list`.
- **Tests añadidos**: `backend/apps/backups/tests/test_restore_verify.py` cubre verificación exitosa con limpieza de BD temporal, fallback automático cuando el respaldo más reciente está corrupto y distinción entre respaldos generados y verificados en CLI.

## Tareas
El detalle de cada tarea, con su «Hecho cuando», está en [`tasks.md`](../../tasks.md).

| Tarea | Título | Commit |
|---|---|---|
| T-007 | Implementar prueba periódica de restauración en base vacía temporal con fallback y subcomandos `verify-restore` y `apply-retention` | `f93d922` |

## Cómo ejecutarlo y probarlo
Desde la raíz del repositorio (`~/Confiabilidad` en el VPS con `COMPOSE_FILE` configurado según [README.md](../../../../README.md)).

### Verificación real en consola (prueba de restauración en entorno limpio)
Asegúrate de tener al menos un respaldo generado (`db_backup backup`) y consulta el listado antes de verificar:
```bash
docker compose exec backend python manage.py db_backup list --source all
```
Deberías ver tus respaldos listados con `status=pending_verification` y `Verified backups: 0 / <TOTAL>`.

Ejecuta la verificación real de restauración en base vacía temporal:
```bash
docker compose exec backend python manage.py db_backup verify-restore
```
Deberías ver `Verified restore for backup <BACKUP_ID> (key=dev-k1).`.

Comprueba que el respaldo ahora figura como `verified` y que no quedó ninguna base temporal `restore_verify_*` en PostgreSQL:
```bash
docker compose exec backend python manage.py db_backup list --source db
```
Deberías ver `status=verified` en `<BACKUP_ID>` y `Verified backups: 1 / <TOTAL>`.

```bash
docker compose exec db psql -U confiabilidad -d postgres -c "\l"
```
Deberías ver solo las bases normales del sistema (ninguna `restore_verify_*` residual).

### Tests automatizados, tipos y lint
Ejecuta los tests de verificación de restauración y la suite de backups:
```bash
docker compose exec backend pytest --no-cov apps/backups/tests
```
Deberías ver todos los tests de `apps/backups/tests` en verde.

Comprueba tipos, lint y formato:
```bash
docker compose exec backend sh -c "mypy . && ruff check . && black --check ."
```
Deberías ver la salida limpia sin errores.
