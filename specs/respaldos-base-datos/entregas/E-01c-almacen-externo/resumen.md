# Entrega E-01c · Almacenamiento externo aislado (`S3` y `filesystem`) con manifiesto autodescubrible

Rama: `feat/respaldos-base-datos-almacen-externo` · PR:
[PaldacaDepartamentoAIT/Confiabilidad#173](https://github.com/PaldacaDepartamentoAIT/Confiabilidad/pull/173) ·
Líneas de código y tests: 390 (límite: 400).

## Qué se hizo
- **Primitiva `sha256_file` en el punto único criptográfico** (`RF-003`, `RF-005`): se añadió `sha256_file` en `backend/apps/core/fingerprints.py` para calcular huellas SHA-256 en streaming respetando `test_fingerprint_guard.py`.
- **Almacenamiento externo aislado e índice autodescubrible** (`RF-003`, `RF-005`): se implementó `backend/apps/backups/storage.py` con `BackupManifest`, `FilesystemBackupStorage`, `S3BackupStorage` y `build_storage_from_settings()`:
  - Cada respaldo se almacena como `<backup_id>.dump.enc` seguido de `<backup_id>.manifest.json` (`backup_id`, `created_at`, `size_bytes`, `sha256`, `key_id`, `expected_tables`, `storage_location`, `format_version`).
  - `list_manifests()` descubre y ordena cronológicamente los respaldos directamente desde el almacenamiento externo sin consultar la base de datos interna.
  - `download_backup()` descarga en archivo temporal, verifica `sha256_file`, mueve atómicamente con `os.replace` y limpia temporales en `except` si el archivo fue alterado o falla la transferencia.
  - `delete_backup()` elimina el manifiesto antes del artefacto para evitar referencias colgadas.
- **Tests añadidos**: `backend/apps/backups/tests/test_storage.py` verifica subida, descubrimiento cronológico, descarga verificada, borrado y rechazo ante corrupción en ambos backends (`FilesystemBackupStorage` y `S3BackupStorage` con cliente simulado).

## Tareas
El detalle de cada tarea, con su «Hecho cuando», está en [`tasks.md`](../../tasks.md).

| Tarea | Título | Commit |
|---|---|---|
| T-003 | Implementar almacenamiento externo aislado (`S3BackupStorage` y `FilesystemBackupStorage`) con manifiesto autodescubrible | `efd13aa` |

## Cómo ejecutarlo y probarlo
Desde la raíz del repositorio (`~/Confiabilidad` en el VPS con `COMPOSE_FILE` configurado según [README.md](../../../../README.md)).

Ejecuta los tests de almacenamiento y el guardián criptográfico:
```bash
docker compose exec backend pytest --no-cov apps/backups/tests/test_storage.py apps/core/tests/test_fingerprint_guard.py
```
Deberías ver los 3 tests de `test_storage.py` y los 48 tests de `test_fingerprint_guard.py` en verde.

Ejecuta la suite completa con cobertura (y si `test_rendering.py` falla por contención puntual de CPU en `--cov`, confírmalo sin `--cov`):
```bash
docker compose exec backend pytest
```
Deberías ver la suite en verde con cobertura ≥ 80 %.

Comprueba tipos, lint y formato en el backend:
```bash
docker compose exec backend sh -c "mypy . && ruff check . && black --check ."
```
Deberías ver la salida limpia sin errores.
