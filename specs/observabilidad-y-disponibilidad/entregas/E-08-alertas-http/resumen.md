# Resumen de entrega E-08: alertas por errores API y latencia

## Qué se hizo

Se conectaron las métricas de E-07 con el motor de incidentes de E-05. Los
evaluadores (`metric_alerts.py`) clasifican cada ventana móvil de cinco
minutos: la tasa de errores API es incumplimiento solo con al menos veinte
peticiones y una tasa estrictamente superior al 5 %, y la latencia de
autenticación solo con al menos diez muestras y un p95 estrictamente superior
a un segundo; por debajo del mínimo de muestra, o con Redis caído, la
evaluación queda desconocida. El ciclo del monitor evalúa ahora ambas
métricas cada minuto junto a las dependencias, así que cinco cálculos
consecutivos en incumplimiento abren el incidente `api_error_rate` o
`auth_latency`, envían su correo operativo y lo cierran con su recuperación
tras tres evaluaciones sanas.

## Tareas que la completan

- T-025 (alerta por cinco ventanas de errores API) — commit `f1ff903`.
- T-026 (alerta por cinco ventanas de latencia) — commit `05c7074`.

## Cómo ejecutarlo y probarlo

Haz pull y cambia de rama:

```bash
git fetch origin
git switch feat/observabilidad-y-disponibilidad-alertas-http
```

Ejecuta los tests de ambas alertas:

```bash
docker compose -f docker/docker-compose.yml exec backend pytest apps/observability/tests/test_api_error_alert.py apps/observability/tests/test_auth_latency_alert.py --no-cov
```

Deberías ver 10 tests pasando: apertura tras cinco ventanas consecutivas en
incumplimiento, racha rota por una ventana sana, muestra insuficiente que ni
siquiera inicia un ciclo, el umbral exacto que no alerta y Redis caído que
deja la métrica desconocida.

Verificación en vivo: inyecta a mano una ventana en mal estado (21 peticiones
con 11 errores, más del 5 % con muestra suficiente) en el minuto actual, en
el índice de la caché:

```bash
docker compose -f docker/docker-compose.yml exec redis redis-cli -n 1 INCRBY "observability:metrics:$(date -u +%Y-%m-%dT%H:%M):total" 21
```

```bash
docker compose -f docker/docker-compose.yml exec redis redis-cli -n 1 INCRBY "observability:metrics:$(date -u +%Y-%m-%dT%H:%M):errors" 11
```

Ejecuta cinco ciclos del monitor (rápido, para que la ventana siga viva en
sus cinco minutos de TTL):

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py observability_monitor --once
```

Deberías ver en la quinta ejecución el correo de alerta con
`incident_key: api_error_rate` impreso por el backend de consola.

## Líneas reales

206 (código y tests, contra `feat/observabilidad-y-disponibilidad`).

## PR

PR #186, fusionado en `feat/observabilidad-y-disponibilidad` el 2026-12-02.
Verificado en vivo en el VPS: una ventana inyectada a mano (21 peticiones, 11
errores) abrió el incidente `api_error_rate` por el daemon y los ciclos
manuales; el correo solo faltaba porque la tabla de destinatarios estaba
vacía.

## Mutante

Mutante: en `evaluate_api_error_rate`, cambiar el mínimo de muestra a
`totals < 1` (alertar con cualquier ventana).
Resultado: **muerto** — `test_alert_ignores_windows_below_minimum_requests`
falla porque una ventana de 19 peticiones pasa de `unknown` a `breach` y el
incidente se abre tras cinco ciclos que antes ni iniciaban el ciclo.

## Marco teórico

**¿Por qué «al menos veinte peticiones» y no cualquier ventana?** Con dos
peticiones y un error la tasa es del 50 %, pero esa muestra no prueba nada:
una sola caída casual dominaría una ventana casi vacía y alertaría por ruido.
El mínimo de muestra (veinte peticiones para la tasa, diez para la latencia)
separa «hay un problema real» de «apenas ha pasado tráfico». Y por eso la
ventana insuficiente es desconocida y no sana: ni acredita salud ni la
fabrica; simplemente no avanza ninguna racha. Una racha de incumplimientos
exige cinco ventanas *válidas* consecutivas, no cinco minutos de silencio.

**¿Por qué estrictamente superior?** RF-009 pide «tasa superior al 5 %» y
RF-010 «p95 superior a un segundo». Igualar el umbral (tasa 5,0 % o p95 de
exactamente 1000 ms) es estar *en* el límite, no sobre él: la métrica se
considera conforme. Alertar en la frontera convertiría el objetivo en
«como mucho el umbral», que es más estricto de lo que la spec pide.
