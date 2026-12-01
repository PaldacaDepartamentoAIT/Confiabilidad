# Resumen de entrega E-02a: destinatarios operativos

## Qué se hizo

Se añadió el modelo `OperationalRecipient` en `apps.observability`, con correo único
normalizado a minúsculas, y su migración inicial que siembra la lista desde
`MAINTENANCE_ALERT_EMAILS`. Se creó la API CRUD para superadministradores:
consulta, alta, baja y validación de duplicados. Un `staff` sin `is_superuser` no
puede gestionar la lista. El endpoint de estado de E-01 sigue funcionando y se
movió a `apps/observability/urls.py` para centralizar las rutas de la app.

## Tareas que la completan

- T-003 (modelo y arranque de destinatarios operativos) — commit `d4a2964`.
- T-004 (API de destinatarios para superadministradores) — commit `d4a2964`.

## Cómo ejecutarlo y probarlo

Haz pull y ejecuta las migraciones:

```bash
git pull origin feat/observabilidad-y-disponibilidad-correo-operativo
```

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py migrate
```

Ejecuta los tests de destinatarios:

```bash
docker compose -f docker/docker-compose.yml exec backend pytest apps/observability/tests/test_recipients.py apps/observability/tests/test_recipients_api.py --no-cov
```

Ejecuta la suite completa:

```bash
docker compose -f docker/docker-compose.yml exec backend pytest
```

Ejecuta los tipos:

```bash
docker compose -f docker/docker-compose.yml exec backend mypy .
```

Ejecuta el lint:

```bash
docker compose -f docker/docker-compose.yml exec backend ruff check .
```

Comprueba el formato:

```bash
docker compose -f docker/docker-compose.yml exec backend black --check .
```

## Líneas reales

317 (código y tests, contra `feat/observabilidad-y-disponibilidad`).

## PR

PR #177, fusionado en `feat/observabilidad-y-disponibilidad` el 2026-12-01.

## Mutante

Mutante: cambiar `IsSuperuser` para aceptar `is_staff` además de `is_superuser`.
Resultado: **muerto** — `test_staff_user_cannot_manage_recipients` falla porque un staff sin
superusuario podría gestionar destinatarios.

## Marco teórico

**¿Por qué la lista es un modelo y no una variable de entorno?** La variable
`MAINTENANCE_ALERT_EMAILS` ya existía para las purgas, pero no se puede editar en
caliente: cambiarla exige recrear contenedores. El modelo `OperationalRecipient`
permite a un superadministrador añadir o quitar correos desde la API sin
reiniciar nada. La variable queda solo como semilla inicial de la migración y
como contingencia de arranque para las purgas, que conservan su comportamiento
original.
