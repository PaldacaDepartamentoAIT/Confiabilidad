# Resumen de entrega E-13: comunicaciones y transiciones de mantenimiento

## Qué se hizo

Las tres operaciones de ventana ahora comunican: programar anuncia la
ventana a la lista operativa con sus fechas y su zona, editar anuncia las
fechas actualizadas y cancelar envía una única comunicación de cancelación
— todas por el canal operativo del mailer, deduplicadas por ventana y
estado. El ciclo del monitor transiciona las ventanas cada minuto: la
programada cuya hora llegó pasa a activa y la que pasó su fin pasa a
completada. La exclusión de disponibilidad sigue aplicando con la ventana
activa, y el mantenimiento no silencia nada: los incidentes siguen abriendo
con su alerta y cerrando con su recuperación durante la ventana (RF-019).

## Tareas que la completan

- T-040 (correos de alta y edición de mantenimiento) — commit `3fe2f5c`.
- T-041 (transiciones de ventana y alertas activas) — commit `91c9bf4`.
- T-042 (cancelación con aviso y correo) — commit `d2953f4`.

## Cómo ejecutarlo y probarlo

Haz pull y cambia de rama:

```bash
git fetch origin
git switch feat/observabilidad-y-disponibilidad-mantenimiento-alertas
```

Esta entrega no añade migraciones. Ejecuta los tests de las comunicaciones,
las transiciones y la cancelación (más los de la API, que ahora pasan por
los correos):

```bash
docker compose -f docker/docker-compose.yml exec backend pytest apps/observability/tests/test_maintenance_notifications.py apps/observability/tests/test_maintenance_transitions.py apps/observability/tests/test_maintenance_cancellation.py apps/observability/tests/test_maintenance_api.py --no-cov
```

Deberías ver 28 tests pasando: alta anuncia con fechas y zona, edición
anuncia lo nuevo, la edición idéntica no reanuncia, la cancelación manda un
solo correo y retira el aviso, la ventana se activa en su tramo y completa
tras su fin, la disponibilidad excluye sus minutos y las alertas siguen
sonando dentro de la ventana.

Prueba en vivo con la sesión de un superadministrador: programa una ventana
25 horas adelante y observa el correo en consola; edítala y verás el correo
con las fechas nuevas; cáncela y verás la comunicación de cancelación y el
aviso desvanecerse en la API de próxima ventana.

## Líneas reales

281 (código y tests, contra `feat/observabilidad-y-disponibilidad`).

## PR

Pendiente: a la espera de que el usuario verifique la suite en el VPS.

## Marco teórico

**¿Por qué deduplicar por ventana y estado y no por operación?** Cada
operación de una ventana merece un aviso, pero no cada llamada: una edición
que deja la ventana idéntica (mismas fechas, misma zona) no informa nada
nuevo, así que su clave de deduplicación incluye la ventana y su estado
anunciado, y repetirla no genera otro correo. La cancelación es
estrictamente una: la ventana deja de existir como futura y no hay estado
posterior que anunciar. El dedup_key de las comunicaciones ya existía en el
canal operativo de E-02b; las ventanas solo lo reutilizan con prefijos
propios por operación.

**¿Por qué el mantenimiento excluye minutos y no alertas?** Una ventana de
mantenimiento dice «esto no debería estar disponible y lo sabemos»: sus
minutos salen del cálculo de disponibilidad porque el objetivo del 99,5 %
no debería hundirse por un apagón planeado y anunciado. Pero el resto del
sistema sigue vivo: las dependencias siguen midiéndose, un fallo real dentro
de la ventana sigue abriendo su incidente y su correo, y una recuperación
sigue notificándose. Silenciar alertas durante el mantenimiento escondería
precisamente los problemas que un equipo quiere ver mientras toca
infraestructura.
