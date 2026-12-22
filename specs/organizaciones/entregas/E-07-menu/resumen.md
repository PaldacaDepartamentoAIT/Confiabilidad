# Entrega E-07: Menú de usuario «Manage organization»

Rama: `feat/organizaciones-menu`
PR contra: `feat/organizaciones`

## Qué se hizo

- Se extendió `frontend/src/components/menu/Menu.tsx` y `Menu.css` con soporte opcional de submenús (`submenu`), navegación por teclado (`ArrowRight` abre, `ArrowLeft` cierra, `Escape` cierra todo, `Home`/`End`/`Enter`/`Space`) y semántica WAI-ARIA válida (`role="menu"` / `menuitem` / `menuitemradio` cuando hay submenú, conservando `listbox` / `option` en menús planos).
- Se extendió `Sidebar.tsx` y `privateNav.tsx` para admitir opciones de usuario con submenú (`submenu`, `disabled`, `selected`).
- Se creó `frontend/src/companies/OrganizationsUserMenu.tsx` con el hook `useOrganizationsMenuOption()` que añade **«Manage organization»** al menú de usuario en `HomePage`, `ProfilePage` y `CompanyShell`:
  - Muestra la lista de organizaciones con la activa marcada y destacada (`Active`).
  - Oculta **«View active organization»** cuando no hay organización activa.
  - Muestra un estado vacío (**«No organizations yet»**) cuando el usuario no pertenece a ninguna organización, manteniendo visible **«Create organization»**.
  - Al seleccionar una organización distinta, la activa en `localStorage` y navega a `/company`; **«Create organization»** navega a `/companies/new`.
- Se añadió una salvaguarda en `CompaniesProvider.tsx` cuando una respuesta omita el arreglo `companies`.
- Se añadieron pruebas en `frontend/src/components/menu/Menu.test.tsx` y `frontend/src/companies/OrganizationsUserMenu.test.tsx`, y se actualizó `frontend/src/auth/HomePage.test.tsx` al rol `menuitem`.

## Tareas

- **T-013** (Submenú opcional en el componente `Menu`).
- **T-014** («Manage organization» en el menú de usuario con lista, activación y acciones).

## Cómo ejecutarlo y probarlo

### 1. Verificación en navegador

Levanta el entorno en el VPS (si no está corriendo):

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d
```

1. Inicia sesión y abre el menú de usuario en la esquina inferior izquierda del menú lateral.
2. Deberías ver la opción **«Manage organization»** / **«Gestionar organización»** con una flecha a la derecha junto a **«Cerrar sesión»**.
3. Pasa el cursor, haz clic o pulsa `ArrowRight`: se despliega el submenú hacia la derecha.
   - Sin organizaciones: muestra **«No organizations yet»** y **«Create organization»** (sin «View active organization»).
   - Con organizaciones: lista todas, destaca la activa con check y texto `(Active)`, muestra **«View active organization»** y **«Create organization»**.
4. Haz clic en **«Create organization»** para ir a `/companies/new`, o en otra organización para activarla y abrir `/company/description`.

### 2. Pruebas automatizadas, tipos y lint

```bash
pnpm --filter frontend typecheck
```

```bash
pnpm lint
```

```bash
pnpm --filter frontend test src/components/menu/Menu.test.tsx src/companies/OrganizationsUserMenu.test.tsx src/layouts/Sidebar.test.tsx src/auth/HomePage.test.tsx src/App.test.tsx
```

Deberías ver 0 errores de tipos, 0 errores/warnings de lint y todas las pruebas aprobadas.
