# E-05c Página de detalle de organización activa (`/company`)

Rama: `feat/organizaciones-detalle-ui` → `feat/organizaciones`
PR: pendiente

## Qué se hizo

- Página `CompanyPage` (`frontend/src/companies/CompanyPage.tsx`) y sus estilos en
  `frontend/src/companies/CompanyPages.css`:
  - Cabecera única con el avatar de iniciales en un cuadrado con bordes redondeados (`--secondary`
    y `--gray`) junto al título `<h1>`, seguida de una línea divisoria inferior (sin cajas
    redundantes).
  - Menú contextual de pestañas (`Tabs` en `topBar` de `AppLayout`, siguiendo
    `docs/referencia/crear-empresa.html`) con las opciones **Descripción** y **Miembros**.
  - En **Descripción**, renderiza el Markdown con `react-markdown` (sin interpretar HTML crudo y
    permitiendo únicamente enlaces `http://`, `https://` y `mailto:`) o el texto de estado vacío.
  - En **Miembros**, muestra la lista con nombre, correo y rol traducido.
  - Cuando no hay organización activa (o el backend devuelve `404`), descarta el id guardado en
    `localStorage` y muestra el estado vacío con el botón «Crear organización» hacia
    `/companies/new`.
- Actualizado `CompanyShell` (`frontend/src/companies/CompanyShell.tsx`) para aceptar `heading`,
  `topBar` y `divided`.
- Conectada la ruta privada `/company` en `frontend/src/App.tsx`, con pruebas en
  `CompanyPage.test.tsx` y `App.test.tsx`.

## Tareas

| ID | Título | Commit |
|----|--------|--------|
| T-011 | Página de detalle de la organización activa y rutas privadas | `pendiente` |

## Cómo ejecutarlo y probarlo

Levanta los servicios si aún no están activos:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d
```

1. Con sesión iniciada en el navegador, abre `/company` sin organización activa: verás el estado
   vacío con el botón «Crear organización».
2. Pulsa «Crear organización» (o entra en `/companies/new`), introduce un nombre y una descripción
   en Markdown (por ejemplo `# Planta Norte\n\nTexto **importante**`) y confirma.
3. Comprueba que se abre automáticamente `/company` mostrando el nombre, el avatar de iniciales,
   la descripción renderizada como HTML seguro y el usuario como «Dueño». Recarga la página y
   verifica que se mantiene la organización activa.

Tests:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec frontend pnpm --filter frontend test src/companies/CompanyPage.test.tsx src/App.test.tsx
```

## Líneas

424 (código y tests, sin `specs/` ni `.md`; excepción ≤ 500 documentada en `tasks.md`).

## Pendiente

- Validación estricta: falta el test de mutación de T-011.
