# Spec: organizaciones
Estado: aprobada
Aprobación: ligera
Validación: estricta

## Objetivo (por qué)

Los usuarios necesitan crear empresas (organizaciones) para trabajar colectivamente con otros
usuarios. Esta feature cubre el primer ciclo de vida visible: crear una organización con su nombre
y propiedades dinámicas escalares, elegir cuál es la organización activa desde el menú de usuario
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

### RF-009 Propiedades dinámicas en la creación
El sistema deberá permitir añadir y quitar propiedades dinámicas en el formulario de creación,
cada una con nombre, tipo y valor, siendo los tipos disponibles: texto, entero, decimal, correo y
vínculo.

### RF-010 Validación del nombre
Si el nombre de la organización está vacío o supera los 100 caracteres, entonces el sistema
deberá rechazar la creación e indicar el error en el formulario.

### RF-011 Validación de propiedades dinámicas
Si el nombre de una propiedad está vacío o duplicado dentro de la misma organización, o su valor
está vacío o no es válido para su tipo, entonces el sistema deberá rechazar la creación e indicar
la propiedad y el error correspondiente. Se consideran valores válidos: texto de hasta 500
caracteres; entero en el rango de 32 bits con signo (−2 147 483 648 a 2 147 483 647); decimal de
doble precisión; correo de hasta 500 caracteres con formato de correo válido; y vínculo con
formato de URL absoluta cuyo esquema sea http o https.

### RF-012 Confirmación de la creación
Cuando el usuario confirme la creación con datos válidos, el sistema deberá crear la organización
con sus propiedades, asignar al creador como owner (dueño) y único miembro inicial, establecerla
como organización activa y mostrar su página de detalle.

### RF-013 Página de detalle de la organización
El sistema deberá mostrar en la página de detalle de la organización activa su nombre, un avatar
con sus iniciales, la lista de sus propiedades dinámicas (nombre, tipo y valor) y la lista de sus
miembros con nombre, correo y rol.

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

## Supuestos

- S-01 No se establece límite de organizaciones por usuario ni de número de propiedades escalares
  por organización; la cuota de 50 MB de la documentación se aplicará cuando existan propiedades
  de tipo imagen o archivo.
- S-02 La organización activa se guarda por navegador/dispositivo; no se sincroniza entre
  dispositivos del mismo usuario.
- S-03 Los textos de la interfaz seguirán el idioma y las convenciones visuales existentes en la
  aplicación; los bocetos son solo referenciales.

## Fuera de alcance

- Invitar usuarios y cualquier gestión de miembros (añadir, quitar, cambiar roles) más allá del
  owner inicial.
- Seguidores y cualquier métrica social.
- Edición del nombre o de las propiedades de una organización ya creada.
- Eliminación de organizaciones (borrado lógico, suspensión y reactivación).
- Propiedades dinámicas de tipo mapa, imagen y archivo descargable, y la cuota de 50 MB.
- Subida de logo o avatar de la organización.
- Panel de selección de empresas bloqueante para usuarios sin organización activa.
- Recursos asociados a una empresa (activos, taxonomía, etc.) y la comprobación de vínculo en
  cada petición en contexto de empresa.
- Auditoría de cambios de la empresa.

## Criterios de finalización

- Se puede recorrer desde la interfaz el proceso completo: abrir el menú de usuario, crear una
  organización con propiedades dinámicas, ver su página de detalle, crear otra, cambiar la activa
  desde el submenú y volver a consultar la activa.
- La organización activa se mantiene tras recargar la aplicación.
- Las validaciones de nombre y propiedades muestran sus errores correspondientes.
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
