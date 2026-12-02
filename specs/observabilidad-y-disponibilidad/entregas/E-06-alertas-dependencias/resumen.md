# Resumen de entrega E-06: caída de BD con alerta y recuperación por correo

## Qué se hizo

El monitor pasó de registrar comprobaciones a reaccionar a ellas. Cada alta,
baja o cambio de destinatario refresca una copia Redis, el monitor guarda otra
en su diario SQLite y la resolución de destinatarios encadena PostgreSQL →
Redis → copia local → lista de arranque `MAINTENANCE_ALERT_EMAILS` (solo si
nunca hubo ninguna). El módulo `notifications.py` envía un correo operativo en
cada apertura de incidente y otro de recuperación en cada cierre, con
deduplicación por ciclo mientras el incidente siga abierto. `run_cycle`
integra sonda, diario, sincronización, evaluación de dependencias y
notificación: la vista de estado responde 503 con la base de datos caída, el
motor abre el incidente y el correo de alerta sale dentro del presupuesto de
115 s (comprobación 60 + HTTP 5 + SMTP 50), y tres evaluaciones sanas lo
cierran con su correo de recuperación.

## Tareas que la completan

- T-018 (alertas y recuperaciones por correo) — commit `292aa34`.
- T-019 (copias Redis y SQLite de destinatarios) — commit `d4aa1c2`.
- T-020 (caída simulada de BD extremo a extremo) — commit `867ccf4`.

## Cómo ejecutarlo y probarlo

Haz pull y cambia de rama:

```bash
git fetch origin
git switch feat/observabilidad-y-disponibilidad-alertas-dependencias
```

Esta entrega no añade migraciones. Ejecuta los tests nuevos (caída simulada,
notificaciones y copias de destinatarios):

```bash
docker compose -f docker/docker-compose.yml exec backend pytest apps/observability/tests/test_database_outage_e2e.py apps/observability/tests/test_incident_notifications.py apps/observability/tests/test_recipient_snapshots.py --no-cov
```

Deberías ver 12 tests pasando, incluido el presupuesto:
`test_alert_budget_fits_two_minutes` afirma que 60 + 5 + (3 × `EMAIL_TIMEOUT`
+ 20) ≤ 120 segundos.

Prueba de humo con el monitor real y la vista real: detén la caché, sondea
una vez y comprueba el 503 con sus correos en consola:

```bash
docker compose -f docker/docker-compose.yml stop redis
```

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py observability_monitor --once
```

Deberías ver `available=False http=503` y, en la salida, dos correos
operativos (caché y cola) impresos por el backend de consola. Arranca Redis
de nuevo y sondea tres veces para ver las recuperaciones tras tres sanas:

```bash
docker compose -f docker/docker-compose.yml start redis
```

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py observability_monitor --once
```

La caída de la propia base de datos se verifica con el fallo inyectado en el
comprobador (el E2E de arriba), como define la estrategia de tests del plan:
con PostgreSQL detenido por completo, el motor de incidentes y las solicitudes
de correo no tienen dónde escribir; por eso la prueba de humo usa una
dependencia distinta, que es exactamente el caso que RF-008 exige que no
impida el envío.

## Líneas reales

479 (código y tests, contra `feat/observabilidad-y-disponibilidad`).

Excepción: supera `sdd.max_lineas_pr` (400) porque la alerta durante una caída
exige la cadena completa en el mismo corte: los destinatarios con copias de
contingencia que alimentan al mailer, las notificaciones que deduplican por
ciclo y el ciclo del monitor que las dispara. El E2E que las prueba juntas es
el «cómo probarlo» de la entrega; separar dejaría mitades sin el
escenario que las justifica. Está dentro de
`sdd.max_lineas_pr_excepcion` (500).

## PR

PR #183, fusionado en `feat/observabilidad-y-disponibilidad` el 2026-12-02.

## Mutante

Mutante: en `evaluations_from_probe`, interpretar `down` como evaluación sana
(invertir BREACH y HEALTHY).
Resultado: **muerto** — `test_evaluations_from_probe_map_statuses` falla al
comparar el mapa exacto, y el E2E `test_database_outage_alerts_and_recovers`
falla porque la caída de la base de datos no abre incidente ni envía correo.

## Marco teórico

**¿Por qué cuatro fuentes de destinatarios?** La lista editable vive en
PostgreSQL, pero el correo de una caída no debería depender de que la base de
datos responda. Por eso cada cambio de la lista deja una copia en Redis
(rápida, compartida) y el monitor conserva la última que vio en su diario
SQLite (local e independiente de todo servicio). Solo si el monitor nunca
pudo obtener ninguna lista usa el arranque de entorno: es contingencia, no
fuente, porque editarla exigiría desplegar de nuevo. La copia no se actualiza
cuando la base de datos está caída: se usa la última conocida, que es mejor
que no alertar a nadie.

**¿Por qué el presupuesto se afirma y no se mide?** El test del presupuesto
suma los peores casos constantes (intervalo de comprobación, timeout HTTP y
el triple intento SMTP con sus esperas) en lugar de medir el wall-clock de un
test con el tiempo congelado por mocks. Medir dormiría falsamente: con
`time.sleep` mockeado el reloj no avanza. Afirmar la aritmética obliga a que
cualquier cambio que rompa el plazo de dos minutos de RF-013 (por ejemplo,
subir el intervalo o el timeout) rompa también el test.
