# Spec: organizaciones
Estado: aprobada
Aprobación: ligera
Validación: estricta

## Objetivo (por qué)

Los usuarios necesitan crear empresas (organizaciones) para trabajar colectivamente con otros
usuarios. Esta feature cubre el primer ciclo de vida visible: crear una organización con su nombre
y una descripción en Markdown, elegir cuál es la organización activa desde el menú de usuario
y consultar los datos de la organización activa en su propia página.

## Requisitos funcionales

### RF-001 Entrada de organizaciones en el menú de usuario
Cuando el usuario autenticado abra el menú de usuario, el sistema deberá mostrar una opción
«Manage organization» que permita desplegar un submenú de organizaciones.

### RF-002 Contenido del submenú de organizaciones
Cuando el usuario despliegue el submenú de organizaciones, el sistema deberá mostrar la lista de
organizaciones a las que pertenece, con la organización activa destacada visualmente, y las
acciones «Create organization» y «View active organization».

### RF-003 Estado vacío del submenú
Si el usuario no pertenece a ninguna organización, entonces el sistema deberá mostrar en el
submenú un estado vacío que lo indique, manteniendo disponible la acción «Create organization»,
y el resto de la aplicación seguirá funcionando como hasta ahora.

### RF-004 Cambio de organización activa
Cuando el usuario seleccione una organización del submenú, el sistema deberá mostrar la página de
detalle de esa organización y, si es distinta de la activa, establecerla como organización activa
y guardarla en el almacenamiento del navegador.

### RF-005 Restauración de la organización activa
Cuando el usuario recargue la aplicación, el sistema deberá restaurar como activa la organización
guardada en el almacenamiento del navegador, siempre que el usuario siga perteneciendo a ella. Si
la organización guardada ya no existe o el usuario no pertenece a ella, el sistema deberá
descartar el valor guardado y quedar sin organización activa, sin mostrar error.

### RF-006 Consulta de la organización activa
Cuando el usuario pulse la acción «View active organization», el sistema deberá mostrar la página
de detalle de la organización activa.

### RF-007 Acción de consulta sin organización activa
Donde no exista una organización activa, el sistema deberá ocultar la acción «View active
organization».

### RF-008 Nombre de la organización
El sistema deberá permitir crear una organización con un nombre obligatorio de 1 a 100 caracteres
(tras eliminar espacios al inicio y al final), y deberá permitir nombres duplicados entre
organizaciones.

### RF-009 Propiedades dinámicas en la creación (OBSOLETO)
Reemplazado por RF-017 y RF-018 en el cambio de alcance del 2026-12-17.

### RF-010 Validación del nombre
Si el nombre de la organización está vacío o supera los 100 caracteres, entonces el sistema
deberá rechazar la creación e indicar el error en el formulario.

### RF-011 Validación de propiedades dinámicas (OBSOLETO)
Reemplazado por RF-019 en el cambio de alcance del 2026-12-17.

### RF-012 Confirmación de la creación
Cuando el usuario confirme la creación con datos válidos, el sistema deberá crear la organización
con su descripción, asignar al creador como owner (dueño) y único miembro inicial, establecerla
como organización activa y mostrar su página de detalle.

### RF-013 Página de detalle de la organización
El sistema deberá mostrar en la página de detalle de la organización activa su nombre, un avatar
con sus iniciales y secciones navegables en orden: Descripción, Roles (vacía por ahora), Miembros
y Configuración (vacía por ahora). La descripción se renderizará desde Markdown (cuando exista) sin
interpretar HTML crudo y admitiendo solo vínculos con esquema http, https o mailto. La sección de
miembros mostrará el buscador y la lista de miembros con nombre, correo y rol, y podrá mostrar
como adelanto visual sin acción los controles de invitar miembros, selección de filas y menú de
acciones (ver rol y remover).

### RF-014 Acceso a la página sin organización activa
Si el usuario accede a la página de detalle sin tener una organización activa, entonces el sistema
deberá mostrar un estado vacío que lo indique con la acción de crear una organización.

### RF-015 Página de detalle única
El sistema deberá mantener una única página de detalle de organización, que mostrará siempre la
organización activa; no existirán páginas de detalle identificadas por organización.

### RF-016 Confirmación al abandonar el formulario con datos
Si el usuario intenta cambiar de organización o navegar fuera del formulario de creación habiendo
introducido datos sin confirmar, entonces el sistema deberá solicitar confirmación antes de
descartarlos.

### RF-017 Descripción de la organización
El sistema deberá permitir asociar a la organización una descripción opcional en formato Markdown
(`.md`) de hasta 5 000 caracteres.

### RF-018 Editor de descripción con modo renderizado y modo Markdown
El formulario de creación deberá incluir un editor para la descripción con:
- barra de herramientas con botones para insertar 4 tipos de título (H1 a H4), negritas, cursivas y
  vínculos (las listas siguen admitiéndose al escribir `- `, `* ` o `1. ` y al pegar `.md`);
- modo **Renderizado** (activo inicialmente), donde lo que se escribe, se formatea o se pega se
  muestra en vivo con el estilo final, y un botón **M** para cambiar al modo Markdown;
- modo **Markdown**, de solo lectura, donde todo el contenido se muestra como código `.md` en bruto
  (sin edición directa) y un botón **R** para volver al modo Renderizado;
- soporte para pegar texto `.md` directamente en el modo Renderizado manteniendo el formato.

### RF-019 Validación de la descripción
Si la descripción supera los 5 000 caracteres (en código Markdown), entonces el sistema deberá
rechazar la creación e indicar el error en el campo correspondiente.

### RF-020 Estado de la página reflejado en la URL
El sistema deberá reflejar en la URL la sección activa de la página de detalle de la organización
(`/company/description`, `/company/roles`, `/company/members` y `/company/settings`). Al acceder a
`/company`, deberá mostrar la sección de descripción y sincronizar la URL; recargar o usar los
controles de atrás/adelante del navegador deberá conservar o cambiar a la sección correspondiente.

## Supuestos

- S-01 No se establece límite de organizaciones por usuario; el límite de la descripción en
  Markdown queda fijado en 5 000 caracteres y la cuota de 50 MB de la documentación aplicará cuando
  existan propiedades con archivos adjuntos o imágenes.
- S-02 La organización activa se guarda por navegador/dispositivo; no se sincroniza entre
  dispositivos del mismo usuario.
- S-03 Los textos de la interfaz seguirán el idioma y las convenciones visuales existentes en la
  aplicación; los bocetos son solo referenciales.

## Fuera de alcance

- Lógica y acciones reales de invitar usuarios o gestionar miembros (añadir, quitar, cambiar roles)
  más allá del owner inicial (los controles visibles en la pestaña de miembros son solo adelantos
  visuales sin acción).
- Seguidores y cualquier métrica social.
- Edición del nombre o de la descripción de una organización ya creada.
- Eliminación de organizaciones (borrado lógico, suspensión y reactivación).
- Propiedades dinámicas (escalares, mapa, imagen, archivo descargable) y subida de adjuntos en el
  editor Markdown.
- Subida de logo o avatar de la organización.
- Panel de selección de empresas bloqueante para usuarios sin organización activa.
- Recursos asociados a una empresa (activos, taxonomía, etc.) y la comprobación de vínculo en
  cada petición en contexto de empresa.
- Auditoría de cambios de la empresa.

## Criterios de finalización

- Se puede recorrer desde la interfaz el proceso completo: abrir el menú de usuario, crear una
  organización con descripción en Markdown (alternando entre modo Renderizado y modo Markdown con
  los botones M/R, usando los botones de formato o pegando `.md`), ver su página de detalle con el
  Markdown renderizado, crear otra, cambiar la activa desde el submenú y volver a consultar la
  activa.
- La organización activa se mantiene tras recargar la aplicación.
- Las validaciones de nombre y descripción muestran sus errores correspondientes.
- Un usuario sin organizaciones ve el estado vacío y puede seguir usando la aplicación.
- Cada requisito funcional cuenta con pruebas automatizadas que lo verifican.
- Los comportamientos de backend de esta feature se pueden ejercitar sin frontend mediante
  pruebas, un comando de gestión o llamadas documentadas (P-03).

## Historial de cambios

- 2026-12-10 — Creación de la spec — RF: RF-001 a RF-014 — Estado: clarificado
- 2026-12-10 — Clarificación: detalle único de la activa, vínculos solo http/https, límites de
  valores por tipo, activa inválida se descarta, clic en la activa navega a su detalle, acción de
  consulta oculta sin activa, confirmación al abandonar el formulario y criterio P-03 — RF:
  RF-004, RF-005, RF-007, RF-011, RF-013, RF-015, RF-016 — Estado: clarificado
- 2026-12-17 — Cambio de alcance (`sdd-cambio`): se sustituyen las propiedades dinámicas (RF-009 y
  RF-011 marcados como OBSOLETO) por una descripción opcional en Markdown (RF-017, RF-018, RF-019)
  con editor dual Renderizado/Markdown (botones M y R) y renderizado en detalle — Estado: aprobada
- 2026-12-21 — Se añaden las pestañas vacías de Roles y Configuración (orden: Descripción, Roles,
  Miembros, Configuración) y se exige que la URL refleje la sección activa (`/company/description`,
  `/company/roles`, `/company/members`, `/company/settings`) — RF: RF-013, RF-020 — Estado: aprobada
- 2026-12-22 — El modo Markdown del editor pasa a ser de solo lectura y el pegado de `.md` aplica
  en modo Renderizado — RF: RF-018 — Estado: aprobada
- 2026-12-23 — Se conservan como adelantos visuales sin acción los controles de la pestaña de
  miembros (botón «Invitar miembros», selección de filas y menú de acciones) — RF: RF-013 —
  Estado: aprobada
- 2026-12-28 — Se confirma eliminar el botón de listas de la barra del editor Markdown y no añadirlo
  en `T-020` (las listas se conservan al escribir o pegar `.md`) — RF: RF-018 — Estado: aprobada
- 2026-12-28 — Validación: cerrada con riesgo residual aceptado — Riesgos: en la suite paralela
  completa `pnpm --filter frontend test`, el test monolítico `renders Markdown description safely,
  switches tabs to members, and clears active on 404` (`frontend/src/companies/CompanyPage.test.tsx`)
  superó el timeout de 5 000 ms (5 813 ms; 1 452 ms en ejecución aislada), dejando pendiente en
  suite completa la cobertura de `RF-013`, `RF-020` y la limpieza ante `404` de `RF-005`, con
  riesgo de falsos fallos intermitentes en CI aunque la funcionalidad cumple la spec (49/49 tests
  de `apps/companies/` en verde en backend; 971/972 en frontend; CLI `manage.py company` verificado)
