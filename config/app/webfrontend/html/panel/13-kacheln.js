// Kartenfarbe je Tab (Design): 1. Tab = Farbe 1 usw., ab dem 6. wieder von vorn.
function applyFace(){
  const sc=document.querySelector('.screen'); if(!sc) return;
  const i=Math.max(0,tabsCfg.indexOf(activeTab()))%5+1;
  sc.style.setProperty('--face','var(--face-'+i+',var(--screen))');
  sc.style.setProperty('--dot','var(--dot-'+i+',var(--accent))');
}
// Raum-Panel-Kontext: der (einzige) Profil-Tab ist ein Raum. Dann bleiben in
// ALLEN Ansichten (auch Detail) die Kategorie-Tabs + mittiger Zurueck-Button
// unten stehen. roomCatTabs merkt sie sich fuer Ansichten ohne eigene catTabs.
function isRoomPanel(){ return tabsCfg.length===1 && String(tabsCfg[0]||'').indexOf('room:')===0; }
let roomCatTabs=null, pendingCatScroll=null;

// Text vor dem ersten Kind-Element setzen. War er beim Aufbau leer, gibt es keinen
// Textknoten - dann einen anlegen (sonst Absturz bzw. der Text erscheint nie).
function leadText(e, txt){ const n=e.firstChild;
  if(n&&n.nodeType===3) n.nodeValue=txt; else if(txt) e.insertBefore(document.createTextNode(txt), n); }
function renderTabs(){
  // Raum-Panel: die untere Leiste zeigt die im Raum vorkommenden Kategorien
  // (vom Server als view.catTabs) als SCROLL-Tabs - ein Tipp scrollt zur Gruppe,
  // statt die Seite zu wechseln. Aufbau wie sonst: Zurueck links, Tabs rechts.
  // In Detailansichten (kein view.catTabs) die gemerkten Tabs weiterzeigen.
  const ct = (view && Array.isArray(view.catTabs) && view.catTabs.length) ? view.catTabs
           : (isRoomPanel() && roomCatTabs && roomCatTabs.length ? roomCatTabs : null);
  // Leiste: Zurueck ganz links (im Look der Tabs), Tabs rechtsbuendig in
  // umgekehrter Reihenfolge - Tab 1 steht ganz rechts, Tab 2 links daneben usw.
  // Oberste Ebene: Dashboard-Symbol (fuehrt zum Screensaver = Dashboard);
  // darunter ein Pfeil, der eine Ebene zurueck geht.
  const backHtml = stack.length>1
    ? '<div class="tabback on" id="tabback" title="Zurück">'+svg('<path d="m15 6-6 6 6 6"/>')+'</div>'
    : '<div class="tabback dash" id="tabback" title="Dashboard">'+svg(dashIconInner())+'</div>';
  const gear = (DEV_BTN && !phoneDev()) ? ['<div class="tab dsgear" id="dsgear" title="'+esc(dsT('Einstellungen'))+'">'+svg('<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/>')+'</div>'] : [];
  const bar = t => [backHtml,'<div class="tabspacer crumbs">'+crumbsHtml(Math.min(4,t.length))+'</div>'].concat(gear, t.slice(0,4).reverse());
  let items;
  if(ct){
    const tabsHtml = ct.map(c => {
      const ico = c.iconUrl
        ? '<span class="tico" style="--u:url(\''+esc(c.iconUrl)+'\')"></span>'
        : svg('<path d="m12 3 8 4.5v9L12 21l-8-4.5v-9z"/>');
      return '<div class="tab" data-cat="'+esc(c.key)+'" title="'+esc(c.label||'')+'">'+ico+'</div>';
    });
    items = bar(tabsHtml);
  } else {
    const at = activeTab();
    items = tabsCfg.map(tk => {
      const cls = 'tab'+(tk===at?' active':'');
      const t = TABS.find(x => x.tab===tk), m0 = tabMeta[tk];
      // Eigenes Symbol aus der Config (tabMeta icon/iconUrl) vor dem Standard
      if(m0 && (m0.icon || (t && m0.iconUrl))){
        const ico = m0.icon ? svg(ICONS[m0.icon]||ICONS.info)
          : '<span class="tico" style="--u:url(\''+esc(m0.iconUrl)+'\')"></span>';
        return '<div class="'+cls+'" data-tab="'+esc(tk)+'" title="'+esc(m0.label||(t&&t.label)||'')+'">'+ico+'</div>';
      }
      if(t) return '<div class="'+cls+'" data-tab="'+esc(tk)+'" title="'+esc(t.label)+'">'+svg(t.icon)+'</div>';
      const m = tabMeta[tk]; if(!m) return '';   // dynamischer Tab (Kategorie/Raum)
      // Ohne Bild aus Loxone: Raum bekommt das Raum-Symbol, Kategorie den Wuerfel -
      // sonst sehen ein Raum- und ein Kategorie-Tab identisch aus.
      const tb = TABS.find(x => x.tab===tk.split(':')[0]);   // weitere Uebersicht/Zentral: Symbol des Grundtyps
      const fallback = tb ? tb.icon : tk.indexOf('room:')===0
        ? '<rect x="4" y="4" width="16" height="16" rx="2"/><path d="M14 4v16"/>'
        : tk.indexOf('free:')===0   // freier Tab: Raster-Symbol
        ? '<rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/><rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/>'
        : '<path d="m12 3 8 4.5v9L12 21l-8-4.5v-9z"/>';
      const ico = m.iconUrl
        ? '<span class="tico" style="--u:url(\''+esc(m.iconUrl)+'\')"></span>'
        : svg(fallback);
      return '<div class="'+cls+'" data-tab="'+esc(tk)+'" title="'+esc(m.label||'')+'">'+ico+'</div>';
    }).filter(Boolean);
    // Zurueck-Button immer da (auch auf der obersten Ebene: fuehrt zum
    // Screensaver zurueck, siehe back()).
    items = bar(items);
  }
  // Leiste nur bei Aenderung neu bauen (renderTabs laeuft bei jeder Live-Nachricht
  // freier Seiten mit) - spart Neuaufbau, Neubindung und Neuzeichnen der Symbole.
  const tabsEl=el('tabs'), tabsHtml=items.join('')+(ct?'|c':'|t');
  if(tabsEl._html!==tabsHtml){ tabsEl._html=tabsHtml;
    tabsEl.innerHTML = items.join('');
    // Tab-Namen (nur sichtbar auf Tablets mit Platz, html.sqbig): aus dem title
    tabsEl.querySelectorAll('.tab[title]').forEach(t=>{ const l=t.getAttribute('title'); if(l) t.insertAdjacentHTML('beforeend','<span class="tlbl">'+esc(l)+'</span>'); });
    if(ct) tabsEl.querySelectorAll('.tab[data-cat]').forEach(n => n.onclick=()=>{ if(!justLeftSaver()) scrollToCat(n.dataset.cat); });
    else   tabsEl.querySelectorAll('.tab').forEach(n => n.onclick=()=>{ if(!justLeftSaver()) goTab(n.dataset.tab); });
    const tb = tabsEl.querySelector('#tabback'); if(tb) tb.onclick = ()=>{ if(!justLeftSaver()) back(); };
    const dg = tabsEl.querySelector('#dsgear'); if(dg) dg.onclick = ()=>{ if(!justLeftSaver()) dsOpen(); };
    tabsEl.querySelectorAll('.crumb[data-lvl]').forEach(n=>n.onclick=()=>{ if(!justLeftSaver()) crumbJump(+n.dataset.lvl); });
  }
  applyFace();
  applyPane();
}
// Raum-Panel: zur ersten Kachel einer Kategorie scrollen. Sind wir in einer
// Detailansicht (die Kachel ist gerade nicht da), erst zurueck in den Raum und
// nach dem Rendern dorthin scrollen (pendingCatScroll, s. render()).
function scrollToCat(key){
  const d = el('grid').querySelector('.tile[data-cat="'+key+'"]');
  if(d){ d.scrollIntoView({behavior:'smooth', block:'start'}); return; }
  pendingCatScroll = key;
  const rt = tabsCfg[0]; if(rt) goTab(rt);
}
// Bildschirm fuellen und Skalierung; neu ausmessen nur, wenn sich etwas aendert
// (applyScale erzwingt zwei Layout-Durchlaeufe und lief sonst bei jeder Live-Nachricht mit).
function applyPane(){
  const sc=document.querySelector('.screen'); if(!sc) return;
  sc.classList.toggle('fill', themeFill);
  const psig=[themeFill,isPhone(),innerWidth,innerHeight,uiScaleCfg&&JSON.stringify(uiScaleCfg),(el('svSt')&&el('svSt').children.length)?1:0].join('|');
  if(sc._psig!==psig){ sc._psig=psig; applyScale(); }
}

// Inline-Style (CSS-Variablen + Farben) einer Kachel — von render() und
// updateGrid() gemeinsam genutzt, liefert den ROHEN Style (ohne HTML-Escape).
function tileVarStyle(it){
  const sv=[]; const ts=it.style||{};
  if(it.colorFixed){ sv.push('--ico:'+it.colorFixed); sv.push('--ico-fixed:'+it.colorFixed); }
  else if(it.color) sv.push('--ico:'+it.color);
  if(ts.bg) sv.push('background:'+ts.bg);
  if(ts.border) sv.push('border-color:'+ts.border);
  if(ts.txt) sv.push('color:'+ts.txt);
  if(ts.font) sv.push('font-family:'+ts.font);
  return sv.join(';');
}
// warn nur bei eigener Warnung (mark): der Server setzt warn sonst auch fuer Hinweise, die wie "an" aussehen
// Restzeit-Balken (it.timer {left,total} in s): eine CSS-Animation ueber die ganze Restdauer,
// negativer Delay = Position aus der Restzeit. So stimmt er auch nach jedem Neuaufbau ohne Zustand.
// Viel: gleitet; Mittel: 1 Schritt je Sekunde; Keine: steht und folgt nur den Server-Updates.
function tbarStyle(t){ const tt=Math.max(1,Math.round(+t.total||0)), tl=Math.max(0,Math.min(tt,+t.left||0));
  return '--tt:'+tt+'s;--tl:'+tl+'s;--ts:'+tt+';--tf:'+(tl/tt).toFixed(4); }
function tbarHtml(t){ return t?'<div class="tbar" aria-hidden="true" style="'+tbarStyle(t)+'"><i></i></div>':''; }
function tbarSync(n,t){ const tb=n.querySelector('.tbar'); if(!tb||!t) return;
  const e=Date.now()+(+t.left||0)*1000, tt=Math.round(+t.total||0);
  tb.style.setProperty('--tf',(Math.max(0,Math.min(tt||1,+t.left||0))/(tt||1)).toFixed(4));
  if(tb._e&&Math.abs(tb._e-e)<1500&&tb._tt===tt) return;   // laeuft schon richtig: nicht neu starten
  const first=!tb._e; tb._e=e; tb._tt=tt; if(first) return;   // frisch gerendert: Stil stimmt schon
  tb.setAttribute('style',tbarStyle(t)); const i=tb.firstChild; i.style.animationName='none'; void i.offsetWidth; i.style.animationName=''; }
function tileTone(it){ return (it.tone==='good'?' good':(it.tone==='crit'?' crit':(it.tone==='warn'&&it.mark?' warn':(it.on?' on':''))))+(it.mark?' mark':''); }
// Positionsring: EINE Quelle fuer Vollrender und In-place-Patch. Vorher stand
// der Umfang zweimal als Zahl im Render-Zweig; sobald der Patch dazukam, waere
// er die dritte Stelle gewesen, an der sich derselbe Wert aendern muss.
// Dynamisches Jalousie-Piktogramm (wie in der Loxone-App): Fensterrahmen mit
// einem Behang, der von oben zufaehrt. 0 = offen, 100 = ganz zu. Bewegt wird
// per CSS-transform scaleY (breit unterstuetzt, auch auf aelteren WebViews -
// anders als animierte SVG-Geometrie oder clip-path), Ursprung ist die
// Fenster-Oberkante, dadurch faehrt der Behang nach unten und animiert
// zwischen zwei Staenden weich mit.
function blindIcon(pct, shape){
  const p=Math.max(0,Math.min(100,Number(pct)||0))/100;
  // shape 'gate' = Garagentor (breiter, auf dem Boden stehend, Segmente),
  // sonst Rollladen. Beide fahren nach demselben Prinzip zu: die
  // Behang-Gruppe wird von der Oberkante aus per scaleY aufgezogen.
  const gate = shape==='gate';
  if(!gate){
    // Rollladen exakt nach dem Loxone-Webinterface (Snap-SVG, viewBox 30):
    // gefuellter Rahmen 2 Einheiten stark, der Behang ist ein voller Block
    // (jal_slats_vertical, x7 y5 16x20), der von oben hereinfaehrt. Loxone
    // verschiebt ihn per translate und clippt; ein von der Oberkante aus per
    // scaleY aufgezogener Block sieht identisch aus und braucht keinen Clip.
    return '<span class="ico blindico"><svg viewBox="0 0 30 30" fill="currentColor" aria-hidden="true">'+
      '<path d="M24,4V26H6V4H24m2-2H4V28H26V2Z"/>'+
      '<path d="M14.5 4h1v22h-1zM6 14.5h18v1H6z" opacity=".3"/>'+   // Sprossen, dezent
      '<g class="sh" style="transform:scaleY('+p.toFixed(3)+')"><rect x="7" y="5" width="16" height="20"/></g>'+
      '</svg></span>';
  }
  const box = {x:3,y:6,w:18,h:13};
  const lines = 'M3 10h18M3 14h18M3 18h18';
  return '<span class="ico blindico gateico"><svg viewBox="0 0 24 24" fill="none" '+
    'stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+
    '<path d="M2 21h20"/>'+       // Bodenlinie: Tor steht auf dem Boden
    '<g class="sh" style="transform:scaleY('+p.toFixed(3)+')">'+
      '<rect x="'+box.x+'" y="'+box.y+'" width="'+box.w+'" height="'+box.h+'" fill="currentColor" stroke="none" opacity=".3"/>'+
      '<path d="'+lines+'"/>'+
    '</g>'+
    '<rect x="'+box.x+'" y="'+box.y+'" width="'+box.w+'" height="'+box.h+'"/>'+
    '</svg></span>';
}
// Fenster-Piktogramm (Window/WindowMonitor): Rahmen mit Kreuz (Sprossen), das
// Kreuz verschwindet proportional beim Oeffnen - eigenstaendiges Design,
// bewusst NICHT der Jalousie-Lamellenstil (andere Bauart, andere Optik).
function windowIcon(pct){
  const p=Math.max(0,Math.min(100,Number(pct)||0))/100;
  // Gleicher Loxone-Rahmen wie beim Rollladen (viewBox 30); geschlossen mit
  // Sprossen, offen ohne.
  return '<span class="ico windowico"><svg viewBox="0 0 30 30" fill="currentColor" aria-hidden="true">'+
    '<path d="M24,4V26H6V4H24m2-2H4V28H26V2Z"/>'+
    '<g class="cr" style="opacity:'+p.toFixed(3)+'"><path d="M14.5 4h1v22h-1zM6 14.5h18v1H6z"/></g>'+
    '</svg></span>';
}
// Live-Update der Kachel-Ansicht OHNE Neuaufbau: aktualisiert nur die
// veraenderlichen Teile (Zustand/Farben/Sublabel/Steuer-Icons) der bestehenden
// Kacheln. Verhindert das Flackern (Icons/Cover werden nicht neu geladen).
// Gibt false zurueck, wenn sich die Struktur geaendert hat -> voller render().
function updateGrid(items){
  const g=el('grid');
  if(g.classList.contains('panel')) return false;
  const nodes=g.querySelectorAll('.tile[data-id]');
  if(nodes.length!==items.length || !nodes.length) return false;
  // Struktur-Abgleich statt Pauschal-Neuaufbau: {t:'view'} kommt nicht nur
  // bei echter Navigation, sondern auch laufend bei jeder Live-Wertaenderung
  // im Haus (_broadcast_tick) - ein Pauschal-"immer alles neu aufbauen" fuer
  // jede Ansicht mit Schaltern waere bei einem lebhaften Haus (haeufige
  // Aenderungen) spuerbar teuer. Stattdessen wird nur dann ein voller
  // Neuaufbau erzwungen, wenn sich die Struktur einer Kachel TATSAECHLICH
  // geaendert hat (Schalter/Taster-Button/Mini-Buttons kommen dazu, fallen
  // weg oder aendern sich in der Anzahl) - sonst reicht das schnelle Patchen.
  for(let i=0;i<items.length;i++){
    if(String(items[i].id)!==nodes[i].dataset.id) return false;
    if(!!items[i].big !== nodes[i].classList.contains('tbig')) return false;
    if(!!items[i].toggle !== !!nodes[i].querySelector('.tswitch')) return false;
    if(!!items[i].tap !== !!nodes[i].querySelector('.tapbtn')) return false;
    if(!!items[i].updown !== !!nodes[i].querySelector('.updown')) return false;
    if(!!items[i].prevnext !== !!nodes[i].querySelector('.prevnext')) return false;
    if((typeof items[i].blind === 'number') !== !!nodes[i].querySelector('.blindico')) return false;
    if((typeof items[i].winpos === 'number') !== !!nodes[i].querySelector('.windowico')) return false;
    if(!!items[i].timer !== !!nodes[i].querySelector('.tbar')) return false;
    const cn = items[i].controls ? items[i].controls.length : 0;
    if(cn !== nodes[i].querySelectorAll('.tctrls .tb').length) return false;
  }
  const _pg=(view.layout==='list'?4:gridCols*gridRows);
  let ok=true;
  // Erst alles schreiben, dann gesammelt messen (sonst erzwingt jede Wert-/Verlaufskachel ein eigenes Layout)
  const fitEls=[], sparks=[], pops=[], vals=[];
  items.forEach((it,i)=>{
    const n=nodes[i];
    const prev=n._it;
    n._it=it;
    // Animierte Symbole: Einschalten -> Symbol ploppt kurz; neuer Wert -> Statuszeile tickt
    if(prev&&!prev.on&&it.on) pops.push([n.querySelector('.head>:first-child'),'an-pop']);
    else if(prev&&prev.sublabel&&it.sublabel&&prev.sublabel!==it.sublabel&&!it.timer) vals.push(n);   // Restzeit tickt sonst jede Sekunde
    const cls='tile'+tileTone(it)+(it.big?' tbig':'')+(it.anim?' an-'+it.anim:'')+(it.glow?' gl-'+it.glow:'')+(i%_pg===0?' snap':'')+[...n.classList].filter(c=>c.startsWith('spark')).map(c=>' '+c).join('');
    if(n.className!==cls) n.className=cls;
    const stStr=tileVarStyle(it);
    if((n.getAttribute('style')||'')!==stStr) n.setAttribute('style',stStr);
    if(it.big){ const bn=n.querySelector('.bigv .bn'), bu=n.querySelector('.bigv .bu');
      if(bn&&(bn.textContent!==it.big.v||(bu?bu.textContent:'')!==(it.big.u||''))){
        if(!!bu!==!!it.big.u) ok=false;
        else { bn.textContent=it.big.v; if(bu) bu.textContent=it.big.u; fitEls.push(...n.querySelectorAll('.tile.tbig .bigv')); } } }
    const body=n.querySelector('.body');
    if(body){ let subEl=body.querySelector('.sub');
      if(it.sublabel&&!it.big){ if(!subEl){ subEl=document.createElement('div'); subEl.className='sub'; body.appendChild(subEl); }
        if(subEl.textContent!==dsT(it.sublabel)) subEl.textContent=dsT(it.sublabel); }
      else if(subEl){ subEl.remove(); } }
    if(it.controls){ const tbs=n.querySelectorAll('.tctrls .tb');
      if(tbs.length===it.controls.length) it.controls.forEach((c,ci)=>{ const b=tbs[ci]; if(!b) return;
        b._cmd=c.cmd; b._secured=it.secured;
        const nh=cellIco(c.icon); if(b._ih!==nh){ b._ih=nh; b.innerHTML=nh; } }); }   // _ih: zurueckgelesenes SVG-innerHTML weicht immer ab
    if(it.toggle){ const sw=n.querySelector('.tswitch');
      if(sw) sw.classList.toggle('on', !!it.toggle.on); }   // Zustand live nachziehen (z.B. von woanders geschaltet)
    if(typeof it.blind === 'number'){ const sh=n.querySelector('.blindico .sh');
      if(sh){ const p=(Math.max(0,Math.min(100,it.blind))/100).toFixed(3);
        const tf='scaleY('+p+')'; if(sh.style.transform!==tf) sh.style.transform=tf; } }
    if(it.timer) tbarSync(n,it.timer);
    if(typeof it.winpos === 'number'){ const cr=n.querySelector('.windowico .cr');
      if(cr){ const p=(Math.max(0,Math.min(100,it.winpos))/100).toFixed(3);
        if(cr.style.opacity!==p) cr.style.opacity=p; } }
    // Zahlen-Plakette: dazu/weg oder andere Stellenzahl -> neu aufbauen, sonst Zahl tauschen
    { const cb=n.querySelector('.cbn'), want=it.count>0?(it.count>99?'99+':String(it.count)):'';
      if(!!cb!==!!want || (cb&&cb.textContent.length!==want.length)) ok=false;
      else if(cb&&cb.textContent!==want) cb.textContent=want; }
    // Mini-Verlauf: dazu oder weg -> neu aufbauen, sonst nur bei Aenderung neu zeichnen
    const spEl=n.querySelector('.tspark'), bdEl=n.querySelector('.tsbadge'), bd=it.spark&&it.spark.badge;
    if(!!it.spark!==!!spEl || !!bd!==!!bdEl) ok=false;
    else if(spEl){ sparks.push([spEl,it.spark,n]);
      n.querySelectorAll('.tsbadge,.tsline').forEach(e=>{ if(e.textContent!==bd) e.textContent=bd; }); }
  });
  if(fitEls.length) fitBigVals(null, fitEls);
  animBatch(pops);
  if(vals.length) setTimeout(()=>animBatch(vals.map(n=>[n.querySelector('.body .sub'),'an-val'])),0);
  sparks.forEach(([spEl,sp,n])=>{ const sk=JSON.stringify(sp)+'|'+n.clientWidth+'x'+n.clientHeight;   // unveraenderter Verlauf und Kachelgroesse: kein Ausmessen/Neuzeichnen
    if(spEl._sp!==sk){ spEl._sp=sk; paintSpark(spEl,sp); } });
  return ok;
}
// Doppeltipp-Fenster: 350 ms - lang genug fuer traege Touchscreens (Shelly
// Wall Display), kurz genug, dass der einfache Tipp nicht haengt.
const DBL_TAP_MS=350;
let _dblTap=null;   // {id,timer} - wartender erster Tipp auf eine Lichtkachel
// Symbol mit Zahlen-Plakette ("ausgebissen", s. .cbw). size: feste Symbolgroesse in px (sonst --ico-size)
function cbHtml(icon, n, tone, size, big){
  const t=n>99?'99+':String(n), cls=t.length>=3?'n3':(t.length===2?'n2':'n1');
  return '<span class="cbw '+cls+(big?' big':'')+'"'+(size?' style="--cbs:'+size+'px"':'')+'><span class="cbi">'+icon+'</span>'+
    '<b class="cbn'+(tone?' '+esc(tone):'')+'">'+t+'</b></span>';
}
// "Werte gross": Zahl gross, Einheit klein und hochgestellt (beides getrennt vom Server).
function bigValHtml(b){
  return '<div class="bigv"><span class="bn">'+esc(b.v)+'</span>'+(b.u?'<span class="bu">'+esc(b.u)+'</span>':'')+'</div>';
}
// Notfall: passt ein Wert trotz gemeinsamer Schriftgroesse nicht (sehr lange Zahl),
// schrumpft NUR diese Kachel (--bigk); alle anderen behalten die gemeinsame Groesse.
// In drei Durchgaengen (zuruecksetzen, messen, setzen): ein Layout statt eines je Kachel.
function fitBigVals(root, list){
  const bs=list||[...(root||document).querySelectorAll('.tile.tbig .bigv')];
  bs.forEach(b=>b.style.removeProperty('--bigk'));
  const m=bs.map(b=>[b.clientWidth, b.scrollWidth]);
  bs.forEach((b,i)=>{ const cw=m[i][0], sw=m[i][1];
    if(cw>0 && sw>cw+0.5) b.style.setProperty('--bigk', Math.max(.4, cw/sw*.97).toFixed(3)); });
}
if(document.fonts&&document.fonts.ready) document.fonts.ready.then(()=>fitBigVals());
// Eine Kachel als HTML - gemeinsam fuer das Raster und den Screensaver.
// extraCls: zusaetzliche Klassen (z.B. ' snap' fuers Seiten-Snapping).
function tileHtml(it, extraCls){
  const icoHtml = (typeof it.blind === 'number')
    ? blindIcon(it.blind, it.blindShape)
    : (typeof it.winpos === 'number')
    ? windowIcon(it.winpos)
    : it.iconUrl
    ? '<span class="ico img" style="--u:url(\''+esc(it.iconUrl)+'\')"></span>'
    : '<span class="ico">'+svg(ICONS[it.icon]||ICONS.info)+'</span>';
  const icoCell = it.count>0 ? cbHtml(icoHtml, it.count, it.countTone) : icoHtml;
  // Einzelner Ein/Aus-Schnellschalter (Switch/TimedSwitch): eigener Schieber
  // oben rechts, an der Stelle des Pfeils (ersetzt ihn) - wie im Original-
  // Loxone-Plugin. Mehrere Bedienelemente (z.B. Player-Transport: zurueck/
  // Play/weiter) bleiben als Reihe unten (tctrls), dafuer ist oben kein Platz.
  const chev = (it.nav && !it.big && !it.controls && !it.toggle && !it.tap && !it.updown && !it.prevnext)
    ? '<span class="chev">'+svg('<path d="m9 6 6 6-6 6"/>')+'</span>' : '';
  const togg = it.toggle
    ? '<span class="tswitch'+(it.toggle.on?' on':'')+'" data-tog="1"><span class="knob"></span></span>' : '';
  // Runder Taster-Button (Pushbutton): wie togg oben rechts platziert, aber
  // OHNE Ein/Aus-Zustand - ein Taster hat keinen dauerhaften Zustand, nur
  // einen kurzen Impuls beim Antippen.
  const tapb = it.tap
    ? '<span class="tapbtn" data-tap="1">'+svg('<circle cx="12" cy="12" r="7"/>')+'</span>' : '';
  // Auf/Ab-Mini-Buttons (Jalousie) oben rechts, wie in der Loxone-App -
  // bewusst per CLICK statt pointerdown gebunden (siehe Bindung unten),
  // damit ein Scroll-Wisch, der zufaellig hier beginnt, nicht die
  // Beschattung losfahren laesst (anders als .tctrls/.tb).
  const updown = it.updown
    ? '<span class="updown" data-updown="1"><span class="ub" data-dir="up">'+svg(ICONS.up)+'</span><span class="ub" data-dir="down">'+svg(ICONS.down)+'</span></span>' : '';
  // Horizontale </>-Mini-Buttons (Lichtszenen durchschalten) - gleiches
  // Prinzip/Design wie updown, nur nebeneinander statt uebereinander, auch
  // per CLICK gebunden (kein Scroll-Wisch-Konflikt).
  const prevnext = it.prevnext
    ? '<span class="prevnext" data-prevnext="1"><span class="ub" data-dir="prev">'+svg('<path d="m15 6-6 6 6 6"/>')+'</span><span class="ub" data-dir="next">'+svg('<path d="m9 6 6 6-6 6"/>')+'</span></span>' : '';
  const ctrls = it.controls ? '<div class="tctrls">'+it.controls.map((c,i)=>'<span class="tb" data-c="'+i+'">'+cellIco(c.icon)+'</span>').join('')+'</div>' : '';
  const tone = tileTone(it);
  const ts=it.style||{};
  const stStr = tileVarStyle(it);
  const st = stStr?' style="'+esc(stStr)+'"':'';
  const nsv=[];
  if(ts.txt) nsv.push('color:'+ts.txt);
  if(ts.font) nsv.push('font-family:'+ts.font);
  if(ts.weight) nsv.push('font-weight:'+ts.weight);
  if(ts.italic) nsv.push('font-style:italic');
  const nst = nsv.length?' style="'+esc(nsv.join(';'))+'"':'';
  return '<div class="tile'+tone+(it.big?' tbig':'')+(it.anim?' an-'+esc(it.anim):'')+(it.glow?' gl-'+esc(it.glow):'')+(extraCls||'')+'" data-id="'+esc(it.id)+'"'+(it.catKey?' data-cat="'+esc(it.catKey)+'"':'')+st+'>'+
          '<div class="head">'+icoCell+(it.spark&&it.spark.badge?'<span class="tsbadge">'+esc(it.spark.badge)+'</span>':'')+
            chev+togg+tapb+updown+prevnext+'</div>'+
          (it.spark?'<div class="tspark"></div>':'')+   // Mini-Verlauf (gezeichnet in bindTile, erst dann ist die Groesse bekannt)
          '<div class="body">'+
          (it.room?'<div class="room">'+esc(it.room)+'</div>':'')+
          (it.spark&&it.spark.badge?'<div class="room tsline">'+esc(it.spark.badge)+'</div>':'')+
          '<div class="name"'+nst+'>'+esc(it.label)+'</div>'+
          (it.sublabel&&!it.big?'<div class="sub">'+esc(dsT(it.sublabel))+'</div>':'')+'</div>'+
          (it.big?bigValHtml(it.big):'')+
          ctrls+tbarHtml(it.timer)+
        '</div>';
}
// Bedienung einer Kachel binden - gemeinsam fuer Raster und Screensaver.
function bindTile(n, it){
  if(!it) return;
  n._it = it;   // aktuelle Daten am Knoten -> updateGrid kann sie in-place ersetzen
  if(it.timer) tbarSync(n,it.timer);
  if(it.spark) paintSpark(n.querySelector('.tspark'), it.spark);   // Mini-Verlauf
  if(it.controls){
    n.querySelectorAll('.tctrls .tb').forEach(b=>{
      b._cmd = it.controls[+b.dataset.c].cmd; b._secured = it.secured;
      // Erst beim Tippen (click: Aufsetzen und Loslassen ohne Wischen), nicht
      // schon beim Aufsetzen: ein Wischer, der auf der Taste beginnt, scrollt
      // das Raster, statt den Befehl zu senden (aus LoxPanel #66).
      b.addEventListener('click', ev=>{ ev.stopPropagation();
        if(justLeftSaver()) return;
        if(b._cmd) sendCmd(b._cmd.uuid,b._cmd.cmd,b._secured); });
    });
  }
  if(it.toggle){
    const sw=n.querySelector('.tswitch');
    if(sw) sw.addEventListener('pointerdown', ev=>{ ev.preventDefault();
      if(justLeftSaver()) return;
      const t=n._it||it; if(t.toggle&&t.toggle.cmd) sendCmd(t.toggle.cmd.uuid,t.toggle.cmd.cmd,t.secured); });
  }
  if(it.tap){
    const tb=n.querySelector('.tapbtn');
    if(tb) tb.addEventListener('pointerdown', ev=>{ ev.preventDefault();
      if(justLeftSaver()) return;
      const t=n._it||it; if(t.tap&&t.tap.cmd) sendCmd(t.tap.cmd.uuid,t.tap.cmd.cmd,t.secured);
      // 0,8s gruenes Nachleuchten als Bestaetigung, nicht nur :active
      // waehrend des Drauftippens selbst (das ist schon vorbei, sobald der
      // Finger wieder loslaesst).
      tb.classList.add('flash');
      clearTimeout(tb._flashT);
      tb._flashT=setTimeout(()=>tb.classList.remove('flash'), 800); });
  }
  if(it.updown){
    // Bewusst 'click' statt 'pointerdown': feuert nur, wenn kein Scroll/
    // Wisch dazwischenkam (siehe Kommentar bei der updown-Konstruktion oben).
    n.querySelectorAll('.updown .ub').forEach(ub=>{
      ub.addEventListener('click', ev=>{ ev.stopPropagation();
        if(justLeftSaver()) return;
        const t=n._it||it; const cmd=t.updown&&t.updown[ub.dataset.dir]&&t.updown[ub.dataset.dir].cmd;
        if(cmd) sendCmd(cmd.uuid,cmd.cmd,t.secured);
        // gleiches Farbfeedback wie beim Taster-Button (0,8s gruenes Nachleuchten)
        ub.classList.add('flash');
        clearTimeout(ub._flashT);
        ub._flashT=setTimeout(()=>ub.classList.remove('flash'), 800); });
    });
  }
  if(it.prevnext){
    // Gleiches Prinzip wie updown (click statt pointerdown, gleiches
    // Farbfeedback) - nur die Datenquelle ist t.prevnext statt t.updown.
    n.querySelectorAll('.prevnext .ub').forEach(ub=>{
      ub.addEventListener('click', ev=>{ ev.stopPropagation();
        if(justLeftSaver()) return;
        const t=n._it||it; const cmd=t.prevnext&&t.prevnext[ub.dataset.dir]&&t.prevnext[ub.dataset.dir].cmd;
        if(cmd) sendCmd(cmd.uuid,cmd.cmd,t.secured);
        ub.classList.add('flash');
        clearTimeout(ub._flashT);
        ub._flashT=setTimeout(()=>ub.classList.remove('flash'), 800); });
    });
  }
  n.onclick=(e)=>{ if(justLeftSaver()) return;
    if(e.target.closest('.tctrls')||e.target.closest('.tswitch')||e.target.closest('.tapbtn')||e.target.closest('.updown')||e.target.closest('.prevnext')) return; const t=n._it||it;
    const act=()=>{ const u=n._it||t;
      if(u.nav){ if(n.closest('#saver')) saverNav(u.nav); else { zoomFrom(n); crumbFrom(n); nav(u.nav); } } else if(u.cmd) sendCmd(u.cmd.uuid,u.cmd.cmd,(view&&view.secured)||u.secured); };
    // Doppeltipp = Licht aus (nur wenn der Server dblOff mitliefert: Licht
    // an + Option aktiv). Eigene Erkennung ueber zwei 'click' statt
    // 'dblclick', das Android-WebViews (Shelly Wall Display) und iOS bei
    // Touch nicht zuverlaessig liefern. Nur diese Kacheln warten kurz auf
    // den zweiten Tipp, alle anderen reagieren weiter sofort.
    if(!t.dblOff){ act(); return; }
    if(_dblTap && _dblTap.id===n.dataset.id){
      clearTimeout(_dblTap.timer); _dblTap=null;
      sendCmd(t.dblOff.cmd.uuid,t.dblOff.cmd.cmd,t.secured);
      n.classList.add('dblflash'); setTimeout(()=>n.classList.remove('dblflash'), 350);
      return;
    }
    if(_dblTap) clearTimeout(_dblTap.timer);
    _dblTap={id:n.dataset.id, timer:setTimeout(()=>{ _dblTap=null; act(); }, DBL_TAP_MS)}; };
}
// ---- iPad (html.adaptive): quadratische Zellen in ganzen 480er-Modulen ----
// Das Zellmass folgt immer dem Platz fuer ZWEI Module (quer nebeneinander, hoch untereinander):
// auf jedem iPad gleich ruhig, egal wie viele Seiten ein Tab hat. Die Karte ist genau so gross
// wie das sichtbare Raster und steht mittig; Schrift/Symbole bleiben in Panel-Groesse.
const IP_PAD=14, IP_DOTS=28, IP_GAP=10, IP_PG=8;
function ipadOn(){ return document.documentElement.classList.contains('adaptive') && !isPhone(); }
function ipadMass(g){ const had=g.classList.contains('ipfit'); g.classList.remove('ipfit');
  const Wf=g.clientWidth, Hf=g.clientHeight; if(had) g.classList.add('ipfit');
  const W=Wf-IP_PAD-IP_DOTS, H=Hf-2*IP_PAD, quer=innerWidth>innerHeight;
  const M=Math.floor(quer ? Math.min((W-IP_GAP)/2, H) : Math.min(W, (H-IP_PG-2*IP_GAP)/2));
  return {M, W, H, Wf, quer}; }
function ipadZelle(M,gs){ return Math.max(60, Math.floor((M-(gs-1)*IP_GAP)/gs)); }
// rows = sichtbare Zellreihen, pg = sichtbare Seitenfugen, mehr = Inhalt scrollt (Punkte-Spur rechts)
function ipadBox(g, ip, c, cols, rows, pg, mehr){
  const pr=mehr?IP_DOTS:IP_PAD, w=cols*c+(cols-1)*IP_GAP+IP_PAD+pr;
  const h=rows*c+pg*IP_PG+(rows+pg-1)*IP_GAP+2*IP_PAD;
  g.style.setProperty('--ipc', c+'px'); g.style.setProperty('--ipn', cols);
  g.style.setProperty('--ipw', w+'px'); g.style.setProperty('--iph', h+'px'); g.style.setProperty('--ipr', pr+'px');
  g.parentNode.style.setProperty('--ipm', Math.max(0, Math.round((ip.Wf-w)/2))+'px');   // Punkte-Spur sitzt am Geschwister
  g.classList.add('ipfit'); }
function render(){
  if(!view) return;
  // "Screen fuellen" (kein Widget in Pane 2): die KACHELZAHL wird nach rechts
  // verdoppelt -> aus 2x2 wird 2x2|2x2 = 4x2 (GLEICHE Kachelgroesse, nur mehr
  // Kacheln). Nur im Querformat (2-Pane-Tablet); das quadratische 4"-Panel
  // bleibt einspaltig. Unabhaengig vom Zoom ("Bildschirm fuellen").
  // Querformat-Entscheidung merken: beim Kiosk-Start / Auto-Reload meldet das
  // Fenster kurz eine quere Groesse, bevor die echte Flaeche steht. Der
  // resize-Handler rendert neu, sobald sie kippt (sonst bliebe das 4"-Panel in
  // der Startmessung 4x2 statt 2x2 haengen - dasselbe Muster wie beim Screensaver).
  _lastWide = window.innerWidth > window.innerHeight && !isPhone();
  if(themeSplit && _lastWide){ gridCols = profCols*2; gridRows = profRows; }
  else { gridCols = profCols; gridRows = profRows; }
  document.documentElement.style.setProperty('--cols', gridCols);
  document.documentElement.style.setProperty('--rows', gridRows);
  stopVideo();
  closeMenu();
  setMore(null);
  el('conn').classList.toggle('vis', !!(view.route && view.route.view==='tab'));
  if(view.layout==='cells'){ renderCells(themeSplit && _lastWide); return; }
  el('grid').classList.remove('cells');
  el('grid').querySelectorAll('.svw-cam img').forEach(camStop);
  el('grid').classList.remove('panel','bigpage','anchorbot','scheme','gesperrt','ipfit');
  el('grid').classList.toggle('list', view.layout==='list');
  const items = view.items || [];
  const g = el('grid');
  // Liste auf breiter Seite (2 Flaechen): zweispaltig, 8 Zeilen je Seite
  const _wl = view.layout==='list' && g.clientWidth>700; g.classList.toggle('wide', _wl);
  if(!items.length){ g.innerHTML='<div class="empty">nichts hier</div>'; renderTabs(); return; }
  // iPad: Kacheln fliessen in so viele Quadrate wie Platz ist (Zellmass wie im 3x3-Raster)
  const ip = view.layout!=='list' && ipadOn() ? ipadMass(g) : null, ipc = ip ? ipadZelle(ip.M,3) : 0;
  if(ip){ gridCols=Math.max(2,Math.floor((ip.W+IP_GAP)/(ipc+IP_GAP))); gridRows=Math.max(2,Math.floor((ip.H+IP_GAP)/(ipc+IP_GAP))); }
  const _pg = (view.layout==='list'?(_wl?8:4):gridCols*gridRows);   // Snap-Seite: Liste 4 Zeilen, sonst cols x rows
  // Raumseiten auf Panel/Tablet: wie die Favoriten-Raster seitenweise geschnitten (Abstandsreihe
  // zwischen den Seiten + Klasse paged mit Seitenpunkten), damit keine Kachelreihe der Nachbarseite hereinragt.
  const pgd = !isPhone() && view.layout!=='list' && items.length>_pg, bands=Math.ceil(items.length/_pg), gr=gridRows;
  g.classList.toggle('paged', pgd);
  const rh = ip ? 'var(--ipc)' : 'calc((100% - '+(gr-1)+' * var(--gap)) / '+gr+')';
  g.style.gridTemplateRows = pgd ? Array.from({length:bands},(_,i)=>'repeat('+gr+','+rh+')'+(i<bands-1?' 8px':'')).join(' ') : '';
  // wenige Kacheln (kleiner Raum): Karte nur so hoch wie die belegten Reihen
  if(ip) ipadBox(g, ip, ipc, gridCols, Math.min(gridRows, Math.ceil(items.length/gridCols)), 0, pgd);
  const html = items.map((it,i)=>(pgd&&i>0&&i%_pg===0?'<div class="pgap"></div>':'')+tileHtml(it, i%_pg===0?' snap':'')).join('');
  g.innerHTML = html;
  g.classList.toggle('snapy', items.length > (view.layout==='list'?4:gridCols*gridRows));   // Snapping erst ab >1 Seite
  g.querySelectorAll('.tile[data-id]').forEach(n=>bindTile(n, items.find(x=>String(x.id)===n.dataset.id)));
  fitBigVals(g);
  if(view.catTabs && view.catTabs.length) roomCatTabs = view.catTabs;   // fuer Detailansichten merken
  renderTabs();
  updateScrollInd();
  // Aus einem Detail zurueck in den Raum gesprungen? Jetzt zur Kategorie scrollen.
  if(pendingCatScroll){ const k=pendingCatScroll; pendingCatScroll=null;
    requestAnimationFrame(()=>{ const d=g.querySelector('.tile[data-cat="'+k+'"]'); if(d) d.scrollIntoView({behavior:'smooth',block:'start'}); }); }
}

// ---- Tabs mit Kachel-Raster (3x3 je Seite, wie der Screensaver) ----
// Eintraege {type,x,y,w,h,uuid?}: y 0-2 = Seite 1, 3-5 = Seite 2 ... Breite
// Flaeche ("Screen fuellen" im Querformat): zwei Seiten nebeneinander (6x3).
function renderCells(wide){
  const g=el('grid'), gs0=view.grid===2?2:3, ph=isPhone(), ip=ipadOn()?ipadMass(g):null;
  // iPad quer: zwei Seiten nebeneinander, sobald es eine zweite Seite (oder breite Widgets) gibt;
  // sonst ein Modul mittig statt einer halbleeren Karte. Unabhaengig von "Bildschirm fuellen".
  if(ip) wide = ip.quer && (view.cells||[]).some(it=>it.y>=gs0 || it.x+it.w>gs0);
  // breite Widgets (ueber beide Panels) nur bei zwei Panels nebeneinander zeigen;
  // am Handy auf die Seitenbreite gekuerzt statt weggelassen
  const items=(view.cells||[]).map(it=>(ph&&it.x+it.w>gs0)?Object.assign({},it,{w:gs0-it.x}):it)
    .filter(it=>wide||it.x+it.w<=gs0);
  if(!g.classList.contains('cells')){
    g.querySelectorAll('.svw-cam img').forEach(camStop);
    g.innerHTML=''; g.classList.add('cells');
  }
  g.classList.remove('panel','bigpage','anchorbot','scheme','list','snapy','gesperrt');
  // Bildschirmgroesse wie bisher 480er-Einheiten (--cols/--rows steuern .screen)
  document.documentElement.style.setProperty('--cols', wide?4:2);
  document.documentElement.style.setProperty('--rows', 2);
  const gs = view.grid===2 ? 2 : 3;          // Raster je Tab: 2x2 oder 3x3
  gridCols = wide?2*gs:gs; gridRows = gs;
  const pages = Math.max(1, ...items.map(it=>Math.floor((it.y+it.h-1)/gs)+1));
  const place0 = wide ? (it=>{ const p=Math.floor(it.y/gs); return {c:it.x+gs*(p%2), r:it.y%gs+gs*Math.floor(p/2)}; }) : null;
  const bands = wide ? Math.ceil(pages/2) : pages;
  // Mehrere Seiten auf Panel/Tablet: zwischen zwei Seiten eine Abstandsreihe, damit eine
  // eingerastete Seite genau die Flaeche fuellt (nichts von der Nachbarseite ragt herein).
  // Seitenabstand = Innenabstand oben+unten (2*14) statt nur der Kachel-Fuge.
  const sp = !ph && bands>1;
  const place = sp ? (it=>{ const p=place0?place0(it):{c:it.x,r:it.y}; return {c:p.c, r:p.r+Math.floor(p.r/gs)}; }) : place0;
  const rh = ip ? 'var(--ipc)' : 'calc((100% - '+(gs-1)+' * var(--gap)) / '+gs+')';
  g.style.gridTemplateRows = sp ? Array.from({length:bands},(_,i)=>'repeat('+gs+','+rh+')'+(i<bands-1?' 8px':'')).join(' ') : '';
  g.style.setProperty('--cc', gridCols);
  // Handy: so viele Zeilen je Bildschirm, dass die Kacheln etwa quadratisch sind
  g.style.setProperty('--gr', ph ? Math.max(gs, Math.round(g.clientHeight/((g.clientWidth||1)/gs))) : gs);
  g.classList.toggle('g2', gs===2); g.classList.toggle('g3', gs===3);
  // Rastanker je Seite (Wischen rastet seitenweise), unsichtbar
  let a=g.querySelectorAll('.cpage');
  if(a.length!==bands || g._gs!==gs || g._sp!==sp){ a.forEach(n=>n.remove()); g._gs=gs; g._sp=sp;
    for(let i=0;i<bands;i++){ const n=document.createElement('div'); n.className='cpage';
      n.style.gridRow=(i*(gs+(sp?1:0))+1)+' / span '+gs; g.appendChild(n); } }
  g.classList.toggle('paged', sp);
  // iPad hoch: zwei Seiten untereinander sichtbar (wie zwei Panels), quer eine Seitenreihe
  if(ip){ const vp=ip.quer?1:Math.min(2,bands); ipadBox(g, ip, ipadZelle(ip.M,gs), gridCols, vp*gs, vp-1, bands>vp); }
  else g.classList.remove('ipfit');
  if(!items.length){ if(!g.querySelector('.empty')){ const e=document.createElement('div'); e.className='empty'; e.textContent='nichts hier'; g.appendChild(e); } }
  else { const e=g.querySelector('.empty'); if(e) e.remove(); }
  g.classList.toggle('snapy', bands>1);
  renderLayout(g, items, view.wd||{}, place, true);
  renderTabs();
  updateScrollInd();
}

// ---- Anlagenschema (SystemScheme) ----
// Hintergrundbild + Live-Werte als Overlay. Der Viewport zeigt das Schema
// fit-to-width; Pinch/Pan zoomt und verschiebt. Antippbare Werte (nav)
// springen zur Detailansicht des Bausteins.
let schemeFit=null;
function schemeValHtml(it,i){
  const w=it.w||120, h=it.h||30;
  const cls='schemeval'+(it.on?' on':'')+(it.nav?' tap':'')+(it.tone==='crit'?' crit':'');
  return '<div class="'+cls+'" data-i="'+i+'" style="left:'+it.x+'px;top:'+it.y+'px;width:'+w+'px;height:'+h+'px">'+
    '<span>'+esc(it.text||'')+'</span></div>';
}
function renderScheme(v){
  const g=el('grid');
  g.classList.remove('panel','list','bigpage','anchorbot','snapy','cells','gesperrt','ipfit');
  g.classList.add('scheme'); g.classList.remove('paged'); g.style.gridTemplateRows='';
  el('conn').classList.remove('vis');
  const sw=v.sw||1300, sh=v.sh||866, items=v.items||[];
  let html='<div class="schemetitle">'+esc(v.title||'')+'</div>'+
    '<div class="schemeview" id="schemeView"><div class="schemestage" id="schemeStage" '+
    'style="width:'+sw+'px;height:'+sh+'px">';
  if(v.image) html+='<img class="schemeimg" src="'+esc(v.image)+'" alt="" draggable="false">';
  html+=items.map(schemeValHtml).join('')+'</div><div class="schemehint">Ziehen · 2 Finger zoomen</div></div>';
  g.innerHTML=html;
  const viewEl=el('schemeView'), stage=el('schemeStage');
  stage.querySelectorAll('.schemeval.tap').forEach(n=>{
    n.onclick=()=>{ const it=items[+n.dataset.i]; if(it&&it.nav) nav(it.nav); };
  });
  setupSchemeZoom(viewEl, stage, sw, sh);
  renderTabs();
}
function updateScheme(v){
  const stage=el('schemeStage'); if(!stage) return false;
  const nodes=stage.querySelectorAll('.schemeval');
  const items=v.items||[];
  if(nodes.length!==items.length) return false;   // Struktur anders -> voller Neuaufbau
  items.forEach((it,i)=>{
    const n=nodes[i], sp=n.querySelector('span');
    if(sp && sp.textContent!==(it.text||'')) sp.textContent=it.text||'';
    const cls='schemeval'+(it.on?' on':'')+(it.nav?' tap':'')+(it.tone==='crit'?' crit':'');
    if(n.className!==cls){ n.className=cls;
      n.onclick=it.nav?(()=>{ if(it.nav) nav(it.nav); }):null; }
  });
  return true;
}
function setupSchemeZoom(viewEl, stage, sw, sh){
  let scale=1, tx=0, ty=0, minScale=0.05;
  const apply=()=>{ stage.style.transform='translate('+tx+'px,'+ty+'px) scale('+scale+')'; };
  const clamp=()=>{ const vw=viewEl.clientWidth, vh=viewEl.clientHeight, cw=sw*scale, ch=sh*scale;
    if(cw<=vw) tx=(vw-cw)/2; else tx=Math.min(0,Math.max(vw-cw,tx));
    if(ch<=vh) ty=(vh-ch)/2; else ty=Math.min(0,Math.max(vh-ch,ty)); };
  const fit=()=>{ const vw=viewEl.clientWidth, vh=viewEl.clientHeight; if(!vw||!vh) return;
    minScale=Math.min(vw/sw, vh/sh);              // "contain": ganzes Schema sichtbar
    scale=minScale;                               // Start: komplett eingepasst (Hoehe & Breite)
    tx=(vw-sw*scale)/2; ty=(vh-sh*scale)/2; clamp(); apply(); };
  const pts=new Map(); let lastDist=0;
  viewEl.onpointerdown=e=>{ viewEl.setPointerCapture(e.pointerId);
    pts.set(e.pointerId,{x:e.clientX,y:e.clientY}); lastDist=0; };
  viewEl.onpointermove=e=>{ if(!pts.has(e.pointerId)) return;
    const prev=pts.get(e.pointerId); pts.set(e.pointerId,{x:e.clientX,y:e.clientY});
    if(pts.size===1){ tx+=e.clientX-prev.x; ty+=e.clientY-prev.y; clamp(); apply(); }
    else if(pts.size>=2){ const a=[...pts.values()], dist=Math.hypot(a[0].x-a[1].x,a[0].y-a[1].y);
      const rect=viewEl.getBoundingClientRect(), cx=(a[0].x+a[1].x)/2-rect.left, cy=(a[0].y+a[1].y)/2-rect.top;
      if(lastDist){ const ns=Math.max(minScale,Math.min(6,scale*(dist/lastDist)));
        tx=cx-(cx-tx)*(ns/scale); ty=cy-(cy-ty)*(ns/scale); scale=ns; clamp(); apply(); }
      lastDist=dist; } };
  const up=e=>{ pts.delete(e.pointerId); lastDist=0; };
  viewEl.onpointerup=up; viewEl.onpointercancel=up;
  // Doppeltipp: zwischen fit-to-width und 2.5x umschalten
  let lastTap=0;
  viewEl.addEventListener('click',e=>{ if(e.target.closest('.schemeval.tap')) return;
    const now=Date.now(); if(now-lastTap<300){ const vw=viewEl.clientWidth;
      // Doppeltipp: von "ganz sichtbar" auf fit-to-width (lesbar) zoomen, sonst zurueck
      if(scale>minScale*1.15){ fit(); } else { const rect=viewEl.getBoundingClientRect();
        const cx=e.clientX-rect.left, cy=e.clientY-rect.top, ns=Math.min(6,Math.max(vw/sw,minScale*2.5));
        tx=cx-(cx-tx)*(ns/scale); ty=cy-(cy-ty)*(ns/scale); scale=ns; clamp(); apply(); } }
    lastTap=now; });
  schemeFit=fit;
  // Bild kann nach dem Layout erst die richtige Groesse liefern -> nach Frame fitten
  requestAnimationFrame(fit); const img=stage.querySelector('.schemeimg'); if(img) img.onload=fit;
}
