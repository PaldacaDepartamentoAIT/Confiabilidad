# Resumen de entrega E-04a: disponibilidad mensual consultable por CLI

## Qué se hizo

Se añadió el modelo `MaintenanceWindow` (ventanas históricas con zona IANA,
estados `scheduled/active/completed/cancelled`, restricción de fin posterior a
inicio y unicidad de una única ventana `scheduled` a la vez, con intervalos
efectivos `[inicio, fin)`). Se añadió el cálculo mensual de disponibilidad
(`availability.py`): porcentaje de comprobaciones correctas sobre las ranuras
esperadas desde la activación del monitor, contando los minutos ausentes como
indisponibilidad, excluyendo las ventanas no canceladas y devolviendo `no_data`
cuando el mes no tiene ninguna comprobación fuera del mantenimiento. El comando
`manage.py observability_availability [--month YYYY-MM]` expone el informe en JSON
por CLI.

## Tareas que la completan

- T-012 (modelo histórico de ventanas de mantenimiento) — commit `12ca84c`.
- T-013 (cálculo mensual y comando de disponibilidad) — commit `29f9fe5`.

## Cómo ejecutarlo y probarlo

Haz pull, cambia de rama y ejecuta las migraciones:

```bash
git fetch origin
git switch feat/observabilidad-y-disponibilidad-disponibilidad-mensual
```

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py migrate
```

Deberías ver la migración `0004_maintenancewindow` aplicándose.

Ejecuta los tests de ventanas y del cálculo mensual:

```bash
docker compose -f docker/docker-compose.yml exec backend pytest apps/observability/tests/test_maintenance_window.py apps/observability/tests/test_availability.py --no-cov
```

Deberías ver 14 tests pasando (7 de ventanas y 7 de disponibilidad).

Consulta la disponibilidad del mes actual (si el monitor de E-03 lleva tiempo
corriendo, verás números reales; si no, `no_data`):

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py observability_availability
```

Un mes sin datos y otro con datos fijados por tests también se puede consultar:

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py observability_availability --month 2026-01
```

Deberías ver JSON con `month`, `no_data`, `availability`, `target`, `met`,
`expected` y `correct`.

## Líneas reales

435 (código y tests, contra `feat/observabilidad-y-disponibilidad`).

Excepción: supera `sdd.max_lineas_pr` (400) porque el cálculo mensual necesita
el modelo de ventanas para excluir los minutos de mantenimiento y el comando
CLI es el único consumidor verificable de esta mitad; separar el modelo solo
dejaría un PR de solo-modelos, que las reglas prohíben. Está dentro de
`sdd.max_lineas_pr_excepcion` (500).

## PR

PR #180, fusionado en `feat/observabilidad-y-disponibilidad` el 2026-12-02.

## Mutante

Mutante: en `availability._expected_minutes`, eliminar el bucle que resta los
minutos de las ventanas de mantenimiento (dejar de excluir `[inicio, fin)`).
Resultado: **muerto** — `test_availability_excludes_scheduled_maintenance`
falla porque `expected` pasa de 140 a 200 y la disponibilidad de 100,0 pasa a
70,0.

## Marco teórico

**¿Por qué ranuras esperadas y no solo respuestas recibidas?** Si la
disponibilidad se calculara sobre las respuestas recibidas, una caída del
monitor o de la red inflaría el porcentaje (solo contarían los minutos en los
que el sistema respondía). El cálculo usa como denominador los minutos que
*debían* comprobarse desde la primera comprobación histórica (la activación):
un minuto sin fila cuenta como fallo. La activación evita el error contrario:
castigar minutos anteriores al primer despliegue del monitor. Y si un mes no
tiene ninguna comprobación fuera del mantenimiento, se muestra `sin datos`
(`no_data`): no se puede afirmar ni que cumple ni que incumple el objetivo.

**¿Por qué intervalos `[inicio, fin)`?** El intervalo es medio abierto: incluye
su minuto de inicio y excluye su minuto de fin. Así, el minuto exacto en que
termina el mantenimiento vuelve a ser tiempo productivo y contable, y dos
ventanas contiguas no comparten ni un minuto.
