"""Identificación conservadora y campos separados por tipo documental."""
import re
import unicodedata
from datetime import date
VERSION='document-fields-2026-12-15-6'

def norm(value):
    return ''.join(c for c in unicodedata.normalize('NFD',str(value).upper()) if c.isalnum())

MONTHS={'ENE':'01','FEB':'02','MAR':'03','ABR':'04','MAY':'05','JUN':'06','JUL':'07','AGO':'08','SEP':'09','OCT':'10','NOV':'11','DIC':'12'}
DATE_RE=r'(?:\d{4}-\d{2}-\d{2}|\d{1,2}[./ -]+(?:\d{1,2}|ENE|FEB|MAR|ABR|MAY|JUN|JUL|AGO|SEP|OCT|NOV|DIC)[./ -]+\d{4})'

OCR_DIGITS=str.maketrans({'A':'1','I':'1','L':'1','O':'0','Q':'0','D':'0','S':'5','B':'8','Z':'2','G':'6','T':'7'})
MONTH_NAMES='ENE|FEB|MAR|ABR|MAY|JUN|JUL|AGO|SEP|OCT|NOV|DIC'

def ocr_day_date(value):
    """Fecha con el día mal leído por el OCR (p. ej. "AS JUN 2027" o "45. JUN 2027" por "15 JUN 2027")."""
    match=re.search(r'(?<![A-Z0-9])([A-Z0-9]{1,2})[.,]?\s+('+MONTH_NAMES+r')\s+(\d{4})(?!\d)',value.upper())
    if not match:return ''
    day=match[1].translate(OCR_DIGITS)
    if not day.isdigit():return ''
    if int(day)>31 and day[0]=='4':day='1'+day[1:]
    try:return date(int(match[3]),int(MONTHS[match[2]]),int(day)).isoformat()
    except ValueError:return ''

def standard_date(value):
    match=re.search(DATE_RE,value.upper())
    if not match:return ocr_day_date(value)
    parts=re.split(r'[./ -]+',match.group())
    try:
        if len(parts[0])==4:return date(int(parts[0]),int(parts[1]),int(parts[2])).isoformat()
        return date(int(parts[2]),int(MONTHS.get(parts[1],parts[1])),int(parts[0])).isoformat()
    except (ValueError,TypeError):return ''

def date_label(text,labels):
    """Primera fecha válida bajo la etiqueta, entre todas las lecturas del OCR."""
    for match in re.finditer(r'(?im)^\s*(?:'+labels+r')(?!\w)[ \t]*:?[ \t]*(?:\n[ \t]*)?([^\n]+)',text):
        value=standard_date(match.group(1))
        if value:return value
    return ''

def label(text,labels):
    match=re.search(r'(?im)^\s*(?:'+labels+r')(?!\w)[ \t]*:?[ \t]*(?:\n[ \t]*)?([^\n]+)',text)
    value=match.group(1).strip() if match else ''
    return '' if norm(value) in {'NOMBRES','APELLIDOS','NACIONALIDAD','SEXO','FECHADENACIMIENTO','NUMERODOCUMENTO','FECHADEEMISION','FECHADEVENCIMIENTO','FIRMADELTITULAR'} else value

def inline_label(text,labels):
    """Etiqueta con dos puntos en mitad de línea (dos columnas que el OCR une en una)."""
    match=re.search(r'(?i)(?<!\w)(?:'+labels+r')\s*:\s*([^\n]+)',text)
    return match[1].strip() if match else ''

def identity_name(text,labels):
    """Reúne un nombre repartido por el OCR hasta la siguiente etiqueta."""
    start=re.search(r'(?im)(?<!\w)(?:'+labels+r')(?!\w)[ \t]*:?[ \t]*',text)
    if not start:return ''
    rest=text[start.end():]
    boundary=re.search(r'(?im)(?<!\w)(?:Nombre completo|Nombres?|Apellidos|Nacionalidad|Sexo|Fecha de nacimiento|Nacimiento|N[uú]mero (?:de )?documento|Fecha de emisi[oó]n|Emisi[oó]n|Fecha de vencimiento|Vencimiento|Firma del titular|RUN|RUT|Visa|Profesi[oó]n|Rep[uú]blica de Chile|Servicio de Registro Civil)(?!\w)',rest)
    value=' '.join((rest[:boundary.start()] if boundary else rest).split())
    tokens=value.split()
    if any(t.isupper() and len(t)>1 for t in tokens):
        # En la tarjeta los nombres van en mayúsculas: letras sueltas o minúsculas son ruido del OCR.
        value=' '.join(t for t in tokens if t.isupper() and len(t)>1)
    if not value or len(value)>200 or not all(c.isalpha() or c in " '-’." for c in value):return ''
    return value

def run_from(text):
    match=re.search(r'(?i)\b(?:RUN|RUT)\s*:?\s*((?:\d[. ]?){7,8}-[0-9K]|DEMO-[A-Z0-9-]+)',text)
    return re.sub(r'[. ]','',match[1]).upper() if match else ''

PAIRED_LABELS=[('Nacionalidad','Sexo',r'(\S+)\s+(\S+)'),
    ('Fecha de nacimiento','Número documento',r'('+DATE_RE+r')\s+(\d[\d.]{6,})'),
    ('Fecha de emisión','Fecha de vencimiento',r'('+DATE_RE+r'|[A-Z0-9]{1,2}[.,]?\s+(?:'+MONTH_NAMES+r')\s+\d{4})\s+([A-Z0-9]{1,2}[.,]?\s+(?:'+MONTH_NAMES+r')\s+\d{4})')]

def unpair_labels(text):
    lines=text.splitlines();out=[];i=0
    while i<len(lines):
        line=lines[i];key=norm(line);done=False
        for first,second,pattern in PAIRED_LABELS:
            if norm(first+second) in key and len(key)<=len(norm(first+second))+8:
                j=i+1
                while j<len(lines) and not lines[j].strip():j+=1
                value=re.search(pattern,lines[j].upper()) if j<len(lines) else None
                if value:
                    out+=[first+': '+value[1].strip(' .,'),second+': '+value[len(value.groups())].strip(' .,')];i=j+1;done=True
                break
        if not done:out.append(line);i+=1
    return '\n'.join(out)

def inspect_fields(text,expected,today):
    text=unpair_labels(text)
    flat=norm(text)
    # Tolera errores típicos del OCR en el título de la tarjeta (p. ej. "GEDULA" o una letra extra).
    id_header='CEDULADEIDENTIDAD' in flat or bool(re.search(r'[CGO]EDU[LI]A[A-Z]?DE[A-Z]?IDENTIDAD',flat)) or (
        'IDENTIDAD' in flat and 'REGISTROCIVIL' in flat and bool(re.search(r'(?i)\bRUN\b',text)))
    resolution_header='RESOLUCIONEXENTA' in flat
    card_header='CERTIFICADODEPERMANENCIADEFINITIVA' in flat or 'TARJETADEPERMANENCIADEFINITIVA' in flat
    back_markers=bool(re.search(r'(?i)visa\s*:',text) and re.search(r'(?i)profesi[oó]n\s*:',text))
    identified='identity' if id_header or back_markers else 'resolution' if resolution_header else 'residence-card' if card_header else 'unknown'
    matches=identified=='identity' if expected.startswith('identity') else identified in ('resolution','residence-card')
    result={'kind':identified,'expected':expected,'matches':matches,'fields':{},'missing':[],'front':False,'back':False,'reference':'','valid_until':None}
    if not matches:
        result['status']='Documento no corresponde';return result
    if identified=='identity':
        names=identity_name(text,'Nombre completo|Nombres|Nombre');surname=identity_name(text,'Apellidos')
        mrz=[re.sub(r'\s','',line.upper()) for line in text.splitlines() if '<' in line and re.fullmatch(r'[A-Z0-9< ]{25,50}',line.strip().upper())]
        fields={'document_type':'Cédula de identidad','holder_category':'Extranjero' if 'EXTRANJERO' in flat else 'Residente' if 'RESIDENTE' in flat else '', 'country':'República de Chile' if 'REPUBLICADECHILE' in flat else '', 'issuer':'Servicio de Registro Civil e Identificación' if 'REGISTROCIVILEIDENTIFICACION' in flat else '', 'names':names,'surnames':surname,'name':(names+' '+surname).strip(),'personal_id':run_from(text),'nationality':label(text,'Nacionalidad'),'sex':label(text,'Sexo'),'birth_date':date_label(text,'Fecha de nacimiento|Nacimiento'),'document_number':label(text,'N[uú]mero (?:de )?documento'),'issued_on':date_label(text,'Fecha de emisi[oó]n|Emisi[oó]n'),'expires_on':date_label(text,'Fecha de vencimiento|Vencimiento'),'signature_label_detected':'FIRMADELTITULAR' in flat,'visa':(label(text,'Visa') or inline_label(text,'Visa')),'profession':(label(text,'Profesi[oó]n') or inline_label(text,'Profesi[oó]n')),'mrz':mrz[:3]}
        front=id_header and bool(names) and bool(fields['personal_id'])
        back=bool(fields['visa'] and fields['profession'] and len(mrz)>=3)
        mrz_holder=''
        if len(mrz)>=3 and '<<' in mrz[2]:
            surnames_mrz,names_mrz=mrz[2].split('<<',1);mrz_holder=(names_mrz.replace('<',' ')+' '+surnames_mrz.replace('<',' ')).strip()
        serial=re.search(r'^I[<E]CHL([0-9]{9})',mrz[0]) if mrz else None
        result.update(fields=fields,front=front,back=back,valid_until=fields['expires_on'],mrz_holder=mrz_holder,mrz_document_number=serial[1] if serial else '')
        required={'names':'Nombres','surnames':'Apellidos','name':'Nombre y apellidos','personal_id':'RUN','country':'País emisor','issuer':'Organismo emisor','nationality':'Nacionalidad','sex':'Sexo','birth_date':'Fecha de nacimiento','document_number':'Número de documento','issued_on':'Fecha de emisión','expires_on':'Fecha de vencimiento','visa':'Visa','profession':'Profesión'}
        if expected=='identity-front':required={k:v for k,v in required.items() if k not in ('visa','profession')}
        if expected=='identity-back':required={'visa':'Visa','profession':'Profesión'}
        result['missing']=[title for key,title in required.items() if not fields.get(key)]
        if expected!='identity-back' and not front:result['missing'].insert(0,'Anverso identificable')
        if expected!='identity-front' and not back:result['missing'].append('Reverso identificable (visa, profesión y zona de lectura mecánica)')
        if expected!='identity-back' and fields['expires_on'] and fields['expires_on']<=today:result['missing'].append('Cédula vencida: '+fields['expires_on'])
        if expected!='identity-front' and fields['visa'] and norm(fields['visa']) not in ('PERMANENCIADEFINITIVA','RESIDENCIADEFINITIVA'):result['missing'].append('Visa de permanencia o residencia definitiva')
    else:
        match=re.search(r'RESOLUCI[ÓO]N\s+EXENTA\s*N[°ºo.]?\s*([0-9][0-9./-]*)',text,re.I)
        demo=re.search(r'\bDEMO-RM-\d{4}-\d+\b',text)
        number=match[1] if match else demo[0] if demo else ''
        name_match=re.search(r'Don\s*\(a\)\s*:\s*([^\n]+)',text,re.I)
        name=name_match[1].strip() if name_match else label(text,'Nombre completo|Nombre del titular|Nombre')
        granted='OTORGARESIDENCIADEFINITIVA' in flat or 'OTORGASEPERMISODERESIDENCIADEFINITIVA' in flat or card_header
        grant_date=re.search(r'Santiago,\s*('+DATE_RE+')',text,re.I)
        internal=re.search(r'\bID\s*:\s*(\d+)',text)
        fields={'document_type':'Resolución exenta de otorgamiento' if identified=='resolution' else 'Certificado de permanencia definitiva','name':name,'personal_id':run_from(text),'resolution_number':number,'folio':label(text,'Folio'),'internal_id':internal[1] if internal else '', 'issued_on':standard_date(label(text,'Fecha de emisi[oó]n')),'granted_on':standard_date(grant_date[1]) if grant_date else standard_date(label(text,'Fecha de otorgamiento')),'permit':'Residencia definitiva' if granted else '', 'issuer':'Servicio Nacional de Migraciones' if 'SERVICIONACIONALDEMIGRACIONES' in flat else 'PDI' if card_header and ('POLICIADEINVESTIGACIONES' in flat or 'PDI' in flat) else ''}
        result.update(fields=fields,reference=number)
        result['missing']=[title for key,title in {'name':'Titular','personal_id':'RUN','resolution_number':'Número de otorgamiento','permit':'Otorgamiento de residencia definitiva'}.items() if not fields[key]]
    result['status']='Completo' if not result['missing'] else 'Faltan datos'
    return result
