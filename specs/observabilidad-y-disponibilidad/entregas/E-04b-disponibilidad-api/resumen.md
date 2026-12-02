# Resumen de entrega E-04b: disponibilidad mensual por API administrativa

## Qué se hizo

Se añadió `AvailabilityView` (`GET /api/observability/availability/`), que
expone el informe mensual calculado por E-04a: porcentaje (`availability`),
objetivo del 99,5 % (`target`), `met`, `expected`, `correct` y el indicador
`no_data`. Acepta `?month=YYYY-MM` (por defecto, el mes UTC actual) y
responde `400 invalid_month` si el formato no es válido. Solo
superadministradores con sesión pueden consultarlo; el resto recibe 403.

## Tareas que la completan

- T-014 (API administrativa de disponibilidad) — commit `4711f42`.

## Cómo ejecutarlo y probarlo

Haz pull y cambia de rama:

```bash
git fetch origin
git switch feat/observabilidad-y-disponibilidad-disponibilidad-api
```

Esta entrega no añade migraciones ni modelos; reutiliza el cálculo de E-04a.
Ejecuta los tests de la API:

```bash
docker compose -f docker/docker-compose.yml exec backend pytest apps/observability/tests/test_availability_api.py --no-cov
```

Deberías ver 5 tests pasando: superusuario con datos del mes consultado,
`no_data` sin comprobaciones, mes inválido con `400 invalid_month`, usuario
normal sin permiso y anónimo sin permiso.

## Líneas reales

122 (código y tests, contra `feat/observabilidad-y-disponibilidad`).

## PR

PR #181, fusionado en `feat/observabilidad-y-disponibilidad` el 2026-12-02.

## Mutante

Mutante: en `AvailabilityView`, dejar `permission_classes = []` (sin exigir
superadministrador).
Resultado: **muerto** — `test_regular_user_cannot_read_availability` y
`test_anonymous_cannot_read_availability` fallan porque ambos pasan de 403 a
200 con el informe completo.

## Marco teórico

**¿Por qué 403 y no 401 para anónimos?** La API se autentica por sesión
(`SessionAuthentication`). Cuando no hay sesión iniciada, DRF no puede emitir
una cabecera `WWW-Authenticate` que señale cómo autenticarse (con sesiones no
hay un esquema de reto que ofrecer), así que la respuesta correcta es la
denegación directa: 403. El 401 queda para esquemas con reto explícito, como
el token Bearer del monitor.
