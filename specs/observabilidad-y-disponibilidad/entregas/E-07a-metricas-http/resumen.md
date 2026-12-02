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
tráfico real contra la API (por ejemplo, un inicio de sesión) y comprueba en
Redis que las series del minuto quedaron escritas:

```bash
docker compose -f docker/docker-compose.yml exec redis redis-cli KEYS "observability:metrics:*"
```

Deberías ver las claves `:total` del minuto actual y, si la ruta fue de
autenticación, su clave `:auth` con la muestra de latencia (`LRANGE` de la
clave muestra los segundos).

## Líneas reales

372 (código y tests, contra `feat/observabilidad-y-disponibilidad`).

Dentro del límite normal. La entrega completa midió 506 (sobre
`sdd.max_lineas_pr_excepcion`), así que se dividió sin preguntar: esta mitad
contiene el almacén, el middleware y la agregación; la API administrativa de
métricas (T-024) sale como E-07b de la rama de integración tras el merge de
esta, igual que se dividió E-04.

## PR

Pendiente: a la espera de que el usuario verifique la suite en el VPS.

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
