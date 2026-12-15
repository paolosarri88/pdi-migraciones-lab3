"""Portal administrativo: agregados y acceso separado de la atención ciudadana."""
import csv
import io
import json
import re
import secrets
import time
from collections import Counter
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from flask import g, jsonify, request, session, Response

TZ=ZoneInfo('America/Santiago')

def install(ctx):
    app,db,rows,one,auth,fail,clock=(ctx[k] for k in ('app','db','rows','one','auth','fail','now'))
    c=ctx['connect'](ctx['DATA'],initialize=True)
    c.executescript('''CREATE TABLE IF NOT EXISTS api_daily_metrics(id INTEGER PRIMARY KEY,day TEXT,route TEXT,method TEXT,status INTEGER,hits INTEGER,total_ms REAL,max_ms REAL,UNIQUE(day,route,method,status));
    CREATE TABLE IF NOT EXISTS admin_session_metrics(id INTEGER PRIMARY KEY,session_ref TEXT UNIQUE,user_id INTEGER,role TEXT,started TEXT,ended TEXT);
    ''');c.commit();c.close()

    @app.before_request
    def administrative_access():
        if request.path.startswith('/api/'):g.api_started=time.perf_counter()
        actor=ctx['actor']()
        if request.endpoint=='logout':g.admin_logout=session.get('admin_session_ref')
        if not actor or actor['role']!='admin':return
        if not request.path.startswith('/api/') and not request.path.startswith('/simuladores/'):return
        allowed={'bootstrap','logout','profile','update_profile','notifications','staff_presence','claveunica_status','admin_info','admin_user','admin_metrics','admin_metrics_export','admin_overview','admin_overview_export','admin_queue','admin_requests','admin_impact'}
        if request.endpoint not in allowed:return fail('El administrador solo puede consultar información administrativa. La ficha, documentos y decisiones del ciudadano corresponden al funcionario.',403)
        if request.endpoint=='admin_user':
            target=one('SELECT role FROM users WHERE id=?',((request.view_args or {}).get('uid'),))
            if target and target['role']=='citizen':return fail('Las cuentas ciudadanas no se administran desde este panel.',403)

    @app.after_request
    def admin_sessions(response):
        if response.status_code<400 and request.endpoint in ('login','claveunica_demo'):
            actor=ctx['actor']()
            if actor:
                ref=secrets.token_urlsafe(24);session['admin_session_ref']=ref
                db().execute('INSERT INTO admin_session_metrics(session_ref,user_id,role,started) VALUES(?,?,?,?)',(ref,actor['id'],actor['role'],clock()))
        if response.status_code<400 and getattr(g,'admin_logout',None):db().execute('UPDATE admin_session_metrics SET ended=? WHERE session_ref=?',(clock(),g.admin_logout))
        return response

    def record_api(response):
        # Ejecuta después del commit de la petición. No guarda URL, cuerpo, IP ni credenciales.
        if not hasattr(g,'api_started') or not request.path.startswith('/api/'):return response
        try:
            elapsed=round((time.perf_counter()-g.api_started)*1000,2)
            route=str(request.url_rule) if request.url_rule else '/api/(no encontrada)'
            conn=ctx['connect'](ctx['DATA'],initialize=True)
            conn.execute('''INSERT INTO api_daily_metrics(day,route,method,status,hits,total_ms,max_ms) VALUES(?,?,?,?,1,?,?)
                ON CONFLICT(day,route,method,status) DO UPDATE SET hits=api_daily_metrics.hits+1,total_ms=api_daily_metrics.total_ms+excluded.total_ms,max_ms=CASE WHEN api_daily_metrics.max_ms>excluded.max_ms THEN api_daily_metrics.max_ms ELSE excluded.max_ms END''',(datetime.now(TZ).date().isoformat(),route,request.method,response.status_code,elapsed,elapsed))
            conn.commit();conn.close()
        except Exception:app.logger.warning('No se pudo agregar la métrica técnica de la API.')
        return response
    app.after_request_funcs.setdefault(None,[]).insert(0,record_api)

    # La respuesta antigua incluía documentos identificadores de ciudadanos.
    @auth(admin=True)
    def admin_info_safe():
        return jsonify(users=rows("SELECT id,name,email,role,active FROM users WHERE role IN ('staff','admin') ORDER BY name"),counts={t:one('SELECT COUNT(*) AS total FROM '+t)['total'] for t in ('requests','appointments','visits')},storage='Cloud SQL' if ctx['os'].environ.get('DB_HOST') else 'SQLite local')
    app.view_functions['admin_info']=admin_info_safe

    previous_notifications=app.view_functions['notifications']
    @auth()
    def admin_safe_notifications():
        if g.user['role']=='admin':return jsonify(items=[])
        return previous_notifications()
    app.view_functions['notifications']=admin_safe_notifications
    previous_metrics=app.view_functions['admin_metrics']
    @auth(admin=True)
    def admin_safe_legacy_metrics():
        response=app.make_response(previous_metrics())
        if response.status_code<400:
            payload=response.get_json()
            payload['audit']=rows("SELECT o.id,o.created,o.action,o.entity,o.entity_id,o.before_json,o.after_json,u.name AS actor_name FROM operational_audit o JOIN users u ON u.id=o.actor_id WHERE u.role IN ('staff','admin') ORDER BY o.id DESC LIMIT 20")
            return jsonify(payload)
        return response
    app.view_functions['admin_metrics']=admin_safe_legacy_metrics

    def period():
        today=datetime.now(TZ).date();start=request.args.get('from',(today-timedelta(days=89)).isoformat());end=request.args.get('to',today.isoformat())
        try:
            a,b=date.fromisoformat(start),date.fromisoformat(end)
            if b<a or b>today or (b-a).days>730:raise ValueError()
        except ValueError:raise ValueError('Elige un período válido de hasta dos años, sin fechas futuras.')
        return start,end

    def summary():
        start,end=period();channel=request.args.get('channel','');staff_id=request.args.get('staff','')
        if channel not in ('','online','presencial'):raise ValueError('Canal no válido.')
        if staff_id and not staff_id.isdigit():raise ValueError('Funcionario no válido.')
        cases=rows('SELECT id,type_id,status,channel,created,updated,assigned_to FROM requests WHERE SUBSTR(created,1,10)>=? AND SUBSTR(created,1,10)<=?',(start,end))
        if channel:cases=[r for r in cases if r['channel']==channel]
        if staff_id:cases=[r for r in cases if str(r['assigned_to'])==staff_id]
        staff=rows("SELECT id,name,email,role,active FROM users WHERE role IN ('staff','admin') ORDER BY name")
        selected_ids={r['id'] for r in cases}
        decisions=rows("SELECT request_id,action,actor_id,note,created FROM vigencia_actions WHERE SUBSTR(created,1,10)>=? AND SUBSTR(created,1,10)<=? AND action IN ('emitir','rechazar') ORDER BY id DESC",(start,end))
        if channel:decisions=[d for d in decisions if d['request_id'] in {r['id'] for r in rows('SELECT id FROM requests WHERE channel=?',(channel,))}]
        if staff_id:decisions=[d for d in decisions if str(d['actor_id'])==staff_id]
        sessions=rows('SELECT user_id,role,started,ended FROM admin_session_metrics WHERE SUBSTR(started,1,10)>=? AND SUBSTR(started,1,10)<=?',(start,end))
        if staff_id:sessions=[s for s in sessions if str(s['user_id'])==staff_id]
        visits=rows('''SELECT a.id,a.status,a.serving_by,a.date,v.entered,v.service_started_at,v.finished FROM appointments a JOIN visits v ON v.appointment_id=a.id WHERE SUBSTR(v.entered,1,10)>=? AND SUBSTR(v.entered,1,10)<=?''',(start,end))
        if staff_id:visits=[v for v in visits if str(v['serving_by'])==staff_id]
        # Visitas son llegadas físicas, no equivalen a solicitudes de canal presencial.
        presence=rows('SELECT user_id,last_seen,logged_out_at FROM staff_presence')
        current=datetime.now(TZ)
        connected=set()
        for p in presence:
            try:
                seen=datetime.fromisoformat(p['last_seen']);seen=seen.replace(tzinfo=TZ) if seen.tzinfo is None else seen.astimezone(TZ)
                if not p['logged_out_at'] and 0<=(current-seen).total_seconds()<=90:connected.add(p['user_id'])
            except (ValueError,TypeError):pass
        monthly={}
        for r in cases:
            month=r['created'][:7];bucket=monthly.setdefault(month,dict(month=month,online=0,presencial=0,other=0))
            bucket[r['channel'] if r['channel'] in ('online','presencial') else 'other']+=1
        resolved=sum(r['status']=='Resuelta' for r in cases);rejected=sum(r['status']=='Rechazada' for r in cases);closed=sum(r['status']=='Cerrada' for r in cases)
        # Motivos: categorías administrativas, sin texto libre que pueda contener datos personales.
        categories=Counter()
        for d in decisions:
            if d['action']!='rechazar':continue
            note=d['note'].lower()
            category='Documentación insuficiente' if any(w in note for w in ('document','antecedent','incomplet')) else 'Identidad o datos no coincidentes' if any(w in note for w in ('identidad','coincid','titular')) else 'Residencia o vigencia no acreditada' if any(w in note for w in ('residen','vigencia','vencid')) else 'Otro motivo administrativo'
            categories[category]+=1
        technical=rows('SELECT route,method,status,SUM(hits) AS hits,SUM(total_ms) AS total_ms,MAX(max_ms) AS max_ms FROM api_daily_metrics WHERE day>=? AND day<=? GROUP BY route,method,status ORDER BY hits DESC',(start,end))
        hits=sum(t['hits'] for t in technical);server_errors=sum(t['hits'] for t in technical if t['status']>=500);client_errors=sum(t['hits'] for t in technical if 400<=t['status']<500)
        counts=Counter(r['status'] for r in cases)
        team=[]
        for p in staff:
            if staff_id and str(p['id'])!=staff_id:continue
            events=[d for d in decisions if d['actor_id']==p['id']];issued=sum(d['action']=='emitir' for d in events)
            team.append({**p,'connected':p['id'] in connected,'sessions':sum(s['user_id']==p['id'] for s in sessions),'issued':issued,'rejected':sum(d['action']=='rechazar' for d in events),'assigned':sum(r['assigned_to']==p['id'] and r['status'] not in ('Resuelta','Rechazada','Cerrada') for r in cases),'attended':sum(bool(v['finished']) and v['serving_by']==p['id'] for v in visits)})
        reason_audit=[{'date':d['created'],'staff':next((p['name'] for p in staff if p['id']==d['actor_id']),'Funcionario no disponible'),'reason':'Motivo administrativo reservado'} for d in decisions if d['action']=='rechazar'][:30]
        # Clasificar cada rechazo sin exponer el texto libre o el expediente.
        for item,d in zip(reason_audit,[d for d in decisions if d['action']=='rechazar'][:30]):
            note=d['note'].lower();item['reason']='Documentación insuficiente' if any(w in note for w in ('document','antecedent','incomplet')) else 'Identidad o datos no coincidentes' if any(w in note for w in ('identidad','coincid','titular')) else 'Residencia o vigencia no acreditada' if any(w in note for w in ('residen','vigencia','vencid')) else 'Otro motivo administrativo (detalle reservado)'
        # Serie explícitamente ficticia; no se escribe en las tablas de ciudadanos ni solicitudes.
        illustrative=[{'month':f'2026-{i+1:02}','online':40+i*18,'presencial':220-i*13,'other':0} for i in range(12)]
        return {'generated_at':clock(),'filters':{'from':start,'to':end,'channel':channel,'staff':staff_id},'demo':True,'staff_options':[{'id':p['id'],'name':p['name']} for p in staff if p['role']=='staff'],
            'counts':{'requests':len(cases),'online':sum(r['channel']=='online' for r in cases),'presencial':sum(r['channel']=='presencial' for r in cases),'arrivals':len(visits),'resolved':resolved,'rejected':rejected,'closed':closed,'pending':len(cases)-resolved-rejected-closed,'issued':sum(d['action']=='emitir' for d in decisions),'sessions':len(sessions),'citizen_accounts':one("SELECT COUNT(*) AS n FROM users WHERE role='citizen'")['n'],'waiting_now':one("SELECT COUNT(*) AS n FROM appointments WHERE status='Presente'")['n'],'in_service_now':one("SELECT COUNT(*) AS n FROM appointments WHERE status='En atención'")['n']},
            'rates':{'approval':round(100*resolved/(resolved+rejected),1) if resolved+rejected else None,'online':round(100*sum(r['channel']=='online' for r in cases)/len(cases),1) if cases else None},
            'monthly':sorted(monthly.values(),key=lambda m:m['month']),'illustrative':illustrative,'statuses':[{'status':k,'count':v} for k,v in counts.items()],
            'staff':team,'rejection_categories':[{'reason':k,'count':v} for k,v in categories.items()],'rejections':reason_audit,
            'api':{'requests':hits,'server_errors':server_errors,'client_errors':client_errors,'success_percent':round(100*(hits-server_errors-client_errors)/hits,1) if hits else None,'average_ms':round(sum(t['total_ms'] for t in technical)/hits,1) if hits else None,'routes':technical[:25],'scope':'Peticiones observadas desde la activación de esta medición. No es un indicador de disponibilidad histórica.'}}

    def minutes_since(value,end=None):
        try:
            start=datetime.fromisoformat(value);start=start.replace(tzinfo=TZ) if start.tzinfo is None else start.astimezone(TZ)
            finish=datetime.fromisoformat(end) if end else datetime.now(TZ)
            finish=finish.replace(tzinfo=TZ) if finish.tzinfo is None else finish.astimezone(TZ)
            return round(max(0,(finish-start).total_seconds()/60),1)
        except (ValueError,TypeError):return None

    @app.get('/api/admin/queue')
    @auth(admin=True)
    def admin_queue():
        records=rows("""SELECT a.status,a.office,a.date,a.time,v.ticket,v.entered,v.called_at,v.service_started_at,u.name AS staff_name
            FROM appointments a LEFT JOIN visits v ON v.appointment_id=a.id LEFT JOIN users u ON u.id=a.serving_by
            WHERE a.status IN ('Presente','En atención') ORDER BY v.entered,a.id""")
        items=[]
        for i,r in enumerate(records):
            waiting=minutes_since(r['entered'],r['service_started_at']) if r['entered'] else None
            items.append({'ticket':r['ticket'] or 'Turno sin código '+str(i+1),'status':r['status'],'office':r['office'],
                'entered':r['entered'],'wait_minutes':waiting,'service_minutes':minutes_since(r['service_started_at']) if r['service_started_at'] else None,
                'staff':r['staff_name'] or 'Sin asignar','attention_started':bool(r['service_started_at'])})
        valid=[r['wait_minutes'] for r in items if r['wait_minutes'] is not None and not r['attention_started']]
        return jsonify(generated_at=clock(),items=items,counts={'waiting':sum(not r['attention_started'] for r in items),'in_service':sum(r['attention_started'] for r in items),'over_30_minutes':sum(v>=30 for v in valid),'longest_wait_minutes':max(valid) if valid else None},alert_minutes=30,readonly=True)

    @app.get('/api/admin/requests')
    @auth(admin=True)
    def admin_requests():
        channel=request.args.get('channel','');status=request.args.get('status','');query=request.args.get('q','').strip().lower()
        if channel not in ('','online','presencial'):return fail('Canal no válido.')
        if status and status not in ctx['STATUSES'] and status!='Esperando respuesta del ciudadano':return fail('Estado no válido.')
        try:page=max(1,int(request.args.get('page','1')))
        except ValueError:return fail('Página no válida.')
        cases=rows("""SELECT r.id,r.folio,r.type_id,r.status,r.channel,r.created,r.updated,u.name AS staff
            FROM requests r LEFT JOIN users u ON u.id=r.assigned_to ORDER BY r.created DESC,r.id DESC""")
        result=[]
        for r in cases:
            if channel and r['channel']!=channel or status and r['status']!=status:continue
            if query and query not in (' '.join([r['folio'] or '',r['type_id'],r['status'],r['staff'] or ''])).lower():continue
            age=minutes_since(r['created']);unchanged=minutes_since(r['updated'])
            final=r['status'] in ('Resuelta','Rechazada','Cerrada')
            result.append({'folio':r['folio'],'type_id':r['type_id'],'status':r['status'],'channel':r['channel'],'created':r['created'],'last_update':r['updated'],
                'staff':r['staff'] or 'Sin asignar','age_minutes':age,'unchanged_minutes':unchanged,'pending_minutes':None if final else age,'final':final})
        pending=[r for r in result if not r['final']]
        return jsonify(generated_at=clock(),readonly=True,items=result[(page-1)*30:page*30],page=page,total=len(result),pages=max(1,(len(result)+29)//30),counts={'total':len(result),'pending':len(pending),'over_7_days':sum(r['age_minutes'] is not None and r['age_minutes']>=10080 for r in pending),'unassigned':sum(r['staff']=='Sin asignar' for r in pending)},filters={'channel':channel,'status':status,'q':query})

    @app.get('/api/admin/overview')
    @auth(admin=True)
    def admin_overview():
        try:return jsonify(summary())
        except ValueError as e:return fail(str(e))

    @app.get('/api/admin/overview/export.csv')
    @auth(admin=True)
    def admin_overview_export():
        try:data=summary()
        except ValueError as e:return fail(str(e))
        output=io.StringIO();writer=csv.writer(output,delimiter=';');writer.writerow(['Métricas de uso de la demo','Sin datos personales de ciudadanos'])
        writer.writerow(['Desde',data['filters']['from'],'Hasta',data['filters']['to']]);writer.writerow(['Métrica','Valor'])
        for k,v in data['counts'].items():writer.writerow([k,v])
        writer.writerow([]);writer.writerow(['Mes','Online','Presencial','Sin canal'])
        for r in data['monthly']:writer.writerow([r['month'],r['online'],r['presencial'],r['other']])
        return Response('\ufeff'+output.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename="administracion-agregados.csv"'})
