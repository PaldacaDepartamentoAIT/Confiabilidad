# Resumen de entrega E-07a: series Redis, middleware y agregación de métricas

## Qué se hizo

Se añadió el almacén de series por minuto (`metrics.py`): contadores de
peticiones y de respuestas 5xx y muestras de latencia de autenticación, todos
con TTL de diez minutos y clave de minuto UTC. Se añadió el middleware
(`middleware.py`) que clasifica rutas: excluye `/api/health/` y todo
`/api/observability/`, cuenta los 5xx como errores (nunca los 4xx), registra
la duración de los flujos de autenticación (registro/verificación, login,
logout, sesión, contraseña y `/_allauth/`) y no rompe la operación de negocio
si el almacén falla. La configuración lo activa al final de `MIDDLEWARE`. La
agregación calcula sobre la ventana móvil de cinco minutos la tasa de errores
(total y errores sumados por minuto) y el percentil 95 con la regla de rango
más próximo sobre todas las muestras juntas, devolviendo desconocido cuando
no hay datos.

## Tareas que la completan

- T-021 (series Redis de peticiones y latencias) — commit `bf5a1bc`.
- T-022 (middleware de API y autenticación) — commit `f399436`.
- T-023 (agregación móvil y registro del middleware) — commit `524c2cf`.

## Cómo ejecutarlo y probarlo

Haz pull y cambia de rama:

```bash
git fetch origin
git switch feat/observabilidad-y-disponibilidad-metricas-http
```

Ejecuta los tests del almacén, del middleware y de la agregación:

```bash
docker compose -f docker/docker-compose.yml exec backend pytest apps/observability/tests/test_metric_store.py apps/observability/tests/test_metrics_middleware.py apps/observability/tests/test_metric_aggregation.py --no-cov
```

Deberías ver 16 tests pasando. El middleware ya está activo: genera algo de
tráfico real contra la API y comprueba en Redis que las series del minuto
quedaron escritas. Las métricas usan el índice de la caché (`CACHE_URL`,
derivado a `/1`), así que la consulta lleva `-n 1`:

```bash
curl -s -o /dev/null http://localhost:8001/api/app/v1/auth/session
```

```bash
docker compose -f docker/docker-compose.yml exec redis redis-cli -n 1 KEYS "observability:metrics:*"
```

Deberías ver la clave `:total` del minuto actual y la de `:auth` con la
muestra de latencia de la sesión (`redis-cli -n 1 LRANGE <clave-auth> 0 -1`
muestra los segundos).

## Líneas reales

372 (código y tests, contra `feat/observabilidad-y-disponibilidad`).

Dentro del límite normal. La entrega completa midió 506 (sobre
`sdd.max_lineas_pr_excepcion`), así que se dividió sin preguntar: esta mitad
contiene el almacén, el middleware y la agregación; la API administrativa de
métricas (T-024) sale como E-07b de la rama de integración tras el merge de
esta, igual que se dividió E-04.

## PR

PR #184, fusionado en `feat/observabilidad-y-disponibilidad` el 2026-12-02.

## Mutante

Mutante: en `MetricsMiddleware._register`, cambiar el umbral de error a
`response.status_code >= 400` (contar los 4xx como errores).
Resultado: **muerto** — `test_middleware_ignores_4xx_as_errors` falla porque
un 404 pasa de un solo `incr` (total) a dos (total y errores), y
`test_middleware_counts_5xx_as_errors` deja de distinguir unos de otros.

## Marco teórico

**¿Por qué rango más próximo y no promediar percentiles?** El percentil 95
«por minuto» y luego promediado inventa un número que ninguna petición real
midió: el promedio de percentiles no es el percentil de nada. La regla de
rango más próximo toma todas las muestras de los cinco minutos, las ordena y
elige la posición `ceil(0,95 × n)`: con 20 muestras, la 19.ª. Es el valor más
pequeño que al menos el 95 % de las peticiones no supera, calculado sobre
evidencia real y sin suavizar picos.

**¿Por qué TTL de diez minutos si la ventana es de cinco?** La ventana móvil
lee siempre los últimos cinco minutos, pero un cálculo que se retrase unos
minutos (carga del servidor, pausa del proceso) aún necesita leer series
recientes. Diez minutos da margen a ese retraso sin acumular basura histórica
en Redis: lo que supera el doble de la ventana ya no sirve para ninguna
lectura y caduca solo.
