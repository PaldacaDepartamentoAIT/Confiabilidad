# Entrega E-05 · Verificación, nueva contraseña y confirmación de restablecimiento

Rama: `feat/cambio-contrasena-flujo-ui-flujo` · PR: pendiente ·
Líneas de código y tests: 469 (límite estándar: 400; excepción justificada hasta 500 porque el corte vertical de cliente HTTP, traducciones en tres idiomas, pantalla de verificación y contraseña, confirmación final y enrutado en `App.tsx` no se puede dividir sin romper la entrega ejecutable).

## Qué se hizo
- **Cliente HTTP y traducciones multiidioma (`T-012`)**: se creó `frontend/src/api/passwordReset.ts` con las cinco operaciones de la API de restablecimiento y se añadieron las traducciones simétricas en `frontend/src/i18n/locales/{en,es,pt-BR}.ts` bajo `validation.passwordResetExpired` y `auth.*`.
- **Pantalla de verificación y nueva contraseña (`T-015`, parcial)**: se creó `frontend/src/passwordReset/PasswordResetVerifyPage.tsx` (reutilizando `CodeVerifyForm`, `NewPasswordForm`, `hasCsrfCookie` y `minutesAndSeconds` de `frontend/src/flows/`), con inicialización CSRF vía `GET auth/session`, mensaje neutro sin mostrar ningún correo electrónico, código conservado solo en memoria de React, cierre de sesión (`logout` + limpieza de `tokenStorage` y estado en `App.tsx`) al completar y pruebas en `frontend/src/passwordReset/PasswordResetVerifyPage.test.tsx`.
- **Pantalla de confirmación final y enrutado (`T-014` parcial, `T-015`)**: se creó `frontend/src/passwordReset/PasswordResetDonePage.tsx` y se registraron `/password-reset/continue` y `/password-reset/done` en `frontend/src/App.tsx`. En esta entrega los enlaces de salida (`InvalidLink` / caducidad) apuntan temporalmente a `/login` para no exponer rutas aún sin implementar hasta `E-05b`.

## Tareas
El detalle de cada tarea, con su «Hecho cuando», está en [`tasks.md`](../../tasks.md).

| Tarea | Título | Commit |
|---|---|---|
| T-012 | Cliente HTTP y traducciones multiidioma de restablecimiento en frontend | `80cea00`, `b56ea35` |
| T-014 / T-015 (parcial) | Pantallas `/password-reset/continue` y `/password-reset/done`, tests y rutas en `App.tsx` | `b56ea35`, `be45a14` |

## Cómo ejecutarlo y probarlo
Desde la raíz del repositorio en la VPS o entorno Docker (usando `docker-compose.remote.yml` para evitar el puerto `8000`):

1. Levanta el entorno completo:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d db redis backend worker frontend
```
Deberías ver los cinco servicios activos.

2. Ejecuta los tests de verificación, i18n, tipos, ESLint y Prettier sobre `src`:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec frontend sh -c "pnpm --filter frontend exec vitest run --minWorkers=1 --maxWorkers=2 src/passwordReset/PasswordResetVerifyPage.test.tsx src/i18n/ && pnpm --filter frontend typecheck && pnpm --filter frontend lint && pnpm --filter frontend exec prettier --check src"
```
Deberías ver pasar los tests de `PasswordResetVerifyPage` e `i18n/`, `tsc --noEmit`, ESLint y `prettier --check src` sin errores.

3. Comprobación real en el navegador de extremo a extremo desde una solicitud por API (sustituyendo `<EMAIL>` por el correo de una cuenta activa):
```bash
curl -sS -X POST http://127.0.0.1:5173/api/app/v1/password-reset -H "Content-Type: application/json" -d '{"email":"<EMAIL>"}'
```
Deberías ver `202` con `{"public_id":"<PUBLIC_ID>","message":"..."}`. Si antes tenías la sesión iniciada en el navegador, abre `http://127.0.0.1:5173/password-reset/continue#<PUBLIC_ID>` y lee el código de 6 dígitos en la salida del worker:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml logs worker --tail 30
```
Deberías ver el código de verificación en el correo encolado; al introducirlo en el navegador y definir la nueva contraseña, la aplicación cerrará la sesión previa, navegará a `/password-reset/done` y podrás iniciar sesión en `/login` con la nueva contraseña.
