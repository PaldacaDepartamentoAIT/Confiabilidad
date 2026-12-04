# Resumen de entrega E-12b: APIs de acceso y próxima ventana

## Qué se hizo

Se añadió `AccessView` (`GET /api/observability/access/`), que responde a
cualquier usuario autenticado si es superadministrador, para decidir qué
entrada de navegación mostrar sin tocar `auth/session` (decisión D-11). Se
añadió `NextMaintenanceView` (`GET /api/observability/maintenance/next/`),
que devuelve la próxima ventana programada aún no iniciada a todos los
usuarios autenticados, para alimentar el aviso global de RF-016; sin
ventana, responde `null`.

## Tareas que la completan

- T-039 (APIs de acceso y próxima ventana) — commit `360b478`.

## Cómo ejecutarlo y probarlo

Haz pull y cambia de rama:

```bash
git fetch origin
git switch feat/observabilidad-y-disponibilidad-mantenimiento-acceso
```

Esta entrega no añade migraciones. Ejecuta los tests de las dos APIs:

```bash
docker compose -f docker/docker-compose.yml exec backend pytest apps/observability/tests/test_observability_access_api.py --no-cov
```

Deberías ver 5 tests pasando: el acceso distingue superadministrador de
usuario corriente, ambas APIs exigen autenticación, y la próxima ventana es
visible para cualquier autenticado (no solo superadministradores) o `null`
si no hay ninguna programada.

## Líneas reales

124 (código y tests, contra `feat/observabilidad-y-disponibilidad`).

## PR

PR #191, fusionado en `feat/observabilidad-y-disponibilidad` el 2026-12-03.

## Mutante

Mutante: en `NextMaintenanceView.get`, eliminar el filtro
`start_at__gt=timezone.now()` (devolver también ventanas ya iniciadas).
Resultado: **muerto** — `test_next_window_is_visible_to_authenticated_users`
falla en cuanto la ventana programada entra en su tramo iniciado, y el aviso
dejaría de retirarse al comenzar, que es justo lo que RF-016 exige.

## Marco teórico

**¿Por qué una consulta propia en vez de ampliar `auth/session`?** La sesión
ya existe y ya se consulta, así que tentaría añadirle un campo
`is_superuser`. Pero `auth/session` es el contrato de otra feature: tocarlo
para que el menú sepa qué mostrar acopla el contrato de sesión a una
necesidad visual nueva. La consulta propia hace exactamente lo contrario:
la sesión no cambia, el frontend pregunta cuando lo necesita, y si mañana
el criterio de navegación cambia, solo cambia esta vista. La próxima
ventana sigue la misma lógica: es información para el aviso de todos, no
para la gestión, así que se autentica con sesión corriente en lugar de
exigir el permiso de administración de la ventana gestionable.
