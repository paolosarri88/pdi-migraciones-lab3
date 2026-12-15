# Vigencia de residencia definitiva RM: recorrido de demostración

El ingreso conserva el trámite seleccionado y no obliga a completar el perfil antes de solicitar. Los medios de contacto se guardan después, en Avisos de tu solicitud. Una cuenta ciudadana por correo precarga su dirección; la identidad federada sintética no expone su correo técnico como contacto.

El formulario comienza con Tipo de trámite (Trámites particulares como primera opción), y mantiene Lugar donde será presentado como texto libre. La fecha se introduce y revisa en día/mes/año y se guarda como ISO. Los datos personales del fixture se pueden descargar con la propia sesión desde Documentos ficticios para ensayar.

Hay tres casillas: cédula anverso, cédula reverso y antecedente de residencia. Cada una acepta un PDF/JPG/PNG de hasta 5 MB. Al elegir un archivo se muestra un enlace local de vista previa y una papelera. La comprobación estructural se ejecuta antes de continuar y también antes de guardar en el servidor; los archivos incorrectos o incompletos devuelven el motivo al ciudadano y no reemplazan el documento existente. No se promete una duración fija: depende del OCR y de las páginas. La declaración de veracidad y el aviso de posibles retrasos deben confirmarse antes de enviar.

El OCR se ejecuta en el servidor: texto PDF si está disponible, Apple Vision en macOS y Tesseract en Docker. La detección por contenido y las comprobaciones de campos no autentican documentos. El reverso se reconoce sin exigir el encabezado del anverso. Para esta demo su visa debe indicar permanencia o residencia definitiva; un incumplimiento pide corrección y nunca produce por sí solo un rechazo final de la solicitud. El funcionario compara las fuentes y autoriza la emisión con un clic; las discrepancias bloquean la emisión y no se admite una anulación manual de las comprobaciones.

Las citas son opcionales, reservan bloques disponibles y ofrecen reprogramación autenticada. El envío real del correo necesita configurar un remitente; no se ha conectado Power Automate. Las copias recibidas fuera del portal y las consultas GEPOL/Registro Civil se ocultan en este expediente; las consultas institucionales siguen en la ficha de la persona.

Verificación local: pruebas de backend, inicialización de scripts y componentes de interfaz. La selección de archivos del navegador requiere aún la prueba manual del usuario; no se afirma una prueba visual completa de carga y emisión. Los cambios siguen locales, sin publicación.


## Ajuste posterior: comparación de cuatro fuentes y emisión bloqueada

El panel compara formulario/acceso, cédula, resolución y Migraciones en columnas. La referencia leída se busca por número dentro del fixture; no es una integración con SERMIG real. Un número desconocido o incoherente bloquea la emisión. Se retiró la alternativa de autorizar mediante una observación manual cuando hay discrepancias; el servidor rechaza el intento aunque se llame directamente al endpoint. El formulario genérico Guardar actualización se oculta en este expediente.

Se añadió OCR local para imágenes y PDF sin texto: Apple Vision en macOS y Tesseract con español/inglés en la imagen Docker. Se verificó el motor Apple Vision con una imagen ficticia y se observaron las lecturas del expediente local; los textos se muestran solo al funcionario. Las etiquetas de anverso/reverso son detecciones por contenido, no una garantía de autenticidad. No se deduce que hay dos caras solo porque existan dos archivos. No se ha verificado una integración externa ni la imagen Docker en ejecución.


## Identificación previa y extracción estructurada

Antes de comparar, cada archivo debe corresponder al requisito de su casilla. Si no corresponde, sus campos de comparación quedan vacíos y la interfaz lo indica expresamente; el texto bruto sigue siendo inspeccionable por el funcionario. La cédula tiene un conjunto de campos frontales y otro posterior (visa, profesión y MRZ de tres líneas). Un anverso solo nunca se marca completo. Las fechas se validan y normalizan a ISO; se presentan día/mes/año y el vencimiento debe ser posterior al día de revisión. No se verifica la firma ni la autenticidad del documento. La resolución usa un esquema propio de titular, RUN, número, folio, identificador del expediente, permiso y fechas; no se inventa una fecha de nacimiento que no figura en ella.

Las extracciones se guardan en document_extractions, vinculadas a la versión del documento, con huella del contenido y versión del analizador. Se usan solo dentro del expediente autorizado. Los casos de prueba añadidos usan datos sintéticos y cubren anverso sin reverso, cédula en casilla de resolución, vencimiento, fechas imposibles y formato de resolución. La detección es conservadora y puede pedir revisión si el OCR no reconoce etiquetas o la MRZ; no es un validador universal de cédulas.


## Consulta por referencia y rechazo documental

La evaluación ya no busca el registro de Migraciones mediante la identidad del usuario. Primero identifica el antecedente de otorgamiento y extrae su número; solo con esa referencia se consulta el fixture local. Sin referencia no se ejecuta consulta ni se devuelven datos del registro. Una referencia desconocida devuelve Sin registro, sin recurrir a la identidad para completar los datos. Los documentos rechazados quedan excluidos de la consulta y comparación, se elimina su extracción derivada activa y se conserva el archivo original y la observación como historial. En pantalla quedan cerrados, con estado Rechazado y sin desglose activo. No se ha obtenido una base de datos real ni existe una conexión oficial con SERMIG.

La presentación del expediente usa una escala tipográfica común, espacios de 12/16/20 px, tablas sin mayúsculas forzadas y una línea lateral de 3 px con borde completo. Las comprobaciones aparecen como filas compactas dentro de un desplegable. El enlace se titula Ver texto extraído del documento.


## Simplificación del ciudadano

El inicio elimina los contadores y conserva solicitudes recientes, próxima atención, otro trámite y avisos esenciales. Las filas con acción pendiente se resaltan y muestran un icono de advertencia. En el detalle se mantienen avisos, documentos, historial y datos de la solicitud; se retiran antecedentes declarados y la validación del funcionario. Los rechazos documentales tienen punto rojo en la línea temporal. Los documentos de expedientes cerrados se identifican como archivados, sin cambiar su decisión histórica ni asumir aprobación. Se oculta registrar llegada sin cita en la ficha de persona.

## Comparación cruzada e identidad de la cuenta

Las comprobaciones de nombre, RUN, nacimiento y tipo de residencia se realizan por pares entre las fuentes disponibles, incluso si no existe un registro de Migraciones. El RUN de la cuenta se obtiene de la sesión; el cliente no puede sustituirlo. No se trata el nombre editable del perfil como atributo autenticado. Mayúsculas, tildes, espacios y puntuación del RUN se normalizan; permanencia definitiva y residencia definitiva se consideran equivalentes. Las fechas se comparan en ISO.

La prevalidación avisa al ciudadano si el archivo no coincide con el RUN de su cuenta o con el formulario. El envío final vuelve a comparar todos los documentos mediante comprobantes firmados por el servidor, vinculados al usuario y con caducidad. La carga efectiva y el reenvío de antecedentes vuelven a comprobar los datos, independientemente de la interfaz. Las inconsistencias ya existentes siguen siendo visibles en el expediente y bloquean la emisión.

Migraciones se representa por una tabla independiente `migration_registry` en la base del portal. Se consulta por número de resolución; un ID interno solo se usa como alternativa si no hay número. Un número desconocido no crea una fila ni toma los datos del documento presentado como respuesta de Migraciones. La interfaz distingue consulta no realizada, consulta realizada sin registro y consulta con registro encontrado. La vigencia se modela como un estado, sin inventar una fecha de vencimiento de una residencia definitiva.

Solo los registros sintéticos del catálogo se precargan en el código. Las referencias adicionales para la demo se cargan manualmente con `tools/import_migration_demo.py --data-dir ... --record ...`; el archivo de entrada y los datos personales deben permanecer fuera del repositorio. El estado vigente de una referencia local es una condición simulada del caso, no una comprobación real. El número de resolución y el ID interno se conservan como campos distintos. No se conoce ni se ha implementado el contrato de una API institucional real.

Fuente de elegibilidad: PDI, https://pdichile.cl/tr%C3%A1mites-online/vigencia-residencia-definitiva-rm (titulares de Residencia Definitiva con domicilio RM). El audio aportado, aprox. 01:37–03:27, propone contrastar la resolución ya otorgada con el registro; no documenta una API ni garantiza que un documento de otorgamiento acredite por sí solo la vigencia actual.

## Mensajes breves al ciudadano

La revisión de archivos presenta una sola categoría de error: documento incorrecto, datos que no coinciden, ilegible, incompleto o vencido. Formato y tamaño siguen siendo restricciones de carga. Las comparaciones detalladas se conservan para la revisión del funcionario. Una discrepancia muestra «El documento no coincide con su información» y un enlace a Antecedentes en el asistente de nueva solicitud. Volver conserva los archivos; cambiar el formulario vuelve a comprobarlos. Las respuestas antiguas de una comprobación no deben sustituir una comprobación más reciente.

El flujo para menores queda pospuesto por decisión del usuario. No se muestra una indicación para marcar una opción de representación que aún no existe.

## Contacto posterior y nombre de quien emite

El ciudadano sin correo efectivo ni teléfono ve primero una pantalla exclusiva «Avisos de tu solicitud» al abrir su solicitud después del envío. Guardar un medio de contacto abre el detalle. Si ya tiene cualquiera de ambos medios, se omite este paso. El correo técnico de ClaveÚnica demo no cuenta como contacto, mientras que el correo de una cuenta registrada sí. El detalle no repite el formulario de contacto; las ediciones se realizan en Mi perfil desde la esquina superior derecha, con retorno a la solicitud.

El PDF termina con «Emitido por: [nombre del funcionario]». El nombre se guarda con la autorización y no cambia si luego se edita el perfil. Los certificados anteriores recuperan el nombre del actor al migrar los registros existentes. No representa una firma electrónica.

## Formulario de acceso ClaveÚnica demo

El acceso de demostración requiere RUN y clave local de prueba. No hay ingreso con un solo clic ni se reciben credenciales reales del proveedor. El formulario está vacío, mantiene una indicación visible de simulación y conserva el trámite seleccionado al iniciar sesión. Las cuentas ciudadanas registradas pueden usar su propio RUN y clave local; este acceso no permite roles de funcionario ni administrador. Ana se conserva como identidad ficticia opcional (DEMO-CU-001, AnaDemo2026!) para los documentos de ensayo existentes. El endpoint ya no admite el ingreso sin credenciales y limita intentos incorrectos. La integración institucional real sigue siendo un recorrido separado que redirige al proveedor.

## Tótem, cuenta automática y expediente presencial

El tótem pide la cédula por delante y por detrás. El servidor la lee con el mismo OCR y analizador del trámite y guarda los datos leídos junto a la captura. Sin cita, el RUN leído asocia la llegada a la cuenta existente; si no existe, se crea una cuenta ciudadana sin clave con nombre, RUN, nacionalidad y nacimiento leídos. La asociación por RUN no autentica: el funcionario contrasta foto y cédula en el mesón. Con cita, se avisa al funcionario si el RUN leído no coincide con la cuenta de la cita. Las citas de días posteriores también se aceptan en el tótem.

La ficha de la persona muestra la foto, la cédula por ambos lados y los datos leídos. Al crear una solicitud presencial de vigencia durante una atención, la solicitud online activa del mismo trámite se cierra con el evento «Continúa en atención presencial» y se avisa al ciudadano; la cédula del tótem ocupa sus casillas y se valida como cualquier archivo. El funcionario escanea y sube el resto; la tabla se completa a medida que cada archivo pasa la comprobación. En presencial, el botón es «Firmar e imprimir» y el correo o teléfono confirmados en ese momento se guardan para toda la cuenta.

La citación no se confirma: el ciudadano la ve como «Programada» y solo puede reprogramarla. Un bloque sigue disponible mientras haya algún funcionario activo sin cita a esa hora; un día sin bloques aparece en gris. Las citas ya pasadas se muestran en Atenciones anteriores sin acciones. El envío real de correo sigue dependiendo de configurar SMTP; no se envían SMS.

## Verificación en el tótem (sin pasos para el funcionario)

El tótem verifica antes de entregar el número de atención; si algo no calza, se lo explica a la persona y le ofrece repetir ese paso:

- **Cédula ilegible o sin RUN y nombre:** "Escanear la cédula de nuevo".
- **Llegada con cita y RUN distinto al de la persona citada:** la cédula se rechaza y la cita sigue vigente.
- **Rostro:** `face_match.py` compara la foto de la cámara con la de la cédula usando YuNet (detector) y SFace (rasgos), modelos abiertos de OpenCV Zoo guardados en `models/`. Desde una similitud de 0,363 se considera la misma persona (umbral publicado del modelo). Si no coincide, o no se ve un rostro, el tótem pide "Volver a tomar la foto". Las imágenes no salen del servidor.
- **Sin cita:** el RUN leído vincula la llegada a la cuenta existente o crea la cuenta. Una cuenta con nombre genérico ("Ciudadano de prueba") toma el nombre de la cédula verificada.

El funcionario recibe la llegada con nombre en la fila, la verificación facial en la ficha y un panel **Datos por completar** solo con lo que la cédula no trae (domicilio y, si falta, correo o teléfono).
