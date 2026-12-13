"""Supervisión operativa: cohortes explícitas, tiempos reales y datos incompletos.

Los registros de auditoría son anexados por la aplicación; no son un log
criptográficamente inmutable. No se reconstruyen tiempos históricos inexistentes.
"""
import csv
import io
import json
import math
import os
import secrets
from collections import Counter
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from flask import Response, g, jsonify, request, session

TZ = ZoneInfo('America/Santiago')
FINAL = {'Resuelta', 'Cerrada', 'Rechazada'}
# Definición del piloto, no una calificación normativa de trámites PDI.
DIGITAL_ELIGIBLE = {'viajes', 'domicilio', 'duplicado-visa', 'tarjeta-turismo',
                    'vigencia-rm', 'vigencia-regiones', 'antecedentes', 'orientacion'}


def instant(value):
    try:
        result = datetime.fromisoformat(value)
        return result.replace(tzinfo=TZ) if result.tzinfo is None else result.astimezone(TZ)
    except (ValueError, TypeError):
        return None


def duration(start, end):
    a, b = instant(start), instant(end)
    return (b-a).total_seconds()/60 if a and b and b >= a else None


def distribution(values):
    values = sorted(v for v in values if v is not None)
    def percentile(p):
        if not values:
            return None
        index = (len(values)-1)*p
        lo, hi = math.floor(index), math.ceil(index)
        return round(values[lo]+(values[hi]-values[lo])*(index-lo), 2)
    return {'n': len(values), 'median_minutes': percentile(.5), 'p90_minutes': percentile(.9)}


def presence_state(sessions, active, now):
    current = [s for s in sessions if not s['logged_out_at'] and instant(s['last_seen'])
               and 0 <= (now-instant(s['last_seen'])).total_seconds() <= 90]
    latest = max((s['last_seen'] for s in sessions), default=None)
    if not current:
        state = 'Sin conexión reciente'
    elif active:
        state = 'Atendiendo' if active.get('service_started_at') else 'Esperando llegada al mesón'
    elif any(instant(s['last_activity']) and
             0 <= (now-instant(s['last_activity'])).total_seconds() <= 300 for s in current):
        state = 'Disponible'
    else:
        state = 'Sin actividad reciente'
    return {'state': state, 'connected': bool(current), 'last_seen': latest,
            'has_attention': bool(active)}


def build_report(cases, appointments, staff, sessions, options, now):
    """Función sin acceso a BD, comprobable con eventos de tiempos conocidos."""
    start, end = options['from'], options['to']
    def matches(row):
        return (not options['type_id'] or row.get('type_id') == options['type_id']) and (
            not options['channel'] or row.get('channel') == options['channel']) and (
            not options['office'] or options['office'] in row.get('offices', []))
    # Solicitudes por apertura; atenciones por fecha programada/registrada.
    selected = [r for r in cases if start <= r['created'][:10] <= end and matches(r)]
    visits = [a for a in appointments if start <= a['date'] <= end and matches(a)]
    open_cases = [r for r in selected if r['status'] not in FINAL]
    resolved = [r for r in selected if r['status'] == 'Resuelta']
    measured = [r for r in resolved if duration(r['created'], r.get('resolved_at')) is not None]
    waits = [duration(a.get('entered'), a.get('service_started_at')) for a in visits]
    services = [duration(a.get('service_started_at'), a.get('finished')) for a in visits]
    arrival_call = [duration(a.get('entered'), a.get('called_at')) for a in visits]
    ages = [duration(r['created'], now.isoformat()) for r in open_cases]
    eligible = [r for r in resolved if r['type_id'] in DIGITAL_ELIGIBLE]
    digital = [r for r in eligible if duration(r['created'],r.get('resolved_at')) is not None and r.get('channel') == 'online'
               and not r['linked_visits'] and not r['unlinked_visits']]
    unknown = [r for r in eligible if duration(r['created'],r.get('resolved_at')) is None or r['unlinked_visits']]
    workload = []
    for person in staff:
        # Presencia y carga actual no se filtran por el período histórico.
        active = next((a for a in appointments if a['serving_by'] == person['id'] and a['status'] == 'En atención'), None)
        attended = [a for a in visits if a['serving_by'] == person['id']]
        owned = [r for r in cases if r['assigned_to'] == person['id'] and r['status'] not in FINAL and matches(r)]
        person_sessions = [s for s in sessions if s['user_id'] == person['id']]
        workload.append({'id': person['id'], 'name': person['name'], 'role': person['role'],
            'enabled': bool(person['active']), 'presence': presence_state(person_sessions, active, now),
            'open_assigned': len(owned), 'finished_attentions': sum(bool(a.get('finished')) for a in attended),
            'resolved_cases': sum(r.get('resolved_by') == person['id'] for r in resolved),
            'service_time': distribution(duration(a.get('service_started_at'), a.get('finished')) for a in attended)})
    daily = []
    day = date.fromisoformat(start)
    while day <= date.fromisoformat(end):
        key = day.isoformat()
        daily.append({'date': key, 'opened': sum(r['created'][:10] == key for r in selected),
                      'arrived': sum(a['date'] == key and bool(a.get('entered')) for a in visits),
                      'finished': sum(a['date'] == key and bool(a.get('finished')) for a in visits)})
        day += timedelta(days=1)
    return {
        'generated_at': now.isoformat(timespec='seconds'), 'timezone': str(TZ), 'demo': True,
        'filters': options,
        'counts': {'opened': len(selected), 'pending': len(open_cases), 'resolved': len(resolved),
            'rejected': sum(r['status'] == 'Rechazada' for r in selected),
            'waiting': sum(a['status'] == 'Presente' for a in visits),
            'in_attention': sum(a['status'] == 'En atención' for a in visits),
            'arrived': sum(bool(a.get('entered')) for a in visits),
            'finished': sum(bool(a.get('finished')) for a in visits),
            'not_arrived': sum(not a.get('entered') and a['status'] not in ('Cancelada', 'Finalizada')
                               and instant(a['date']+'T'+a['time']) is not None and instant(a['date']+'T'+a['time']) < now for a in visits),
            'additional_requests': sum(r['additional_count'] for r in selected),
            'cases_with_additional': sum(r['additional_count'] > 0 for r in selected),
            'repeat_visit_cases': sum(r['linked_visits'] > 1 for r in selected)},
        'times': {'waiting': distribution(waits), 'service': distribution(services),
                  'arrival_to_call': distribution(arrival_call),
                  'resolution': distribution(duration(r['created'], r.get('resolved_at')) for r in resolved)},
        'quality': {'arrivals_without_real_start': sum(bool(a.get('entered')) and not a.get('service_started_at') for a in visits),
                    'finished_without_duration': sum(bool(a.get('finished')) and duration(a.get('service_started_at'), a.get('finished')) is None for a in visits),
                    'resolved_without_timestamp': len(resolved)-len(measured),
                    'resolved_without_actor': sum(r.get('resolved_by') is None for r in resolved),
                    'unlinked_arrivals': sum(bool(a.get('entered')) and not a.get('request_id') for a in visits)},
        'pending_age': {'under_7_days': sum(v is not None and v < 7*1440 for v in ages),
                        '7_to_29_days': sum(v is not None and 7*1440 <= v < 30*1440 for v in ages),
                        '30_days_or_more': sum(v is not None and v >= 30*1440 for v in ages),
                        'unknown': sum(v is None for v in ages)},
        'digital': {'eligible_resolved': len(eligible), 'without_recorded_visit': len(digital),
                    'unknown_linkage': len(unknown),
                    'percent': round(100*len(digital)/len(eligible), 1) if eligible else None,
                    'eligible_type_ids': sorted(DIGITAL_ELIGIBLE)},
        'by_type': [{'type_id': key, 'opened': value} for key, value in sorted(Counter(r['type_id'] for r in selected).items())],
        'daily': daily, 'staff': workload,
    }


def install(ctx):
    app, auth, db, one, rows, fail, clock = (ctx[k] for k in ('app','auth','db','one','rows','fail','now'))
    c = ctx['connect'](ctx['DATA'], initialize=True)
    present = {r[0] for r in c.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name='visits'").fetchall()} if os.environ.get('DB_HOST') else {r[1] for r in c.execute('PRAGMA table_info(visits)').fetchall()}
    for name in ('called_at', 'service_started_at'):
        if name not in present:
            c.execute('ALTER TABLE visits ADD COLUMN '+name+' TEXT')
    c.executescript('''
        CREATE TABLE IF NOT EXISTS staff_presence(id INTEGER PRIMARY KEY,session_key TEXT UNIQUE,user_id INTEGER,last_seen TEXT,last_activity TEXT,logged_out_at TEXT);
        CREATE TABLE IF NOT EXISTS operational_audit(id INTEGER PRIMARY KEY,actor_id INTEGER,action TEXT,entity TEXT,entity_id INTEGER,before_json TEXT,after_json TEXT,created TEXT);
        CREATE INDEX IF NOT EXISTS operational_audit_entity ON operational_audit(entity,entity_id,id);
        CREATE INDEX IF NOT EXISTS staff_presence_user ON staff_presence(user_id);
    ''')
    c.commit(); c.close()

    def audit(actor_id, action, entity, entity_id, before, after):
        db().execute('INSERT INTO operational_audit(actor_id,action,entity,entity_id,before_json,after_json,created) VALUES(?,?,?,?,?,?,?)',
                     (actor_id,action,entity,entity_id,json.dumps(before,ensure_ascii=False),json.dumps(after,ensure_ascii=False),clock()))

    @app.before_request
    def operational_before():
        if not request.path.startswith('/api/'):
            return
        actor = ctx['actor']()
        if not actor:
            return
        if request.endpoint == 'logout':
            g.presence_logout = session.get('presence_key')
        if request.method not in ('POST','PATCH','DELETE'):
            return
        args = request.view_args or {}
        rid = args.get('rid')
        if not rid and args.get('eid') and request.path.startswith('/api/events/'):
            rid = (one('SELECT request_id FROM events WHERE id=?',(args['eid'],)) or {}).get('request_id')
        targets = [('requests',rid,'SELECT status,assigned_to FROM requests WHERE id=?'),
                   ('appointments',args.get('aid'),'''SELECT a.status,a.serving_by,v.called_at,v.service_started_at,v.finished
                     FROM appointments a LEFT JOIN visits v ON v.appointment_id=a.id WHERE a.id=?'''),
                   ('users',args.get('uid') if request.endpoint == 'admin_user' else None,'SELECT active FROM users WHERE id=?')]
        g.operational_before = [(kind,pk,query,one(query,(pk,))) for kind,pk,query in targets if pk]
        g.operational_actor = actor['id']

    @app.after_request
    def operational_after(response):
        if response.status_code < 400:
            for kind,pk,query,before in getattr(g,'operational_before',[]):
                after = one(query,(pk,))
                if before != after:
                    audit(g.operational_actor,request.endpoint,kind,pk,before,after)
            if request.endpoint == 'logout' and getattr(g,'presence_logout',None):
                db().execute('UPDATE staff_presence SET logged_out_at=? WHERE session_key=?',(clock(),g.presence_logout))
        return response

    @app.post('/api/staff/presence')
    @auth(staff=True)
    def staff_presence():
        data = request.get_json(silent=True) or {}
        if type(data.get('active',False)) is not bool:
            return fail('La señal de actividad no es válida.')
        key = session.get('presence_key')
        if not key:
            key = session['presence_key'] = secrets.token_urlsafe(24)
        current = one('SELECT id FROM staff_presence WHERE session_key=?',(key,))
        activity = clock() if data.get('active') else None
        if current:
            db().execute('UPDATE staff_presence SET last_seen=?,last_activity=COALESCE(?,last_activity),logged_out_at=NULL WHERE id=?',(clock(),activity,current['id']))
        else:
            db().execute('INSERT INTO staff_presence(session_key,user_id,last_seen,last_activity) VALUES(?,?,?,?)',(key,g.user['id'],clock(),activity))
        return jsonify(ok=True)

    def options():
        today = instant(clock()).date()
        start = request.args.get('from',str(today-timedelta(days=29)))
        end = request.args.get('to',str(today))
        try:
            a,b = date.fromisoformat(start),date.fromisoformat(end)
            if a > b or (b-a).days > 365 or b > today:
                raise ValueError()
        except ValueError:
            raise ValueError('Selecciona fechas válidas, hasta hoy y con un máximo de 366 días.')
        typ,channel,office = (request.args.get(k,'') for k in ('type_id','channel','office'))
        if typ and typ not in {x['id'] for x in ctx['CATALOG']} or channel not in ('','online','presencial') or len(office)>150:
            raise ValueError('El filtro de trámite, canal o sede no es válido.')
        return {'from':start,'to':end,'type_id':typ,'channel':channel,'office':office}

    def report():
        filters = options()
        cases = rows('SELECT id,user_id,type_id,status,assigned_to,channel,created FROM requests')
        appointments = rows('''SELECT a.id,a.request_id,a.user_id,a.date,a.time,a.office,a.status,a.serving_by,
            r.type_id,COALESCE(r.channel,'presencial') as channel,v.entered,v.called_at,v.service_started_at,v.finished
            FROM appointments a LEFT JOIN requests r ON r.id=a.request_id LEFT JOIN visits v ON v.appointment_id=a.id''')
        events = rows("SELECT id,request_id,status,created,actor_name,kind FROM events WHERE deleted_at IS NULL AND rectified_at IS NULL ORDER BY id")
        resolved_audit = rows("SELECT actor_id,entity_id,after_json,created FROM operational_audit WHERE entity='requests' ORDER BY id")
        staff = rows("SELECT id,name,role,active FROM users WHERE role IN ('staff','admin') ORDER BY name,id")
        # Agrupaciones una vez, sin N consultas por expediente.
        linked, unlinked, offices = {}, {}, {}
        for a in appointments:
            if a['request_id']:
                offices.setdefault(a['request_id'],set()).add(a['office'])
            if a['entered']:
                target,key = (linked,a['request_id']) if a['request_id'] else (unlinked,a['user_id'])
                target.setdefault(key,[]).append(a)
            a['offices'] = [a['office']]
        per_case, audits = {}, {}
        for e in events:
            per_case.setdefault(e['request_id'],[]).append(e)
        for e in resolved_audit:
            audits.setdefault(e['entity_id'],[]).append(e)
        for r in cases:
            history = per_case.get(r['id'],[])
            last = next((e for e in reversed(history) if e['status']=='Resuelta' and e['kind']=='status'),None)
            r['resolved_at'] = last['created'] if last and r['status']=='Resuelta' else None
            r['resolved_by'] = None
            if r['resolved_at']:
                audit_event = next((e for e in reversed(audits.get(r['id'],[])) if e['created']==r['resolved_at'] and json.loads(e['after_json']).get('status')=='Resuelta'),None)
                matching = [p['id'] for p in staff if p['name']==last['actor_name']]
                r['resolved_by'] = audit_event['actor_id'] if audit_event else matching[0] if len(matching)==1 else None
            r['additional_count'] = sum(e['status']=='Requiere antecedentes' or e['kind']=='requirement-added' for e in history)
            r['linked_visits'] = len(linked.get(r['id'],[]))
            # Una visita no vinculada del mismo ciudadano hace incierto el indicador digital.
            r['unlinked_visits'] = sum(duration(r['created'],a['entered']) is not None and (not r['resolved_at'] or duration(a['entered'],r['resolved_at']) is not None) for a in unlinked.get(r['user_id'],[]))
            r['offices'] = sorted(offices.get(r['id'],[])) or ['Sin sede vinculada']
        result = build_report(cases,appointments,staff,rows('SELECT user_id,last_seen,last_activity,logged_out_at FROM staff_presence'),filters,instant(clock()))
        result['offices'] = sorted({a['office'] for a in appointments}|{'Sin sede vinculada'})
        result['audit'] = rows('''SELECT o.id,o.created,o.action,o.entity,o.entity_id,o.before_json,o.after_json,u.name as actor_name
            FROM operational_audit o LEFT JOIN users u ON u.id=o.actor_id ORDER BY o.id DESC LIMIT 20''')
        return result

    @app.get('/api/admin/metrics')
    @auth(admin=True)
    def admin_metrics():
        try:
            return jsonify(report())
        except ValueError as exc:
            return fail(str(exc))

    @app.get('/api/admin/metrics/export.csv')
    @auth(admin=True)
    def admin_metrics_export():
        try:
            data = report()
        except ValueError as exc:
            return fail(str(exc))
        output = io.StringIO();writer = csv.writer(output,delimiter=';')
        writer.writerow(['Demostración académica','Sin evidencia de impacto institucional real'])
        writer.writerow(['Generado',data['generated_at']])
        writer.writerow(['Filtros',json.dumps(data['filters'],ensure_ascii=False)])
        writer.writerow(['Métrica','Valor','Muestra'])
        for key,value in data['counts'].items():writer.writerow([key,value,''])
        for key,value in data['times'].items():
            writer.writerow([key+' mediana (min)',value['median_minutes'],value['n']])
            writer.writerow([key+' p90 (min)',value['p90_minutes'],value['n']])
        for key,value in data['quality'].items():writer.writerow(['Calidad: '+key,value,''])
        for key in ('eligible_resolved','without_recorded_visit','unknown_linkage','percent'):
            writer.writerow(['Digital: '+key,data['digital'][key],''])
        return Response('\ufeff'+output.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename="metricas-pdi.csv"'})
