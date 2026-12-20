// 0.21.13: echte Klicks auf Audio-Widget (Dashboard), Audio-Detailansicht und Kamera-Widget.
// Kein Netzwerk: WebSocket ist eine Attrappe, gesendete Befehle werden mitgeschrieben.
// Aufruf im Repo: node qa/archiv/test_0213_audio_kamera.mjs
//   PLAYWRIGHT_MODULE (Pfad zu playwright-core/x.js), CHROMIUM_PATH optional
import {createRequire} from 'node:module';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const {chromium}=createRequire(process.env.PLAYWRIGHT_MODULE || '/home/dietpi/projekte/tools/browser/x.js')('playwright-core');
// panel.html mit eingesetzten Teilen (wie konfig.seite_bauen)
const P='config/app/webfrontend/html/';
const HTML=readFileSync(P+'panel.html','utf8').replace(/^<!--#teil ([A-Za-z0-9_-]+\/[A-Za-z0-9_-]+\.(?:css|js))-->\n/gm,(_,f)=>readFileSync(P+f,'utf8'));
const U='11111111-2222-3333-4444555566667777';
const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH || '/usr/bin/chromium',args:['--no-sandbox']});
async function seite(w,h){
  const page=await browser.newPage({viewport:{width:w,height:h}}), errors=[];
  page.on('pageerror',e=>errors.push(String(e)));
  await page.route('**/*',r=>r.fulfill(new URL(r.request().url()).pathname==='/'?{contentType:'text/html',body:HTML}:{status:204,body:''}));
  await page.goto('http://t.test/'); await page.waitForTimeout(300);
  await page.evaluate(()=>{ window.__sent=[]; try{bootDone();}catch(e){} ws={readyState:1,send:s=>window.__sent.push(JSON.parse(s))}; });
  return {page,errors};
}
const sent=page=>page.evaluate(()=>window.__sent.filter(m=>m.t==='cmd').map(m=>m.cmd));
try{
  { // Audio-Widget im Dashboard
    const {page,errors}=await seite(960,480);
    await page.evaluate(U=>{
      const cells=[{icon:'shuffle',mini:true,cmd:{uuid:U,cmd:'shuffle/1'}},{icon:'prev',cmd:{uuid:U,cmd:'prev'}},{icon:'play',big:true,cmd:{uuid:U,cmd:'play'}},{icon:'next',cmd:{uuid:U,cmd:'next'}},{icon:'power',mini:true,cmd:{uuid:U,cmd:'off'}}];
      saverCfg={items:[{type:'player',uuid:'Z',x:0,y:0,w:2,h:2}]};
      saverData={players:{Z:[{k:'dhead',room:'Bad',name:'Radio'},{k:'title',text:'Song',sub:'Artist'},{k:'row',cells},{k:'slider',value:30,min:0,max:100,cmd:{uuid:U,tmpl:'volume/{v}'}}]}};
      showSaver(); renderSaverGrid(); },U);
    await page.waitForTimeout(1500);   // SAVER_GUARD
    for(const b of await page.$$('#svGrid .svw-player .sptr [data-c]')){ await b.click(); await page.waitForTimeout(100); }
    await page.click('#svGrid .svw-player .avol [data-av="1"]'); await page.waitForTimeout(100);
    assert.deepEqual(await sent(page),['shuffle/1','prev','play','next','off','volume/35']);
    assert.equal(await page.evaluate(()=>el('saver').classList.contains('hidden')),false);
    assert.deepEqual(errors,[]); console.log('PASS Audio-Widget'); await page.close();
  }
  { // Audio-Detailansicht (Baustein)
    const {page,errors}=await seite(480,480);
    await page.evaluate(U=>{ hideSaver(); wake();
      const blocks=[{k:'dhead',room:'Bad',name:'Radio'},{k:'audiomid',title:'Song',sub:'Artist',vol:{value:30,min:0,max:100,cmd:{uuid:U,tmpl:'volume/{v}'}}},
        {k:'row',cells:[{icon:'prev',cmd:{uuid:U,cmd:'prev'}},{icon:'play',big:true,cmd:{uuid:U,cmd:'play'}},{icon:'next',cmd:{uuid:U,cmd:'next'}}]}];
      view={t:'view',route:{view:'control',id:U},anchor:'bottom',blocks}; renderPanel(blocks); window.__sent.length=0; },U);
    await page.waitForTimeout(1500);
    for(const b of await page.$$('#grid .brow [data-c]')){ await b.click(); await page.waitForTimeout(100); }
    await page.click('#grid .avol [data-av="-1"]'); await page.waitForTimeout(100);
    assert.deepEqual(await sent(page),['prev','play','next','volume/25']);
    assert.deepEqual(errors,[]); console.log('PASS Audio-Detailansicht'); await page.close();
  }
  { // Kamera-Widget 2x1 im Dashboard: Tipp -> ganzes Raster, Pille schaltet nur um, Tipp -> zurueck
    const {page,errors}=await seite(960,480);
    await page.evaluate(()=>{
      saverCfg={items:[{type:'camera',uuid:'c',cams:['a','b'],cam:'a',x:0,y:0,w:2,h:1},{type:'clock',x:2,y:0,w:2,h:1}]};
      saverData={cameras:[{id:'a',name:'A',src:'/a'},{id:'b',name:'B',src:'/b'}]};
      showSaver(); renderSaverGrid(); });
    await page.waitForTimeout(1500);
    const st=()=>page.evaluate(()=>{ const c=document.querySelector('.svw-camera-cell'), a=c.getBoundingClientRect(), g=el('svGrid').getBoundingClientRect();
      return {full:c.classList.contains('camfull'), anteil:Math.round(a.width*a.height/(g.width*g.height)*100), zu:el('saver').classList.contains('hidden')}; });
    const klein=await st(); assert.equal(klein.full,false);
    await page.click('.svw-camera-cell .sv-cam-frame',{position:{x:20,y:20}}); await page.waitForTimeout(200);
    const gross=await st(); assert.equal(gross.full,true); assert.ok(gross.anteil>klein.anteil*3,'Kamera nicht gross'); assert.equal(gross.zu,false);
    await page.click('.svw-camera-cell .campill[data-ci="1"]'); await page.waitForTimeout(200);
    assert.equal((await st()).full,true);
    await page.evaluate(()=>renderSaverGrid()); assert.equal((await st()).full,true);   // Live-Update behaelt die Groesse
    await page.click('.svw-camera-cell .sv-cam-frame',{position:{x:20,y:20}}); await page.waitForTimeout(200);
    assert.deepEqual(await st(),klein);
    assert.deepEqual(errors,[]); console.log('PASS Kamera-Widget gross'); await page.close();
  }
} finally { await browser.close(); }
