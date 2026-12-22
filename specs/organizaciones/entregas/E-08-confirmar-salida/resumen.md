# Entrega E-08 — Confirmación al abandonar la creación con datos sin confirmar

- **Feature:** `organizaciones`
- **Rama:** `feat/organizaciones-confirmar-salida` (sale de `feat/organizaciones`)
- **PR:** pendiente de abrir
- **Líneas reales:** pendiente de medir al hacer commit

## Qué se hizo

- Se añadieron guardas de navegación en el enrutador (`frontend/src/routing/router.ts`) mediante `registerNavigationGuard` y `canNavigate`, capaces de bloquear tanto `navigate()` como eventos `popstate` (restaurando la URL anterior y deteniendo la propagación).
- Al registrar la primera guarda, el router sincroniza `lastLocation` con la ubicación actual de `window.location`.
- Se creó el hook `useUnsavedChangesGuard` (`frontend/src/companies/useUnsavedChangesGuard.ts`), que registra la guarda del router (`window.confirm`) y un listener `beforeunload` cuando hay cambios sin guardar, y devuelve `allowNextNavigation()` para permitir la redirección programática tras guardar con éxito.
- Se integró `useUnsavedChangesGuard` en `CreateCompanyPage.tsx` usando la clave i18n `companies.unsavedLeaveConfirm`, de modo que:
  - Sin datos en el formulario, no se pide confirmación.
  - Con datos sin confirmar (nombre o descripción), se pide confirmación al navegar dentro de la app, al cambiar de organización desde el menú, con atrás/adelante del navegador o al recargar/cerrar la pestaña.
  - Tras crear la organización correctamente, se llama a `allowNextNavigation()` antes de navegar a `/company` para no mostrar la confirmación.

## Tareas

- `T-015` — Guardas de navegación en el router
- `T-016` — Confirmación al abandonar la creación con datos sin confirmar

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
pnpm --filter frontend test src/routing/router.test.ts src/companies/CreateCompanyPage.test.tsx src/App.test.tsx
```

Deberías ver `typecheck` y `lint` sin errores, y los 52 tests en verde.

Verificación real en el navegador:

1. Abre `/companies/new` con el formulario vacío e intenta ir a `/company` o a otra ruta. Deberías navegar directamente sin diálogo de confirmación.
2. Vuelve a `/companies/new`, escribe un nombre (por ejemplo, `Planta Norte`) o algo en la descripción sin enviar.
3. Intenta navegar a otra ruta (o cambiar de organización desde el menú de usuario o pulsar atrás en el navegador). Deberías ver el diálogo de confirmación del navegador.
   - Si cancelas, permaneces en `/companies/new` con tus datos intactos.
   - Si aceptas, navegas a la ruta destino.
4. Con datos sin guardar en `/companies/new`, intenta recargar la página (`F5` o `Ctrl+R`). El navegador debería mostrar el aviso de `beforeunload`.
5. Envía el formulario con un nombre válido. Deberías ser redirigido a `/company` sin que aparezca ninguna confirmación.
