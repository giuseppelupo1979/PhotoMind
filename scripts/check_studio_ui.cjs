/* Browser acceptance test for the Mondello fixture, run on an isolated local PhotoMind service. */
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs/promises');
const path=require('node:path');
const [url,output]=process.argv.slice(2);
if(!url||!output||!['localhost','127.0.0.1'].includes(new URL(url).hostname))throw Error('Indicare URL locale di collaudo e cartella risultati.');
(async()=>{
  await fs.mkdir(output,{recursive:true});
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream']});
  try{
    const page=await browser.newPage({viewport:{width:1360,height:950},permissions:['microphone']});
    const errors=[];page.on('pageerror',err=>errors.push(err.message));
    page.setDefaultTimeout(75000);await page.goto(url);
    const probe=await page.request.get(url+'/api/studio/test-mode');
    if(!probe.ok()||!(await probe.json()).isolated)throw Error('Avvia scripts/serve_studio_qa.py prima del collaudo.');
    await page.locator('a[href="/studio"]').click();
    async function until(f,arg){await page.waitForFunction(f,arg,{timeout:85000})}
    const tab=name=>page.locator('[data-tab="'+name+'"]').click();
    const select=(k,n)=>page.selectOption('#pick'+k,String(n));
    const clicks=async(ids)=>{for(const id of ids)await page.click('#'+id)};
    async function dl(id,filename){
      const [d]=await Promise.all([page.waitForEvent('download'),page.click('#'+id)]);assert.equal(await d.failure(),null);
      await d.saveAs(path.join(output,filename));
    }
    await until(()=>document.querySelector('#status').textContent.includes('fotografie disponibili'));
    await clicks(['new']);await page.fill('#new-name','Collaudo isolato Mondello');await page.locator('[value="create"]').click();
    await until(()=>document.querySelector('#status').textContent.includes('Nuovo progetto'));
    await select('A',17);await clicks(['add']);await select('A',18);await clicks(['add']);
    await page.locator('#strip .card').first().getByRole('button',{name:'Blocca',exact:true}).click();
    await clicks(['copy-edition','compare-editions']);
    assert.equal(await page.locator('#editions-view .card').count(),4);
    await page.locator('#strip .card').nth(1).getByRole('button',{name:'Alternative',exact:true}).click();
    await page.locator('#alternatives .card').first().waitFor();
    await dl('pdf','provino.pdf');await dl('tsv','sequenza.tsv');
    await page.fill('#brief','persone sulla spiaggia');await clicks(['suggest-sequence']);
    await until(()=>document.querySelector('#status').textContent.includes('Proposta di')||document.querySelector('#status').textContent.includes('non ha prodotto'));
    assert.equal(await page.locator('#strip .locked strong').count(),1);
    await tab('details');await page.fill('#detail-text','occhi');await clicks(['detail-search']);
    await page.locator('#detail-hits canvas').first().waitFor();assert.equal(await page.locator('#detail-hits .card').count(),2);
    await page.screenshot({path:path.join(output,'ricerca.png')});
    await page.selectOption('#detail-mode','light');await clicks(['crop-search']);await until(()=>document.querySelectorAll('#detail-hits .card').length>2);
    await tab('colori');await page.locator('[data-color="tramonto"]').click();
    await page.locator('#color-hits .card').first().waitFor();
    await page.locator('#color-hits .card').first().getByRole('button',{name:'Mostra dove'}).click();
    await page.locator('#color-hits .card').first().getByRole('button',{name:'Mostra la foto'}).waitFor();
    await page.locator('#color-hits').screenshot({path:path.join(output,'tramonto.png')});
    await page.fill('#color-query','arancio');await page.selectOption('#color-min','.30');await clicks(['color-go']);
    await until(()=>document.querySelector('#color-meta').textContent.includes('30%')||document.querySelector('#color-meta').textContent.startsWith('Nessuna'));
    await page.locator('#color-example summary').click();await page.selectOption('#color-min','.02');await clicks(['color-crop-go']);
    await until(()=>document.querySelector('#color-target .swatches')!==null && !document.querySelector('#color-crop-go').disabled);
    await tab('discover');await select('A',17);await select('B',18);await page.fill('#theme','figure dietro una grata');
    await page.uncheck('#different');await clicks(['discover-go']);await page.locator('#discover-hits .card').first().waitFor();
    await page.locator('#discover-hits .card').first().getByText('Conserva',{exact:true}).click();
    await page.locator('#discover-hits .card').first().getByText('Escludi',{exact:true}).click();
    assert.equal(await page.locator('#saved-hits .card').count(),1);
    await tab('original');
    const photos=(await (await page.request.get(url+'/api/photos')).json()).results;
    await page.setInputFiles('#source-file',photos.find(p=>p.id===17).path);await clicks(['original-go']);
    await page.locator('#original-hits canvas').first().waitFor();
    await tab('place');await clicks(['place-find']);await page.locator('#place-hits canvas').first().waitFor();
    await page.locator('#place-hits .card').first().getByText('Confronta in B',{exact:true}).click();
    await clicks(['place-align']);await until(()=>document.querySelector('#status').textContent.includes('Allineamento pronto'));
    await page.locator('#overlay').click({position:{x:120,y:75}});await dl('ghost','sagoma.png');await dl('diptych','dittico.png');
    await tab('wall');await Promise.all([page.waitForResponse(r=>r.url().endsWith('/media/wall')),page.setInputFiles('#wall-file',photos[0].path)]);
    for(const id of [1,2,3]){await select('A',id);await clicks(['wall-add'])}
    assert.equal(await page.locator('#frames .row').count(),3);await dl('wall-plan','parete.html');await dl('a4','a4.pdf');
    await until(()=>{
      const cv=document.querySelector('#elevation'),g=cv.getContext('2d'),samples=new Set();
      for(let y=.12;y<1;y+=.12)for(let x=.12;x<1;x+=.12)samples.add(g.getImageData(cv.width*x,cv.height*y,1,1).data.join(','));
      return samples.size>12;
    });
    await page.locator('#elevation').screenshot({path:path.join(output,'parete.png')});
    await tab('decisions');await select('A',17);await select('B',18);await page.fill('#reason','Nota di collaudo sul dettaglio della grata');
    const crop=page.locator('#cropB');await crop.scrollIntoViewIfNeeded();const box=await crop.boundingBox();
    await page.mouse.move(box.x+box.width*.3,box.y+box.height*.2);await page.mouse.down();await page.mouse.move(box.x+box.width*.65,box.y+box.height*.65,{steps:5});await page.mouse.up();
    await clicks(['record']);await until(()=>document.querySelector('#status').textContent.includes('Registrazione in corso'));
    await page.waitForTimeout(1100);await clicks(['end-record']);await until(()=>document.querySelector('#status').textContent.includes('Nota vocale pronta'));
    await clicks(['log-choice']);await page.locator('#history audio').waitFor();
    await dl('xml','Decisioni.fcpxml');await page.reload();await tab('decisions');await page.locator('#history audio').waitFor();
    await page.locator('#history button').first().click();assert.match(await page.locator('#history').textContent(),/grata/);
    await page.setViewportSize({width:390,height:844});await tab('board');
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+2),'Overflow su schermo stretto');
    assert.deepEqual(errors,[]);console.log('Sette strumenti e ricerca cromatica attraversati nel browser. Allegati, salvataggio, riapertura, schermo stretto e controlli superati.');
  }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exit(1)});
