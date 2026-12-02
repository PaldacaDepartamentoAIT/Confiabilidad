# Resumen de entrega E-09: métrica de fallos definitivos de correo

## Qué se hizo

Se añadió el modelo `EmailFailureEvent` (UUID, `failed_at` con índice, origen
`account/purge/alert/recovery/maintenance` y el tipo de la excepción — nunca
destinatario, contenido ni traza) y el punto público de registro
`failures.record_failure`, que jamás rompe el flujo que lo llama. Se conectó
al fallo definitivo de los tres canales: el outbox de cuentas registra origen
`account` solo cuando marca el envío como `FAILED` (los reintentos temporales
no contabilizan), las purgas registran `purge` cuando falla su envío directo,
y el canal operativo registra `alert`, `recovery` o `maintenance` al agotar sus
reintentos (los correos de prueba, diagnósticos, no contabilizan). La
agregación cuenta los fallos de la ventana móvil de cinco minutos con
desglose por origen, y la API de métricas expone `email_failures` con ese
total y desglose.

## Tareas que la completan

- T-027 (modelo de fallos definitivos de correo) — commit `83f450f`.
- T-028 (hook del fallo final del outbox) — commit `0fe29fa`.
- T-029 (métrica de purgas y agregación de cinco minutos) — commit `97cc992`.
- T-030 (API de fallos de correo) — commit `58730f9`.

## Cómo ejecutarlo y probarlo

Haz pull y cambia de rama:

```bash
git fetch origin
git switch feat/observabilidad-y-disponibilidad-metricas-correo
```

Ejecuta la migración:

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py migrate
```

Deberías ver la migración `0006_emailfailureevent` aplicándose. Ejecuta los
tests del modelo, del hook del outbox, de la agregación y de la API:

```bash
docker compose -f docker/docker-compose.yml exec backend pytest apps/observability/tests/test_email_failure_event.py apps/emails/tests/test_delivery_failure_metric.py apps/observability/tests/test_email_failure_aggregation.py apps/observability/tests/test_metrics_api.py --no-cov
```

Deberías ver 15 tests pasando: el fallo definitivo del outbox cuenta y el
reintento temporal no, las purgas y los operativos registran su origen, los
correos de prueba no contabilizan, los eventos fuera de la ventana de cinco
minutos quedan excluidos y la API expone el desglose solo a administradores.

## Líneas reales

311 (código y tests, contra `feat/observabilidad-y-disponibilidad`).

## PR

PR #187, fusionado en `feat/observabilidad-y-disponibilidad` el 2026-12-02.

## Mutante

Mutante: en `delivery._record_failure`, llamar a `record_failure` en la rama
de reintento temporal en lugar de la rama de fallo definitivo.
Resultado: **muerto** — `test_temporary_retry_records_no_metric_event` falla
porque un envío que queda `PENDING` crea un evento, y
`test_final_failure_records_a_metric_event` falla porque el definitivo ya no
crea ninguno.

## Marco teórico

**¿Por qué solo el fallo definitivo?** Un envío con reintentos planeados no
ha fallado todavía: mientras quede un intento pendiente, el correo puede
salir. Contar cada reintento temporal inflaría la métrica con problemas
transitorios que se resolvieron solos y dispararía alertas (RF-011) por
ruido. El evento se registra justo cuando el canal decide que no habrá más
intentos: el rechazo permanente del outbox, la ventana de reintentos agotada
o el presupuesto del canal operativo consumido. La métrica responde así a
«cuántos correos no salieron y no van a salir», que es lo que una alerta
opera.

**¿Por qué guardar el tipo de la excepción y no el mensaje?** Los mensajes de
error de SMTP citan a veces el destinatario o fragmentos del contenido, y las
trazas completas exponen infraestructura. El tipo (`SMTPRecipientsRefused`,
`OSError`) basta para diagnosticar la clase del problema sin filtrar nada
sensible, y la regla de esta feature es clara: el evento describe qué canal
falló y cómo, jamás a quién ni qué contenía.
