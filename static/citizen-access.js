/* Acceso y perfil. La contraseña real de ClaveÚnica se introduce solo en su proveedor. */
const validCitizenNext=value=>/^\/(?:nueva\?tipo=[a-z0-9-]+|reprogramar\?cita=[1-9][0-9]*|solicitudes\/[1-9][0-9]*)$/.test(value||'')?value:'/inicio';
const renderBeforeCitizenAccess=render;
render=async function(){
 if(['/claveunica-demo','/acceso-correo','/registro'].includes(location.pathname)){
  if(!boot.catalog){boot=await api('/api/bootstrap');user=boot.user;csrf=boot.csrf;}
  if(user)return go(homeForUser(),true);
  return location.pathname==='/claveunica-demo'?loginPage():emailAccessPage();
 }
 if(location.pathname==='/completar-perfil'){
  if(!boot.catalog){boot=await api('/api/bootstrap');user=boot.user;csrf=boot.csrf;}
  if(!user)return go('/login',true);if(isStaff())return go(homeForUser(),true);
  return completeCitizenProfile();
 }
 return renderBeforeCitizenAccess();
};
function notificationEmail(profile){return profile.contact_email??(profile.notification_email||(profile.auth_source==='demo'?profile.email:'')||'');}
function hasNotificationContact(profile){return !!(notificationEmail(profile).trim()||(profile.phone||'').trim());}
async function completeCitizenProfile(){
 const data=await api('/api/citizen/profile');if(location.pathname!=='/completar-perfil')return;
 const p=data.profile,next=validCitizenNext(new URLSearchParams(location.search).get('next')),email=notificationEmail(p);
 shell(heading('Mi perfil','Aquí puedes modificar dónde recibes los avisos de tus solicitudes.')+`<section class="panel contact-only"><form id="citizen-contact-form" class="panel-body" data-next="${esc(next)}"><label class="field"><span>Correo electrónico</span><input type="email" name="notification_email" value="${esc(email)}" autocomplete="email" maxlength="150"></label><label class="field"><span>Confirmar correo electrónico</span><input type="email" name="confirm_email" value="${esc(email)}" autocomplete="off" maxlength="150"></label><label class="field"><span>Teléfono</span><input type="tel" name="phone" value="${esc(p.phone||'')}" autocomplete="tel" placeholder="+56 9 1234 5678" maxlength="40"></label><p class="small muted">Indica al menos un correo electrónico o teléfono.</p>${errorBox()}<div class="row wrap gap-top"><button class="btn" type="submit">Guardar cambios</button>${link(next,'Volver','btn secondary')}</div></form></section>`);decorate();
}

function accessPassword(name,label,id){return `<label class="field"><span>${label}</span><span class="password-control"><input id="${id}" name="${name}" type="password" autocomplete="${name==='confirm_password'?'new-password':'current-password'}" required maxlength="128" minlength="10"><button type="button" data-access-eye="${id}" aria-controls="${id}" aria-label="Mostrar contraseña" aria-pressed="false">${icon('eye')}</button></span></label>`;}
function accessNext(){return validCitizenNext(new URLSearchParams(location.search).get('next'));}
loginPage=function(){
 const next=accessNext();
 if(new URLSearchParams(location.search).get('portal')==='funcionarios')return staffAccessPage();
 $('#app').innerHTML=header()+`<div class="demo-strip">${stripText}</div><main id="main" class="login-layout compact-access"><section class="login-brand"><div class="large-pdi"></div><div class="rule"></div><h1>Portal ciudadano</h1><p>Solicitudes y seguimiento de tus trámites en un solo lugar.</p><div class="staff-access-link">${link('/login?portal=funcionarios','Portal funcionarios','btn secondary')}</div></section><section class="login-form"><img class="access-cu-logo" src="/static/assets/clave-unica-color.svg" alt="ClaveÚnica"><h2>Iniciar sesión con ClaveÚnica</h2><p class="small muted">Acceso simulado. No ingrese su ClaveÚnica real.</p><form id="demo-federated-form" data-next="${esc(next)}"><label class="field"><span>RUN</span><input name="run" data-run-mask autocomplete="username" placeholder="12.345.678-9" required maxlength="32" aria-describedby="demo-run-help"><small id="demo-run-help">Escriba los números y el dígito verificador, sin puntos ni guion.</small></label>${accessPassword('password','ClaveÚnica de demostración','demo-password')}${errorBox()}<div class="access-actions"><button class="btn claveunica-button" type="submit">Ingresar</button>${link('/tramites','Volver','btn secondary')}</div></form><div class="access-alternative"><p>¿No tiene ClaveÚnica? También puede acceder con correo electrónico.</p>${link('/acceso-correo?next='+encodeURIComponent(next),'Iniciar sesión con correo','text-link')}</div></section></main>`;decorate();document.title='Iniciar sesión con ClaveÚnica | PDI · Trámites';
};
function emailAccessPage(){
 const next=accessNext();
 $('#app').innerHTML=header()+`<div class="demo-strip">${stripText}</div><main id="main" class="email-access"><h1>Acceso con correo electrónico</h1><div class="email-access-columns"><section><h2>Iniciar sesión</h2><form id="login-form"><input type="hidden" name="next" value="${esc(next)}"><label class="field"><span>Correo electrónico</span><input name="email" type="email" autocomplete="username" required></label>${accessPassword('password','Contraseña','email-password')}${errorBox()}<button class="btn" type="submit">Ingresar</button></form></section><section><h2>Registrarse</h2><form id="email-register-form" data-next="${esc(next)}"><label class="field"><span>Tipo de documento</span><select name="identity_type"><option value="chilean">RUN</option><option value="passport">Pasaporte</option></select></label><label class="field"><span data-identity-label>RUN</span><input name="document" data-run-mask required maxlength="32" placeholder="12.345.678-9"></label><label class="field"><span>Nombre y apellidos</span><input name="name" autocomplete="name" required minlength="3" maxlength="100"></label><label class="field"><span>Correo electrónico</span><input name="email" type="email" autocomplete="email" required maxlength="150"></label>${accessPassword('password','Contraseña','register-password')}${accessPassword('confirm_password','Confirmar contraseña','register-confirm')}<p class="small muted">Contraseña de entre 10 y 128 caracteres.</p>${errorBox()}<button class="btn" type="submit">Crear cuenta</button></form></section></div><p class="gap-top">${link('/login?next='+encodeURIComponent(next),'← Volver a ClaveÚnica','access-back')}</p></main>`;decorate();document.title='Acceso con correo | PDI · Trámites';
}
function staffAccessPage(){
 $('#app').innerHTML=header()+`<div class="demo-strip">${stripText}</div><main id="main" class="login-layout compact-access"><section class="login-brand"><div class="large-pdi"></div><div class="rule"></div><h1>Portal funcionarios</h1><p>Gestión y seguimiento de solicitudes.</p><div class="staff-access-link">${link('/login','Portal ciudadano','btn secondary')}</div></section><section class="login-form"><h2>Iniciar sesión Portal funcionarios</h2><form id="login-form"><label class="field"><span>Correo electrónico</span><input type="email" name="email" autocomplete="username" required></label>${accessPassword('password','Contraseña','staff-password')}${errorBox()}<div class="access-actions"><button class="btn" type="submit">Ingresar</button>${link('/login','Volver','btn secondary')}</div></form></section></main>`;decorate();document.title='Portal funcionarios | PDI · Trámites';
}
registerPage=emailAccessPage;
document.addEventListener('click',e=>{const later=e.target.closest('[data-citizen-later]');if(later){e.preventDefault();e.stopImmediatePropagation();go(validCitizenNext(later.dataset.citizenLater));return;}const profile=e.target.closest('[data-action=profile]');if(profile&&user&&!isStaff()){e.preventDefault();e.stopImmediatePropagation();go('/completar-perfil?next='+encodeURIComponent(validCitizenNext(location.pathname+location.search)));}},true);
document.addEventListener('submit',async e=>{const f=e.target;if(f.id!=='citizen-contact-form')return;e.preventDefault();e.stopImmediatePropagation();const b=f.querySelector('button');b.disabled=true;try{await api('/api/citizen/profile','PATCH',Object.fromEntries(new FormData(f)));toast('Datos de contacto guardados.');go(validCitizenNext(f.dataset.next));}catch(error){f.querySelector('[data-error]').textContent=error.message;b.disabled=false;}},true);
function stateSymbol(label){const text=String(label).toLowerCase();if(/cerrad/.test(text))return ['closed','<circle cx="10" cy="10" r="9" fill="currentColor"/><path d="M6 10h8" stroke="white" stroke-width="2"/>'];if(/rechazad/.test(text))return ['closed','<circle cx="10" cy="10" r="9" fill="currentColor"/><path d="m7 7 6 6m0-6-6 6" stroke="white" stroke-width="1.8"/>'];if(/resuelta|aceptad|finalizada/.test(text))return ['resolved','<circle cx="10" cy="10" r="9" fill="currentColor"/><path d="m5.5 10 3 3 6-6" fill="none" stroke="white" stroke-width="1.8"/>'];if(/revis|falta|antecedente|rechazar/.test(text))return ['review','<path d="M10 2 19 18H1Z" fill="currentColor"/><path d="M10 7v5" stroke="#543d00" stroke-width="1.8"/><circle cx="10" cy="15" r="1" fill="#543d00"/>'];return ['pending','<circle cx="10" cy="10" r="8" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M10 5v5l3 2" fill="none" stroke="currentColor" stroke-width="1.6"/>'];}
badge=function(label){const [tone,shape]=stateSymbol(label);return `<span class="status operational-status state-${tone}"><svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true" focusable="false">${shape}</svg><span>${esc(label)}</span></span>`;};

document.addEventListener('submit',async e=>{const f=e.target;if(f.id!=='demo-federated-form')return;e.preventDefault();e.stopImmediatePropagation();const b=f.querySelector('[type=submit]');b.disabled=true;try{if(!validateSpanish(f)){b.disabled=false;return;}const data=Object.fromEntries(new FormData(f));data.next=f.dataset.next;const r=await api('/api/auth/claveunica/demo','POST',data);boot={};user=r.user;csrf=r.csrf;go(r.next);}catch(error){f.querySelector('[data-error]').textContent=error.message;b.disabled=false;}},true);

document.addEventListener('click',e=>{const button=e.target.closest('[data-access-eye]');if(!button)return;e.preventDefault();e.stopImmediatePropagation();const input=document.getElementById(button.dataset.accessEye),show=input.type==='password';input.type=show?'text':'password';button.innerHTML=icon(show?'eyeOff':'eye');button.setAttribute('aria-label',show?'Ocultar contraseña':'Mostrar contraseña');button.setAttribute('aria-pressed',String(show));},true);
document.addEventListener('change',e=>{if(e.target.name!=='identity_type')return;const f=e.target.form,input=f.elements.document,passport=e.target.value==='passport';f.querySelector('[data-identity-label]').textContent=passport?'Pasaporte':'RUN';input.toggleAttribute('data-run-mask',!passport);input.placeholder=passport?'Número de pasaporte':'12.345.678-9';input.value='';});
document.addEventListener('submit',async e=>{const f=e.target;if(f.id!=='email-register-form')return;e.preventDefault();e.stopImmediatePropagation();const b=f.querySelector('[type=submit]');b.disabled=true;try{const data=Object.fromEntries(new FormData(f));if(data.password!==data.confirm_password)throw Error('Las contraseñas no coinciden.');await api('/api/register','POST',data);toast('Cuenta creada. Ya puede iniciar sesión con su correo.');emailAccessPage();$('#login-form [name=email]').value=data.email;$('#email-password').focus();}catch(error){f.querySelector('[data-error]').textContent=error.message;b.disabled=false;}},true);

function formatDemoRun(value){
 const upper=String(value||'').trim().toUpperCase();
 if(upper.startsWith('D'))return upper.replace(/[^A-Z0-9-]/g,'').slice(0,32);
 const clean=upper.replace(/[^0-9K]/g,''),hasK=clean.endsWith('K');
 const digits=clean.replace(/K/g,'').slice(0,hasK?8:9),raw=digits+(hasK?'K':'');
 if(raw.length<=1)return raw;
 const body=raw.slice(0,-1).replace(/\B(?=(\d{3})+(?!\d))/g,'.');return body+'-'+raw.slice(-1);
}
document.addEventListener('beforeinput',e=>{
 const input=e.target;if(!input.matches?.('[data-run-mask]')||input.selectionStart!==input.selectionEnd)return;
 const pos=input.selectionStart;
 if(e.inputType==='deleteContentBackward'&&/[.-]/.test(input.value[pos-1]||'')&&pos>1)input.setSelectionRange(pos-1,pos-1);
 if(e.inputType==='deleteContentForward'&&/[.-]/.test(input.value[pos]||''))input.setSelectionRange(pos+1,pos+1);
});
document.addEventListener('input',e=>{
 const input=e.target;if(!input.matches?.('[data-run-mask]')||e.isComposing)return;
 const old=input.value,pos=input.selectionStart,formatted=formatDemoRun(old);if(old===formatted)return;
 const tokens=(old.slice(0,pos).match(/[0-9K]/gi)||[]).length,end=pos===old.length;input.value=formatted;
 if(/^D/i.test(formatted)||end){input.setSelectionRange(formatted.length,formatted.length);return;}
 let count=0,cursor=0;for(;cursor<formatted.length&&count<tokens;cursor++)if(/[0-9K]/i.test(formatted[cursor]))count++;
 input.setSelectionRange(cursor,cursor);
});
