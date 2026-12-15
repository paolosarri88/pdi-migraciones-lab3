"""Impacto del portal para el administrador: tiempos de emisión, verificación automática y avisos.

Solo cifras agregadas (sin datos de ciudadanos). La referencia del proceso actual por correo proviene de la
entrevista con una gestora de trámites migratorios (diciembre 2026) y se muestra como referencia, no como medición.
"""
import json
from datetime import date, datetime, timedelta
from statistics import median

REFERENCE = {
    'label': 'Proceso actual por correo electrónico',
    'vigencia': 'hasta 30 días',
    'viajes': '30 a 60 días',
    'source': 'Referencia entregada en entrevista con una gestora de trámites migratorios (dic. 2026); no es una medición del portal.',
}


def minutes_between(start, end):
    try:
        a = datetime.fromisoformat(str(start)[:19]); b = datetime.fromisoformat(str(end)[:19])
        return max(0.0, (b - a).total_seconds() / 60)
    except ValueError:
        return None


def install(ctx):
    app, auth, rows, fail, now = ctx['app'], ctx['auth'], ctx['rows'], ctx['fail'], ctx['now']
    from flask import jsonify, request

    def period():
        today = now()[:10]
        start = request.args.get('from') or (date.fromisoformat(today) - timedelta(days=89)).isoformat()
        end = request.args.get('to') or today
        date.fromisoformat(start); date.fromisoformat(end)
        if start > end:
            raise ValueError('La fecha inicial debe ser anterior a la final.')
        return start, end

    @app.get('/api/admin/impact')
    @auth(admin=True)
    def admin_impact():
        try:
            start, end = period()
        except ValueError as error:
            return fail(str(error) if 'fecha' in str(error) else 'Período no válido.')
        issued = rows("""SELECT r.channel,r.created AS opened,a.created AS decided,a.assessment FROM vigencia_actions a
                         JOIN requests r ON r.id=a.request_id
                         WHERE a.action='emitir' AND SUBSTR(a.created,1,10)>=? AND SUBSTR(a.created,1,10)<=?""", (start, end))
        times = {'online': [], 'presencial': []}
        verified = checks = 0
        for item in issued:
            elapsed = minutes_between(item['opened'], item['decided'])
            if elapsed is not None:
                times['presencial' if item['channel'] == 'presencial' else 'online'].append(elapsed)
            try:
                assessment = json.loads(item['assessment'] or '{}')
            except ValueError:
                assessment = {}
            if (assessment.get('comparison') or {}).get('lookup', {}).get('matched'):
                verified += 1
            checks += len(assessment.get('checks') or [])
        mails = rows("""SELECT status,COUNT(*) AS n FROM notification_delivery
                        WHERE channel='email' AND SUBSTR(created,1,10)>=? AND SUBSTR(created,1,10)<=? GROUP BY status""", (start, end))
        citations = rows("""SELECT status,COUNT(*) AS n FROM citation_mail
                            WHERE SUBSTR(created,1,10)>=? AND SUBSTR(created,1,10)<=? GROUP BY status""", (start, end))
        sent = sum(m['n'] for m in mails + citations if m['status'] == 'sent')
        registered = sum(m['n'] for m in mails + citations)
        all_times = times['online'] + times['presencial']
        return jsonify(
            period={'from': start, 'to': end},
            issued=len(issued),
            median_minutes=round(median(all_times), 1) if all_times else None,
            median_online_minutes=round(median(times['online']), 1) if times['online'] else None,
            median_presencial_minutes=round(median(times['presencial']), 1) if times['presencial'] else None,
            verified_with_migraciones=verified,
            automatic_checks=checks,
            emails_sent=sent,
            emails_registered=registered,
            reference=REFERENCE,
        )
