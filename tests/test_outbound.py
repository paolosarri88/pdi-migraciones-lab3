import json, os, unittest
from unittest import mock
import test_portal as base
import outbound


class OutboundUnit(unittest.TestCase):
    def test_presencial_certificate_message_mentions_counter_and_email(self):
        text, html = outbound.compose('Certificado disponible', 'SOL-1: puedes descargar el resultado.', 'http://x/solicitudes/1', False, True)
        self.assertIn('impreso en el mesón', text); self.assertIn('adjuntamos', html)
        _, html = outbound.compose('Documento adicional solicitado', 'Pasaporte: legible', '', True, False)
        self.assertIn('Requiere tu acción', html)


class OutboundSafety(unittest.TestCase):
    def test_demo_addresses_are_not_mailed(self):
        self.assertFalse(outbound.real_address('ciudadano@demo.pdi.cl'))
        self.assertFalse(outbound.real_address('a@example.com'))
        self.assertTrue(outbound.real_address('persona@gmail.com'))


class OutboundQueue(unittest.TestCase):
    login = base.PortalTests.login

    def test_each_notice_is_queued_for_email(self):
        citizen, h = self.login()
        with base.portal.app.test_request_context():
            uid = base.portal.one("SELECT id FROM users WHERE email='ciudadano@demo.pdi.cl'")['id']
            saved = base.portal.one('SELECT phone,notification_email FROM users WHERE id=?', (uid,))
            db = base.portal.db(); db.execute('UPDATE users SET phone=?,notification_email=? WHERE id=?', ('+56 9 1111 2222', 'aviso@correo.cl', uid)); db.commit()
        try:
            with mock.patch.dict(os.environ, {}, clear=False):
                for key in ('SMTP_HOST',):
                    os.environ.pop(key, None)
                with base.portal.app.test_request_context():
                    last = base.portal.one('SELECT COALESCE(MAX(id),0) AS m FROM notification_delivery')['m']
                    nid = base.portal.notify(uid, 'Actualización de solicitud', 'SOL-1: En revisión.', '/solicitudes/1')
                    base.portal.db().commit()
                    sent = base.portal.rows('SELECT channel,recipient,status FROM notification_delivery WHERE notification_id=? AND id>? ORDER BY channel', (nid, last))
            self.assertEqual([(s['channel'], s['recipient'], s['status']) for s in sent],
                             [('email', 'aviso@correo.cl', 'not_configured')])
            staff, hs = self.login('funcionario@demo.pdi.cl', 'Funcionario2026!')
            listed = staff.get('/api/requests/1/deliveries').json
            self.assertTrue(any(i['channel'] == 'email' for i in listed['items']))
            self.assertEqual(citizen.get('/api/requests/1/deliveries').status_code, 403)
        finally:
            with base.portal.app.test_request_context():
                db = base.portal.db(); db.execute('UPDATE users SET phone=?,notification_email=? WHERE id=?', (saved['phone'], saved['notification_email'], uid)); db.commit()

    def test_worker_sends_pending_and_records_failures(self):
        with base.portal.app.test_request_context():
            db = base.portal.db()
            ok = db.execute("INSERT INTO notification_delivery(channel,recipient,title,payload,status,created) VALUES('email','a@example.com','T',?,'pending','x')", (json.dumps({'subject': 'S', 'text': 't', 'html': '<p>t</p>'}),)).lastrowid
            bad = db.execute("INSERT INTO notification_delivery(channel,recipient,title,payload,status,created) VALUES('email','b@correo.cl','T',?,'pending','x')", (json.dumps({'subject': 'S', 'text': 't', 'html': '<p>t</p>'}),)).lastrowid
            db.commit()
        with mock.patch.object(outbound, 'send_email', side_effect=[None, RuntimeError('rechazado')]) as email:
            outbound._deliver_pending()
        self.assertEqual(email.call_count, 2)
        with base.portal.app.test_request_context():
            states = {r['id']: r['status'] for r in base.portal.rows('SELECT id,status FROM notification_delivery WHERE id IN (?,?)', (ok, bad))}
            base.portal.db().execute('DELETE FROM notification_delivery WHERE id IN (?,?)', (ok, bad)); base.portal.db().commit()
        self.assertEqual(states, {ok: 'sent', bad: 'failed'})


if __name__ == '__main__':
    unittest.main()
