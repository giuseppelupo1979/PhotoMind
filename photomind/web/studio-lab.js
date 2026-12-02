export function setupLab(c){
  const {app,$,msg,on,api,button,mutate,download,loadImg,chosen,picture,card,setPick,position,cropA,photoButton}=c;
  let found=[],aligned=null,generation=0,marks=[],cursor=[.5,.5],keyboardAim=false;
  function appendCards(target,hits,make,empty){
    target.replaceChildren(...hits.map(make));if(!hits.length)target.textContent=empty;
  }
  async function annotated(hit,el){
    const im=await loadImg(hit.thumbnail),cv=document.createElement('canvas');
    cv.width=im.width;cv.height=im.height;cv.setAttribute('aria-label','Zona proposta nella fotografia');
    const g=cv.getContext('2d');g.drawImage(im,0,0);
    g.strokeStyle='#ffae49';g.lineWidth=Math.max(3,cv.width/175);
    if(hit.box){const [x,y,w,h]=hit.box;g.strokeRect(x*cv.width,y*cv.height,w*cv.width,h*cv.height)}
    if(hit.polygon){g.beginPath();hit.polygon.forEach(([x,y],i)=>{if(i)g.lineTo(x*cv.width,y*cv.height);else g.moveTo(x*cv.width,y*cv.height)});g.closePath();g.stroke();
      g.fillStyle='#abffce';for(const point of hit.evidence){g.beginPath();g.arc(point[2]*cv.width,point[3]*cv.height,Math.max(3,cv.width/200),0,2*Math.PI);g.fill()}}
    el.querySelector('img')?.replaceWith(cv);
    if(hit.box&&hit.box[2]<.999){
      const [x,y,w,h]=hit.box,detail=document.createElement('canvas');detail.width=Math.max(1,Math.round(w*im.width));detail.height=Math.max(1,Math.round(h*im.height));
      detail.setAttribute('aria-label','Ingrandimento della regione proposta');detail.getContext('2d').drawImage(im,x*im.width,y*im.height,w*im.width,h*im.height,0,0,detail.width,detail.height);
      const reveal=document.createElement('details'),label=document.createElement('summary');label.textContent='Ingrandisci il dettaglio';reveal.append(label,photoButton(detail,'dettaglio di '+hit.name));cv.closest('.photo-open').after(reveal);
    }
  }
  function evidenceCard(hit,commands,note){
    const el=card(hit.id,commands,note);annotated(hit,el).catch(e=>msg(e.message,true));return el;
  }
  async function findDetail(fromPhoto){
    const body=fromPhoto?{photo:chosen('A'),region:cropA.get(),mode:$('detail-mode').value}:{query:$('detail-text').value.trim(),relevance:$('detail-relevance').value};
    if(!fromPhoto&&!body.query)throw Error('Scrivi il dettaglio da cercare.');
    msg('Confronto dei ritagli. La prima ricerca prepara l’indice sul P3.');
    const hits=await api('/details','POST',body);
    appendCards($('detail-hits'),hits,h=>evidenceCard(h,[['Usa come A',()=>setPick('A',h.id)],['Usa come B',()=>setPick('B',h.id)]],
      (h.box[2]>.999?'Immagine intera':'Regione proposta')+' · '+h.score.toFixed(3)), 'Nessuna fotografia sopra la soglia.');
    $('detail-hits').scrollIntoView({block:'start'});msg(hits.length+' risultati. Il riquadro indica la regione che ha ottenuto il punteggio più alto.');
  }
  on('detail-search',()=>findDetail(false));on('crop-search',()=>findDetail(true));on('reset-crop',()=>cropA.reset());
  function drawDiscover(){
    const p=app.project;if(!p||app.tab!=='discover')return;
    if(document.activeElement!==$('theme'))$('theme').value=p.discoveryBrief||'';
    const list=found.filter(h=>!p.saved.includes(h.id)&&!p.dismissed.includes(h.id));
    appendCards($('discover-hits'),list,h=>card(h.id,[['Affianca in B',()=>setPick('B',h.id)],['Conserva',()=>mutate(()=>p.saved.push(h.id))],['Escludi',()=>mutate(()=>p.dismissed.push(h.id))]],
      h.collection+' · '+(h.date||'data di scatto assente')),'Nessuna proposta visibile. Puoi cambiare i riferimenti o ampliare la ricerca.');
    appendCards($('saved-hits'),p.saved,id=>card(id,[['Usa in A',()=>setPick('A',id)],['Rimuovi',()=>mutate(()=>p.saved=p.saved.filter(n=>n!==id))]]),'Nessuna riscoperta conservata.');
  }
  $('theme').onchange=()=>mutate(p=>p.discoveryBrief=$('theme').value.trim());
  on('discover-go',async()=>{
    const p=app.project,seeds=[...new Set([chosen('A'),chosen('B')])];seeds.forEach(picture);
    if(seeds.length!==2)throw Error('Scegli due fotografie di partenza diverse.');
    const hits=await api('/discover','POST',{seeds,brief:$('theme').value.trim(),different:$('different').checked,exclude:[...p.dismissed,...p.saved]});
    if(app.project!==p)return;mutate(()=>p.references=seeds);found=hits;drawDiscover();msg(hits.length+' accostamenti. Il nome del servizio e la data disponibile accompagnano ogni proposta.');
  });
  on('clear-dismissed',()=>mutate(p=>p.dismissed=[]));app.renderers.push(drawDiscover);
  document.addEventListener('projectChanged',()=>{found=[];const refs=app.project.references||[];if(refs.length===2){setPick('A',refs[0]);setPick('B',refs[1])}drawDiscover()});
  function compareOriginal(slot,id){
    setPick(slot,id);$('original-compare').open=true;$('original-compare').scrollIntoView({block:'start'});
  }
  on('original-go',async()=>{
    const f=$('source-file').files[0];if(!f)throw Error('Scegli prima un ritaglio o la foto della stampa.');
    msg('Verifica delle corrispondenze tra i dettagli.');const result=await api('/original','POST',f);
    const status={nessuno:'Riferimenti insufficienti per identificare un originale.',ambiguo:'Più scatti compatibili. Controlla i punti in comune prima di scegliere.',candidato:'Originale candidato. Controlla i riferimenti segnati sulla fotografia.'}[result.status];
    $('original-status').textContent=status;
    appendCards($('original-hits'),result.results,h=>evidenceCard(h,[['Mostra nel Finder',()=>api('/reveal/'+h.id,'POST')],
      ['Confronta in A',()=>compareOriginal('A',h.id)],['Confronta in B',()=>compareOriginal('B',h.id)]],h.inliers+' punti verificati · '+h.path),'');
    msg(status);
  });
  async function source(slot){return loadImg(picture(chosen(slot)).thumbnail)}
  function paintOverlay(a,b){
    const cv=$('overlay');cv.width=a.width;cv.height=a.height;cv.style.setProperty('--photo-ratio',a.width/a.height);const g=cv.getContext('2d');g.drawImage(a,0,0);
    if(b){g.globalAlpha=Number($('blend').value)/100;g.drawImage(b,0,0,cv.width,cv.height);g.globalAlpha=1}
    g.strokeStyle='#ffaf4f';g.lineWidth=Math.max(3,cv.width/160);for(const [x,y] of marks){
      const size=cv.width*.022;g.beginPath();g.moveTo(x*cv.width-size,y*cv.height);g.lineTo(x*cv.width+size,y*cv.height);
      g.moveTo(x*cv.width,y*cv.height-size);g.lineTo(x*cv.width,y*cv.height+size);g.stroke();
    }
    if(keyboardAim){
      const x=cursor[0]*cv.width,y=cursor[1]*cv.height;
      g.strokeStyle='white';g.lineWidth=Math.max(2,cv.width/350);g.beginPath();g.arc(x,y,cv.width*.016,0,2*Math.PI);g.stroke();
    }
  }
  async function repaint(){if(!app.photos.size)return;const serial=generation,a=await source('A');if(serial===generation)paintOverlay(a,aligned)}
  document.addEventListener('selection',e=>{generation++;aligned=null;$('blend').disabled=true;if(e.detail==='A'){marks=[];cursor=[.5,.5]}if(app.tab==='place')repaint().catch(err=>msg(err.message,true))});
  app.renderers.push(()=>{if(app.tab==='place')repaint().catch(e=>msg(e.message,true))});
  const overlay=$('overlay');
  const paintAim=()=>repaint().catch(err=>msg(err.message,true));
  function mark(point){
    if(marks.length>=2)marks=[];
    marks.push([...point]);msg('Riferimento '+marks.length+' di 2 segnato sulla sagoma.');paintAim();
  }
  overlay.onclick=e=>{keyboardAim=false;mark(position(e,overlay))};
  overlay.onblur=()=>{keyboardAim=false;paintAim()};
  overlay.onkeydown=e=>{
    const step=e.shiftKey ? .10 : .02;
    const delta={ArrowLeft:[-step,0],ArrowRight:[step,0],ArrowUp:[0,-step],ArrowDown:[0,step]}[e.key];
    if(!delta && e.key!=='Enter' && e.key!==' ')return;
    e.preventDefault();keyboardAim=true;
    if(delta){cursor=cursor.map((n,i)=>Math.max(0,Math.min(1,n+delta[i])));paintAim();
      msg('Mirino al '+Math.round(cursor[0]*100)+'% da sinistra e al '+Math.round(cursor[1]*100)+'% dall’alto.');}
    else mark(cursor);
  };
  $('blend').oninput=()=>repaint().catch(e=>msg(e.message,true));
  on('place-find',async()=>{
    const hits=await api('/places/'+chosen('A'));appendCards($('place-hits'),hits,h=>evidenceCard(h,[['Confronta in B',()=>setPick('B',h.id)]],
      h.inliers+' punti · '+(h.date||'data assente')),'Nessun punto di vista verificabile nell’archivio.');msg(hits.length+' riprese geometricamente compatibili.');
  });
  on('place-align',async()=>{
    const first=chosen('A'),second=chosen('B'),serial=generation;if(first===second)throw Error('Scegli due riprese diverse.');
    const blob=await api('/align','POST',{first,second},'blob'),url=URL.createObjectURL(blob);
    try{const im=await loadImg(url);if(serial!==generation)return;aligned=im;$('blend').disabled=false;await repaint();$('overlay').scrollIntoView({block:'start'});msg('Allineamento pronto. Sposta il cursore per alternare le riprese.')}finally{URL.revokeObjectURL(url)}
  });
  on('inspect-overlay',async()=>{picture(chosen('A'));await repaint();c.openPhoto(overlay,'Confronto del luogo · '+picture(chosen('A')).name)});
  const canvasBlob=cv=>new Promise((resolve,reject)=>cv.toBlob(b=>b?resolve(b):reject(Error('Immagine non esportabile.')),'image/png'));
  on('ghost',async()=>{
    const im=await source('A'),cv=document.createElement('canvas');cv.width=im.width;cv.height=im.height;const g=cv.getContext('2d');g.drawImage(im,0,0);
    const data=g.getImageData(0,0,cv.width,cv.height),a=data.data,gray=new Float32Array(cv.width*cv.height);
    for(let i=0;i<gray.length;i++)gray[i]=.299*a[4*i]+.587*a[4*i+1]+.114*a[4*i+2];
    a.fill(0);for(let y=1;y<cv.height-1;y++)for(let x=1;x<cv.width-1;x++){const i=y*cv.width+x,v=Math.abs(gray[i+1]-gray[i-1])+Math.abs(gray[i+cv.width]-gray[i-cv.width]);if(v>30){a[4*i]=248;a[4*i+1]=222;a[4*i+2]=148;a[4*i+3]=Math.min(255,v*2.7)}}
    g.putImageData(data,0,0);g.strokeStyle='#ff7052';g.lineWidth=4;
    for(const [x,y] of marks){const px=x*cv.width,py=y*cv.height;g.beginPath();g.arc(px,py,cv.width*.023,0,2*Math.PI);g.stroke()}
    download(await canvasBlob(cv),'Sagoma-'+picture(chosen('A')).name+'.png');
  });
  on('diptych',async()=>{
    const [a,b]=await Promise.all([source('A'),aligned?Promise.resolve(aligned):source('B')]),cv=document.createElement('canvas');const w=1200,h=800;
    cv.width=2*w;cv.height=h+56;const g=cv.getContext('2d');g.fillStyle='#151b20';g.fillRect(0,0,cv.width,cv.height);
    [a,b].forEach((im,i)=>{const s=Math.min(w/im.width,h/im.height);g.drawImage(im,i*w+(w-im.width*s)/2,(h-im.height*s)/2,im.width*s,im.height*s);
      g.fillStyle='#fff';g.font='23px sans-serif';g.fillText(picture(chosen(i?'B':'A')).name+(i&&aligned?' · allineata':''),i*w+20,h+35)});
    download(await canvasBlob(cv),'Dittico.png');
  });
}
