# Verificación de perfil y acceso simulado

Fecha: 13-12-2026, America/Santiago. Revisión técnica realizada en esta sesión por el asistente con autorización del usuario. No se atribuye una revisión independiente a otra persona.

## Resultado

Recorrido local aprobado en una base SQLite separada, puerto 8098. Suite completa: 60 pruebas Python aprobadas; scripts de frontend cargados juntos y comprobaciones de interfaz aprobadas. El adaptador oficial de ClaveÚnica se prueba con respuestas controladas, sin autenticar personas reales.

Se corrigió un error de sintaxis local en `citizen_assistant.py` (`y ddef` en lugar de `def`) que impedía importar la aplicación. Se añadió `test_simulated_profile_full_journey` para cubrir el recorrido de forma repetible sin cambiar la base habitual de la demo ni la base cloud.

## Recorrido de navegador comprobado

- [x] Catálogo accesible sin sesión.
- [x] Seleccionar Certificado de viajes conserva `/nueva?tipo=viajes` durante login y simulación.
- [x] ClaveÚnica Demo muestra una identidad ficticia, sin pedir RUN ni contraseña real.
- [x] Primer ingreso abre el perfil pendiente.
- [x] Continuar al portal sin guardar abre el trámite elegido.
- [x] Salir y volver a seleccionar el trámite repite el perfil pendiente.
- [x] Correos diferentes muestran error y conservan los campos para corregirlos.
- [x] Guardar contacto válido abre el trámite elegido.
- [x] Salir y reingresar con perfil completo abre directamente el trámite.
- [x] Abrir Mi perfil, editar contacto, guardar y reingresar conserva los cambios.

## Controles de backend comprobados

La prueba nueva verifica la misma identidad interna tras varios ingresos, una sola fila para la identidad de demo, contacto persistente, perfil pendiente tras validación fallida y cierre de sesión efectivo. Las pruebas existentes comprueban CSRF, permisos por rol, rechazo de destinos externos, estados oficiales incorrectos/vencidos/reutilizados y simulación deshabilitada en modo producción. No se envían correos ni se realizan llamadas a modelos externos para este recorrido.

## Portal público y límite de cierre

Se abrió https://pdi-portal-vwjcdgy22a-uc.a.run.app/ y su login. El portal responde, pero muestra la versión anterior: ingreso separado para funcionarios y sin el botón ClaveÚnica Demo. No se probó allí el recorrido nuevo ni se modificaron sus usuarios.

En este entorno no están disponibles el ejecutable `gcloud`, Terraform ni las credenciales/configuración de Google Cloud que permitirían actualizar el servicio existente. El directorio temporal antiguo de Cloud SDK conserva archivos parciales, sin ejecutable utilizable. Las variables `GOOGLE_APPLICATION_CREDENTIALS`, `GOOGLE_OAUTH_ACCESS_TOKEN`, `CLOUDSDK_CONFIG`, `GCLOUD_BIN` y `TERRAFORM_BIN` no están configuradas.

- [x] Verificación técnica local y regresión completa.
- [ ] Publicar una imagen del commit integrado en main en el servicio Cloud Run existente, tras recuperar el acceso autorizado a GCP.
- [ ] Repetir este recorrido en la URL publicada y registrar revisión Cloud Run/commit.

La fusión o el push a main no despliegan por sí solos: el repositorio no contiene un workflow de despliegue automático. El cierre del recorrido de demostración en local es independiente de la integración oficial de ClaveÚnica; la aceptación en el portal publicado permanece pendiente hasta su despliegue y prueba.
