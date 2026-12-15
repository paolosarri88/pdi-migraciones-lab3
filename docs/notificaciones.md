# Avisos por correo electrónico

Cada aviso que el portal muestra al ciudadano (solicitud recibida, documento solicitado, citación,
reprogramación, certificado disponible, rechazo, etc.) se copia también a su correo.
El envío ocurre en segundo plano (`outbound.py`): el portal no espera al proveedor y un fallo de
envío nunca deshace la acción del funcionario.

- **Requiere tu acción**: documento adicional solicitado y citación. El correo lo destaca.
- **Solo informa**: el resto (recibida, en revisión, certificado emitido, reprogramación confirmada…).
- **Certificado presencial**: el correo dice que se entregó impreso en el mesón y adjunta el PDF.
  Al firmar, el funcionario ve si el correo salió, para decírselo a la persona.
- **Citación**: tiene su propio correo detallado (`vigencia_rm.py`).

El funcionario ve el estado de cada envío en `GET /api/requests/<id>/deliveries`
(enviado, enviándose, falló o “sin configurar”).

## Configuración

Crear un archivo `.env` en la raíz del proyecto (git y Docker lo ignoran) y reiniciar el servidor.

### Correo: Gmail (SMTP)

1. En la cuenta Google, activar la verificación en dos pasos.
2. Crear una “contraseña de aplicación” (Cuenta de Google › Seguridad › Contraseñas de aplicaciones).

```
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=tu.cuenta@gmail.com
SMTP_PASSWORD=la-contraseña-de-aplicación-de-16-letras
SMTP_FROM=PDI Trámites (demo) <tu.cuenta@gmail.com>
PORTAL_PUBLIC_URL=http://127.0.0.1:8098
```

Outlook.com ya no permite este tipo de acceso con contraseña, por eso se usa Gmail.

Las cuentas de demostración (`@demo.pdi.cl`, `example.com`, dominios `.test`) no reciben correos, para evitar rebotes.

El envío por SMS o WhatsApp (Twilio) se probó y se descartó: las cuentas de prueba solo permiten plantillas predefinidas en inglés, no el texto del portal.
