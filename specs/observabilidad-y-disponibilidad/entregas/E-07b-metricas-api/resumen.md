# Resumen de entrega E-07b: métricas actuales por API administrativa

## Qué se hizo

Se añadió `MetricsView` (`GET /api/observability/metrics/`), que expone la
ventana móvil de cinco minutos calculada por E-07a: totales de peticiones,
errores 5xx, tasa (`rate`, como fracción), número de muestras y percentil 95
de latencia de autenticación en segundos. Sin datos la tasa y el p95 llegan
como `null`; si Redis no responde, la vista responde `503 metrics_unavailable`
en lugar de inventar cifras. Solo superadministradores con sesión pueden
consultarla.

## Tareas que la completan

- T-024 (API de métricas actuales) — commit `9b0c5f6`.

## Cómo ejecutarlo y probarlo

Haz pull y cambia de rama:

```bash
git fetch origin
git switch feat/observabilidad-y-disponibilidad-metricas-api
```

Esta entrega no añade migraciones. Ejecuta los tests de la API:

```bash
docker compose -f docker/docker-compose.yml exec backend pytest apps/observability/tests/test_metrics_api.py --no-cov
```

Deberías ver 5 tests pasando: superusuario con datos, sin datos (nulos),
Redis caído con `503`, y los dos casos sin permiso.

Con la sesión de un superadministrador se puede consultar en vivo desde el
navegador o con httpie; genera antes un poco de tráfico para que la ventana
tenga muestras.

## Líneas reales

134 (código y tests, contra `feat/observabilidad-y-disponibilidad`).

## PR

PR #185, fusionado en `feat/observabilidad-y-disponibilidad` el 2026-12-02.

## Mutante

Mutante: en `MetricsView.get`, responder con nulos cuando la agregación falla
en lugar de `503 metrics_unavailable`.
Resultado: **muerto** — `test_metrics_unavailable_when_redis_fails` falla
porque espera 503 con `{"code": "metrics_unavailable"}` y recibe 200 con la
ventana vacía.

## Marco teórico

**¿Por qué 503 cuando Redis falla y no un cero?** La ausencia de datos y la
imposibilidad de medir no son lo mismo. Una ventana vacía devuelve `null`
porque el sistema midió y no encontró nada; un almacén caído devuelve 503
porque el sistema no puede ni mirar. Responder cero en el segundo caso
confundiría «no ha pasado nada» con «no puedo saber qué ha pasado», y esa
diferencia es justo la que el motor de incidentes usa para marcar una
métrica como `unknown` en lugar de sana.
