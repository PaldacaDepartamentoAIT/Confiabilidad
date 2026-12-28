# Entrega E-06: Editor Markdown dual (`MarkdownEditor`) en `/companies/new`

Rama: `feat/organizaciones-editor-markdown`
PR contra: `feat/organizaciones`

## Qué se hizo

- Se creó el códec bidireccional seguro `frontend/src/components/markdownCodec.ts` para convertir Markdown ↔ HTML (títulos H1–H4, negrita, cursiva, listas con viñetas y vínculos `http://`, `https://` y `mailto:`), escapando HTML crudo y bloqueando esquemas inseguros como `javascript:`.
- Se creó el componente reutilizable `frontend/src/components/MarkdownEditor.tsx` y sus estilos `frontend/src/components/MarkdownEditor.css` siguiendo `docs/identidad-visual.md`:
  - Barra de herramientas con selector `Tt` (**Texto normal** y 4 niveles de título `H1`–`H4`), negrita, cursiva, lista con viñetas, vínculo y botón conmutador **`M`** (en modo Renderizado) / **`R`** (en modo Markdown).
  - Los botones de estilo de texto (`Tt`), negrita, cursiva y vínculo requieren texto seleccionado; si no hay selección, muestran una burbuja superior con el aviso **«Selecciona un texto antes»**.
  - El botón de vínculo abre un popover flotante encima del botón con campo **Enlace \*** (`Pegar un enlace`) y botón **Confirmar** (valida `http://`, `https://` o `mailto:`).
  - El botón de lista con viñetas inserta solo el punto (sin texto de ejemplo) y el códec conserva las líneas de viñeta vacías (`-` / `- `) al alternar entre modo `M` y modo `R`.
  - Modo **Renderizado** inicial (`contentEditable`) con edición en vivo y pegado seguro de texto Markdown.
  - Modo **Markdown** (`<textarea readOnly>` monoespaciado de solo lectura): permite ver, seleccionar y copiar el código `.md` generado sin modificarlo; los botones de formato quedan deshabilitados hasta volver al modo Renderizado con **`R`**.
- Se integró `MarkdownEditor` en `frontend/src/companies/CreateCompanyPage.tsx`, manteniendo la validación de hasta 5 000 caracteres.
- Se añadieron pruebas unitarias en `frontend/src/components/MarkdownEditor.test.tsx` y se actualizaron las de `frontend/src/companies/CreateCompanyPage.test.tsx`.

## Tareas

- **T-012** (Editor `MarkdownEditor` dual Renderizado ↔ Markdown en la creación).

## Cómo ejecutarlo y probarlo

### 1. Verificación en navegador

Levanta el frontend (o el entorno completo en el VPS):

```bash
docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up -d
```

Abre `/companies/new` con una sesión iniciada:

1. Escribe un nombre de organización.
2. En el campo **Descripción** (modo Renderizado por defecto), usa el menú `Tt` para insertar títulos (`H1`–`H4`), negrita, cursiva, lista con viñetas o vínculo, o pega texto Markdown (por ejemplo, `# Planta` y `**crítico**`). Deberías ver el formato aplicado en vivo.
3. Pulsa el botón **`M`** de la derecha. Deberías ver el código Markdown equivalente en un área monoespaciada.
4. Añade una línea `- Bomba A` y pulsa **`R`**. Deberías volver al modo Renderizado viendo el elemento de lista.
5. Crea la organización. Deberías ser redirigido a `/company/description` viendo el contenido renderizado.

### 2. Pruebas automatizadas, tipos y lint

```bash
pnpm --filter frontend typecheck
```

```bash
pnpm lint
```

```bash
pnpm --filter frontend test src/components/MarkdownEditor.test.tsx src/companies/CreateCompanyPage.test.tsx
```

Deberías ver 0 errores de tipos, 0 errores/warnings de lint y 6/6 pruebas aprobadas.
