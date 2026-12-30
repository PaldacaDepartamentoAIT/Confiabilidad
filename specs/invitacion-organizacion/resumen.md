# Resumen: invitacion-organizacion

- **Rama de integración:** `feat/invitacion-organizacion`
- **Estado de la verificación:** Validación: CUMPLIDA (2026-12-30). Todos los requisitos (`RF-001` a `RF-013`) y criterios de finalización quedaron verificados sobre la rama de integración con todas las entregas fusionadas.

## Qué se hizo

Se implementó el flujo completo de invitación de nuevos miembros por correo electrónico a una organización existente en backend y frontend. Cada entrega cuenta con su detalle en [`entregas/`](entregas/).

1. **Modelo, servicios de dominio y CLI (`E-01`, `E-01b`, PR `#236`, `#237`):**
   - Modelo `CompanyInvitation` (`backend/apps/companies/models.py`, migración `0005_company_invitation`) con rol `member`, estados `pending`, `accepted` y `replaced`, vigencia configurable de 7 días por defecto (`COMPANY_INVITATION_EXPIRY_DAYS`), huella HMAC-SHA256 del token (`token_hash`) sin persistir tokens en claro y restricción única condicional de invitación pendiente por `(company, Lower(email))`.
   - Servicios atómicos en `backend/apps/companies/invitations.py`: `create_invitation` (solo para `owner`, rechaza correos ya miembros incluido el dueño y reemplaza pendientes previas), `check_invitation` (valida vigencia sin revelar correo ni cuenta) y `accept_invitation` (normaliza correo, rechaza conflicto de correo o enlaces inválidos/caducados/sustituidos e incorpora con idempotencia al reabrir un enlace ya aceptado por el mismo miembro).
   - Subcomandos CLI `invite`, `check-invite` y `accept-invite` en `manage.py company` para verificar el ciclo completo desde consola (`P-03`).

2. **Correo asíncrono localizado (`E-02`, PR `#238`):**
   - Plantillas en `es`, `pt-BR` y `en` (`backend/apps/companies/invitation_emails.py`) con el nombre de la organización y el enlace personal `${FRONTEND_BASE_URL}/companies/invite#<token>`.
   - Tarea Celery `apps.companies.tasks.send_invitation_email` disparada tras `transaction.on_commit` con reintentos ante fallos temporales, verificación de vigencia previa al envío y sin registrar nunca el token en claro en logs.

3. **API dual y limitación por IP (`E-03`, `E-04`, PR `#240`, `#241`):**
   - Limitador deslizante por IP (`COMPANY_INVITE_RATE_IP_PER_HOUR`, 60 por defecto) en `backend/apps/companies/throttling.py` con devolución de `retry_after` y cabecera `Retry-After`.
   - Endpoints duales `POST /api/{browser,app}/v1/companies/<company_id>/invitations` (cookie + CSRF en `browser/v1`, `X-Session-Token` en `app/v1`): exigen sesión y términos aceptados, restringen al dueño (`403 company_owner_required`), rechazan miembros existentes (`400 already_member`) y responden `201` neutro sin revelar si el correo tiene cuenta registrada.
   - Endpoints duales `POST /api/{browser,app}/v1/companies/invitations/check` (público, `200 {"valid": true}` o `404 invitation_invalid`) y `POST /api/{browser,app}/v1/companies/invitations/accept` (incorporación como `member`, `403 invitation_email_mismatch` ante conflicto y `403 terms_required` si faltan términos).

4. **Modal de invitación y pantalla de resolución con reanudación (`E-05`, `E-06`, `E-07`, PR `#242`, `#243`, `#244`):**
   - Botón **Invitar miembros** en `/company/members` visible solo para el dueño y modal accesible `InviteMemberModal` con validación cliente/servidor, error por miembro existente bajo el campo, cuenta atrás ante `429` y aviso de confirmación al enviar.
   - Almacenamiento por pestaña `pendingInvitationStorage` (`sessionStorage` con respaldo en memoria) y ruta `/companies/invite` (`InvitationPage`): acepta automáticamente si el correo coincide y lleva a `/company/description` activando la organización; muestra aviso con **Cerrar sesión** si hay conflicto de correo (conservando el token para la cuenta correcta); comprueba `check` antes de redirigir sin sesión a `/login` (con enlace a `/register`) o `/terms`, y muestra aviso público con vuelta a `/` ante enlaces inválidos, caducados o sustituidos.
   - Reanudación automática en `LoginPage`, `TermsPage` y `App.redirectFor` hasta aterrizar en `/company/description`.

### Entregas

| Entrega | Rama | PR |
|---|---|---|
| E-01 Emisión y reemplazo de invitaciones desde dominio y CLI | `feat/invitacion-organizacion-dominio-cli` | `#236` |
| E-01b Comprobación y aceptación desde dominio y CLI | `feat/invitacion-organizacion-aceptar-cli` | `#237` |
| E-02 Envío asíncrono de correo localizado (`es`, `pt-BR`, `en`) | `feat/invitacion-organizacion-correo` | `#238` |
| E-03 API dual de envío de invitaciones y límite por IP | `feat/invitacion-organizacion-api-envio` | `#240` |
| E-04 API dual de comprobación previa y aceptación | `feat/invitacion-organizacion-api-aceptar` | `#241` |
| E-05 Modal «Invitar miembros» para el dueño en `/company/members` | `feat/invitacion-organizacion-modal-ui` | `#242` |
| E-06 Pantalla de resolución de enlaces `/companies/invite` | `feat/invitacion-organizacion-aceptar-ui` | `#243` |
| E-07 Reanudación automática tras login, registro y términos | `feat/invitacion-organizacion-reanudacion-ui` | `#244` |

## Cómo probarlo

Levanta los servicios en el VPS (fuera del VPS omite `-f docker/docker-compose.remote.yml`):

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d
```

Deberías ver los contenedores `db`, `redis`, `backend`, `worker`, `beat` y `frontend` iniciados.

### 1. En el navegador (flujo completo)

1. Inicia sesión como dueño de una organización y entra en `/company/members`. Verás el botón **Invitar miembros** (si entras con un usuario con rol `member`, ese botón permanece oculto).
2. Pulsa **Invitar miembros**, prueba enviar el modal vacío o con un correo sin `@` (verás el error junto al campo sin cerrarse el modal) y prueba el correo de un miembro actual (verás el rechazo indicando que ya pertenece a la organización).
3. Envía un correo válido externo. El modal se cerrará mostrando la confirmación y el worker encolará el correo saliente con el enlace `/companies/invite#<TOKEN>`.
4. Consulta los logs recientes de `worker` para obtener el `<TOKEN>` emitido:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml logs --tail 40 worker
```

Deberías ver el correo enviado con el nombre de la organización y la ruta `/companies/invite#<TOKEN>`.

5. Abre `/companies/invite#<TOKEN>` sin sesión iniciada:
   - Con un `<TOKEN>` inválido o inventado verás de inmediato el aviso de enlace no válido con botón para volver al inicio, sin pedir inicio de sesión.
   - Con el `<TOKEN>` válido serás dirigido a `/login` (con acceso visible a crear cuenta). Inicia sesión con la cuenta invitada (o regístrate y acepta los términos si están pendientes) y comprobarás que aterrizas automáticamente en `/company/description` con la organización invitada activa.
6. Abre `/companies/invite#<TOKEN>` con una sesión de otro correo antes de aceptarlo: verás el aviso de conflicto de correo con el botón **Cerrar sesión**; al pulsarlo e iniciar sesión con el correo invitado se reanudará automáticamente la aceptación hasta `/company/description`.

### 2. Desde consola (CLI de Django sin frontend)

Obtén el identificador `<COMPANY_ID>` de una organización cuyo dueño sea `<OWNER_EMAIL>` creando o listando organizaciones (`<INVITED_EMAIL>` es el correo invitado):

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend python manage.py company list --email <OWNER_EMAIL>
```

Deberías ver la lista de organizaciones con su `id=<COMPANY_ID>`.

Emite una invitación indicando el idioma del correo:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend python manage.py company invite --company-id <COMPANY_ID> --owner <OWNER_EMAIL> --email <INVITED_EMAIL> --locale es
```

Deberías ver `id=<INVITE_ID> company_id=<COMPANY_ID> email=<INVITED_EMAIL> token=<TOKEN>`.

Comprueba la vigencia del `<TOKEN>` obtenido en el paso anterior y acéptalo para una cuenta activa `<INVITED_EMAIL>`:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend python manage.py company check-invite --token <TOKEN>
```

Deberías ver `valid=true company_id=<COMPANY_ID>`.

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend python manage.py company accept-invite --token <TOKEN> --email <INVITED_EMAIL>
```

Deberías ver `company_id=<COMPANY_ID> role=member already_member=false` (y `already_member=true` al repetirlo con el mismo usuario).

Verifica los miembros de la organización:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend python manage.py company show --id <COMPANY_ID>
```

Deberías ver a `<INVITED_EMAIL>` listado con `role=member`.

### 3. Tests automatizados

Ejecuta los tests de `companies` en backend:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend pytest apps/companies
```

Deberías ver pasar los 120 tests sin errores.

Ejecuta los tests de frontend de la feature:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec frontend pnpm --filter frontend exec vitest run src/auth/TermsPage.test.tsx src/auth/LoginPage.test.tsx src/companies/CompanyMembersTab.test.tsx src/companies/InvitationPage.test.tsx src/App.test.tsx
```

Deberías ver pasar los 5 archivos (78 tests).

## Marco teórico

- **Huella HMAC-SHA256 de tokens y fragmento `#<token>` en la URL:** guardar solo el resumen criptográfico (`token_hash`) en base de datos en lugar del token en claro impide que una lectura de la base de datos o de los logs permita secuestrar invitaciones pendientes. Transportar el token en el fragmento (`#...`) de la URL evita además que viaje al servidor HTTP en las cabeceras `Referer` o en los registros de acceso web.
- **Neutralidad frente a enumeración de cuentas:** responder siempre con el mismo mensaje neutro al invitar (`201`) y devolver solo `{"valid": true}` o `404` en la comprobación pública previa impide que un atacante use el formulario de invitación o un enlace caducado para averiguar qué direcciones de correo están registradas en la plataforma.
- **Comprobación previa del enlace antes de pedir acceso (`check` previo a `/login`):** validar la vigencia de la invitación antes de redirigir a iniciar sesión o registrarse evita que una persona complete un registro completo para descubrir al final que su enlace estaba caducado o sustituido.
- **Estado pendiente aislado por pestaña (`sessionStorage`):** conservar el token en `sessionStorage` en lugar de `localStorage` o parámetros de consulta mantiene el flujo de reanudación (tras cerrar sesión por conflicto, registrarse o aceptar términos) limitado a la pestaña donde se abrió el enlace, sin interferir con otras pestañas abiertas ni exponer el token en la barra de direcciones.
