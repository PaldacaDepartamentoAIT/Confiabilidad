# Plan: invitacion-organizacion
Estado: aprobado

## Módulos

### M-01 Modelo, servicio, tarea y CLI de invitaciones (`backend/apps/companies`)
Responsabilidad: Añadir el modelo de invitaciones pendientes con huella HMAC-SHA256 del token y
caducidad configurable (7 días por defecto); implementar las operaciones de negocio atómicas para
crear/reemplazar una invitación (solo `owner`, rechazando correos que ya sean miembros), comprobar la
vigencia de un token sin revelar el correo ni la existencia de cuenta, y aceptar una invitación
(comprobando coincidencia de correo normalizado, idempotencia cuando el usuario autenticado ya es
miembro tras aceptar ese enlace, y creación de `CompanyMembership` con rol `member`); ampliar el
comando `manage.py company` (`invite`, `check-invite`, `accept-invite`) para verificación desde CLI
(P-03).
RF: RF-001, RF-004, RF-005, RF-006, RF-007, RF-008, RF-009, RF-011

### M-02 Correo de invitación asíncrono (`backend/apps/companies`)
Responsabilidad: Construir y enviar de forma asíncrona (tarea Celery disparada en `transaction.on_commit`
con reintentos ante fallos temporales) el correo de invitación localizado (`es`, `pt-BR`, `en`) con el
nombre de la organización y el enlace `${FRONTEND_BASE_URL}/companies/invite#<token>`, sin incluir el
token en claro en logs ni tocar el catálogo cerrado de `apps/emails`.
RF: RF-005, RF-006

### M-03 API REST y límite de frecuencia (`backend/apps/companies/api`)
Responsabilidad: Exponer los endpoints duales `browser/v1` (con protección CSRF) y `app/v1` (con
`X-Session-Token`) para:
- `POST .../companies/<company_id>/invitations`: exige sesión con términos aceptados y rol `owner`
  (`403` si no es dueño), aplica límite configurable de 60 intentos por hora por IP (`429` con
  `Retry-After`), valida el correo, rechaza si ya es miembro (`400`) y devuelve `201` neutro sin
  revelar si el destinatario tiene cuenta en la plataforma.
- `POST .../companies/invitations/check`: endpoint público que valida un token desde el cuerpo JSON
  y responde `200` si está vigente (sin filtrar correo ni existencia de cuenta) o `404` si no
  existe, caducó, fue sustituido o ya fue consumido.
- `POST .../companies/invitations/accept`: exige sesión (`401` si no hay sesión, `403 terms_required`
  si faltan términos), comprueba coincidencia de correo (`403 invitation_email_mismatch`), resuelve
  de forma idempotente si la invitación ya fue aceptada por ese mismo usuario y sigue siendo miembro
  (`200`), incorpora como `member` si está vigente (`200`), o responde `404` si es inválida/caducada/
  sustituida.
Incluye mensajes de error localizados en `es`, `pt-BR` y `en` (`messages.py`).
RF: RF-001, RF-003, RF-004, RF-005, RF-007, RF-008, RF-009, RF-011, RF-012, RF-013

### M-04 Modal de invitación en la pestaña de miembros (`frontend/src/companies`)
Responsabilidad: Ocultar el botón «Invitar miembros» en `CompanyMembersTab` cuando el usuario activo
no sea `owner` de la organización activa; cuando sea `owner`, abrir un modal accesible (`<dialog>`
siguiendo `docs/identidad-visual.md`) con campo de correo, validación básica en navegador (requerido
y formato de correo), manejo de errores bajo el campo (incluido «ya es miembro») y cuenta atrás ante
`429` por límite de IP, cerrando el modal y mostrando confirmación en la página al enviarse con éxito.
RF: RF-001, RF-002, RF-003, RF-004, RF-005, RF-013

### M-05 Pantalla de resolución del enlace de invitación (`frontend/src/companies`)
Responsabilidad: Añadir la ruta `/companies/invite` (`InvitationPage`) que lee el token del fragmento
(`window.location.hash`) y resuelve la invitación:
- Si no hay token o el enlace es inválido/caducado/sustituido (`404`), muestra de inmediato una
  pantalla pública con el aviso y enlace para volver a `/` (sin pedir login ni registro).
- Si no hay sesión (`401` en `accept`) y `check` confirma validez (`200`), guarda el token pendiente y
  redirige a `/login` (donde está disponible el enlace a `/register`).
- Si hay conflicto de correo (`403 invitation_email_mismatch`), muestra el aviso con botón para cerrar
  sesión; al pulsarlo, conserva el token pendiente, cierra la sesión y redirige a `/login`.
- Si faltan términos (`403 terms_required`), conserva el token pendiente y redirige a `/terms`.
- Si se acepta (`200`, nueva membresía o reapertura idempotente), limpia el token pendiente, refresca
  la lista de empresas, establece la organización invitada como activa y navega a
  `/company/description`.
RF: RF-007, RF-008, RF-009, RF-010, RF-011, RF-012

### M-06 Reanudación tras autenticación, registro y términos (`frontend/src/auth`, `frontend/src/App.tsx`, `frontend/src/i18n`)
Responsabilidad: Crear `pendingInvitationStorage` (`sessionStorage` con respaldo en memoria) y
conectarlo en `LoginPage` (al completar login), `TermsPage` (al aceptar términos), y `App.tsx`
(`redirectFor` cuando un usuario autenticado visita `/login`, `/register`, `/password-reset` o
`/terms` con una invitación pendiente) para retomar `/companies/invite#<token>` sin alterar los
componentes del flujo de registro (`RegisterPage`, `VerifyPage`, `DonePage`), junto con las claves de
traducción en `es`, `pt-BR` y `en`.
RF: RF-009, RF-010, RF-012

## Modelo de datos

Nuevo modelo `CompanyInvitation` en `backend/apps/companies/models.py`:
- `company`: `ForeignKey(Company, on_delete=CASCADE, related_name="invitations")`
- `invited_by`: `ForeignKey(AUTH_USER_MODEL, on_delete=CASCADE, related_name="sent_company_invitations")`
- `email`: `EmailField` (correo normalizado `strip().lower()`, usando plegado `strip().upper().lower()` en comparaciones para equivalencia con `iexact`)
- `role`: `CharField(max_length=10, choices=CompanyMembership.Role.choices, default=CompanyMembership.Role.MEMBER)`
- `token_hash`: `CharField(max_length=64, unique=True)` (huella HMAC-SHA256 del token opaco)
- `locale`: `CharField(max_length=5, default="es")`
- `status`: `CharField(max_length=10, choices=[("pending", ...), ("accepted", ...), ("replaced", ...)], default="pending")`
- `expires_at`: `DateTimeField` (7 días desde la creación, configurable por settings)
- `accepted_at`: `DateTimeField(null=True, blank=True)`
- `accepted_by`: `ForeignKey(AUTH_USER_MODEL, null=True, blank=True, on_delete=SET_NULL, related_name="accepted_company_invitations")`
- `created_at`: `DateTimeField(auto_now_add=True)`
- Restricciones e índices:
  - `UniqueConstraint` condicional sobre `(company, Lower("email"))` con `condition=Q(status="pending")` para garantizar como máximo una invitación pendiente activa por organización y correo.
  - Índice sobre `(company, status)`.

## Decisiones

### D-01 Despacho de correos propio en `companies` sin modificar `apps/emails`
Elegida: Implementar la tarea Celery y plantillas localizadas (`es`, `pt-BR`, `en`) dentro de `apps/companies` usando `EmailMessage` de Django, `DEFAULT_FROM_EMAIL` y `FRONTEND_BASE_URL`, disparada en `transaction.on_commit`.
Descartada: Añadir un nuevo `EmailTemplate.Kind` en `apps/emails` y modificar `rendering.compose` / `allowed_values`.
Motivo: `correo-asincrono-plantillas` define un catálogo cerrado de 7 correos de cuenta y añade automáticamente un bloque de alerta de seguridad ("restablece tu contraseña") a todo correo que no sea de código; además se evita un `sdd-cambio` innecesario sobre otra feature manteniendo el envío asíncrono tras commit y con reintentos.

### D-02 Token opaco en el fragmento `#<token>` y huella HMAC en base de datos
Elegida: Enviar el token aleatorio en el fragmento `${FRONTEND_BASE_URL}/companies/invite#<token>`, guardar en BD solo su huella HMAC-SHA256 (`apps.core.fingerprints`) y enviarlo en el cuerpo JSON de `POST /check` y `POST /accept`.
Descartada: Guardar el token en claro en BD o enviarlo como query param (`?token=...`) en peticiones GET.
Motivo: Evita que el token quede registrado en logs HTTP o cabeceras `Referer` y protege los enlaces pendientes frente a lecturas indebidas de la base de datos.

### D-03 Endpoints separados para validación previa (`check`) y aceptación (`accept`)
Elegida: Exponer `POST .../invitations/check` (público, valida token sin revelar correo ni datos de cuenta) y `POST .../invitations/accept` (autenticado, comprueba términos, coincidencia de correo y membresía, e idempotencia ante reapertura por el mismo miembro).
Descartada: Un único endpoint público que devuelva el correo invitado o cree sesión automática.
Motivo: Permite mostrar de inmediato el aviso de enlace inválido/caducado sin pedir login ni registro (`RF-011`), resuelve el caso de reapertura de enlace por quien ya aceptó (`RF-008`) y evita filtrar cuentas registradas o direcciones de correo a terceros (`RF-005`, `RF-011`).

### D-04 Conservación de invitación pendiente en `sessionStorage` en el cliente
Elegida: Guardar el token pendiente en `sessionStorage` (con respaldo en memoria) mediante `pendingInvitationStorage` hasta que se acepte, resulte inválido o se abandone.
Descartada: Propagar un parámetro en las URLs de `/login`, `/register`, `/register/continue`, `/register/done` y `/terms`.
Motivo: No altera las pantallas ni rutas del flujo de registro existente (`registro-flujo`), sobrevive al recorrido completo de registro + verificación + contraseña + login y al cierre de sesión tras conflicto de correo, y mantiene el token fuera del historial de URLs.

### D-05 Limitación de frecuencia por IP reutilizando el esquema de caché de `throttling`
Elegida: Reutilizar el contador deslizante en caché (60 intentos por hora por IP real `REMOTE_ADDR`, configurable mediante `COMPANY_INVITE_RATE_IP_PER_HOUR`, devolviendo HTTP `429` y `Retry-After`) tras verificar autenticación y términos.
Descartada: Contar antes de comprobar autenticación o fijar un límite por usuario en BD.
Motivo: Cumple exactamente el umbral y ámbito acordados (60/hora por IP configurable), evita que peticiones anónimas agoten la cuota de un dueño detrás de la misma IP y reutiliza la infraestructura de caché y pruebas de `throttling`.

### D-06 Autorización de dueño en servidor y visibilidad en cliente
Elegida: Verificar en backend que `company.owner_id == user.pk` (devolviendo `403` si no es dueño) y ocultar el botón «Invitar miembros» en `CompanyMembersTab` cuando el rol activo del usuario en la organización no sea `owner`.
Descartada: Ocultar solo el botón en frontend o comprobar únicamente `is_member` en el servidor.
Motivo: Garantiza `RF-001` en ambos lados sin exponer un endpoint utilizable por miembros estándar.

## Estrategia de tests

- **Unitarios y de servicio (backend `pytest`)**: Creación y reemplazo de invitaciones, caducidad (7 días), huella HMAC, rechazo para no dueños y para correos ya miembros (incluido el dueño), validación previa pública, aceptación automática, idempotencia de reapertura para quien ya es miembro, conflicto de correo y renderizado de correo localizado (`es`, `pt-BR`, `en`) con enlace en fragmento.
- **Integración API y CLI (backend `pytest`)**: Vistas `browser/v1` (con CSRF) y `app/v1` (con `X-Session-Token`), límite por IP (`429` y `Retry-After`), `terms_required` (`403`), respuesta neutra sin enumeración de cuentas, tarea Celery en `transaction.on_commit` y reintentos, y subcomandos de `manage.py company`.
- **Componentes y flujos de integración (frontend Vitest + Testing Library + a11y)**: Visibilidad de «Invitar miembros» solo para `owner`, apertura/cierre/validación/errores del modal, flujo completo de `InvitationPage` (autenticado coincidente, reapertura por miembro existente, conflicto de correo con cierre de sesión, sin sesión -> login / registro -> reanudación, términos pendientes, enlace inválido/caducado), redirecciones en `LoginPage`, `TermsPage` y `App.tsx`.

## Trazabilidad

| RF | Módulo(s) | Nivel de test |
|---|---|---|
| RF-001 | M-01, M-03, M-04 | Unitario (servicio) + Integración (API, UI) |
| RF-002 | M-04 | Unitario / Integración (UI modal) |
| RF-003 | M-03, M-04 | Integración (API, UI modal) |
| RF-004 | M-01, M-03, M-04 | Unitario (servicio) + Integración (API, UI modal) |
| RF-005 | M-01, M-02, M-03, M-04 | Unitario (servicio, correo) + Integración (API, Celery, UI) |
| RF-006 | M-01, M-02 | Unitario (servicio) + Integración (API, Celery) |
| RF-007 | M-01, M-03, M-05 | Unitario (servicio) + Integración (API, UI flujo) |
| RF-008 | M-01, M-03, M-05 | Unitario (servicio) + Integración (API, UI flujo) |
| RF-009 | M-01, M-03, M-05, M-06 | Unitario (servicio) + Integración (API, UI flujo) |
| RF-010 | M-05, M-06 | Integración (UI flujo login, registro y reanudación) |
| RF-011 | M-01, M-03, M-05 | Unitario (servicio) + Integración (API, UI flujo) |
| RF-012 | M-03, M-05, M-06 | Integración (API, UI flujo términos) |
| RF-013 | M-03, M-04 | Unitario / Integración (API throttling, UI cuenta atrás) |

## RF sin cobertura
Ninguno.
