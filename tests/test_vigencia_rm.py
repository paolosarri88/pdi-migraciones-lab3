"""Autorización humana, identidad, versiones y reserva atómica de citaciones."""
import base64
import json
import unittest
from datetime import datetime,timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo
import test_portal as base
import vigencia_rm as module

class VigenciaTests(unittest.TestCase):
    login=base.PortalTests.login

    def setUp(self):
        self.c=base.portal.app.test_client();csrf=self.c.get('/api/bootstrap').json['csrf']
        r=self.c.post('/api/auth/claveunica/demo',json={'run':'DEMO-CU-001','password':'AnaDemo2026!'},headers={'X-CSRF-Token':csrf})
        self.assertEqual(r.status_code,200);self.h={'X-CSRF-Token':r.json['csrf']};self.uid=r.json['user']['id']
        self.staff,self.hs=self.login('funcionario@demo.pdi.cl','Funcionario2026!')
        self.details=dict(zip(module.FIELDS,['Trámites particulares','Ana','Ciudadana Demo','De demostración','1990-01-01','Calle de Ejemplo 123','Santiago','Empresa de Ejemplo']))
        r=self.c.post('/api/requests',json={'type_id':'vigencia-rm','description':'Verificación de vigencia para trámites particulares.','details':self.details,'truth_declaration':True,'delay_acknowledgement':True},headers=self.h)
        self.assertEqual(r.status_code,201);self.rid=r.json['id'];self.extra=[]

    def tearDown(self):
        with base.portal.app.test_request_context():
            for rid in [self.rid]+self.extra:
                aids=[a['id'] for a in base.portal.rows('SELECT id FROM appointments WHERE request_id=?',(rid,))]
                for aid in aids:
                    base.portal.db().execute('DELETE FROM citation_mail WHERE appointment_id=?',(aid,));base.portal.db().execute('DELETE FROM appointment_changes WHERE appointment_id=?',(aid,))
                for table in ('action_history','vigencia_actions','extra_requirements','events','documents','appointments'):
                    base.portal.db().execute('DELETE FROM '+table+' WHERE request_id=?',(rid,))
                base.portal.db().execute('DELETE FROM requests WHERE id=?',(rid,))
            base.portal.db().commit()

    def upload(self,kind,requirement):
        raw=self.c.get('/api/vigencia/demo-material/'+kind).data
        # Historical inconsistencies can still be incorporated by staff for regression checks.
        client,headers=(self.staff,self.hs) if kind=='inconsistente' else (self.c,self.h)
        r=client.post(f'/api/requests/{self.rid}/documents',json={'name':kind+'.pdf','requirement':requirement,'content':base64.b64encode(raw).decode(),'origin':'presencial','origin_note':'Antecedente histórico para comprobar discrepancias.'},headers=headers)
        self.assertEqual(r.status_code,201)

    def prepare(self,inconsistent=False):
        groups=self.c.get(f'/api/requests/{self.rid}').json['requirements']
        self.upload('anverso',groups[0]['name']);self.upload('reverso',groups[1]['name']);self.upload('inconsistente' if inconsistent else 'resolucion',groups[2]['name'])

    def assessment(self):return self.staff.get(f'/api/requests/{self.rid}/vigencia').json['assessment']

    def cite(self):
        self.prepare()
        day=self.staff.get('/api/vigencia/availability').json['days'][1]
        data={'date':day['date'],'time':day['slots'][0],'note':'Verificar los antecedentes presentados en el expediente.'}
        r=self.staff.post(f'/api/requests/{self.rid}/vigencia/citation',json=data,headers=self.hs)
        self.assertEqual(r.status_code,201);return r.json,data

    def test_validations_require_human_click_and_protect_generic_endpoint(self):
        self.prepare();a=self.assessment();self.assertTrue(a['ready'],a);self.assertFalse(a['uses_ai'])
        self.assertNotEqual(self.c.get(f'/api/requests/{self.rid}').json['request']['status'],'Resuelta')
        self.assertEqual(self.staff.patch(f'/api/requests/{self.rid}',json={'status':'Resuelta'},headers=self.hs).status_code,409)
        self.assertEqual(self.c.post(f'/api/requests/{self.rid}/vigencia/decision',json={'fingerprint':a['fingerprint']},headers=self.h).status_code,403)
        r=self.staff.post(f'/api/requests/{self.rid}/vigencia/decision',json={'fingerprint':a['fingerprint']},headers=self.hs);self.assertEqual(r.status_code,200,r.json)
        self.assertEqual(self.c.get(f'/api/requests/{self.rid}/certificate').mimetype,'application/pdf')
        self.assertEqual(self.staff.post(f'/api/requests/{self.rid}/vigencia/decision',json={'fingerprint':a['fingerprint']},headers=self.hs).status_code,409)

    def test_inconsistent_document_and_stale_fingerprint_block_emission(self):
        self.prepare();first=self.assessment();self.assertTrue(first['ready'])
        name=self.c.get(f'/api/requests/{self.rid}').json['requirements'][2]['name'];self.upload('inconsistente',name)
        changed=self.assessment();self.assertFalse(changed['ready']);self.assertNotEqual(first['fingerprint'],changed['fingerprint'])
        self.assertEqual(self.staff.post(f'/api/requests/{self.rid}/vigencia/decision',json={'fingerprint':first['fingerprint']},headers=self.hs).status_code,409)
        self.assertEqual(self.staff.post(f'/api/requests/{self.rid}/vigencia/decision',json={'fingerprint':changed['fingerprint']},headers=self.hs).status_code,409)

    def test_citation_reschedule_keeps_code_releases_old_slot_and_creates_one_mail(self):
        created,initial=self.cite();aid=created['id'];self.assertEqual(created['email_status'],'pending')
        info=self.c.get(f'/api/vigencia/appointments/{aid}').json;self.assertTrue(info['reprogrammable']);self.assertNotIn('mail',info)
        day=self.c.get('/api/vigencia/availability?appointment_id='+str(aid)).json['days'][2]
        data={'date':day['date'],'time':day['slots'][-1],'version':initial['date']+'T'+initial['time']}
        other,h=self.login();self.assertEqual(other.get(f'/api/vigencia/appointments/{aid}').status_code,404)
        self.assertEqual(other.post(f'/api/vigencia/appointments/{aid}/reschedule',json=data,headers=h).status_code,404)
        result=self.c.post(f'/api/vigencia/appointments/{aid}/reschedule',json=data,headers=self.h)
        self.assertEqual(result.status_code,200,result.json);self.assertEqual(result.json['code'],created['code'])
        self.assertEqual(self.c.post(f'/api/vigencia/appointments/{aid}/reschedule',json=data,headers=self.h).status_code,409)
        self.assertIn(initial['time'],self.staff.get('/api/vigencia/slots?date='+initial['date']).json['slots'])
        self.assertNotIn(data['time'],self.staff.get('/api/vigencia/slots?date='+data['date']).json['slots'])
        with base.portal.app.test_request_context():
            self.assertEqual(base.portal.one('SELECT COUNT(*) AS n FROM citation_mail WHERE appointment_id=?',(aid,))['n'],1)
            self.assertEqual(base.portal.one('SELECT COUNT(*) AS n FROM appointment_changes WHERE appointment_id=?',(aid,))['n'],1)

    def test_occupied_slot_and_bypass_bookings_rejected(self):
        created,data=self.cite()
        self.assertEqual(self.staff.post(f'/api/requests/{self.rid}/vigencia/citation',json=data,headers=self.hs).status_code,409)
        self.assertEqual(self.c.post('/api/appointments/book',json={'request_id':self.rid,**data},headers=self.h).status_code,409)
        with base.portal.app.test_request_context():
            cur=base.portal.db().execute('INSERT INTO requests(user_id,type_id,status,description,details,created,updated) VALUES(?,?,?,?,?,?,?)',(1,'vigencia-rm','Recibida','Segundo expediente de prueba','{}',base.portal.now(),base.portal.now()));rid=cur.lastrowid;self.extra.append(rid);base.portal.db().commit()
        self.assertEqual(self.staff.post(f'/api/requests/{rid}/vigencia/citation',json=data,headers=self.hs).status_code,409)

    def test_mail_retry_is_not_repeated_after_provider_accepts(self):
        created,data=self.cite();aid=created['id']
        with patch.object(module,'smtp_ready',return_value=True),patch.object(module,'send_citation',side_effect=OSError('not exposed')):
            r=self.staff.post(f'/api/vigencia/appointments/{aid}/email',json={},headers=self.hs);self.assertEqual(r.json['status'],'failed')
        with patch.object(module,'smtp_ready',return_value=True),patch.object(module,'send_citation') as send:
            self.assertEqual(self.staff.post(f'/api/vigencia/appointments/{aid}/email',json={},headers=self.hs).json['status'],'sent')
            self.assertEqual(self.staff.post(f'/api/vigencia/appointments/{aid}/email',json={},headers=self.hs).json['status'],'sent');self.assertEqual(send.call_count,1)

    def test_return_link_is_allowlisted_and_csrf_is_required(self):
        from citizen_access import safe_destination
        self.assertEqual(safe_destination('/reprogramar?cita=123'),'/reprogramar?cita=123')
        self.assertEqual(safe_destination('/reprogramar?cita=123&next=https://evil.test'),'/inicio')
        self.assertEqual(self.staff.post(f'/api/requests/{self.rid}/vigencia/citation',json={}).status_code,403)


    def test_manual_override_cannot_bypass_discrepancies(self):
        self.prepare(inconsistent=True);a=self.assessment();self.assertFalse(a['ready'])
        result=self.staff.post(f'/api/requests/{self.rid}/vigencia/decision',json={'fingerprint':a['fingerprint'],'manual_confirm':True,'manual_note':'Intento de omitir una discrepancia no resuelta.'},headers=self.hs)
        self.assertEqual(result.status_code,409)
        self.assertNotEqual(self.c.get(f'/api/requests/{self.rid}').json['request']['status'],'Resuelta')

    def test_three_separate_slots_and_missing_reverse(self):
        self.upload('anverso',module.DOCUMENTS[0])
        a=self.assessment();self.assertFalse(a['ready']);self.assertIsNone(a['comparison']['registry'])
        raw=self.c.get('/api/vigencia/demo-material/anverso').data
        payload={'name':'frente.pdf','requirement':module.DOCUMENTS[1],'content':base64.b64encode(raw).decode()}
        check=self.c.post('/api/vigencia/check-document',json=payload,headers=self.h)
        self.assertFalse(check.json['valid']);self.assertEqual(check.json['code'],'incomplete');self.assertIn('Visa',check.json['document']['missing'])
        result=self.c.post(f'/api/requests/{self.rid}/documents',json=payload,headers=self.h)
        self.assertEqual(result.status_code,422)
        self.assertEqual(len(self.c.get(f'/api/requests/{self.rid}').json['documents']),1)
        self.upload('reverso',module.DOCUMENTS[1]);self.upload('resolucion',module.DOCUMENTS[2])
        self.assertTrue(self.assessment()['ready'])

    def test_new_request_requires_truth_declaration(self):
        result=self.c.post('/api/requests',json={'type_id':'vigencia-rm','description':'Solicitud de vigencia de prueba.','details':self.details},headers=self.h)
        self.assertEqual(result.status_code,400)
        self.assertIn('veracidad',result.json['error'])

    def test_misplaced_identity_is_rejected_before_storage(self):
        self.upload('anverso',module.DOCUMENTS[0])
        raw=self.c.get('/api/vigencia/demo-material/cedula').data
        result=self.c.post(f'/api/requests/{self.rid}/documents',json={'name':'incorrecto.pdf','requirement':module.DOCUMENTS[2],'content':base64.b64encode(raw).decode()},headers=self.h)
        self.assertEqual(result.status_code,422)
        self.assertEqual(result.json['code'],'wrong_document')
        self.assertEqual(len(self.c.get(f'/api/requests/{self.rid}').json['documents']),1)
        a=self.assessment();self.assertIsNone(a['comparison']['registry']);self.assertFalse(a['comparison']['lookup']['queried'])
        with base.portal.app.test_request_context():
            saved=base.portal.one('SELECT payload,content_hash FROM document_extractions WHERE document_id=?',(a['comparison']['documents'][0]['id'],))
            self.assertTrue(json.loads(saved['payload'])['front']);self.assertEqual(len(saved['content_hash']),64)

    def test_registry_is_not_disclosed_without_valid_resolution_reference(self):
        self.upload('anverso',module.DOCUMENTS[0]);self.upload('reverso',module.DOCUMENTS[1])
        a=self.assessment();self.assertIsNone(a['comparison']['registry']);self.assertFalse(a['comparison']['lookup']['queried'])

    def test_rejection_clears_active_extraction_and_does_not_query_rejected_resolution(self):
        self.prepare();a=self.assessment();doc=next(d for d in a['comparison']['documents'] if d['expected']=='residence')
        result=self.staff.patch('/api/documents/'+str(doc['id'])+'/review',json={'status':'Rechazado','note':'Adjunta una resolución completa y legible para continuar.'},headers=self.hs)
        self.assertEqual(result.status_code,200,result.json)
        a=self.assessment();rejected=next(d for d in a['comparison']['documents'] if d['id']==doc['id'])
        self.assertTrue(rejected['rejected']);self.assertEqual(rejected['fields'],{});self.assertEqual(rejected['status'],'Rechazado');self.assertEqual(rejected['text'],'')
        self.assertIsNone(a['comparison']['registry']);self.assertFalse(a['comparison']['lookup']['queried'])
        with base.portal.app.test_request_context():
            self.assertIsNone(base.portal.one('SELECT id FROM document_extractions WHERE document_id=?',(doc['id'],)))
            self.assertIsNotNone(base.portal.one('SELECT id FROM documents WHERE id=?',(doc['id'],)))

    def test_unknown_reference_does_not_fall_back_to_ana_identity(self):
        self.prepare()
        raw=base.portal.simple_pdf('RESOLUCION EXENTA - DEMOSTRACION',['Nombre: Ana Ciudadana Demo','RUN: DEMO-CU-001','OTORGA RESIDENCIA DEFINITIVA','DEMO-RM-2099-999'])
        self.c.post(f'/api/requests/{self.rid}/documents',json={'name':'resolucion.pdf','requirement':'Antecedente de residencia','content':base64.b64encode(raw).decode()},headers=self.h)
        a=self.assessment();self.assertTrue(a['comparison']['lookup']['queried']);self.assertFalse(a['comparison']['lookup']['matched']);self.assertIsNone(a['comparison']['registry'])

    def test_final_rejection_requires_reason_two_confirmations_and_closes(self):
        url=f'/api/requests/{self.rid}/vigencia/rejection'
        self.assertEqual(self.c.post(url,json={'stage':'prepare','reason':'Motivo suficientemente detallado.'},headers=self.h).status_code,403)
        self.assertEqual(self.staff.post(url,json={'stage':'confirm','confirm':True},headers=self.hs).status_code,409)
        self.assertEqual(self.staff.post(url,json={'stage':'prepare','reason':'Corto'},headers=self.hs).status_code,400)
        reason='Los antecedentes no permiten otorgar el certificado solicitado.'
        ready=self.staff.post(url,json={'stage':'prepare','reason':reason},headers=self.hs)
        self.assertEqual(ready.status_code,200)
        data={'stage':'confirm','token':ready.json['token'],'folio':'incorrecto','confirm':True}
        self.assertEqual(self.staff.post(url,json=data,headers=self.hs).status_code,409)
        data['folio']=ready.json['folio']
        self.assertEqual(self.staff.post(url,json=data,headers=self.hs).status_code,200)
        request=self.c.get(f'/api/requests/{self.rid}').json
        self.assertEqual(request['request']['status'],'Rechazada')
        self.assertTrue(any(e['status']=='Solicitud rechazada' and reason in e['note'] for e in request['events']))
        self.assertEqual(self.staff.post(url,json=data,headers=self.hs).status_code,409)

    def test_rejected_document_waits_for_citizen_without_closing_request(self):
        self.prepare()
        doc=self.c.get(f'/api/requests/{self.rid}').json['documents'][0]
        result=self.staff.patch('/api/documents/'+str(doc['id'])+'/review',json={'status':'Rechazado','note':'Por favor reemplaza el documento ilegible.'},headers=self.hs)
        self.assertEqual(result.status_code,200)
        record=self.c.get(f'/api/requests/{self.rid}').json
        self.assertEqual(record['request']['display_status'],'Esperando respuesta del ciudadano')
        self.assertNotEqual(record['request']['status'],'Rechazada')
        self.assertTrue(self.assessment()['waiting_for_citizen'])
        self.assertTrue(any(e['status']=='Documento rechazado' for e in record['events']))

    def test_preflight_rejects_wrong_files_and_requires_auth_and_csrf(self):
        payload={'requirement':module.DOCUMENTS[0],'content':base64.b64encode(b'not a PDF').decode()}
        self.assertFalse(self.c.post('/api/vigencia/check-document',json=payload,headers=self.h).json['valid'])
        self.assertEqual(self.c.post('/api/vigencia/check-document',json=payload).status_code,403)
        anonymous=base.portal.app.test_client()
        self.assertEqual(anonymous.post('/api/vigencia/check-document',json=payload).status_code,403)
        for kind,requirement in [('anverso',module.DOCUMENTS[0]),('reverso',module.DOCUMENTS[1]),('resolucion',module.DOCUMENTS[2])]:
            raw=self.c.get('/api/vigencia/demo-material/'+kind).data
            result=self.c.post('/api/vigencia/check-document',json={'requirement':requirement,'content':base64.b64encode(raw).decode()},headers=self.h)
            self.assertTrue(result.json['valid'],result.json)
        self.assertEqual(self.c.get(f'/api/requests/{self.rid}').json['documents'],[])

    def test_failed_replacement_preserves_current_document(self):
        self.prepare()
        before=self.c.get(f'/api/requests/{self.rid}').json['documents']
        raw=self.c.get('/api/vigencia/demo-material/reverso').data
        result=self.c.post(f'/api/requests/{self.rid}/documents',json={'requirement':module.DOCUMENTS[2],'content':base64.b64encode(raw).decode()},headers=self.h)
        self.assertEqual(result.status_code,422)
        after=self.c.get(f'/api/requests/{self.rid}').json['documents']
        self.assertEqual([d['id'] for d in before],[d['id'] for d in after])
        self.assertTrue(self.assessment()['ready'])

    def test_different_holder_on_reverse_is_blocked_before_storage(self):
        self.prepare()
        raw=base.portal.simple_pdf('REVERSO - DEMOSTRACION',['Visa: Permanencia Definitiva','Profesion: No informada','I<CHLDEMO123456789<<<<<<<<<<<<<','9001010M3012310VEN<<<<<<<<<<<0','OTRA<PERSONA<<DEMO<<<<<<<<<<<<'])
        result=self.c.post(f'/api/requests/{self.rid}/documents',json={'name':'reverso.pdf','requirement':module.DOCUMENTS[1],'content':base64.b64encode(raw).decode()},headers=self.h)
        self.assertEqual(result.status_code,422)
        self.assertIn('no coincide',result.json['error'])
        self.assertTrue(self.assessment()['ready'])

    def test_preflight_rejects_account_run_even_without_registry_lookup(self):
        raw=self.c.get('/api/vigencia/demo-material/inconsistente').data
        payload={'requirement':module.DOCUMENTS[2],'content':base64.b64encode(raw).decode(),'details':self.details}
        result=self.c.post('/api/vigencia/check-document',json=payload,headers=self.h)
        self.assertFalse(result.json['valid']);self.assertEqual(result.json['message'],'El documento no coincide con su información.')
        self.assertEqual(result.json['code'],'identity_mismatch');self.assertTrue(any(not c['ok'] for c in result.json['checks']))
        self.assertEqual(self.c.get(f'/api/requests/{self.rid}').json['documents'],[])

    def test_submission_receipts_recheck_form_and_cannot_be_forged_or_reused_by_another_user(self):
        tokens=[]
        for kind,requirement in zip(('anverso','reverso','resolucion'),module.DOCUMENTS):
            raw=self.c.get('/api/vigencia/demo-material/'+kind).data
            result=self.c.post('/api/vigencia/check-document',json={'requirement':requirement,'content':base64.b64encode(raw).decode(),'details':self.details},headers=self.h)
            self.assertTrue(result.json['valid'],result.json);tokens.append(result.json['document_token'])
        url='/api/vigencia/check-submission';data={'details':self.details,'tokens':tokens}
        self.assertTrue(self.c.post(url,json=data,headers=self.h).json['valid'])
        changed={**self.details,'Nombres':'Otra Persona'}
        self.assertFalse(self.c.post(url,json={**data,'details':changed},headers=self.h).json['valid'])
        self.assertEqual(self.c.post(url,json={**data,'tokens':[tokens[0]+'bad',*tokens[1:]]},headers=self.h).status_code,409)
        self.assertEqual(self.c.post(url,json={**data,'tokens':[{},*tokens[1:]]},headers=self.h).status_code,409)
        other,headers=self.login()
        self.assertEqual(other.post(url,json=data,headers=headers).status_code,409)

    def test_registry_queries_independent_database_by_reference_not_uploaded_identity(self):
        self.prepare()
        with base.portal.app.test_request_context():
            record={**module.REGISTRY['records'][0],'holder_name':'Titular diferente','permit':'Residencia temporal'}
            base.portal.db().execute('UPDATE migration_registry SET payload=? WHERE resolution_key=?',(json.dumps(record),module.normalized(record['resolution'])));base.portal.db().commit()
        try:
            assessment=self.assessment()
            self.assertEqual(assessment['comparison']['registry']['holder_name'],'Titular diferente')
            self.assertEqual(assessment['comparison']['lookup']['state'],'matched')
            self.assertFalse(assessment['ready'])
            self.assertTrue(any(c['field']=='permit' and not c['ok'] for c in assessment['source_checks']))
        finally:
            with base.portal.app.test_request_context():
                record={**module.REGISTRY['records'][0],'permit':'Residencia definitiva'}
                base.portal.db().execute('UPDATE migration_registry SET payload=? WHERE resolution_key=?',(json.dumps(record),module.normalized(record['resolution'])));base.portal.db().commit()

    def test_existing_cross_source_conflicts_are_actionable_for_citizen(self):
        self.prepare(inconsistent=True)
        self.assessment()
        case=self.c.get(f'/api/requests/{self.rid}').json
        self.assertEqual(case['request']['display_status'],'Esperando respuesta del ciudadano')
        response=self.c.get(f'/api/requests/{self.rid}/vigencia').json
        self.assertTrue(any(not c['ok'] for c in response['citizen_checks']))
        self.assertIsNone(response['assessment'])

    def test_citizen_document_errors_are_short_and_classified(self):
        raw=self.c.get('/api/vigencia/demo-material/anverso').data
        payload={'requirement':module.DOCUMENTS[0],'content':base64.b64encode(raw).decode(),'details':self.details}
        with patch.object(module,'read_document',return_value={'text':'','method':'OCR','error':'internal engine detail','pages':[]}):
            result=self.c.post('/api/vigencia/check-document',json=payload,headers=self.h)
            self.assertEqual(result.json['code'],'unreadable');self.assertNotIn('internal',result.json['message'])
        from test_document_fields import FRONT
        expired=FRONT.replace('31 DIC 2030','01 ENE 2020')
        with patch.object(module,'read_document',return_value={'text':expired,'method':'OCR','error':'','pages':[]}):
            result=self.c.post('/api/vigencia/check-document',json=payload,headers=self.h)
            self.assertEqual(result.json['code'],'expired');self.assertEqual(result.json['message'],module.CITIZEN_ERRORS['expired'])

    def test_certificate_names_actual_authorizer_and_keeps_name_after_profile_change(self):
        import pymupdf
        self.prepare();a=self.assessment()
        with base.portal.app.test_request_context():
            staff=base.portal.one("SELECT id,name FROM users WHERE email='funcionario@demo.pdi.cl'")
        issued=self.staff.post(f'/api/requests/{self.rid}/vigencia/decision',json={'fingerprint':a['fingerprint']},headers=self.hs)
        self.assertEqual(issued.status_code,200)
        with base.portal.app.test_request_context():
            base.portal.db().execute('UPDATE users SET name=? WHERE id=?',('Nombre cambiado después de emitir',staff['id']));base.portal.db().commit()
        try:
            with pymupdf.open(stream=self.c.get(f'/api/requests/{self.rid}/certificate').data) as pdf:text='\n'.join(p.get_text() for p in pdf)
            self.assertIn('Emitido por: '+staff['name'],text)
            self.assertNotIn('Nombre cambiado después de emitir',text)
        finally:
            with base.portal.app.test_request_context():base.portal.db().execute('UPDATE users SET name=? WHERE id=?',(staff['name'],staff['id']));base.portal.db().commit()

    def test_certificate_uses_other_authorizer_instead_of_fixed_staff_name(self):
        import pymupdf
        self.prepare();a=self.assessment();admin,headers=self.login('admin@demo.pdi.cl','Admin2026!')
        denied=admin.post(f'/api/requests/{self.rid}/vigencia/decision',json={'fingerprint':a['fingerprint']},headers=headers)
        self.assertEqual(denied.status_code,403)
        with base.portal.app.test_request_context():
            uid=base.portal.db().execute("INSERT INTO users(name,email,password,role,document,demo_run,nationality,phone,address) VALUES(?,?,?,?,?,?,?,?,?)",('Funcionario Alternativo','alternativo-certificado@example.test',base.portal.generate_password_hash('Alternativo2026!'),'staff','','ALT-CERT-TEST','','','')).lastrowid
            base.portal.db().commit()
        try:
            staff,sh=self.login('alternativo-certificado@example.test','Alternativo2026!')
            result=staff.post(f'/api/requests/{self.rid}/vigencia/decision',json={'fingerprint':a['fingerprint']},headers=sh)
            self.assertEqual(result.status_code,200,result.json)
            with pymupdf.open(stream=self.c.get(f'/api/requests/{self.rid}/certificate').data) as pdf:text='\n'.join(p.get_text() for p in pdf)
            self.assertIn('Emitido por: Funcionario Alternativo',text)
            self.assertNotIn('Emitido por: Javier Morales',text)
        finally:
            with base.portal.app.test_request_context():
                base.portal.db().execute('UPDATE requests SET assigned_to=NULL WHERE assigned_to=?',(uid,))
                base.portal.db().execute('UPDATE documents SET reviewed_by=NULL WHERE reviewed_by=?',(uid,))
                base.portal.db().execute('UPDATE institutional SET user_id=NULL WHERE user_id=?',(uid,))
                base.portal.db().execute('DELETE FROM users WHERE id=?',(uid,));base.portal.db().commit()
