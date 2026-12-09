# Plan: cambio-contrasena-flujo
Estado: aprobado

## Módulos

### M-01 Servicio y configuración del flujo de restablecimiento (`apps/accounts/password_reset.py`, `apps/accounts/processes.py`, `apps/accounts/conf.py`, `config/settings.py`)
Responsabilidad:
- Añadir en `apps/accounts/processes.py` los tipos y helpers compartidos de flujo (`ProcessStatus`, `FlowResendRefusal`, `PasswordRejected`, lectura de estado, verificación con reaceptación de código ya validado y preparación de reenvío con límites), reutilizables sin duplicar la lógica de `registration.py`.
- Exponer en `apps/accounts/password_reset.py` las operaciones específicas de la API del flujo sin modificar el contrato actual de consola (`verify`, `resend`, `complete` usados por `manage.py password_reset`):
  - `status(*, public_id)`: bloquea plaza y solicitud en orden fijo (`slot -> request`), evalúa `_answers_expired` y devuelve `ProcessStatus`.
  - `verify_code(*, public_id, code)`: verifica usando la regla del flujo (compara el código antes de revisar `code_validated_at`, reacepta un código ya validado sin cambiar intentos y emite `password_reset_code_verified`).
  - `resend_code(*, public_id)`: rechaza con `FlowResendRefusal.UNAVAILABLE` si faltan menos de `resend_interval()` desde `last_sent_at`, si se alcanzó `max_resends()` o si `code_validated_at` no es nulo; fija `code_expires_at = now + code_ttl()`, `failed_attempts = 0`, `resend_count += 1`, `last_sent_at = now`, `code_hash = ""` y encola `reissue_password_reset_flow_code` (`keep_deadline=True`).
  - `complete_with_code(*, public_id, code, password)`: bloquea `slot -> user -> request`, verifica vigencia, bloqueo, coincidencia del código y validación previa (`code_validated_at is not None`); si falla cualquiera, suma `failed_attempts` y devuelve `VerifyResult.WRONG_CODE`; si coincide, delega en `complete()` dentro de un punto de guardado atómico capturando `ValidationError` para devolver `PasswordRejected(codes=...)` sin consumir intentos ni invalidar el código.
  - Mantener `last_sent_at = None` al crearse inicialmente tanto la plaza (`start`, `_leave_as_issued`) como la solicitud real (`_issue` en `password_reset.py`), garantizando que ambos arrancan con `resend_in = 0` e idéntico estado inicial.
  - `purge_stale()`: borra en una transacción `PasswordResetRequest` y `PhantomProcess(purpose="password_reset")` cuyo `code_expires_at <= now - conf.purge_after()`.
- Añadir en `config/settings.py` y `apps/accounts/conf.py` las variables configurables propias de solicitud (`PASSWORD_RESET_RATE_EMAIL_IP_INTERVAL_SECONDS=60`, `PASSWORD_RESET_RATE_EMAIL_IP_PER_HOUR=5`, `PASSWORD_RESET_RATE_IP_PER_HOUR=20`, `PASSWORD_RESET_RATE_FLOW_IP_PER_HOUR=60`, `PURGE_STALE_PASSWORD_RESETS_INTERVAL_SECONDS=3600.0`) y reutilizar `REGISTRATION_RESEND_INTERVAL_SECONDS`, `REGISTRATION_MAX_RESENDS`, `REGISTRATION_PURGE_AFTER_HOURS` (compartidas con el flujo de registro).
RF: RF-003, RF-006, RF-007, RF-008, RF-009, RF-010, RF-012, RF-013, RF-014, RF-016, RF-017, RF-020, RF-023

### M-02 Limitación de frecuencia y limpieza programada (`apps/accounts/throttling.py`, `apps/accounts/tasks.py`, `apps/core/models.py`, `apps/core/migrations/`, `apps/core/management/commands/maintenance_tasks.py`)
Responsabilidad:
- Añadir en `apps/accounts/throttling.py` contadores independientes de los del registro para el restablecimiento: `check_password_reset_email_ip`, `check_password_reset_ip`, `record_password_reset_ip` y `check_password_reset_flow_ip`, reutilizando `_check`, `_recent` y `_record`.
- Añadir en `apps/accounts/tasks.py` las tareas `reissue_password_reset_flow_code` (llama a `password_reset.reissue_code(..., keep_deadline=True)`) y `purge_stale_password_resets` (envuelta con `run_maintenance_task(MaintenanceTaskName.PURGE_STALE_PASSWORD_RESETS, password_reset.purge_stale, ...)`).
- Registrar `PURGE_STALE_PASSWORD_RESETS` en `MaintenanceTaskName` (con su migración en `core`), en `maintenance_tasks.py` y en `CELERY_BEAT_SCHEDULE` de `config/settings.py`.
RF: RF-018, RF-019, RF-020, RF-023

### M-03 API REST pública del restablecimiento (`apps/accounts/api/password_reset_views.py`, `apps/accounts/api/password_reset_serializers.py`, `apps/accounts/api/flow_views.py`, `apps/accounts/api/messages.py`, `apps/accounts/api/urls.py`)
Responsabilidad:
- Reutilizar de `views.py` y `flow_views.py` la infraestructura común de clientes públicos (`_FlowView`, `_BrowserMixin`, `PublicIdSerializer`, `_storable`, `_refused`, `_not_found`, `_password_params`, `_enforce_csrf`, `_limited`, `_read_body`, `_render`) parametrizando el comprobador de límite por IP del flujo.
- Añadir `PasswordResetStartSerializer` (valida y normaliza el correo con la misma validación sintáctica de `RegistrationSerializer`, sin consultar cuentas ni distinguir existencia).
- Exponer rutas `browser/v1/password-reset*` (con CSRF) y `app/v1/password-reset*` (sin CSRF):
  - `POST password-reset`: verifica límite IP (`record=False`), valida formato de correo, verifica límite correo+IP, registra IP, invoca `password_reset.start` y responde `202` con `{"public_id": ..., "message": ...}` neutro («revisa tu correo…»).
  - `POST password-reset/status`: sin contar en el límite por IP (`counts_for_limit = False`), devuelve `ProcessStatus` o `404 not_found`.
  - `POST password-reset/verify`: cuenta en `check_password_reset_flow_ip`, llama a `password_reset.verify_code`, responde `200 {"result": "verified"}` o rechazo.
  - `POST password-reset/resend`: cuenta en `check_password_reset_flow_ip`, llama a `password_reset.resend_code`, responde `202 {"result": "resent"}` o rechazo (`resend_unavailable`, `expired`, `404 not_found`).
  - `POST password-reset/complete`: cuenta en `check_password_reset_flow_ip`, llama a `password_reset.complete_with_code`, responde `200 {"result": "password_reset"}`, `400 {"errors": {"password": [...]}}` si falla la política, o rechazo del código.
- Añadir en `messages.py` el mensaje neutro del restablecimiento (`password_reset_neutral_text`) en `es`, `pt-BR` y `en`.
RF: RF-002, RF-003, RF-006, RF-007, RF-008, RF-009, RF-010, RF-012, RF-013, RF-014, RF-016, RF-017, RF-018, RF-019, RF-021, RF-022

### M-04 Cliente HTTP del flujo en frontend (`frontend/src/api/passwordReset.ts`)
Responsabilidad:
- Definir tipos y funciones tipadas sobre `ApiClient`: `requestPasswordReset`, `fetchPasswordResetStatus`, `verifyPasswordResetCode`, `resendPasswordResetCode` y `completePasswordReset`.
RF: RF-003, RF-004, RF-006, RF-007, RF-010, RF-012, RF-021

### M-05 Pantallas, navegación e idioma en frontend (`frontend/src/passwordReset/*`, `frontend/src/flows/*`, `frontend/src/auth/LoginPage.tsx`, `frontend/src/App.tsx`, `frontend/src/i18n/locales/*.ts`)
Responsabilidad:
- Extraer componentes/utilidades compartidas entre el flujo de registro y el de restablecimiento en `frontend/src/flows/` (`CodeVerificationStep` / `NewPasswordStep` / utilidades `hasCsrfCookie` y `minutesAndSeconds`) o parametrizar los existentes sin duplicar lógica de temporizadores, bloqueo, reenvíos, memoria de código ni validación de nueva contraseña.
- En `LoginPage.tsx`: incorporar enlace a `/password-reset` («¿Olvidaste tu contraseña?») respetando `docs/identidad-visual.md`.
- En `App.tsx`: registrar rutas `/password-reset`, `/password-reset/continue` y `/password-reset/done`. Redirigir `/password-reset` si ya existe sesión válida (`/` o `/terms`); permitir acceder a `/password-reset/continue` y `/password-reset/done` aunque haya sesión abierta; al completar en `PasswordResetVerifyPage`, ejecutar `logout(api, tokenStorage)` de forma segura (tolerando ausencia de sesión previa), limpiar el estado de sesión en memoria (`onResetCompleted`) y navegar a `/password-reset/done`.
- `PasswordResetRequestPage.tsx` (`/password-reset`): formulario con `TextField` de correo, validación local (`required`, `email`), foco y desplazamiento al error, cuenta atrás en `429`, obtención previa de cookie CSRF vía `getSession(client)` en navegador si falta `csrftoken`, enlace para volver a `/login` y redirección a `/password-reset/continue#<public_id>` al recibir `202`.
- `PasswordResetVerifyPage.tsx` (`/password-reset/continue#<public_id>`): obtiene CSRF con `getSession(client)` si falta, consulta `fetchPasswordResetStatus`, muestra texto fijo neutro («revisa tu correo…») sin mostrar el correo electrónico en ningún estado, temporizador de 15 min, reenvíos restantes (`<= 5`), cuenta atrás de 60 s tras reenvío (disponible al inicio cuando `resend_in === 0`), bloqueo tras 5 intentos, error de solicitud caducada con enlace a `/password-reset`, pantalla `InvalidLink` ante `404` con enlace a `/password-reset`, y paso a la pantalla de nueva contraseña conservando el código solo en memoria de React.
- `PasswordResetDonePage.tsx` (`/password-reset/done`): pantalla de confirmación sin sesión con enlace a `/login`.
- Añadir textos en `es.ts`, `pt-BR.ts` y `en.ts` verificados por la suite de simetría de claves.
RF: RF-001, RF-002, RF-004, RF-005, RF-006, RF-007, RF-008, RF-009, RF-010, RF-011, RF-013, RF-015, RF-016, RF-021, RF-022, RF-024

## Modelo de datos
- No requiere migraciones en `accounts`: `PasswordResetRequest` y `PhantomProcess` heredan de `CodeProcess`, que ya incluye `public_id`, `code_hash`, `code_expires_at`, `failed_attempts`, `code_validated_at`, `resend_count` y `last_sent_at` (migración `0013_codeprocess_resend`), y `UserSession` ya existe y se limpia mediante la señal `password_reset_completed`.
- En `apps/core`: migración automática para añadir la nueva opción `PURGE_STALE_PASSWORD_RESETS` al campo `choices` de `MaintenanceTaskStatus.task_name` y `MaintenanceAlert.task_name`.

## Decisiones

### D-01 Operaciones propias de flujo en `password_reset.py` frente a modificar el contrato de consola
Elegida: Mantener sin cambios `verify`, `resend` y `complete` usados por `manage.py password_reset`, y añadir `status`, `verify_code`, `resend_code` y `complete_with_code` para la API del flujo, compartiendo helpers comunes en `apps/accounts/processes.py`.
Descartada: Modificar `verify` y `complete` existentes en `password_reset.py` y lanzar `sdd-cambio` sobre `cambio-contrasena`.
Motivo: Cumple `C-01` (`S-02`, `CF-5`) manteniendo intacto el contrato de consola de `cambio-contrasena` y evitando reabrir una spec cerrada sin necesidad.

### D-02 Inicialización de `last_sent_at = None` en solicitud real y plaza
Elegida: Dejar `last_sent_at = None` al emitir el código inicial en `password_reset.start`, `_leave_as_issued` y `_issue` (poniendo `last_sent_at = None` en lugar de `now`), de modo que `status()` devuelva `resend_in = 0` hasta el primer reenvío manual.
Descartada: Inicializar `last_sent_at = timezone.now()` en `_issue` o en `start`.
Motivo: Cumple `C-04` (`RF-010`, `S-10`) permitiendo el primer reenvío inmediato al llegar desde `/password-reset` y asegura indistinguibilidad absoluta entre `PasswordResetRequest` y `PhantomProcess` (`RF-017`).

### D-03 Reutilización de `reissue_code(..., keep_deadline=True)` en una tarea propia
Elegida: Añadir `reissue_password_reset_flow_code` en `apps/accounts/tasks.py` invocando `password_reset.reissue_code(..., keep_deadline=True)` (y añadir parámetro `keep_deadline: bool = False` a `password_reset.reissue_code`), conservando la tarea `reissue_code` existente para consola.
Descartada: Reemplazar la tarea `reissue_code` existente o duplicar la lógica de emisión de códigos.
Motivo: Permite que el temporizador del cliente refleje los 15 minutos desde la aceptación del reenvío aunque el correo tarde en salir (`RF-006`) sin romper la consola ni duplicar código.

### D-04 Límites de frecuencia independientes con configuración propia
Elegida: Añadir funciones en `throttling.py` con prefijos `password-reset-rate:*` y variables `PASSWORD_RESET_RATE_*` (con los mismos valores por defecto que registro: 60 s, 5/h correo+IP, 20/h IP, 60/h flujo IP).
Descartada: Compartir los contadores de caché de `registration-rate:*` o dejar los límites acoplados a `REGISTRATION_RATE_*`.
Motivo: Cumple `RF-018`, `RF-019` y `RF-023` evitando que agotar intentos en registro bloquee restablecimientos o viceversa.

### D-05 Inicialización de cookie CSRF mediante `auth/session` en rutas de restablecimiento
Elegida: Cuando el navegador no tenga la cookie `csrftoken` al abrir `/password-reset` o `/password-reset/continue#<public_id>`, invocar `GET auth/session` (que ya incluye `@ensure_csrf_cookie`) antes de enviar peticiones `POST`.
Descartada: Crear un nuevo endpoint `GET password-reset/options` dedicado solo a emitir la cookie CSRF.
Motivo: `/password-reset` ya consulta `auth/session` en `App.tsx` para redirigir si hay sesión; reutilizar ese mismo endpoint en `/password-reset/continue` evita endpoints innecesarios y mantiene la regla de no exponer datos extra.

### D-06 Limpieza total de sesión local y de navegador al completar
Elegida: Al recibir éxito (`200`) en `complete_with_code`, el cliente invoca `logout(client, tokenStorage)` (tolerando `401` si no había sesión abierta), limpia el estado `session` en `App.tsx` y navega a `/password-reset/done`.
Descartada: Limpiar únicamente `tokenStorage` sin cerrar una posible cookie de sesión abierta en otro usuario o intentar inspeccionar a qué cuenta pertenecía la sesión local.
Motivo: Cumple `C-02` (`RF-015`, `S-05`) garantizando que tras completar en un cliente no quede ninguna sesión activa ni credencial local residual sin filtrar información de la cuenta.

### D-07 Integración de `purge_stale` en `MaintenanceTaskName`
Elegida: Registrar `PURGE_STALE_PASSWORD_RESETS` en `MaintenanceTaskName` y en `CELERY_BEAT_SCHEDULE` mediante `run_maintenance_task`, igual que `purge_stale_registrations`.
Descartada: Ejecutar una tarea Celery aislada fuera del sistema de monitoreo y alertas de mantenimiento.
Motivo: Reutiliza el bloqueo distribuido Redis, métricas y alertas ante fallos de `tareas-purga-y-alertas` manteniendo paridad con el registro (`RF-020`).

### D-08 Componentes compartidos en frontend para verificación y nueva contraseña
Elegida: Extraer o parametrizar en `frontend/src/flows/` las piezas comunes de temporizador/reenvío/bloqueo/código en memoria y formulario de nueva contraseña entre registro y restablecimiento, manteniendo específicas las rutas, traducciones y textos neutros de cada flujo.
Descartada: Copiar íntegramente `VerifyPage.tsx` y `PasswordStep.tsx` en `frontend/src/passwordReset/`.
Motivo: Evita duplicación de lógica compleja de seguridad (memoria del código, recarga, bloqueo al 5.º intento, cuentas atrás de 429) y facilita el mantenimiento y la cobertura de tests.

## Estrategia de tests
- **Unitario backend (`pytest`)**:
  - Configuración (`PASSWORD_RESET_RATE_*`, `PURGE_STALE_PASSWORD_RESETS_INTERVAL_SECONDS`), validación de valores `< 1` (`RF-023`).
  - Throttling independiente del registro (`check_password_reset_email_ip`, `check_password_reset_ip`, `check_password_reset_flow_ip`) (`RF-018`, `RF-019`).
  - Servicio (`verify_code` reaceptando código validado sin sumar intentos, `complete_with_code` exigiendo código validado y conservándolo ante fallo de política, `resend_code` con espera/tope/validado, `status` con `resend_in=0` inicial, `purge_stale` borrando solicitudes y plazas a las 24 h) (`RF-006`…`RF-014`, `RF-020`).
  - Preservación de la orden de consola `manage.py password_reset` (`S-02`, `CF-5`).
- **Integración API y equivalencia (`pytest`)**:
  - Endpoints `browser/v1/password-reset*` (con y sin CSRF) y `app/v1/password-reset*` (sin CSRF) (`RF-021`), en `es`, `pt-BR` y `en` (`RF-022`).
  - Creación de plaza sin `PasswordResetRequest` para correo inexistente o cuenta inactiva, respuesta `202` idéntica con mensaje neutro (`RF-003`), y rechazo `404` de `public_id` desconocido de cualquier formato (`RF-016`).
  - Batería de equivalencia estricta (`assertNumQueries`, estado HTTP, cuerpo, cabeceras y cookies) entre solicitud real cuyo código no se acierta y plaza en `status`, `verify`, `resend`, `complete`, sustitución repetida, bloqueo tras 5 intentos, tope de 5 reenvíos y purga (`RF-017`, `CF-2`).
  - Verificación de cierre total de sesiones web (cookie) y de aplicación (`X-Session-Token`), borrado de `UserSession`, correo `password_reset_done` único y evento de auditoría al completar (`RF-014`, `CF-3`).
  - Verificación de tarea periódica `purge_stale_password_resets` y comando `maintenance_tasks` (`RF-020`).
- **Unitario y flujo de pantallas en frontend (`pnpm --filter frontend test`, Vitest + Testing Library)**:
  - Enlace en `LoginPage`, redirección en `/password-reset` si hay sesión, validación local/servidor en `PasswordResetRequestPage`, redirección a `/password-reset/continue#<public_id>` (`RF-001`, `RF-002`, `RF-004`).
  - `PasswordResetVerifyPage`: mensaje genérico de «revisa tu correo», **verificación explícita de ausencia del correo electrónico** en todo el flujo, temporizador de 15 min, reenvío inicial habilitado y espera de 60 s tras reenvío, tope de 5 reenvíos, bloqueo al 5.º fallo, recarga en paso de contraseña pidiendo el código y reaceptándolo, error de política conservando código en memoria, devolución a verificación si el código falla al completar, manejo de `429` con cuenta atrás, cierre de sesión/credencial local al completar y navegación a `/password-reset/done`, y enlace a `/password-reset` en `404` y solicitud caducada (`RF-005`…`RF-016`, `RF-024`, `CF-4`).
  - Simetría de traducciones `es`, `pt-BR` y `en` (`RF-022`) y accesibilidad básica (`axe` / roles / foco).
- **Verificación real ejecutable (P-03 y entregas)**:
  - Recorrido completo mediante `curl` / API navegable contra backend + worker Docker (leyendo el código en la salida del worker) y recorrido completo en navegador/Tauri desde `/login` hasta `/password-reset/done` comprobando la invalidación real de sesión.

## Trazabilidad
| RF | Módulo(s) | Nivel de test |
|---|---|---|
| RF-001 | M-05 | Unitario frontend (Vitest) |
| RF-002 | M-03, M-05 | Integración API (pytest), Unitario frontend (Vitest) |
| RF-003 | M-01, M-03 | Unitario e Integración API (pytest) |
| RF-004 | M-04, M-05 | Unitario frontend (Vitest) |
| RF-005 | M-05 | Unitario frontend (Vitest) |
| RF-006 | M-01, M-03, M-04, M-05 | Unitario e Integración API (pytest), Unitario frontend (Vitest) |
| RF-007 | M-01, M-03, M-04, M-05 | Unitario e Integración API (pytest), Unitario frontend (Vitest) |
| RF-008 | M-01, M-03, M-05 | Unitario e Integración API (pytest), Unitario frontend (Vitest) |
| RF-009 | M-01, M-03, M-05 | Unitario e Integración API (pytest), Unitario frontend (Vitest) |
| RF-010 | M-01, M-03, M-04, M-05 | Unitario e Integración API (pytest), Unitario frontend (Vitest) |
| RF-011 | M-05 | Unitario frontend (Vitest) |
| RF-012 | M-01, M-03, M-04 | Unitario e Integración API (pytest), Unitario frontend (Vitest) |
| RF-013 | M-01, M-03, M-05 | Unitario e Integración API (pytest), Unitario frontend (Vitest) |
| RF-014 | M-01, M-03 | Integración backend y sesiones (pytest) |
| RF-015 | M-05 | Unitario frontend (Vitest) |
| RF-016 | M-01, M-03, M-05 | Integración API (pytest), Unitario frontend (Vitest) |
| RF-017 | M-01, M-03, M-05 | Integración equivalencia con `assertNumQueries` (pytest), Unitario frontend (Vitest) |
| RF-018 | M-02, M-03 | Unitario e Integración API (pytest) |
| RF-019 | M-02, M-03 | Unitario e Integración API (pytest) |
| RF-020 | M-01, M-02 | Unitario e Integración tareas/mantenimiento (pytest) |
| RF-021 | M-03, M-05 | Integración CSRF web y app (pytest), Unitario frontend (Vitest) |
| RF-022 | M-03, M-05 | Integración API y locales (pytest, Vitest) |
| RF-023 | M-01, M-02 | Unitario configuración (pytest) |
| RF-024 | M-05 | Unitario frontend (Vitest) |

## RF sin cobertura
ninguno
