# Entrega E-04 · Componentes compartidos de verificación de código y reconexión de `VerifyPage`

Rama: `feat/cambio-contrasena-flujo-ui-compartida` · PR: pendiente ·
Líneas de código y tests: 377 (límite: 400).

## Qué se hizo
- **Utilidades y contratos compartidos de flujo** (`RF-006`, `RF-007`, `RF-009`, `RF-010`): se creó `frontend/src/flows/flowHelpers.ts` con los tipos comunes `FlowStatus` y `FlowOutcome` y las utilidades `hasCsrfCookie()`, `minutesAndSeconds()` y `fieldErrorText()`.
- **Formulario compartido de verificación de código** (`RF-006`, `RF-007`, `RF-009`, `RF-010`): se extrajo `frontend/src/flows/CodeVerifyForm.tsx` junto con sus pruebas en `frontend/src/flows/CodeVerifyForm.test.tsx`, parametrizando las funciones `verifyCode` y `fetchStatus`, etiquetas, aviso de bloqueo, ranura de reenvío y acción opcional cuando el código ha caducado (`expiredMessageKey`, `expiredAction`).
- **Reconexión del flujo de registro**: se refactorizó `frontend/src/registration/VerifyPage.tsx` para reutilizar `CodeVerifyForm`, `hasCsrfCookie` y `minutesAndSeconds` sin cambiar la experiencia ni el comportamiento existente de `/register/continue#<public_id>`. La parte restante de `T-011` (`NewPasswordForm.tsx` y `PasswordStep.tsx`) pasa a la entrega `E-04b` para mantener cada PR por debajo del límite de 400 líneas.

## Tareas
El detalle de cada tarea, con su «Hecho cuando», está en [`tasks.md`](../../tasks.md).

| Tarea | Título | Commit |
|---|---|---|
| T-010 | Extracción de utilidades y verificación de código compartida en `frontend/src/flows/` | `1dcad76` |
| T-011 (parcial) | Reconexión de `VerifyPage.tsx` con `CodeVerifyForm` y `flowHelpers` | `4896c71` |

## Cómo ejecutarlo y probarlo
Desde la raíz del repositorio en la VPS o en una máquina con Docker y Node/pnpm en el contenedor `frontend` (usando `docker-compose.remote.yml` para evitar el puerto `8000` si está ocupado):

1. Levanta el entorno completo en segundo plano:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d db redis backend worker frontend
```
Deberías ver los cinco servicios en estado `Running` o `Started`.

2. Ejecuta los tests del frontend, la comprobación de tipos, ESLint y Prettier dentro del contenedor `frontend`:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec frontend sh -c "pnpm --filter frontend test && pnpm --filter frontend typecheck && pnpm --filter frontend lint && pnpm --filter frontend exec prettier --check src"
```
Deberías ver pasar toda la suite de Vitest (incluidos `CodeVerifyForm.test.tsx` y `VerifyPage.test.tsx`), `tsc --noEmit`, ESLint y `prettier --check src` sin errores.

3. Comprobación real en el navegador (verificación de código en `/register/continue#<public_id>`):
   - Abre `http://127.0.0.1:5173/register` en el navegador, escribe un correo electrónico válido de prueba y envía el formulario.
   - Al redirigir a `/register/continue#<PUBLIC_ID>`, introduce un código erróneo (por ejemplo `000000`) y comprueba el mensaje de error bajo el campo de código, el contador de caducidad y el botón de reenvío.
   - Lee el código generado en los registros del `worker` con el siguiente comando, introdúcelo en el formulario y pulsa verificar:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml logs worker --tail 30
```
Deberías ver el avance al paso de contraseña en el navegador tras aceptar el código con `CodeVerifyForm`.
