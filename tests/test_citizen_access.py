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
        self.assertEqual(result.json['next'],'/completar-perfil?next=%2Fnueva%3Ftipo%3Dviajes')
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
                self.assertEqual(response.status_code,302);self.assertIn('/completar-perfil',response.location)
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
                result=c.post('/api/auth/claveunica/demo',json={'next':destination},headers={'X-CSRF-Token':csrf})
                self.assertEqual(result.status_code,200)
                return result.json,{'X-CSRF-Token':result.json['csrf']}
            first,h=enter();uid=first['user']['id']
            try:
                self.assertEqual(first['next'],'/completar-perfil?next=%2Fnueva%3Ftipo%3Dviajes')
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
            self.assertEqual(c.post('/api/auth/claveunica/demo',json={}).status_code,403)
            r=c.post('/api/auth/claveunica/demo',json={'next':'/nueva?tipo=viajes','role':'admin','name':'Impostor'},headers={'X-CSRF-Token':csrf})
            self.assertEqual(r.status_code,200);self.assertTrue(r.json['simulated']);self.assertEqual(r.json['user']['role'],'citizen');self.assertEqual(r.json['user']['name'],'Ana Ciudadana Demo');self.assertIn('/completar-perfil',r.json['next'])
            uid=r.json['user']['id'];csrf=r.json['csrf']
            self.assertEqual(c.post('/api/auth/claveunica/demo',json={},headers={'X-CSRF-Token':csrf}).status_code,409)
            out=c.post('/api/logout',json={},headers={'X-CSRF-Token':csrf});self.assertFalse(out.json.get('redirect'))
            with patch.dict(os.environ,{'CU_ENV':'production'}):
                self.assertFalse(c.get('/api/auth/claveunica/status').json['demo_available'])
                csrf=c.get('/api/bootstrap').json['csrf']
                self.assertEqual(c.post('/api/auth/claveunica/demo',json={},headers={'X-CSRF-Token':csrf}).status_code,404)
            with base.portal.app.test_request_context():
                base.portal.db().execute('DELETE FROM users WHERE id=?',(uid,));base.portal.db().commit()
