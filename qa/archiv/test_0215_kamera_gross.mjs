// 0.21.15: grosse Kamera im Dashboard - eigener Schliessen-Kreis statt Dashboard-✕,
// Wischen verkleinert, Lade-Hintergrund mit Eis-Effekt (lite: deckend).
// Aufruf im Repo: node qa/archiv/test_0215_kamera_gross.mjs (PLAYWRIGHT_MODULE, CHROMIUM_PATH optional)
import {createRequire} from 'node:module';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const {chromium}=createRequire(process.env.PLAYWRIGHT_MODULE || '/home/dietpi/projekte/tools/browser/x.js')('playwright-core');
const P='config/app/webfrontend/html/';
const HTML=readFileSync(P+'panel.html','utf8').replace(/^<!--#teil ([A-Za-z0-9_-]+\/[A-Za-z0-9_-]+\.(?:css|js))-->\n/gm,(_,f)=>readFileSync(P+f,'utf8'));
const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH || '/usr/bin/chromium',args:['--no-sandbox']});
try{
  for(const lite of [false,true]){
    const page=await browser.newPage({viewport:{width:960,height:480}}), errors=[];
    page.on('pageerror',e=>errors.push(String(e)));
    await page.route('**/*',r=>r.fulfill(new URL(r.request().url()).pathname==='/'?{contentType:'text/html',body:HTML}:{status:204,body:''}));
    await page.goto('http://t.test/'); await page.waitForTimeout(300);
    await page.evaluate(lite=>{ try{bootDone();}catch(e){} ws={readyState:1,send(){}};
      document.documentElement.classList.toggle('lite',lite);
      saverCfg={items:[{type:'camera',uuid:'c',cams:['a','b'],cam:'a',x:0,y:0,w:2,h:1},{type:'clock',x:2,y:0,w:2,h:1}],exit:['x','left','right']};
      saverData={cameras:[{id:'a',name:'A',src:'/a'},{id:'b',name:'B',src:'/b'}]};
      showSaver(); renderSaverGrid(); },lite);
    await page.waitForTimeout(1500);
    const st=()=>page.evaluate(()=>{ const c=document.querySelector('.svw-camera-cell'), x=c.querySelector('.camx'), fr=c.querySelector('.sv-cam-frame'),
      p=c.querySelector('.campills').getBoundingClientRect(), xr=x&&!x.hidden?x.getBoundingClientRect():null, cs=getComputedStyle(fr);
      return {full:c.classList.contains('camfull'), dashX:getComputedStyle(el('svClose')).visibility, camx:!!xr,
        overlap:!!xr&&p.right>xr.left&&p.left<xr.right&&p.bottom>xr.top&&p.top<xr.bottom,
        bg:cs.backgroundColor, blur:cs.backdropFilter, open:!el('saver').classList.contains('hidden')}; });
    const tap=()=>page.click('.svw-camera-cell .sv-cam-frame',{position:{x:30,y:60}});
    const s0=await st(); assert.equal(s0.full,false); assert.equal(s0.camx,false); assert.equal(s0.dashX,'visible');
    await tap(); await page.waitForTimeout(250);
    const s1=await st();
    assert.equal(s1.full,true); assert.equal(s1.camx,true); assert.equal(s1.dashX,'hidden'); assert.equal(s1.overlap,false,'Pillen unter dem ✕');
    if(lite){ assert.match(s1.bg,/^rgb\(/,'lite: deckend'); assert.equal(s1.blur,'none'); }
    else { assert.match(s1.blur,/blur/); assert.match(s1.bg,/(rgba|color\(srgb).*0\.7/,'Eis: durchscheinend'); }
    await page.evaluate(()=>renderSaverGrid()); assert.equal((await st()).camx,true);   // Neuaufbau behaelt den Kreis
    await page.click('.svw-camera-cell .camx'); await page.waitForTimeout(250);
    const s2=await st(); assert.equal(s2.full,false); assert.equal(s2.dashX,'visible'); assert.equal(s2.open,true);
    await tap(); await page.waitForTimeout(250);   // Wischen nach links: verkleinert, Dashboard bleibt offen
    await page.mouse.move(700,300); await page.mouse.down(); await page.mouse.move(400,305,{steps:5}); await page.mouse.up(); await page.waitForTimeout(250);
    const s3=await st(); assert.equal(s3.full,false); assert.equal(s3.open,true);
    assert.deepEqual(errors,[]); console.log('PASS Kamera gross'+(lite?' (lite)':'')); await page.close();
  }
} finally { await browser.close(); }
