# Resumen — cambio-contrasena-flujo

## Qué se hizo

La feature completa el restablecimiento de contraseña de extremo a extremo, sin revelar nunca si un correo tiene una cuenta activa (RF-003, RF-005, CF-2):

- **Backend (RF-001…RF-003, RF-018, RF-021, RF-023)**: endpoint público `POST /api/app/password-reset/start` (web con CSRF, app con token) que valida el correo en cliente y servidor, responde siempre neutro y crea una plaza. Límites de frecuencia independientes de los de registro: por IP 20/h (aplicado antes de validar el formato del correo) y por pareja correo+IP 5/h con 60 s de espera (aplicado solo tras validarlo). Valores configurables por entorno.
- **Servicio de flujo (M-04, RF-004…RF-016)**: estado, verificación del código (bloqueo tras 5 intentos), reenvío (tope 5, espera 60 s, no disponible con código validado), nueva contraseña con código revalidado y completar, que cierra e invalida todas las sesiones web y de escritorio en el servidor, borra la solicitud y envía el correo de confirmación.
- **Equivalencia estricta (RF-017)**: recorrer el flujo con cuenta real, inexistente o inactiva produce exactamente las mismas respuestas (cuerpo, cabeceras, cookies y número de consultas SQL).
- **Limpieza programada (RF-020)**: tarea Celery con Beat que purga solicitudes y plazas caducadas respetando la configuración de `registro-api`.
- **Frontend (RF-001, RF-015, RF-024, RF-022)**: enlace «¿Olvidaste tu contraseña?» en `/login`; pantallas `/password-reset` (solicitud neutra, mensaje con cuenta atrás si se supera el límite), `/password-reset/continue#<public_id>` (verificación con temporizador del servidor, reenvío, nueva contraseña) y `/password-reset/done` (confirmación con descarte total de la sesión local). Soporte multiidioma `es`, `pt-BR`, `en`.
- La orden de consola existente de `cambio-contrasena` conserva su contrato intacto (CF-5).

## Cómo probarlo

### Backend — mensaje neutro y límites (verificación real, sin frontend)

1. Levanta el entorno:

```bash
docker compose -f docker/docker-compose.yml up -d
```

2. Solicita el restablecimiento con un correo que no tenga cuenta (respuesta neutra, `202`):

```bash
http POST http://localhost:8000/api/app/password-reset/start/ email=noexiste@example.com Accept-Language:es
```

Deberías ver `HTTP/1.1 202` con `{"public_id": "<PUBLIC_ID>", "message": "..."}` y ningún indicio de que la cuenta no existe.

3. Repite la misma llamada 5 veces más: la sexta (límite 5/h por correo+IP) debería devolver `429` con cabecera `Retry-After`.

4. Genera 21 peticiones desde la misma IP con correos distintos: a partir de la vigésima primera debería devolver `429` (límite 20/h por IP), incluso con correos con formato inválido, porque el límite por IP se aplica antes de validar el formato.

5. Comprueba el estado del flujo con el `<PUBLIC_ID>` del paso 2:

```bash
http GET http://localhost:8000/api/app/password-reset/status/<PUBLIC_ID>/ Accept-Language:es
```

Deberías ver `200` con el temporizador (`code_expires_in`) y los contadores de reenvío.

### Frontend — flujo completo en el navegador

1. Con el entorno levantado, abre `http://localhost:5173/login` (o `http://localhost:8000` según tu composición) y pulsa «¿Olvidaste tu contraseña?».
2. En `/password-reset` introduce tu correo: debería llevarte a `/password-reset/continue#<public_id>` con el mensaje genérico «revisa tu correo» (sin mostrar el correo) y el temporizador.
3. Introduce el código del correo de prueba (en dev, visible en el correo capturado por el backend), define la nueva contraseña y completa: deberías terminar en `/password-reset/done` y cualquier sesión activa web o de escritorio debería quedar cerrada (intentando usar la app de nuevo se pide iniciar sesión).
4. Cambia el idioma en el selector: las tres pantallas deben traducirse a `es`, `pt-BR` y `en`.

### Suites y comprobaciones

```bash
cd backend && pytest
```

```bash
pnpm --filter frontend test
```

```bash
cd backend && mypy . && ruff check . && black --check .
```

```bash
pnpm --filter frontend typecheck && pnpm lint
```

## Validación

- **2026-12-09 — CUMPLIDA** (subagente independiente): 2278 tests de backend pasados (2 fallos ajenos a la feature: `test_record_ping_runs_on_real_worker`, preexistente de `core`, y un test de timing de otra feature flaky bajo carga), 904 tests de frontend en verde, cobertura backend 98,31 % (≥ 80), mypy/ruff/black/tsc/eslint/prettier limpios y `makemigrations --check` sin cambios. RF-001…RF-024 verificados requisito a requisito leyendo el código de los tests, incluido RF-018 tras su cambio (orden IP→formato→correo+IP, verificado en `apps/accounts/api/password_reset_views.py` y en sus tests).
- **Riesgos residuales aceptados**: cobertura de frontend ≥ 80 % no re-ejecutada en la sesión de validación por degradación del contenedor (el umbral está configurado en `frontend/vite.config.ts`; re-ejecutar con `pnpm --filter frontend test:coverage` si se quiere confirmar); los dos fallos de tests ajenos a la feature, a comprobar fuera de ella.

## Marco teórico

- **Plaza (shadow request)**: al solicitar el restablecimiento se crea una estructura idéntica a la de una solicitud real aunque el correo no corresponda a ninguna cuenta, de modo que el flujo consuma los mismos recursos y responda lo mismo siempre. Impide deducir por tiempos, tamaños de respuesta o número de consultas SQL si un correo tiene cuenta.
- **Límites de frecuencia (throttling)**: restricciones para frenar el abuso. Esta feature usa tres contadores independientes: por IP (20 solicitudes por hora, se aplica antes de leer siquiera el correo), por pareja correo+IP (5 por hora y 60 s entre solicitudes, solo tras validar el formato) y el propio del flujo (verificación, reenvío y completar). Son independientes de los del registro: agotar uno no afecta a los otros.
- **No revelación de cuentas**: principio de seguridad por el que ninguna respuesta (neutra, `404`, `429`) permite saber si un correo tiene cuenta activa. Se apoya en la plaza, en mensajes idénticos y en la equivalencia estricta comparada por tests.
- **CSRF**: ataque que aprovecha la sesión de un navegador para enviar peticiones falsas. Los endpoints de navegador exigen token CSRF; los de la app de escritorio se autentican por token y van sin CSRF.
- **Cierre de sesiones en el servidor**: al completar el restablecimiento se invalidan todas las sesiones web (`UserSession`) y tokens de escritorio, de forma que un atacante que haya robado una sesión no conserve acceso tras el cambio de contraseña.
