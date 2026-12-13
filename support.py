"""Consultas humanas, separadas del chatbot; correo opcional con estado persistente."""
import os
import smtplib
import ssl
import time
from email.message import EmailMessage
from flask import g, jsonify, request, session


def mail_configured():
    return all(os.environ.get(k) for k in ('SUPPORT_ADMIN_EMAIL','SMTP_HOST','SMTP_USER','SMTP_PASSWORD','SMTP_FROM','PORTAL_PUBLIC_URL'))


def send_alert(ticket_id):
    message=EmailMessage()
    message['Subject']=f'Nueva consulta ciudadana #{ticket_id}'
    message['From']=os.environ['SMTP_FROM'];message['To']=os.environ['SUPPORT_ADMIN_EMAIL']
    message.set_content('Se recibió una consulta para atención humana. Revisa la bandeja del administrador: '+os.environ['PORTAL_PUBLIC_URL'].rstrip('/')+'/administracion#consultas-ayuda\nConsulta #'+str(ticket_id)+'\nEl contenido de la consulta se consulta tras iniciar sesión.')
    port=int(os.environ.get('SMTP_PORT','587'))
    context=ssl.create_default_context()
    if port==465:
        client=smtplib.SMTP_SSL(os.environ['SMTP_HOST'],port,timeout=12,context=context)
    elif port==587:
        client=smtplib.SMTP(os.environ['SMTP_HOST'],port,timeout=12);client.ehlo();client.starttls(context=context);client.ehlo()
    else:raise ValueError('SMTP requiere TLS en puerto 465 o 587')
    with client:
        client.login(os.environ['SMTP_USER'],os.environ['SMTP_PASSWORD']);client.send_message(message)


def install(ctx):
    app,db,one,rows,fail=(ctx[k] for k in ('app','db','one','rows','fail'))
    c=ctx['connect'](ctx['DATA'],initialize=True)
    c.executescript('''CREATE TABLE IF NOT EXISTS support_questions(id INTEGER PRIMARY KEY,user_id INTEGER,subject TEXT,question TEXT,created TEXT,reply TEXT DEFAULT '',answered TEXT,answered_by INTEGER,email_status TEXT DEFAULT 'pending');''');c.commit();c.close()

    def deliver(ticket_id):
        if not mail_configured():return 'pending'
        claimed=db().execute("UPDATE support_questions SET email_status='sending' WHERE id=? AND email_status IN ('pending','failed') RETURNING id",(ticket_id,)).fetchone();db().commit()
        if not claimed:return one('SELECT email_status FROM support_questions WHERE id=?',(ticket_id,))['email_status']
        try:send_alert(ticket_id);status='sent'
        except Exception:status='failed'
        db().execute('UPDATE support_questions SET email_status=? WHERE id=?',(status,ticket_id));db().commit()
        return status

    @app.get('/api/support/questions')
    @ctx['auth']()
    def questions():
        if g.user['role']=='citizen':
            items=rows("SELECT id,subject,question,created,reply,answered FROM support_questions WHERE user_id=? ORDER BY id DESC LIMIT 50",(g.user['id'],))
        elif g.user['role']=='admin':
            items=rows('SELECT q.*,u.name AS citizen_name FROM support_questions q JOIN users u ON u.id=q.user_id ORDER BY CASE WHEN reply=\'\' THEN 0 ELSE 1 END,id DESC LIMIT 100')
        else:return fail('Solo el administrador gestiona las consultas de ayuda.',403)
        return jsonify(items=items,email_configured=mail_configured())

    @app.post('/api/support/questions')
    @ctx['auth']()
    def ask():
        if g.user['role']!='citizen':return fail('Este formulario corresponde al portal ciudadano.',403)
        data=request.get_json(silent=True)
        if not isinstance(data,dict):return fail('Completa el formulario.')
        subject=data.get('subject');question=data.get('question')
        if not isinstance(subject,str) or not 5<=len(subject.strip())<=120 or not isinstance(question,str) or not 15<=len(question.strip())<=3000:return fail('Escribe un asunto de 5 a 120 caracteres y una pregunta de 15 a 3000 caracteres.')
        previous=session.get('support_last',0)
        if time.time()-previous<30:return fail('Espera 30 segundos antes de enviar otra pregunta.',429)
        ticket_id=db().execute('INSERT INTO support_questions(user_id,subject,question,created) VALUES(?,?,?,?)',(g.user['id'],subject.strip(),question.strip(),ctx['now']())).lastrowid
        for admin in rows("SELECT id FROM users WHERE role='admin' AND active=1"):
            ctx['notify'](admin['id'],'Nueva consulta ciudadana',f'Consulta #{ticket_id}: pendiente de respuesta humana.','/administracion#consultas-ayuda')
        db().commit();session['support_last']=time.time()
        status=deliver(ticket_id)
        return jsonify(id=ticket_id,email_status=status,ok=True),201

    @app.patch('/api/support/questions/<int:ticket_id>')
    @ctx['auth'](admin=True)
    def respond(ticket_id):
        data=request.get_json(silent=True)
        reply=data.get('reply') if isinstance(data,dict) else None
        if not isinstance(reply,str) or not 5<=len(reply.strip())<=3000:return fail('Escribe una respuesta de 5 a 3000 caracteres.')
        q=one('SELECT user_id FROM support_questions WHERE id=?',(ticket_id,))
        if not q:return fail('Consulta no encontrada.',404)
        changed=db().execute("UPDATE support_questions SET reply=?,answered=?,answered_by=? WHERE id=? AND reply='' RETURNING id",(reply.strip(),ctx['now'](),g.user['id'],ticket_id)).fetchone()
        if not changed:return fail('Esta consulta ya fue respondida. Actualiza la bandeja.',409)
        ctx['notify'](q['user_id'],'Respondieron tu pregunta',f'La consulta #{ticket_id} tiene una respuesta del equipo.','/ayuda#mis-preguntas')
        return jsonify(ok=True)

    @app.post('/api/support/questions/<int:ticket_id>/email')
    @ctx['auth'](admin=True)
    def retry_email(ticket_id):
        if not one('SELECT id FROM support_questions WHERE id=?',(ticket_id,)):return fail('Consulta no encontrada.',404)
        return jsonify(email_status=deliver(ticket_id),email_configured=mail_configured())
