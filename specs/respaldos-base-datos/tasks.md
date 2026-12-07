# Tareas: respaldos-base-datos
Estado: aprobado

- [x] T-001 Configurar app `apps.backups`, dependencias, variables de entorno, volumen Docker y checks de producción
  RF: RF-001, RF-002, RF-003, RF-004, RF-006, RF-007 | Depende de: — | Archivos: 9
  Hecho cuando: `pytest apps/backups/tests/test_config_checks.py` pasa validando lectura de configuración por defecto/entorno y el fallo explícito del system check con `DEBUG=False` sin clave o almacenamiento externo configurado.
  Excepción: andamiaje inicial de la app Django (`apps/backups/__init__.py`, `apps.py`, `checks.py`, `tests/__init__.py`), declaración de dependencias (`backend/requirements.txt`, `backend/Dockerfile`), configuración (`config/settings.py`, `backend/.env.example`) y volumen aislado (`docker/docker-compose.yml`).
  Decisiones: instalar `postgresql-client-16` vía repositorio PGDG en `backend/Dockerfile` para coincidir con `postgres:16-alpine` (Motivo: `pg_dump` 15 falla ante servidor 16; Confianza: [Cierto]; Reversión: cambiar a paquete `postgresql-client` estándar si cambia la imagen base); usar `tempfile.gettempdir()/confiabilidad-backups-dev` como defecto local de `BACKUP_LOCAL_DIR` fuera de Compose con `DEBUG=True` (Motivo: mantener copias dev fuera de `BASE_DIR` sin ensuciar el repo; Confianza: [Cierto]; Reversión: ajustar el default en `config/settings.py`).

- [x] T-002 Implementar cifrado autenticado por bloques (`AES-256-GCM`) y gestor de claves activas e históricas
  RF: RF-002 | Depende de: T-001 | Archivos: 3
  Hecho cuando: `pytest apps/backups/tests/test_crypto.py` pasa verificando cifrado/descifrado por bloques con `key_id`, descifrado de respaldos antiguos usando `BACKUP_ENCRYPTION_LEGACY_KEYS` tras rotación, y aborto con `BackupCryptoError` (sin dejar salidas parciales en claro) ante clave faltante, formato inválido, `key_id` desconocido o archivo alterado.
  Decisiones: usar formato binario `CONFBKP1` con bloques de 4 MiB por defecto, nonce aleatorio de 12 bytes por bloque y AAD con `key_id`, índice de bloque y marcador final (Motivo: impedir reordenamiento/truncamiento en streaming con memoria acotada; Confianza: [Cierto]; Reversión: cambiar formato versionado en `apps/backups/crypto.py`); usar `django.utils.text.format_lazy` en excepciones parametrizadas (Motivo: mantener traducciones perezosas sin exigir `DJANGO_SETTINGS_MODULE` al importar `crypto.py`; Confianza: [Cierto]; Reversión: reemplazar por formato directo si siempre se ejecuta bajo Django configurado); alojar las primitivas `aesgcm_encrypt`, `aesgcm_decrypt` e `InvalidEncryptionTag` en `apps/core/fingerprints.py` (Motivo: cumplir `test_fingerprint_guard.py` sin modificar `huellas-hmac-unificadas`; Confianza: [Cierto]; Reversión: mover a `apps/backups/crypto.py` si se ajusta el guardián).

- [x] T-003 Implementar almacenamiento externo aislado (`S3BackupStorage` y `FilesystemBackupStorage`) con manifiesto autodescubrible
  RF: RF-003, RF-005 | Depende de: T-001 | Archivos: 3
  Hecho cuando: `pytest apps/backups/tests/test_storage.py` pasa verificando subida/descarga con limpieza garantizada de temporales, listado cronológico autodescubrible desde destino sin BD interna, verificación `sha256` al descargar y rechazo ante artefacto alterado tanto en almacenamiento local aislado como en cliente S3 simulado.
  Decisiones: alojar `sha256_file` en `apps/core/fingerprints.py` (Motivo: respetar `test_fingerprint_guard.py` sin alterar `huellas-hmac-unificadas`; Confianza: [Cierto]; Reversión: mover a `storage.py` si se ajusta el guardián); escribir el artefacto cifrado antes del manifiesto al subir y borrar el manifiesto antes del artefacto al eliminar (Motivo: garantizar que ningún respaldo incompleto aparezca como autodescubrible; Confianza: [Cierto]; Reversión: cambiar orden en `apps/backups/storage.py`).

- [x] T-004 Implementar volcado (`pg_dump -Fc`) y restauración segura (`pg_restore`) desde destino externo con salvaguardas de destino
  RF: RF-002, RF-003, RF-008 | Depende de: T-002, T-003 | Archivos: 2
  Hecho cuando: `pytest apps/backups/tests/test_dump_restore.py` pasa verificando generación cifrada, descubrimiento directo en almacenamiento externo sin consultar BD interna, limpieza de temporales en éxito y fallo, y rechazo por defecto al restaurar sobre BD coincidente con producción o no vacía salvo confirmación explícita.
  Decisiones: usar `psycopg.connect` sobre `pg_tables` para detectar destino vacío y capturar `expected_tables` (Motivo: evita parsear salida de `psql` y reutiliza `psycopg`; Confianza: [Cierto]; Reversión: sustituir por subproceso `psql`); aislar archivos temporales en `tempfile.TemporaryDirectory` y borrar `.dump` antes de transferir (Motivo: garantizar cero restos en claro en éxito o fallo; Confianza: [Cierto]; Reversión: gestionar `try/finally` manual).

- [x] T-005 Exponer subcomandos iniciales de `db_backup` (`backup`, `list`, `restore`) y prueba E2E real sobre PostgreSQL en entorno limpio
  RF: RF-003, RF-005, RF-008 | Depende de: T-004 | Archivos: 6
  Hecho cuando: `pytest apps/backups/tests/test_cli_backup_restore.py apps/backups/tests/test_e2e_postgres.py` pasa incluyendo un ciclo real de respaldo cifrado con `pg_dump`, listado autodescubrible y restauración completa con `pg_restore` sobre una base PostgreSQL limpia vacía.
  Excepción: incluye los marcadores vacíos `management/__init__.py` y `management/commands/__init__.py` requeridos por Django y la fijación de `postgresql-client-16` en `.github/workflows/ci.yml` para alinear el cliente de CI con `postgres:16`.
  Decisiones: ejecutar `Command()` directo en `test_cli_backup_restore.py` y `"db_backup"` por nombre en `test_e2e_postgres.py` (Motivo: permitir ejecución unitaria aislada sin settings y descubrimiento completo en Django; Confianza: [Cierto]; Reversión: pasar `"db_backup"` siempre en ambos tests); fijar `postgresql-client-16` en `.github/workflows/ci.yml` (Motivo: el cliente 17 del runner emite `SET transaction_timeout = 0` incompatible con el servidor `postgres:16` del CI; Confianza: [Cierto]; Reversión: actualizar si el servicio `db` sube a PostgreSQL 17).

- [x] T-006 Crear modelos operativos (`BackupRecord`, `BackupExecution`, `BackupAlert`), exclusión mutua en Redis y política de retención GFS
  RF: RF-001, RF-004, RF-005 | Depende de: T-004 | Archivos: 8
  Hecho cuando: `pytest apps/backups/tests/test_models_and_retention.py` pasa verificando migración inicial, serialización mediante bloqueo Redis entre respaldo y retención, retención escalonada (`7d/4w/3m`), protección invariable del último respaldo `verified` y conservación de copias válidas antiguas si no existe una copia válida/verificada más reciente que las sustituya.
  Excepción: la migración inicial `apps/backups/migrations/0001_initial.py` acompaña obligatoriamente a `apps/backups/models.py` junto con `retention.py`, la conexión de bloqueo/registro en `services.py` (`test_dump_restore.py`) y el subcomando `apply-retention` en `db_backup.py` para ofrecer verificación real en consola en `E-03`.
  Decisiones: usar recursión corta `create_backup(..., use_lock=False)` bajo `backup_and_retention_lock()` (Motivo: serializar respaldos y purgas en Redis sin duplicar el cuerpo ni reidentar el código existente; Confianza: [Cierto]; Reversión: extraer helper privado); proteger al menos la copia válida más reciente si aún no existe ningún respaldo `verified` (Motivo: impedir borrado total antes de la primera verificación; Confianza: [Cierto]; Reversión: ajustar `select_retained_backup_ids` en `retention.py`).

- [x] T-007 Implementar prueba periódica de restauración en base vacía temporal con fallback y subcomandos `verify-restore` y `apply-retention`
  RF: RF-004, RF-005, RF-006, RF-008 | Depende de: T-005, T-006 | Archivos: 3
  Hecho cuando: `pytest apps/backups/tests/test_restore_verify.py` pasa demostrando restauración en BD temporal limpia (admitiendo 0 filas en tablas vacías), verificación de tablas esperadas e integridad referencial, limpieza garantizada de la BD temporal, fallback automático a copias anteriores cuando la más reciente falla, distinción entre respaldos generados y verificados, y ejecución vía `manage.py db_backup verify-restore` y `apply-retention`.
  Decisiones: importar `summarize_error` de `apps.core.maintenance` de forma perezosa dentro de `run_restore_verification` (Motivo: mantener `services.py` desacoplado de modelos al importar fuera de Django; Confianza: [Cierto]; Reversión: mover a import superior); validar integridad referencial consultando `pg_constraint WHERE NOT convalidated` y lectura `SELECT EXISTS` por tabla (Motivo: comprobar esquema y restricciones admitiendo 0 filas en tablas vacías; Confianza: [Cierto]; Reversión: ajustar `_check_restored_integrity` en `services.py`).

- [x] T-008 Implementar trazabilidad de ejecuciones, alertas operativas, vigilancia de ventanas y supresión/resolución automática
  RF: RF-007 | Depende de: T-006, T-007 | Archivos: 5
  Hecho cuando: `pytest apps/backups/tests/test_alerts_and_windows.py` pasa verificando registro en `BackupExecution`, apertura de `BackupAlert` y envío único de correo al abrirse la alerta (suprimiendo repetidos mientras siga abierta), tolerancia si la BD está caída (solo logs), detección de ventanas vencidas `rpo_overdue` y `restore_verify_overdue` con margen de gracia y resolución automática tras ejecución exitosa.
  Excepción: incluye la conexión de alertas en `services.py` y `retention.py` y los subcomandos `status`/`check-windows` en `db_backup.py` para ofrecer verificación real por consola en `E-04`.
  Decisiones: redactar contraseñas en URLs PostgreSQL mediante regex antes de truncar en `sanitize_error` (Motivo: impedir exposición de credenciales en `BackupExecution`, `BackupAlert` y correos; Confianza: [Cierto]; Reversión: delegar directo a `summarize_error`); abrir alerta de ventana vencida cuando no existe ningún éxito previo dentro del margen (Motivo: detectar instalaciones donde las tareas nunca han llegado a ejecutarse; Confianza: [Probable]; Reversión: exigir al menos una ejecución previa antes de alertar en `check_overdue_windows`).

- [x] T-009 Implementar tareas Celery (`run_scheduled_backup`, `run_scheduled_restore_verification`, `check_backup_windows`) y panel Admin de solo lectura
  RF: RF-001, RF-005, RF-006, RF-007, RF-008 | Depende de: T-008 | Archivos: 3
  Hecho cuando: `pytest apps/backups/tests/test_tasks_and_admin.py` pasa verificando ejecución de las tres tareas en worker/eager, permisos de solo lectura en Django Admin para operadores autorizados y visualización de cobertura válida (excluyendo respaldos nunca restaurados) y alertas.
  Decisiones: excluir respaldos ya purgados (`deleted_from_storage_at__isnull=False`) en `verified_for_recovery` y en `VerifiedRecoveryFilter` (Motivo: evitar presentar como recuperable un respaldo cuya copia externa ya fue eliminada por retención; Confianza: [Cierto]; Reversión: mostrar solo `verification_status == VERIFIED`).

- [x] T-010 Registrar tareas en `CELERY_BEAT_SCHEDULE` y completar subcomandos CLI (`status`, `check-windows`, `--async`)
  RF: RF-001, RF-005, RF-006, RF-007, RF-008 | Depende de: T-009 | Archivos: 3
  Hecho cuando: `pytest apps/backups/tests/test_beat_and_cli_status.py` pasa verificando sincronización de las 3 tareas en `DatabaseScheduler`, consulta de `manage.py db_backup status`, evaluación `check-windows` y disparo `--async` hacia Celery, y toda la suite `pytest`, `mypy .`, `ruff check .` y `black --check .` queda en verde.
  Decisiones: rechazar la combinación `--async` con `--backup-id` en `verify-restore` (Motivo: evitar ejecutar una verificación de otro respaldo cuando el encolado automático está diseñado para operar sin parámetros manuales sobre la cola periódica; Confianza: [Cierto]; Reversión: aceptar `backup_id: str | None = None` en `run_scheduled_restore_verification`).

- [x] T-011 Corrección: Sanitizar errores en verificación, registrar logs en vencimientos y consultar último respaldo exitoso para RPO
  Tipo: corrección | Origen: validación de RF-007
  RF: RF-007 | Depende de: — | Archivos: 3
  Causa: `services.py` L371/L379 usa `summarize_error` sin redactar credenciales; `alerts.py` L154-156 omite logging al vencer ventana y L167-169 consulta `BackupExecution` (`unique=True`) perdiendo el último éxito tras un fallo posterior; faltan aserciones en `test_alerts_and_windows.py` para `retention`, `caplog`, supresión repetida en `check_overdue_windows` y resolución vía `record_operation_success`.
  Hecho cuando: `test_alerts_and_windows.py` reproduce y verifica todos los casos anteriores (usando `sanitize_error` en `services.py`, logging en `_evaluate_deadline` y referencia estable del último respaldo exitoso para RPO en `alerts.py`) y la suite completa sigue en verde.
  Decisiones: tomar `max(last_exec.finished_at, last_record.created_at)` en `check_overdue_windows` excluyendo registros `FAILED` o purgados (Motivo: conservar la referencia del último respaldo exitoso ante un fallo posterior sin añadir tabla ni migración de historial de ejecuciones; Confianza: [Cierto]; Reversión: añadir columna `last_success_at` en `BackupExecution`).

- [x] T-012 Corrección: Probar verificación real de restauración en BD temporal e integridad referencial sin mockear `_check_restored_integrity`
  Tipo: corrección | Origen: validación de RF-006
  RF: RF-006 | Depende de: — | Archivos: 2
  Causa: `test_restore_verify.py` mockea `_create_temp_database`, `_drop_temp_database`, `run_pg_restore`, `list_public_tables` y `_check_restored_integrity`, y `test_e2e_postgres.py` no ejecuta `verify-restore`, dejando sin cobertura las líneas 249-289 y 376-388 de `services.py`.
  Hecho cuando: existen tests reales/unitarios en `test_restore_verify.py` y `test_e2e_postgres.py` que ejecutan `run_restore_verification` / `db_backup verify-restore` contra PostgreSQL creando y destruyendo la BD temporal, validando tablas esperadas, lectura con 0 filas en tablas vacías, fallo ante tabla faltante o restricción no validada y fallo cuando todos los candidatos fallan, y la suite completa sigue en verde.

- [ ] T-013 Corrección: Verificar en tests la exclusión mutua en `create_backup` y la frecuencia RPO configurable por entorno
  Tipo: corrección | Origen: validación de RF-001
  RF: RF-001 | Depende de: — | Archivos: 2
  Causa: `test_models_and_retention.py` solo comprueba el bloqueo Redis en `apply_retention` y `test_config_checks.py` solo comprueba el valor por defecto `86400.0`.
  Hecho cuando: `test_models_and_retention.py` verifica que `create_backup` con `use_lock=True` adquiere el bloqueo compartido y serializa respaldo/retención concurrentes sin solapamiento, `test_config_checks.py` verifica sobrescritura por variable de entorno de `BACKUP_SCHEDULE_INTERVAL_SECONDS`, y la suite completa sigue en verde.

- [ ] T-014 Corrección: Verificar en tests los cubos semanal/mensual, conservación sin verificado previo y retención automática tras respaldo
  Tipo: corrección | Origen: validación de RF-004
  RF: RF-004 | Depende de: — | Archivos: 2
  Causa: `test_models_and_retention.py` usa fechas donde una sola copia satisface `daily`, `weekly` y `monthly` a la vez, no cubre el escenario sin respaldo `verified` con copias recientes fallidas, y ningún test verifica que `create_backup()` dispare `apply_retention` al finalizar.
  Hecho cuando: `test_models_and_retention.py` valida copias distintas conservadas por `weekly` y `monthly` y la protección de copias antiguas válidas cuando no hay `verified` y las recientes fallaron, `test_dump_restore.py` verifica que `create_backup()` aplica retención por defecto, y la suite completa sigue en verde.

- [ ] T-015 Corrección: Verificar en tests la confirmación explícita de salvaguardas en restauración y el listado `--source all`
  Tipo: corrección | Origen: validación de RF-008
  RF: RF-008 | Depende de: — | Archivos: 2
  Causa: `test_dump_restore.py` y `test_cli_backup_restore.py` solo prueban el rechazo por defecto y no prueban los parámetros `--confirm-target-not-empty` / `--confirm-production-overwrite` ni `db_backup list --source all`.
  Hecho cuando: `test_dump_restore.py` y `test_cli_backup_restore.py` verifican que con las confirmaciones explícitas la restauración procede y `db_backup list --source all` muestra estado combinado y conteo verificado, y la suite completa sigue en verde.

## Entregas
Rama de integración: feat/respaldos-base-datos (los PR de las entregas van contra ella; ver `AGENTS.md`)

- E-01 Andamiaje de `apps.backups`, dependencias, volumen aislado y checks de seguridad
  Tareas: T-001 | Líneas reales: 277 | Rama: feat/respaldos-base-datos-cifrado-almacen
  Cómo probarlo: ejecutar `pytest --no-cov apps/backups/tests/test_config_checks.py`, `python manage.py check` y reconstruir `backend` en Docker verificando que `pg_dump --version` corresponde a PostgreSQL 16 y el volumen `/var/backups/confiabilidad` queda montado separado de `pgdata`.

- E-01b Cifrado autenticado en origen (`AES-256-GCM`) con anillo de claves activas e históricas
  Tareas: T-002 | Líneas reales: 389 | Rama: feat/respaldos-base-datos-cifrado-bloques
  Cómo probarlo: ejecutar `pytest --no-cov apps/backups/tests/test_crypto.py` verificando cifrado/descifrado por bloques con rotación por `key_id` y aborto explícito ante clave faltante o archivo truncado/alterado.

- E-01c Almacenamiento externo aislado (`S3` y `filesystem`) con manifiesto autodescubrible
  Tareas: T-003 | Líneas reales: 390 | Rama: feat/respaldos-base-datos-almacen-externo
  Cómo probarlo: ejecutar `pytest --no-cov apps/backups/tests/test_storage.py` verificando escritura, listado autodescubrible sin BD interna, verificación `sha256` al descargar y limpieza de temporales tras fallo.

- E-02 Volcado, restauración manual en entorno limpio y CLI inicial
  Tareas: T-004, T-005 | Líneas reales: 495 | Rama: feat/respaldos-base-datos-volcado-cli
  Cómo probarlo: ejecutar `python manage.py db_backup backup`, `python manage.py db_backup list --source external`, `python manage.py db_backup restore --target-database-url <CLEAN_DB_URL>` sobre una base PostgreSQL limpia vacía y correr `pytest apps/backups/tests/`.
  Excepción: supera 400 líneas (495 ≤ 500) porque `T-004` (servicio `pg_dump`/`pg_restore`) y `T-005` (comando `db_backup`, test E2E real y cliente PG 16 en CI) forman la unidad mínima verificable fuera de tests (`AGENTS.md`); dividirlos dejaría una entrega solo de capa de servicio sin comando ejecutable.

- E-03 Inventario interno, exclusión mutua en Redis y retención escalonada GFS
  Tareas: T-006 | Líneas reales: 487 | Rama: feat/respaldos-base-datos-retencion-verificacion
  Cómo probarlo: ejecutar `python manage.py migrate`, `python manage.py db_backup backup`, `python manage.py db_backup apply-retention` y `pytest apps/backups/tests/test_models_and_retention.py`.
  Excepción: supera 400 líneas (487 ≤ 500) porque incluye la migración autogenerada `0001_initial.py` (114 líneas) junto con los modelos, retención GFS, bloqueo Redis, sincronización en `services.py` y el subcomando CLI `apply-retention` necesario para verificación real en consola (`AGENTS.md`).

- E-03b Prueba periódica automática de restauración en entorno limpio con fallback
  Tareas: T-007 | Líneas reales: 361 | Rama: feat/respaldos-base-datos-verificacion-restauracion
  Cómo probarlo: ejecutar `python manage.py db_backup verify-restore`, `python manage.py db_backup list` (distinguiendo respaldos verificados de no probados) y `pytest apps/backups/tests/test_restore_verify.py`.

- E-04 Alertas operativas, trazabilidad de ejecuciones y vigilancia de ventanas
  Tareas: T-008 | Líneas reales: 436 | Rama: feat/respaldos-base-datos-alertas-beat-admin
  Cómo probarlo: ejecutar `python manage.py db_backup status`, `python manage.py db_backup check-windows` y `pytest apps/backups/tests/test_alerts_and_windows.py`.
  Excepción: supera 400 líneas (436 ≤ 500) porque `T-008` conecta las alertas en `services.py` y `retention.py` y expone `status` y `check-windows` en `db_backup.py` para permitir verificación real en consola (`AGENTS.md`) separada de Celery Beat y Admin (`E-04b`).

- E-04b Tareas Celery Beat, disparo asíncrono CLI y panel Admin de solo lectura
  Tareas: T-009, T-010 | Líneas reales: 397 | Rama: feat/respaldos-base-datos-celery-y-admin
  Cómo probarlo: ejecutar `python manage.py db_backup backup --async` y `verify-restore --async` con `worker` y `beat` activos en Compose con intervalos reducidos, consultar `/admin/backups/` y completar la demostración final de restauración en entorno limpio.

- E-05 Correcciones de validación (alertas, verificación real en BD temporal y cobertura de requisitos)
  Tareas: T-011, T-012, T-013, T-014, T-015 | Líneas reales: pendiente | Rama: feat/respaldos-base-datos-correcciones-validacion
  Cómo probarlo: ejecutar `python manage.py db_backup verify-restore`, `python manage.py db_backup list --source all`, `python manage.py db_backup check-windows` y `pytest --no-cov apps/backups/tests/`.

## RF sin tarea
ninguno
