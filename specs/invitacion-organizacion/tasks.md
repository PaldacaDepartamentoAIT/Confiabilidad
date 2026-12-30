# Tareas: invitacion-organizacion
Estado: aprobado

- [x] T-001 Modelo `CompanyInvitation`, migración y huella HMAC de token
  RF: RF-005, RF-006, RF-007, RF-011 | Depende de: — | Archivos: 3
  Archivos previstos: `backend/apps/companies/models.py`, `backend/apps/companies/migrations/0005_company_invitation.py`, `backend/apps/companies/tests/test_invitation_models.py`
  Hecho cuando: `pytest apps/companies/tests/test_invitation_models.py` pasa (estados `pending`/`accepted`/`replaced`, restricción única condicional de pendiente por organización y correo en minúsculas, caducidad por defecto de 7 días y `token_hash` único sin almacenar token en claro).
  Decisiones: Reutilizar `fingerprints.code_fingerprint("company_invitation", "token", raw_token)` para la huella HMAC-SHA256 de `CompanyInvitation.token_hash` — Motivo: aprovecha la clave HMAC y validación existentes en `apps/core` sin modificar otros módulos — Confianza: [Cierto] — Cómo revertirla: reemplazar `invitation_token_hash` en `backend/apps/companies/models.py` por un cálculo HMAC propio o un ayudante específico en `apps/core/fingerprints.py`.

- [x] T-002 Servicios de creación, reemplazo, comprobación y aceptación de invitaciones (`create_invitation` en E-01; `check_invitation` y `accept_invitation` en E-01b)
  RF: RF-001, RF-004, RF-005, RF-006, RF-007, RF-008, RF-009, RF-011 | Depende de: T-001 | Archivos: 2
  Archivos previstos: `backend/apps/companies/invitations.py`, `backend/apps/companies/tests/test_invitations_service.py`
  Hecho cuando: `pytest apps/companies/tests/test_invitations_service.py` pasa: solo `owner` puede crear, rechaza correos que ya son miembros (incluido el dueño), reemplaza invitación pendiente previa del mismo correo/organización (`E-01`); `check_invitation` valida vigencia sin filtrar correo, `accept_invitation` normaliza el correo, rechaza conflicto de correo, es idempotente al reabrir un enlace ya aceptado por el mismo miembro e incorpora como `member` al aceptar (`E-01b`).
  Decisiones: Lanzar `CompanyNotFoundError` cuando el actor no es miembro de la organización y `NotCompanyOwnerError` cuando es miembro sin rol `owner` — Motivo: mantiene el comportamiento uniforme de privacidad de `companies` — Confianza: [Cierto] — Cómo revertirla: ajustar las condiciones en `create_invitation` en `backend/apps/companies/invitations.py`.

- [x] T-003 Subcomandos CLI `invite`, `check-invite` y `accept-invite` en `manage.py company` (`invite` en E-01; `check-invite` y `accept-invite` en E-01b)
  RF: RF-001, RF-004, RF-005, RF-006, RF-007, RF-008, RF-009, RF-011 | Depende de: T-002 | Archivos: 2
  Archivos previstos: `backend/apps/companies/management/commands/company.py`, `backend/apps/companies/tests/test_invitation_cli.py`
  Hecho cuando: `pytest apps/companies/tests/test_invitation_cli.py` pasa y `python manage.py company invite` (`E-01`), `check-invite` y `accept-invite` (`E-01b`) permiten crear, validar y aceptar invitaciones desde consola verificando el nuevo miembro con `company show`.
  Decisiones: Imprimir en `company invite` los pares clave-valor `id=`, `company_id=`, `email=` y `token=` en una línea y usar `--owner` y `--email` para identificar al dueño e invitado sin depender de sesión web — Motivo: sigue el formato de salida de `create` y permite verificar la emisión desde consola (P-03) — Confianza: [Cierto] — Cómo revertirla: ajustar la salida o argumentos en `backend/apps/companies/management/commands/company.py` y `backend/apps/companies/tests/test_invitation_cli.py`.

- [x] T-002b Servicios de comprobación (`check_invitation`) y aceptación (`accept_invitation`) de invitaciones
  RF: RF-007, RF-008, RF-009, RF-011 | Depende de: T-002 | Archivos: 2
  Archivos previstos: `backend/apps/companies/invitations.py`, `backend/apps/companies/tests/test_invitations_service.py`
  Hecho cuando: `pytest apps/companies/tests/test_invitations_service.py` pasa: `check_invitation` valida vigencia sin filtrar correo, `accept_invitation` normaliza el correo, rechaza conflicto de correo, rechaza enlaces caducados o sustituidos, es idempotente al reabrir un enlace ya aceptado por el mismo miembro e incorpora como `member` al aceptar.
  Decisiones: Rechazar con `InvitationInvalidError` los tokens ya consumidos (`ACCEPTED`) si el usuario autenticado no coincide con el correo invitado o si dejó de ser miembro de la organización, y rechazar siempre cualquier token `REPLACED` aunque el usuario haya aceptado uno posterior — Motivo: cumple `RF-011` sin filtrar el correo de invitaciones ya consumidas y permite la idempotencia de `RF-008` — Confianza: [Cierto] — Cómo revertirla: ajustar las ramas de `REPLACED` y `ACCEPTED` en `accept_invitation` en `backend/apps/companies/invitations.py`.

- [x] T-003b Subcomandos CLI `check-invite` y `accept-invite` en `manage.py company`
  RF: RF-007, RF-008, RF-009, RF-011 | Depende de: T-002b, T-003 | Archivos: 2
  Archivos previstos: `backend/apps/companies/management/commands/company.py`, `backend/apps/companies/tests/test_invitation_cli.py`
  Hecho cuando: `pytest apps/companies/tests/test_invitation_cli.py` pasa y `python manage.py company check-invite` y `accept-invite` permiten validar y aceptar invitaciones desde consola verificando el nuevo miembro con `company show`.
  Decisiones: En `company accept-invite`, imprimir `company_id=`, `role=` y `already_member=` y requerir una cuenta activa identificada por `--email` — Motivo: permite verificar tanto la incorporación inicial como la idempotencia al reabrir el enlace desde consola (P-03) — Confianza: [Cierto] — Cómo revertirla: ajustar `_accept_invite` en `backend/apps/companies/management/commands/company.py`.

- [x] T-004 Plantillas de correo localizadas (`es`, `pt-BR`, `en`) y tarea Celery de entrega
  RF: RF-005, RF-006 | Depende de: T-002b | Archivos: 3
  Archivos previstos: `backend/apps/companies/invitation_emails.py`, `backend/apps/companies/tasks.py`, `backend/apps/companies/tests/test_invitation_emails.py`
  Hecho cuando: `pytest apps/companies/tests/test_invitation_emails.py` pasa: genera asunto y cuerpo en `es`, `pt-BR` y `en` con el nombre de la organización y el enlace `${FRONTEND_BASE_URL}/companies/invite#<token>`, y la tarea Celery reintenta fallos temporales sin registrar el token en claro ni enviar si la invitación dejó de estar `pending` o caducó.
  Decisiones: Implementar las plantillas y el despacho dentro de `apps/companies` reutilizando `classify`/`Failure` de `apps.emails.errors` y `locales.normalize` de `apps.emails.locales`, pasando `raw_token` a la tarea Celery tras commit en lugar de guardarlo en BD — Motivo: evita un `sdd-cambio` sobre `correo-asincrono-plantillas` y no persiste tokens en claro en base de datos — Confianza: [Cierto] — Cómo revertirla: migrar el tipo de correo a `apps/emails` si en el futuro se requiere edición de plantillas desde el panel de administración.

- [x] T-005 Despacho asíncrono tras commit al emitir invitación y opción `--locale` en CLI
  RF: RF-005, RF-006 | Depende de: T-003b, T-004 | Archivos: 3
  Archivos previstos: `backend/apps/companies/invitations.py`, `backend/apps/companies/management/commands/company.py`, `backend/apps/companies/tests/test_invitation_emails.py`
  Hecho cuando: `pytest apps/companies/tests/test_invitation_emails.py` y `pytest apps/companies` pasan: `create_invitation` programa el envío con `transaction.on_commit` (si la transacción falla no se encola) y `manage.py company invite --locale` dispara la entrega del correo.
  Decisiones: Invocar `invitation_emails.queue_invitation_email` mediante referencia al módulo dentro de `transaction.on_commit` — Motivo: garantiza que solo se encole tras confirmar la transacción y facilita el aislamiento en pruebas — Confianza: [Cierto] — Cómo revertirla: importar la función directamente en `backend/apps/companies/invitations.py`.

- [x] T-006 Configuración de vigencia/límite por IP y limitador deslizante en caché para invitaciones
  RF: RF-013 | Depende de: T-005 | Archivos: 3
  Archivos previstos: `backend/config/settings.py`, `backend/apps/companies/throttling.py`, `backend/apps/companies/tests/test_invitation_throttling.py`
  Hecho cuando: `pytest apps/companies/tests/test_invitation_throttling.py` pasa: el límite por defecto de 60 intentos/hora por IP real (`COMPANY_INVITE_RATE_IP_PER_HOUR`) y la vigencia de 7 días (`COMPANY_INVITATION_EXPIRY_DAYS`) son configurables y devuelven `retry_after` en segundos al superarse.
  Decisiones: Reutilizar `Verdict` de `apps.accounts.throttling` con una ventana deslizante dedicada en `apps/companies/throttling.py` (`company-invite-rate:ip:<ip>`) — Motivo: mantiene la misma semántica de `Verdict` y `retry_after` sin depender de funciones privadas de `accounts` — Confianza: [Cierto] — Cómo revertirla: mover o unificar la función en `apps/accounts/throttling.py` si se centralizan límites por IP.

- [x] T-007 Mensajes localizados (`es`, `pt-BR`, `en`) y serializador de emisión de invitaciones
  RF: RF-003, RF-004, RF-005, RF-013 | Depende de: T-006 | Archivos: 3
  Archivos previstos: `backend/apps/companies/api/messages.py`, `backend/apps/companies/api/serializers.py`, `backend/apps/companies/tests/test_invitation_serializers.py`
  Hecho cuando: `pytest apps/companies/tests/test_invitation_serializers.py` pasa: valida formato de correo obligatorio, rechaza campos desconocidos/nulos y devuelve textos localizados en `es`, `pt-BR` y `en` para errores de validación, ya miembro, solo dueño, límite por IP y confirmación neutra.
  Decisiones: Reutilizar `canonical_registration_email` y `validate_registration_email` de `apps.accounts.validators` y pasar `field=key` en `_add_error` — Motivo: garantiza que todo correo aceptado al invitar sea válido en el flujo de registro y reutiliza los mensajes `email:*` ya localizados — Confianza: [Cierto] — Cómo revertirla: reemplazar por `EmailValidator` estándar en `backend/apps/companies/api/serializers.py`.

- [x] T-008 API dual `POST /api/{browser,app}/v1/companies/<company_id>/invitations`
  RF: RF-001, RF-003, RF-004, RF-005, RF-013 | Depende de: T-007 | Archivos: 3
  Archivos previstos: `backend/apps/companies/api/views.py`, `backend/apps/companies/api/urls.py`, `backend/apps/companies/tests/test_invitations_api.py`
  Hecho cuando: `pytest apps/companies/tests/test_invitations_api.py` pasa en `browser/v1` (cookie + CSRF) y `app/v1` (`X-Session-Token`): responde `201` neutro tanto si el correo tiene cuenta como si no, `403` si no es dueño o faltan términos, `400` si el correo es inválido o ya es miembro, `429` con `Retry-After` al superar el límite por IP y `401` sin sesión.
  Decisiones: Aplicar el límite por IP tras comprobar sesión y términos y antes de validar el cuerpo, devolviendo `201` neutro solo con `{"message": ...}` — Motivo: evita que peticiones sin autenticar consuman el cupo de la IP y garantiza la neutralidad de `RF-005` — Confianza: [Cierto] — Cómo revertirla: mover `check_invite_ip` antes de `_require_auth` o tras validar el dueño en `backend/apps/companies/api/views.py`.

- [x] T-009 Mensajes y serializadores de comprobación previa y aceptación de invitaciones
  RF: RF-007, RF-008, RF-009, RF-011, RF-012 | Depende de: T-008 | Archivos: 3
  Archivos previstos: `backend/apps/companies/api/messages.py`, `backend/apps/companies/api/serializers.py`, `backend/apps/companies/tests/test_invitation_accept_serializers.py`
  Hecho cuando: `pytest apps/companies/tests/test_invitation_accept_serializers.py` pasa: valida `token` obligatorio en el cuerpo JSON y aporta mensajes localizados (`es`, `pt-BR`, `en`) para enlace inválido/caducado y conflicto de correo.
  Decisiones: Extraer `_extract_string_field` en `serializers.py` para compartir la validación de objeto JSON, claves permitidas, requerido/nulo/texto/blanco/longitud máxima entre emisión y aceptación — Motivo: elimina duplicación y mantiene respuestas de error uniformes en `email` y `token` — Confianza: [Cierto] — Cómo revertirla: separar la función de `validate_invitation_token_payload` en `backend/apps/companies/api/serializers.py`.

- [x] T-010 API dual `POST /api/{browser,app}/v1/companies/invitations/{check,accept}`
  RF: RF-007, RF-008, RF-009, RF-011, RF-012 | Depende de: T-009 | Archivos: 3
  Archivos previstos: `backend/apps/companies/api/views.py`, `backend/apps/companies/api/urls.py`, `backend/apps/companies/tests/test_invitations_accept_api.py`
  Hecho cuando: `pytest apps/companies/tests/test_invitations_accept_api.py` y `pytest apps/companies` pasan: `check` público responde `200` sin filtrar correo cuando es válido y `404` cuando no existe/caducó/fue sustituido/consumido; `accept` exige sesión y términos (`401`/`403 terms_required`), responde `403 invitation_email_mismatch` con otro correo, `200` al aceptar o reabrir por el mismo miembro, y `404` si es inválido.
  Decisiones: Devolver únicamente `{"valid": true}` en `check` (sin nombre de empresa ni correo) y en `accept` devolver `company_id`, `company_name`, `role` y `already_member` — Motivo: impide filtrar datos de organización o usuario antes de autenticarse y entrega al cliente lo necesario para activar la empresa y navegar a su descripción — Confianza: [Cierto] — Cómo revertirla: ajustar el diccionario de respuesta en `AppCompanyInvitationCheckView` y `AppCompanyInvitationAcceptView` en `backend/apps/companies/api/views.py`.

- [x] T-011 Cliente API de invitaciones y claves i18n del modal en `es`, `en` y `pt-BR`
  RF: RF-005, RF-013 | Depende de: T-008 | Archivos: 4
  Archivos previstos: `frontend/src/api/companies.ts`, `frontend/src/i18n/locales/es.ts`, `frontend/src/i18n/locales/en.ts`, `frontend/src/i18n/locales/pt-BR.ts`
  Hecho cuando: `pnpm --filter frontend test src/i18n/keys.test.ts src/i18n/locales/locales.test.ts` y `pnpm --filter frontend typecheck` pasan con las funciones `inviteMember`, `checkInvitation`, `acceptInvitation` y todas las claves `companies.invite*` en los tres idiomas.
  Excepción: los tres archivos de traducción (`es`, `en`, `pt-BR`) deben actualizarse en la misma tarea para mantener la paridad de claves verificada por `keys.test.ts` junto al cliente API tipado.
  Decisiones: Reutilizar el tipo `CompanyRole` en `InvitationAcceptResponse` y mantener todas las claves del modal bajo `companies.invite*` — Motivo: conserva la tipificación estricta con `companies.ts` y evita añadir claves al grupo `validation` antes de conectar el modal — Confianza: [Cierto] — Cómo revertirla: mover las claves de error a `validation` y `serverErrors.ts` si se reutilizan fuera de `companies`.

- [x] T-012 Modal «Invitar miembros», visibilidad exclusiva para dueño y conexión en `/company/members`
  RF: RF-001, RF-002, RF-003, RF-004, RF-005, RF-013 | Depende de: T-011 | Archivos: 5
  Archivos previstos: `frontend/src/companies/InviteMemberModal.tsx`, `frontend/src/companies/CompanyPages.css`, `frontend/src/companies/CompanyMembersTab.tsx`, `frontend/src/companies/CompanyPage.tsx`, `frontend/src/companies/CompanyMembersTab.test.tsx`
  Hecho cuando: `pnpm --filter frontend test src/companies/CompanyMembersTab.test.tsx` pasa (incluido chequeo axe): oculta el botón si el usuario no es `owner`, abre/cierra el modal para `owner`, valida correo vacío/inválido en cliente, muestra errores de servidor bajo el campo (incluido «ya miembro») y cuenta atrás ante `429`, cierra al enviar con éxito y muestra confirmación en pantalla.
  Excepción: el modal visual, sus estilos y su conexión en `CompanyMembersTab`/`CompanyPage` deben ir juntos en la entrega para no dejar un componente visual sin ruta ni acción conectada.
  Decisiones: Reutilizar las clases de caja/cortina de `ConfirmDialog.css` en `InviteMemberModal` y determinar `isOwner` desde `companies` con respaldo en `activeDetail.members` — Motivo: respeta `docs/identidad-visual.md` sin duplicar estilos de diálogo y funciona tanto en navegación normal como en carga directa — Confianza: [Cierto] — Cómo revertirla: extraer CSS propio para el modal o leer `isOwner` únicamente de un campo dedicado del detalle.

- [x] T-013 Almacenamiento de invitación pendiente y claves i18n de resolución en `es`, `en` y `pt-BR`
  RF: RF-009, RF-010, RF-011, RF-012 | Depende de: T-010, T-011 | Archivos: 4
  Archivos previstos: `frontend/src/companies/pendingInvitationStorage.ts`, `frontend/src/i18n/locales/es.ts`, `frontend/src/i18n/locales/en.ts`, `frontend/src/i18n/locales/pt-BR.ts`
  Hecho cuando: `pnpm --filter frontend test src/i18n/keys.test.ts src/i18n/locales/locales.test.ts` y `pnpm --filter frontend typecheck` pasan con `pendingInvitationStorage` (`sessionStorage` + respaldo en memoria) y las claves de resolución, conflicto de correo y enlace inválido en los tres idiomas.
  Excepción: los tres archivos de traducción (`es`, `en`, `pt-BR`) deben actualizarse juntos para cumplir la simetría de claves en `keys.test.ts` junto con el helper de almacenamiento.
  Decisiones: Usar `sessionStorage` con respaldo en memoria en `pendingInvitationStorage` para conservar el token pendiente por pestaña — Motivo: sobrevive al flujo de login, registro y términos sin contaminar otras pestañas ni las URLs — Confianza: [Cierto] — Cómo revertirla: cambiar `window.sessionStorage` por `window.localStorage` en `frontend/src/companies/pendingInvitationStorage.ts`.

- [x] T-014 Pantalla `InvitationPage` conectada en `/companies/invite`
  RF: RF-007, RF-008, RF-009, RF-010, RF-011, RF-012 | Depende de: T-013 | Archivos: 3
  Archivos previstos: `frontend/src/companies/InvitationPage.tsx`, `frontend/src/App.tsx`, `frontend/src/companies/InvitationPage.test.tsx`
  Hecho cuando: `pnpm --filter frontend test src/companies/InvitationPage.test.tsx` pasa (incluido axe): acepta y activa la organización redirigiendo a `/company/description` si el correo coincide (incluida reapertura por quien ya es miembro), muestra conflicto con botón «Cerrar sesión» que conserva el token y va a `/login`, redirige a `/terms` o `/login` conservando el token si faltan términos o sesión (previo `check`), y muestra aviso público con enlace a `/` si falta el token o `check`/`accept` devuelven inválido/caducado.
  Decisiones: Proteger el efecto de resolución de `InvitationPage` con `path === "/companies/invite"` y no re-evaluarlo en navegaciones salientes — Motivo: evita que limpiar el fragmento `#<token>` al navegar a `/login` o `/terms` dispare la limpieza de `pendingInvitationStorage` antes de completar el flujo — Confianza: [Cierto] — Cómo revertirla: eliminar la guarda `if (path !== "/companies/invite") return;` en `frontend/src/companies/InvitationPage.tsx`.

- [x] T-015 Reanudación automática de invitación tras login y en redirección de rutas públicas
  RF: RF-009, RF-010 | Depende de: T-014 | Archivos: 3
  Archivos previstos: `frontend/src/auth/LoginPage.tsx`, `frontend/src/App.tsx`, `frontend/src/App.test.tsx`
  Hecho cuando: `pnpm --filter frontend test src/App.test.tsx` pasa: al iniciar sesión con una invitación pendiente en `pendingInvitationStorage` (directamente, tras cerrar sesión por conflicto o tras completar el registro y pulsar ir a login) redirige a `/companies/invite#<token>` si los términos están aceptados, y `redirectFor` redirige igual si ya hay sesión activa.
  Decisiones: Resolver el destino post-autenticación consultando `readPendingInvitation()` tanto en `LoginPage` como en `redirectFor` de `App` antes del destino habitual — Motivo: cubre de forma uniforme el login directo tras venir de una invitación o tras completar el registro sin añadir parámetros en la URL — Confianza: [Cierto] — Cómo revertirla: eliminar las consultas a `readPendingInvitation()` en `frontend/src/auth/LoginPage.tsx` y `frontend/src/App.tsx`.

- [x] T-016 Reanudación tras aceptar términos y pruebas de flujo en `LoginPage` y `TermsPage`
  RF: RF-010, RF-012 | Depende de: T-015 | Archivos: 3
  Archivos previstos: `frontend/src/auth/TermsPage.tsx`, `frontend/src/auth/LoginPage.test.tsx`, `frontend/src/auth/TermsPage.test.tsx`
  Hecho cuando: `pnpm --filter frontend test src/auth/LoginPage.test.tsx src/auth/TermsPage.test.tsx` y la suite completa `pnpm --filter frontend test`, `typecheck` y `lint` pasan: aceptar términos con invitación pendiente reanuda `/companies/invite#<token>`, y el flujo desde `/companies/invite#<token>` sin sesión → `/login` (y registro) → aceptación termina en `/company/description`.
  Decisiones: Reanudar `/companies/invite#<token>` desde `TermsPage.send()` antes del destino por defecto (`/profile` o `/`) cuando `readPendingInvitation()` devuelve un token — Motivo: permite que cuentas recién creadas o con términos pendientes completen la aceptación legal y entren automáticamente en la organización invitada — Confianza: [Cierto] — Cómo revertirla: restaurar el `navigate(...)` directo en `frontend/src/auth/TermsPage.tsx`.

## Entregas
Rama de integración: feat/invitacion-organizacion (los PR de las entregas van contra ella; ver `AGENTS.md`)

- E-01 Emisión y reemplazo de invitaciones desde dominio y CLI (`company invite`)
  Tareas: T-001, T-002 (`create_invitation`), T-003 (`invite`) | Líneas reales: 478 | Rama: feat/invitacion-organizacion-dominio-cli
  División: al implementarse completa sumaba 823 líneas (> 500); se divide en `E-01` (modelo, migración, creación y CLI `invite`) y `E-01b` (comprobación/aceptación en servicio y CLI `check-invite`/`accept-invite`).
  Excepción: mide 478 líneas (≤ 500) porque la migración autogenerada `0005_company_invitation.py` aporta 100 líneas junto al modelo, el servicio de creación y el subcomando CLI `invite` necesarios para tener corte vertical verificable.
  Resumen: specs/invitacion-organizacion/entregas/E-01-dominio-cli/resumen.md
  Cómo probarlo: ejecutar `python manage.py company invite --company-id <ID> --owner <OWNER_EMAIL> --email <INVITED_EMAIL>` y comprobar el alta y reemplazo de invitaciones pendientes.

- E-01b Comprobación y aceptación de invitaciones desde dominio y CLI (`check-invite` y `accept-invite`)
  Tareas: T-002b, T-003b | Líneas reales: 239 | Rama: feat/invitacion-organizacion-aceptar-cli
  Resumen: specs/invitacion-organizacion/entregas/E-01b-aceptar-cli/resumen.md
  Cómo probarlo: tras `company invite`, comprobar el token con `python manage.py company check-invite --token <TOKEN>`, aceptarlo con `python manage.py company accept-invite --token <TOKEN> --email <INVITED_EMAIL>` y verificar con `python manage.py company show --id <ID>` que figura como `member`.

- E-02 Envío asíncrono de correo de invitación localizado (`es`, `pt-BR`, `en`)
  Tareas: T-004, T-005 | Líneas reales: 266 | Rama: feat/invitacion-organizacion-correo
  Resumen: specs/invitacion-organizacion/entregas/E-02-correo/resumen.md
  Cómo probarlo: ejecutar `python manage.py company invite --company-id <ID> --owner <OWNER_EMAIL> --email <INVITED_EMAIL> --locale es` con el servicio/consola de correo activo y verificar el correo emitido con el nombre de la organización y el enlace `${FRONTEND_BASE_URL}/companies/invite#<TOKEN>`.

- E-03 API dual (`browser/v1` y `app/v1`) de envío de invitaciones y límite por IP
  Tareas: T-006, T-007, T-008 | Líneas reales: 412 | Rama: feat/invitacion-organizacion-api-envio
  Excepción: mide 412 líneas (≤ 500) porque incluye el limitador configurable por IP, los mensajes localizados en 3 idiomas, el serializador y las vistas duales `browser/v1` y `app/v1` con sus pruebas de integración completas.
  Resumen: specs/invitacion-organizacion/entregas/E-03-api-envio/resumen.md
  Cómo probarlo: autenticado como dueño, enviar `POST /api/browser/v1/companies/<ID>/invitations` con `{"email": "<EMAIL>"}` (devuelve `201` neutro); probar con miembro no dueño (`403`), con correo ya miembro (`400`) y superar el límite configurado (`429` con `Retry-After`).

- E-04 API dual de comprobación previa y aceptación de invitaciones
  Tareas: T-009, T-010 | Líneas reales: 383 | Rama: feat/invitacion-organizacion-api-aceptar
  Resumen: specs/invitacion-organizacion/entregas/E-04-api-aceptar/resumen.md
  Cómo probarlo: enviar `POST /api/browser/v1/companies/invitations/check` con `{"token": "<TOKEN>"}` sin sesión (`200` si vigente, `404` si inválido/caducado) y `POST /api/browser/v1/companies/invitations/accept` autenticado con el correo invitado (`200` e incorporación como `member`; `403` con otro correo).

- E-05 Modal «Invitar miembros» para el dueño en `/company/members`
  Tareas: T-011, T-012 | Líneas reales: 487 | Rama: feat/invitacion-organizacion-modal-ui
  Excepción: mide 487 líneas (≤ 500) porque agrupa el cliente API, las traducciones en los 3 idiomas, el modal visual `InviteMemberModal`, su conexión en `/company/members` y sus pruebas con axe para entregar un componente visual expuesto en ruta y verificable en navegador.
  Resumen: specs/invitacion-organizacion/entregas/E-05-modal-ui/resumen.md
  Cómo probarlo: iniciar sesión en la web como dueño de una organización, abrir `/company/members`, pulsar «Invitar miembros», verificar validación de correo en el modal, error ante miembro existente y confirmación al enviar; iniciar sesión como miembro no dueño y verificar que el botón no aparece.

- E-06 Pantalla de resolución de enlaces `/companies/invite`
  Tareas: T-013, T-014 | Líneas estimadas: 360 | Líneas reales: 392 | Rama: feat/invitacion-organizacion-aceptar-ui
  Resumen: specs/invitacion-organizacion/entregas/E-06-aceptar-ui/resumen.md
  Cómo probarlo: abrir `/companies/invite#<TOKEN>` en el navegador autenticado con el correo invitado (aterriza en `/company/description` con la organización activa), autenticado con otro correo (aviso de conflicto y botón de cerrar sesión), sin sesión con token válido (redirige a `/login`) y con token inválido (aviso con enlace a `/`).

- E-07 Reanudación automática tras login, registro y términos
  Tareas: T-015, T-016 | Líneas estimadas: 220 | Líneas reales: 184 | Rama: feat/invitacion-organizacion-reanudacion-ui
  Resumen: specs/invitacion-organizacion/entregas/E-07-reanudacion-ui/resumen.md
  Cómo probarlo: abrir `/companies/invite#<TOKEN>` sin sesión, pulsar «Crear cuenta» desde `/login`, completar el registro habitual e iniciar sesión con la nueva cuenta (aceptando términos si aplica) y verificar que aterriza automáticamente en `/company/description` con la organización activa.

## RF sin tarea
ninguno
