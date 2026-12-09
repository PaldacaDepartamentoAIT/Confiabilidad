# E-10: Marca y puerta de superadministrador en la API de sesiones

Rama: `feat/inicio-cierre-sesion-api-sesiones-superadmin` · PR: pendiente · Líneas de código y
tests: 100 (límite: 400).

## Qué se hizo

- La información de sesión que devuelven `POST /api/{browser,app}/v1/auth/login` y
  `GET /api/{browser,app}/v1/auth/session` incluye ahora `user.is_superuser`, con `true` para
  cuentas superadministradoras y `false` para el resto, en ambos clientes (T-028).
- Los tres endpoints de gestión de sesiones (`GET .../auth/sessions`,
  `POST .../auth/sessions/revoke` y `POST .../auth/sessions/revoke-others`) exigen permiso de
  superadministrador después de la comprobación de términos: una cuenta sin el permiso recibe
  `403` con código `superuser_required`, sin listar, borrar ni cerrar nada, y con términos
  pendientes el rechazo sigue siendo `terms_required` (T-029).
- El mensaje `superuser_required` existe en español, portugués de Brasil e inglés (RF-019).

## Tareas

| Tarea | Título | Commit |
|---|---|---|
| T-028 | Marca de superadministrador en la información de la sesión | `678676d` |
| T-029 | Puerta de superadministrador en la API de sesiones | `8bc630c` |

## Cómo ejecutarlo y probarlo

La suite de backend no se pudo ejecutar en la máquina de desarrollo (sin Docker, PostgreSQL ni
Redis); queda pendiente en la máquina virtual con todo instalado. Comando y resultado esperado:

```bash
cd backend && pytest apps/accounts/tests/test_auth_api.py apps/accounts/tests/test_sessions_api.py
```

Deberías ver todos los tests en verde, incluidos `test_session_payload_exposes_superuser_flag` y
`test_sessions_endpoints_reject_accounts_without_superuser`.

Verificación real con `curl` (sin frontend), con una cuenta normal que ya tenga los términos
vigentes aceptados (por ejemplo la `ana@planta.com` del recorrido del
[resumen de la feature](../resumen.md)):

Levanta el entorno:

```bash
docker compose -f docker/docker-compose.yml up
```

Inicia sesión con la cuenta normal:

```bash
curl -s -X POST http://localhost:8000/api/app/v1/auth/login -H "Content-Type: application/json" -d '{"email":"ana@planta.com","password":"turbina-compresor-7-marea"}'
```

Deberías ver el objeto `user` de la respuesta con `"is_superuser": false`. El `<TOKEN>` de los
pasos siguientes sale del campo `session_token` de esa misma respuesta.

Consulta sus sesiones activas:

```bash
curl -i -s http://localhost:8000/api/app/v1/auth/sessions -H "X-Session-Token: <TOKEN>"
```

Deberías ver `HTTP/1.1 403 Forbidden` con `"code": "superuser_required"` en el cuerpo y sin
ninguna lista de sesiones.

Promueve la cuenta a superadministradora:

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py shell -c "from apps.accounts.models import User; User.objects.filter(email='ana@planta.com').update(is_superuser=True)"
```

Sin salida esperada (orden silenciosa).

Vuelve a consultar sus sesiones con el mismo `<TOKEN>`:

```bash
curl -i -s http://localhost:8000/api/app/v1/auth/sessions -H "X-Session-Token: <TOKEN>"
```

Deberías ver `HTTP/1.1 200 OK` con la lista de sesiones activas: la promoción aplica sin reiniciar
la sesión porque el servidor recarga la cuenta en cada petición.

Comprueba la marca en la información de sesión:

```bash
curl -s http://localhost:8000/api/app/v1/auth/session -H "X-Session-Token: <TOKEN>"
```

Deberías ver `"is_superuser": true` dentro de `user`. Para dejar la cuenta como estaba:

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py shell -c "from apps.accounts.models import User; User.objects.filter(email='ana@planta.com').update(is_superuser=False)"
```

## Marco teórico

**Superadministrador (`is_superuser`).** Django marca las cuentas con el campo `is_superuser`,
editable desde el panel de administración y por consola. Una cuenta superadministradora tiene
todos los permisos del panel; en esta feature además es la única que puede listar y cerrar sus
sesiones activas. Al viajar la marca en la información de sesión (`user.is_superuser`), el cliente
podrá decidir el menú y las redirecciones sin consultas extra (llegará con la entrega de cliente
`E-11`, donde su ausencia se tratará como falta de permiso: fallo cerrado, siempre muestra menos
y nunca más).
