"""Carga manualmente una referencia SERMIG simulada en una base LOCAL.

No ejecutar con datos personales en un repositorio ni inferir vigencia real.
Uso: python tools/import_migration_demo.py --data-dir /ruta/privada --record /ruta/registro.json
"""
import argparse
import json
import sqlite3
import unicodedata
from datetime import datetime,timezone
from pathlib import Path

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir',required=True);parser.add_argument('--record',required=True)
    args=parser.parse_args();record=json.loads(Path(args.record).read_text())
    required=('resolution','personal_id','holder_name','birth_date','permit','status','provenance')
    if not isinstance(record,dict) or any(not str(record.get(k,'')).strip() for k in required):raise SystemExit('Faltan campos de la referencia de demostración.')
    if record['status'] not in ('vigente','revocada','no vigente'):raise SystemExit('Estado de demostración no válido.')
    datetime.strptime(record['birth_date'],'%Y-%m-%d')
    key=''.join(c for c in unicodedata.normalize('NFD',record['resolution'].upper()) if c.isalnum())
    path=Path(args.data_dir)/'portal.sqlite3'
    if not path.is_file():raise SystemExit('La base local debe existir y haber iniciado el portal con esta versión.')
    with sqlite3.connect(path) as database:
        database.execute('INSERT INTO migration_registry(resolution_key,internal_id,payload,created) VALUES(?,?,?,?)',(key,str(record.get('internal_id','')),json.dumps(record,ensure_ascii=False),datetime.now(timezone.utc).isoformat()))
    print('Referencia de demostración cargada en la base local. No es una consulta a SERMIG real.')

if __name__=='__main__':main()
