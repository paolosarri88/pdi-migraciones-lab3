/* Vigencia RM: reglas, autorización humana y citación con reprogramación propia. */
const rmCommunes=['Alhué','Buin','Calera de Tango','Cerrillos','Cerro Navia','Colina','Conchalí','Curacaví','El Bosque','El Monte','Estación Central','Huechuraba','Independencia','Isla de Maipo','La Cisterna','La Florida','La Granja','La Pintana','La Reina','Lampa','Las Condes','Lo Barnechea','Lo Espejo','Lo Prado','Macul','Maipú','María Pinto','Melipilla','Ñuñoa','Padre Hurtado','Paine','Pedro Aguirre Cerda','Peñaflor','Peñalolén','Pirque','Providencia','Pudahuel','Puente Alto','Quilicura','Quinta Normal','Recoleta','Renca','San Bernardo','San Joaquín','San José de Maipo','San Miguel','San Pedro','San Ramón','Santiago','Talagante','Tiltil','Vitacura'];
// Catálogo ISO 3166-1 (países y territorios), con nombres en español.
const nationalityCountryCodes='AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM ZW'.split(' ');
function nationalityOptions(value){
 const names=new Intl.DisplayNames(['es'],{type:'region'}),countries=nationalityCountryCodes.map(code=>({code,name:names.of(code)}));
 countries.push({code:'XK',name:'Kosovo'});countries.sort((a,b)=>a.name.localeCompare(b.name,'es'));
 const current=String(value||'').trim(),aliases={VEN:'VE',VENEZOLANA:'VE',VENEZOLANO:'VE',CHL:'CL',CHILENA:'CL',CHILENO:'CL',ARG:'AR',PER:'PE',COL:'CO'};
 const selected=countries.find(c=>c.name.toLocaleLowerCase('es')===current.toLocaleLowerCase('es')||c.code===current.toUpperCase()||c.code===aliases[current.toUpperCase()]);
 return '<option value="">Seleccione un país</option>'+countries.map(c=>'<option value="'+esc(c.name)+'" '+(c===selected?'selected':'')+'>'+esc(c.name)+'</option>').join('');
}
let vigenciaMaterial=null,vigenciaMaterialUser=null;
const newBeforeVigencia=newRequest;
newRequest=async function(){
 for(const c of boot.catalog||[])c.fields=c.id==='vigencia-rm'?[...c.fields]:[...new Set(['Nombres','Apellidos','Nacionalidad','Fecha de nacimiento','Domicilio',...c.fields])];
 newBeforeVigencia();
 if(location.pathname!=='/nueva')return;
 document.querySelector('[data-action=save-draft]')?.remove();
 if(vigenciaMaterialUser!==user.id){vigenciaMaterialUser=user.id;vigenciaMaterial=null;try{vigenciaMaterial=(await api('/api/vigencia/demo-material')).record;}catch{}}
 if(location.pathname!=='/nueva')return;
 const form=$('#new-form');if(!form)return;form.classList.add('request-details-form');
 const savedBirth=/^\d{4}-\d{2}-\d{2}$/.test(user.birth_info||'')?user.birth_info:'';
 const defaults={'Nombres':vigenciaMaterial?.holder_name==='Ana Ciudadana Demo'?'Ana':vigenciaMaterial?.holder_name==='Michael De Santa'?'Michael':'','Apellidos':vigenciaMaterial?.holder_name==='Ana Ciudadana Demo'?'Ciudadana Demo':vigenciaMaterial?.holder_name==='Michael De Santa'?'De Santa':'','Fecha de nacimiento':vigenciaMaterial?.birth_date||savedBirth,'Nacionalidad':user.nationality||'','Domicilio':user.address||(vigenciaMaterial?'Calle de Ejemplo 123':''),'Correo electrónico':user.email,'Teléfono de contacto':user.phone||'+56 9 0000 0000','Lugar donde será presentado':''};
 function birthDisplay(v){return /^\d{4}-\d{2}-\d{2}$/.test(v||'')?v.split('-').reverse().join('/'):v||'';}
 function birthIso(v){return /^\d{2}\/\d{2}\/\d{4}$/.test(v||'')?v.split('/').reverse().join('-'):v||'';}
 for(const input of form.querySelectorAll('input[name^="detail:"]')){
  const key=input.name.slice(7);if(!input.value)input.value=defaults[key]||'';
  if(key==='Fecha de nacimiento'){
   const iso=birthIso(input.value),display=birthDisplay(input.value);
   input.closest('label').querySelector('span').textContent='Fecha de nacimiento';
   input.outerHTML=`<div class="birth-date-control"><input type="text" name="detail:Fecha de nacimiento" value="${esc(display)}" data-birth-mask inputmode="numeric" placeholder="DD/MM/AAAA" maxlength="10" pattern="(0[1-9]|[12][0-9]|3[01])/(0[1-9]|1[0-2])/[0-9]{4}" required><span class="birth-picker-btn" title="Abrir calendario">${icon('calendar',18)}<input type="date" class="birth-native-picker" value="${esc(/^\d{4}-\d{2}-\d{2}$/.test(iso)?iso:'')}" aria-label="Elegir fecha de nacimiento en el calendario" tabindex="-1"></span></div>`;
  }
  if(key==='Nacionalidad')input.outerHTML='<select name="detail:Nacionalidad" required autocomplete="country-name">'+nationalityOptions(input.value)+'</select>';
  if(key==='Correo electrónico')input.type='email';
  if(key==='Teléfono de contacto')input.type='tel';
  if(key==='Comuna de residencia')input.outerHTML='<select name="detail:Comuna de residencia" required><option value="">Selecciona una comuna de RM</option>'+rmCommunes.map(c=>'<option '+(input.value===c?'selected':'')+'>'+esc(c)+'</option>').join('')+'</select>';
 }
 if(draft.step===1){const input=form.querySelector('[name="detail:Tipo de trámite"]');if(input)input.outerHTML='<select name="detail:Tipo de trámite" required>'+vigenciaPurposes.map(v=>'<option '+(draft.details['Tipo de trámite']===v?'selected':'')+'>'+esc(v)+'</option>').join('')+'</select>';}
 if(draft.step===2&&draft.type_id==='vigencia-rm')decorateVigenciaDraft();
 if(draft.step===3)for(const row of form.querySelectorAll('.info-line'))if(row.querySelector('span')?.textContent==='Fecha de nacimiento'){const value=draft.details['Fecha de nacimiento'];if(/^\d{4}-\d{2}-\d{2}$/.test(value||''))row.innerHTML='<span>Fecha de nacimiento</span>'+esc(numericDate(value));}
 if(draft.step===3)form.querySelector('[name=confirm]')?.closest('label').insertAdjacentHTML('afterend','<label class="check gap-top"><input type="checkbox" name="truth_declaration" required> Declaro que la información y los documentos aportados son veraces y corresponden al titular. Conozco que la presentación de antecedentes falsos puede dar lugar a responsabilidades legales.</label><label class="check gap-top"><input type="checkbox" name="delay_acknowledgement" required> Entiendo que entregar información incorrecta o documentos incompletos puede retrasar la tramitación de mi solicitud.</label>');
 const aside=$('#main aside .panel-body');
 if(aside&&!aside.dataset.vigencia&&draft?.type_id==='vigencia-rm'){aside.dataset.vigencia='1';aside.insertAdjacentHTML('afterbegin','<p><strong>Región Metropolitana</strong></p><p class="small gap-top">Adjunta cédula por ambos lados y tarjeta de permanencia definitiva o resolución exenta de otorgamiento. El funcionario autoriza la emisión después de las comprobaciones.</p>'+(vigenciaMaterial?'<details class="gap-top"><summary>Documentos ficticios para ensayar</summary><p class="small">Estos ejemplos corresponden a tu identidad de demostración.</p><p><a href="/api/vigencia/demo-material/anverso">Cédula por delante</a></p><p><a href="/api/vigencia/demo-material/reverso">Cédula por detrás</a></p><p><a href="/api/vigencia/demo-material/resolucion">Resolución coherente</a></p><p><a href="/api/vigencia/demo-material/inconsistente">Resolución con titular distinto</a></p></details>':''));}
};

let vigenciaAssessment=null;
const caseBeforeVigencia=casePage;
casePage=async function(id,staff=false){
 await caseBeforeVigencia(id,staff);
 if(activeCase?.request.id!==id||activeCase.request.type_id!=='vigencia-rm')return;
 $('#main')?.classList.add('vigencia-case');
 for(const p of document.querySelectorAll('.panel'))if(p.querySelector('h2')?.textContent==='Antecedentes declarados'||(!staff&&!activeCase.appointments.length&&p.querySelector('h2')?.textContent==='Atención presencial'))p.remove();
 if(staff){$('#status-form')?.closest('.panel')?.remove();for(const p of document.querySelectorAll('.panel'))if(['Consulta institucional','Integración institucional'].includes(p.querySelector('h2')?.textContent))p.remove();}
 const route=location.pathname,data=await api('/api/requests/'+id+'/vigencia');if(location.pathname!==route||activeCase?.request.id!==id)return;
 const r=activeCase.request,closed=finalStatus(r.status);vigenciaAssessment=data.assessment;
 document.querySelectorAll('.case-meta,.case-ingress,.certificate-actions').forEach(n=>n.remove());
 for(const n of document.querySelectorAll('.notice'))if(n.querySelector('a[href*="/certificate"]'))n.remove();
 const topline=$('#main .topline');
 if(topline){
  topline.children[0]?.insertAdjacentHTML('beforeend','<p class="case-ingress small muted">Ingreso: '+date(r.created)+'</p>');
  const badgeEl=topline.querySelector(':scope > .status');
  if(badgeEl){
   const rightWrap=document.createElement('div');
   rightWrap.className='topline-status';
   badgeEl.replaceWith(rightWrap);
   rightWrap.append(badgeEl);
   if(r.status==='Resuelta'){
    rightWrap.insertAdjacentHTML('beforeend','<div class="certificate-actions row wrap"><a class="btn secondary" href="/api/requests/'+id+'/certificate" target="_blank" rel="noopener">Ver certificado</a>'+(staff&&r.channel==='presencial'?'<button type="button" class="btn secondary" data-vigencia="print" data-id="'+id+'">Imprimir</button>':'')+'<a class="btn" href="/api/requests/'+id+'/certificate?download=1">Descargar certificado</a></div>');
   }
  }
 }
 document.querySelectorAll('.document-ai,.mail-upload').forEach(n=>n.remove());
 for(const p of document.querySelectorAll('.panel'))if(['Consulta institucional','Integración institucional'].includes(p.querySelector('h2')?.textContent))p.remove();
 const inPerson=[...document.querySelectorAll('.panel')].find(p=>p.querySelector('h2')?.textContent==='Atención presencial');
 if(!activeCase.appointments.length)inPerson?.remove();
 const status=$('#status-form [name=status]');if(status)for(const option of status.options)if(option.value==='Resuelta')option.disabled=true;
 const checks=data.assessment,presential=r.channel==='presencial';
 for(const p of document.querySelectorAll('.panel'))if(p.querySelector('h2')?.textContent==='Antecedentes declarados')p.remove();
 const content=staff?vigenciaReviewHtml(checks,closed,id,presential):`<p>${closed?'Consulta la decisión y el resultado en este expediente.':'El funcionario revisará los antecedentes y autorizará el resultado.'}</p>`;
 if(staff){$('#status-form')?.closest('.panel')?.remove();mergeVigenciaDocuments(activeCase,checks,presential);}
 if(staff)$('#main .topline').insertAdjacentHTML('afterend',panel('Validación y decisión de vigencia',`<div class="panel-body">${content}</div>`));
 for(const a of activeCase.appointments.filter(a=>a.booking_source==='vigencia-staff')){
  if(staff){const info=await api('/api/vigencia/appointments/'+a.id);if(location.pathname!==route)return;const m=info.mail;
   if(m)$('#main').insertAdjacentHTML('beforeend',panel('Correo de citación',`<div class="panel-body"><p>Estado: <strong>${esc({pending:'Pendiente de configurar o enviar',failed:'Envío fallido',sending:'Envío en curso; comprobar antes de repetir',sent:'Aceptado por el proveedor de correo'}[m.status]||m.status)}</strong></p><details class="gap-top"><summary>Ver contenido preparado</summary><pre style="white-space:pre-wrap;font:inherit">${esc(m.body)}</pre></details>${['pending','failed'].includes(m.status)?'<button class="btn secondary gap-top" data-vigencia="email" data-id="'+a.id+'">Enviar o reintentar correo</button>':''}</div>`));
  }
 }
 if(!staff)decorateCitizenExpedient(data.document_checks||[],data.citizen_checks||[]);
 decorate();
};

const cardBeforeVigencia=apptCard;
apptCard=function(a){let html=cardBeforeVigencia(a);if(a.booking_source==='vigencia-staff'&&a.status==='Confirmada'&&user?.role==='citizen')html=html.replace('<div class="actions">','<div class="actions">'+link('/reprogramar?cita='+a.id,'Reprogramar cita','btn secondary'));return html;};
const appointmentsBeforeVigencia=citizenAppointments;
citizenAppointments=function(){appointmentsBeforeVigencia();const select=$('#booking-form [name=request_id]');if(select)for(const option of [...select.options])if(requests.some(r=>String(r.id)===option.value&&r.type_id==='vigencia-rm'))option.remove();};

function renderCitaCalendar(form,monthKey){
 const cal=form.querySelector('[data-cita-calendar]');if(!cal)return;
 const days=form._availability||[],availSet=new Set(days.map(d=>d.date)),selected=form.elements.date.value;
 const months=[...new Set(days.map(d=>d.date.slice(0,7)))];
 const activeMonth=months.includes(monthKey)?monthKey:(selected?selected.slice(0,7):(months[0]||boot.today?.slice(0,7)||new Date().toISOString().slice(0,7)));
 form._calMonth=activeMonth;
 const [yr,mo]=activeMonth.split('-').map(Number),first=new Date(yr,mo-1,1),daysInMonth=new Date(yr,mo,0).getDate(),offset=(first.getDay()+6)%7;
 const monthTitle=new Intl.DateTimeFormat('es-CL',{month:'long',year:'numeric'}).format(new Date(yr,mo-1,15)),title=monthTitle.charAt(0).toUpperCase()+monthTitle.slice(1);
 const idx=months.indexOf(activeMonth);
 let cells='';
 for(let i=0;i<offset;i++)cells+='<span></span>';
 for(let d=1;d<=daysInMonth;d++){
  const iso=`${yr}-${String(mo).padStart(2,'0')}-${String(d).padStart(2,'0')}`,ok=availSet.has(iso);
  cells+=`<button type="button" class="cal-day ${ok?'available':'unavailable'}${iso===selected?' selected':''}" ${ok?'data-cal-date="'+iso+'"':'disabled'}>${d}</button>`;
 }
 cal.innerHTML=`<div class="cita-cal-head"><span>${esc(title)}</span><div class="cita-cal-nav"><button type="button" data-cal-nav="-1" ${idx<=0?'disabled':''} aria-label="Mes anterior">‹</button><button type="button" data-cal-nav="1" ${idx<0||idx>=months.length-1?'disabled':''} aria-label="Mes siguiente">›</button></div></div><div class="cita-cal-grid">${['Lu','Ma','Mi','Ju','Vi','Sá','Do'].map(w=>'<span class="cita-cal-dow">'+w+'</span>').join('')}${cells}</div>`;
}
async function appointmentSelector(form,aid=null){
 const result=await api('/api/vigencia/availability'+(aid?'?appointment_id='+aid:''));if(!form.isConnected)return;
 form._availability=result.days;const slots=form.elements.time;
 form.elements.date.value='';
 renderCitaCalendar(form);
 slots.innerHTML='<option value="">Selecciona primero un día</option>';slots.disabled=true;
 if(!result.days.length){form.querySelector('[data-error]').textContent='No hay bloques disponibles en los próximos 90 días.';form.querySelector('button[type=submit]').disabled=true;}
}
function appointmentFields(){return '<div class="formgrid"><div class="field"><span>Día disponible</span><input type="hidden" name="date" required><div class="cita-calendar" data-cita-calendar><p class="small muted">Cargando disponibilidad…</p></div></div><label class="field"><span>Hora disponible</span><select name="time" required disabled><option>Selecciona un día</option></select></label></div>';}
const renderBeforeVigencia=render;
render=async function(){
 if(location.pathname!=='/reprogramar')return renderBeforeVigencia();
 const aid=new URLSearchParams(location.search).get('cita');if(!/^[1-9][0-9]*$/.test(aid||''))return shell(heading('Cita no encontrada','Revisa el enlace de tu citación.'));
 if(!boot.catalog){boot=await api('/api/bootstrap');user=boot.user;csrf=boot.csrf;}
 if(!user)return go('/login?next='+encodeURIComponent('/reprogramar?cita='+aid),true);
 try{
  const data=await api('/api/vigencia/appointments/'+aid);if(location.pathname!=='/reprogramar')return;const a=data.appointment;
  shell(heading('Reprogramar citación','Elige un bloque disponible. Se sustituirá tu cita anterior y conservarás el mismo código.')+panel('Tu cita actual',`<div class="panel-body"><p><strong>${esc(longAppointment(a))}</strong></p><p>${esc(a.office)}</p><p>Código: ${esc(a.code)}</p><p>Estado: ${esc(a.status)}</p></div>`)+(data.reprogrammable&&user.role==='citizen'?panel('Nueva fecha y hora',`<form id="vigencia-reschedule-form" class="panel-body" data-id="${aid}" data-version="${esc(a.date+'T'+a.time)}">${appointmentFields()}${errorBox()}<button type="submit" class="btn">Confirmar reprogramación</button><p class="small muted gap-top">La confirmación se registra aquí y en Mis citas. No necesitas responder el correo de citación.</p></form>`):'<p class="notice">Esta cita ya no admite reprogramación. Revisa su estado en Mis citas.</p>')+link('/citas','Volver a Mis citas','btn secondary gap-top'));
  if($('#vigencia-reschedule-form'))await appointmentSelector($('#vigencia-reschedule-form'),aid);
 }catch(error){shell(heading('No se pudo abrir la citación',error.message,link('/citas','Mis citas','btn')));}
};
document.addEventListener('change',e=>{const form=e.target.form;if(!form||!['vigencia-citation-form','vigencia-reschedule-form'].includes(form.id)||e.target.name!=='date')return;const slots=form.elements.time,day=form._availability?.find(d=>d.date===e.target.value);slots.innerHTML='<option value="">Selecciona una hora</option>'+(day?.slots||[]).map(t=>'<option>'+t+'</option>').join('');slots.disabled=!day;});
document.addEventListener('click',async e=>{
 const calBtn=e.target.closest('[data-cal-date],[data-cal-nav]');
 if(calBtn){
  const form=calBtn.closest('form');if(!form)return;
  e.preventDefault();e.stopImmediatePropagation();
  if(calBtn.dataset.calNav){
   const months=[...new Set((form._availability||[]).map(d=>d.date.slice(0,7)))];
   const nextIdx=months.indexOf(form._calMonth)+Number(calBtn.dataset.calNav);
   if(months[nextIdx])renderCitaCalendar(form,months[nextIdx]);
   return;
  }
  form.elements.date.value=calBtn.dataset.calDate;
  renderCitaCalendar(form,calBtn.dataset.calDate.slice(0,7));
  form.elements.date.dispatchEvent(new Event('change',{bubbles:true}));
  return;
 }
 const b=e.target.closest('button[data-vigencia]');if(!b)return;e.preventDefault();e.stopImmediatePropagation();
 try{
  if(b.dataset.vigencia==='reject'){modal('Rechazar solicitud',`<form id="vigencia-reject-prepare" data-id="${b.dataset.id}"><p>Esta decisión finaliza la solicitud. Para pedir que se reemplace un archivo, rechaza únicamente ese documento.</p><label class="field"><span>Motivo del rechazo final</span><textarea name="reason" required minlength="20" maxlength="1000"></textarea></label><label class="check"><input type="checkbox" required> Confirmo que quiero finalizar la solicitud por rechazo.</label>${errorBox()}<button type="submit" class="btn danger">Continuar con el rechazo</button></form>`);return;}
  if(b.dataset.vigencia==='cite'&&vigenciaAssessment.waiting_for_citizen){toast('Esperando respuesta del ciudadano.');return;}
  if(b.dataset.vigencia==='compare'){modal('Comparación de antecedentes',vigenciaComparison(vigenciaAssessment));return;}
  if(b.dataset.vigencia==='print'){printCertificate(b.dataset.id);return;}
  if(b.dataset.vigencia==='issue'&&!vigenciaAssessment.ready){toast(vigenciaBlockingReason(vigenciaAssessment));return;}
  if(b.dataset.vigencia==='issue'){
   const fingerprint=vigenciaAssessment.fingerprint,id=b.dataset.id,req=activeCase?.request,presential=req?.channel==='presencial';
   let contactHtml='';
   if(presential&&req?.user_id){
    let p={email:'',phone:''};try{p=(await api('/api/people/'+req.user_id)).person||p;}catch{}
    contactHtml=`<div class="presencial-contact-box" data-uid="${req.user_id}" data-orig-email="${esc(p.email||'')}" data-orig-phone="${esc(p.phone||'')}"><h3>Envío al ciudadano (atención presencial)</h3><p class="small muted">${p.email||p.phone?'Confirma con el ciudadano si el certificado se enviará a estos datos o actualízalos aquí para toda su cuenta.':'Pregunta al ciudadano si desea dejar un correo o teléfono para enviarle el certificado y futuras notificaciones.'}</p><div class="formgrid"><label class="field"><span>Correo electrónico</span><input type="email" name="contact_email" value="${esc(p.email||'')}" placeholder="nombre@correo.cl" maxlength="150"></label><label class="field"><span>Teléfono</span><input type="tel" name="phone" value="${esc(p.phone||'')}" maxlength="40"></label></div></div>`;
   }
   modal('Vista previa del certificado',`<iframe class="certificate-preview" title="Certificado pendiente de firma" src="/api/requests/${id}/vigencia/preview?fingerprint=${encodeURIComponent(fingerprint)}#navpanes=0&view=FitH"></iframe>${contactHtml}<p class="small muted">Revise el documento antes de firmar. Al confirmar se registrará la firma de <strong>${esc(user.name)}</strong> en esta demostración.</p><div class="access-actions"><button class="btn" data-vigencia="sign" data-id="${id}" data-fingerprint="${esc(fingerprint)}">${presential?'Firmar e imprimir':'Firmar certificado'}</button><button class="btn secondary" data-vigencia="cancel-preview">Volver</button></div>`);
   $('#dialog').classList.add('certificate-dialog');
   enhancePhoneFields();
   return;
  }
  if(b.dataset.vigencia==='cancel-preview'){$('#dialog').close();$('#dialog').classList.remove('certificate-dialog');return;}
  if(b.dataset.vigencia==='sign'){
   b.disabled=true;
   const box=$('#dialog .presencial-contact-box');
   if(box){
    const email=box.querySelector('[name=contact_email]')?.value.trim()||'',phone=box.querySelector('[name=phone]')?.value.trim()||'';
    if((email||phone)&&(email!==box.dataset.origEmail||phone!==box.dataset.origPhone)){
     await api('/api/people/'+box.dataset.uid+'/contact','PATCH',{notification_email:email,phone});
    }
   }
   const sentTo=box?[box.querySelector('[name=contact_email]')?.value.trim(),box.querySelector('[name=phone]')?.value.trim()].filter(Boolean).join(' y '):'';
   await api('/api/requests/'+b.dataset.id+'/vigencia/decision','POST',{fingerprint:b.dataset.fingerprint});
   $('#dialog').close();$('#dialog').classList.remove('certificate-dialog');await refreshData();
   if(box){printCertificate(b.dataset.id);await render();return deliverySummary(b.dataset.id);}else toast('Certificado firmado. Solicitud resuelta.');
   return render();
  }
  if(b.dataset.vigencia==='email'){b.disabled=true;const r=await api('/api/vigencia/appointments/'+b.dataset.id+'/email','POST',{});toast(r.status==='sent'?'Correo aceptado por el proveedor.':r.configured?'No se pudo completar el envío.':'Falta configurar el remitente de correo.');return render();}
  modal('Citar a la persona',`<form id="vigencia-citation-form" data-id="${b.dataset.id}"><p>San Francisco 253, Santiago. Hora de Chile. La persona podrá elegir otro bloque si no puede asistir.</p>${appointmentFields()}<label class="field"><span>Motivo de la citación</span><textarea name="note" required minlength="10" maxlength="1000"></textarea></label>${errorBox()}<button class="btn" type="submit">Confirmar citación</button></form>`);await appointmentSelector($('#vigencia-citation-form'));
 }catch(error){toast(error.message);b.disabled=false;}
},true);
document.addEventListener('submit',async e=>{
 const f=e.target;if(!['vigencia-citation-form','vigencia-reschedule-form'].includes(f.id))return;e.preventDefault();e.stopImmediatePropagation();if(!validateSpanish(f))return;
 const b=f.querySelector('button[type=submit]');b.disabled=true;const data=Object.fromEntries(new FormData(f));
 try{
  if(f.id==='vigencia-citation-form'){const r=await api('/api/requests/'+f.dataset.id+'/vigencia/citation','POST',data);$('#dialog').close();toast(r.email_status==='sent'?'Cita registrada y correo aceptado por el proveedor.':'Cita registrada. El correo queda pendiente de envío.');return render();}
  data.version=f.dataset.version;const r=await api('/api/vigencia/appointments/'+f.dataset.id+'/reschedule','POST',data);await refreshData();toast('Reprogramación confirmada. Código '+r.code);return go('/citas?cita='+r.id);
 }catch(error){f.querySelector('[data-error]').textContent=error.message;b.disabled=false;}
},true);

// Resumen para el mesón: qué se entrega impreso y por qué canales se envió el certificado.
async function deliverySummary(id){
 let d={items:[]};try{d=await api('/api/requests/'+id+'/deliveries');}catch{}
 const latest=(d.items||[]).filter(x=>x.title==='Certificado disponible'),label={sent:'Enviado',pending:'Enviándose',sending:'Enviándose',failed:'No se pudo enviar',not_configured:'Registrado (envío sin configurar)'};
 const line=(channel,name)=>{const x=latest.find(i=>i.channel===channel);return '<div class="info-line"><span>'+name+'</span>'+(x?esc(x.recipient)+' · '+esc(label[x.status]||x.status):'Sin dato de contacto')+'</div>';};
 modal('Certificado emitido',`<p>Entrega a la persona en el mesón:</p><div class="panel-body"><div class="info-line"><span>Impreso</span>Enviado a la impresora</div>${line('email','Correo (con el PDF adjunto)')}</div><p class="small muted gap-top">Puede decirle a la persona: «Le entrego el certificado impreso${latest.length?' y además se lo enviamos a su correo':''}; también queda disponible en su portal».</p><div class="access-actions"><button class="btn" type="button" data-action="close">Listo</button></div>`);
}
function printCertificate(id){document.getElementById('certificate-print-frame')?.remove();const f=document.createElement('iframe');f.id='certificate-print-frame';f.title='Certificado para imprimir';f.setAttribute('aria-hidden','true');f.style.cssText='position:fixed;left:-10000px;top:0;width:816px;height:1056px;border:0';f.src='/api/requests/'+id+'/certificate/print';f.onload=()=>{try{f.contentWindow.focus();f.contentWindow.print();}catch{window.open('/api/requests/'+id+'/certificate','_blank');}};document.body.append(f);}
const vigenciaPurposes=['Trámites particulares','Embajada de los Estados Unidos de América','Sección Consular de la Embajada de Chile en Cuba','Embajada de Canadá en Chile','Servicio de Vivienda y Urbanismo (SERVIU)','Ministerio de Educación (MINEDUC)','Instituto de Previsión Social (IPS)','Comisión Nacional de Investigación Científica y Tecnológica (CONICYT)'];
const saveBeforeVigencia=saveDraftForm;
saveDraftForm=function(){saveBeforeVigencia();if(draft){const value=draft.details['Fecha de nacimiento'];if(/^\d{2}\/\d{2}\/\d{4}$/.test(value||''))draft.details['Fecha de nacimiento']=value.split('/').reverse().join('-');}if(draft?.type_id==='vigencia-rm'){draft.details['Tipo de trámite']||='Trámites particulares';if(draft.step===3){draft.truth_declaration=!!$('#new-form [name=truth_declaration]')?.checked;draft.delay_acknowledgement=!!$('#new-form [name=delay_acknowledgement]')?.checked;}}};
const addBeforeVigencia=addDraftFiles;
addDraftFiles=async function(files,name){
 if(draft?.type_id!=='vigencia-rm')return addBeforeVigencia(files,name);
 draft.fileErrors??={};draft.fileErrors[name]='';
 if(draft.files.some(f=>f.requirement===name)){draft.fileErrors[name]='Máximo un archivo por sección. Elimínalo para reemplazarlo.';return newRequest();}
 const f=files[0];if(!f)return;
 if(files.length>1){draft.fileErrors[name]='Selecciona un único archivo para esta sección.';return newRequest();}
 f.requirement=name;f.verification='checking';draft.files.push(f);newRequest();
 try{const result=await checkVigenciaFile(f);if(result.generation!==f.validationGeneration)return;f.verification=result.valid?'valid':'invalid';f.validationMessage=result.message;f.validationCode=result.code;f.documentToken=result.document_token;}
 catch(error){f.verification='invalid';f.validationMessage='No se pudo verificar el archivo. Intenta nuevamente. '+error.message;}
 if(draft?.files.includes(f))newRequest();
};
const sendBeforeVigencia=sendFile;
sendFile=async function(id,file){return sendBeforeVigencia(id,file);};
document.addEventListener('submit',async e=>{
 const form=e.target;if(form.id!=='vigencia-contact-form')return;e.preventDefault();e.stopImmediatePropagation();if(!validateSpanish(form))return;
 const button=form.querySelector('button[type=submit]');button.disabled=true;
 try{const data=Object.fromEntries(new FormData(form));data.confirm_email=data.notification_email;await api('/api/citizen/profile','PATCH',data);boot=await api('/api/bootstrap');user=boot.user;csrf=boot.csrf;toast('Datos para avisos guardados.');return render();}
 catch(error){form.querySelector('[data-error]').textContent=error.message;button.disabled=false;}
},true);
function requestContactScreen(id){
 return heading('Contacto para avisos de tu solicitud','En caso de ser citado o cuando avance tu trámite, necesitamos un correo electrónico o teléfono de contacto (puedes ingresar uno, el otro o ambos).')+`<section class="panel contact-only"><form id="vigencia-contact-form" class="panel-body" data-id="${id}"><label class="field"><span>Correo electrónico</span><input type="email" name="notification_email" autocomplete="email" maxlength="150" placeholder="nombre@correo.cl"></label><label class="field"><span>Teléfono</span><input type="tel" name="phone" autocomplete="tel" placeholder="+56 9 1234 5678" maxlength="40"></label><p class="small muted">Indica al menos un correo electrónico o teléfono. Después puedes modificarlos desde tu perfil, arriba a la derecha.</p><p class="small muted">También puede consultar las actualizaciones en Mis solicitudes.</p>${errorBox()}<button class="btn gap-top" type="submit">Guardar y ver solicitud</button></form></section>`;
}
const caseWithContactVigencia=casePage;
casePage=async function(id,staff=false){
 if(!staff&&user?.role==='citizen'&&requests.some(r=>r.id===Number(id))){
  const route=location.pathname,{profile}=await api('/api/citizen/profile');if(location.pathname!==route)return;
  if(!hasNotificationContact(profile)){activeCase=null;shell(requestContactScreen(id));decorate();return;}
 }
 return caseWithContactVigencia(id,staff);
};

function vigenciaBlockingReason(a){if(a.comparison.documents?.some(d=>d.rejected))return 'Documento rechazado. Se necesita un reemplazo del solicitante antes de emitir.';const failed=a.checks.filter(c=>!c.ok);if(failed.some(c=>c.title==='Nacimiento'))return 'Fecha de nacimiento no coincide con Migraciones. Corrige el antecedente antes de emitir.';return failed.length?failed[0].title+': '+failed[0].reason:'Hay comprobaciones pendientes.';}
function vigenciaReviewHtml(a,closed,id,presential=false){
 const pending=a.checks.filter(c=>!c.ok),ok=a.checks.length-pending.length;
 const missingDocs=presential&&!closed&&!a.ready&&((a.comparison.documents||[]).length<3||(a.comparison.documents||[]).some(d=>d.rejected));
 const title=closed?'Decisión registrada':presential?(missingDocs?'! Faltan documentos':a.ready?'✓ Antecedentes coincidentes':'! Revisar antecedentes'):(a.waiting_for_citizen?'Esperando respuesta del ciudadano':a.ready?'✓ Antecedentes coincidentes':'! Emisión pendiente');
 const desc=closed?'La decisión del expediente ya fue registrada.':presential?(missingDocs?'Sube los documentos de la atención presencial para completar la validación.':a.ready?'Las comprobaciones coinciden. Puedes emitir el certificado.':esc(vigenciaBlockingReason(a))):(a.waiting_for_citizen?'El ciudadano debe corregir sus datos o documentos. No hay revisión pendiente del funcionario.':a.ready?'Las comprobaciones coinciden. Puedes emitir el certificado.':esc(vigenciaBlockingReason(a)));
 return `<div class="vigencia-summary ${a.ready?'verified':'blocked'}"><div><strong>${title}</strong><p>${desc}</p></div><span>${ok}/${a.checks.length} comprobaciones</span></div><p class="small muted gap-top">${a.comparison.lookup?.matched?'Datos contrastados con Servicio Nacional de Migraciones (SERMIG) · Registro simulado.':'Servicio Nacional de Migraciones (SERMIG) · '+(a.comparison.lookup?.queried?'Registro no encontrado.':'Consulta no realizada: falta un número de otorgamiento válido.')}</p>${vigenciaComparison(a)}<details class="vigencia-checks gap-top"><summary>Ver comprobaciones (${pending.length} pendientes)</summary><div class="vigencia-check-grid">${[...pending,...a.checks.filter(c=>c.ok)].map(c=>`<div class="vigencia-check ${c.ok?'verified':'blocked'}"><strong>${c.ok?'✓ Coincide':'! Revisar'} · ${esc(c.title)}</strong><p>${esc(c.reason)}</p></div>`).join('')}</div></details>${!closed?`<div class="row wrap gap-top"><button class="btn ${a.ready?'':'vigencia-blocked-button'}" aria-disabled="${!a.ready}" title="${esc(a.ready?'Emitir certificado':vigenciaBlockingReason(a))}" data-vigencia="issue" data-id="${id}">Emitir certificado</button>${presential?'':`<button class="btn secondary" aria-disabled="${!!a.waiting_for_citizen}" data-vigencia="cite" data-id="${id}">Citar a la persona</button>`}<button class="btn secondary vigencia-reject-button" data-vigencia="reject" data-id="${id}">Rechazar solicitud</button></div>${!a.ready?'<p class="small gap-top" role="status">Emisión bloqueada: faltan datos y documentos.</p>':''}`:''}`;
}
function vigenciaComparison(a){
 const c=a.comparison,r=c.registry||{},docs=c.documents||[],front=docs.find(d=>d.expected==='identity-front'||d.expected==='identity'),back=docs.find(d=>d.expected==='identity-back'),res=docs.find(d=>d.expected==='residence');
 const f=front?.rejected?{}:front?.fields||{},b=back?.rejected?{}:back?.fields||{},p=res?.rejected?{}:res?.fields||{};
 const fmt=v=>/^\d{4}-\d{2}-\d{2}$/.test(v||'')?numericDate(v):v||'—';
 const canon=(v,type)=>{const n=normalize(String(v||'')).replace(/[^a-z0-9]/g,'');return type==='permit'&&['permanenciadefinitiva','residenciadefinitiva'].includes(n)?'definitiva':n;};
 const rows=[['Nombre y apellidos','name',null,((c.declared.Nombres||'')+' '+(c.declared.Apellidos||'')).trim(),f.name,p.name,r.holder_name],['RUN','run',c.identity.demo_run,null,f.personal_id,p.personal_id,r.personal_id],['Fecha de nacimiento','date',null,c.declared['Fecha de nacimiento'],f.birth_date,null,r.birth_date],['Tipo de residencia','permit',null,null,b.visa,p.permit,r.permit],['Estado de residencia','status',null,null,null,null,r.status],['Resolución de otorgamiento','reference',null,null,null,res?.rejected?null:res?.reference,r.resolution],['Fecha de otorgamiento','date',null,null,null,p.granted_on,r.granted_on]];
 const lookup=c.lookup||{};
 return (lookup.reference?'<p class="small muted gap-top">Resolución consultada en la base de datos del Servicio Nacional de Migraciones: <strong>'+esc(lookup.reference)+'</strong></p>':'')+'<div class="table-scroll gap-top"><table class="vigencia-comparison"><thead><tr><th>Dato</th><th>Cuenta</th><th>Formulario</th><th>Cédula</th><th>Resolución</th><th class="vigencia-external"><span class="vigencia-external-tag">Fuente externa</span>SERMIG</th></tr></thead><tbody>'+rows.map(([label,type,...values])=>{const distinct=new Set(values.filter(v=>v).map(v=>canon(v,type))),anchor=type==='reference'&&values[3]&&values[4]&&canon(values[3],type)===canon(values[4],type);return '<tr><th>'+esc(label)+'</th>'+values.map((value,i)=>'<td'+((cls=>cls.length?' class="'+cls.join(' ')+'"':'')([...(i===4?['vigencia-external']:[]),...(anchor&&i>=3?['vigencia-anchor']:value&&distinct.size>1?['vigencia-different']:[])]))+'>'+esc(fmt(value))+'</td>').join('')+'</tr>';}).join('')+'</tbody></table></div>';

}

function vigenciaExtractedFields(d){
 const labels={document_type:'Tipo de documento',holder_category:'Categoría del titular',country:'País',issuer:'Organismo emisor',names:'Nombres',surnames:'Apellidos',name:'Titular',personal_id:'RUN',nationality:'Nacionalidad',sex:'Sexo',birth_date:'Nacimiento',document_number:'Número de documento',issued_on:'Fecha de emisión',expires_on:'Vencimiento',visa:'Visa',profession:'Profesión',resolution_number:'Número de resolución',folio:'Folio',internal_id:'Identificador del expediente de Migraciones',granted_on:'Fecha de otorgamiento',permit:'Permiso otorgado',mrz:'Zona de lectura mecánica (MRZ)',signature_label_detected:'Etiqueta de firma (no se valida la firma)'};
 return '<dl class="vigencia-fields">'+(d.expected==='identity-back'?['visa','profession','mrz']:d.expected==='identity-front'?['document_type','holder_category','country','issuer','names','surnames','name','personal_id','nationality','sex','birth_date','document_number','issued_on','expires_on','signature_label_detected']:d.expected?.startsWith('identity')?['document_type','holder_category','country','issuer','names','surnames','name','personal_id','nationality','sex','birth_date','document_number','issued_on','expires_on','visa','profession','mrz','signature_label_detected']:['document_type','issuer','name','personal_id','resolution_number','folio','internal_id','permit','granted_on','issued_on']).map(key=>{let value=d.matches?d.fields?.[key]:null;if(Array.isArray(value))value=value.join(' / ');if(typeof value==='boolean')value=value?'Detectada':'No identificada';if(/^\d{4}-\d{2}-\d{2}$/.test(value||''))value=numericDate(value);return '<div><dt>'+esc(labels[key]||key)+'</dt><dd'+(!value?' class="vigencia-unread"':'')+'>'+esc(value||'No leído')+'</dd></div>';}).join('')+'</dl>';
}

function vigenciaDocumentState(d,a){
 if(d.rejected||d.review_status==='Rechazado')return {label:'Rechazado',bad:true};
 if(!d.matches)return {label:'No coincide',bad:true};
 if(d.missing?.some(x=>/vencida/i.test(x)))return {label:'Vencido',bad:true};
 if(d.missing?.length||!d.text)return {label:'Falta información',bad:true};
 const problems=a.checks.filter(c=>!c.ok&&(c.title.startsWith(d.requirement)||(/identidad/i.test(d.requirement)?c.title.startsWith('Cédula ·'):c.title==='Referencia de residencia'||c.title==='Otorgamiento de residencia')));
 return {label:problems.length?'No coincide':'Completo',bad:!!problems.length};
}
function vigenciaDocumentHtml(d,a,controls=''){
 const state=vigenciaDocumentState(d,a),title=/identidad/i.test(d.requirement)?d.requirement:'Tarjeta de permanencia definitiva o resolución exenta de otorgamiento';
 const problems=a.checks.filter(c=>!c.ok&&c.title.startsWith(d.requirement)&&!c.title.endsWith('campos requeridos'));
 const rejected=d.rejected||d.review_status==='Rechazado';
 const explanation=rejected?(d.review_note||'El funcionario rechazó este archivo. Se necesita un reemplazo.'):!d.matches?'Este archivo no corresponde al documento solicitado.':d.missing?.length?'Falta: '+d.missing.join(', '):problems.map(c=>c.reason).join(' ');
 return '<details class="document-fold vigencia-document '+(state.bad?'has-issue':'is-valid')+'"><summary><span class="document-title">'+esc(title)+'</span><span class="vigencia-document-state '+(state.bad?'is-error':'is-complete')+'">'+esc(state.label)+'</span></summary><div class="document-content"><p class="gap-top"><a class="vigencia-file-link" href="/api/documents/'+d.id+'" target="_blank" rel="noopener">'+esc(d.name)+'</a></p>'+(explanation?'<p class="error">'+esc(explanation)+'</p>':'')+(d.error?'<p class="error">'+esc(d.error)+'</p>':'')+(rejected?'':'<h3 class="gap-top">Datos del documento requerido</h3>'+vigenciaExtractedFields(d)+'<details class="gap-top"><summary>Ver texto extraído del documento</summary><p class="small muted">Lectura: '+esc(d.method)+'</p><pre class="vigencia-extracted">'+esc(d.text||'Sin texto disponible')+'</pre></details>')+controls+'</div></details>';
}
function presentialUploadForm(rid,req,hasDoc,collapsed=false){
 const inner=`<form class="slot-upload presential-slot-upload gap-top" data-request="${rid}" data-requirement="${esc(req)}"><input type="hidden" name="origin" value="presencial"><input type="hidden" name="origin_note" value="Documento incorporado en atención presencial.">${dropField(req)}<div class="selected-file"></div>${errorBox()}<button class="btn secondary">${hasDoc?'Reemplazar archivo':'Subir archivo'}</button></form>`;
 return collapsed?`<details class="gap-top"><summary>Reemplazar archivo</summary>${inner}</details>`:inner;
}
function mergeVigenciaDocuments(data,a,presential=false){
 const panel=[...document.querySelectorAll('.panel')].find(p=>p.querySelector('h2')?.textContent==='Documentos del expediente');if(!panel)return;
 const closed=finalStatus(data.request.status);
 for(const d of a.comparison.documents||[]){
  const node=[...panel.querySelectorAll('.document-fold')].find(n=>[...n.querySelectorAll('a')].some(link=>link.getAttribute('href')==='/api/documents/'+d.id));if(!node)continue;
  const st=vigenciaDocumentState(d,a);
  const controls=presential&&!closed?presentialUploadForm(data.request.id,d.requirement,true,!st.bad):a.waiting_for_citizen?'':[...node.querySelectorAll('.document-review,.slot-upload')].map(f=>f.outerHTML).join('');
  node.outerHTML=vigenciaDocumentHtml(d,a,controls);
 }
 if(presential&&!closed){
  for(const node of panel.querySelectorAll('.document-fold')){
   if(node.classList.contains('vigencia-document'))continue;
   const title=node.querySelector('.document-title')?.textContent||'';
   node.querySelectorAll('[data-action=notify-missing],.mail-upload,.slot-upload').forEach(el=>el.remove());
   node.querySelectorAll('p').forEach(p=>{if(/Recibirá un aviso para adjuntar/.test(p.textContent))p.remove();});
   const requirement=title.replace(/por delante/i,'anverso').replace(/por detrás/i,'reverso');
   if(title)node.querySelector('.document-content')?.insertAdjacentHTML('beforeend',presentialUploadForm(data.request.id,requirement,false));
  }
 }
 panel.querySelectorAll('.requirement-help,[data-v5=validity],.mail-upload,.document-ai').forEach(n=>n.remove());
 panel.querySelectorAll('p').forEach(n=>{if(n.textContent==='Vigencia no informada'||n.textContent.startsWith('Vigencia hasta '))n.remove();});
}

document.addEventListener('submit',async e=>{
 const f=e.target;if(!['vigencia-reject-prepare','vigencia-reject-confirm'].includes(f.id))return;e.preventDefault();e.stopImmediatePropagation();if(!validateSpanish(f))return;
 const b=f.querySelector('button[type=submit]');b.disabled=true;
 try{const data=Object.fromEntries(new FormData(f));
 if(f.id==='vigencia-reject-prepare'){
 const r=await api('/api/requests/'+f.dataset.id+'/vigencia/rejection','POST',{stage:'prepare',reason:data.reason});
 modal('Confirmación final del rechazo',`<form id="vigencia-reject-confirm" data-id="${f.dataset.id}" data-token="${esc(r.token)}"><p>Vas a rechazar y finalizar <strong>${esc(r.folio)}</strong>.</p><p><strong>Motivo:</strong> ${esc(r.reason)}</p><label class="field"><span>Escribe ${esc(r.folio)} para confirmar</span><input name="folio" required autocomplete="off" pattern="${esc(r.folio)}"></label>${errorBox()}<button type="submit" class="btn danger">Rechazar y finalizar solicitud</button></form>`);return;
 }
 await api('/api/requests/'+f.dataset.id+'/vigencia/rejection','POST',{stage:'confirm',token:f.dataset.token,folio:data.folio,confirm:true});$('#dialog').close();await refreshData();toast('Solicitud rechazada y finalizada.');return render();
 }catch(error){f.querySelector('[data-error]').textContent=error.message;b.disabled=false;}
},true);

// Citizen-side structural checks, shared with the authoritative upload endpoint.
function vigenciaHelp(name){
 const reverse=/reverso|por detrás/i.test(name),front=/anverso|por delante/i.test(name);
 const fields=reverse?'Visa, profesión y las tres líneas de la zona de lectura mecánica (MRZ).':front?'Nombre y apellidos, RUN, nacionalidad, sexo, nacimiento, número de documento, emisión y vencimiento.':'Titular, RUN, número de resolución o de otorgamiento y otorgamiento de residencia definitiva.';
 return '<details class="requirement-help"><summary>¿Qué documento puedo adjuntar?</summary><p>'+ (reverse?'Copia legible de tu cédula de identidad por detrás.':front?'Copia legible de tu cédula de identidad por delante.':'Tarjeta de permanencia definitiva o resolución exenta de otorgamiento. Una solicitud en trámite no sirve como otorgamiento.')+'</p><p>Debe verse: '+fields+'</p><p>PDF, JPG o PNG · Un archivo de hasta 5 MB por sección.</p></details>';
}
async function checkVigenciaFile(file){
 const generation=file.validationGeneration=(file.validationGeneration||0)+1;
 if(!file.size||file.size>5*1024*1024)return {valid:false,code:'upload_error',message:'El archivo debe pesar como máximo 5 MB.',generation};
 const requestId=draft?.type_id==='vigencia-rm'?null:activeCase?.request.type_id==='vigencia-rm'?activeCase.request.id:null;
 const details=draft?.type_id==='vigencia-rm'?draft.details:{};
 const result=await api('/api/vigencia/check-document','POST',{requirement:file.requirement,content:await fileData(file),details,request_id:requestId});return {...result,generation};
}
function localFileLink(file){file.previewUrl??=URL.createObjectURL(file);return '<a href="'+esc(file.previewUrl)+'" target="_blank" rel="noopener">'+esc(file.name)+'</a>';}
function citizenVerificationText(file){return file.validationCode==='identity_mismatch'||/no coincide/i.test(file.validationMessage||'')?'El documento no coincide con su información.':file.validationMessage||'Archivo pendiente de comprobar';}
function verificationHtml(file){const mismatch=file.validationCode==='identity_mismatch'||/no coincide/i.test(file.validationMessage||'');return '<div class="file-verification '+(file.verification==='invalid'?'is-error':file.verification==='valid'?'is-complete':'')+'" role="status"><p>'+(file.verification==='checking'?'<span class="verification-spinner" aria-hidden="true"></span> Verificando archivo…':file.verification==='valid'?'✓ Archivo comprobado':esc(citizenVerificationText(file)))+'</p>'+(file.verification==='invalid'&&mismatch&&draft?.type_id==='vigencia-rm'?'<button type="button" class="linkbtn gap-top" data-vigencia-antecedents>Volver a Antecedentes</button>':'')+'</div>';}

function decorateVigenciaDraft(){
 const form=$('#new-form');for(const card of form.querySelectorAll('.requirement-card')){
 const zone=card.querySelector('[data-dropzone]');if(!zone)continue;const name=zone.dataset.requirement;
 card.querySelector('.requirement-help')?.remove();card.querySelector('h3').insertAdjacentHTML('afterend',vigenciaHelp(name));
 const file=draft.files.find(f=>f.requirement===name);if(!file)continue;
 const row=card.querySelector('.doc');if(row)row.innerHTML='<span>'+localFileLink(file)+'</span><button type="button" class="icon-button" data-action="remove-draft-file" data-index="'+draft.files.indexOf(file)+'" aria-label="Eliminar archivo">'+icon('trash')+'</button>';
 zone.hidden=true;zone.querySelector('input').required=false;row?.insertAdjacentHTML('afterend',verificationHtml(file));
 }
 const ready=cat(draft.type_id).docs.every(name=>draft.files.some(f=>f.requirement===name&&f.verification==='valid'));
 const next=form.querySelector('button[type=submit]')||form.querySelector('.row.spread button:last-child');if(next){next.disabled=!ready;next.title=ready?'Continuar':'Adjunta y comprueba los tres documentos antes de continuar.';}
}
const dropBeforeChecks=dropField;
dropField=function(name,options){let html=dropBeforeChecks(name,options);if(/Cédula de identidad ·|Antecedente de residencia/.test(name))html=html.replace(/<small>La prevalidación automática[\s\S]*?<\/small>/,'');return html;};
function decorateCitizenExpedient(checks,sourceChecks=[]){
 const conflicts=sourceChecks.filter(c=>!c.ok);
 if(conflicts.length)$('#main .topline').insertAdjacentHTML('afterend',panel('Revise sus antecedentes','<div class="panel-body" role="alert"><p class="is-error">El documento no coincide con su información.</p></div>'));

 const r=activeCase.request,closed=finalStatus(r.status);
 const ordered=[...document.querySelectorAll('.document-fold')].filter(f=>cat('vigencia-rm').docs.includes(f.querySelector('.document-title')?.textContent));if(ordered.length){const parent=ordered[0].parentElement,anchor=ordered[0];for(const name of [...cat('vigencia-rm').docs].reverse()){const fold=ordered.find(f=>f.querySelector('.document-title')?.textContent===name);if(fold)parent.insertBefore(fold,parent.querySelector('.document-fold'));}}
 for(const row of document.querySelectorAll('.info-line'))if(row.querySelector('span')?.textContent==='Fecha de nacimiento'){const value=(typeof r.details==='string'?JSON.parse(r.details||'{}'):r.details||{})['Fecha de nacimiento'];if(value)row.innerHTML='<span>Fecha de nacimiento</span>'+esc(numericDate(value));}
 for(const fold of document.querySelectorAll('.document-fold')){
 const title=fold.querySelector('.document-title')?.textContent||'';
 fold.querySelector('.requirement-help')?.remove();fold.querySelector('.document-content')?.insertAdjacentHTML('beforeend',vigenciaHelp(title));
 const d=checks.find(d=>d.requirement===title);if(!d||d.rejected||closed)continue;
 const key=d.expected==='identity-back'?'back':d.expected?.startsWith('identity')?'front':'residence',identityErrors=conflicts.filter(c=>c.sources.includes(key));
 if(!d.matches||d.missing?.length||identityErrors.length){
 fold.classList.add('citizen-file-issue');
 const status=fold.querySelector('.status');if(status)status.outerHTML=badge('Requiere acción');
 fold.querySelector('.document-content')?.insertAdjacentHTML('afterbegin','<p class="is-error">'+esc(!d.matches?'El documento ingresado no es el que se solicita.':d.missing?.length?(d.missing.some(value=>/vencida/i.test(value))?'El documento está vencido. Adjunte uno vigente.':'El documento está incompleto. Compruebe que se vean todos los datos requeridos.'):'El documento no coincide con su información.')+'</p>');
 if(!fold.querySelector('.slot-upload'))fold.querySelector('.document-content')?.insertAdjacentHTML('beforeend','<form class="slot-upload" data-request="'+r.id+'" data-requirement="'+esc(title)+'">'+dropField(title)+'<div class="selected-file"></div>'+errorBox()+'<button class="btn secondary">Adjuntar reemplazo</button></form>');
 }
 }
 const blocked=activeCase.requirements.some(g=>!g.document||g.status==='Rechazado')||checks.some(d=>!d.matches||d.missing?.length)||conflicts.length>0;
 const button=document.querySelector('[data-action=resubmit]');if(button){button.classList.toggle('vigencia-blocked-button',blocked);button.setAttribute('aria-disabled',String(blocked));}
}
// Prevent a pointless resubmit while preserving the explanatory click message.
document.addEventListener('click',e=>{const b=e.target.closest('[data-action=resubmit][aria-disabled=true]');if(!b)return;e.preventDefault();e.stopImmediatePropagation();toast('Completa los documentos pendientes u observados antes de enviarlos a revisión.');},true);
// Replace the file chooser with a preview, delete action and live check result.
const selectedVigenciaFiles=new WeakMap();
async function selectVigenciaSlot(form,file){
 if(!file)return;file.requirement=form.dataset.requirement;file.verification='checking';selectedVigenciaFiles.set(form,file);
 const zone=form.querySelector('[data-dropzone]'),box=form.querySelector('.selected-file'),button=form.querySelector('button:not([type]),button[type=submit]');zone.hidden=true;if(button)button.disabled=true;
 const paint=()=>{box.innerHTML='<div class="row spread">'+localFileLink(file)+'<button type="button" class="icon-button" data-remove-selected aria-label="Eliminar archivo">'+icon('trash')+'</button></div>'+verificationHtml(file);};paint();
 try{const result=await checkVigenciaFile(file);if(result.generation!==file.validationGeneration)return;file.verification=result.valid?'valid':'invalid';file.validationMessage=result.message;file.validationCode=result.code;file.documentToken=result.document_token;}
 catch(error){file.verification='invalid';file.validationMessage='No se pudo verificar el archivo. '+error.message;}
 if(selectedVigenciaFiles.get(form)!==file)return;paint();if(button)button.disabled=file.verification!=='valid';
}
document.addEventListener('change',e=>{
 const form=e.target.closest('.slot-upload');if(form&&activeCase?.request.type_id==='vigencia-rm'&&(!isStaff()||form.classList.contains('presential-slot-upload'))&&e.target.type==='file')selectVigenciaSlot(form,e.target.files[0]);
 if(e.target.classList?.contains('birth-native-picker')){
  const box=e.target.closest('.birth-date-control')?.querySelector('[data-birth-mask]');
  if(box&&/^\d{4}-\d{2}-\d{2}$/.test(e.target.value))box.value=e.target.value.split('-').reverse().join('/');
 }
},true);
document.addEventListener('input',e=>{
 if(!e.target.matches?.('[data-birth-mask]'))return;
 const digits=e.target.value.replace(/\D/g,'').slice(0,8);
 let formatted=digits;
 if(digits.length>4)formatted=digits.slice(0,2)+'/'+digits.slice(2,4)+'/'+digits.slice(4);
 else if(digits.length>2)formatted=digits.slice(0,2)+'/'+digits.slice(2);
 if(e.target.value!==formatted)e.target.value=formatted;
 const picker=e.target.closest('.birth-date-control')?.querySelector('.birth-native-picker');
 if(picker&&/^\d{2}\/\d{2}\/\d{4}$/.test(formatted))picker.value=formatted.split('/').reverse().join('-');
},true);
document.addEventListener('drop',e=>{const form=e.target.closest('.slot-upload');if(!form||activeCase?.request.type_id!=='vigencia-rm'||(isStaff()&&!form.classList.contains('presential-slot-upload')))return;selectVigenciaSlot(form,form.querySelector('input[type=file]').files[0]);});
document.addEventListener('click',e=>{const b=e.target.closest('[data-remove-selected]');if(!b)return;e.preventDefault();e.stopImmediatePropagation();const f=b.closest('form'),file=selectedVigenciaFiles.get(f);if(file?.previewUrl)URL.revokeObjectURL(file.previewUrl);selectedVigenciaFiles.delete(f);f.querySelector('input[type=file]').value='';f.querySelector('[data-dropzone]').hidden=false;f.querySelector('.selected-file').innerHTML='';const submit=f.querySelector('button:not([type]),button[type=submit]');if(submit)submit.disabled=false;},true);
const dashboardBeforeSimplify=dashboard;
dashboard=function(){const saved=notifications;notifications=essentialCitizenNotices(saved);try{dashboardBeforeSimplify();}finally{notifications=saved;}$('#main .stats')?.remove();};
function essentialCitizenNotices(items){const seen=new Set();return items.filter(n=>n.action_required||/certificado disponible|cita|solicitud rechazada/i.test(n.title)).filter(n=>{const key=n.action_required?n.target.split('?')[0]:n.title+'|'+n.target;if(seen.has(key))return false;seen.add(key);return true;}).map(n=>({...n,title:n.action_required?'Requiere acción':n.title})).slice(0,5);}
const tableBeforeCitizenHighlight=requestTable;
requestTable=function(items,staff=false){let html=tableBeforeCitizenHighlight(items,staff);if(!staff)html=html.replace(/<tr>[\s\S]*?<\/tr>/g,row=>items.some(r=>/Esperando respuesta del ciudadano|Requiere antecedentes/.test(r.display_status||r.status)&&row.includes('href="/solicitudes/'+r.id+'"'))?row.replace('<tr>','<tr class="citizen-action-row">'):row);return html;};
const stateBeforeCitizenAction=stateSymbol;
stateSymbol=function(label){if(/esperando respuesta del ciudadano|requiere acción/i.test(label))return stateBeforeCitizenAction('Requiere antecedentes');return stateBeforeCitizenAction(label);};
const personBeforeCleanup=personPage;
personPage=async function(uid){await personBeforeCleanup(uid);const arrival=document.querySelector('[data-v5=arrival]');if(arrival){arrival.nextElementSibling?.remove();arrival.remove();}};

const refreshBeforeCitizenNotices=refreshData;
refreshData=async function(){await refreshBeforeCitizenNotices();if(user?.role==='citizen')notifications=essentialCitizenNotices(notifications);};

document.addEventListener('submit',e=>{const f=e.target;if(f.id==='new-form'&&draft?.type_id==='vigencia-rm'&&draft.step>=2&&!cat(draft.type_id).docs.every(name=>draft.files.some(file=>file.requirement===name&&file.verification==='valid'))){e.preventDefault();e.stopImmediatePropagation();toast('Adjunta y comprueba los tres documentos antes de continuar.');}},true);

// Recheck all documents together after form edits and before submitting the request.
document.addEventListener('submit',async e=>{
 const form=e.target;if(form.id!=='new-form'||draft?.type_id!=='vigencia-rm'||draft.step<2)return;
 if(form.dataset.sourcesChecked==='1'){delete form.dataset.sourcesChecked;return;}
 e.preventDefault();e.stopImmediatePropagation();const button=e.submitter||form.querySelector('button[type=submit]');if(button)button.disabled=true;
 try{
 const result=await api('/api/vigencia/check-submission','POST',{details:draft.details,tokens:draft.files.map(f=>f.documentToken).filter(Boolean)});
 if(!result.valid)throw new Error(result.message);
 form.dataset.sourcesChecked='1';if(button)button.disabled=false;form.requestSubmit(button||undefined);
 }catch(error){form.querySelector('[data-error]').textContent=error.message;if(button)button.disabled=false;}
},true);

document.addEventListener('click',async e=>{const button=e.target.closest('[data-vigencia-antecedents]');if(!button||draft?.type_id!=='vigencia-rm')return;e.preventDefault();e.stopImmediatePropagation();saveDraftForm();draft.step=1;await newRequest();$('#new-form')?.scrollIntoView({block:'start',behavior:'smooth'});},true);

const saveBeforeRechecking=saveDraftForm;
saveDraftForm=function(){
 const previous=draft?.type_id==='vigencia-rm'?JSON.stringify(draft.details):null,step=draft?.step;
 saveBeforeRechecking();
 if(previous!==null&&step===1&&previous!==JSON.stringify(draft.details)){
  const current=draft,context=JSON.stringify(draft.details);
  for(const file of draft.files){file.verification='checking';file.validationMessage='';file.validationCode='';
   checkVigenciaFile(file).then(result=>{if(draft!==current||context!==JSON.stringify(current.details)||!current.files.includes(file)||result.generation!==file.validationGeneration)return;file.verification=result.valid?'valid':'invalid';file.validationMessage=result.message;file.validationCode=result.code;file.documentToken=result.document_token;if(draft.step===2)newRequest();}).catch(()=>{if(draft!==current||!current.files.includes(file))return;file.verification='invalid';file.validationMessage='No se pudo comprobar el archivo. Intente nuevamente.';if(draft.step===2)newRequest();});
  }
 }
};

// Nombres de documentos sencillos, conservando las claves de los expedientes.
const decorateBeforeDocumentLabels=decorate;
decorate=function(){decorateBeforeDocumentLabels();const root=document.getElementById('main');if(!root)return;const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);const nodes=[];while(walker.nextNode())nodes.push(walker.currentNode);for(const node of nodes){if(node.parentElement.closest('script,style,textarea,pre,option'))continue;node.nodeValue=node.nodeValue.replace(/\bAnverso\b/g,'Por delante').replace(/\banverso\b/gi,'por delante').replace(/\bReverso\b/g,'Por detrás').replace(/\breverso\b/gi,'por detrás');}enhancePhoneFields();};
window.addEventListener('click',async e=>{
 const btn=e.target.closest?.('[data-v5="new-case"]');if(!btn)return;
 setTimeout(async()=>{
  const f=$('#v5-form[data-operation="new-case"]');if(!f||f.querySelector('.presential-case-fields'))return;
  const uid=f.dataset.uid;let p={},extra={};
  try{p=(await api('/api/people/'+uid)).person||{};extra=(await api('/api/people/'+uid+'/reception')).extra||{};}catch{}
  if(!f.isConnected)return;
  const parts=String(p.name||'').trim().split(/\s+/).filter(Boolean);
  const defNames=p.name==='Ana Ciudadana Demo'?'Ana':p.name==='Michael De Santa'?'Michael':(parts[0]||'');
  const defSurnames=p.name==='Ana Ciudadana Demo'?'Ciudadana Demo':p.name==='Michael De Santa'?'De Santa':parts.slice(1).join(' ');
  const iso=/^\d{4}-\d{2}-\d{2}$/.test(extra.birth_info||'')?extra.birth_info:(p.name==='Ana Ciudadana Demo'?'1990-01-01':'');
  const disp=iso?iso.split('-').reverse().join('/'):'';
  const box=document.createElement('div');box.className='presential-case-fields';
  box.innerHTML=`<label class="field vigencia-only"><span>Tipo de trámite</span><select name="detail:Tipo de trámite" required>${vigenciaPurposes.map(v=>`<option ${v==='Trámites particulares'?'selected':''}>${esc(v)}</option>`).join('')}</select></label><div class="formgrid"><label class="field"><span>Nombres</span><input name="detail:Nombres" value="${esc(defNames)}" required maxlength="100"></label><label class="field"><span>Apellidos</span><input name="detail:Apellidos" value="${esc(defSurnames)}" required maxlength="100"></label><label class="field"><span>Nacionalidad</span><select name="detail:Nacionalidad" required>${nationalityOptions(p.nationality||'')}</select></label><label class="field"><span>Fecha de nacimiento</span><div class="birth-date-control"><input type="text" name="detail:Fecha de nacimiento" value="${esc(disp)}" data-birth-mask inputmode="numeric" placeholder="DD/MM/AAAA" maxlength="10" pattern="(0[1-9]|[12][0-9]|3[01])/(0[1-9]|1[0-2])/[0-9]{4}" required><span class="birth-picker-btn" title="Abrir calendario">${icon('calendar',18)}<input type="date" class="birth-native-picker" value="${esc(iso)}" aria-label="Elegir fecha de nacimiento en el calendario" tabindex="-1"></span></div></label><label class="field"><span>Domicilio</span><input name="detail:Domicilio" value="${esc(p.address||'')}" required maxlength="250"></label><label class="field"><span>Comuna de residencia</span><select name="detail:Comuna de residencia" required><option value="">Selecciona una comuna de RM</option>${rmCommunes.map(c=>`<option ${c==='Santiago'?'selected':''}>${esc(c)}</option>`).join('')}</select></label></div><label class="field"><span>Lugar donde será presentado</span><input name="detail:Lugar donde será presentado" value="" required maxlength="200" placeholder="Ej.: Banco Estado, notaría o empleador"><small class="field-hint">Nombre de la institución o persona que pidió el certificado.</small></label>`;
  f.querySelector('[name="description"]')?.closest('label')?.before(box);
  const toggle=()=>{const isVig=f.elements.type_id?.value==='vigencia-rm';box.querySelector('[name="detail:Comuna de residencia"]').closest('label').hidden=!isVig;box.querySelector('[name="detail:Comuna de residencia"]').disabled=!isVig;box.querySelector('[name="detail:Lugar donde será presentado"]').closest('label').hidden=!isVig;box.querySelector('[name="detail:Lugar donde será presentado"]').disabled=!isVig;const purpose=box.querySelector('[name="detail:Tipo de trámite"]');purpose.closest('label').hidden=!isVig;purpose.disabled=!isVig;};
  // Otros trámites con campos propios (p. ej. certificado de viajes) se suman a este formulario.
  const announce=()=>f.dispatchEvent(new CustomEvent('presential-type',{bubbles:true,detail:{person:p,box,type:f.elements.type_id?.value}}));
  f.elements.type_id?.addEventListener('change',()=>{toggle();announce();});toggle();announce();
 },0);
},true);
document.getElementById?.('dialog')?.addEventListener('close',()=>document.getElementById?.('dialog')?.classList.remove('certificate-dialog'));
let phoneCountries=null,phoneCountriesLoading=null;
function enhancePhoneFields(){
 const inputs=[...document.querySelectorAll('input[name="phone"]:not([type=hidden])')];if(!inputs.length)return;
 if(!phoneCountries){phoneCountriesLoading??=fetch('/static/assets/phone-codes.json').then(r=>r.json()).then(data=>{phoneCountries=data;enhancePhoneFields();}).catch(()=>{phoneCountriesLoading=null;});return;}
 const names=new Intl.DisplayNames(['es'],{type:'region'}),entries=phoneCountries.map(c=>({...c,name:names.of(c.code)})).sort((a,b)=>a.name.localeCompare(b.name,'es'));
 for(const input of inputs){const current=input.value.replace(/[^0-9+]/g,''),country=entries.filter(c=>current.startsWith(c.dial)).sort((a,b)=>b.dial.length-a.dial.length)[0]||entries.find(c=>c.code==='CL');
 input.type='hidden';const wrap=document.createElement('span');wrap.className='phone-inputs';wrap.innerHTML='<select aria-label="Código telefónico del país" autocomplete="tel-country-code">'+entries.map(c=>'<option value="'+esc(c.code)+'" '+(c.code===country.code?'selected':'')+'>'+esc(c.name+' ('+c.dial+')')+'</option>').join('')+'</select><input type="tel" aria-label="Número de teléfono sin código de país" autocomplete="tel-national" inputmode="numeric" placeholder="912345678" maxlength="15">';input.after(wrap);const select=wrap.querySelector('select'),number=wrap.querySelector('input');number.value=current.startsWith(country.dial)?current.slice(country.dial.length):current.replace(/\D/g,'');const sync=()=>{number.value=number.value.replace(/\D/g,'');input.value=number.value?entries.find(c=>c.code===select.value).dial+number.value:'';};select.addEventListener('change',sync);number.addEventListener('input',sync);sync();}
}

const apiBeforeProfileRefresh=api;
api=async function(path,method='GET',body){const result=await apiBeforeProfileRefresh(path,method,body);if((path==='/api/requests'&&method==='POST')||(path==='/api/citizen/profile'&&method==='PATCH')){try{const updated=await apiBeforeProfileRefresh('/api/bootstrap');boot=updated;user=updated.user;csrf=updated.csrf;}catch{}}return result;};
