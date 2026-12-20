// Bildmatrix Audio-Widget: Design (bunt/dunkel/hell) x Modus (normal/lite) x Layout x Ort (Dashboard/Tab)
// Sichtpruefung, keine Asserts. Aufruf im Repo: node qa/archiv/test_0216_audio_bildmatrix.mjs . <ausgabe-ordner>
// (PLAYWRIGHT_MODULE, CHROMIUM_PATH wie die uebrigen Tests). Design-Variablen kommen aus theme_colors.py.
import {createRequire} from 'node:module';
import {readFileSync, mkdirSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
const {chromium}=createRequire(process.env.PLAYWRIGHT_MODULE || '/home/dietpi/projekte/tools/browser/x.js')('playwright-core');
const [ROOT,OUT]=process.argv.slice(2); mkdirSync(OUT,{recursive:true});
const P=ROOT+'/config/app/webfrontend/html/';
const HTML=readFileSync(P+'panel.html','utf8').replace(/^<!--#teil ([A-Za-z0-9_-]+\/[A-Za-z0-9_-]+\.(?:css|js))-->\n/gm,(_,f)=>readFileSync(P+f,'utf8'));
const DV=JSON.parse(execFileSync('python3',['-c','import json,sys; sys.path.insert(0,sys.argv[1]); import theme_colors as t; print(json.dumps({p:t.design_vars({"preset":p}) for p in t.DESIGN_PRESETS}))',ROOT+'/config/app/bin'],{env:{...process.env,PYTHONDONTWRITEBYTECODE:'1'}}).toString());
// Layouts: Viewport, Raster (2/3), Split, Widgets (Cover-Art je Widget)
const L={
  'shelly-2x2':{vw:960,vh:480,grid:2,split:true,items:[['A','album',0,0,2,2],['B','logo',2,0,2,1],['C','trans',2,1,2,1]]},
  'shelly-3x3':{vw:960,vh:480,grid:3,split:true,items:[['A','album',0,0,3,3],['B','logo',3,0,3,2]]},
  'shelly-3x3-klein':{vw:960,vh:480,grid:3,split:true,items:[['A','none',0,0,2,2],['B','trans',3,0,3,2]]},
  'panel480-3x3':{vw:480,vh:480,grid:3,split:false,items:[['A','logo',0,0,3,2]]},
};
const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH || '/usr/bin/chromium',args:['--no-sandbox']});
const cnt={n:0};
for(const design of Object.keys(DV)) for(const lite of [false,true]) for(const [ln,l] of Object.entries(L)){
  const page=await browser.newPage({viewport:{width:l.vw,height:l.vh}}), errs=[];
  page.on('pageerror',e=>errs.push(String(e)));
  await page.route('**/*',r=>r.fulfill(new URL(r.request().url()).pathname==='/'?{contentType:'text/html',body:HTML}:{status:204,body:''}));
  await page.goto('http://t.test/'); await page.waitForTimeout(250);
  await page.evaluate(async({vars,lite,l})=>{
    try{bootDone();}catch(e){} ws={readyState:1,send(){}};
    for(const k in vars) document.documentElement.style.setProperty(k,vars[k]);
    LITE=lite; document.documentElement.classList.toggle('lite',lite); themeSplit=l.split;
    document.documentElement.style.setProperty('--cols', l.split?4:2);   // Panelbreite wie vom Server (240er Module)
    const mk=(w,h,fn)=>{ const c=document.createElement('canvas'); c.width=w; c.height=h; fn(c.getContext('2d'),w,h); return c.toDataURL(); };
    const covers={
      album:mk(300,300,(g,w,h)=>{ const gr=g.createLinearGradient(0,0,w,h); gr.addColorStop(0,'#e94e77'); gr.addColorStop(.5,'#f6c344'); gr.addColorStop(1,'#2b6cb0'); g.fillStyle=gr; g.fillRect(0,0,w,h); g.fillStyle='#111'; g.font='bold 60px sans-serif'; g.fillText('ALBUM',40,170); }),
      logo:mk(200,200,(g,w,h)=>{ g.fillStyle='#fff'; g.fillRect(0,0,w,h); g.fillStyle='#c00'; g.font='bold 54px sans-serif'; g.fillText('SWR3',30,120); }),
      trans:mk(200,200,(g,w,h)=>{ g.fillStyle='#1e88e5'; g.beginPath(); g.arc(100,100,70,0,7); g.fill(); g.fillStyle='#fff'; g.font='bold 40px sans-serif'; g.fillText('FM',70,115); }),
      none:null};
    const U='11111111-2222-3333-4444555566667777';
    const titles={album:['Bohemian Rhapsody','Queen'],logo:['SWR3 live','Die Morningshow mit langem Titel'],trans:['Radio FM',''],none:['Pause','']};
    const blk=(kind)=>{ const src=covers[kind], [t,s]=titles[kind];
      return [{k:'dhead',room:'Küche',name:'Radio Küche'},...(src?[{k:'cover',src}]:[]),{k:'title',text:t,sub:s},
      {k:'row',cells:[{icon:'shuffle',mini:true,on:true,cmd:{uuid:U,cmd:'shuffle/0'}},{icon:'prev',cmd:{uuid:U,cmd:'prev'}},{icon:'pause',big:true,cmd:{uuid:U,cmd:'pause'}},{icon:'next',cmd:{uuid:U,cmd:'next'}},{icon:'power',mini:true,cmd:{uuid:U,cmd:'off'}}]},
      {k:'slider',value:40,min:0,max:100,cmd:{uuid:U,tmpl:'volume/{v}'}}]; };
    const players={}; l.items.forEach(([id,kind])=>players[id]=blk(kind));
    saverCfg={grid:l.grid,exit:['x'],items:l.items.map(([id,,x,y,w,h])=>({type:'player',uuid:id,x,y,w,h}))};
    saverData={players};
    showSaver(); renderSaverGrid();
  },{vars:DV[design],lite,l});
  await page.waitForTimeout(1600);
  const base=`${OUT}/${design}-${lite?'lite':'normal'}-${ln}`;
  await page.screenshot({path:base+'-dashboard.png'}); cnt.n++;
  // Tab: gleiche Belegung in #grid (Karte in Kartenfarbe statt Dashboard-Glas)
  await page.evaluate(l=>{ hideSaver(); const g=el('grid'); g.className='grid cells'; g.innerHTML='';
    const c=l.split?l.grid*2:l.grid, r=l.grid;
    g.style.cssText='display:grid;grid-template-columns:repeat('+c+',1fr);grid-template-rows:repeat('+r+',1fr);gap:10px;padding:10px;height:'+(window.innerHeight-90)+'px';
    renderLayout(g, saverCfg.items, saverData, null, false); },l);
  await page.waitForTimeout(700);
  await page.screenshot({path:base+'-tab.png'}); cnt.n++;
  if(errs.length) console.log('FEHLER', base, errs.slice(0,2));
  await page.close();
}
await browser.close();
console.log(cnt.n,'Bilder in',OUT);
