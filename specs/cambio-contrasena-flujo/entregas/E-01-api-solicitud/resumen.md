# Entrega E-01 · Configuración de límites, throttling independiente y mensaje neutro

Rama: `feat/cambio-contrasena-flujo-api-solicitud` · PR: pendiente ·
Líneas de código y tests: 315 (límite: 400).

## Qué se hizo
- **Configuración de límites y periodicidad** (`RF-018`, `RF-019`, `RF-023`): se añadieron en `backend/config/settings.py` y `backend/apps/accounts/conf.py` las variables `PASSWORD_RESET_RATE_EMAIL_IP_INTERVAL_SECONDS` (`60`), `PASSWORD_RESET_RATE_EMAIL_IP_PER_HOUR` (`5`), `PASSWORD_RESET_RATE_IP_PER_HOUR` (`20`), `PASSWORD_RESET_RATE_FLOW_IP_PER_HOUR` (`60`) y `PURGE_STALE_PASSWORD_RESETS_INTERVAL_SECONDS` (`3600.0`), con validación de valores mayores o iguales que `1` (`ImproperlyConfigured` si `< 1`).
- **Contadores de throttling propios** (`RF-018`, `RF-019`): se añadieron en `backend/apps/accounts/throttling.py` las funciones `check_password_reset_email_ip`, `check_password_reset_ip`, `record_password_reset_ip` y `check_password_reset_flow_ip` con prefijos `password-reset-rate:*` independientes de los del registro y normalización de correo con huella HMAC.
- **Mensaje neutro multiidioma** (`RF-003`, `RF-022`): se añadió `password_reset_neutral_text` en `backend/apps/accounts/api/messages.py` para `es`, `pt-BR` y `en` sin revelar nunca si existe una cuenta activa.
- **Tests añadidos**: `backend/apps/accounts/tests/test_password_reset_conf.py` (12 tests de valores por defecto, sobrescritura por settings y variables de entorno, y errores `< 1`) y `backend/apps/accounts/tests/test_password_reset_throttling.py` (15 tests de intervalos, cuotas por hora, independencia respecto al registro, normalización Unicode y textos neutros).

## Tareas
El detalle de cada tarea, con su «Hecho cuando», está en [`tasks.md`](../../tasks.md).

| Tarea | Título | Commit |
|---|---|---|
| T-001 | Configuración de límites de frecuencia y periodicidad del restablecimiento | `10bbe20` |
| T-002 | Contadores independientes de frecuencia y mensaje neutro en backend | `3ae8061` |

## Cómo ejecutarlo y probarlo
Desde la raíz del repositorio, en un entorno con Docker, PostgreSQL y Redis disponibles. Para evitar conflictos con el puerto `8000` (y usar la superposición `docker-compose.remote.yml` si también levantas servidores web), basta con levantar `db` y `redis` y ejecutar las comprobaciones con `run --rm backend`:

Levanta PostgreSQL y Redis:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d db redis
```
Deberías ver ambos servicios en marcha sin ocupar el puerto `8000`.

Ejecuta los tests de esta entrega (sin umbral global de cobertura por ser una ejecución parcial):
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml run --rm backend pytest --no-cov apps/accounts/tests/test_password_reset_conf.py apps/accounts/tests/test_password_reset_throttling.py
```
Deberías ver los 27 tests en verde.

Comprueba tipos, lint y formato en el backend:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml run --rm backend sh -c "mypy . && ruff check . && black --check ."
```
Deberías ver la salida limpia sin errores.

Prueba manualmente desde consola que los límites configurados, el bloqueo por pareja correo+IP en Redis (independiente del registro) y los mensajes neutros en los tres idiomas funcionan:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml run --rm backend python manage.py shell -c "from apps.accounts import conf, throttling; from apps.accounts.api import messages; print('defaults:', conf.password_reset_rate_email_ip_per_hour(), conf.password_reset_rate_ip_per_hour(), conf.password_reset_rate_flow_ip_per_hour()); print('first:', throttling.check_password_reset_email_ip('demo@example.com', '192.0.2.10', now=1000.0)); print('second:', throttling.check_password_reset_email_ip('demo@example.com', '192.0.2.10', now=1010.0)); print('reg_independent:', throttling.check_email_ip('demo@example.com', '192.0.2.10', now=1010.0)); print('es:', messages.password_reset_neutral_text('es'))"
```
Deberías ver `defaults: 5 20 60`, `first: Verdict(allowed=True, retry_after=0)`, `second: Verdict(allowed=False, retry_after=50)`, `reg_independent: Verdict(allowed=True, retry_after=0)` y el texto neutro en español.
