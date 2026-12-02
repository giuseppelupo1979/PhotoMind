export function setupWall(c){
  const {app,$,msg,on,api,mutate,chosen,picture,button,position,loadImg,download}=c;
  let selected=-1,point=[.5,.5],drag=null,serial=0;
  const images=new Map(),cv=$('elevation'),wall=()=>app.project.wall;
  function cached(src){if(!images.has(src))images.set(src,loadImg(src).catch(e=>{images.delete(src);throw e}));return images.get(src)}
  function size(f){const p=app.photos.get(f.photo);const h=p?f.width*p.height/p.width:f.width;
    return {w:f.width+2*f.border,h:h+2*f.border,printH:h}}
  function valid(f){
    const s=size(f);return f.x+s.w<=wall().width+.001&&f.y+s.h<=wall().height+.001;
  }
  function collides(a,b){const x=size(a),y=size(b);return a.x<b.x+y.w&&b.x<a.x+x.w&&a.y<b.y+y.h&&b.y<a.y+x.h}
  function issues(f,i){return [valid(f)?'':'oltre i bordi',wall().frames.some((v,j)=>j!==i&&collides(f,v))?'sovrapposta':''].filter(Boolean).join(', ')}
  function num(v){return Number(v.toFixed(2))}
  async function paint(clean=false){
    const current=clean?serial:++serial,w=wall(),out=clean?document.createElement('canvas'):cv;
    const bg=w.background?await cached('/api/studio/media/'+w.background+'/wall'):null;
    const thumbs=await Promise.all(w.frames.map(f=>app.photos.has(f.photo)?cached(picture(f.photo).thumbnail):null));
    if(!clean&&current!==serial)return;
    const scale=Math.min(1450/w.width,900/w.height);out.width=Math.max(1,Math.round(w.width*scale));out.height=Math.max(1,Math.round(w.height*scale));
    const g=out.getContext('2d');g.scale(out.width/w.width,out.height/w.height);g.fillStyle='#cec9bf';g.fillRect(0,0,w.width,w.height);
    if(bg)g.drawImage(bg,0,0,w.width,w.height);
    w.frames.forEach((f,i)=>{const s=size(f);g.fillStyle='#f8f6ef';g.fillRect(f.x,f.y,s.w,s.h);
      if(thumbs[i])g.drawImage(thumbs[i],f.x+f.border,f.y+f.border,f.width,s.printH);
      g.strokeStyle=i===selected&&!clean?'#1f825e':'#262728';g.lineWidth=(i===selected&&!clean?3:1)/scale;g.strokeRect(f.x,f.y,s.w,s.h);
      if(!clean&&i===selected){const x=f.x+f.border+point[0]*f.width,y=f.y+f.border+point[1]*s.printH;
        g.beginPath();g.moveTo(x-6/scale,y);g.lineTo(x+6/scale,y);g.moveTo(x,y-6/scale);g.lineTo(x,y+6/scale);g.stroke()}
    });return out;
  }
  function field(row,label,value,max,min=0){
    const l=document.createElement('label'),i=document.createElement('input');i.type='number';i.min=min;i.max=max;i.step='.1';i.value=num(value);l.append(label,i);row.append(l);return i;
  }
  function draw(){
    if(!app.project||app.tab!=='wall')return;
    const w=wall();$('wall-empty').hidden=Boolean(w.frames.length||w.background);$('wall-keys').hidden=!w.frames.length;if(selected>=w.frames.length)selected=w.frames.length-1;
    $('wall-w').value=w.width;$('wall-h').value=w.height;
    const rows=$('frames');rows.replaceChildren();
    w.frames.forEach((f,i)=>{const el=document.createElement('div');el.className='row';const text=document.createElement('strong');
      text.textContent=(i+1)+'. '+(app.photos.get(f.photo)?.name||'Originale assente');el.append(text);
      const x=field(el,'Da sinistra (cm)',f.x,5000),y=field(el,'Dall’alto (cm)',f.y,2000),width=field(el,'Stampa (cm)',f.width,500,2),border=field(el,'Margine (cm)',f.border,50);
      el.append(button('Applica',()=>{if(![x,y,width,border].every(v=>v.value!==''&&v.reportValidity()))throw Error('Correggi le misure indicate.');
        selected=i;mutate(()=>Object.assign(f,{x:+x.value,y:+y.value,width:+width.value,border:+border.value}))}),
        button(i===selected?'Selezionata':'Seleziona',()=>{selected=i;point=[.5,.5];draw()}),button('Rimuovi',()=>{selected=-1;mutate(()=>w.frames.splice(i,1))}));
      const warning=issues(f,i);if(warning)el.append('Attenzione · '+warning);rows.append(el);
    });
    paint().catch(e=>msg(e.message,true));
  }
  on('wall-size',()=>{const x=$('wall-w'),y=$('wall-h');if(!x.value||!y.value||!x.reportValidity()||!y.reportValidity())throw Error('Inserisci le due misure della parete.');
    mutate(p=>Object.assign(p.wall,{width:Number(x.value),height:Number(y.value)}))});
  on('wall-add',()=>{const p=picture(chosen('A')),wd=$('print-w'),bd=$('border');
    if(!wd.value||!bd.value||!wd.reportValidity()||!bd.reportValidity())throw Error('Verifica larghezza e margine.');
    const w=wall(),last=w.frames.at(-1),f={photo:p.id,width:+wd.value,border:+bd.value,x:last?num(last.x+size(last).w+5):5,y:last?last.y:5};
    if(f.x+size(f).w>w.width){f.x=5;if(last)f.y=Math.min(2000,num(last.y+size(last).h+5))}
    selected=w.frames.length;point=[.5,.5];mutate(()=>w.frames.push(f));
  });
  $('wall-file').onchange=async()=>{try{const file=$('wall-file').files[0],p=app.project;if(!file)return;const {id}=await api('/media/wall','POST',file);if(p===app.project)mutate(()=>p.wall.background=id)}catch(e){msg(e.message,true)}};
  function wallPoint(e){const [x,y]=position(e,cv);return [x*wall().width,y*wall().height]}
  cv.onpointerdown=e=>{
    const [x,y]=wallPoint(e),w=wall(),i=w.frames.findLastIndex(f=>{const s=size(f);return x>=f.x&&x<=f.x+s.w&&y>=f.y&&y<=f.y+s.h});
    if(i<0)return;selected=i;drag={i,x,y,frame:{...w.frames[i]}};cv.setPointerCapture(e.pointerId);
  };
  cv.onpointerup=e=>{
    if(!drag)return;const [x,y]=wallPoint(e),{i,frame:f}=drag,dx=x-drag.x,dy=y-drag.y;drag=null;
    if(Math.hypot(dx/wall().width*cv.width,dy/wall().height*cv.height)>4){
      mutate(()=>Object.assign(wall().frames[i],{x:num(Math.min(5000,Math.max(0,f.x+dx))),y:num(Math.min(2000,Math.max(0,f.y+dy)))}));
    }else{point=[Math.max(0,Math.min(1,(x-f.x-f.border)/f.width)),Math.max(0,Math.min(1,(y-f.y-f.border)/size(f).printH))];draw()}
  };
  cv.onkeydown=e=>{
    if(selected<0||!wall().frames[selected])return;
    const delta={ArrowLeft:[-.05,0],ArrowRight:[.05,0],ArrowUp:[0,-.05],ArrowDown:[0,.05]}[e.key];
    if(!delta)return;e.preventDefault();
    point=point.map((n,i)=>Math.max(0,Math.min(1,n+delta[i])));
    msg('Punto di prova al '+Math.round(point[0]*100)+'% da sinistra e al '+Math.round(point[1]*100)+'% dall’alto della stampa.');
    paint().catch(err=>msg(err.message,true));
  };
  cv.onpointercancel=()=>{drag=null};
  on('a4',async()=>{const f=wall().frames[selected];if(!f)throw Error('Seleziona prima una stampa.');
    download(await api('/proof/'+f.photo+'?width='+f.width+'&x='+point[0]+'&y='+point[1],'GET',null,'blob'),'Prova-A4.pdf')});
  on('inspect-wall',async()=>c.openPhoto(await paint(true),'Parete · '+wall().width+' × '+wall().height+' cm'));
  on('wall-plan',async()=>{
    const w=wall();if(!w.frames.length)throw Error('Aggiungi almeno una stampa.');
    const doc=document.implementation.createHTMLDocument('Prospetto · '+app.project.name);doc.documentElement.lang='it';
    const meta=doc.createElement('meta');meta.setAttribute('charset','utf-8');doc.head.prepend(meta);
    const style=doc.createElement('style');style.textContent='body{max-width:1100px;margin:2em auto;font:16px/1.5 system-ui;color:#222}img{max-width:100%;max-height:70vh}table{border-collapse:collapse;font-size:14px}th,td{border-bottom:1px solid #ccc;padding:6px;text-align:left}h2{font-size:20px}@page{size:A4 landscape;margin:12mm}';doc.head.append(style);
    function add(tag,txt){const el=doc.createElement(tag);el.textContent=txt;doc.body.append(el);return el}
    add('h1',app.project.name+' · Prospetto parete');add('p','Parete '+w.width+' × '+w.height+' cm. Origine delle quote sul bordo esterno, in alto a sinistra. Tutte le misure sono in centimetri.');
    const im=doc.createElement('img');im.alt='Prospetto in scala';im.src=(await paint(true)).toDataURL('image/png');doc.body.append(im);
    const table=add('table',''),head=table.createTHead().insertRow();for(const t of ['Stampa e file','X','Y','Stampa L × H','Margine per lato','Cornice L × H','Spazio a destra','Spazio sotto','Verifica']){const th=doc.createElement('th');th.textContent=t;head.append(th)}
    const body=table.createTBody();w.frames.forEach((f,i)=>{const s=size(f),r=body.insertRow(),p=app.photos.get(f.photo);
      for(const v of [(i+1)+'. '+(p?.path||'Originale assente'),f.x,f.y,num(f.width)+' × '+num(s.printH),f.border,num(s.w)+' × '+num(s.h),num(w.width-f.x-s.w),num(w.height-f.y-s.h),issues(f,i)||'Dentro i bordi'])r.insertCell().textContent=v});
    add('h2','Distanze fra cornici');for(let i=0;i<w.frames.length;i++)for(let j=i+1;j<w.frames.length;j++){
      const a=w.frames[i],b=w.frames[j],sa=size(a),sb=size(b),dx=Math.max(0,a.x-b.x-sb.w,b.x-a.x-sa.w),dy=Math.max(0,a.y-b.y-sb.h,b.y-a.y-sa.h);
      add('p',(i+1)+' ↔ '+(j+1)+' · distanza minima fra i bordi '+num(Math.hypot(dx,dy))+' cm · orizzontale '+num(dx)+' · verticale '+num(dy));
    }
    download(new Blob(['<!doctype html>',doc.documentElement.outerHTML],{type:'text/html;charset=utf-8'}),'Parete-quotata.html');
  });
  document.addEventListener('projectChanged',()=>{selected=-1;point=[.5,.5];draw()});app.renderers.push(draw);
}
