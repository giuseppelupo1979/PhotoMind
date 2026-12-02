export function setupColor(c){
  const {app,$,msg,on,api,button,mutate,chosen,card,setPick,cropColor,loadImg}=c;
  let serial=0;
  function swatches(colors,percent){
    const row=document.createElement('div');row.className='swatches';
    for(const entry of colors){
      const item=document.createElement('span'),chip=document.createElement('canvas');
      chip.width=24;chip.height=18;const g=chip.getContext('2d');g.fillStyle=entry.hex;g.fillRect(0,0,24,18);
      const share=Math.round(entry.share*100)+'%';chip.setAttribute('aria-label',entry.hex);
      item.title=entry.hex+(percent?' · '+share:'');item.append(chip,percent?share:entry.hex.toUpperCase());row.append(item);
    }
    return row;
  }
  async function search(byPhoto=false){
    const id=++serial;
    const body={minimum:Number($('color-min').value),require_all:$('color-all').checked};
    if(byPhoto){body.photo=chosen('A');c.picture(body.photo);body.region=cropColor.get()}
    else {body.query=$('color-query').value.trim();if(!body.query)throw Error('Scrivi un colore o scegli una palette.')}
    $('color-meta').textContent='Misuro i colori delle fotografie…';$('color-hits').replaceChildren();$('color-target').replaceChildren();
    let result;
    try{result=await api('/colors','POST',body)}catch(e){if(serial===id)$('color-meta').textContent='Ricerca interrotta.';throw e}
    if(id!==serial)return;
    $('color-target').replaceChildren(result.temperature?'Esempi dei toni cercati':'Palette cercata',swatches(result.target,false));
    $('color-meta').textContent=result.total?(result.total===1?'1 fotografia compatibile':result.total+' fotografie compatibili')+
      (result.total>50?' · mostro le prime 50':'')+' · almeno '+Math.round(body.minimum*100)+'% della superficie.':
      'Nessuna fotografia raggiunge la superficie e i colori richiesti.';
    const view=$('color-hits');
    for(const hit of result.results){
      const el=card(hit.id,[],Math.round(hit.coverage*100)+'% della foto vicino ai colori cercati');
      el.append(swatches(hit.palette,true));
      const original=el.querySelector('img');let map=null,shown=false;
      const inspect=button('Mostra dove',async()=>{
        if(shown){original.src=hit.thumbnail;shown=false;inspect.textContent='Mostra dove';return}
        if(!map){const blob=await api('/colors/'+hit.id+'/map','POST',body,'blob');
          map=document.createElement('canvas');const url=URL.createObjectURL(blob);
          try{const im=await loadImg(url);map.width=im.width;map.height=im.height;map.getContext('2d').drawImage(im,0,0)}finally{URL.revokeObjectURL(url)}}
        original.src=map.toDataURL('image/jpeg');shown=true;inspect.textContent='Mostra la foto';
      });
      el.append(inspect,button('Confronta in B',()=>c.compareInStudio(hit.id)),button('Aggiungi alla serie',()=>{
        const ed=app.project[app.project.edition];if(ed.order.includes(hit.id))return msg('La fotografia è già nella versione corrente.');
        mutate(()=>ed.order.push(hit.id));msg('Aggiunta alla versione '+app.project.edition.toUpperCase()+'.');
      }));view.append(el);
    }
    msg($('color-meta').textContent);
  }
  on('color-go',()=>search());on('color-crop-go',()=>search(true));on('color-crop-reset',()=>cropColor.reset());
  on('use-color',()=>{$('color-query').value=$('color-picker').value;return search()});
  $('color-query').onkeydown=e=>{if(e.key==='Enter')$('color-go').click()};
  for(const el of document.querySelectorAll('[data-color]'))el.onclick=async()=>{try{$('color-query').value=el.dataset.color;await search()}catch(e){msg(e.message,true)}};
}
