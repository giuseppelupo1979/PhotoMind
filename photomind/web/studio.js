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
function download(data,name){const url=URL.createObjectURL(data);const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),20000)}
async function loadImg(src){const im=new Image();im.src=src;await im.decode();return im}
const chosen=slot=>Number($('pick'+slot).value);
function picture(ident){const p=app.photos.get(ident);if(!p)throw Error('Scegli una fotografia disponibile nella galleria.');return p}
function redraw(){for(const draw of app.renderers)draw()}
function dirty(){app.dirty=true;$('save').textContent='Salva modifiche'}
function mutate(fn){app.undo.push(structuredClone(app.project));if(app.undo.length>25)app.undo.shift();fn(app.project);dirty();redraw()}
function card(ident,commands=[],caption=''){
  const p=app.photos.get(ident),el=document.createElement('article');el.className='card';
  if(p){const img=new Image();img.src=p.thumbnail;img.alt=p.name;el.append(img)}
  const name=document.createElement('strong');name.textContent=p?.name||'Originale non disponibile';el.append(name);
  if(caption){const c=document.createElement('small');c.textContent=caption;el.append(c)}
  for(const [title,fn] of commands)el.append(button(title,fn));return el;
}
function setPick(slot,id){if(!app.photos.has(id))return;$('pick'+slot).value=String(id);pickChanged(slot)}
function pickChanged(slot){const p=app.photos.get(chosen(slot));if(p){$('image'+slot).src=p.thumbnail;$('capture'+slot).textContent='';
    api('/capture/'+p.id).then(meta=>{if(chosen(slot)===p.id)$('capture'+slot).textContent=meta.collection+' · '+(meta.date||'data di scatto assente')}).catch(e=>msg(e.message,true))}
  document.dispatchEvent(new CustomEvent('selection',{detail:slot}))}
async function listProjects(){
  const list=await api('/projects');const select=$('projects');select.replaceChildren(new Option('Progetto di lavoro',''),...list.map(p=>new Option(p.name,p.id)));
  select.value=app.id||'';
}
function adopt(record){
  app.id=record?.id||null;app.rev=record?.rev||0;app.project=record?.project||fresh();app.undo=[];app.dirty=false;
  $('save').textContent='Salva progetto';redraw();document.dispatchEvent(new Event('projectChanged'));
}
let saving=null;
async function save(){
  if(saving)return saving;
  const snapshot=structuredClone(app.project);
  saving=(async()=>{
    const result=app.id?await api('/projects/'+app.id,'PUT',{rev:app.rev,project:snapshot}):await api('/projects','POST',snapshot);
    app.id=result.id;app.rev=result.rev;
    if(JSON.stringify(snapshot)===JSON.stringify(app.project)){app.dirty=false;$('save').textContent='Salva progetto'}
    localStorage.setItem('photomind-project',app.id);await listProjects();msg('Progetto salvato sul P3.');
    return result;
  })();try{return await saving}finally{saving=null}
}
async function exporter(kind,filename){await save();download(await api('/projects/'+app.id+'/export/'+kind,kind==='fcpxml'?'POST':'GET',null,'blob'),filename)}
function position(ev,canvas){const r=canvas.getBoundingClientRect();return [Math.max(0,Math.min(1,(ev.clientX-r.left)/r.width)),Math.max(0,Math.min(1,(ev.clientY-r.top)/r.height))]}
function cropControl(slot,element='crop'+slot){
  const c=$(element);let region={x:0,y:0,w:1,h:1},start=null,image=null,serial=0;
  function paint(){if(!image)return;const ctx=c.getContext('2d');ctx.drawImage(image,0,0,c.width,c.height);ctx.strokeStyle='#ffae49';ctx.lineWidth=Math.max(c.width/170,2);ctx.strokeRect(region.x*c.width,region.y*c.height,region.w*c.width,region.h*c.height)}
  async function reset(){const t=++serial;region={x:0,y:0,w:1,h:1};const photo=app.photos.get(chosen(slot));if(!photo)return;const im=await loadImg(photo.thumbnail);if(t!==serial)return;image=im;c.width=im.width;c.height=im.height;paint()}
  c.onpointerdown=e=>{start=position(e,c);c.setPointerCapture(e.pointerId)};
  c.onpointermove=e=>{if(!start)return;const [x,y]=position(e,c);region={x:Math.min(start[0],x),y:Math.min(start[1],y),w:Math.abs(x-start[0]),h:Math.abs(y-start[1])};paint()};
  c.onpointerup=c.onpointercancel=()=>{if(start&&(region.w<.01||region.h<.01))region={x:0,y:0,w:1,h:1};start=null;paint()};
  document.addEventListener('selection',e=>{if(e.detail===slot)reset().catch(e=>msg(e.message,true))});
  return {get:()=>({...region}),set:r=>{region={...r};paint()},reset};
}
const ctx={app,$,msg,on,api,request,button,mutate,dirty,download,loadImg,chosen,picture,card,setPick,position,exporter,save,redraw};
const cropA=cropControl('A'),cropB=cropControl('B');Object.assign(ctx,{cropA,cropB,cropColor:cropControl('A','cropColor')});
setupBoard(ctx);setupLab(ctx);setupWall(ctx);setupColor(ctx);
function tab(name){if(app.tab!==name)msg(app.project?.name+(app.dirty?' · Modifiche da salvare':''));app.tab=name;document.querySelectorAll('.panel').forEach(p=>p.hidden=p.id!==name);document.querySelectorAll('[data-tab]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.tab===name)));redraw()}
document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>tab(b.dataset.tab));
on('save',save);
on('undo',()=>{if(!app.undo.length)return msg('Nessuna modifica da annullare.');app.project=app.undo.pop();dirty();redraw()});
function mayLeave(){return !app.dirty||confirm('Abbandonare le modifiche non salvate?')}
$('projects').onchange=async()=>{const id=$('projects').value;if(!mayLeave()){$('projects').value=app.id||'';return}try{adopt(id?await api('/projects/'+id):null);localStorage.setItem('photomind-project',id);msg('Progetto aperto.')}catch(e){msg(e.message,true)}};
on('new',()=>{if(mayLeave()){$('new-name').value='';$('new-dialog').showModal()}});
$('new-dialog').onclose=async()=>{if($('new-dialog').returnValue!=='create')return;try{const p=fresh();p.name=$('new-name').value.trim();if(!p.name)return;adopt(await api('/projects','POST',p));await listProjects();localStorage.setItem('photomind-project',app.id);msg('Nuovo progetto sul P3.')}catch(e){msg(e.message,true)}};
window.addEventListener('beforeunload',e=>{if(app.dirty){e.preventDefault();e.returnValue=''}});
async function init(){
 const status=await request('/api/status');app.token=status.token;const {results}=await request('/api/photos');
 app.photos=new Map(results.map(p=>[p.id,p]));
 for(const slot of ['A','B']){const el=$('pick'+slot);el.replaceChildren(...results.map(p=>new Option(p.name,p.id)));el.selectedIndex=slot==='B'&&results.length>1?1:0;el.onchange=()=>pickChanged(slot);pickChanged(slot)}
 const list=await api('/projects');const saved=localStorage.getItem('photomind-project');
 const id=list.find(p=>p.id===saved)?.id||list[0]?.id;
 adopt(id?await api('/projects/'+id):null);await listProjects();tab(location.hash==='#colori'?'colori':'board');msg(results.length+' fotografie disponibili. '+(id?'Progetto riaperto.':'Crea un progetto per conservare le tue scelte.'));
}
init().then(()=>{
  const q=new URLSearchParams(location.search).get('q');
  if(app.tab==='colori'&&q){$('color-query').value=q.slice(0,160);$('color-go').click()}
}).catch(e=>msg(e.message,true));
