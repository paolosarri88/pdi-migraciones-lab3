# Preguntas atendidas por una persona

Al final de `/ayuda`, el ciudadano autenticado puede enviar asunto y pregunta. Se guarda un número de consulta; permanece pendiente de respuesta hasta que un administrador publica una contestación. El ciudadano consulta sus preguntas y respuestas en esa misma sección y recibe un aviso del portal. Los funcionarios no acceden a esta bandeja; los administradores la ven al final de `/administracion`, con botón de actualización y avisos propios. Solo se muestran 50 consultas recientes al ciudadano y 100 al administrador, con pendientes primero.

Las preguntas no pasan por el chatbot ni se envían a un modelo. El modo del chatbot sigue siendo orientación guiada por reglas. Gemini es la alternativa preferida, todavía no conectada.

## Correo al administrador

No existe un correo real de destinatario ni un servicio SMTP configurado en esta instalación. `admin@demo.pdi.cl` es una cuenta ficticia de acceso, no un buzón operativo.

Configurar exclusivamente en el servidor:

- `SUPPORT_ADMIN_EMAIL`: correo real del administrador destinatario.
- `SMTP_HOST`, `SMTP_PORT` (587 STARTTLS o 465 TLS), `SMTP_USER`, `SMTP_PASSWORD` y `SMTP_FROM`: configuración del proveedor de correo autorizado. Nunca guardar contraseñas en Git.
- `PORTAL_PUBLIC_URL`: URL pública del portal que aparecerá en el aviso.

Con configuración completa, al recibir la pregunta se intenta enviar el correo después de confirmar su persistencia. El aviso contiene número y enlace a la bandeja; el texto de la pregunta y datos personales permanecen en el portal autenticado. Que SMTP acepte el mensaje no garantiza entrega al buzón; revisar también el proveedor y spam. Las respuestas al ciudadano se publican dentro del portal, no se envían por correo.

El estado del aviso se conserva como pendiente, en proceso, aceptado por servidor SMTP o fallido. Un fallo de correo no pierde ni invalida la pregunta. El administrador puede reintentar pendientes y fallidos desde su bandeja; no hay trabajador de reintentos automáticos. Una interrupción del proceso durante un envío puede dejar el estado en proceso y requiere revisar el proveedor antes de intervenir; SMTP no garantiza entrega exactamente una vez. Configurar las variables posteriormente no envía retroactivamente los pendientes sin reintento.

## Verificación

- [ ] Ciudadano: Ayuda → Déjanos tu pregunta → completar asunto y pregunta → enviar y comprobar número, estado y Mis preguntas.
- [ ] Administrador: abrir el aviso o ir a Administración → Consultas ciudadanas; responder y publicar.
- [ ] Ciudadano: volver a Ayuda o abrir su aviso; comprobar la respuesta humana.
- [ ] Otra cuenta ciudadana y funcionario: comprobar que no pueden consultar o responder preguntas ajenas.
- [ ] SMTP sin configurar: pregunta guardada y aviso interno; correo indicado como pendiente, sin afirmar envío.
- [ ] Con SMTP configurado y destinatario autorizado: verificar correo real y acceso al enlace tras autenticarse. No se realizó este envío real en el cambio.
- [ ] Proveedor caído: pregunta guardada y estado fallido; restaurar proveedor y reintentar.

Las pruebas usan una base aislada y sustituyen el envío SMTP. No se enviaron correos a terceros ni se contrataron proveedores. La interfaz escapa preguntas y respuestas; el servidor exige permisos y CSRF, valida longitudes y limita frecuencia por sesión. No es un canal de emergencias ni una solicitud formal. La sesión limita envíos, no sustituye controles globales para un despliegue público.
