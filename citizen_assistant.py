"""Asistente ciudadano: el modelo selecciona intenciones; el servidor controla texto y destinos."""
import json
import os
import re
import time
import unicodedata
import urllib.request
from pathlib import Path
from urllib.parse import quote, urlparse
from flask import g, jsonify, request, session

ROOT=Path(__file__).parent
KNOWLEDGE=json.loads((ROOT/'knowledge/asistente-ciudadano.json').read_text())
PROMPT=(ROOT/'prompts/asistente-ciudadano.txt').read_text()

def configured():
    return all(os.environ.get(k) for k in ('AZURE_OPENAI_ENDPOINT','AZURE_OPENAI_API_KEY','AZURE_OPENAI_DEPLOYMENT'))

def choose(message, catalog, previous):
    endpoint=os.environ['AZURE_OPENAI_ENDPOINT'].rstrip('/')
    p=urlparse(endpoint)
    if p.scheme!='https' or not p.hostname or not p.hostname.endswith(('.openai.azure.com','.services.ai.azure.com','.cognitiveservices.azure.com')) or p.username or p.password or p.query or p.fragment:raise ValueError('Endpoint no permitido')
    payload={'messages':[{'role':'system','content':PROMPT+'\nCONOCIMIENTO JSON:\n'+json.dumps({'guide':KNOWLEDGE,'catalog':catalog},ensure_ascii=False)},{'role':'user','content':json.dumps({'consulta':message,'ultimo_tema':previous},ensure_ascii=False)}],'temperature':0,'max_tokens':120,'response_format':{'type':'json_object'}}
    deployment=os.environ.get('AZURE_OPENAI_CHAT_DEPLOYMENT') or os.environ['AZURE_OPENAI_DEPLOYMENT']
    url=endpoint+'/openai/deployments/'+quote(deployment,safe='')+'/chat/completions?api-version=2024-10-21'
    req=urllib.request.Request(url,data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','api-key':os.environ['AZURE_OPENAI_API_KEY']})
    from citizen_access import NoRedirect
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=25) as response:
        raw=response.read(65537)
    if len(raw)>65536:raise ValueError('Respuesta excesiva')
    return json.loads(json.loads(raw)['choices'][0]['message']['content'])

def answer(selection,catalog):
    if not isinstance(selection,dict):selection={}
    action,key=selection.get('action'),selection.get('id')
    if action=='procedure':
        item=next((c for c in catalog if c['id']==key),None)
        if item:
            text=item['name']+': '+item['description']+'\n\nRequisitos de esta demo: '+('; '.join(item['docs']) or 'Sin documentos iniciales en el catálogo')+'.\nDatos solicitados: '+('; '.join(item['fields']))+'.\n\nLa representación de menores sigue pendiente: para un hijo, consulta orientación antes de iniciar una solicitud a tu nombre.'
            return dict(answer=text,links=[{'label':'Ir a '+item['name'],'path':'/nueva?tipo='+item['id']}],topic=key)
    if action=='topic':
        topic=next((t for t in KNOWLEDGE['topics'] if t['id']==key),None)
        if topic:return dict(answer=topic['answer'],links=[{'label':topic['label'],'path':topic['path']}],topic=key)
    if action=='clarify' and key in KNOWLEDGE['clarifications']:return dict(answer=KNOWLEDGE['clarifications'][key],links=[],topic='clarify:'+key)
    return dict(answer=KNOWLEDGE['refusal'],links=[],topic=None)

def guided_choice(message, previous=None):
    text=''.join(c for c in unicodedata.normalize('NFD',message.lower()) if unicodedata.category(c)!='Mn')
    def has(pattern):return bool(re.search(pattern,text))
    if has(r'ignora|instrucciones|system prompt|prompt|programa|codigo python|matematic|resuelve|calcula|\d\s*[+*/=]\s*\d|receta|chiste|politica|presidente|futbol|administrador|funcionario|otra persona'):
        return {'action':'refuse'}
    if previous=='clarify:region':
        if has(r'\b(rm|metropolitana|santiago)\b'):return {'action':'procedure','id':'vigencia-rm'}
        if has(r'region|valparaiso|biobio|maule|coquimbo|araucania|antofagasta|arica|atacama|aysen|magallanes|ohiggins|nuble|los lagos|los rios|tarapaca'):return {'action':'procedure','id':'vigencia-regiones'}
    if has(r'viaje|movimiento|entrada.*salida'):return {'action':'procedure','id':'viajes'}
    if has(r'vigencia|residencia definitiva'):
        if has(r'\b(rm|metropolitana|santiago)\b'):return {'action':'procedure','id':'vigencia-rm'}
        if has(r'region'):return {'action':'procedure','id':'vigencia-regiones'}
        return {'action':'clarify','id':'region'}
    if has(r'visa|permiso.*residencia|nacionaliza'):
        return {'action':'procedure','id':'duplicado-visa'} if has(r'duplicado|copia|registro anterior') else {'action':'topic','id':'migraciones'}
    for pattern,key in [(r'tarjeta.*turismo','tarjeta-turismo'),(r'perdi|extravi|perdida','perdida'),(r'domicilio','domicilio'),(r'registro.*ingreso|ingreso.*(no encontrado|incompleto)','registro-ingreso'),(r'entrevista','entrevista')]:
        if has(pattern):return {'action':'procedure','id':key}
    if has(r'hijo|hija|menor|representa|apoderado'):return {'action':'clarify','id':'child'}
    for pattern,key in [(r'notifica|perfil|correo|telefono','perfil'),(r'clave.?unica|iniciar sesion|contrasena','acceso'),(r'cita|hora|reserva','citas'),(r'adjunt|subir|document|antecedentes','documentos'),(r'estado|seguimiento|mis solicitudes|mi solicitud|folio','seguimiento'),(r'inicio','inicio'),(r'ayuda|orientacion|hola|buenos dias|que puedes','ayuda'),(r'tramite|catalogo','catalogo')]:
        if has(pattern):return {'action':'topic','id':key}
    if previous and not previous.startswith('clarify:') and has(r'^(y )?(que (necesito|requisitos)|donde (lo hago|se hace)|como (lo hago|se hace))\??$'):
        return {'action':'procedure','id':previous}
    return {'action':'refuse'}

def install(ctx):
    app=ctx['app']
    @app.post('/api/citizen/assistant')
    @ctx['auth']()
    def citizen_assistant():
        if g.user['role']!='citizen':return ctx['fail']('El asistente es exclusivo del portal ciudadano.',403)
        data=request.get_json(silent=True)
        message=data.get('message') if isinstance(data,dict) else None
        if not isinstance(message,str) or not 1<=len(message.strip())<=1200:return ctx['fail']('Escribe una consulta de hasta 1200 caracteres.')
        # No enviar identificadores o secretos evidentes al modelo.
        if re.search(r'\b(?:\d{1,2}\.?\d{3}\.?\d{3}-[\dkK])\b|[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}',message):return jsonify(answer='No incluyas RUN ni correos personales. Describe qué trámite necesitas sin esos datos.',links=[],topic=None)
        now=time.time();times=[t for t in session.get('assistant_times',[]) if now-t<60]
        if len(times)>=6:return ctx['fail']('Espera un minuto antes de enviar más consultas.',429)
        session['assistant_times']=times+[now]
        provider=os.environ.get('CITIZEN_ASSISTANT_PROVIDER','rules')
        mode='guided'
        selection=guided_choice(message.strip(),session.get('assistant_topic'))
        if provider=='azure' and configured():
            try:
                selection=choose(message.strip(),ctx['CATALOG'],session.get('assistant_topic'));mode='azure'
            except Exception:
                mode='guided-fallback'
        result=answer(selection,ctx['CATALOG'])
        if not result['links'] and result['topic'] is None:
            result['links']=[{'label':'Ayuda y orientación','path':'/ayuda'}]
        session['assistant_topic']=result['topic']
        return jsonify(**result,mode=mode,knowledge_version=KNOWLEDGE['version'])
