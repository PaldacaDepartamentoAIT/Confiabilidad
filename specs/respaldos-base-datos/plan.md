# Plan: respaldos-base-datos
Estado: aprobado

## Módulos

### M-01 Configuración, claves, checks y programación periódica
Responsabilidad: registra `apps.backups` en `INSTALLED_APPS`; define en `config/settings.py` y documenta en `backend/.env.example` las variables de frecuencia (`BACKUP_SCHEDULE_INTERVAL_SECONDS=86400`, `BACKUP_RESTORE_TEST_INTERVAL_SECONDS=604800`, `BACKUP_WINDOW_CHECK_INTERVAL_SECONDS=3600`), márgenes de tolerancia (`BACKUP_RPO_GRACE_SECONDS=3600`, `BACKUP_RESTORE_TEST_GRACE_SECONDS=14400`), bloqueo (`BACKUP_LOCK_TIMEOUT_SECONDS=7200`), retención GFS (`BACKUP_RETENTION_DAILY=7`, `BACKUP_RETENTION_WEEKLY=4`, `BACKUP_RETENTION_MONTHLY=3`), claves de cifrado (`BACKUP_ENCRYPTION_ACTIVE_KEY`, `BACKUP_ENCRYPTION_LEGACY_KEYS`), backend de almacenamiento (`BACKUP_STORAGE_BACKEND`, parámetros S3 y `BACKUP_LOCAL_DIR`), URL de servidor para pruebas de restauración (`BACKUP_RESTORE_TEST_DB_URL`) y destinatarios de alerta (`BACKUP_ALERT_EMAILS` con respaldo en `MAINTENANCE_ALERT_EMAILS`). Registra las tres tareas periódicas en `CELERY_BEAT_SCHEDULE` para sincronización con `DatabaseScheduler`. Añade en `apps/backups/checks.py` comprobaciones de configuración segura en producción (`not DEBUG`), y actualiza `backend/Dockerfile` (`postgresql-client`), `backend/requirements.txt` (`cryptography>=42`, `boto3>=1.35`) y `docker/docker-compose.yml` (volumen separado `/var/backups/confiabilidad` para pruebas locales sin compartir `pgdata`).
RF: RF-001, RF-002, RF-003, RF-004, RF-006, RF-007

### M-02 Motor de cifrado autenticado en origen y gestor de claves
Responsabilidad: implementa en `apps/backups/crypto.py` el parseo y validación de la clave activa (`<key_id>:<base64_32bytes>`) y del anillo opcional de claves históricas (`BACKUP_ENCRYPTION_LEGACY_KEYS`), el cifrado autenticado en streaming por bloques mediante las primitivas `aesgcm_encrypt` / `aesgcm_decrypt` de `apps/core/fingerprints.py` (nonce único de 96 bits por bloque y datos asociados con `key_id`, índice de bloque y marca de bloque final) y el descifrado validando `key_id` y etiqueta de autenticación. Aborta de forma explícita con `BackupCryptoError` cuando falta la clave requerida, el formato es inválido o el archivo está alterado, garantizando que no queden archivos descifrados parciales ni copias sin cifrar en destino.
RF: RF-002

### M-03 Almacenamiento externo aislado e índice autodescubrible
Responsabilidad: implementa en `apps/backups/storage.py` la abstracción `BackupStorage` con dos backends: `S3BackupStorage` (almacenamiento de objetos externo S3-compatible vía `boto3` para producción) y `FilesystemBackupStorage` (directorio/volumen aislado configurable en desarrollo y pruebas). Almacena por cada respaldo el artefacto cifrado `<backup_id>.dump.enc` y su manifiesto autodescubrible `<backup_id>.manifest.json` (`backup_id`, `created_at`, `size_bytes`, `sha256`, `key_id`, `expected_tables`, `format_version`), permite listar e inspeccionar respaldos directamente desde el almacenamiento externo aunque la base de datos interna no exista, valida la huella `sha256` al descargar mediante la primitiva `sha256_file` de `apps/core/fingerprints.py` y limpia cualquier archivo temporal local en `finally` tanto en éxito como en error.
RF: RF-003, RF-005, RF-008

### M-04 Modelos operativos, exclusión mutua, retención, restauración y alertas
Responsabilidad: define en `apps/backups/models.py` (con su migración) los modelos `BackupRecord`, `BackupExecution` y `BackupAlert`. Implementa en `apps/backups/alerts.py` y `apps/backups/services.py`:
- Serialización mediante bloqueo distribuido en Redis (`backups:backup_and_retention`) entre generación de respaldos (automáticos y manuales) y purga por retención, sin bloquear pruebas de restauración sobre copias ya finalizadas.
- Ejecución de respaldo real con `pg_dump -Fc`, captura de lista de tablas esperadas (`expected_tables`), cifrado en origen (`M-02`), transferencia con manifiesto (`M-03`), sincronización en `BackupRecord` como `pending_verification` y aplicación de retención GFS (`apply_retention`) protegiendo siempre el último respaldo `verified` y evitando purgar copias válidas antiguas si no existe un respaldo válido/verificado más reciente que las sustituya.
- Prueba periódica de restauración en entorno limpio (`run_restore_verification`): descubre copias desde el destino externo, descifra y carga la copia más reciente en una base de datos vacía temporal y desechable, valida `pg_restore` sin errores, existencia de todas las tablas de `expected_tables` y comprobación de lectura e integridad referencial (admitiendo 0 filas en tablas vacías), destruye la BD temporal en `finally`, y si la copia falla la marca `failed` e intenta validar la copia anterior disponible hasta encontrar una sana (`verified`) o agotar el inventario.
- Restauración operativa (`restore_backup`): descubre respaldos desde el destino externo sin depender de BD interna, verifica `sha256` y descifra con clave activa o histórica, aplica salvaguardas rechazando por defecto destinos coincidentes con la BD configurada como producción o bases no vacías salvo confirmación explícita, y ejecuta `pg_restore`.
- Registro de ejecuciones (`BackupExecution`), alertas persistentes (`BackupAlert`) ante fallos o ventanas vencidas (`check_overdue_windows`), supresión de correos repetidos mientras siga abierta la alerta para la misma condición, tolerancia ante caída de BD (solo logs) y resolución automática al recuperarse la operación.
RF: RF-001, RF-002, RF-003, RF-004, RF-005, RF-006, RF-007, RF-008

### M-05 Tareas periódicas Celery y panel de administración interno
Responsabilidad: implementa en `apps/backups/tasks.py` las tareas `@shared_task` `run_scheduled_backup`, `run_scheduled_restore_verification` y `check_backup_windows` conectadas a `M-04`. Registra en `apps/backups/admin.py` vistas de solo lectura para operadores autorizados (`BackupRecord`, `BackupExecution`, `BackupAlert`), mostrando explícitamente la distinción entre respaldos generados (`pending_verification` / `failed`) y verificados (`verified`), filtros por estado/condición y el estado de cobertura válida.
RF: RF-001, RF-005, RF-006, RF-007, RF-008

### M-06 Comando de consola operativa (CLI)
Responsabilidad: implementa `python manage.py db_backup` en `apps/backups/management/commands/db_backup.py` con subcomandos `backup` (manual, con `--async` opcional), `verify-restore` (prueba en entorno limpio, con `--backup-id` y `--async` opcionales), `list` (descubriendo copias desde almacenamiento externo o inventario interno y destacando cobertura verificada), `restore` (restauración hacia `--target-database-url` con descubrimiento externo sin BD interna previa y salvaguardas `--confirm-target-not-empty` / `--confirm-production-overwrite`), `status`, `apply-retention` y `check-windows`.
RF: RF-005, RF-006, RF-007, RF-008

## Modelo de datos

### `BackupRecord` (`apps/backups/models.py`)
- `backup_id`: `CharField(max_length=64, unique=True)` (identificador cronológico único, p. ej. `20261130T090000Z-<short_uuid>`)
- `created_at`: `DateTimeField(db_index=True)`
- `size_bytes`: `BigIntegerField()` (tamaño del archivo cifrado)
- `sha256`: `CharField(max_length=64)` (huella SHA-256 del artefacto cifrado)
- `key_id`: `CharField(max_length=64)` (identificador de la clave usada para cifrar)
- `storage_location`: `CharField(max_length=512)` (clave o ruta lógica dentro del almacenamiento externo)
- `verification_status`: `CharField(max_length=32, choices=VerificationStatus.choices, db_index=True)` (`pending_verification` | `verified` | `failed`)
- `last_verified_at`: `DateTimeField(null=True, blank=True)`
- `deleted_from_storage_at`: `DateTimeField(null=True, blank=True, db_index=True)` (marca cuando fue purgado por retención)
- `error_summary`: `CharField(max_length=500, blank=True, default="")`

### `BackupExecution` (`apps/backups/models.py`)
- `operation`: `CharField(max_length=32, unique=True, choices=Operation.choices)` (`backup` | `restore_verify` | `retention`)
- `started_at`: `DateTimeField()`
- `finished_at`: `DateTimeField()`
- `status`: `CharField(max_length=16, choices=Status.choices)` (`success` | `failure`)
- `backup_id`: `CharField(max_length=64, blank=True, default="")`
- `error_summary`: `CharField(max_length=500, blank=True, default="")`

### `BackupAlert` (`apps/backups/models.py`)
- `condition`: `CharField(max_length=32, choices=Condition.choices, db_index=True)` (`backup_execution` | `restore_verify_execution` | `rpo_overdue` | `restore_verify_overdue`)
- `created_at`: `DateTimeField(default=timezone.now, db_index=True)`
- `error_summary`: `CharField(max_length=500)`
- `resolved_at`: `DateTimeField(null=True, blank=True, db_index=True)` (nulo = abierta; con fecha = resuelta)

## Decisiones

### D-01 App dedicada `apps.backups` reutilizando los patrones de `apps.core` sin modificar `MaintenanceTaskName`
Elegida: crear `apps/backups/` con sus propios modelos (`BackupRecord`, `BackupExecution`, `BackupAlert`), servicios, tareas y comando `db_backup`, reutilizando `summarize_error` y el mismo patrón de bloqueo Redis y envío directo de `EmailMessage` de `apps/core/maintenance.py`.
Descartada: añadir los respaldos al enum `MaintenanceTaskName` de `apps/core/models.py`.
Motivo: los respaldos requieren inventario externo autodescubrible, retención GFS y alertas específicas por ventana vencida (`rpo_overdue`, `restore_verify_overdue`); mantener `apps.backups` desacoplada evita alterar los modelos y tests de la feature `tareas-purga-y-alertas`.

### D-02 Volcado y restauración nativos de PostgreSQL (`pg_dump -Fc` y `pg_restore`)
Elegida: ejecutar `pg_dump --format=custom` y `pg_restore` mediante subproceso sin shell (pasando credenciales por entorno del subproceso, nunca en argumentos visibles) e incorporar `postgresql-client` en `backend/Dockerfile`.
Descartada: serialización ORM con `manage.py dumpdata` / `loaddata` o scripts SQL artesanales en Python.
Motivo: el formato custom de PostgreSQL conserva fielmente esquema, migraciones, secuencias, índices y restricciones referenciales y permite restauración real determinista en una base de datos vacía. Requiere añadir el paquete de sistema `postgresql-client` en `backend/Dockerfile`.

### D-03 Cifrado autenticado en origen con `AES-256-GCM` por bloques (`cryptography`) desde el punto único criptográfico y anillo de claves con `key_id`
Elegida: declarar `cryptography>=42` en `backend/requirements.txt`, alojar las primitivas de bajo nivel (`aesgcm_encrypt`, `aesgcm_decrypt`, `InvalidEncryptionTag` y `sha256_file` para integridad en `M-03`) en `apps/core/fingerprints.py`, y cifrar/descifrar en streaming por bloques desde `apps/backups/crypto.py`, incluyendo `key_id` en el encabezado del archivo y en el manifiesto externo, soportando `BACKUP_ENCRYPTION_ACTIVE_KEY` y `BACKUP_ENCRYPTION_LEGACY_KEYS`.
Descartada: invocar herramientas externas como `age` o `gpg`, o importar `cryptography` / `hashlib` directamente en `apps/backups/` modificando la lista cerrada de `huellas-hmac-unificadas`.
Motivo: respeta la invariante de `huellas-hmac-unificadas` (`apps/core/fingerprints.py` como único punto criptográfico y de hashing vigilado por `test_fingerprint_guard.py`) sin abrir `sdd-cambio` sobre otra feature ya validada, evita binarios externos, procesa volcados grandes con memoria acotada y permite rotar claves sin re-cifrar respaldos históricos (`RF-002`).

### D-04 Abstracción de almacenamiento externo `S3` (`boto3`) para producción y `filesystem` aislado para desarrollo/tests
Elegida: implementar `BackupStorage` con `S3BackupStorage` (`boto3>=1.35`, compatible con S3/R2/MinIO/B2) para ubicación externa real fuera de la infraestructura de producción, y `FilesystemBackupStorage` configurable mediante `BACKUP_LOCAL_DIR` (conectado en `docker/docker-compose.yml` a un volumen Docker separado fuera de `pgdata` y `/app`) para pruebas locales reproducibles sin dependencias cloud externas.
Descartada: acoplar exclusivamente a un proveedor externo (rompería `P-02` al levantar Docker o correr `pytest` sin red) o usar solo almacenamiento local (insuficiente para producción).
Motivo: satisface el aislamiento externo en producción y la reproducibilidad local con un solo comando en Docker (`P-02`) y tests deterministas (`P-04`). Añade `boto3>=1.35` en `backend/requirements.txt`.

### D-05 Manifiesto autodescubrible en el almacenamiento externo junto a cada respaldo cifrado
Elegida: acompañar cada `<backup_id>.dump.enc` con `<backup_id>.manifest.json` en el almacenamiento externo con `backup_id`, `created_at`, `size_bytes`, `sha256`, `key_id`, `expected_tables` y `format_version` (sin secretos ni datos de negocio).
Descartada: depender únicamente de `BackupRecord` en la base de datos interna o codificar metadatos solo en el nombre de archivo.
Motivo: ante pérdida total de producción, un operador en un entorno limpio lista, verifica integridad (`sha256`), resuelve la clave por `key_id` y restaura usando solo acceso al almacenamiento externo y las claves de cifrado (`RF-005`, `RF-008`).

### D-06 Exclusión mutua en Redis entre respaldo y retención sin bloquear pruebas de restauración
Elegida: proteger `run_backup` y `apply_retention` con un bloqueo distribuido en Redis (`backups:backup_and_retention`), permitiendo que `run_restore_verification` opere únicamente sobre respaldos ya finalizados (con manifiesto confirmado) en paralelo sin bloquear el RPO.
Descartada: un bloqueo global único para todas las operaciones o bloqueos mediante transacciones de base de datos.
Motivo: evita solapamientos entre copias y purgas, evita depender de la BD para coordinar tareas y evita que una restauración larga retrase el respaldo automático periódico.

### D-07 Entorno temporal limpio mediante base de datos vacía dedicada y verificación estructural/referencial
Elegida: en `run_restore_verification`, crear una base de datos vacía temporal con nombre único (`restore_verify_<id>`) en la instancia de pruebas (`BACKUP_RESTORE_TEST_DB_URL` o servidor configurado), restaurar con `pg_restore`, comprobar ausencia de errores, presencia de todas las tablas esperadas en `expected_tables` y ejecución de lectura e integridad referencial básica (validando restricciones del catálogo y consulta de lectura, admitiendo 0 filas en tablas vacías), eliminando la BD temporal y archivos temporales en `finally`.
Descartada: restaurar sobre tablas existentes truncándolas o exigir conteos mayores que cero en todas las tablas.
Motivo: garantiza un entorno verdaderamente limpio y aislado para cada prueba y funciona tanto en bases recién inicializadas como con datos en producción (`RF-006`).

## Estrategia de tests
- **Unitarios (`pytest`)**:
  - Configuración y checks (`M-01`): valores por defecto y sobrescritura por entorno de intervalos, retención GFS, claves, storage, entradas de `CELERY_BEAT_SCHEDULE` y validación de checks en modo producción (`DEBUG=False`).
  - Cifrado (`M-02`): cifrado y descifrado por bloques con `key_id`, rotación con `BACKUP_ENCRYPTION_LEGACY_KEYS`, aborto explícito ante clave faltante, mal formada, `key_id` desconocido o archivo manipulado sin dejar artefactos en claro.
  - Almacenamiento (`M-03`): escritura, listado autodescubrible, verificación `sha256` al descargar, detección de artefactos manipulados y limpieza de temporales tras fallo (`FilesystemBackupStorage` y pruebas con cliente S3 mockeado/stub para `S3BackupStorage`).
  - Retención GFS, cobertura, alertas y salvaguardas (`M-04`): retención `7d/4w/3m`, protección invariable del último respaldo `verified`, retención conservadora si no existe copia válida/verificada más reciente, distinción entre `pending_verification`/`failed` y `verified` en cobertura, supresión de notificaciones repetidas con alerta abierta, resolución automática en éxito posterior, tolerancia ante caída de BD, detección de ventanas vencidas (`rpo_overdue`, `restore_verify_overdue`), y rechazo por defecto al restaurar sobre BD no vacía o coincidente con producción.
  - Admin (`M-05`): permisos de solo lectura para operadores autorizados y visibilidad de estado de verificación/alertas.
- **Integración (`pytest`)**:
  - Serialización mediante bloqueo Redis entre ejecuciones concurrentes de respaldo y retención, y ejecución de `run_restore_verification` con respaldo más reciente fallido haciendo fallback al respaldo anterior sano (`M-04`).
  - Comando CLI `manage.py db_backup` (`backup`, `verify-restore`, `list`, `restore`, `status`, `apply-retention`, `check-windows`) y tareas Celery (`M-05`, `M-06`).
- **End-to-End real con PostgreSQL y entorno limpio (`pytest` + verificación CLI/Docker)**:
  - Respaldo real con `pg_dump` sobre PostgreSQL, cifrado en origen, almacenamiento en destino separado, limpieza de datos/BD limpia real, descubrimiento directo desde el destino externo sin usar la BD de origen y restauración real con `pg_restore` comprobando recuperación íntegra de esquema y datos, tanto vía suite E2E (cuando `pg_dump`/`pg_restore` están disponibles en el entorno) como en demostración CLI real en el entorno Docker/Compose limpio (`P-02`, `P-03`, criterio de finalización).

## Trazabilidad
| RF | Módulo(s) | Nivel de test |
|---|---|---|
| RF-001 Respaldo automático según el RPO configurado | M-01, M-04, M-05 | Unitario, Integración (concurrencia, `DatabaseScheduler`), E2E |
| RF-002 Cifrado obligatorio en origen e independencia de clave | M-01, M-02, M-04 | Unitario, E2E |
| RF-003 Almacenamiento en ubicación aislada fuera de producción | M-01, M-03, M-04 | Unitario, Integración, E2E |
| RF-004 Retención escalonada y conservación mínima garantizada | M-01, M-04 | Unitario, Integración |
| RF-005 Registro de respaldos y distinción de verificación por restauración | M-03, M-04, M-05, M-06 | Unitario, Integración |
| RF-006 Prueba periódica automática de restauración en entorno limpio | M-01, M-04, M-05, M-06 | Unitario, Integración (fallback ante copia fallida), E2E |
| RF-007 Trazabilidad de ejecuciones y alertas operativas ante fallos o vencimientos | M-01, M-04, M-05, M-06 | Unitario, Integración |
| RF-008 Operación por consola, consulta interna y salvaguarda de restauración | M-03, M-04, M-05, M-06 | Unitario, Integración, E2E (restauración real desde CLI en entorno limpio) |

## RF sin cobertura
ninguno
