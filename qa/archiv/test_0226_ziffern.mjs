// 0.21.26: Gerollte Ziffern sind nach dem Tippen auf +/− sichtbar (Lautstaerke, Dimmer, Sollwert). Gegen eine Demo, nie gegen eine echte Anlage:
//   TB_URL=http://127.0.0.1:8110 node qa/archiv/test_0226_ziffern.mjs [bildordner]
import {createRequire} from 'node:module'; import fs from 'node:fs'; import os from 'node:os'; import assert from 'node:assert/strict';
const {chromium}=createRequire(process.env.PLAYWRIGHT_MODULE||os.homedir()+'/projekte/tilebert/werkzeuge/browser/')('playwright-core');
const base=os.homedir()+'/.cache/ms-playwright/', exe=process.env.CHROMIUM_PATH||base+fs.readdirSync(base).filter(x=>/^chromium-/.test(x)).sort().pop()+'/chrome-linux64/chrome';
const U=process.env.TB_URL||'http://127.0.0.1:8110', B=process.argv[2], sl=ms=>new Promise(r=>setTimeout(r,ms)); let bad=0; const errs=[];
const b=await chromium.launch({executablePath:exe,args:['--no-sandbox','--mute-audio']}), D=async q=>(await fetch(U+'/demo?'+q)).json();
const t=async(n,f)=>{ try{ await f(); console.log('PASS',n); }catch(e){ bad++; console.log('FAIL',n,String(e.message).replace(/\s+/g,' ').slice(0,300)); } };
await D('fail=0&delay=0.05&up=1'); const inf=await D('x=1'), id=(t,n)=>Object.entries(inf.controls).filter(([,c])=>c[0]===t&&(!n||c[1].includes(n))).map(x=>x[0])[0], set=(u,s,v)=>D(`uuid=${u}&state=${s}&v=${v}`);
const Z=id('AudioZoneV2'), K=id('IRoomControllerV2'), L=id('LightControllerV2'), meta=await (await fetch(U+'/api/meta')).json(), S=meta.controls.find(c=>c.type==='Slider')?.uuid;
// Sichtbar: Zeichen steht im eigenen Kaestchen, deckend, nicht aus dem Fluss genommen
const blind=(p,sel)=>p.evaluate(sel=>{ const o=[]; let n=0; document.querySelectorAll(sel).forEach(e=>e.querySelectorAll('.rd').forEach(r=>{ n++; const i=r.firstElementChild, c=getComputedStyle(i), a=i.getBoundingClientRect(), R=r.getBoundingClientRect(), g=document.createRange(); g.selectNodeContents(i); const G=g.getBoundingClientRect();
  if(c.display==='none'||c.position==='absolute'||+c.opacity<.99||a.width<3||a.height<8||R.width<3||G.left<R.left-2||G.right>R.right+2||c.backgroundColor!=='rgba(0, 0, 0, 0)') o.push(e.textContent+': Ziffer '+i.textContent+' '+c.position+'/'+c.display+'/'+c.opacity+' '+Math.round(a.width)+'x'+Math.round(a.height)); })); return [n,o]; },sel);
for(const [w,h] of [[480,480],[960,480]]){ const g=` (${w})`, x=await b.newContext({viewport:{width:w,height:h},locale:'de-DE',hasTouch:true}), p=await x.newPage(); p.on('pageerror',e=>errs.push(String(e))); await p.goto(U+'/?device=z'+w); await sl(2500);
  const go=async r=>{ await p.evaluate(r=>{hideSaver();nav(r);},r); await sl(1200); }, tap=async s=>{ const r=await p.evaluate(s=>{const e=[...document.querySelectorAll(s)].find(e=>e.offsetWidth);if(!e)throw Error('fehlt '+s);const r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2];},s); await p.touchscreen.tap(...r); };
  const lauf=async(name,knopf,zahl)=>{ let rollt=0; for(const k of knopf) for(const pause of [900,120,900]){ await tap(k); await sl(pause); if(pause<500) continue; const [n,o]=await blind(p,zahl); rollt+=n; assert.deepEqual(o,[]); } if(B) await p.screenshot({path:`${B}/zif-${name}-${w}.png`}); assert.ok(rollt>0,'keine gerollte Ziffer gefunden'); };
  await t('Lautstaerke 10 → 15 → 20 und zurueck: jede Ziffer sichtbar'+g, async()=>{ await set(Z,'volume',10); await go({view:'control',id:Z}); await lauf('laut',['.avol [data-av="1"]','.avol [data-av="-1"]'],'.avbar b'); });
  await t('Dimmer +/−'+g, async()=>{ await go({view:'control',id:L,tab:'circ'}); const r=await p.evaluate(()=>!!document.querySelector('[data-dpm]')); if(!r){ assert.ok(S,'kein Dimmer'); await go({view:'control',id:S}); } await lauf('dimm',['[data-dpm="1"]','[data-dpm="-1"]'],'.dimcard .pbig'); });
  await t('Sollwert der Heizung +/−'+g, async()=>{ await go({view:'control',id:K}); await lauf('soll',['.sb[data-sp="plus"]','.sb[data-sp="minus"]'],'.psetp .spv b,.istrow .pbig'); });
  await x.close(); }
await t('keine JS-Fehler',async()=>assert.deepEqual(errs,[])); await b.close(); process.exit(bad?1:0);
