# Guion del video · Portal de trámites PDI (≈ 5 minutos)

Trámite que se muestra: **Certificado de vigencia de residencia definitiva**. El certificado de viajes funciona igual y se menciona en una frase; mostrar los dos alarga el video sin agregar nada nuevo.

Toda la demo se hace con **una sola cuenta ciudadana, la tuya**. Pides dos certificados de vigencia para dos instituciones distintas, como pasa en la vida real:
- Uno para el banco, que se emite online.
- Otro para la universidad, en el que el funcionario te cita.

| Quién | Cómo entra | Para qué |
|---|---|---|
| **Paolo** (tú, datos y cédula reales) | ClaveÚnica simulada · RUN `26.400.889-1` · una clave de 10+ caracteres que recuerdes (queda fijada la primera vez) | Los dos flujos |
| **Funcionario** | `funcionario@demo.pdi.cl` · `Funcionario2026!` | Revisa, cita, atiende y firma |
| **Administrador** | `admin@demo.pdi.cl` · `Admin2026!` | Panel de supervisión |

Documentos (carpeta `Examen/Documentos ficticios/Paolo`), los mismos en las dos solicitudes:

- `Originales existentes/01-cedula-por-delante.JPG`
- `Originales existentes/02-cedula-por-detras.jpeg`
- `Vigencia de residencia/03-resolucion-exenta.pdf` (resolución 22222732, la que está en el registro de Migraciones)

No uses los archivos con `DEMO-PAOLO-001`: no están en el registro de Migraciones y fallarían.

Datos del formulario:
- Nombres: Paolo. Apellidos: Sarri Pino.
- Nacimiento: 25/10/2003.
- Domicilio y comuna: los tuyos.

---

## Antes de grabar

1. Reinicia el servidor (Ctrl+C y):
   `PDI_DATA_DIR=/private/tmp/pdi-vigencia-browser-20261213 PORT=8098 /private/tmp/pdi-workflow-env/bin/python app.py`
2. Para repetir una toma desde cero: detén el servidor y corre
   `PDI_DATA_DIR=/private/tmp/pdi-vigencia-browser-20261213 /private/tmp/pdi-workflow-env/bin/python tools/reset_demo_people.py --metricas`
   (borra solo tu cuenta y la de Ana, deja un respaldo y reinicia la telemetría del panel de administración). Luego vuelve a iniciar el servidor.
3. Abre tres ventanas del navegador (o una normal y dos de incógnito), porque cada una mantiene una sesión: **ciudadano**, **funcionario**, **tótem/administrador**.
4. Ten Gmail abierto en el celular (paolosarri88@gmail.com) para grabar la llegada del correo.
5. Prueba una vez la cámara en `/totem` y el diálogo de impresión.
6. **Fuera de cámara**, después de grabar el flujo 1, deja lista la segunda solicitud (la que luego se cita):
   - Crea otro "Certificado de vigencia de residencia definitiva" con "Lugar donde será presentado": *Universidad*.
   - Sube los mismos tres documentos.
   - Verifica en la vista del funcionario que todas las comprobaciones estén en verde. La citación solo se habilita así.

   Si prefieres no cortar, se puede crear en cámara, pero suma unos 40 segundos.

---

## Guion

### 0:00 – 0:20 · El problema
**Pantalla:** portada del portal (`/tramites`).
**Narración:** "Hoy, pedir a la PDI un certificado de vigencia de residencia definitiva o un certificado de viajes se hace por correo electrónico. Un funcionario recibe el formulario, revisa a mano cada documento y consulta uno por uno los sistemas de Migraciones. Puede tardar semanas. Este portal automatiza esa verificación."

### 0:20 – 1:50 · Flujo 1: lo pides online y lo recibes el mismo día
**Ciudadano**
1. "Iniciar sesión" → ClaveÚnica → `26.400.889-1` y tu clave. El nombre se completa solo desde el registro de Migraciones.
2. Trámites → **Certificado de vigencia de residencia definitiva**.
3. Completa el formulario:
   - Tipo de trámite: Trámites particulares.
   - Nombres y apellidos: Paolo / Sarri Pino.
   - Nacimiento: 25/10/2003.
   - Domicilio y comuna.
   - Lugar donde será presentado: "Banco de Chile".
4. Sube la cédula por delante, por detrás y la resolución exenta. *Mostrar que cada documento se valida al subirlo.*
5. Envía. En la ventana de contacto obligatoria pon **paolosarri88@gmail.com**.

**Narración:** "Entro con mi ClaveÚnica, completo el formulario y subo mis documentos. El sistema los lee al instante y avisa si alguno no corresponde."

**Funcionario** (otra ventana)
6. Bandeja → abre tu solicitud.
7. Muestra la tabla de comparación:
   - La columna **"Fuente externa · SERMIG"** viene del registro de Migraciones.
   - Todas las filas están en verde.
8. Presiona **Emitir certificado**.

**Narración:** "El funcionario ya no transcribe ni consulta a mano: el sistema cruzó la cédula, el formulario y la resolución con el registro de Migraciones. Su único trabajo es revisar y firmar."

**Celular + ciudadano**
9. Muestra el correo "Certificado disponible" con el PDF adjunto.
10. En tu portal: Mis solicitudes → solicitud resuelta → ver el certificado.

**Narración:** "El aviso llega al correo con el certificado adjunto, y también queda en el portal. Lo que antes tomaba semanas, se resolvió en minutos."

### 1:50 – 2:30 · Segunda solicitud: el funcionario te cita y tú reprogramas
**Funcionario**
1. Abre tu segunda solicitud (la de la universidad, preparada antes).
2. **Citar a la persona**:
   - Elige día en el calendario y una hora.
   - Motivo: "Verificación presencial de identidad".
   - Confirma.

**Narración:** "Si el funcionario necesita ver a la persona, la cita en un clic. Solo puede elegir días y horas en que hay funcionarios libres."

**Celular + ciudadano**
3. Muestra el correo de citación.
4. En el portal: Inicio → Próxima atención → **Reprogramar**.
5. Elige otro día del calendario. Los fines de semana y los días llenos aparecen en gris. Elige una hora y confirma.

**Narración:** "Me llega la citación. Si no puedo asistir, la reprogramo yo mismo según la disponibilidad real de la PDI, sin correos de ida y vuelta."

### 2:30 – 3:50 · Flujo 2: tótem y atención en el mesón
**Tótem** (`/totem`)
1. Toca la pantalla → ingresa el **código de cita**.
2. Escanea la cédula por delante y por detrás.
3. Toma la foto.
   - El tótem compara tu rostro con la foto de la cédula y entrega el turno **A-0xx** con tu nombre.

**Narración:** "En la oficina, el tótem lee la cédula y compara el rostro con la foto del documento. Si no coinciden, no entrega turno. El funcionario recibe a la persona ya identificada."

**Funcionario**
4. Fila presencial: aparece **"Paolo Sarri Pino"** (no "visitante sin cita") → **Iniciar atención**.
5. **Crear solicitud presencial** → Vigencia.
   - La solicitud online se cierra sola ("Continúa en atención presencial").
   - La cédula leída en el tótem ya está cargada por delante y por detrás.
6. Sube la resolución exenta (en la vida real, el funcionario la escanea). La tabla se completa y queda en verde.
7. En "Envío al ciudadano": confirma el correo.
8. **Firmar e imprimir** → aparece el resumen "Certificado emitido": impreso + correo con PDF.

**Narración:** "El funcionario hace el trámite por la persona: sube lo que ella trae y el sistema lo verifica igual que en línea. Firma, imprime, y el certificado también llega al correo."

9. Celular: muestra el correo con el certificado.

### 3:50 – 4:20 · Asistente del portal
**Ciudadano:** abre el botón del chat (abajo a la derecha) y pregunta:
- "¿Qué necesito para pedir el certificado de vigencia?"
- "¿Y si lo pido para mi hijo menor de edad?"

**Narración:** "El portal incluye un asistente guiado. No inventa información: responde con textos validados por la institución y orienta a la persona al trámite correcto."

### 4:20 – 4:50 · Panel del administrador
**Administrador** (`/administracion`)
1. Bloque **Impacto del portal**:
   - A la izquierda, el proceso actual por correo, de hasta 30 días.
   - A la derecha, la mediana con el portal, que muestra los minutos de las emisiones del video.
   - Más abajo, los certificados verificados con Migraciones y los avisos enviados.
2. Baja a "Evolución de los canales" y cambia a **Escenario histórico ilustrativo**. Di que son cifras ilustrativas.
3. Muestra **Fila presencial** y **Supervisión de solicitudes**. El administrador supervisa sin ver fichas ni documentos personales.

**Narración:** "La jefatura ve en tiempo real cuánto tarda cada certificado, cuántos se verificaron automáticamente y cómo se mueve la atención presencial, sin acceder a datos personales de los ciudadanos."

### 4:50 – 5:00 · Cierre
**Narración:** "Menos correos, menos filas y menos digitación: la PDI verifica con los datos que el Estado ya tiene, y el ciudadano recibe su certificado en minutos. El mismo modelo sirve para el certificado de viajes."

---

## Si algo falla durante la grabación

- **El tótem no reconoce la cara:** mejora la luz y mira de frente. Usa tu cédula real, no las de prueba.
- **"La cita cambió. Actualiza antes de reprogramar":** recarga la página de la cita.
- **No llega el correo:**
  - Revisa que el servidor se haya iniciado después de crear el `.env`.
  - Los correos a direcciones `@demo.pdi.cl` no se envían a propósito.
- **No se habilita "Citar":** la citación exige que todas las comprobaciones estén en verde.
