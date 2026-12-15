"""Tótem con lectura de cédula, cuenta automática, expediente presencial y capacidad por funcionario."""
import base64
import json
import unittest
from unittest import mock
import test_portal as base
import vigencia_rm as module

FACE=base64.b64encode(b'\xff\xd8\xff\xe0'+b'0'*64).decode()
MATCH={'status':'match','score':0.61,'threshold':0.363}

def cedula(names,surnames,run,nationality='PER',birth='1992-03-04'):
    front=base.portal.simple_pdf('CEDULA DE IDENTIDAD - DEMOSTRACION',['Republica de Chile','Servicio de Registro Civil e Identificacion','Extranjero','Nombres: '+names,'Apellidos: '+surnames,'RUN: '+run,'Nacionalidad: '+nationality,'Sexo: F','Nacimiento: '+birth,'Numero de documento: DEMO-555666777','Fecha de emision: 2025-01-01','Vencimiento: 2030-12-31','Firma del titular'])
    mrz=(surnames.upper().replace(' ','<')+'<<'+names.upper()).ljust(30,'<')
    back=base.portal.simple_pdf('REVERSO - DEMOSTRACION',['Visa: Permanencia Definitiva','Profesion: No informada','I<CHLDEMO555666777<<<<<<<<<<<<<','9203041F3012310PER<<<<<<<<<<<0',mrz])
    return base64.b64encode(front).decode(),base64.b64encode(back).decode()

class PresencialFlowTests(unittest.TestCase):
    login=base.PortalTests.login

    def test_totem_rejects_arrivals_without_appointment(self):
        base.portal.app.config['RECEPTION_WALK_IN']=False
        k=base.portal.app.test_client();h={'X-CSRF-Token':k.get('/api/bootstrap').json['csrf']}
        r=k.post('/api/reception/identify',json={'walk_in':True},headers=h)
        self.assertEqual(r.status_code,403);self.assertIn('necesitas una cita',r.json['error'])

    def setUp(self):
        # La llegada sin cita está desactivada en el tótem; estas pruebas la habilitan para seguir cubriendo la lógica.
        base.portal.app.config['RECEPTION_WALK_IN']=True
        self.addCleanup(base.portal.app.config.__setitem__,'RECEPTION_WALK_IN',False)
        self.staff,self.hs=self.login('funcionario@demo.pdi.cl','Funcionario2026!')
        self.users=[];self.requests=[];self.appointments=[]

    def tearDown(self):
        with base.portal.app.test_request_context():
            db=base.portal.db()
            for rid in self.requests:
                for aid in [a['id'] for a in base.portal.rows('SELECT id FROM appointments WHERE request_id=?',(rid,))]:
                    self.appointments.append(aid);db.execute('DELETE FROM citation_mail WHERE appointment_id=?',(aid,))
            for aid in set(self.appointments):
                db.execute('DELETE FROM reception_captures WHERE visit_id IN (SELECT id FROM visits WHERE appointment_id=?)',(aid,))
                db.execute('DELETE FROM visits WHERE appointment_id=?',(aid,));db.execute('DELETE FROM appointments WHERE id=?',(aid,))
            for rid in self.requests:
                for table in ('vigencia_actions','events','documents'):db.execute('DELETE FROM '+table+' WHERE request_id=?',(rid,))
                db.execute('DELETE FROM requests WHERE id=?',(rid,))
            for uid in self.users:
                for table in ('institutional','notifications'):db.execute('DELETE FROM '+table+' WHERE user_id=?',(uid,))
                db.execute('DELETE FROM users WHERE id=?',(uid,))
            db.commit()

    def kiosk(self,payload,identifier=None,face=MATCH):
        k=base.portal.app.test_client();h={'X-CSRF-Token':k.get('/api/bootstrap').json['csrf']}
        grant=k.post('/api/reception/identify',json={'identifier':identifier} if identifier else {'walk_in':True},headers=h)
        self.assertEqual(grant.status_code,200,grant.json)
        with mock.patch('face_match.compare',return_value=face):
            return k.post('/api/reception/complete',json={'token':grant.json['token'],'face':FACE,**payload},headers=h)

    def count(self,sql,params=()):
        with base.portal.app.test_request_context():return base.portal.one(sql,params)['n']

    def test_totem_rejects_a_face_that_does_not_match_the_cedula(self):
        front,_=cedula('Rocio','Rostro Distinto','17.111.222-3')
        before=self.count('SELECT COUNT(*) AS n FROM visits')
        done=self.kiosk({'name':'delante.pdf','identification':front},face={'status':'mismatch','score':0.12,'threshold':0.363})
        self.assertEqual(done.status_code,422);self.assertEqual(done.json['retry'],'camera')
        self.assertEqual(self.count('SELECT COUNT(*) AS n FROM visits'),before)
        self.assertEqual(self.count("SELECT COUNT(*) AS n FROM users WHERE demo_run='171112223'"),0)
        self.assertEqual(self.kiosk({'name':'delante.pdf','identification':front},face={'status':'no_face'}).json['retry'],'camera')
        self.assertEqual(self.kiosk({'name':'delante.pdf','identification':front},face={'status':'no_document_face'}).json['retry'],'document')

    def test_totem_rejects_an_unreadable_document(self):
        unreadable=base64.b64encode(base.portal.simple_pdf('COPIA',['Documento ficticio.'])).decode()
        done=self.kiosk({'name':'copia.pdf','identification':unreadable})
        self.assertEqual(done.status_code,422);self.assertEqual(done.json['retry'],'document')

    def test_appointment_arrival_rejects_someone_elses_cedula(self):
        c=base.portal.app.test_client();csrf=c.get('/api/bootstrap').json['csrf']
        login=c.post('/api/auth/claveunica/demo',json={'run':'DEMO-CU-001','password':'AnaDemo2026!'},headers={'X-CSRF-Token':csrf});h={'X-CSRF-Token':login.json['csrf']}
        details=dict(zip(module.FIELDS,['Trámites particulares','Ana','Ciudadana Demo','Venezuela','1990-01-01','Calle de Ejemplo 123','Santiago','Banco']))
        online=c.post('/api/requests',json={'type_id':'vigencia-rm','description':'Verificación de vigencia para trámites particulares.','details':details,'truth_declaration':True,'delay_acknowledgement':True},headers=h).json['id'];self.requests.append(online)
        files={k:base64.b64encode(c.get('/api/vigencia/demo-material/'+k).data).decode() for k in ('anverso','reverso','resolucion')}
        for kind,requirement in (('anverso',module.DOCUMENTS[0]),('reverso',module.DOCUMENTS[1]),('resolucion',module.DOCUMENTS[2])):
            c.post(f'/api/requests/{online}/documents',json={'name':kind+'.pdf','requirement':requirement,'content':files[kind]},headers=h)
        day=self.staff.get('/api/vigencia/availability').json['days'][1]
        cited=self.staff.post(f'/api/requests/{online}/vigencia/citation',json={'date':day['date'],'time':day['slots'][0],'note':'Verificación presencial de la identidad.'},headers=self.hs)
        self.assertEqual(cited.status_code,201,cited.json)
        other,_=cedula('Pedro','Otra Persona','18.222.333-4')
        done=self.kiosk({'name':'delante.pdf','identification':other},cited.json['code'])
        self.assertEqual(done.status_code,422);self.assertEqual(done.json['retry'],'document')
        self.assertEqual(self.count("SELECT COUNT(*) AS n FROM appointments WHERE code=? AND status='Confirmada'",(cited.json['code'],)),1)

    def test_verified_cedula_names_a_generic_account_and_desk_completes_missing_data(self):
        c=base.portal.app.test_client();csrf=c.get('/api/bootstrap').json['csrf']
        uid=c.post('/api/auth/claveunica/demo',json={'run':'19.876.543-2','password':'Prueba2026!'},headers={'X-CSRF-Token':csrf}).json['user']['id'];self.users.append(uid)
        front,_=cedula('MARIA JOSE','DE LA FUENTE','19.876.543-2')
        done=self.kiosk({'name':'delante.pdf','identification':front})
        self.assertEqual(done.status_code,201,done.json);self.assertEqual(done.json['account'],'existing');self.assertEqual(done.json['name'],'Maria Jose de la Fuente')
        with base.portal.app.test_request_context():self.appointments.append(base.portal.one("SELECT id FROM appointments WHERE user_id=? AND status='Presente'",(uid,))['id'])
        capture=self.staff.get(f'/api/people/{uid}/reception').json['capture'];self.assertEqual(capture['reading']['face']['status'],'match')
        self.assertEqual(self.staff.post(f'/api/people/{uid}/pending-data',json={'phone':'abc'},headers=self.hs).status_code,400)
        saved=self.staff.post(f'/api/people/{uid}/pending-data',json={'address':'Av. Siempre Viva 742, Santiago'},headers=self.hs)
        self.assertEqual(saved.status_code,200,saved.json);self.assertEqual(self.staff.get(f'/api/people/{uid}').json['person']['address'],'Av. Siempre Viva 742, Santiago')

    def test_walk_in_without_account_creates_person_from_cedula(self):
        front,back=cedula('Lucia','Prueba Totem','12.345.678-5')
        done=self.kiosk({'name':'delante.pdf','identification':front,'identification_back':back,'back_name':'detras.pdf'})
        self.assertEqual(done.status_code,201,done.json);self.assertEqual(done.json['account'],'created');self.assertEqual(done.json['name'],'Lucia Prueba Totem')
        with base.portal.app.test_request_context():
            person=base.portal.one("SELECT * FROM users WHERE demo_run='123456785'")
            appointment=base.portal.one("SELECT id FROM appointments WHERE user_id=? AND status='Presente'",(person['id'],))
        self.users.append(person['id']);self.appointments.append(appointment['id'])
        self.assertEqual(person['role'],'citizen');self.assertEqual(person['nationality'],'Perú');self.assertEqual(person['birth_info'],'1992-03-04');self.assertIsNone(person['password'])
        capture=self.staff.get(f'/api/people/{person["id"]}/reception').json['capture']
        self.assertTrue(capture['has_back']);self.assertEqual(capture['reading']['personal_id'],'12345678-5');self.assertEqual(capture['reading']['account'],'created')
        self.assertEqual(self.staff.get(f'/api/reception/captures/{capture["id"]}/identification-back').status_code,200)

    def test_walk_in_with_known_run_joins_existing_account(self):
        c=base.portal.app.test_client();csrf=c.get('/api/bootstrap').json['csrf']
        ana=c.post('/api/auth/claveunica/demo',json={'run':'DEMO-CU-001','password':'AnaDemo2026!'},headers={'X-CSRF-Token':csrf}).json['user']['id']
        front=base64.b64encode(c.get('/api/vigencia/demo-material/anverso').data).decode()
        done=self.kiosk({'name':'cedula.pdf','identification':front})
        self.assertEqual(done.status_code,201,done.json);self.assertEqual(done.json['account'],'existing');self.assertEqual(done.json['name'],'Ana Ciudadana Demo')
        with base.portal.app.test_request_context():
            self.appointments.append(base.portal.one("SELECT id FROM appointments WHERE user_id=? AND status='Presente'",(ana,))['id'])
            self.assertEqual(base.portal.one("SELECT COUNT(*) AS n FROM users WHERE demo_run='DEMOCU001'")['n'],0)

    def test_presencial_request_replaces_cited_online_request_and_uses_totem_cedula(self):
        c=base.portal.app.test_client();csrf=c.get('/api/bootstrap').json['csrf']
        login=c.post('/api/auth/claveunica/demo',json={'run':'DEMO-CU-001','password':'AnaDemo2026!'},headers={'X-CSRF-Token':csrf});h={'X-CSRF-Token':login.json['csrf']};uid=login.json['user']['id']
        details=dict(zip(module.FIELDS,['Trámites particulares','Ana','Ciudadana Demo','Venezuela','1990-01-01','Calle de Ejemplo 123','Santiago','Banco']))
        online=c.post('/api/requests',json={'type_id':'vigencia-rm','description':'Verificación de vigencia para trámites particulares.','details':details,'truth_declaration':True,'delay_acknowledgement':True},headers=h).json['id'];self.requests.append(online)
        files={k:base64.b64encode(c.get('/api/vigencia/demo-material/'+k).data).decode() for k in ('anverso','reverso','resolucion')}
        for kind,requirement in (('anverso',module.DOCUMENTS[0]),('reverso',module.DOCUMENTS[1]),('resolucion',module.DOCUMENTS[2])):
            self.assertEqual(c.post(f'/api/requests/{online}/documents',json={'name':kind+'.pdf','requirement':requirement,'content':files[kind]},headers=h).status_code,201)
        day=self.staff.get('/api/vigencia/availability').json['days'][1]
        cited=self.staff.post(f'/api/requests/{online}/vigencia/citation',json={'date':day['date'],'time':day['slots'][0],'note':'Verificación presencial de la identidad.'},headers=self.hs)
        self.assertEqual(cited.status_code,201,cited.json)
        arrived=self.kiosk({'name':'delante.pdf','identification':files['anverso'],'identification_back':files['reverso']},cited.json['code'])
        self.assertEqual(arrived.status_code,201,arrived.json);self.assertEqual(arrived.json['account'],'appointment')
        created=self.staff.post(f'/api/people/{uid}/requests',json={'type_id':'vigencia-rm','description':'Atención presencial RM.'},headers=self.hs)
        self.assertEqual(created.status_code,201,created.json);self.requests.append(created.json['id'])
        self.assertEqual(self.staff.get(f'/api/requests/{online}').json['request']['status'],'Cerrada')
        documents={d['requirement'] for d in self.staff.get(f'/api/requests/{created.json["id"]}').json['documents']}
        self.assertEqual(documents,{module.DOCUMENTS[0],module.DOCUMENTS[1]})
        assessment=self.staff.get(f'/api/requests/{created.json["id"]}/vigencia').json['assessment']
        sides=[d for d in assessment['comparison']['documents'] if d['requirement'] in module.DOCUMENTS[:2]]
        self.assertTrue(all(d['matches'] and not d['missing'] for d in sides))

    def test_arrival_registered_before_verification_is_settled_when_opened(self):
        front,_=cedula('Tomas','Llegada Antigua','16.555.444-3')
        with base.portal.app.test_request_context():
            db=base.portal.db();stamp=base.portal.now()
            aid=db.execute("INSERT INTO appointments(date,time,office,status,code,reason) VALUES(?,?,?,?,?,?)",(stamp[:10],stamp[11:16],'Recepción presencial','Presente','CITA-LEGACY1','Llegada sin cita desde tótem')).lastrowid
            vid=db.execute('INSERT INTO visits(appointment_id,ticket,entered) VALUES(?,?,?)',(aid,f'A-{aid:03}',stamp)).lastrowid
            base.portal.put_document(base.portal.DATA,'legacy-front.pdf',base64.b64decode(front),'application/pdf')
            base.portal.put_document(base.portal.DATA,'legacy-face.jpg',base64.b64decode(FACE),'image/jpeg')
            db.execute('INSERT INTO reception_captures(visit_id,id_path,id_mime,id_name,face_path,created) VALUES(?,?,?,?,?,?)',(vid,'legacy-front.pdf','application/pdf','delante.pdf','legacy-face.jpg',stamp));db.commit()
        self.appointments.append(aid)
        with mock.patch('face_match.compare',return_value=MATCH):detail=self.staff.get(f'/api/receptions/{aid}')
        self.assertEqual(detail.status_code,200);uid=detail.json['attention']['user_id'];self.assertIsNotNone(uid);self.users.append(uid)
        queue=self.staff.get('/api/workboard').json['queue']
        self.assertEqual(next(a for a in queue if a['id']==aid)['owner_name'],'Tomas Llegada Antigua')

    def test_slot_stays_open_until_every_official_has_an_appointment(self):
        with base.portal.app.test_request_context():
            capacity=base.portal.one("SELECT COUNT(*) AS n FROM users WHERE role='staff' AND active=1")['n']
        day=self.staff.get('/api/vigencia/availability').json['days'][2];slot=day['slots'][0]
        with base.portal.app.test_request_context():
            for i in range(capacity):
                self.appointments.append(base.portal.db().execute('INSERT INTO appointments(date,time,office,status,code,booking_source) VALUES(?,?,?,?,?,?)',(day['date'],slot,'Oficina','Confirmada','CITA-9'+str(55000+i),'vigencia-staff')).lastrowid)
                base.portal.db().commit()
                free=self.staff.get('/api/vigencia/slots?date='+day['date']).json['slots']
                self.assertEqual(slot in free,i+1<capacity)

if __name__=='__main__':unittest.main()
