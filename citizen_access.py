"""Adaptador ClaveÚnica según guía oficial. Desactivado sin credenciales institucionales.
No conserva tokens ni acepta contraseñas ClaveÚnica en formularios propios.
"""
import hashlib
import ipaddress
import json
import os
import re
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from flask import g, jsonify, redirect, request, session

AUTHORIZE='https://accounts.claveunica.gob.cl/openid/authorize/'
TOKEN='https://accounts.claveunica.gob.cl/openid/token/'
USERINFO='https://accounts.claveunica.gob.cl/openid/userinfo/'
LOGOUT='https://accounts.claveunica.gob.cl/api/v1/accounts/app/logout'

class ProviderError(Exception):
    pass

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ProviderError('Redirección inesperada del proveedor.')

def json_post(url, fields=None, token=None):
    headers={'Accept':'application/json','Content-Type':'application/x-www-form-urlencoded'}
    if token:headers['Authorization']='Bearer '+token
    req=urllib.request.Request(url,data=urllib.parse.urlencode(fields or {}).encode(),headers=headers,method='POST')
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=12) as response:
            data=response.read(65537)
            if len(data)>65536:raise ProviderError('Respuesta demasiado grande.')
            value=json.loads(data)
            if not isinstance(value,dict):raise ProviderError('Respuesta no válida.')
            return value
    except (urllib.error.URLError,ValueError,TimeoutError,OSError) as exc:
        # No incorporar respuestas, códigos, tokens o secretos a errores/logs.
        raise ProviderError('No se pudo completar la autenticación con el proveedor.') from None

def valid_run(number,dv):
    if not re.fullmatch(r'\d{7,8}',number) or not re.fullmatch('[0-9K]',dv):return False
    check=11-sum(int(n)*(i%6+2) for i,n in enumerate(reversed(number)))%11
    return dv==('0' if check==11 else 'K' if check==10 else str(check))

def safe_destination(path):
    # Solo reanudar el catálogo o un trámite conocido por ruta local.
    return path if isinstance(path,str) and re.fullmatch(r'/(?:nueva\?tipo=[a-z0-9-]+|reprogramar\?cita=[1-9][0-9]*|solicitudes/[1-9][0-9]*)',path) else '/inicio'

def configuration(app):
    mode=os.environ.get('CU_ENV','disabled')
    if mode not in ('sandbox','qa','production'):return None
    client=os.environ.get('CU_CLIENT_ID','');secret=os.environ.get('CU_CLIENT_SECRET','')
    callback=os.environ.get('CU_REDIRECT_URI','');logout=os.environ.get('CU_LOGOUT_URI','')
    def public_url(value):
        try:
            p=urllib.parse.urlsplit(value)
            if p.scheme!='https' or not p.hostname or p.username or p.password or p.query or p.fragment:return False
            if p.hostname=='localhost' or p.hostname.endswith(('.localhost','.local')):return False
            try:ipaddress.ip_address(p.hostname);return False
            except ValueError:return True
        except ValueError:return False
    if not client or not secret or not public_url(callback) or not public_url(logout):return None
    if not app.config['SESSION_COOKIE_SECURE']:return None
    if mode=='production' and (os.environ.get('CU_PRODUCTION_APPROVED')!='1' or not urllib.parse.urlsplit(callback).hostname.endswith('.gob.cl')):return None
    return dict(mode=mode,client=client,secret=secret,callback=callback,logout=logout)

def install(ctx):
    app,db,one,fail=(ctx[k] for k in ('app','db','one','fail'))
    c=ctx['connect'](ctx['DATA'],initialize=True)
    columns={r[0] for r in c.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name='users'").fetchall()} if os.environ.get('DB_HOST') else {r[1] for r in c.execute('PRAGMA table_info(users)').fetchall()}
    for name,typ in [('auth_source',"TEXT DEFAULT 'demo'"),('notification_email',"TEXT DEFAULT ''"),('profile_complete','INTEGER DEFAULT 0')]:
        if name not in columns:c.execute('ALTER TABLE users ADD COLUMN '+name+' '+typ)
    c.executescript('''CREATE TABLE IF NOT EXISTS federated_attempts(id INTEGER PRIMARY KEY,state_hash TEXT UNIQUE,created REAL,used INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS federated_identities(id INTEGER PRIMARY KEY,environment TEXT,run TEXT,user_id INTEGER,UNIQUE(environment,run));''')
    c.commit();c.close()

    def demo_enabled():
        return os.environ.get('CU_DEMO_ENABLED','1')=='1' and os.environ.get('CU_ENV')!='production'

    def settings():
        conf=configuration(app)
        return {'available':bool(conf),'environment':conf['mode'] if conf else 'disabled','demo_available':demo_enabled()}
    ctx['citizen_auth_settings']=settings

    @app.get('/api/auth/claveunica/status')
    def claveunica_status():return jsonify(**settings())

    demo_attempts={}

    def registered_name(run):
        # ClaveÚnica entrega el nombre del titular; en la simulación se toma del registro simulado de Migraciones.
        try:
            for row in ctx['rows']('SELECT payload FROM migration_registry'):
                record=json.loads(row['payload'])
                if ''.join(c for c in str(record.get('personal_id','')).upper() if c.isalnum())==run:return record.get('holder_name') or ''
        except Exception:pass
        return ''

    @app.post('/api/auth/claveunica/demo')
    def claveunica_demo():
        if not demo_enabled():return fail('La simulación está deshabilitada.',404)
        if session.get('uid'):return fail('Cierra la sesión antes de iniciar otra identidad.',409)
        data=request.get_json(silent=True) or {}
        if not isinstance(data,dict):return fail('Solicitud no válida.')
        # Login local explícito: nunca se verifica una ClaveÚnica real aquí.
        ip=request.remote_addr or 'local';current=time.time()
        demo_attempts[ip]=[t for t in demo_attempts.get(ip,[]) if current-t<60]
        if len(demo_attempts[ip])>=8:return fail('Demasiados intentos. Espere un minuto.',429)
        identifier=str(data.get('run','')).strip();password=str(data.get('password',''))
        if not identifier or len(identifier)>32 or not password or len(password)>128:return fail('Ingrese su RUN y su clave de demostración.')
        run=''.join(c for c in identifier.upper() if c.isalnum())
        if run=='DEMOCU001':
            valid=secrets.compare_digest(password.encode(),b'AnaDemo2026!')
            if valid:
                if os.environ.get('DB_HOST'):db().execute('SELECT pg_advisory_xact_lock(?)',(79131213001,))
                else:db().execute('UPDATE users SET active=active WHERE id=1')
                u=one('SELECT id,role,active,auth_source FROM users WHERE email=?',('cu-simulada@demo.pdi.cl',))
                if not u:
                    uid=db().execute('INSERT INTO users(name,email,password,role,document,nationality,phone,address,demo_run,auth_source) VALUES(?,?,?,?,?,?,?,?,?,?)',('Ana Ciudadana Demo','cu-simulada@demo.pdi.cl',ctx['generate_password_hash'](secrets.token_urlsafe(48)),'citizen','DEMO-CU-001','','','','DEMO-CU-001','demo-claveunica')).lastrowid
                elif u['role']=='citizen' and u['active'] and u['auth_source']=='demo-claveunica':uid=u['id']
                else:valid=False
        else:
            u=one("SELECT id,role,active,password FROM users WHERE REPLACE(REPLACE(UPPER(demo_run),'-',''),'.','')=?",(run,))
            valid=bool(u and u['active'] and u['role']=='citizen' and ctx['check_password_hash'](u['password'],password))
            if valid:
                uid=u['id']
                # Una cuenta creada antes de cargar el registro conserva el nombre genérico: se corrige al entrar.
                name=registered_name(run)
                if name:db().execute("UPDATE users SET name=? WHERE id=? AND name='Ciudadano de prueba'",(name,uid));db().commit()
            elif not u:
                if not re.fullmatch(r'\d{7,8}[0-9K]',run):return fail('Ingrese un RUN válido para la cuenta de prueba.')
                if len(password)<10:return fail('La ClaveÚnica de demostración debe tener al menos 10 caracteres.')
                # Explicit local simulation only; no credential is sent to ClaveÚnica.
                email='cu-demo-'+run.lower()+'@demo.pdi.cl'
                if one('SELECT id FROM users WHERE email=?',(email,)):return fail('Ese identificador ya tiene una cuenta.',409)
                uid=db().execute('INSERT INTO users(name,email,password,role,document,nationality,phone,address,demo_run,auth_source) VALUES(?,?,?,?,?,?,?,?,?,?)',(registered_name(run) or 'Ciudadano de prueba',email,ctx['generate_password_hash'](password),'citizen',run[:-1]+'-'+run[-1],'','','',run,'demo-claveunica')).lastrowid
                valid=True
        if not valid:
            demo_attempts[ip].append(current);return fail('RUN o clave de demostración incorrectos.',401)
        demo_attempts.pop(ip,None)
        session.clear();session['uid']=uid;session['csrf']=secrets.token_urlsafe(32);session['auth_method']='demo-claveunica';session.permanent=True
        destination=safe_destination(data.get('next'))
        return jsonify(user=ctx['actor'](),csrf=session['csrf'],next=destination,simulated=True)

    @app.get('/auth/claveunica/start')
    def claveunica_start():
        conf=configuration(app)
        if not conf:return fail('ClaveÚnica aún no está habilitada. Faltan credenciales institucionales o configuración segura.',503)
        if session.get('uid'):return redirect('/inicio')
        raw=secrets.token_urlsafe(32)
        db().execute('DELETE FROM federated_attempts WHERE created<?',(time.time()-600,))
        db().execute('INSERT INTO federated_attempts(state_hash,created) VALUES(?,?)',(hashlib.sha256(raw.encode()).hexdigest(),time.time()))
        session['cu_attempt']={'state':raw,'created':time.time(),'next':safe_destination(request.args.get('next'))}
        return redirect(AUTHORIZE+'?'+urllib.parse.urlencode(dict(client_id=conf['client'],response_type='code',scope='openid run name',redirect_uri=conf['callback'],state=raw)))

    @app.get('/auth/claveunica/callback')
    def claveunica_callback():
        conf=configuration(app);attempt=session.pop('cu_attempt',None)
        if not conf:return fail('ClaveÚnica no está habilitada.',503)
        state=request.args.get('state','')
        if not attempt or not state or not secrets.compare_digest(state,attempt['state']) or not 0<=time.time()-attempt['created']<=300:
            return fail('La autenticación venció o no corresponde a esta sesión. Vuelve a ingresar.',400)
        # Consume atómicamente y confirma incluso si el proveedor falla: sin replay entre workers.
        used=db().execute('UPDATE federated_attempts SET used=1 WHERE state_hash=? AND used=0 AND created>=? RETURNING id',
                          (hashlib.sha256(state.encode()).hexdigest(),time.time()-300)).fetchone()
        db().commit()
        if not used:return fail('Esta autenticación ya fue utilizada o venció.',400)
        if request.args.get('error'):return redirect('/login?auth_error=cancelled')
        code=request.args.get('code','')
        if not code or len(code)>2048:return fail('Respuesta de autenticación incompleta.',400)
        try:
            tokens=json_post(TOKEN,dict(client_id=conf['client'],client_secret=conf['secret'],redirect_uri=conf['callback'],grant_type='authorization_code',code=code,state=state))
            token=tokens.get('access_token')
            if not isinstance(token,str) or not token or len(token)>8192 or tokens.get('token_type','Bearer').lower()!='bearer':raise ProviderError()
            info=json_post(USERINFO,token=token)
            identity=info.get('RolUnico') or {};number=str(identity.get('numero',''));dv=str(identity.get('DV','')).upper()
            names=info.get('name') or {};first=names.get('nombres');last=names.get('apellidos')
            if not valid_run(number,dv) or not isinstance(first,list) or not isinstance(last,list) or not first or not last:raise ProviderError()
            if any(not isinstance(x,str) or not x.strip() or len(x)>100 for x in first+last):raise ProviderError()
            name=' '.join(x.strip() for x in first+last)
            if len(name)>200:raise ProviderError()
        except (ProviderError,AttributeError,TypeError):
            return fail('No se pudo verificar la identidad con ClaveÚnica. Reintenta desde Iniciar sesión.',502)
        run=number+dv
        # Serializar creación para impedir dos cuentas para un mismo RUN en callbacks concurrentes.
        if os.environ.get('DB_HOST'):db().execute('SELECT pg_advisory_xact_lock(?)',(int(hashlib.sha256((conf['mode']+run).encode()).hexdigest()[:15],16),))
        else:db().execute('UPDATE federated_attempts SET used=used WHERE state_hash=?',(hashlib.sha256(state.encode()).hexdigest(),))
        linked=one('SELECT user_id FROM federated_identities WHERE environment=? AND run=?',(conf['mode'],run))
        if linked:
            u=one('SELECT id,role,active,profile_complete FROM users WHERE id=?',(linked['user_id'],))
            if not u or not u['active'] or u['role']!='citizen':return fail('La cuenta no está disponible. Solicita asistencia.',403)
            uid=u['id']
            complete=bool(u['profile_complete'])
            db().execute('UPDATE users SET name=? WHERE id=?',(name,uid))
        else:
            complete=False
            # Nunca fusionar automáticamente con cuentas de contraseña, personal u otro ambiente.
            if one('SELECT id FROM users WHERE demo_run=?',(run,)):return fail('Existe una cuenta con este identificador. La vinculación requiere revisión autorizada.',409)
            email='cu-'+hashlib.sha256((conf['mode']+run).encode()).hexdigest()[:24]+'@identity.invalid'
            uid=db().execute('INSERT INTO users(name,email,password,role,document,nationality,phone,address,demo_run,auth_source) VALUES(?,?,?,?,?,?,?,?,?,?)',
                (name,email,ctx['generate_password_hash'](secrets.token_urlsafe(48)),'citizen',number+'-'+dv,'','','',run,'claveunica:'+conf['mode'])).lastrowid
            db().execute('INSERT INTO federated_identities(environment,run,user_id) VALUES(?,?,?)',(conf['mode'],run,uid))
        session.clear();session['uid']=uid;session['csrf']=secrets.token_urlsafe(32);session['auth_method']='claveunica';session['cu_logout']=conf['logout'];session.permanent=True
        return redirect(attempt['next'])

    @app.get('/api/citizen/profile')
    @ctx['auth']()
    def citizen_profile():
        if g.user['role']!='citizen':return fail('Este perfil corresponde al portal ciudadano.',403)
        u=one('SELECT name,email,auth_source,notification_email,profile_complete,phone,address FROM users WHERE id=?',(g.user['id'],))
        u['contact_email']=u['notification_email'] or (u['email'] if u['auth_source']=='demo' else '')
        u['has_contact']=bool(u['contact_email'].strip() or (u['phone'] or '').strip())
        return jsonify(profile=u)

    @app.patch('/api/citizen/profile')
    @ctx['auth']()
    def save_citizen_profile():
        if g.user['role']!='citizen':return fail('Este perfil corresponde al portal ciudadano.',403)
        data=request.get_json(silent=True) or {};email=str(data.get('notification_email','')).strip();confirm=str(data.get('confirm_email','')).strip();phone=str(data.get('phone','')).strip()
        if email!=confirm:return fail('Los correos electrónicos no coinciden.')
        if email and (len(email)>150 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email)):return fail('Ingresa un correo electrónico válido.')
        if phone and not re.fullmatch(r'\+?[0-9 ()-]{7,40}',phone):return fail('Ingresa un teléfono válido con código de país.')
        if not email and not phone:return fail('Ingrese un correo electrónico o un teléfono para recibir los avisos.')
        db().execute('UPDATE users SET notification_email=?,phone=?,profile_complete=1 WHERE id=?',(email,phone,g.user['id']))
        return jsonify(ok=True,external_channels_available=False)
