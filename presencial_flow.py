"""Atención presencial: lectura de la cédula en el tótem, cuenta automática y expediente en el mesón.

La lectura reutiliza el OCR local y el analizador de campos del trámite de vigencia. Los datos son
sintéticos y la vinculación por RUN no autentica a la persona: el funcionario la contrasta en el mesón.
"""
import base64
import json
import os
import re
import secrets
import time
from pathlib import Path
from flask import request, jsonify, g, session, send_file
from document_reading import read_document
from document_fields import inspect_fields, norm
import face_match

COUNTRIES = {'VEN':'Venezuela','CHL':'Chile','PER':'Perú','COL':'Colombia','ARG':'Argentina','BOL':'Bolivia','ECU':'Ecuador','HTI':'Haití','BRA':'Brasil','MEX':'México','ESP':'España','ITA':'Italia','USA':'Estados Unidos','CUB':'Cuba','DOM':'República Dominicana','PRY':'Paraguay','URY':'Uruguay','CHN':'China'}
READING_KEYS = ('names','surnames','name','personal_id','nationality','birth_date','document_number','expires_on','visa')
FIRST_DOCUMENTS = ('Cédula de identidad · anverso','Cédula de identidad · reverso')

def file_payload(data, key):
    try:raw=base64.b64decode(data.get(key,''),validate=True)
    except (ValueError,TypeError):return None
    if not raw or len(raw)>5*1024*1024:return None
    mime='application/pdf' if raw.startswith(b'%PDF-') else 'image/png' if raw.startswith(b'\x89PNG\r\n\x1a\n') else 'image/jpeg' if raw.startswith(b'\xff\xd8\xff') else ''
    return (raw,mime) if mime else None

def run_key(value):
    """RUN sin puntos ni guion, como demo_run."""
    value=str(value).strip().upper()
    return re.sub(r'\s','',value) if value.startswith('DEMO') else re.sub(r'[.\s-]','',value)

def install(ctx):
    app,auth,db,one,rows,fail,now,event,notify=(ctx[k] for k in ('app','auth','db','one','rows','fail','now','event','notify'))
    c=ctx['connect'](ctx['DATA'],initialize=True)
    present={r[0] for r in c.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name='reception_captures'").fetchall()} if os.environ.get('DB_HOST') else {r[1] for r in c.execute('PRAGMA table_info(reception_captures)').fetchall()}
    for name in ('back_path','back_mime','back_name','reading'):
        if name not in present:c.execute('ALTER TABLE reception_captures ADD COLUMN '+name+' TEXT')
    # Cada bloque admite tantas citas como funcionarios activos; la disponibilidad la calcula el servidor.
    c.execute('DROP INDEX IF EXISTS appointment_slot')
    c.commit();c.close()

    def face_compare(*args):return face_match.compare(*args)

    def read_identity(front,back=None):
        """Une los campos legibles del anverso y del reverso. Sin coincidencia, devuelve vacío."""
        found={}
        for item,expected in ((front,'identity-front'),(back,'identity-back')):
            if not item:continue
            reading=read_document(item[0],item[1])
            parsed=inspect_fields(reading['text'],expected,now()[:10])
            if not parsed['matches']:continue
            for key in READING_KEYS:
                if parsed['fields'].get(key) and not found.get(key):found[key]=parsed['fields'][key]
        for key in ('names','surnames','name'):
            if found.get(key,'').isupper():found[key]=' '.join(w.lower() if w in ('DE','DEL','LA','LOS','LAS','Y') else w.capitalize() for w in found[key].split())
        if found.get('nationality'):found['nationality']=COUNTRIES.get(norm(found['nationality']),found['nationality'].title() if found['nationality'].isupper() else found['nationality'])
        return found

    def account_for(reading):
        key=run_key(reading.get('personal_id',''))
        return one("SELECT id,name,role FROM users WHERE demo_run=? AND active=1",(key,)) if key else None

    def create_account(reading):
        key=run_key(reading['personal_id'])
        document=key if key.startswith('DEMO') else key[:-1]+'-'+key[-1:]
        uid=db().execute("INSERT INTO users(name,email,password,role,document,nationality,phone,address,demo_run,birth_info,auth_source,profile_complete) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",(reading['name'][:100],None,None,'citizen',document,reading.get('nationality','')[:100],'','',key,reading.get('birth_date',''),'totem',0)).lastrowid
        db().execute('INSERT INTO institutional(person_code,user_id,identity_status,migration_status,entry_date,border,notes) VALUES(?,?,?,?,?,?,?)',(document,uid,'Identidad leída en el tótem','Sin antecedentes ingresados',None,'','Cuenta creada en la recepción presencial con los datos leídos de la cédula.'))
        return uid

    def apply_reading(uid,reading):
        u=one('SELECT name,nationality,birth_info FROM users WHERE id=?',(uid,))
        # Una cuenta abierta con ClaveÚnica simulada guarda un nombre genérico; la cédula verificada trae el real.
        if (u.get('name') or '').strip() in ('','Ciudadano de prueba'):db().execute('UPDATE users SET name=? WHERE id=?',(reading['name'][:100],uid))
        if reading.get('nationality') and not (u.get('nationality') or '').strip():db().execute('UPDATE users SET nationality=? WHERE id=?',(reading['nationality'],uid))
        if reading.get('birth_date') and not re.fullmatch(r'\d{4}-\d{2}-\d{2}',u.get('birth_info') or ''):db().execute('UPDATE users SET birth_info=? WHERE id=?',(reading['birth_date'],uid))

    def stored(path):
        source=ctx['get_document'](ctx['DATA'],path)
        return source.getvalue() if hasattr(source,'getvalue') else Path(source).read_bytes()

    def settle_arrival(aid):
        """Llegadas registradas antes de la verificación automática: se leen igual que en el tótem.
        Si la cédula y el rostro calzan, la llegada queda con su cuenta y su nombre; si no, se deja como estaba."""
        a=one('SELECT id,user_id,status FROM appointments WHERE id=?',(aid,))
        if not a or a['user_id'] or a['status'] not in ('Presente','En atención'):return None
        capture=one('SELECT c.* FROM reception_captures c JOIN visits v ON v.id=c.visit_id WHERE v.appointment_id=?',(aid,))
        if not capture or capture.get('reading'):return None
        try:
            front=(stored(capture['id_path']),capture['id_mime'])
            back=(stored(capture['back_path']),capture['back_mime']) if capture.get('back_path') else None
            face=stored(capture['face_path'])
        except Exception:return None
        reading=read_identity(front,back)
        if not reading.get('personal_id') or len(reading.get('name',''))<3:return None
        check=face_compare(face,'image/jpeg',*front)
        if check['status'] not in ('match','unavailable'):return None
        reading['face']=check
        if reading.get('expires_on') and reading['expires_on']<now()[:10]:reading['expired']=True
        match=account_for(reading)
        if match and match['role']!='citizen':return None
        uid=match['id'] if match else create_account(reading)
        if one("SELECT id FROM appointments WHERE user_id=? AND status IN ('Presente','En atención') AND id<>?",(uid,aid)):return None
        reading.update(account='existing' if match else 'created',matches_account=True)
        db().execute('UPDATE appointments SET user_id=? WHERE id=?',(uid,aid))
        db().execute('UPDATE reception_captures SET user_id=?,reading=?,guest_name=? WHERE id=?',(uid,json.dumps(reading,ensure_ascii=False),reading['name'][:100],capture['id']))
        apply_reading(uid,reading)
        return uid

    old_guest=app.view_functions['guest_detail']
    @auth(staff=True)
    def guest_detail_settled(aid):
        if settle_arrival(aid):db().commit()
        return old_guest(aid)
    app.view_functions['guest_detail']=guest_detail_settled

    # En la nube no se hace al arrancar (cada instancia nueva repetiría OCR y rostro); se resuelve al abrir la llegada.
    with app.test_request_context():
        try:
            if os.environ.get('CLOUD_DEPLOYMENT'):raise StopIteration
            pending=rows("SELECT a.id FROM appointments a JOIN visits v ON v.appointment_id=a.id JOIN reception_captures c ON c.visit_id=v.id WHERE a.user_id IS NULL AND a.status IN ('Presente','En atención') AND c.reading IS NULL")
            if any([settle_arrival(r['id']) for r in pending]):db().commit()
        except Exception:pass

    # El tótem solo atiende personas citadas: sin cita se agenda en el portal (como en una oficina PDI real).
    # La lógica de llegada sin cita se conserva desactivada (RECEPTION_WALK_IN) y cubierta por pruebas.
    app.config.setdefault('RECEPTION_WALK_IN', False)
    old_identify=app.view_functions['identify']

    def identify_with_appointment_only():
        data=request.get_json(silent=True)
        if isinstance(data,dict) and data.get('walk_in') is True and not app.config['RECEPTION_WALK_IN']:
            return fail('Para atenderte necesitas una cita. Revisa tus citas en el portal de trámites.',403)
        return old_identify()
    app.view_functions['identify']=identify_with_appointment_only

    old_complete=app.view_functions['complete']
    def rejected(message,retry):
        """El tótem resuelve el problema con la persona; el funcionario solo recibe llegadas verificadas."""
        return jsonify(error=message,retry=retry),422

    def complete_with_reading():
        data=request.get_json(silent=True) or {};grant=session.get('reception') or {}
        valid=grant.get('until',0)>time.time() and secrets.compare_digest(str(data.get('token','')),grant.get('token','!'))
        front=file_payload(data,'identification');back=file_payload(data,'identification_back') if data.get('identification_back') else None
        face=file_payload(data,'face')
        if not valid or not front or not face or face[1]!='image/jpeg':return old_complete()
        if data.get('identification_back') and not back:return rejected('La cédula por detrás debe ser PDF, JPG o PNG de hasta 5 MB.','document')
        reading=read_identity(front,back)
        if not reading.get('personal_id') or len(reading.get('name',''))<3:
            return rejected('No pudimos leer tu cédula. Escanéala de nuevo por delante, completa y sin reflejos.','document')
        owner=one('SELECT demo_run,role FROM users WHERE id=?',(grant['uid'],)) if grant.get('uid') else None
        if owner and run_key(reading['personal_id'])!=owner.get('demo_run'):
            return rejected('La cédula no corresponde a la persona citada. Presenta tu propia cédula o acércate a informaciones.','document')
        check=face_compare(face[0],face[1],front[0],front[1])
        if check['status']=='no_document_face':return rejected('No se distingue la fotografía de tu cédula. Escanéala de nuevo por delante.','document')
        if check['status']=='no_face':return rejected('No se distingue tu rostro en la fotografía. Vuelve a mirar la cámara.','camera')
        if check['status']=='mismatch':
            return rejected('Tu rostro no coincide con la fotografía de la cédula. Vuelve a mirar la cámara sin lentes oscuros, gorro ni mascarilla. Si se repite, acércate a informaciones.','camera')
        reading['face']=check
        today=now()[:10]
        if reading.get('expires_on') and reading['expires_on']<today:reading['expired']=True
        account='appointment' if grant.get('uid') else 'provisional'
        if not grant.get('uid'):
            match=account_for(reading)
            if match and match['role']!='citizen':
                return rejected('Esta cédula no puede registrarse en el tótem. Acércate a informaciones.','document')
            if match:grant['uid']=match['id'];account='existing'
            else:grant['uid']=create_account(reading);account='created'
            session['reception']=grant
        response=app.make_response(old_complete())
        if response.status_code!=201:return response
        result=response.get_json()
        capture=one('SELECT c.* FROM reception_captures c JOIN visits v ON v.id=c.visit_id WHERE v.ticket=? ORDER BY c.id DESC LIMIT 1',(result['ticket'],))
        if capture:
            reading['account']=account;reading['matches_account']=True
            value=json.dumps(reading,ensure_ascii=False)
            if back:
                back_path=Path(capture['id_path']).stem+'-reverso'+('.pdf' if back[1]=='application/pdf' else '.png' if back[1]=='image/png' else '.jpg')
                ctx['put_document'](ctx['DATA'],back_path,back[0],back[1])
                db().execute('UPDATE reception_captures SET reading=?,guest_name=?,back_path=?,back_mime=?,back_name=? WHERE id=?',(value,reading['name'][:100],back_path,back[1],Path(str(data.get('back_name','cedula-por-detras'))).name[:160],capture['id']))
            else:db().execute('UPDATE reception_captures SET reading=?,guest_name=? WHERE id=?',(value,reading['name'][:100],capture['id']))
            apply_reading(grant['uid'],reading)
        person=one('SELECT name FROM users WHERE id=?',(grant['uid'],))
        return jsonify(**result,name=(person or {}).get('name',''),account=account),201
    app.view_functions['complete']=complete_with_reading

    old_reception=app.view_functions['reception']
    @auth(staff=True)
    def reception_with_reading(uid):
        response=app.make_response(old_reception(uid));data=response.get_json()
        if response.status_code==200 and data.get('capture'):
            extra=one('SELECT back_path,back_mime,back_name,reading FROM reception_captures WHERE id=?',(data['capture']['id'],)) or {}
            data['capture'].update(has_back=bool(extra.get('back_path')),back_mime=extra.get('back_mime'),back_name=extra.get('back_name'),reading=json.loads(extra.get('reading') or '{}'))
        return jsonify(**data),response.status_code
    app.view_functions['reception']=reception_with_reading

    old_captured=app.view_functions['captured_file']
    @auth(staff=True)
    def captured_with_back(cid,kind):
        if kind!='identification-back':return old_captured(cid,kind)
        capture=one('SELECT * FROM reception_captures WHERE id=?',(cid,))
        if not capture or not capture.get('back_path'):return fail('Archivo no encontrado.',404)
        return send_file(ctx['get_document'](ctx['DATA'],capture['back_path']),mimetype=capture['back_mime'],download_name=capture['back_name'] or 'cedula-por-detras')
    app.view_functions['captured_file']=captured_with_back

    @app.post('/api/people/<int:uid>/pending-data')
    @auth(staff=True)
    def complete_person_data(uid):
        """Completa en el mesón lo que la cédula no trae: domicilio y contacto."""
        person=one("SELECT id,nationality,address,phone,notification_email FROM users WHERE id=? AND role='citizen' AND active=1",(uid,))
        if not person:return fail('Persona no encontrada.',404)
        data=request.get_json(silent=True) or {}
        values={k:str(data.get(k,'')).strip() for k in ('address','nationality','notification_email','phone')}
        if values['notification_email'] and (len(values['notification_email'])>150 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',values['notification_email'])):return fail('Ingresa un correo electrónico válido.')
        if values['phone'] and not re.fullmatch(r'\+?[0-9 ()-]{7,40}',values['phone']):return fail('Ingresa un teléfono válido con código de país.')
        if len(values['address'])>300 or len(values['nationality'])>100:return fail('Revisa el largo de los datos ingresados.')
        changes={k:v for k,v in values.items() if v}
        if not changes:return fail('Ingresa al menos un dato para guardar.')
        db().execute('UPDATE users SET '+','.join(k+'=?' for k in changes)+' WHERE id=?',(*changes.values(),uid))
        if changes.get('notification_email') or changes.get('phone') or person.get('notification_email') or person.get('phone'):db().execute('UPDATE users SET profile_complete=1 WHERE id=?',(uid,))
        db().execute('INSERT INTO query_log(user_id,person_code,source,result,created) VALUES(?,?,?,?,?)',(g.user['id'],str(uid),'Datos completados en el mesón',', '.join(changes),now()))
        return jsonify(ok=True,**changes)

    @app.get('/api/requests/<int:rid>/certificate/print')
    @auth()
    def certificate_print(rid):
        """Versión imprimible del certificado: páginas como imagen, que todo navegador imprime."""
        import html
        import pymupdf
        response=app.make_response(app.view_functions['certificate'](rid))
        if response.status_code!=200:return response
        response.direct_passthrough=False
        document=pymupdf.open(stream=response.get_data(),filetype='pdf')
        pages=[base64.b64encode(page.get_pixmap(matrix=pymupdf.Matrix(2,2)).tobytes('png')).decode() for page in document]
        document.close()
        body=''.join('<img src="data:image/png;base64,'+page+'" alt="Certificado, página '+str(i+1)+'">' for i,page in enumerate(pages))
        page=('<!doctype html><html lang="es"><head><meta charset="utf-8"><title>'+html.escape('Certificado '+str(rid))+'</title>'
              '<style>@page{size:letter;margin:0}html,body{margin:0;background:#fff}img{display:block;width:100%;page-break-after:always;break-after:page}img:last-child{page-break-after:auto;break-after:auto}</style>'
              '</head><body>'+body+'</body></html>')
        printable=app.make_response(page);printable.headers['Content-Type']='text/html; charset=utf-8';printable.headers['Cache-Control']='no-store'
        return printable

    def active_attention(uid):
        return one("SELECT id,request_id FROM appointments WHERE user_id=? AND status IN ('Presente','En atención') ORDER BY id DESC LIMIT 1",(uid,))

    old_presential=app.view_functions['create_presential']
    @auth(staff=True)
    def presential_in_attention(uid):
        data=request.get_json(silent=True) or {};typ=data.get('type_id')
        catalog=next((x for x in ctx['CATALOG'] if x['id']==typ),None)
        attention=active_attention(uid);closing=[]
        if catalog and attention and not catalog['allow_multiple_active'] and len(str(data.get('description','')))<=5000:
            # La atención presencial reemplaza la solicitud online del mismo trámite.
            for previous in rows("SELECT id,folio,status FROM requests WHERE user_id=? AND type_id=? AND status NOT IN ('Resuelta','Cerrada','Rechazada')",(uid,typ)):
                db().execute("UPDATE requests SET status='Cerrada',updated=? WHERE id=?",(now(),previous['id']))
                db().execute("UPDATE appointments SET status='Cancelada' WHERE request_id=? AND status IN ('Confirmada','Pendiente de confirmación')",(previous['id'],))
                try:db().execute("UPDATE citation_mail SET status='cancelled' WHERE appointment_id IN (SELECT id FROM appointments WHERE request_id=?) AND status IN ('pending','failed')",(previous['id'],))
                except Exception:pass
                closing.append(previous['id'])
        response=app.make_response(old_presential(uid))
        if response.status_code!=201:return response
        created=response.get_json();rid=created['id']
        for previous in closing:
            event(previous,'Continúa en atención presencial','La solicitud se continúa en el mesón con el expediente presencial '+created['folio']+'.')
            notify(one('SELECT user_id FROM requests WHERE id=?',(previous,))['user_id'],'Solicitud continuada en atención presencial','Tu trámite sigue en el expediente '+created['folio']+'.',f'/solicitudes/{rid}')
        if typ=='vigencia-rm' and attention:
            capture=one('SELECT c.* FROM reception_captures c JOIN visits v ON v.id=c.visit_id WHERE v.appointment_id=?',(attention['id'],))
            if capture:attach_capture(rid,capture)
        return jsonify(**created),201
    app.view_functions['create_presential']=presential_in_attention

    def attach_capture(rid,capture):
        """Lleva la cédula leída en el tótem a sus casillas; el expediente la valida como cualquier archivo."""
        for requirement,path,mime,name,expected in ((FIRST_DOCUMENTS[0],capture['id_path'],capture['id_mime'],capture['id_name'],'identity-front'),(FIRST_DOCUMENTS[1],capture.get('back_path'),capture.get('back_mime'),capture.get('back_name'),'identity-back')):
            if not path:continue
            source=ctx['get_document'](ctx['DATA'],path)
            raw=source.getvalue() if hasattr(source,'getvalue') else Path(source).read_bytes()
            if not inspect_fields(read_document(raw,mime)['text'],expected,now()[:10])['matches']:continue
            db().execute('INSERT INTO documents(request_id,name,path,mime,size,created,requirement,origin,origin_note) VALUES(?,?,?,?,?,?,?,?,?)',(rid,name or 'cedula.pdf',path,mime,len(raw),now(),requirement,'presencial','Leída en el tótem de recepción.'))
        if one('SELECT id FROM documents WHERE request_id=?',(rid,)):event(rid,'Cédula leída en el tótem','Se incorporó la cédula leída en la recepción. El sistema la compara con el resto de los antecedentes.')
