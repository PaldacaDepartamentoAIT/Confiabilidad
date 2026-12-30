# E-05 Modal «Invitar miembros» para el dueño en `/company/members`

Rama: `feat/invitacion-organizacion-modal-ui` → `feat/invitacion-organizacion`
PR: pendiente

## Qué se hizo

- Funciones tipadas `inviteMember`, `checkInvitation` y `acceptInvitation` en `api/companies.ts` y
  traducciones del modal y errores en `es`, `en` y `pt-BR`.
- Nuevo componente `InviteMemberModal` (`<dialog>` accesible siguiendo `docs/identidad-visual.md`)
  con validación de correo en navegador, error de servidor bajo el campo (`already_member`),
  cuenta atrás ante límite por IP (`429`), cierre por Cancelar/Cerrar/Escape/cortina y aviso de
  confirmación tras enviar.
- Conexión en `CompanyMembersTab` y `CompanyPage` mostrando «Invitar miembros» únicamente al dueño
  de la organización activa (oculto para otros roles).

## Tareas

| ID | Título | Commit |
|----|--------|--------|
| T-011 | Cliente API de invitaciones y claves i18n del modal en `es`, `en` y `pt-BR` | `f0aaa030` |
| T-012 | Modal «Invitar miembros», visibilidad exclusiva para dueño y conexión en `/company/members` | `15167ef2` |

## Cómo ejecutarlo y probarlo

Levanta los servicios incluido `frontend` (si ya estaban corriendo, reinicia `backend` y `worker`):

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d
```

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml restart backend worker
```

Abre la aplicación web en tu navegador, inicia sesión como dueño de una organización y entra en
`/company/members`:

1. Verifica que aparece el botón **Invitar miembros** y púlsalo: se abre el modal con el campo de
   correo electrónico.
2. Intenta enviar el formulario vacío o con un texto sin `@`: aparece el error debajo del campo sin
   cerrar el modal ni llamar al servidor.
3. Escribe el correo de un miembro actual (por ejemplo, el tuyo propio) y envía: aparece el error de
   que esa persona ya pertenece a la organización.
4. Escribe un correo válido externo y pulsa **Enviar invitación**: el modal se cierra y se muestra
   el aviso de confirmación; en los logs de `worker` verás el envío del correo con el enlace
   `/companies/invite#<TOKEN>`.
5. Inicia sesión con una cuenta que tenga rol `member` en una organización y entra en
   `/company/members`: el botón **Invitar miembros** permanece oculto.

Tests automatizados y comprobaciones estáticas:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec frontend pnpm --filter frontend test
```

## Líneas

487 (código y tests, sin `specs/` ni `.md`; excepción ≤ 500 por agrupar el cliente API, las
traducciones en 3 idiomas y el modal visual ya conectado en `/company/members` con sus pruebas).
