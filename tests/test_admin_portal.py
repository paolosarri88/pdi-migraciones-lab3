"""Privacidad del rol administrativo y métricas sin datos personales."""
import unittest
import json
import test_portal as base

class AdminPortalTests(unittest.TestCase):
    login=base.PortalTests.login

    def test_admin_cannot_read_or_mutate_citizen_records(self):
        admin,h=self.login('admin@demo.pdi.cl','Admin2026!')
        for path in ['/api/requests','/api/requests/1','/api/people/1','/api/people/1/documents','/api/documents/1','/api/institutional','/api/support/questions','/api/workboard','/simuladores/gepol']:
            self.assertEqual(admin.get(path).status_code,403,path)
        self.assertEqual(admin.patch('/api/admin/users/1',json={'active':0},headers=h).status_code,403)
        self.assertEqual(admin.post('/api/requests/1/vigencia/decision',json={},headers=h).status_code,403)

    def test_summary_is_aggregate_and_illustration_is_separate(self):
        admin,h=self.login('admin@demo.pdi.cl','Admin2026!')
        data=admin.get('/api/admin/overview');self.assertEqual(data.status_code,200,data.json)
        payload=data.json
        self.assertIn('illustrative',payload);self.assertEqual(len(payload['illustrative']),12)
        self.assertLess(payload['illustrative'][0]['online'],payload['illustrative'][-1]['online'])
        self.assertGreater(payload['illustrative'][0]['presencial'],payload['illustrative'][-1]['presencial'])
        self.assertIn('api',payload);self.assertIn('rates',payload)
        raw=json.dumps(payload)
        self.assertNotIn('ciudadano@demo.pdi.cl',raw);self.assertNotIn('Michael De Santa',raw)
        users=admin.get('/api/admin').json['users']
        self.assertTrue(all(p['role'] in ('staff','admin') for p in users));self.assertTrue(all('document' not in p for p in users))
        csv=admin.get('/api/admin/overview/export.csv');self.assertEqual(csv.mimetype,'text/csv');self.assertNotIn(b'ciudadano@demo.pdi.cl',csv.data)

    def test_permission_filters_and_observed_sessions(self):
        staff,h=self.login('funcionario@demo.pdi.cl','Funcionario2026!')
        self.assertEqual(staff.get('/api/admin/overview').status_code,403)
        self.assertEqual(staff.get('/api/people/1').status_code,200)
        admin,h=self.login('admin@demo.pdi.cl','Admin2026!')
        for suffix in ['?from=bad','?channel=unknown','?staff=private','?from=2020-01-01&to=2026-12-01']:
            self.assertEqual(admin.get('/api/admin/overview'+suffix).status_code,400)
        data=admin.get('/api/admin/overview').json
        self.assertGreaterEqual(data['counts']['sessions'],2)
        self.assertGreaterEqual(data['api']['requests'],1)
        self.assertTrue(all('<' in r['route'] or r['route'].startswith('/api/') for r in data['api']['routes']))

    def test_readonly_queue_has_waits_without_citizen_identity(self):
        from datetime import datetime,timedelta
        from zoneinfo import ZoneInfo
        admin,h=self.login('admin@demo.pdi.cl','Admin2026!')
        with base.portal.app.test_request_context():
            current=datetime.now(ZoneInfo('America/Santiago'));entered=(current-timedelta(minutes=70)).isoformat()
            aid=base.portal.db().execute("INSERT INTO appointments(user_id,date,time,office,status,code) VALUES(?,?,?,?,?,?)",(1,current.date().isoformat(),'09:00','Sede de prueba','Presente','ADMIN-SUPERVISION-TEST')).lastrowid
            base.portal.db().execute('INSERT INTO visits(appointment_id,ticket,entered) VALUES(?,?,?)',(aid,'ADM-TEST',entered));base.portal.db().commit()
        try:
            response=admin.get('/api/admin/queue');self.assertEqual(response.status_code,200,response.json)
            record=next(r for r in response.json['items'] if r['ticket']=='ADM-TEST')
            self.assertGreaterEqual(record['wait_minutes'],69);self.assertFalse(record['attention_started']);self.assertTrue(response.json['readonly'])
            self.assertNotIn('user_id',record);self.assertNotIn('owner_name',record)
            self.assertEqual(admin.patch(f'/api/appointments/{aid}/attention',json={'action':'begin'},headers=h).status_code,403)
        finally:
            with base.portal.app.test_request_context():
                base.portal.db().execute('DELETE FROM visits WHERE appointment_id=?',(aid,));base.portal.db().execute('DELETE FROM appointments WHERE id=?',(aid,));base.portal.db().commit()

    def test_readonly_requests_are_metadata_only(self):
        admin,h=self.login('admin@demo.pdi.cl','Admin2026!')
        response=admin.get('/api/admin/requests');self.assertEqual(response.status_code,200,response.json)
        self.assertTrue(response.json['readonly']);self.assertLessEqual(len(response.json['items']),30)
        for row in response.json['items']:
            self.assertIn('unchanged_minutes',row);self.assertIn('pending_minutes',row)
            self.assertFalse({'user_id','owner_name','documents','details','email','document','name'} & row.keys())
        self.assertEqual(admin.get('/api/admin/requests?channel=invalid').status_code,400)
        self.assertEqual(admin.get('/api/admin/requests?page=bad').status_code,400)
        citizen,ch=self.login();self.assertEqual(citizen.get('/api/admin/queue').status_code,403);self.assertEqual(citizen.get('/api/admin/requests').status_code,403)
