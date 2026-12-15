/* Certificado de viajes según el formulario de la PDI, y trámite destacado en Nueva solicitud. */
let viajesOptions=null;
const viajesDateKeys=['Viajes desde','Viajes hasta','Fecha de ingreso al país'];
const viajesToday=()=>boot.today||new Date().toISOString().slice(0,10);
const viajesIso=v=>/^\d{2}\/\d{2}\/\d{4}$/.test(v||'')?v.split('/').reverse().join('-'):v||'';
const viajesDisplay=v=>/^\d{4}-\d{2}-\d{2}$/.test(v||'')?v.split('-').reverse().join('/'):v||'';
async function loadViajesOptions(){if(!viajesOptions)viajesOptions=await api('/api/viajes/options');return viajesOptions;}

// Mismo control que la fecha de nacimiento: DD/MM/AAAA con barras automáticas y calendario.
function viajesDateControl(name,value,min,max,label){
 const iso=viajesIso(value);
 return `<div class="birth-date-control"><input type="text" name="${esc(name)}" value="${esc(viajesDisplay(value))}" data-birth-mask inputmode="numeric" placeholder="DD/MM/AAAA" maxlength="10" pattern="(0[1-9]|[12][0-9]|3[01])/(0[1-9]|1[0-2])/[0-9]{4}" required><span class="birth-picker-btn" title="Abrir calendario">${icon('calendar',18)}<input type="date" class="birth-native-picker" value="${esc(/^\d{4}-\d{2}-\d{2}$/.test(iso)?iso:'')}" min="${min}" max="${max}" aria-label="Elegir ${esc(label)} en el calendario" tabindex="-1"></span></div>`;
}
function viajesSelect(name,options,value,placeholder){
 return `<select name="${esc(name)}" required><option value="">${esc(placeholder)}</option>${options.map(o=>`<option ${o===value?'selected':''}>${esc(o)}</option>`).join('')}</select>`;
}
function viajesHint(label,text){const span=label.querySelector('small.field-hint')||label.appendChild(Object.assign(document.createElement('small'),{className:'field-hint'}));span.textContent=text;}

// Convierte el formulario genérico del paso 1 en el formulario oficial.
function decorateViajesFields(form,details,prefix='detail:'){
 const o=viajesOptions,field=key=>form.querySelector(`[name="${prefix}${key}"]`),label=key=>field(key)?.closest('label');
 const swap=(key,html)=>{const input=field(key);if(input)input.outerHTML=html;};
 const today=viajesToday(),run=user?.document||user?.demo_run||'',own=user?.role==='citizen';
 const doc=field('Documento de identidad');
 if(doc){if(!doc.value&&run&&user.role==='citizen')doc.value='RUN '+run;doc.placeholder='Ej.: RUN 12.345.678-9 o pasaporte AB1234567';viajesHint(label('Documento de identidad'),'Cédula de identidad, pasaporte o DNI, con su número.');}
 swap('Tipo de residencia',viajesSelect(prefix+'Tipo de residencia',o.residence_types,details['Tipo de residencia']||'',own?'Selecciona tu tipo de residencia':'Selecciona el tipo de residencia'));
 const commune=field('Comuna');if(commune){commune.placeholder='Ej.: Providencia';viajesHint(label('Comuna'),'Define la oficina de la PDI que atiende tu solicitud.');}
 swap('Fecha de ingreso al país',viajesDateControl(prefix+'Fecha de ingreso al país',details['Fecha de ingreso al país'],'1900-01-01',today,'la fecha de ingreso'));
 const entry=label('Fecha de ingreso al país');if(entry)viajesHint(entry,own?'Solo extranjeros: la fecha en que ingresaste a Chile.':'Solo extranjeros: la fecha en que la persona ingresó a Chile.');
 swap('Viajes desde',viajesDateControl(prefix+'Viajes desde',details['Viajes desde'],o.first_record,today,'el inicio del período'));
 swap('Viajes hasta',viajesDateControl(prefix+'Viajes hasta',details['Viajes hasta']||today,o.first_record,today,'el fin del período'));
 const from=label('Viajes desde');if(from){from.querySelector('span').textContent='Viajes desde';viajesHint(from,'La PDI registra entradas y salidas desde el 01/01/1981.');}
 const to=label('Viajes hasta');if(to){to.querySelector('span').textContent='Viajes hasta';viajesHint(to,'Hasta hoy como máximo. Para la residencia definitiva suelen pedirse los últimos 2 años.');}
 swap('Institución donde se presentará',viajesSelect(prefix+'Institución donde se presentará',o.institutions,details['Institución donde se presentará']||'',own?'Selecciona dónde lo presentarás':'Selecciona dónde se presentará'));
 const detail=field('Detalle de la institución');if(detail)detail.required=false;
 const sync=()=>{
  const residence=field('Tipo de residencia')?.value,institution=field('Institución donde se presentará')?.value||'';
  const entryInput=field('Fecha de ingreso al país'),chilean=residence==='Chilena';
  if(entryInput){entryInput.closest('label').hidden=chilean;entryInput.disabled=chilean;entryInput.required=!chilean;}
  const need=o.detail_required[institution],box=label('Detalle de la institución'),input=field('Detalle de la institución');
  if(box&&input){box.hidden=!need;input.disabled=!need;input.required=!!need;box.querySelector('span').textContent=institution==='Servicio Nacional de Aduanas'?'Nombre de la aduana':'País';input.placeholder=institution==='Servicio Nacional de Aduanas'?'Ej.: Aduana Metropolitana':'Ej.: España';if(need)viajesHint(box,need);}
  const select=label('Institución donde se presentará');
  if(select)viajesHint(select,institution.startsWith('Embajada o consulado de Chile')?'Para presentarlo en el extranjero debe legalizarse en la PDI: tramitación de 15 días hábiles.':institution.startsWith('Servicio Nacional de Migraciones')?'Solo para quienes ingresaron al país siendo menores de edad.':own?'Elige la institución que te pidió el certificado. Si es para ti, elige Trámites particulares.':'La institución que pidió el certificado. Si es para uso personal, Trámites particulares.');
 };
 // Pares en la grilla: residencia con fecha de ingreso, desde con hasta, institución con su detalle.
 for(const key of ['Tipo de residencia','Viajes desde','Institución donde se presentará'])if(label(key))label(key).style.gridColumn='1';
 form.addEventListener('change',e=>{if(e.target.name===prefix+'Tipo de residencia'||e.target.name===prefix+'Institución donde se presentará')sync();});
 sync();
}

const newBeforeViajes=newRequest;
newRequest=async function(){
 await newBeforeViajes();
 if(location.pathname!=='/nueva'||!draft)return;
 const c=cat(draft.type_id);
 // El trámite es lo principal de la página: va como título; "Nueva solicitud" queda como contexto.
 const top=$('#main .topline');
 if(c&&top){const h1=top.querySelector('h1'),intro=top.querySelector('.intro');if(h1)h1.textContent=c.name;if(intro)intro.textContent='Nueva solicitud · '+(c.group||'Trámite');}
 if(draft.type_id!=='viajes')return;
 const form=$('#new-form');if(!form)return;
 if(draft.step===1){
  try{await loadViajesOptions();}catch{return;}
  if(!form.isConnected)return;
  decorateViajesFields(form,draft.details);
  const description=form.querySelector('[name=description]');
  if(description){description.closest('label').querySelector('span').textContent='Motivo de la solicitud';description.placeholder='Ej.: Postulo a la residencia definitiva y debo acreditar mis salidas del país de los últimos 2 años.';}
  form.querySelector('.formgrid')?.insertAdjacentHTML('beforebegin','<div class="notice viajes-note">Certifica tus entradas y salidas del país en el período que indiques. Trámite gratuito. Si lo pides para un menor de edad o en representación de otra persona, adjunta el documento que acredite el vínculo o el poder.</div>');
 }
 const aside=$('#main aside .panel-body');
 if(aside&&!aside.dataset.viajes){aside.dataset.viajes='1';aside.insertAdjacentHTML('afterbegin','<p><strong>Certificado de viajes</strong></p><p class="small gap-top">Registra tus entradas y salidas del país desde 1981. Adjunta tu cédula o pasaporte; si eres extranjero, también tu visa de residencia. El trámite es gratuito.</p>');}
 if(draft.step===3)for(const row of form.querySelectorAll('.info-line')){const key=row.querySelector('span')?.textContent,value=draft.details[key];if(viajesDateKeys.includes(key)&&/^\d{4}-\d{2}-\d{2}$/.test(value||''))row.innerHTML='<span>'+esc(key)+'</span>'+esc(viajesDisplay(value));}
};
const saveBeforeViajes=saveDraftForm;
saveDraftForm=function(){saveBeforeViajes();if(draft?.type_id==='viajes')for(const key of viajesDateKeys)if(draft.details[key])draft.details[key]=viajesIso(draft.details[key]);};

// Atención presencial: el funcionario completa los mismos datos del formulario oficial.
document.addEventListener('presential-type',async e=>{
 const {person,box,type}=e.detail,form=e.target;
 form.querySelector('.presential-viajes-fields')?.remove();
 if(type!=='viajes')return;
 try{await loadViajesOptions();}catch{return;}
 if(!form.isConnected||form.elements.type_id?.value!=='viajes'||form.querySelector('.presential-viajes-fields'))return;
 const fields=cat('viajes').fields,wrap=document.createElement('div');wrap.className='presential-viajes-fields';
 wrap.innerHTML='<div class="formgrid">'+fields.map(k=>'<label class="field"><span>'+esc(k)+'</span><input name="detail:'+esc(k)+'" maxlength="250" required></label>').join('')+'</div>';
 box.after(wrap);
 const run=person?.demo_run||'';
 const doc=wrap.querySelector('[name="detail:Documento de identidad"]');if(doc&&run)doc.value='RUN '+(/^\d{7,8}[0-9K]$/i.test(run)?run.slice(0,-1)+'-'+run.slice(-1):run);
 decorateViajesFields(wrap,{'Tipo de residencia':person?.nationality==='Chile'?'Chilena':''});
 const description=form.querySelector('[name=description]');
 if(description){description.closest('label').querySelector('span').textContent='Motivo de la solicitud';description.placeholder='Ej.: Postula a la residencia definitiva y debe acreditar sus salidas de los últimos 2 años.';}
});
