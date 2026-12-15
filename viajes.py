"""Certificado de viajes según el formulario de la PDI (solicitud-certificado-de-viajes, marzo 2024).

El formulario oficial pide datos personales, tipo de residencia, fecha de ingreso (solo extranjeros),
el período a certificar (registros desde 1981) y la institución donde se presentará. El portal pide lo
mismo; el contacto se toma de la cuenta. Las instituciones con un nombre adicional (aduana o país)
exigen ese detalle.
"""
import re
from datetime import date
from flask import request, jsonify, g

RESIDENCE_TYPES = ['Chilena', 'Temporaria', 'Sujeta a contrato', 'Estudiante', 'Permanencia definitiva', 'Otro']
INSTITUTIONS = [
    'Trámites particulares',
    'Servicio Nacional de Aduanas',
    'Fondo de Solidaridad e Inversión Social (FOSIS)',
    'Instituto de Previsión Social (IPS)',
    'Embajada o consulado extranjero en Chile',
    'Embajada o consulado de Chile en el extranjero',
    'Agencia Nacional de Investigación y Desarrollo (ANID, ex CONICYT)',
    'Servicio Nacional de Migraciones · nacionalización (ingreso siendo menor de edad)',
]
# Institución -> qué detalle debe indicar la persona.
DETAIL_REQUIRED = {
    'Servicio Nacional de Aduanas': 'Indica el nombre de la aduana.',
    'Embajada o consulado extranjero en Chile': 'Indica el país de la embajada o consulado.',
    'Embajada o consulado de Chile en el extranjero': 'Indica el país donde se presentará.',
}
FIELDS = ['Comuna', 'Documento de identidad', 'Tipo de residencia', 'Fecha de ingreso al país',
          'Viajes desde', 'Viajes hasta', 'Institución donde se presentará', 'Detalle de la institución']
OPTIONAL = {'Fecha de ingreso al país', 'Detalle de la institución'}
FIRST_RECORD = '1981-01-01'


def parse_day(value):
    value = str(value or '').strip()
    match = re.fullmatch(r'(\d{2})/(\d{2})/(\d{4})', value)
    if match:
        value = f'{match[3]}-{match[2]}-{match[1]}'
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        return ''


def validate(details, today):
    """Devuelve (detalles normalizados, error). Las fechas quedan en ISO."""
    clean = {k: str(v).strip() for k, v in details.items()}
    missing = [k for k in FIELDS if k not in OPTIONAL and not clean.get(k)]
    if missing:
        return None, 'Completa: ' + ', '.join(missing) + '.'
    if clean['Tipo de residencia'] not in RESIDENCE_TYPES:
        return None, 'Selecciona un tipo de residencia de la lista.'
    if clean['Institución donde se presentará'] not in INSTITUTIONS:
        return None, 'Selecciona la institución donde presentarás el certificado.'
    hint = DETAIL_REQUIRED.get(clean['Institución donde se presentará'])
    if hint and not clean.get('Detalle de la institución'):
        return None, hint
    if not hint:
        clean.pop('Detalle de la institución', None)
    for key in ('Viajes desde', 'Viajes hasta'):
        clean[key] = parse_day(clean[key])
        if not clean[key]:
            return None, f'{key}: usa el formato DD/MM/AAAA.'
    if clean['Viajes desde'] < FIRST_RECORD:
        return None, 'La PDI certifica registros desde el 01/01/1981.'
    if clean['Viajes hasta'] > today:
        return None, 'El período no puede terminar después de hoy.'
    if clean['Viajes desde'] > clean['Viajes hasta']:
        return None, 'La fecha "desde" debe ser anterior a la fecha "hasta".'
    if clean['Tipo de residencia'] == 'Chilena':
        clean.pop('Fecha de ingreso al país', None)
    else:
        clean['Fecha de ingreso al país'] = parse_day(clean.get('Fecha de ingreso al país'))
        if not clean['Fecha de ingreso al país']:
            return None, 'Indica tu fecha de ingreso al país (solo extranjeros), en formato DD/MM/AAAA.'
        if clean['Fecha de ingreso al país'] > today:
            return None, 'La fecha de ingreso al país no puede ser futura.'
    return clean, ''


def install(ctx):
    app, fail, now, auth = ctx['app'], ctx['fail'], ctx['now'], ctx['auth']
    item = next(x for x in ctx['CATALOG'] if x['id'] == 'viajes')
    item['fields'] = FIELDS.copy()
    # Formulario oficial: chilenos adjuntan pasaporte o cédula; extranjeros, además, su visa de residencia.
    item['docs'] = ['Documento de identidad', 'Visa de residencia (solo extranjeros)']
    item['description'] = ('Certifica los registros de entrada y salida del país de chilenos o extranjeros, '
                           'desde 1981 a la fecha. Trámite gratuito.')
    item['source'] = 'https://www.pdichile.cl/docs/default-source/pdf/solicitud-certificado-de-viajes_mar_2024.pdf'

    old_create = app.view_functions['create_request']

    @auth()
    def create_viajes_request():
        data = request.get_json(silent=True) or {}
        if not isinstance(data, dict) or data.get('type_id') != 'viajes' or g.user['role'] != 'citizen':
            return old_create()
        details = data.get('details')
        if not isinstance(details, dict):
            return fail('Completa los antecedentes del certificado de viajes.')
        clean, error = validate(details, now()[:10])
        if error:
            return fail(error)
        details.clear()
        details.update(clean)
        return old_create()
    app.view_functions['create_request'] = create_viajes_request

    old_presential = app.view_functions['create_presential']

    @auth(staff=True)
    def create_viajes_presential(uid):
        # En el mesón se aplican las mismas reglas; el funcionario completa los datos con la persona presente.
        data = request.get_json(silent=True) or {}
        if not isinstance(data, dict) or data.get('type_id') != 'viajes':
            return old_presential(uid)
        nested = isinstance(data.get('details'), dict)
        details = data['details'] if nested else {k[7:]: v for k, v in data.items() if k.startswith('detail:')}
        clean, error = validate(details, now()[:10])
        if error:
            return fail(error)
        if nested:
            details.clear()
            details.update(clean)
        else:
            for key in [k for k in data if k.startswith('detail:')]:
                data.pop(key)
            data.update({'detail:' + k: v for k, v in clean.items()})
        return old_presential(uid)
    app.view_functions['create_presential'] = create_viajes_presential

    @app.get('/api/viajes/options')
    def viajes_options():
        return jsonify(residence_types=RESIDENCE_TYPES, institutions=INSTITUTIONS,
                       detail_required=DETAIL_REQUIRED, first_record=FIRST_RECORD)
