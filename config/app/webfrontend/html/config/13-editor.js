// ---- Raster-Editor (Herzstueck): Bibliothek links, Panel-Vorschau Mitte, Einstellungen rechts ----
// Live-Vorschau wie am Panel (Kartenfarbe des Tabs, Kacheln mit Symbol + Name),
// Bausteine direkt aus der Bibliothek ziehen, Kacheln tauschen beim Ablegen
// aufeinander, ✕ an der gewaehlten Kachel, Rueckgaengig und Tastatur.
const WG_ICONS={clock:'<circle cx="12" cy="12" r="8"/><path d="M12 8v4l2.5 2"/>',
  weather:'<path d="M17.5 18a4 4 0 0 0 0-8 5.5 5.5 0 0 0-10.6 1.4A3.5 3.5 0 0 0 7 18z"/>',
  calendar:'<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M9 3v4M15 3v4"/>',
  intercom:'<rect x="3" y="6" width="13" height="12" rx="2"/><path d="m16 10 5-3v10l-5-3"/>',
  wxdetail:'<path d="M3 17c3-4 5-4 8 0s5 4 10-3"/><path d="M3 21h18"/>',
  energy:'<path d="M13 3 5 14h6l-1 7 8-11h-6z"/>',
  chart:'<path d="M4 19h16"/><path d="M6 15l4-5 3 3 5-7"/>',
  player:'<path d="M9 18V5l11-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="17" cy="16" r="3"/>',
  tile:'<rect x="4" y="4" width="16" height="16" rx="3"/>',
  camera:'<path d="M4 8h3l1.5-2h7L17 8h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>',
  status:'<circle cx="12" cy="12" r="8"/><path d="m8.5 12.5 2.5 2.5 4.5-5"/>',
  quick:'<path d="M4 6h9M4 12h9M4 18h9"/><path d="m16 5 4 2-4 2zM16 11l4 2-4 2zM16 17l4 2-4 2z"/>'};
let tbLibTab='blocks', tbLibQ='', tbLibQF='', tbLibRoom='', tbLibCat='', tbHist={}, tbLast={};
function tbLum(c){   // relative Helligkeit 0..1 einer #rrggbb-Farbe (nur fuer die Darstellung der Rahmen-Beschriftung)
  const m=/^#?([0-9a-f]{6})$/i.exec(String(c||'').trim()); if(!m) return 0;
  const v=[0,2,4].map(i=>{ const x=parseInt(m[1].substr(i,2),16)/255; return x<=.03928?x/12.92:Math.pow((x+.055)/1.055,2.4); });
  return .2126*v[0]+.7152*v[1]+.0722*v[2]; }
function tbFace(p,k){   // Kartenfarbe des Tabs wie am Panel (Design des Panels bzw. Standard)
  const ui=((p.ui||{}).design)?p.ui:((PANELS.__global__||{}).ui||{}), d=designOf(ui), col=x=>d.colors[x]||d.base[x];
  const n=Math.max(0,(p.tabs||[]).indexOf(k))+1;
  const bz=col('bezel')||'#0d0f1a', lum=tbLum(bz);
  return {light:lum>.5, bi:col('bezelInk')||(lum>.5?'#1d2a22':'#ffffff'), face:col('face'+n)||'#f1eeff', bezel:bz, tile:col('tile')||'#fff', ink:col('ink')||'#1f2440', ink2:col('ink2')||'#5d6282', dot:col('dot'+Math.min(n,5))||'#ffc145'};
}
function tbCtl(u){ return (META.controls||[]).find(c=>c.uuid===u)||null; }
function tbIcoHtml(url, glyph){ return url ? '<span class="eico img" style="--u:url(\''+esc(url)+'\')"></span>'
                                        : '<span class="eico">'+svg(glyph||WG_ICONS.tile)+'</span>'; }
function renderTabEditor(){
  const host=$('#tbEd'), card=$('#tbEdCard'); if(!host) return;
  const ae=document.activeElement, keepF=!!(ae&&ae.closest&&ae.closest('#tbGridEd .ew'));
  const p=PANELS[cur]; if(!p) return;
  const k=tbTab, head=$('#tbEdHead');
  if(card) card.hidden=!(k&&tbIsLayout(k));
  if(!k||!tbIsLayout(k)){ host.innerHTML=''; return; }
  if(head) head.textContent=T('Raster')+' · '+tbLabel(p,k);
  if(k===DK && !tbEff[k]) tbEff[k]=tbDashLoad(p);
  if(!tbEff[k]&&tbLoadErr[k]){ host.innerHTML=leerHtml(T('Fehler: Die Belegung aus Loxone konnte nicht geladen werden.'),
      '<button type="button" class="minibtn" id="tbRetry">'+T('Erneut laden')+'</button>',true,'libnone');
    $('#tbRetry').onclick=()=>{ delete tbLoadErr[k]; renderTabEditor(); }; return; }
  if(!tbEff[k]){ host.innerHTML='<div class="hintp">'+T('Lade Kacheln …')+'</div>'; tbLoad(p,k); return; }
  { const n=$('#tbEdNote'); if(n) n.textContent = k===DK
      ? T('So sieht das Dashboard am Panel aus. Ohne Belegung zeigt es das klassische Dashboard (Uhr, Wetter, Termine).')
      : T('So sieht der Tab am Panel aus. Weitere Seiten folgen darunter. Unten liegt immer eine leere Seite zum Ablegen.'); }
  const g=tbGrid(p,k), items=tbEff[k], rows=tbRows(items,g), pages=k===DK?tbDashPages(p):rows/g, two=!((p.ui||{}).split===false);
  const cell=two?Math.round(gridCell(g)*0.9):Math.round(gridCell(g)*1.15);
  const bands=two?Math.ceil(pages/2):pages, fc=tbFace(p,k);
  if(tbLast[k]===undefined) tbLast[k]=JSON.stringify(items);
  const colT=two?'repeat('+g+',var(--cell)) 18px repeat('+g+',var(--cell))':'repeat('+g+',var(--cell))';
  const rowT=[]; for(let b=0;b<bands;b++) rowT.push('26px repeat('+g+',var(--cell))');
  let cells='';
  for(let pg=0;pg<pages;pg++){ const cr=tbCR(p,pg,0,0,g), empty=k!==DK&&pg===pages-1;
    // Dashboard: Menueleiste schematisch (Statusleiste links, X rechts)
    const dbar=k===DK?((p.saver||{}).bar||[]):[], dx=k===DK&&((p.saver||{}).exit||[]).indexOf('x')>=0;
    const barHtml=(k===DK&&pg===0&&dbar.length)?'<span class="pgbar" title="'+esc(T('Statusleiste'))+'">'+dbar.map(u=>barIcoHtml(tbCtl(u)||{},((p.saver||{}).barIcons||{})[u])).join('')+'</span>':'';
    const xHtml=(dx&&pg===pages-1)?'<span class="pgx" title="'+esc(T('Schließen'))+'">✕</span>':'';
    // 2 Panels: "Seite N" (Rasterseite = ein Wisch) + "Fläche links/rechts" (Bildschirmhälfte); Handy: oben/unten
    const phn=(p.ui||{}).phone, sideT=phn?(k===DK?(pg%2?T('unten'):T('oben')):''):(pg%2?T('Rechte Hälfte'):T('Linke Hälfte'));
    cells+='<div class="pgl'+(barHtml||xHtml?' haspgbar':'')+'" style="grid-column:'+cr.c+' / span '+g+';grid-row:'+cr.lr+'">'+barHtml+
      '<span>'+(k===DK?T('Dashboard'):T('Seite')+' '+((two&&!phn)?Math.floor(pg/2)+1:pg+1))+'</span>'+
      (two&&sideT?'<small>'+sideT+'</small>':'')+xHtml+'</div>'+
      '<div class="pgbg'+(empty?' empty':'')+'" style="grid-column:'+cr.c+' / span '+g+';grid-row:'+(cr.r)+' / span '+g+'">'+
        (empty?'<span>'+T('Hierher ziehen für neue Seite')+'</span>':'')+'</div>';
    for(let y=0;y<g;y++) for(let x=0;x<g;x++){ const c=tbCR(p,pg,x,y,g);
      cells+='<div class="bg" data-x="'+(k===DK?pg*g+x:x)+'" data-y="'+(k===DK?y:pg*g+y)+'" style="grid-column:'+c.c+';grid-row:'+c.r+'"></div>'; }
  }
  const ws=items.map((it,i)=>{ const c=tbPlace(p,it,g), sel=i===tbSel;
    let inner;
    if(it.type==='tile'){ const ct=tbCtl(it.uuid);
      inner=tbIcoHtml(ct&&ct.iconUrl,LIB_NOICON)+'<span class="enm">'+esc(ct?((((p.tiles||{})[it.uuid])||{}).name||ct.name):T('Baustein wählen'))+'</span>'+
            (ct&&ct.roomName&&tbType(k)!=='room'?'<span class="erm">'+esc(ct.roomName)+'</span>':''); }
    else if(it.type==='room'||it.type==='cat'){
      inner=tbIcoHtml('',BICONS.folder)+'<span class="enm">'+esc(tbFolderName(it.type,it.uuid)||T('wählen'))+'</span>'; }
    else { const d=SV_W[it.type]||{}, sub=it.type==='quick'?qsSubTxt(it,g):(it.uuid&&(it.type==='intercom'||SV_PICK[it.type]))?svName(it.uuid):'';
      inner=tbIcoHtml('',WG_ICONS[it.type])+'<span class="enm">'+esc(d.label?T(d.label):it.type)+'</span>'+(sub?'<span class="erm">'+esc(sub)+'</span>':''); }
    const nm=it.type==='tile'?((tbCtl(it.uuid)||{}).name||T('Baustein wählen')):(it.type==='room'||it.type==='cat')?(tbFolderName(it.type,it.uuid)||T('wählen')):T((SV_W[it.type]||{}).label||it.type);
    return '<div class="ew c-'+it.type+(sel?' sel':'')+(it.type==='tile'||it.type==='room'||it.type==='cat'?' tilelike':'')+'" data-i="'+i+'" '+
      'tabindex="0" role="button" aria-pressed="'+(sel?'true':'false')+'" aria-label="'+esc(nm+', '+it.w+' × '+it.h)+'" '+
      'style="grid-column:'+c.c+';grid-row:'+c.r+'">'+inner+
      '<span class="sz">'+it.w+'×'+it.h+'</span>'+
      (sel?rmBtn('data-edel="1"',nm,true,'','edel'):'')+
      '<span class="rs" data-rs="1" title="'+T('Größe ändern')+'"></span></div>'; }).join('');
  const seeded=k!==DK&&(tbType(k)!=='free'||k==='favoriten'), canUndo=(tbHist[k]||[]).length>0;
  const libSnap=tbLibSnap();
  host.innerHTML='<div class="sved g2ed">'+
    '<div class="lib">'+tbLibHTML(p,k)+'</div>'+
    '<div class="stage">'+
      '<div class="stbar"><button type="button" class="minibtn" id="tbUndo"'+(canUndo?'':' disabled')+' title="'+T(canUndo?'Rückgängig (Strg+Z)':'Noch nichts zum Rückgängigmachen')+'">↶ '+T('Rückgängig')+'</button>'+
        '<span class="sthint"></span>'+
        (seeded?'<button class="minibtn" id="tbReset">'+T('Aus Loxone neu füllen')+'</button>':'<button type="button" class="minibtn" id="tbClear"'+(items.length?'':' disabled')+'>'+T('Leeren')+'</button>')+'</div>'+
      '<div class="frame'+(fc.light?' light':'')+'" style="--face:'+esc(fc.face)+';--bezel:'+esc(fc.bezel)+';--bezel-ink:'+esc(fc.bi)+';--tilec:'+esc(fc.tile)+';--ink:'+esc(fc.ink)+';--ink2:'+esc(fc.ink2)+';--dot:'+esc(fc.dot)+'">'+
        '<div class="egrid tbgrid" id="tbGridEd" style="--cell:'+cell+'px;grid-template-columns:'+colT+';grid-template-rows:'+rowT.join(' ')+'">'+cells+ws+'</div></div></div>'+
    '<div class="side">'+tbSideHTML(p)+'</div></div>';
  const rs=$('#tbReset'); if(rs) rs.onclick=()=>!(META.controls||[]).length?snack(T('Noch keine Bausteine. Verbinde zuerst den Miniserver.')):undoable(p, T('Aus Loxone neu gefüllt.'), ()=>{
    const lay=tbLay(p,k); delete lay.items; delete lay.removed; if(!lay.label&&!lay.grid) delete p.layouts[k];
    delete tbEff[k]; delete tbLast[k]; tbHist[k]=[]; tbSel=-1; markDirty(); renderTabEditor(); });
  const cl=$('#tbClear'); if(cl) cl.onclick=()=>undoable(p, T('Tab geleert.'), ()=>{
    tbEff[k]=[]; tbSel=-1; tbCommit(p); renderTabEditor(); });
  $('#tbUndo').onclick=()=>tbUndo(p);
  tbFitCells(two?2*g:g, two, cell);
  tbBindLib(p); tbBindSide(p); tbBindDrag(p); tbLibRestore(libSnap);
  if(keepF){ const f=host.querySelector('#tbGridEd .ew[data-i="'+tbSel+'"]')||host.querySelector('#tbGridEd .ew'); if(f) f.focus({preventScroll:true}); }
}
// Schmal (Einstellungen unter dem Raster): nach Antippen einer Kachel die Einstellungen ins Bild holen
function tbShowSide(){ const sd=document.querySelector('#tbEd .sved.g2ed>.side'), st=document.querySelector('#tbEd .stage'); if(!sd||!st||tbSel<0) return;
  if(sd.getBoundingClientRect().top<st.getBoundingClientRect().bottom-4) return;      // steht daneben
  const r=sd.querySelector('.tbhead')||sd, b=r.getBoundingClientRect();
  if(b.top>innerHeight-80||b.bottom<0) r.scrollIntoView({block:'center',behavior:'smooth'}); }
// Baustein ohne Loxone-Symbol: vier kleine Kacheln statt eines einzelnen Quadrats (sieht sonst wie eine Checkbox aus)
const LIB_NOICON='<rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/><rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/>';
// Listenzeile der Bibliothek: Name (bis 2 Zeilen, Treffer markiert), darunter Raum bzw. „Raum · Kategorie“ oder Groesse; Haken "schon im Tab" per CSS rechts
function tbLibTxt(name, sub, terms){ name=name||''; return '<span class="ltx"><span class="lnm">'+hyHtml(name,hlRanges(name,terms))+'</span>'+
  (sub?'<span class="lsub">'+hyHtml(sub,hlRanges(sub,terms))+'</span>':'')+'</span>'; }
function tbLibTip(name, room, used){ const t=(name||'')+(room?' · '+room:'')+(used?' · '+T('schon im Tab'):''); return ' title="'+esc(t)+'"'; }
// Bibliothek (Standard 0.20.39): dieselbe Such- und Filterlogik wie der Auswahldialog (pickIdx/pickView/pickChipsHtml).
// Bausteine: Suche (Name, Raum, Kategorie, Typ), Raum-Auswahl mit Anzahl, Kategorie-Chips mit Anzahl + „Zuletzt“,
// ohne Suche gruppiert („In diesem Tab“ zuerst, dann nach Raum), mit Suche flache Relevanzliste.
// Zeilen sind Knoepfe: ziehen = an die Stelle legen, antippen/Enter = auf den ersten freien Platz legen.
let tbLibIx=null, tbLibV=null, tbLibPlaced='';
// Typname eines Bausteins wie in den Auswahldialogen (Schnellstart, Status) - plus Loxone-Typ, beides durchsuchbar
function ctlTypeName(c){ const t=(c&&c.type)||'', n=(QS_TYPES[t]||[])[1]||(ST_CHIP[t]||[])[1]||''; return (n?T(n)+' ':'')+t; }
// Kategorie-Chips: groesste Kategorien zuerst (bei vielen Kategorien stehen die wichtigsten sichtbar), dann alphabetisch
function tbLibCatOrder(src){ const n={}; src.forEach(c=>{ if(c.cat) n[c.cat]=(n[c.cat]||0)+1; });
  return (META.cats||[]).slice().sort((a,b)=>(n[b.uuid]||0)-(n[a.uuid]||0)||(a.name||'').localeCompare(b.name||'','de')).map(c=>c.uuid); }
function tbLibIdx(fk){ const src=fk?tbFolderList(fk):(META.controls||[]);
  if(!tbLibIx||tbLibIx.src!==src) tbLibIx={src, idx:pickIdx(src, fk?{}:{chip:c=>[c.cat||'',''],
    chipOrder:tbLibCatOrder(src), tlabel:ctlTypeName})};
  return tbLibIx.idx; }
function tbLibHTML(p,k){
  const g=tbGrid(p,k), fk=tbFolder(k);
  const tabs='<div class="libtabs"><button type="button" data-lib="blocks" class="'+(tbLibTab==='blocks'?'on':'')+'" aria-pressed="'+(tbLibTab==='blocks')+'">'+
      T(fk==='room'?'Räume':fk==='cat'?'Kategorien':'Bausteine')+'</button>'+
    '<button type="button" data-lib="widgets" class="'+(tbLibTab==='widgets'?'on':'')+'" aria-pressed="'+(tbLibTab==='widgets')+'">'+T('Widgets')+'</button></div>';
  const hint=id=>'<div class="libhint" id="'+id+'">'+T(tbLibTab==='widgets'?'Ins Raster ziehen, antippen oder Enter drücken, dann Baustein oder Quelle wählen.':'Ins Raster ziehen, antippen oder Enter drücken.')+'</div>';
  if(tbLibTab==='widgets')
    return tabs+'<div class="liblist" id="tbLibList" role="group" aria-label="'+esc(T('Widgets'))+'" aria-describedby="tbLibHint"></div>'+hint('tbLibHint');
  const idx=tbLibIdx(fk), ids=new Set((fk?[]:META.controls||[]).map(c=>c.uuid)), rec=fk?false:pickRecent().some(u=>ids.has(u));
  if(!rec&&tbLibCat===PICK_RK) tbLibCat='';
  const ph=T(fk?'Name suchen …':'Name, Raum, Typ …'), al=T(fk?'Name suchen …':'Name, Raum oder Typ suchen …');   // schmale Spalte: kurzer Platzhalter
  const filt=fk?'':'<div class="libfilt"><select id="tbLibRoom" aria-label="'+esc(T('Raum'))+'"><option value="">'+T('Alle Räume')+'</option>'+
    (META.rooms||[]).slice().sort((a,b)=>(a.name||'').localeCompare(b.name||'','de'))
      .map(o=>'<option value="'+esc(o.uuid)+'"'+(o.uuid===tbLibRoom?' selected':'')+'>'+esc(o.name||'')+'</option>').join('')+'</select></div>';
  return tabs+'<input type="search" id="tbLibQ" class="libq" placeholder="'+esc(ph)+'" aria-label="'+esc(al)+'" autocomplete="off" value="'+esc(fk?tbLibQF:tbLibQ)+'">'+filt+
    (fk?'':pickChipsHtml(idx, rec, T('Kategorie'), u=>idx.cat(u), 'libchips', tbLibCat))+
    '<div class="liblist" id="tbLibList" role="group" aria-label="'+esc(T(fk==='room'?'Räume':fk==='cat'?'Kategorien':'Bausteine'))+'" aria-describedby="tbLibHint"></div>'+
    '<div class="qssr" id="tbLibSr" role="status" aria-live="polite"></div>'+hint('tbLibHint');
}
// Stand der Bibliothek vor dem Neuzeichnen (Scroll-Anker, Fokus), damit Ablegen/Antippen die Liste nicht springen laesst
function tbLibSnap(){ const L=$('#tbLibList'), ae=document.activeElement; if(!L) return null;
  const lt=L.getBoundingClientRect().top, a=[...L.querySelectorAll('.libit')].find(r=>r.getBoundingClientRect().bottom>lt+1);
  return {key:tbTab+'|'+tbLibTab, u:a?a.dataset.u:'', off:a?a.getBoundingClientRect().top-lt:0,
    f:ae&&L.contains(ae)&&ae.dataset.u?ae.dataset.u:(ae&&ae.id==='tbLibQ'?'#q':''), pos:ae&&ae.id==='tbLibQ'?ae.selectionStart:0,
    nb:ae&&L.contains(ae)&&ae.dataset.u?[ae.nextElementSibling,ae.previousElementSibling].map(function nx(e,i){ while(e&&!(e.classList&&e.classList.contains('libit'))) e=i?e.previousElementSibling:e.nextElementSibling; return e?e.dataset.u:''; }):[]}; }
function tbLibRestore(s){ const L=$('#tbLibList'); if(!s||!L||!tbLibV||s.key!==tbTab+'|'+tbLibTab) return;
  // zweimal ausrichten: Zeilen ausserhalb des Bildes haben erst geschaetzte Hoehen (content-visibility)
  const fix=()=>{ const a=s.u&&L.querySelector('.libit[data-u="'+CSS.escape(s.u)+'"]'); if(a) L.scrollTop+=a.getBoundingClientRect().top-L.getBoundingClientRect().top-s.off; };
  if(s.u&&tbLibV.find(s.u)){ fix(); requestAnimationFrame(()=>{ if(L.isConnected) fix(); }); }
  if(s.f==='#q'){ const q=$('#tbLibQ'); if(q){ q.focus({preventScroll:true}); try{ q.setSelectionRange(s.pos,s.pos); }catch(e){} } }
  else if(s.f){
    // Fokus bleibt sichtbar an der alten Stelle: ist die Zeile weggewandert (z. B. nach „In diesem Tab“), die Nachbarzeile
    const vis=b=>{ const r=b.getBoundingClientRect(), l=L.getBoundingClientRect(); return r.bottom>l.top+2&&r.top<l.bottom-2; };
    // eben abgelegte Zeile wandert ohne Suche in „In diesem Tab“ - dann weiter mit der Nachbarzeile (Enter, Enter … legt nacheinander ab)
    const moved=s.f===tbLibPlaced&&!tbLibV.R().flat; tbLibPlaced='';
    let b=moved?null:tbLibV.find(s.f); if(!b||!vis(b)) b=s.nb.map(u=>u&&tbLibV.find(u)).find(x=>x&&vis(x))||b||tbLibV.find(s.f);
    if(b){ tbLibV.setFoc(b.dataset.u); tbLibV.roving(); b.focus({preventScroll:true}); if(!vis(b)) b.scrollIntoView({block:'nearest'}); } } }
// Antippen / Enter: auf den ersten freien Platz legen (Alternative zum Ziehen, auch fuer Tastatur und Schalter-Bedienung)
function tbPlaceFirst(p, type, uuid, name){
  const k=tbTab, items=tbEff[k]; if(!items||!type) return;
  if(uuid&&tbFolder(k)===type&&items.some(it=>it.uuid===uuid)){ snack(T('„{n}“ ist schon in der Übersicht.').replace('{n}',name||''),null,3000); return; }
  const g=tbGrid(p,k), [w,h]=gridMin(type,g,tbTabF()), rows=tbRows(items,g); let t=null;
  if(k===DK){ const cols=tbDashPages(p)*g;      // Dashboard: Seite fuer Seite, je Seite zeilenweise
    for(let pg=0;pg*g<cols&&!t;pg++) for(let y=0;y<=g-h&&!t;y++) for(let x=pg*g;x<(pg+1)*g&&!t;x++) if(tbFree(items,x,y,w,h,-1,rows,g)) t={x,y,w,h}; }
  else for(let y=0;y<=rows-h&&!t;y++) for(let x=0;x<2*g&&!t;x++) if(tbFree(items,x,y,w,h,-1,rows,g)) t={x,y,w,h};
  if(!t){ snack(T('Kein freier Platz. Erst eine Kachel entfernen.'),null,3500); return; }
  tbLibPlaced=uuid||type; tbAddNew(p,{type,uuid},t); tbCommit(p); renderTabEditor();
  snack(T('„{n}“ ins Raster gelegt.').replace('{n}',name||''),()=>tbUndo(p,k),7000);
  // neben der Liste sichtbar machen (untereinander nicht wegscrollen, die Liste bleibt im Blick)
  const e=$('#tbGridEd .ew.sel'), lib=$('#tbEd .lib'), st=$('#tbEd .stage');
  if(e&&lib&&st&&lib.getBoundingClientRect().right<=st.getBoundingClientRect().left+4) e.scrollIntoView({block:'nearest'}); }
// Neuen Eintrag ins Raster (Ziehen und Antippen)
function tbAddNew(p,d,t){ const items=tbEff[tbTab], it={type:d.type,x:t.x,y:t.y,w:t.w,h:t.h};
  if(d.uuid) it.uuid=d.uuid;
  if(d.type==='clock'){ it.align='center'; it.date='short'; }
  // aus der Vorbefuellung entfernt gewesen? -> wieder zulassen
  if(d.uuid){ const lay=tbLay(p,tbTab); if(lay.removed){ lay.removed=lay.removed.filter(u=>u!==d.uuid); if(!lay.removed.length) delete lay.removed; } }
  if(d.uuid && tbFolder(tbTab)===d.type){ const sel=tbSelected(p,tbTab); if(sel.indexOf(d.uuid)<0) tbSetSelected(p,tbTab,sel.concat(d.uuid)); }
  if(d.type==='tile'&&d.uuid) pickRecentAdd([d.uuid]);
  items.push(it); tbSel=items.length-1; }
// Kachelgroesse an die verfuegbare Breite anpassen (kleine Fenster: kein seitliches Scrollen)
function tbFitCells(cols, two, base){
  const grid=$('#tbGridEd'), stage=grid&&grid.closest('.stage'); if(!stage) return;
  tbFit={cols,two,base};
  const avail=stage.clientWidth-32-(two?18+8:0)-(cols-1)*8;     // Rahmen-Innenabstand, Trennspalte, Luecken
  // grosse Flaechen: etwas groesser als die Grundgroesse; kleine: bis 30 px, sonst scrollt der Rahmen
  const cell=Math.max(30, Math.min(Math.round(base*1.5), Math.floor(avail/cols)));
  grid.style.setProperty('--cell', cell+'px'); grid.classList.toggle('small', cell<76);
  // Groessenaenderung der Buehne (Fenster, Seitenleiste ein-/ausklappen, Spaltenumbruch)
  // nur die Zellgroesse nachziehen - kein Neuaufbau, keine springenden Kacheln
  if(window.ResizeObserver && stage._ro!==true){ stage._ro=true;
    new ResizeObserver(()=>{ cancelAnimationFrame(tbFitRaf); tbFitRaf=requestAnimationFrame(()=>{
      if(stage.isConnected && tbFit) tbFitCells(tbFit.cols, tbFit.two, tbFit.base); }); }).observe(stage); }
}
let tbFit=null, tbFitRaf=0;
function tbBindLib(p){
  const host=$('#tbEd'), lib=host&&host.querySelector('.lib'); if(!lib) return;
  if(tbLibV){ tbLibV.stop(); tbLibV=null; }
  lib.querySelectorAll('[data-lib]').forEach(b=>b.onclick=()=>{ if(tbLibTab===b.dataset.lib) return; tbLibTab=b.dataset.lib; renderTabEditor();
    const nb=$('#tbEd .lib [data-lib="'+tbLibTab+'"]'); if(nb) nb.focus(); });
  // Antippen, Enter oder Leertaste auf einer Zeile: auf den ersten freien Platz (nicht direkt nach einem Ziehen)
  lib.onclick=e=>{ const b=e.target.closest('.libit'); if(!b||!lib.contains(b)||Date.now()-(tbBindDrag.dropT||0)<400) return;
    // Doppelklick bzw. zweites Antippen derselben Zeile legt nicht doppelt ab
    const key=b.dataset.new+'|'+(b.dataset.u||''), t=Date.now(); if(tbBindLib.lastK===key&&t-tbBindLib.lastT<600) return; tbBindLib.lastK=key; tbBindLib.lastT=t;
    tbPlaceFirst(p,b.dataset.new,b.dataset.uuid||'',(b.querySelector('.lnm')||b).textContent.replace(/­/g,'')); };
  lib.onkeydown=e=>{ if(tbLibV&&tbLibV.nav(e)) e.stopPropagation(); };
  const L=$('#tbLibList'); if(!L) return;
  const k=tbTab, g=tbGrid(p,k), fk=tbFolder(k), items=tbEff[k]||[], placed=new Set(items.map(it=>it.uuid).filter(Boolean));
  if(tbLibTab==='widgets'){ const usedT=new Set(items.map(it=>it.type));
    const list=Object.keys(SV_W).filter(t=>t!=='tile').map(t=>({c:{uuid:t,name:T(SV_W[t].label)}}))
      .sort((a,b)=>(usedT.has(b.c.uuid)?1:0)-(usedT.has(a.c.uuid)?1:0));
    tbLibV=pickView({L, n:list.length, sel:'.libit', run:()=>({list,terms:[],cnt:{},nRec:0,flat:true}), empty:()=>'',
      row:x=>{ const t=x.c.uuid, u=usedT.has(t);
        return '<button type="button" class="libit wg c-'+t+(u?' used':'')+'" data-new="'+t+'" data-u="'+t+'" tabindex="-1"'+tbLibTip(x.c.name,'',u)+'>'+
          tbIcoHtml('',WG_ICONS[t])+tbLibTxt(x.c.name,gridMin(t,g,tbTabF()).join('×'))+'</button>'; }});
    tbLibV.draw(); return; }
  const idx=tbLibIdx(fk), rec=fk?[]:pickRecent(), roomSel=$('#tbLibRoom');
  const roomN=u=>((META.rooms||[]).find(r=>r.uuid===u)||{}).name||'';
  const rank=c=>placed.has(c.uuid)?0:1, pre=()=>(!fk&&tbLibRoom)?(c=>(c.room||'')===tbLibRoom):null;
  const row=(x,R)=>{ const c=x.c, used=placed.has(c.uuid), sub=fk?'':R.flat?idx.sub(c):(used?c.roomName||'':'');
    return '<button type="button" class="libit'+(used?' used':'')+'" data-new="'+(fk||'tile')+'" data-u="'+esc(c.uuid)+'" data-uuid="'+esc(c.uuid)+'" tabindex="-1"'+
      (used&&fk?' aria-disabled="true"':'')+tbLibTip(c.name,fk?'':c.roomName,used)+'>'+
      tbIcoHtml(fk?'':c.iconUrl,fk?BICONS.folder:LIB_NOICON)+tbLibTxt(c.name,sub,R.terms)+(used?'<span class="qssr">, '+esc(T('schon im Tab'))+'</span>':'')+'</button>'; };
  // Raum-Auswahl zeigt die Anzahl je Raum (folgt Suche und Kategorie, wie die Chips)
  const roomCounts=()=>{ if(!roomSel||!tbLibV) return; const c={}; let all=0;
    idx.run(tbLibV.q(),tbLibV.ty(),{rec,raw:true}).forEach(x=>{ const r=x.c.room||''; c[r]=(c[r]||0)+1; all++; });
    [...roomSel.options].forEach(o=>{ o.textContent=(o.value?roomN(o.value):T('Alle Räume'))+' ('+(o.value?c[o.value]||0:all)+')'; }); };
  tbLibV=pickView({L, qi:$('#tbLibQ'), SR:$('#tbLibSr'), chips:lib.querySelector('.libchips'), n:idx.n, q:fk?tbLibQF:tbLibQ, ty:tbLibCat, sel:'.libit',
    run:(q,ty)=>idx.run(q,ty,{pre:pre(),rec,rank}), row, gcls:'libgrp',
    grp:x=>placed.has(x.c.uuid)?T('In diesem Tab'):fk?'':(x.c.roomName||T('Ohne Raum')),
    say:fk?(R=>R.list.length===1?T('1 Eintrag'):T('{n} Einträge').replace('{n}',R.list.length)):null,
    empty:(R,q,ty)=>{ if(!idx.n) return leerHtml(esc(T(fk==='room'?'Noch keine Räume.':fk==='cat'?'Noch keine Kategorien.':'Noch keine Bausteine.')));
      const tn=[ty===PICK_RK?T('Zuletzt'):ty?idx.cat(ty):'', tbLibRoom&&!fk?roomN(tbLibRoom):''].filter(Boolean).join(', ');
      if(fk) return leerHtml(esc(T(fk==='room'?'Kein Raum passt zu „{q}“.':'Keine Kategorie passt zu „{q}“.').replace('{q}',q.trim())),'',true,'libnone');   // nur ein Suchfeld: ohne Knopf (Escape leert)
      return pickEmpty(q,tn,T('Keine Treffer.')+' '+T('Filter: {t}.').replace('{t}',tn),'libnone'); },
    onQ:v=>{ if(fk) tbLibQF=v; else tbLibQ=v; }, onTy:v=>{ tbLibCat=v; }, onReset:()=>{ tbLibRoom=''; if(roomSel) roomSel.value=''; },
    after:R=>{ roomCounts(); const h=$('#tbLibHint'); if(h) h.hidden=!R.list.length; }});
  if(roomSel) roomSel.onchange=()=>{ tbLibRoom=roomSel.value; tbLibV.draw(); };
  tbLibV.draw(); const sr=$('#tbLibSr'); if(sr) sr.textContent='';   // Ansage nur nach Eingabe, nicht beim Neuzeichnen
}
// Rueckgaengig: Stand vor jeder Aenderung merken (tbCommit)
// k: Tab der Aktion (Meldung unten bleibt beim Tabwechsel stehen), sonst der offene Tab
function tbUndo(p,k=tbTab){ const h=tbHist[k]||[]; if(!h.length) return;
  const prev=h.pop(); tbEff[k]=JSON.parse(prev); tbLast[k]=prev; tbSel=-1; tbCommit.mk=null;
  { const lay=k===DK?null:(p.layouts||{})[k]; if(lay&&lay.removed){ const back=new Set(tbEff[k].map(it=>it.uuid).filter(Boolean));
    lay.removed=lay.removed.filter(u=>!back.has(u)); if(!lay.removed.length) delete lay.removed; } }
  tbStore(p,k); markDirty(); renderTabEditor(); snack(T('Rückgängig gemacht.'),null,2500); }
function tbSideHTML(p){
  const it=(tbEff[tbTab]||[])[tbSel];
  if(!it) return tbSec('tips',T('So geht’s'),'<div class="tips"><ol>'+
    '<li>'+T('Baustein oder Widget in der Liste suchen und <b>ins Raster ziehen</b> oder <b>antippen</b> (legt es auf den ersten freien Platz).')+'</li>'+
    '<li>'+T('Kachel <b>antippen</b>, um Größe, Inhalt und Aussehen einzustellen.')+'</li>'+
    '<li>'+T('An der <b>Ecke</b> ziehen ändert die Größe. Auf eine andere Kachel ziehen <b>tauscht</b> beide.')+'</li>'+
    '<li>'+T('<b>✕</b> oder <b>Entf</b> entfernt, <b>Strg+Z</b> macht rückgängig.')+'</li>'+
    '<li>'+T('Am Touchscreen Baustein oder Kachel <b>kurz halten</b>, dann ziehen. Wischen scrollt.')+'</li></ol></div>');
  const g=tbGrid(p,tbTab), items=tbEff[tbTab], rows=tbRows(items,g), d=SV_W[it.type]||{};
  const bc=it.type==='tile'&&(META.controls||[]).find(c=>c.uuid===it.uuid), bn=bc?bc.name+(bc.roomName?' · '+bc.roomName:''):'';
  const head='<div class="box tbhead"'+(bn?' title="'+esc(bn)+'"':'')+'><b>'+esc(it.type==='tile'?(bn||T('Baustein-Kachel')):(d.label?T(d.label):T({room:'Raum-Kachel',cat:'Kategorie-Kachel'}[it.type]||'')))+'</b></div>';
  const size='<div class="seg">'+
    gridSizes(it.type,g,tbTabF()).map(([w,hh])=>'<button data-size="'+w+'x'+hh+'" title="'+w+' '+T('breit')+' × '+hh+' '+T('hoch')+'"'+
      (it.w===w&&it.h===hh?' class="on"':(tbFree(items,it.x,it.y,w,hh,tbSel,rows,g)?'':' class="blocked"'))+'>'+w+'×'+hh+'</button>').join('')+'</div>'+
    '<div class="hintp">'+T('Breite × Höhe in Feldern.')+'</div>';
  let h='';
  if(it.type==='clock'){
    h+='<div class="lbl2">'+T('Ausrichtung')+'</div><div class="seg">'+[['left','links'],['center','mittig'],['right','rechts']].map(([k,l])=>
      '<button data-align="'+k+'"'+((it.align||'center')===k?' class="on"':'')+'>'+T(l)+'</button>').join('')+'</div>'+
      '<div class="lbl2">'+T('Datum')+'</div><div class="seg">'+[['none','aus'],['short','kurz'],['long','lang']].map(([k,l])=>
      '<button data-date="'+k+'"'+((it.date||'short')===k?' class="on"':'')+'>'+T(l)+'</button>').join('')+'</div>';
  }
  if(it.type==='room'||it.type==='cat') h+='<div class="lbl2">'+T(it.type==='room'?'Raum':'Kategorie')+'</div><select id="tbFold"><option value="">– '+T('wählen')+' –</option>'+
    tbFolderList(it.type).map(o=>'<option value="'+esc(o.uuid)+'"'+(o.uuid===it.uuid?' selected':'')+'>'+esc(o.name)+'</option>').join('')+'</select>';
  if(it.type==='tile') h+='<div class="lbl2" id="tbCtlL">'+T('Baustein')+'</div>'+pickFld('tbCtl',tbCtl(it.uuid),'tbCtlL')+
    (it.uuid?'':'<div class="hintp" style="color:var(--accent)">'+T('Kein Baustein gewählt. Ohne Baustein wird die Kachel nicht gespeichert.')+'</div>');
  if(it.type==='intercom'){ const ics=(META.controls||[]).filter(c=>c.type==='Intercom');
    if(!it.uuid && ics.length===1){ it.uuid=ics[0].uuid; tbCommit(p); }
    h+='<div class="lbl2">'+T('Türstation')+'</div><select id="tbUu"><option value="">– '+T('wählen')+' –</option>'+
      ics.map(c=>'<option value="'+esc(c.uuid)+'"'+(c.uuid===it.uuid?' selected':'')+'>'+esc(c.name)+'</option>').join('')+'</select>'; }
  if(SV_PICK[it.type]){ const cs=SV_PICK[it.type]();
    if(!it.uuid && cs.length){ it.uuid=cs[0].uuid; tbCommit(p); }
    // Verlauf: alle Bausteine mit Statistik aus der ganzen Anlage -> Auswahldialog; Energie/Audio: kurze Typ-Listen -> select
    h+='<div class="lbl2" id="tbUuL">'+T('Baustein')+'</div>'+(it.type==='chart'&&cs.length?pickFld('tbUuPick',tbCtl(it.uuid),'tbUuL'):'<select id="tbUu" aria-labelledby="tbUuL">'+(cs.length?'':'<option value="">– '+T('Keine vorhanden')+' –</option>')+
      cs.map(c=>'<option value="'+esc(c.uuid)+'"'+(c.uuid===it.uuid?' selected':'')+'>'+esc(c.name)+(c.roomName?' · '+esc(c.roomName):'')+'</option>').join('')+'</select>');
    if(it.type==='chart') h+='<div class="lbl2">'+T('Zeitraum')+'</div><select id="tbRng">'+
      (META.statRanges||[['24h','24 h'],['7d','7 Tage'],['30d','30 Tage']]).map(r=>
        '<option value="'+esc(r[0])+'"'+((it.range||'24h')===r[0]?' selected':'')+'>'+esc(r[1])+'</option>').join('')+'</select>'; }
  if(it.type==='weather'||it.type==='wxdetail') h+='<div class="hintp">'+T('Quelle: System → Loxone → Wetter.')+'</div>';
  if(it.type==='calendar') h+='<div class="hintp">'+T('Quelle: System → Kalender.')+'</div>';
  if(it.type==='weather') h+='<div class="lbl2">'+T('Vorschau (Tage)')+'</div><div class="seg">'+
    [1,2,3].map(n=>'<button data-wxd="'+n+'"'+(Math.min(it.days||3,3)===n?' class="on"':'')+'>'+n+'</button>').join('')+'</div>';
  if(it.type==='weather') h+='<label class="chk mt8"><input type="checkbox" id="tbWxDet"'+(it.detail?' checked':'')+'> <span>'+T('Detailansicht beim Antippen eines Tages')+'</span></label>'+
    '<div class="hintp">'+T('Öffnet ein Fenster mit Temperaturverlauf, Regen je Stunde, Wind, UV und Sonnenzeiten des Tages.')+'</div>';
  if(it.type==='status'){   // Status-Ampel: bis zu 4 Bausteine (Liste + Auswahldialog), optional Verlauf
    h+='<div class="lbl2">'+T('Status (max. 4)')+'</div>'+sbListHTML(it.ctls,{id:'tbStCh',max:4,lbl:T('Status-Ampel')})+
      '<div class="hintp">'+T('Farben vom Miniserver: Fenster offen gelb, Alarm oder Rauch rot, Alarm scharf blau. Statusbausteine nutzen ihre Farbe aus Loxone Config.')+'</div>';
    h+='<div class="lbl2">'+T('Standard-Aussehen')+'</div><div class="seg">'+
      '<button data-stlook="auto"'+(it.look!=='color'?' class="on"':'')+'>'+T('Passend zum Design')+'</button>'+
      '<button data-stlook="color"'+(it.look==='color'?' class="on"':'')+'>'+T('Farbig (Ampel)')+'</button></div>'+
      '<div class="hintp">'+T('„Passend zum Design“ übernimmt die Farben des Tabs oder Dashboards, die Ampel dient als Akzent. „Farbig“ färbt die ganze Kachel.')+'</div>';
    const trks=(META.controls||[]).filter(c=>c.type==='Tracker');
    if(trks.length) h+='<div class="lbl2">'+T('Verlauf (ab 2 × 2)')+'</div><select id="tbStTrk"><option value="">'+T('kein Verlauf')+'</option>'+
      trks.map(c=>'<option value="'+esc(c.uuid)+'"'+(c.uuid===it.trk?' selected':'')+'>'+esc(c.name)+'</option>').join('')+'</select>';
  }
  if(it.type==='quick') h+=qsSideHTML(it,g);
  if(it.type==='camera'){   // Auswahl + Reihenfolge der Kameras (Haken = anzeigen, ziehen = Reihenfolge)
    const all=((SET&&SET.intercoms)||[]).filter(c=>c.url).map(c=>({id:c.uuid,name:c.name})).concat(((SET&&SET.cameras)||[]).filter(c=>c.url).map(c=>({id:c.id,name:c.name||T('Kamera')})));
    const sel=Array.isArray(it.cams)&&it.cams.length?it.cams.filter(id=>all.some(c=>c.id===id)):all.map(c=>c.id);
    const order=sel.map(id=>all.find(c=>c.id===id)).concat(all.filter(c=>sel.indexOf(c.id)<0));
    h+='<div class="lbl2">'+T('Kameras')+'</div>'+(all.length?'<div class="camsel" id="tbCams">'+order.map(c=>
      '<div class="camopt'+(sel.indexOf(c.id)>=0?' on':'')+'" data-id="'+esc(c.id)+'">'+
        '<label><input type="checkbox"'+(sel.indexOf(c.id)>=0?' checked':'')+'> <span>'+hyHtml(c.name)+'</span></label>'+
        '<span class="cnum">'+(sel.indexOf(c.id)>=0?sel.indexOf(c.id)+1:'')+'</span>'+
        (sel.indexOf(c.id)>=0?sortBtns(sel.indexOf(c.id),sel.length,c.name,'data-cmv'):'<span class="sortph" aria-hidden="true"></span>')+'</div>').join('')+'</div>'+
      '<div class="hintp">'+T('Haken blendet eine Kamera ein. Reihenfolge mit ↑ ↓ oder durch Ziehen an den Pfeilen. Die erste startet zuerst, am Panel wechselst du per Zahlenknopf.')+'</div>'+
      (sel.length>1?'<div class="lbl2">'+T('Zurück zur ersten Kamera nach')+'</div>'+
        '<label class="row" style="gap:8px;align-items:center"><input type="number" id="tbCamBack" min="0" max="240" step="1" inputmode="numeric" style="width:80px" value="'+(it.back==null?3:it.back)+'"> '+T('Minuten')+'</label>'+
        '<div class="hintp">'+T('Ohne Bedienung springt das Widget zurück zu Kamera 1. 0 = aus.')+'</div>':'')
      :leerHtml(T('Noch keine Kamera mit Video-Adresse. Trage sie unter System → Kameras ein.')));
  }
  const blk=tbBlocks(it), look=(it.type==='tile'||it.type==='room'||it.type==='cat')&&it.uuid;
  const hidden=new Set(p.hide||[]);
  return head+tbSec('size',T('Größe'),size)+
    (h?tbSec('content',T('Inhalt'),h,!it.uuid):'')+
    (blk?tbSec('blocks',T('Bausteine')+' <small>'+blk.filter(c=>!hidden.has(c.uuid)).length+'/'+blk.length+'</small>',
      blk.length?selAllHtml('tbBlk',blk.filter(c=>!hidden.has(c.uuid)).length,blk.length,'data-blkall')+
        '<div class="tbblk" id="tbBlk">'+blk.map(c=>'<label class="apit"><input type="checkbox" data-blk="'+esc(c.uuid)+'"'+(hidden.has(c.uuid)?'':' checked')+'><span>'+esc(c.name)+
        (it.type!=='room'&&c.roomName?'<small>'+esc(c.roomName)+'</small>':'')+'</span></label>').join('')+'</div>'+
        '<div class="hintp">'+T('Abgewählte Bausteine zeigt dieses Panel nirgends an, auch nicht in anderen Räumen oder Kategorien.')+'</div>'
      :leerHtml(T('Keine Bausteine vorhanden.'))):'')+
    (look?tbSec('look',T('Aussehen'),'<div id="tbTileEd" class="tileedhost"></div>'+
      (tbTab===DK||it.type!=='tile'?'':'<label class="chk mt10"><input type="checkbox" id="tbHide"> <span>'+T('Auf diesem Panel überall ausblenden')+'</span></label>')):'')+
    '<div class="box delrow"><p class="hint">'+T('Wirkt beim Speichern. Bis dahin per „Rückgängig“ zurückholbar.')+'</p><button type="button" class="btn del" id="tbDel">'+T('Kachel entfernen')+'</button></div>';
}
// ---- Schnellstart (Widget "quick") ----
// Liste von Bausteinen mit Schnellfunktion. Anzahl fest je Groesse (Spiegel von qsCount im Panel);
// mehr Gespeichertes (nach Verkleinern) bleibt erhalten, wird aber nicht angezeigt.
const QS_TYPES={Jalousie:['shade','Rollladen','Auf / Ab'],Window:['window','Fenster','Auf / Zu'],
  LightControllerV2:['light','Licht','Szene ‹ ›'],LightController:['light','Licht','Szene ‹ ›'],Radio:['radio','Radio','‹ ›'],
  Switch:['switch','Schalter','Aus / Ein'],TimedSwitch:['switch','Schalter','Aus / Ein'],Dimmer:['switch','Schalter','Aus / Ein'],
  EIBDimmer:['switch','Schalter','Aus / Ein'],Pushbutton:['tap','Taster','Auslösen'],AudioZone:['audio','Audio','Play / Pause'],
  AudioZoneV2:['audio','Audio','Play / Pause'],Gate:['gate','Tor','Auf / Zu halten']};
const QS_CHIPS=[['','Alle'],['shade','Rollladen'],['window','Fenster'],['light','Licht'],['radio','Radio'],['switch','Schalter'],['tap','Taster'],['audio','Audio'],['gate','Tor']];
const QS_MAX=8;
function qsCountCfg(g,w,h){ return g===2 ? 4*h : (w>=2 ? ([0,2,5,8][h]||2) : 2*h); }
function qsSubTxt(it,g){ return T('{n} von {m}').replace('{n}',Math.min((it.ctls||[]).length,qsCountCfg(g,it.w,it.h))).replace('{m}',qsCountCfg(g,it.w,it.h)); }
function qsCtl(u){ return (META.controls||[]).find(c=>c.uuid===u); }
function qsSideHTML(it,g){
  const n=qsCountCfg(g,it.w,it.h), list=it.ctls||[], names=it.names||{};
  let rows='';
  list.forEach((u,i)=>{ const c=qsCtl(u), ty=c&&QS_TYPES[c.type];
    if(i===n) rows+='<div class="qsover">'+T('Bei {s} endet die Kachel hier. Die folgenden bleiben gespeichert und erscheinen beim Vergrößern wieder.').replace('{s}',it.w+'×'+it.h)+'</div>';
    rows+='<div class="qsrow'+(i>=n?' over':'')+'" data-qi="'+i+'">'+tbIcoHtml(c&&c.iconUrl,LIB_NOICON)+
      '<div class="qsrt"><input type="text" class="qsname" data-qn="'+i+'" maxlength="40" value="'+esc(names[u]||'')+'" placeholder="'+esc(c?c.name:T('Baustein fehlt'))+'" aria-label="'+esc(T('Anzeigename'))+'">'+
      '<small>'+esc([c&&c.roomName, ty&&T(ty[1]), ty&&T(ty[2])].filter(Boolean).join(' · ')||T('nicht mehr vorhanden'))+'</small></div>'+
      sortBtns(i,list.length,names[u]||(c?c.name:''),'data-qmv')+
      rmBtn('data-qrm="'+i+'"',names[u]||(c?c.name:''))+'</div>'; });
  return '<div class="lbl2">'+T('Bausteine')+'</div>'+
    (list.length?'<div class="qslist">'+rows+'</div>':leerHtml(T('Noch keine Bausteine.')))+
    '<button type="button" class="minibtn qsadd" id="qsAdd"'+(list.length>=n?' disabled':'')+'>+ '+T('Baustein hinzufügen')+' <span class="sbcnt qscnt">'+list.length+'/'+n+'</span></button>'+
    '<div class="hintp">'+(list.length>=n?T('Die Kachel ist voll. Größer ziehen oder einen Baustein entfernen.')+' ':'')+
      T('Anzeigename: leer lassen für den Loxone-Namen. Gilt nur für diese Kachel.')+'</div>'+
    '<div class="hintp">'+T('Größen: 2 × 2-Raster 1×1 (4) und 1×2 (8). 3 × 3-Raster 1×1 (2), 1×2 (4), 1×3 (6), 2×1 (2), 2×2 (5), 2×3 (8).')+'</div>';
}
function qsBindSide(p,it,redo){
  const host=$('#tbEd'); if(!host) return;
  sortBind({root:()=>$('#tbEd'), item:'.qslist>.qsrow[data-qi]', btn:'[data-qmv]', name:v=>{ const u=(it.ctls||[])[v], c=qsCtl(u); return ((it.names||{})[u])||(c?c.name:''); },
    move:(a,b)=>{ const l=it.ctls||[], [u]=l.splice(a,1); l.splice(b,0,u); redo(); }});
  host.querySelectorAll('[data-qrm]').forEach(b=>b.onclick=()=>{ const l=it.ctls||[], u=l[+b.dataset.qrm];
    l.splice(+b.dataset.qrm,1); if(it.names){ delete it.names[u]; if(!Object.keys(it.names).length) delete it.names; } redo(); });
  host.querySelectorAll('[data-qn]').forEach(inp=>inp.onchange=()=>{ const u=(it.ctls||[])[+inp.dataset.qn]; if(!u) return;
    const v=inp.value.replace(/\s+/g,' ').trim().slice(0,40); it.names=it.names||{};
    if(v) it.names[u]=v; else delete it.names[u]; if(!Object.keys(it.names).length) delete it.names; tbCommit(p); });
  const add=$('#qsAdd'); if(add) add.onclick=()=>qsPick(p,it,redo);
}
// Schnellstart: Standard-Auswahldialog, nur Bausteine mit Schnellfunktion; fuegt hinten an, Grenze = Anzahl der Groesse
function qsPick(p,it,redo){
  const g=tbGrid(p,tbTab), n=qsCountCfg(g,it.w,it.h), cur0=(it.ctls||[]).slice();
  ctlPick({title:T('Baustein hinzufügen'), ctx:T('Schnellstart · Kachel {s}').replace('{s}',it.w+'\u202f×\u202f'+it.h), list:(META.controls||[]).filter(c=>QS_TYPES[c.type]),
    chip:c=>{ const k=QS_TYPES[c.type][0]; return [k,(QS_CHIPS.find(x=>x[0]===k)||['',''])[1]]; }, chipOrder:QS_CHIPS.map(x=>x[0]).filter(Boolean),
    tlabel:c=>QS_TYPES[c.type][1], hint:T('Zeigt nur Bausteine mit Schnellfunktion: Rollladen, Fenster, Licht, Radio, Schalter, Taster, Audio und Tor.'),
    empty:T('Keine Bausteine mit Schnellfunktion in der Anlage.'), max:n, sel:cur0,
    onOk:ids=>{ if(!ids.length) return; it.ctls=cur0.concat(ids).slice(0,QS_MAX); redo(); } });
}
// Bausteine hinter einer Kachel: Raum/Kategorie -> ihre Bausteine, Zentralbaustein -> Mitglieder
function tbBlocks(it){
  if(!it||!it.uuid) return null;
  const cs=META.controls||[];
  if(it.type==='room'||it.type==='cat') return cs.filter(c=>c[it.type]===it.uuid).sort((a,b)=>(a.name||'').localeCompare(b.name||''));
  if(it.type==='tile'){ const c=cs.find(x=>x.uuid===it.uuid);
    if(c&&Array.isArray(c.members)) return c.members.map(u=>cs.find(x=>x.uuid===u)).filter(Boolean); }
  return null;
}
// Einklappbarer Bereich der Seitenleiste; offen/zu merkt sich je Bereich (ueber Neuzeichnen hinweg)
const tbSecOpen={tips:true,size:true};   // "So geht's" anfangs offen
function tbSec(k,title,body,force){ const o=tbSecOpen[k]||force;
  return '<div class="box tbsec'+(o?' open':'')+'" data-sec="'+k+'"><button type="button" class="tbsech" aria-expanded="'+(o?'true':'false')+'"><span>'+title+'</span>'+
    '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg></button>'+
    '<div class="tbsecb"><div>'+body+'</div></div></div>';
}
function tbBindSide(p){
  const items=tbEff[tbTab]||[], it=items[tbSel];
  document.querySelectorAll('#tbEd .tbsech').forEach(b=>b.onclick=()=>{ const s=b.parentNode, o=!s.classList.contains('open');
    s.classList.toggle('open',o); b.setAttribute('aria-expanded',o?'true':'false'); tbSecOpen[s.dataset.sec]=o; });
  if(!it) return;
  { const bl=$('#tbBlk'); if(bl){
    const upd=()=>{ const hid=new Set(p.hide||[]);
      bl.querySelectorAll('[data-blk]').forEach(cb=>{ if(cb.checked) hid.delete(cb.dataset.blk); else hid.add(cb.dataset.blk); });
      if(hid.size) p.hide=[...hid]; else delete p.hide;
      const n=bl.querySelectorAll('[data-blk]:checked').length, sm=bl.closest('.tbsec').querySelector('.tbsech small');
      const nt=bl.querySelectorAll('[data-blk]').length; if(sm) sm.textContent=n+'/'+nt;
      markDirty(); renderHidden(p); };
    bl.querySelectorAll('[data-blk]').forEach(cb=>cb.onchange=upd);
    selAllBind(bl, upd); } }
  if((it.type==='room'||it.type==='cat')&&it.uuid){ tileSel=it.uuid; renderTileEditor('#tbTileEd'); }
  if(it.type==='tile'&&it.uuid){ tileSel=it.uuid; renderTileEditor('#tbTileEd');
    const hb=$('#tbHide'); if(hb) hb.onchange=()=>undoable(p, T('Kachel überall ausgeblendet.'), ()=>{
      p.hide=p.hide||[]; if(p.hide.indexOf(it.uuid)<0) p.hide.push(it.uuid);
      items.splice(tbSel,1); tbSel=-1; tbCommit(p); renderTabList(p); }); }
  const host=$('#tbEd'), redo=()=>{ tbCommit(p); renderTabEditor(); };
  { const wd=host.querySelector('#tbWxDet'); if(wd) wd.onchange=()=>{ if(wd.checked) it.detail=true; else delete it.detail; redo(); }; }
  { const cb=$('#tbCamBack'); if(cb) cb.onchange=()=>{ let n=Math.round(+cb.value); if(!(n>=0)) n=3; n=Math.min(240,n);   // Standard 3 min
      if(n===3) delete it.back; else it.back=n; redo(); }; }
  host.querySelectorAll('[data-wxd]').forEach(b=>b.onclick=()=>{ const n=+b.dataset.wxd; if(n===3) delete it.days; else it.days=n; redo(); });   // Standard 3 Tage
  sbListBind($('#tbStCh'), {max:4, ctx:T('Status-Ampel · Widget'), get:()=>(it.ctls||[]).slice(),
    set:(ids,f)=>{ it.ctls=ids; redo(); sbFocus('tbStCh',f); }, redraw:f=>{ renderTabEditor(); sbFocus('tbStCh',f); }});
  { const tr=$('#tbStTrk'); if(tr) tr.onchange=()=>{ if(tr.value) it.trk=tr.value; else delete it.trk; redo(); }; }
  host.querySelectorAll('[data-stlook]').forEach(b=>b.onclick=()=>{ if(b.dataset.stlook==='color') it.look='color'; else delete it.look; redo(); });
  { const box=$('#tbCams'); if(box){
    // Auswahl aus der Liste lesen: angehakte in Listen-Reihenfolge; alle in Standardfolge = "alle" (auch kuenftige)
    const apply=()=>{ const rows=[...box.querySelectorAll('.camopt')], ids=rows.filter(r=>r.querySelector('input').checked).map(r=>r.dataset.id);
      if(!ids.length){ snack(T('Mindestens eine Kamera muss sichtbar bleiben.')); renderTabEditor(); return; }
      const allIds=(((SET&&SET.intercoms)||[]).filter(c=>c.url).map(c=>c.uuid)).concat(((SET&&SET.cameras)||[]).filter(c=>c.url).map(c=>c.id));
      if(ids.length===allIds.length && ids.every((id,n)=>id===allIds[n])) delete it.cams; else it.cams=ids;
      delete it.cam; redo(); };
    box.querySelectorAll('input[type=checkbox]').forEach(cb=>cb.onchange=apply);
    // Reihenfolge der angehakten (stehen oben): gemeinsames Sortieren, uebernommen wie beim Haken
    sortBind({root:()=>$('#tbCams'), item:'.camopt.on', btn:'[data-cmv]', name:v=>{ const r=$('#tbCams').querySelectorAll('.camopt.on')[v]; return r?r.querySelector('label span').textContent.replace(/\u00AD/g,''):''; },
      move:(a,b)=>{ const bx=$('#tbCams'), on=[...bx.querySelectorAll('.camopt.on')], el=on[a]; if(b>a) on[b].after(el); else on[b].before(el); apply(); }});
  } }
  // Groesse: passt sie an der Stelle nicht, sucht der Editor einen freien Platz; sonst Hinweis
  host.querySelectorAll('[data-size]').forEach(b=>b.onclick=()=>{ const [w,h]=b.dataset.size.split('x').map(Number);
    const items=tbEff[tbTab]||[], g=tbGrid(p,tbTab), rows=tbRows(items,g)+(tbTab===DK?0:g);
    if(tbFree(items,it.x,it.y,w,h,tbSel,rows,g)){ it.w=w; it.h=h; redo(); return; }
    const cols=tbTab===DK?tbDashPages(p)*g:(tbTwo()?2*g:g);
    for(let y=0;y<rows;y++) for(let x=0;x<cols;x++) if(tbFree(items,x,y,w,h,tbSel,rows,g)){ it.x=x; it.y=y; it.w=w; it.h=h; redo(); return; }
    snack(T('Kein Platz für {w} × {h}. Verkleinere oder entferne zuerst andere Kacheln.').replace('{w}',w).replace('{h}',h)); });
  host.querySelectorAll('[data-align]').forEach(b=>b.onclick=()=>{ it.align=b.dataset.align; redo(); });
  host.querySelectorAll('[data-date]').forEach(b=>b.onclick=()=>{ it.date=b.dataset.date; redo(); });
  const del=$('#tbDel'); if(del) del.onclick=()=>tbDelete(p);
  const uu=$('#tbUu'); if(uu) uu.onchange=()=>{ it.uuid=uu.value; redo(); };
  const fo=$('#tbFold'); if(fo) fo.onchange=()=>{ it.uuid=fo.value;
    if(tbFolder(tbTab)===it.type && it.uuid){ const cur0=tbSelected(p,tbTab); if(cur0.indexOf(it.uuid)<0) tbSetSelected(p,tbTab,cur0.concat([it.uuid])); }
    redo(); renderTabProps(p); };
  const rg=$('#tbRng'); if(rg) rg.onchange=()=>{ it.range=rg.value; tbCommit(p); };
  if(it.type==='quick') qsBindSide(p,it,redo);
  const pc=$('#tbCtl');
  if(pc) pc.onclick=()=>ctlPick({title:T('Baustein wählen'), ctx:T('Kachel'), multi:false, cur:it.uuid,
    list:(META.controls||[]).filter(c=>c.type!=='Intercom'), tlabel:c=>pickCat(c)||c.type,
    onPick:u=>{ it.uuid=u;
      const lay=tbLay(p,tbTab); if(lay.removed){ lay.removed=lay.removed.filter(x=>x!==it.uuid); if(!lay.removed.length) delete lay.removed; }
      tbCommit(p); renderTabEditor(); }});
  const pu=$('#tbUuPick');
  if(pu) pu.onclick=()=>ctlPick({title:T('Baustein wählen'), ctx:T('Verlauf'), multi:false, cur:it.uuid, list:SV_PICK.chart(), tlabel:c=>pickCat(c)||c.type,
    onPick:u=>{ it.uuid=u; redo(); }});
}
// Ziehen & Ablegen (Pointer-Events, Maus + Touch). Die Zelle unter dem Finger
// liefert ihre logische Position selbst (data-x/-y) - auch ueber Seiten hinweg.
function tbBindDrag(p, libOnly){
  const g=tbGrid(p,tbTab), items=tbEff[tbTab], rows=tbRows(items,g), grid=$('#tbGridEd'); if(!grid) return;
  const cellAt=(cx,cy)=>{ const b=document.elementsFromPoint(cx,cy).find(e=>e.classList&&e.classList.contains('bg')&&grid.contains(e));
    return b?{x:+b.dataset.x, y:+b.dataset.y, inside:true}:{inside:false}; };
  const hitItem=(cx,cy,skip)=>{ const e=document.elementsFromPoint(cx,cy).find(n=>n.classList&&n.classList.contains('ew')&&grid.contains(n)&&+n.dataset.i!==skip);
    return e?+e.dataset.i:-1; };
  // Zelle auf der rechten (ungeraden) Seite in Koordinaten der linken Seite (zwei Panels)
  const bandXY=c=>{ if(tbTab===DK||!tbTwo()) return c; const odd=Math.floor(c.y/g)%2===1; return odd?{x:c.x+g,y:c.y-g,inside:c.inside}:c; };
  let ghost=null;
  const showGhost=(x,y,w,h,ok,swap)=>{ if(!ghost){ ghost=document.createElement('div'); ghost.className='ghost'; grid.appendChild(ghost); }
    const c=tbPlace(p,{x,y,w,h},g); ghost.style.gridColumn=c.c; ghost.style.gridRow=c.r;
    ghost.classList.toggle('bad',!ok); ghost.classList.toggle('swap',!!swap); ghost.hidden=false; };
  const hideGhost=()=>{ if(ghost) ghost.hidden=true; };
  const start=(ev,d)=>{ if(ev.button>0) return; if(ev.pointerType!=='touch'||d.kind==='resize') ev.preventDefault();
    tbDrag=d; d.sx=ev.clientX; d.sy=ev.clientY; d.moved=false;
    // Touch: erst nach kurzem Halten ziehen, sonst scrollt die Seite (Ecke zieht sofort)
    d.touch=ev.pointerType==='touch'&&d.kind!=='resize'; d.armed=!d.touch;
    if(d.touch){ const el=d.el||d.src; d.hold=setTimeout(()=>{ if(tbDrag!==d) return; d.armed=true; if(el) el.classList.add('armed');
      try{ navigator.vibrate&&navigator.vibrate(15); }catch(x){} }, 250); }
    window.addEventListener('pointermove',move); window.addEventListener('pointerup',up);
    window.addEventListener('pointercancel',cancel); window.addEventListener('keydown',onKey); window.addEventListener('blur',cancel);
    window.addEventListener('touchmove',noScroll,{passive:false}); window.addEventListener('contextmenu',noCtx,true); };
  const noCtx=e=>{ if(tbDrag) e.preventDefault(); };      // langes Halten: kein Kontextmenue
  // gehaltener Finger: Seite nicht scrollen lassen
  const noScroll=e=>{ if(tbDrag&&tbDrag.armed&&tbDrag.touch&&e.cancelable) e.preventDefault(); };
  // Aufraeumen nach Ende ODER Abbruch (Touch-Geste, Fensterwechsel, Esc): nichts bleibt haengen
  const cleanup=()=>{ ['pointermove','pointerup','pointercancel','keydown','blur'].forEach((n,i)=>window.removeEventListener(n,[move,up,cancel,onKey,cancel][i]));
    window.removeEventListener('touchmove',noScroll,{passive:false}); window.removeEventListener('contextmenu',noCtx,true);
    cancelAnimationFrame(rafId); rafId=0; stopScroll(); const d=tbDrag; tbDrag=null; hideGhost(); document.body.classList.remove('tbdragging');
    if(d){ clearTimeout(d.hold); if(d.chip) d.chip.remove(); if(d.el) d.el.classList.remove('dragging','armed'); if(d.src) d.src.classList.remove('armed'); }
    return d; };
  const cancel=()=>{ cleanup(); };
  const onKey=e=>{ if(e.key==='Escape'){ e.preventDefault(); cleanup(); } };
  // Am Rand der scrollenden Flaeche mitscrollen (schmal: Bibliothek steht ueber dem Raster)
  let scrollT=0, lastEv=null, rafId=0, lastKey='';
  // naechster tatsaechlich scrollende Bereich ueber dem Raster (je nach Layout #scroll oder die Seite)
  const scroller=()=>{ for(let e=grid.parentElement;e&&e!==document.body;e=e.parentElement){
      const oy=getComputedStyle(e).overflowY; if((oy==='auto'||oy==='scroll')&&e.scrollHeight>e.clientHeight+1) return e; }
    return document.scrollingElement; };
  const stopScroll=()=>{ cancelAnimationFrame(scrollT); scrollT=0; };
  const autoScroll=()=>{ scrollT=0; if(!tbDrag||!lastEv) return; const sc=scroller(), r=(sc===document.scrollingElement)?{top:0,bottom:innerHeight}:sc.getBoundingClientRect();
    const top=Math.max(r.top,0), bot=Math.min(r.bottom,innerHeight), y=lastEv.clientY, edge=tbDrag.touch?72:56, dv=tbDrag.touch?3:4;
    const dy=y<top+edge?-Math.ceil((top+edge-y)/dv):(y>bot-edge?Math.ceil((y-(bot-edge))/dv):0);
    if(dy){ sc.scrollTop+=dy; lastKey=''; frame(); scrollT=requestAnimationFrame(autoScroll); } };
  const target=(ev,d)=>{ const c=cellAt(ev.clientX,ev.clientY);
    if(d.kind==='resize'){ const it=items[d.i]; if(!c.inside) return null;
      const b=(tbTab===DK||Math.floor(it.y/g)%2===0)?bandXY(c):c, ww=Math.max(1,b.x-it.x+1), hh=Math.max(1,b.y-it.y+1);
      const opts=gridSizes(it.type,g,tbTabF()).filter(([w,h])=>tbFree(items,it.x,it.y,w,h,d.i,rows,g))
        .sort((a,b)=>(Math.abs(a[0]-ww)+Math.abs(a[1]-hh))-(Math.abs(b[0]-ww)+Math.abs(b[1]-hh)));
      return opts.length?{x:it.x,y:it.y,w:opts[0][0],h:opts[0][1],ok:true}:null; }
    if(d.kind==='move'){   // auf eine andere Kachel gezogen -> Plaetze tauschen (wenn beide passen)
      const o=hitItem(ev.clientX,ev.clientY,d.i);
      if(o>=0){ const a=items[d.i], b=items[o];
        const rest=items.filter((_,n)=>n!==d.i&&n!==o), aOk=tbFree(rest,b.x,b.y,a.w,a.h,-1,rows,g),
              bOk=tbFree(rest.concat([{x:b.x,y:b.y,w:a.w,h:a.h}]),a.x,a.y,b.w,b.h,-1,rows,g);
        if(aOk&&bOk) return {x:b.x,y:b.y,w:a.w,h:a.h,ok:true,swap:o}; } }
    if(!c.inside) return null;
    if(tbTab===DK){ const w=d.w, h=d.h, cols=tbDashPages(p)*g;
      const x=Math.min(Math.max(0,c.x-(d.ox||0)),cols-w), y=Math.min(Math.max(0,c.y-(d.oy||0)),g-h);
      return {x,y,w,h,ok:tbFree(items,x,y,w,h,d.kind==='move'?d.i:-1,rows,g)}; }
    if(d.w>g){ const b=bandXY(c), pgL=Math.floor(b.y/g);   // breites Widget: in Koordinaten der linken Seite
      const x=Math.min(Math.max(0,b.x-(d.ox||0)),2*g-d.w), y=pgL*g+Math.min(Math.max(0,(b.y%g)-(d.oy||0)),g-d.h);
      return {x,y,w:d.w,h:d.h,ok:tbFree(items,x,y,d.w,d.h,d.kind==='move'?d.i:-1,rows,g)}; }
    const w=d.w, h=d.h, pg=Math.floor(c.y/g);
    const x=Math.min(Math.max(0,c.x-(d.ox||0)),g-w), y=pg*g+Math.min(Math.max(0,(c.y%g)-(d.oy||0)),g-h);
    return {x,y,w,h,ok:tbFree(items,x,y,w,h,d.kind==='move'?d.i:-1,rows,g)}; };
  // Vorschau hoechstens einmal je Bildschirm-Frame und nur bei Zellwechsel neu berechnen
  const frame=()=>{ rafId=0; const d=tbDrag, ev=lastEv; if(!d||!ev) return;
    if(d.chip){ d.chip.style.left=ev.clientX+'px'; d.chip.style.top=(ev.clientY-(d.touch?56:0))+'px'; }
    const els=document.elementsFromPoint(ev.clientX,ev.clientY), bg=els.find(e=>e.classList&&e.classList.contains('bg')&&grid.contains(e)),
          ew=els.find(e=>e.classList&&e.classList.contains('ew')&&grid.contains(e));
    const key=(bg?bg.dataset.x+','+bg.dataset.y:'-')+'|'+(ew?ew.dataset.i:'-');
    if(key===lastKey) return; lastKey=key;
    const t=target(ev,d); if(t) showGhost(t.x,t.y,t.w,t.h,t.ok,t.swap!==undefined); else hideGhost(); };
  const move=(ev)=>{ const d=tbDrag; if(!d) return;
    if(!d.moved && Math.hypot(ev.clientX-d.sx,ev.clientY-d.sy)<(d.touch?10:6)) return;
    if(!d.armed){ cleanup(); return; }     // Touch ohne Halten: Wischen = Scrollen
    if(!d.moved){ d.moved=true; if(d.el) d.el.classList.add('dragging'); document.body.classList.add('tbdragging');
      if(d.src){ d.chip=d.src.cloneNode(true); d.chip.classList.add('dragchip'); document.body.appendChild(d.chip); } }
    lastEv=ev; if(!rafId) rafId=requestAnimationFrame(frame);
    if(!scrollT) scrollT=requestAnimationFrame(autoScroll); };
  const up=(ev)=>{ const d=cleanup();
    if(!d) return;
    if(!d.moved){ if(d.kind==='move'||d.kind==='resize'){ tbSel=d.i; tbBindDrag.selT=Date.now(); renderTabEditor(); tbShowSide(); } return; }
    tbBindDrag.dropT=Date.now();      // der folgende click auf der Bibliothekszeile legt nicht noch einmal ab
    const t=target(ev,d); if(!t||!t.ok){ if(t&&!t.ok) snack(T('Hier ist kein Platz.'),null,2500); return; }
    if(d.kind==='new') tbAddNew(p,d,t);
    else if(t.swap!==undefined){ const a=items[d.i], b=items[t.swap], ax=a.x, ay=a.y; a.x=b.x; a.y=b.y; b.x=ax; b.y=ay;
      delete a.auto; delete b.auto; tbSel=d.i; }
    else { const it=items[d.i]; it.x=t.x; it.y=t.y; it.w=t.w; it.h=t.h; delete it.auto; tbSel=d.i; }
    tbCommit(p); renderTabEditor(); };
  // Bibliothek: ein Zuhoerer fuer alle Zeilen (Zeilen kommen beim Scrollen blockweise nach)
  { const lib=$('#tbEd .lib'); if(lib) lib.onpointerdown=ev=>{ const ch=ev.target.closest('[data-new]'); if(!ch||!lib.contains(ch)) return;
    const type=ch.dataset.new, [w,h]=gridMin(type,g,tbTabF());
    if(ch.classList.contains('used') && tbFolder(tbTab)===type) return;
    start(ev,{kind:'new',type,uuid:ch.dataset.uuid||'',w,h,src:ch}); }; }
  if(libOnly) return;
  grid.querySelectorAll('.ew').forEach(el=>el.addEventListener('pointerdown',ev=>{
    const i=+el.dataset.i, it=items[i];
    if(ev.target.closest('[data-edel]')) return;
    if(ev.target.closest('[data-rs]')){ start(ev,{kind:'resize',i,el}); return; }
    const c=cellAt(ev.clientX,ev.clientY);
    const bc=(it.w>g&&c.inside)?bandXY(c):c;
    start(ev,{kind:'move',i,el,w:it.w,h:it.h,ox:c.inside?bc.x-it.x:0,oy:c.inside?(bc.y-it.y):0}); }));
  // Touch: der Klick des Antippens landet sonst auf dem gerade erschienenen ✕ und loescht die Kachel
  const del=grid.querySelector('[data-edel]'); if(del) del.onclick=ev=>{ ev.stopPropagation(); if(Date.now()-(tbBindDrag.selT||0)<500) return; tbDelete(p); };
  grid.querySelectorAll('.ew').forEach(el=>el.addEventListener('keydown',ev=>{ if(ev.target!==el||(ev.key!=='Enter'&&ev.key!==' ')) return;
    ev.preventDefault(); tbSel=+el.dataset.i; renderTabEditor(); tbShowSide(); }));
}
// Gewaehlte Kachel entfernen (✕ oder Entf) - entfernte Bausteine der Vorbefuellung merken
function tbDelete(p){ const items=tbEff[tbTab]||[], it=items[tbSel]; if(!it) return;
  if((it.type==='room'||it.type==='cat')&&it.uuid&&tbFolder(tbTab)===it.type&&!tbSelected(p,tbTab).filter(u=>u!==it.uuid).length){
    snack(T('Mindestens ein Eintrag muss in der Übersicht bleiben.')); return; }
  if(!tbDelete.inner){ tbDelete.inner=true; try{ undoable(p, T('Kachel „{n}“ entfernt. Wirksam nach dem Speichern.').replace('{n}',(it.uuid&&svName(it.uuid))||T((SV_W[it.type]||{}).label||'Kachel')), ()=>tbDelete(p)); }finally{ tbDelete.inner=false; } return; }
  if(it.type==='tile'&&it.uuid){ const lay=tbLay(p,tbTab); lay.removed=lay.removed||[]; if(lay.removed.indexOf(it.uuid)<0) lay.removed.push(it.uuid); }
  if((it.type==='room'||it.type==='cat')&&it.uuid&&tbFolder(tbTab)===it.type){ const rest=tbSelected(p,tbTab).filter(u=>u!==it.uuid);
    if(!rest.length){ snack(T('Mindestens ein Eintrag muss in der Übersicht bleiben.')); return; }
    tbSetSelected(p,tbTab,rest); }
  items.splice(tbSel,1); tbSel=-1; tbCommit(p); renderTabEditor(); }
// Tastatur im Raster: Entf/Backspace entfernt, Esc hebt Auswahl auf, Pfeile verschieben, Strg+Z
document.addEventListener('keydown',ev=>{
  const ed=$('#tbGridEd'); if(!ed||!ed.offsetParent||rubric!=='pconf') return;
  const tg=ev.target, typing=tg&&(tg.tagName==='INPUT'||tg.tagName==='SELECT'||tg.tagName==='TEXTAREA'||tg.isContentEditable);
  const p=PANELS[cur]; if(!p||typing||tbDrag||ev.defaultPrevented||ev.altKey) return;
  // offener Dialog/Assistent: Tasten gehoeren dem Dialog
  if([...document.querySelectorAll('.wzov')].some(o=>o.getClientRects().length)) return;
  if((ev.ctrlKey||ev.metaKey)&&!ev.shiftKey&&ev.key.toLowerCase()==='z'){ ev.preventDefault(); tbUndo(p); return; }
  if(tg&&tg.closest&&tg.closest('#tbEd .lib')) return;     // Bibliothek: Tasten gehoeren der Liste (Entf loescht dort keine Kachel)
  if(ev.ctrlKey||ev.metaKey||ev.shiftKey) return;
  // fokussierte Kachel gilt als gewaehlt; auf anderen Knoepfen loescht Backspace nichts
  const onEw=tg&&tg.classList&&tg.classList.contains('ew')&&ed.contains(tg);
  if(onEw) tbSel=+tg.dataset.i;
  const items=tbEff[tbTab]||[], it=items[tbSel]; if(!it) return;
  if(ev.key==='Delete'||(ev.key==='Backspace'&&(onEw||tg===document.body))){ ev.preventDefault(); tbDelete(p); return; }
  if(ev.key==='Escape'){ tbSel=-1; renderTabEditor(); return; }
  const dir={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[ev.key]; if(!dir) return;
  if(tg&&tg.tagName==='BUTTON'&&!onEw) return;       // Pfeile in Knopfgruppen nicht abfangen
  const g=tbGrid(p,tbTab), rows=tbRows(items,g);
  let nx=it.x+dir[0], ny=it.y+dir[1];
  // zwei Panels: Pfeile folgen dem Bild (links/rechts zwischen den Haelften, hoch/runter zwischen den Seiten)
  if(tbTab!==DK&&tbTwo()&&it.x+it.w<=g){ const pg=Math.floor(it.y/g), vx=(pg%2)*g+it.x+dir[0], vy=Math.floor(pg/2)*g+it.y%g+dir[1];
    if(vx<0||vy<0||vx+it.w>2*g||Math.floor(vx/g)!==Math.floor((vx+it.w-1)/g)){ nx=-1; }
    else { nx=vx%g; ny=(Math.floor(vy/g)*2+Math.floor(vx/g))*g+vy%g; } }
  if(nx>=0&&tbFree(items,nx,ny,it.w,it.h,tbSel,rows+(tbTab===DK?0:g),g)){ ev.preventDefault(); it.x=nx; it.y=ny; delete it.auto; tbCommit(p,true); renderTabEditor(); }
  else if(onEw) ev.preventDefault();
});
function sizeField(label,key,ui){
  const v=(ui||{})[key];
  return '<div class="field"><label class="lbl">'+T(label)+'</label>'+
    '<input type="number" min="8" max="'+(key==='saverFcSize'?32:80)+'" data-ui="'+key+'" value="'+(v==null?'':v)+'" placeholder="—"></div>';
}
function statControls(){
  return (META.controls||[]).filter(c=>c.stat)
    .sort((a,b)=>(a.roomName||'').localeCompare(b.roomName||'','de')||a.name.localeCompare(b.name,'de'));
}
function defaultTabs(){ return (META.tabs||[]).filter(t=>!t.cat&&!t.room).slice(0,4).map(t=>t.tab); }
let dirtyN=0;
function markDirty(){ dirty=true; dirtyN++; { const sn=$('#snack'); if(sn&&sn.classList.contains('hasundo')&&!undoable.busy) sn.classList.remove('show'); }
  const t=$('#toast'); if(t){ t.className='toast'; t.textContent=''; } renderList(); saveInfo(); }
// Speicherleiste: Anzahl Aenderungen + Verwerfen
// Zuletzt gespeicherter Stand (nach Laden/Speichern) -> Liste der Aenderungen fuer die Speicherleiste
let SAVED_SNAP=null;
function snapSaved(){ try{ SAVED_SNAP=JSON.parse(JSON.stringify(PANELS)); }catch(e){ SAVED_SNAP=null; } }
function stable(v){ return JSON.stringify(v,(k,x)=>(x&&typeof x==='object'&&!Array.isArray(x))?Object.keys(x).sort().reduce((o,kk)=>(o[kk]=x[kk],o),{}):x); }
const CHG_UI={devBtn:'Zahnrad am Gerät',grid:'Raster',split:'Format',design:'Design',dpmsOff:'Dashboard nach Leerlauf (s)',prox:'Präsenzerkennung',autoBright:'Helligkeit',nightCam:'Nachts Kamerabild nur bei Präsenz zeigen',brightMin:'Helligkeit min. (%)',brightMax:'Helligkeit max. (%)',reloadHours:'Seite neu laden',nightDim:'Abdunkeln nachts (%)',
  nightWake:'Hell nach Antippen (s)',phone:'Format',ambBg:'Farbstimmung Hintergrund',ambClock:'Farbstimmung Uhrzeit',fill:'Bildschirm füllen',font:'Schriftart',fontNum:'Schrift für Zahlen & Titel',
  nudgeX:'Versatz horizontal (px)',iconSize:'Symbol',nameSize:'Kachelname',subSize:'Statuszeile',bold:'Kachelnamen',dblTapOff:'Doppeltipp',alarmsEnabled:'Wecker',alarmOff:'Alarmbausteine',
  lang:'Sprache',saverFcSize:'Wettervorschau',tileShadow:'Kachel-Schatten'};
function changeList(){ return panelChanges().concat([...SECT_DIRTY].map(k=>T((SECTS.find(x=>x.k===k)||{}).label||k))); }
function panelChanges(){
  const out=[], old=SAVED_SNAP||{}, ids=new Set(Object.keys(old).concat(Object.keys(PANELS)));
  const ctl=u=>{ const c=tileRef?tileRef(u):null; return c?c.name:u.slice(0,8); };
  ids.forEach(id=>{ const a=old[id], b=PANELS[id], pn=id==='__global__'?T('Standard-Aussehen (alle Panels)'):'„'+((b||a||{}).title||id)+'“';
    if(!a){ out.push(T('Panel')+' '+pn+' '+T('neu angelegt')); return; }
    if(!b){ out.push(T('Panel')+' '+pn+' '+T('gelöscht')); return; }
    const keys=new Set(Object.keys(a).concat(Object.keys(b)));
    keys.forEach(k=>{ if(stable(a[k])===stable(b[k])) return;
      if(k==='ui'||k==='catColors'){ const ua=a[k]||{}, ub=b[k]||{};
        new Set(Object.keys(ua).concat(Object.keys(ub))).forEach(u=>{ const nv=v=>(u==='prox'&&v==='open')?undefined:v; if(stable(nv(ua[u]))!==stable(nv(ub[u]))) out.push(pn+': '+T(k==='catColors'?'Kategorie-Farbe':(CHG_UI[u]||u))); }); return; }
      if(k==='layouts'){ const la=a.layouts||{}, lb=b.layouts||{};
        new Set(Object.keys(la).concat(Object.keys(lb))).forEach(t=>{ if(stable(la[t])!==stable(lb[t])) out.push(pn+': '+T('Tab')+' „'+(PANELS[id]&&typeof tbLabel==='function'?tbLabel(PANELS[id],t):t)+'“'); }); return; }
      if(k==='tiles'){ const ta=a.tiles||{}, tb=b.tiles||{};
        new Set(Object.keys(ta).concat(Object.keys(tb))).forEach(u=>{ if(stable(ta[u])!==stable(tb[u])) out.push(pn+': '+T('Kachel')+' „'+ctl(u)+'“ '+T('Aussehen')); }); return; }
      const L={alarmPop:'Alarm-Vollbild',alarmTone:'Alarm-Ton',title:'Name',tabs:'Tabs (Auswahl/Reihenfolge)',saver:'Dashboard',hide:'Ausgeblendete Kacheln',tabIcons:'Tab-Symbole',favorites:'Favoriten',tileOrder:'Kachel-Reihenfolge',rooms:'Räume',cats:'Kategorien',states:'Zustandsfarben'}[k]||k;
      out.push(pn+': '+T(L)); }); });
  return out;
}
function saveInfo(){ const i=$('#saveInfo'), sb=$('#savebar'), d=$('#discardBtn'); if(!i) return;
  // Alles wieder wie gespeichert (z. B. nach Rueckgaengig) -> nicht mehr "ungespeichert"
  if(dirty && SAVED_SNAP && !panelChanges().length){ dirty=false; dirtyN=0; }
  const n=(dirty?(SAVED_SNAP?panelChanges().length:dirtyN)||dirtyN:0)+SECT_DIRTY.size, any=dirty||SECT_DIRTY.size>0;
  i.textContent = any ? (n===1?T('1 Änderung'):n+' '+T('Änderungen')) : T('Alles gespeichert');
  if(sb) sb.classList.toggle('dirty',any); if(d) d.hidden=!any; saveBarVis(); }
// Rückfrage als eigener Dialog (statt confirm()): liefert true bei Bestätigung. Escape und Abbrechen = false.
function dlgAsk(title, text, okLabel, danger, noLabel){
  return new Promise(res=>{
    const ov=document.createElement('div'); ov.className='wzov';
    ov.innerHTML='<div class="wzbox dlgask" role="alertdialog" aria-modal="true" aria-label="'+esc(title)+'" aria-describedby="dlgAskTxt"><div class="wzhd"><b>'+esc(title)+'</b></div>'+
      '<div class="wzbody dlgtxt" id="dlgAskTxt">'+esc(text)+'</div><div class="wzft"><button type="button" class="btn ghost dlg_no">'+esc(noLabel||T('Abbrechen'))+'</button>'+
      '<button type="button" class="btn'+(danger?' del':'')+' dlg_ok">'+esc(okLabel||'OK')+'</button></div></div>';
    document.body.appendChild(ov);
    const prev=document.activeElement;
    const kd=e=>{ if(e.key==='Escape'){ e.preventDefault(); e.stopPropagation(); done(false); }
      else if(e.key==='Tab'){ const bs=[...ov.querySelectorAll('button')], i=bs.indexOf(document.activeElement);   // Fokus bleibt im Dialog
        e.preventDefault(); bs[(i+(e.shiftKey?-1:1)+bs.length)%bs.length].focus(); } };
    const done=v=>{ document.removeEventListener('keydown',kd,true); ov.remove(); try{ if(prev&&prev.focus) prev.focus(); }catch(e){} res(v); };
    document.addEventListener('keydown',kd,true);
    ov.querySelector('.dlg_no').onclick=()=>done(false); ov.querySelector('.dlg_ok').onclick=()=>done(true);
    ov.addEventListener('mousedown',e=>{ if(e.target===ov) done(false); });
    ov.querySelector('.dlg_no').focus();
  });
}
// Hinweis unten mit "Rueckgaengig" (statt Rueckfragen), verschwindet nach 7 s
// Neue Meldung ersetzt die alte (auch deren Rueckgaengig): Aenderungen gelten erst nach dem Speichern.
function snackEl(){
  let el=$('#snack'); if(el) return el;
  el=document.createElement('div'); el.id='snack'; el.className='snack';
  // Live-Region nur fuer den Text und vorab leer angelegt, damit schon die erste Meldung angesagt wird
  el.innerHTML='<span role="status"></span><button type="button" class="su" hidden>'+T('Rückgängig')+'</button><button type="button" class="sx" aria-label="'+T('Schließen')+'">✕</button>';
  document.body.appendChild(el);
  const hide=()=>{ clearTimeout(snack.t); el.classList.remove('show'); };
  el.querySelector('.sx').onclick=hide;
  el.querySelector('.su').onclick=()=>{ const u=snack.undo; hide(); if(u) u(); };
  // Zeit laeuft nicht ab, solange Maus oder Fokus auf der Meldung liegen
  const halt=()=>clearTimeout(snack.t), weiter=()=>{ if(el.classList.contains('show')&&!el.matches(':hover')&&!el.contains(document.activeElement)) snackTimer(); };
  el.addEventListener('mouseenter',halt); el.addEventListener('focusin',halt);
  el.addEventListener('mouseleave',weiter); el.addEventListener('focusout',()=>setTimeout(weiter,0));
  return el;
}
function snackTimer(){ clearTimeout(snack.t); snack.t=setTimeout(()=>{ const el=$('#snack'); if(el) el.classList.remove('show'); }, snack.ms); }
function snack(msg, undo, ms){
  const el=snackEl();
  snack.undo=undo||null; snack.ms=ms||(undo?10000:7000);   // Rueckgaengig braucht mehr Zeit
  el.querySelector('[role=status]').textContent=msg;
  const su=el.querySelector('.su'); su.hidden=!undo; su.textContent=T('Rückgängig'); el.querySelector('.sx').setAttribute('aria-label',T('Schließen'));   // Sprache kann seit dem Anlegen gewechselt haben
  el.classList.add('show'); el.classList.toggle('hasundo',!!undo);
  if(!el.matches(':hover')&&!el.contains(document.activeElement)) snackTimer(); else clearTimeout(snack.t);
}
snackEl();   // Live-Region schon beim Laden anlegen
// Aenderung am Panel-Profil mit Rueckgaengig: Schnappschuss vorher, bei Bedarf zuruecksetzen
function undoable(p, msg, fn){
  const snap=JSON.stringify(p), tab=tbTab; undoable.busy=true; try{ fn(); }finally{ undoable.busy=false; }
  snack(msg, ()=>{ for(const k of Object.keys(p)) delete p[k]; Object.assign(p, JSON.parse(snap));
    tbReset(); tbTab=tab; markDirty(); if(rubric==='pconf'){ renderTabList(p); } });
}

// Rueckmeldung am Speichern-Knopf selbst: gruen mit Haken bzw. rot, 2 s lang
function saveBtnFlash(ok){ const b=$('#saveBtn'); if(!b) return; clearTimeout(b._ft);
  b.classList.remove('ok','err'); void b.offsetWidth; b.classList.add(ok?'ok':'err');
  b.textContent=ok?T('Gespeichert'):T('Fehler');
  b._ft=setTimeout(()=>{ b.classList.remove('ok','err'); b.textContent=T('Speichern'); }, 2000); }
// Laufschutz: Waehrend ein Speicherlauf laeuft, startet kein zweiter (Doppelklick, zweimal
// Strg+S, Assistent). Ein weiterer Aufruf wartet und speichert danach nur, was dann noch offen ist.
let SAVE_RUN=null, SAVE_NEXT=null;
// Zeitlimit: Waehrend eines Speicherlaufs bricht jede Anfrage ohne eigenes Signal nach
// SAVE_TO_MS ab (Hochladen mit Datei/FormData nach SAVE_TO_UP_MS). So haengt der Knopf
// nicht, wenn der Server nicht antwortet; die Routinen melden den Fehler wie sonst auch.
const SAVE_TO_MS=20000, SAVE_TO_UP_MS=120000; let SAVE_DEPTH=0;
{ const f0=window.fetch.bind(window);
  window.fetch=function(u,o){
    if(!SAVE_DEPTH||(o&&o.signal)||typeof AbortController==='undefined') return f0(u,o);
    const up=!!(o&&o.body&&typeof o.body!=='string'), ac=new AbortController();
    const tm=setTimeout(()=>{ try{ ac.abort(new DOMException('timeout','TimeoutError')); }catch(e){ ac.abort(); } }, up?SAVE_TO_UP_MS:SAVE_TO_MS);
    // Timer laeuft bis zum Abbruch weiter: deckt auch das Lesen des Antwortkoerpers ab
    // (nach vollstaendiger Antwort ist abort() wirkungslos)
    return f0(u,Object.assign({},o||{},{signal:ac.signal})).catch(e=>{ clearTimeout(tm); throw e; });
  }; }
function save(){
  if(SAVE_NEXT) return SAVE_NEXT;
  if(SAVE_RUN){ SAVE_NEXT=SAVE_RUN.catch(()=>{}).then(()=>{ SAVE_NEXT=null; return save(); }); return SAVE_NEXT; }
  const b=$('#saveBtn'); if(b) b.disabled=true;
  SAVE_DEPTH++;
  SAVE_RUN=saveRun().finally(()=>{ SAVE_DEPTH--; SAVE_RUN=null; if(b) b.disabled=false; });
  return SAVE_RUN;
}
async function saveRun(){
  const t=$('#toast');
  if(SECT_DIRTY.size){ const n=SECT_DIRTY.size, ok=await sectSaveAll(); saveInfo();
    if(!dirty){ saveBtnFlash(ok); t.className='toast show'+(ok?'':' err'); t.textContent=ok?T('Gespeichert')+' ('+n+' '+T(n===1?'Bereich':'Bereiche')+')':T('Nicht alles gespeichert. Details stehen in der markierten Karte.');
      setTimeout(()=>t.classList.remove('show'),4000); return; } }
  if(!dirty){ return; }
  try{
    // Stand beim Klick einfrieren: nur dieser Stand gilt danach als gespeichert, Aenderungen
    // waehrend der Anfrage bleiben ungespeichert (Upstream #98).
    const n0=dirtyN, SNAP=JSON.parse(JSON.stringify(PANELS));
    const ohneDefault=defaultUngespeichert();   // nur vorgeschlagen, nie angefasst: nicht mitspeichern
    const panels={}; Object.keys(SNAP).forEach(k=>{ if(pOwn(k)&&!(k==='default'&&ohneDefault)) panels[k]=SNAP[k]; });
    const j=await konfPost('/api/panels',{panels});
    let okT=true, errT='';
    if(j.ok&&SNAP.__global__){
      const g=SNAP.__global__;
      const j2=await konfPost('/api/theme',{ui:g.ui||{}, categories:g.catColors||{}}); okT=j2.ok; errT=j2.error||'';
    }
    if(j.ok&&okT){ SAVED_SNAP=SNAP; if(!ohneDefault) DEFAULT_ERFUNDEN=false;
      if(dirtyN===n0){ dirty=false; dirtyN=0; } else dirtyN-=n0;   // neue Aenderungen waehrend des Speicherns: bleibt dirty
      saveInfo(); saveBtnFlash(true);
      // Was der Server nicht uebernommen hat (unbekannt/ungueltig), nennen statt
      // es still zu verlieren; die Warnung bleibt stehen (siehe unten). Upstream #59
      const weg=j.verworfen||[];
      t.className='toast show'+(weg.length?' warn':'');
      t.textContent=T('Gespeichert')+(j.count?' ('+j.count+' '+T(j.count===1?'Panel':'Panels')+')':'')+'. '+T('Die Geräte laden das Panel automatisch neu.')+
        (weg.length? ' · '+T('Nicht gespeichert:')+' '+weg.join('; ') : ''); }
    else { if(!j.konflikt) saveBtnFlash(false); t.className='toast show'+(j.konflikt?'':' err'); t.textContent=speicherText(j.ok?{error:errT}:j); }
  }catch(e){ saveBtnFlash(false); t.className='toast show err'; t.textContent=fehlerText(T('Speichern fehlgeschlagen.'),e); }
  // Eine Warnung ueber nicht Uebernommenes bleibt bis zur naechsten Aenderung stehen.
  setTimeout(()=>{ if(t && !t.classList.contains('warn')) t.classList.remove('show'); }, 4000);
}

// ---- Kachel-Editor ----
function tileOv(){ const p=PANELS[cur]; p.tiles=p.tiles||{}; p.tiles[tileSel]=p.tiles[tileSel]||{}; return p.tiles[tileSel]; }
function pruneTile(){ const p=PANELS[cur]; if(p.tiles&&p.tiles[tileSel]&&!Object.keys(p.tiles[tileSel]).length) delete p.tiles[tileSel]; }
function setTile(k,v){ const ov=tileOv(); if(v==null||v==='') delete ov[k]; else ov[k]=v; pruneTile(); markDirty(); drawPrev(); }
function setTileIcon(ic){ const ov=tileOv(); if(ic) ov.icon=ic; else delete ov.icon; pruneTile(); markDirty(); drawPrev(); }
// Mini-Diagramm der Kachel: Stil und (nur beim Trend) Zeitraum. Tagesmuster
// und Tagesspanne zeigen immer die letzten 7 Tage, die Spanne gibt es nur bei
// Messwerten (bei Zaehlern und Ein/Aus hat ein Tag kein Tief und Hoch).
// Der Trend zeichnet je Art etwas anderes, der Hinweis sagt es genauso.
const CHART_TREND_HINT={line:'Kurve mit Tief, Hoch und Änderung',
                        counter:'Verbrauch als Balken, dazu die Summe',
                        digital:'Ein/Aus als Stufen, dazu die Einschaltdauer'};
function chartStyles(c){
  const st=[['','Aus',''],['trend','Trend',CHART_TREND_HINT[c.statKind]||CHART_TREND_HINT.line],
            ['pattern','Tagesmuster','7 Tage × 24 Stunden als Farbraster']];
  if(c.statKind==='line') st.push(['span','Tagesspanne','Tief bis Hoch je Tag, 7 Tage']);
  return st;
}
function curChartStyle(ov){ return ov.chart ? (ov.chartStyle||'trend') : ''; }
function chartStyleRows(c,ov){
  const cur=curChartStyle(ov), st=chartStyles(c), hint=(st.find(o=>o[0]===cur)||st[0])[2];
  let h='<div class="frow"><label class="lbl">Verlauf</label><select id="tChartStyle">'+
    st.map(o=>'<option value="'+esc(o[0])+'"'+(cur===o[0]?' selected':'')+'>'+esc(o[1])+'</option>').join('')+
    '</select>'+(hint?'<span class="hint">'+esc(hint)+'</span>':'')+'</div>';
  if(cur==='trend') h+='<div class="frow"><label class="lbl">Zeitraum</label><select id="tChartRange">'+
    (META.statRanges||[]).map(o=>'<option value="'+esc(o[0])+'"'+(ov.chart===o[0]?' selected':'')+'>'+esc(o[1])+'</option>').join('')+
    '</select></div>';
  return h;
}
// "Werte groß" je Kachel: nur Bausteine, die ihren Messwert als Zahl mit Einheit zeigen
// (gleiche Liste wie BIG_TYPES im Server). Fehlt tiles.<uuid>.big, gilt die Panel-Einstellung.
const BIG_TYPES=['InfoOnlyAnalog','Meter'];
function bigValRows(ov){
  const cur=ov.big==='on'||ov.big==='off'?ov.big:'std';
  return '<div class="frow"><label class="lbl">'+T('Werte groß')+'</label><div class="seg">'+
    [['std','Panel-Standard'],['on','immer groß'],['off','nie groß']].map(([k,l])=>
      '<button type="button" data-big="'+k+'"'+(cur===k?' class="on"':'')+'>'+T(l)+'</button>').join('')+'</div></div>';
}
function setChartStyle(v){
  // Der Zeitraum bleibt beim Stilwechsel erhalten; Muster und Spanne rechnet
  // der Server unabhaengig davon ueber 7 Tage.
  const ov=tileOv(), first=((META.statRanges||[])[0]||[])[0];
  if(!v){ delete ov.chart; delete ov.chartStyle; }
  else { if(!ov.chart) ov.chart=first; if(v==='trend') delete ov.chartStyle; else ov.chartStyle=v; }
  pruneTile(); markDirty(); renderTileEditor();
}
// Kurzname, Warnen und Grenzwerte (nur Bausteine, nicht Raum-/Kategorie-Kacheln).
// tiles.<uuid>.name | warn: on/off | limits: {lo, hi}; der Server prueft alles nach.
function warnRows(ov){
  const w=ov.warn==='on'||ov.warn==='off'?ov.warn:'', lim=ov.limits||{};
  const num=v=>typeof v==='number'?String(v).replace('.',','):'';
  return '<div class="frow"><label class="lbl">'+T('Kurzname')+'</label><input type="text" id="tName" maxlength="24" value="'+esc(ov.name||'')+'" placeholder="'+esc(T('Name aus Loxone'))+'" style="flex:1"></div>'+
    '<div class="frow"><label class="lbl">'+T('Warnen')+'</label><div class="seg">'+
    [['','nie'],['on','wenn an'],['off','wenn aus']].map(([k,l])=>'<button type="button" data-warn="'+k+'"'+(w===k?' class="on"':'')+'>'+T(l)+'</button>').join('')+
    '</div><span class="hint">'+T('Kachel rot mit Zeichen, z. B. Fenster offen')+'</span></div>'+
    '<div class="frow"><label class="lbl">'+T('Grenzwerte')+'</label>'+
    '<input type="text" inputmode="decimal" id="tLimLo" value="'+esc(num(lim.lo))+'" placeholder="'+esc(T('unter'))+'" style="width:84px">'+
    '<input type="text" inputmode="decimal" id="tLimHi" value="'+esc(num(lim.hi))+'" placeholder="'+esc(T('über'))+'" style="width:84px">'+
    '<span class="hint">'+T('Kachel gelb mit Zeichen, wenn die angezeigte Zahl darunter oder darüber liegt')+'</span></div>';
}
function bindWarnRows(host){
  const nm=$('#tName'); if(!nm) return;
  nm.oninput=()=>setTile('name', nm.value.trim());
  host.querySelectorAll('[data-warn]').forEach(b=>b.onclick=()=>{ setTile('warn', b.dataset.warn||null);
    host.querySelectorAll('[data-warn]').forEach(x=>x.classList.toggle('on',x===b)); });
  const lim=()=>{ const o={};
    [['lo','#tLimLo'],['hi','#tLimHi']].forEach(([k,sel])=>{ const e=$(sel), v=parseFloat(e.value.replace(',','.'));
      e.classList.toggle('bad', e.value.trim()!=='' && !isFinite(v)); if(e.value.trim()!=='' && isFinite(v)) o[k]=v; });
    setTile('limits', Object.keys(o).length?o:null); };
  $('#tLimLo').oninput=lim; $('#tLimHi').oninput=lim;
}
// Kachel-Designer: wird im Reiter "Kacheln" (#tileEditor) oder in der Seitenleiste
// des Raster-/Dashboard-Editors gezeigt; es gibt immer nur einen (feste Element-IDs).
let tileEdHost='#tileEditor';
// Kachel fuer den Designer: Baustein oder Raum-/Kategorie-Kachel (Uebersicht)
function tileRef(u){ return (META.controls||[]).find(x=>x.uuid===u)||(META.rooms||[]).find(x=>x.uuid===u)||(META.cats||[]).find(x=>x.uuid===u)||null; }
function renderTileEditor(hostSel){
  if(hostSel) tileEdHost=hostSel;
  document.querySelectorAll('.tileedhost').forEach(h=>{ if(!h.matches(tileEdHost)) h.innerHTML=''; });
  const host=$(tileEdHost); if(!host) return;
  if(!tileSel){ host.innerHTML=''; return; }
  const c=tileRef(tileSel);
  if(!c){ host.innerHTML=''; return; }
  const ov=((PANELS[cur].tiles||{})[tileSel])||{};
  host.innerHTML=
   '<div class="tedit"><div class="tprev" id="tprev"></div>'+
    '<div class="tctrl">'+
      colorRow('Hintergrund','bg',ov)+colorRow('Rahmen','border',ov)+
      colorRow('Icon-Farbe','iconColor',ov)+colorRow('Textfarbe','textColor',ov)+
      '<div class="frow"><label class="lbl">Schrift</label>'+
        '<select id="tfontSel">'+FONTS.map(f=>'<option value="'+esc(f.v)+'"'+(sameFont(ov.font,f.v)?' selected':'')+'>'+esc(T(f.label))+'</option>').join('')+
          '<option value="__custom"'+(customFont(ov.font)?' selected':'')+'>Eigene…</option></select>'+
        '<span class="tgl'+(ov.bold?' on':'')+'" id="tBold" title="'+esc(T('Fett'))+'">B</span>'+
        '<span class="tgl it'+(ov.italic?' on':'')+'" id="tItalic" title="'+esc(T('Kursiv'))+'">I</span></div>'+
      '<div class="frow" id="tfontCustomRow"'+(customFont(ov.font)?'':' hidden')+'>'+
        '<label class="lbl"></label><input type="text" id="tfontCustom" value="'+esc(customFont(ov.font)?ov.font:'')+'" placeholder="'+esc(T('z. B. Pacifico, cursive'))+'" style="flex:1"></div>'+
      '<div class="frow"><label class="lbl">Icon</label><div class="itabs">'+
        '<span class="itab on" data-src="builtin">'+T('Mitgeliefert')+'</span>'+
        '<span class="itab" data-src="loxone">Loxone ('+Math.max((((META.icons||{}).loxone)||[]).length,(META.icons||{}).ms||0)+')</span>'+
        (((META.icons||{}).loxlib)?'<span class="itab" data-src="loxlib">'+T('Bibliothek')+' ('+META.icons.loxlib+')</span>':'')+
        '<span class="itab dis" title="'+T('Folgt später')+'">Google · Upload</span></div></div>'+
      '<div class="ipick" id="ipick"></div>'+
      (c.stat?chartStyleRows(c,ov):'')+
      (BIG_TYPES.indexOf(c.type)>=0?bigValRows(ov):'')+
      (c.type?warnRows(ov):'')+
      '<div class="frow mt4"><button type="button" class="minibtn" id="tileReset">'+T('Zurücksetzen')+'</button></div>'+
    '</div></div>';
  bindColor('bg'); bindColor('border'); bindColor('iconColor'); bindColor('textColor');
  const fsel=$('#tfontSel'), fcustRow=$('#tfontCustomRow'), fcust=$('#tfontCustom');
  fsel.onchange=()=>{ if(fsel.value==='__custom'){ fcustRow.hidden=false; setTile('font', fcust.value.trim()); }
                      else { fcustRow.hidden=true; setTile('font', fsel.value); } };
  fcust.oninput=()=>setTile('font', fcust.value.trim());
  $('#tBold').onclick=()=>{ const ov=tileOv(); if(ov.bold)delete ov.bold; else ov.bold=true; pruneTile(); $('#tBold').classList.toggle('on'); markDirty(); drawPrev(); };
  $('#tItalic').onclick=()=>{ const ov=tileOv(); if(ov.italic)delete ov.italic; else ov.italic=true; pruneTile(); $('#tItalic').classList.toggle('on'); markDirty(); drawPrev(); };
  host.querySelectorAll('.itab[data-src]').forEach(t=>t.onclick=()=>{
    host.querySelectorAll('.itab').forEach(x=>x.classList.remove('on')); t.classList.add('on'); renderIconPick(t.dataset.src); });
  host.querySelectorAll('[data-big]').forEach(b=>b.onclick=()=>{ setTile('big', b.dataset.big==='std'?null:b.dataset.big);
    host.querySelectorAll('[data-big]').forEach(x=>x.classList.toggle('on',x===b)); });
  { const ts=$('#tChartStyle'); if(ts) ts.onchange=()=>setChartStyle(ts.value); }
  bindWarnRows(host);
  { const tr=$('#tChartRange'); if(tr) tr.onchange=()=>setTile('chart', tr.value); }
  $('#tileReset').onclick=async()=>{ if(!(await dlgAsk(T('Kachel zurücksetzen?'),T('Deine Einstellungen für diese Kachel gehen verloren.'),T('Zurücksetzen'),true))) return; if(PANELS[cur].tiles) delete PANELS[cur].tiles[tileSel]; renderTileEditor(); markDirty(); };
  renderIconPick('builtin'); drawPrev();
}
function colorRow(label,key,ov){
  const v=ov[key]||'';
  return '<div class="crow"><label class="lbl">'+label+'</label>'+
    '<input type="color" data-ck="'+key+'" value="'+(v&&v[0]==='#'?esc(v):'#888888')+'">'+
    '<span class="cval" data-cv="'+key+'">'+esc(v||'Standard')+'</span>'+
    '<button class="minibtn" data-cc="'+key+'">Standard</button></div>';
}
function bindColor(key){
  const inp=document.querySelector('[data-ck="'+key+'"]'), clr=document.querySelector('[data-cc="'+key+'"]'),
        cv=document.querySelector('[data-cv="'+key+'"]');
  if(inp) inp.oninput=()=>{ setTile(key,inp.value); if(cv)cv.textContent=inp.value; };
  if(clr) clr.onclick=()=>{ setTile(key,null); if(cv)cv.textContent='Standard'; };
}
function drawPrev(){
  const el=$('#tprev'); if(!el) return;
  const c=tileRef(tileSel)||{};
  const ov=((PANELS[cur].tiles||{})[tileSel])||{};
  const sv=[]; if(ov.bg)sv.push('background:'+ov.bg); if(ov.border)sv.push('border-color:'+ov.border);
  el.setAttribute('style', sv.join(';'));
  const nsv=[]; if(ov.textColor)nsv.push('color:'+ov.textColor); if(ov.font)nsv.push('font-family:'+ov.font);
  if(ov.bold)nsv.push('font-weight:700'); if(ov.italic)nsv.push('font-style:italic');
  const nst=nsv.length?' style="'+esc(nsv.join(';'))+'"':'';
  const col=ov.iconColor||'var(--accent)', ic=ov.icon; let ih;
  if(ic&&ic.src==='builtin') ih='<span class="pico" style="color:'+col+'">'+svg(BICONS[ic.id]||BICONS.info)+'</span>';
  else if(ic&&ic.src==='loxone') ih='<span class="pico img" style="--u:url(\'/icon?p='+encodeURIComponent(ic.p)+'\');background:'+col+'"></span>';
  else if(ic&&ic.src==='loxlib') ih='<span class="pico img" style="--u:url(\'/loxlib?n='+encodeURIComponent(ic.name)+'\');background:'+col+'"></span>';
  else if(c.iconUrl) ih='<span class="pico img" style="--u:url(\''+esc(c.iconUrl)+'\');background:'+col+'"></span>';
  else ih='<span class="pico" style="color:'+col+'">'+svg(BICONS.info)+'</span>';
  el.innerHTML=ih+'<div class="pnm"'+nst+'>'+esc(ov.name||c.name||'')+'</div>';
}
// Ziel der Symbol-Auswahl: Kachel (Standard) oder Tab ({box, get, set}).
const TILE_ICON={box:'ipick', get:()=>(((PANELS[cur].tiles||{})[tileSel])||{}).icon, set:ic=>setTileIcon(ic)};
function renderIconPick(src, tgt){
  tgt=tgt||TILE_ICON;
  const box=$('#'+tgt.box); if(!box) return; box.innerHTML='';
  const cur0=tgt.get(), cic=cur0||{};
  const clr=document.createElement('span'); clr.className='iopt clear'+(!cur0?' sel':''); clr.title='Standard-Icon'; clr.textContent='✕';
  clr.onclick=()=>{ tgt.set(null); renderIconPick(src,tgt); }; box.appendChild(clr);
  if(src==='builtin'){
    Object.keys(BICONS).forEach(id=>{
      const b=document.createElement('span'); b.className='iopt'+(cic.src==='builtin'&&cic.id===id?' sel':''); b.title=id;
      b.innerHTML=svg(BICONS[id]);
      b.onclick=()=>{ tgt.set({src:'builtin',id}); renderIconPick(src,tgt); }; box.appendChild(b);
    });
  } else if(src==='loxone'){
    // Erst die in der Struktur benutzten Icons, dann der komplette Loxone-Katalog
    // (~550, liefert der Miniserver). Suchfeld + Nachladen erst beim Sichtbarwerden.
    const f=document.createElement('input'); f.type='search';
    f.placeholder=T('Symbol suchen, z. B. Licht'); f.value=loxFilter;
    f.style.cssText='grid-column:1/-1;padding:6px 8px;border:1px solid var(--line);border-radius:4px;background:transparent;color:var(--fg);font-size:13px';
    f.oninput=()=>{ loxFilter=f.value; paintLoxone(box,tgt); };
    box.appendChild(f);
    paintLoxone(box,tgt);
    loadLoxlib(()=>{ if(document.body.contains(box)) paintLoxone(box,tgt); });
  } else if(src==='loxlib'){
    // Loxone-Bibliothek (LoxoneIcons-Plugin, ~550 SVGs): lazy laden + Suchfeld,
    // damit nicht hunderte Icons auf einmal geladen werden.
    const f=document.createElement('input'); f.type='search';
    f.placeholder=T('Symbol suchen, z. B. Licht'); f.value=loxlibFilter;
    f.style.cssText='grid-column:1/-1;padding:6px 8px;border:1px solid var(--line);border-radius:4px;background:transparent;color:var(--fg);font-size:13px';
    f.oninput=()=>{ loxlibFilter=f.value; paintLoxlib(box,tgt); };
    box.appendChild(f);
    loadLoxlib(()=>{ if(document.body.contains(box)) paintLoxlib(box,tgt); });
  }
}
// Deutsche Suchbegriffe zu den (englischen) Loxone-Icon-Namen, je Wortteil
const LOXDE={"actuator":"aktor","finger":"finger","single":"einzel","aal":"notruf","add":"hinzufügen plus","afci":"lichtbogen","air":"luft","alarm":"alarm","ale":"bier","army":"militär","arrow":"pfeil","art":"kunst","attic":"dachboden","automatic":"automatik","away":"abwesend","awning":"markise","baby":"baby kinderzimmer","badge":"ausweis","badminton":"badminton","bag":"tasche","balcony":"balkon","ball":"ball","bar":"bar","barbecue":"grill","barn":"scheune","barrel":"fass","baseball":"baseball","basketball":"basketball","bath":"bad","bathtub":"badewanne bad","battery":"batterie akku","beach":"strand","bean":"bohne","bear":"bär","bed":"bett schlafzimmer","beer":"bier","bell":"klingel glocke","bench":"bank","big":"groß","bin":"mülleimer","binders":"ordner","birthday":"geburtstag","blinds":"jalousie raffstore rollo beschattung","block":"block","blocks":"bausteine","bluetooth":"bluetooth","bottle":"flasche","bowling":"bowling","box":"box","brightness":"helligkeit","bubble":"blase","bucket":"eimer","burger":"burger","burner":"brenner","bus":"bus","button":"taster knopf","cabinet":"schrank","cactus":"kaktus","cake":"kuchen","camera":"kamera","camper":"wohnmobil","cancel":"abbrechen","car":"auto","carrier":"träger","cat":"katze","cc":"überwachung","ceiling":"decke","cellar":"keller","celsius":"celsius","center":"zentrum","central":"zentral","chair":"stuhl","chairs":"stühle","chandeliers":"kronleuchter","charge":"laden","chat":"chat","check":"haken","cheers":"prost","chef":"koch küche","chip":"chip","christmas":"weihnachten","circle":"kreis","circulation":"umwälzung","cleaner":"reiniger","clip":"klammer","clock":"uhr","close":"zu schließen","closed":"geschlossen zu","cloth":"tuch","clothes":"kleidung","cloud":"wolke","cock":"hahn","cocktail":"cocktail","coconut":"kokos","code":"code","coffee":"kaffee","cog":"zahnrad einstellungen","cold":"kalt","computer":"computer pc","conditioner":"klima","control":"steuerung","controller":"spielkonsole","cooker":"herd","cover":"abdeckung","crate":"kiste","cross":"kreuz","cup":"tasse","curtain":"vorhang","cycling":"fahrrad","day":"tag","decrease":"verringern","deep":"tief","delete":"löschen","diamond":"diamant","disable":"deaktivieren","dog":"hund","dome":"kuppel","door":"tür","double":"doppel","down":"ab runter","drawer":"schublade","dress":"kleid","driller":"bohrmaschine","drop":"tropfen","drops":"tropfen","dryer":"trockner","dumbbell":"hantel fitness","eco":"eco spar","eject":"auswerfen","electric":"elektrisch","electricity":"strom elektrisch","elevator":"aufzug","email":"email","emergency":"notfall","empty":"leer","energy":"energie","enter":"eingang","equalizer":"equalizer","espresso":"espresso kaffee","exit":"ausgang","extend":"ausfahren","extended":"ausgefahren","extinguisher":"feuerlöscher","fahrenheit":"fahrenheit","fan":"lüfter ventilator lüftung","fast":"schnell","faucet":"wasserhahn","favorite":"favorit","fire":"feuer brand","fireplace":"kamin","fitness":"fitness","flame":"flamme","flash":"blitz","flood":"überschwemmung wasser","florida":"sonne","flower":"blume","folded":"gefaltet","folding":"falt","food":"essen","football":"fußball","forest":"wald","fork":"gabel","forklift":"stapler","forward":"vor","french":"flügel","front":"vorne","frost":"frost","frying":"pfanne","full":"voll","game":"spiel","gameboy":"spiel","garage":"garage","gardening":"garten","gas":"gas","gate":"tor","gauge":"anzeige","glass":"glas","globe":"welt","goldfish":"fisch aquarium","graph":"diagramm","grid":"netz","grill":"grill","group":"gruppe","hair":"haar föhn","half":"halb","hallway":"flur gang diele","hand":"hand","hang":"hängen","hanger":"kleiderbügel","hanging":"hängend","hat":"hut","heat":"wärme heizung","heater":"heizung heizlüfter","high":"hoch","home":"zuhause haus","honeycomb":"wabe","hood":"dunstabzug","hose":"schlauch","hot":"heiß","hourglass":"sanduhr","house":"haus","humidity":"luftfeuchte feuchtigkeit","hurricane":"sturm","imac":"computer","increase":"erhöhen","information":"info","iron":"bügeleisen","jar":"glas","juice":"saft","key":"schlüssel","keys":"schlüssel","kitchen":"küche","knife":"messer küche","lamp":"lampe licht","laptop":"laptop","lava":"lavalampe","left":"links","letter":"brief","level":"stufe","lightbulb":"glühbirne licht lampe","lights":"licht beleuchtung","line":"leitung","location":"ort standort","lock":"schloss verriegelt","lockers":"spind","login":"anmelden","low":"niedrig","luggage":"koffer","machine":"maschine","mailbox":"briefkasten post","martial":"kampfsport","max":"max","medium":"mittel","meeting":"besprechung","megaphone":"megafon","meter":"zähler","min":"min","mixing":"mischen","mode":"modus","modem":"modem router","monitor":"monitor","moonrise":"mond","moonset":"mond","motion":"bewegung","motorbike":"motorrad","mug":"tasse","music":"musik","mute":"stumm","navigation":"navigation","negative":"minus","next":"weiter","night":"nacht","no":"kein","none":"keine","note":"notiz","notebook":"notizbuch","off":"aus","office":"büro","ok":"ok","on":"ein an","onnoff":"ein aus","open":"offen auf öffnen","opened":"offen geöffnet","outlet":"steckdose","oven":"ofen backofen","panel":"panel","park":"park","party":"party","pause":"pause","person":"person","pet":"haustier","phone":"telefon","photocopy":"kopierer","pick":"hacke","pie":"kuchen diagramm","pin":"pin","pingpong":"tischtennis","plant":"pflanze","play":"play abspielen","playlist":"playlist","plug":"stecker steckdose","pole":"mast","pool":"pool schwimmbad","porch":"veranda","positive":"plus","power":"strom leistung","presence":"anwesenheit präsenz","present":"geschenk","presentation":"präsentation","press":"drücken","previous":"zurück","print":"drucker","problem":"problem fehler","projector":"beamer projektor","pump":"pumpe","radiator":"heizkörper heizung","rank":"rang","reception":"empfang","recharge":"aufladen","record":"aufnahme","refresh":"aktualisieren","refrigerator":"kühlschrank","remote":"fernbedienung","remove":"entfernen","report":"bericht","reset":"reset","restore":"wiederherstellen","retract":"einfahren","retracted":"eingefahren","rewind":"zurückspulen","right":"rechts","robe":"bademantel","rock":"fels","room":"raum zimmer","round":"rund","sauna":"sauna","saw":"säge","screen":"bildschirm leinwand","screwdriver":"schraubendreher","seat":"sitz","server":"server","serving":"servieren","setting":"einstellung","settings":"einstellungen","shading":"beschattung","shield":"schutz sicherheit","shirt":"hemd","shoe":"schuh","shower":"dusche bad","sign":"schild","signal":"signal","singing":"singen","sink":"spüle waschbecken","skylight":"dachfenster","sleep":"schlafen","snooze":"schlummern","snowflake":"schnee frost","soccer":"fußball","sofa":"sofa couch wohnzimmer","solar":"solar photovoltaik pv","sound":"ton","spa":"wellness","sparkling":"sekt","speakers":"lautsprecher","speech":"sprache","spray":"spray","sprinkler":"rasensprenger bewässerung","staircase":"treppe","stairwell":"treppenhaus","stand":"ständer","star":"stern favorit","state":"zustand","stop":"stopp","storage":"speicher lager","store":"laden","storm":"sturm","stove":"herd","substract":"minus","subtract":"minus","suit":"anzug","sun":"sonne","sunrise":"sonnenaufgang","sunset":"sonnenuntergang","switch":"schalter","swtich":"schalter","table":"tisch","tank":"tank","tap":"wasserhahn","tapping":"tippen","teddy":"teddy kinder","television":"fernseher","temperature":"temperatur","text":"text","thermometer":"thermometer temperatur","thunderstorm":"gewitter","tickmark":"haken","time":"zeit","timeout":"zeitlimit","timer":"timer","tissue":"taschentuch","toggle":"umschalten","toilet":"toilette wc","toolbox":"werkzeugkasten","tools":"werkzeug","top":"oben","towel":"handtuch","tower":"turm","toy":"spielzeug","trailer":"anhänger","transfer":"übertragen","transmission":"übertragung","tree":"baum","triangle":"dreieck","trigger":"auslöser","tripod":"stativ","trolley":"wagen","truck":"lkw","turbine":"windrad","turntable":"plattenspieler","tv":"fernseher tv","umbrella":"schirm regen","undershirt":"unterhemd","unknown":"unbekannt","up":"auf hoch","user":"benutzer","vacuum":"staubsauger","valve":"ventil","vapor":"dampf","very":"sehr","vespa":"roller","video":"video","vocal":"gesang","volleyball":"volleyball","volume":"lautstärke","walk":"gehen","wall":"wand","warning":"warnung","washing":"wasch waschmaschine","water":"wasser","weather":"wetter","whiskey":"whisky","wifi":"wlan","wind":"wind","windbag":"windsack","window":"fenster","wine":"wein","wood":"holz","wrench":"schraubenschlüssel"};
function loxWords(p){ const n=p.replace(/^.*\//,'').replace(/\.(svg|png)$/,'').toLowerCase();
  return n+' '+n.split(/[-_ ]/).map(t=>LOXDE[t]||'').join(' '); }
let LOXLIB=null, LOXMS=[], loxlibFilter='', loxFilter='';
function loadLoxlib(cb){
  if(LOXLIB!==null){ cb(); return; }
  fetch('/api/loxicons').then(r=>r.json()).then(j=>{ LOXLIB=(j&&j.icons)||[]; LOXMS=(j&&j.ms)||[]; cb(); }).catch(()=>{ LOXLIB=[]; cb(); });
}
// Icons erst laden, wenn sie in den sichtbaren Bereich kommen (schont den Miniserver)
const loxIO=('IntersectionObserver' in window)?new IntersectionObserver(es=>es.forEach(e=>{
  if(!e.isIntersecting) return; const n=e.target; n.style.setProperty('--u',n.dataset.u); loxIO.unobserve(n); }),{rootMargin:'120px'}):null;
function paintLoxone(box,tgt){
  box.querySelectorAll('.iopt:not(.clear),.lxnote').forEach(n=>n.remove());
  const cic=tgt.get()||{};
  const used=(META.icons||{}).loxone||[], seen=new Set(used);
  const all=used.concat(LOXMS.filter(p=>!seen.has(p)));
  const q=(loxFilter||'').trim().toLowerCase();
  const list=q?all.filter(p=>q.split(/\s+/).every(w=>loxWords(p).indexOf(w)>=0)):all;
  list.forEach(p=>{
    const b=document.createElement('span'); b.className='iopt'+(cic.src==='loxone'&&cic.p===p?' sel':'');
    b.title=p.replace(/^.*\//,'').replace(/\.(svg|png)$/,'');
    const u='url(\'/icon?p='+encodeURIComponent(p)+'\')';
    const i=document.createElement('span'); i.className='loxi'; i.dataset.u=u;
    if(loxIO) loxIO.observe(i); else i.style.setProperty('--u',u);
    b.appendChild(i);
    b.onclick=()=>{ tgt.set({src:'loxone',p}); paintLoxone(box,tgt); }; box.appendChild(b);
  });
  if(!list.length) box.insertAdjacentHTML('beforeend',leerHtml(T('Keine Treffer.'),'',true,'lxnote'));
}
function paintLoxlib(box,tgt){
  tgt=tgt||TILE_ICON;
  box.querySelectorAll('.iopt:not(.clear),.lxnote').forEach(n=>n.remove());
  const cic=tgt.get()||{};
  const q=(loxlibFilter||'').trim().toLowerCase();
  const all=LOXLIB||[];
  const list=q?all.filter(n=>q.split(/\s+/).every(w=>loxWords(n).indexOf(w)>=0)):all;
  list.slice(0,300).forEach(n=>{
    const b=document.createElement('span'); b.className='iopt'+(cic.src==='loxlib'&&cic.name===n?' sel':''); b.title=n;
    b.innerHTML='<span class="loxi" style="--u:url(\'/loxlib?n='+encodeURIComponent(n)+'\')"></span>';
    b.onclick=()=>{ tgt.set({src:'loxlib',name:n}); paintLoxlib(box,tgt); }; box.appendChild(b);
  });
  const note=t=>box.insertAdjacentHTML('beforeend',leerHtml(esc(t),'',true,'lxnote'));
  if(!all.length) note(T('Keine Loxone-Symbole gefunden. Ist das Plugin „LoxoneIcons“ installiert?'));
  else if(list.length>300) note(T('{n} weitere Treffer. Grenze die Suche ein.').replace('{n}',list.length-300));
  else if(!list.length) note(T('Keine Treffer.'));
}

