# E-05c Página de detalle de organización activa (`/company`)

Rama: `feat/organizaciones-detalle-ui` → `feat/organizaciones`
PR: pendiente

## Qué se hizo

- Página `CompanyPage` (`frontend/src/companies/CompanyPage.tsx`) y sus estilos en
  `frontend/src/companies/CompanyPages.css`:
  - Muestra el nombre de la organización activa con un avatar de iniciales, su bloque de
    descripción renderizada desde Markdown con `react-markdown` (sin interpretar HTML crudo y
    permitiendo únicamente enlaces `http://`, `https://` y `mailto:`) y su lista de miembros con
    nombre, correo y rol traducido.
  - Cuando no hay descripción, muestra el texto de estado vacío correspondiente.
  - Cuando no hay organización activa (o el backend devuelve `404`), descarta el id guardado en
    `localStorage` y muestra el estado vacío con el botón «Crear organización» hacia
    `/companies/new`.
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

358 (código y tests, sin `specs/` ni `.md`).

## Pendiente

- Validación estricta: falta el test de mutación de T-011.
