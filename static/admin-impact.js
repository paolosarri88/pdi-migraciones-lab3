// Impacto del portal (administrador): tiempo real de emisión frente al proceso actual por correo.
const adminContentBeforeImpact=adminDashboardContent;
adminDashboardContent=function(d){
 setTimeout(loadAdminImpact,0);
 return `<section id="admin-impact" class="panel admin-section admin-impact"><div class="panel-title"><div><h2>Impacto del portal</h2><p class="small muted">Certificados de vigencia emitidos en el período seleccionado.</p></div></div><div class="panel-body" id="admin-impact-body"><p class="small muted">Calculando…</p></div></section>`+adminContentBeforeImpact(d);
};
function adminDuration(minutes){
 if(minutes===null||minutes===undefined)return 'Sin emisiones';
 if(minutes<1)return 'Menos de 1 min';
 if(minutes<60)return Math.round(minutes)+' min';
 if(minutes<1440)return Math.floor(minutes/60)+' h '+Math.round(minutes%60)+' min';
 return Math.floor(minutes/1440)+' d '+Math.round(minutes%1440/60)+' h';
}
async function loadAdminImpact(){
 const body=document.getElementById('admin-impact-body');if(!body)return;
 const params=new URLSearchParams(location.search),query=new URLSearchParams();
 ['from','to'].forEach(k=>{if(params.get(k))query.set(k,params.get(k));});
 try{
  const d=await api('/api/admin/impact?'+query);if(!document.body.contains(body))return;
  body.innerHTML=`<div class="impact-compare"><div class="impact-before"><span>${esc(d.reference.label)}</span><strong>${esc(d.reference.vigencia)}</strong><small>Vigencia de residencia · viajes: ${esc(d.reference.viajes)}</small></div><div class="impact-arrow" aria-hidden="true">→</div><div class="impact-after"><span>Con el portal (mediana)</span><strong>${esc(adminDuration(d.median_minutes))}</strong><small>Desde que se ingresa la solicitud hasta la firma del certificado</small></div></div>
  <div class="admin-kpis">${adminKpi('Certificados emitidos',adminNumber(d.issued),'Firmados en el período')}${adminKpi('Mediana online',adminDuration(d.median_online_minutes),'Ingreso en el portal → firma')}${adminKpi('Mediana presencial',adminDuration(d.median_presencial_minutes),'Inicio en el mesón → firma e impresión')}${adminKpi('Verificados con Migraciones',adminNumber(d.verified_with_migraciones)+' / '+adminNumber(d.issued),'Resolución consultada automáticamente')}${adminKpi('Comprobaciones automáticas',adminNumber(d.automatic_checks),'Datos cruzados sin digitación del funcionario')}${adminKpi('Avisos por correo',adminNumber(d.emails_sent),d.emails_registered>d.emails_sent?adminNumber(d.emails_registered)+' registrados; el resto sin envío configurado':'Enviados al ciudadano')}</div>
  <p class="small muted">${esc(d.reference.source)}</p>`;
 }catch(error){body.innerHTML='<p class="small muted">No se pudo calcular el impacto: '+esc(error.message)+'</p>';}
}
