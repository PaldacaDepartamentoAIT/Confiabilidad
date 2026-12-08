# Entrega E-05b · Enlace desde inicio de sesión y pantalla de solicitud (`/login` y `/password-reset`)

Rama: `feat/cambio-contrasena-flujo-ui-solicitud` · PR: pendiente ·
Líneas de código y tests: 284 (límite: 400).

## Qué se hizo
- **Enlace desde inicio de sesión (`T-013`)**: se añadió en `frontend/src/auth/LoginPage.tsx` el enlace «¿Olvidaste tu contraseña?» (`auth.forgotPasswordLink`) hacia `/password-reset` dentro de `.public-link-row` en `frontend/src/layouts/PublicPage.css` (enlace subrayado alineado a la derecha bajo el campo de contraseña, con `margin-top: 0` y `margin-bottom: 28px`, conservando «Crear una cuenta» alineado con «Iniciar sesión» dentro de `.public-actions-row`), con su prueba en `frontend/src/auth/LoginPage.test.tsx`, y se completaron las claves en `frontend/src/i18n/locales/{en,es,pt-BR}.ts`.
- **Pantalla de solicitud (`/password-reset`, cierre de `T-014`)**: se creó `frontend/src/passwordReset/PasswordResetRequestPage.tsx` con validación en cliente al salir y al enviar (foco al primer error), errores de servidor bajo campo, conservación del correo escrito ante errores de red o `429`, enlace de retorno a `/login` y redirección a `/password-reset/continue#<public_id>` tras `202`, junto con `frontend/src/passwordReset/PasswordResetRequestPage.test.tsx`.
- **Cierre de enrutado y enlaces (`T-015`)**: se registró `/password-reset` en `frontend/src/App.tsx` (incluida la redirección a `/` o `/terms` cuando ya hay sesión abierta y la carga inicial de sesión/CSRF) y se actualizaron los enlaces de `RequestLink` en `frontend/src/passwordReset/PasswordResetVerifyPage.tsx` y `PasswordResetVerifyPage.test.tsx` para apuntar a `/password-reset`.

## Tareas
El detalle de cada tarea, con su «Hecho cuando», está en [`tasks.md`](../../tasks.md).

| Tarea | Título | Commit |
|---|---|---|
| T-013 | Enlace de restablecimiento en la pantalla de inicio de sesión (`/login`) | `408003f`, `771bc5e`, `5ceb352` |
| T-014 (cierre) | Pantalla de solicitud (`/password-reset`) y pruebas | `ee76418`, `5ead06f` |
| T-015 (cierre) | Ruta `/password-reset` en `App.tsx` y enlaces finales en verificación | `15e0d09` |

## Cómo ejecutarlo y probarlo
Desde la raíz del repositorio en la VPS o entorno Docker (usando `docker-compose.remote.yml` para evitar el puerto `8000`):

1. Levanta el entorno completo si no lo está ya:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d db redis backend worker frontend
```
Deberías ver los cinco servicios en marcha.

2. Ejecuta los tests de inicio de sesión, restablecimiento, i18n, tipos, ESLint y Prettier sobre `src`:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec frontend sh -c "pnpm --filter frontend exec vitest run --minWorkers=1 --maxWorkers=2 src/auth/LoginPage.test.tsx src/passwordReset/ src/i18n/ && pnpm --filter frontend typecheck && pnpm --filter frontend lint && pnpm --filter frontend exec prettier --check src"
```
Deberías ver pasar todos los tests, `tsc --noEmit`, ESLint y `prettier --check src` sin errores.

3. Comprobación real de extremo a extremo en el navegador:
   - Abre `http://127.0.0.1:5173/login` en el navegador y pulsa **¿Olvidaste tu contraseña?**.
   - En `/password-reset`, escribe primero un correo vacío o inválido para comprobar la validación bajo el campo, y después envía el correo de una cuenta activa.
   - Al redirigir automáticamente a `/password-reset/continue#<PUBLIC_ID>`, comprueba que no aparece el correo en pantalla y lee el código de 6 dígitos en la salida del worker:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml logs worker --tail 30
```
Deberías ver el código enviado en el correo; introdúcelo, define una nueva contraseña, comprueba la llegada a `/password-reset/done` sin sesión activa y verifica el inicio de sesión en `/login` con la nueva clave.
