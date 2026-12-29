# AGENTS.md — Confiabilidad

## Proyecto
Herramienta (web y de escritorio) para la gestión de activos en instalaciones
industriales, basada en la filosofía de Confiabilidad Operacional.

Stack: Django REST Framework + Channels (WebSocket) + Celery/Redis en el backend;
React + TypeScript (Vite) en el frontend web; Tauri (Rust) como cliente de escritorio
que envuelve la app web. Todo dockerizado; secretos de producción cifrados con SOPS + age.

## Estructura
- `backend/`  — Django + DRF + Channels + Celery.
- `frontend/` — única app React (Vite). Toda la UI vive aquí.
- `desktop/`  — Tauri (Rust); carga el dev server / build de `frontend/`, no duplica React.
- `docker/`   — docker-compose y entrypoints.
- `secrets/`  — variables de entorno cifradas con SOPS/age.
- `specs/`    — artefactos SDD (ver Rutas).
- `docs/`     — documentación transversal del proyecto que no pertenece a una feature (por ejemplo, `docs/identidad-visual.md`).

## Comandos
Entorno reproducible con Docker (fuente de verdad):
- Levantar todo: `docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml up`
- **Comandos de prueba (obligatorio):** todo comando `docker compose` de prueba (tanto para levantar servicios, reiniciar contenedores o leer logs como en los comandos `exec` de resúmenes, guías de prueba y mensajes al usuario) debe incluir siempre `-f docker/docker-compose.yml -f docker/docker-compose.remote.yml`.
- Backend (dentro del contenedor o venv): `python manage.py runserver` (HTTP) / servidor ASGI para WebSocket
- Celery worker: `celery -A config worker -l info`
- Celery beat: `celery -A config beat -l info`
- Frontend web: `pnpm --filter frontend dev`
- Desktop (Tauri): `pnpm --filter desktop tauri dev`

Tests:
- Backend: `pytest`
- Frontend: `pnpm --filter frontend test`  (Vitest)

Tipos:
- Backend: `cd backend && mypy .`  (modo estricto; la configuración está en `backend/pyproject.toml`)
- Frontend/Desktop: `pnpm --filter frontend typecheck`  (`tsc --noEmit`, modo strict)

Lint / formato:
- Backend: `cd backend && ruff check . && black .` (desde `backend/`, como el CI)
- Frontend/Desktop TS: `pnpm lint` (ESLint) y `pnpm format` (Prettier)
- Rust: `cargo fmt` y `cargo clippy`

Secretos:
- Desarrollo: `.env` local (gitignoreado) con valores de dev; `.env.example` versionado
  como plantilla (claves sin valores reales). Docker Compose lo carga con `env_file:`.
- Producción: secretos reales cifrados con SOPS + age. Editar: `sops secrets/prod.enc.yaml`.
- `.env` nunca se commitea; en el repo solo van archivos `*.enc.*` cifrados y `.env.example`.

## Estilo y convenciones
- Código en inglés, según la convención de cada lenguaje:
  - Python: PEP 8, snake_case, tipado estático (mypy estricto).
  - TS/React: camelCase, componentes en PascalCase, TypeScript en modo strict, ESLint + Prettier.
  - Rust: convención estándar (snake_case), rustfmt + clippy.
- Comentarios en español, solo si son imprescindibles para entender el proceso
  o si el usuario los pide. Nada de comentarios obvios.
- Los mensajes de error y los textos que el código devuelve (por ejemplo, en `ValidationError`
  o en excepciones) se escriben en inglés, marcados para traducción con `gettext_lazy`.
- Estructura y código limpios: cada carpeta (backend / frontend / desktop) es
  independiente y no invade a las demás.
- Comandos para ejecutar: en cualquier texto (resúmenes, archivos `HUMAN_TODO.md`, `README.md`,
  descripciones de PR y mensajes al usuario), cada comando que alguien deba ejecutar va en su
  propio bloque de código (```` ```bash ````), separado del texto, completo y listo para copiar y
  pegar.
  - Sin abreviaturas ni alias definidos en el texto (nada de `M`, `C` o `R`).
  - Sin el resultado esperado dentro del bloque ni explicaciones en la misma línea: el resultado
    va fuera, en la frase siguiente («Deberías ver…»).
  - Un valor que solo se conoce al ejecutar un paso anterior se escribe en mayúsculas entre
    ángulos (`<PUBLIC_ID>`), y la frase anterior al bloque dice de dónde sale.
  - Mencionar un comando dentro de una frase, sin pedir que se ejecute, no lo convierte en uno
    para copiar.

## Ramas (branches)
- Formato: `tipo/descripcion-corta` — todo en minúsculas, sin espacios, palabras
  separadas con guiones medios (por ejemplo, `feat/websocket-alertas`).
- Prefijos permitidos:
  - `feat/` — nueva funcionalidad
  - `fix/` — corrección de bug
  - `refactor/` — cambios internos sin alterar comportamiento
  - `docs/` — documentación
  - `test/` — tests
  - `chore/` — mantenimiento (dependencias, config, CI)
  - `hotfix/` — corrección urgente en producción
  - `spike/` — investigación técnica acotada que responde una pregunta; el entregable es
    una decisión escrita, no una funcionalidad
  - `poc/` — prototipo mínimo que demuestra que un enfoque ya elegido funciona de extremo
    a extremo

## Commits
- Formato: `tipo: breve descripción del cambio` — en minúsculas y directo al grano,
  sin punto final (por ejemplo, `feat: añade canal websocket de alertas`).
- Tipos permitidos (alineados con los prefijos de rama):
  - `feat` — nueva funcionalidad
  - `fix` — corrección de bug
  - `refactor` — cambios internos sin alterar comportamiento
  - `docs` — documentación
  - `test` — tests
  - `chore` — mantenimiento (dependencias, config, CI)
  - `hotfix` — corrección urgente en producción
  - `style` — formato/estilo sin cambios de lógica (lint, espacios)
  - `perf` — mejoras de rendimiento
  - `spike` — investigación técnica acotada (ver prefijo `spike/`)
  - `poc` — prototipo mínimo de un enfoque ya elegido (ver prefijo `poc/`)
- Cada commit debe ser atómico: un único objetivo por commit. No mezcles cambios
  sin relación entre sí; sepáralos en commits distintos.
- Al trabajar desde la versión web (sesión remota), cada commit se sube al remoto justo
  después de hacerlo (`git push -u origin <rama>`): el entorno es efímero y lo que no se
  sube se pierde al cerrarse la sesión. Si el push falla, se anota en el `HUMAN_TODO.md` de la spec activa
  (o en el de la raíz si el trabajo no pertenece a ninguna spec).

## Reglas
- Lee `specs/constitution.md` y la spec activa antes de tocar código.
- Antes de diseñar o modificar cualquier interfaz (pantallas, componentes o estilos de `frontend/` o `desktop/`), lee `docs/identidad-visual.md` y síguelo. Si un caso no está cubierto o hace falta desviarse, pregunta al usuario y, con su decisión, actualiza el documento.
- En todas las pantallas del frontend, la URL debe reflejar los estados navegables de la página (por ejemplo, pestañas o secciones como `/company/description`, `/company/roles`, `/company/members`, `/company/settings`), de modo que cada estado sea enlazable, recargable y navegable con el historial del navegador (adelante/atrás).
- Al hablar con el usuario, cada identificador (`T-002`, `RF-005`, `D-03`, `S-06`, `C-01`,
  `M-02`, `CF-1`, `P-04`…) va acompañado de su título o de una descripción breve la primera vez
  que aparece en cada mensaje; por ejemplo: «T-002 (código, identificador público y huella)».
- No te acredites como agente/IA en ninguna parte: ni en mensajes de commit
  (sin `Co-Authored-By` ni firmas), ni en descripciones de PR, ni en comentarios
  o partes visibles del código. El autor de los commits que fija el entorno (la identidad de git)
  queda fuera de esta regla. Si una herramienta añade una firma a la descripción de un PR, se quita.
- Secretos: en desarrollo se usa `.env` local (gitignoreado) con valores de dev;
  en producción los secretos reales van cifrados con SOPS + age. Jamás commitear
  credenciales ni `.env`; solo archivos cifrados `*.enc.*` y el `.env.example`.
  No descifrar secretos de producción fuera del despliegue.
- Todo cambio de backend debe poder ejercitarse y reproducirse sin frontend:
  vía `pytest`, un management command (`manage.py …`), la API navegable de DRF
  o una llamada documentada (httpie/curl). Las tareas Celery y los canales
  WebSocket deben poder dispararse desde CLI para su verificación.
- No añadir dependencias nuevas ni servicios sin preguntar.
- Evitar `sdd-cambio` en una feature distinta de la activa salvo que sea imprescindible. Antes,
  buscar una solución dentro de la feature activa: usar funciones públicas que ya existen o
  reorganizar código sin cambiar su comportamiento. Si aun así hace falta, explicar al usuario por
  qué, con el coste de la mejor alternativa que no lo necesita, y esperar su decisión.
- Cualquier acción que requiera intervención humana (credenciales, claves, binarios,
  instalaciones locales, decisiones de infraestructura) se anota como checklist en vez de
  dejarla solo en la conversación:
  - si es necesaria para completar una feature, en `specs/<feature>/HUMAN_TODO.md` (se crea con la
    primera acción). Si se resuelve cambiando otra feature, va en la de esa otra, y la feature
    donde nació la referencia sin duplicarla; si la necesitan varias, va en la primera que la
    necesitó y las demás la referencian;
  - si no pertenece a ninguna spec (por ejemplo, una rama `chore/` sin feature), en el
    `HUMAN_TODO.md` de la raíz.
- Respetar los límites de carpetas: no compartir código entre backend y frontend
  salvo por la API (DRF/WebSocket).
- Al terminar una feature, crea `specs/<feature>/resumen.md` con **qué se hizo** y **cómo un
  usuario corriente puede probarlo** (pasos concretos, ejecutables). Cuando algo de esa feature
  cambie, actualiza su resumen para que siempre refleje el estado real.
- Cada concepto que le genere dudas al usuario durante una feature se documenta en una sección
  **"Marco teórico"** de su `resumen.md`, explicado de forma accesible (qué es y por qué importa),
  para que quede como referencia reutilizable.
- Al completar cada entrega, antes de preguntar si se abre su PR, crea
  `specs/<feature>/entregas/E-XX-<descripcion>/resumen.md` (la descripción es el sufijo de su rama)
  con **qué se hizo**, las **tareas** que la completaron (ID, título y commit; el detalle sigue en
  `tasks.md` y no se copia), **cómo ejecutarlo y probarlo** (pasos concretos y ejecutables, como en
  el resumen de la feature), sus líneas reales y su PR cuando exista. **La sección de cómo probarlo
  debe incluir obligatoriamente al menos una verificación de funcionalidad real que no sea la suite
  de tests: un management command con su salida esperada, una llamada documentada a httpie/curl con
  la respuesta esperada, o algo visible en el navegador o la app (interfaz o consola). Ejecutar
  solo tests automatizados no basta como demostración; si una entrega no puede ofrecer ninguna
  verificación real, hay que replantearla: es señal de que quedó cortada por capas.** Si durante la
  entrega surgió un concepto que generó dudas, se explica también en su **"Marco teórico"**. Cuando
  algo de la entrega cambie (por ejemplo, en la revisión de su PR), actualiza su resumen.
- **Tamaño de los PR.** Cada PR es una entrega: un incremento que el usuario puede probar por sí
  mismo, y toda entrega incluye obligatoriamente una verificación de funcionalidad real — un
  management command, una llamada httpie/curl, algo visible en el navegador o la app, o una consola
  CMD — no solo la suite de tests (`pytest`); no supera `sdd.max_lineas_pr`. Si la feature no cabe en un PR, `sdd-tareas` agrupa sus tareas en entregas
  (`E-01`, `E-02`…), cada una con su rama y su PR. Cada entrega es un *vertical slice* (corte
  vertical): atraviesa todas las capas que necesita (modelo, servicio, API y, si aplica, UI) para
  que un comportamiento funcione de extremo a extremo. Nunca se divide por capas horizontales (un
  PR solo con modelos, otro solo con serializadores), porque esos PR no se pueden probar. Cada
  entrega deja la rama de integración en verde y no expone en rutas ni en la UI nada que aún no
  funcione. **Cuando una entrega cree o modifique pantallas o componentes visuales, debe exponerlos
  para que el usuario pueda verlos en el navegador o en la app (conectados en su ruta o en
  `/showcase`) dentro de esa misma entrega; nunca se entregan pantallas o componentes visuales «sin
  ruta» o invisibles para conectarlos en una entrega posterior.** Una entrega puede llegar a
  `sdd.max_lineas_pr_excepcion` solo con una línea `Excepción:` que explique por qué no se puede
  dividir; por encima, se divide o decide el usuario.
  Si una entrega ya implementada rebasa `sdd.max_lineas_pr`, se divide en dos (`E-XX` y `E-XXb`)
  sin volver a preguntar, procurando que ambas muestren algo de funcionalidad (algo que se pueda
  ver o probar) y no solo una la parte visible y la otra la parte interna.
  La siguiente rama sale de la rama de integración **solo después de que la entrega anterior se
  haya fusionado (merge) en ella**; nunca se continúa con la entrega o tarea siguiente sin que se
  haya hecho merge de la anterior (no se crean PR apilados). La descripción de cada PR incluye
  «Cómo probarlo» con pasos ejecutables.
- **Rama de integración.** Cada feature tiene una rama de integración, `feat/<feature>`, que sale
  de `main` antes de su primera entrega. Las ramas de las entregas (`feat/<feature>-<descripcion>`)
  salen de ella y sus PR van contra ella, nunca contra `main`. Con todas las entregas fusionadas,
  `sdd-validar` valida la feature sobre la rama de integración; solo con veredicto CUMPLIDA (o con
  el cierre con riesgo residual que acepte el usuario) se abre el PR de la rama de integración a
  `main`, que fusiona el usuario. Ese PR final no tiene límite de líneas, porque sus entregas ya se
  revisaron una a una, y su descripción enlaza el PR y el resumen de cada entrega. Si `main` avanza
  mientras dura la feature, se fusiona `main` en la rama de integración (merge, nunca rebase) y los
  conflictos se resuelven allí. Si la feature tiene una sola entrega, su rama es la propia rama de
  integración: se valida en ella y su PR va a `main`.
- **Modos de aprobación.** Cada feature declara el suyo en `spec.md`, justo debajo de `Estado:`,
  con la línea `Aprobación: fuerte | ligera`. `sdd-spec` lo pregunta antes de la entrevista; los
  demás agentes y sesiones leen esa línea y la respetan sin volver a preguntar. Si falta, el modo
  es fuerte. Solo cambia si el usuario lo pide de forma explícita, y el cambio se anota en el
  historial de la spec.
  - **Modo fuerte.** Aprobar una idea o decisión **no** aprueba su **redacción**. Antes de aplicar
    cualquier cambio de texto o código (spec, plan, tareas, resumen, documentación o código),
    preséntalo al usuario y ofrécele dos opciones: **Aceptar** o **Rechazar**. Si lo rechaza,
    permítele introducir una corrección y vuelve a presentar la versión corregida. **No continúes
    con el flujo de trabajo hasta que el usuario apruebe explícitamente.** Se implementa una tarea
    cada vez y se detiene tras cada una.
  - **Modo ligero.** Siguen necesitando aprobación explícita, y nunca se aprueban solos: la spec
    (tras `sdd-clarificar`), el plan, la lista de tareas y cualquier cambio en ellos (`sdd-cambio`
    con su análisis de impacto, y toda tarea nueva, sea por un bug, un mutante o la validación).
    Todo lo demás es automático: `sdd-implementar` encadena las tareas sin pedir aprobación de cada
    diff, y al terminarlas (con todas las entregas fusionadas en la rama de integración) se lanza
    `sdd-validar` cuando corresponda según el nivel de validación de la spec. Los textos que se escriben sin Aceptar/Rechazar
    (`resumen.md`, los resúmenes de entrega, el `HUMAN_TODO.md` de la feature, las marcas y decisiones de
    `tasks.md`, la entrada de validación)
    se listan en el informe final. El código se revisa en el PR de cada entrega, que solo se abre si el
    usuario lo confirma. Paradas obligatorias (detente y pregunta; resuelta la parada, la cadena sigue en modo
    ligero sin volver a preguntar):
    - ambigüedad o contradicción en la spec;
    - una decisión de seguridad o de diseño que la spec o el plan no cubren;
    - una desviación del plan o la necesidad de tocar un módulo fuera de su alcance;
    - superar `sdd.max_archivos_tarea` sin una `Excepción:` en la tarea;
    - superar `sdd.max_lineas_pr` en una entrega sin una `Excepción:`;
    - completar una entrega: se crea su resumen de entrega, se informa de sus líneas reales y de cómo
      probarla, se abre (o prepara) su PR y **se espera a que el usuario haga merge en la rama de
      integración** antes de continuar con la entrega o tarea siguiente;
    - añadir dependencias, servicios o infraestructura;
    - un mutante que sobrevive sin un arreglo claro: un test dentro de los archivos de la tarea que
      lo mate sin afirmar nada que no esté en la spec o el plan. Un mutante equivalente se anota en
      el informe y no detiene;
    - un veredicto de validación distinto de CUMPLIDA: las tareas de corrección y el cierre con
      riesgo residual los decide el usuario;
    - abrir el PR de la rama de integración a `main`: se pregunta siempre, también tras CUMPLIDA.
  - **Qué se muestra al pedir una aprobación (en ambos modos).** No se pide aprobar nada que el
    usuario no haya visto. Antes de cada aprobación, el texto completo que se aprueba (o, si se
    modifica algo existente, cada cambio con su versión anterior y la nueva) va **en el propio
    mensaje** de la conversación: no basta con un archivo adjunto, la salida de una herramienta ni
    un resumen. Si es demasiado largo para un mensaje, se divide en partes y se aprueba parte por
    parte. Un resumen puede acompañar al texto, nunca sustituirlo. Si el usuario dice que no ha
    visto lo que se le pide aprobar, esa aprobación no cuenta: se vuelve a mostrar y se vuelve a
    preguntar. La pregunta de aprobación se hace en ese mismo mensaje, como texto final, y no con
    una ventana de opciones que pueda ocultar lo que hay que aprobar.
  - **En ambos modos** se mantienen las reglas de ramas y commits, no acreditarse como IA,
    `HUMAN_TODO.md`, el `resumen.md` con marco teórico y los requisitos del nivel de validación
    elegido para la feature (`Validación:` en `spec.md`).
- **Niveles de riesgo y validación.** Tras clarificar una feature en `sdd-clarificar` (y tras
  clarificar un cambio con `sdd-cambio` si varía su impacto), se evalúa el nivel de riesgo y se
  pregunta al usuario qué nivel de validación corresponde en formato de selección, colocando primero
  y con `(Recomendada)` al final la opción indicada según el riesgo. La decisión se registra en
  `spec.md`, justo debajo de `Aprobación:`, con la línea `Validación: estricta | ligera | sin-sdd`
  (si falta en una spec existente, se asume `estricta`).
  - **Validación estricta (Obligatoria)** (`Validación: estricta`): Solo para el core del negocio,
    flujos de dinero/datos críticos, cambios en esquemas de base de datos o contratos de API pública.
    Aquí un error sale carísimo. Mantiene el flujo SDD completo: `sdd-plan`, `sdd-tareas`, TDD con
    test de mutación en `sdd-implementar` y validación formal requisito a requisito con
    `sdd-validar` en un subagente sin contexto de la implementación (o una sesión nueva si el entorno
    no admite subagentes; nunca la misma sesión).
  - **Validación ligera / asíncrona** (`Validación: ligera`): Para features secundarios o internos.
    Se escribe una spec mínima (criterios de aceptación en bullets, sin diagramas extensos) y la
    validación ocurre en el Code Review o mediante tests automatizados básicos. Se puede omitir
    `sdd-plan` extenso y `sdd-validar` formal en subagente, así como el test de mutación obligatorio;
    siguen aplicándose los tests automatizados básicos, tipos, lint/formato y revisión en PR.
  - **Sin SDD (Vía rápida)** (`Validación: sin-sdd`): Hotfixes, ajustes visuales de UI, refactors
    internos que no alteran comportamiento o prototipos desechables. No requiere `sdd-plan`,
    `sdd-tareas` ni `sdd-validar` (y estos casos pueden ejecutarse directamente por vía rápida sin
    abrir flujo SDD). Si se clasifica así al cerrar `sdd-clarificar`, se registra en el historial
    de la spec y se implementa en la rama adecuada (`fix/`, `refactor/`, `style/`, `poc/`) con las
    comprobaciones de código estándar y revisión en PR.

## Al terminar cualquier tarea
- Si la tarea solo cambia documentación (`.md`), no se levanta Docker ni se ejecutan tests, tipos
  ni linters de código; basta con revisar el diff.
- Si toca código, antes de los tests se levantan los servicios con `.claude/hooks/start-services.sh`.
- Ejecutar los tests del área tocada (`pytest` y/o `pnpm --filter frontend test`).
- Pasar tipos (`cd backend && mypy .`, `pnpm --filter frontend typecheck`).
- Pasar lint/formato (`ruff`/`black`, `eslint`/`prettier`, `cargo fmt`/`clippy`).
- Verificar que el entorno Docker sigue levantando sin errores.
- **Alternativa sin dependencias locales:** si la máquina donde se trabaja no tiene disponibles las
  dependencias o los servicios locales (Docker/Podman, PostgreSQL, Redis, entornos de Python o Node),
  no se bloquea el avance: se guarda el trabajo en su rama correspondiente, se sube a GitHub
  (`git push -u origin <rama>`) y se dejan listos los comandos de verificación para que el usuario
  ejecute los tests, tipos y linters en su máquina virtual o VPS con todo instalado (siempre
  con `docker compose -f docker/docker-compose.yml -f docker/docker-compose.remote.yml`).

### Rutas
- `HUMAN_TODO.md`: acciones que requieren intervención humana y no pertenecen a ninguna spec
- `specs/<feature>/HUMAN_TODO.md`: acciones que requieren intervención humana para completar la feature
- `specs/constitution.md`: principios del proyecto
- `specs/<feature>/spec.md`: requisitos de la feature
- `specs/<feature>/plan.md`: diseño técnico
- `specs/<feature>/tasks.md`: tareas de implementación
- `specs/<feature>/resumen.md`: resumen de qué se hizo, cómo probarlo y **marco teórico** de los conceptos que generaron dudas (se crea al terminar la feature; se actualiza con cada cambio)
- `specs/<feature>/entregas/E-XX-<descripcion>/resumen.md`: qué se hizo en la entrega, sus tareas, cómo ejecutarla y probarla, sus líneas y su PR (se crea al completar la entrega; se actualiza con cada cambio)

`<feature>` es un nombre en kebab-case (por ejemplo, `login-con-google`).

### Identificadores
- `P-01` principios · `RF-001` requisitos funcionales · `S-01` supuestos · `C-01` hallazgos · `M-01` módulos · `D-01` decisiones · `T-001` tareas · `E-01` entregas
- Los `RF` nunca se renumeran. Los eliminados se marcan `OBSOLETO`, no se borran.

### Estados
Cada artefacto tiene una línea `Estado:` al principio. Solo pasa a aprobado cuando el usuario lo aprueba de forma explícita.
- constitution.md: `borrador | aprobada`
- spec.md: `borrador | aprobada`
- plan.md: `borrador | aprobado`
- tasks.md: `borrador | aprobado`

### Configuración
- `sdd.max_principios`: 10
- `sdd.max_preguntas_spec`: 8
- `sdd.max_archivos_tarea`: 3
- `sdd.max_lineas_pr`: 400 (líneas añadidas + borradas de código y tests; no cuentan la
  documentación, es decir, `specs/` y los `.md`, ni los lockfiles)
- `sdd.max_lineas_pr_excepcion`: 500
- Medición de una entrega (contra su rama de integración, `feat/<feature>`):
  `git diff --numstat origin/feat/<feature>...HEAD -- . ':(exclude)specs' ':(exclude)*.md' ':(exclude)pnpm-lock.yaml' ':(exclude)desktop/src-tauri/Cargo.lock' | awk '{ total += $1 + $2 } END { print total + 0 }'`
- `sdd.comando_tests`: pytest (backend) · `pnpm --filter frontend test` (frontend)
