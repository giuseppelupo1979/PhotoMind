import {setupBoard} from '/assets/studio-board.js';
import {setupLab} from '/assets/studio-lab.js';
import {setupColor} from '/assets/studio-color.js';
import {setupWall} from '/assets/studio-wall.js';

const $=id=>document.getElementById(id);
const app={photos:new Map(),project:null,id:null,rev:0,dirty:false,tab:'board',token:'',undo:[],renderers:[]};
const fresh=()=>({name:'Senza titolo',brief:'',a:{order:[],locked:[]},b:{order:[],locked:[]},edition:'a',
  decisions:[],dismissed:[],saved:[],wall:{width:400,height:250,frames:[],background:null}});
const msg=(text,bad=false)=>{$('status').textContent=text;$('status').classList.toggle('error',bad)};
function button(text,handler){const b=document.createElement('button');b.textContent=text;b.onclick=async()=>{b.disabled=true;try{await handler()}catch(e){msg(e.message,true)}finally{b.disabled=false}};return b}
function on(id,handler){$(id).onclick=async()=>{const el=$(id);el.disabled=true;try{await handler()}catch(e){msg(e.message,true)}finally{el.disabled=false}}}
async function request(path,method='GET',body=null,format='json'){
  const opt={method,headers:{}};
  if(method!=='GET')opt.headers['X-PhotoMind-Token']=app.token;
  if(body!==null){if(body instanceof Blob){opt.body=body}else{opt.headers['Content-Type']='application/json';opt.body=JSON.stringify(body)}}
  const r=await fetch(path,opt);
  if(!r.ok){let detail;try{detail=(await r.json()).detail}catch{}throw Error(typeof detail==='string'?detail:'Richiesta non riuscita ('+r.status+'). Verifica dati e disco P3.')}
  return format==='blob'?r.blob():r.json();
}
function api(path,method,body,format){return request('/api/studio'+path,method,body,format)}
function download(data,name){if(window.photoDesktop)return window.photoDesktop.save(data,name).catch(e=>msg(String(e),true));const url=URL.createObjectURL(data);const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),20000)}
async function loadImg(src){const im=new Image();im.src=src;await im.decode();return im}
const chosen=slot=>Number($('pick'+slot).value);
function picture(ident){const p=app.photos.get(ident);if(!p)throw Error('Scegli una fotografia disponibile nella galleria.');return p}
function redraw(){for(const draw of app.renderers)draw()}
// The desktop app listens to photomind:dirty instead of reading the button label.
function setDirty(value){app.dirty=value;$('save').textContent=value?'Salva modifiche':'Salva progetto';document.dispatchEvent(new CustomEvent('photomind:dirty',{detail:value}))}
function dirty(){setDirty(true)}
function mutate(fn){app.undo.push(structuredClone(app.project));if(app.undo.length>25)app.undo.shift();fn(app.project);dirty();redraw()}
function openPhoto(media,name){
  if(!media || (media instanceof HTMLImageElement && !media.getAttribute('src')))return;
  const dialog=$('viewer');
  $('viewer-name').textContent=name;
  $('viewer-image').alt=name;
  $('viewer-image').src=media instanceof HTMLCanvasElement ? media.toDataURL() : media.src;
  dialog.showModal();
}
$('viewer-close').onclick=()=>$('viewer').close();
$('viewer').addEventListener('close',()=>$('viewer-image').removeAttribute('src'));
function photoButton(media,name){
  const opener=document.createElement('button');
  opener.type='button';opener.className='photo-open';
  opener.setAttribute('aria-label','Ingrandisci '+name);
  opener.append(media);
  opener.onclick=()=>openPhoto(opener.firstElementChild,name);
  return opener;
}
function card(ident,commands=[],caption=''){
  const p=app.photos.get(ident),el=document.createElement('article');el.className='card';
  if(p){const img=new Image();img.src=p.thumbnail;img.alt=p.name;img.draggable=false;el.append(photoButton(img,p.name))}
  const name=document.createElement('strong');name.textContent=p?.name||'Originale non disponibile';el.append(name);
  if(caption){const c=document.createElement('small');c.textContent=caption;el.append(c)}
  for(const [title,fn] of commands)el.append(button(title,fn));return el;
}
function setPick(slot,id){if(!app.photos.has(id))return;$('pick'+slot).value=String(id);pickChanged(slot)}
let browsingSlot='A', visibleChoices=48;
function drawChooser(){
  const query=$('chooser-filter').value.trim().toLocaleLowerCase('it');
  const matches=[...app.photos.values()].filter(p=>p.name.toLocaleLowerCase('it').includes(query));
  const buttons=matches.slice(0,visibleChoices).map(photo=>{
    const b=document.createElement('button'),im=new Image(),label=document.createElement('span');
    const active=photo.id===chosen(browsingSlot);
    b.type='button';b.setAttribute('aria-pressed',String(active));
    im.src=photo.thumbnail;im.loading='lazy';im.alt='';
    label.textContent=(active?'In '+browsingSlot+' · ':'')+photo.name;b.append(im,label);
    b.onclick=()=>{setPick(browsingSlot,photo.id);$('chooser').close();msg('Foto '+browsingSlot+' · '+photo.name)};
    return b;
  });
  $('chooser-photos').replaceChildren(...buttons);
  $('chooser-count').textContent=matches.length ? buttons.length+' di '+matches.length+' fotografie' : 'Nessuna fotografia con questo nome.';
  $('chooser-more').hidden=buttons.length===matches.length;
}
for(const slot of ['A','B']){
  $('browse'+slot).onclick=()=>{
    browsingSlot=slot;visibleChoices=48;$('chooser-filter').value='';
    $('chooser-title').textContent='Scegli la foto '+slot;drawChooser();$('chooser').showModal();
  };
}
$('chooser-close').onclick=()=>$('chooser').close();
$('chooser-filter').oninput=()=>{visibleChoices=48;drawChooser()};
$('chooser-more').onclick=()=>{
  const firstNew=visibleChoices;visibleChoices+=48;drawChooser();
  $('chooser-photos').children[firstNew]?.focus();
};
function pickChanged(slot){const p=app.photos.get(chosen(slot));if(p){$('image'+slot).src=p.thumbnail;$('image'+slot).alt=p.name;$('capture'+slot).textContent='';
    api('/capture/'+p.id).then(meta=>{if(chosen(slot)===p.id)$('capture'+slot).textContent=meta.collection+' · '+(meta.date||'data di scatto assente')}).catch(e=>msg(e.message,true))}
  document.dispatchEvent(new CustomEvent('selection',{detail:slot}))}
async function listProjects(){
  const list=await api('/projects');const select=$('projects');select.replaceChildren(new Option('Progetto di lavoro',''),...list.map(p=>new Option(p.name,p.id)));
  select.value=app.id||'';
}
function adopt(record){
  app.id=record?.id||null;app.rev=record?.rev||0;app.project=record?.project||fresh();app.undo=[];setDirty(false);redraw();document.dispatchEvent(new Event('projectChanged'));
}
let saving=null;
async function save(){
  if(saving)return saving;
  const snapshot=structuredClone(app.project);
  saving=(async()=>{
    const result=app.id?await api('/projects/'+app.id,'PUT',{rev:app.rev,project:snapshot}):await api('/projects','POST',snapshot);
    app.id=result.id;app.rev=result.rev;
    if(JSON.stringify(snapshot)===JSON.stringify(app.project))setDirty(false);
    localStorage.setItem('photomind-project',app.id);await listProjects();msg('Progetto salvato sul P3.');
    return result;
  })();try{return await saving}finally{saving=null}
}
async function exporter(kind,filename){await save();download(await api('/projects/'+app.id+'/export/'+kind,kind==='fcpxml'?'POST':'GET',null,'blob'),filename)}
function position(ev,canvas){const r=canvas.getBoundingClientRect();return [Math.max(0,Math.min(1,(ev.clientX-r.left)/r.width)),Math.max(0,Math.min(1,(ev.clientY-r.top)/r.height))]}
function cropControl(slot,element='crop'+slot){
  const c=$(element);let region={x:0,y:0,w:1,h:1},start=null,image=null,serial=0;
  const controls=$('region-fields').content.firstElementChild.cloneNode(true);
  c.after(controls);
  const fields=Array.from(controls.querySelectorAll('input'));
  const feedback=controls.querySelector('[role=status]');
  function syncFields(){
    for(const input of fields)input.value=Number((region[input.name]*100).toFixed(2));
    feedback.textContent='';
  }
  function paint(){
    if(!image)return;
    const ctx=c.getContext('2d');ctx.drawImage(image,0,0,c.width,c.height);
    ctx.strokeStyle='#ffae49';ctx.lineWidth=Math.max(c.width/170,2);
    ctx.strokeRect(region.x*c.width,region.y*c.height,region.w*c.width,region.h*c.height);
  }
  function set(r){region={...r};syncFields();paint()}
  controls.querySelector('button').onclick=()=>{
    if(!image){feedback.textContent='Scegli prima una fotografia.';return}
    const values={};
    for(const input of fields){
      if(input.value===''||!input.checkValidity()){input.focus();feedback.textContent='Inserisci una percentuale nel limite indicato.';return}
      values[input.name]=input.valueAsNumber/100;
    }
    if(values.x+values.w>1.000001||values.y+values.h>1.000001){
      feedback.textContent='Il ritaglio uscirebbe dalla foto. Riduci la dimensione o sposta il punto di partenza.';return;
    }
    set(values);feedback.textContent='Ritaglio applicato.';
  };
  async function reset(){
    const t=++serial;set({x:0,y:0,w:1,h:1});const photo=app.photos.get(chosen(slot));if(!photo)return;
    const im=await loadImg(photo.thumbnail);if(t!==serial)return;
    image=im;c.width=im.width;c.height=im.height;c.style.setProperty('--photo-ratio',im.width/im.height);paint();
  }
  c.onpointerdown=e=>{start=position(e,c);c.setPointerCapture(e.pointerId)};
  c.onpointermove=e=>{if(!start)return;const [x,y]=position(e,c);region={x:Math.min(start[0],x),y:Math.min(start[1],y),w:Math.abs(x-start[0]),h:Math.abs(y-start[1])};paint()};
  c.onpointerup=c.onpointercancel=()=>{if(start&&(region.w<.01||region.h<.01))region={x:0,y:0,w:1,h:1};start=null;syncFields();paint()};
  document.addEventListener('selection',e=>{if(e.detail===slot)reset().catch(e=>msg(e.message,true))});
  syncFields();
  return {get:()=>({...region}),set,reset};
}
const ctx={app,$,msg,on,openPhoto,api,request,button,mutate,dirty,download,loadImg,chosen,picture,card,photoButton,setPick,position,exporter,save,redraw};
const cropA=cropControl('A'),cropB=cropControl('B');Object.assign(ctx,{cropA,cropB,cropColor:cropControl('A','cropColor')});
setupBoard(ctx);setupLab(ctx);setupWall(ctx);setupColor(ctx);
const roles={
  board:['Foto A · da aggiungere','Foto B · alternativa da confrontare'],
  details:['Foto A · esempio del dettaglio'],
  colori:['Foto A · esempio di colore'],
  discover:['Foto A · primo riferimento','Foto B · secondo riferimento'],
  original:['Foto A · primo candidato','Foto B · secondo candidato'],
  place:['Foto A · inquadratura di partenza','Foto B · ripresa da allineare'],
  wall:['Foto A · stampa da appendere'],
  decisions:['Foto A · alternativa','Foto B · scatto scelto. Trascina sul dettaglio decisivo']
};
for(const slot of ['A','B']){
  const opener=$('image'+slot).parentElement;
  opener.onclick=()=>openPhoto($('image'+slot),app.photos.get(chosen(slot))?.name||'Foto '+slot);
}
$('enlarge-region').onclick=()=>openPhoto($('cropB'),app.photos.get(chosen('B'))?.name||'Foto B');
function tab(name){
  if(!Object.hasOwn(roles,name))name='board';
  if(app.tab!==name)msg('');
  app.tab=name;$('tool-select').value=name;$('add').hidden=name!=='board';
  const panel=$(name),[first,second]=roles[name],decision=name==='decisions';
  panel.querySelector('[data-picker-slot]').append($('picker'));
  $('picker').classList.toggle('compact',!second);
  $('slotB').hidden=!second;
  $('roleA').textContent=first;
  if(second)$('roleB').textContent=second;
  $('imageB').parentElement.hidden=decision;
  $('cropB').hidden=!decision;
  $('cropB').nextElementSibling.hidden=!decision;
  $('enlarge-region').hidden=!decision;
  for(const p of document.querySelectorAll('.panel'))p.hidden=p!==panel;
  for(const b of document.querySelectorAll('[data-tab]')){
    const active=b.dataset.tab===name;
    b.setAttribute('aria-selected',String(active));b.tabIndex=active?0:-1;
  }
  redraw();
}
function navigate(name){
  if(location.hash!=='#'+name)history.pushState(null,'','#'+name);
  tab(name);
}
ctx.compareInStudio=id=>{setPick('B',id);navigate('board');$('picker').scrollIntoView({block:'start'})};
$('tool-select').onchange=()=>navigate($('tool-select').value);
const tabs=Array.from(document.querySelectorAll('[data-tab]'));
for(const [i,b] of tabs.entries()){
  const panel=$(b.dataset.tab);
  b.id='tab-'+b.dataset.tab;b.setAttribute('role','tab');b.setAttribute('aria-controls',panel.id);
  panel.setAttribute('role','tabpanel');panel.setAttribute('aria-labelledby',b.id);
  panel.querySelector('h2').tabIndex=-1;
  b.onclick=()=>navigate(b.dataset.tab);
  b.onkeydown=e=>{
    const next={ArrowRight:(i+1)%tabs.length,ArrowLeft:(i+tabs.length-1)%tabs.length,Home:0,End:tabs.length-1}[e.key];
    if(next===undefined)return;e.preventDefault();tabs[next].focus();navigate(tabs[next].dataset.tab);
  };
}
document.querySelector('.skip').onclick=e=>{
  e.preventDefault();$(app.tab).querySelector('h2').focus();
};
window.addEventListener('popstate',()=>tab(location.hash.slice(1)));
on('save',save);
on('undo',()=>{if(!app.undo.length)return msg('Nessuna modifica da annullare.');app.project=app.undo.pop();dirty();redraw()});
function mayLeave(){return !app.dirty||confirm('Abbandonare le modifiche non salvate?')}
$('projects').onchange=async()=>{const id=$('projects').value;if(!mayLeave()){$('projects').value=app.id||'';return}try{adopt(id?await api('/projects/'+id):null);localStorage.setItem('photomind-project',id);msg('Progetto aperto.')}catch(e){msg(e.message,true)}};
on('new',()=>{if(mayLeave()){$('new-name').value='';$('new-dialog').showModal()}});
$('new-dialog').onclose=async()=>{if($('new-dialog').returnValue!=='create')return;try{const p=fresh();p.name=$('new-name').value.trim();if(!p.name)return;adopt(await api('/projects','POST',p));await listProjects();localStorage.setItem('photomind-project',app.id);msg('Nuovo progetto sul P3.')}catch(e){msg(e.message,true)}};
window.addEventListener('beforeunload',e=>{if(app.dirty){e.preventDefault();e.returnValue=''}});
async function init(){
 const status=await request('/api/status');app.token=status.token;const {results}=await request('/api/photos');
 $('no-pictures').hidden=results.length>0;
 app.photos=new Map(results.map(p=>[p.id,p]));
 for(const slot of ['A','B']){const el=$('pick'+slot);el.replaceChildren(...results.map(p=>new Option(p.name,p.id)));el.selectedIndex=slot==='B'&&results.length>1?1:0;el.onchange=()=>pickChanged(slot);pickChanged(slot)}
 const list=await api('/projects');const saved=localStorage.getItem('photomind-project');
 const id=list.find(p=>p.id===saved)?.id||list[0]?.id;
 adopt(id?await api('/projects/'+id):null);await listProjects();tab(location.hash.slice(1));msg(results.length+' fotografie disponibili. '+(id?'Progetto riaperto.':'Crea un progetto per conservare le tue scelte.'));
}
init().then(()=>{
  const q=new URLSearchParams(location.search).get('q');
  if(app.tab==='colori'&&q){$('color-query').value=q.slice(0,160);$('color-go').click()}
}).catch(e=>msg(e.message,true));
