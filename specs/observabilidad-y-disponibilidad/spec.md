# Spec: observabilidad-y-disponibilidad
Estado: aprobada
Aprobación: ligera
Validación: estricta

## Objetivo (por qué)

Proporcionar visibilidad operativa sobre la disponibilidad del módulo y sus
dependencias, detectar degradaciones y fallos dentro de plazos conocidos y
notificarlos al equipo operativo para reducir el tiempo de respuesta ante
incidentes.

También se busca establecer un objetivo mensual de disponibilidad y comunicar
las ventanas de mantenimiento con suficiente antelación.

## Requisitos funcionales

### RF-001 Acceso restringido al estado

El sistema deberá permitir consultar el endpoint de estado únicamente a
administradores y a un monitor con permiso exclusivo de lectura del estado.

El monitor no deberá obtener ningún permiso adicional sobre el sistema.

Cuando la base de datos no esté disponible, el sistema deberá mantener el
acceso del monitor al endpoint de estado.

### RF-002 Comprobación de dependencias

Cuando se consulte el endpoint de estado, el sistema deberá comprobar
individualmente la disponibilidad de la base de datos, la caché y la cola de
tareas.

El sistema deberá incluir en la respuesta el estado global y el resultado
individual de cada una de las tres dependencias, aunque alguna falle.

### RF-003 Respuesta ante indisponibilidad

Si alguna dependencia no está disponible, entonces el sistema deberá responder
con HTTP 503 y un estado global no disponible.

Cuando las tres dependencias estén disponibles, el sistema deberá responder
con HTTP 200 y un estado global disponible.

El sistema no deberá incluir credenciales, trazas, datos internos ni mensajes
de error sensibles en la respuesta.

### RF-004 Métrica de errores de la API

El sistema deberá medir la tasa de respuestas HTTP 5xx sobre el total de
peticiones de la API, excluyendo los endpoints de estado y observabilidad.

El sistema deberá calcular esta tasa cada minuto sobre una ventana móvil de
cinco minutos.

Las respuestas HTTP 4xx no deberán contabilizarse como errores para esta
métrica.

### RF-005 Métrica de latencia de autenticación

El sistema deberá medir la latencia de los endpoints de inicio y cierre de
sesión, registro, verificación, refresco de credenciales y gestión de
contraseña.

El sistema deberá calcular su percentil 95 cada minuto sobre una ventana móvil
de cinco minutos.

### RF-006 Métrica de fallos de correo

El sistema deberá registrar como fallo de correo únicamente el fallo definitivo
de un envío después de agotar todos sus reintentos.

Los correos operativos también deberán contabilizarse en esta métrica.

El sistema deberá calcular el número de fallos cada minuto sobre una ventana
móvil de cinco minutos.

### RF-007 Métrica de tareas pendientes

El sistema deberá medir cada minuto el número de tareas no terminadas,
incluyendo las listas para ejecutarse, las programadas para el futuro, las que
están en ejecución y las que esperan un reintento.

### RF-008 Alerta por dependencia no disponible

Cuando una comprobación detecte que la base de datos, la caché o la cola no
está disponible, el sistema deberá generar una alerta operativa.

La caída de una dependencia no deberá impedir el envío de la alerta por una
dependencia distinta del correo operativo.

### RF-009 Alerta por tasa de errores de la API

Cuando cinco cálculos consecutivos, realizados con un minuto de intervalo,
contengan al menos veinte peticiones y presenten una tasa de errores superior
al 5 %, el sistema deberá generar una alerta operativa.

Si la ventana contiene menos de veinte peticiones, el sistema no deberá generar
esta alerta por insuficiencia de muestra.

### RF-010 Alerta por latencia de autenticación

Cuando cinco cálculos consecutivos, realizados con un minuto de intervalo,
contengan al menos diez peticiones y presenten un percentil 95 de latencia
superior a un segundo, el sistema deberá generar una alerta operativa.

Si la ventana contiene menos de diez peticiones, el sistema no deberá generar
esta alerta por insuficiencia de muestra.

### RF-011 Alerta por fallos de correo

Cuando se registren tres o más envíos de correo fallidos dentro de una ventana
móvil de cinco minutos, el sistema deberá generar una alerta operativa.

### RF-012 Alerta por acumulación de tareas

Cuando diez evaluaciones consecutivas, realizadas con un minuto de intervalo,
registren más de cien tareas no terminadas, el sistema deberá generar una
alerta operativa.

### RF-013 Notificación de incidentes y recuperaciones

El sistema deberá mantener un incidente independiente para cada dependencia o
métrica que cumpla su condición de alerta.

Cuando se genere una alerta, el sistema deberá enviar un correo a la lista
operativa definida en RF-018 con el tipo de incidente, el momento de detección
y la información necesaria para identificar la métrica o dependencia afectada.

Mientras un mismo incidente permanezca abierto, el sistema no deberá enviar
correos duplicados por nuevas detecciones del mismo incidente.

Cuando una dependencia o métrica complete tres evaluaciones consecutivas sin
cumplir su condición de alerta, el sistema deberá cerrar su incidente y enviar
un correo operativo de recuperación.

Si la condición vuelve a cumplirse después del cierre, el sistema deberá abrir
un incidente nuevo.

Cuando se produzca una caída simulada de la base de datos, el sistema deberá
enviar el correo de alerta en un plazo máximo de dos minutos desde el inicio
de la indisponibilidad.

### RF-014 Fallo del propio canal de alertas

Si el envío de un correo de alerta agota todos sus reintentos, entonces el
sistema deberá registrar y contabilizar el fallo conforme a RF-006, pero no
deberá generar nuevas alertas a partir de fallos producidos durante el envío
de correos de alerta.

### RF-015 Configuración del mantenimiento

El sistema deberá permitir que un superadministrador programe, modifique y
cancele una única ventana futura de mantenimiento con fecha y hora de inicio,
fecha y hora de fin y zona horaria.

El sistema deberá rechazar cualquier ventana cuyo fin no sea posterior a su
inicio.

Cuando un superadministrador programe o modifique una ventana, el sistema
deberá exigir que su inicio se produzca al menos veinticuatro horas después del
momento de publicación o modificación.

Si la antelación es inferior a veinticuatro horas, entonces el sistema deberá
rechazar la operación y mantener sin cambios la ventana anterior.

El sistema deberá permitir la cancelación antes del inicio sin exigir una nueva
antelación mínima.

Una vez iniciada la ventana, el sistema no deberá permitir su modificación ni
su cancelación.

### RF-016 Anuncio del mantenimiento

Cuando un superadministrador programe o modifique una ventana de mantenimiento,
el sistema deberá enviar un correo a la lista operativa con sus fechas
actualizadas.

Durante las veinticuatro horas anteriores al inicio de una ventana de
mantenimiento, el sistema deberá mostrar a todos los usuarios autenticados un
aviso visible con su inicio, su fin y su zona horaria.

Cuando se cancele una ventana, el sistema deberá retirar su aviso y enviar un
correo de cancelación a la lista operativa.

### RF-017 Objetivo de disponibilidad

El sistema deberá realizar una comprobación del estado cada minuto.

El sistema deberá considerar correcta únicamente una comprobación que obtenga
HTTP 200 con todas las dependencias disponibles.

Cualquier otro resultado, incluidos HTTP 503, ausencia de respuesta, tiempo de
espera agotado y fallos de red o del monitor, deberá contabilizarse como
indisponibilidad.

El sistema deberá calcular mensualmente la disponibilidad como el porcentaje de
comprobaciones correctas respecto del total de comprobaciones que debían
realizarse.

El objetivo de disponibilidad del módulo será del 99,5 % mensual, excluyendo
únicamente las ventanas de mantenimiento válidamente programadas.

Cuando un mes no tenga ninguna comprobación fuera de las ventanas de
mantenimiento, el sistema deberá mostrar su disponibilidad como «sin datos» y
no deberá considerar que cumple ni que incumple el objetivo.

### RF-018 Gestión de la lista operativa

El sistema deberá permitir que los superadministradores consulten y modifiquen
una lista de direcciones de correo operativas independiente de las cuentas de
usuario.

El sistema deberá utilizar esa lista como destinataria de las alertas,
recuperaciones y comunicaciones de mantenimiento.

### RF-019 Alertas durante el mantenimiento

Mientras una ventana de mantenimiento esté activa, el sistema deberá mantener
operativas todas las alertas definidas en esta spec.

El mantenimiento únicamente deberá excluir sus comprobaciones del cálculo de
disponibilidad, sin silenciar incidentes ni recuperaciones.

## Supuestos

- S-01 El correo operativo será el único canal de notificación. Si el servicio
  de correo está averiado, no existirá un canal alternativo que garantice la
  entrega de la alerta correspondiente.
- S-02 Los umbrales definidos en esta spec serán valores iniciales; su edición
  desde la administración no forma parte de esta feature.

## Fuera de alcance

- Paneles gráficos, dashboards y analítica histórica avanzada.
- Alertas mediante SMS, mensajería instantánea u otros canales distintos del
  correo operativo.
- Acciones automáticas de recuperación o reinicio de dependencias.
- Una página pública de estado.
- Configuración de umbrales desde la administración.
- Ventanas de mantenimiento urgentes anunciadas con menos de veinticuatro horas
  de antelación.

## Criterios de finalización

- Una caída simulada de la base de datos produce una respuesta HTTP 503 con el
  estado individual de las dependencias y genera un correo operativo en un
  máximo de dos minutos.
- El monitor de solo lectura puede consultar el estado durante esa caída sin
  disponer de otros permisos.
- La recuperación de la base de datos produce un correo de recuperación y el
  estado vuelve a HTTP 200 cuando el resto de dependencias también está
  disponible.
- Cada umbral de errores, latencia, correo y cola se comprueba tanto por debajo
  como por encima de su límite.
- Un incidente persistente no genera correos duplicados.
- Cada incidente se cierra y envía su correo de recuperación únicamente después
  de tres evaluaciones sanas consecutivas.
- No se puede publicar ni modificar una ventana de mantenimiento con menos de
  veinticuatro horas de antelación.
- Solo puede existir una ventana futura, con fin posterior al inicio, y puede
  cancelarse antes de comenzar con retirada del aviso y envío del correo de
  cancelación.
- El aviso de mantenimiento se muestra a los usuarios autenticados durante las
  veinticuatro horas anteriores y se envía el correo operativo correspondiente.
- Las alertas y recuperaciones siguen funcionando durante el mantenimiento.
- Los superadministradores pueden gestionar la lista operativa de correos.
- La disponibilidad mensual puede calcularse y compararse con el objetivo del
  99,5 %.
- Las comprobaciones fallidas por red o monitor computan como indisponibilidad
  y un mes sin comprobaciones se presenta como «sin datos».

## Historial de cambios

- 2026-11-30 — Borrador inicial a partir de la entrevista — RF: RF-001 a
  RF-017 — Estado: clarificado
- 2026-11-30 — Clarificación inicial de incidentes, mantenimiento,
  destinatarios, métricas y disponibilidad — RF: RF-004 a RF-007, RF-009,
  RF-010, RF-012 a RF-019 — Estado: clarificado
