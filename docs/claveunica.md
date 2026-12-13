# Integración ClaveÚnica: código preparado, habilitación pendiente

El adaptador Flask en `citizen_access.py` implementa el flujo de la guía oficial: autorización con `openid run name`, comprobación de estado, intercambio del código en backend, consulta POST a UserInfo y cierre de sesión federado. Usa los endpoints oficiales fijos bajo `https://accounts.claveunica.gob.cl`. No recibe ni almacena la contraseña ClaveÚnica. No se han utilizado credenciales de ejemplo del manual ni se han enviado solicitudes institucionales en nombre de PDI.

## Qué falta para llamadas reales

La guía y el formulario de Gobierno Digital exigen una institución responsable, contacto administrativo institucional, credenciales entregadas oficialmente y URIs registradas. Sandbox/QA usan identidades de prueba del proveedor. Los datos de personas reales corresponden a producción, cuyas credenciales requieren certificación y activación. Ingresar personalmente al portal de Gobierno Digital no habilita nuestra aplicación ni convierte al estudiante en representante institucional.

Se revisó el entorno de ejecución: no hay CU_CLIENT_ID/CU_CLIENT_SECRET configurados. Por eso la interfaz indica «pendiente de habilitación» y no envía al ciudadano a un acceso que no pueda completarse. Las pruebas de protocolo son locales con respuestas controladas, no llamadas al proveedor.

Fuentes: [manual oficial](https://cms-dgd-prod.s3-us-west-2.amazonaws.com/uploads/pdf/Guia_Tecnica_de_integracion_a_ClaveUnica__8.pdf), [integración institucional](https://www.claveunica.gob.cl/instituciones) y formulario adjuntado por el usuario el 12 de diciembre de 2026. La guía incluye ejemplos en varios lenguajes; no son credenciales utilizables ni sustituyen la habilitación institucional. El proyecto usa Python/Flask, con HTTP estándar de Python.

## Configuración

| Variable | Valor |
| --- | --- |
| CU_ENV | disabled (predeterminado), sandbox, qa o production |
| CU_CLIENT_ID | Identificador entregado a la institución |
| CU_CLIENT_SECRET | Secreto recibido por variable segura/Secret Manager, nunca código ni archivo versionado |
| CU_REDIRECT_URI | URL HTTPS pública registrada, con ruta `/auth/claveunica/callback` |
| CU_LOGOUT_URI | URL HTTPS pública registrada para volver al portal al cerrar sesión |
| CLOUD_DEPLOYMENT | 1, activa cookies Secure |
| CU_PRODUCTION_APPROVED | 1 solo después de certificación/activación institucional |

No se habilita con localhost, IP, HTTP, query o fragmento en las URIs. Producción exige callback en subdominio `.gob.cl` y aprobación explícita. No activar con el dominio académico como si fuera un sitio oficial. Terraform incluye variables opcionales `claveunica_*` y referencia a un secreto existente; con los valores predeterminados no añade recursos ni altera servicios. No se ha ejecutado apply ni desplegado esta integración.

Al recibir credenciales autorizadas: guardar el secreto por un canal seguro, configurar el ambiente y las dos URIs exactas aprobadas, publicar la revisión, revisar disponibilidad en `/api/auth/claveunica/status` y ejecutar un único recorrido controlado con los RUN de prueba autorizados. No hacer pruebas de carga al proveedor. Para producción, completar además la habilitación/certificación de la institución y la revisión de privacidad/operación del portal antes de utilizar datos reales.

## Controles implementados

- Estado aleatorio vinculado a sesión, vencimiento de cinco minutos y consumo atómico persistido en base; no puede reutilizarse entre workers.
- HTTPS, cookies Secure, tiempos de espera y límite de respuesta; no seguir redirecciones en token/UserInfo.
- Tokens y secretos solo en memoria durante el intercambio; mensajes de error sin respuestas sensibles.
- RUN con dígito verificador y campos de nombre validados; identidad por RUN y ambiente, no por nombre, correo o `sub`.
- Perfil ciudadano nuevo con contraseña aleatoria inaccesible; sin elevación a funcionario/admin. No fusiona automáticamente con una cuenta existente del mismo RUN ni entre ambientes.
- Continuación solo hacia rutas locales permitidas, preservando el trámite seleccionado.
- Callback sin caché y sin referer. En el despliegue institucional, redactar `code` y `state` de registros de proxy/servidor y revisar retención de datos.
- Logout local seguido del endpoint oficial con URI registrada. La aplicación no está certificada por Gobierno Digital; requiere revisión institucional antes de producción.

## Completar perfil

Los ciudadanos con perfil pendiente ven tres pasos después del login: ingreso realizado, contacto y continuar. Correo para notificaciones y confirmación del correo; teléfono opcional. Se puede posponer y volver a preguntar en el siguiente login. La confirmación por repetición no es verificación de propiedad del correo. No se cambia el correo de acceso de la cuenta ni se envían mensajes externos: los proveedores siguen pendientes. Desde el botón de perfil se pueden editar los contactos. Los funcionarios/admin conservan su acceso habitual.

## Cómo verificar

1. Sin variables CU, abrir `/login`: botón federado pendiente y cuentas de demostración disponibles; `/auth/claveunica/start` devuelve 503 sin salir al proveedor.
2. Pulsar Solicitar en catálogo público, ingresar como ciudadano de prueba y comprobar que se conserva el trámite elegido.
3. Posponer perfil, cerrar sesión y volver a ingresar: debe pedirlo otra vez.
4. Guardar correos distintos: error; guardar contacto válido: permite continuar y deja de insistir al siguiente ingreso.
5. Ingresar como funcionario/admin: no pide el perfil ciudadano y conserva permisos.
6. Ejecutar `python -m unittest discover -s tests -q`: cubre estado incorrecto, vencimiento, cancelación, fallo de proveedor, replay, reutilización de identidad, configuración incompleta, CSRF y contacto.
7. Solo con credenciales oficiales: probar ida y retorno en sandbox con una identidad de prueba autorizada. Marcar esta verificación como pendiente hasta contar con evidencia real.

## Recorrido simulado habilitado para la demo

El botón «Ingresar con ClaveÚnica · Demo» abre `/claveunica-demo`, explica que es una simulación y utiliza exclusivamente la identidad fija Ana Ciudadana Demo, identificador `DEMO-CU-001`. No pide RUN ni contraseña real ni copia la página oficial. Al continuar, un POST con CSRF crea o reutiliza un perfil ciudadano interno y regresa al perfil o trámite elegido. El servidor ignora nombres, roles e identificadores proporcionados por el cliente. No hay llamadas al proveedor ni cierre de sesión en ClaveÚnica oficial.

Puede deshabilitarse con `CU_DEMO_ENABLED=0`; siempre se deshabilita cuando `CU_ENV=production`. No confundir este recorrido con pruebas sandbox del servicio oficial ni con autenticación real. Los datos del perfil se ofrecen primero, con «Guardar y continuar» y una alternativa «Continuar al portal», sin impedir navegar por las demás secciones. La demo muestra avisos dentro del portal y no envía correos ni WhatsApp.
