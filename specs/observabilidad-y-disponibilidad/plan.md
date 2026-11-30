# Plan: observabilidad-y-disponibilidad
Estado: aprobado

## Alcance técnico e infraestructura autorizada

Se creará la app Django `apps.observability` y una página React dentro de la estructura privada
existente. No se añadirán paquetes Python ni npm. El usuario ha autorizado expresamente un proceso
Docker Compose `observability-monitor`, construido con la imagen actual de `backend/`, y el volumen
`observabilitydata` para su diario SQLite. No se añadirán Prometheus, Flower, JWT, servicios externos
ni otros volúmenes.

Se conservará `/api/health/` como liveness público trivial. La nueva funcionalidad usará rutas
propias y no cambiará los contratos de autenticación, correo o alertas de purgas ya aprobados.

## Módulos

### M-01 Endpoint restringido de estado y autenticación del monitor
Responsabilidad: implementa `GET /api/observability/status/`, con comprobaciones independientes y
acotadas de PostgreSQL, caché y broker Celery. Devuelve `status` global y el estado de cada
dependencia, con HTTP 200 solo si las tres están disponibles y HTTP 503 en cualquier otro caso. No
devuelve excepciones, trazas, URL de infraestructura ni secretos. Permite administradores activos
(`is_staff` o `is_superuser`) y un secreto `OBSERVABILITY_MONITOR_TOKEN` validado con
`secrets.compare_digest` únicamente en esta vista, sin construir un usuario ni consultar BD. El token
no se acepta en ninguna otra ruta.
RF: RF-001, RF-002, RF-003

### M-02 Instrumentación HTTP, autenticación y fallos definitivos de correo
Responsabilidad: añade un middleware que excluye `/api/health/` y todas las rutas de observabilidad,
registra en Redis contadores por minuto de peticiones y respuestas 5xx y guarda las duraciones de los
flujos de autenticación. El perímetro incluye login, logout, `auth/session`, todas las rutas propias
de registro/verificación y cambio de contraseña, y las rutas de autenticación de `/_allauth/`,
incluidos restablecimiento y `tokens/refresh` cuando estén expuestos. No se crea un endpoint JWT
nuevo: «refresco» se mide en las rutas de sesión/refresco realmente existentes.

Define el evento `EmailFailureEvent` y un punto público de registro que se invoca cuando
`apps.emails.delivery` marca un envío como definitivamente fallido, cuando falla el envío directo de
las purgas y cuando termina el nuevo canal operativo. El evento guarda fecha y origen (`account`,
`purge`, `alert`, `recovery`, `maintenance`), nunca destinatario, contenido ni traza. El middleware y
los hooks no rompen la operación de negocio si el almacenamiento de métricas falla.
RF: RF-004, RF-005, RF-006, RF-014

### M-03 Inventario de tareas Celery no terminadas
Responsabilidad: registra señales Celery de publicación, inicio, reintento, éxito, fallo y revocación
en un hash Redis por UUID. Publicar crea o actualiza una entrada como lista o programada; iniciar la
marca en ejecución; reintentar conserva la misma entrada; terminarla la elimina. Así cada instancia
cuenta una sola vez, las definiciones `PeriodicTask` no inflan la métrica y las tareas quedan aunque
no haya workers. No se guardan argumentos ni resultados. Las filas del outbox de correo no se suman
como tareas mientras no exista una tarea Celery publicada, evitando dobles conteos. El inventario
comienza con las publicaciones posteriores al despliegue.
RF: RF-007, RF-012

### M-04 Monitor independiente, incidentes, correo operativo y disponibilidad
Responsabilidad: implementa `manage.py observability_monitor` con modo daemon y ejecución `--once`.
La sonda usa `urllib.request` contra `OBSERVABILITY_HEALTH_URL` y el token de M-01 cada minuto, sin
depender de Celery, beat, PostgreSQL o Redis para despertar. Un diario SQLite en `observabilitydata`
guarda primero comprobaciones, incidentes, destinatarios y envíos pendientes; sincroniza con
PostgreSQL cuando sea posible y conserva el estado tras recrear el contenedor.

El motor mantiene un incidente por dependencia o métrica, rachas de incumplimiento y tres evaluaciones
sanas consecutivas antes de cerrar. Las muestras desconocidas no cuentan como sanas; una muestra sin
el mínimo de peticiones rompe una racha de incumplimiento sin avanzar la de recuperación. Los fallos
de correos con origen `alert` se contabilizan, pero no abren el incidente de fallos de correo.

Un canal operativo propio envía `EmailMessage` por SMTP directo, sin la bandeja de cuentas. Las
alertas se intentan inmediatamente hasta tres veces, con esperas de 5 y 15 segundos y el
`EMAIL_TIMEOUT=10` actual: comprobación (60 s) + HTTP (5 s) + SMTP (50 s) = 115 s en el peor caso.
Las recuperaciones y avisos de mantenimiento usan el mismo canal y su deduplicación lógica. Los fallos
definitivos alimentan M-02.

El monitor registra cada ranura UTC y calcula la disponibilidad mensual; la consulta se expone a
administradores mediante API y mediante CLI, incluyendo `no_data` cuando no existen comprobaciones
fuera del mantenimiento. Las ranuras ausentes desde la activación histórica del monitor, limitadas al
mes calculado, cuentan como indisponibilidad, incluidos caída del monitor, red, timeout y respuestas
no satisfactorias. No se silencia ninguna alerta durante el mantenimiento.
RF: RF-008, RF-009, RF-010, RF-011, RF-012, RF-013, RF-014, RF-017, RF-019

### M-05 Configuración de mantenimiento, destinatarios y API operativa
Responsabilidad: define ventanas históricas y destinatarios independientes de cuentas. Una API para
superadministradores permite consultar/crear/editar/cancelar la única ventana futura y gestionar
altas, bajas y consulta de correos. Exige fin posterior a inicio, antelación mínima de 24 h en alta y
edición, zona IANA válida con `zoneinfo` e inmutabilidad una vez iniciada. Conserva ventanas activas y
completadas para el cálculo de disponibilidad; las canceladas no excluyen tiempo.

Una consulta autenticada separada devuelve la próxima ventana para el aviso, y otra devuelve si el
usuario actual es superadministrador, evitando modificar `auth/session`. Alta, edición y cancelación
crean comunicaciones operativas deduplicadas para M-04. La lista editable es la fuente autorizada;
cada cambio actualiza una copia Redis y el monitor conserva otra en SQLite. Si ambas están
indisponibles usa la última copia local y, solo si nunca ha podido obtener ninguna, la lista de
arranque `MAINTENANCE_ALERT_EMAILS`. Las purgas conservan intactos sus destinatarios y comportamiento.
RF: RF-015, RF-016, RF-017, RF-018, RF-019

### M-06 Estructura privada y aviso global de mantenimiento
Responsabilidad: extrae un `PrivatePageLayout` presentacional compartido por inicio, perfil y la nueva
página, sin alterar sus guardas de sesión. Integra `MaintenanceBanner`, construido con
`AlarmNotice kind="neutral"`, entre la barra superior y el contenido. Consulta la próxima ventana al
montar, al recuperar el foco y cada 60 s, y usa temporizadores para mostrarla exactamente en
`[inicio - 24 h, inicio)` aunque la aplicación permanezca abierta. Formatea inicio, fin y zona con
`Intl.DateTimeFormat`, no permite descartar el aviso y lo retira al cancelarse o comenzar.
RF: RF-016

### M-07 Página React de administración operativa
Responsabilidad: añade `/admin/observability` a las rutas privadas y una entrada de navegación visible
solo para superadministradores. La página vuelve a comprobar el permiso en servidor y contiene dos
bloques: ventana futura en lectura/edición/cancelación y tabla de correos con alta/baja. Reutiliza
`AppLayout`, `Block`, `Table`, `Button`, `IconButton`, `TextField`, `useFormValidation`, toasts y
traducciones `es`, `en` y `pt-BR`. Amplía `TextField` con `datetime-local` conservando ayuda, error y
foco accesibles; las fechas viajan como ISO UTC junto a su zona IANA. Un usuario sin permiso no ve la
entrada y recibe denegación al acceder directamente.
RF: RF-015, RF-016, RF-018

### M-08 Verificación CLI y simulación controlada
Responsabilidad: incorpora subcomandos para ejecutar una comprobación real, consultar métricas y
disponibilidad, y simular `database-outage` sin un endpoint público de chaos. La simulación ejecuta
el mismo motor de estado, incidentes y correo que la sonda, con el fallo inyectado en el comprobador
de BD, y permite comprobar HTTP 503 y el correo en el backend de consola/memoria. La verificación E2E
en Compose detiene y recupera PostgreSQL con el monitor real y el backend de correo de desarrollo.
RF: RF-001, RF-002, RF-003, RF-008, RF-013, RF-017

## Modelo de datos

### Modelos Django en `apps.observability`
- `HealthCheckResult`: `slot` (minuto UTC único), `http_status` nullable, `available`,
  `database_status`, `cache_status`, `queue_status` (`up | down | unknown`), `failure_kind` seguro y
  `recorded_at`. La primera comprobación histórica fija la activación. Las ranuras no recibidas no
  se inventan como filas: el cálculo mensual las trata como fallos desde esa activación.
- `OperationalIncident`: UUID, `incident_key`, `category`, `state` (`open | closed`), `opened_at`,
  `closed_at`, `breach_streak`, `healthy_streak`, `last_value` JSON sin datos sensibles,
  `alerted_at` y `recovery_notified_at`. Restricción parcial que impide dos abiertos con la misma
  clave. SQLite es la copia operativa durante caídas y PostgreSQL la consulta sincronizada.
- `OperationalEmailRequest`: UUID, `dedup_key` único, `kind`, `payload` JSON seguro, `status`
  (`pending | sent | failed`), `attempts`, `next_attempt_at`, `created_at` y `completed_at`. Los
  destinatarios se resuelven al intentar el envío; no se copian en el payload.
- `EmailFailureEvent`: UUID único, `failed_at`, `origin` y tipo seguro de error, sin destinatario ni
  contenido. Índice por `failed_at` para la ventana móvil.
- `MaintenanceWindow`: `start_at` y `end_at` UTC, `time_zone` IANA, `status`
  (`scheduled | active | completed | cancelled`), `announced_at`, `cancelled_at`, `created_at` y
  `updated_at`. Restricción `end_at > start_at` y unicidad parcial de una ventana `scheduled`; el
  monitor cambia su estado a activa/completada. Los intervalos efectivos son `[start_at, end_at)`.
- `OperationalRecipient`: correo normalizado a minúsculas y único, `created_at` y `updated_at`.
  Una migración de datos inicializa la lista desde `MAINTENANCE_ALERT_EMAILS`; después solo se edita
  desde la API de superadministradores.

### Redis y diario SQLite
- Redis: claves por minuto para totales/5xx y duraciones, con TTL de diez minutos; hash de tareas no
  terminadas por UUID; copia JSON de destinatarios. El percentil 95 se calcula con todas las muestras
  de los cinco minutos y la regla de rango más próximo, nunca promediando percentiles.
- SQLite: tablas locales para resultados, incidentes, solicitudes de correo, eventos de fallo y
  destinatarios, cada una con estado de sincronización. Es el diario autoritativo del monitor durante
  caídas y reinicios; no se comparte con el contenedor web ni contiene secretos de infraestructura.
- Corte mensual: UTC. Si no hay comprobaciones fuera del mantenimiento, devuelve `no_data`; en caso
  contrario, disponibilidad = comprobaciones HTTP 200 con dependencias sanas / ranuras esperadas desde
  `max(inicio del mes, activación)`, contando las omitidas como fallo y excluyendo `[inicio, fin)` de
  ventanas no canceladas.

## Decisiones

### D-01 App propia y endpoint nuevo, sin endurecer el liveness heredado
Elegida: `apps.observability` y `/api/observability/status/`; `/api/health/` queda como liveness.
Descartada: sustituir `/api/health/` o ampliar `apps.core.MaintenanceAlert`.
Motivo: evita romper consumidores y contratos de otras features y separa incidentes con recuperación
en tres pasos de las alertas de purga, que se resuelven al primer éxito.

### D-02 Secreto de monitor local a la vista de estado
Elegida: token de entorno/SOPS comparado en tiempo constante y aceptado solo por M-01.
Descartada: reutilizar `X-Session-Token`, crear un usuario monitor o habilitar JWT.
Motivo: las alternativas consultan PostgreSQL o amplían permisos/dependencias; el token local funciona
con BD caída y no autoriza ninguna otra operación.

### D-03 Proceso independiente con diario SQLite persistente
Elegida: `observability-monitor` + `observabilitydata`, ambos autorizados por el usuario.
Descartada: tarea Celery, extensión de `DatabaseScheduler`, cron externo o Prometheus.
Motivo: el proceso despierta aunque PostgreSQL, Redis, backend o workers fallen; SQLite sobrevive a
reinicios sin paquetes nuevos y guarda lo pendiente de sincronizar.

### D-04 Canal operativo separado del outbox de cuentas
Elegida: solicitudes operativas deduplicadas y SMTP directo con presupuesto máximo de 115 segundos.
Descartada: ampliar `OutboundEmail` y sus plantillas, o enviar todas las alertas mediante Celery.
Motivo: el outbox actual depende de BD/Redis y sus tipos de correo son de cuentas; cambiarlo exigiría
`sdd-cambio` y no cumpliría la alerta de dos minutos durante una caída.

### D-05 Lista editable con copias de contingencia y purgas intactas
Elegida: PostgreSQL como fuente editable, copias Redis/SQLite y entorno solo como arranque de emergencia.
Descartada: sustituir también `MAINTENANCE_ALERT_EMAILS` en las purgas o usar solo la lista editable en BD.
Motivo: permite alertar con BD caída sin cambiar el comportamiento validado de `tareas-purga-y-alertas`.

### D-06 Series Redis por minuto y estado desconocido explícito
Elegida: contadores y muestras compartidas en Redis; si faltan datos, la métrica queda desconocida.
Descartada: escribir cada petición en PostgreSQL, promediar percentiles o interpretar ausencia como salud.
Motivo: evita escrituras por petición en la BD y cálculos incorrectos; Redis es compartido entre procesos
y una caída abre su incidente sin fabricar recuperaciones de las demás métricas.

### D-07 Inventario Celery por señales y UUID, no por inspección puntual
Elegida: hash Redis alimentado por señales de publicación y ciclo de vida.
Descartada: sumar `active + reserved + scheduled`, contar resultados o sumar filas del outbox.
Motivo: la inspección no cubre mensajes listos sin workers ni deduplica snapshots; el outbox representa
trabajo lógico distinto y produciría dobles conteos.

### D-08 Incidentes dedicados, deduplicados y con tres estados de evaluación
Elegida: incidentes por clave con evaluaciones `breach | healthy | unknown` y recuperación tras tres sanas.
Descartada: reutilizar `MaintenanceAlert` o cerrar al primer valor por debajo del umbral/sin muestras.
Motivo: evita duplicados y oscilaciones sin confundir falta de datos con recuperación.

### D-09 Disponibilidad por ranuras esperadas y activación comprobada
Elegida: una ranura por minuto UTC, huecos desde la primera comprobación histórica como
indisponibilidad y `no_data` si no existe ninguna comprobación del mes fuera del mantenimiento.
Descartada: calcular solo sobre respuestas recibidas o guardar únicamente los éxitos dentro de la vista.
Motivo: incluye fallos del monitor/red y evita tanto inflar la disponibilidad como castigar minutos
anteriores al primer despliegue.

### D-10 Mantenimiento histórico con una única ventana futura
Elegida: estados persistentes, zona IANA, intervalos `[inicio, fin)` y cortes mensuales UTC.
Descartada: un único registro sobrescrito o horarios sin zona guardada.
Motivo: el histórico es necesario para excluir correctamente disponibilidad y la zona evita ambigüedad;
la edición solo se permite antes del inicio y siempre conserva 24 h de antelación.

### D-11 APIs separadas en lugar de ampliar la sesión actual
Elegida: consultas propias para permiso de superadministrador y próxima ventana.
Descartada: añadir campos a `auth/session` o confiar en el `is_superuser` almacenado en el navegador.
Motivo: no modifica contratos de otra feature y mantiene la autorización definitiva en backend.

### D-12 Integración en la estructura privada y componentes existentes
Elegida: `PrivatePageLayout`, `AlarmNotice neutral` y una página real con dos bloques.
Descartada: admin de Django, un layout visual nuevo, toasts temporales o una página pública de estado.
Motivo: cumple la identidad visual, evita duplicación entre inicio/perfil y hace visible toda la entrega
sin introducir dashboards fuera de alcance.

## Estrategia de tests

- **Unitarios backend (`pytest`)**: token sin BD y rechazo en otras rutas; sondas y respuesta 200/503
  sanitizada; clasificación de rutas y exclusión de observabilidad; contadores 5xx; p95 por rango más
  próximo; ventanas móviles y muestras insuficientes; señales Celery, UUID, ETA, reintentos y bajas;
  eventos de correo solo al fallo final y antirrecursividad de `alert`; transiciones de incidentes,
  cinco/diez incumplimientos, tres recuperaciones, `unknown` y duplicados; validación de 24 h, orden,
  zona, unicidad, cancelación e inmutabilidad; disponibilidad UTC, huecos, mantenimiento y `no_data`.
  Cubre RF-001 a RF-019.
- **Integración backend**: PostgreSQL/Redis reales con fallos inyectados por dependencia; monitor HTTP
  con token mientras la autenticación ordinaria y la BD fallan; diario SQLite recreado y posterior
  sincronización; lista editable disponible desde copia local; outbox de cuentas y alertas directas
  alimentando el mismo evento sin bucles; presupuesto de 115 s con reloj controlado; API de métricas,
  disponibilidad, mantenimiento y destinatarios con permisos `is_staff`/`is_superuser`.
- **CLI y E2E**: `observability_monitor --once`, consulta mensual y simulación de BD; ejecución real en
  Compose de caída y recuperación de PostgreSQL con correo de consola en menos de dos minutos, tres
  comprobaciones sanas y correo de recuperación. Pruebas de publicación Celery real para verificar que
  listas, ETA, activas y reintentos cuentan una vez y terminan correctamente.
- **Frontend (Vitest/Testing Library)**: permiso y navegación directa; ventana vacía, edición válida,
  errores de servidor, cancelación y altas/bajas de correos; fechas ISO/zona; aviso antes del umbral,
  exactamente a las 24 h, durante el intervalo, al inicio, al cancelar y al recuperar foco; presencia en
  todas las páginas privadas y ausencia en públicas/showcase; teclado, foco, traducciones y `axe`.
- **Calidad**: TDD con un mutante por tarea, cobertura de líneas nueva ≥80 %, mypy estricto, Ruff/Black,
  TypeScript estricto, ESLint/Prettier y arranque completo de Compose, incluidos monitor y volumen.

## Trazabilidad

| RF | Módulo(s) | Nivel de test |
|---|---|---|
| RF-001 | M-01, M-04, M-08 | Unitario, integración, E2E |
| RF-002 | M-01, M-08 | Unitario, integración, CLI |
| RF-003 | M-01, M-08 | Unitario, integración, E2E |
| RF-004 | M-02, M-04 | Unitario, integración |
| RF-005 | M-02, M-04 | Unitario, integración |
| RF-006 | M-02, M-04 | Unitario, integración |
| RF-007 | M-03 | Unitario, worker real |
| RF-008 | M-04, M-08 | Unitario, integración, E2E |
| RF-009 | M-02, M-04 | Unitario, integración |
| RF-010 | M-02, M-04 | Unitario, integración |
| RF-011 | M-02, M-04 | Unitario, integración |
| RF-012 | M-03, M-04 | Unitario, worker real |
| RF-013 | M-04, M-08 | Unitario, integración, E2E |
| RF-014 | M-02, M-04 | Unitario, integración |
| RF-015 | M-05, M-07 | Unitario, API, componente |
| RF-016 | M-05, M-06, M-07 | API, componente, integración, a11y |
| RF-017 | M-04, M-05, M-08 | Unitario, integración, CLI |
| RF-018 | M-05, M-07 | Unitario, API, componente |
| RF-019 | M-04, M-05 | Unitario, integración |

## RF sin cobertura

Ninguno.

## Límites conocidos del diseño

- El inventario Celery no reconstruye mensajes publicados antes del despliegue; empieza a registrar desde
  su activación. Las definiciones periódicas y las filas lógicas del outbox no son tareas adicionales.
- Durante una caída de Redis, las métricas HTTP/latencia y el inventario quedan `unknown`; durante una
  caída de PostgreSQL, los eventos ajenos al monitor que requieran esa BD no pueden avanzar. Estas
  ausencias no cierran incidentes y las caídas de dependencias siguen alertando por la sonda independiente.
- La deduplicación es lógica por incidente/comunicación. Como en cualquier envío SMTP, una caída justo
  después de aceptación por el proveedor no permite demostrar entrega; el estado y los reintentos quedan
  registrados en el diario para no perder la trazabilidad.
