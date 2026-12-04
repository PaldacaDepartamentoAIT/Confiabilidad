# Entrega E-02 · Volcado, restauración manual en entorno limpio y CLI inicial

Rama: `feat/respaldos-base-datos-volcado-cli` · PR:
[PaldacaDepartamentoAIT/Confiabilidad#194](https://github.com/PaldacaDepartamentoAIT/Confiabilidad/pull/194) ·
Líneas de código y tests: 495 (límite: 400; excepción hasta 500 justificada en `tasks.md` por agrupar servicio y CLI verificable sin cortar por capas).

## Qué se hizo
- **Servicio de volcado y restauración segura** (`RF-002`, `RF-003`, `RF-008`): se creó `backend/apps/backups/services.py` con `create_backup`, `list_external_backups` y `restore_backup`.
  - Genera el volcado en formato custom (`pg_dump -Fc`) dentro de un directorio temporal aislado (`TemporaryDirectory`), captura las tablas públicas esperadas, cifra en origen con `encrypt_file` y borra el `.dump` en claro antes de transferir al destino externo.
  - Descubre y restaura respaldos directamente desde el almacenamiento externo (`storage.list_manifests()`) sin depender de tablas internas de inventario.
  - Aplica salvaguardas en `restore_backup`: rechaza por defecto restaurar sobre la base configurada como producción (salvo `confirm_production_overwrite=True`) o sobre una base no vacía (salvo `confirm_target_not_empty=True`).
- **Comando operativo CLI y prueba E2E real** (`RF-003`, `RF-005`, `RF-008`): se implementó `backend/apps/backups/management/commands/db_backup.py` con `backup`, `list --source external` y `restore --target-database-url ...`, y se añadieron `test_dump_restore.py`, `test_cli_backup_restore.py` y `test_e2e_postgres.py` (ciclo real con `pg_dump` y `pg_restore` sobre una base PostgreSQL vacía limpia).

## Tareas
El detalle de cada tarea, con su «Hecho cuando», está en [`tasks.md`](../../tasks.md).

| Tarea | Título | Commit |
|---|---|---|
| T-004 | Implementar volcado (`pg_dump -Fc`) y restauración segura (`pg_restore`) desde destino externo con salvaguardas de destino | `c78bb7c` |
| T-005 | Exponer subcomandos iniciales de `db_backup` (`backup`, `list`, `restore`) y prueba E2E real sobre PostgreSQL en entorno limpio | `37da7eb` |

## Cómo ejecutarlo y probarlo
Desde la raíz del repositorio (`~/Confiabilidad` en el VPS con `COMPOSE_FILE` configurado según [README.md](../../../../README.md)).

### Verificación real en consola (respaldo cifrado y restauración en entorno limpio)
Asegúrate de que las migraciones actuales están aplicadas en `db` y genera un respaldo real cifrado desde la CLI:
```bash
docker compose exec backend python manage.py db_backup backup
```
Deberías ver `Backup created: <BACKUP_ID> (<N> bytes, key=dev-k1)` con un archivo `.dump.enc` y su `.manifest.json` guardados en `/var/backups/confiabilidad` (fuera de `pgdata`).

Lista los respaldos descubiertos directamente desde el almacenamiento externo:
```bash
docker compose exec backend python manage.py db_backup list --source external
```
Deberías ver la fila de `<BACKUP_ID>` con fecha UTC, `key=dev-k1`, tamaño y ruta en `/var/backups/confiabilidad`.

Crea una base de datos PostgreSQL completamente vacía para simular un entorno limpio:
```bash
docker compose exec db psql -U confiabilidad -d postgres -c "CREATE DATABASE clean_restore_demo;"
```
Deberías ver `CREATE DATABASE`.

Restaura el respaldo cifrado `<BACKUP_ID>` (o el último omitiendo `--backup-id`) en esa base limpia:
```bash
docker compose exec backend python manage.py db_backup restore --target-database-url postgres://confiabilidad:confiabilidad@db:5432/clean_restore_demo
```
Deberías ver `Restored backup <BACKUP_ID> into target database.`.

Comprueba que las tablas reales y las migraciones existen en `clean_restore_demo`, y verifica además que la salvaguarda rechaza restaurar sobre producción:
```bash
docker compose exec db psql -U confiabilidad -d clean_restore_demo -c "\dt"
```
Deberías ver las tablas restauradas de la aplicación (por ejemplo `accounts_user`, `django_migrations`, `core_demorecord`).

```bash
docker compose exec backend python manage.py db_backup restore --target-database-url postgres://confiabilidad:confiabilidad@db:5432/confiabilidad
```
Deberías ver un `CommandError` rechazando restaurar sobre la base de producción sin confirmación explícita.

Limpia la base de prueba temporal cuando termines:
```bash
docker compose exec db psql -U confiabilidad -d postgres -c "DROP DATABASE IF EXISTS clean_restore_demo WITH (FORCE);"
```
Deberías ver `DROP DATABASE`.

### Tests automatizados, tipos y lint
Ejecuta los tests de esta entrega (incluido el E2E real con PostgreSQL) y la suite completa:
```bash
docker compose exec backend pytest --no-cov apps/backups/tests/test_dump_restore.py apps/backups/tests/test_cli_backup_restore.py apps/backups/tests/test_e2e_postgres.py
```
Deberías ver los 6 tests en verde (incluido `test_e2e_cli_encrypted_backup_and_clean_db_restore` sin omitir).

```bash
docker compose exec backend pytest
```
Deberías ver toda la suite en verde con cobertura ≥ 80 %.

Comprueba tipos, lint y formato:
```bash
docker compose exec backend sh -c "mypy . && ruff check . && black --check ."
```
Deberías ver la salida limpia sin errores.

## Marco teórico
### Por qué pasar credenciales por `PGPASSWORD` en entorno y usar formato custom (`pg_dump -Fc`)
Pasar la contraseña dentro de una URL en los argumentos del subproceso deja la credencial visible temporalmente en la lista de procesos del sistema operativo (`ps`). Enviar la contraseña solo mediante `PGPASSWORD` en el diccionario `env` del subproceso evita exponerla en argumentos o trazas de error. Por otro lado, `--format=custom` (`pg_dump -Fc`) produce un archivo binario comprimido que `pg_restore` restaura de forma transaccional y ordenada (tablas, secuencias, índices y restricciones), evitando los errores de orden o pérdida de objetos de base de datos típicos de volcados ORM como `dumpdata`.
