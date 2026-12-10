# HUMAN_TODO — inicio-cierre-sesion

Acciones que requieren intervención humana para cerrar la validación del cambio de «Sesiones»
solo para superadministradores (2026-12-09). La máquina de desarrollo no tiene Docker,
PostgreSQL ni Redis, así que la suite de backend no se pudo ejecutar allí (ver la alternativa sin
dependencias locales de `AGENTS.md`).

- [ ] Ejecutar en la máquina virtual (o el VPS) con los servicios levantados los tests de backend
  tocados por E-10:

```bash
cd backend && pytest apps/accounts/tests/test_auth_api.py apps/accounts/tests/test_sessions_api.py
```

Deberías verlos en verde, incluidos `test_session_payload_exposes_superuser_flag` y
`test_sessions_endpoints_reject_accounts_without_superuser`.

- [ ] Ejecutar después la suite completa de backend con cobertura (recomendado antes del merge
  final a `main`):

```bash
cd backend && pytest -q
```

Deberías ver toda la suite en verde con cobertura ≥ 80 %.
