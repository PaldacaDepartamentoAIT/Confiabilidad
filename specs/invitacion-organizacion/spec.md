# Spec: invitacion-organizacion
Estado: aprobada
Aprobación: ligera
Validación: estricta

## Objetivo (por qué)

Las organizaciones ya pueden crearse y consultarse (`organizaciones`), pero hoy solo cuentan con su
dueño inicial y no existe forma de incorporar a otras personas. Esta feature habilita la invitación
por correo electrónico desde la pestaña de miembros: el dueño invita a una dirección de correo
mediante un modal, el destinatario recibe un enlace personal y, al abrirlo, se une automáticamente a
la organización (autenticándose o creando una cuenta si aún no tiene una) para aterrizar en la
página de descripción de esa organización.

## Requisitos funcionales

### RF-001 Acceso a la acción de invitar miembros
Mientras el usuario autenticado sea el dueño de la organización activa y consulte la sección de
miembros, el sistema deberá mostrar habilitada la acción «Invitar miembros». Si el usuario
autenticado no es dueño de la organización activa, entonces el sistema deberá ocultar dicha acción
en la interfaz y rechazar cualquier intento de emitir invitaciones para esa organización.

### RF-002 Modal de invitación
Cuando el dueño pulse la acción «Invitar miembros», el sistema deberá abrir un modal con un campo
para escribir el correo electrónico de la persona a invitar, una acción para enviar la invitación y
una acción para cancelar o cerrar el modal sin enviar.

### RF-003 Validación del correo en el modal
Si el dueño intenta enviar el modal con el campo de correo vacío o con un formato de dirección no
válido, entonces el sistema deberá rechazar el envío, mantener el modal abierto e indicar el error
junto al campo correspondiente.

### RF-004 Rechazo de correos que ya pertenecen a la organización
Si el correo introducido corresponde a una persona que ya es miembro de la organización activa
(incluido el propio dueño), entonces el sistema deberá rechazar la invitación, no enviar ningún
correo e indicar en el modal que esa persona ya pertenece a la organización.

### RF-005 Creación y envío de la invitación sin revelar cuentas externas
Cuando el dueño envíe un correo válido que no pertenezca a ningún miembro actual de la organización,
el sistema deberá crear una invitación pendiente de un solo uso con rol de miembro y vigencia de
7 días, enviar un correo electrónico a dicha dirección con el nombre de la organización y un enlace
personal de invitación, cerrar el modal y confirmar al dueño que la invitación fue enviada, sin
revelar en ningún caso si la dirección de correo tiene o no una cuenta registrada en la plataforma.

### RF-006 Reemplazo de invitación pendiente previa
Si ya existía una invitación pendiente vigente para el mismo correo en la misma organización,
entonces el sistema deberá invalidar la invitación pendiente anterior al crear la nueva y enviar el
correo con el nuevo enlace.

### RF-007 Aceptación automática con sesión iniciada y correo coincidente
Cuando una persona autenticada cuyo correo coincide con el correo invitado abra un enlace de
invitación vigente, el sistema deberá consumir y aceptar automáticamente la invitación, incorporar a
la persona como miembro de la organización, establecer esa organización como su organización activa
y dirigirla automáticamente a la página de descripción de la organización.

### RF-008 Reapertura de enlace por quien ya es miembro
Si una persona autenticada cuyo correo coincide con el correo invitado abre el enlace cuando ya
pertenece a esa organización (incluido el caso de reabrir un enlace ya aceptado por ella misma),
entonces el sistema deberá establecer esa organización como su organización activa y dirigirla a la
página de descripción de la organización sin duplicar su membresía.

### RF-009 Conflicto de correo en sesión autenticada
Si una persona autenticada abre el enlace de invitación con una cuenta cuyo correo es distinto al
correo invitado, entonces el sistema deberá rechazar la aceptación, no incorporar a esa cuenta a la
organización y mostrar un aviso claro indicando que la invitación corresponde a otro correo, junto
con una opción para cerrar sesión. Si la persona pulsa esa opción para cerrar sesión, entonces el
sistema deberá conservar el contexto de la invitación pendiente para resolverla automáticamente al
iniciar sesión o registrarse con la cuenta correcta.

### RF-010 Redirección a autenticación y registro sin sesión iniciada
Cuando una persona sin sesión iniciada abra un enlace de invitación cuya vigencia sea válida tras
la comprobación de RF-011, el sistema deberá conservar el contexto de la invitación y dirigirla a
iniciar sesión, ofreciendo acceso visible para crear una cuenta nueva. Cuando la persona termine de
iniciar sesión (directamente o tras completar el registro habitual de una cuenta nueva), el sistema
deberá reanudar automáticamente la resolución de la invitación pendiente aplicando RF-007, RF-008,
RF-009 o RF-011 según corresponda.

### RF-011 Enlace inválido, caducado o sustituido
Al abrir cualquier enlace de invitación (con o sin sesión iniciada), el sistema deberá comprobar
primero si la invitación existe, está vigente, no ha sido sustituida y pertenece a una organización
existente. Si no existe, ha caducado, ha sido sustituida por una invitación más reciente,
corresponde a una organización inexistente o ya fue consumida (salvo en sesión autenticada que
cumpla RF-008), entonces el sistema deberá mostrar de inmediato un aviso claro de invitación no
válida o caducada con un acceso para volver al inicio de la aplicación, sin pedir inicio de sesión ni
registro y sin revelar si el correo invitado tiene o no cuenta registrada.

### RF-012 Cumplimiento de condiciones vigentes tras autenticarse
Mientras el usuario autenticado tenga pendiente aceptar términos o condiciones obligatorios de la
plataforma tras iniciar sesión, el sistema deberá permitirle completar ese requisito antes de mostrar
la página de descripción de la organización, conservando la invitación pendiente para completarla en
cuanto quede habilitado.

### RF-013 Protección contra envíos abusivos
Si una dirección IP supera el límite configurable de intentos de envío de invitaciones en una hora
(60 por defecto), entonces el sistema deberá rechazar temporalmente los siguientes envíos indicando
que debe esperar (y el tiempo restante) antes de volver a intentarlo.

## Supuestos

- S-01 La vigencia por defecto de cada invitación pendiente queda fijada en 7 días desde su emisión
  (decisión de entrevista).
- S-02 El registro de una persona sin cuenta mantiene el flujo estándar vigente (formulario,
  verificación por correo y definición de contraseña); la invitación se conserva hasta que esa
  persona inicia sesión con la cuenta recién creada.
- S-03 No se establece límite máximo de miembros por organización ni de organizaciones a las que un
  mismo usuario puede pertenecer al aceptar invitaciones.
- S-04 Los textos visibles de la interfaz y del correo de invitación se ofrecen en los idiomas
  admitidos por la aplicación (`es`, `pt-BR` y `en`), usando el idioma de la sesión del dueño que
  emite la invitación para el correo saliente cuando el destinatario no tenga preferencia previa.

## Fuera de alcance

- Mostrar, listar, filtrar, reenviar desde listado o cancelar/revocar invitaciones pendientes en la
  pestaña de miembros.
- Invitaciones masivas o múltiples direcciones de correo en un mismo envío.
- Elegir el rol del invitado al invitar (siempre se asigna miembro), cambiar roles, consultar detalle
  de rol o remover miembros.
- Permitir invitar a usuarios con rol distinto al de dueño (por ejemplo, administradores).
- Notificaciones internas dentro de la aplicación distintas del correo electrónico con enlace.

## Criterios de finalización

- El dueño de una organización puede pulsar «Invitar miembros», introducir un correo válido en el
  modal y enviar la invitación recibiendo confirmación; otros roles no pueden emitir invitaciones.
- Se envía el correo con el nombre de la organización y el enlace de invitación.
- Al abrir el enlace con sesión iniciada del correo invitado, la persona queda incorporada como
  miembro, la organización pasa a ser la activa y la aplicación muestra su página de descripción.
- Al abrir el enlace sin sesión, la persona es dirigida a iniciar sesión (con opción de crear cuenta),
  y al completar el acceso con el correo invitado queda incorporada automáticamente y aterriza en la
  página de descripción de la organización.
- Los casos de correo ya miembro, sesión con correo distinto y enlace inválido, caducado o sustituido
  muestran los avisos esperados sin revelar si un correo externo tiene cuenta registrada.
- Cada requisito funcional cuenta con pruebas automatizadas y el comportamiento de servidor puede
  ejercitarse sin interfaz gráfica (P-03).

## Historial de cambios

- 2026-12-29 — Creación inicial de la spec tras entrevista — RF: RF-001 a RF-013 — Estado: pendiente de clarificar
- 2026-12-29 — Clarificación (C-01 a C-04): validación previa del enlace antes de pedir acceso, límite de 60 envíos/hora por IP configurable, conservación de invitación al cerrar sesión por conflicto y botón oculto para no dueños; nivel de validación estricta — RF: RF-001, RF-009, RF-010, RF-011, RF-013 — Estado: clarificado
- 2026-12-30 — Validación: CUMPLIDA (120/120 tests en `apps/companies` y 78/78 tests en frontend de la feature; `RF-001` a `RF-013` y criterios de finalización verificados)
