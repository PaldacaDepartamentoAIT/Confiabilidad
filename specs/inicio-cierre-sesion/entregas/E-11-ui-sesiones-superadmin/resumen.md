# E-11: Pantalla «Sesiones» solo para superadministradores en el cliente

Rama: `feat/inicio-cierre-sesion-ui-sesiones-superadmin` · PR: pendiente · Líneas de código y
tests: 265 (límite: 400).

## Qué se hizo

- El título de la pantalla `/` pasa de «Panel principal» a «Sesiones» en los tres idiomas, y la
  entrada del menú lateral solo aparece para cuentas superadministradoras: `privateNavItems` se
  convirtió en el hook `usePrivateNavItems`, que lee la marca del usuario en contexto (T-031,
  T-032).
- Las cuentas sin el permiso aterrizan en `/profile` de forma directa desde `/login`, `/register`,
  `/password-reset` y `/terms` con sesión y términos aceptados (`redirectFor` en `App.tsx`), y al
  abrir `/` directamente `HomePage` las redirige sin pedir sesiones (T-032, T-033).
- Si el permiso se retira con la sesión abierta, el rechazo `403 superuser_required` redirige a
  `/profile` refrescando la sesión con `getSession` (T-032).
- El tipo `AuthenticatedUser` expone `is_superuser` opcional (ausencia = sin permiso, fallo
  cerrado) y `sessionStorage` conserva la marca para que el menú no parpadee tras recargar
  (T-030, T-032).
- El cliente interpreta `403` con código como `refused` con su código (igual que `400`),
  manteniendo `terms_required` como `termsRequired` (T-036; hueco del plan aprobado con ajuste de
  M-06).
- El resumen de la feature refleja el comportamiento nuevo con pasos ejecutables para ambos tipos
  de cuenta (T-035).

## Tareas

| Tarea | Título | Commit |
|---|---|---|
| T-030 | Flag de superadministrador en los tipos del cliente | `3b9c74d` |
| T-031 | Título «Sesiones» en tres idiomas | `ba00ba2` |
| T-032 | Menú lateral condicional, persistencia del flag y rechazo en la pantalla | `266e4b1` |
| T-033 | Redirecciones del enrutador según el permiso | `768f99b` |
| T-034 | Destino tras aceptar términos según el permiso | `7ced57f` |
| T-035 | Resumen de la feature al día | `30df5ab` |
| T-036 | Cliente: rechazos 403 con código llegan como `refused` | `0f95a46` |
| — | Fixture de accesibilidad con sesión superadministradora | `64b209b` |

## Cómo ejecutarlo y probarlo

Suite del frontend (ejecutada en verde en la máquina de desarrollo, 917 tests):

```bash
pnpm --filter frontend test
```

Deberías ver los 73 archivos en verde, incluidos los casos nuevos de `App.test.tsx`,
`HomePage.test.tsx`, `TermsPage.test.tsx` y `client.test.ts`.

Verificación real en el navegador, con el entorno levantado (los pasos completos, incluida la
promoción de la cuenta, están en el [resumen de la feature](../resumen.md)):

Levanta los servicios:

```bash
docker compose -f docker/docker-compose.yml up -d db redis backend worker frontend
```

Inicia sesión en `http://localhost:5173/login` con una cuenta normal que tenga los términos
aceptados. Deberías aterrizar en `/profile` («My profile» / «Mi perfil»), con solo la entrada
«Perfil» en el menú lateral; si abres `/` directamente, te devuelve a `/profile`.

Promociona la cuenta a superadministradora:

```bash
docker compose -f docker/docker-compose.yml exec backend python manage.py shell -c "from apps.accounts.models import User; User.objects.filter(email='ana@planta.com').update(is_superuser=True)"
```

Recarga la página: el menú lateral muestra la entrada «Sesiones» y `/` presenta la pantalla
«Sesiones» con la tabla de sesiones activas. Al pulsar «Cerrar sesión» y volver a entrar, la
cuenta superadministradora aterriza directamente en `/`.
