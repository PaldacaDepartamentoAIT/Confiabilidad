# Plan: organizaciones
Estado: aprobado

## Módulos

### M-01 Modelos y servicio de dominio de organizaciones (`backend/apps/companies/models.py`, `services.py` (nuevo), `migrations/`)
Responsabilidad:
- Extender el modelo preliminar `Company` (nombre pasa de 150 a 100 caracteres, se conserva
  `owner` con `PROTECT` y el guardado con `strip` + `full_clean`) y añadir `CompanyMembership`
  (empresa, usuario, rol, `created_at`; único `(company, user)`) y `CompanyProperty` (empresa,
  nombre, tipo, valor, `created_at`; único `(company, name)`, orden por `id`).
- Migración de datos que crea la membresía `owner` de cada `Company` ya existente.
- Servicio `create_company(user, *, name, properties)`: valida nombre y propiedades, y crea en una
  única transacción la empresa, la membresía `owner` del creador y sus propiedades (todo o nada).
- Servicios `list_companies(user)` (empresas donde el usuario es miembro, con su rol, ordenadas por
  nombre sin distinguir mayúsculas y por `id`), `get_company_detail(user, company_id)` (empresa con
  propiedades y miembros; `None` si no existe o el usuario no es miembro) y
  `is_member(user, company_id)` para la restauración de la activa.
- Validador de valores por tipo (`validate_property_value`): texto ≤ 500 caracteres; entero de 32
  bits con signo rechazando booleanos; decimal de doble precisión finito (sin `NaN`/`Infinity`);
  correo ≤ 500 con `validate_email`; vínculo URL absoluta con esquema `http`/`https`.
RF: RF-005, RF-008, RF-009, RF-010, RF-011, RF-012, RF-013

### M-02 API REST de organizaciones (`backend/apps/companies/api/` (nuevo: `views.py`, `serializers.py`, `urls.py`, `messages.py`), `config/urls.py`)
Responsabilidad:
- Endpoints duales siguiendo el patrón de `apps/accounts/api`: `GET` y `POST`
  `/api/{browser,app}/v1/companies`, y `GET /api/{browser,app}/v1/companies/{id}`; autenticación
  con `_require_auth(..., require_terms=True)`, CSRF con `_BrowserCsrfMixin` en `browser` y
  `X-Session-Token` en `app`; sin endpoints de edición ni borrado.
- `GET companies` devuelve `{"companies": [{id, name, role}]}` solo con las del usuario.
- `POST companies` acepta `{name, properties: [{name, type, value}]}` (propiedades opcional,
  claves desconocidas rechazadas con `unknown_field`), devuelve `201` con el detalle completo;
  errores `400` por campo con claves `name` y `properties.<índice>.<campo>` y códigos estables.
- `GET companies/{id}` devuelve `{id, name, properties: [...], members: [{name, email, role}]}`
  (owner primero, resto por nombre), o `404` si no existe o el usuario no es miembro (no revela
  la existencia de empresas ajenas).
- Catálogo `messages.py` propio con textos en `es`, `pt-BR` y `en` para los códigos nuevos
  (`duplicate_property_name`, `invalid_int`, `int_out_of_range`, `invalid_float`, `invalid_email`,
  `invalid_url`, `url_scheme_not_allowed`, `value_too_long`, `unknown_property_type`,
  `unknown_field`, etc.), reutilizando los genéricos de `accounts` cuando aplique.
RF: RF-002, RF-003, RF-005, RF-008, RF-010, RF-011, RF-012, RF-013

### M-03 Comando CLI `company` (`backend/apps/companies/management/commands/company.py`)
Responsabilidad:
- Mantener `create`, `list` y `delete` actuales; `create` pasa a usar el servicio (crea también la
  membresía owner) y admite `--property "nombre:tipo:valor"` repetible; nuevo subcomando
  `show --id` que imprime nombre, propiedades (nombre, tipo, valor) y miembros (nombre, correo,
  rol) para verificar el detalle sin frontend (P-03).
RF: RF-008, RF-009, RF-010, RF-011, RF-012, RF-013

### M-04 Cliente API y estado de organización activa (`frontend/src/api/companies.ts`, `frontend/src/companies/CompaniesProvider.tsx`, `frontend/src/companies/activeCompanyStorage.ts`)
Responsabilidad:
- `api/companies.ts`: `listCompanies`, `createCompany` y `getCompany` sobre `ApiClient`
  (`companies`, `companies/{id}`), con tipos `CompanySummary`, `CompanyDetail`, `PropertyInput`.
- `activeCompanyStorage.ts`: leer/guardar/descartar el id activo en `localStorage`
  (clave `confiabilidad.activeCompanyId`), tolerante a almacenamiento no disponible.
- `CompaniesProvider` (contexto React para las pantallas privadas, análogo a `UserProvider`):
  carga la lista al tener sesión, restaura el id guardado y lo descarta si no está entre las
  membresías (sin error), expone `{companies, activeId, status, activate, refresh, created}`.
  `activate(id)` guarda en almacenamiento solo si cambia la activa; `created(detail)` inserta la
  nueva empresa, la activa y la marca como recién creada.
RF: RF-004, RF-005, RF-007, RF-012

### M-05 Menú de usuario con submenú de organizaciones (`frontend/src/components/menu/Menu.tsx`, `Menu.css`, `frontend/src/companies/OrganizationsUserMenu.tsx` (nuevo), `frontend/src/auth/privateNav.tsx`, `frontend/src/layouts/Sidebar.tsx`)
Responsabilidad:
- Extender `Menu` con soporte opcional de submenú por opción (navegación de teclado: flecha
  derecha abre, izquierda cierra, Escape cierra todo; `aria-haspopup`/`aria-expanded` en la opción
  con submenú), sin alterar el comportamiento de los usos actuales (idioma, usuario).
- `OrganizationsUserMenu`: añade «Manage organization» al menú del usuario (junto a «Cerrar
  sesión») con submenú que lista las organizaciones (activa destacada con marca y texto),
  «Create organization», y «View active organization» solo cuando hay activa; estado vacío con
  texto y acción de crear cuando no hay organizaciones.
- Seleccionar una organización navega a `/company` y, si es distinta de la activa, la activa;
  «Create organization» navega a `/companies/new`; «View active organization» a `/company`.
RF: RF-001, RF-002, RF-003, RF-004, RF-006, RF-007

### M-06 Páginas de creación y detalle, guarda de navegación e i18n (`frontend/src/companies/CreateCompanyPage.tsx`, `CompanyPage.tsx`, `CompanyPages.css`, `frontend/src/routing/router.ts`, `frontend/src/App.tsx`, `frontend/src/i18n/locales/{es,en,pt-BR}.ts`)
Responsabilidad:
- Rutas privadas `/companies/new` y `/company` dentro de `AppLayout` con los componentes del
  sistema de diseño y `docs/identidad-visual.md`; página de detalle única que siempre muestra la
  organización activa (sin rutas por id).
- Creación: campo nombre y editor de propiedades (nombre, selector de tipo: texto, entero,
  decimal, correo, vínculo; valor; botón quitar; «Add property»), validación local en blur y al
  enviar con las mismas reglas del backend, errores de servidor por campo, y al éxito `created()`
  + navegación a `/company`.
- Detalle: nombre con avatar de iniciales, bloque de propiedades (nombre, tipo, valor; correos y
  vínculos como enlaces) y bloque de miembros (nombre o correo, correo y rol); estado vacío con
  acción de crear cuando no hay activa; si el detalle responde `404`, descartar la activa
  guardada y mostrar el estado vacío.
- Guarda de navegación en `router.ts` (registro de guardas consultadas por `navigate` y por
  `popstate`) más `beforeunload`: con datos sin confirmar en el formulario se pide confirmación
  antes de cambiar de organización o salir de la página.
- Claves de traducción nuevas en `es`, `en` y `pt-BR`.
RF: RF-004, RF-008, RF-009, RF-010, RF-011, RF-012, RF-013, RF-014, RF-015, RF-016

## Modelo de datos

- `Company` (existente, se extiende): `id`, `name` (`CharField`, máx. **100**, antes 150;
  migración `AlterField`), `owner` (`FK User`, `PROTECT`, sin cambios), `created_at`.
- `CompanyMembership` (nueva): `id`, `company` (`FK Company`, `CASCADE`,
  `related_name="memberships"`), `user` (`FK User`, `CASCADE`,
  `related_name="company_memberships"`), `role` (`CharField`, opciones `owner`, `admin`,
  `member`; en esta feature solo se crea `owner`, el resto queda previsto para los roles de la
  documentación), `created_at`. Restricción única `(company, user)`.
- `CompanyProperty` (nueva): `id`, `company` (`FK Company`, `CASCADE`,
  `related_name="properties"`), `name` (`CharField`, máx. 100), `type` (`CharField`, opciones
  `string`, `int`, `float`, `email`, `link`), `value` (`JSONField`: texto para `string`/`email`/
  `link`, número para `int`/`float`), `created_at`. Restricción única `(company, name)`;
  ordenación por `id` (orden de creación).
- Invariante: toda empresa tiene exactamente una membresía `owner` y coincide con `Company.owner`;
  se establece en el servicio de creación y en la migración de datos para las empresas
  preliminares ya existentes.
- La organización activa **no** se persiste en base de datos: vive en `localStorage` del
  navegador (documentación transversal y S-02).

## Decisiones

### D-01 Extender la app preliminar `companies` en lugar de crear una app `organizations`
Elegida: Reutilizar `apps/companies` y el modelo `Company` (API y comandos con el nombre
`companies`; «organizaciones» es el término de producto en la interfaz).
Descartada: Crear una app nueva `organizations` con modelos propios.
Motivo: `Company` y `owns_company` ya existen y los consume `deshabilitar-cuenta`
(`apps/accounts/disable.py`); una app paralela duplicaría el concepto y exigiría migrar o tocar
esa feature, que `AGENTS.md` pide evitar.

### D-02 Membresía con rol conservando `Company.owner`
Elegida: Nueva tabla `CompanyMembership` con todos los miembros (incluido el owner) y
conservación del campo `Company.owner` como referencia de propiedad, manteniendo el invariante
por servicio y migración de datos.
Descartada: Eliminar `Company.owner` y derivar el owner de la membresía.
Motivo: `owns_company(user)`, el borrado `PROTECT`, el admin, el CLI y varios tests de
`deshabilitar-cuenta` dependen del campo actual; conservarlo evita modificar otra feature. La
duplicación queda acotada al servicio de creación (la transferencia de ownership es una feature
futura que deberá actualizar ambos).

### D-03 Propiedades dinámicas como filas con `type` + `value` JSONField
Elegida: Tabla `CompanyProperty` con una fila por propiedad, tipo declarado y valor tipado en
`JSONField`; nombre de propiedad limitado a 100 caracteres como cota de almacenamiento.
Descartada: Un único `JSONField` en `Company` con todas las propiedades, o columnas separadas por
tipo (`value_text`, `value_int`, `value_float`…).
Motivo: La unicidad `(company, name)` y el orden de creación salen de la base de datos, la
validación por tipo es directa y añadir los tipos futuros (mapa, imagen, archivo) no exige
rehacer el esquema. El blob único impediría esas restricciones; las columnas por tipo
multiplican campos nulos y migraciones.

### D-04 Validación de valores en el servicio de dominio, no solo en la API
Elegida: `validate_property_value` en `services.py`, usado por la API y por el CLI; los
serializers validan forma del cuerpo y delegan el valor al servicio.
Descartada: Validar solo en serializers de DRF.
Motivo: El recorrido CLI (P-03) y cualquier otro punto de entrada aplican exactamente las mismas
reglas (RF-011) sin duplicar código; la transacción del servicio garantiza que un valor inválido
no deja empresa creada a medias.

### D-05 API dual sin estado de «activa» en el servidor
Elegida: `GET`/`POST companies` y `GET companies/{id}` duales `browser`/`app`; la organización
activa se resuelve en el cliente con `localStorage` + `GET companies/{id}`; `404` en detalle o
ausencia en la lista invalidan el valor guardado.
Descartada: Campo `active_company` en el usuario (o endpoint `companies/active`) persistido en
base de datos.
Motivo: La documentación transversal fija la activa en el almacenamiento del navegador y S-02 la
mantiene por dispositivo; persistirla en servidor la sincronizaría entre dispositivos y añadiría
un contrato innecesario. Devolver `404` (no `403`) en el detalle evita revelar empresas ajenas.

### D-06 Estado de organizaciones en un `CompaniesProvider` con `localStorage`
Elegida: Contexto React para pantallas privadas que carga la lista una vez por sesión, restaura y
valida la activa contra las membresías, y centraliza `activate`/`refresh`/`created`.
Descartada: Estado local por página con lecturas dispersas de `localStorage`, o `sessionStorage`.
Motivo: Menú, creación y detalle comparten el mismo estado sin peticiones duplicadas; el descarte
de la activa inválida (RF-005) se aplica en un único sitio. `localStorage` (y no
`sessionStorage`) conserva la activa al recargar y al reabrir el navegador, coherente con S-02.

### D-07 Submenú opcional en el componente `Menu` existente
Elegida: Extender `components/menu/Menu.tsx` con submenú por opción (flechas derecha/izquierda,
Escape, atributos ARIA), activado solo para «Manage organization».
Descartada: Crear un desplegable nuevo e independiente para el botón de usuario, o sustituir el
submenú por una página intermedia de gestión.
Motivo: Reutiliza la lógica accesible ya probada del `Menu` (type-ahead, foco, apertura
arriba/abajo) sin duplicarla; una página intermedia rompería el recorrido pedido (RF-001 a
RF-004). Los usos actuales quedan intactos al ser una capacidad opcional.

### D-08 Guarda de navegación en el router propio para RF-016
Elegida: Añadir a `routing/router.ts` un registro ligero de guardas (consultado por `navigate` y
`popstate`) y confirmación `beforeunload`, usado por el formulario de creación y por el cambio de
organización.
Descartada: Incorporar `react-router` solo para sus bloqueos, o limitarse a `beforeunload`.
Motivo: El router propio es una decisión ya tomada (D-08 de `registro-flujo`) y una dependencia
nueva requeriría aprobación y reescribir la navegación; `beforeunload` solo no cubre la
navegación interna ni el cambio de organización desde el menú.

### D-09 Alinear el nombre de `Company` a 100 caracteres (migración)
Elegida: Reducir `name` de 150 a 100 con `AlterField`, aplicando el mismo límite en modelo, API,
CLI y formulario.
Descartada: Conservar 150 en base de datos y limitar a 100 solo en validación de entrada.
Motivo: Una sola fuente de verdad para RF-008/RF-010; los datos preliminares existentes son de
desarrollo y el ajuste es directo. Mantener dos límites distintos generaría errores
inconsistentes entre CLI y API.

## Estrategia de tests

- **Unitarios y de servicio (backend, `pytest`)** — `apps/companies/tests/test_models.py`,
  `test_services.py`:
  - Nombre: `strip`, vacío y > 100 rechazados, duplicados permitidos (RF-008, RF-010).
  - Propiedades: matriz por tipo con valores válidos e inválidos; texto/correo > 500; entero fuera
    de rango de 32 bits y booleanos rechazados; decimal `NaN`/`Infinity` rechazados; correo
    inválido; vínculo sin esquema o con esquema distinto de `http`/`https` (incluido
    `javascript:`); nombre de propiedad vacío o duplicado (RF-009, RF-011).
  - Creación atómica (ante propiedad inválida no persiste nada), membresía owner creada e
    invariante con `Company.owner`; migración de datos para empresas preliminares; listado solo
    de membresías y detalle `None` para no miembros (RF-005, RF-012, RF-013).
  - CLI: `create` con `--property`, `show`, y regresión de `create`/`list`/`delete` (P-03).
- **Integración API (backend, `pytest`)** — `apps/companies/tests/test_companies_api.py`:
  - `GET`/`POST companies` y `GET companies/{id}` en `browser/v1` (cookie + CSRF) y `app/v1`
    (`X-Session-Token`); `401` sin sesión y `403 terms_required` sin términos; lista solo con las
    propias; creación `201` con detalle y activación posterior verificable por `GET`;
    validaciones `400` por campo (`name`, `properties.<índice>.<campo>`) con códigos e idiomas
    `es`/`pt-BR`/`en`; claves desconocidas; detalle `404` para no miembros e ids inexistentes
    (RF-002, RF-003, RF-005, RF-008, RF-010, RF-011, RF-012, RF-013).
- **Unitarios y de componente (frontend, Vitest + Testing Library + axe)**:
  - `OrganizationsUserMenu` y `Menu`: entrada «Manage organization», submenú con lista, activa
    destacada, acciones, estado vacío, «View active organization» oculta sin activa, teclado y
    axe (RF-001, RF-002, RF-003, RF-006, RF-007).
  - `CompaniesProvider` y almacenamiento: restauración tras recarga, descarte de id inválido sin
    error, `activate` persistente solo al cambiar (RF-004, RF-005).
  - `CreateCompanyPage`: añadir/quitar propiedades, validación local por tipo, errores de
    servidor, éxito que activa y navega a `/company`, guarda de navegación con datos sin
    confirmar (incluido cambio de organización y `beforeunload`) (RF-008 a RF-012, RF-016).
  - `CompanyPage`: nombre, avatar de iniciales, propiedades y miembros con rol, enlaces de
    correo/vínculo, estado vacío con acción de crear y descarte de activa ante `404`; detalle
    siempre de la activa (RF-013, RF-014, RF-015).
  - Actualización de `App.test.tsx` con las rutas nuevas.
- **Cobertura y mutación**: cobertura ≥ 80 % en el código nuevo (P-05) y test de mutación por
  tarea en `sdd-implementar` (validación estricta).

## Trazabilidad

| RF | Módulo(s) | Nivel de test |
|---|---|---|
| RF-001 | M-05 | Frontend (componente + axe) |
| RF-002 | M-02, M-04, M-05 | Integración API + Frontend |
| RF-003 | M-02, M-04, M-05 | Integración API + Frontend |
| RF-004 | M-04, M-05, M-06 | Frontend (componente + rutas) |
| RF-005 | M-01, M-02, M-04 | Unitario + Integración API + Frontend |
| RF-006 | M-05 | Frontend |
| RF-007 | M-04, M-05 | Frontend |
| RF-008 | M-01, M-02, M-03, M-06 | Unitario + Integración API + Frontend |
| RF-009 | M-01, M-02, M-03, M-06 | Unitario + Integración API + Frontend |
| RF-010 | M-01, M-02, M-03, M-06 | Unitario + Integración API + Frontend |
| RF-011 | M-01, M-02, M-03, M-06 | Unitario + Integración API + Frontend |
| RF-012 | M-01, M-02, M-03, M-04, M-06 | Unitario + Integración API + Frontend |
| RF-013 | M-01, M-02, M-03, M-06 | Unitario + Integración API + Frontend |
| RF-014 | M-06 | Frontend |
| RF-015 | M-06 | Frontend (rutas) |
| RF-016 | M-05, M-06 | Frontend |

## RF sin cobertura

ninguno
