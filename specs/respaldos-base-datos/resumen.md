# Resumen — respaldos-base-datos

## Qué se hizo
Se implementó el sistema completo de respaldos automatizados, cifrado autenticado en origen, almacenamiento externo aislado con índice autodescubrible, retención escalonada GFS, verificación periódica mediante restauración real en entorno limpio, alertas operativas y operación desde consola (CLI) y panel de administración interno. Cada entrega tiene su propio resumen en [`entregas/`](entregas/).

**Backend e infraestructura (`backend/apps/backups/`, `backend/apps/core/fingerprints.py`, `docker/`, `.github/workflows/ci.yml`):**
- **Configuración, Docker y comprobaciones de producción (`E-01`, `config/settings.py`, `apps/backups/checks.py`, `Dockerfile`, `docker-compose.yml`):** registro de `apps.backups`, instalación de `postgresql-client-16` y dependencias (`cryptography>=42`, `boto3>=1.35`), volumen Docker aislado `/var/backups/confiabilidad` separado de `pgdata`, variables de entorno para RPO (`86400 s` por defecto), verificación (`604800 s` por defecto), ventanas de gracia, retención GFS (`7/4/3`), claves, almacenamiento (`filesystem` o `S3`) y destinatarios de alerta, además de checks del sistema (`backups.E001`…`E003`) cuando `DEBUG=False`.
- **Cifrado autenticado en origen y rotación de claves (`E-01b`, `apps/backups/crypto.py`, `apps/core/fingerprints.py`):** primitivas `aesgcm_encrypt`, `aesgcm_decrypt` y `sha256_file` alojadas en `apps/core/fingerprints.py` (respetando la invariante de punto único criptográfico de `huellas-hmac-unificadas`), cifrado en streaming por bloques (`CONFBKP1`, bloques de 4 MiB, nonce aleatorio de 96 bits y AAD con `key_id`, índice y marca final) con `BACKUP_ENCRYPTION_ACTIVE_KEY` y soporte de descifrado mediante `BACKUP_ENCRYPTION_LEGACY_KEYS`, abortando con `BackupCryptoError` sin dejar artefactos en claro ante errores.
- **Almacenamiento aislado e índice autodescubrible (`E-01c`, `apps/backups/storage.py`):** backends `S3BackupStorage` (compatible con S3/R2/MinIO/B2 vía `boto3`) y `FilesystemBackupStorage` (para desarrollo/pruebas), almacenando `<backup_id>.dump.enc` junto con `<backup_id>.manifest.json` (`backup_id`, `created_at`, `size_bytes`, `sha256`, `key_id`, `expected_tables`, `format_version`), verificación `sha256` al descargar y limpieza garantizada de temporales.
- **Volcado, retención GFS, verificación real en entorno limpio y salvaguardas (`E-02`, `E-03`, `E-03b`, `E-05`, `models.py`, `retention.py`, `services.py`):**
  - `create_backup`: volcado nativo `pg_dump -Fc`, captura de `expected_tables`, cifrado en origen, subida y registro en `BackupRecord` como `pending_verification` bajo bloqueo distribuido en Redis (`backups:backup_and_retention`), disparando `apply_retention` al finalizar.
  - `apply_retention`: retención escalonada configurable (`7` diarios, `4` semanales, `3` mensuales) en cubos independientes, protegiendo siempre el último respaldo `verified` y evitando depurar copias válidas antiguas si no existe respaldo válido o verificado más reciente que las sustituya.
  - `run_restore_verification`: prueba periódica sobre copias ya finalizadas sin bloquear respaldos en curso; crea una base vacía temporal (`restore_verify_<id>`), restaura con `pg_restore`, valida existencia de `expected_tables`, lectura básica (`SELECT EXISTS` admitiendo 0 filas) y restricciones referenciales (`pg_constraint WHERE NOT convalidated`), destruye la BD temporal en `finally` y, si la copia más reciente falla, la marca `failed` e intenta validar la copia anterior disponible hasta encontrar una sana (`verified`) o agotar el inventario.
  - `restore_backup`: descubrimiento directo desde almacenamiento externo sin depender de BD interna y rechazo por defecto si el destino coincide con producción o no está vacío salvo confirmación explícita (`--confirm-production-overwrite` / `--confirm-target-not-empty`).
- **Trazabilidad, alertas, Celery Beat, Admin y CLI (`E-04`, `E-04b`, `E-05`, `alerts.py`, `tasks.py`, `admin.py`, `management/commands/db_backup.py`):**
  - Modelos `BackupRecord`, `BackupExecution` y `BackupAlert`; redacción de credenciales en mensajes de error (`sanitize_error`); detección de ventanas vencidas (`rpo_overdue`, `restore_verify_overdue`) tomando referencia estable del último respaldo exitoso; supresión de correos repetidos mientras la alerta siga abierta y resolución automática al recuperarse la operación.
  - Tareas `@shared_task` (`run_scheduled_backup`, `run_scheduled_restore_verification`, `check_backup_windows`) registradas en `CELERY_BEAT_SCHEDULE`; vistas Django Admin de solo lectura con distinción explícita de cobertura verificada; y comando `manage.py db_backup` (`backup`, `verify-restore`, `list`, `restore`, `status`, `apply-retention`, `check-windows`, `--async`).

### Entregas
| Entrega | Rama | PR |
|---|---|---|
| E-01 Andamiaje de `apps.backups`, dependencias, volumen aislado y checks de seguridad | `feat/respaldos-base-datos-cifrado-almacen` | `#171` |
| E-01b Cifrado autenticado en origen (`AES-256-GCM`) con anillo de claves activas e históricas | `feat/respaldos-base-datos-cifrado-bloques` | `#172` |
| E-01c Almacenamiento externo aislado (`S3` y `filesystem`) con manifiesto autodescubrible | `feat/respaldos-base-datos-almacen-externo` | `#173` |
| E-02 Volcado, restauración manual en entorno limpio y CLI inicial | `feat/respaldos-base-datos-volcado-cli` | `#194` |
| E-03 Inventario interno, exclusión mutua en Redis y retención escalonada GFS | `feat/respaldos-base-datos-retencion-verificacion` | `#195` |
| E-03b Prueba periódica automática de restauración en entorno limpio con fallback | `feat/respaldos-base-datos-verificacion-restauracion` | `#196` |
| E-04 Alertas operativas, trazabilidad de ejecuciones y vigilancia de ventanas | `feat/respaldos-base-datos-alertas-beat-admin` | `#197` |
| E-04b Tareas Celery Beat, disparo asíncrono CLI y panel Admin de solo lectura | `feat/respaldos-base-datos-celery-y-admin` | `#198` |
| E-05 Correcciones de validación (alertas, verificación real en BD temporal y cobertura) | `feat/respaldos-base-datos-correcciones-validacion` | `#199` |

## Cómo probarlo

### Operación en consola (`manage.py db_backup`)
1. Levanta los servicios de desarrollo:

```bash
docker compose -f docker/docker-compose.yml up -d db redis backend worker beat
```
Deberías ver los cinco servicios en marcha (`pg_dump` 16 y el volumen aislado `/var/backups/confiabilidad` disponibles en `backend`).

2. Genera un respaldo cifrado manual, consulta el inventario y ejecuta una verificación real de restauración en base de datos temporal limpia:

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py db_backup backup
```
Deberías ver el identificador del respaldo creado (`<BACKUP_ID>`) con clave activa (`key=<KEY_ID>`).

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py db_backup list --source all
```
Deberías ver el respaldo recién creado en `status=pending_verification` y el conteo `Verified backups: <N> / <TOTAL>` sin incluir copias no verificadas.

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py db_backup verify-restore
```
Deberías ver `Verified restore for backup <BACKUP_ID> (key=<KEY_ID>).`; al repetir `db_backup list --source all`, ese respaldo aparecerá como `status=verified`.

3. Consulta el estado de ejecuciones, alertas y ventanas RPO/verificación:

```bash
docker compose -f docker/docker-compose.yml exec backend sh -c "python manage.py db_backup status && python manage.py db_backup check-windows"
```
Deberías ver el estado `success` en `backup`, `restore_verify` y `retention`, `Open alerts: 0`, y `RPO overdue: False | Restore verify overdue: False`.

4. Prueba la restauración explícita sobre una base limpia vacía descubriendo copias directamente desde el almacenamiento externo (sustituye `<BACKUP_ID>` y `<CLEAN_DB_URL>` por una base temporal vacía creada en Postgres):

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py db_backup list --source external
```
Deberías ver los respaldos autodescubiertos desde el almacenamiento externo junto con su clave y tamaño.

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py db_backup restore --backup-id <BACKUP_ID> --target-database-url <CLEAN_DB_URL>
```
Deberías ver la confirmación de restauración completa en `<CLEAN_DB_URL>`; si omitieras `--confirm-target-not-empty` sobre una base no vacía o apuntaras a la BD de producción sin `--confirm-production-overwrite`, el comando abortará protegiendo el destino.

### Panel de administración interno
Con el servidor backend levantado, accede como superusuario o usuario `is_staff` con permisos de lectura en `backups` a `/admin/backups/backuprecord/`, `/admin/backups/backupexecution/` y `/admin/backups/backupalert/`:
- Verás los respaldos generados distinguiendo `pending_verification`, `verified` y `failed`, el filtro «Cobertura válida de recuperación», la última ejecución de cada operación y las alertas abiertas o resueltas en modo solo lectura.

### Tests y análisis estático
Ejecuta los tests propios de la feature:

```bash
docker compose -f docker/docker-compose.yml exec backend pytest --no-cov apps/backups/tests/
```
Deberías ver `37 passed` (incluyendo la prueba E2E real con `pg_dump` y `pg_restore` sobre PostgreSQL).

Ejecuta la suite completa con cobertura (pausando `worker` en entorno dev para que no consuma tareas de la cola Redis compartida durante `test_task_worker.py`):

```bash
docker compose -f docker/docker-compose.yml stop worker && docker compose -f docker/docker-compose.yml exec backend pytest --cov --cov-report=term-missing
```
Deberías ver toda la suite en verde (`2243 passed, 1 skipped` con cobertura ≥ 80 %). Después vuelve a levantar `worker`:

```bash
docker compose -f docker/docker-compose.yml up -d worker
```
Deberías ver `worker` nuevamente activo.

Ejecuta el análisis estático de backend:

```bash
docker compose -f docker/docker-compose.yml exec backend sh -c "ruff check . && black --check . && mypy ."
```
Deberías ver todos los análisis limpios sin errores.

## Marco teórico

### Objetivo de punto de recuperación (RPO) y exclusión mutua con retención
El **RPO** (*Recovery Point Objective*) define la cantidad máxima de datos que el negocio tolera perder ante un incidente (24 horas por defecto). Si una purga por retención se ejecutara a la vez que un respaldo en curso, podría eliminar un manifiesto o artefacto recién creado o leer un inventario inconsistente. Serializar respaldo y retención mediante un bloqueo distribuido en Redis (`backups:backup_and_retention`) evita esos solapamientos sin impedir que la prueba periódica de restauración opere en paralelo sobre copias ya finalizadas.

### Cifrado autenticado en streaming (`AES-256-GCM`) y rotación de claves
Volcar primero toda la base en claro en disco y cifrar al final expone datos sensibles ante fallos o lecturas locales, y cargar volcados completos en RAM no escala. Cifrar en streaming por bloques con `AES-256-GCM` vincula cada bloque mediante datos asociados (AAD) con su `key_id`, número de bloque y marca de fin, impidiendo reordenamientos, truncamientos o alteraciones silenciosas. Guardar `key_id` junto a la copia y admitir un anillo `BACKUP_ENCRYPTION_LEGACY_KEYS` permite rotar la clave activa sin tener que descifrar y re-cifrar respaldos históricos retenidos.

### Almacenamiento autodescubrible sin base de datos de origen
Si se pierde por completo el servidor principal de PostgreSQL, la tabla interna `BackupRecord` desaparece con él. Acompañar cada `<backup_id>.dump.enc` con su `<backup_id>.manifest.json` en el almacenamiento externo aislado (con `sha256`, `key_id` y `expected_tables`, sin secretos ni datos de negocio) permite listar, verificar integridad y restaurar en un entorno nuevo usando solo el almacenamiento externo y las claves de cifrado.

### Retención escalonada GFS y protección del último respaldo verificado
La política **GFS** (*Grandfather-Father-Son*, `7` diarios / `4` semanales / `3` mensuales por defecto) equilibra historial a corto y medio plazo con consumo de almacenamiento. Sin embargo, si los respaldos recientes fallaran durante varios días, una retención ciega acabaría borrando el último respaldo sano antiguo; por eso `apply_retention` protege invariablemente el último respaldo `verified` y conserva copias válidas antiguas si no existe una copia sana o verificada más reciente que las sustituya.

### Por qué un respaldo no es válido hasta restaurarlo en entorno limpio
Que `pg_dump` termine con código `0` solo demuestra que se exportó un archivo, no que pueda recuperarse: una clave equivocada, un bloque corrupto o un fallo de esquema solo se detectan al restaurar. Por ello, `pending_verification` no cuenta como cobertura válida hasta superar una restauración real en una base temporal vacía, validar esquema y restricciones referenciales (`pg_constraint`) y caer automáticamente en copias anteriores (*fallback*) si la más reciente falla.
