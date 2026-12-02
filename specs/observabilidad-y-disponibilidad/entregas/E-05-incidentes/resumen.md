# Resumen de entrega E-05: incidentes con rachas y simulación CLI

## Qué se hizo

Se añadió el modelo `OperationalIncident` (UUID, clave de incidente, categoría,
estado `pending/open/closed`, rachas de incumplimiento y de sanas, último valor
JSON y marcas de alerta/recuperación) con una restricción parcial que impide
dos incidentes abiertos con la misma clave. Se añadió el motor
(`engine.py`): cada evaluación `breach`, `healthy` o `unknown` actualiza las
rachas; el incidente se abre al alcanzar los incumplimientos exigidos por su
clave (1 para dependencias y fallos de correo, 5 para tasa de errores API y
latencia de autenticación, 10 para acumulación de tareas), se cierra tras tres
evaluaciones sanas consecutivas y no duplica filas mientras permanece abierto.
Se añadió el comando `manage.py observability_incidents --dependency <clave>
--breaches N --healthy M`, que simula evaluaciones a través del mismo motor que
usará la sonda, sin ningún endpoint público de chaos.

## Tareas que la completan

- T-015 (modelo de incidentes operativos) — commit `244d7bb`.
- T-016 (motor de rachas y recuperación) — commit `158cc88`.
- T-017 (simulación CLI de incidentes de dependencias) — commit `27375a6`.

## Cómo ejecutarlo y probarlo

Haz pull y cambia de rama:

```bash
git fetch origin
git switch feat/observabilidad-y-disponibilidad-incidentes
```

Ejecuta la migración:

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py migrate
```

Deberías ver la migración `0005_operationalincident` aplicándose.

Ejecuta los tests del modelo, del motor y del comando:

```bash
docker compose -f docker/docker-compose.yml exec backend pytest apps/observability/tests/test_incidents.py apps/observability/tests/test_incident_engine.py apps/observability/tests/test_incident_command.py --no-cov
```

Deberías ver 13 tests pasando. Simula una caída de caché que luego se
recupera (por defecto, 1 incumplimiento y 3 sanas: abre y cierra):

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py observability_incidents --dependency cache
```

Deberías ver JSON con `"state": "closed"`, `"healthy_streak": 3`. Para dejar
un incidente abierto y verlo en la base de datos:

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py observability_incidents --dependency queue --breaches 2 --healthy 0
```

Deberías ver `"state": "open"`, `"breach_streak": 2`, y al repetir el comando
que la fila sigue única (deduplicación).

## Líneas reales

433 (código y tests, contra `feat/observabilidad-y-disponibilidad`).

Excepción: supera `sdd.max_lineas_pr` (400) porque la entrega nació planeada
como un único corte vertical: el modelo persiste las rachas que cuenta el
motor y el comando de simulación es la única forma visible de ejercitar ambos.
Dividirla dejaría una mitad interna (modelo y motor sin consumidor visible) y
otra visible (un comando sin nada que simular), la división por capas que las
reglas prohíben. Está dentro de `sdd.max_lineas_pr_excepcion` (500).

## PR

PR #182, fusionado en `feat/observabilidad-y-disponibilidad` el 2026-12-02.

## Mutante

Mutante: en `engine.py`, cambiar `HEALTHY_TO_CLOSE = 3` por `4` (exigir una
evaluación sana extra antes de cerrar).
Resultado: **muerto** — `test_engine_closes_after_three_consecutive_healthy`
falla porque la tercera sana devuelve `updated` en vez de `closed`, y
`test_incident_command_closes_after_three_healthy` falla porque el comando
deja el incidente abierto.

## Marco teórico

**¿Por qué existe el estado `pending` si el plan decía `open | closed`?** Las
rachas de incumplimiento viven en el propio incidente (así lo define el
plan), pero RF-009 y RF-012 exigen contar 5 y 10 incumplimientos
*consecutivos* antes de alertar. Alguien tiene que llevar esa cuenta antes de
que el incidente exista como tal: cada ciclo crea una fila `pending` que
acumula incumplimientos y pasa a `open` justo al alcanzar su umbral; si las
evaluaciones sanas rompen la racha, la fila `pending` queda a cero sin haber
sido nunca un incidente real. Sin ella, la única alternativa sería abrir el
incidente en el primer incumplimiento (alertando antes de tiempo) o perder la
cuenta al reiniciar el proceso.

**¿Por qué `unknown` rompe la racha de incumplimiento pero no avanza la de
recuperación?** Una muestra sin datos suficientes (por ejemplo, una ventana con
menos de veinte peticiones) no demuestra ni incumplimiento ni salud. Si
contara como sana, una caída con el tráfico quieto se «recuperaría» sola; si
contara como incumplimiento, un período de calma abriría alertas injustificadas.
Por eso es neutral para la recuperación (no la avanza) pero conservador con las
alertas (rompe la cuenta de incumplimientos): una alerta exige evidencia real y
consecutiva, no la acumulación de silencios.
