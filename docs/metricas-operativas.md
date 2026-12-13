# 07. Administrador y métricas operativas

Implementado el 12 de diciembre de 2026. Acceso: `/administracion`, exclusivamente con rol administrador. Se mantienen los controles de habilitar/deshabilitar cuentas; la propia cuenta no se puede deshabilitar. Ciudadanos y funcionarios reciben 403 en las API de métricas y exportación.

## Qué incluye

- Filtros por fechas, sede, trámite y canal; 30 días por defecto, hasta 366 días y sin fechas futuras.
- Solicitudes ingresadas, pendientes, resueltas, requerimientos de antecedentes y visitas repetidas vinculadas.
- Medianas, percentil 90 y tamaño de muestra de espera, llegada a llamado, atención y resolución.
- Pendientes por antigüedad: menos de 7 días, 7–29, 30 o más.
- Carga actual, atenciones finalizadas, resoluciones atribuibles y duración por funcionario, sin ranking de velocidad.
- Señal de conexión reciente, actividad, atención abierta y disponibilidad; actualización cada 30 segundos mientras la página está visible. Las actualizaciones conservan los filtros que se están editando.
- Serie diaria e ingresos por tipo; descarga CSV de agregados sin nombres ni documentos ciudadanos.
- Auditoría de cambios de estado, asignación, momentos de atención y habilitación de cuentas. Últimos 20 cambios globales visibles. Las correcciones quedan registradas.

## Nuevo recorrido presencial

1. El tótem registra la llegada existente (`visits.entered`).
2. El funcionario pulsa **Llamar persona**: reserva el turno, asigna módulo y registra `called_at`. Se mantiene `started` por compatibilidad histórica; no representa el inicio efectivo de la nueva medición.
3. Cuando la persona llega al mesón, pulsa **Iniciar atención en mesón**: registra `service_started_at`, una sola vez.
4. **Finalizar atención** registra `finished`. Solo el responsable puede iniciar o finalizar. Sigue vigente una atención simultánea por funcionario.

Las API históricas pueden finalizar atenciones que carecen de inicio efectivo; aparecen como incompletas y se excluyen del cálculo de duración. No se inventan fechas antiguas. La interfaz nueva pide el inicio efectivo antes de ofrecer finalizar.

## Definiciones y límites

| Indicador | Definición |
| --- | --- |
| Cohorte de solicitudes | Fecha de ingreso dentro del período; estado actual. Una resolución posterior al período también cuenta si pertenece a esa cohorte. |
| Cohorte de atenciones | Fecha programada o fecha de recepción dentro del período; estado actual. |
| Espera | Llegada hasta inicio efectivo, incluido desplazamiento después del llamado. |
| Atención | Inicio efectivo hasta finalización. |
| Resolución | Ingreso hasta último evento de resolución vigente, para solicitudes actualmente resueltas. |
| P90 | Percentil con interpolación lineal entre posiciones de la muestra ordenada. |
| Carga actual | Pendientes actualmente asignados; aplica sede/trámite/canal, no el período histórico. |
| Sin visita registrada | Numerador: solicitudes online resueltas de tipos elegibles, sin llegadas vinculadas ni llegadas no vinculadas del mismo usuario entre ingreso y resolución. Denominador: resueltas de tipos elegibles de la cohorte. Casos inciertos se informan y no se suman al numerador. |

Tipos elegibles son una definición del piloto (`DIGITAL_ELIGIBLE`), no una declaración normativa sobre trámites reales de PDI. “Sin visita registrada” no prueba que una visita se haya evitado: se necesita línea base comparable y datos reales. Toda la interfaz identifica los datos como demostración académica.

Fechas: `America/Santiago`; campos históricos sin zona se interpretan en esa zona. Duraciones negativas, fechas ausentes o ilegibles se excluyen, sin convertirlas en cero. La calidad del registro se muestra junto a los resultados. Para resoluciones antiguas, el autor se atribuye por nombre únicamente cuando corresponde a una cuenta de funcionario/admin única; en caso contrario se muestra sin atribución.

La sede de una solicitud se obtiene de sus citas; sin citas es **Sin sede vinculada**. Una solicitud con citas en distintas sedes pertenece a cualquiera de ellas al filtrar. Las atenciones provisionales sin solicitud no tienen tipo de trámite y quedan fuera al filtrar un tipo específico.

## Presencia

El navegador del personal envía una señal cada 30 segundos si está visible. Solo se registra si hubo interacción de teclado/puntero, sin registrar teclas, contenido ni movimientos. **Disponible**: señal en últimos 90 segundos y actividad en últimos 5 minutos, sin atención abierta. **Atendiendo** o **Esperando llegada al mesón**: atención abierta e inicio efectivo registrado o pendiente, respectivamente. **Sin actividad reciente**: conexión vigente sin interacción reciente. **Sin conexión reciente**: cierre de sesión o señal vencida.

Esto no mide productividad, asistencia laboral ni rendimiento. Una atención puede seguir abierta aunque la conexión caduque; el panel lo indica. Varias pestañas/sesiones se agregan por persona. No se hace comparación biométrica ni análisis IA para estas métricas.

## Datos, auditoría y despliegue

`admin_metrics.py` se instala después de `portal_v7`. Añade dos columnas nullable a `visits`, y tablas `staff_presence` y `operational_audit` con índices. La migración es aditiva, compatible con SQLite y PostgreSQL mediante la capa existente. Incluido en Dockerfile y en el empaquetado de entrega. No requiere variables de entorno ni servicios cloud nuevos.

La auditoría se escribe en la transacción de la acción exitosa: guarda actor, entidad, antes/después y fecha. Un error revierte la transacción. Los cambios posteriores no borran la auditoría. Es un registro anexado por la aplicación, no un log criptográficamente inmutable ni una solución completa de cumplimiento. No se registran contraseñas, documentos o contenido de teclado.

La agregación consulta las tablas existentes y agrupa en memoria sin consultas por cada solicitud. Es adecuada para el tamaño del prototipo; para un volumen institucional debe migrarse a agregaciones SQL/paginación, retención de presencia y auditoría y controles de observabilidad. El intervalo de presencia y refresco suma peticiones normales al servicio existente; no utiliza IA ni crea infraestructura.

## Validación

Ejecutar `python -m unittest discover -s tests -q` en un entorno aislado. Nunca apuntar la suite a la base de producción. Incluye casos de tiempos conocidos, percentiles, zona horaria, datos ausentes, filtros, incertidumbre del indicador digital, permisos, CSRF, presencia/cierre de sesión, propiedad de atención e idempotencia del inicio. La suite existente verifica los demás flujos.

Prueba manual local: iniciar sesión en `/login` con administrador (abre directamente Administración), aplicar canal/sede/fechas, comprobar CSV y presencia de otra sesión, recorrer llamado → inicio → fin y actualizar métricas. Ciudadano, funcionario y administrador comparten el formulario; el destino depende del rol de la cuenta autenticada. Cuentas y documentos siguen siendo de demostración.
