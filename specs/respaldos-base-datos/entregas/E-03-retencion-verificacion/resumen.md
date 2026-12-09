# Entrega E-03 · Inventario interno, exclusión mutua en Redis y retención escalonada GFS

Rama: `feat/respaldos-base-datos-retencion-verificacion` · PR:
[PaldacaDepartamentoAIT/Confiabilidad#195](https://github.com/PaldacaDepartamentoAIT/Confiabilidad/pull/195) ·
Líneas de código y tests: 487 (límite: 400; excepción hasta 500 justificada en `tasks.md` por incluir `0001_initial.py` y `apply-retention` CLI).

## Qué se hizo
- **Modelos operativos y migración inicial** (`RF-004`, `RF-005`): se crearon `BackupRecord` (distinguiendo `pending_verification`, `verified` y `failed`), `BackupExecution` y `BackupAlert` en `backend/apps/backups/models.py` junto con `backend/apps/backups/migrations/0001_initial.py`.
- **Exclusión mutua en Redis y retención escalonada GFS** (`RF-001`, `RF-004`): se implementó `backend/apps/backups/retention.py` con `backup_and_retention_lock()` sobre Redis (`backups:backup_and_retention`), `select_retained_backup_ids()` (7 diarios, 4 semanales y 3 mensuales sobre copias no fallidas, protegiendo siempre el último respaldo `verified` o al menos la copia válida más reciente si aún no hay ninguno verificado) y `apply_retention()`.
- **Sincronización automática y CLI `apply-retention`** (`RF-001`, `RF-004`, `RF-005`): `create_backup` adquiere el bloqueo distribuido, registra `BackupRecord` como `pending_verification` y aplica retención al finalizar; `manage.py db_backup apply-retention` ejecuta el ciclo manualmente desde consola.
- **Tests añadidos**: `backend/apps/backups/tests/test_models_and_retention.py` verifica migraciones sin cambios pendientes, unicidad/propiedades de modelos, reglas GFS con protección del último verificado frente a copias fallidas y borrado en almacenamiento marcado en BD bajo bloqueo Redis.

## Tareas
El detalle de cada tarea, con su «Hecho cuando», está en [`tasks.md`](../../tasks.md).

| Tarea | Título | Commit |
|---|---|---|
| T-006 | Crear modelos operativos (`BackupRecord`, `BackupExecution`, `BackupAlert`), exclusión mutua en Redis y política de retención GFS | `dec2b35` |

## Cómo ejecutarlo y probarlo
Desde la raíz del repositorio (`~/Confiabilidad` en el VPS con `COMPOSE_FILE` configurado según [README.md](../../../../README.md)).

### Verificación real en consola (migración, inventario y retención GFS)
Aplica la migración inicial de `apps.backups`:
```bash
docker compose exec backend python manage.py migrate
```
Deberías ver `Applying backups.0001_initial... OK`.

Genera un respaldo cifrado (adquiere el bloqueo en Redis, registra el respaldo en BD y aplica retención):
```bash
docker compose exec backend python manage.py db_backup backup
```
Deberías ver `Backup created: <BACKUP_ID> (<N> bytes, key=dev-k1)`.

Comprueba que el registro quedó en BD marcado como `pending_verification` (no como verificado todavía):
```bash
docker compose exec backend python manage.py shell -c "from apps.backups.models import BackupRecord; print(list(BackupRecord.objects.values_list('backup_id','verification_status','deleted_from_storage_at')[:5]))"
```
Deberías ver tu `<BACKUP_ID>` con estado `'pending_verification'` y `None` en `deleted_from_storage_at`.

Ejecuta manualmente el ciclo de retención GFS desde consola:
```bash
docker compose exec backend python manage.py db_backup apply-retention
```
Deberías ver `Retention purged <N> backup(s).` (conservando intactos los respaldos dentro de las cuotas `7/4/3` y el último válido/verificado).

### Tests automatizados, tipos y lint
Ejecuta los tests de modelos y retención y el E2E real:
```bash
docker compose exec backend pytest --no-cov apps/backups/tests/test_models_and_retention.py apps/backups/tests/test_e2e_postgres.py
```
Deberías ver los 4 tests en verde.

Comprueba tipos, lint, formato y migraciones limpias:
```bash
docker compose exec backend sh -c "mypy . && ruff check . && black --check ."
```
Deberías ver la salida limpia sin errores.

## Marco teórico
### Por qué las copias fallidas no desplazan las cuotas GFS de respaldos antiguos
Si un respaldo reciente falla la verificación de restauración o se corrompe, contabilizarlo dentro de los cupos diarios/semanales/mensuales podría hacer que la política de retención elimine copias antiguas sanas pensando que ya están cubiertas por copias nuevas. Al filtrar las copias marcadas como `failed` antes de asignar los cubos GFS (diario, semanal, mensual) y blindar explícitamente el último respaldo `verified`, los fallos recientes nunca dejan al sistema sin un punto de recuperación válido anterior.
