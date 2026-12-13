import os
import unittest
from unittest.mock import patch
import test_portal as base
import citizen_assistant as chat

class CitizenAssistantTests(unittest.TestCase):
    login=base.PortalTests.login
    def test_access_csrf_and_unconfigured(self):
        c=base.portal.app.test_client()
        csrf=c.get('/api/bootstrap').json['csrf']
        self.assertEqual(c.post('/api/citizen/assistant',json={'message':'hola'},headers={'X-CSRF-Token':csrf}).status_code,401)
        for email,password in [('funcionario@demo.pdi.cl','Funcionario2026!'),('admin@demo.pdi.cl','Admin2026!')]:
            c,h=self.login(email,password)
            self.assertEqual(c.post('/api/citizen/assistant',json={'message':'hola'},headers=h).status_code,403)
        c,h=self.login()
        self.assertEqual(c.post('/api/citizen/assistant',json={'message':'hola'}).status_code,403)
        with patch.object(chat,'configured',return_value=False):self.assertEqual(c.post('/api/citizen/assistant',json={'message':'hola'},headers=h).json['mode'],'guided')
    def test_canonical_requirements_and_navigation(self):
        c,h=self.login()
        with patch.dict(os.environ,{'CITIZEN_ASSISTANT_PROVIDER':'azure'}),patch.object(chat,'configured',return_value=True),patch.object(chat,'choose',return_value={'action':'procedure','id':'viajes','answer':'inventado','url':'https://evil.test'}) as model:
            r=c.post('/api/citizen/assistant',json={'message':'Necesito acreditar mis viajes'},headers=h)
        self.assertEqual(r.status_code,200);self.assertEqual(r.json['links'][0]['path'],'/nueva?tipo=viajes')
        self.assertIn('Documento de identidad',r.json['answer']);self.assertNotIn('inventado',r.json['answer']);self.assertNotIn('evil.test',str(r.json))
        self.assertNotIn('RUN',str(model.call_args))
    def test_refusal_clarification_and_bad_model_output(self):
        for selection in [{'action':'refuse'},{'action':'topic','id':'administracion'},{'action':'procedure','id':'visa-inventada'},{'answer':'2+2=4'},None]:
            r=chat.answer(selection,base.portal.CATALOG);self.assertEqual(r['answer'],chat.KNOWLEDGE['refusal']);self.assertFalse(r['links'])
        self.assertIn('tu hijo',chat.answer({'action':'clarify','id':'child'},base.portal.CATALOG)['answer'])
        self.assertIn('no se tramitan',chat.answer({'action':'topic','id':'migraciones'},base.portal.CATALOG)['answer'])
    def test_no_personal_data_and_limits(self):
        c,h=self.login()
        with patch.object(chat,'choose') as model:
            r=c.post('/api/citizen/assistant',json={'message':'Mi RUN es 12.345.678-9'},headers=h)
            self.assertEqual(r.status_code,200);model.assert_not_called()
        self.assertEqual(c.post('/api/citizen/assistant',json={'message':'x'*1201},headers=h).status_code,400)
        with patch.dict(os.environ,{'CITIZEN_ASSISTANT_PROVIDER':'azure'}),patch.object(chat,'configured',return_value=True),patch.object(chat,'choose',side_effect=ValueError('secret')):
            r=c.post('/api/citizen/assistant',json={'message':'quiero una cita'},headers=h)
            self.assertEqual(r.status_code,200);self.assertEqual(r.json['mode'],'guided-fallback');self.assertEqual(r.json['links'][0]['path'],'/citas');self.assertNotIn('secret',str(r.json))
        with c.session_transaction() as s:s['assistant_times']=[chat.time.time()]*6
        self.assertEqual(c.post('/api/citizen/assistant',json={'message':'quiero una cita'},headers=h).status_code,429)

    def test_guided_without_network(self):
        c,h=self.login()
        with patch.dict(os.environ,{'CITIZEN_ASSISTANT_PROVIDER':'rules'}),patch.object(chat,'choose') as model:
            cases=[('quiero sacar un certificado de viajes donde lo hago y que tengo que llevar','/nueva?tipo=viajes'),('quiero un tramite para mi hijo',None),('resuelve 2+2','/ayuda'),('quiero una visa nueva','https://serviciomigraciones.cl/'),('quiero vigencia de residencia',None),('RM','/nueva?tipo=vigencia-rm')]
            for message,path in cases:
                r=c.post('/api/citizen/assistant',json={'message':message},headers=h)
                self.assertEqual(r.status_code,200)
                self.assertEqual(r.json['links'][0]['path'] if r.json['links'] else None,path)
            model.assert_not_called()
