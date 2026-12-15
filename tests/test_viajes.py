"""Certificado de viajes: campos del formulario oficial de la PDI y sus validaciones."""
import unittest
import test_portal as base
import viajes

TODAY='2026-12-14'
VALID={'Nombres':'Paolo','Apellidos':'Sarri Pino','Nacionalidad':'Venezuela','Fecha de nacimiento':'2003-10-25','Domicilio':'Camino San Antonio 65',
       'Documento de identidad':'RUN 26.400.889-1','Tipo de residencia':'Permanencia definitiva','Fecha de ingreso al país':'15/03/2018','Comuna':'Providencia',
       'Viajes desde':'01/01/2024','Viajes hasta':'14/12/2026','Institución donde se presentará':'Trámites particulares'}

class ViajesValidation(unittest.TestCase):
    def check(self,**changes):
        return viajes.validate({**VALID,**changes},TODAY)

    def test_valid_request_normalizes_dates(self):
        clean,error=self.check()
        self.assertEqual(error,'');self.assertEqual(clean['Viajes desde'],'2024-01-01');self.assertEqual(clean['Fecha de ingreso al país'],'2018-03-15')
        self.assertNotIn('Detalle de la institución',clean)

    def test_period_rules(self):
        self.assertIn('1981',self.check(**{'Viajes desde':'31/12/1980'})[1])
        self.assertIn('después de hoy',self.check(**{'Viajes hasta':'15/12/2026'})[1])
        self.assertIn('anterior',self.check(**{'Viajes desde':'01/01/2026','Viajes hasta':'01/01/2025'})[1])
        self.assertIn('DD/MM/AAAA',self.check(**{'Viajes desde':'2024'})[1])

    def test_institution_detail_and_residence(self):
        self.assertIn('aduana',self.check(**{'Institución donde se presentará':'Servicio Nacional de Aduanas'})[1])
        self.assertEqual(self.check(**{'Institución donde se presentará':'Servicio Nacional de Aduanas','Detalle de la institución':'Aduana Metropolitana'})[1],'')
        self.assertIn('institución',self.check(**{'Institución donde se presentará':'Chile'})[1])
        clean,error=self.check(**{'Tipo de residencia':'Chilena','Fecha de ingreso al país':''})
        self.assertEqual(error,'');self.assertNotIn('Fecha de ingreso al país',clean)
        self.assertIn('ingreso',self.check(**{'Fecha de ingreso al país':''})[1])

class ViajesApi(unittest.TestCase):
    login=base.PortalTests.login
    COLUMNS=('name','nationality','address','birth_info','birthplace')

    def setUp(self):
        # Enviar la solicitud actualiza la ficha del ciudadano; se restaura para no afectar otras pruebas.
        with base.portal.app.test_request_context():
            self.saved=base.portal.one('SELECT '+','.join(self.COLUMNS)+" FROM users WHERE email='ciudadano@demo.pdi.cl'")

    def tearDown(self):
        with base.portal.app.test_request_context():
            db=base.portal.db();db.execute('UPDATE users SET '+','.join(c+'=?' for c in self.COLUMNS)+" WHERE email='ciudadano@demo.pdi.cl'",tuple(self.saved[c] for c in self.COLUMNS));db.commit()

    def test_citizen_request_is_validated_and_stored_in_iso(self):
        c,h=self.login()
        bad=c.post('/api/requests',json={'type_id':'viajes','description':'Necesito acreditar mis salidas del país.','details':{**VALID,'Viajes desde':'1975-01-01'}},headers=h)
        self.assertEqual(bad.status_code,400)
        ok=c.post('/api/requests',json={'type_id':'viajes','description':'Necesito acreditar mis salidas del país.','details':dict(VALID,**{'Viajes hasta':base.portal.now()[:10]})},headers=h)
        self.assertEqual(ok.status_code,201,ok.json)
        detail=c.get(f'/api/requests/{ok.json["id"]}').json['request']
        details=detail['details'] if isinstance(detail['details'],dict) else __import__('json').loads(detail['details'])
        self.assertEqual(details['Viajes desde'],'2024-01-01')
        self.assertEqual(c.get('/api/viajes/options').json['first_record'],'1981-01-01')

class ViajesPresencial(unittest.TestCase):
    login=base.PortalTests.login

    def test_official_creates_presencial_viajes_with_the_same_rules(self):
        staff,h=self.login('funcionario@demo.pdi.cl','Funcionario2026!')
        form={'type_id':'viajes','description':'','detail:Nombres':'Michael','detail:Apellidos':'De Santa','detail:Comuna':'Santiago','detail:Documento de identidad':'RUN 00000001-9','detail:Tipo de residencia':'Chilena','detail:Viajes desde':'01/01/2020','detail:Institución donde se presentará':'Trámites particulares'}
        self.assertEqual(staff.post('/api/people/1/requests',json=form,headers=h).status_code,400)
        created=staff.post('/api/people/1/requests',json={**form,'detail:Viajes hasta':'31/12/2024'},headers=h)
        self.assertEqual(created.status_code,201,created.json)
        record=staff.get(f'/api/requests/{created.json["id"]}').json['request']
        details=record['details'] if isinstance(record['details'],dict) else __import__('json').loads(record['details'])
        self.assertEqual(details['Viajes hasta'],'2024-12-31');self.assertEqual(record['channel'],'presencial')
        with base.portal.app.test_request_context():
            db=base.portal.db()
            for table in ('events','documents'):db.execute('DELETE FROM '+table+' WHERE request_id=?',(created.json['id'],))
            db.execute('DELETE FROM requests WHERE id=?',(created.json['id'],));db.commit()

if __name__=='__main__':unittest.main()
