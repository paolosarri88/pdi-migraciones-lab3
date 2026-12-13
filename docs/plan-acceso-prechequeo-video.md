# Acuerdos de diseño: acceso ciudadano, revisión previa y video

Conversación del 12 de diciembre de 2026. Esta es una propuesta de avance, no una declaración de funcionalidades ya implementadas ni de políticas autorizadas por PDI.

## Checklist

Actualización del 13 de diciembre: adaptador ClaveÚnica y perfil posterior al ingreso implementados y probados localmente; la conexión oficial requiere credenciales institucionales. Ver [configuración y límites](claveunica.md). El checklist compartido contiene la verificación independiente por avance.

- [ ] Catálogo público; solicitar conserva trámite elegido al autenticar.
- [ ] Simulación explícita de ClaveÚnica: perfil interno tras autenticar, sin emitir ClaveÚnica ni RUN reales.
- [ ] Definir acceso alternativo con RUN y sin RUN, recuperación segura y correo verificado.
- [ ] Matriz por trámite validada con PDI: quién solicita, identificación admitida, canal, representación y entrega.
- [ ] Solicitudes propias frente a representación; diseñar casos de menores y acreditar representación según trámite.
- [ ] Prechequeo automático al reservar y actualizar documentos, versionado y sin bloquear la reserva por fallos de consulta.
- [ ] Alertas solo ante hallazgos; sin generar una tarea obligatoria para cada cita.
- [ ] Desglose interno con fuente, fecha, regla, evidencia, estado de cobertura y revisión humana.
- [ ] Invalidar/recalcular hallazgos cuando cambian datos; registrar resolución de alertas, evitando duplicados.
- [ ] Separar permiso de ver alertas institucionales del acceso general a la agenda.
- [ ] Demostrar escenarios: sin diferencias detectadas, documento ajeno/vencido, consulta no disponible y observación institucional simulada.
- [ ] Video: mencionar FIFO para llegadas presenciales; agenda por horario, no por antigüedad de reserva.
- [ ] Medir duración del video y confirmar límite de la rúbrica; preparar versión de cinco minutos.
- [ ] Futuro: aviso inteligente de alta demanda basado en pendientes, antigüedad y capacidad efectiva del equipo por trámite; umbrales configurables, recuperación con histéresis y sin prometer plazos calculados solo por funcionarios conectados.

## Identidad y roles

Mantener un rol ciudadano, con nacionalidad, residencia declarada y método/nivel de identificación como atributos independientes. Residente extranjero es también extranjero; no crear seis roles con privilegios distintos por nacionalidad.

Propuesta de métodos: (1) ClaveÚnica con RUN/nombre/apellidos devueltos por el proveedor; (2) sin ClaveÚnica con RUN y documento, nombre y contacto verificable; (3) sin RUN con tipo/número/país emisor del documento, nombre y contacto verificable. Un correo verificado acredita control del buzón, no identidad. El perfil alternativo comienza pendiente de verificación; sus posibilidades dependen de la matriz del trámite. No vincular cuentas automáticamente por coincidencia de nombre o correo.

El seguimiento siempre exige autenticación. Conocer un RUN o folio no basta para acceder al expediente. Notificaciones son configurables; el medio que se use para acceso/recuperación debe verificarse. La captura de documentos se limita a lo requerido por el procedimiento.

ClaveÚnica es autenticación federada OpenID Connect: redirección al proveedor, autenticación allí, retorno de código, validación/intercambio en backend y consulta de información del usuario. Requiere credenciales institucionales; no es una base pública de personas. El adaptador está preparado, pero sin habilitación la PoC mantiene cuentas de demostración y el botón oficial desactivado.

Menores: desde los 14 años pueden obtener ClaveÚnica si cumplen requisitos; eso no determina por sí solo que puedan iniciar cualquier procedimiento sin representante. Separar solicitante/representante de beneficiario, registrar vínculo y verificar la representación exigida. No crear cuentas con contraseñas del menor compartidas con un adulto.

## Matriz de procedimiento

Definir por trámite: quién puede solicitar, documentos de identificación admitidos, forma de autenticación, canal remoto/presencial/mixto, posibilidad de solicitud en representación y nivel de identificación necesario para emitir/entregar el resultado. Es configuración institucional aprobada, no una decisión libre de un funcionario para cada persona ni una inferencia de IA. Para la PoC, etiquetar toda regla aún no validada como supuesto académico.

## Prechequeo: reglas y apoyo IA

Primero reglas de backend: campos faltantes, fechas, formato, duplicados y coincidencias de identificadores con el perfil. IA/OCR solo para extracción y ayuda sobre archivos no estructurados; conservar incertidumbre, fuente y evidencia. No pedir al modelo inventar o deducir antecedentes policiales. Una consulta institucional real requeriría una integración y permisos propios; en la PoC se usa el simulador.

Ejecutar automáticamente al guardar cita o cambiar datos/documentos. Guardar versión/huella de entradas y resultado para no repetir consultas ni llamadas IA sin cambios; recalcular cuando cambian los antecedentes. Una futura actualización antes de la cita requerirá definir planificación y frescura de fuentes. No afirmar que un control de coherencia autentica el documento ni descarta otros problemas.

Estados propuestos: sin inconsistencias detectadas (dentro de lo efectivamente comprobado), hallazgo, no evaluado y consulta no disponible. El funcionario ve exclamación solo si hay hallazgos. Puede abrir el detalle antes de la cita cuando tenga disponibilidad o al atender a la persona. No exigir una aprobación manual para todas las citas. Las alertas mantienen fuente, fecha, evidencia, regla y revisión/resolución trazable; no cancelan ni alteran automáticamente el turno. La información institucional sensible se restringe al personal habilitado.

Ejemplo sintético: un pasaporte subido tiene un identificador distinto al declarado. Se mantiene la cita y aparece «Diferencia de identificación: revisar documento». Ejemplo institucional separado: respuesta de simulador «Observación que requiere verificación», sin clasificar a la persona como delincuente ni decidir actuaciones policiales.

## Ideas guardadas para el video

Frase propuesta: «La cola presencial aplica FIFO según la llegada registrada en el tótem. El funcionario puede seleccionar otro turno cuando corresponde, por ejemplo si alguien no responde». No afirmar FIFO por fecha en que se reservó una cita: la agenda se ordena por horario de atención. La implementación actual coloca primero las atenciones en curso, luego las personas presentes por llegada; permite selección manual.

Escenas candidatas para una versión de cinco minutos: catálogo y acceso (45 s), solicitud documental (60 s), cita y alerta explicable (60 s), tótem/fila/inicio-fin (75 s), administrador e indicadores (45 s), arquitectura y límites de simulación (15 s). Ajustar con ensayo y rúbrica; no asegurar que un video más largo sea aceptado.

Fuentes revisadas: https://www.claveunica.gob.cl/instituciones ; https://www.chileatiende.gob.cl/fichas/11331/1/pdf ; guía técnica oficial de integración ClaveÚnica. Las reglas específicas de representación y canales de cada trámite siguen pendientes de validación institucional.
