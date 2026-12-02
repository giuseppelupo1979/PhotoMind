/* Browser acceptance test for the unified gallery, using the isolated Mondello fixture. */
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const [url, output] = process.argv.slice(2);

async function main() {
  if (!output || !['127.0.0.1','localhost'].includes(new URL(url).hostname)) throw Error('Indica servizio locale e cartella del collaudo.');
  await fs.mkdir(output, {recursive:true});
  const browser = await chromium.launch({channel:'chrome'});
  try {
    const page = await browser.newPage({viewport:{width:1440,height:960}});
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    const probe = await page.request.get(url + '/api/studio/test-mode');
    assert.ok(probe.ok() && (await probe.json()).isolated, 'Usare il servizio di prova isolato');
    page.setDefaultTimeout(75000);
    await page.goto(url);
    await page.locator('#gallery .card').first().waitFor();
    const responseFor = (p) => p.url().includes('/api/studio/search?') && p.ok();
    async function results(action) {
      const [response] = await Promise.all([page.waitForResponse(responseFor), action()]);
      await page.waitForFunction(() => !document.querySelector('#gallery').hasAttribute('aria-busy'));
      return response.json();
    }
    const query = async (q) => {
      await page.fill('#query', q);
      return results(() => page.locator('#query').press('Enter'));
    };
    const stats = [];
    for (const [q,kind] of [['colori freddi','color'],['colori caldi','color'],['spiaggia','scene'],
                            ['spiaggia dai toni freddi','mixed'],['occhi','detail']]) {
      const data = await query(q);
      assert.equal(data.kind,kind);
      if (kind !== 'mixed') assert.ok(data.total);
      stats.push({q,kind,total:data.total,seconds:data.seconds,
        results:data.results.map(({name,score,coverage,box}) => ({name,score,coverage,box}))});
    }
    await page.locator('.crop-preview').first().click();
    assert.ok(await page.locator('#photo-dialog').isVisible());
    await page.locator('#toggle-crop').click();
    assert.match(await page.locator('#detail-image').getAttribute('src'), /thumbnail/);
    await page.keyboard.press('Escape');
    await page.screenshot({path:path.join(output,'occhi.png')});
    const cold = await query('colori freddi');
    assert.ok(cold.results.every((r,i) => r.coverage >= .30 && (i === 0 || cold.results[i-1].coverage >= r.coverage)));
    await page.screenshot({path:path.join(output,'colori-freddi.png')});
    const original = cold.results[0];
    const hidden = await results(() => page.locator('.review-actions').first().getByRole('button',{name:'Escludi'}).click());
    assert.equal(hidden.total,cold.total-1);
    await page.reload(); await page.locator('#gallery .card').first().waitFor();
    assert.equal((await query('COLORI FREDDI')).total,hidden.total);
    await page.locator('#corrections summary').click();
    await page.getByRole('button',{name:'Aggiungi una foto mancante'}).click();
    await page.fill('#filter-missing', original.name);
    const recovered = await results(() => page.locator('#missing-photos button').first().click());
    assert.ok(recovered.results[0].confirmed && recovered.results[0].id === original.id);
    const restored = await results(() => page.locator('#review-list').getByRole('button',{name:'Annulla'}).click());
    assert.equal(restored.total,cold.total); assert.equal(restored.reviews.length,0);
    const strict = await results(() => page.selectOption('#relevance','stretta'));
    assert.ok(strict.results.every(r => r.coverage >= .50));
    await results(() => page.selectOption('#search-mode','scene'));
    assert.match(await page.locator('#results-meta').innerText(),/Scena intera/);
    await page.setViewportSize({width:390,height:844});
    await results(() => page.selectOption('#search-mode','auto'));
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await page.screenshot({path:path.join(output,'mobile.png')});
    await page.goto(url + '/studio#colori');
    await page.selectOption('#color-min','.30');
    await page.getByRole('button',{name:'Colori freddi',exact:true}).click();
    await page.locator('#color-hits .card').first().waitFor();
    assert.ok((await page.locator('#color-meta').innerText()).includes(String(cold.total)));
    await page.getByRole('button',{name:'Mostra dove',exact:true}).first().click();
    await page.getByRole('button',{name:'Mostra la foto',exact:true}).first().waitFor();
    assert.deepEqual(errors,[]);
    await fs.writeFile(path.join(output,'misure.json'),JSON.stringify(stats,null,2));
    console.log(stats.map(({q,total,seconds}) => [q,total,seconds.toFixed(2)]));
  } finally { await browser.close(); }
}
main().catch(e => { console.error(e); process.exitCode = 1; });
