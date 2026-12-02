const $ = id => document.getElementById(id);
let token = '', busy = false, watching = false, stopped=false;
function notice(message, error=false){$('notice').hidden=!message;$('notice').textContent=message;$('notice').className=error?'error':'';}
async function api(url, options={}){
  const response=await fetch(url,options);
  if(!response.ok){let d;try{d=await response.json();}catch{}throw Error(typeof d?.detail==='string'?d.detail:`Operazione non riuscita (${response.status}).`);}
  return response.json();
}
function showIndex(){ $('index-dialog').showModal(); }
function detail(photo){$('detail-image').src=photo.thumbnail;$('detail-image').alt=photo.name;$('detail-name').textContent=photo.name;$('detail-path').textContent=photo.path;$('detail-similar').onclick=()=>{$('photo-dialog').close();similar(photo);};$('photo-dialog').showModal();}
function render(photos, title, meta, filtered=false){
  $('results-title').textContent=title;$('results-meta').textContent=meta;$('reset').hidden=!filtered;$('gallery').replaceChildren();$('empty').hidden=filtered||photos.length>0;
  $('no-matches').hidden=true;
  for(const photo of photos){
    const card=document.createElement('article');card.className='card';
    const imageButton=document.createElement('button');imageButton.className='card-image';imageButton.setAttribute('aria-label',`Apri ${photo.name}`);imageButton.onclick=()=>detail(photo);
    const img=document.createElement('img');img.src=photo.thumbnail;img.alt=photo.name;img.loading='lazy';imageButton.append(img);
    const body=document.createElement('div');body.className='card-body';
    const title=document.createElement('h3');title.textContent=photo.name;title.title=photo.name;
    const bottom=document.createElement('div');bottom.className='card-bottom';
    const info=document.createElement('span');info.textContent=photo.score==null?`${photo.width} × ${photo.height}`:`Similarità ${photo.score.toFixed(3)}`;
    const sim=document.createElement('button');sim.textContent='Trova simili ↗';sim.onclick=()=>similar(photo);
    bottom.append(info,sim);body.append(title,bottom);card.append(imageButton,body);$('gallery').append(card);
  }
}
async function gallery(){try{const d=await api('/api/photos');render(d.results,'Il tuo archivio',`${d.results.length} fotografie · ordinate per indicizzazione`);$('nav-count').textContent=d.results.length;}catch(e){notice(e.message,true);}}
async function search(query){
 if(busy||!query.trim())return;
 busy=true;
 $('search-button').disabled=true;
 $('relevance').disabled=true;
 const mode=$('relevance').value;
 notice('Ricerca in corso…');
 try {
   const params=new URLSearchParams({q:query, relevance:mode});
   const d=await api('/api/search?'+params);
   const count=d.results.length;
   render(d.results,`“${query}”`,`${count} ${count===1?'risultato':'risultati'} · ricerca ${mode} · ${d.seconds.toFixed(2)} s`,true);
   if(count===0){
     $('no-matches').textContent=mode==='ampia'
       ? 'Nessuna foto supera la soglia. Prova a descrivere il soggetto con altre parole.'
       : 'Nessuna foto supera la soglia. Prova la ricerca ampia o cambia la descrizione.';
     $('no-matches').hidden=false;
   }
   notice('');
 } catch(e){notice(e.message,true);}
 finally{busy=false;$('search-button').disabled=false;$('relevance').disabled=false;}
}
async function similar(photo){try{const d=await api('/api/similar/'+photo.id);render(d.results,'Connessioni visive',`Fotografie simili a ${photo.name}`,true);notice('');window.scrollTo({top:0,behavior:'smooth'});}catch(e){notice(e.message,true);}}
async function refresh(){
 if(stopped)return;
 try{const s=await api('/api/status');token=s.token;$('connection').textContent='● Solo sul tuo Mac';$('nav-count').textContent=s.count;$('source-label').textContent=s.sample_source?s.sample_source.split('/').pop():'Nessuna cartella';if(!$('folder').value)$('folder').value=s.sample_source;
 if(s.job.state==='running'){watching=true;notice(`Indicizzazione ${s.job.done||0} / ${s.job.total||'…'} · ${s.job.current||'Caricamento modello dal P3'}`);}
 else if(watching){watching=false;if(s.job.state==='error')notice(s.job.error,true);else{const r=s.job.report;notice(`Completato: ${r.indexed} nuove, ${r.unchanged} già presenti, ${r.errors.length} errori · ${r.seconds.toFixed(1)} s`);await gallery();}}
 }catch(e){$('connection').textContent='● Collegamento da verificare';notice(e.message,true);}
}
$('search-form').onsubmit=e=>{e.preventDefault();search($('query').value);};
$('relevance').onchange=()=>search($('query').value);
document.querySelectorAll('[data-query]').forEach(b=>b.onclick=()=>{$('query').value=b.dataset.query;search(b.dataset.query);});
$('all').onclick=$('reset').onclick=()=>{$('query').value='';notice('');gallery();};
$('open-index').onclick=$('empty-index').onclick=showIndex;
$('shutdown').onclick=async()=>{try{await api('/api/shutdown',{method:'POST',headers:{'X-PhotoMind-Token':token}});stopped=true;$('connection').textContent='● PhotoMind chiuso';notice('PhotoMind è stato chiuso. Puoi chiudere questa scheda; per ripartire apri l’app dal Finder.');$('search-button').disabled=true;}catch(e){notice(e.message,true);}};
document.querySelectorAll('[data-close]').forEach(b=>b.onclick=()=>$(b.dataset.close).close());
$('index-form').onsubmit=async e=>{e.preventDefault();try{await api('/api/index',{method:'POST',headers:{'Content-Type':'application/json','X-PhotoMind-Token':token},body:JSON.stringify({folder:$('folder').value.trim().replace(/^['"]|['"]$/g,''),limit:Number($('limit').value)})});$('index-dialog').close();watching=true;await refresh();}catch(err){notice(err.message,true);$('index-dialog').close();}};
(async()=>{await refresh();await gallery();if(new URLSearchParams(location.search).get('indicizza')==='1')showIndex();setInterval(refresh,3000);})();

document.getElementById('to-color').addEventListener('click',function(){
  const q=document.getElementById('query').value.trim();
  this.href=q?'/studio?q='+encodeURIComponent(q.slice(0,160))+'#colori':'/studio#colori';
});
