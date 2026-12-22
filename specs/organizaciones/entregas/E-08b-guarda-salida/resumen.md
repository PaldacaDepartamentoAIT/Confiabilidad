# Entrega E-08b — Guardas de navegación y confirmación al abandonar `/companies/new`

- **Feature:** `organizaciones`
- **Rama:** `feat/organizaciones-guarda-salida` (sale de `feat/organizaciones`)
- **PR:** pendiente de abrir
- **Líneas reales:** 226

## Qué se hizo

- Se añadieron guardas de navegación en el enrutador (`frontend/src/routing/router.ts`) mediante `registerNavigationGuard` y `canNavigate`, capaces de bloquear tanto `navigate()` como eventos `popstate` (restaurando la URL anterior).
- El router sincroniza `lastLocation` al registrar la primera guarda, omite la guarda cuando la ruta destino coincide con la actual y permite diferir acciones previas (`beforeCommit`) para que `OrganizationsUserMenu.tsx` solo active la nueva organización si la navegación se confirma.
- Se creó el hook `useUnsavedChangesGuard` (`frontend/src/companies/useUnsavedChangesGuard.ts`), que registra la guarda del router para abrir `ConfirmDialog` cuando hay cambios sin guardar, escucha `beforeunload` para recarga o cierre de pestaña y expone `allowNextNavigation()` para redirigir sin pedir confirmación tras crear con éxito.
- Se integró `useUnsavedChangesGuard` y `ConfirmDialog` en `CreateCompanyPage.tsx`, junto con sus textos en `es`, `en` y `pt-BR`.

## Tareas

- `T-015` — Guardas de navegación en el router
- `T-016` — Confirmación al abandonar la creación con datos sin confirmar (conexión con `ConfirmDialog`)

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
pnpm --filter frontend test src/routing/router.test.ts src/companies/CreateCompanyPage.test.tsx src/companies/OrganizationsUserMenu.test.tsx src/i18n/keys.test.ts src/i18n/locales/locales.test.ts src/App.test.tsx
```

Deberías ver `typecheck` y `lint` sin errores, y los tests en verde.

Verificación real en el navegador:

1. Abre `/companies/new` con el formulario vacío e intenta ir a `/company` o a otra ruta. Deberías navegar directamente sin mostrar el modal.
2. Vuelve a `/companies/new`, escribe un nombre (por ejemplo, `Planta Norte`) o algo en la descripción sin enviar.
3. Intenta navegar a otra ruta, cambiar de organización desde el menú de usuario o pulsar atrás en el navegador. Deberías ver el diálogo personalizado `ConfirmDialog` con `fade-in` sobre la cortina semitransparente («¿Salir sin guardar?»).
   - Si pulsas «Cancelar», «×», `Escape` o haces clic fuera de la caja, el diálogo hace `fade-out` y permaneces en `/companies/new` con tus datos y sin cambiar la organización activa.
   - Si pulsas «Salir», navegas al destino (y se activa la organización elegida si venías del menú).
4. Con datos sin guardar en `/companies/new`, intenta recargar la página (`F5` o `Ctrl+R`). El navegador debería mostrar el aviso nativo de `beforeunload`.
5. Envía el formulario con un nombre válido. Deberías ser redirigido a `/company` sin que aparezca ninguna confirmación.
