# Entrega E-11 — Listas ordenadas en vivo y pruebas finales de validación

- **Feature:** `organizaciones`
- **Rama:** `feat/organizaciones-correcciones-validacion` (sale de `feat/organizaciones`)
- **PR:** pendiente de abrir
- **Líneas reales:** 134

## Qué se hizo

- **`T-025`:** Se añadió soporte en `applyLiveMarkdown` (`frontend/src/components/MarkdownEditor.tsx`) para convertir líneas que empiezan con `1. ` (o `N. `) en `<ol><li>` al escribir en modo Renderizado, sin reintroducir el botón de listas en la barra. Se completó `frontend/src/components/MarkdownEditor.test.tsx` verificando los 4 niveles `H1`–`H4`, escritura en vivo de `- `, `* ` y `1. `, y el texto visible `"M"` y `"R"` en el botón de cambio de modo.
- **`T-026`:** Se completó `frontend/src/companies/CompanyPage.test.tsx` verificando vínculos `http://` y `mailto:`, el estado vacío cuando `description` es `""`, nombre/correo/rol visibles en la tabla de miembros y el filtrado del buscador con coincidencias y sin coincidencias.

## Tareas

- `T-025` — Soportar listas ordenadas (`1. `) al escribir en modo Renderizado y completar pruebas de `MarkdownEditor`
- `T-026` — Completar pruebas de enlaces `http://`/`mailto:`, descripción vacía y miembros en `CompanyPage`

## Cómo ejecutarlo y probarlo

En el VPS, levanta los servicios si no están activos:

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d
```

Ejecuta la verificación automatizada en el frontend:

```bash
pnpm --filter frontend typecheck
```

```bash
pnpm lint
```

```bash
pnpm --filter frontend test src/components/MarkdownEditor.test.tsx src/companies/CompanyPage.test.tsx src/companies/CreateCompanyPage.test.tsx src/App.test.tsx
```

Deberías ver `typecheck` y `lint` sin errores, y los 87 tests en verde.

Verificación real en el navegador:

1. Abre `/companies/new` y comprueba que en la barra del editor aparece el botón **`M`** (y al pulsarlo cambia a **`R`**), sin botón de lista.
2. En modo Renderizado, escribe `1. Primer elemento` en una línea nueva: debería transformarse automáticamente en una lista numerada (`1.`).
3. Crea una organización sin descripción (`description` vacía) y abre `/company/description`: debería mostrar el aviso de descripción vacía (`Sin descripción registrada.`).
4. Crea otra organización con vínculos `http://...` y `mailto:...`, abre `/company/description` y comprueba que ambos enlaces son clicables; luego abre `/company/members` y filtra por el nombre del miembro comprobando que coincide y desaparece al buscar un texto inexistente.
