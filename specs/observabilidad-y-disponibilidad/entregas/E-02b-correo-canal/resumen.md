# Resumen de entrega E-02b: canal SMTP y correo de prueba

## Qué se hizo

Se añadió el modelo `OperationalEmailRequest` con deduplicación por clave,
estados `pending/sent/failed` y contador de intentos. Se implementó el mailer
operativo (`apps/observability/mailer.py`), que envía `EmailMessage` por SMTP
directo sin pasar por Celery ni por la bandeja de cuentas, con hasta tres
intentos y esperas de 5 y 15 segundos. Se añadió el endpoint
`POST /api/observability/emails/test/` para superadministradores, que envía un
correo de prueba a todos los destinatarios registrados y devuelve el resultado.

## Tareas que la completan

- T-005 (solicitudes deduplicadas de correo operativo) — commit `0f0a951`.
- T-006 (canal SMTP directo con presupuesto de reintentos) — commit `0f0a951`.
- T-007 (envío de prueba visible por API) — commit `0f0a951`.

## Cómo ejecutarlo y probarlo

Haz pull y ejecuta las migraciones:

```bash
git pull origin feat/observabilidad-y-disponibilidad-correo-canal
```

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py migrate
```

Ejecuta los tests del canal:

```bash
docker compose -f docker/docker-compose.yml exec backend pytest apps/observability/tests/test_operational_email.py apps/observability/tests/test_operational_mailer.py apps/observability/tests/test_operational_email_api.py --no-cov
```

Ejecuta `mypy`:

```bash
docker compose -f docker/docker-compose.yml exec backend mypy .
```

Ejecuta `ruff`:

```bash
docker compose -f docker/docker-compose.yml exec backend ruff check .
```

Comprueba `black`:

```bash
docker compose -f docker/docker-compose.yml exec backend black --check .
```

Para probarlo con la API, añade al menos un destinatario desde la UI de Django
admin o con `curl` autenticado como superadministrador, y luego envía el correo
de prueba. En desarrollo el backend de correo imprime el mensaje en la consola
del contenedor `backend`.

## Líneas reales

386 (código y tests, contra `feat/observabilidad-y-disponibilidad`).

## PR

PR #178, fusionado en `feat/observabilidad-y-disponibilidad` el 2026-12-01.

## Mutante

Mutante: cambiar `_RETRY_DELAYS_SECONDS = (0, 5, 15)` por `(0,)`.
Resultado: **muerto** — `test_send_operational_email_retries_three_times` falla porque solo
hay un intento en lugar de tres.

## Marco teórico

**¿Por qué SMTP directo y no el outbox de cuentas?** El outbox de
`apps.emails` guarda cada correo en PostgreSQL y lo entrega con Celery. Eso
funciona bien para correos de usuario, pero la alerta de una caída de base de
datos no puede depender de la propia base de datos ni de la cola para salir.
El mailer operativo envía directamente contra SMTP, sin fila previa ni broker,
y registra el resultado en `OperationalEmailRequest` cuando la base de datos
está disponible.
