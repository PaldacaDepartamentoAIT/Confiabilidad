# Resumen de entrega E-10: alerta de correo sin recursividad

## Qué se hizo

El evaluador `evaluate_email_failures` clasifica la ventana móvil de cinco
minutos de fallos definitivos: con tres o más fallos **elegibles** la
evaluación es incumplimiento y el incidente `email_failures` se abre con su
correo operativo; con menos, es sana. Los fallos con origen `alert` — los
producidos por el envío de un aviso que también falló — se contabilizan en la
métrica pero quedan fuera del recuento elegible (RF-014): cuentan como fallo
de correo, jamás abren otra alerta. El ciclo del monitor evalúa esta métrica
cada minuto junto a las dependencias y a las métricas HTTP.

## Tareas que la completan

- T-031 (alerta por tres fallos de correo) — commit `0bc848e`.
- T-032 (registro antirrecursivo del canal de alertas) — commit `64e158a`.

## Cómo ejecutarlo y probarlo

Haz pull y cambia de rama:

```bash
git fetch origin
git switch feat/observabilidad-y-disponibilidad-alertas-correo
```

Esta entrega no añade migraciones. Ejecuta los tests de la alerta y de la
antirrecursividad:

```bash
docker compose -f docker/docker-compose.yml exec backend pytest apps/observability/tests/test_email_failure_alert.py apps/observability/tests/test_alert_email_failure.py --no-cov
```

Deberías ver 5 tests pasando: tres fallos elegibles abren el incidente con su
correo, dos no abren nada, tres fallos de origen `alert` se contabilizan sin
abrir, la base de datos caída deja la métrica desconocida y el fallo real de
un aviso se registra sin generar la alerta nueva.

## Líneas reales

134 (código y tests, contra `feat/observabilidad-y-disponibilidad`).

## PR

Pendiente: a la espera de que el usuario verifique la suite en el VPS.

## Marco teórico

**¿Por qué la antirrecursividad importa más que la deduplicación?** Con solo
deduplicación, un fallo de correo abriría el incidente `email_failures`, que
enviaría su propia alerta... por el canal que acaba de fallar. Si esa segunda
alerta también falla, se contabiliza como otro fallo elegible y el ciclo
podría alimentarse: cada intento de avisar del fallo del aviso genera un
motivo nuevo para avisar. Excluir el origen `alert` del recuento elegible
corta el ciclo en el primer eslabón: los avisos que no salieron quedan
registrados y visibles en la métrica, pero solo un fallo de un canal distinto
(outbox de cuentas, purgas, recuperaciones, mantenimiento) puede abrir el
incidente. La recursividad no se evita filtrando eventos: se evita no
naciendo.
