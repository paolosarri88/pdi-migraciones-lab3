"""Pruebas sin llamadas de red: protocolo, aislamiento y perfil pendiente."""
import os
import time
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit,parse_qs
import test_portal as base
import citizen_access as access

class CitizenAccessTests(unittest.TestCase):
    login=base.PortalTests.login

    def test_missing_credentials_and_production_fail_closed(self):
        c=base.portal.app.test_client()
        with patch.dict(os.environ,{'CU_ENV':'disabled'}):
            self.assertFalse(c.get('/api/auth/claveunica/status').json['available'])
            self.assertEqual(c.get('/auth/claveunica/start').status_code,503)
        env={'CU_ENV':'production','CU_CLIENT_ID':'test-client','CU_CLIENT_SECRET':'test-secret','CU_REDIRECT_URI':'https://example.test/auth/claveunica/callback','CU_LOGOUT_URI':'https://example.test/login','CU_PRODUCTION_APPROVED':'1'}
        with patch.dict(os.environ,env),patch.dict(base.portal.app.config,SESSION_COOKIE_SECURE=True):
            self.assertFalse(access.configuration(base.portal.app))
            for callback in ['http://example.test/callback','https://localhost/callback','https://127.0.0.1/callback','https://example.test/callback?q=1']:
                with patch.dict(os.environ,{'CU_ENV':'sandbox','CU_REDIRECT_URI':callback}):self.assertIsNone(access.configuration(base.portal.app))

    def test_profile_contact_and_login_reminder(self):
        citizen,h=self.login()
        with base.portal.app.test_request_context():
            previous=base.portal.one('SELECT notification_email,phone,profile_complete FROM users WHERE id=1')
            base.portal.db().execute('UPDATE users SET profile_complete=0 WHERE id=1');base.portal.db().commit()
        c=base.portal.app.test_client();csrf=c.get('/api/bootstrap').json['csrf']
        result=c.post('/api/login',json={'email':'ciudadano@demo.pdi.cl','password':'Ciudadano2026!','next':'/nueva?tipo=viajes'},headers={'X-CSRF-Token':csrf})
        self.assertEqual(result.json['next'],'/nueva?tipo=viajes')
        self.assertEqual(citizen.patch('/api/citizen/profile',headers=h,json={'notification_email':'uno@example.test','confirm_email':'otro@example.test'}).status_code,400)
        self.assertEqual(citizen.patch('/api/citizen/profile',headers=h,json={}).status_code,400)
        self.assertEqual(citizen.patch('/api/citizen/profile',json={'phone':'+56 9 1234 5678'}).status_code,403)
        saved=citizen.patch('/api/citizen/profile',headers=h,json={'notification_email':'avisos@example.test','confirm_email':'avisos@example.test','phone':'+56 9 1234 5678'})
        self.assertEqual(saved.status_code,200);self.assertFalse(saved.json['external_channels_available'])
        self.assertEqual(citizen.get('/api/citizen/profile').json['profile']['profile_complete'],1)
        fresh=base.portal.app.test_client();csrf=fresh.get('/api/bootstrap').json['csrf']
        result=fresh.post('/api/login',json={'email':'ciudadano@demo.pdi.cl','password':'Ciudadano2026!','next':'https://evil.test'},headers={'X-CSRF-Token':csrf})
        self.assertEqual(result.json['next'],'/inicio')
        staff,sh=self.login('funcionario@demo.pdi.cl','Funcionario2026!')
        self.assertEqual(staff.get('/api/citizen/profile').status_code,403)
        with base.portal.app.test_request_context():
            base.portal.db().execute('UPDATE users SET notification_email=?,phone=?,profile_complete=? WHERE id=1',(previous['notification_email'],previous['phone'],previous['profile_complete']));base.portal.db().commit()

    def test_federated_roundtrip_identity_and_replay(self):
        env={'CU_ENV':'sandbox','CU_CLIENT_ID':'test-client','CU_CLIENT_SECRET':'test-secret','CU_REDIRECT_URI':'https://portal.example.test/auth/claveunica/callback','CU_LOGOUT_URI':'https://portal.example.test/login'}
        info={'RolUnico':{'numero':44444444,'DV':'4'},'name':{'nombres':['Persona'],'apellidos':['Ensayo']}}
        with patch.dict(os.environ,env),patch.dict(base.portal.app.config,SESSION_COOKIE_SECURE=True):
            c=base.portal.app.test_client();start=c.get('/auth/claveunica/start?next=/nueva?tipo=viajes',base_url='https://portal.example.test')
            self.assertEqual(start.status_code,302);query=parse_qs(urlsplit(start.location).query)
            self.assertEqual(query['scope'],['openid run name']);self.assertNotIn('test-secret',start.location)
            state=query['state'][0]
            with patch.object(access,'json_post',side_effect=[{'access_token':'not-a-real-token','token_type':'Bearer'},info]) as provider:
                response=c.get('/auth/claveunica/callback?code=unused&state='+state,base_url='https://portal.example.test')
                self.assertEqual(response.status_code,302);self.assertEqual('/nueva?tipo=viajes',response.location)
                self.assertEqual(provider.call_count,2)
            user=c.get('/api/bootstrap',base_url='https://portal.example.test').json['user']
            self.assertEqual(user['role'],'citizen');self.assertEqual(user['name'],'Persona Ensayo')
            with patch.object(access,'json_post') as provider:
                self.assertEqual(c.get('/auth/claveunica/callback?code=unused&state='+state,base_url='https://portal.example.test').status_code,400)
                provider.assert_not_called()
            csrf=c.get('/api/bootstrap',base_url='https://portal.example.test').json['csrf']
            logout=c.post('/api/logout',base_url='https://portal.example.test',headers={'X-CSRF-Token':csrf})
            self.assertTrue(logout.json['redirect'].startswith(access.LOGOUT+'?redirect='))
            # A later login reuses the same identity, without duplicates.
            start=c.get('/auth/claveunica/start',base_url='https://portal.example.test');state=parse_qs(urlsplit(start.location).query)['state'][0]
            with patch.object(access,'json_post',side_effect=[{'access_token':'test'},info]):
                self.assertEqual(c.get('/auth/claveunica/callback?code=again&state='+state,base_url='https://portal.example.test').status_code,302)
            self.assertEqual(c.get('/api/bootstrap',base_url='https://portal.example.test').json['user']['id'],user['id'])
            with base.portal.app.test_request_context():
                base.portal.db().execute('DELETE FROM federated_identities WHERE user_id=?',(user['id'],));base.portal.db().execute('DELETE FROM users WHERE id=?',(user['id'],));base.portal.db().commit()

    def test_state_expiry_cancel_and_provider_failure(self):
        env={'CU_ENV':'qa','CU_CLIENT_ID':'test','CU_CLIENT_SECRET':'test','CU_REDIRECT_URI':'https://portal.example.test/callback','CU_LOGOUT_URI':'https://portal.example.test/login'}
        with patch.dict(os.environ,env),patch.dict(base.portal.app.config,SESSION_COOKIE_SECURE=True):
            for case in ('mismatch','expired','cancel','provider'):
                c=base.portal.app.test_client();start=c.get('/auth/claveunica/start',base_url='https://portal.example.test');state=parse_qs(urlsplit(start.location).query)['state'][0]
                if case=='expired':
                    with c.session_transaction(base_url='https://portal.example.test') as s:s['cu_attempt']={**s['cu_attempt'],'created':time.time()-301}
                query='?code=test&state='+('wrong' if case=='mismatch' else state)+('&error=access_denied' if case=='cancel' else '')
                with patch.object(access,'json_post',side_effect=access.ProviderError()) as provider:
                    response=c.get('/auth/claveunica/callback'+query,base_url='https://portal.example.test')
                    self.assertEqual(response.status_code,302 if case=='cancel' else 502 if case=='provider' else 400)
                    if case!='provider':provider.assert_not_called()

    def test_simulated_profile_full_journey(self):
        """Omitir, reingresar, corregir y guardar no pierde el trámite ni duplica identidad."""
        with patch.dict(os.environ,{'CU_DEMO_ENABLED':'1','CU_ENV':'disabled'}):
            c=base.portal.app.test_client()
            destination='/nueva?tipo=viajes'
            def enter():
                csrf=c.get('/api/bootstrap').json['csrf']
                result=c.post('/api/auth/claveunica/demo',json={'run':'DEMO-CU-001','password':'AnaDemo2026!','next':destination},headers={'X-CSRF-Token':csrf})
                self.assertEqual(result.status_code,200)
                return result.json,{'X-CSRF-Token':result.json['csrf']}
            first,h=enter();uid=first['user']['id']
            try:
                self.assertEqual(first['next'],'/nueva?tipo=viajes')
                self.assertEqual(c.get('/api/citizen/profile').json['profile']['profile_complete'],0)
                # Continuar sin guardar permite navegar y mantiene el perfil pendiente.
                self.assertEqual(c.get('/api/requests').status_code,200)
                self.assertEqual(c.post('/api/logout',json={},headers=h).status_code,200)
                self.assertEqual(c.get('/api/citizen/profile').status_code,401)
                second,h=enter()
                self.assertEqual(second['user']['id'],uid)
                self.assertEqual(second['next'],first['next'])
                invalid=c.patch('/api/citizen/profile',json={'notification_email':'uno@example.test','confirm_email':'otro@example.test'},headers=h)
                self.assertEqual(invalid.status_code,400)
                self.assertEqual(c.get('/api/citizen/profile').json['profile']['profile_complete'],0)
                saved=c.patch('/api/citizen/profile',json={'notification_email':'demo@example.test','confirm_email':'demo@example.test','phone':'+56 9 1234 5678'},headers=h)
                self.assertEqual(saved.status_code,200)
                self.assertFalse(saved.json['external_channels_available'])
                c.post('/api/logout',json={},headers=h)
                third,h=enter()
                self.assertEqual(third['user']['id'],uid)
                self.assertEqual(third['next'],destination)
                profile=c.get('/api/citizen/profile').json['profile']
                self.assertEqual(profile['notification_email'],'demo@example.test')
                self.assertEqual(profile['phone'],'+56 9 1234 5678')
                self.assertEqual(c.patch('/api/citizen/profile',json={'notification_email':'editado@example.test','confirm_email':'editado@example.test'},headers=h).status_code,200)
                c.post('/api/logout',json={},headers=h)
                fourth,h=enter()
                self.assertEqual(fourth['user']['id'],uid)
                self.assertEqual(c.get('/api/citizen/profile').json['profile']['notification_email'],'editado@example.test')
                with base.portal.app.test_request_context():
                    self.assertEqual(base.portal.one('SELECT COUNT(*) AS total FROM users WHERE email=?',('cu-simulada@demo.pdi.cl',))['total'],1)
            finally:
                with base.portal.app.test_request_context():
                    base.portal.db().execute('DELETE FROM users WHERE id=?',(uid,));base.portal.db().commit()

    def test_simulated_identity_and_logout(self):
        with patch.dict(os.environ,{'CU_DEMO_ENABLED':'1','CU_ENV':'disabled'}):
            c=base.portal.app.test_client();csrf=c.get('/api/bootstrap').json['csrf']
            self.assertTrue(c.get('/api/auth/claveunica/status').json['demo_available'])
            self.assertEqual(c.post('/api/auth/claveunica/demo',json={'run':'DEMO-CU-001','password':'AnaDemo2026!'}).status_code,403)
            r=c.post('/api/auth/claveunica/demo',json={'run':'DEMO-CU-001','password':'AnaDemo2026!','next':'/nueva?tipo=viajes','role':'admin','name':'Impostor'},headers={'X-CSRF-Token':csrf})
            self.assertEqual(r.status_code,200);self.assertTrue(r.json['simulated']);self.assertEqual(r.json['user']['role'],'citizen');self.assertEqual(r.json['user']['name'],'Ana Ciudadana Demo');self.assertEqual('/nueva?tipo=viajes',r.json['next'])
            uid=r.json['user']['id'];csrf=r.json['csrf']
            self.assertEqual(c.post('/api/auth/claveunica/demo',json={'run':'DEMO-CU-001','password':'AnaDemo2026!'},headers={'X-CSRF-Token':csrf}).status_code,409)
            out=c.post('/api/logout',json={},headers={'X-CSRF-Token':csrf});self.assertFalse(out.json.get('redirect'))
            with patch.dict(os.environ,{'CU_ENV':'production'}):
                self.assertFalse(c.get('/api/auth/claveunica/status').json['demo_available'])
                csrf=c.get('/api/bootstrap').json['csrf']
                self.assertEqual(c.post('/api/auth/claveunica/demo',json={'run':'DEMO-CU-001','password':'AnaDemo2026!'},headers={'X-CSRF-Token':csrf}).status_code,404)
            with base.portal.app.test_request_context():
                base.portal.db().execute('DELETE FROM users WHERE id=?',(uid,));base.portal.db().commit()

    def test_demo_requires_credentials_and_supports_registered_citizen_run(self):
        with patch.dict(os.environ,{'CU_DEMO_ENABLED':'1','CU_ENV':'disabled'}):
            c=base.portal.app.test_client();csrf=c.get('/api/bootstrap').json['csrf'];h={'X-CSRF-Token':csrf}
            self.assertEqual(c.post('/api/auth/claveunica/demo',json={},headers=h).status_code,400)
            self.assertEqual(c.post('/api/auth/claveunica/demo',json={'run':'DEMO-CU-001','password':'incorrecta'},headers=h).status_code,401)
            self.assertIsNone(c.get('/api/bootstrap').json['user'])
            with base.portal.app.test_request_context():run=base.portal.one('SELECT demo_run FROM users WHERE id=1')['demo_run']
            login=c.post('/api/auth/claveunica/demo',json={'run':run,'password':'Ciudadano2026!','next':'/nueva?tipo=vigencia-rm'},headers=h)
            self.assertEqual(login.status_code,200);self.assertEqual(login.json['user']['id'],1);self.assertEqual(login.json['next'],'/nueva?tipo=vigencia-rm')

    def test_demo_cannot_login_staff_or_admin_even_with_their_password(self):
        with patch.dict(os.environ,{'CU_DEMO_ENABLED':'1','CU_ENV':'disabled'}):
            c=base.portal.app.test_client();h={'X-CSRF-Token':c.get('/api/bootstrap').json['csrf']}
            with base.portal.app.test_request_context():run=base.portal.one("SELECT demo_run FROM users WHERE email='admin@demo.pdi.cl'")['demo_run']
            result=c.post('/api/auth/claveunica/demo',json={'run':run,'password':'Admin2026!','role':'citizen'},headers=h)
            self.assertEqual(result.status_code,401);self.assertIsNone(c.get('/api/bootstrap').json['user'])

    def test_new_demo_account_takes_name_from_migration_registry(self):
        import json
        with patch.dict(os.environ,{'CU_DEMO_ENABLED':'1','CU_ENV':'disabled'}):
            with base.portal.app.test_request_context():
                base.portal.db().execute('INSERT INTO migration_registry(resolution_key,internal_id,payload,created) VALUES(?,?,?,?)',('REGNOMBRE1','',json.dumps({'personal_id':'15.111.222-3','holder_name':'Rosa Registro Nombre'}),'x'));base.portal.db().commit()
            c=base.portal.app.test_client();csrf=c.get('/api/bootstrap').json['csrf']
            r=c.post('/api/auth/claveunica/demo',json={'run':'15.111.222-3','password':'RosaDemo2026!'},headers={'X-CSRF-Token':csrf})
            try:
                self.assertEqual(r.status_code,200,r.json);self.assertEqual(r.json['user']['name'],'Rosa Registro Nombre')
            finally:
                with base.portal.app.test_request_context():
                    db=base.portal.db();db.execute("DELETE FROM migration_registry WHERE resolution_key='REGNOMBRE1'")
                    for t in ('notifications','institutional'):db.execute(f"DELETE FROM {t} WHERE user_id IN (SELECT id FROM users WHERE demo_run='151112223')")
                    db.execute("DELETE FROM users WHERE demo_run='151112223'");db.commit()

    def test_new_demo_run_creates_once_and_requires_saved_password(self):
        with patch.dict(os.environ,{'CU_DEMO_ENABLED':'1','CU_ENV':'disabled'}):
            c=base.portal.app.test_client();h={'X-CSRF-Token':c.get('/api/bootstrap').json['csrf']}
            payload={'run':'98.765.432-1','password':'NuevaDemo2026!','next':'/nueva?tipo=viajes'}
            result=c.post('/api/auth/claveunica/demo',json=payload,headers=h)
            self.assertEqual(result.status_code,200);uid=result.json['user']['id']
            self.assertEqual(result.json['user']['role'],'citizen')
            c.post('/api/logout',json={},headers={'X-CSRF-Token':result.json['csrf']})
            h={'X-CSRF-Token':c.get('/api/bootstrap').json['csrf']}
            self.assertEqual(c.post('/api/auth/claveunica/demo',json={**payload,'password':'Distinta2026!'},headers=h).status_code,401)
            again=c.post('/api/auth/claveunica/demo',json=payload,headers=h)
            self.assertEqual(again.json['user']['id'],uid)
            with base.portal.app.test_request_context():
                base.portal.db().execute('DELETE FROM users WHERE id=?',(uid,));base.portal.db().commit()

    def test_email_registration_keeps_passport_and_checks_confirmation(self):
        c=base.portal.app.test_client();h={'X-CSRF-Token':c.get('/api/bootstrap').json['csrf']}
        payload={'identity_type':'passport','document':'TESTPASS123','name':'Persona de prueba','email':'passport-access@example.test','password':'NuevaDemo2026!','confirm_password':'OtraDemo2026!'}
        self.assertEqual(c.post('/api/register',json=payload,headers=h).status_code,400)
        payload['confirm_password']=payload['password']
        self.assertEqual(c.post('/api/register',json=payload,headers=h).status_code,201)
        self.assertEqual(c.post('/api/register',json={**payload,'email':'other-passport@example.test'},headers=h).status_code,409)
        result=c.post('/api/login',json={'email':payload['email'],'password':payload['password']},headers=h)
        self.assertEqual(result.status_code,200);self.assertEqual(result.json['user']['document'],'TESTPASS123')
        with base.portal.app.test_request_context():
            uid=result.json['user']['id'];base.portal.db().execute('DELETE FROM institutional WHERE user_id=?',(uid,));base.portal.db().execute('DELETE FROM users WHERE id=?',(uid,));base.portal.db().commit()

    def test_form_updates_person_and_simulators_and_hides_internal_demo_email(self):
        with patch.dict(os.environ,{'CU_DEMO_ENABLED':'1','CU_ENV':'disabled'}):
            c=base.portal.app.test_client();h={'X-CSRF-Token':c.get('/api/bootstrap').json['csrf']}
            login=c.post('/api/auth/claveunica/demo',json={'run':'26.400.123-4','password':'NuevaDemo2026!'},headers=h)
            self.assertEqual(login.status_code,200);uid=login.json['user']['id'];h={'X-CSRF-Token':login.json['csrf']}
            staff,hs=self.login('funcionario@demo.pdi.cl','Funcionario2026!')
            try:
                self.assertEqual(staff.get(f'/api/people/{uid}').json['person']['email'],'')
                self.assertEqual(c.patch('/api/citizen/profile',json={'notification_email':'paolo@example.test','confirm_email':'paolo@example.test','phone':'+56912345678'},headers=h).status_code,200)
                req=c.post('/api/requests',json={'type_id':'viajes','description':'Solicitud de viaje para probar actualización de ficha.','details':{'Nombres':'Paolo','Apellidos':'Sarri','Nacionalidad':'Italia','Fecha de nacimiento':'1995-05-10','Domicilio':'Av. Apoquindo 4500','Documento de identidad':'Pasaporte YA1234567','Tipo de residencia':'Temporaria','Fecha de ingreso al país':'2022-03-01','Comuna':'Las Condes','Viajes desde':'01/01/2024','Viajes hasta':'2026-01-01','Institución donde se presentará':'Trámites particulares'}},headers=h)
                self.assertEqual(req.status_code,201)
                person=staff.get(f'/api/people/{uid}').json['person']
                self.assertEqual(person['name'],'Paolo Sarri')
                self.assertEqual(person['email'],'paolo@example.test')
                self.assertEqual(person['phone'],'+56912345678')
                self.assertEqual(person['nationality'],'Italia')
                self.assertEqual(person['address'],'Av. Apoquindo 4500')
                extra=staff.get(f'/api/people/{uid}/reception').json['extra']
                self.assertEqual(extra['birth_info'],'1995-05-10')
                self.assertEqual(extra['birthplace'],'Roma, Italia')
                gepol=staff.post('/api/simulators/gepol/query',json={'run':'26400123-4'},headers=hs)
                self.assertEqual(gepol.status_code,200);item=gepol.json['items'][0]
                self.assertEqual(item['name'],'Paolo Sarri');self.assertEqual(item['nationality'],'Italia')
                self.assertEqual(item['birth_info'],'1995-05-10');self.assertEqual(item['birthplace'],'Roma, Italia')
                self.assertTrue(item['entry_date']);self.assertTrue(item['border']);self.assertTrue(item['criminal_status'])
                civil=staff.post('/api/simulators/registro-civil/query',json={'run':'26400123-4'},headers=hs)
                self.assertEqual(civil.status_code,200);self.assertEqual(civil.json['items'][0]['name'],'Paolo Sarri')
                upd=staff.patch(f'/api/people/{uid}/contact',json={'notification_email':'nuevo@example.test','phone':'+56987654321'},headers=hs)
                self.assertEqual(upd.status_code,200)
                self.assertEqual(c.patch(f'/api/people/{uid}/contact',json={'notification_email':'hack@example.test'},headers=h).status_code,403)
                self.assertEqual(staff.get(f'/api/people/{uid}').json['person']['email'],'nuevo@example.test')
                pres=staff.post(f'/api/people/{uid}/requests',json={'type_id':'vigencia-rm','description':'Atención presencial RM.'},headers=hs)
                self.assertEqual(pres.status_code,201)
                self.assertEqual(staff.get(f'/api/requests/{pres.json["id"]}').json['request']['display_status'],'Faltan documentos')
                from datetime import date,timedelta
                future=str(date.today()+timedelta(days=3))
                with base.portal.app.test_request_context():
                    base.portal.db().execute('INSERT INTO appointments(request_id,user_id,date,time,office,status,code,reason,booking_source) VALUES(?,?,?,?,?,?,?,?,?)',(pres.json['id'],uid,future,'10:00','Oficina','Confirmada','CITA-888777','Test','vigencia-staff'));base.portal.db().commit()
                kiosk=base.portal.app.test_client();hk={'X-CSRF-Token':kiosk.get('/api/bootstrap').json['csrf']}
                self.assertEqual(kiosk.post('/api/reception/identify',json={'identifier':'CITA-888777'},headers=hk).status_code,200)
            finally:
                with base.portal.app.test_request_context():
                    rids=[r['id'] for r in base.portal.rows('SELECT id FROM requests WHERE user_id=?',(uid,))]
                    for rid in rids:
                        base.portal.db().execute('DELETE FROM appointments WHERE request_id=?',(rid,))
                        for table in ('events','documents','requests'):
                            base.portal.db().execute('DELETE FROM '+table+' WHERE '+('id' if table=='requests' else 'request_id')+'=?',(rid,))
                    base.portal.db().execute('DELETE FROM institutional WHERE user_id=?',(uid,))
                    base.portal.db().execute('DELETE FROM notifications WHERE user_id=?',(uid,))
                    base.portal.db().execute('DELETE FROM users WHERE id=?',(uid,))
                    base.portal.db().commit()
