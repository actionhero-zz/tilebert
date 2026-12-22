// ---- Rubriken / Reiter-Steuerung ----
// Nachtmodus-Karte: wohnt in System → Alle Panels. Vor jedem Neuaufbau der Panel-Seite
// zurück ins Zwischenlager, damit sie (samt Speicherleisten-Anbindung) nicht verloren geht.
function ntPark(){ const c=$('#ntCard'), st=$('#ntStash'); if(c&&st&&c.parentNode!==st) st.appendChild(c); }
function setRubric(r){
  ntPark();
  rubric=r;
  if(r!=='overview') metaNachladen();   // Seite war schon vor der ersten Miniserver-Verbindung offen
  if(typeof checkUpdate==='function') checkUpdate();   // Update-Hinweis bei jedem Seitenwechsel auffrischen
  document.querySelectorAll('.rub').forEach(b=>{ const on=b.dataset.rub===(r==='global'?'settings':r); b.classList.toggle('active',on); if(on) b.setAttribute('aria-current','page'); else b.removeAttribute('aria-current'); });   // Alle Panels (Rubrik global) liegt unter System
  const ov=r==='overview', pc=r==='pconf'||r==='global';   // global = System → Alle Panels
  const oh=$('#overviewHost'); if(oh) oh.hidden=!ov;
  $('#pconfHost').hidden=!pc;
  $('#setHost').hidden=!!(ov||pc);     // System und Geraete teilen sich setHost
  $('#phead').hidden=!pc;
  $('#subtabs').hidden=!!ov; { const ph=document.querySelector('.pagehead'); if(ph) ph.hidden=!!ov; }   // Start: kein Seitenkopf
  saveBarVis();
  if(ov){ renderOverview(); refreshAdmin(); navHashWrite(); return; }
  renderList();                                          // aktives Panel nur im Panel-Editor markieren
  if(r==='global'){ renderGlobalEditor(PANELS.__global__); }
  else if(pc){ renderEditor(); }
  else { renderSubtabs(); showSub(getSub()); }
}
// Eine Speicherleiste fuer Panels, System und Geraete. Auf der Startseite und auf Reitern ohne
// speicherbare Felder (NAV nosave) nur, solange etwas ungespeichert ist (z. B. Panel entfernt).
function saveBarVis(){ const sb=$('#savebar'); if(!sb) return;
  const nk={settings:'system',global:'system',devices:'devices',pconf:'panel'}[rubric];
  const t=nk&&(NAV[nk]||[]).find(t=>t.k===(rubric==='global'?'panels':getSub()));
  // Rueckmeldung ("Gespeichert") steht in der Leiste: erst ausblenden, wenn der Hinweis weg ist
  const ts=$('#toast'), toastOn=!!(ts&&ts.classList.contains('show'));
  sb.hidden=!!((rubric==='overview'||(t&&t.nosave))&&!(dirty||SECT_DIRTY.size)&&!toastOn);
  document.body.classList.toggle('mitleiste',!sb.hidden); }   // Hinweise (.snack) stehen ueber der Leiste
// Hinweis ein-/ausgeblendet -> Sichtbarkeit der Leiste neu bestimmen
{ const ts=$('#toast'); if(ts&&typeof MutationObserver!=='undefined')
    new MutationObserver(()=>saveBarVis()).observe(ts,{attributes:true,attributeFilter:['class']}); }
function getSub(){ return rubric==='pconf'?subPconf:rubric==='global'?subGlob:(rubric==='devices'?subDev:subSet); }
function setSub(k){ if(rubric==='pconf') subPconf=k; else if(rubric==='global') subGlob=k; else if(rubric==='devices') subDev=k; else subSet=k; }
document.querySelectorAll('.rub').forEach(b=>b.onclick=()=>setRubric(b.dataset.rub));
// Klick auf das Logo "tilebert" oben links fuehrt zur Startseite
{ const br=$('#brand'); if(br){ br.onclick=()=>setRubric('overview');
    br.onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); setRubric('overview'); } }; } }
// Seitenleiste einklappbar (nur Panel-Kacheln), Zustand je Browser merken
(function(){ const w=document.querySelector('.wrap'), t=$('#sideTog');
  const set=c=>{ w.classList.toggle('slim',c); t.title=c?T('Menü ausklappen'):T('Menü einklappen'); t.setAttribute('aria-label',t.title);
    // Eingeklappt steht die Marke allein -> eigener Name fuer Screenreader
    const br=$('#brand'); if(br) br.setAttribute('aria-label',T('tilebert – Übersicht'));
    try{ localStorage.setItem('lp_cfg_slim',c?'1':''); }catch(e){} };
  let c=false; try{ c=localStorage.getItem('lp_cfg_slim')==='1'; }catch(e){}
  set(c); t.onclick=()=>set(!w.classList.contains('slim')); })();
// Theme-Umschalter der Konfiguration (Seitenleiste unten). Eingeklappt ist nur das aktive Symbol
// sichtbar: ein Klick darauf wechselt zum naechsten Farbschema.
(function(){
  const bs=[...document.querySelectorAll('#cfgTheme [data-cth]')], name={bunt:'Bunt',hell:'Hell',dunkel:'Dunkel'};
  const cur0=()=>document.documentElement.dataset.theme||'bunt';
  const mark=()=>bs.forEach(b=>{ const on=b.dataset.cth===cur0(); b.classList.toggle('on',on); b.setAttribute('aria-pressed',on?'true':'false'); });
  const set=t=>{ if(t==='bunt') delete document.documentElement.dataset.theme; else document.documentElement.dataset.theme=t;
    try{ localStorage.setItem('lp_cfg_theme',t); }catch(e){}
    mark(); };
  bs.forEach((b,i)=>{ const l=T('Farbschema')+': '+T(name[b.dataset.cth]); b.title=l; b.setAttribute('aria-label',l);
    b.onclick=()=>{ const slim=document.querySelector('.wrap').classList.contains('slim')&&innerWidth>760;
      set(slim&&b.classList.contains('on')?bs[(i+1)%bs.length].dataset.cth:b.dataset.cth);
      if(slim){ const n=bs.find(x=>x.classList.contains('on')); if(n) n.focus(); } }; });
  { const g=$('#cfgTheme'); if(g) g.setAttribute('aria-label',T('Farbschema der Konfiguration')); }
  mark();
})();
// Sprungziel normalisieren: alte und neue Formen -> {r:'start'|'system'|'devices'|'panel', k, card, id}
//   system/devices: r:reiter[:karte]; Reiter darf auch ein Kartenschluessel sein (system:audio)
//   panel: neu panel:<id>[:<reiter>[:<karte>]] bzw. panel:<reiter>, alt pconf:<reiter>[:<id>];
//          auch hier darf der Reiter ein Kartenschluessel sein (panel:<id>:alarm)
const NAV_RUB={start:'start',overview:'start',system:'system',settings:'system',global:'system',devices:'devices',panel:'panel',pconf:'panel'};
function navNorm(r, sub, x, y){
  r=String(r||'start'); sub=String(sub||''); x=String(x||''); y=String(y||'');
  if(sub==='g'&&x){ sub='g:'+x; x=''; }            // settings:g:appearance aus dem Hash
  const old=NAV_OLD[sub?r+':'+sub:r];
  if(old){ const o=old.split(':'); r=o[0]; sub=o[1]||''; x=o[2]||x; }
  if(sub==='content'&&(r==='system'||r==='settings')){ r='system'; sub=NAV_CONTENT_CAM.includes(x)?'cameras':'calendar'; }
  const n=NAV_RUB[r]; if(!n||n==='start') return {r:'start',k:'start'};
  if(n==='panel'){ let id='', tab='';
    if(r==='panel'){ if(x){ id=sub; tab=x; } else if(pOwn(sub)) id=sub; else tab=sub; }
    else { tab=sub; id=x; }
    tab=NAV_PTAB_OLD[tab]||tab;
    let t=NAV.panel.find(t=>t.k===tab), card='';
    if(!t&&tab){ t=NAV.panel.find(t=>(t.cards||[]).some(c=>c.k===tab)); if(t) card=tab; }
    if(t&&!card&&y&&(t.cards||[]).some(c=>c.k===y)) card=y;
    return {r:'panel',k:t?t.k:(tab?NAV.panel[0].k:''),card,id:pOwn(id)?id:''}; }
  const tabs=NAV[n].filter(t=>!t.show||t.show()); let t=tabs.find(t=>t.k===sub), card='';
  if(!t&&sub){ t=tabs.find(t=>(t.cards||[]).some(c=>c.k===sub)); if(t) card=sub; }
  if(!t) t=tabs[0];
  if(!card&&x&&(t.cards||[]).some(c=>c.k===x)) card=x;
  // Karte mit need (z. B. Agenten nur bei Agenten ohne Namen): ohne Inhalt nur den Reiter zeigen
  if(card){ const c=(t.cards||[]).find(c=>c.k===card); try{ if(c&&c.need&&!c.need()) card=''; }catch(e){ card=''; } }
  const dev=(n==='devices'&&t.k==='list'&&!card)?x:'';   // #devices:list:<geraet> = Detailseite
  return {r:n,k:t.k,card,dev};
}
// Zum normalisierten Ziel springen (heutigen internen Ort aus NAV.at), Karte scrollen/aufklappen
function navGo(n){
  if(!n||n.r==='start'){ setRubric('overview'); return; }
  if(n.r==='panel'){ if(pOwn(n.id)){ cur=n.id; tileSel=null; tbReset(); }
    if(n.k) subPconf=navSub(NAV.panel.find(t=>t.k===n.k).at);
    rubric='pconf'; setRubric('pconf');
    const c=n.card&&n.k?(NAV.panel.find(t=>t.k===n.k).cards||[]).find(c=>c.k===n.card):null;
    if(c) navCard(c);
    return; }
  const t=NAV[n.r].find(t=>t.k===n.k)||NAV[n.r][0], c=n.card?(t.cards||[]).find(c=>c.k===n.card):null;
  navAt(t.at);
  if(n.r==='devices'&&t.k==='list'){ if(n.dev) gdOpen(n.dev); else if(DEV_CUR) gdClose(); }
  if(c) navCard(c);
}
// Interner Ort 'rubrik:reiter' (wie NAV.at)
function navAt(at){ const r=at.split(':')[0], k=at.indexOf(':')<0?'':navSub(at);
  if(r==='overview'){ setRubric('overview'); return; }
  rubric=r; if(k) setSub(k); setRubric(r); }
// Karte nach dem Rendern zeigen: eingeklappte oeffnen, hinscrollen, kurz markieren
function navCard(c){ setTimeout(()=>{ const el=c.sel&&document.querySelector(c.sel); if(!el) return;
  const box=el.closest('.card,details')||el, d=el.closest('details'); if(d&&c.open) d.open=true;
  box.scrollIntoView({block:'start',behavior:'smooth'}); box.classList.add('flash'); setTimeout(()=>box.classList.remove('flash'),1200); },80); }
// Hash lesen ('#system:loxone', '#panel:kueche:tabs', alte Formen)
function navParse(h){ const p=String(h||'').replace(/^#/,'').split(':').map(x=>{ try{ return decodeURIComponent(x); }catch(e){ return x; } });
  return navNorm(p[0], p[1], p[2], p[3]); }
// Aktuellen Ort als Hash (Karten stehen nicht im Hash)
function navHere(){
  if(rubric==='overview') return 'start';
  const at=rubric+':'+getSub();
  if(rubric==='pconf'){ const t=NAV.panel.find(t=>t.at===at)||NAV.panel[0]; return 'panel:'+encodeURIComponent(cur||'default')+':'+t.k; }
  const n=rubric==='devices'?'devices':'system';
  if(n==='devices'&&at==='devices:list'&&DEV_CUR) return 'devices:list:'+encodeURIComponent(DEV_CUR);
  for(const t of NAV[n]) if(t.at===at) return n+':'+t.k;
  return n;
}
// Hash mitschreiben ohne neuen Verlaufseintrag: Reload behaelt den Ort, Zurueck-Taste bleibt wie bisher
function navHashWrite(){ const h='#'+navHere(); if(location.hash!==h){ try{ history.replaceState(history.state,'',h); }catch(e){} } }
// Alte Aufrufform bleibt: goTo(rubrik, reiter[, karte|id[, karte]]), alte und neue Schluessel
function goTo(r, sub, x, y){ navGo(navNorm(r, sub, x, y)); }
// Hash von aussen geaendert (Adresszeile, Link, Zurueck zu einem Hash): hinspringen
window.addEventListener('hashchange',()=>{ if(history.state&&history.state.lpDlg) return; if(META&&PANELS.__global__&&location.hash!=='#'+navHere()) navGo(navParse(location.hash)); });
// Neu geladen bei offenem Auswahldialog: Kennung des alten Dialog-Eintrags loeschen
try{ if(history.state&&history.state.lpDlg){ const st=Object.assign({},history.state); delete st.lpDlg; history.replaceState(st,'',location.href); } }catch(e){}
document.addEventListener('click',e=>{ const b=e.target.closest('[data-goto]'); if(!b||!b.closest('#overviewHost')) return;
  const g=(b.dataset.goto||'').split(':'); goTo(g[0], g[1], g[2]); });
// Kopfzeile bekommt beim Scrollen einen Schatten
{ const sc=$('#scroll'), tb=document.querySelector('.topbar');
  const on=()=>{ const y=Math.max(sc?sc.scrollTop:0, window.scrollY||0); tb.classList.toggle('compact', y>24); };
  if(sc) sc.addEventListener('scroll',on,{passive:true}); window.addEventListener('scroll',on,{passive:true}); }
// ---- Einstellungen unter System/Geraete: gleiche Speicherleiste wie die Panels ----
// Jede Karte meldet Aenderungen (Eingaben, Zeilen hinzu/weg) als "ungespeichert";
// "Speichern" unten speichert alle geaenderten Karten ueber ihre bisherige
// Routine. Aktionen (Test-Ton, Umschalten, Helligkeit, Hochladen) wirken sofort.
// root: Karten-ids (auch mehrere Karten fuer einen Speicherbereich), sonst die Karte des Knopfs.
const SECTS=[
  {k:'ms', label:'Miniserver', btn:'#ms_save', root:'#msCard'},
  {k:'wx', label:'Wetter', btn:'#wx_save', root:'#wxCard'},
  {k:'ic', label:'Kameras', btn:'#ic_save', root:'#icCard,#camCard'},
  {k:'dev', label:'Alle Geräte', btn:'#dev_save', root:'#dev_list'},
  {k:'am', label:'Audioserver', btn:'#am_save', root:'#amCard'},
  {k:'cal', label:'Kalender', btn:'#cal_save', root:'#calCard,#holCard,#calViewCard'},
  {k:'nt', label:'Nachtmodus', btn:'#nt_save', root:'#ntCard'},
  {k:'dg', label:'Server-Protokoll', btn:'#dg_save', root:'#dgCard'}];
const SECT_DIRTY=new Set();
// Zaehler je Bereich: eine Aenderung WAEHREND des Speicherns darf nicht als gespeichert gelten.
const SECT_GEN={};
function sectDirty(k){ SECT_GEN[k]=(SECT_GEN[k]||0)+1; if(!SECT_DIRTY.has(k)){ SECT_DIRTY.add(k); const t=$('#toast'); if(t){ t.className='toast'; t.textContent=''; } } saveInfo(); }
function sectBind(){
  SECTS.forEach(sc=>{ const b=$(sc.btn); if(!b) return; b.hidden=true; b.classList.add('sectsave');
    (sc.root?[...document.querySelectorAll(sc.root)]:[b.closest('.card')]).forEach(root=>{ if(!root||root._sect) return; root._sect=sc.k;
    const live=e=>e.target.closest('[data-live],input[type=file]');
    const on=e=>{ if(!live(e)) sectDirty(sc.k); };
    root.addEventListener('input',on); root.addEventListener('change',on);
    // Zeilen hinzufuegen/entfernen und Bildausschnitt ziehen sind auch Aenderungen
    root.addEventListener('click',e=>{ if(e.target.closest('#cal_add,#cam_add,.camdel,[data-caldel],.crpctl button')) sectDirty(sc.k); });
    root.addEventListener('pointerup',e=>{ if(e.target.closest('.crpbox')) sectDirty(sc.k); }); }); });
}
// Waehrend sectSaveAll laeuft, laden die einzelnen Speicherroutinen nicht neu
// (loadSettings merkt sich das nur). Sonst ueberschreibt der Neuaufbau nach dem
// ersten Bereich die noch ungespeicherten Felder der folgenden (z. B. Kalender
// nach Kameras). Einmal neu laden, wenn alle Bereiche durch sind.
let SECT_SAVING=false, SECT_RELOAD=false;
async function sectSaveAll(){
  if(SECT_SAVING) return false;   // laeuft schon (save() laesst keinen zweiten Lauf zu)
  let ok=true;
  SECT_SAVING=true; SECT_RELOAD=false;
  try{
    for(const sc of SECTS){ if(!SECT_DIRTY.has(sc.k)) continue; const b=$(sc.btn); if(!b||!b.onclick) continue;
      const toast=b.parentNode&&b.parentNode.querySelector('.toast');
      if(toast) toast.className='toast';
      const gen0=SECT_GEN[sc.k]||0;   // Stand beim Start: spaetere Eingaben bleiben ungespeichert
      let res; try{ res=await b.onclick(); }catch(e){ ok=false; continue; }
      // false: abgebrochen (z. B. Rueckfrage verneint), Bereich bleibt ungespeichert
      // true: gespeichert, auch wenn die Karte einen Hinweis zeigt (Miniserver nicht verbunden)
      if(res===false||(res!==true&&toast&&/err|bad/.test(toast.className))) ok=false;
      else if((SECT_GEN[sc.k]||0)===gen0) SECT_DIRTY.delete(sc.k); }   // waehrend des Speicherns geaendert: bleibt offen
    // Neuladen noch im Lauf; SECT_SAVING erst danach zuruecksetzen
    if(SECT_RELOAD){ SECT_RELOAD=false; try{ await loadSettings(true); }catch(e){} }
  }finally{ SECT_SAVING=false; }
  return ok;
}
// Strg/⌘+S speichert, Strg/⌘+K oeffnet die Suche
document.addEventListener('keydown',e=>{
  const mod=e.ctrlKey||e.metaKey, k=(e.key||'').toLowerCase();
  if(mod&&k==='s'){ e.preventDefault();
    if(dirty||SECT_DIRTY.size) save(); else snack(T('Keine Änderungen.')); return; }
  if(mod&&k==='k'){ e.preventDefault(); openPalette(); }
});
$('#palBtn').onclick=()=>openPalette();
// Speicherleiste: beim Darueberfahren/Antippen die einzelnen Aenderungen zeigen
{ const si=$('#saveInfo'); let pop=null;
  const show=()=>{ if(!dirty&&!SECT_DIRTY.size) return; const l=changeList();
    if(!pop){ pop=document.createElement('div'); pop.className='chgpop'; document.body.appendChild(pop); }
    pop.innerHTML='<b>'+T('Nicht gespeicherte Änderungen')+'</b>'+(l.length?'<ul>'+l.slice(0,14).map(x=>'<li>'+esc(x)+'</li>').join('')+'</ul>'+
      (l.length>14?'<div class="more">… '+T('und')+' '+(l.length-14)+' '+T('weitere')+'</div>':''):'<div class="more">'+T('Geändert und zurückgesetzt')+'</div>');
    const q=si.getBoundingClientRect(); pop.style.left=Math.max(8,q.left)+'px'; pop.style.bottom=(innerHeight-q.top+8)+'px'; pop.hidden=false; };
  const hide=()=>{ if(pop) pop.hidden=true; };
  si.addEventListener('mouseenter',show); si.addEventListener('mouseleave',hide); si.addEventListener('click',()=>{ if(pop&&!pop.hidden) hide(); else show(); }); }
$('#mzOpenBtn').onclick=()=>{ goTo('devices','list'); mzOpen(); };
$('#discardBtn').onclick=()=>{ dirty=false; SECT_DIRTY.clear(); location.reload(); };
$('#saveBtn').onclick=save;
saveInfo();

// System: eigene Reiter + "Alle Panels" (laeuft intern als Rubrik "global" im Panel-Editor),
// Liste aus NAV (navBar). SYS_TABS/DEV_TABS/PCONF_TABS bleiben fuer QC und Werkzeuge.
function SYS_TABS(){ return navBar('settings').map(x=>({k:(x.at.indexOf('global:')===0?'g:':'')+navSub(x.at),label:x.label})); }
function renderSubtabs(){
  const tabs=navBar(rubric), here=rubric+':'+getSub();
  const bar=$('#subtabs');
  bar.innerHTML=tabs.map(t=>'<button class="stab'+(t.at===here?' active':'')+'" data-sub="'+esc(t.at)+'">'+esc(T(t.label))+'</button>').join('');
  bar.querySelectorAll('.stab').forEach(b=>b.onclick=()=>{
    const at=b.dataset.sub;
    if(at.split(':')[0]!==rubric){ navAt(at); return; }        // System <-> Alle Panels (Rubrik global)
    setSub(navSub(at));
    if(rubric==='devices'&&navSub(at)==='list'&&DEV_CUR) gdClose();
    bar.querySelectorAll('.stab').forEach(x=>x.classList.toggle('active',x===b));
    showSub(navSub(at));
  });
  { const nv=document.querySelector('.rubrics'); if(nv) nv.setAttribute('aria-label',T('Hauptmenü')); }
if(window.I18N) I18N.autoChrome('.stab');
}
function showSub(k){
  const host = (rubric==='pconf'||rubric==='global')?$('#pconfHost'):$('#setHost');
  if(!host) return;
  const panes=host.querySelectorAll('.spane');
  let found=false;
  panes.forEach(p=>{ const on=p.dataset.sub===k; p.classList.toggle('active',on); if(on)found=true; });
  if(k==='password') renderAdminCard();
  if(!found&&panes.length){ panes[0].classList.add('active'); }
  saveBarVis(); navHashWrite();
}

function bindAppearance(p){
  bindDesign(null, ()=>{ p.ui=p.ui||{}; return p.ui; }, ()=>(rubric==='global'?renderGlobalEditor(PANELS.__global__):renderEditor()));
  document.querySelectorAll('input[data-ui]').forEach(inp=>{
    inp.oninput=()=>{ p.ui=p.ui||{}; const k=inp.dataset.ui;
      if(inp.value==='') delete p.ui[k]; else p.ui[k]=Number(inp.value); markDirty(); }; });
  document.querySelectorAll('input[data-uitext]').forEach(inp=>{
    inp.oninput=()=>{ p.ui=p.ui||{}; const k=inp.dataset.uitext;
      if(inp.value.trim()==='') delete p.ui[k]; else p.ui[k]=inp.value.trim(); markDirty(); }; });
  // Haken: nur Abweichung vom Standard speichern (data-def="1" = Standard an)
  document.querySelectorAll('input[data-uichk]').forEach(cb=>{
    cb.onchange=()=>{ p.ui=p.ui||{}; const k=cb.dataset.uichk, def=cb.dataset.def==='1';
      if(cb.checked===def) delete p.ui[k]; else p.ui[k]=cb.checked; markDirty(); }; });
  // Auswahlfelder: leer = Standard (nicht gespeichert); autoBright "off" -> false
  if((p.ui||{}).prox==='open') delete p.ui.prox;   // alt: 'open' = An; beim naechsten Speichern ''
  document.querySelectorAll('select[data-uisel]').forEach(sel=>{
    sel.onchange=()=>{ p.ui=p.ui||{}; const k=sel.dataset.uisel, v=sel.value;
      if(v==='') delete p.ui[k]; else p.ui[k]=(k==='autoBright')?false:v; markDirty(); }; });
  bindFont(p,'font','fFont'); bindFont(p,'fontNum','fFontNum');
  { const b=$('#fBold'); if(b) b.onchange=e=>{ p.ui=p.ui||{}; e.target.value?p.ui.bold=true:delete p.ui.bold; markDirty(); }; }
}
// ---- Design (Tab-Leiste oben, Karte je Tab): Vorlage + Farbwaehler ----
// Vorlagen und Schluessel kommen vom Server (/api/meta: designPresets/designKeys).
const DESIGN_LABELS={bezel:'Rahmen',bezelInk:'Schrift auf Rahmen',tabIdle:'Tab-Symbol',tabActive:'Tab aktiv',
  tabActiveInk:'Tab aktiv, Symbol',face1:'Karte Tab 1',face2:'Karte Tab 2',face3:'Karte Tab 3',face4:'Karte Tab 4',
  face5:'Karte Tab 5',faceN:'Karte Detailansicht',dot1:'Punkt Tab 1',dot2:'Punkt Tab 2',dot3:'Punkt Tab 3',
  dot4:'Punkt Tab 4',dot5:'Punkt Tab 5',tile:'Kachel',ink:'Schrift',ink2:'Nebenschrift',on:'Symbol „an“'};
const DESIGN_NAMES={bunt:'Bunt',dunkel:'Dunkel',hell:'Hell'};
function designOf(ui){ const d=(ui&&ui.design)||{}; const pr=(META.designPresets||{});
  const preset=pr[d.preset]?d.preset:'bunt'; return {preset, colors:d.colors||(d.colorsByPreset||{})[preset]||{}, base:pr[preset]||{}}; }
function designField(ui){
  const d=designOf(ui), keys=META.designKeys||Object.keys(DESIGN_LABELS);
  return '<div class="field" style="max-width:none;flex:1 1 100%"><label class="lbl">'+T('Vorlage und Farben')+'</label>'+
    '<p class="note" style="margin:0 0 8px">'+T('Vorlage wählen, danach einzelne Farben anpassen.')+'</p>'+
    '<div id="fDesignPreset" style="display:flex;gap:10px;flex-wrap:wrap">'+Object.keys(DESIGN_NAMES).map(k=>{ const p=(META.designPresets||{})[k]||{};
      return '<button type="button" class="minibtn pick'+(d.preset===k?' on':'')+'" data-preset="'+k+'" aria-pressed="'+(d.preset===k)+'" style="display:flex;align-items:center;gap:8px;padding:6px 12px"><span style="display:inline-flex;border-radius:6px;overflow:hidden;border:1px solid var(--line)">'+
        ['bezel','face1','face2','tile'].map(c=>'<i style="width:12px;height:22px;background:'+esc(p[c]||'#000')+'"></i>').join('')+'</span>'+
        T(DESIGN_NAMES[k])+'</button>'; }).join('')+'</div>'+
    // Einzelfarben nach Bereichen gruppiert und eingeklappt (Vorlage reicht meist)
    (()=>{ const sw=k=>{ if(keys.indexOf(k)<0) return ''; const v=d.colors[k]||d.base[k]||'#000000';
        return '<label class="dcol"><input type="color" data-dcol="'+k+'" value="'+esc(v)+'">'+
          '<span>'+esc(T(DESIGN_LABELS[k]||k))+(d.colors[k]?' <b style="color:var(--accent)">•</b>':'')+'</span></label>'; };
      const grp=(t,ks)=>'<div class="dgrp"><div class="dgh">'+T(t)+'</div><div class="dgc">'+ks.map(sw).join('')+'</div></div>';
      const own=Object.keys(d.colors).length;
      return '<details class="dcols"'+(own?' open':'')+'><summary>'+T('Farben anpassen')+(own?' ('+own+')':'')+'</summary>'+
        grp('Leiste',['bezel','bezelInk','tabIdle','tabActive','tabActiveInk'])+
        grp('Karten je Tab',['face1','dot1','face2','dot2','face3','dot3','face4','dot4','face5','dot5','faceN'])+
        grp('Kacheln & Schrift',['tile','ink','ink2','on'])+
        '<div class="mt8"><button type="button" class="minibtn" id="fDesignReset">'+T('Eigene Farben zurücksetzen')+'</button></div></details>'; })()+
    '</div>';
}
function bindDesign(host, getUi, redraw){
  // Eigene Farben werden je Vorlage gemerkt (colorsByPreset); `colors` sind die der
  // gewaehlten Vorlage. Nur „Eigene Farben zurücksetzen“ loescht sie.
  const set=(fn)=>{ const ui=getUi(); const d=ui.design=ui.design||{preset:'bunt',colors:{}}; d.colors=d.colors||{}; d.colorsByPreset=d.colorsByPreset||{}; fn(d); markDirty(); };
  const merke=d=>{ const p=d.preset||'bunt'; if(Object.keys(d.colors).length) d.colorsByPreset[p]=d.colors; else delete d.colorsByPreset[p]; };
  document.querySelectorAll('#fDesignPreset [data-preset]').forEach(b=>b.onclick=()=>{
    set(d=>{ merke(d); d.preset=b.dataset.preset; d.colors=Object.assign({},d.colorsByPreset[d.preset]||{}); }); redraw(); });
  document.querySelectorAll('[data-dcol]').forEach(inp=>inp.oninput=()=>set(d=>{ d.colors[inp.dataset.dcol]=inp.value; merke(d); }));
  const r=$('#fDesignReset'); if(r) r.onclick=async()=>{ if(!(await dlgAsk(T('Eigene Farben zurücksetzen?'),T('Danach gelten wieder die Farben der Vorlage.'),T('Zurücksetzen'),true))) return; set(d=>{ d.colors={}; merke(d); }); redraw(); };
}
// Schriftauswahl (Liste + eigene Angabe) - fuer Grundschrift und Zahlen/Titel.
function fontField(label,key,ui,id){
  const v=ui[key];
  return '<div class="field" style="max-width:220px"><label class="lbl">'+T(label)+'</label>'+
    '<select id="'+id+'Sel">'+FONTS.map(f=>'<option value="'+esc(f.v)+'"'+(sameFont(v,f.v)?' selected':'')+'>'+esc(f.v===''&&rubric==='global'?T('Standard'):T(f.label))+'</option>').join('')+
      '<option value="__custom"'+(customFont(v)?' selected':'')+'>Eigene…</option></select>'+
    '<input type="text" id="'+id+'Custom" value="'+esc(customFont(v)?v:'')+'" placeholder="'+esc(T('z. B. Pacifico, cursive'))+'"'+(customFont(v)?'':' hidden')+'></div>';
}
function bindFont(p,key,id){
  const fs=$('#'+id+'Sel'), fc=$('#'+id+'Custom');
  if(fs) fs.onchange=()=>{ p.ui=p.ui||{};
    if(fs.value==='__custom'){ fc.hidden=false; const v=fc.value.trim(); v?p.ui[key]=v:delete p.ui[key]; }
    else { fc.hidden=true; fs.value?p.ui[key]=fs.value:delete p.ui[key]; } markDirty(); };
  if(fc) fc.oninput=()=>{ p.ui=p.ui||{}; const v=fc.value.trim(); v?p.ui[key]=v:delete p.ui[key]; markDirty(); };
}
// Aussehen: Design (Farben) und Schrift. Sprache steht bei "Bedienung" bzw. im
// Profil, die Textfarbe kommt aus dem Design (Farbe "Schrift").
function appearanceFields(ui){
  ui=ui||{};
  const cust=['font','fontNum','bold','iconSize','nameSize','subSize','saverFcSize'].some(k=>ui[k]!==undefined&&ui[k]!==''&&ui[k]!==null);
  return designField(ui)+
    '<details class="xdet fw"><summary>'+T('Schrift & Größen')+' <small>'+(cust?T('angepasst'):T('Standard'))+'</small></summary><div class="xdetb">'+
    '<div class="grph fw">'+T('Schrift')+'</div>'+
    fontField('Schriftart','font',ui,'fFont')+fontField('Schrift für Zahlen & Titel','fontNum',ui,'fFontNum')+
    '<div class="field" style="max-width:170px"><label class="lbl">'+T('Kachelnamen')+'</label>'+
      '<select id="fBold"><option value="">'+T('Normal')+'</option><option value="1"'+(ui.bold?' selected':'')+'>'+T('Fett')+'</option></select></div>'+
    '<div class="grph fw">'+T('Größen (px, leer: Standard)')+'</div>'+
    sizeField('Symbol','iconSize',ui)+sizeField('Kachelname','nameSize',ui)+sizeField('Statuszeile','subSize',ui)+
    sizeField('Wettervorschau','saverFcSize',ui)+'</div></details>';
}

// System → Alle Panels (intern Rubrik global): Standard-Aussehen, Nachtmodus, Bedienung,
// Kategorie-Farben. Alles ausser dem Nachtmodus speichert ueber die Speicherleiste in theme.json.
function renderGlobalEditor(p){
  ntPark();
  subGlob='panels';   // einziger Reiter; Spruenge auf Karten scrollen per NAV-Karte (navCard)
  $('#phead').innerHTML=''; $('#phead').hidden=true;
  $('#pconfHost').innerHTML =
    '<p class="lead">'+T('Gilt für alle Panels. Einzelne Panels können unter „Aussehen“ abweichen. Datum und Uhrzeit folgen der Sprache der Konfiguration (Seitenleiste).')+'</p>'+
    '<section class="spane" data-sub="panels"><div class="card" id="lookCard"><h3>'+T('Standard-Aussehen')+'</h3>'+
      '<p class="note">'+T('Vorlage, Farben und Schrift aller Panels.')+'</p>'+
      '<div class="sizes">'+appearanceFields(p.ui)+'</div></div>'+
    globalBehaviorHTML(p.ui||{})+
    // Expertenkarte zuletzt und eingeklappt; Sprung "Kategorie-Farben" klappt sie auf (NAV open)
    '<details class="card" id="ccCard"><summary><h3>'+T('Kategorie-Farben (Ampel)')+'</h3></summary>'+
      '<p class="note keep">'+T('Je Kategorie eine <b>Aktiv-</b> und eine <b>OK-Farbe</b> für Hintergrund und Rahmen der Kachel. Gilt für alle Panels. ◐ an: Die Kachel zeigt den Zustand als Ampel (z. B. Alarm rot/grün, Tor gelb/grün). ◐ aus: neutral. Messwerte bleiben immer neutral.')+'</p>'+
      '<div class="cclist" id="catcolors"></div></details></section>';
  bindAppearance(p);
  // Nachtmodus (serverweit, eigener Speicherbereich nt): dritte Karte, vor "Bedienung"
  { const nc=$('#ntCard'), bh=$('#bhCard'); if(nc&&bh) bh.parentNode.insertBefore(nc,bh); }
  { const ui=p.ui=p.ui||{};
    $('#sysDblOff').onchange=e=>{ if(e.target.checked) delete ui.dblTapOff; else ui.dblTapOff=false; markDirty(); };
    $('#sysAlarms').onchange=e=>{ if(e.target.checked) delete ui.alarmsEnabled; else ui.alarmsEnabled=false; markDirty(); }; }
  renderCatColors(p);
  $('#delSlot').innerHTML='';
  $('#saveBtn').onclick=save;
  renderSubtabs(); showSub(subGlob);
}
// Karte "Bedienung" unter Alle Panels: Doppeltipp, Wecker (PANELS.__global__.ui -> theme.json)
function globalBehaviorHTML(ui){
  return '<div class="card" id="bhCard"><h3>'+T('Bedienung')+'</h3>'+
    '<label class="chk"><input type="checkbox" id="sysDblOff"'+(ui.dblTapOff===false?'':' checked')+'><span>'+T('Doppeltipp auf eine Lichtkachel schaltet das Licht aus')+'</span></label>'+
    '<p class="hint">'+T('Gilt nur bei eingeschaltetem Licht. Ein einfacher Tipp öffnet die Kachel dann erst nach 0,35 s.')+'</p>'+
    '<label class="chk"><input type="checkbox" id="sysAlarms"'+(ui.alarmsEnabled===false?'':' checked')+'><span>'+T('Wecker darf Panels aufwecken und umschalten')+'</span></label>'+
    '<p class="hint">'+T('Betrifft nur die Weckmeldung: Ton, Bildschirm an, Wechsel zum Wecker. Wecker-Kacheln bleiben überall bedienbar.')+'</p></div>';
}
function renderCatColors(p){
  const box=$('#catcolors'); if(!box) return;
  const cc=p.catColors||(p.catColors={});
  const MSCOL={}; (META.cats||[]).forEach(c=>{ if(c&&c.color) MSCOL[c.name]=String(c.color); });   // Loxone-Voreinstellung je Kategorie
  // Backend matcht theme.json-Schluessel per Teilstring gegen den Kategorienamen
  // ("Beleuchtung" passt auf "1.2 Beleuchtung"). Die UI muss denselben vorhandenen
  // Schluessel finden und in-place bearbeiten, sonst entstehen Duplikate/„neutral".
  const catKey=nm=>{ const nl=nm.toLowerCase();
    for(const k in cc){ if(!k.startsWith('_') && nl.includes(k.toLowerCase())) return k; }
    return nm; };
  const names=[...new Set((META.cats||[]).map(c=>c.name).filter(Boolean))].sort((a,b)=>a.localeCompare(b,'de'));
  box.innerHTML = names.map(nm=>{
    const v=cc[catKey(nm)];
    const has=(v!=null&&v!=='');
    const amp=(has&&typeof v==='object');
    const single=(typeof v==='string')?v:'';   // Alt-/Einfachfarbe (nur Icon)
    const on=amp?(v.on||'#e2695f'):'#e2695f', off=amp?(v.off||'#52b881'):'#52b881';
    const ms=MSCOL[nm]||'';                     // Miniserver-Farbe (falls vorhanden)
    return '<div class="ccrow">'+
      '<span class="tgl'+(amp?' on':'')+'" data-catt="'+esc(nm)+'" title="'+esc(T('Zustands-Ampel an/aus'))+'">◐</span>'+
      '<span class="ccnm">'+esc(nm)+'</span>'+
      (amp
        ? '<label class="cclbl">'+T('Aktiv')+'</label><input type="color" data-catc="'+esc(nm)+'" data-slot="on" value="'+esc(on)+'">'+
          '<label class="cclbl">'+T('OK')+'</label><input type="color" data-catc="'+esc(nm)+'" data-slot="off" value="'+esc(off)+'">'
        : (single
            ? '<label class="cclbl">'+T('Farbe')+'</label><input type="color" data-catc="'+esc(nm)+'" data-slot="single" value="'+esc(single)+'">'
            : '<span class="ccmut">'+T('neutral')+'</span>'))+
      (ms ? '<button class="minibtn ccms" data-catms="'+esc(nm)+'" title="'+esc(T('Farbe aus der Loxone-Konfiguration übernehmen'))+'" style="--sw:'+esc(ms)+'"><span class="ccsw"></span>'+T('Loxone-Farbe')+'</button>' : '')+
      (has ? '<button class="minibtn ccreset" data-catr="'+esc(nm)+'" title="'+esc(T('Farbe der Kategorie zurücksetzen'))+'">'+T('Zurücksetzen')+'</button>' : '')+
    '</div>';
  }).join('');
  box.querySelectorAll('[data-catms]').forEach(b=>b.onclick=()=>{
    const nm=b.dataset.catms; cc[catKey(nm)]=MSCOL[nm]; markDirty(); renderCatColors(p);   // Einfachfarbe = Miniserver-Farbe
  });
  box.querySelectorAll('[data-catt]').forEach(t=>t.onclick=()=>{
    const k=catKey(t.dataset.catt);
    if(cc[k]&&typeof cc[k]==='object') delete cc[k];   // Ampel aus -> neutral
    else cc[k]={on:'#e2695f',off:'#52b881'};           // neutral/Einfachfarbe -> Ampel
    markDirty(); renderCatColors(p);
  });
  box.querySelectorAll('[data-catr]').forEach(b=>b.onclick=()=>{
    delete cc[catKey(b.dataset.catr)]; markDirty(); renderCatColors(p);   // zuverlaessig neutral (String ODER Objekt)
  });
  box.querySelectorAll('input[data-catc]').forEach(inp=>inp.oninput=()=>{
    const k=catKey(inp.dataset.catc), slot=inp.dataset.slot;
    if(slot==='single'){ cc[k]=inp.value; markDirty(); return; }   // Einfachfarbe als String halten
    if(!cc[k]||typeof cc[k]!=='object') cc[k]={on:'#e2695f',off:'#52b881'};
    cc[k][slot]=inp.value; markDirty();
  });
}

function renderEditor(){
  const p=PANELS[cur];
  if(!p){ $('#pconfHost').innerHTML=leerHtml(T('Kein Panel gewählt.')); $('#phead').innerHTML=''; return; }
  { const ov=$('#openVisu'); if(ov) ov.href = (cur==='default'||cur==='__global__') ? '/' : '/?panel='+encodeURIComponent(cur); }
  if(p.__global){ renderGlobalEditor(p); return; }
  const ok=PCONF_TABS.map(t=>t.k);
  if(!ok.includes(subPconf)) subPconf='tabs';
  // Seitentitel des Panels (ueber den Reitern): Label "Panel", Name. Adresse, Kopieren und Oeffnen: Reiter Einstellungen.
  $('#phead').innerHTML =
    '<div class="phtxt"><span class="pheyebrow">'+T('Panel')+'</span><h2 id="hTitle" title="'+esc(p.title||cur)+'">'+esc(p.title||cur)+'</h2></div>';

  $('#pconfHost').innerHTML =
   // 1 · Tabs: Leiste + Raster
   // Einstellungen (Reiter 'settings', frueher 'profile'): Groesse des Panels
   // Einstellungen: Allgemein -> Bildschirm (Groesse, Raster, Fuellen, Versatz) -> Aussehen -> Alarm
   '<section class="spane" data-sub="settings">'+
     '<div class="card"><h3>'+T('Allgemein')+'</h3><div class="sizes">'+
       '<div class="field" style="max-width:320px"><label class="lbl" for="fTitle">Name</label>'+
         '<input type="text" id="fTitle" value="'+esc(p.title||'')+'" placeholder="tilebert"></div>'+
       '<div class="field pstart"><label class="lbl" id="pStartLbl">'+T('Start-Adresse')+'</label><div class="pstartrow"><code id="pStartUrl" aria-labelledby="pStartLbl">'+esc(startUrl(cur))+'</code>'+
         '<button type="button" class="btn ghost sm" id="phCopy" title="'+T('Start-Adresse kopieren')+'" aria-label="'+T('Start-Adresse kopieren')+'">'+T('Kopieren')+'</button>'+
         '<a class="pstartopen" id="pStartOpen" href="'+esc(startUrl(cur))+'" target="_blank" rel="noopener" title="'+T('Panel in neuem Tab öffnen')+'">'+T('Öffnen')+
           '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17 17 7M9 7h8v8"/></svg></a></div>'+
         '<div class="hint">'+T('Diese Adresse trägst du am Gerät ein.')+'</div></div>'+
     '</div>'+(cur!=='default'?'<div class="delrow"><p class="hint">'+T('Wirkt beim Speichern. Bis dahin per „Rückgängig“ zurückholbar.')+'</p><button type="button" class="btn del" id="pDelBtn">'+T('Panel entfernen')+'</button></div>':'')+'</div>'+
     '<div class="card"><h3>'+T('Bildschirm')+'</h3>'+
     '<div class="pfgrid">'+
       '<div><div class="lbl2">'+T('Format')+'</div>'+
       '<p class="note">'+T('Legt fest, wie Tabs und Dashboard aufgebaut sind: eine Hälfte (480 × 480), zwei Hälften nebeneinander (960 × 480) oder hochkant für Handys (Tabs unten, als App nutzbar über „Zum Home-Bildschirm“).')+'</p>'+
       '<div class="sizepick">'+
         PF_FORMS.map(f=>{ const k=f.k, ui=p.ui||{}, on=k==='phone'?!!ui.phone:(k==='one'?(ui.split===false&&!ui.phone):!(ui.split===false||ui.phone));
           return '<button type="button" data-psize="'+(k==='one'?'1':(k==='two'?'2':'phone'))+'" class="'+(on?'on':'')+'">'+pfIcon(k)+'<b>'+T(f.t)+'</b><small>'+T(f.px)+'</small></button>'; }).join('')+
       '</div></div>'+
       '<div><div class="lbl2">'+T('Standardraster')+'</div>'+
       '<p class="note">'+T('Gilt für neue Tabs und das Dashboard. Einzelne Tabs können abweichen (Tab-Einstellungen).')+'</p>'+
       '<div class="sizepick">'+
         '<button type="button" data-pgrid="3" class="'+(pGrid(p)===3?'on':'')+'">'+pgIcon(3)+'<b>3 × 3</b><small>'+T('9 Kacheln (3 × 3), fein')+'</small></button>'+
         '<button type="button" data-pgrid="2" class="'+(pGrid(p)===2?'on':'')+'">'+pgIcon(2)+'<b>2 × 2</b><small>'+T('4 große Kacheln (2 × 2)')+'</small></button>'+
       '</div></div>'+
     '</div>'+
     '<div class="sizes" style="margin-top:14px">'+
       '<div class="field" style="max-width:320px"><label class="lbl">'+T('Bildschirm füllen')+'</label>'+
         '<select id="fFill">'+
           '<option value=""'+(((p.ui||{}).fill)?'':' selected')+'>'+T('Aus')+'</option>'+
           '<option value="1"'+(((p.ui||{}).fill)?' selected':'')+'>'+T('An (hochzoomen)')+'</option>'+
         '</select></div>'+
       '<div class="field" style="max-width:180px"><label class="lbl">'+T('Versatz horizontal (px)')+'</label>'+
         '<input type="number" min="-40" max="40" step="2" data-ui="nudgeX" value="'+
         (((p.ui||{}).nudgeX==null)?'':(p.ui||{}).nudgeX)+'" placeholder="0"></div>'+
     '</div><p class="hint">'+T('Bildschirm füllen: Auf größeren Displays wird hochgezoomt, statt im 480er-Raster zu bleiben. Den Versatz nur ändern, wenn das Bild am Rand abgeschnitten ist.')+'</p></div>'+
     '</section>'+

   '<section class="spane" data-sub="tabs"><div class="card"><h3>Tabs</h3>'+
     '<p class="note">'+T('Die Reihenfolge entspricht dem Panel: <b>Dashboard</b> links, Tabs rechtsbündig, <b>Tab 1</b> ganz rechts. Zum Umsortieren einen Tab wählen und ‹ › antippen oder daran ziehen.')+'</p>'+
     '<p class="note">'+T('Bis zu <b>4 Tabs</b>. Zum Bearbeiten antippen. <b>Frei</b>: du belegst selbst. <b>Raum</b>, <b>Kategorie</b>, <b>Zentral</b>: aus Loxone vorbefüllt und anpassbar, neue Bausteine kommen hinten dazu. <b>Übersichten</b>: alle Räume oder Kategorien wie in der Loxone-App.')+'</p>'+
     '<div id="tbStrip" class="tbstrip"></div><div id="tbProps"></div></div>'+
     '<div class="card svedcard" id="tbEdCard"><h3 id="tbEdHead">'+T('Raster')+'</h3>'+
     '<p class="note" id="tbEdNote"></p>'+
     '<div id="tbEd"></div></div>'+
     '<div class="card" id="hidCard" hidden><h3>'+T('Ausgeblendete Kacheln')+'</h3>'+
       '<p class="note">'+T('Auf diesem Panel überall ausgeblendet (Tabs, Räume, Kategorien). Antippen blendet eine Kachel wieder ein.')+'</p>'+
       '<div class="chips" id="hidList"></div></div></section>'+

   // 2 · Dashboard


   // 3 · Aussehen (Abweichung vom Standard)
   '<section class="spane" data-sub="appearance"><div class="card"><h3>Aussehen</h3>'+
     '<p class="note">'+T('Gilt nur für dieses Panel. „Wie Standard“ übernimmt System → Alle Panels.')+'</p>'+
     '<div class="sizes">'+appearanceFields(p.ui)+'</div></div>'+
     '<div class="card"><h3>'+T('Am Gerät')+'</h3>'+
       '<label class="chk"><input type="checkbox" id="fDevBtn"'+((p.ui||{}).devBtn===true?' checked':'')+'><span>'+T('Zahnrad für die Einstellungen am Gerät zeigen')+'</span></label>'+
       '<p class="hint">'+T('Die Einstellungen öffnen auch mit fünf schnellen Tipps. Nicht am Handy.')+'</p></div>'+
     '<div class="card"><h3>'+T('Display')+'</h3>'+
       '<p class="note">'+T('TbViewer schaltet das Display nie aus. Berührung, Annäherung, Klingel, Wecker und Nachrichten stellen die normale Helligkeit wieder her.')+'</p>'+
       '<div class="sizes">'+
       '<div class="field" style="max-width:220px"><label class="lbl">'+T('Dashboard nach Leerlauf (s)')+'</label>'+
         '<input type="number" min="0" max="3600" step="30" data-ui="dpmsOff" value="'+
         (((p.ui||{}).dpmsOff==null)?'':(p.ui||{}).dpmsOff)+'" placeholder="'+T('0 = nie')+'">'+
         '<div class="hint">'+T('Nach dieser Zeit ohne Berührung zeigt das Panel das Dashboard.')+'</div></div>'+
       '<div class="field" style="max-width:260px"><label class="lbl">'+T('Seite neu laden')+'</label>'+
         '<select id="fReload">'+reloadOpts((p.ui||{}).reloadHours)+'</select>'+
         '<div class="hint">'+T('Gegen Einfrieren. Lädt nur neu, wenn das Dashboard offen ist.')+'</div></div>'+
       '</div>'+
       '<p class="hint">'+T('Abdunkeln, Präsenzerkennung, Helligkeit, Töne und Effekte stellst du je Gerät ein: Geräte → Alle Geräte.')+'</p></div>'+
     '<div class="card"><h3>'+T('Nacht')+'</h3>'+
       '<p class="hint keep">'+T('Wann Nacht ist, legst du unter System → Alle Panels → Nachtmodus fest.')+'</p>'+
       '<div class="sizes">'+
       '<div class="field" style="max-width:220px" id="nightWakeField"><label class="lbl">'+T('Hell nach Antippen (s)')+'</label>'+
         '<input type="number" min="0" max="300" step="5" data-ui="nightWake" value="'+
         (((p.ui||{}).nightWake==null)?'':(p.ui||{}).nightWake)+'" placeholder="20"></div>'+
     '</div></div>'+
     '<div class="card"><h3>'+T('Nacht-Kamera')+'</h3><div class="sizes">'+
       '<label class="chk"><input type="checkbox" data-uichk="nightCam" data-def="1"'+(((p.ui||{}).nightCam===false)?'':' checked')+'> <span>'+T('Nachts Kamerabild nur bei Präsenz zeigen')+'</span></label>'+
     '</div><p class="hint">'+T('Das Dashboard bleibt immer der Startpunkt; nur Wischen oder Tippen führt zu den Tabs.')+'</p></div>'+
     apCardHTML(p)+
     '</section>';


  $('#delSlot').innerHTML='';   // Loeschen jetzt per ✕ am Panel in der linken Liste

  // Titel live
  { const db=$('#pDelBtn'); if(db) db.onclick=()=>deletePanel(cur); }   // wie das ✕ in der Liste: sofort, mit Rueckgaengig
  $('#phCopy').onclick=()=>copyText(startUrl(cur)).then(()=>snack(T('Adresse kopiert.')),()=>snack(T('Kopieren nicht möglich. Markiere den Text und kopiere ihn von Hand.')));
  $('#fTitle').oninput=e=>{ p.title=e.target.value; const h=$('#hTitle'); if(h){ h.textContent=e.target.value||cur; h.title=h.textContent; } markDirty(); };
  bindAppearance(p);
  { const ff=$('#fFill'); if(ff) ff.onchange=e=>{ p.ui=p.ui||{};
      if(e.target.value) p.ui.fill=true; else delete p.ui.fill; markDirty(); }; }
  // Standardraster: neue Tabs/Dashboard; auf Wunsch auch die bestehenden umstellen
  document.querySelectorAll('[data-pgrid]').forEach(b=>b.onclick=async()=>{ const ng=+b.dataset.pgrid, og=pGrid(p); if(ng===og) return;
    const conv=await dlgAsk(T('Raster {g} für alle Tabs?').replace('{g}',ng+' × '+ng),T('Auch bestehende Tabs und das Dashboard bekommen das neue Raster. Sonst gilt es nur für neue Tabs.'),T('Alle Tabs'),false,T('Nur neue Tabs'));
    (p.tabs||[]).filter(tbIsLayout).forEach(k=>{ const lay=(p.layouts||{})[k]; if(!lay) return;
      const cg=(lay.grid===2||lay.grid===3)?lay.grid:og;
      if(conv){ if(lay.items) lay.items=gridReflow(lay.items, ng, 60, ng, t=>gridSizes(t,ng,true)); lay.grid=ng; }
      else if(lay.items&&lay.items.length) lay.grid=cg; });
    if(p.saver&&p.saver.items&&p.saver.items.length){ const cg=(p.saver.grid===2||p.saver.grid===3)?p.saver.grid:og;
      if(conv){ p.ui=p.ui||{}; const two=p.ui.split!==false;
        p.saver.items=gridReflow(p.saver.items,(two?2:1)*ng,ng,ng,t=>gridSizes(t,ng,false)); p.saver.grid=ng; }
      else p.saver.grid=cg; }
    p.ui=p.ui||{}; if(ng===2) p.ui.grid=2; else delete p.ui.grid;
    tbReset(); document.querySelectorAll('[data-pgrid]').forEach(x=>x.classList.toggle('on',x===b)); markDirty(); });
  // Panel-Groesse: 1 Panel (480x480) = split aus, 2 Panels (960x480) = split an
  const apSt=()=>{ const e=document.querySelector('#apCard .apst'); if(e) e.textContent=apStatus(p); };
  const apT=$('#apTone'); if(apT) apT.onchange=()=>{ if(apT.checked) p.alarmTone=true; else delete p.alarmTone; apSt(); markDirty(); };
  document.querySelectorAll('[data-apop]').forEach(b=>b.onchange=()=>{ const u=b.dataset.apop;
    p.alarmPop=p.alarmPop||{}; if(b.checked) delete p.alarmPop[u]; else p.alarmPop[u]=false;
    if(!Object.keys(p.alarmPop).length) delete p.alarmPop;
    { const sm=document.querySelector('#apCard .apex>summary small'); if(sm){ const n=Object.values(p.alarmPop||{}).filter(v=>v===false).length; sm.textContent=n?T('{n} abgewählt').replace('{n}',n):T('keine'); } }
    apSt(); markDirty(); });
  selAllBind($('#apList'));
  document.querySelectorAll('[data-psize]').forEach(b=>b.onclick=()=>{ p.ui=p.ui||{};
    // Handy = zwei Flaechen (wie 2 Panels), am Handy untereinander gezeigt
    if(b.dataset.psize==='1'){ p.ui.split=false; delete p.ui.phone; }
    else if(b.dataset.psize==='phone'){ delete p.ui.split; p.ui.phone=true; }
    else { delete p.ui.split; delete p.ui.phone; }
    document.querySelectorAll('[data-psize]').forEach(x=>x.classList.toggle('on',x===b));
    delete tbEff[DK]; delete tbLast[DK]; tbHist[DK]=[]; tbSel=-1;
    markDirty(); renderTabEditor(); });
  { const fd=$('#fDevBtn'); if(fd) fd.onchange=e=>{ p.ui=p.ui||{}; if(e.target.checked) p.ui.devBtn=true; else delete p.ui.devBtn; markDirty(); }; }
  { const fr=$('#fReload'); if(fr) fr.onchange=()=>{ p.ui=p.ui||{};
      if(fr.value==='') delete p.ui.reloadHours; else p.ui.reloadHours=Number(fr.value); markDirty(); }; }
  renderTabList(p);
  $('#saveBtn').onclick=save;

  renderSubtabs(); showSub(subPconf);
  if(window.I18N) I18N.autoChrome('h2, h3, label.lbl, .btn, .minibtn, .note, .hint, option, .stab');
}

