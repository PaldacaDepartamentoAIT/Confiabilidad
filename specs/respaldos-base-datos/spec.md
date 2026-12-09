# Spec: respaldos-base-datos
Estado: aprobada
Aprobación: ligera
Validación: estricta

## Objetivo (por qué)
La aplicación almacena datos críticos de operación en su base de datos relacional principal, pero actualmente no dispone de un mecanismo automatizado que genere copias de seguridad cifradas fuera del entorno de producción ni que demuestre periódicamente que esas copias pueden restaurarse en un entorno limpio. Un respaldo que nunca se ha restaurado no garantiza la recuperación real ante pérdida de datos, corrupción o caída total de la infraestructura de producción. Esta feature automatiza la generación, cifrado, almacenamiento aislado, retención y verificación periódica mediante restauración real en entorno limpio, con visibilidad operativa y alertas ante fallos o incumplimientos de ventana.

## Requisitos funcionales

### RF-001 Respaldo automático según el RPO configurado
Mientras el servicio de ejecución programada esté activo, el sistema deberá ejecutar automáticamente el respaldo de la base de datos relacional principal cada 24 horas por defecto (objetivo de pérdida de datos aceptable de 24 horas), permitiendo ajustar la frecuencia mediante configuración del entorno (incluidos intervalos cortos en desarrollo y pruebas) sin modificar el código fuente. Las ejecuciones de respaldo (automáticas o manuales) y las purgas por retención deberán serializarse mediante exclusión mutua para evitar solapamientos.

### RF-002 Cifrado obligatorio en origen e independencia de clave
Cuando genere un respaldo, el sistema deberá cifrarlo obligatoriamente antes de transferirlo o persistirlo en el almacenamiento de destino, utilizando una clave criptográfica activa gestionada fuera de la base de datos respaldada y fuera de la ubicación de respaldos, de modo que ningún archivo sin cifrar abandone el origen ni permanezca almacenado en claro. El sistema deberá admitir en la configuración del entorno una clave activa para cifrar y un conjunto opcional de claves históricas de solo descifrado, asociando cada respaldo al identificador de su clave para poder restaurar copias retenidas tras una rotación sin necesidad de re-cifrarlas. Si la clave requerida falta o es inválida, entonces el sistema deberá abortar el respaldo o la restauración con un error explícito sin producir copias en claro ni reportar éxito.

### RF-003 Almacenamiento en ubicación aislada fuera de producción
Cuando un respaldo cifrado quede generado e íntegro, el sistema deberá transferirlo y almacenarlo junto con su índice o metadatos autodescubribles (identificador, marca temporal, tamaño, huella de integridad e identificador de clave, sin exponer datos sensibles ni secretos) en una ubicación externa aislada de la infraestructura de producción (y en un destino separado configurable en entornos de desarrollo o pruebas), limpiando cualquier archivo temporal local tras completar o fallar la operación y asegurando que los datos de producción y los respaldos no compartan la misma ubicación física o lógica.

### RF-004 Retención escalonada y conservación mínima garantizada
Cuando aplique la política de retención tras completar un ciclo de respaldo o limpieza (bajo exclusión mutua respecto a respaldos en curso), el sistema deberá conservar copias de forma escalonada configurable (por defecto 7 respaldos diarios, 4 semanales y 3 mensuales), impidiendo en todo caso eliminar el último respaldo verificado por restauración y evitando depurar copias antiguas válidas si no existe al menos un respaldo válido o verificado más reciente que las sustituya.

### RF-005 Registro de respaldos y distinción de verificación por restauración
El sistema deberá mantener el inventario y metadatos esenciales de cada respaldo de forma autodescubrible en el almacenamiento externo (identificador, marca temporal, tamaño, huella de integridad, identificador de clave y ubicación lógica) y reflejarlos en el registro operativo interno junto con su estado de verificación, distinguiendo explícitamente entre respaldos generados no probados (`pendiente de verificación` o `fallido`) y respaldos restaurados con éxito (`verificado por restauración`). Mientras un respaldo no haya superado una restauración real en entorno limpio, el sistema no deberá contabilizarlo ni reportarlo como respaldo válido para cobertura de recuperación.

### RF-006 Prueba periódica automática de restauración en entorno limpio
Mientras el servicio de ejecución programada esté activo, el sistema deberá ejecutar automáticamente cada 7 días por defecto (con intervalo configurable por entorno) una restauración real sobre un entorno limpio, aislado y desechable, operando únicamente sobre respaldos ya finalizados en el almacenamiento externo sin bloquear la generación de nuevos respaldos. Tomará el respaldo cifrado más reciente disponible, lo descifrará con la clave correspondiente, lo cargará en una base de datos vacía y comprobará que la restauración concluye sin errores, que existen todas las tablas esperadas del esquema actual y que una consulta básica de lectura e integridad referencial responde correctamente (admitiendo tablas vacías con 0 registros). Si la prueba sobre el respaldo más reciente falla, deberá marcar esa copia como `fallido` e intentar automáticamente validar el siguiente respaldo anterior disponible hasta encontrar uno sano o agotar el inventario, manteniendo protegido frente a purgas el último respaldo verificado previo. Al terminar cada intento (con éxito o con fallo), deberá destruir o limpiar el entorno temporal sin dejar residuos ni afectar al entorno de producción.

### RF-007 Trazabilidad de ejecuciones y alertas operativas ante fallos o vencimientos
Cuando finalice un respaldo automático, una purga por retención o una prueba periódica de restauración, el sistema deberá registrar el resultado (éxito o fallo), las marcas temporales de inicio y fin, y el resumen truncado del error en caso de fallo sin exponer secretos ni claves. Si falla la generación o transferencia del respaldo, si falla la prueba periódica de restauración o si vence la ventana esperada de RPO o de verificación periódica sin un éxito reciente, entonces el sistema deberá registrar cada intento fallido en el historial persistente de alertas y en los registros completos del servidor, pero enviar la notificación externa al canal operativo configurado únicamente al abrirse la alerta (suprimiendo envíos repetidos mientras permanezca abierta para la misma condición). Cuando una ejecución posterior de la misma operación finalice con éxito, el sistema deberá marcar como resueltas sus alertas abiertas correspondientes.

### RF-008 Operación por consola (CLI), consulta interna y salvaguarda de restauración
El sistema deberá permitir a operadores autorizados desde consola operativa (CLI) disparar manualmente un respaldo (respetando la exclusión mutua), ejecutar la prueba de restauración en entorno limpio, consultar el inventario y estado de verificación de respaldos y listar o restaurar un respaldo en un destino limpio explícito descubriendo las copias directamente desde el almacenamiento externo aunque la base de datos interna no exista aún; además, deberá permitir consultar ese inventario operativo y las alertas desde el panel de administración interno. Si se intenta ejecutar una restauración sobre una base de datos que no está vacía o que coincide con el origen de producción, entonces el sistema deberá rechazar la operación por defecto y exigir una confirmación o parámetro explícito de seguridad para evitar sobrescribir producción por error.

## Supuestos
- S-01 Las credenciales de acceso al almacenamiento externo aislado, la clave de cifrado/descifrado y la lista de destinatarios operativos de alerta se gestionan mediante el mecanismo seguro de configuración y secretos del proyecto, nunca en texto claro en el repositorio ni dentro de la base de datos respaldada.
- S-02 El entorno donde corre la prueba periódica automática dispone de capacidad aislada para crear y destruir una base de datos vacía temporal sin interferir con los datos ni el rendimiento de producción.
- S-03 La detección de ventana vencida (RPO de 24 horas para respaldos y ciclo de 7 días para pruebas de restauración) incluye un margen de tolerancia configurable para absorber la duración normal de ejecución y transferencia sin generar falsas alarmas.

## Fuera de alcance
- Respaldo de almacenes en memoria o transitorios (caché, sesiones efímeras o colas de mensajes) y de archivos adjuntos o estáticos fuera de la base de datos relacional principal.
- Replicación síncrona en vivo, conmutación por error automática (failover) o recuperación con RPO igual a cero.
- Pantallas o botones de respaldo y restauración en la interfaz web de usuarios finales o en el cliente de escritorio.
- Restauración automática destructiva sobre la base de datos de producción sin intervención y confirmación explícita de un operador.

## Criterios de finalización
- Los respaldos automáticos se ejecutan según la frecuencia configurable definida por el RPO (24 h por defecto), se cifran antes de salir del origen con una clave independiente y se almacenan en una ubicación externa distinta de producción sin dejar copias en claro.
- Se aplica la política de retención escalonada configurable conservando siempre el último respaldo verificado por restauración.
- La prueba periódica de restauración en entorno limpio (semanal por defecto, configurable) descifra y restaura un respaldo real en una base de datos vacía aislada, valida esquema e integridad básica, limpia el entorno temporal y actualiza el estado del respaldo a verificado.
- Ante un fallo en el respaldo, en la restauración de prueba o por ventana vencida, el sistema registra el fallo y emite alerta operativa, resolviéndola automáticamente al recuperarse la operación.
- Se ha ejecutado y demostrado al menos una restauración real completa de un respaldo cifrado en un entorno limpio desde consola (CLI), y las pruebas automatizadas, tipos y análisis estático pasan sin errores.

## Historial de cambios
- 2026-11-27 — Creación inicial de la spec tras entrevista — RF: RF-001 a RF-008 — Estado: pendiente de clarificar
- 2026-11-30 — Clarificación (C-01 a C-06): índice autodescubrible en almacenamiento externo, intento de respaldo anterior al fallar la prueba periódica, exclusión mutua entre respaldos y retención, criterio verificable admitiendo tablas vacías, supresión de notificaciones repetidas con alerta abierta y claves históricas de solo descifrado — RF: RF-001 a RF-008 — Estado: clarificado
- 2026-12-07 — Validación: CUMPLIDA (RF-001…RF-008 y criterios de finalización verificados sobre `feat/respaldos-base-datos`)
