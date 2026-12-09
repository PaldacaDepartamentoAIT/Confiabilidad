# Entrega E-01 · Andamiaje de `apps.backups`, dependencias, volumen aislado y checks de seguridad

Rama: `feat/respaldos-base-datos-cifrado-almacen` · PR:
[PaldacaDepartamentoAIT/Confiabilidad#171](https://github.com/PaldacaDepartamentoAIT/Confiabilidad/pull/171) ·
Líneas de código y tests: 277 (límite: 400).

> Nota sobre el alcance de la entrega: al medir el tamaño real tras implementar `T-001` (277 líneas) y `T-002` (358 líneas), ambos superaban juntos el límite de `400` líneas por PR (`sdd.max_lineas_pr`), por lo que la entrega original se dividió en `E-01` (`T-001`), `E-01b` (`T-002`) y `E-01c` (`T-003`).

## Qué se hizo
- **App dedicada `apps.backups` y configuración de entorno** (`RF-001`, `RF-002`, `RF-003`, `RF-004`, `RF-006`, `RF-007`): se registró `apps.backups` en `backend/config/settings.py` y se añadieron todas las variables configurables (`BACKUP_SCHEDULE_INTERVAL_SECONDS=86400`, `BACKUP_RESTORE_TEST_INTERVAL_SECONDS=604800`, `BACKUP_WINDOW_CHECK_INTERVAL_SECONDS=3600`, márgenes de gracia, retención `7/4/3`, claves activa e históricas `BACKUP_ENCRYPTION_ACTIVE_KEY` / `BACKUP_ENCRYPTION_LEGACY_KEYS`, backend `BACKUP_STORAGE_BACKEND`, parámetros S3 / `BACKUP_LOCAL_DIR`, `BACKUP_RESTORE_TEST_DB_URL` y `BACKUP_ALERT_EMAILS`), documentadas en `backend/.env.example`.
- **Dependencias e infraestructura en Docker** (`RF-002`, `RF-003`): se añadieron `cryptography>=42` y `boto3>=1.35` en `backend/requirements.txt` (con sus exclusiones de stubs en `backend/pyproject.toml`), `postgresql-client-16` vía PGDG en `backend/Dockerfile` y el volumen aislado `backups_data:/var/backups/confiabilidad` separado de `pgdata` en `docker/docker-compose.yml`.
- **System checks de producción** (`RF-002`, `RF-003`): `backend/apps/backups/checks.py` valida el formato `<key_id>:<base64_32bytes>` de las claves históricas (`backups.E003`) y, con `DEBUG=False`, exige una clave activa válida (`backups.E001`) y almacenamiento externo `s3` completo o `filesystem` absoluto fuera de `BASE_DIR` (`backups.E002`).
- **Tests añadidos**: `backend/apps/backups/tests/test_config_checks.py` cubre el registro de la app, valores por defecto, tolerancia en `DEBUG=True` y fallos esperados (`backups.E001`, `backups.E002`, `backups.E003`) en modo producción.

## Tareas
El detalle de cada tarea, con su «Hecho cuando», está en [`tasks.md`](../../tasks.md).

| Tarea | Título | Commit |
|---|---|---|
| T-001 | Configurar app `apps.backups`, dependencias, variables de entorno, volumen Docker y checks de producción | `7087916` |

## Cómo ejecutarlo y probarlo
Desde la raíz del repositorio (`~/Confiabilidad` en el VPS con `COMPOSE_FILE` configurado según [README.md](../../../../README.md), usando `docker compose` sin `-f` para aplicar `docker/docker-compose.remote.yml` y el puerto `8001` del backend en `127.0.0.1`).

Reconstruye la imagen del backend y levanta los servicios base:
```bash
docker compose up -d --build db redis backend
```
Deberías ver los servicios `db`, `redis` y `backend` en ejecución sin errores (`backend` en `127.0.0.1:8001` en el VPS).

Comprueba que `pg_dump` dentro del contenedor corresponde a PostgreSQL 16 y que el volumen aislado existe fuera de `pgdata`:
```bash
docker compose exec backend pg_dump --version
```
Deberías ver `pg_dump (PostgreSQL) 16.x`.

Ejecuta los tests de esta entrega (sin umbral global de cobertura por ser una ejecución parcial) y la suite completa con cobertura:
```bash
docker compose exec backend pytest --no-cov apps/backups/tests/test_config_checks.py
```
Deberías ver los 5 tests de `test_config_checks.py` en verde.

```bash
docker compose exec backend pytest
```
Deberías ver toda la suite en verde con cobertura ≥ 80 %.

Comprueba tipos, lint y formato en el backend:
```bash
docker compose exec backend sh -c "mypy . && ruff check . && black --check ."
```
Deberías ver la salida limpia sin errores.

Comprueba los system checks de Django con la configuración de desarrollo:
```bash
docker compose exec backend python manage.py check
```
Deberías ver `System check identified no issues (0 silenced).`.
