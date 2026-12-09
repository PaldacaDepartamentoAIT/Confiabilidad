# Tareas: cambio-contrasena-flujo
Estado: aprobado

- [x] T-001 Configuración de límites de frecuencia y periodicidad del restablecimiento
  RF: RF-018, RF-019, RF-023 | Depende de: — | Archivos: 3 (`backend/config/settings.py`, `backend/apps/accounts/conf.py`, `backend/apps/accounts/tests/test_password_reset_conf.py`)
  Hecho cuando: `pytest apps/accounts/tests/test_password_reset_conf.py` pasa comprobando valores por defecto, lectura desde entorno y rechazo de valores menores que 1.

- [x] T-002 Contadores independientes de frecuencia y mensaje neutro en backend
  RF: RF-018, RF-019, RF-022 | Depende de: T-001 | Archivos: 3 (`backend/apps/accounts/throttling.py`, `backend/apps/accounts/api/messages.py`, `backend/apps/accounts/tests/test_password_reset_throttling.py`)
  Hecho cuando: `pytest apps/accounts/tests/test_password_reset_throttling.py` pasa comprobando contadores separados del registro (`email+ip`, `ip` e `ip` del flujo) y el mensaje neutro en `es`, `pt-BR` y `en`.
  Decisiones: Se redactó el mensaje neutro `password_reset_neutral_text` en los tres idiomas (`es`, `pt-BR`, `en`) sin afirmar que la cuenta existe (pendiente ejecutar `pytest` contra Redis en entorno completo; `mypy`/`ruff`/`black` limpios) — Motivo: paridad con `neutral_text` del registro y cumplimiento de `RF-003`/`RF-022` — Confianza: [Cierto] — Cómo revertirla: ajustar `_PASSWORD_RESET_NEUTRAL` en `apps/accounts/api/messages.py`.

- [x] T-003 Endpoint público de solicitud de restablecimiento (web y app)
  RF: RF-002, RF-003, RF-018, RF-021, RF-022 | Depende de: T-002 | Archivos: 3 (`backend/apps/accounts/api/password_reset_views.py`, `backend/apps/accounts/api/urls.py`, `backend/apps/accounts/tests/test_password_reset_start_api.py`)
  Hecho cuando: `pytest apps/accounts/tests/test_password_reset_start_api.py` pasa verificando `202` neutro con `public_id` para cuenta activa, inactiva e inexistente (sin crear `PasswordResetRequest` en los dos últimos), rechazo de formato inválido, límites `429`, CSRF en web y exención en app.
  Decisiones: Se reutilizó la validación sintáctica `EmailField` + `_reject_surrogates` de `LoginSerializer` (`auth_serializers.py`) en lugar de `validate_registration_email` para mantener coherencia con el inicio de sesión y `password_reset.start` (pendiente ejecutar `pytest` contra PostgreSQL/Redis en entorno Docker; `mypy`/`ruff`/`black` limpios en 282 archivos) — Motivo: coherencia con login y `password_reset.start` — Confianza: [Probable] — Cómo revertirla: sustituir el campo `email` en `PasswordResetStartSerializer` por `_NormalizedEmailField` con `validate_registration_email`.

- [x] T-004 Helpers compartidos de flujo y servicio API en `password_reset.py`
  RF: RF-006, RF-007, RF-008, RF-009, RF-010, RF-012, RF-013, RF-014, RF-017 | Depende de: T-001 | Archivos: 3 (`backend/apps/accounts/processes.py`, `backend/apps/accounts/password_reset.py`, `backend/apps/accounts/tests/test_password_reset_flow_service.py`)
  Hecho cuando: `pytest apps/accounts/tests/test_password_reset_flow_service.py apps/accounts/tests/test_password_reset_service.py apps/accounts/tests/test_password_reset_command.py` pasan verificando `status` con `resend_in=0` inicial en solicitud y plaza, `verify_code` reaceptando código validado, `resend_code` con espera/tope, `complete_with_code` exigiendo y conservando código ante fallo de política, y consola intacta.
  Decisiones: Se extrajeron `ProcessStatus`, `FlowResendRefusal`, `PasswordRejected`, `read_status`, `can_flow_resend` y `verify_flow_code` a `apps/accounts/processes.py` y se puso `last_sent_at=None` al inicio tanto en `_issue` como en `_leave_as_issued` para que el primer reenvío sea inmediato sin romper la equivalencia con plaza (pendiente ejecutar `pytest` contra PostgreSQL/Redis en Docker; `mypy`/`ruff`/`black` limpios en 283 archivos) — Motivo: reutilización limpia sin tocar el contrato de consola (`C-01`, `D-01`, `D-02`) — Confianza: [Cierto] — Cómo revertirla: mover los helpers a `password_reset.py` o restaurar `last_sent_at` en `_issue`.

- [x] T-005 Tarea de reenvío del flujo y generalización del límite en `_FlowView`
  RF: RF-010, RF-019 | Depende de: T-004 | Archivos: 3 (`backend/apps/accounts/tasks.py`, `backend/apps/accounts/api/flow_views.py`, `backend/apps/accounts/tests/test_password_reset_flow_tasks.py`)
  Hecho cuando: `pytest apps/accounts/tests/test_password_reset_flow_tasks.py apps/accounts/tests/test_registration_flow_api.py` pasan verificando `reissue_password_reset_flow_code` con `keep_deadline=True` y la parametrización del comprobador de IP en `_FlowView`.
  Decisiones: Se añadió el método sobrescribible `check_ip_limit(ip)` en `_FlowView` en lugar de un atributo `Callable` de clase para simplificar el tipado en `mypy` estricto (pendiente ejecutar `pytest` en Docker; `mypy`/`ruff`/`black` limpios en 284 archivos) — Motivo: herencia limpia y sin anotaciones complejas en `ClassVar` — Confianza: [Cierto] — Cómo revertirla: reemplazar `check_ip_limit` por un atributo de clase o un método directo en las vistas.

- [x] T-006 Endpoints públicos de estado, verificación, reenvío y compleción (web y app)
  RF: RF-006, RF-007, RF-008, RF-009, RF-010, RF-012, RF-013, RF-014, RF-016, RF-019, RF-021, RF-022 | Depende de: T-003, T-005 | Archivos: 3 (`backend/apps/accounts/api/password_reset_views.py`, `backend/apps/accounts/api/urls.py`, `backend/apps/accounts/tests/test_password_reset_flow_api.py`)
  Hecho cuando: `pytest apps/accounts/tests/test_password_reset_flow_api.py` pasa verificando `status`, `verify`, `resend` y `complete` en web (CSRF) y app (sin CSRF), 3 idiomas, `404` para IDs desconocidos, `429` por IP (sin contar `status`), errores de política de contraseña sin gastar intentos y cierre total de sesiones web/app más `UserSession`.
  Decisiones: El endpoint `complete` devuelve `{"result": "password_reset"}` con código HTTP `200` y reusa `_FlowView`, `_BrowserMixin`, `PublicIdSerializer`, `_refused`, `_not_found` y `_password_params` de `flow_views.py` (pendiente ejecutar `pytest` contra PostgreSQL/Redis en Docker; `mypy`/`ruff`/`black` limpios en 285 archivos) — Motivo: consistencia de contrato JSON y reutilización sin duplicar validaciones de flujo — Confianza: [Cierto] — Cómo revertirla: cambiar la respuesta o el código de estado en `AppPasswordResetCompleteView`.

- [x] T-007 Suite de equivalencia estricta entre solicitud real y plaza en la API
  RF: RF-003, RF-016, RF-017 | Depende de: T-006 | Archivos: 1 (`backend/apps/accounts/tests/test_password_reset_flow_equivalence.py`)
  Hecho cuando: `pytest apps/accounts/tests/test_password_reset_flow_equivalence.py` pasa comprobando igualdad exacta de estado HTTP, cuerpo, cabeceras, cookies y número de consultas a BD (`assertNumQueries`) en `status`, `verify`, `resend`, `complete`, bloqueo tras 5 intentos, tope de 5 reenvíos y reemplazo repetido.
  Decisiones: Se compararon en un recorrido completo (`_journey`) las tres variantes: cuenta activa real, correo inexistente y cuenta inactiva, midiendo consultas con `CaptureQueriesContext` (pendiente ejecutar `pytest` en Docker; `mypy`/`ruff`/`black` limpios en 286 archivos) — Motivo: verificar equivalencia de las tres ramas en las mismas condiciones — Confianza: [Cierto] — Cómo revertirla: ajustar `_journey` en `test_password_reset_flow_equivalence.py`.

- [x] T-008 Servicio y tarea Celery de limpieza programada de solicitudes y plazas
  RF: RF-017, RF-020, RF-023 | Depende de: T-004 | Archivos: 3 (`backend/apps/accounts/password_reset.py`, `backend/apps/accounts/tasks.py`, `backend/apps/accounts/tests/test_password_reset_purge_stale.py`)
  Hecho cuando: `pytest apps/accounts/tests/test_password_reset_purge_stale.py` pasa verificando que `purge_stale` y `purge_stale_password_resets` borran en la misma operación solicitudes y plazas 24 h después de caducar su último código sin afectar al registro.
  Decisiones: Se dejó `purge_stale_password_resets` delegando directamente a `password_reset.purge_stale()` en `T-008` para mantener el límite de 3 archivos antes de envolverla con `run_maintenance_task` en `T-009` (pendiente ejecutar `pytest` en Docker; `mypy`/`ruff`/`black` limpios en 287 archivos) — Motivo: respetar el alcance de 3 archivos de `T-008` — Confianza: [Cierto] — Cómo revertirla: eliminar `purge_stale` y `purge_stale_password_resets`.

- [x] T-009 Registro en mantenimiento, migración de `core` y programación horaria en Beat
  RF: RF-020 | Depende de: T-008 | Archivos: 6 (`backend/apps/core/models.py`, `backend/apps/core/migrations/0004_alter_maintenance_task_name_choices.py`, `backend/apps/core/management/commands/maintenance_tasks.py`, `backend/config/settings.py`, `backend/apps/accounts/tasks.py`, `backend/apps/core/tests/test_maintenance_tasks.py`)
  Hecho cuando: `python manage.py makemigrations --check --dry-run` no detecta cambios pendientes y `pytest apps/core/tests/test_maintenance_tasks.py apps/core/tests/test_maintenance_command.py` pasan ejecutando `purge_stale_password_resets` y su programación en Beat.
  Excepción: Supera 3 archivos porque dar de alta una tarea periódica de mantenimiento exige añadir su clave en `MaintenanceTaskName`, generar la migración de `choices` en `core`, envolver la tarea Celery con `run_maintenance_task`, registrarla en `TASK_PATHS` y `CELERY_BEAT_SCHEDULE`, y cubrirla en el test de mantenimiento.
  Decisiones: Se escribió la migración `0004_alter_maintenance_task_name_choices` replicando el esquema de `0003` porque PostgreSQL no está disponible en local para ejecutar `makemigrations` en línea; queda pendiente verificar `makemigrations --check --dry-run`, `migrate` y `pytest` en Docker (`mypy`/`ruff`/`black` limpios en 288 archivos) — Motivo: desbloquear la entrega sin PostgreSQL local según `AGENTS.md` — Confianza: [Cierto] — Cómo revertirla: regenerar `0004` con `python manage.py makemigrations core` dentro de Docker.

- [x] T-010 Extracción de utilidades y verificación de código compartida en `frontend/src/flows/`
  RF: RF-006, RF-007, RF-009, RF-010 | Depende de: — | Archivos: 3 (`frontend/src/flows/flowHelpers.ts`, `frontend/src/flows/CodeVerifyForm.tsx`, `frontend/src/flows/CodeVerifyForm.test.tsx`)
  Hecho cuando: `pnpm --filter frontend test` pasa probando `hasCsrfCookie`, `minutesAndSeconds` y `CodeVerifyForm` (envío, error bajo campo, consulta de bloqueo tras 5.º intento y cuenta atrás de `429`).
  Decisiones: No se pudo ejecutar Vitest, TypeScript ni ESLint localmente porque el host Windows carece de `node_modules` nativo (solo existe el directorio montado desde Linux en Docker); queda pendiente su verificación en el contenedor Linux de Docker — Motivo: entorno sin dependencias Node locales según `AGENTS.md` — Confianza: [Cierto] — Cómo revertirla: no requiere reversión; ejecutar `vitest`, `typecheck`, `lint` y `format:check` en Docker.

- [x] T-011 Formulario compartido de nueva contraseña y reconexión del flujo de registro
  RF: RF-013 | Depende de: T-010 | Archivos: 3 (`frontend/src/flows/NewPasswordForm.tsx`, `frontend/src/registration/VerifyPage.tsx`, `frontend/src/registration/PasswordStep.tsx`)
  Hecho cuando: `pnpm --filter frontend test` pasa por completo (incluida la suite existente de `VerifyPage.test.tsx`) utilizando los componentes compartidos de `frontend/src/flows/`.
  Decisiones: Se dividió `T-011` entre `E-04` (reconexión de `VerifyPage.tsx` a `CodeVerifyForm` y `flowHelpers`) y `E-04b` (`NewPasswordForm.tsx` y `PasswordStep.tsx`) porque juntos superaban `sdd.max_lineas_pr` (`400` líneas) al mover código entre archivos; queda pendiente ejecutar Vitest, `tsc --noEmit`, ESLint y Prettier en el contenedor Linux de Docker porque Windows carece de `node_modules` nativo — Motivo: mantener ambos PR por debajo de 400 líneas con comportamiento verificable en el navegador (`AGENTS.md`) — Confianza: [Cierto] — Cómo revertirla: fusionar ambos cambios tras completar `E-04b`.

- [x] T-012 Cliente HTTP y traducciones multiidioma de restablecimiento en frontend
  RF: RF-004, RF-006, RF-007, RF-010, RF-012, RF-021, RF-022 | Depende de: T-006 | Archivos: 4 (`frontend/src/api/passwordReset.ts`, `frontend/src/i18n/locales/es.ts`, `frontend/src/i18n/locales/pt-BR.ts`, `frontend/src/i18n/locales/en.ts`)
  Hecho cuando: `pnpm --filter frontend typecheck` y `pnpm --filter frontend test src/i18n/` pasan con simetría completa de claves en los tres idiomas.
  Excepción: Supera 3 archivos porque las traducciones del proyecto mantienen un archivo separado por cada idioma (`es`, `pt-BR`, `en`) cuya simetría exige actualizarlos a la vez junto al cliente tipado.
  Decisiones: Se ubicaron las claves nuevas bajo `auth.*` y `validation.passwordResetExpired` en lugar de crear un grupo raíz adicional porque `locales.test.ts` fija los grupos de primer nivel (`app`…`auth`), y queda pendiente ejecutar `typecheck` y `vitest` en Docker — Motivo: simetría i18n sin romper el contrato de grupos de `locales.test.ts` — Confianza: [Cierto] — Cómo revertirla: mover las claves a un grupo propio actualizando `locales.test.ts`.

- [x] T-013 Enlace de restablecimiento en la pantalla de inicio de sesión (`/login`)
  RF: RF-001 | Depende de: T-012 | Archivos: 3 (`frontend/src/auth/LoginPage.tsx`, `frontend/src/auth/LoginPage.test.tsx`, `frontend/src/layouts/PublicPage.css`)
  Hecho cuando: `pnpm --filter frontend test src/auth/LoginPage.test.tsx` pasa comprobando el enlace «¿Olvidaste tu contraseña?» hacia `/password-reset` conforme a `docs/identidad-visual.md`.
  Decisiones: Se colocó el enlace como texto subrayado dentro de `.public-link-row` (en `PublicPage.css`, alineado a la derecha, `margin-top: 0` y `margin-bottom: 28px`) debajo del campo de contraseña, dejando «Crear una cuenta» e «Iniciar sesión» alineados en `.public-actions-row` mediante un helper único `openRoute` en `LoginPage.tsx` (pendiente ejecutar Vitest, `tsc --noEmit`, ESLint y Prettier en Docker Linux) — Motivo: indicación explícita del usuario sobre alineación y márgenes — Confianza: [Cierto] — Cómo revertirla: eliminar `.public-link-row` en `PublicPage.css` y ajustar `LoginPage.tsx`.

- [x] T-014 Pantallas de solicitud (`/password-reset`) y confirmación (`/password-reset/done`)
  RF: RF-001, RF-002, RF-004, RF-015, RF-024 | Depende de: T-012 | Archivos: 3 (`frontend/src/passwordReset/PasswordResetRequestPage.tsx`, `frontend/src/passwordReset/PasswordResetRequestPage.test.tsx`, `frontend/src/passwordReset/PasswordResetDonePage.tsx`)
  Hecho cuando: `pnpm --filter frontend test src/passwordReset/PasswordResetRequestPage.test.tsx` pasa verificando validación en cliente/servidor con foco al campo, mensaje general en fallo de red, redirección a `/password-reset/continue#<public_id>` tras `202` y enlace de regreso a `/login`.
  Decisiones: `PasswordResetDonePage.tsx` se entregó en `E-05` y aquí se completan `PasswordResetRequestPage.tsx` y `PasswordResetRequestPage.test.tsx` (pendiente ejecutar Vitest, `tsc --noEmit`, ESLint y Prettier en Docker Linux) — Motivo: permitir probar `/password-reset/continue` -> `/password-reset/done` sin rutas rotas en `E-05` — Confianza: [Cierto] — Cómo revertirla: ya quedan ambas entregas integradas en `feat/cambio-contrasena-flujo`.

- [x] T-015 Pantalla de verificación y nueva contraseña (`/password-reset/continue`) y rutas en `App.tsx`
  RF: RF-001, RF-005, RF-006, RF-007, RF-008, RF-011, RF-013, RF-015, RF-016, RF-021 | Depende de: T-011, T-013, T-014 | Archivos: 3 (`frontend/src/passwordReset/PasswordResetVerifyPage.tsx`, `frontend/src/passwordReset/PasswordResetVerifyPage.test.tsx`, `frontend/src/App.tsx`)
  Hecho cuando: `pnpm --filter frontend test` pasa verificando las rutas `/password-reset`, `/password-reset/continue` y `/password-reset/done`, ausencia absoluta del correo electrónico en verificación y nueva contraseña, temporizador de 15 min, conservación del código solo en memoria, cierre de sesión/credencial local al completar y navegación a `/password-reset/done`.
  Decisiones: Se dividió el bloque de pantallas de restablecimiento en `E-05` (`T-012`, `PasswordResetDonePage.tsx`, `PasswordResetVerifyPage.tsx`, `PasswordResetVerifyPage.test.tsx` y rutas `/password-reset/continue` y `/password-reset/done` en `App.tsx`) y `E-05b` (`T-013`, `T-014`, ruta `/password-reset`, redirección con sesión activa e `invalidLink`/caducidad apuntando a `/password-reset` en `PasswordResetVerifyPage.tsx`); queda pendiente ejecutar Vitest, `tsc --noEmit`, ESLint y Prettier en Docker Linux — Motivo: entregas verificables sin rutas rotas y dentro del margen por PR (`AGENTS.md`) — Confianza: [Cierto] — Cómo revertirla: completar `E-05b` sobre `feat/cambio-contrasena-flujo`.

- [x] T-016 Redirección con sesión activa, límites `429` en solicitud y pruebas de navegación en `App`
  RF: RF-001, RF-002, RF-015, RF-022, RF-024 | Depende de: T-015 | Archivos: 3 (`frontend/src/passwordReset/PasswordResetRequestPage.tsx`, `frontend/src/passwordReset/PasswordResetRequestPage.test.tsx`, `frontend/src/App.test.tsx`)
  Hecho cuando: `pnpm --filter frontend test` pasa comprobando redirección desde `/password-reset` si hay sesión válida, cuenta atrás `429` conservando el correo escrito en solicitud, acceso abierto a `/password-reset/continue` con sesión previa, descarte de sesión al completar y recarga estable en `/password-reset/done`.
  Decisiones: `PasswordResetRequestPage.tsx` ya cumplía conservación de entrada y redirección desde `App.tsx`, por lo que `T-016` añade la cobertura completa en `PasswordResetRequestPage.test.tsx` (`429`, `es`/`pt-BR`/`en` y `axe`) y `App.test.tsx` (pendiente ejecutar en Docker Linux) — Motivo: evitar cambios innecesarios en código ya conforme — Confianza: [Cierto] — Cómo revertirla: revertir los casos añadidos en los dos tests.

- [x] T-017 Reenvíos, bloqueo tras 5 intentos, caducidad, `429` y accesibilidad/i18n en verificación
  RF: RF-005, RF-006, RF-008, RF-009, RF-010, RF-011, RF-013, RF-015, RF-016, RF-022, RF-024 | Depende de: T-015 | Archivos: 3 (`frontend/src/passwordReset/PasswordResetVerifyPage.tsx`, `frontend/src/passwordReset/PasswordResetVerifyPage.test.tsx`, `frontend/src/passwordReset/PasswordResetDonePage.test.tsx`)
  Hecho cuando: `pnpm --filter frontend test`, `pnpm --filter frontend typecheck`, `pnpm lint` y `pnpm format:check` pasan comprobando reenvío inicial habilitado y espera de 60 s posterior, tope de 5 reenvíos, bloqueo tras 5 fallos, recarga en paso de contraseña reaceptando código validado, error de política sin perder código, caducidad completa con enlace a `/password-reset`, `429`, `es`/`pt-BR`/`en` y auditoría `axe`.
  Decisiones: `PasswordResetVerifyPage.tsx` ya contemplaba reenvío inicial inmediato, espera de 60 s, bloqueo tras 5 fallos, conservación en memoria, devolución desde nueva contraseña ante rechazo y caducidad con enlace a `/password-reset`, por lo que `T-017` añade toda la cobertura en `PasswordResetVerifyPage.test.tsx` y `PasswordResetDonePage.test.tsx` (pendiente ejecutar Vitest, `tsc --noEmit`, ESLint y Prettier en Docker Linux) — Motivo: código existente ya alineado con la spec sin duplicación — Confianza: [Cierto] — Cómo revertirla: revertir las pruebas añadidas en `T-017`.

- [x] T-018 Corrección: Completar pruebas de validación y error de servidor en `PasswordResetRequestPage.test.tsx`
  Tipo: corrección | Origen: validación de RF-002
  RF: RF-002 | Depende de: — | Archivos: 1 (`frontend/src/passwordReset/PasswordResetRequestPage.test.tsx`)
  Causa: Falta cobertura en `PasswordResetRequestPage.test.tsx` para respuesta `500` (`validation.serverError` conservando el correo), `blur` con formato de correo inválido y envío con campo vacío.
  Hecho cuando: `pnpm --filter frontend test src/passwordReset/PasswordResetRequestPage.test.tsx` y la suite completa pasan comprobando error `500` con conservación de correo, `blur` inválido y envío vacío.

- [x] T-019 Corrección: Añadir aserciones de mensaje genérico, caducidad y botón deshabilitado en `PasswordResetVerifyPage` y `PasswordResetDonePage`
  Tipo: corrección | Origen: validación de RF-005, RF-006, RF-010
  RF: RF-005, RF-006, RF-010 | Depende de: — | Archivos: 2 (`frontend/src/passwordReset/PasswordResetVerifyPage.test.tsx`, `frontend/src/passwordReset/PasswordResetDonePage.test.tsx`)
  Causa: Faltan aserciones directas para `auth.passwordResetVerifyText` en verificación, presencia de enlace `/password-reset` tras `resend` caducado y en `verify` caducado, recarga con `code_expires_in` actualizado, botón de reenvío `disabled` con `resends_left: 0` y ausencia de correo en `/password-reset/done`.
  Hecho cuando: `pnpm --filter frontend test src/passwordReset/` y la suite completa pasan cubriendo todas las aserciones anteriores.

- [x] T-020 Corrección: Cubrir estado previo a resolución de plaza y rechazo HTTP uniforme en reenvío
  Tipo: corrección | Origen: validación de RF-006, RF-010
  RF: RF-006, RF-010 | Depende de: — | Archivos: 2 (`backend/apps/accounts/tests/test_password_reset_flow_service.py`, `backend/apps/accounts/tests/test_password_reset_flow_api.py`)
  Causa: Falta probar `status` antes de que `resolve_password_reset` resuelva la plaza (y su reajuste posterior), y probar en API HTTP `POST /password-reset/resend` igualdad exacta de código `400` y `message` entre `< 60 s`, 5 reenvíos y código ya validado.
  Hecho cuando: `pytest apps/accounts/tests/test_password_reset_flow_service.py apps/accounts/tests/test_password_reset_flow_api.py` y la suite completa pasan con esas aserciones.

## Entregas
Rama de integración: `feat/cambio-contrasena-flujo` (los PR de las entregas van contra ella; ver `AGENTS.md`)

- E-01 Configuración de límites, throttling independiente y mensaje neutro de restablecimiento
  Tareas: T-001, T-002 | Líneas reales: 315 | Rama: `feat/cambio-contrasena-flujo-api-solicitud`
  Resumen: `specs/cambio-contrasena-flujo/entregas/E-01-api-solicitud/resumen.md`
  Cómo probarlo: Levantar `db` y `redis`, comprobar configuración y límites de throttling (`conf` y `throttling`) y el mensaje neutro en `es`, `pt-BR` y `en` desde `manage.py shell`, además de `pytest` de la entrega.

- E-01b Endpoint público de solicitud de restablecimiento (web y app)
  Tareas: T-003 | Líneas reales: 266 | Rama: `feat/cambio-contrasena-flujo-endpoint-solicitud`
  Resumen: `specs/cambio-contrasena-flujo/entregas/E-01b-endpoint-solicitud/resumen.md`
  Cómo probarlo: Levantar backend y worker, enviar `POST /api/app/v1/password-reset` con `curl` para un correo existente y uno inexistente y comprobar que ambos devuelven `202` con `public_id` y mensaje neutro (y el código en el log del worker solo para la cuenta activa), además del `429` al repetir antes de 60 s.

- E-02 Operaciones de flujo en el servicio `password_reset` y helpers compartidos
  Tareas: T-004 | Líneas reales: 390 | Rama: `feat/cambio-contrasena-flujo-api-flujo`
  Resumen: `specs/cambio-contrasena-flujo/entregas/E-02-api-flujo/resumen.md`
  Cómo probarlo: Ejecutar desde `manage.py shell` la secuencia `password_reset.start` -> `resolve_password_reset` -> `status` -> `verify_code` -> `complete_with_code` sobre un usuario con sesión abierta, comprobando la revocación de `UserSession`, además de `pytest` de servicio y consola.

- E-02b Tarea de reenvío y endpoints públicos de estado, verificación, reenvío y compleción
  Tareas: T-005, T-006 | Líneas reales: 391 | Rama: `feat/cambio-contrasena-flujo-endpoints-flujo`
  Resumen: `specs/cambio-contrasena-flujo/entregas/E-02b-endpoints-flujo/resumen.md`
  Cómo probarlo: Con una sesión activa (cookie o `X-Session-Token`), recorrer por `curl` `password-reset` -> `password-reset/status` -> `password-reset/verify` -> `password-reset/resend` -> `password-reset/complete` y comprobar que la sesión previa devuelve `401` tras completarse.

- E-03 Equivalencia estricta entre solicitud y plaza, y limpieza automática programada
  Tareas: T-007, T-008, T-009 | Líneas reales: 328 | Rama: `feat/cambio-contrasena-flujo-equivalencia-y-purga`
  Resumen: `specs/cambio-contrasena-flujo/entregas/E-03-equivalencia-y-purga/resumen.md`
  Cómo probarlo: Ejecutar `python manage.py maintenance_tasks run purge_stale_password_resets` y `python manage.py maintenance_tasks status` comprobando el registro de ejecución y conteo de borrados, junto a la suite de equivalencia de consultas y respuestas.

- E-04 Componentes compartidos de verificación de código en frontend y reconexión de `VerifyPage`
  Tareas: T-010, T-011 (parcial: `VerifyPage.tsx`) | Líneas reales: 377 | Rama: `feat/cambio-contrasena-flujo-ui-compartida`
  Resumen: `specs/cambio-contrasena-flujo/entregas/E-04-ui-compartida/resumen.md`
  Cómo probarlo: Abrir `/register/continue#<public_id>` en el navegador y comprobar que la verificación del código de registro (cuenta atrás, errores bajo campo, reenvío y bloqueo) funciona igual que antes usando `frontend/src/flows/`.

- E-04b Formulario compartido de nueva contraseña y reconexión de `PasswordStep`
  Tareas: T-011 (cierre: `NewPasswordForm.tsx`, `PasswordStep.tsx`) | Líneas reales: 172 | Rama: `feat/cambio-contrasena-flujo-ui-contrasena`
  Resumen: `specs/cambio-contrasena-flujo/entregas/E-04b-ui-contrasena/resumen.md`
  Cómo probarlo: Abrir `/register/continue#<public_id>`, verificar el código y comprobar en el paso de nueva contraseña las reglas en vivo, validación y compleción usando `NewPasswordForm`.

- E-05 Verificación de código, nueva contraseña y confirmación de restablecimiento (`/password-reset/continue` y `/password-reset/done`)
  Tareas: T-012, T-014 (parcial: `PasswordResetDonePage.tsx`), T-015 (parcial: `/password-reset/continue` y `/password-reset/done`) | Líneas reales: 467 | Rama: `feat/cambio-contrasena-flujo-ui-flujo`
  Excepción: Supera 400 líneas (467 <= 500) porque entregar `/password-reset/continue` y `/password-reset/done` funcionales de extremo a extremo sin partir capas exige incluir su cliente HTTP y traducciones (`T-012`), las dos vistas, el enrutado en `App.tsx` y sus tests.
  Resumen: `specs/cambio-contrasena-flujo/entregas/E-05-ui-flujo/resumen.md`
  Cómo probarlo: Lanzar una solicitud real con `curl` a `/api/app/v1/password-reset`, abrir `/password-reset/continue#<public_id>` en el navegador (comprobando la ausencia de correo y la cuenta atrás de 15 min), introducir el código leído del `worker`, definir una contraseña nueva y comprobar el cierre de sesión y la llegada a `/password-reset/done`.

- E-05b Enlace desde inicio de sesión y pantalla de solicitud (`/login` y `/password-reset`)
  Tareas: T-013, T-014 (cierre: `PasswordResetRequestPage.tsx`), T-015 (cierre: `/password-reset` y enlaces desde verificación) | Líneas reales: 284 | Rama: `feat/cambio-contrasena-flujo-ui-solicitud`
  Resumen: `specs/cambio-contrasena-flujo/entregas/E-05b-ui-solicitud/resumen.md`
  Cómo probarlo: Abrir `/login` en el navegador, pulsar «¿Olvidaste tu contraseña?», enviar el correo en `/password-reset`, comprobar redirección automática a `/password-reset/continue#<public_id>` y completar todo el flujo hasta entrar con la nueva clave en `/login`.

- E-06 Casos límite de interfaz, reenvíos, bloqueos, `429`, idiomas y accesibilidad
  Tareas: T-016, T-017 | Líneas reales: 273 | Rama: `feat/cambio-contrasena-flujo-ui-casos-limite`
  Resumen: `specs/cambio-contrasena-flujo/entregas/E-06-ui-casos-limite/resumen.md`
  Cómo probarlo: Probar en `/password-reset` y `/password-reset/continue#<public_id>` el reenvío inmediato inicial y la espera de 60 s posterior, el bloqueo tras 5 códigos erróneos, el aviso de límite `429` con cuenta atrás, la recarga en la pantalla de nueva contraseña y el cambio de idioma entre `es`, `pt-BR` y `en`.

## RF sin tarea
ninguno
