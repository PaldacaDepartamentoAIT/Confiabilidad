# Resumen de entrega E-11: inventario de tareas y alerta por acumulación

## Qué se hizo

Se añadió el inventario de tareas no terminadas (`inventory.py`): un hash
Redis por UUID alimentado por las señales de Celery — publicar crea la entrada
como `listed` o `scheduled` (con ETA), `task_prerun` la marca en ejecución, un
reintento conserva la misma entrada como `retry`, y éxito, fallo o revocación
la eliminan. Las señales se conectan en `ready()` de la app, así que web,
beat, workers y monitor las registran; el hook nunca rompe la operación que
lo dispara. La métrica `unfinished_tasks` cuenta el hash (HLEN) y se expone
en la API de métricas. El evaluador `evaluate_task_backlog` marca
incumplimiento con más de cien tareas y, tras diez evaluaciones consecutivas
en incumplimiento, el motor abre el incidente `task_backlog` con su correo y
lo cierra con su recuperación tras tres sanas.

## Tareas que la completan

- T-033 (inventario Redis por señales Celery) — commit `afecbdf`.
- T-034 (registro de señales y worker real) — commit `135998b`.
- T-035 (métrica de tareas no terminadas) — commit `62452ee`.
- T-036 (alerta por diez evaluaciones de acumulación) — commit `b9a2a45`.

## Cómo ejecutarlo y probarlo

Haz pull y cambia de rama:

```bash
git fetch origin
git switch feat/observabilidad-y-disponibilidad-cola-tareas
```

Esta entrega no añade migraciones. Ejecuta los tests del inventario, de la
métrica y de la alerta:

```bash
docker compose -f docker/docker-compose.yml exec backend pytest apps/observability/tests/test_task_inventory.py apps/observability/tests/test_queue_metric.py apps/observability/tests/test_queue_alert.py --no-cov
```

Deberías ver 17 tests pasando. El test de worker real (broker y worker
Celery de verdad) también corre en el VPS:

```bash
docker compose -f docker/docker-compose.yml exec backend pytest apps/observability/tests/test_task_inventory_worker.py --no-cov
```

Publica una tarea real y mira cómo entra y sale del inventario:

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py shell -c "from apps.core.tasks import record_ping; print(record_ping.apply_async(args=('demo',), countdown=3).id)"
```

```bash
docker compose -f docker/docker-compose.yml exec redis redis-cli -n 1 HGETALL observability:tasks
```

Deberías ver tu UUID con estado `scheduled` si consultas rápido y, a los
pocos segundos, el hash vacío: el worker ejecutó la tarea y `task_postrun`
la retiró del inventario. La forma del one-liner (imprimir el id sin retener
el `AsyncResult`) evita el ruido del destructor al cerrar el shell, explicado
abajo.

## Líneas reales

412 (código y tests, contra `feat/observabilidad-y-disponibilidad`).

Excepción: supera `sdd.max_lineas_pr` (400) porque el corte es una sola
cadena: las señales escriben el hash, el hash alimenta la métrica, la métrica
alimenta el evaluador y el evaluador abre el incidente. Separar el inventario
de su alerta dejaría un hash que nadie lee y una alerta sin nada que medir.
Está dentro de `sdd.max_lineas_pr_excepcion` (500).

## PR

PR #189, fusionado en `feat/observabilidad-y-disponibilidad` el 2026-12-03.
Verificado en vivo en el VPS con el worker reiniciado: una tarea publicada
entró al hash como `scheduled` y salió sola al ejecutarla el worker.

## Mutante

Mutante: en `_on_postrun`, retirar la entrada también cuando el estado es
`RETRY` (tratar un reintento como finalización).
Resultado: **muerto** — `test_postrun_keeps_the_entry_on_retry` falla porque
la entrada desaparece en vez de conservarse, y el test de worker real falla
al no encontrar la transición completa de una tarea con reintento.

## Marco teórico

**¿Por qué señales y no inspeccionar la cola?** Inspeccionar Redis (listas
`active`/`reserved`, eventos planificados) da una foto que miente: los
mensajes listos sin workers, los reservados por un worker que murió y los
reintentos futuros quedan en estructuras distintas que hay que sumar a mano,
y cada suma puede contar dos veces la misma tarea. Con señales, cada UUID
entra en el hash exactamente una vez (quien publica) y sale exactamente una
vez (quien termina): el conteo es `HLEN`, sin deduplicar nada y sin importar
cuántos workers o en qué estado esté cada uno. Las definiciones
`PeriodicTask` no inflan la métrica porque una definición no es una tarea:
solo lo es cuando beat la publica, y entonces entra por la señal como
cualquier otra.

**¿Por qué el inventario no se borra al arrancar?** Tras un despliegue, el
hash puede contener UUIDs de tareas de la vida anterior que ya no existen.
El plan asume esa imperfección a cambio de no perder nada: un arranque que
borra descartaría tareas reales que siguen esperando workers. El inventario
empieza a reflejar la realidad a medida que las tareas viejas terminan o se
revocan, y las nuevas nacen con UUID frescos. Es el mismo criterio de la
activación de disponibilidad: no inventar limpieza a costa de perder
evidencia.

**¿Por qué aparece `TypeError: 'NoneType' object is not callable` al salir
del shell de las demos?** `apply_async` devuelve un `AsyncResult` que se
registra en la contabilidad de resultados pendientes del backend de Celery.
En un one-liner (`manage.py shell -c "..."`), el intérprete se apaga justo
después de imprimir el UUID y desmonta los módulos: el recolector recoge el
`AsyncResult` cuando la maquinaria que limpiaría su entrada ya vale `None`,
y su `__del__` falla. El propio mensaje lo califica como «Exception
ignored»: los errores dentro de un destructor no se propagan por diseño, y
la tarea ya estaba publicada (el UUID se imprimió y la entrada apareció en el
hash). No afecta al envío ni a la métrica; en procesos de larga vida no
ocurre. Para que no aparezca, deja que el objeto muera dentro del script —
imprimiendo el id sin retener el resultado o con `del r` tras imprimir — o
usa `r.forget()`, que retira la entrada de la contabilidad antes del apagado.

