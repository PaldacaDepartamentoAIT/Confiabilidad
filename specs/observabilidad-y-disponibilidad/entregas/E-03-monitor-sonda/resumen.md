# Resumen de entrega E-03: monitor independiente con diario persistente

## Qué se hizo

Se añadió el modelo `HealthCheckResult` (una fila por minuto UTC con el resultado
HTTP y el estado de cada dependencia), un diario SQLite (`journal.py`) que funciona
independientemente de PostgreSQL, y la sonda HTTP (`monitor.py`) que consulta
`/api/observability/status/` con el token del monitor. Se creó el comando
`manage.py observability_monitor` con modo `--once` y daemon. Se añadió el proceso
`observability-monitor` a Docker Compose con el volumen `observabilitydata` para
que el diario sobreviva a recreaciones del contenedor.

## Tareas que la completan

- T-008 (modelo de comprobaciones de disponibilidad) — commit `a28a1b2`.
- T-009 (diario SQLite persistente de comprobaciones) — commit `a28a1b2`.
- T-010 (sonda HTTP y comando del monitor) — commit `a28a1b2`.
- T-011 (proceso y volumen del monitor en Compose) — commit `a28a1b2`.

## Cómo ejecutarlo y probarlo

La sonda necesita el token del monitor. Añade a `backend/.env` (solo dev; el de
producción se gestiona con SOPS):

```
OBSERVABILITY_MONITOR_TOKEN=dev-monitor-token
```

Después cambia de rama y levanta los servicios para que el backend relea el `.env`
y se cree el proceso `observability-monitor`:

```bash
git fetch origin
git switch feat/observabilidad-y-disponibilidad-monitor-sonda
```

```bash
docker compose -f docker/docker-compose.yml up -d
```

Ejecuta las migraciones:

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py migrate
```

Deberías ver `observability` en la lista y la migración `0003_healthcheckresult`
aplicándose.

Ejecuta los tests del monitor:

```bash
docker compose -f docker/docker-compose.yml exec backend pytest apps/observability/tests/test_health_check_result.py apps/observability/tests/test_journal.py apps/observability/tests/test_monitor.py --no-cov
```

Ejecuta una comprobación real desde el contenedor:

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py observability_monitor --once
```

Deberías ver `available=True http=200 synced=1` si las tres dependencias están sanas,
o `available=False http=503` si alguna está caída.

Para probar el daemon en Compose, revisa sus logs:

```bash
docker compose -f docker/docker-compose.yml logs -f observability-monitor
```

Deberías ver el monitor ejecutando comprobaciones cada 60 segundos. El diario
persiste en el volumen `observabilitydata`, así que sobrevive a recreaciones.

## Líneas reales

496 (código y tests, contra `feat/observabilidad-y-disponibilidad`).

Excepción: supera `sdd.max_lineas_pr` (400) porque el modelo, el diario SQLite, la
sonda HTTP y el proceso Compose forman un único corte vertical: el modelo guarda lo
que el diario escribe, el diario alimenta la sonda y el proceso ejecuta la sonda.
Separar cualquiera dejaría una pieza no funcional (un modelo sin sonda, o un diario
sin almacenamiento). Está dentro de `sdd.max_lineas_pr_excepcion` (500).

## PR

PR #179, fusionado en `feat/observabilidad-y-disponibilidad` el 2026-12-01.

## Mutante

Mutante: en `Journal.mark_synced`, cambiar `SET synced = 1` por `SET synced = 0`
(sin marcar la entrada como sincronizada).
Resultado: **muerto** — `test_journal_marks_synced` falla porque el diario sigue
devolviendo la entrada como pendiente, y `test_sync_to_postgres_creates_health_check`
también falla porque `journal.unsynced()` no queda vacío tras sincronizar.

## Marco teórico

**¿Por qué un diario SQLite además de PostgreSQL?** El objetivo de disponibilidad
exige detectar una caída de la propia base de datos. Si el único almacenamiento de
comprobaciones fuera PostgreSQL, una caída de PostgreSQL dejaría al monitor sin
dónde registrar lo que acaba de detectar. El diario SQLite vive en un volumen
independiente del contenedor y no depende de ningún servicio externo: el monitor
siempre puede escribir en él. Cuando PostgreSQL se recupera, el monitor sincroniza
las filas pendientes del diario al modelo `HealthCheckResult` para que la API y el
cálculo mensual funcionen sobre PostgreSQL.
