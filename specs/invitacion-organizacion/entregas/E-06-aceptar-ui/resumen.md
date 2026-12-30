# E-06 Pantalla de resolución de enlaces `/companies/invite`

Rama: `feat/invitacion-organizacion-aceptar-ui` → `feat/invitacion-organizacion`
PR: pendiente

## Qué se hizo

- Almacenamiento temporal por pestaña en `pendingInvitationStorage` (`sessionStorage` con respaldo
  en memoria) para conservar el token pendiente entre cierres de sesión, login y términos sin
  exponerlo en query strings.
- Claves de traducción en `es`, `en` y `pt-BR` para resolución, aviso de conflicto de correo, enlace
  inválido/caducado y errores de aceptación.
- Nueva pantalla `InvitationPage` conectada en `/companies/invite` dentro de `App.tsx`:
  - Comprueba sesión actual y términos legales.
  - Con sesión y términos aceptados, llama a `acceptInvitation`, limpia el token pendiente, activa
    la organización en `CompaniesProvider` y redirige a `/company/description`.
  - Con correo distinto (`invitation_email_mismatch`), muestra el aviso de conflicto y un botón
    **Cerrar sesión** que guarda el token pendiente, cierra la sesión y redirige a `/login`.
  - Con términos pendientes, guarda el token y redirige a `/terms`.
  - Sin sesión, consulta `checkInvitation`: si el enlace es válido guarda el token y redirige a
    `/login`; si es inválido/caducado o falta el fragmento `#<token>`, muestra el aviso público con
    enlace a `/`.

## Tareas

| ID | Título | Commit |
|----|--------|--------|
| T-013 | Almacenamiento de invitación pendiente y claves i18n de resolución en `es`, `en` y `pt-BR` | `cc97a58b` |
| T-014 | Pantalla `InvitationPage` conectada en `/companies/invite` | `091c773f` |

## Cómo ejecutarlo y probarlo

Levanta los servicios si aún no están en marcha:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d
```

Genera un enlace de invitación desde `/company/members` (como en E-05) o desde CLI para obtener un `<TOKEN>` en los logs del worker:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml logs -n 40 worker
```

Deberías ver el correo saliente con la ruta `/companies/invite#<TOKEN>`. Luego prueba en el navegador:

1. Sin sesión iniciada, abre `/companies/invite#token-invalido` o `/companies/invite` sin fragmento: verás el aviso de invitación inválida con el enlace para volver al inicio, sin pedir login ni registro.
2. Sin sesión iniciada, abre `/companies/invite#<TOKEN>` usando el `<TOKEN>` válido obtenido del worker: te redirigirá automáticamente a `/login` tras verificar que el enlace es válido.
3. Inicia sesión con una cuenta de correo distinta al correo invitado y abre `/companies/invite#<TOKEN>`: verás el aviso indicando que hay una sesión abierta con otra cuenta y el botón **Cerrar sesión**; al pulsarlo cerrarás sesión y aterrizarás en `/login`.
4. Inicia sesión con la cuenta del correo invitado (con términos aceptados) y abre `/companies/invite#<TOKEN>`: se aceptará la invitación automáticamente y aterrizarás en `/company/description` con la organización invitada activa.

Tests automatizados y comprobaciones estáticas:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec frontend pnpm --filter frontend test
```

Deberías ver pasar las 81 suites (981 tests), incluidos `InvitationPage.test.tsx` y `App.test.tsx`.

## Líneas

392 (código y tests, sin `specs/` ni `.md`).
