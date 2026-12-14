# E-05 Base de estado, cliente API e i18n de organizaciones

Rama: `feat/organizaciones-crear-ui` → `feat/organizaciones`
PR: pendiente

## Qué se hizo

- Cliente API tipado en `frontend/src/api/companies.ts`: `listCompanies`, `getCompany`, `createCompany` y tipos de resumen, detalle y propiedades.
- Persistencia de organización activa en `frontend/src/companies/activeCompanyStorage.ts` (`confiabilidad.activeCompanyId` en `localStorage`, tolerante a almacenamiento bloqueado).
- Contexto `CompaniesProvider` y hook `useCompanies` en `frontend/src/companies/CompaniesProvider.tsx`: carga la lista cuando hay sesión, restaura el id guardado o lo descarta si ya no está entre las membresías, `activate` solo persiste si cambia y `created` inserta y activa la nueva empresa.
- Textos completos `companies.*` en `es`, `en` y `pt-BR` (`frontend/src/i18n/locales/`), validados por `locales.test.ts` y `keys.test.ts`.
- Al implementar E-05 completa (T-008 a T-011) daba 1067 líneas, así que se dividió en **E-05** (base de estado/API/i18n), **E-05b** (formulario `/companies/new`) y **E-05c** (detalle `/company`).

## Tareas

| ID | Título | Commit |
|----|--------|--------|
| T-008 | Cliente API, almacenamiento de activa y `CompaniesProvider` | `pendiente` |
| T-009 | Textos i18n de la feature en `es`, `en` y `pt-BR` | `pendiente` |

## Cómo ejecutarlo y probarlo

Ejecuta los tests de tipo, lint y pruebas del proveedor e i18n en el contenedor de frontend (o localmente con `pnpm`):

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec frontend pnpm --filter frontend test src/companies/CompaniesProvider.test.tsx src/i18n/locales/locales.test.ts src/i18n/keys.test.ts
```

Deberías ver los 3 archivos de prueba en verde (`CompaniesProvider.test.tsx`, `locales.test.ts` y `keys.test.ts`).

Comprobación de tipos y lint:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml exec frontend pnpm --filter frontend typecheck && pnpm lint
```

## Líneas

386 (código y tests, sin `specs/` ni `.md`).

## Pendiente

- Validación estricta: falta el test de mutación de T-008 y T-009.
