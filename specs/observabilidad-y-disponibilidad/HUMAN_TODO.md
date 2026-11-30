# Acciones humanas: observabilidad-y-disponibilidad

- [ ] Preparar un entorno de verificación para implementar la feature: habilitar la virtualización y WSL2 en esta máquina o usar una máquina virtual/VPS con Docker, Python y Node disponibles. Antes de T-001 debe ejecutarse la suite previa; en esta máquina Docker no arranca porque WSL2 no tiene habilitada la virtualización y `pytest` no está instalado localmente.
- [ ] Generar un secreto aleatorio para `OBSERVABILITY_MONITOR_TOKEN` y guardarlo cifrado con SOPS + age en la configuración de producción. Debe inyectarse tanto en el backend como en `observability-monitor`; nunca debe escribirse en el repositorio ni en `.env`.
- [ ] Configurar en producción `OBSERVABILITY_HEALTH_URL` con la URL interna alcanzable por el monitor para `/api/observability/status/`.
- [ ] Revisar antes del primer despliegue la lista de arranque `MAINTENANCE_ALERT_EMAILS`. Después de la migración, gestionar los destinatarios desde `/admin/observability`; la lista de entorno solo queda como contingencia de arranque.
- [ ] Confirmar que las credenciales SMTP de producción ya configuradas permiten el envío directo del monitor y realizar en staging la prueba controlada de caída y recuperación de PostgreSQL antes de aplicar el cambio en producción.
