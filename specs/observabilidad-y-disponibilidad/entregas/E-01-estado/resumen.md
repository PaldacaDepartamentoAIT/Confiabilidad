# Resumen de entrega E-01: estado

## Qué se hizo

Se creó la app Django `apps.observability` y su primer contrato: el endpoint
`GET /api/observability/status/`, restringido a administradores activos y a un monitor con
secreto propio. El endpoint comprueba de forma independiente la base de datos, la caché y la
cola de tareas, y responde `200` solo si las tres están sanas o `503` con el estado individual
de cada una si alguna falla. El token del monitor se valida sin consultar la base de datos y
solo se acepta en esa ruta. El liveness público `/api/health/` se conserva intacto.

## Tareas que la completan

- T-001 (endpoint de estado para administradores) — commit `ea9cc88`.
- T-002 (token de monitor sin base de datos) — commit `04ee79a`.
- Correcciones de CI: `3707a68` (json.loads), `b1a6a77` (mypy patches), `651eecb` (black), `973b8e0` (mypy json.loads).

## Cómo ejecutarlo y probarlo

Levanta el entorno Docker:

```bash
docker compose -f docker/docker-compose.yml up --build
```

Ejecuta los tests de la entrega:

```bash
docker compose -f docker/docker-compose.yml exec backend pytest apps/observability/tests/test_status.py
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

Para probarlo con `curl`, genera un token de desarrollo:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Añade a `backend/.env` la línea `OBSERVABILITY_MONITOR_TOKEN=<TOKEN>`, donde `<TOKEN>` es el
valor generado por el comando anterior. Reinicia el backend y consulta el estado:

```bash
curl -H "Authorization: Bearer <TOKEN>" http://localhost:8001/api/observability/status/
```

Deberías recibir `200` con `status: "available"` si las tres dependencias están sanas, o
`503` con `status: "unavailable"` y el detalle de cada dependencia si alguna está caída.

Sin token ni sesión, deberías recibir `401` con `{"code": "unauthenticated"}`.

## Líneas reales

372 (código y tests, contra `feat/observabilidad-y-disponibilidad`).

## PR

PR #176, fusionado en `feat/observabilidad-y-disponibilidad` el 2026-12-01.

## Mutante

Mutante: cambiar `status=200 if available else 503` por `status=200` en `api.py`.
Resultado: **muerto** — al menos 3 tests fallan (los que esperan 503 con dependencias caídas).
Revertido antes del merge; el PR no contiene el mutante.
