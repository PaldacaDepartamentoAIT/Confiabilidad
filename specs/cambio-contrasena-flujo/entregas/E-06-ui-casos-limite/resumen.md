# Entrega E-06 · Casos límite de interfaz, reenvíos, bloqueos, `429`, idiomas y accesibilidad

Rama: `feat/cambio-contrasena-flujo-ui-casos-limite` · PR: pendiente ·
Líneas de código y tests: 273 (límite: 400).

## Qué se hizo
- **Cobertura de solicitud y navegación en `App` (`T-016`)**:
  - `frontend/src/passwordReset/PasswordResetRequestPage.test.tsx`: añadidos casos de cuenta atrás `429` conservando el correo escrito y rehabilitando el envío al llegar a `0`, traducción en `es`, `pt-BR` y `en`, y auditoría `axe`.
  - `frontend/src/App.test.tsx`: añadidos casos de redirección desde `/password-reset` cuando hay sesión activa (a `/` o `/terms`), acceso abierto a `/password-reset/continue` aun con sesión previa, limpieza de sesión en `App` al completar el restablecimiento y estabilidad de `/password-reset/done`.
- **Cobertura de verificación, confirmación y accesibilidad (`T-017`)**:
  - `frontend/src/passwordReset/PasswordResetVerifyPage.test.tsx`: cubiertos reenvío inicial inmediato, espera de 60 s y tope de 5 reenvíos (`RF-010`), bloqueo en 5.º intento manteniendo el reenvío habilitado (`RF-009`), recarga durante el paso de contraseña reaceptando el código ya validado (`RF-008`, `RF-011`), error de política conservando el código válido (`RF-013`), caducidad del código y caducidad total de la solicitud con enlace a `/password-reset` (`RF-006`), cuentas atrás `429` en reenvío y compleción (`RF-024`), idiomas (`RF-022`) y auditoría `axe`.
  - `frontend/src/passwordReset/PasswordResetDonePage.test.tsx`: verificada la confirmación en `es`, `pt-BR` y `en`, la navegación a `/login` y la auditoría `axe`.

## Tareas
El detalle de cada tarea, con su «Hecho cuando», está en [`tasks.md`](../../tasks.md).

| Tarea | Título | Commit |
|---|---|---|
| T-016 | Redirección con sesión activa, límites `429` en solicitud y pruebas de navegación en `App` | `5dbbab9` |
| T-017 | Reenvíos, bloqueo tras 5 intentos, caducidad, `429` y accesibilidad/i18n en verificación | `9e923ca` |

## Cómo ejecutarlo y probarlo
Desde la raíz del repositorio en la VPS o entorno Docker (usando `docker-compose.remote.yml` para evitar conflictos con el puerto `8000`):

1. Levanta el entorno completo si no está en marcha:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d db redis backend worker frontend
```
Deberías ver los cinco servicios activos.

2. Ejecuta toda la suite de frontend, verificación de tipos, ESLint y Prettier sobre `src`:
```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec frontend sh -c "pnpm --filter frontend exec vitest run --minWorkers=1 --maxWorkers=2 src/passwordReset/ src/App.test.tsx && pnpm --filter frontend typecheck && pnpm --filter frontend lint && pnpm --filter frontend exec prettier --check src"
```
Deberías ver pasar todos los archivos de test (`PasswordResetRequestPage.test.tsx`, `PasswordResetVerifyPage.test.tsx`, `PasswordResetDonePage.test.tsx` y `App.test.tsx`), `tsc --noEmit`, ESLint y `prettier --check src`.

3. Comprobación real en el navegador de los casos límite:
   - Abre `http://127.0.0.1:5173/password-reset`, envía un correo activo e intenta pedir otro código antes de 60 s para observar la cuenta atrás `429` conservando el correo escrito.
   - En `/password-reset/continue#<PUBLIC_ID>`, pulsa **Enviar otro código** de inmediato (debe aceptarse la primera vez y activar la espera de 60 s después), introduce 5 códigos erróneos para comprobar el bloqueo de **Verificar** manteniendo activo el reenvío, cambia el idioma en la barra superior (`es` / `pt-BR` / `en`) y recarga estando en el paso de nueva contraseña para comprobar que vuelve a pedir el código y reacepta el mismo tras validarse.
   - Si ya tenías la sesión iniciada, comprueba que `/password-reset` te redirige a `/`, mientras `/password-reset/continue#<PUBLIC_ID>` abre igualmente y al completar cierra tu sesión llevándote a `/password-reset/done`.
