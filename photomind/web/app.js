const $ = id => document.getElementById(id);
let token = '', watching = false, stopped=false;
function notice(message, error=false){$('notice').hidden=!message;$('notice').textContent=message;$('notice').className=error?'error':'';}
async function api(url, options={}){
  const response=await fetch(url,options);
  if(!response.ok){let d;try{d=await response.json();}catch{}throw Error(typeof d?.detail==='string'?d.detail:`Operazione non riuscita (${response.status}).`);}
  return response.json();
}
function showIndex(){ $('index-dialog').showModal(); }
let currentSearch = null, viewRevision = 0, pendingRead = Promise.resolve();
let choosingFor = null, available = [];

function action(label, handler) {
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = label;
  button.onclick = handler;
  return button;
}

function detail(photo, cropImage) {
  const image = $('detail-image'), toggle = $('toggle-crop');
  image.src = cropImage || photo.thumbnail;
  image.alt = cropImage ? 'Zona proposta di ' + photo.name : photo.name;
  $('photo-dialog').dataset.photo = photo.id;
  $('photo-dialog').dataset.query = currentSearch?.query || '';
  $('detail-name').textContent = photo.name;
  $('detail-path').textContent = photo.path;
  toggle.hidden = !cropImage;
  let cropped = Boolean(cropImage);
  toggle.textContent = 'Guarda la foto intera';
  toggle.onclick = () => {
    cropped = !cropped;
    image.src = cropped ? cropImage : photo.thumbnail;
    image.alt = cropped ? 'Zona proposta di ' + photo.name : photo.name;
    toggle.textContent = cropped ? 'Guarda la foto intera' : 'Ingrandisci il dettaglio';
  };
  $('detail-similar').onclick = () => { $('photo-dialog').close(); similar(photo); };
  $('photo-dialog').showModal();
}

function cropPreview(image, photo) {
  const [x,y,w,h] = photo.box;
  const crop = document.createElement('canvas');
  crop.width = Math.max(1, Math.round(w * image.naturalWidth));
  crop.height = Math.max(1, Math.round(h * image.naturalHeight));
  crop.getContext('2d').drawImage(image, x * image.naturalWidth, y * image.naturalHeight,
    w * image.naturalWidth, h * image.naturalHeight, 0, 0, crop.width, crop.height);
  const button = action('Ingrandisci il dettaglio', () => detail(photo, crop.toDataURL('image/jpeg', .94)));
  button.className = 'crop-preview';
  crop.setAttribute('aria-hidden', 'true');
  button.prepend(crop);
  return button;
}

const kinds = {scene:'Scena intera', detail:'Dettaglio', color:'Colore', mixed:'Scena e colore'};

function render(photos, title, meta, filtered=false, searchState=null) {
  currentSearch = searchState;
  $('gallery').removeAttribute('aria-busy');
  $('results-title').textContent = title;
  $('results-meta').textContent = meta;
  $('reset').hidden = !filtered;
  $('gallery').replaceChildren();
  const wide = photos.filter(p => p.width > 2 * p.height).length;
  $('gallery').classList.toggle('panoramas', wide > photos.length / 2);
  $('empty').hidden = filtered || photos.length > 0;
  $('no-matches').hidden = true;
  $('corrections').hidden = !searchState;
  if (searchState) renderReviews(searchState);
  for (const photo of photos) {
    const card = document.createElement('article');
    card.className = 'card';
    const imageButton = action('', () => detail(photo));
    imageButton.className = 'card-image';
    imageButton.setAttribute('aria-label', 'Apri ' + photo.name);
    const img = document.createElement('img');
    img.src = photo.thumbnail; img.alt = photo.name; img.loading = 'lazy';
    imageButton.append(img);
    const body = document.createElement('div'); body.className = 'card-body';
    const name = document.createElement('h3'); name.textContent = photo.name;
    const bottom = document.createElement('div'); bottom.className = 'card-bottom';
    const info = document.createElement('span');
    const evidence = [];
    if (photo.confirmed) evidence.push('Confermata da te');
    if (photo.coverage != null) evidence.push(Math.round(photo.coverage * 100) + '% della superficie nei toni cercati');
    if (photo.box) evidence.push(photo.box[2] >= .999 ? 'Corrispondenza nella foto intera' : 'Zona proposta');
    if (!evidence.length) evidence.push(photo.score == null ? photo.width + ' × ' + photo.height : 'Somiglianza ' + photo.score.toFixed(3));
    info.textContent = evidence.join(' · ');
    bottom.append(info, action('Trova simili ↗', () => similar(photo)));
    body.append(name, bottom);
    if (photo.box && photo.box[2] < .999) {
      const insert = () => body.prepend(cropPreview(img, photo));
      if (img.complete && img.naturalWidth) insert(); else img.addEventListener('load', insert, {once:true});
    }
    if (searchState) {
      const review = document.createElement('div'); review.className = 'review-actions';
      if (!photo.confirmed) review.append(action('È pertinente', () => saveReview(searchState, photo, 'keep')));
      review.append(action('Escludi', () => saveReview(searchState, photo, 'hide')));
      body.append(review);
    }
    card.append(imageButton, body);
    $('gallery').append(card);
  }
}

function renderReviews(state) {
  $('review-count').textContent = state.reviews.length ? '(' + state.reviews.length + ')' : '';
  $('review-list').replaceChildren();
  for (const photo of state.reviews) {
    const li = document.createElement('li');
    li.append((photo.decision === 'keep' ? 'Confermata' : 'Esclusa') + ' · ', action(photo.name, () => detail(photo)),
      action('Annulla', () => saveReview(state, photo, 'clear')));
    $('review-list').append(li);
  }
}

async function saveReview(state, photo, decision) {
  if (state !== currentSearch || state.saving) return;
  state.saving = true;
  const revision = viewRevision;
  try {
    await api('/api/studio/search/review', {method:'POST',
      headers:{'Content-Type':'application/json','X-PhotoMind-Token':token},
      body:JSON.stringify({query:state.query, mode:state.mode, photo:photo.id, signature:photo.sha256, decision})});
    if (revision !== viewRevision) return;
    if ($('missing-dialog').open) $('missing-dialog').close();
    await search(state.query, state.mode, state.relevance, true);
    if (currentSearch?.query === state.query && viewRevision === revision + 1) {
      notice(decision === 'clear' ? 'Correzione annullata.' : 'Scelta salvata per questa ricerca.');
      $('corrections').querySelector('summary').focus();
    }
  } catch (e) {
    if ($('missing-dialog').open) $('missing-dialog').close();
    notice(e.message, true);
  } finally { state.saving = false; }
}

function drawPicker() {
  const filter = $('filter-missing').value.trim().toLocaleLowerCase();
  const view = $('missing-photos'); view.replaceChildren();
  for (const photo of available.filter(p => p.name.toLocaleLowerCase().includes(filter))) {
    const b = action(photo.name, () => saveReview(choosingFor, photo, 'keep'));
    const img = document.createElement('img');
    img.alt = ''; img.loading = 'lazy'; img.src = photo.thumbnail;
    b.prepend(img); view.append(b);
  }
  if (!view.children.length) view.textContent = 'Nessuna foto con questo nome.';
}

$('pick-missing').onclick = async () => {
  const state = currentSearch;
  try {
    const photos = await api('/api/photos');
    if (!state || state !== currentSearch) return;
    choosingFor = state;
    const kept = new Set(state.reviews.filter(r => r.decision === 'keep').map(r => r.id));
    available = photos.results.filter(p => !kept.has(p.id));
    $('filter-missing').value = ''; drawPicker();
    $('missing-dialog').showModal(); $('filter-missing').focus();
  } catch (e) { notice(e.message, true); }
};
$('filter-missing').oninput = drawPicker;

async function gallery() {
  const revision = ++viewRevision;
  try {
    const d = await api('/api/photos');
    if (revision !== viewRevision) return;
    render(d.results,'Il tuo archivio',d.results.length + ' fotografie · ordinate per indicizzazione');
    $('nav-count').textContent = d.results.length;
  } catch (e) { if (revision === viewRevision) notice(e.message, true); }
}

function search(input, mode=$('search-mode').value, relevance=$('relevance').value, keepOpen=false) {
  const query = input.trim();
  if (!query) return;
  const revision = ++viewRevision;
  currentSearch = null;
  if (!keepOpen) $('corrections').open = false;
  $('gallery').setAttribute('aria-busy','true');
  notice('Ricerca in corso. Al primo utilizzo la preparazione dei dettagli può richiedere un minuto.');
  pendingRead = pendingRead.then(async () => {
    if (revision !== viewRevision) return;
    try {
      const params = new URLSearchParams({q:query, mode, relevance});
      const data = await api('/api/studio/search?' + params);
      if (revision !== viewRevision) return;
      const count = data.results.length;
      const total = data.total > count ? count + ' di ' + data.total : count;
      const minimum = data.minimum == null ? '' : ' · superficie minima ' + Math.round(100 * data.minimum) + '%';
      const meta = total + (data.total === 1 ? ' foto trovata' : ' foto trovate') + ' · ' + kinds[data.kind] + minimum + ' · ' + relevance;
      render(data.results, '“' + query + '”', meta, true, {query, mode, relevance, reviews:data.reviews});
      if (!count) {
        $('no-matches').textContent = 'Nessuna foto con questi criteri. Puoi cambiare le parole, scegliere un altro tipo di ricerca o aggiungere una foto dalle tue correzioni.';
        $('no-matches').hidden = false;
      }
      notice('');
    } catch (e) {
      if (revision === viewRevision) {
        render([], '“' + query + '”', 'Ricerca interrotta', true);
        notice(e.message, true);
      }
    } finally { if (revision === viewRevision) $('gallery').removeAttribute('aria-busy'); }
  });
  return pendingRead;
}

async function similar(photo) {
  const revision = ++viewRevision;
  try {
    const d = await api('/api/similar/' + photo.id);
    if (revision !== viewRevision) return;
    render(d.results,'Connessioni visive','Fotografie simili a ' + photo.name,true);
    notice(''); window.scrollTo({top:0,behavior:'smooth'});
  } catch (e) { if (revision === viewRevision) notice(e.message,true); }
}
async function refresh(){
 if(stopped)return;
 try{const s=await api('/api/status');token=s.token;$('connection').textContent='● Solo sul tuo Mac';$('nav-count').textContent=s.count;$('source-label').textContent=s.sample_source?s.sample_source.split('/').pop():'Nessuna cartella';if(!$('folder').value)$('folder').value=s.sample_source;
 if(s.job.state==='running'){watching=true;const phase=s.job.phase==='studio'?'Preparazione Studio':'Indicizzazione';notice(`${phase} ${s.job.done||0} / ${s.job.total||'…'} · ${s.job.current||'Caricamento modello dal P3'}`);}
 else if(watching){watching=false;if(s.job.state==='error')notice(s.job.error,true);else{const r=s.job.report;const moved=r.relinked?`, ${r.relinked} ritrovate in una nuova posizione`:'';const left=r.remaining_in_folder?` Restano ${r.remaining_in_folder} foto della cartella: riavvia l’indicizzazione per continuare.`:'';notice(`Completato: ${r.indexed} nuove, ${r.unchanged} già presenti${moved}, ${r.errors.length} errori · ${r.seconds.toFixed(1)} s.${left}`);await gallery();}}
 }catch(e){$('connection').textContent='● Collegamento da verificare';notice(e.message,true);}
}
$('search-form').onsubmit=e=>{e.preventDefault();search($('query').value);};
$('search-mode').onchange=$('relevance').onchange=()=>search($('query').value);
document.querySelectorAll('[data-query]').forEach(b=>b.onclick=()=>{$('query').value=b.dataset.query;search(b.dataset.query);});
$('all').onclick=$('reset').onclick=()=>{$('query').value='';notice('');gallery();};
$('open-index').onclick=$('empty-index').onclick=showIndex;
$('shutdown').onclick=async()=>{try{await api('/api/shutdown',{method:'POST',headers:{'X-PhotoMind-Token':token}});stopped=true;$('connection').textContent='● PhotoMind chiuso';notice('PhotoMind è stato chiuso. Puoi chiudere questa scheda; per ripartire apri l’app dal Finder.');$('search-button').disabled=true;}catch(e){notice(e.message,true);}};
document.querySelectorAll('[data-close]').forEach(b=>b.onclick=()=>$(b.dataset.close).close());
$('prune').onclick=async()=>{if(!confirm('Dimenticare le foto cancellate e liberare anteprime e allegati non usati? Gli originali non vengono toccati.'))return;try{const r=await api('/api/maintenance/prune',{method:'POST',headers:{'X-PhotoMind-Token':token}});$('index-dialog').close();notice(`Pulizia completata: ${r.catalog.removed.length} foto dimenticate, ${r.catalog.thumbnails_deleted} anteprime e ${r.studio.media+r.studio.exports} allegati o esportazioni rimossi.${r.catalog.offline_sources?` ${r.catalog.offline_sources} foto su dischi scollegati sono state conservate.`:''}`);await gallery();}catch(e){notice(e.message,true);}};
$('index-form').onsubmit=async e=>{e.preventDefault();try{await api('/api/index',{method:'POST',headers:{'Content-Type':'application/json','X-PhotoMind-Token':token},body:JSON.stringify({folder:$('folder').value.trim().replace(/^['"]|['"]$/g,''),limit:Number($('limit').value)})});$('index-dialog').close();watching=true;await refresh();}catch(err){notice(err.message,true);$('index-dialog').close();}};
(async()=>{await refresh();if (!viewRevision) await gallery();if(new URLSearchParams(location.search).get('indicizza')==='1')showIndex();setInterval(refresh,3000);})();

document.getElementById('to-color').addEventListener('click',function(){
  const q=document.getElementById('query').value.trim();
  this.href=q?'/studio?q='+encodeURIComponent(q.slice(0,160))+'#colori':'/studio#colori';
});
