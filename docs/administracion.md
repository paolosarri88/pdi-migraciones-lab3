# Portal administrativo

El administrador supervisa cifras agregadas y cuentas del equipo. La API le deniega fichas, documentos, simuladores institucionales y decisiones de solicitudes ciudadanas. El funcionario conserva las facultades operativas de atención.

## Indicadores

- Solicitudes: cohorte de ingreso entre las fechas seleccionadas, con su estado actual. El filtro de funcionario corresponde al responsable actualmente asignado.
- Certificados y rechazos finales: acciones de vigencia registradas durante el período, atribuidas al actor de la decisión, aunque la solicitud se haya abierto antes.
- Aprobación: resueltas / (resueltas + rechazadas) de la cohorte. No mide calidad del funcionario. Pendientes y cierres administrativos quedan fuera.
- Llegadas: registros físicos de visitas; no son personas únicas ni solicitudes del canal presencial. Se filtran por fecha de llegada y funcionario que atendió; no por canal.
- Presencia actual: última señal en 90 segundos, independiente del período histórico. No equivale a trabajo realizado.
- Sesiones: inicios de sesión explícitos registrados desde la activación. No se reconstruyen sesiones antiguas. Se filtran por fecha de ingreso y usuario, no canal.
- API: agregados diarios por plantilla de ruta, método y estado HTTP, con media de respuesta. No se guardan URL concretas, parámetros, cuerpo, IP ni contraseñas. HTTP 4xx se separa de errores 5xx. La telemetría no es una medición de uptime ni de servicios externos.

El gráfico permite seleccionar Uso registrado de la demo o Escenario histórico ilustrativo. Este último contiene cifras inventadas, no aplica filtros y nunca se inserta en las tablas operativas. Sirve para presentar una hipótesis de adopción digital, no evidencia de reducción real de visitas.

Los motivos de rechazo son categorías administrativas. No se expone el texto libre del expediente porque puede contener información personal. Se conserva en el circuito de atención del funcionario.

Exportación CSV: únicamente agregados de uso registrado, sin datos ciudadanos ni serie ilustrativa.

## Supervisión de solo lectura

- `/administracion/fila` consulta `/api/admin/queue`: turno anónimo, sede, llegada, espera hasta inicio efectivo, tiempo en atención y funcionario. La marca de 30 minutos es una referencia visual, no un SLA institucional.
- `/administracion/solicitudes` consulta `/api/admin/requests`: folio sin enlace, trámite, canal, estado, ingreso, antigüedad abierta, tiempo sin actualización y responsable. Incluye búsqueda, filtros y paginación de 30 filas. No devuelve identificadores de ciudadanos, datos de formulario ni documentos.
- No se habilitan acciones de atención ni de resolución para el administrador. Las antiguas rutas de fila y bandeja se redirigen a estas vistas administrativas.
- Personas, agenda operativa y consulta institucional se mantienen fuera del menú administrativo.

Las pruebas heredadas se adaptaron al nuevo contrato de roles: 403 para acciones operativas del administrador; otro funcionario para comprobar la firma del emisor. El flujo presencial y sus archivos no se modificaron como parte de este ajuste.
