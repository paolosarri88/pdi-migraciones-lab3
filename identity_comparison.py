"""Compara fuentes independientes; no autentica documentos ni consulta SERMIG real."""
import unicodedata
from itertools import combinations

def canonical(value):
    return ''.join(c for c in unicodedata.normalize('NFD',str(value or '').upper()) if c.isalnum())

def permit(value):
    value=canonical(value)
    return 'DEFINITIVA' if value in ('PERMANENCIADEFINITIVA','RESIDENCIADEFINITIVA') else value

def compare_sources(owner,details,documents,registry=None):
    sources=[('account','Cuenta',{'personal_id':owner.get('demo_run','')}),('form','Formulario',{'name':(str(details.get('Nombres',''))+' '+str(details.get('Apellidos',''))).strip(),'birth_date':details.get('Fecha de nacimiento','')})]
    for d in documents:
        if not d.get('matches') or d.get('rejected'):continue
        f=d.get('fields',{});expected=d.get('expected','')
        if expected=='identity-back':values={'name':d.get('mrz_holder',''),'permit':f.get('visa','')};key='back';title='Cédula · reverso'
        elif expected.startswith('identity'):values={k:f.get(k,'') for k in ('name','personal_id','birth_date')};key='front';title='Cédula'
        else:values={k:f.get(k,'') for k in ('name','personal_id','permit')};key='residence';title='Resolución o tarjeta'
        sources.append((key,title,values))
    if registry:sources.append(('registry','Migraciones',{'name':registry.get('holder_name',''),'personal_id':registry.get('personal_id',''),'birth_date':registry.get('birth_date',''),'permit':registry.get('permit','')}))
    result=[];labels={'name':'Nombre y apellidos','personal_id':'RUN','birth_date':'Nacimiento','permit':'Tipo de residencia'}
    for (ka,ta,a),(kb,tb,b) in combinations(sources,2):
        for field in a.keys() & b.keys():
            if not a[field] or not b[field]:continue
            normalizer=permit if field=='permit' else canonical
            ok=normalizer(a[field])==normalizer(b[field])
            result.append({'title':f'{labels[field]} · {ta} ↔ {tb}','field':field,'sources':[ka,kb],'ok':ok,'citizen':ka!='registry' and kb!='registry','reason':f'{labels[field]} '+('coincide' if ok else 'no coincide')+f' entre {ta} y {tb}.','values':[a[field],b[field]]})
    return result
