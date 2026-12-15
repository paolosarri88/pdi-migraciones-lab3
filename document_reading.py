"""Extracción local: texto de PDF y OCR de páginas sin texto. No transmite archivos."""
import functools
import os
import platform
import shutil
import subprocess
from pathlib import Path

def extra_passes(png):
    """Gris ampliado (psm 6) y blanco y negro (psm 3): Tesseract confunde distinto cada versión de la imagen."""
    try:
        import cv2, numpy
        gray=cv2.imdecode(numpy.frombuffer(png,numpy.uint8),cv2.IMREAD_GRAYSCALE)
        if gray is None:return []
        scale=min(2.0,2400/max(gray.shape))
        if scale>1:gray=cv2.resize(gray,None,fx=scale,fy=scale,interpolation=cv2.INTER_CUBIC)
        binary=cv2.threshold(gray,0,255,cv2.THRESH_BINARY+cv2.THRESH_OTSU)[1]
        texts=[]
        for image,psm in ((gray,'6'),(binary,'3')):
            process=subprocess.run(['tesseract','stdin','stdout','-l','spa+eng','--psm',psm],input=cv2.imencode('.png',image)[1].tobytes(),
                                   capture_output=True,timeout=90,env={**os.environ,'OMP_THREAD_LIMIT':'1'})
            if not process.returncode:texts.append(process.stdout.decode('utf-8',errors='replace')[:50000])
        return texts
    except Exception:
        return []

@functools.lru_cache(maxsize=24)
def read_document(raw, mime):
    import pymupdf
    result={'text':'','method':'Sin lectura','error':'','pages':[]}
    try:
        document=pymupdf.open(stream=raw)
        if document.is_encrypted or document.page_count>10:
            result['error']='Archivo protegido o con más de 10 páginas.';return result
        for page in document:
            text=page.get_text() if document.is_pdf else ''
            method='Texto PDF'
            if not text.strip():
                zoom=max(0.5,min(2,2400/max(page.rect.width,page.rect.height,1)));image=page.get_pixmap(matrix=pymupdf.Matrix(zoom,zoom))
                png=image.tobytes('png')
                if shutil.which('tesseract'):
                    command=['tesseract','stdin','stdout','-l','spa+eng','--psm','3'];method='OCR local · Tesseract'
                elif platform.system()=='Darwin' and shutil.which('swift'):
                    command=['swift',str(Path(__file__).parent/'tools/ocr.swift')];method='OCR local · Apple Vision'
                else:
                    result['error']='OCR no disponible en este entorno.';text='';method='Sin lectura';command=None
                if command:
                    process=subprocess.run(command,input=png,capture_output=True,timeout=90,env={**os.environ,'OMP_THREAD_LIMIT':'1'})
                    if process.returncode:result['error']='El motor OCR no pudo procesar la página.';text=''
                    else:text=process.stdout.decode('utf-8',errors='replace')[:50000]
                    if text and command[0]=='tesseract' and not document.is_pdf:
                        # Fotos: lecturas adicionales con otro preprocesamiento; los campos toman la primera lectura válida.
                        text+=''.join('\n\n'+extra for extra in extra_passes(png))
            result['pages'].append({'text':text,'method':method})
        result['text']='\n'.join(p['text'] for p in result['pages'])[:100000]
        result['method']=' + '.join(dict.fromkeys(p['method'] for p in result['pages']))
        if not result['text'].strip() and not result['error']:result['error']='No se encontró texto legible; revisa nitidez, orientación y caras completas.'
        document.close()
    except subprocess.TimeoutExpired:result['error']='La lectura OCR superó el tiempo disponible.'
    except Exception:result['error']='Archivo dañado o formato no legible.'
    return result

def fields_from_text(text):
    import re
    def labelled(labels):
        match=re.search(r'(?im)^\s*(?:'+labels+r')(?!\w)\s*:?\s*([^\n]+)',text)
        return match.group(1).strip() if match else ''
    name=labelled('Nombre completo|Nombres|Nombre')
    surname=labelled('Apellidos')
    personal=labelled('RUN|RUT|Identificador')
    birth=labelled('Nacimiento|Fecha de nacimiento')
    if not personal:
        found=re.search(r'\b\d{1,2}[. ]?\d{3}[. ]?\d{3}-[0-9Kk]\b',text)
        personal=found.group(0) if found else ''
    if birth:
        match=re.search(r'(\d{4})-(\d{2})-(\d{2})',birth)
        if match:birth=match.group(0)
        else:
            match=re.search(r'(\d{2})[./ -](\d{2})[./ -](\d{4})',birth)
            if match:birth=f'{match[3]}-{match[2]}-{match[1]}'
            else:
                months={'ENE':'01','FEB':'02','MAR':'03','ABR':'04','MAY':'05','JUN':'06','JUL':'07','AGO':'08','SEP':'09','OCT':'10','NOV':'11','DIC':'12'}
                match=re.search(r'(\d{2})[ .-]+([A-Z]{3})[ .-]+(\d{4})',birth.upper())
                birth=f'{match[3]}-{months[match[2]]}-{match[1]}' if match and match[2] in months else ''
    return {'name':(name+' '+surname).strip(),'personal_id':personal,'birth_date':birth}
