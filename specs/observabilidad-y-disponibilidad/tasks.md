# Tareas: observabilidad-y-disponibilidad
Estado: aprobado

- [x] T-001 Endpoint de estado para administradores
  RF: RF-002, RF-003 | Depende de: — | Archivos: 6
  Hecho cuando: `test_status.py` comprueba administradores, 200/503, estados individuales y ausencia de datos sensibles.
  Excepción: alta de la app, registro en settings/URLs y primer contrato API; el andamiaje no es divisible sin dejar una app inválida.
  Decisiones: se usa `JsonResponse` en vez de DRF `Response` para evitar la resolución de usuario por middleware cuando el token del monitor es válido — Motivo: el middleware de sesión consulta BD y el monitor debe funcionar sin ella — Confianza: [Cierto] — Cómo revertirla: cambiar a `APIView` de DRF y quitar el chequeo manual de `_is_admin`.

- [x] T-002 Token de monitor sin base de datos
  RF: RF-001 | Depende de: T-001 | Archivos: 2
  Hecho cuando: `test_status.py::test_monitor_token_does_not_need_database` pasa y el token queda rechazado en cualquier otra ruta.
  Decisiones: se usa cabecera `Authorization: Bearer` en vez de `X-Session-Token` o JWT — Motivo: el token de sesión consulta BD y JWT sería una dependencia nueva — Confianza: [Cierto] — Cómo revertirla: cambiar `_bearer_token` por un header propio.

- [x] T-003 Modelo y arranque de destinatarios operativos
  RF: RF-018 | Depende de: T-001 | Archivos: 3
  Hecho cuando: `test_recipients.py` verifica unicidad normalizada e inicialización desde `MAINTENANCE_ALERT_EMAILS`.

- [x] T-004 API de destinatarios para superadministradores
  RF: RF-018 | Depende de: T-003 | Archivos: 3
  Hecho cuando: `test_recipients_api.py` cubre consulta, alta, baja, duplicados y rechazo a no superadministradores.

- [x] T-005 Solicitudes deduplicadas de correo operativo
  RF: RF-013, RF-018 | Depende de: T-003 | Archivos: 3
  Hecho cuando: `test_operational_email.py` impide duplicar `dedup_key` y conserva estados e intentos.

- [x] T-006 Canal SMTP directo con presupuesto de reintentos
  RF: RF-013, RF-014 | Depende de: T-005 | Archivos: 2
  Hecho cuando: `test_operational_mailer.py` cubre éxito, tres intentos, esperas y fallo final sin usar Celery.

- [x] T-007 Envío de prueba visible por API
  RF: RF-018 | Depende de: T-004, T-006 | Archivos: 3
  Hecho cuando: `test_operational_email_api.py` envía a la lista editable y deja el correo en el backend de memoria.

- [x] T-008 Modelo de comprobaciones de disponibilidad
  RF: RF-017 | Depende de: T-001 | Archivos: 3
  Hecho cuando: `test_health_check_result.py` valida minuto único, estados seguros y activación histórica.

- [x] T-009 Diario SQLite persistente de comprobaciones
  RF: RF-017 | Depende de: T-008 | Archivos: 2
  Hecho cuando: `test_journal.py` conserva resultados y pendientes al reabrir el archivo.

- [x] T-010 Sonda HTTP y comando del monitor
  RF: RF-001, RF-002, RF-003, RF-017 | Depende de: T-002, T-009 | Archivos: 5
  Hecho cuando: `test_monitor.py` ejecuta una sonda real, registra el resultado y sincroniza al recuperarse PostgreSQL.
  Excepción: primer management command, sus dos paquetes `__init__`, servicio y pruebas forman el punto de entrada indivisible.

- [x] T-011 Proceso y volumen del monitor en Compose
  RF: RF-017 | Depende de: T-010 | Archivos: 3
  Hecho cuando: `docker compose config` contiene `observability-monitor`, `observabilitydata` y las variables de la sonda.

- [x] T-012 Modelo histórico de ventanas de mantenimiento
  RF: RF-015, RF-017, RF-019 | Depende de: T-008 | Archivos: 3
  Hecho cuando: `test_maintenance_window.py` valida orden, estados, unicidad futura e intervalos `[inicio, fin)`.

- [x] T-013 Cálculo mensual y comando de disponibilidad
  RF: RF-017, RF-019 | Depende de: T-010, T-012 | Archivos: 3
  Hecho cuando: `test_availability.py` cubre 99,5 %, huecos, activación, mantenimiento y `no_data` mediante el comando.

- [x] T-014 API administrativa de disponibilidad
  RF: RF-017 | Depende de: T-013 | Archivos: 3
  Hecho cuando: `test_availability_api.py` expone porcentaje, objetivo y `no_data` solo a administradores.

- [x] T-015 Modelo de incidentes operativos
  RF: RF-013 | Depende de: T-008 | Archivos: 3
  Hecho cuando: `test_incidents.py` impide dos incidentes abiertos con la misma clave y admite uno nuevo tras cerrar.

- [x] T-016 Motor de rachas y recuperación
  RF: RF-009, RF-010, RF-011, RF-012, RF-013 | Depende de: T-015 | Archivos: 2
  Hecho cuando: `test_incident_engine.py` cubre apertura, cinco/diez incumplimientos, tres sanas, `unknown` y deduplicación.

- [x] T-017 Simulación CLI de incidentes de dependencias
  RF: RF-008, RF-013 | Depende de: T-010, T-016 | Archivos: 3
  Hecho cuando: `test_incident_command.py` abre y cierra incidentes simulados sin endpoint público de chaos.

- [ ] T-018 Alertas y recuperaciones por correo
  RF: RF-008, RF-013 | Depende de: T-006, T-017 | Archivos: 2
  Hecho cuando: `test_incident_notifications.py` envía una apertura y una recuperación, sin duplicados mientras sigue abierta.

- [ ] T-019 Copias Redis y SQLite de destinatarios
  RF: RF-013, RF-018 | Depende de: T-004, T-009 | Archivos: 3
  Hecho cuando: `test_recipient_snapshots.py` demuestra uso de la última lista con BD/Redis caídos y arranque de contingencia.

- [ ] T-020 Caída simulada de BD extremo a extremo
  RF: RF-001, RF-003, RF-008, RF-013, RF-017 | Depende de: T-018, T-019 | Archivos: 3
  Hecho cuando: `test_database_outage_e2e.py` obtiene 503 y correo en menos de 120 s y recuperación tras tres sanas.

- [ ] T-021 Series Redis de peticiones y latencias
  RF: RF-004, RF-005 | Depende de: T-002 | Archivos: 2
  Hecho cuando: `test_metric_store.py` conserva contadores y muestras por minuto con TTL.

- [ ] T-022 Middleware de API y autenticación
  RF: RF-004, RF-005 | Depende de: T-021 | Archivos: 2
  Hecho cuando: `test_metrics_middleware.py` clasifica rutas, excluye observabilidad, ignora 4xx y registra duraciones.

- [ ] T-023 Agregación móvil y registro del middleware
  RF: RF-004, RF-005 | Depende de: T-022 | Archivos: 3
  Hecho cuando: `test_metric_aggregation.py` calcula tasa y p95 exacto en cinco minutos y la configuración activa el middleware.

- [ ] T-024 API de métricas actuales
  RF: RF-004, RF-005 | Depende de: T-014, T-023 | Archivos: 3
  Hecho cuando: `test_metrics_api.py` expone totales, tasa, muestras y p95 solo a administradores.

- [ ] T-025 Alerta por cinco ventanas de errores API
  RF: RF-009, RF-013 | Depende de: T-016, T-024 | Archivos: 3
  Hecho cuando: `test_api_error_alert.py` exige cinco cálculos válidos consecutivos, veinte peticiones y más del 5 %.

- [ ] T-026 Alerta por cinco ventanas de latencia
  RF: RF-010, RF-013 | Depende de: T-016, T-024 | Archivos: 3
  Hecho cuando: `test_auth_latency_alert.py` exige cinco cálculos válidos, diez muestras y p95 superior a un segundo.

- [ ] T-027 Modelo de fallos definitivos de correo
  RF: RF-006 | Depende de: T-005 | Archivos: 3
  Hecho cuando: `test_email_failure_event.py` valida fecha, origen, UUID y ausencia de destinatario/contenido.

- [ ] T-028 Hook del fallo final del outbox
  RF: RF-006 | Depende de: T-027 | Archivos: 3
  Hecho cuando: `test_delivery_failure_metric.py` registra solo el fallo final, no los reintentos temporales.

- [ ] T-029 Métrica de purgas y agregación de cinco minutos
  RF: RF-006 | Depende de: T-028 | Archivos: 3
  Hecho cuando: `test_email_failure_aggregation.py` incluye purgas y operativos y excluye eventos fuera de ventana.

- [ ] T-030 API de fallos de correo
  RF: RF-006 | Depende de: T-024, T-029 | Archivos: 3
  Hecho cuando: `test_metrics_api.py` expone el total móvil y el desglose seguro por origen.

- [ ] T-031 Alerta por tres fallos de correo
  RF: RF-011, RF-013 | Depende de: T-016, T-030 | Archivos: 3
  Hecho cuando: `test_email_failure_alert.py` abre con tres fallos elegibles y no abre con dos.

- [ ] T-032 Registro antirrecursivo del canal de alertas
  RF: RF-006, RF-014 | Depende de: T-006, T-031 | Archivos: 3
  Hecho cuando: `test_alert_email_failure.py` contabiliza el fallo de una alerta sin crear otra alerta.

- [ ] T-033 Inventario Redis por señales Celery
  RF: RF-007 | Depende de: T-021 | Archivos: 2
  Hecho cuando: `test_task_inventory.py` cubre publicación, ETA, ejecución, reintento, final y revocación por UUID.

- [ ] T-034 Registro de señales y worker real
  RF: RF-007 | Depende de: T-033 | Archivos: 3
  Hecho cuando: `test_task_inventory_worker.py` publica tareas reales y comprueba que cada instancia cuenta una sola vez.

- [ ] T-035 Métrica de tareas no terminadas
  RF: RF-007 | Depende de: T-024, T-034 | Archivos: 3
  Hecho cuando: `test_queue_metric.py` incluye listas, programadas, activas y reintentos, sin outbox ni periódicas adicionales.

- [ ] T-036 Alerta por diez evaluaciones de acumulación
  RF: RF-012, RF-013 | Depende de: T-016, T-035 | Archivos: 3
  Hecho cuando: `test_queue_alert.py` exige diez muestras consecutivas por encima de cien y recupera tras tres sanas.

- [ ] T-037 Servicio de validación del mantenimiento
  RF: RF-015 | Depende de: T-012 | Archivos: 2
  Hecho cuando: `test_maintenance_service.py` cubre 24 h exactas, antelación insuficiente, orden, zona y ventana activa inmutable.

- [ ] T-038 API de una única ventana futura
  RF: RF-015 | Depende de: T-037 | Archivos: 3
  Hecho cuando: `test_maintenance_api.py` crea, edita y cancela con permisos y conserva el estado anterior ante rechazo.

- [ ] T-039 APIs de acceso y próxima ventana
  RF: RF-015, RF-016, RF-018 | Depende de: T-038 | Archivos: 3
  Hecho cuando: `test_observability_access_api.py` distingue superadministradores y devuelve la próxima ventana a autenticados.

- [ ] T-040 Correos de alta y edición de mantenimiento
  RF: RF-016, RF-018 | Depende de: T-006, T-038 | Archivos: 3
  Hecho cuando: `test_maintenance_notifications.py` genera comunicaciones deduplicadas con fechas y zona actualizadas.

- [ ] T-041 Transiciones de ventana y alertas activas
  RF: RF-015, RF-017, RF-019 | Depende de: T-013, T-038 | Archivos: 2
  Hecho cuando: `test_maintenance_transitions.py` excluye disponibilidad sin silenciar incidentes ni recuperaciones.

- [ ] T-042 Cancelación con aviso y correo
  RF: RF-015, RF-016 | Depende de: T-040, T-041 | Archivos: 3
  Hecho cuando: `test_maintenance_cancellation.py` marca cancelada, retira el aviso y envía una única comunicación.

- [ ] T-043 Extracción del layout privado compartido
  RF: RF-016 | Depende de: T-039 | Archivos: 5
  Hecho cuando: las suites de inicio/perfil mantienen sesión, navegación y logout con `PrivatePageLayout`.
  Excepción: wrapper, dos páginas, composición de rutas y pruebas de regresión forman un refactor único sin cambio de comportamiento.

- [ ] T-044 Banner de mantenimiento con temporizadores
  RF: RF-016 | Depende de: T-039 | Archivos: 3
  Hecho cuando: `MaintenanceBanner.test.tsx` cubre antes, 24 h exactas, intervalo, inicio y cancelación con reloj simulado.

- [ ] T-045 Aviso global conectado en páginas privadas
  RF: RF-016 | Depende de: T-043, T-044 | Archivos: 3
  Hecho cuando: `PrivatePageLayout.test.tsx` consulta al montar/enfocar/sondear y muestra el aviso solo en páginas privadas.

- [ ] T-046 Navegación visible solo para superadministradores
  RF: RF-015, RF-018 | Depende de: T-039, T-043 | Archivos: 3
  Hecho cuando: `privateNav.test.tsx` oculta la entrada a usuarios normales y trata un 403 como denegación.

- [ ] T-047 Página de administración conectada y protegida
  RF: RF-015, RF-018 | Depende de: T-039, T-046 | Archivos: 3
  Hecho cuando: `AdminObservabilityPage.test.tsx` muestra datos reales en `/admin/observability` y bloquea acceso directo sin permiso.

- [ ] T-048 Campo fecha-hora accesible y formulario de ventana
  RF: RF-015 | Depende de: T-047 | Archivos: 3
  Hecho cuando: `MaintenanceForm.test.tsx` valida campos, foco, ISO UTC y zona con `datetime-local`.

- [ ] T-049 Alta, edición y cancelación desde la interfaz
  RF: RF-015, RF-016 | Depende de: T-042, T-048 | Archivos: 5
  Hecho cuando: `AdminObservabilityPage.test.tsx` completa lectura, edición, errores, guardado y cancelación en tres idiomas.
  Excepción: página, pruebas y tres catálogos tipados deben cambiar juntos para no dejar traducciones incompletas.

- [ ] T-050 Panel de destinatarios con alta y baja
  RF: RF-018 | Depende de: T-004, T-047 | Archivos: 3
  Hecho cuando: `RecipientsPanel.test.tsx` cubre carga, vacío, duplicado, alta, baja, errores y `processing`.

- [ ] T-051 Gestión de correos integrada en la página
  RF: RF-018 | Depende de: T-049, T-050 | Archivos: 5
  Hecho cuando: `AdminObservabilityPage.test.tsx` y `a11y` verifican ambos bloques, tres idiomas, teclado y foco.
  Excepción: integración, pruebas y tres catálogos tipados forman una sola pantalla accesible y traducida.

## Entregas

Rama de integración: `feat/observabilidad-y-disponibilidad`. Cada PR va contra ella y la siguiente
rama sale solo después del merge de la entrega anterior; no hay PR apilados.

- E-01 Estado restringido y comprobación real de dependencias
  Tareas: T-001, T-002 | Líneas estimadas: 390 | Rama: `feat/observabilidad-y-disponibilidad-estado`
  Cómo probarlo: ejecutar las pruebas del contrato y de acceso sin BD.

  ```bash
  cd backend && pytest apps/observability/tests/test_status.py
  ```

- E-02 Destinatarios editables y correo operativo de prueba
  Tareas: T-003, T-004, T-005, T-006, T-007 | Líneas estimadas: 400 | Rama: `feat/observabilidad-y-disponibilidad-correo-operativo`
  Cómo probarlo: gestionar destinatarios por API y enviar un correo al backend de memoria.

  ```bash
  cd backend && pytest apps/observability/tests/test_recipients_api.py apps/observability/tests/test_operational_email_api.py
  ```

- E-03 Monitor independiente con diario persistente
  Tareas: T-008, T-009, T-010, T-011 | Líneas estimadas: 390 | Rama: `feat/observabilidad-y-disponibilidad-monitor-sonda`
  Cómo probarlo: levantar el proceso y observar una comprobación registrada cada minuto.

  ```bash
  docker compose -f docker/docker-compose.yml up --build observability-monitor
  ```

- E-04 Disponibilidad mensual consultable por API y CLI
  Tareas: T-012, T-013, T-014 | Líneas estimadas: 360 | Rama: `feat/observabilidad-y-disponibilidad-disponibilidad`
  Cómo probarlo: ejecutar cálculo con huecos, mantenimiento y ausencia de datos.

  ```bash
  cd backend && pytest apps/observability/tests/test_availability.py apps/observability/tests/test_availability_api.py
  ```

- E-05 Incidentes con rachas y simulación CLI
  Tareas: T-015, T-016, T-017 | Líneas estimadas: 380 | Rama: `feat/observabilidad-y-disponibilidad-incidentes`
  Cómo probarlo: abrir y cerrar incidentes simulados sin enviar todavía correos.

  ```bash
  cd backend && pytest apps/observability/tests/test_incident_engine.py apps/observability/tests/test_incident_command.py
  ```

- E-06 Caída de BD con alerta y recuperación por correo
  Tareas: T-018, T-019, T-020 | Líneas estimadas: 390 | Rama: `feat/observabilidad-y-disponibilidad-alertas-dependencias`
  Cómo probarlo: ejecutar la caída simulada completa y medir el plazo de alerta.

  ```bash
  cd backend && pytest apps/observability/tests/test_database_outage_e2e.py
  ```

- E-07 Métricas actuales de errores API y latencia de autenticación
  Tareas: T-021, T-022, T-023, T-024 | Líneas estimadas: 400 | Rama: `feat/observabilidad-y-disponibilidad-metricas-http`
  Cómo probarlo: generar peticiones y consultar tasa y p95 agregados.

  ```bash
  cd backend && pytest apps/observability/tests/test_metric_aggregation.py apps/observability/tests/test_metrics_api.py
  ```

- E-08 Alertas por errores API y latencia
  Tareas: T-025, T-026 | Líneas estimadas: 300 | Rama: `feat/observabilidad-y-disponibilidad-alertas-http`
  Cómo probarlo: recorrer umbrales, mínimos de muestra, rachas y recuperación.

  ```bash
  cd backend && pytest apps/observability/tests/test_api_error_alert.py apps/observability/tests/test_auth_latency_alert.py
  ```

- E-09 Métrica de fallos definitivos de correo
  Tareas: T-027, T-028, T-029, T-030 | Líneas estimadas: 390 | Rama: `feat/observabilidad-y-disponibilidad-metricas-correo`
  Cómo probarlo: comprobar reintentos, fallo final, purgas y ventana móvil.

  ```bash
  cd backend && pytest apps/observability/tests/test_email_failure_aggregation.py apps/observability/tests/test_metrics_api.py
  ```

- E-10 Alerta de correo sin recursividad
  Tareas: T-031, T-032 | Líneas estimadas: 270 | Rama: `feat/observabilidad-y-disponibilidad-alertas-correo`
  Cómo probarlo: provocar tres fallos elegibles y el fallo del propio aviso.

  ```bash
  cd backend && pytest apps/observability/tests/test_email_failure_alert.py apps/observability/tests/test_alert_email_failure.py
  ```

- E-11 Inventario de tareas y alerta por acumulación
  Tareas: T-033, T-034, T-035, T-036 | Líneas estimadas: 400 | Rama: `feat/observabilidad-y-disponibilidad-cola-tareas`
  Cómo probarlo: publicar tareas reales y evaluar diez muestras por encima de cien.

  ```bash
  cd backend && pytest apps/observability/tests/test_task_inventory_worker.py apps/observability/tests/test_queue_alert.py
  ```

- E-12 Mantenimiento editable y APIs de acceso/aviso
  Tareas: T-037, T-038, T-039 | Líneas estimadas: 380 | Rama: `feat/observabilidad-y-disponibilidad-mantenimiento-api`
  Cómo probarlo: crear, editar, rechazar y cancelar ventanas mediante API.

  ```bash
  cd backend && pytest apps/observability/tests/test_maintenance_api.py apps/observability/tests/test_observability_access_api.py
  ```

- E-13 Comunicaciones y transiciones de mantenimiento
  Tareas: T-040, T-041, T-042 | Líneas estimadas: 340 | Rama: `feat/observabilidad-y-disponibilidad-mantenimiento-alertas`
  Cómo probarlo: comprobar correos, exclusión de disponibilidad y alertas no silenciadas.

  ```bash
  cd backend && pytest apps/observability/tests/test_maintenance_notifications.py apps/observability/tests/test_maintenance_transitions.py apps/observability/tests/test_maintenance_cancellation.py
  ```

- E-14 Aviso de mantenimiento visible en toda la aplicación privada
  Tareas: T-043, T-044, T-045 | Líneas estimadas: 390 | Rama: `feat/observabilidad-y-disponibilidad-aviso-mantenimiento`
  Cómo probarlo: ejecutar la suite y abrir inicio/perfil dentro de las 24 h previas a una ventana creada por API.

  ```bash
  pnpm --filter frontend test
  ```

- E-15 Administración visual de la ventana de mantenimiento
  Tareas: T-046, T-047, T-048, T-049 | Líneas estimadas: 400 | Rama: `feat/observabilidad-y-disponibilidad-admin-mantenimiento`
  Cómo probarlo: iniciar sesión como superadministrador y gestionar la ventana en `/admin/observability`; un usuario normal no debe ver la entrada ni acceder.

  ```bash
  pnpm --filter frontend test
  ```

- E-16 Administración visual de destinatarios operativos
  Tareas: T-050, T-051 | Líneas estimadas: 320 | Rama: `feat/observabilidad-y-disponibilidad-admin-destinatarios`
  Cómo probarlo: añadir y eliminar correos en `/admin/observability` y verificar teclado, foco y tres idiomas.

  ```bash
  pnpm --filter frontend test
  ```

## RF sin tarea

Ninguno.
