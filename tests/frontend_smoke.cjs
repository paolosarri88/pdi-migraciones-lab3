const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict');
const listeners={};
const context=vm.createContext({console,URLSearchParams,Intl,Date,FormData,location:{pathname:'/bandeja',search:''},history:{},document:{addEventListener(){},querySelector(){return null},querySelectorAll(){return[]}},window:{addEventListener(name,handler){listeners[name]=handler;}},setInterval(){},setTimeout(){},clearTimeout(){},localStorage:{}});
for(const file of ['app.js','enhancements.js','portal-v4.js','portal-v5.js','portal-v6.js','portal-v7.js','admin-metrics.js','citizen-access.js','citizen-assistant.js','support.js','vigencia-rm.js','presencial.js','admin-dashboard.js'])vm.runInContext(fs.readFileSync('static/'+file,'utf8'),context,{filename:file});
vm.runInContext(`user={id:2,role:'staff',name:'Funcionario'};boot={catalog:[{id:'x',name:'Trámite'}]};workloadV6={waiting:3,online:12,active:null};`,context);
assert.equal(vm.runInContext(`humanTone('Cerrada')`,context),'rejected');
const side=vm.runInContext('sidebar()',context);assert(side.indexOf('Fila presencial')<side.indexOf('Bandeja de solicitudes'));assert(side.includes('data-count="waiting">3'));assert(side.includes('data-count="online">12'));
const table=vm.runInContext(`requestTable([{id:42,folio:'SOL-42',user_id:1,owner_name:'Persona',type_id:'x',created:'2026-11-01',status:'En revisión'}],true)`,context);assert(table.includes('Fecha de ingreso'));assert(table.includes('href="/expedientes/42"'));assert(!table.includes('Abrir expediente'));
const events=vm.runInContext(`timelineHtml({request:{status:'En revisión'},events:[{id:5,status:'Recibida',note:'<script>bad</script>',created:'2026-11-01T10:00:00-03:00',actor_name:'Sistema'}]})`,context);assert(events.includes('data-v6="edit-event"'));assert(events.includes('data-v7="undo-event"'));assert(events.includes('&lt;script&gt;'));assert(!events.includes('Anotaciones rectificadas'));
console.log('Interfaz: scripts inicializados juntos; contadores, color de cierre, folios enlazados e historial seguro comprobados.');

vm.runInContext('render=()=>{globalThis.latestRouterCalled=true;}',context);listeners.popstate();assert.equal(vm.runInContext('latestRouterCalled',context),true);

const card=vm.runInContext(`documentCard({name:'Documento de identidad',status:'En revisión',document:{id:75,name:'identidad.pdf',size:1024,created:'2026-11-24',review_status:'En revisión',ai_review:JSON.stringify({decision:'observar',reason:'Titular diferente',source:'Microsoft Foundry',checks:[]})}},true,42,false)`,context);
assert(card.includes('IA sugiere: rechazarlo'));assert(card.includes('Generar sugerencia con IA'));assert(card.includes('data-document="75"'));assert(!card.includes('Usar documento existente'));
const missing=vm.runInContext(`documentCard({name:'Antecedente de domicilio',status:'Falta documento',document:null},true,42,false)`,context);assert(missing.includes('Notificar al ciudadano'));assert(!missing.includes('Usar documento existente'));
const citizenCard=vm.runInContext(`documentCard({name:'Documento de identidad',status:'Falta documento',document:null},false,42,false)`,context);assert(!citizenCard.includes('Notificar al ciudadano'));assert(!citizenCard.includes('Generar sugerencia con IA'));
assert(!fs.readFileSync('static/app.js','utf8').includes("panel('Asistencia de revisión'"));
const blockedReview=vm.runInContext(`vigenciaReviewHtml({ready:false,checks:[{title:'Nacimiento',ok:false,reason:'Formulario: 2003-10-25 · Migraciones: 1990-01-01'}],comparison:{declared:{Nombres:'Ana',Apellidos:'Demo','Fecha de nacimiento':'2003-10-25'},identity:{demo_run:'DEMO-CU-001'},registry:{holder_name:'Ana Demo',personal_id:'DEMO-CU-001',birth_date:'1990-01-01'},documents:[]}},false,38)`,context);
assert(blockedReview.includes('aria-disabled="true"'));assert(blockedReview.includes('vigencia-blocked-button'));assert(blockedReview.includes('Fecha de nacimiento no coincide'));assert(blockedReview.includes('25/10/2003'));assert(blockedReview.includes('<th>Formulario</th>'));assert(blockedReview.includes('<th>Cuenta</th>'));assert(!blockedReview.includes('Guardar actualización'));
const rejectedDocument=vm.runInContext(`vigenciaDocumentHtml({id:99,name:'rechazado.pdf',requirement:'Antecedente de residencia',expected:'residence',matches:false,rejected:true,review_status:'Rechazado',review_note:'Presenta el documento correcto.',fields:{name:'ESTE DESGLOSE NO DEBE MOSTRARSE'},text:'TEXTO RECHAZADO'}, {checks:[]})`,context);
assert(rejectedDocument.includes('Rechazado'));assert(rejectedDocument.includes('Presenta el documento correcto.'));assert(!rejectedDocument.includes('vigencia-fields'));assert(!rejectedDocument.includes('ESTE DESGLOSE'));assert(!rejectedDocument.includes('Ver texto extraído del documento'));assert(!rejectedDocument.includes(' open'));

const actionTable=vm.runInContext(`requestTable([{id:41,folio:'SOL-41',type_id:'x',created:'2026-11-01',status:'Cerrada'},{id:42,folio:'SOL-42',type_id:'x',created:'2026-11-01',status:'Requiere antecedentes',display_status:'Esperando respuesta del ciudadano'}],false)`,context);
assert.equal((actionTable.match(/citizen-action-row/g)||[]).length,1);assert(actionTable.includes('state-review'));
const archivedEntry=vm.runInContext(`libraryEntryV6({id:99,name:'archivo.pdf',requirement:'Identidad',review_status:'En revisión',request_status:'Cerrada',folio:'SOL-99',request_id:99})`,context);
assert(archivedEntry.includes('Archivado · solicitud cerrada'));assert(!archivedEntry.includes('>En revisión<'));
const reverseFields=vm.runInContext(`vigenciaExtractedFields({expected:'identity-back',matches:true,fields:{visa:'PERMANENCIA DEFINITIVA',profession:'No informada',mrz:['DEMO']}})`,context);
assert(reverseFields.includes('PERMANENCIA DEFINITIVA'));assert(!reverseFields.includes('Nacimiento'));
(async()=>{
 vm.runInContext(`newRequest=()=>{};fileData=async()=> 'demo';api=async()=>({valid:true,message:'Completo'});draft={type_id:'vigencia-rm',files:[],details:{}}`,context);
 await vm.runInContext(`addDraftFiles([{name:'frente.jpg',size:100}],'Cédula de identidad · anverso')`,context);
 await vm.runInContext(`addDraftFiles([{name:'otra.jpg',size:100}],'Cédula de identidad · anverso')`,context);
 assert.equal(vm.runInContext('draft.files.length',context),1);assert.equal(vm.runInContext('draft.files[0].verification',context),'valid');
 await vm.runInContext(`addDraftFiles([{name:'reverso.jpg',size:100}],'Cédula de identidad · reverso')`,context);
 assert.equal(vm.runInContext('draft.files.length',context),2);
 vm.runInContext(`user={id:16,role:'citizen'};requests=[{id:42,type_id:'vigencia-rm'}];location.pathname='/solicitudes/42';shell=html=>{globalThis.contactGateHtml=html;};decorate=()=>{};api=async()=>({profile:{auth_source:'demo-claveunica',email:'cu-simulada@demo.pdi.cl',notification_email:'',phone:''}});`,context);
 await vm.runInContext('casePage(42,false)',context);
 const gate=vm.runInContext('contactGateHtml',context);assert(gate.includes('Guardar y ver solicitud'));assert(!gate.includes('Documentos del expediente'));assert(!gate.includes('Historial'));
 console.log('Ciudadano: casillas separadas, comprobación previa, archivo único, archivo cerrado y acción pendiente verificados.');
})().catch(error=>{console.error(error);process.exitCode=1;});

assert.equal(vm.runInContext(`hasNotificationContact({auth_source:'demo-claveunica',email:'cu-simulada@demo.pdi.cl',phone:'',notification_email:''})`,context),false);
assert.equal(vm.runInContext(`hasNotificationContact({auth_source:'demo-claveunica',email:'cu-simulada@demo.pdi.cl',phone:'+56 9 1234 5678',notification_email:''})`,context),true);
assert.equal(vm.runInContext(`hasNotificationContact({auth_source:'demo',email:'persona@example.test',phone:'',notification_email:''})`,context),true);
assert.equal(vm.runInContext(`validCitizenNext('/solicitudes/42')`,context),'/solicitudes/42');
assert.equal(vm.runInContext(`validCitizenNext('/solicitudes/42?next=https://example.test')`,context),'/inicio');
const contactScreen=vm.runInContext('requestContactScreen(42)',context);
assert(contactScreen.includes('Guardar y ver solicitud'));assert(!contactScreen.includes('Documentos del expediente'));assert(!contactScreen.includes('Historial de la solicitud'));

for(const [typed,formatted] of [['123456789','12.345.678-9'],['12345678','1.234.567-8'],['12345678k','12.345.678-K'],['12.345.678-9','12.345.678-9'],['',''],['1','1'],['DEMO-CU-001','DEMO-CU-001']])assert.equal(vm.runInContext('formatDemoRun('+JSON.stringify(typed)+')',context),formatted);

const readyReview=vm.runInContext(`vigenciaReviewHtml({ready:true,checks:[{title:'Ok',ok:true,reason:'Todo coincide'}],comparison:{declared:{Nombres:'Ana',Apellidos:'Demo','Fecha de nacimiento':'1990-01-01'},identity:{demo_run:'DEMO-CU-001'},lookup:{matched:true,queried:true,reference:'22222732'},registry:{holder_name:'Ana Demo',personal_id:'DEMO-CU-001',birth_date:'1990-01-01',resolution:'22222732'},documents:[{expected:'residence',matches:true,reference:'22222732',fields:{}}]}},false,38)`,context);
assert(readyReview.includes('Emitir certificado'));
assert(readyReview.includes('Datos contrastados con Servicio Nacional de Migraciones (SERMIG) · Registro simulado.'));
assert(readyReview.includes('Resolución consultada en la base de datos del Servicio Nacional de Migraciones: <strong>22222732</strong>'));
assert.equal((readyReview.match(/class="[^"]*vigencia-anchor"/g)||[]).length,2);
assert(readyReview.includes('Fuente externa</span>SERMIG'));
assert(!readyReview.includes('vigencia-sources'));
assert(!readyReview.includes('La decisión final pertenece al funcionario'));
assert(!readyReview.includes('Se comparan las fuentes entre sí'));
assert(vm.runInContext(`vigenciaHelp('Cédula de identidad · anverso')`,context).includes('por delante'));
assert(vm.runInContext(`vigenciaHelp('Cédula de identidad · reverso')`,context).includes('por detrás'));

const hdr=vm.runInContext(`header(false)`,context);
assert(hdr.indexOf('href="/totem"')!==-1 && hdr.indexOf('href="/totem"')<hdr.indexOf('href="/tramites"'));
vm.runInContext(`user={id:16,role:'citizen',name:'Ana'};`,context);
const citizenAppt=vm.runInContext(`apptCard({id:9,folio:'SOL-9',date:'2026-12-20',time:'10:00',office:'San Francisco 253',status:'Confirmada',code:'CITA-999999',reason:'Motivo interno',request_id:42,booking_source:'vigencia-staff'})`,context);
assert(citizenAppt.includes('Reprogramar cita'));
assert(!citizenAppt.includes('Confirmar asistencia'));
assert(!citizenAppt.includes('Cancelar cita'));
assert(!citizenAppt.includes('Motivo interno'));
assert(citizenAppt.includes('Programada'));assert(!citizenAppt.includes('Confirmada'));
vm.runInContext(`user={id:2,role:'staff',name:'Funcionario'};`,context);
const presReview=vm.runInContext(`vigenciaReviewHtml({ready:false,waiting_for_citizen:true,checks:[{title:'Doc',ok:false,reason:'Falta'}],comparison:{declared:{},identity:{demo_run:'DEMO-001'},documents:[]}},false,42,true)`,context);
assert(presReview.includes('Faltan documentos'));
assert(!presReview.includes('Esperando respuesta del ciudadano'));
assert(!presReview.includes('Citar a la persona'));

vm.runInContext("user={id:3,role:'admin',name:'Administrador'}",context);
const adminSide=vm.runInContext('sidebar()',context);assert(adminSide.includes('Evolución histórica'));assert(!adminSide.includes('/personas'));assert(!adminSide.includes('/bandeja'));
const chart=vm.runInContext("adminChannelChart([{month:'2026-01',online:40,presencial:220}])",context);assert(chart.includes('role="img"'));assert(chart.includes('online 40, presencial 220'));
console.log('Administración: navegación sin fichas ciudadanas y gráfico de canales comprobados.');
