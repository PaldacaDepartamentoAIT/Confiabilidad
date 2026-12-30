# E-07 Reanudación automática tras login, registro y términos

Rama: `feat/invitacion-organizacion-reanudacion-ui` → `feat/invitacion-organizacion`
PR: pendiente

## Qué se hizo

- `LoginPage`: al iniciar sesión con éxito, consulta `readPendingInvitation()`; si los términos ya
  están aceptados y existe un token pendiente, redirige automáticamente a
  `/companies/invite#<token>` en lugar de `/` (si faltan términos, va a `/terms` conservando el
  token en la pestaña).
- `App` (`redirectFor`): cuando una persona ya autenticada y con términos aceptados accede o
  recarga `/login`, `/register`, `/password-reset` o `/terms` teniendo una invitación pendiente en
  `sessionStorage`, la redirige a `/companies/invite#<token>`.
- `TermsPage`: al aceptar términos legales (`acceptTerms`), comprueba `readPendingInvitation()` y,
  si hay invitación pendiente, reanuda `/companies/invite#<token>` antes de ir a `/profile` o `/`.
- Pruebas unitarias y de integración en `App.test.tsx`, `LoginPage.test.tsx` y `TermsPage.test.tsx`
  que verifican `redirectFor`, la preservación del token al ir a `/register` y el recorrido completo
  desde `/companies/invite#<token>` sin sesión hasta `/company/description`.

## Tareas

| ID | Título | Commit |
|----|--------|--------|
| T-015 | Reanudación automática de invitación tras login y en redirección de rutas públicas | `f2be2d41` |
| T-016 | Reanudación tras aceptar términos y pruebas de flujo en `LoginPage` y `TermsPage` | `3821dec5` |

## Cómo ejecutarlo y probarlo

Levanta o reconstruye los servicios si aún no incluyen los últimos cambios de frontend:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d
```

Genera una invitación nueva para un correo que ya tenga cuenta o uno nuevo y obtén el `<TOKEN>` en los logs de `worker`:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml logs -n 40 worker
```

Deberías ver el correo saliente con el enlace `/companies/invite#<TOKEN>`. Luego verifica en el navegador:

1. **Usuario sin sesión con cuenta existente**: abre `/companies/invite#<TOKEN>` sin haber iniciado sesión; serás redirigido a `/login`. Introduce las credenciales del correo invitado y pulsa **Iniciar sesión**: tras entrar (y aceptar términos si estaban pendientes), aterrizarás automáticamente en `/company/description` con la organización invitada activa.
2. **Usuario sin sesión ni cuenta registrada**: abre `/companies/invite#<TOKEN>` enviado a un correo nuevo; al llegar a `/login`, pulsa **Crear una cuenta**, completa el registro y, al pulsar **Iniciar sesión** desde la pantalla final e identificarte (aceptando términos), entrarás automáticamente en `/company/description`.
3. **Cambio de cuenta desde conflicto**: abre `/companies/invite#<TOKEN>` autenticado con otro correo, pulsa **Cerrar sesión** en el aviso e inicia sesión en `/login` con el correo invitado: finalizarás en `/company/description`.

Tests automatizados y comprobaciones estáticas:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec frontend pnpm --filter frontend test
```

Deberías ver pasar las 81 suites (985 tests), incluidas `App.test.tsx`, `LoginPage.test.tsx` y `TermsPage.test.tsx`.

## Líneas

184 (código y tests, sin `specs/` ni `.md`).
