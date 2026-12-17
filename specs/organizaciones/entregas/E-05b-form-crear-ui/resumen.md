# E-05b Formulario de creación de organización (`/companies/new`)

Rama: `feat/organizaciones-form-crear-ui` → `feat/organizaciones`
PR: pendiente

## Qué se hizo

- Contenedor privado `CompanyShell` (`frontend/src/companies/CompanyShell.tsx`) y estilos base
  (`frontend/src/companies/CompanyPages.css`) siguiendo `docs/identidad-visual.md`.
- Página `CreateCompanyPage` (`frontend/src/companies/CreateCompanyPage.tsx`) en la ruta privada
  `/companies/new`:
  - Valida nombre (1 a 100 caracteres) y descripción (opcional, hasta 5 000 caracteres) en blur y
    al enviar.
  - Envía `{name, description}` al backend, mapea los errores por campo (`name`, `description`),
    llama a `created()` (activando la organización en `localStorage` bajo
    `confiabilidad.activeCompanyId`) y navega a `/company`.
- Conectados `CompaniesProvider` y `/companies/new` en `frontend/src/App.tsx`, con pruebas en
  `CreateCompanyPage.test.tsx` y `App.test.tsx`.

## Tareas

| ID | Título | Commit |
|----|--------|--------|
| T-010 | Página de creación con nombre y descripción (sin editor dual aún) | `pendiente` |

## Cómo ejecutarlo y probarlo

Levanta los servicios si aún no están activos:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d
```

Abre la aplicación web en el navegador e inicia sesión (con los términos aceptados). Luego entra en `/companies/new`.

1. Deja el nombre vacío y sal del campo: verás el mensaje de error debajo del campo de nombre.
2. Introduce un nombre válido (por ejemplo `"Planta Norte"`) y una descripción en Markdown (por
   ejemplo `"# Planta Norte"`), y pulsa «Crear organización».
3. Comprueba en DevTools (Red / Application → Local Storage) que `POST /api/browser/v1/companies`
   devuelve `201` y `confiabilidad.activeCompanyId` guarda el id creado (la vista `/company` se
   conecta en **E-05c**).

Tests:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec frontend pnpm --filter frontend test src/companies/CreateCompanyPage.test.tsx src/App.test.tsx
```

## Líneas

396 (código y tests, sin `specs/` ni `.md`).

## Pendiente

- Validación estricta: falta el test de mutación de T-010.
