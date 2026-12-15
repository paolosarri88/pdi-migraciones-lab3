"""Métricas con tiempos conocidos y permisos sobre una base temporal."""
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo
import test_portal as base
from admin_metrics import build_report, distribution, duration, presence_state

class MetricMathTests(unittest.TestCase):
    def test_percentiles_and_missing_values(self):
        self.assertEqual(distribution([None,0,10,20,30]),{'n':4,'median_minutes':15,'p90_minutes':27})
        self.assertEqual(distribution([]),{'n':0,'median_minutes':None,'p90_minutes':None})
        self.assertIsNone(duration('2026-12-01T10:00:00-03:00','2026-12-01T09:59:00-03:00'))
        self.assertEqual(duration('2026-12-01T10:00:00-03:00','2026-12-01T13:15:00+00:00'),15)

    def test_cohorts_filters_and_digital_uncertainty(self):
        now=datetime(2026,12,12,12,tzinfo=ZoneInfo('America/Santiago'))
        def case(i,**kw):
            return dict(id=i,status='Resuelta',type_id='domicilio',created='2026-12-01T09:00:00-03:00',resolved_at='2026-12-02T09:00:00-03:00',resolved_by=1,assigned_to=1,channel='online',offices=['Santiago'],additional_count=0,linked_visits=0,unlinked_visits=0,**kw)
        cases=[case(1),case(2,)]
        cases[1]['unlinked_visits']=1
        cases.append({**case(3),'created':'2026-11-01T09:00:00-03:00'})
        visits=[dict(id=1,request_id=1,date='2026-12-01',time='09:00',status='Finalizada',serving_by=1,type_id='domicilio',channel='online',offices=['Santiago'],entered='2026-12-01T09:00:00-03:00',called_at='2026-12-01T09:05:00-03:00',service_started_at='2026-12-01T09:10:00-03:00',finished='2026-12-01T09:30:00-03:00')]
        opts=dict(**{'from':'2026-12-01','to':'2026-12-12'},type_id='domicilio',channel='online',office='Santiago')
        d=build_report(cases,visits,[dict(id=1,name='Funcionario',role='staff',active=1)],[],opts,now)
        self.assertEqual(d['counts']['opened'],2)
        self.assertEqual(d['digital']['percent'],50)
        self.assertEqual(d['digital']['unknown_linkage'],1)
        self.assertEqual(d['times']['waiting']['median_minutes'],10)
        self.assertEqual(d['times']['service']['median_minutes'],20)
        self.assertEqual(d['staff'][0]['resolved_cases'],2)
        opts['office']='Otra'
        self.assertEqual(build_report(cases,visits,[],[],opts,now)['counts']['opened'],0)

    def test_presence_expiry_and_logout(self):
        now=datetime(2026,12,12,12,tzinfo=ZoneInfo('America/Santiago'))
        s=dict(last_seen='2026-12-12T11:59:30-03:00',last_activity='2026-12-12T11:59:00-03:00',logged_out_at=None)
        self.assertEqual(presence_state([s],None,now)['state'],'Disponible')
        self.assertEqual(presence_state([s],{},now)['state'],'Disponible')
        self.assertEqual(presence_state([s],{'id':1},now)['state'],'Esperando llegada al mesón')
        self.assertEqual(presence_state([s],{'id':1,'service_started_at':s['last_seen']},now)['state'],'Atendiendo')
        s['last_activity']='2026-12-12T11:50:00-03:00'
        self.assertEqual(presence_state([s],None,now)['state'],'Sin actividad reciente')
        s['logged_out_at']=s['last_seen']
        self.assertFalse(presence_state([s],None,now)['connected'])
        s['logged_out_at']=None;s['last_seen']='2026-12-12T11:58:00-03:00'
        self.assertFalse(presence_state([s],None,now)['connected'])

class MetricApiTests(unittest.TestCase):
    login=base.PortalTests.login
    def test_metrics_permissions_filters_export(self):
        citizen,ch=self.login();staff,sh=self.login('funcionario@demo.pdi.cl','Funcionario2026!');admin,ah=self.login('admin@demo.pdi.cl','Admin2026!')
        for path in ['/api/admin/metrics','/api/admin/metrics/export.csv']:
            self.assertEqual(citizen.get(path).status_code,403)
            self.assertEqual(staff.get(path).status_code,403)
        self.assertEqual(admin.get('/api/admin/metrics?from=bad').status_code,400)
        self.assertEqual(admin.get('/api/admin/metrics?from=2020-01-01&to=2026-01-01').status_code,400)
        self.assertEqual(admin.get('/api/admin/metrics?channel=invalid').status_code,400)
        d=admin.get('/api/admin/metrics');self.assertEqual(d.status_code,200)
        self.assertIn('service',d.json['times']);self.assertTrue(d.json['demo'])
        csv=admin.get('/api/admin/metrics/export.csv');self.assertEqual(csv.mimetype,'text/csv')
        self.assertNotIn(b'ciudadano@',csv.data)
        self.assertEqual(citizen.post('/api/staff/presence',json={'active':True},headers=ch).status_code,403)
        self.assertEqual(staff.post('/api/staff/presence',json={'active':'yes'},headers=sh).status_code,400)
        self.assertEqual(staff.post('/api/staff/presence',json={'active':True}).status_code,403)
        self.assertEqual(staff.post('/api/staff/presence',json={'active':True},headers=sh).status_code,200)
        staff.post('/api/logout',headers=sh)
        self.assertFalse(next(p for p in admin.get('/api/admin/metrics').json['staff'] if p['role']=='staff')['presence']['connected'])

    def test_call_begin_finish_and_audit(self):
        staff,h=self.login('funcionario@demo.pdi.cl','Funcionario2026!');admin,ah=self.login('admin@demo.pdi.cl','Admin2026!')
        with base.portal.app.test_request_context():
            db=base.portal.db()
            # A dedicated provisional reception avoids modifying seeded scenarios.
            aid=db.execute("INSERT INTO appointments(date,time,office,status,code,booking_source) VALUES(?,?,?,?,?,?)",('2026-12-12','10:00','Prueba métricas','Presente','METRICS-TEST','citizen')).lastrowid
            db.execute('INSERT INTO visits(appointment_id,ticket,entered) VALUES(?,?,?)',(aid,'METRICS',base.portal.now()));db.commit()
        path=f'/api/appointments/{aid}/attention'
        self.assertEqual(staff.patch(path,json={'action':'begin'},headers=h).status_code,409)
        self.assertEqual(staff.patch(path,json={'action':'start'},headers=h).status_code,200)
        active=staff.get('/api/workload').json['active'];self.assertIsNone(active['service_started_at'])
        self.assertEqual(staff.patch(path,json={'action':'begin'},headers=h).status_code,200)
        started=staff.get('/api/workload').json['active']['service_started_at'];self.assertIsNotNone(started)
        staff.patch(path,json={'action':'begin'},headers=h)
        self.assertEqual(staff.get('/api/workload').json['active']['service_started_at'],started)
        self.assertEqual(admin.patch(path,json={'action':'finish'},headers=ah).status_code,403)
        self.assertEqual(staff.patch(path,json={'action':'finish'},headers=h).status_code,200)
        audit=admin.get('/api/admin/metrics').json['audit']
        self.assertGreaterEqual(sum(a['entity']=='appointments' and a['entity_id']==aid for a in audit),3)
        with base.portal.app.test_request_context():
            base.portal.db().execute('DELETE FROM visits WHERE appointment_id=?',(aid,));base.portal.db().execute('DELETE FROM appointments WHERE id=?',(aid,));base.portal.db().commit()

if __name__=='__main__':unittest.main()
