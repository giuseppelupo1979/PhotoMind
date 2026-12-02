(() => {
  const post = message => window.webkit.messageHandlers.desktop.postMessage(message);
  async function encode(blob) {
    return await new Promise((resolve,reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result.split(',')[1] || '');
      reader.onerror = reject;
      reader.readAsDataURL(blob);
    });
  }
  window.photoDesktop = {
    async save(blob,name) { await post({op:'save',name,body:await encode(blob)}); },
    async record() { return post({op:'record'}); },
    async endRecord() {
      const {body} = await post({op:'endRecord'});
      return new Blob([Uint8Array.from(atob(body), c=>c.charCodeAt(0))], {type:'audio/wav'});
    }
  };
  window.fetch = async function(path, options={}) {
    const url = new URL(path, location.href);
    if(url.protocol !== 'photomind:' || url.host !== 'app' || !url.pathname.startsWith('/api/')) throw Error('Risorsa non disponibile.');
    if (url.pathname === '/api/shutdown') {
      await post({op:'quit'});
      return new Response('{}', {status:200});
    }
    const raw = options.body;
    const body = raw == null ? '' : await encode(raw instanceof Blob ? raw : new Blob([raw]));
    const out = await post({op:'resource',path:url.pathname+url.search,method:options.method || 'GET',headers:options.headers || {},body});
    return new Response(Uint8Array.from(atob(out.body), c=>c.charCodeAt(0)),{status:out.code,headers:{'Content-Type':out.type}});
  };
  document.addEventListener('DOMContentLoaded', () => {
    const save = document.querySelector('#save');
    if(save) new MutationObserver(()=>post({op:'dirty',value:save.textContent.includes('modifiche')}))
      .observe(save,{childList:true,subtree:true,characterData:true});
    const field = document.querySelector('#folder');
    if(field) {
      const select = document.createElement('button'); select.type='button'; select.className='secondary';
      select.textContent='Scegli cartella nel Finder…';
      select.onclick = async () => { const selection = await post({op:'folder'}); if(selection.path)field.value=selection.path; };
      field.before(select);
    }
    const panel = document.querySelector('#photo-dialog');
    if(!panel || !window.photomindPlus) return;
    const details = document.createElement('details');
    details.innerHTML='<summary>Chiedi a Qwen sulla foto</summary><form><label>La tua domanda <input maxlength="500" required value="Descrivi brevemente la scena e la luce."></label><button class="primary">Analizza sul Mac</button></form><p role="status" aria-live="polite"></p>';
    panel.append(details);
    new MutationObserver(() => {
      if(!panel.open) return;
      const query = panel.dataset.query;
      details.querySelector('input').value = query ? 'Quale dettaglio visibile corrisponde a «'+query.slice(0,320)+'»? Se manca, dillo.' : 'Descrivi brevemente la scena e la luce.';
    }).observe(panel,{attributes:true,attributeFilter:['open']});
    let generation=0;
    panel.addEventListener('close',()=>{generation++;details.open=false;details.querySelector('p').textContent='';});
    details.querySelector('form').onsubmit=async event=>{
      event.preventDefault();
      const seq=++generation,button=details.querySelector('button'),status=details.querySelector('p');
      button.disabled=true; status.textContent='Qwen sta osservando la fotografia…';
      try {
        const result=await post({op:'answer',photo:Number(panel.dataset.photo),question:details.querySelector('input').value});
        if(seq===generation)status.textContent=result.answer;
      } catch(e) { if(seq===generation)status.textContent=String(e); }
      finally{button.disabled=false;}
    };
  });
})();
