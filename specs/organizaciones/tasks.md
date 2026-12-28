# Tareas: organizaciones
Estado: aprobado

- [x] T-001 Modelo `Company` a 100 caracteres y `CompanyMembership` con migración de datos
  RF: RF-008, RF-010, RF-012 | Depende de: — | Archivos: 3
  Archivos previstos: `apps/companies/models.py`, `apps/companies/migrations/0002_company_membership.py`, `apps/companies/tests/test_models.py`
  Hecho cuando: `pytest apps/companies/tests/test_models.py` pasa (nombre strip/vacío/máx. 100, duplicados permitidos, membresía owner única por `(company, user)`, migración que crea membresías owner en empresas previas) y `pytest apps/companies` sigue en verde.

- [x] T-002 Servicios de creación, listado, detalle y membresía
  RF: RF-005, RF-012, RF-013 | Depende de: T-001 | Archivos: 2
  Archivos previstos: `apps/companies/services.py`, `apps/companies/tests/test_services.py`
  Hecho cuando: `pytest apps/companies/tests/test_services.py` pasa: `create_company` crea empresa + membresía owner en una transacción, `list_companies` devuelve solo las del usuario ordenadas por nombre, `get_company_detail` incluye propiedades y miembros (owner primero) y devuelve `None` para no miembros, `is_member` valida el vínculo.

- [x] T-003 CLI `company` create/list/show sobre el servicio (create/list en E-01; show en E-01b)
  RF: RF-008, RF-012, RF-013 | Depende de: T-002 | Archivos: 2
  Archivos previstos: `apps/companies/management/commands/company.py`, `apps/companies/tests/test_company_cli.py`
  Hecho cuando: `python manage.py company create --email <email> --name "Planta Norte"` crea la empresa con su membresía owner y `python manage.py company show --id <id>` imprime nombre y miembros; `pytest apps/companies` en verde (incluida la regresión de `test_companies.py`).

- [x] T-004 `CompanyProperty` con validación por tipo y creación con propiedades
  RF: RF-009, RF-011 | Depende de: T-002 | Archivos: 4
  Archivos previstos: `apps/companies/models.py`, `apps/companies/migrations/0003_company_property.py`, `apps/companies/services.py`, `apps/companies/tests/test_properties.py`
  Hecho cuando: `pytest apps/companies/tests/test_properties.py` pasa la matriz de validación (texto/correo ≤ 500, entero de 32 bits sin booleanos, decimal finito, correo válido, URL absoluta http/https incluido rechazo de `javascript:`, nombre de propiedad vacío o duplicado) y la creación con una propiedad inválida no persiste nada.
  Excepción: la migración generada acompaña al modelo y al servicio que la consumen; separarla dejaría el esquema sin sincronizar dentro de la misma tarea.

- [x] T-005 CLI `company` con `--property` y `show` con propiedades
  RF: RF-009, RF-011, RF-013 | Depende de: T-004 | Archivos: 2
  Archivos previstos: `apps/companies/management/commands/company.py`, `apps/companies/tests/test_company_cli.py`
  Hecho cuando: `python manage.py company create --email <email> --name "Planta Sur" --property "ubicacion:string:Valencia" --property "empleados:int:25"` crea la empresa con dos propiedades y `python manage.py company show --id <id>` las imprime con su tipo y valor; un valor inválido devuelve `CommandError` sin crear nada.

- [x] T-006 API dual de lista y creación de organizaciones (lista y creación por nombre en E-03; propiedades en E-03b)
  RF: RF-002, RF-003, RF-008, RF-010, RF-011, RF-012 | Depende de: T-004 | Archivos: 6
  Archivos previstos: `apps/companies/api/views.py`, `apps/companies/api/serializers.py`, `apps/companies/api/urls.py`, `apps/companies/api/messages.py`, `config/urls.py`, `apps/companies/tests/test_companies_api.py`
  Hecho cuando: `pytest apps/companies/tests/test_companies_api.py` pasa en `browser/v1` (cookie + CSRF) y `app/v1` (`X-Session-Token`): `GET companies` devuelve solo las del usuario, `POST companies` con nombre y propiedades devuelve 201 con el detalle, errores 400 por campo (`name`, `properties.<índice>.<campo>`) con códigos en `es`/`pt-BR`/`en`, 401 sin sesión y 403 `terms_required`.
  Excepción: andamiaje inicial de la API de la app (vistas, serializers, urls, catálogo de mensajes y registro en `config/urls.py`); dividirlo dejaría endpoints sin registrar o sin catálogo de errores.

- [x] T-007 API dual de detalle de organización
  RF: RF-005, RF-013 | Depende de: T-006 | Archivos: 3
  Archivos previstos: `apps/companies/api/views.py`, `apps/companies/api/urls.py`, `apps/companies/tests/test_companies_api.py`
  Hecho cuando: `GET /api/browser/v1/companies/{id}` devuelve nombre, propiedades y miembros con rol, y `404` para no miembros o ids inexistentes (igual en `app/v1`); `pytest apps/companies` en verde.

- [x] T-008 Cliente API, almacenamiento de activa y `CompaniesProvider`
  RF: RF-004, RF-005, RF-007, RF-012 | Depende de: T-017 | Archivos: 4
  Archivos previstos: `frontend/src/api/companies.ts`, `frontend/src/companies/activeCompanyStorage.ts`, `frontend/src/companies/CompaniesProvider.tsx`, `frontend/src/companies/CompaniesProvider.test.tsx`
  Hecho cuando: `pnpm --filter frontend test` pasa los tests del provider: carga la lista con sesión, restaura el id de `localStorage`, lo descarta sin error si no está entre las membresías, `activate` solo persiste al cambiar y `created` inserta y activa la nueva (con `description`).
  Excepción: cliente, almacenamiento y contexto forman el andamiaje mínimo del estado de activa y se verifican juntos en un mismo test de provider.

- [x] T-009 Textos i18n de la feature en `es`, `en` y `pt-BR`
  RF: apoyo transversal (textos de RF-001 a RF-019) | Depende de: — | Archivos: 3
  Archivos previstos: `frontend/src/i18n/locales/es.ts`, `frontend/src/i18n/locales/en.ts`, `frontend/src/i18n/locales/pt-BR.ts`
  Hecho cuando: `pnpm --filter frontend test` pasa (incluidos `keys.test.ts` y `locales.test.ts` con las claves `companies.*` de menú, creación, editor Markdown M/R, detalle, validaciones y confirmación en los tres idiomas).

- [x] T-010 Página de creación con nombre y descripción (sin editor dual aún)
  RF: RF-008, RF-010, RF-012, RF-017, RF-019 | Depende de: T-008, T-009 | Archivos: 3
  Archivos previstos: `frontend/src/companies/CreateCompanyPage.tsx`, `frontend/src/companies/CompanyPages.css`, `frontend/src/companies/CreateCompanyPage.test.tsx`
  Hecho cuando: `pnpm --filter frontend test` pasa: valida nombre (1–100) y descripción (≤ 5 000) en blur y al enviar, mapea errores de servidor (`name`, `description`) y al éxito llama a `created()` y navega a `/company`; `pnpm --filter frontend typecheck` y `pnpm lint` sin errores.

- [x] T-011 Página de detalle de la organización activa y rutas privadas
  RF: RF-012, RF-013, RF-014, RF-015, RF-017 | Depende de: T-010 | Archivos: 3
  Archivos previstos: `frontend/src/companies/CompanyPage.tsx`, `frontend/src/App.tsx`, `frontend/src/companies/CompanyPage.test.tsx`
  Hecho cuando: `/companies/new` y `/company` funcionan dentro de `AppLayout`; `/company` muestra nombre, avatar de iniciales, descripción renderizada desde Markdown con `react-markdown` (sin HTML crudo, enlaces seguros) y miembros con rol de la activa, estado vacío con acción de crear si no hay activa y descarte de la activa ante 404; `pnpm --filter frontend test` y `App.test.tsx` en verde.

- [x] T-012 Editor `MarkdownEditor` dual (Renderizado ↔ Markdown) en la creación
  RF: RF-017, RF-018, RF-019 | Depende de: T-011 | Archivos: 5
  Archivos previstos: `frontend/src/components/MarkdownEditor.tsx`, `frontend/src/components/markdownCodec.ts`, `frontend/src/components/MarkdownEditor.css`, `frontend/src/components/MarkdownEditor.test.tsx`, `frontend/src/companies/CreateCompanyPage.tsx`
  Hecho cuando: `pnpm --filter frontend test` pasa: barra con 4 niveles de título (`H1`–`H4`), negrita, cursiva, lista y vínculo; botón `M` pasa a modo Markdown (`.md` plano) y botón `R` vuelve a modo Renderizado (renderiza en vivo); pegar `.md` funciona en ambos modos; validación ≤ 5 000 y chequeo axe; al crear con Markdown, `/company` lo renderiza.
  Excepción: el editor reutilizable (componente, códec, estilos, tests) y su conexión en `CreateCompanyPage` forman un único bloque verificable en navegador.

- [x] T-013 Submenú opcional en el componente `Menu`
  RF: RF-001 | Depende de: — | Archivos: 3
  Archivos previstos: `frontend/src/components/menu/Menu.tsx`, `frontend/src/components/menu/Menu.css`, `frontend/src/components/menu/Menu.test.tsx`
  Hecho cuando: `pnpm --filter frontend test` pasa los tests de submenú (flecha derecha abre, izquierda cierra, Escape cierra todo, `aria-haspopup`/`aria-expanded`) y sigue en verde la suite previa de `Menu` (idioma, usuario) incluido axe.

- [x] T-014 «Manage organization» en el menú de usuario con lista, activación y acciones
  RF: RF-001, RF-002, RF-003, RF-004, RF-006, RF-007 | Depende de: T-008, T-013 | Archivos: 4
  Archivos previstos: `frontend/src/companies/OrganizationsUserMenu.tsx`, `frontend/src/auth/privateNav.tsx`, `frontend/src/layouts/Sidebar.tsx`, `frontend/src/companies/OrganizationsUserMenu.test.tsx`
  Hecho cuando: `pnpm --filter frontend test` pasa: submenú con las organizaciones y la activa destacada, «View active organization» oculta sin activa, estado vacío con «Create organization», seleccionar una organización navega a `/company` y la activa si es distinta, y las acciones navegan a `/companies/new` y `/company`; chequeo axe.
  Excepción: integración del submenú en el botón de usuario (componente nuevo, configuración compartida `privateNav` y renderizado en `Sidebar`); separarlos dejaría el menú desconectado.

- [x] T-015 Guardas de navegación en el router
  RF: RF-016 | Depende de: — | Archivos: 2
  Archivos previstos: `frontend/src/routing/router.ts`, `frontend/src/routing/router.test.ts`
  Hecho cuando: `pnpm --filter frontend test` pasa: una guarda registrada puede bloquear `navigate` y `popstate` (pidiendo confirmación) y, al no haber guardas, la navegación sigue igual.

- [x] T-016 Confirmación al abandonar la creación con datos sin confirmar
  RF: RF-016 | Depende de: T-012, T-015 | Archivos: 3
  Archivos previstos: `frontend/src/companies/useUnsavedChangesGuard.ts`, `frontend/src/companies/CreateCompanyPage.tsx`, `frontend/src/companies/CreateCompanyPage.test.tsx`
  Hecho cuando: `pnpm --filter frontend test` pasa: con datos sin confirmar se pide confirmación al navegar, al cambiar de organización desde el menú (vía guarda de `navigate`) y en `beforeunload`; sin datos o tras crear con éxito no se pide.

- [x] T-017 Sustituir `CompanyProperty` por `Company.description` en dominio, CLI y API dual
  RF: RF-012, RF-013, RF-017, RF-019 | Depende de: T-007 | Archivos: 10
  Archivos previstos: `apps/companies/models.py`, `apps/companies/migrations/0004_company_description_remove_property.py`, `apps/companies/services.py`, `apps/companies/management/commands/company.py`, `apps/companies/api/messages.py`, `apps/companies/api/serializers.py`, `apps/companies/api/views.py`, `apps/companies/tests/test_companies_api.py`, `apps/companies/tests/test_company_cli.py`, `apps/companies/tests/test_models.py`
  Hecho cuando: `pytest apps/companies` pasa: `Company.description` opcional ≤ 5 000 caracteres, `CompanyProperty` eliminada, `company create --description` y `company show` funcionan, y `POST`/`GET /api/{browser,app}/v1/companies` aceptan y devuelven `description` rechazando > 5 000 con `description_too_long` y `properties` con `unknown_field`.
  Excepción: cambio transversal acotado a la app `companies` para retirar el modelo anterior y alinear servicio, CLI, API y tests en una sola entrega coherente (`E-04b`).

- [x] T-018 Corrección: cargar sesión en rutas privadas de `App` para inicializar `CompaniesProvider` al recargar
  Tipo: corrección | Origen: validación de RF-002 y RF-005
  RF: RF-002, RF-005 | Depende de: — | Archivos: 2
  Archivos previstos: `frontend/src/App.tsx`, `frontend/src/App.test.tsx`
  Causa: Al recargar `/profile`, `/company/*` o `/companies/new`, `session` en `App.tsx` permanece `undefined` y `hasCompanySession` queda en `false`, impidiendo que `CompaniesProvider` cargue las organizaciones y valide/descarte `activeCompanyId` en `localStorage`.
  Hecho cuando: Al montar `App` directamente en `/profile`, `/company/description` o `/companies/new` con sesión válida, `CompaniesProvider` consulta `GET companies`, el submenú lista las organizaciones, un `activeCompanyId` válido se restaura y uno inválido se descarta sin error; los tests nuevos en `App.test.tsx` pasan y la suite completa sigue en verde.
  Decisiones: Validar que la respuesta `ok` de `getSession` incluya `user` y `terms_status` cadena antes de fijar `session` — Motivo: evita que respuestas no conformes (o stubs parciales) disparen redirecciones erróneas en `CompanyShell` — Confianza: [Cierto] — Cómo revertirla: usar `r.data` directo cuando `r.kind === "ok"` en `frontend/src/App.tsx`.

- [x] T-019 Corrección: limpiar la acción de navegación bloqueada al cancelar el diálogo de cambios sin guardar y probar el cambio de organización
  Tipo: corrección | Origen: validación de RF-016
  RF: RF-016 | Depende de: — | Archivos: 3
  Archivos previstos: `frontend/src/routing/router.ts`, `frontend/src/companies/useUnsavedChangesGuard.ts`, `frontend/src/companies/CreateCompanyPage.test.tsx`
  Causa: `router.ts` conserva `blockedAction` tras cancelar en `useUnsavedChangesGuard.ts`, de modo que una navegación posterior a `/company` (p. ej. al terminar de crear la empresa) ejecuta el `activate(...)` cancelado; además faltan tests de cambio de organización con datos sin confirmar en nombre y en descripción.
  Hecho cuando: Cancelar un cambio de organización desde `/companies/new` descarta `blockedAction` (crear luego una empresa mantiene activa la recién creada), confirmar el cambio activa la elegida y navega a `/company`, y tener datos solo en descripción también solicita confirmación; `CreateCompanyPage.test.tsx` y la suite completa pasan en verde.

- [x] T-020 Corrección: añadir el botón de listas en la barra de `MarkdownEditor` y pruebas de listas, H1–H4 y pegado `.md` — DESCARTADA
  Tipo: corrección | Origen: validación de RF-018
  RF: RF-018 | Depende de: — | Archivos: 2
  Estado: Descartada por decisión del usuario (2026-12-28): no añadir botón de listas en la barra de herramientas; las listas y el pegado `.md` (incluidas tablas GFM, citas, código y separadores) quedan cubiertos en `MarkdownEditor` y `CompanyPage` mediante `fix/markdown-tablas-render` y `fix/markdown-tablas-detalle`.

- [x] T-021 Corrección: añadir pruebas de recarga directa y navegación atrás/adelante en las rutas de secciones de `/company`
  Tipo: corrección | Origen: validación de RF-020
  RF: RF-020 | Depende de: T-018 | Archivos: 2
  Archivos previstos: `frontend/src/companies/CompanyPage.test.tsx`, `frontend/src/App.test.tsx`
  Causa: No hay pruebas que verifiquen abrir/recargar directamente `/company/description`, `/company/roles`, `/company/members` y `/company/settings` ni cambiar de sección con `popstate` (atrás/adelante).
  Hecho cuando: `CompanyPage.test.tsx` y `App.test.tsx` verifican el renderizado inicial directo en las 4 rutas `/company/*` y el cambio de pestaña activa al disparar `popstate` (atrás/adelante), y la suite completa pasa en verde.

- [x] T-022 Corrección: completar pruebas del submenú de organizaciones para «View active organization», clic en la activa y «Create organization»
  Tipo: corrección | Origen: validación de RF-002, RF-004 y RF-006
  RF: RF-002, RF-004, RF-006 | Depende de: — | Archivos: 1
  Archivos previstos: `frontend/src/companies/OrganizationsUserMenu.test.tsx`
  Causa: `OrganizationsUserMenu.test.tsx` nunca hace clic en «View active organization», nunca pulsa la organización ya activa desde otra página para verificar que navega sin reescribir `localStorage`, y no comprueba que «Create organization» esté visible cuando el usuario ya tiene organizaciones.
  Hecho cuando: `OrganizationsUserMenu.test.tsx` verifica las tres acciones con aserciones explícitas sobre `window.location.pathname` y `localStorage`, y la suite completa pasa en verde.

- [x] T-023 Corrección: añadir pruebas de ruta única de detalle sin rutas por identificador y actualización al cambiar activa
  Tipo: corrección | Origen: validación de RF-015
  RF: RF-015 | Depende de: T-018 | Archivos: 2
  Archivos previstos: `frontend/src/App.test.tsx`, `frontend/src/companies/CompanyPage.test.tsx`
  Causa: Ningún test comprueba que rutas con ID de organización (`/companies/5`, `/company/5`) no abren una página de detalle propia ni que cambiar de organización activa actualiza la única página `/company`.
  Hecho cuando: `App.test.tsx` verifica que `/companies/5` y `/company/5` no renderizan detalle por organización, `CompanyPage.test.tsx` verifica que al cambiar `activeId` la misma vista `/company` muestra la nueva organización activa, y la suite completa pasa en verde.

- [x] T-024 Corrección: retirar controles sin acción en la pestaña de miembros (`CompanyMembersTab`) — DESCARTADA
  Tipo: corrección | Origen: revisión de alcance en validación de RF-013
  RF: RF-013 | Depende de: — | Archivos: 2
  Estado: Descartada por decisión del usuario (2026-12-23): los controles de invitar miembros, selección de filas y menú de acciones se conservan como adelantos visuales sin acción según la actualización de `RF-013` en `spec.md`.

- [x] T-025 Corrección: soportar listas ordenadas (`1. `) al escribir en modo Renderizado y completar pruebas de `MarkdownEditor`
  Tipo: corrección | Origen: validación de RF-018
  RF: RF-018 | Depende de: — | Archivos: 2
  Archivos previstos: `frontend/src/components/MarkdownEditor.tsx`, `frontend/src/components/MarkdownEditor.test.tsx`
  Causa: `applyLiveMarkdown` en `MarkdownEditor.tsx:475` solo detecta `- ` y `* `, no `1. `; además `MarkdownEditor.test.tsx` no verifica H1/H4, escritura en vivo de `- `, `* ` y `1. `, ni el texto visible `"M"`/`"R"`.
  Hecho cuando: escribir `1. ` en modo Renderizado crea `<ol><li>` (sin botón de listas en la barra), `MarkdownEditor.test.tsx` verifica H1–H4, escritura en vivo de `- `, `* ` y `1. `, y los botones visibles `"M"`/`"R"`, y la suite completa sigue en verde.

- [x] T-026 Corrección: completar pruebas de enlaces `http://`/`mailto:`, descripción vacía y miembros en `CompanyPage`
  Tipo: corrección | Origen: validación de RF-013
  RF: RF-013 | Depende de: — | Archivos: 1
  Archivos previstos: `frontend/src/companies/CompanyPage.test.tsx`
  Causa: `CompanyPage.test.tsx` solo prueba enlaces `https://` y `javascript:`, no verifica una organización con `description: ""`, no aserta la celda del nombre en la tabla de miembros y solo prueba el buscador sin coincidencias.
  Hecho cuando: `CompanyPage.test.tsx` verifica vínculos `http://` y `mailto:`, el estado vacío cuando `description` es `""`, el nombre/correo/rol visibles en la tabla de miembros y el filtrado con coincidencia y sin coincidencia, y la suite completa sigue en verde.

## Entregas

Rama de integración: feat/organizaciones (los PR de las entregas van contra ella; ver `AGENTS.md`)

- E-01 Alta y consulta de organizaciones desde CLI (nombre y miembro owner)
  Tareas: T-001, T-002, T-003 (create/list) | Líneas estimadas: 400 | Rama: feat/organizaciones-alta-cli
  División: al implementarse midió 430 líneas; `company show` y `get_company_detail` pasan a E-01b.
  Resumen: specs/organizaciones/entregas/E-01-alta-cli/resumen.md
  Cómo probarlo: `python manage.py company create --email <email> --name "Planta Norte"`, `python manage.py company list` y `python manage.py company show --id <id>` muestran la empresa creada con su owner.

- E-01b Consulta de organizaciones desde CLI (`company show`)
  Tareas: T-003 (show) | Rama: feat/organizaciones-consulta-cli
  Resumen: specs/organizaciones/entregas/E-01b-consulta-cli/resumen.md
  Cómo probarlo: `python manage.py company show --id <id>` imprime el nombre y los miembros con su rol.

- E-02 Propiedades dinámicas en dominio y CLI
  Tareas: T-004, T-005 | Líneas reales: 490 | Rama: feat/organizaciones-propiedades-cli
  Excepción: mide 490 líneas (≤ 500) porque T-004 (modelo `CompanyProperty`, migración, validador de 5 tipos y matriz de tests) sin T-005 (CLI `--property` y `show`) no tiene verificación real en consola y rompería el corte vertical.
  Resumen: specs/organizaciones/entregas/E-02-propiedades-cli/resumen.md
  Cómo probarlo: `python manage.py company create --email <email> --name "Planta Sur" --property "ubicacion:string:Valencia" --property "empleados:int:25"` y `company show --id <id>` las lista; un valor inválido (p. ej. `web:link:javascript:alert(1)`) se rechaza sin crear nada.

- E-03 API de lista y creación de organizaciones (dual browser/app)
  Tareas: T-006 (lista y alta por nombre) | Líneas estimadas: 350 | Rama: feat/organizaciones-api
  División: al implementarse con propiedades midió 610 líneas; la validación y alta de propiedades en la API pasan a E-03b.
  Resumen: specs/organizaciones/entregas/E-03-api/resumen.md
  Cómo probarlo: con sesión iniciada, `POST /api/browser/v1/companies` con `{"name":"Planta Este"}` devuelve 201 y `GET /api/browser/v1/companies` la incluye.

- E-03b Propiedades dinámicas en `POST companies`
  Tareas: T-006 (propiedades en API) | Rama: feat/organizaciones-api-propiedades
  Resumen: specs/organizaciones/entregas/E-03b-api-propiedades/resumen.md
  Cómo probarlo: con sesión iniciada, `POST /api/browser/v1/companies` con `properties` de distintos tipos devuelve 201 y un valor inválido devuelve 400 en `properties.<índice>.<campo>`.

- E-04 API de detalle de organización
  Tareas: T-007 | Líneas estimadas: 250 | Rama: feat/organizaciones-api-detalle
  Resumen: specs/organizaciones/entregas/E-04-api-detalle/resumen.md
  Cómo probarlo: `http GET :8000/api/browser/v1/companies/<id>` devuelve nombre, propiedades y miembros con rol; con otro usuario devuelve 404.

- E-04b Sustitución de propiedades por descripción Markdown en backend
  Tareas: T-017 | Rama: feat/organizaciones-descripcion-backend
  Resumen: specs/organizaciones/entregas/E-04b-descripcion-backend/resumen.md
  Cómo probarlo: `manage.py company create --email <email> --name "Planta Sur" --description "# Planta"` y `POST /api/app/v1/companies` con `description` devuelven el detalle con `description`.

- E-05 Base de estado, cliente API e i18n de organizaciones
  Tareas: T-008, T-009 | Líneas reales: 368 | Rama: feat/organizaciones-crear-ui
  Resumen: specs/organizaciones/entregas/E-05-crear-ui/resumen.md
  Cómo probarlo: `pnpm --filter frontend test src/companies/CompaniesProvider.test.tsx src/i18n/locales/locales.test.ts src/i18n/keys.test.ts`.

- E-05b Formulario de creación de organización (`/companies/new`)
  Tareas: T-010 | Rama: feat/organizaciones-form-crear-ui
  Resumen: specs/organizaciones/entregas/E-05b-form-crear-ui/resumen.md
  Cómo probarlo: en el navegador, abrir `/companies/new`, validar nombre y descripción, crear una organización y comprobar `POST` 201 y `confiabilidad.activeCompanyId` en `localStorage`.

- E-05c Página de detalle de organización activa (`/company`)
  Tareas: T-011 | Líneas reales: 424 | Rama: feat/organizaciones-detalle-ui
  Excepción: mide 424 líneas (≤ 500) por añadir el menú de pestañas (`Tabs` en `topBar`), cabecera con avatar redondeado y línea divisoria solicitados en revisión de la entrega.
  Resumen: specs/organizaciones/entregas/E-05c-detalle-ui/resumen.md
  Cómo probarlo: en el navegador, abrir `/company` con una activa (muestra nombre, avatar, descripción Markdown renderizada y miembros) y sin activa (muestra estado vacío).

- E-06 Editor Markdown dual (`MarkdownEditor`) en el formulario de creación
  Tareas: T-012 | Rama: feat/organizaciones-editor-markdown
  Resumen: specs/organizaciones/entregas/E-06-editor-markdown/resumen.md
  Cómo probarlo: en `/companies/new`, usar los botones de 4 títulos, negrita, cursiva, listas y vínculo en modo Renderizado, alternar con `M` y `R` al código Markdown, pegar un `.md`, crear la organización y verla renderizada en `/company`.

- E-07 Menú de usuario «Manage organization»: lista, activa destacada, cambio y acciones
  Tareas: T-013, T-014 | Líneas estimadas: 480 | Rama: feat/organizaciones-menu
  Resumen: specs/organizaciones/entregas/E-07-menu/resumen.md
  Cómo probarlo: abrir el menú de usuario → «Manage organization», crear una segunda organización desde «Create organization», cambiar la activa en el submenú y comprobar la marca y la navegación a `/company`; «View active organization» solo aparece con activa.
  Excepción: un menú sin activación o sin submenú no permite verificar el comportamiento pedido; dividirlo separaría la capacidad de su única verificación real, rompiendo el corte vertical.

- E-08 Diálogo personalizado de confirmación (`ConfirmDialog`) expuesto en `/showcase`
  Tareas: T-016 (componente `ConfirmDialog`) | Líneas reales: 339 | Rama: feat/organizaciones-confirmar-salida
  División: al incluir los cambios de `T-015`, `T-016` y la animación fade-in/fade-out sumaba 549 líneas (> 500); el componente visual con demo en `/showcase` queda en `E-08` (≤ 400) y las guardas + conexión en `/companies/new` pasan a `E-08b`.
  Resumen: specs/organizaciones/entregas/E-08-confirmar-salida/resumen.md
  Cómo probarlo: abrir `/showcase`, pulsar «Abrir confirmación» y comprobar la cortina semitransparente, la caja centrada y el fade-in / fade-out al abrir y cerrar.

- E-08b Guardas de navegación y confirmación al abandonar `/companies/new` con datos sin confirmar
  Tareas: T-015, T-016 (conexión) | Líneas reales: 226 | Rama: feat/organizaciones-guarda-salida
  Resumen: specs/organizaciones/entregas/E-08b-guarda-salida/resumen.md
  Cómo probarlo: escribir datos en `/companies/new` e intentar navegar, cambiar de organización o recargar: aparece `ConfirmDialog`; sin datos o tras crear no se pide.

- E-09 Correcciones de recarga de sesión, confirmación de salida y pruebas de navegación
  Tareas: T-018, T-019, T-021, T-022, T-023 | Líneas reales: 303 | Rama: feat/organizaciones-correcciones-navegacion
  Resumen: specs/organizaciones/entregas/E-09-correcciones-navegacion/resumen.md
  Cómo probarlo: recargar `/profile` o `/company/members` y abrir «Manage organization» (muestra las organizaciones del usuario y descarta un `activeCompanyId` inválido); en `/companies/new` con datos, intentar cambiar de organización, cancelar y crear una nueva comprobando que la nueva queda activa; recorrer las 4 rutas `/company/*` con recarga directa y atrás/adelante.

- E-10 Corrección de botón de listas en `MarkdownEditor` — DESCARTADA
  Tareas: T-020 (descartada por el usuario el 2026-12-28; sustituida en lo relativo a pegado/renderizado `.md` por `fix/markdown-tablas-render` PR #232 y `fix/markdown-tablas-detalle` PR #233).

- E-11 Correcciones finales de validación: listas ordenadas en vivo (`1. `) y cobertura en `MarkdownEditor` y `CompanyPage`
  Tareas: T-025, T-026 | Líneas reales: 134 | Rama: feat/organizaciones-correcciones-validacion
  Resumen: specs/organizaciones/entregas/E-11-correcciones-validacion/resumen.md
  Cómo probarlo: en `/companies/new`, escribir `1. ` en modo Renderizado y verificar que se convierte en lista numerada sin botón de listas en la barra; comprobar enlaces `http://`/`mailto:`, descripción vacía y filtrado de miembros en `/company`.

## RF sin tarea

ninguno
