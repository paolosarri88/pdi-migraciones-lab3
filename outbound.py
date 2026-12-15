"""Avisos al ciudadano por correo electrónico (SMTP, p. ej. Gmail).

Cada aviso del portal (`notify`) se copia a una cola `notification_delivery`. Un hilo de fondo la
envía después de que la acción quedó guardada, para que el portal no espere al proveedor. Sin
credenciales configuradas el envío queda registrado como "sin configurar" y no se reintenta.

Configuración (variables de entorno o archivo `.env` en la raíz, que git y Docker ignoran):
  SMTP_HOST, SMTP_PORT (587 o 465), SMTP_USER, SMTP_PASSWORD, SMTP_FROM, PORTAL_PUBLIC_URL
"""
import base64
import html
import json
import os
import re
import smtplib
import ssl
import threading
import time
from email.message import EmailMessage
from pathlib import Path

ROOT = Path(__file__).parent
# Avisos que piden una acción a la persona; el resto solo informa.
ACTION_TITLES = {'Documento adicional solicitado', 'Citación programada', 'Nueva cita programada'}
# La citación tiene su propio correo detallado (vigencia_rm.citation_mail); no se duplica aquí.
EMAIL_HANDLED_ELSEWHERE = {'Citación programada'}

_ctx = {}
_wake = threading.Event()
_worker = None


def load_env_file(path=ROOT / '.env'):
    if os.environ.get('PDI_LOAD_DOTENV') == '0' or not path.exists():
        return
    for line in path.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


FICTITIOUS_DOMAINS = ('demo.pdi.cl', 'example.com', 'example.org', 'example.test')


def real_address(email):
    """Las cuentas de demostración usan dominios inexistentes: enviarles solo genera rebotes."""
    domain = str(email or '').rsplit('@', 1)[-1].lower()
    return '@' in str(email or '') and not (domain in FICTITIOUS_DOMAINS or domain.endswith(('.test', '.invalid', '.example', '.localhost')))


def email_ready():
    return all(os.environ.get(k) for k in ('SMTP_HOST', 'SMTP_USER', 'SMTP_PASSWORD', 'SMTP_FROM'))


def send_email(recipient, subject, text, html_body, attachment=None):
    message = EmailMessage()
    message['From'] = os.environ['SMTP_FROM']
    message['To'] = recipient
    message['Subject'] = subject
    message.set_content(text)
    message.add_alternative(html_body, subtype='html')
    if attachment:
        message.add_attachment(base64.b64decode(attachment['data']), maintype='application', subtype='pdf', filename=attachment['name'])
    port = int(os.environ.get('SMTP_PORT', '587'))
    tls = ssl.create_default_context()
    if port == 465:
        client = smtplib.SMTP_SSL(os.environ['SMTP_HOST'], port, timeout=15, context=tls)
    else:
        client = smtplib.SMTP(os.environ['SMTP_HOST'], port, timeout=15)
        client.ehlo(); client.starttls(context=tls); client.ehlo()
    with client:
        client.login(os.environ['SMTP_USER'], os.environ['SMTP_PASSWORD'])
        client.send_message(message)


def email_html(title, paragraphs, link, action):
    rows = ''.join(f'<p style="margin:0 0 14px;font-size:15px;line-height:1.55;color:#202e3b">{html.escape(p)}</p>' for p in paragraphs)
    flag = ('<p style="margin:0 0 16px;padding:10px 12px;background:#fff5df;border-left:3px solid #d49830;font-size:14px;color:#202e3b"><strong>Requiere tu acción.</strong> Ingresa al portal para continuar.</p>'
            if action else '')
    button = (f'<p style="margin:22px 0 6px"><a href="{html.escape(link)}" style="display:inline-block;background:#102c49;color:#fff;text-decoration:none;padding:12px 20px;border-radius:3px;font-weight:bold;font-size:15px">Ver en el portal</a></p>'
              if link else '')
    return (
        '<!doctype html><html lang="es"><body style="margin:0;background:#f5f6f7;font-family:Arial,Helvetica,sans-serif">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f5f6f7;padding:24px 0"><tr><td align="center">'
        '<table role="presentation" width="560" cellpadding="0" cellspacing="0" style="background:#fff;border:1px solid #dce1e5;border-radius:5px;overflow:hidden">'
        '<tr><td style="background:#00234c;padding:18px 24px;border-bottom:3px solid #f2b705"><span style="color:#fff;font-size:22px;font-weight:bold;letter-spacing:.5px">PDI</span>'
        '<span style="color:#fff;font-size:15px;margin-left:12px">Trámites</span></td></tr>'
        f'<tr><td style="padding:26px 24px 22px"><h1 style="margin:0 0 16px;font-size:21px;color:#102c49">{html.escape(title)}</h1>{flag}{rows}{button}</td></tr>'
        '<tr><td style="padding:14px 24px;background:#f5f6f7;font-size:12px;color:#64717d">Portal académico de demostración. No corresponde a una comunicación oficial de la PDI.</td></tr>'
        '</table></td></tr></table></body></html>')


def compose(title, body, link, action, presencial_certificate):
    paragraphs = [body]
    if presencial_certificate:
        paragraphs = [body.split(':')[0] + ': tu certificado fue firmado durante tu atención presencial.',
                      'Te lo entregamos impreso en el mesón y además lo adjuntamos a este correo. También queda disponible en tu portal.']
    text = '\n\n'.join(paragraphs + ([f'Revisa el detalle en tu portal: {link}'] if link else []) + ['Portal académico de demostración. No corresponde a una comunicación oficial de la PDI.'])
    return text, email_html(title, paragraphs, link, action)


def queue(nid, uid, title, body, target):
    """Se llama dentro de notify(): registra los envíos en la misma transacción que el aviso."""
    one, db, app = _ctx['one'], _ctx['db'], _ctx['app']
    u = one("SELECT role,auth_source,email,notification_email FROM users WHERE id=? AND active=1", (uid,))
    if not u or u['role'] != 'citizen':
        return
    from flask import has_request_context, request
    base = os.environ.get('PORTAL_PUBLIC_URL', '').rstrip('/') or (request.url_root.rstrip('/') if has_request_context() else '')
    link = base + target if base and target else ''
    action = title in ACTION_TITLES or 'accion=' in (target or '')
    match = re.match(r'/solicitudes/(\d+)', target or '')
    record = one('SELECT id,folio,channel FROM requests WHERE id=?', (int(match[1]),)) if match else None
    presencial_certificate = title == 'Certificado disponible' and bool(record) and record.get('channel') == 'presencial'
    attachment = None
    if title == 'Certificado disponible' and record and has_request_context():
        try:
            response = app.make_response(app.view_functions['certificate'](record['id']))
            if response.status_code == 200:
                response.direct_passthrough = False
                attachment = {'name': 'certificado-' + record['folio'] + '.pdf', 'data': base64.b64encode(response.get_data()).decode()}
        except Exception:
            attachment = None
    text, html_body = compose(title, body, link, action, presencial_certificate)
    email = u['notification_email'] or (u['email'] if (u.get('auth_source') or 'demo') == 'demo' else '')
    created = _ctx['now']()
    plans = []
    if email and not real_address(email):
        email = ''
    if email and title not in EMAIL_HANDLED_ELSEWHERE:
        plans.append(('email', email, json.dumps({'subject': 'PDI Trámites · ' + title, 'text': text, 'html': html_body, 'attachment': attachment}, ensure_ascii=False), email_ready()))
    for channel, recipient, payload, ready in plans:
        db().execute('INSERT INTO notification_delivery(notification_id,user_id,request_id,channel,recipient,title,payload,status,created) VALUES(?,?,?,?,?,?,?,?,?)',
                     (nid, uid, record['id'] if record else None, channel, recipient, title, payload, 'pending' if ready else 'not_configured', created))
    if any(ready for *_, ready in plans):
        _start_worker()
        _wake.set()


def _deliver_pending():
    connect, data_dir, now = _ctx['connect'], _ctx['DATA'], _ctx['now']
    c = connect(data_dir)
    try:
        pending = c.execute("SELECT id,channel,recipient,payload FROM notification_delivery WHERE status='pending' ORDER BY id LIMIT 10").fetchall()
        for row in pending:
            did, channel, recipient, payload = row[0], row[1], row[2], row[3]
            claimed = c.execute("UPDATE notification_delivery SET status='sending' WHERE id=? AND status='pending'", (did,))
            c.commit()
            if getattr(claimed, 'rowcount', 1) == 0:
                continue
            content = json.loads(payload)
            try:
                if channel == 'email':
                    send_email(recipient, content['subject'], content['text'], content['html'], content.get('attachment'))
                c.execute("UPDATE notification_delivery SET status='sent',sent_at=?,error=NULL WHERE id=?", (now(), did))
            except Exception as error:
                c.execute("UPDATE notification_delivery SET status='failed',error=? WHERE id=?", (str(error)[:300], did))
            c.commit()
    finally:
        c.close()


def _run():
    while True:
        _wake.wait(timeout=20)
        _wake.clear()
        time.sleep(1)  # deja que la petición que encoló confirme su transacción
        try:
            _deliver_pending()
        except Exception:
            pass


def _start_worker():
    global _worker
    if _worker is None or not _worker.is_alive():
        _worker = threading.Thread(target=_run, name='pdi-outbound', daemon=True)
        _worker.start()


def install(ctx):
    load_env_file()
    for key in ('app', 'one', 'db', 'rows', 'now', 'connect', 'DATA', 'auth', 'fail'):
        _ctx[key] = ctx[key]
    app, auth, rows, fail, one = ctx['app'], ctx['auth'], ctx['rows'], ctx['fail'], ctx['one']
    c = ctx['connect'](ctx['DATA'], initialize=True)
    c.execute('CREATE TABLE IF NOT EXISTS notification_delivery(id INTEGER PRIMARY KEY,notification_id INTEGER,user_id INTEGER,request_id INTEGER,channel TEXT,recipient TEXT,title TEXT,payload TEXT,status TEXT,error TEXT,created TEXT,sent_at TEXT)')
    c.commit(); c.close()

    @app.get('/api/requests/<int:rid>/deliveries')
    @auth(staff=True)
    def request_deliveries(rid):
        if not one('SELECT id FROM requests WHERE id=?', (rid,)):
            return fail('Solicitud no encontrada.', 404)
        items = rows('SELECT id,channel,recipient,title,status,error,created,sent_at FROM notification_delivery WHERE request_id=? ORDER BY id DESC LIMIT 30', (rid,))
        return {'items': items, 'email_configured': email_ready()}

    import vigencia_rm
    original_citation = vigencia_rm.send_citation

    def send_citation_to_real_address(recipient, subject, body):
        if not real_address(recipient):
            raise ValueError('Dirección de demostración: no se envía para evitar rebotes.')
        return original_citation(recipient, subject, body)
    vigencia_rm.send_citation = send_citation_to_real_address

    if email_ready():
        _start_worker()
        _wake.set()
