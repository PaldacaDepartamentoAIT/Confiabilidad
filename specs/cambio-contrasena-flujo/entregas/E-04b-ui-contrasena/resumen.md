# Entrega E-04b · Formulario compartido de nueva contraseña y reconexión de `PasswordStep`

Rama: `feat/cambio-contrasena-flujo-ui-contrasena` · PR: pendiente ·
Líneas de código y tests: 172 (límite: 400).

## Qué se hizo
- **Formulario compartido de nueva contraseña** (`RF-013`): se extrajo `frontend/src/flows/NewPasswordForm.tsx` parametrizando la acción de envío (`submitPassword`), el título, la etiqueta del campo y el botón de envío, conservando las reglas en vivo de `PasswordField` (`kind="new"`), errores de política bajo el campo con foco al campo, cuenta atrás en `429` y propagación de rechazos del código mediante `onCodeRejected`.
- **Reconexión del flujo de registro**: se simplificó `frontend/src/registration/PasswordStep.tsx` para delegar en `NewPasswordForm` pasando `completeRegistration` y las cadenas traducidas de `register.*`, manteniendo intactas las pruebas de `PasswordStep.test.tsx` y `VerifyPage.test.tsx`.

## Tareas
El detalle de cada tarea, con su «Hecho cuando», está en [`tasks.md`](../../tasks.md).

| Tarea | Título | Commit |
|---|---|---|
| T-011 (cierre) | Formulario compartido de nueva contraseña y reconexión del flujo de registro | `b6e71e9` |

## Cómo ejecutarlo y probarlo
Desde la raíz del repositorio en la VPS o en una máquina con Docker (usando `docker-compose.remote.yml` para evitar conflictos con el puerto `8000`):

1. Si los contenedores no están en marcha, levanta el entorno completo:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d db redis backend worker frontend
```
Deberías ver los cinco servicios en estado `Running` o `Started`.

2. Ejecuta los tests del flujo de registro/verificación y la comprobación de tipos, ESLint y Prettier sobre `src`:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec frontend sh -c "pnpm --filter frontend exec vitest run --minWorkers=1 --maxWorkers=2 src/registration/PasswordStep.test.tsx src/registration/VerifyPage.test.tsx src/flows/CodeVerifyForm.test.tsx && pnpm --filter frontend typecheck && pnpm --filter frontend lint && pnpm --filter frontend exec prettier --check src"
```
Deberías ver pasar los tres archivos de test, `tsc --noEmit`, ESLint y `prettier --check src` sin errores.

3. Comprobación real en el navegador (paso de nueva contraseña en `/register/continue#<public_id>`):
   - Abre `http://127.0.0.1:5173/register` en el navegador, envía un correo de prueba y valida el código de 6 dígitos leído en `worker` para llegar al paso de nueva contraseña.
   - Escribe primero una contraseña corta (por ejemplo `corta`) o solo numérica (`123456789012`) y comprueba los errores en vivo y al enviar bajo el campo sin salir del paso.
   - Introduce una contraseña válida (por ejemplo `turbina-compresor-7`) y pulsa **Crear cuenta**.
Deberías ver la redirección a `/register/done` al completarse la creación de la cuenta mediante `NewPasswordForm`.
