# Spec: cambio-contrasena-flujo
Estado: aprobada
Aprobación: ligera
Validación: estricta

## Objetivo (por qué)
El núcleo del restablecimiento de contraseña y su ejecución desde consola ya existen (`cambio-contrasena`), al igual que el cierre de todas las sesiones al completarse (`inicio-cierre-sesion`), pero ninguna persona puede aún solicitar el restablecimiento desde la pantalla de inicio de sesión ni recorrer el flujo desde los clientes web o de escritorio. Esta feature completa el recorrido de extremo a extremo: el enlace desde el inicio de sesión, la pantalla de solicitud con mensaje neutro, la pantalla de verificación con temporizador y reenvío, la pantalla de nueva contraseña, la confirmación final con cierre de sesiones, los límites de frecuencia pendientes (`S-05` de `cambio-contrasena`) y la limpieza automática programada. Todo debe funcionar sin revelar nunca si un correo tiene una cuenta activa.

## Secuencia
1. Desde la pantalla de inicio de sesión (`/login`), la persona pulsa el enlace «¿Olvidaste tu contraseña?» y accede a la pantalla de solicitud (`/password-reset`), donde introduce su correo electrónico (RF-001…RF-003).
2. Si el formato es válido y no se superan los límites de frecuencia, el sistema devuelve al momento un identificador público —con una solicitud real detrás si el correo corresponde a una cuenta activa, o con una plaza sin solicitud detrás en caso contrario— y abre la pantalla de verificación (`/password-reset/continue#<public_id>`); el enlace del correo del código abre esa misma pantalla (RF-004, RF-005).
3. La pantalla de verificación muestra el mensaje genérico de «revisa tu correo» sin mostrar el correo electrónico ni revelar si existe cuenta, junto con el temporizador de 15 minutos, el campo del código de 6 dígitos y el botón de reenvío con cuenta atrás (RF-005, RF-006, RF-010).
4. La persona introduce el código. Si el servidor lo acepta, el cliente conserva el código en memoria y muestra la pantalla de nueva contraseña (RF-007, RF-008, RF-011).
5. La persona introduce la nueva contraseña. El cliente la envía junto con el código y el identificador público; el servidor vuelve a comprobar el código, aplica la política de contraseñas, fija la nueva contraseña, borra la solicitud, cierra todas las sesiones activas de la cuenta y encola el aviso de contraseña restablecida; el cliente descarta cualquier sesión o credencial local y navega a la pantalla de confirmación (`/password-reset/done`) con acceso a `/login` (RF-012…RF-015).

En este documento, las menciones a `RF-0xx` o `S-0x` de otras features remiten a sus respectivas specs (`procesos-pendientes`, `cambio-contrasena`, `registro-api`, `registro-flujo`, `inicio-cierre-sesion`, `correo-asincrono-plantillas`, `auth-headless`, `perfil-y-cambio-contrasena` y `componentes-base-accesibles`). «Plaza» es el identificador sin solicitud detrás de `RF-017` de `cambio-contrasena`. «Proceso» es una solicitud de cambio de contraseña o una plaza de este flujo.

## Requisitos funcionales

### Acceso desde el inicio de sesión y solicitud

### RF-001 Enlace desde el inicio de sesión y acceso a la solicitud
El sistema deberá ofrecer en la pantalla de inicio de sesión (`/login`, `RF-013` de `inicio-cierre-sesion`) un enlace a la pantalla de solicitud de restablecimiento de contraseña (`/password-reset`), con un campo de correo electrónico, la acción de envío y un enlace para volver a `/login`. Si la persona accede a `/password-reset` teniendo ya una sesión iniciada válida, entonces el sistema deberá redirigirla conforme a `RF-017` de `inicio-cierre-sesion`: a `/` si la cuenta tiene permiso de superadministrador y aceptados los términos vigentes, a `/profile` si tiene aceptados los términos vigentes sin ese permiso, o a `/terms` en caso contrario.

### RF-002 Validación básica y envío de la solicitud
Cuando la persona salga del campo de correo o envíe el formulario en `/password-reset`, el sistema deberá comprobar en el cliente que no está vacío y que tiene forma de dirección de correo. Si alguna comprobación falla al enviar, entonces el sistema no deberá enviar la petición al servidor, mostrará el error debajo del campo y llevará el foco a él. Las reglas estrictas de formato de correo las decide el servidor; si el servidor rechaza el formato, el sistema deberá mostrar el error bajo el campo. Si la respuesta es de límite superado (`RF-018`), el sistema deberá actuar según `RF-024`; si es un error de red o del servidor, deberá mostrar un mensaje general y conservar el correo escrito.

### RF-003 Solicitud sin revelar la cuenta
Cuando el servidor reciba una solicitud de restablecimiento con un correo de formato válido, deberá devolver de inmediato un identificador público nuevo con el mismo formato haya o no cuenta elegible (`RF-002`, `RF-004` y `RF-016` de `cambio-contrasena`), sin crear ninguna instancia de solicitud real cuando el correo no exista o pertenezca a una cuenta inactiva. El envío de la petición y el mensaje mostrado en pantalla no deberán distinguir si existe cuenta o si se emitió correo.

### RF-004 Redirección a verificación
Cuando el servidor acepte la solicitud de restablecimiento, el cliente deberá redirigir a la pantalla de verificación con el identificador público devuelto en la URL (`/password-reset/continue#<public_id>`).

### Pantalla de verificación

### RF-005 Contenido de la pantalla de verificación
Cuando se abra la URL de verificación (`/password-reset/continue#<public_id>`) —tanto desde la redirección del formulario (`RF-004`) como desde el enlace del correo del código (`S-12` de `correo-asincrono-plantillas`), incluso si existe una sesión iniciada abierta—, el sistema deberá mostrar un mensaje genérico fijo de «revisa tu correo» que no afirme que el correo existe ni que llegó un código, el campo del código numérico de 6 dígitos, el tiempo restante de validez del código vigente y el botón de reenvío con su cuenta atrás. Ninguna pantalla posterior a la solicitud deberá mostrar el correo electrónico.

### RF-006 Temporizador de caducidad
Mientras la pantalla de verificación esté abierta, el sistema deberá mostrar el tiempo restante del código vigente según el servidor (15 minutos por defecto), también tras recargar la página. Cuando llegue a cero, el sistema deberá indicar que el código ha caducado y que puede pedirse otro. Desde que el servidor acepta un reenvío (`RF-010`), el tiempo restante devuelto deberá ser el del código nuevo: la duración de validez configurada contada desde esa aceptación, con un segundo de tolerancia, aunque el correo aún no haya salido o no llegue a salir. Justo tras enviar la solicitud en `/password-reset`, mientras la tarea en segundo plano resuelve si hay cuenta y emite el código, el temporizador arranca con el plazo inicial fijado en la respuesta y se reajusta a la caducidad real de emisión al resolverse (pudiendo variar unos segundos por igual en solicitud real y plaza). Si lo que caduca es la solicitud completa (por gracia, vida máxima o invalidación previa), la pantalla conserva su vista y muestra el error general de caducidad al intentar verificar o reenviar, con enlace a `/password-reset`.

### RF-007 Verificación del código
Cuando se envíe un código desde la pantalla de verificación, el sistema deberá comprobarlo en el servidor con las reglas de `RF-005` de `cambio-contrasena`. Si el servidor lo acepta, el sistema deberá mostrar la pantalla de nueva contraseña (`RF-011`). Si no coincide, el sistema deberá sumar un intento fallido y mostrar bajo el campo un único mensaje de código incorrecto.

### RF-008 Código ya validado
Si se presenta en la pantalla de verificación el código correcto de un proceso cuyo código ya está validado, sin haber caducado el proceso ni haberse agotado los intentos, entonces el sistema deberá aceptarlo de nuevo sin sumar ni restar intentos y mostrar la pantalla de nueva contraseña. Si el código presentado no coincide, entonces el sistema deberá tratarlo igual que en un proceso sin validar: sumar un intento fallido mientras el código esté vigente o rechazarlo por código caducado si ya no lo está. Esta reaceptación aplica a los clientes web y de escritorio del flujo; la orden de consola de `cambio-contrasena` conserva su comportamiento actual (`RF-005` de `cambio-contrasena`).

### RF-009 Bloqueo tras cinco intentos
Si un proceso acumula el máximo de intentos fallidos (5 por defecto, entre la pantalla de verificación y la de nueva contraseña), entonces el sistema deberá mostrar un mensaje de bloqueo, desactivar el envío de códigos y ofrecer solo el reenvío hasta que se emita un código nuevo.

### RF-010 Reenvío del código
Cuando la persona pulse el botón de reenvío, el sistema deberá emitir un código nuevo (`RF-007` de `cambio-contrasena`) e invalidar el anterior. Al llegar inicialmente desde `/password-reset` el botón estará disponible de inmediato hasta el primer reenvío; tras cada reenvío, deberá quedar disponible solo pasados 60 segundos desde esa emisión (con cuenta atrás visible) y como mucho 5 veces por proceso. Agotados los reenvíos, el sistema deberá desactivar el botón e indicar que hay que volver a solicitar el restablecimiento, con enlace a `/password-reset`. El servidor deberá rechazar cualquier reenvío anterior a los 60 segundos, posterior al quinto o de un proceso cuyo código ya esté validado, respondiendo con el mismo estado y el mismo mensaje en todos esos casos.

### Pantalla de nueva contraseña y finalización

### RF-011 Acceso a la pantalla de nueva contraseña
El sistema deberá mostrar el formulario de nueva contraseña solo después de que el servidor haya aceptado el código en esa misma página (`RF-007`, `RF-008`). Mientras la pantalla esté abierta, el cliente conservará el código solo en la memoria de la página. Si se abre o se recarga la página sin un código aceptado en memoria, el sistema deberá mostrar la pantalla de verificación del mismo identificador. Si al enviar la nueva contraseña el servidor rechaza el código (no coincide, caducó, se bloqueó o se sustituyó), el sistema deberá descartar el código de la memoria y mostrar la pantalla de verificación del mismo identificador con el mensaje correspondiente. Si el rechazo es por caducidad de la solicitud completa, el mensaje incluirá el enlace para volver a `/password-reset`.

### RF-012 Completar con código y nueva contraseña
Cuando se envíe la nueva contraseña, el cliente deberá enviar al servidor el identificador público, el código y la nueva contraseña, y el servidor deberá comprobar de nuevo en cada petición que el código coincide con el vigente, que ya fue validado (`RF-007`), que la solicitud no ha caducado (`RF-006`, `RF-008`, `RF-010`, `RF-014` y `RF-015` de `cambio-contrasena`) y que no se han agotado los intentos. Si el código no coincide, el sistema deberá sumar un intento fallido y rechazar la petición sin evaluar la contraseña. Si el código coincide pero no se validó antes (`RF-007`), el sistema deberá rechazar la petición, sumar un intento fallido y responder igual que con un código incorrecto. Estas operaciones son propias de la API del flujo y no alteran el contrato de consola de `cambio-contrasena` (`RF-009` y `RF-013` de `cambio-contrasena`).

### RF-013 Campo único y política de nueva contraseña
La pantalla de nueva contraseña deberá ofrecer un único campo de nueva contraseña (sin campo de confirmación adicional), con botón para mostrar u ocultar la contraseña y la lista de requisitos en vivo. Cuando la persona salga del campo o envíe el formulario, el cliente deberá comprobar que la contraseña tiene al menos 12 caracteres y que no consta solo de números; si falla al enviar, no deberá enviar la petición al servidor. Si la contraseña incumple la política completa del servidor (`RF-022` de `procesos-pendientes`, evaluada con el correo y el nombre de la cuenta, incluida la regla de no constar solo de números), el sistema deberá mostrar bajo el campo cada regla incumplida y conservar el código válido en memoria sin sumar ningún intento.

### RF-014 Cambio de contraseña y cierre de todas las sesiones
Cuando el código y la nueva contraseña sean válidos, el sistema deberá, en una sola operación, fijar la nueva contraseña en la cuenta, marcar su correo como verificado, borrar su contador de inicios de sesión fallidos por correo, borrar la solicitud, encolar únicamente el aviso de contraseña restablecida (`RF-009` de `cambio-contrasena`) y registrar el evento de auditoría de restablecimiento completado, invalidando de inmediato en el servidor todas las sesiones abiertas de la cuenta y borrando todas sus filas del inventario de sesiones activas (`RF-010` de `inicio-cierre-sesion`). Si la operación falla, no deberá quedar nada de ella.

### RF-015 Pantalla de confirmación sin sesión
Cuando el restablecimiento se complete con éxito, el cliente deberá descartar cualquier credencial local y cerrar cualquier sesión abierta que hubiera en ese navegador (incluso si pertenecía a otra cuenta), sin iniciar sesión con la cuenta restablecida, y navegar a `/password-reset/done`, que mostrará la confirmación y un enlace a `/login` (manteniéndose visible al recargar). Volver a consultar o usar el `public_id` anterior deberá responder «no encontrado» (`RF-016`).

### Indistinguibilidad

### RF-016 Identificador no encontrado
Si un identificador público no corresponde a ningún proceso de restablecimiento de contraseña pendiente ni a ninguna plaza de este flujo, tenga el formato que tenga, entonces el sistema deberá responder «no encontrado» al consultarlo, verificarlo, reenviarlo y completarlo, sin guardar nada, y la pantalla de verificación deberá indicar que el enlace no es válido o ha caducado, con enlace a `/password-reset`.

### RF-017 Plaza y solicitud real indistinguibles
El sistema deberá mostrar las mismas pantallas, textos y temporizadores, y responder con los mismos códigos de estado, estructura, cabeceras y cookies, haciendo las mismas consultas a la base de datos, al consultar, verificar, reenviar y completar, para una solicitud de cambio de contraseña real cuyo código no se acierta y para una plaza, desde que la solicitud devuelve el identificador hasta su borrado. Ambos deberán pasar a «no encontrado» (`RF-016`) en el mismo momento ante los mismos sucesos: al sustituirse por una solicitud repetida para el mismo correo y al borrarse al completar o por limpieza manual o programada (`RF-020`).

### Servidor, límites y clientes

### RF-018 Límites de frecuencia al solicitar
Si una IP real del cliente supera el límite configurado de solicitudes de restablecimiento por IP (20 por hora por defecto, `RF-023`, válidas o no), o si una misma pareja de correo normalizado e IP real supera el límite configurado por correo e IP (5 por hora y espera mínima de 60 segundos entre intentos por defecto, `RF-023`), en contadores independientes de los del registro, entonces el sistema deberá rechazar las peticiones siguientes sin evaluar la cuenta ni crear plazas, con una respuesta de límite superado que indique cuántos segundos esperar. El límite por IP se evalúa y contabiliza antes de validar el formato del correo (rechazando cualquier exceso antes de procesar el cuerpo), mientras que el límite por correo e IP aplica solo tras comprobar que el correo tiene formato válido, sin distinguir en ningún caso si pertenece a una cuenta.

### RF-019 Límite de frecuencia por IP en el flujo
Si una IP real del cliente supera el número configurado de peticiones de verificar, reenviar o completar en una hora (60 por defecto, sumadas las tres, con contador independiente del registro), entonces el sistema deberá rechazar las siguientes sin evaluarlas, con una respuesta de límite superado que indique cuántos segundos esperar, igual sea cual sea el identificador. Consultar el estado para la pantalla de verificación no cuenta para este límite.

### RF-020 Limpieza programada
El sistema deberá borrar de forma automática, sin intervención manual, cada solicitud de cambio de contraseña no completada y cada plaza de este flujo entre 24 y 25 horas después de que caduque su último código, con el mismo criterio y en la misma operación para ambos (`RF-017`).

### RF-021 Clientes web y de escritorio
El sistema deberá admitir solicitar el restablecimiento, consultar estado, verificar, reenviar y completar desde el cliente web, exigiendo protección CSRF en las peticiones que cambian estado, y desde el cliente de aplicación o escritorio, exento de CSRF (`RF-006` de `auth-headless`).

### RF-022 Idioma
El sistema deberá mostrar todas las pantallas y devolver los mensajes del servidor de esta feature en español (`es`), portugués de Brasil (`pt-BR`) e inglés (`en`), según las reglas de idioma del proyecto (`RF-013` de `registro-api`).

### RF-023 Valores configurables
El sistema deberá permitir ajustar por configuración, sin cambiar el código, el límite de solicitudes por correo e IP por hora (5) y su intervalo mínimo (60 s), el límite de solicitudes por IP por hora (20), la espera entre reenvíos (60 s), el máximo de reenvíos por proceso (5), el límite por IP del flujo por hora (60) y el plazo de borrado automático (`RF-020`, 24 horas).

### RF-024 Límite superado en pantalla
Cuando el servidor rechace por límite superado una acción de cualquier pantalla del flujo (solicitar, verificar, reenviar o completar), el sistema deberá mostrar un mensaje general con la cuenta atrás de los segundos de espera indicados por el servidor, conservar lo escrito y volver a permitir la acción al llegar a cero.

## Supuestos
- S-01 Un identificador público completamente desconocido (que no pertenece ni a una solicitud real ni a una plaza creada para un correo inexistente o inactivo) responde «no encontrado» (`RF-016`) y no se simula en el cliente; la ocultación de existencia de cuentas se garantiza mediante la plaza en servidor (`RF-017`), igual que en `registro-flujo` (`S-02`).
- S-02 El paso de nueva contraseña exige enviar el código en memoria junto con la nueva contraseña (`RF-011`, `RF-012`) para que la posesión del enlace del correo no baste por sí sola tras validarse el código, y permite re-presentar un código ya validado ante recargas (`RF-008`). La orden de consola de `cambio-contrasena` conserva su contrato actual (`RF-005`, `RF-009` y `RF-013` de `cambio-contrasena`); el flujo de API y clientes incorpora operaciones propias que reaceptan el código validado y lo exigen al completar (`C-01`).
- S-03 Los límites de frecuencia de `RF-018` y `RF-019` cierran el requisito pendiente de `S-05` en `specs/cambio-contrasena/HUMAN_TODO.md`, adoptando por defecto los mismos umbrales que `registro-api` y `registro-flujo`, pero con contadores separados para que el uso de un flujo no agote el otro.
- S-04 Al enviar la solicitud en `/password-reset`, el sistema redirige inmediatamente a `/password-reset/continue#<public_id>` (`RF-004`) para mostrar allí el mensaje genérico de «revisa tu correo» y permitir introducir el código sin obligar a volver desde el enlace del correo, manteniendo la misma pantalla para ambos caminos.
- S-05 Al completar el restablecimiento, el cliente descarta cualquier credencial local y cierra cualquier sesión abierta en ese navegador (aunque fuera de otra cuenta) antes de mostrar `/password-reset/done` sin sesión (`C-02`, `C-03`). `/password-reset` redirige si ya hay sesión iniciada, mientras `/password-reset/continue` permanece accesible para permitir usar el enlace del correo.
- S-06 El formulario de nueva contraseña reutiliza el patrón de campo único con botón de visibilidad, lista de requisitos en vivo y reglas compartidas de cliente/servidor de `registro-flujo` (`RF-013`, `S-15`, `S-17`) y `perfil-y-cambio-contrasena` (`RF-012`), sin segundo campo de repetición.
- S-07 El cierre de todas las sesiones al terminar (`RF-014`) conserva el comportamiento ya establecido en `cambio-contrasena` (`RF-009`) e `inicio-cierre-sesion` (`RF-010`): registra el evento de auditoría de restablecimiento completado y encola únicamente el correo de contraseña restablecida (`password_reset_done`), sin eventos individuales de cierre ni correo adicional de cierre remoto de sesiones.
- S-08 La limpieza programada de `RF-020` borra físicamente solicitudes y plazas a las 24–25 horas tras caducar su último código (aunque la solicitud deja de poder usarse a los 15 minutos de gracia o al expirar su vida máxima de 1 hora, `RF-006` de `cambio-contrasena`). La orden manual de consola (`RF-011` de `cambio-contrasena`) sigue disponible.
- S-09 Las pantallas siguen `docs/identidad-visual.md` y reutilizan los componentes accesibles del proyecto (`componentes-base-accesibles`); la pantalla de verificación nunca muestra el correo electrónico (`RF-005`).
- S-10 Al llegar inicialmente a `/password-reset/continue#<public_id>` desde `/password-reset`, el reenvío está habilitado desde el primer momento hasta el primer reenvío manual y el temporizador inicial puede reajustarse unos segundos al resolverse la tarea en segundo plano (`C-04`). Cuando caduca la solicitud completa, la pantalla se mantiene y muestra el error general con enlace a `/password-reset` al intentar verificar o reenviar (`C-05`).

## Fuera de alcance
- Simular en el cliente o en el servidor identificadores inventados que no nacieron de una solicitud real o de una plaza (`S-01`).
- Añadir un segundo campo de confirmación de contraseña (`S-06`).
- Iniciar sesión automáticamente tras restablecer la contraseña (`RF-015`).
- Emitir eventos de auditoría de cierre individual por cada sesión revocada o enviar un segundo correo de cierre remoto de sesiones (`S-07`).
- Cambiar las reglas de la política de contraseñas o el formato de los correos ya definidos en `correo-asincrono-plantillas`.
- Mostrar el número de intentos fallidos restantes antes del quinto fallo (solo mensaje de error genérico y bloqueo al quinto, igual que en `registro-flujo`).

## Criterios de finalización
- CF-1 Hay tests para cada `RF` en backend y frontend; `pytest` y `pnpm --filter frontend test` pasan con cobertura ≥ 80 %, y `mypy`, `ruff`, `black`, `tsc`, ESLint y Prettier están limpios.
- CF-2 Tests de backend demuestran que solicitar el restablecimiento desde la API nunca revela si el correo existe o está activo, no crea `PasswordResetRequest` para correos inexistentes o cuentas inactivas, aplica los límites de frecuencia de `RF-018` y `RF-019` con contadores propios y mantiene total indistinguibilidad (estado HTTP, cuerpo, cabeceras, cookies, consultas a BD, bloqueo a los 5 intentos, tope de 5 reenvíos y borrado programado) entre plaza y solicitud real cuyo código no se acierta (`RF-003`, `RF-016`, `RF-017`, `RF-020`).
- CF-3 Tests de backend demuestran que completar requiere identificador, código validado y nueva contraseña conforme a política, que un error de política de contraseña no suma intentos ni invalida el código (`RF-012`, `RF-013`), y que al completarse se cierran e invalidan todas las sesiones activas web y de escritorio en el servidor (`RF-014`).
- CF-4 Tests de frontend demuestran el enlace desde `/login`, la solicitud en `/password-reset`, la redirección a `/password-reset/continue#<public_id>` con mensaje genérico de «revisa tu correo», la ausencia absoluta del correo electrónico en la pantalla de verificación y de nueva contraseña, el temporizador, los reenvíos, el bloqueo tras 5 intentos, la exigencia del código en memoria al recargar, el descarte de credenciales y sesión local al completar, la ruta `/password-reset/done` y el soporte multiidioma (`es`, `pt-BR`, `en`) (`RF-001`…`RF-015`, `RF-022`, `RF-024`).
- CF-5 La orden de consola existente de `cambio-contrasena` conserva su contrato actual sin cambios; solo se recurre a `sdd-cambio` si el plan técnico detectara una restricción compartida imprescindible (`S-02`).
- CF-6 Cada entrega cuenta con verificación real ejecutable documentada (llamadas API o flujo en navegador/app) además de la suite de tests, y al finalizar se crea `specs/cambio-contrasena-flujo/resumen.md`.

## Historial de cambios
- 2026-12-07 — Creación (feature nueva a partir de entrevista SDD) — RF: RF-001…RF-024 — Estado: pendiente de clarificar
- 2026-12-07 — Clarificación (C-01…C-05): consola conserva contrato, descarte total de sesión local en cliente al completar, ruta dedicada /password-reset/done, reenvío inicial habilitado con reajuste breve de temporizador y aviso con enlace ante solicitud caducada; Validación: estricta — RF: RF-005, RF-006, RF-008, RF-010, RF-011, RF-012, RF-015; S-02, S-05, S-10 y CF-5 — Estado: clarificado
- 2026-12-09 — Cambio en RF-018: precisa que el límite por IP se aplica antes de validar el formato del correo (como en M-03 y `registro-api`) y el límite por correo e IP tras validarlo — RF: RF-018 — Estado: clarificado
- 2026-12-09 — Validación: CUMPLIDA (subagente independiente; 2278 tests de backend pasados, 2 fallos ajenos a la feature; 904 de frontend en verde; cobertura backend 98,31 %; mypy/ruff/black/tsc/eslint/prettier limpios) — RF: RF-001…RF-024
- 2026-12-09 — Alineación de la delegación de RF-001 con el cambio de `inicio-cierre-sesion` en
  `RF-017` (sus redirecciones con sesión distinguen superadministradores): la redirección de
  `/password-reset` con sesión válida pasa a delegar plenamente en RF-017, sin enumeración
  propia — RF: RF-001 — Estado: impacto analizado (sin código propio pendiente; se implementa
  junto con el cambio de `inicio-cierre-sesion`)
