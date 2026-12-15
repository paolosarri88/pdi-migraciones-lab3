/* Atención presencial: cédula leída en el tótem, citaciones sin confirmación y ajustes de presentación. */
function isoToNumeric(value){return /^\d{4}-\d{2}-\d{2}$/.test(value||'')?value.split('-').reverse().join('/'):value;}
const readingLabels=[['name','Nombre y apellidos'],['personal_id','RUN'],['nationality','Nacionalidad'],['birth_date','Fecha de nacimiento'],['document_number','Número de documento'],['expires_on','Vencimiento'],['visa','Visa']];
function faceCheckText(f){
 if(!f)return '';
 if(f.status==='match')return 'Rostro verificado en el tótem · similitud '+String(f.score).replace('.',',')+' (mínimo '+String(f.threshold).replace('.',',')+')';
 return 'Comparación facial no disponible en el tótem';
}
function receptionReadingHtml(c){
 const r=c.reading||{},filled=readingLabels.filter(([k])=>r[k]);
 const account={created:'Cuenta creada automáticamente con los datos de la cédula.',existing:'Cédula asociada a una cuenta existente por su RUN.',appointment:'Llegada con cita; el RUN de la cédula coincide con la cuenta citada.'}[r.account]||'';
 const face=faceCheckText(r.face),expired=r.expired?'<p class="error">La cédula está vencida desde el '+esc(isoToNumeric(r.expires_on))+'.</p>':'';
 const warning=r.account==='appointment'&&r.personal_id&&r.matches_account===false?'<p class="error">El RUN leído no coincide con la cuenta de la cita. Contrasta la identidad antes de continuar.</p>':'';
 return '<h3 class="gap-top">Datos leídos de la cédula</h3>'+(account?'<p class="small muted">'+esc(account)+'</p>':'')+(face?'<p class="small muted">'+esc(face)+'</p>':'')+expired+warning+(filled.length?'<dl class="vigencia-fields">'+filled.map(([k,label])=>'<div><dt>'+esc(label)+'</dt><dd>'+esc(isoToNumeric(r[k]))+'</dd></div>').join('')+'</dl>':'<p class="small muted">No se pudieron leer datos de la copia presentada.</p>');
}
// Lo que la cédula no trae se completa en el mesón, sin formularios aparte.
function pendingDataPanel(uid,p){
 const missing=[];
 if(!(p.address||'').trim())missing.push(['address','Domicilio','text','Calle, número y comuna']);
 if(!(p.nationality||'').trim())missing.push(['nationality','Nacionalidad','text','']);
 if(!(p.email||'').trim()&&!(p.phone||'').trim())missing.push(['notification_email','Correo electrónico','email','correo@ejemplo.cl'],['phone','Teléfono','tel','+56 9 1234 5678']);
 if(!missing.length)return '';
 return panel('Datos por completar','<div class="panel-body"><p class="small muted">La cédula no trae estos datos. Pregúntalos a la persona y guárdalos en su cuenta.</p><form id="pending-data" data-id="'+uid+'">'+missing.map(([k,label,type,ph])=>'<label class="field"><span>'+label+'</span><input name="'+k+'" type="'+type+'" placeholder="'+ph+'" maxlength="300"></label>').join('')+errorBox()+'<button class="btn">Guardar datos</button></form></div>');
}
document.addEventListener('submit',async e=>{
 const f=e.target;if(f.id!=='pending-data')return;e.preventDefault();e.stopImmediatePropagation();
 const button=f.querySelector('button'),box=f.querySelector('[data-error]');button.disabled=true;
 try{await api('/api/people/'+f.dataset.id+'/pending-data','POST',Object.fromEntries(new FormData(f)));toast('Datos guardados en la cuenta de la persona.');personPage(Number(f.dataset.id));}
 catch(error){if(box)box.textContent=error.message;button.disabled=false;}
},true);
function captureSideHtml(src,mime,label){
 return '<figure>'+(mime==='application/pdf'?'<a class="btn secondary" href="'+src+'" target="_blank" rel="noopener">Ver cédula '+esc(label)+'</a>':'<a href="'+src+'" target="_blank" rel="noopener"><img src="'+src+'" alt="Cédula '+esc(label)+'"></a>')+'<figcaption>Cédula '+esc(label)+'</figcaption></figure>';
}
const personBeforePresencial=personPage;
personPage=async function(uid){
 await personBeforePresencial(uid);
 const route=location.pathname;if(route!=='/personas/'+uid)return;
 for(const line of document.querySelectorAll('#main .info-line'))for(const node of line.childNodes)if(node.nodeType===3&&/^\s*\d{4}-\d{2}-\d{2}\s*$/.test(node.nodeValue))node.nodeValue=isoToNumeric(node.nodeValue.trim());
 const section=document.querySelector('#main .reception-images');if(!section)return;
 let data;try{data=await api('/api/people/'+uid+'/reception');}catch{return;}
 if(location.pathname!==route||!data.capture)return;
 const c=data.capture,src='/api/reception/captures/'+c.id,grid=section.querySelector('.capture-grid');
 if(c.reading?.face?.status==='match')for(const note of section.querySelectorAll('p.small.muted'))if(note.textContent.startsWith('El funcionario contrasta visualmente'))note.textContent='El tótem leyó la cédula y comparó el rostro antes de entregar el turno.';
 if(grid)grid.innerHTML='<figure><img src="'+src+'/face" alt="Fotografía capturada en recepción"><figcaption>Fotografía de recepción</figcaption></figure>'+'<div class="capture-sides">'+captureSideHtml(src+'/identification',c.id_mime,'por delante')+(c.has_back?captureSideHtml(src+'/identification-back',c.back_mime,'por detrás'):'')+'</div>';
 section.insertAdjacentHTML('beforeend',receptionReadingHtml(c));
 try{const info=await api('/api/people/'+uid);if(location.pathname===route){const pending=pendingDataPanel(uid,info.person);if(pending)section.closest('.panel')?.insertAdjacentHTML('beforebegin',pending);}}catch{}
};

// El ciudadano no confirma una citación: queda programada hasta que asiste o la reprograma.
function citizenStatusLabel(a){return user?.role==='citizen'&&a.booking_source==='vigencia-staff'&&a.status==='Confirmada'?'Programada':a.status;}
const cardBeforePresencial=apptCard;
apptCard=function(a){let html=cardBeforePresencial(a);const label=citizenStatusLabel(a);if(label!==a.status)html=html.replace(badge(a.status),badge(label));return html;};
function pastAppointmentCard(a){return apptCard(a).replace(/<button[^>]*data-action="calendar-preferences"[\s\S]*?<\/button>/,'').replace(/<a[^>]*href="\/reprogramar[^"]*"[^>]*>[\s\S]*?<\/a>/,'').replace(/<p class="small">Presenta este código[\s\S]*?<\/p>/,'');}
const presencialToday=()=>boot.today||new Date().toISOString().slice(0,10);
citizenAppointments=function(){
 const closed=a=>['Cancelada','Finalizada','No asistió'].includes(a.status)||a.date<presencialToday()&&!['Presente','En atención'].includes(a.status);
 const current=appointments.filter(a=>!closed(a)),past=appointments.filter(closed);
 shell(heading('Mis citas','Consulta tus atenciones presenciales y su código de ingreso.')+(current.map(apptCard).join('')||empty('No tienes citas pendientes','Las citas programadas por el funcionario aparecerán aquí.',link('/solicitudes','Ver mis solicitudes','btn secondary')))+(past.length?'<h2 class="section-heading">Atenciones anteriores</h2>'+past.map(pastAppointmentCard).join(''):''));
 const id=new URLSearchParams(location.search).get('cita');if(id)setTimeout(()=>document.getElementById('cita-'+id)?.scrollIntoView({behavior:'smooth',block:'center'}),100);
 decorate();
};
const renderBeforePresencial=render;
render=async function(){
 await renderBeforePresencial();
 if(location.pathname!=='/reprogramar')return;
 for(const p of document.querySelectorAll('#main .panel-body p'))if(p.textContent==='Estado: Confirmada')p.textContent='Estado: Programada';
};

// Con una citación activa no se ofrece citar de nuevo.
const caseBeforePresencial=casePage;
casePage=async function(id,staff=false){
 await caseBeforePresencial(id,staff);
 if(!staff||activeCase?.request.id!==id)return;
 if(activeCase.appointments.some(a=>['Confirmada','Presente','En atención'].includes(a.status)))document.querySelectorAll('[data-vigencia=cite]').forEach(b=>b.remove());
};
