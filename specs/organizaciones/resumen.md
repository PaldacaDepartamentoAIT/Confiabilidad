# Resumen: organizaciones

- **Rama de integración:** `feat/organizaciones`
- **Estado de la verificación:** Validación: cerrada con riesgo residual aceptado (2026-12-28). En `apps/companies/` pasaron 49/49 tests en `pytest`, el CLI `manage.py company` quedó verificado (`P-03`), y en frontend pasaron 971/972 tests en la suite completa (10/10 en ejecución aislada de `CompanyPage.test.tsx`); véase «Riesgos residuales aceptados».

## Qué se hizo

Se implementó el primer ciclo completo de organizaciones (empresas) en backend y frontend:

1. **Modelo, servicio, CLI y API dual (`E-01` a `E-04b`):**
   - Modelo `Company` (nombre obligatorio de 1 a 100 caracteres, duplicados permitidos, `description` opcional en Markdown de hasta 5 000 caracteres) y `CompanyMembership` (rol inicial `owner` único por `(company, user)`).
   - Comandos de gestión (`python manage.py company create|list|show`) para crear, listar y consultar organizaciones desde consola sin depender del frontend.
   - Endpoints duales bajo `/api/browser/v1/companies` (sesión por cookie + CSRF) y `/api/app/v1/companies` (`X-Session-Token`), con listado de membresías del usuario, creación atómica con owner inicial, detalle completo y rechazo `404` para no miembros.
2. **Menú de usuario «Manage organization» (`E-05`, `E-07`, `E-09`):**
   - Submenú en el botón de usuario de `Sidebar` (`Menu` con submenú accesible WAI-ARIA, desplazamiento interno personalizado y acciones fijadas al pie).
   - Lista las organizaciones del usuario con la activa marcada con check, persiste `activeCompanyId` y `activeCompanyName` en `localStorage`, restaura la activa al recargar rutas privadas (`/profile`, `/company/*`, `/companies/new`), descarta IDs inválidos sin error, oculta «View active organization» cuando no hay activa y muestra estado vacío cuando no hay organizaciones.
3. **Creación con editor Markdown dual y confirmación de salida (`E-05b`, `E-06`, `E-08`, `E-08b`, `E-11`, PR #232):**
   - Pantalla `/companies/new` con validación de nombre (1–100) y descripción (≤ 5 000) en `blur` y envío, además de mapeo de errores del servidor.
   - Editor `MarkdownEditor` con modo **Renderizado** en vivo (barra con `Tt`/H1–H4, negrita, cursiva y enlace; historial `Ctrl+Z`/`Ctrl+Y`; listas al escribir `- `, `* `, `1. ` y borrado de viñeta con `Backspace`; pegado de `.md` completo incluidas tablas GFM, citas, bloques de código, separadores `---` y tachado `~~...~~`) y modo **Markdown** de solo lectura (`M` / `R`) con botón de copia.
   - Guardas de navegación en `router.ts` (`navigate`, `popstate` y `beforeunload`) conectadas al modal reutilizable `ConfirmDialog` (cortina semitransparente, caja centrada, entrada `fade-in` y salida `fade-out`) al intentar abandonar `/companies/new` con datos sin confirmar.
4. **Página única de detalle `/company` (`E-05c`, `E-09`, `E-11`, PR #233):**
   - Ruta única sincronizada con la URL (`/company/description`, `/company/roles`, `/company/members`, `/company/settings`), con recarga directa, navegación atrás/adelante, avatar de iniciales, skeletons al cargar y transición suave al cambiar de organización.
   - Renderizado seguro de la descripción Markdown en `/company/description` (`react-markdown` + `remarkGfmLite`, sin HTML crudo ni enlaces inseguros, con soporte de tablas GFM, separadores, listas, código, citas y tachado).
   - Pestaña de miembros con buscador y tabla (más adelantos visuales sin acción según `RF-013`), y pestañas vacías de Roles y Configuración.

## Cómo probarlo

Levanta o actualiza los servicios en el VPS:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d
```

### 1. En el navegador (flujo completo)

1. Inicia sesión y abre el menú de usuario → **«Manage organization»** (si no tienes organizaciones, verás el estado vacío con **«Create organization»** y oculta **«View active organization»**).
2. Entra en **«Create organization»** (`/companies/new`). Escribe un nombre y algo en la descripción, e intenta navegar a `/profile` o cambiar de organización desde el menú: debe aparecer **`ConfirmDialog`** («¿Salir sin guardar?»). Pulsa **«Cancelar»** y comprueba que sigues en `/companies/new` con tus datos.
3. Pega una descripción Markdown que incluya encabezados, `---`, listas, negritas, enlaces y una tabla GFM (`| Módulo | Descripción |` / `| :-- | :-- |`). Alterna entre **M** (Markdown de solo lectura + botón copiar) y **R** (Renderizado).
4. Pulsa **«Crear organización»**. Debes ir a `/company/description` sin diálogo de confirmación, viendo la tabla y el resto de bloques renderizados y la organización marcada como activa.
5. Recorre las pestañas (**Descripción**, **Roles**, **Miembros**, **Configuración**) comprobando que cambia la URL (`/company/description`, `/company/roles`, `/company/members`, `/company/settings`) y que recargar (`F5`) o pulsar atrás/adelante conserva la sección correcta.
6. Crea una segunda organización y cambia entre ambas desde **«Manage organization»**: `/company` debe actualizarse con transición suave y mantenerla tras recargar.

### 2. Desde consola (backend sin frontend)

En el VPS, ejecuta los tests de la app `companies` y prueba el CLI:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend pytest apps/companies
```

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec backend python manage.py company list --email <EMAIL_USUARIO>
```

### 3. Tests, tipos y lint del frontend

```bash
pnpm --filter frontend typecheck
```

```bash
pnpm lint
```

```bash
pnpm --filter frontend test
```

## Marco teórico

- **Corte vertical (*vertical slice*):** dividir una funcionalidad grande en entregas pequeñas que atraviesan de punta a punta las capas necesarias (modelo/API/UI o componente/ruta) para que cada PR se pueda probar realmente en consola o navegador, evitando entregas incompletas por capas horizontales.
- **Renderizado seguro de Markdown y soporte GFM sin HTML crudo:** tanto el editor (`markdownCodec.ts`) como la vista de detalle (`CompanyPage` + `remarkGfmLite.ts`) escapan o descartan HTML literal y restringen los enlaces a `http://`, `https://` y `mailto:`, evitando XSS al pegar documentos externos incluso al añadir tablas GFM, citas o bloques de código.
- **Estado navegable reflejado en la URL:** mantener la pestaña activa sincronizada con la ruta (`/company/description`, `/company/members`, etc.) permite compartir enlaces directos, recargar sin perder la sección y usar los botones atrás/adelante del navegador (`popstate`).
- **Guarda de navegación asíncrona con `<dialog>`:** a diferencia de `window.confirm`, un modal personalizado en React no detiene la ejecución síncronamente; por ello `router.ts` intercepta `navigate`/`popstate`, bloquea temporalmente el cambio, guarda la acción diferida (`beforeCommit`) y solo la ejecuta si el usuario confirma salir (descartándola si cancela).

## Riesgos residuales aceptados

- **Timeout intermitente en `frontend/src/companies/CompanyPage.test.tsx` (origen *Test*, impacto bajo):** el test monolítico `renders Markdown description safely, switches tabs to members, and clears active on 404` encadena ~14 interacciones `userEvent`, menús portales, `unmount()` y un segundo render `404` dentro del timeout por defecto de `5 000 ms`. En la ejecución paralela completa de `pnpm --filter frontend test` superó el límite (`5 813 ms`), dejando sin pase en suite completa las aserciones de `RF-013` (Página de detalle de la organización), `RF-020` (Estado de la página reflejado en la URL) y la limpieza secundaria ante `404` de `RF-005` (Restauración de la organización activa), aunque en ejecución aislada pasó en `1 452 ms` (10/10 en `CompanyPage.test.tsx`). Puede provocar falsos fallos intermitentes en CI mientras no se divida ese test en casos más cortos.
- *(Nota de entorno en la corrida completa de backend `pytest`: `apps/companies/` pasó 49/49; fallaron 2 tests de worker Celery real ajenos a `organizaciones` — `apps/core/tests/test_task_worker.py::test_record_ping_runs_on_real_worker` y `apps/emails/tests/test_worker.py::test_a_queued_notice_is_delivered_by_the_real_worker`.)*
