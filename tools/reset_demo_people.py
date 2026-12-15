"""Deja en cero a las personas de la demo (por defecto Ana y Paolo) para grabar el video desde el inicio.

Uso (con el servidor detenido o andando; solo SQLite local):
    PDI_DATA_DIR=/ruta/a/datos python tools/reset_demo_people.py            # Ana y Paolo
    PDI_DATA_DIR=/ruta/a/datos python tools/reset_demo_people.py 264008891  # solo un RUN
    ... reset_demo_people.py --metricas   # además reinicia la telemetría de la API del panel de administración

Antes de borrar copia la base a portal.sqlite3.respaldo-<fecha>. Borra la cuenta y todo lo que cuelga de
ella: solicitudes, documentos, citas, llegadas al tótem, avisos, envíos de correo y la ficha institucional.
No toca el registro simulado de Migraciones (las resoluciones siguen consultables) ni a otras personas.
Al volver a entrar con ClaveÚnica simulada la cuenta se crea de nuevo, vacía.
"""
import os
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

DEFAULT_RUNS = ['DEMOCU001', '264008891']  # Ana Ciudadana Demo, Paolo Sarri Pino


def norm(value):
    return ''.join(c for c in str(value or '').upper() if c.isalnum())


def main(runs, metrics=False):
    data = Path(os.environ.get('PDI_DATA_DIR', Path(__file__).resolve().parents[1] / 'data'))
    path = data / 'portal.sqlite3'
    if not path.exists():
        sys.exit(f'No existe {path}')
    backup = path.with_name(f'portal.sqlite3.respaldo-{datetime.now():%Y%m%d-%H%M%S}')
    source = sqlite3.connect(path)
    with sqlite3.connect(backup) as target:
        source.backup(target)
    source.close()
    c = sqlite3.connect(path)
    c.execute('PRAGMA foreign_keys=OFF')
    tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    users = [r for r in c.execute("SELECT id,name,demo_run,document FROM users WHERE role='citizen'")
             if norm(r[2]) in runs or norm(r[3]) in runs]
    if not users:
        print('No hay cuentas con esos RUN; no se borró nada.'); return
    uids = [u[0] for u in users]

    def ids(sql, values):
        if not values:
            return []
        return [r[0] for r in c.execute(sql.format(','.join('?' * len(values))), values)]

    rids = ids('SELECT id FROM requests WHERE user_id IN ({})', uids)
    aids = ids('SELECT id FROM appointments WHERE user_id IN ({})', uids) + ids('SELECT id FROM appointments WHERE request_id IN ({})', rids)
    aids = sorted(set(aids))
    vids = ids('SELECT id FROM visits WHERE appointment_id IN ({})', aids)
    eids = ids('SELECT id FROM events WHERE request_id IN ({})', rids)
    dids = ids('SELECT id FROM documents WHERE request_id IN ({})', rids)
    nids = ids('SELECT id FROM notifications WHERE user_id IN ({})', uids)

    def delete(table, column, values):
        if table in tables and values:
            cur = c.execute(f'DELETE FROM {table} WHERE {column} IN ({",".join("?" * len(values))})', values)
            return cur.rowcount
        return 0

    plan = [('event_edits', 'event_id', eids), ('action_history', 'request_id', rids), ('events', 'request_id', rids),
            ('document_extractions', 'document_id', dids), ('documents', 'request_id', rids),
            ('extra_requirements', 'request_id', rids), ('vigencia_actions', 'request_id', rids),
            ('citation_mail', 'appointment_id', aids), ('appointment_changes', 'appointment_id', aids),
            ('appointment_code_aliases', 'appointment_id', aids), ('reception_captures', 'visit_id', vids),
            ('reception_captures', 'user_id', uids), ('visits', 'appointment_id', aids), ('appointments', 'id', aids),
            ('notification_deliveries', 'notification_id', nids), ('notification_delivery', 'user_id', uids),
            ('notifications', 'user_id', uids), ('support_questions', 'user_id', uids), ('query_log', 'user_id', uids),
            ('institutional', 'user_id', uids), ('federated_identities', 'user_id', uids),
            ('requests', 'id', rids), ('users', 'id', uids)]
    removed = {}
    for table, column, values in plan:
        n = delete(table, column, values)
        if n:
            removed[table] = removed.get(table, 0) + n
    if metrics and 'api_daily_metrics' in tables:
        removed['api_daily_metrics'] = c.execute('DELETE FROM api_daily_metrics').rowcount
    c.commit(); c.close()
    print('Respaldo:', backup)
    for u in users:
        print(f'Borrada la cuenta {u[1]} (RUN {u[2]}).')
    print('Registros borrados:', ', '.join(f'{k} {v}' for k, v in removed.items()))


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a != '--metricas']
    main([norm(r) for r in args] or DEFAULT_RUNS, metrics='--metricas' in sys.argv[1:])
