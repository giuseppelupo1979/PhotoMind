export function setupBoard(c){
  const {app,$,on,api,request,msg,button,mutate,chosen,picture,card,setPick,cropB,exporter,loadImg,position}=c;
  let compare=false, alternateFor=null, alternatives=[],zoomPoint=[.5,.5],zoomSerial=0;
  const edition=()=>app.project[app.project.edition];
  function switchSlots(from,to){
    const ed=edition();
    if(to<0||to>=ed.order.length||ed.locked.includes(ed.order[from])||ed.locked.includes(ed.order[to]))return;
    mutate(()=>{[ed.order[from],ed.order[to]]=[ed.order[to],ed.order[from]]});
  }
  async function findAlternatives(id){
    const key=app.project.edition;
    const hits=(await request('/api/similar/'+id)).results;
    if(app.project.edition!==key||!edition().order.includes(id))return;
    alternateFor=id;alternatives=hits.map(p=>p.id);drawBoard();
  }
  function drawBoard(){
    if(!app.project||app.tab!=='board')return;
    const ed=edition();
    $('edition').value=app.project.edition;
    if(document.activeElement!==$('brief'))$('brief').value=app.project.brief;
    const cards=ed.order.map((id,i)=>{
      const locked=ed.locked.includes(id);
      const el=card(id,[['Vedi in A',()=>setPick('A',id)],['Vedi in B',()=>setPick('B',id)],
        [locked?'Sblocca':'Blocca',()=>mutate(()=>{ed.locked=locked?ed.locked.filter(n=>n!==id):[...ed.locked,id]})]],
        (i+1)+' / '+ed.order.length+(locked?' · Bloccata':''));
      el.classList.toggle('locked',locked);
      if(!locked){
        for(const [label,inc] of [['←',-1],['→',1]]){
          let j=i+inc;while(j>=0&&j<ed.order.length&&ed.locked.includes(ed.order[j]))j+=inc;
          if(j>=0&&j<ed.order.length){
            const move=button(label,()=>switchSlots(i,j));
            move.setAttribute('aria-label',(inc<0?'Sposta prima ':'Sposta dopo ')+picture(id).name);el.append(move);
          }
        }
        el.append(button('Alternative',()=>findAlternatives(id)),button('Togli',()=>{
          if(ed.order.slice(i+1).some(n=>ed.locked.includes(n)))return msg('Sblocca prima le posizioni successive per accorciare la serie.',true);
          mutate(()=>ed.order.splice(i,1));
        }));
        el.draggable=true;el.ondragstart=e=>e.dataTransfer.setData('text/plain',String(id));
        el.ondragover=e=>e.preventDefault();el.ondrop=e=>{e.preventDefault();const from=ed.order.indexOf(Number(e.dataTransfer.getData('text/plain')));if(from>=0)switchSlots(from,i)};
      }
      return el;
    });
    $('strip').replaceChildren(...cards);if(!cards.length)$('strip').textContent='La sequenza è vuota. Scegli una foto A e aggiungila al tavolo.';
    const alt=$('alternatives');alt.replaceChildren();
    if(ed.order.includes(alternateFor)&&!ed.locked.includes(alternateFor)){
      const h=document.createElement('h3');h.textContent='Alternative a '+picture(alternateFor).name;alt.append(h);
      const grid=document.createElement('div');grid.className='cards';alt.append(grid);
      for(const id of alternatives.filter(n=>!ed.order.includes(n)).slice(0,5))grid.append(card(id,[
        ['Confronta',()=>{setPick('A',alternateFor);setPick('B',id)}],
        ['Sostituisci',()=>{const i=ed.order.indexOf(alternateFor);if(i<0)return;mutate(()=>ed.order[i]=id);alternateFor=null;drawBoard()}]]));
    }
    const view=$('editions-view');view.replaceChildren();if(compare){
      view.className='compare';for(const key of ['a','b']){
        const col=document.createElement('div'),h=document.createElement('h3');h.textContent='Versione '+key.toUpperCase();col.append(h);
        for(const [i,id] of app.project[key].order.entries())col.append(card(id,[],String(i+1)));
        view.append(col);
      }
    }
  }
  $('edition').onchange=()=>{alternateFor=null;mutate(p=>p.edition=$('edition').value)};
  $('brief').onchange=()=>mutate(p=>p.brief=$('brief').value.trim());
  on('add',()=>{const id=chosen('A');picture(id);const ed=edition();if(ed.order.includes(id))return msg('La fotografia è già nella versione corrente.');mutate(()=>ed.order.push(id))});
  on('copy-edition',()=>{const p=app.project,other=p.edition==='a'?'b':'a';if(p[other].order.length&&!confirm('Sostituire la sequenza della versione '+other.toUpperCase()+'?'))return;mutate(()=>p[other]=structuredClone(edition()));msg('Versione copiata.')});
  on('compare-editions',()=>{compare=!compare;drawBoard()});
  on('suggest-sequence',async()=>{
    const p=app.project,ed=edition(),brief=p.brief.trim();if(!brief)throw Error('Scrivi prima l’intenzione della serie.');
    const {results}=await request('/api/search?q='+encodeURIComponent(brief.slice(0,500))+'&limit=100&relevance=bilanciata');
    if(ed!==edition()||p!==app.project)return;
    const pool=results.map(x=>x.id).filter(n=>!ed.locked.includes(n));
    if(!pool.length)return msg('Il brief non ha prodotto altre immagini sopra soglia.');
    const lockedPositions=ed.order.map((n,i)=>ed.locked.includes(n)?i:-1);
    const length=Math.max(8,1+Math.max(-1,...lockedPositions));
    const order=[];
    for(let i=0;i<length;i++){
      const n=ed.order[i];if(ed.locked.includes(n))order.push(n);
      else if(pool.length)order.push(pool.shift());
      else if(i<Math.max(...lockedPositions))return msg('Troppi pochi candidati per conservare le posizioni bloccate.',true);
      else break;
    }
    mutate(()=>ed.order=order);msg('Proposta di '+order.length+' fotografie. Puoi cambiare ogni posizione libera.');
  });
  async function zoom(){
    if(!app.photos.size)return;
    const serial=++zoomSerial,scale=Number($('zoom').value);
    const ims=await Promise.all(['A','B'].map(k=>loadImg(picture(chosen(k)).thumbnail)));if(serial!==zoomSerial)return;
    ims.forEach((im,i)=>{const cv=$('zoom'+['A','B'][i]);cv.width=Math.min(im.width,Math.max(800,Math.round((cv.clientWidth||window.innerWidth/2)*window.devicePixelRatio)));cv.height=Math.round(cv.width/1.5);
      const w=Math.min(im.width,im.height*1.5)/scale,h=w/1.5;
      const x=Math.max(0,Math.min(im.width-w,zoomPoint[0]*im.width-w/2)),y=Math.max(0,Math.min(im.height-h,zoomPoint[1]*im.height-h/2));
      cv.getContext('2d').drawImage(im,x,y,w,h,0,0,cv.width,cv.height);
      cv.onclick=e=>{const [u,v]=position(e,cv);zoomPoint=[(x+u*w)/im.width,(y+v*h)/im.height];zoom().catch(err=>msg(err.message,true))};
    });
  }
  $('zoom').oninput=()=>zoom().catch(e=>msg(e.message,true));document.addEventListener('selection',()=>{if(chosen('A')&&chosen('B'))zoom().catch(e=>msg(e.message,true))});
  on('pdf',()=>exporter('pdf','Provino.pdf'));on('tsv',()=>exporter('tsv','Sequenza.tsv'));
  let recorder=null,stream=null,timer,audio=null,upload=null,session=0;
  async function uploadVoice(blob,serial){
    if(blob.size>24*1024*1024)throw Error('Nota troppo grande. Usa un file sotto 24 MB.');
    const {id}=await api('/media/voice','POST',blob);
    if(session===serial){audio=id;msg('Nota vocale pronta. Ora puoi memorizzare la decisione.')}
  }
  $('voice-file').onchange=async()=>{try{const file=$('voice-file').files[0];if(file){upload=uploadVoice(file,session);await upload}}catch(e){msg(e.message,true)}finally{upload=null}};
  on('record',async()=>{
    if(recorder?.state==='recording')return;
    if(window.photoDesktop){
      const serial=session;
      await window.photoDesktop.record();
      recorder={state:'recording',stop(){this.state='inactive';clearTimeout(timer);$('end-record').disabled=true;
        upload=window.photoDesktop.endRecord().then(blob=>serial===session?uploadVoice(blob,serial):null)
          .catch(e=>msg(String(e),true)).finally(()=>{upload=null});}};
      timer=setTimeout(()=>{if(recorder?.state==='recording')recorder.stop()},119000);
      $('end-record').disabled=false;msg('Registrazione in corso, fino a due minuti.');return;
    }
    if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder)throw Error('Microfono non disponibile. Puoi allegare una nota audio.');
    const serial=session;
    stream=await navigator.mediaDevices.getUserMedia({audio:true});
    const tracks=stream.getTracks(),chunks=[];
    try{recorder=new MediaRecorder(stream);recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)};
      recorder.onstop=async()=>{clearTimeout(timer);tracks.forEach(t=>t.stop());$('end-record').disabled=true;
        if(serial!==session)return;
        try{upload=uploadVoice(new Blob(chunks,{type:chunks[0]?.type||'audio/webm'}),serial);await upload}catch(e){msg(e.message,true)}finally{upload=null}};
      recorder.start();timer=setTimeout(()=>{if(recorder?.state==='recording')recorder.stop()},119000);$('end-record').disabled=false;msg('Registrazione in corso, fino a due minuti.');
    }catch(e){tracks.forEach(t=>t.stop());throw e}
  });
  on('end-record',()=>{if(recorder?.state==='recording')recorder.stop()});
  on('log-choice',async()=>{
    if(recorder?.state==='recording')throw Error('Termina prima la registrazione.');
    if(upload)await upload;
    const before=chosen('A'),after=chosen('B'),note=$('reason').value.trim();picture(before);picture(after);
    if(before===after)throw Error('Seleziona due scatti diversi per il confronto.');
    if(!note&&!audio)throw Error('Scrivi la motivazione oppure allega una nota vocale.');
    mutate(p=>p.decisions.push({before,after,region:cropB.get(),note,audio,created:new Date().toISOString()}));audio=null;$('reason').value='';$('voice-file').value='';await c.save();
  });
  function history(){
    if(!app.project||app.tab!=='decisions')return;
    const list=$('history');list.replaceChildren();app.project.decisions.forEach((d,i)=>{
      const section=document.createElement('article'),title=document.createElement('h3'),note=document.createElement('p');
      title.textContent=(i+1)+'. '+(app.photos.get(d.before)?.name||'—')+' → '+(app.photos.get(d.after)?.name||'—');note.textContent=d.note;
      section.append(title,new Date(d.created).toLocaleString('it-IT'),note,button('Rivedi confronto e dettaglio',async()=>{setPick('A',d.before);setPick('B',d.after);await cropB.reset();cropB.set(d.region)}));
      if(d.audio){const audioEl=document.createElement('audio');audioEl.controls=true;audioEl.src='/api/studio/media/'+d.audio+'/voice';section.append(audioEl)}
      list.append(section);
    });
  }
  document.addEventListener('projectChanged',()=>{session++;if(recorder?.state==='recording')recorder.stop();audio=null;$('reason').value='';$('voice-file').value='';alternateFor=null;alternatives=[];drawBoard()});
  on('xml',()=>exporter('fcpxml','Decisioni.fcpxml'));
  app.renderers.push(drawBoard,history);
}
