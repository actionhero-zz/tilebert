// 0.21.17: Kamerawechsel zeigt kein "Bild defekt"-Symbol. Das alte Bild bekommt beim Anhalten
// src="" und blendete noch 0,15 s aus - Chrome zeichnete solange Symbol und Rahmen. Ebenso bei Ladefehler.
// Aufruf im Repo: node qa/archiv/test_0217_kamera_wechsel.mjs (PLAYWRIGHT_MODULE, CHROMIUM_PATH optional)
import {createRequire} from 'node:module';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const {chromium}=createRequire(process.env.PLAYWRIGHT_MODULE || '/home/dietpi/projekte/tools/browser/x.js')('playwright-core');
const P='config/app/webfrontend/html/';
const HTML=readFileSync(P+'panel.html','utf8').replace(/^<!--#teil ([A-Za-z0-9_-]+\/[A-Za-z0-9_-]+\.(?:css|js))-->\n/gm,(_,f)=>readFileSync(P+f,'utf8'));
// 1x1-JPEG
const JPG=Buffer.from('/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAP//////////////////////////////////////////////////////////////////////////////////////wgALCAABAAEBAREA/8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABPxA=','base64');
const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH || '/usr/bin/chromium',args:['--no-sandbox']});
try{
  for(const lite of [false,true]){
    const page=await browser.newPage({viewport:{width:960,height:480}}), errors=[];
    page.on('pageerror',e=>errors.push(String(e)));
    await page.route('**/*',async r=>{ const u=new URL(r.request().url());
      if(u.pathname==='/') return r.fulfill({contentType:'text/html',body:HTML});
      const id=u.searchParams.get('id');
      if(id==='c') return r.fulfill({status:500,body:''});                       // Kamera c: Fehler
      await new Promise(s=>setTimeout(s,id==='b'?800:20));                       // Kamera b: langsam
      return r.fulfill({contentType:'image/jpeg',body:JPG}); });
    await page.goto('http://t.test/'); await page.waitForTimeout(300);
    await page.evaluate(lite=>{ try{bootDone();}catch(e){} ws={readyState:1,send(){}}; LITE=lite; document.documentElement.classList.toggle('lite',lite);
      saverCfg={items:[{type:'camera',uuid:'k',cams:['a','b','c'],cam:'a',x:0,y:0,w:2,h:1},{type:'clock',x:2,y:0,w:2,h:1}],exit:['x']};
      saverData={cameras:['a','b','c'].map(id=>({id,name:id,src:'/mjpeg?id='+id}))};
      showSaver(); renderSaverGrid(); },lite);
    await page.waitForTimeout(800);
    const vis=()=>page.evaluate(()=>[...document.querySelectorAll('img.camimg')].map(i=>getComputedStyle(i).visibility));
    assert.deepEqual(await vis(),['visible','hidden','hidden'],'nur das geladene Bild sichtbar');
    await page.click('.campill[data-ci="1"]');
    assert.deepEqual(await vis(),['hidden','hidden','hidden'],'beim Wechsel: altes Bild sofort weg, neues erst nach dem Laden');
    await page.waitForTimeout(1200);
    assert.deepEqual(await vis(),['hidden','visible','hidden']);
    await page.click('.campill[data-ci="2"]'); await page.waitForTimeout(400);
    const c=await page.evaluate(()=>{ const i=document.querySelectorAll('img.camimg')[2]; return {err:i.classList.contains('camleer'), vis:getComputedStyle(i).visibility}; });
    assert.deepEqual(c,{err:true,vis:'hidden'},'Ladefehler: kein Symbol, nur Statuszeile');
    assert.deepEqual(errors,[]); console.log('PASS Kamerawechsel'+(lite?' (lite)':'')); await page.close();
  }
} finally { await browser.close(); }
