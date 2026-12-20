// 0.21.16: Cover-Hintergrund des Audio-Widgets. Grundfarbe nach Ort (Tab = Kartenfarbe,
// Dashboard = dunkler Rahmen), Schicht nur mit Cover, lite-Ton aus der kraeftigsten Coverfarbe.
// Aufruf im Repo: node qa/archiv/test_0216_audio_cover.mjs (PLAYWRIGHT_MODULE, CHROMIUM_PATH optional)
import {createRequire} from 'node:module';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const {chromium}=createRequire(process.env.PLAYWRIGHT_MODULE || '/home/dietpi/projekte/tools/browser/x.js')('playwright-core');
const P='config/app/webfrontend/html/';
const HTML=readFileSync(P+'panel.html','utf8').replace(/^<!--#teil ([A-Za-z0-9_-]+\/[A-Za-z0-9_-]+\.(?:css|js))-->\n/gm,(_,f)=>readFileSync(P+f,'utf8'));
// Design "bunt" (Standard): helle Karten, dunkler Rahmen mit heller Schrift
const BUNT={'--bg':'#0d0f1a','--bezel':'#0d0f1a','--bezel-ink':'#ecebff','--bezel-ink-rgb':'236,235,255','--screen':'#f1eeff','--tile':'#ffffff','--ink':'#1f2440','--muted':'#565c7c','--wash':'31,36,64','--face-1':'#ffedb8'};
const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH || '/usr/bin/chromium',args:['--no-sandbox']});
try{
  const page=await browser.newPage({viewport:{width:960,height:480}}), errors=[];
  page.on('pageerror',e=>errors.push(String(e)));
  await page.route('**/*',r=>r.fulfill(new URL(r.request().url()).pathname==='/'?{contentType:'text/html',body:HTML}:{status:204,body:''}));
  await page.goto('http://t.test/'); await page.waitForTimeout(300);
  const r=await page.evaluate(async(V)=>{ try{bootDone();}catch(e){} ws={readyState:1,send(){}};
    for(const k in V) document.documentElement.style.setProperty(k,V[k]);
    document.documentElement.style.setProperty('--cols',4); themeSplit=true;
    const mk=fn=>{ const c=document.createElement('canvas'); c.width=c.height=64; fn(c.getContext('2d')); return c.toDataURL(); };
    const C={weiss:mk(g=>{g.fillStyle='#fff';g.fillRect(0,0,64,64);g.fillStyle='#444';g.fillRect(10,25,44,14);}),
      rotAufWeiss:mk(g=>{g.fillStyle='#fff';g.fillRect(0,0,64,64);g.fillStyle='#d00';g.fillRect(8,20,48,24);}),
      blauTransparent:mk(g=>{g.fillStyle='#1e88e5';g.beginPath();g.arc(32,32,20,0,7);g.fill();})};
    const blk=src=>[{k:'dhead',room:'Küche',name:'Radio'},...(src?[{k:'cover',src}]:[]),{k:'title',text:'Titel',sub:''},{k:'row',cells:[]},{k:'slider',value:40,min:0,max:100,cmd:{uuid:'11111111-2222-3333-4444555566667777',tmpl:'volume/{v}'}}];
    saverCfg={grid:2,exit:['x'],items:[{type:'player',uuid:'A',x:0,y:0,w:2,h:2},{type:'player',uuid:'B',x:2,y:0,w:2,h:2}]};
    saverData={players:{A:blk(C.rotAufWeiss),B:blk(null)}};
    showSaver(); renderSaverGrid(); await new Promise(res=>setTimeout(res,400));
    const card=u=>[...document.querySelectorAll('#svGrid .svw-player')][u];
    const after=c=>getComputedStyle(c.querySelector('.dcover'),'::after');
    const out={dashBase:getComputedStyle(card(0)).getPropertyValue('--cov-base').trim(), mitCover:after(card(0)).display, ohneCover:after(card(1)).display};
    // lite-Ton: covTint direkt mit geladenen Bildern
    const tint={};
    for(const [k,src] of Object.entries(C)){ const img=new Image(); img.src=src; await img.decode(); const c=document.createElement('div'); covTint(c,img);
      tint[k]=c.classList.contains('covtint')?c.style.getPropertyValue('--cov-tint-rgb'):null; }
    out.tint=tint;
    // Tab: Grundfarbe = Kartenfarbe
    hideSaver(); const g=el('grid'); g.className='grid cells'; g.innerHTML=''; g.style.cssText='display:grid;grid-template-columns:repeat(4,1fr);grid-template-rows:repeat(2,1fr);height:380px';
    renderLayout(g, saverCfg.items, saverData, null, false);
    out.tabBase=getComputedStyle(g.querySelector('.svw-player')).getPropertyValue('--cov-base').trim();
    return out; }, BUNT);
  assert.equal(r.dashBase,'#0d0f1a','Dashboard: Schicht in Rahmenfarbe (helle Schrift)');
  assert.equal(r.tabBase,'#ffffff','Tab: Schicht in Kartenfarbe');
  assert.equal(r.mitCover,'block'); assert.equal(r.ohneCover,'none','ohne Cover keine Schicht');
  assert.equal(r.tint.weiss,null,'graues/weisses Cover: kein Ton');
  assert.equal(r.tint.rotAufWeiss.split(',')[0]>180 && r.tint.rotAufWeiss.split(',')[1]<60,true,'kraeftigste Farbe (rot), nicht Mittelwert');
  assert.ok(r.tint.blauTransparent && +r.tint.blauTransparent.split(',')[2]>180,'durchsichtige Pixel zaehlen nicht');
  assert.deepEqual(errors,[]);
  console.log('PASS Audio-Cover', JSON.stringify(r.tint));
} finally { await browser.close(); }
