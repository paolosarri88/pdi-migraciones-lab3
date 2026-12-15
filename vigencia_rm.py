"""Validación determinista de datos sintéticos; emisión siempre autorizada por funcionario.

El registro es un fixture explícito: no consulta ni certifica datos reales de SERMIG.
"""
import base64
import hashlib
import io
import json
import os
import re
import secrets
import smtplib
import ssl
import time
import unicodedata
from datetime import datetime, timedelta
from email.message import EmailMessage
from pathlib import Path
from zoneinfo import ZoneInfo
from itsdangerous import URLSafeTimedSerializer, BadSignature, BadData
from identity_comparison import compare_sources, permit
from flask import g, jsonify, request, send_file, session

REGISTRY = json.loads((Path(__file__).parent/'knowledge/vigencia-rm-registro-demo.json').read_text())
FIELDS = ['Tipo de trámite','Nombres','Apellidos','Nacionalidad','Fecha de nacimiento','Domicilio','Comuna de residencia','Lugar donde será presentado']
DOCUMENTS=['Cédula de identidad · anverso','Cédula de identidad · reverso','Antecedente de residencia']

def expected_document(name):
    return 'identity-back' if 'reverso' in name.lower() else 'identity-front' if 'anverso' in name.lower() else 'identity' if 'identidad' in name.lower() else 'residence'

CITIZEN_MISMATCH='El documento no coincide con su información.'
CITIZEN_ERRORS={
    'wrong_document':'El documento ingresado no es el que se solicita.',
    'unreadable':'El documento no es legible. Adjunte una copia más clara.',
    'incomplete':'El documento está incompleto. Compruebe que se vean todos los datos requeridos.',
    'expired':'El documento está vencido. Adjunte uno vigente.',
    'identity_mismatch':CITIZEN_MISMATCH,
}

FINAL = ('Resuelta','Cerrada','Rechazada')
INACTIVE = ('Cancelada','Finalizada','No asistió')
SLOTS = [f'{h:02}:{m:02}' for h in range(9,16) for m in (0,30)]
OFFICE = 'Jefatura Nacional de Migraciones y Policía Internacional · San Francisco 253, Santiago'

def normalized(value):
    return ''.join(c for c in unicodedata.normalize('NFD',str(value).upper()) if c.isalnum())

def dmy(value):
    return '/'.join(reversed(str(value).split('-'))) if re.fullmatch(r'\d{4}-\d{2}-\d{2}',str(value)) else str(value)

def smtp_ready():
    return all(os.environ.get(k) for k in ('SMTP_HOST','SMTP_USER','SMTP_PASSWORD','SMTP_FROM','PORTAL_PUBLIC_URL'))

def send_citation(recipient, subject, body):
    message=EmailMessage();message['From']=os.environ['SMTP_FROM'];message['To']=recipient;message['Subject']=subject;message.set_content(body)
    port=int(os.environ.get('SMTP_PORT','587'));tls=ssl.create_default_context()
    if port==465:client=smtplib.SMTP_SSL(os.environ['SMTP_HOST'],port,timeout=12,context=tls)
    elif port==587:
        client=smtplib.SMTP(os.environ['SMTP_HOST'],port,timeout=12);client.ehlo();client.starttls(context=tls);client.ehlo()
    else:raise ValueError('El correo requiere TLS')
    with client:
        client.login(os.environ['SMTP_USER'],os.environ['SMTP_PASSWORD']);client.send_message(message)

from document_reading import read_document
from document_fields import inspect_fields, VERSION as EXTRACTION_VERSION

def extract_text(raw,mime):
    return read_document(raw,mime)['text']

def install(ctx):
    app,auth,db,one,rows,fail,now,event,notify=(ctx[k] for k in ('app','auth','db','one','rows','fail','now','event','notify'))
    c=ctx['connect'](ctx['DATA'],initialize=True)
    c.executescript('''CREATE TABLE IF NOT EXISTS vigencia_actions(id INTEGER PRIMARY KEY,request_id INTEGER,action TEXT,actor_id INTEGER,fingerprint TEXT,assessment TEXT,note TEXT,created TEXT);
    CREATE TABLE IF NOT EXISTS citation_mail(id INTEGER PRIMARY KEY,appointment_id INTEGER UNIQUE,recipient TEXT,subject TEXT,body TEXT,status TEXT DEFAULT 'pending',created TEXT);
    CREATE TABLE IF NOT EXISTS appointment_changes(id INTEGER PRIMARY KEY,appointment_id INTEGER,actor_id INTEGER,old_date TEXT,old_time TEXT,new_date TEXT,new_time TEXT,created TEXT);
    CREATE TABLE IF NOT EXISTS migration_registry(id INTEGER PRIMARY KEY,resolution_key TEXT UNIQUE,internal_id TEXT,payload TEXT,created TEXT);
    CREATE TABLE IF NOT EXISTS document_extractions(id INTEGER PRIMARY KEY,document_id INTEGER UNIQUE,content_hash TEXT,parser_version TEXT,payload TEXT,created TEXT);
    ''');c.commit();c.close()
    c=ctx['connect'](ctx['DATA'],initialize=True);c.execute("UPDATE events SET status='Documento rechazado' WHERE status='Documento observado'");c.commit();c.close()
    c=ctx['connect'](ctx['DATA'],initialize=True)
    columns={r[0] for r in c.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name='vigencia_actions'").fetchall()} if os.environ.get('DB_HOST') else {r[1] for r in c.execute('PRAGMA table_info(vigencia_actions)').fetchall()}
    if 'issuer_name' not in columns:c.execute('ALTER TABLE vigencia_actions ADD COLUMN issuer_name TEXT')
    c.execute("UPDATE vigencia_actions SET issuer_name=(SELECT name FROM users WHERE users.id=vigencia_actions.actor_id) WHERE action='emitir' AND issuer_name IS NULL")
    c.commit();c.close()
    c=ctx['connect'](ctx['DATA'],initialize=True)
    for record in REGISTRY['records']:
        payload={'permit':'Residencia definitiva','provenance':'Datos sintéticos de demostración',**record}
        c.execute('INSERT INTO migration_registry(resolution_key,internal_id,payload,created) VALUES(?,?,?,?) ON CONFLICT(resolution_key) DO UPDATE SET resolution_key=excluded.resolution_key',(normalized(record['resolution']),record.get('internal_id',''),json.dumps(payload,ensure_ascii=False),now()))
    c.commit();c.close()
    receipt=URLSafeTimedSerializer(app.secret_key,salt='vigencia-document-check-v1')

    def lookup_record(reference,internal_id=''):
        row=one('SELECT payload FROM migration_registry WHERE resolution_key=?',(normalized(reference),)) if reference else one('SELECT payload FROM migration_registry WHERE internal_id=?',(str(internal_id),)) if internal_id else None
        return json.loads(row['payload']) if row else None

    def read_receipts(tokens):
        documents=[]
        if not all(isinstance(token,str) and len(token)<20000 for token in tokens):return None
        for token in tokens[:3]:
            try:
                value=receipt.loads(token,max_age=3600)
                if value['uid']!=g.user['id']:raise BadSignature('owner')
                documents.append(value['document'])
            except (BadData,KeyError,TypeError):return None
        return documents

    def own_identity():
        return one('SELECT name,demo_run FROM users WHERE id=?',(g.user['id'],))

    item=next(x for x in ctx['CATALOG'] if x['id']=='vigencia-rm');item['fields']=FIELDS.copy();item['docs']=DOCUMENTS.copy()
    c=ctx['connect'](ctx['DATA'],initialize=True)
    c.execute("UPDATE documents SET requirement=? WHERE requirement IN ('Documento de identidad','Documento de identidad de prueba') AND request_id IN (SELECT id FROM requests WHERE type_id='vigencia-rm')",(DOCUMENTS[0],));c.commit();c.close()
    item['description']='Solicita el certificado de vigencia de residencia definitiva para trámites particulares en la Región Metropolitana.'

    def lock(rid):
        if os.environ.get('DB_HOST'):db().execute('SELECT id FROM requests WHERE id=? FOR UPDATE',(rid,))
        else:db().execute('UPDATE requests SET updated=updated WHERE id=?',(rid,))

    def case(rid):
        r=ctx['request_record'](rid)
        return r if r and r['type_id']=='vigencia-rm' else None

    def record_for(user):
        return next((r for r in REGISTRY['records'] if normalized(r['personal_id'])==normalized(user['demo_run'])),None)

    def assess(r):
        owner=one('SELECT name,demo_run FROM users WHERE id=?',(r['user_id'],))
        details=json.loads(r['details'] or '{}')
        docs=rows('SELECT * FROM documents WHERE request_id=? AND superseded=0 ORDER BY id',(r['id'],))
        record=None;checks=[];evidence=[]
        def check(title,ok,reason):checks.append(dict(title=title,ok=bool(ok),reason=reason))
        check('Formulario completo',all(str(details.get(k,'')).strip() for k in FIELDS if k!='Tipo de trámite'),'Completa los datos del formulario RM; no se solicita otro formulario externo.')
        groups=ctx['document_groups'](r,docs)
        for group in groups:
            document=group.get('document')
            if not document:
                check(group['name'],False,'Falta adjuntar este requisito.');continue
            if group.get('extra_id'):
                check(group['name'],document['review_status']=='Aceptado','El documento adicional requiere revisión del funcionario.');continue
            if document['review_status']=='Rechazado':
                db().execute('DELETE FROM document_extractions WHERE document_id=?',(document['id'],))
                evidence.append({'id':document['id'],'name':document['name'],'requirement':group['name'],'expected':expected_document(group['name']),'review_status':'Rechazado','review_note':document.get('review_note') or '', 'rejected':True,'status':'Rechazado','fields':{},'reference':'','matches':False,'text':'','method':'','missing':[]})
                check(group['name']+' · observación',False,'Documento rechazado: '+(document.get('review_note') or 'Pendiente de reemplazo.'))
                continue
            path=ctx['get_document'](ctx['DATA'],document['path'])
            try:raw=path.read() if hasattr(path,'read') else Path(path).read_bytes()
            except Exception:raw=b''
            reading=read_document(raw,document['mime']);text=reading['text'];flat=normalized(text)
            expected=expected_document(group['name'])
            parsed=inspect_fields(text,expected,now()[:10]);fields=parsed['fields']
            evidence.append({'id':document['id'],'name':document['name'],'requirement':group['name'],'method':reading['method'],'error':reading['error'],'review_status':document['review_status'],'review_note':document.get('review_note') or '','text':text[:20000],**parsed})
            content_hash=hashlib.sha256(raw).hexdigest()
            saved=one('SELECT content_hash,parser_version,payload FROM document_extractions WHERE document_id=?',(document['id'],))
            payload=json.dumps(parsed,ensure_ascii=False)
            if not saved or saved['content_hash']!=content_hash or saved['parser_version']!=EXTRACTION_VERSION or saved['payload']!=payload:
                db().execute('INSERT INTO document_extractions(document_id,content_hash,parser_version,payload,created) VALUES(?,?,?,?,?) ON CONFLICT(document_id) DO UPDATE SET content_hash=excluded.content_hash,parser_version=excluded.parser_version,payload=excluded.payload,created=excluded.created',(document['id'],content_hash,EXTRACTION_VERSION,payload,now()))
            check(group['name']+' · lectura',bool(text.strip()),'Texto extraído.' if text.strip() else reading['error'] or 'No se encontró texto legible.')
            check(group['name']+' · tipo de documento',parsed['matches'],'Tipo identificado: '+parsed['kind']+'.' if parsed['matches'] else 'Documento no corresponde: se pidió '+('cédula de identidad' if expected.startswith('identity') else 'resolución de otorgamiento o certificado de permanencia definitiva')+' y se identificó '+parsed['kind']+'.')
            if not parsed['matches']:continue
            check(group['name']+' · campos requeridos',not parsed['missing'],'Campos completos.' if not parsed['missing'] else 'Falta comprobar: '+', '.join(parsed['missing'])+'.')
            if expected.startswith('identity'):
                check('Cara de la cédula',parsed['back'] if expected=='identity-back' else parsed['front'] if expected=='identity-front' else parsed['front'] and parsed['back'],'Anverso: '+('identificado' if parsed['front'] else 'falta')+' · Reverso: '+('identificado' if parsed['back'] else 'falta o ilegible'))
                if expected!='identity-back':check('Vigencia documental',bool(fields.get('expires_on') and fields['expires_on']>now()[:10]),'Vencimiento: '+(fields.get('expires_on') or 'No leído')+'. Debe ser posterior a hoy.')
            else:
                check('Otorgamiento de residencia',bool(fields.get('permit')),'Se requiere un acto que otorgue residencia definitiva, no una solicitud en trámite.')
        front=next((d for d in evidence if d.get('expected')=='identity-front' and d.get('matches') and not d.get('rejected')),None)
        back=next((d for d in evidence if d.get('expected')=='identity-back' and d.get('matches') and not d.get('rejected')),None)
        if front and back:
            check('Cédula · anverso y reverso',bool(back.get('mrz_holder')) and normalized(front['fields'].get('name',''))==normalized(back['mrz_holder']),'Titular del anverso: '+front['fields'].get('name','No leído')+' · Titular del reverso (MRZ): '+(back.get('mrz_holder') or 'No leído'))
            if back.get('mrz_document_number'):check('Cédula · número en ambas caras',normalized(front['fields'].get('document_number',''))==normalized(back['mrz_document_number']),'Se compara el número visible del anverso con el leído en la MRZ del reverso.')
        residence=next((d for d in evidence if d.get('expected')=='residence' and d.get('matches') and d.get('fields',{}).get('permit') and not d.get('rejected')), {})
        supplied_reference=residence.get('reference','')
        queried=bool(supplied_reference or residence.get('fields',{}).get('internal_id'))
        record=lookup_record(supplied_reference,residence.get('fields',{}).get('internal_id',''))
        lookup={'reference':supplied_reference,'queried':queried,'matched':bool(record),'internal_id':residence.get('fields',{}).get('internal_id',''),'state':'matched' if record else 'not_found' if queried else 'not_queried','source':'Servicio Nacional de Migraciones (SERMIG) · Simulado'}
        check('Consulta por número de resolución',bool(record),'Consulta no realizada: falta un número legible en un documento de otorgamiento válido.' if not queried else 'No se encontró un registro para el número leído.' if not record else 'Número leído: '+supplied_reference+'. Registro simulado encontrado.')
        if record:
            check('Estado de residencia',record['status']=='vigente' and permit(record.get('permit',''))=='DEFINITIVA','Estado del registro consultado: '+record['status'])
            check('Titular del formulario',normalized(str(details.get('Nombres',''))+' '+str(details.get('Apellidos','')))==normalized(record['holder_name']),'Identidad del formulario y del acceso comparadas con el registro obtenido por número.')
            check('Nacimiento',details.get('Fecha de nacimiento')==record['birth_date'],'Formulario: '+str(details.get('Fecha de nacimiento') or 'Sin dato')+' · Migraciones: '+record['birth_date'])
            for d in evidence:
                if not d.get('matches') or d.get('rejected'):continue
                fields=d['fields']
                if d['expected'] in ('identity','identity-front'):check('Cédula · nacimiento',fields.get('birth_date')==record['birth_date'],'Cédula: '+(fields.get('birth_date') or 'No leído')+' · Migraciones: '+record['birth_date'])
                elif d['expected']=='residence':check('Referencia de residencia',normalized(d['reference'])==normalized(record['resolution']),'Número leído: '+(d['reference'] or 'No leído')+' · Registro: '+record['resolution'])
                if d['expected']=='identity-back':continue
                check(d['requirement']+' · titular',normalized(fields.get('name',''))==normalized(record['holder_name']) and normalized(fields.get('personal_id',''))==normalized(record['personal_id']),'Titular e identificador contrastados con el registro obtenido por número de resolución.')
        source_checks=compare_sources(owner,details,evidence,record)
        checks.extend(source_checks)
        snapshot={'details':details,'owner':owner,'documents':[(d['id'],d['path'],d['review_status'],d.get('review_note')) for d in docs],'registry':record,'version':REGISTRY['version'],'parser':EXTRACTION_VERSION,'date':now()[:10]}
        fingerprint=hashlib.sha256(json.dumps(snapshot,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        ready=bool(checks) and all(x['ok'] for x in checks)
        return dict(waiting_for_citizen=any(not c['ok'] and c['citizen'] for c in source_checks) or any(not group.get('document') or group['status']=='Rechazado' for group in groups) or any(not d.get('matches') or d.get('missing') for d in evidence),can_manual=False,source_checks=source_checks,comparison={'registry':record,'declared':details,'identity':owner,'documents':evidence,'lookup':lookup},ready=ready,state='Listo para decisión' if ready else 'Requiere revisión',checks=checks,fingerprint=fingerprint,source=REGISTRY['source'],source_simulated=True,checked_at=now(),rules_version=REGISTRY['version'],uses_ai=False)

    @app.get('/api/requests/<int:rid>/vigencia')
    @auth()
    def vigencia_status(rid):
        r=case(rid)
        if not r:return fail('Solicitud no encontrada.',404)
        assessment=assess(r)
        document_checks=assessment['comparison']['documents']
        citizen_checks=[c for c in assessment['source_checks'] if c['citizen']]
        if g.user['role']=='citizen':assessment=None
        actions=rows('SELECT id,action,note,created FROM vigencia_actions WHERE request_id=? ORDER BY id DESC',(rid,))
        return jsonify(assessment=assessment,actions=actions,document_checks=document_checks,citizen_checks=citizen_checks)

    def inspect_upload(data):
        requirement=str(data.get('requirement',''))
        if requirement not in DOCUMENTS:return None,'Selecciona el documento requerido.'
        try:raw=base64.b64decode(data.get('content',''),validate=True)
        except (ValueError,TypeError):return None,'No se pudo leer el archivo.'
        if not raw or len(raw)>5*1024*1024:return None,'El archivo debe pesar como máximo 5 MB.'
        mime='application/pdf' if raw.startswith(b'%PDF-') else 'image/png' if raw.startswith(b'\x89PNG\r\n\x1a\n') else 'image/jpeg' if raw.startswith(b'\xff\xd8\xff') else ''
        if not mime:return None,'Solo se admiten PDF, PNG o JPG válidos.'
        reading=read_document(raw,mime)
        parsed=inspect_fields(reading['text'],expected_document(requirement),now()[:10])
        parsed['method']=reading['method']
        if reading['error'] or not reading['text'].strip():parsed['error_code']='unreadable';return parsed,CITIZEN_ERRORS['unreadable']
        if not parsed['matches']:parsed['error_code']='wrong_document';return parsed,CITIZEN_ERRORS['wrong_document']
        if parsed['missing']:
            code='expired' if any('vencida' in value.lower() for value in parsed['missing']) else 'wrong_document' if 'Visa de permanencia o residencia definitiva' in parsed['missing'] or 'Otorgamiento de residencia definitiva' in parsed['missing'] else 'incomplete'
            parsed['error_code']=code;return parsed,CITIZEN_ERRORS[code]
        return parsed,''

    @app.post('/api/vigencia/check-document')
    @auth()
    def check_citizen_document():
        data=request.get_json(silent=True) or {}
        if not isinstance(data,dict):return fail('Archivo no válido.')
        parsed,error=inspect_upload(data)
        if error:return jsonify(valid=False,message=error,code=(parsed or {}).get('error_code','upload_error'),document=parsed)
        parsed['requirement']=data['requirement']
        details=data.get('details',{})
        if not isinstance(details,dict):return fail('Formulario no válido.')
        identity=own_identity()
        if data.get('request_id'):
            r=case(data['request_id'])
            if not r:return fail('Solicitud no encontrada.',404)
            details=json.loads(r['details'] or '{}')
            identity=one('SELECT name,demo_run FROM users WHERE id=?',(r['user_id'],))
        own_checks=compare_sources(identity,details,[parsed])
        token=receipt.dumps({'uid':g.user['id'],'document':parsed})
        failures=[c for c in own_checks if not c['ok']]
        return jsonify(valid=not failures,code='identity_mismatch' if failures else '',message=CITIZEN_MISMATCH if failures else 'Documento comprobado.',document=parsed,document_token=token,checks=own_checks)

    @app.post('/api/vigencia/check-submission')
    @auth()
    def check_submission():
        data=request.get_json(silent=True) or {}
        if not isinstance(data,dict):return fail('Comprobación no válida.')
        tokens=data.get('tokens',[]);details=data.get('details',{})
        if not isinstance(tokens,list) or len(tokens)!=3 or not isinstance(details,dict):return fail('Comprueba los tres documentos antes de continuar.')
        documents=read_receipts(tokens)
        if documents is None:return fail('La comprobación venció o no corresponde a esta cuenta. Vuelve a seleccionar los archivos.',409)
        if sorted(d['requirement'] for d in documents)!=sorted(DOCUMENTS):return fail('Comprueba un documento por cada requisito.')
        checks=compare_sources(own_identity(),details,documents);failures=[c for c in checks if not c['ok']]
        return jsonify(valid=not failures,checks=checks,code='identity_mismatch' if failures else '',message=CITIZEN_MISMATCH if failures else 'Cuenta, formulario y documentos coinciden.')

    old_upload=app.view_functions['upload']
    @auth()
    def checked_upload(rid):
        r=case(rid)
        if r:
            if r['status'] in FINAL:return fail('Este expediente no admite nuevos antecedentes.',409)
            data=request.get_json(silent=True) or {}
            if data.get('requirement') in DOCUMENTS or not data.get('requirement'):
                parsed,error=inspect_upload(data)
                if error:return jsonify(error=error,code=(parsed or {}).get('error_code','upload_error'),document=parsed),422
                if g.user['role']=='citizen':
                    conflicts=[c for c in compare_sources(own_identity(),json.loads(r['details'] or '{}'),[parsed]) if not c['ok']]
                    if conflicts:return jsonify(error=CITIZEN_MISMATCH,code='identity_mismatch',checks=conflicts),422
            elif data.get('requirement') in ('Documento de identidad','Documento de identidad de prueba') or 'parts' in data:return fail('Adjunta el anverso y el reverso en sus espacios separados.')
        response=app.make_response(old_upload(rid))
        if r and response.status_code==201 and r['status']=='Recibida':
            groups=ctx['document_groups'](r)
            if all(x.get('document') and x['status']!='Rechazado' for x in groups):
                db().execute("UPDATE requests SET status='En revisión',updated=? WHERE id=?",(now(),rid))
        return response
    app.view_functions['upload']=checked_upload

    old_resubmit=app.view_functions['resubmit']
    @auth()
    def checked_resubmit(rid):
        r=case(rid)
        if r:
            assessment=assess(r)
            failures=[c for c in assessment['source_checks'] if c['citizen'] and not c['ok']]
            if failures:return fail(CITIZEN_MISMATCH,422)
        return old_resubmit(rid)
    app.view_functions['resubmit']=checked_resubmit

    old_review=app.view_functions['review_document']
    @auth(staff=True)
    def review_vigencia_document(did):
        response=app.make_response(old_review(did))
        data=request.get_json(silent=True) or {}
        if response.status_code<400 and data.get('status')=='Rechazado':
            doc=one('SELECT request_id FROM documents WHERE id=?',(did,))
            if doc and case(doc['request_id']):db().execute('DELETE FROM document_extractions WHERE document_id=?',(did,))
        return response
    app.view_functions['review_document']=review_vigencia_document

    old_create=app.view_functions['create_request']
    @auth()
    def create_vigencia_request():
        data=request.get_json(silent=True) or {}
        if not isinstance(data,dict):return fail('Solicitud no válida.')
        if data.get('type_id')=='vigencia-rm':
            if data.get('truth_declaration') is not True:return fail('Confirma la declaración de veracidad antes de enviar.')
            if data.get('delay_acknowledgement') is not True:return fail('Confirma que los antecedentes incorrectos o incompletos pueden retrasar la tramitación.')
            details=data.get('details')
            if not isinstance(details,dict):return fail('Completa los antecedentes de la solicitud.')
            try:
                born=datetime.strptime(str(details.get('Fecha de nacimiento','')),'%Y-%m-%d').date()
                if born.isoformat()>now()[:10]:raise ValueError()
            except ValueError:return fail('Ingresa una fecha de nacimiento válida (día, mes y año).')
        response=old_create()
        if data.get('type_id')=='vigencia-rm' and isinstance(response,tuple) and response[1]==201:
            rid=response[0].get_json()['id'];event(rid,'Declaración registrada','El solicitante confirmó la revisión y la veracidad de los antecedentes aportados.')
        return response
    app.view_functions['create_request']=create_vigencia_request

    old_update=app.view_functions['update_request']
    @auth(staff=True)
    def protected_update(rid):
        r=case(rid);data=request.get_json(silent=True) or {}
        if r and data.get('status') in ('Resuelta','Rechazada'):return fail('Emite desde la decisión de vigencia para registrar la autorización del funcionario.',409)
        return old_update(rid)
    app.view_functions['update_request']=protected_update

    @app.post('/api/requests/<int:rid>/vigencia/rejection')
    @auth(staff=True)
    def reject_vigencia(rid):
        lock(rid);r=case(rid);data=request.get_json(silent=True) or {}
        if not r:return fail('Solicitud no encontrada.',404)
        if r['status'] in FINAL:return fail('La solicitud ya tiene una decisión final.',409)
        if data.get('stage')=='prepare':
            reason=str(data.get('reason','')).strip()
            if not 20<=len(reason)<=1000:return fail('Explica el motivo del rechazo final (20 a 1.000 caracteres).')
            token=secrets.token_urlsafe(24)
            session['vigencia_rejection']={'rid':rid,'actor':g.user['id'],'reason':reason,'token':token,'expires':time.time()+600,'updated':r['updated'],'status':r['status'],'fingerprint':assess(r)['fingerprint']}
            return jsonify(token=token,folio=r['folio'],reason=reason)
        attempt=session.get('vigencia_rejection',{})
        if data.get('stage')!='confirm' or attempt.get('rid')!=rid or attempt.get('actor')!=g.user['id'] or attempt.get('token')!=data.get('token') or attempt.get('expires',0)<time.time() or data.get('confirm') is not True or data.get('folio')!=r['folio']:return fail('Completa las dos confirmaciones del rechazo antes de finalizar.',409)
        if attempt['updated']!=r['updated'] or attempt['status']!=r['status'] or attempt['fingerprint']!=assess(r)['fingerprint']:return fail('Cambió el expediente. Vuelve a revisar el motivo y confirmar.',409)
        if one("SELECT id FROM appointments WHERE request_id=? AND status IN ('Presente','En atención')",(rid,)):return fail('Finaliza la atención presencial activa antes de rechazar la solicitud.',409)
        reason=attempt['reason'];session.pop('vigencia_rejection',None)
        db().execute("UPDATE requests SET status='Rechazada',updated=?,assigned_to=? WHERE id=?",(now(),g.user['id'],rid))
        db().execute("UPDATE appointments SET status='Cancelada' WHERE request_id=? AND status NOT IN ('Cancelada','Finalizada','No asistió')",(rid,))
        db().execute("UPDATE citation_mail SET status='cancelled' WHERE appointment_id IN (SELECT id FROM appointments WHERE request_id=?) AND status IN ('pending','failed')",(rid,))
        db().execute('INSERT INTO vigencia_actions(request_id,action,actor_id,fingerprint,assessment,note,created) VALUES(?,?,?,?,?,?,?)',(rid,'rechazar',g.user['id'],attempt['fingerprint'],'{}',reason,now()))
        event(rid,'Solicitud rechazada','Solicitud finalizada por rechazo. Motivo: '+reason)
        notify(r['user_id'],'Solicitud rechazada',r['folio']+': '+reason,f'/solicitudes/{rid}')
        return jsonify(ok=True,status='Rechazada')

    @app.post('/api/requests/<int:rid>/vigencia/decision')
    @auth(staff=True)
    def vigencia_decision(rid):
        lock(rid);r=case(rid);data=request.get_json(silent=True) or {}
        if not r:return fail('Solicitud no encontrada.',404)
        if r['status'] in FINAL:return fail('El expediente ya está cerrado.',409)
        assessment=assess(r)
        if data.get('fingerprint')!=assessment['fingerprint']:return fail('Cambió el expediente. Actualiza las validaciones antes de decidir.',409)
        manual_note='';manual=False
        if not assessment['ready']:
            failed=[c for c in assessment['checks'] if not c['ok']]
            reason='Fecha de nacimiento no coincide con Migraciones.' if any(c['title']=='Nacimiento' for c in failed) else 'No se puede emitir: '+failed[0]['title']+'. '+failed[0]['reason']
            return fail(reason,409)

        pending=one("SELECT id FROM appointments WHERE request_id=? AND status NOT IN ('Cancelada','Finalizada','No asistió')",(rid,))
        if pending:return fail('Hay una cita activa; finalízala o cancélala antes de emitir.',409)
        db().execute('INSERT INTO vigencia_actions(request_id,action,actor_id,fingerprint,assessment,note,created) VALUES(?,?,?,?,?,?,?)',(rid,'emitir',g.user['id'],assessment['fingerprint'],json.dumps(assessment,ensure_ascii=False),('Revisión manual de discrepancias: '+manual_note if manual else 'Emisión autorizada por el funcionario tras las comprobaciones automáticas.'),now()))
        db().execute("UPDATE documents SET review_status='Aceptado',review_note=?,reviewed_by=?,reviewed_at=? WHERE request_id=? AND superseded=0",(('Revisión manual: '+manual_note if manual else 'Comprobaciones automáticas confirmadas por el funcionario.'),g.user['id'],now(),rid))
        db().execute("UPDATE vigencia_actions SET issuer_name=? WHERE request_id=? AND action='emitir' AND actor_id=? AND issuer_name IS NULL",(g.user['name'],rid,g.user['id']))
        db().execute("UPDATE requests SET status='Resuelta',updated=?,assigned_to=? WHERE id=?",(now(),g.user['id'],rid))
        event(rid,'Resuelta','El funcionario autorizó la emisión del certificado de vigencia.');notify(r['user_id'],'Certificado disponible',r['folio']+': puedes descargar el resultado.',f'/solicitudes/{rid}')
        return jsonify(ok=True)

    def free_slots(day,exclude=None):
        try:chosen=datetime.strptime(day,'%Y-%m-%d').date()
        except (ValueError,TypeError):return []
        current=datetime.now(ZoneInfo('America/Santiago'))
        if chosen<current.date() or chosen>current.date()+timedelta(days=90) or chosen.weekday()>4:return []
        # Un bloque sigue libre mientras quede al menos un funcionario sin cita a esa hora.
        capacity=max(1,(one("SELECT COUNT(*) AS total FROM users WHERE role='staff' AND active=1") or {}).get('total') or 1)
        taken={}
        for x in rows("SELECT time FROM appointments WHERE date=? AND status NOT IN ('Cancelada','Finalizada','No asistió') AND id<>?",(day,exclude or -1)):taken[x['time']]=taken.get(x['time'],0)+1
        return [t for t in SLOTS if taken.get(t,0)<capacity and (chosen>current.date() or t>current.strftime('%H:%M'))]

    def lock_slots():
        # Misma exclusión mutua que la reserva ciudadana existente.
        if os.environ.get('DB_HOST'):db().execute('SELECT pg_advisory_xact_lock(742027)')
        else:db().execute('UPDATE users SET active=active WHERE id=1')

    def link_for(aid):
        base=os.environ.get('PORTAL_PUBLIC_URL','').rstrip('/')
        return base+'/reprogramar?cita='+str(aid)

    def mail_preview(a):
        return (f'Citación para tu solicitud {a["folio"]}\n\n'
                f'Fecha: {dmy(a["date"])}\nHora: {a["time"]} (hora de Chile)\nLugar: {a["office"]}\nCódigo de cita: {a["code"]}\n\n'
                'Presenta este código y tus documentos de identidad, junto con tu tarjeta de permanencia definitiva o resolución exenta.\n'
                'Si no puedes asistir, inicia sesión en el portal y elige otro bloque disponible:\n'+link_for(a['id'])+'\n\n'
                'Reprogramar sustituye tu cita anterior; no necesitas responder este correo. La fecha vigente siempre aparece en Mis citas.\n'
                'No asistir o ignorar este correo no resuelve ni aprueba tu solicitud. El funcionario deberá revisar cómo continuar.\n'
                'Si ya recibiste el resultado o esta cita fue cancelada, revisa el estado actualizado en el portal.\n\n'
                'Portal académico de demostración. No corresponde a una citación oficial de PDI.')

    def deliver(mid):
        if not smtp_ready():return 'pending'
        claimed=db().execute("UPDATE citation_mail SET status='sending' WHERE id=? AND status IN ('pending','failed') RETURNING id",(mid,)).fetchone()
        if not claimed:return one('SELECT status FROM citation_mail WHERE id=?',(mid,))['status']
        db().commit();m=one('SELECT * FROM citation_mail WHERE id=?',(mid,))
        try:send_citation(m['recipient'],m['subject'],m['body']);state='sent'
        except Exception:state='failed'
        db().execute('UPDATE citation_mail SET status=? WHERE id=?',(state,mid));db().commit();return state

    @app.post('/api/requests/<int:rid>/vigencia/citation')
    @auth(staff=True)
    def vigencia_citation(rid):
        lock(rid);lock_slots();r=case(rid);data=request.get_json(silent=True) or {}
        if not r:return fail('Solicitud no encontrada.',404)
        if r['status'] in FINAL:return fail('No se puede citar un expediente cerrado.',409)
        if assess(r)['waiting_for_citizen']:return fail('Esperando respuesta del ciudadano.',409)
        if one("SELECT id FROM appointments WHERE request_id=? AND status NOT IN ('Cancelada','Finalizada','No asistió')",(rid,)):return fail('Esta solicitud ya tiene una cita activa.',409)
        if data.get('time') not in free_slots(data.get('date')):return fail('El bloque ya no está disponible.',409)
        note=str(data.get('note','')).strip()
        if not 10<=len(note)<=1000:return fail('Indica el motivo de la citación (10 a 1000 caracteres).')
        owner=one('SELECT notification_email,email FROM users WHERE id=?',(r['user_id'],));recipient=owner['notification_email'] or owner['email']
        code='CITA-'+str(secrets.randbelow(900000)+100000)
        while one('SELECT id FROM appointments WHERE code=?',(code,)):code='CITA-'+str(secrets.randbelow(900000)+100000)
        aid=db().execute('INSERT INTO appointments(request_id,user_id,date,time,office,status,code,reason,booking_source) VALUES(?,?,?,?,?,?,?,?,?)',(rid,r['user_id'],data['date'],data['time'],OFFICE,'Confirmada',code,note,'vigencia-staff')).lastrowid
        db().execute("UPDATE requests SET status='Cita programada',updated=?,assigned_to=? WHERE id=?",(now(),g.user['id'],rid))
        event(rid,'Cita programada','El funcionario solicitó comparecencia: '+note)
        notify(r['user_id'],'Citación programada',f'{dmy(data["date"])} a las {data["time"]}. Puedes reprogramarla en el portal.',f'/reprogramar?cita={aid}')
        a=one('SELECT a.*,r.folio FROM appointments a JOIN requests r ON r.id=a.request_id WHERE a.id=?',(aid,))
        body=mail_preview(a);mid=db().execute('INSERT INTO citation_mail(appointment_id,recipient,subject,body,created) VALUES(?,?,?,?,?)',(aid,recipient,'Citación · '+r['folio'],body,now())).lastrowid
        db().commit();state=deliver(mid)
        return jsonify(id=aid,code=code,email_status=state,email_configured=smtp_ready()),201

    def owned_appointment(aid):
        a=one('SELECT a.*,r.folio,r.status AS request_status FROM appointments a JOIN requests r ON r.id=a.request_id WHERE a.id=? AND r.type_id=?',(aid,'vigencia-rm'))
        if not a or not case(a['request_id']):return None
        return a

    @app.get('/api/vigencia/appointments/<int:aid>')
    @auth()
    def citation_info(aid):
        a=owned_appointment(aid)
        if not a:return fail('Cita no encontrada.',404)
        data=dict(appointment=a,reprogrammable=a['booking_source']=='vigencia-staff' and a['status']=='Confirmada' and a['request_status'] not in FINAL and (a['date']+'T'+a['time'])>now()[:16])
        if g.user['role']!='citizen':data['mail']=one('SELECT id,subject,body,status FROM citation_mail WHERE appointment_id=?',(aid,))
        return jsonify(**data)

    @app.get('/api/vigencia/slots')
    @auth()
    def vigencia_slots():
        aid=request.args.get('appointment_id',type=int);a=owned_appointment(aid) if aid else None
        if aid and not a:return fail('Cita no encontrada.',404)
        return jsonify(slots=free_slots(request.args.get('date'),aid),date=request.args.get('date'))

    @app.get('/api/vigencia/availability')
    @auth()
    def vigencia_availability():
        aid=request.args.get('appointment_id',type=int)
        if aid and not owned_appointment(aid):return fail('Cita no encontrada.',404)
        start=datetime.now(ZoneInfo('America/Santiago')).date()
        return jsonify(days=[{'date':str(start+timedelta(days=i)),'slots':slots} for i in range(91) if (slots:=free_slots(str(start+timedelta(days=i)),aid))])

    @app.post('/api/vigencia/appointments/<int:aid>/reschedule')
    @auth()
    def reschedule_citation(aid):
        a=owned_appointment(aid)
        if not a:return fail('Cita no encontrada.',404)
        lock(a['request_id']);lock_slots();a=owned_appointment(aid);data=request.get_json(silent=True) or {}
        if g.user['role']!='citizen':return fail('El ciudadano reprograma desde su propia cuenta.',403)
        if a['booking_source']!='vigencia-staff' or a['status']!='Confirmada' or a['request_status'] in FINAL or a['date']+'T'+a['time']<=now()[:16]:return fail('Esta cita ya no admite reprogramación.',409)
        if data.get('version')!=a['date']+'T'+a['time']:return fail('La cita cambió. Actualiza antes de reprogramar.',409)
        if data.get('time') not in free_slots(data.get('date'),aid):return fail('El bloque ya no está disponible.',409)
        if one("SELECT id FROM appointments WHERE user_id=? AND date=? AND id<>? AND status NOT IN ('Cancelada','Finalizada','No asistió')",(g.user['id'],data['date'],aid)):return fail('Ya tienes otra cita ese día.',409)
        db().execute('INSERT INTO appointment_changes(appointment_id,actor_id,old_date,old_time,new_date,new_time,created) VALUES(?,?,?,?,?,?,?)',(aid,g.user['id'],a['date'],a['time'],data['date'],data['time'],now()))
        db().execute('UPDATE appointments SET date=?,time=? WHERE id=?',(data['date'],data['time'],aid))
        event(a['request_id'],'Cita reprogramada',f'El ciudadano cambió su cita al {dmy(data["date"])} a las {data["time"]}.')
        notify(g.user['id'],'Reprogramación confirmada',f'{dmy(data["date"])} a las {data["time"]}. Se conserva el código {a["code"]}.',f'/citas?cita={aid}')
        # No se crea un segundo correo: el enlace inicial siempre consulta la cita vigente.
        return jsonify(ok=True,id=aid,code=a['code'],date=data['date'],time=data['time'])

    @app.post('/api/vigencia/appointments/<int:aid>/email')
    @auth(staff=True)
    def retry_citation_mail(aid):
        a=owned_appointment(aid)
        if not a:return fail('Cita no encontrada.',404)
        m=one('SELECT id,status FROM citation_mail WHERE appointment_id=?',(aid,))
        if not m:return fail('No hay un correo asociado.',404)
        if a['status']!='Confirmada' or a['request_status'] in FINAL:return fail('La cita ya no está activa.',409)
        if m['status'] in ('pending','failed'):
            db().execute('UPDATE citation_mail SET body=? WHERE id=?',(mail_preview(a),m['id']));db().commit()
        return jsonify(status=deliver(m['id']),configured=smtp_ready())

    old_book=app.view_functions['self_book']
    @auth()
    def restricted_self_book():
        data=request.get_json(silent=True) or {};r=case(data.get('request_id')) if type(data.get('request_id')) is int else None
        if r:return fail('Este trámite solo tiene cita cuando la solicita el funcionario. Revisa la citación recibida.',409)
        return old_book()
    app.view_functions['self_book']=restricted_self_book

    @app.get('/api/requests/<int:rid>/vigencia/preview')
    @auth(staff=True)
    def vigencia_preview(rid):
        r=case(rid)
        if not r:return fail('Solicitud no encontrada.',404)
        if r['status'] in FINAL:return fail('La solicitud ya está finalizada.',409)
        assessment=assess(r)
        if not assessment['ready']:return fail('Faltan datos o documentos para emitir.',409)
        if request.args.get('fingerprint')!=assessment['fingerprint']:return fail('Cambió el expediente. Actualiza la revisión.',409)
        raw=ctx['simple_pdf']('CERTIFICADO DE VIGENCIA - DEMOSTRACION',[
            'Residencia definitiva · Region Metropolitana',r['folio'],'Titular: '+r['owner_name'],
            'Identificador de demostracion: '+(r['document'] or r['demo_run']),'Emision: '+now()[:10],
            'Resultado: residencia vigente en el registro simulado.',
            'Documento academico. Sin validez oficial.','VISTA PREVIA - PENDIENTE DE FIRMA DEL FUNCIONARIO'])
        response=send_file(io.BytesIO(raw),mimetype='application/pdf',as_attachment=False)
        response.headers['Content-Disposition']='inline'
        response.headers['Cache-Control']='no-store'
        return response

    old_certificate=app.view_functions['certificate']
    @auth()
    def vigencia_certificate(rid):
        r=case(rid)
        if not r:return old_certificate(rid)
        decision=one("SELECT * FROM vigencia_actions WHERE request_id=? AND action='emitir' ORDER BY id DESC LIMIT 1",(rid,))
        if r['status']!='Resuelta' or not decision:return fail('El certificado requiere autorización registrada del funcionario.',409)
        raw=ctx['simple_pdf']('CERTIFICADO DE VIGENCIA - DEMOSTRACION',[
            'Residencia definitiva · Region Metropolitana',r['folio'],'Titular: '+r['owner_name'],'Identificador de demostracion: '+(r['document'] or r['demo_run']),
            'Emision: '+decision['created'][:10],'Resultado: residencia vigente en el registro simulado.',
            'Comprobaciones automaticas y autorizacion del funcionario registradas.',
            'Documento academico. Sin validez oficial. No incorpora firma institucional.',
            'Emitido por: '+(decision.get('issuer_name') or 'Funcionario no identificado')
        ])
        if request.args.get('download')=='1':
            return send_file(io.BytesIO(raw),mimetype='application/pdf',download_name='vigencia-'+r['folio']+'.pdf',as_attachment=True)
        response=send_file(io.BytesIO(raw),mimetype='application/pdf',as_attachment=False)
        response.headers['Content-Disposition']='inline'
        return response
    app.view_functions['certificate']=vigencia_certificate

    @app.get('/api/vigencia/demo-material')
    @auth()
    def demo_material():
        record=record_for(g.user)
        if not record:return fail('Esta identidad no tiene material precargado de demostración.',404)
        return jsonify(record=record,source=REGISTRY['source'])

    @app.get('/api/vigencia/demo-material/<kind>')
    @auth()
    def demo_document(kind):
        record=record_for(g.user)
        if not record or kind not in ('cedula','anverso','reverso','resolucion','inconsistente'):return fail('Ejemplo no encontrado.',404)
        holder=record['holder_name'] if kind!='inconsistente' else 'Otra Persona Demo'
        personal=record['personal_id'] if kind!='inconsistente' else 'DEMO-OTRA-001'
        lines=['Nombre: '+holder,'RUN: '+personal,'Nacimiento: '+record['birth_date']]
        if kind in ('cedula','anverso','reverso'):
            title='CEDULA DE IDENTIDAD - DEMOSTRACION'
            names='Ana' if holder.startswith('Ana ') else 'Michael'
            surname=holder[len(names):].strip()
            lines=['Republica de Chile','Servicio de Registro Civil e Identificacion','Extranjero','Nombres: '+names,'Apellidos: '+surname,'RUN: '+personal,'Nacionalidad: VEN','Sexo: M','Nacimiento: '+record['birth_date'],'Numero de documento: DEMO-123456789','Fecha de emision: 2025-01-01','Vencimiento: '+record['identity_expires'],'Firma del titular','ANVERSO Y REVERSO','Visa: Permanencia Definitiva','Profesion: No informada','I<CHLDEMO123456789<<<<<<<<<<<<<','9001010M3012310VEN<<<<<<<<<<<0',(surname.upper().replace(' ','<')+'<<'+names.upper()).ljust(30,'<')]
        else:title='RESOLUCION EXENTA - DEMOSTRACION';lines+=['OTORGA RESIDENCIA DEFINITIVA',record['resolution'],'Fecha de otorgamiento: '+record['granted_on']]
        if kind=='anverso':lines=lines[:lines.index('ANVERSO Y REVERSO')]
        if kind=='reverso':title='REVERSO - DEMOSTRACION';lines=lines[lines.index('Visa: Permanencia Definitiva'):]
        lines+=['Datos sinteticos. Sin validez oficial.']
        return send_file(io.BytesIO(ctx['simple_pdf'](title,lines)),mimetype='application/pdf',download_name=kind+'-demo.pdf',as_attachment=True)
