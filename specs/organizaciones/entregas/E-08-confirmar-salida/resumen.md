# Entrega E-08 — Diálogo personalizado de confirmación (`ConfirmDialog`)

- **Feature:** `organizaciones`
- **Rama:** `feat/organizaciones-confirmar-salida` (sale de `feat/organizaciones`)
- **PR:** pendiente de abrir
- **Líneas reales:** 339

## Qué se hizo

- Se creó el componente reutilizable `ConfirmDialog` (`frontend/src/components/ConfirmDialog.tsx` y `frontend/src/components/ConfirmDialog.css`) sobre `<dialog>` en portal (`document.body`), siguiendo `docs/identidad-visual.md`:
  - Cortina semitransparente (`rgba(0, 0, 0, 0.5)`) y caja centrada (`440 px` máx., fondo `--bg`, borde `1 px` en `--gray`, radio `4 px`).
  - Animación de entrada (`fade-in` de `0,2 s`) y salida (`fade-out` de `0,2 s` antes de desmontar, respetando `prefers-reduced-motion: reduce`) en cortina y caja.
  - Título, botón de cierre `×`, mensaje y botones de acción (`Button` secundario y principal); cierra con cancelar, `×`, `Escape` o clic en la cortina, bloquea el scroll mientras está abierto y restaura el foco al cerrar.
- Se expuso una demostración interactiva («Abrir confirmación») en `/showcase` (`frontend/src/showcase/sections/DocumentSection.tsx`) para poder probar el componente en navegador.

## Tareas

- Parte visual de `T-016` (`ConfirmDialog`); la conexión con las guardas del router (`T-015` y resto de `T-016`) pasa a `E-08b` tras dividir la entrega para no superar el límite de líneas por PR.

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
pnpm --filter frontend test src/components/ConfirmDialog.test.tsx src/App.test.tsx
```

Deberías ver `typecheck` y `lint` sin errores, y los tests en verde.

Verificación real en el navegador:

1. Abre `/showcase` en el navegador y busca la sección «Documento en un modal».
2. Pulsa el botón «Abrir confirmación». Deberías ver aparecer con `fade-in` la cortina semitransparente y la caja centrada con título «¿Salir sin guardar?», mensaje y botones «Cancelar» y «Salir».
3. Pulsa «Cancelar», «×», «Salir», `Escape` o haz clic fuera de la caja en la cortina: el diálogo debe desaparecer suavemente con `fade-out` sin errores.
