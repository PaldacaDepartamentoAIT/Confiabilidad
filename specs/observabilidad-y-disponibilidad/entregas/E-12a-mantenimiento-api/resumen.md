# Resumen de entrega E-12a: servicio y API de la ventana futura

## Qué se hizo

Se añadió el servicio de validación (`maintenance_service.py`): programar
exige fin posterior a inicio, zona IANA válida y un inicio al menos
veinticuatro horas después del momento de publicación (exactamente 24 horas
se acepta); modificar exige además que la ventana siga en estado
`scheduled` y no haya comenzado, y cancelar solo se permite antes del inicio
sin nueva antelación. Todo rechazo llega con un código estable y deja la
ventana anterior intacta. Se añadió la API de la única ventana futura
(`GET/POST/PATCH/DELETE /api/observability/maintenance/`, solo
superadministradores): consulta la ventana programada o `null`, crea,
edita y cancela traduciendo los rechazos del servicio a respuestas 400 con
su código (o 404 cuando no hay ventana que editar o cancelar).

## Tareas que la completan

- T-037 (servicio de validación del mantenimiento) — commit `ea9308c`.
- T-038 (API de una única ventana futura) — commit `bef9896`.

## Cómo ejecutarlo y probarlo

Haz pull y cambia de rama:

```bash
git fetch origin
git switch feat/observabilidad-y-disponibilidad-mantenimiento-api
```

Esta entrega no añade migraciones. Ejecuta los tests del servicio y de la
API:

```bash
docker compose -f docker/docker-compose.yml exec backend pytest apps/observability/tests/test_maintenance_service.py apps/observability/tests/test_maintenance_api.py --no-cov
```

Deberías ver 19 tests pasando: las 24 horas exactas se aceptan, la
antelación insuficiente y el fin no posterior al inicio se rechazan, la
zona inválida se rechaza, no cabe una segunda ventana programada, la
edición con rechazo conserva la ventana anterior y la activa es inmutable.

Puedes probarlo en vivo con la sesión de un superadministrador: crea una
ventana con inicio 25 horas en el futuro y observa el 201; repite el alta y
verás `already_scheduled`; inténtalo con 23 horas y verás
`insufficient_lead`; edítala y cáncela con PATCH y DELETE.

## Líneas reales

496 (código y tests, contra `feat/observabilidad-y-disponibilidad`).

Excepción: supera `sdd.max_lineas_pr` (400) porque el servicio de validación
y la API que lo expone forman el corte indivisible de «programar una
ventana»: la API sin el servicio no puede rechazar nada con códigos
estables y el servicio sin la API no tiene forma visible de probarse.
Dividirla dejaría la mitad interna sin consumidor. Está dentro de
`sdd.max_lineas_pr_excepcion` (500).

## PR

PR #190, fusionado en `feat/observabilidad-y-disponibilidad` el 2026-12-03.

## Mutante

Mutante: en `_validate`, cambiar la comparación de antelación a
`start_at <= now + 24 h` (rechazar también las 24 horas exactas).
Resultado: **muerto** — `test_schedule_accepts_exactly_twenty_four_hours`
falla porque la ventana válida queda rechazada, y
`test_schedule_rejects_insufficient_lead` deja de distinguir el límite.

## Marco teórico

**¿Por qué 24 horas y por qué «al menos» incluye el límite exacto?** La
antelación existe para que los usuarios puedan enterarse y prepararse antes
de que el servicio se detenga. El texto de la spec pide que el inicio se
produzca «al menos veinticuatro horas después»: quien publica a las 12:00
para empezar exactamente a las 12:00 del día siguiente cumple el requisito
porque avisa con el margen completo. Por eso el rechazo compara con
`inicio < ahora + 24 h`: menos de eso es antelación insuficiente, igual o
más es válido. La línea está en el aviso que se puede dar, no en un margen
extra de cortesía que la spec no pide.

**¿Por qué cancelar no exige antelación pero editar sí?** Cancelar reduce
el impacto anunciado: quita una ventana futura y solo gana tiempo para los
usuarios; pedir 24 horas para cancelar retrasaría el alivio sin proteger a
nadie. Editar, en cambio, mueve el daño: cambia cuándo y cuánto se caerá el
servicio, así que quien lo sufra necesita el mismo preaviso que con el alta
original. Y una vez iniciada, ni editar ni cancelar: la ventana ya no es
una promesa sobre el futuro sino un hecho presente.
