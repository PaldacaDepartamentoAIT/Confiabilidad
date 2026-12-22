# Entrega E-08 — Confirmación al abandonar la creación con datos sin confirmar

- **Feature:** `organizaciones`
- **Rama:** `feat/organizaciones-confirmar-salida` (sale de `feat/organizaciones`)
- **PR:** pendiente de abrir
- **Líneas reales:** 474 (excepción ≤ 500: junta las guardas del router de `T-015` con el componente `ConfirmDialog` reutilizable y su integración en `CreateCompanyPage` de `T-016` para mantener el corte vertical verificable)

## Qué se hizo

- Se añadieron guardas de navegación en el enrutador (`frontend/src/routing/router.ts`) mediante `registerNavigationGuard` y `canNavigate`, capaces de bloquear tanto `navigate()` como eventos `popstate` (restaurando la URL anterior), además de diferir acciones previas al cambio (como activar otra organización en `OrganizationsUserMenu.tsx`) hasta que la navegación se confirme.
- Al registrar la primera guarda, el router sincroniza `lastLocation` con la ubicación actual de `window.location` y omite confirmaciones cuando la ruta destino coincide con la actual.
- Se creó el componente reutilizable `ConfirmDialog` (`frontend/src/components/ConfirmDialog.tsx` y `frontend/src/components/ConfirmDialog.css`) sobre `<dialog>` en portal con cortina semitransparente (`rgba(0, 0, 0, 0.5)`), caja centrada siguiendo `docs/identidad-visual.md`, botón de cierre, cierre con Escape o clic en la cortina, bloqueo de scroll mientras está abierto y restauración del foco al cerrar.
- Se creó el hook `useUnsavedChangesGuard` (`frontend/src/companies/useUnsavedChangesGuard.ts`), que registra la guarda del router para abrir `ConfirmDialog` cuando hay cambios sin guardar y escucha `beforeunload` para recargas o cierre de pestaña, devolviendo `allowNextNavigation()` para permitir la redirección tras crear la organización con éxito.
- Se integró `ConfirmDialog` en `CreateCompanyPage.tsx` con sus textos traducidos (`es`, `en`, `pt-BR`).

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
pnpm --filter frontend test src/components/ConfirmDialog.test.tsx src/routing/router.test.ts src/companies/CreateCompanyPage.test.tsx src/companies/OrganizationsUserMenu.test.tsx src/i18n/keys.test.ts src/i18n/locales/locales.test.ts src/App.test.tsx
```

Deberías ver `typecheck` y `lint` sin errores, y los 63 tests en verde.

Verificación real en el navegador:

1. Abre `/companies/new` con el formulario vacío e intenta ir a `/company` o a otra ruta. Deberías navegar directamente sin mostrar el modal.
2. Vuelve a `/companies/new`, escribe un nombre (por ejemplo, `Planta Norte`) o algo en la descripción sin enviar.
3. Intenta navegar a otra ruta, cambiar de organización desde el menú de usuario o pulsar atrás en el navegador. Deberías ver la cortina semitransparente sobre la pantalla y una caja centrada con el título «¿Salir sin guardar?», el mensaje de confirmación y los botones «Cancelar» y «Salir».
   - Si pulsas «Cancelar», «×», `Escape` o haces clic fuera de la caja (en la cortina), permaneces en `/companies/new` con tus datos intactos y sin cambiar la organización activa.
   - Si pulsas «Salir», navegas al destino (y se activa la organización elegida si venías del menú).
4. Con datos sin guardar en `/companies/new`, intenta recargar la página (`F5` o `Ctrl+R`). El navegador debería mostrar el aviso nativo de `beforeunload`.
5. Envía el formulario con un nombre válido. Deberías ser redirigido a `/company` sin que aparezca ninguna confirmación.
