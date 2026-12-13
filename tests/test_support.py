import os
import unittest
from unittest.mock import patch
import test_portal as base
import support

class SupportTests(unittest.TestCase):
    login=base.PortalTests.login
    def test_question_reply_and_isolation(self):
        citizen,h=self.login();admin,ah=self.login('admin@demo.pdi.cl','Admin2026!');staff,sh=self.login('funcionario@demo.pdi.cl','Funcionario2026!')
        payload={'subject':'Consulta de requisitos','question':'¿Qué antecedente debo presentar para mi solicitud de prueba?'}
        self.assertEqual(citizen.post('/api/support/questions',json=payload).status_code,403)
        self.assertEqual(staff.get('/api/support/questions').status_code,403)
        self.assertEqual(admin.post('/api/support/questions',json=payload,headers=ah).status_code,403)
        with patch.object(support,'mail_configured',return_value=False),patch.object(support,'send_alert') as mail:
            r=citizen.post('/api/support/questions',json=payload,headers=h);self.assertEqual(r.status_code,201);self.assertEqual(r.json['email_status'],'pending');mail.assert_not_called()
        ticket=r.json['id']
        self.assertEqual(citizen.post('/api/support/questions',json=payload,headers=h).status_code,429)
        self.assertEqual(citizen.patch('/api/support/questions/'+str(ticket),json={'reply':'No autorizado'},headers=h).status_code,403)
        other=base.portal.app.test_client()
        with other.session_transaction() as s:s['uid']=5
        self.assertFalse(any(q['id']==ticket for q in other.get('/api/support/questions').json['items']))
        inbox=admin.get('/api/support/questions').json['items'];self.assertTrue(any(q['id']==ticket for q in inbox))
        self.assertTrue(any(n['target']=='/administracion#consultas-ayuda' for n in admin.get('/api/notifications').json['items']))
        r=admin.patch('/api/support/questions/'+str(ticket),json={'reply':'Revisa el requisito Documento de identidad en tu expediente.'},headers=ah);self.assertEqual(r.status_code,200)
        self.assertEqual(admin.patch('/api/support/questions/'+str(ticket),json={'reply':'Otra respuesta'},headers=ah).status_code,409)
        self.assertIn('Documento de identidad',next(q for q in citizen.get('/api/support/questions').json['items'] if q['id']==ticket)['reply'])
        self.assertTrue(any(n['target']=='/ayuda#mis-preguntas' for n in citizen.get('/api/notifications').json['items']))

    def test_email_failure_and_explicit_retry(self):
        citizen,h=self.login();admin,ah=self.login('admin@demo.pdi.cl','Admin2026!')
        with patch.object(support,'mail_configured',return_value=True),patch.object(support,'send_alert',side_effect=OSError('smtp secret')):
            r=citizen.post('/api/support/questions',json={'subject':'Problema con una cita','question':'No encuentro cómo ver la cita que aparece en mi expediente.'},headers=h)
        self.assertEqual(r.status_code,201);self.assertEqual(r.json['email_status'],'failed');self.assertNotIn('secret',str(r.json));ticket=r.json['id']
        with patch.object(support,'mail_configured',return_value=True),patch.object(support,'send_alert') as send:
            self.assertEqual(admin.post(f'/api/support/questions/{ticket}/email',json={},headers=ah).json['email_status'],'sent')
            admin.post(f'/api/support/questions/{ticket}/email',json={},headers=ah);send.assert_called_once_with(ticket)

    def test_validation_and_anonymous(self):
        c=base.portal.app.test_client();self.assertEqual(c.get('/api/support/questions').status_code,401)
        citizen,h=self.login()
        for payload in ([],{}, {'subject':'x','question':'corta'}, {'subject':'a'*121,'question':'p'*50}):
            self.assertEqual(citizen.post('/api/support/questions',json=payload,headers=h).status_code,400)
