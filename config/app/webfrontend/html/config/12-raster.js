// ---- Dashboard-Editor (je Panel-Profil) ----
// Raster 6x3 (Split, z.B. Shelly X2i) bzw. 3x3 (4"-Panel). Widgets aus der
// Leiste ins Raster ziehen, verschieben, an der Ecke vergroessern; nur die
// erlaubten Groessen rasten ein. Alles per Pointer-Events -> auch am Tablet.
const SV_W={
  clock:{label:'Uhr & Datum', sizes:[[1,1],[2,1],[3,1],[2,2]], def:[2,1]},
  weather:{label:'Wetter', sizes:[[3,1],[3,2]], def:[3,1]},
  calendar:{label:'Kalender', sizes:[[3,1],[3,2],[3,3]], def:[3,2]},
  intercom:{label:'Türstation', sizes:[[2,2],[3,2],[3,3]], def:[3,2]},
  tile:{label:'Loxone-Kachel', sizes:[[1,1],[2,1]], def:[1,1]},
  wxdetail:{label:'Wetter-Details', sizes:[[3,1],[3,2]], def:[3,2]},
  energy:{label:'Energiefluss', sizes:[[2,2],[3,2],[3,3]], def:[3,3]},
  chart:{label:'Verlauf', sizes:[[2,1],[3,1],[2,2],[3,2]], def:[3,1]},
  player:{label:'Audio', sizes:[[1,1],[2,2],[3,2],[3,3]], def:[3,2]},
  camera:{label:'Kamera', sizes:[[1,1],[2,1],[2,2],[3,2],[3,3]], def:[3,2]},
  status:{label:'Status (Ampel)', sizes:[[1,1],[2,1],[2,2],[3,1],[3,2]], def:[1,1]},
  quick:{label:'Schnellstart', sizes:[[1,1],[1,2],[1,3],[2,1],[2,2],[2,3]], def:[1,2]}
};
// Widgets mit Bausteinwahl: Typ -> Kandidaten (fuer Auswahl und Vorbelegung)
const SV_PICK={
  energy:()=>(META.controls||[]).filter(c=>c.type==='EFM'||c.type==='EnergyManager2'),
  chart:()=>statControls(),
  player:()=>(META.controls||[]).filter(c=>c.type==='AudioZone'||c.type==='AudioZoneV2')
};
const SV_EXITS=[['x','✕-Knopf oben rechts'],['up','Nach oben','↑'],['down','Nach unten','↓'],
  ['left','Nach links','←'],['right','Nach rechts','→']];
function svCfg(p){ if(!p.saver||typeof p.saver!=='object') p.saver={items:[],exit:[]};
  p.saver.items=p.saver.items||[]; p.saver.exit=p.saver.exit||[]; return p.saver; }
// ---- Raster 2x2 / 3x3 (Tabs und Dashboard) ----
// Erlaubte Groessen im 2x2-Raster (Spiegel von GRID_SIZES[2] im Server).
const SIZES2={clock:[[1,1],[2,1],[2,2]],weather:[[2,1],[2,2]],calendar:[[2,1],[2,2]],intercom:[[2,1],[2,2]],
  tile:[[1,1],[2,1],[2,2]],room:[[1,1],[2,1],[2,2]],cat:[[1,1],[2,1],[2,2]],wxdetail:[[2,1],[2,2]],energy:[[1,1],[2,1],[2,2]],chart:[[1,1],[2,1],[2,2]],player:[[1,1],[2,1],[2,2]],camera:[[1,1],[2,1],[2,2]],status:[[1,1],[2,1],[2,2]],quick:[[1,1],[1,2]]};
// Dashboard mit zwei Panels: Kamera auch ueber beide Flaechen (Spiegel von SAVER_WIDE_SIZES)
// Zwei Panels: Kamera/Intercom ueber beide Panels - im Dashboard und in allen Tabs gleich
const DASH_WIDE={3:{camera:[[6,3]],intercom:[[6,3]]},2:{camera:[[4,2]],intercom:[[4,2]]}};
function gridSizes(type,g,tab){
  const base=gridSizesBase(type,g,tab), p=PANELS[cur];
  if(p && tbDashPages(p)===2 && (DASH_WIDE[g]||{})[type]) return base.concat(DASH_WIDE[g][type]);
  return base; }
function gridSizesBase(type,g,tab){ if(g===2) return SIZES2[type]||[[1,1]];
  if(type==='tile'||type==='room'||type==='cat') return tab?[[1,1],[2,1],[2,2]]:SV_W.tile.sizes; return (SV_W[type]||{}).sizes||[[1,1]]; }
// Neue Widgets kommen in ihrer KLEINSTEN Groesse ins Raster (passt so auch neben
// andere, z.B. Kalender 3x1 neben Energiefluss); groesser ziehen geht danach rechts.
function gridMin(type,g,tab){ const sz=gridSizes(type,g,tab).filter(([w,h])=>w<=g*2&&h<=g);
  return (sz.length?sz:gridSizes(type,g,tab)).slice().sort((a,b)=>(a[0]*a[1])-(b[0]*b[1])||(b[0]-a[0]))[0]; }
function gridCell(g){ return g===2?108:72; }   // Editor: gleiche Seitenbreite fuer 2x2 und 3x3
// Belegung an ein anderes Raster anpassen: der Reihe nach einsortieren, Groesse
// behalten wenn erlaubt, sonst die naechstpassende; was nicht passt, faellt weg.
function gridReflow(items, cols, maxRows, pageRows, sizesOf){
  const out=[], free=(x,y,w,h)=> x+w<=cols && y+h<=maxRows && Math.floor(y/pageRows)===Math.floor((y+h-1)/pageRows) &&
    !out.some(o=>x<o.x+o.w&&o.x<x+w&&y<o.y+o.h&&o.y<y+h);
  items.slice().sort((a,b)=>a.y-b.y||a.x-b.x).forEach(it=>{ const sz=sizesOf(it.type); if(!sz||!sz.length) return;
    // gleiche Groesse, sonst die groesste, die in die alte passt, sonst die kleinste
    const fit=sz.filter(([w,h])=>w<=it.w&&h<=it.h).sort((a,b)=>b[0]*b[1]-a[0]*a[1]);
    const pref=sz.find(([w,h])=>w===it.w&&h===it.h)||fit[0]||sz[0];
    for(let pos=0; pos<cols*maxRows; pos++){ const x=pos%cols, y=Math.floor(pos/cols);
      if(free(x,y,pref[0],pref[1])){ out.push(Object.assign({},it,{x,y,w:pref[0],h:pref[1]})); return; } } });
  return out;
}
function svGrid(p){ const g=p.saver&&p.saver.grid; return g===2||g===3?g:pGrid(p); }
function svName(uuid){ const c=(META.controls||[]).find(x=>x.uuid===uuid); return c?c.name:''; }
// ---- Tabs: Leiste (max. 4) + Raster-Editor je Tab ----
// Oben die Tab-Leiste (antippen = Tab waehlen), darunter die Eigenschaften des
// gewaehlten Tabs (Typ, Name, Symbol, Raster, Position) und das Raster. Seiten
// liegen im Editor nebeneinander. Vorbefuellte Tabs (Raum/Kategorie/Zentral/
// Favoriten) holt der Server (/api/tablayout): gespeicherte Eintraege + noch
// nicht platzierte Bausteine aus Loxone. Entfernte Bausteine merkt sich
// layouts[tab].removed, damit sie nicht wieder automatisch erscheinen.
// Hinweis: POST /api/tablayout ist nur lesend (Server rechnet die wirksame Belegung fuer
// das mitgeschickte, evtl. ungespeicherte Profil; es wird nichts gespeichert). Es ist ein
// POST, weil das ganze Profil im Body mitgeht.
const TB_TYPES=[['free','Frei'],['room','Raum'],['cat','Kategorie'],['zentral','Zentral'],
  ['raeume','Übersicht Räume'],['kategorien','Übersicht Kategorien']];
// Standard-Symbole wie am Panel (panel.html TABS)
const TB_ICONS={favoriten:'<path d="m12 3 2.9 5.9 6.1.9-4.5 4.4 1 6.1L12 17.8 6.5 20.3l1-6.1L3 9.8l6.1-.9z"/>',
  zentral:'<path d="M3 11 12 4l9 7"/><path d="M5 10v9a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-9"/>',
  raeume:'<rect x="4" y="4" width="16" height="16" rx="2"/><path d="M14 4v16"/>',
  kategorien:'<path d="m12 3 8 4.5v9L12 21l-8-4.5v-9z"/>',
  free:'<rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/><rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/>'};
let tbTab=null, tbSel=-1, tbEff={}, tbDrag=null, tbIconOpen=false;
// Dashboard im selben Editor: Pseudo-Tab DK. Gespeichert bleibt es wie bisher in
// p.saver (x ueber beide Flaechen, y innerhalb der Flaeche); im Editor liegt es
// wie ein Tab mit festen Seiten (1 Panel = 1 Seite, 2 Panels = 2 Seiten nebeneinander).
const DK='__dash';
let tbLoadErr={};
function tbReset(){ tbEff={}; tbHist={}; tbLast={}; tbSel=-1; tbLoadErr={};
  const sn=$('#snack'); if(sn&&sn.classList.contains('hasundo')) sn.classList.remove('show'); }   // Rueckgaengig gilt nicht ueber Panelwechsel
function tbDashPages(p){ return ((p.ui||{}).split===false)?1:2; }
function tbTabF(){ return tbTab!==DK; }       // Groessen wie in Tabs (Kachel auch 2x2) oder wie im Dashboard
function tbDashLoad(p, list){ const cols=tbDashPages(p)*svGrid(p);
  return (list||((p.saver||{}).items)||[]).filter(it=>it.x+it.w<=cols).map(it=>Object.assign({},it)); }
function tbStore(p,k){ const items=(tbEff[k]||[]).map(it=>{ const o=Object.assign({},it); delete o.auto; return o; });
  if(k===DK){ const g=svGrid(p), sv=svCfg(p);
    // Widgets der zweiten Flaeche bei 1-Panel-Profil behalten (werden nur nicht angezeigt)
    const hidden=(sv.items||[]).filter(it=>it.x+it.w>tbDashPages(p)*g);
    sv.items=items.concat(hidden); sv.grid=g;
    if(!sv.items.length && !sv.exit.length && !(sv.bar||[]).length) delete p.saver; return; }
  const lay=tbLay(p,k); lay.grid=tbGrid(p,k); lay.items=items; }
function tbType(k){ k=String(k||''); if(k==='favoriten'||k.indexOf('free:')===0) return 'free';
  if(k.indexOf('room:')===0) return 'room'; if(k.indexOf('cat:')===0) return 'cat';
  const b=k.split(':')[0]; return ['raeume','kategorien','zentral'].indexOf(b)>=0 ? b : k; }
// Neuer Schluessel fuer Uebersicht/Zentral: erster ohne Zusatz, weitere mit eigener Kennung
function tbMultiKey(p,base){ if(p.tabs.indexOf(base)<0) return base;
  let id; do{ id=base+':'+Math.random().toString(36).slice(2,8); }while(p.tabs.indexOf(id)>=0); return id; }
function tbIsLayout(k){ if(k===DK) return true; return ['free','room','cat','zentral','raeume','kategorien'].indexOf(tbType(k))>=0; }
// Uebersicht: Raum- bzw. Kategorie-Kacheln; Auswahl je Tab (layouts[tab].pick, leer = alle)
function tbFolder(k){ const t=tbType(k); return t==='raeume'?'room':(t==='kategorien'?'cat':null); }
function tbFolderList(kind){ return kind==='room'?(META.rooms||[]):(META.cats||[]); }
function tbFolderName(kind,id){ const o=tbFolderList(kind).find(x=>x.uuid===id); return o?o.name:''; }
function tbSelKey(kind){ return kind==='room'?'rooms':'cats'; }
function tbSelected(p,k){ const kind=tbFolder(k), lay=(p.layouts||{})[k]||{};
  // eigene Auswahl des Tabs; der erste Tab uebernimmt eine fruehere Panel-Auswahl (p.rooms/p.cats)
  const a=(lay.pick&&lay.pick.length)?lay.pick:((k==='raeume'||k==='kategorien')?(p[tbSelKey(kind)]||[]):[]);
  return a.length?a:tbFolderList(kind).map(x=>x.uuid); }
function tbSetSelected(p,k,ids){ const kind=tbFolder(k), all=tbFolderList(kind).map(x=>x.uuid), lay=tbLay(p,k);
  const every=ids.length>=all.length && all.every(u=>ids.indexOf(u)>=0);
  if(every) delete lay.pick; else lay.pick=ids;
  if(k==='raeume'||k==='kategorien') p[tbSelKey(kind)]=[];   // alte Panel-Auswahl ist jetzt die des Tabs
  markDirty(); }
// Editor-Position einer Seite: 1 Panel = Seiten untereinander, 2 Panels = je
// zwei nebeneinander (links/rechts), das naechste Paar darunter - wie am Panel.
function tbPlace(p,it,g){
  if(tbTab===DK){ const col=x=>x<g?x+1:x+2;
    return {c:col(it.x)+' / '+(col(it.x+it.w-1)+1), r:(it.y+2)+' / span '+it.h}; }
  const pg=Math.floor(it.y/g), c=tbCR(p,pg,it.x,it.y%g,g);
  if(it.x+it.w>g){ const e=tbCR(p,pg+1,it.x+it.w-1-g,it.y%g,g); return {c:c.c+' / '+(e.c+1), r:c.r+' / span '+it.h}; }   // ueber beide Panels
  return {c:c.c+' / span '+it.w, r:c.r+' / span '+it.h}; }
function tbCR(p,pg,x,yin,g){ const two=!((p.ui||{}).split===false), side=two?pg%2:0, band=two?Math.floor(pg/2):pg;
  return {c:side*(g+1)+x+1, r:band*(g+1)+yin+2, lr:band*(g+1)+1}; }
function tbNewId(p){ let id; do{ id='free:'+Math.random().toString(36).slice(2,8); }while((p.tabs||[]).indexOf(id)>=0); return id; }
function tbLabel(p,k){ if(k===DK) return T('Dashboard'); const l=((p.layouts||{})[k]||{}).label; if(l) return l;
  const bt={raeume:'Räume',kategorien:'Kategorien',zentral:'Zentral'}[tbType(k)]; if(bt) return T(bt);
  const m=(META.tabs||[]).find(t=>t.tab===k); return m?m.label:T('Freier Tab'); }
function pGrid(p){ return ((p.ui||{}).grid===2)?2:3; }       // Standardraster des Panels
function tbGrid(p,k){ if(k===DK) return svGrid(p); const g=((p.layouts||{})[k]||{}).grid; return g===2||g===3?g:pGrid(p); }
function tbLay(p,k){ if(k===DK) return {}; p.layouts=p.layouts||{}; return p.layouts[k]||(p.layouts[k]={items:[]}); }
function tbRows(items,g){ if(tbTab===DK&&PANELS[cur]) return svGrid(PANELS[cur]);
  const used=Math.max(0,...items.map(it=>it.x+it.w>g?it.y+g+it.h:it.y+it.h)); return (Math.ceil(used/g)+1)*g; }
// Zellen eines Tab-Eintrags; breite Widgets ragen von der linken (geraden) Seite in die rechte Seite
function tbCellSet(x,y,w,h,g){ const s=new Set(); for(let cx=x;cx<x+w;cx++) for(let cy=y;cy<y+h;cy++) s.add(cx<g?cx+','+cy:(cx-g)+','+(cy+g)); return s; }
function tbTwo(){ const p=PANELS[cur]; return !!p && tbDashPages(p)===2; }
function tbFree(items,x,y,w,h,skip,rows,g){
  if(tbTab===DK&&PANELS[cur]){ const p=PANELS[cur], gg=svGrid(p), cols=tbDashPages(p)*gg;   // Dashboard: eine breite Flaeche
    if(x<0||y<0||x+w>cols||y+h>gg) return false;
    return !items.some((it,i)=>i!==skip && x<it.x+it.w && it.x<x+w && y<it.y+it.h && it.y<y+h); }
  const maxX=(tbTwo() && Math.floor(y/g)%2===0) ? 2*g : g;            // zwei Panels: ueber beide Seiten
  if(x<0||y<0||x+w>maxX||y+h>rows) return false;
  if(Math.floor(y/g)!==Math.floor((y+h-1)/g)) return false;          // nicht ueber eine Seitengrenze
  const mine=tbCellSet(x,y,w,h,g);
  return !items.some((it,i)=>{ if(i===skip) return false; for(const k of tbCellSet(it.x,it.y,it.w,it.h,g)) if(mine.has(k)) return true; return false; });
}
// Symbol eines Tabs fuer die Config: eigenes Symbol > Loxone (Raum/Kategorie) > Standard
function tbIconHtml(p,k){
  const ic=(p.tabIcons||{})[k];
  if(ic&&ic.src==='builtin') return svg(BICONS[ic.id]||BICONS.info);
  if(ic&&ic.src==='loxone') return '<span class="loxi" style="--u:url(\'/icon?p='+encodeURIComponent(ic.p)+'\')"></span>';
  if(ic&&ic.src==='loxlib') return '<span class="loxi" style="--u:url(\'/loxlib?n='+encodeURIComponent(ic.name)+'\')"></span>';
  const m=(META.tabs||[]).find(t=>t.tab===k);
  if(m&&m.iconUrl) return '<span class="loxi" style="--u:url(\''+esc(m.iconUrl)+'\')"></span>';
  return svg(TB_ICONS[k]||TB_ICONS[tbType(k)]||TB_ICONS.free);
}
async function tbLoad(p,k){
  try{
    const r=await fetch('/api/tablayout',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({panel:cur,tab:k,profile:p})});
    const j=await r.json(); if(!r.ok||!j||!Array.isArray(j.items)) throw 0; tbEff[k]=j.items;
  }catch(e){ const own=((p.layouts||{})[k]||{}).items;
    // vorbefuellter Tab ohne eigene Belegung: nicht leer bearbeiten lassen (wuerde die Vorbefuellung ersetzen)
    if(!own&&(tbType(k)!=='free'||k==='favoriten')) tbLoadErr[k]=true;
    else { tbEff[k]=(own||[]).map(it=>Object.assign({},it));
      snack(T('Die Belegung aus Loxone konnte nicht geladen werden. Angezeigt wird der gespeicherte Stand.'),null,5000); } }
  if(PANELS[cur]===p && tbTab===k) renderTabEditor();
}
function tbCommit(p,merge){ const k=tbTab, now=JSON.stringify(tbEff[k]||[]), t=Date.now();
  const join=merge&&tbCommit.mk===k&&t-tbCommit.mt<700&&(tbHist[k]||[]).length;     // schnelle Pfeil-Schritte = ein Schritt
  if(!join && tbLast[k]!==undefined && tbLast[k]!==now){ (tbHist[k]=tbHist[k]||[]).push(tbLast[k]); if(tbHist[k].length>40) tbHist[k].shift(); }
  tbCommit.mk=merge?k:null; tbCommit.mt=t;
  tbLast[k]=now;
  tbStore(p,k);                                               // Raster mit der Belegung festhalten
  markDirty(); }
function renderHidden(p){
  const card=$('#hidCard'), box=$('#hidList'); if(!card||!box) return;
  const hid=p.hide||[]; card.hidden=!hid.length;
  box.innerHTML=hid.map(u=>'<span class="chip rmchip">'+esc(svName(u)||u)+rmBtn('data-unhide="'+esc(u)+'"',svName(u)||u,false,T('{n} wieder einblenden'))+'</span>').join('');
  box.querySelectorAll('[data-unhide]').forEach(n=>n.onclick=()=>{ p.hide=(p.hide||[]).filter(x=>x!==n.dataset.unhide);
    if(!p.hide.length) delete p.hide; markDirty(); delete tbEff[tbTab]; renderTabList(p); });
}
const DASH_ICO='<rect x="3" y="3" width="7.5" height="9" rx="1.5"/><rect x="13.5" y="3" width="7.5" height="5" rx="1.5"/><rect x="13.5" y="11" width="7.5" height="10" rx="1.5"/><rect x="3" y="15" width="7.5" height="6" rx="1.5"/>';
function renderTabList(p){
  const box=$('#tbStrip'); if(!box) return;
  renderHidden(p);
  p.tabs=Array.isArray(p.tabs)?p.tabs:[];
  if(!tbTab || (tbTab!==DK && p.tabs.indexOf(tbTab)<0)){ tbTab=p.tabs[0]||DK; tbSel=-1; tbIconOpen=false; }
  const nT=p.tabs.length;
  const chip=(k,i)=>'<button type="button" class="tbchip'+(k===tbTab?' on':'')+(k===tbTab&&nT>1?' srt':'')+'" data-tb="'+i+'" aria-labelledby="tbChT'+i+'">'+
      '<span class="tbico" aria-hidden="true">'+tbIconHtml(p,k)+'</span><span class="tbtx" id="tbChT'+i+'"><b>'+esc(tbLabel(p,k))+'</b>'+
      '<small>'+(i===0?'★ '+T('Tab 1 · Start'):T('Tab')+' '+(i+1))+'</small></span>'+
      (k===tbTab&&nT>1?sortBtns(nT-1-i,nT,tbLabel(p,k),'data-tmv',{axis:'x',span:true}):'')+
      (k===tbTab&&p.tabs.length>1?rmBtn('data-tbdel="'+i+'"',tbLabel(p,k),true,'','',true):'')+'</button>';
  box.innerHTML='<button type="button" class="tbchip dash'+(tbTab===DK?' on':'')+'" data-dash="1">'+
      '<span class="tbico">'+svg(DASH_ICO)+'</span><span class="tbtx"><b>'+T('Dashboard')+'</b><small>'+T('fest links')+'</small></span></button>'+
    '<span class="tbsep"></span>'+
    '<button type="button" class="tbchip add" id="tbAdd"'+(p.tabs.length>=4?' disabled title="'+esc(T('Höchstens 4 Tabs. Erst einen entfernen.'))+'"':'')+'><span class="tbtx"><b>+ '+T('Tab hinzufügen')+'</b><small class="sbcnt">'+p.tabs.length+'/4</small></span></button>'+
    '<span class="tbspacer"></span>'+
    p.tabs.map(chip).reverse().join('');
  box.querySelector('[data-dash]').onclick=()=>{ tbTab=DK; tbSel=-1; tbIconOpen=false; renderTabList(p); };
  box.querySelectorAll('[data-tbdel]').forEach(x=>x.onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); e.stopPropagation(); x.click(); } });
  box.querySelectorAll('[data-tb]').forEach(b=>{
    b.onclick=ev=>{ const i=+b.dataset.tb;
      if(ev.target.closest('[data-tbdel]')){ const k=p.tabs[i];
        undoable(p, T('Tab „{n}“ entfernt. Wirksam nach dem Speichern.').replace('{n}',tbLabel(p,k)), ()=>{
          p.tabs.splice(i,1); if(p.layouts) delete p.layouts[k]; if(p.tabIcons) delete p.tabIcons[k]; delete tbEff[k]; delete tbHist[k]; delete tbLast[k]; delete tbLoadErr[k];
          tbTab=p.tabs[Math.max(0,i-1)]||DK; tbSel=-1; markDirty(); renderTabList(p); }); return; }
      tbTab=p.tabs[i]; tbSel=-1; tbIconOpen=false; renderTabList(p); };
  });
  // Reihenfolge: gemeinsames Sortieren am gewaehlten Tab (‹ › bzw. Ziehen daran); sichtbar rechts nach links = Daten 0..n-1
  sortBind({root:()=>$('#tbStrip'), item:'[data-tb]', btn:'[data-tmv]', axis:'x', name:v=>tbLabel(p,p.tabs[nT-1-v]),
    move:(a,b)=>{ const [k]=p.tabs.splice(nT-1-a,1); p.tabs.splice(nT-1-b,0,k); markDirty(); renderTabList(p); }});
  const add=$('#tbAdd'); if(add) add.onclick=()=>{ const k=tbNewId(p); p.tabs.push(k); tbTab=k; tbSel=-1; markDirty(); renderTabList(p); };
  renderTabProps(p); renderTabEditor();
}
// Status-Bausteine fuer Status-Ampel (Widget) und Dashboard-Statusleiste:
// Seite zeigt nur die Gewaehlten (eine Liste, Reihenfolge per Pfeil), Hinzufuegen ueber ctlPick.
const ST_PRI=['WindowMonitor','CentralAlarm','Alarm','SmokeAlarm','MailBox','TextState','InfoOnlyDigital','PresenceDetector','AalEmergency','Intercom'];
const ST_TL={WindowMonitor:'Fensterüberwachung',CentralAlarm:'Zentral-Alarm',Alarm:'Alarmanlage',SmokeAlarm:'Rauch-/Wassermelder',MailBox:'Briefkasten',
  TextState:'Statusbaustein',InfoOnlyDigital:'Digitaler Status',PresenceDetector:'Präsenz',AalEmergency:'Notruf',Intercom:'Türklingel'};
// Typ-Chips im Auswahldialog (Schluessel, Bezeichnung)
const ST_CHIP={WindowMonitor:['win','Fenster'],CentralAlarm:['alarm','Alarm'],Alarm:['alarm','Alarm'],SmokeAlarm:['smoke','Rauch / Wasser'],
  MailBox:['mail','Briefkasten'],TextState:['state','Status'],InfoOnlyDigital:['state','Status'],PresenceDetector:['pres','Präsenz'],
  AalEmergency:['sos','Notruf'],Intercom:['bell','Türklingel']};
const ST_CHIPS=['win','alarm','smoke','mail','state','pres','sos','bell'];
function stCands(){ return (META.controls||[]).filter(c=>ST_PRI.indexOf(c.type)>=0); }
function stIsText(c){ return !!c&&(c.type==='TextState'||c.type==='InfoOnlyText'); }
// Chip-Reihe der Gewaehlten (Standard „Chip-Reihe“ wie die Tab-Chips, 0.20.38). Reihenfolge = Leiste von links nach rechts.
// o: {id, max, lbl (Gruppenname), icons (Statusleiste: Anzeige + eigenes Symbol, Detailkarte), ics, show, icoFor, det (Markup Detailkarte)}
// Gewaehlt ist immer ein Chip (sbSel[id] = uuid, Standard der erste); nur er traegt ‹ › und ✕.
const sbSel={};
const SB_MODE={icon:'Symbol',text:'Text',both:'Symbol + Text'};
function sbCtl(u){ return (META.controls||[]).find(x=>x.uuid===u); }
function sbName(u){ const c=sbCtl(u); return c?c.name:T('Baustein nicht mehr vorhanden'); }
// Achse der Chip-Reihe: am Handy (≤ 600 px) einspaltig, dann ↑ ↓ statt ‹ ›; Wechsel zeichnet die Reihe neu
const SB_MQ=matchMedia('(max-width:600px)'), sbRedraw={};
function sbAx(){ return SB_MQ.matches?'y':'x'; }
SB_MQ.addEventListener('change',()=>Object.keys(sbRedraw).forEach(id=>{ if(document.getElementById(id)) sbRedraw[id]({}); }));
function sbSelIdx(id, ids){ let i=ids.indexOf(sbSel[id]); if(i<0&&ids.length){ i=0; sbSel[id]=ids[0]; } return i; }
function sbSub(c, u, o){ if(!c) return T('In Loxone gelöscht. Mit ✕ entfernen.');
  if(o.icons) return T(SB_MODE[stIsText(c)?(((o.show||{})[u]||{}).mode||'icon'):'icon']);
  const ty=T(ST_TL[c.type]||c.type); return (ty===c.name&&c.roomName)?c.roomName:ty; }   // Ampel: Typ, bei gleichem Namen der Raum
function sbListHTML(ids, o){
  ids=ids||[]; const max=o.max, n=ids.length, nc=stCands().length, si=sbSelIdx(o.id, ids);
  const chips=ids.map((u,i)=>{ const c=sbCtl(u), nm=sbName(u), on=i===si;
    return '<button type="button" class="tbchip sbchip'+(on?' on':'')+(on&&n>1?' srt':'')+(c?'':' gone')+'" data-si="'+i+'" aria-pressed="'+on+'" title="'+esc(nm)+'" aria-labelledby="'+o.id+'T'+i+'">'+
      '<span class="tbico" aria-hidden="true">'+(c?barIcoHtml(c,o.icons?(o.ics||{})[u]:null):'<span class="sbq">?</span>')+'</span>'+
      '<span class="tbtx" id="'+o.id+'T'+i+'"><b>'+hyHtml(nm)+'</b><small>'+esc(sbSub(c,u,o))+'</small></span>'+
      (on&&n>1?sortBtns(i,n,nm,'data-smv',{axis:sbAx(),span:true}):'')+
      (on?rmBtn('data-srm="'+i+'"',nm,true,'','',true):'')+'</button>'; }).join('');
  const full=n>=max, why=T('Höchstens {n}. Erst einen entfernen.').replace('{n}',max);
  return '<div class="sblist" id="'+o.id+'">'+
    '<div class="sbstrip" role="group" aria-label="'+esc(o.lbl||T('Statusleiste'))+'">'+
      (!n&&nc?leerHtml(T('Noch keine Bausteine.'),'',false,'sbempty'):'')+chips+
      '<button type="button" class="tbchip add sbadd"'+(full||!nc?' disabled':'')+(full?' title="'+esc(why)+'"':'')+'><span class="tbtx"><b>+ '+T('Baustein hinzufügen')+'</b><small class="sbcnt">'+n+'/'+max+'</small></span></button>'+
    '</div>'+
    (!nc?'<div class="hintp">'+T('Keine passenden Bausteine in der Anlage. Nötig sind z. B. Fensterüberwachung, Alarmanlage, Rauchmelder, Briefkasten oder Statusbaustein.')+'</div>'
      :full?'<div class="hintp">'+why+'</div>':'')+
    (o.icons&&si>=0?sbDetHTML(ids, si, o):'')+
    '</div>';
}
// Detailkarte des gewaehlten Statusleisten-Bausteins: Kopf (Symbol, Name, Typ · Raum, Position), Anzeige (nur Statusbausteine), Symbol
function sbDetHTML(ids, si, o){
  const u=ids[si], c=sbCtl(u), n=ids.length, pid=o.id+'DetN';
  if(!c) return '<div class="sbdet gone" role="group" aria-labelledby="'+pid+'"><div class="sbdhd"><span class="sbdico" aria-hidden="true"><span class="sbq">?</span></span>'+
    '<div class="sbdtx"><b id="'+pid+'">'+T('Baustein nicht mehr vorhanden')+'</b><small>'+T('In Loxone gelöscht. Die Leiste überspringt ihn. Mit ✕ entfernen.')+'</small></div></div></div>';
  const ic=(o.ics||{})[u], md=((o.show||{})[u]||{}).mode||'icon', open=o.icoFor===u;
  return '<div class="sbdet" role="group" aria-labelledby="'+pid+'">'+
    '<div class="sbdhd"><span class="sbdico" aria-hidden="true"><span class="tbico">'+barIcoHtml(c,ic)+'</span></span>'+
      '<div class="sbdtx"><b id="'+pid+'">'+hyHtml(c.name)+'</b><small>'+hyHtml([T(ST_TL[c.type]||c.type),c.roomName].filter(Boolean).join(' · '))+'</small></div>'+
      '<span class="sbpos">'+T('Platz {a} von {b}').replace('{a}',si+1).replace('{b}',o.max||n)+'</span></div>'+
    (stIsText(c)?'<div class="sbdrow"><span class="lbl" id="'+o.id+'AnzL">'+T('Anzeige')+'</span><div class="dbseg sbseg" role="radiogroup" aria-labelledby="'+o.id+'AnzL">'+
      [['icon','Symbol'],['text','Text'],['both','Symbol + Text']].map(([k,l])=>
        '<button type="button" role="radio" aria-checked="'+(md===k)+'" tabindex="'+(md===k?0:-1)+'" class="'+(md===k?'on':'')+'" data-bsm="'+k+'" data-bs="'+esc(u)+'">'+T(l)+'</button>').join('')+'</div></div>':'')+
    '<div class="sbdrow"><span class="lbl">'+T('Symbol')+'</span><div class="sbdv">'+
      '<button type="button" class="minibtn sbicbtn'+(open?' on':'')+'" data-sic="'+esc(u)+'" aria-expanded="'+open+'" aria-controls="dBarIcoPick">'+T('Symbol ändern')+
        '<svg class="sbchev" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg></button>'+
      '<button type="button" class="minibtn" id="dBarIcoStd"'+(ic?'':' disabled')+'>'+T('Symbol zurücksetzen')+'</button>'+
      '<span class="hint sbstd"'+(ic?' hidden':'')+'>'+T('Standard: Loxone-Symbol')+'</span></div></div>'+
    (o.det||'')+'</div>';
}
// Bedienung: o.get() -> ids, o.set(ids, {focus}) speichert und zeichnet neu, o.redraw({focus}) zeichnet nur neu (Auswahl),
// o.snap()/o.restore(s): Zusatzdaten je Baustein (Symbol, Anzeige) fuer Rueckgaengig nach ✕,
// o.ctx = Kontextzeile im Dialog, o.onSel(uuid) bei Wechsel der Auswahl
function sbListBind(box, o){
  if(!box) return;
  const bid=box.id;
  sbRedraw[bid]=o.redraw;
  sortBind({root:()=>document.getElementById(bid), item:'.sbchip', btn:'[data-smv]', axis:sbAx(), name:v=>sbName(o.get()[v]),
    move:(a,b)=>{ const l=o.get().slice(), [u]=l.splice(a,1); l.splice(b,0,u); sbSel[bid]=u; o.set(l); }});
  box.querySelectorAll('[data-srm]').forEach(x=>x.onkeydown=e=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); e.stopPropagation(); x.click(); } });
  box.querySelectorAll('.sbchip').forEach(b=>b.onclick=ev=>{ const i=+b.dataset.si, l0=o.get().slice();
    if(ev.target.closest('[data-srm]')){   // ✕: sofort im Entwurf, Rueckgaengig in der Snackbar; Fokus rechter, sonst linker Nachbar, sonst „+“
      const l=l0.slice(), [u]=l.splice(i,1), nb=l[i]||l[i-1], sn=o.snap?o.snap():null; sbSel[bid]=nb||''; o.set(l, {focus:nb?'.sbchip.on':'.sbadd'});
      snack(T('Baustein „{n}“ entfernt. Wirksam nach dem Speichern.').replace('{n}',sbName(u)), ()=>{ sbSel[bid]=u; if(sn) o.restore(sn); o.set(l0, {focus:'.sbchip.on'}); }); return; }
    if(ev.target.closest('[data-smv]')||sbSel[bid]===l0[i]) return;
    sbSel[bid]=l0[i]; if(o.onSel) o.onSel(l0[i]); o.redraw({focus:'.sbchip.on'}); });
  const add=box.querySelector('.sbadd'); if(add) add.onclick=()=>{ const cur0=o.get();
    ctlPick({title:T('Baustein hinzufügen'), ctx:o.ctx, list:stCands(), chip:c=>ST_CHIP[c.type], chipOrder:ST_CHIPS, tlabel:c=>(ST_CHIP[c.type]||[])[1],
      hint:T('Zeigt Fenster, Alarm, Rauch/Wasser, Briefkasten, Status, Präsenz, Notruf und Türklingel.'),
      empty:T('Keine passenden Bausteine in der Anlage. Nötig sind z. B. Fensterüberwachung, Alarmanlage, Rauchmelder, Briefkasten oder Statusbaustein.'),
      max:o.max, sel:cur0, onOk:ids=>{ if(!ids.length) return; sbSel[bid]=ids[0]; if(o.onSel) o.onSel(ids[0]); o.set(cur0.concat(ids), {focus:'.sbadd'});
        const ch=document.querySelector('#'+bid+' .sbchip.on'); if(ch){ ch.classList.add('sortfl'); setTimeout(()=>ch.classList.remove('sortfl'),800); } } }); };
}
// Fokus nach Neuzeichnen einer Chip-Reihe: Ziel, sonst (gesperrt, z. B. „+“ bei Maximum) der gewaehlte Chip
function sbFocus(id, f){ const r=document.getElementById(id); if(!r||!f||!f.focus) return; let el=r.querySelector(f.focus);
  if(!el||el.disabled) el=r.querySelector('.sbchip.on')||r.querySelector('.sbadd:not(:disabled)'); if(el) el.focus(); }
// ---- Einheitliches Sortieren (Statusleiste, Status-Ampel, Schnellstart, Kameras, Tabs) ----
// Das Pfeilpaar je Eintrag ist zugleich der Sortier-Griff:
//   Tippen/Klick/Enter verschiebt um eins, Ziehen am Paar verschiebt frei (Maus, Touch, Stift; Rest der Zeile scrollt normal),
//   Pfeiltasten auf dem Paar verschieben um eins, Pos1/Ende an den Rand. Ansage "Name: Position 2 von 5".
// Daten aendert nur o.move(von,nach) (sichtbare Reihenfolge), einmal je Geste; waehrend des Ziehens wird nichts neu gezeichnet.
// sortBtns(i, n, name, attr, {axis, span}): Markup; attr = Datenattribut der Knoepfe (z. B. data-smv), i = sichtbare Position.
function sortBtns(i, n, name, attr, so){ so=so||{}; const x=so.axis==='x';
  const b=(d,ch,lab)=>{ const dis=d<0?i===0:i===n-1, al=esc(T(lab).replace('{n}',name||''));
    return so.span
      ? '<span class="qsbtn sortb" role="button" tabindex="'+(dis?-1:0)+'" aria-disabled="'+dis+'" '+attr+'="'+i+'" data-d="'+d+'" title="'+al+'" aria-label="'+al+'">'+ch+'</span>'
      : '<button type="button" class="qsbtn sortb" '+attr+'="'+i+'" data-d="'+d+'"'+(dis?' disabled':'')+' title="'+al+'" aria-label="'+al+'">'+ch+'</button>'; };
  return '<span class="sortg'+(x?' x':'')+'">'+(x?b(-1,'‹','{n} nach links')+b(1,'›','{n} nach rechts'):b(-1,'↑','{n} nach oben')+b(1,'↓','{n} nach unten'))+'</span>'; }
let sortJust=0;
function sortSay(t){ let el=document.getElementById('sortLive');
  if(!el){ el=document.createElement('div'); el.id='sortLive'; el.className='qssr'; el.setAttribute('role','status'); el.setAttribute('aria-live','polite'); document.body.appendChild(el); }
  el.textContent=''; setTimeout(()=>{ el.textContent=t; },30); }
// o: {root()->Element (nach jedem Neuzeichnen neu gesucht), item (Selektor der Eintraege), btn (Selektor der Knoepfe), axis 'y'|'x', name(v), move(von,nach)}
function sortBind(o){
  const root=o.root(); if(!root) return;
  const its=()=>[...root.querySelectorAll(o.item)], off=b=>b.disabled||b.getAttribute('aria-disabled')==='true';
  const go=(v,t,dir,focus)=>{ const n=its().length; t=Math.max(0,Math.min(n-1,t)); if(t===v||v<0) return; const nm=o.name?o.name(v):'';
    o.move(v,t);
    const r=o.root(), it=r&&[...r.querySelectorAll(o.item)][t]; if(!it) return;
    it.classList.remove('sortfl'); void it.offsetWidth; it.classList.add('sortfl'); setTimeout(()=>it.classList.remove('sortfl'),800);
    if(focus){ const bs=[...it.querySelectorAll(o.btn)], b=bs.find(b=>+b.dataset.d===dir&&!off(b))||bs.find(b=>!off(b)); if(b) b.focus({preventScroll:false}); }
    sortSay(T('{n}: Position {a} von {b}').replace('{n}',nm).replace('{a}',t+1).replace('{b}',n)); };
  root.querySelectorAll(o.btn).forEach(b=>{
    b.onclick=e=>{ e.stopPropagation(); e.preventDefault(); if(off(b)||Date.now()-sortJust<350) return; const v=its().indexOf(b.closest(o.item)), d=+b.dataset.d; go(v,v+d,d,true); };
    b.onkeydown=e=>{ const k=e.key, x=o.axis==='x', v=its().indexOf(b.closest(o.item)); let t=null;
      if(k===(x?'ArrowLeft':'ArrowUp')) t=v-1; else if(k===(x?'ArrowRight':'ArrowDown')) t=v+1; else if(k==='Home') t=0; else if(k==='End') t=its().length-1;
      else if(b.tagName!=='BUTTON'&&(k==='Enter'||k===' ')){ e.preventDefault(); e.stopPropagation(); b.click(); return; }
      if(t===null) return; e.preventDefault(); e.stopPropagation(); go(v,t,t<v?-1:1,true); }; });
  root.querySelectorAll('.sortg').forEach(g=>{ if(g.closest(o.item)) g.onpointerdown=e=>sortDrag(e,g,o,its,go); });
}
// Ziehen am Pfeilpaar: ab 4 px (Maus) bzw. 8 px (Touch) Bewegung; Eintrag folgt dem Zeiger, die anderen ruecken weich nach (FLIP)
function sortDrag(e,g,o,its,go){
  if(e.button>0) return; const el=g.closest(o.item); if(!el) return;
  const x0=e.clientX, y0=e.clientY, L0=its(), from=L0.indexOf(el), nx0=el.nextSibling, par=el.parentNode, ax=o.axis==='x';
  const thr=e.pointerType==='mouse'?4:8, rm=matchMedia('(prefers-reduced-motion: reduce)').matches;
  let on=false, cur=from, px=x0, py=y0, raf=0, s0=null;
  const sc=()=>{ const s=document.getElementById('scroll'); return s&&s.scrollHeight>s.clientHeight+2&&getComputedStyle(s).overflowY!=='visible'?s:null; };
  // Platz im Layout (Bildschirmkoordinaten ohne laufende Verschiebung): unabhaengig von Scroll-Containern
  const slot=it=>{ const r=it.getBoundingClientRect(); let m={e:0,f:0}; try{ const t=getComputedStyle(it).transform; if(t&&t!=='none') m=new DOMMatrix(t); }catch(x){}
    return {x:r.left-m.e, y:r.top-m.f, w:r.width, h:r.height}; };
  const follow=()=>{ const s=slot(el); el.style.transform='translate('+(ax?px-x0-(s.x-s0.x):0)+'px,'+(py-y0-(s.y-s0.y))+'px)'; };
  const target=()=>{ let best=cur, bd=Infinity; its().forEach((it,k)=>{ const s=slot(it), d=Math.hypot(ax?px-(s.x+s.w/2):0, py-(s.y+s.h/2)); if(d<bd){ bd=d; best=k; } }); return best; };
  const reorder=t=>{ const L=its(), first=new Map(L.map(it=>[it,slot(it)]));
    if(t>cur) L[t].after(el); else L[t].before(el); cur=t;
    if(!rm) L.forEach(it=>{ if(it===el) return; const a=first.get(it), b=slot(it), dx=a.x-b.x, dy=a.y-b.y; if(!dx&&!dy) return;
      it.style.transition='none'; it.style.transform='translate('+dx+'px,'+dy+'px)'; void it.offsetWidth;
      it.style.transition='transform var(--anim-fast,120ms) cubic-bezier(.2,0,0,1)'; it.style.transform=''; }); };
  const edge=()=>{ cancelAnimationFrame(raf); if(!on) return; const z=44, v=py<z?-10:py>innerHeight-z?10:0;
    if(v){ const s=sc(); if(s) s.scrollTop+=v; else window.scrollBy(0,v); const t=target(); if(t!==cur) reorder(t); follow(); raf=requestAnimationFrame(edge); } };
  const mv=ev=>{ px=ev.clientX; py=ev.clientY;
    if(!on){ if(Math.hypot(px-x0,py-y0)<thr) return; on=true; s0=slot(el);
      el.classList.add('sortdrag'); document.body.classList.add('sorting'); }
    ev.preventDefault(); const t=target(); if(t!==cur) reorder(t); follow(); edge(); };
  const end=(ok)=>{ window.removeEventListener('pointermove',mv); window.removeEventListener('pointerup',up); window.removeEventListener('pointercancel',cc); document.removeEventListener('keydown',kd,true);
    cancelAnimationFrame(raf); if(!on) return; sortJust=Date.now();
    its().forEach(it=>{ it.style.transition=''; it.style.transform=''; }); el.classList.remove('sortdrag'); document.body.classList.remove('sorting');
    if(!ok||cur===from){ if(cur!==from) par.insertBefore(el,nx0); return; }
    const t=cur; par.insertBefore(el,nx0); cur=from; go(from,t,t<from?-1:1,true); };
  const up=()=>end(true), cc=()=>end(false), kd=ev=>{ if(ev.key==='Escape'&&on){ ev.preventDefault(); ev.stopPropagation(); end(false); } };
  window.addEventListener('pointermove',mv,{passive:false}); window.addEventListener('pointerup',up); window.addEventListener('pointercancel',cc); document.addEventListener('keydown',kd,true);
}
// Such-Normalisierung: klein, ohne Akzente, ß->ss ("tur" findet "Tür", "strasse" findet "Straße"). Mit Positionsabbildung fuer die Hervorhebung.
function foldMap(s){ s=String(s==null?'':s); let f=''; const m=[];
  for(let i=0;i<s.length;i++){ const l=s[i].toLowerCase(), x=l==='ß'?'ss':l.normalize('NFD').replace(/[̀-ͯ]/g,'');
    for(let k=0;k<x.length;k++){ f+=x[k]; m.push(i); } }
  return {f,m}; }
function fold(s){ return String(s==null?'':s).toLowerCase().replace(/ß/g,'ss').normalize('NFD').replace(/[\u0300-\u036f]/g,''); }   // schnell, ohne Abbildung
// Weiche Trennstellen (U+00AD) an Wortfugen langer deutscher Woerter: Chromium/WebView ohne Trennmuster bricht sonst mitten im Wort ("Türüberwachu-ng").
// Kleine Liste typischer Loxone-Wortteile; nur Anzeige, Daten bleiben unveraendert. hyphens:auto bleibt als Zugabe, wo der Browser Muster hat.
const HY_PARTS=('überwachung,über,steuerung,anlage,melder,schalter,zimmer,fenster,tür,licht,temperatur,sensor,beleuchtung,monitor,manager,speicher,stunden,protokoll,'+
  'thermometer,schema,kontakt,klingel,station,dimmer,jalousie,rollladen,markise,heizung,lüftung,beschattung,steckdose,garage,garten,küche,wohn,schlaf,kinder,arbeits,'+
  'außen,innen,zentral,energie,batterie,betrieb,komfort,medien,ereignis,status,alarm,bewegung,präsenz,wasser,einfahrt,terrasse,balkon,keller,treppen,haus,wetter,strom,'+
  'zähler,leistung,verbrauch,kamera,ventil,pumpe,notruf,briefkasten,kasten,sicherheit,eingang,ausgang,abwesenheit,anwesenheit,szene,stimmung,musik,lautsprecher,'+
  'helligkeit,feuchte,feuchtigkeit,regen,wind,sonne,zeit,schaltuhr,timer,verbraucher,ladestation,wallbox,photovoltaik,wechselrichter,auto').split(',');
const HY_CACHE=new Map();
function hyIdx(s){ const hc=HY_CACHE.get(s); if(hc) return hc; if(HY_CACHE.size>3000) HY_CACHE.clear(); const out=new Set(), re=/[A-Za-zÄÖÜäöüß]{10,}/g; let m;
  while((m=re.exec(s))){ const w=m[0].toLowerCase(), cand=[];
    HY_PARTS.forEach(p=>{ let i=w.indexOf(p,1); while(i>=0){ const e=i+p.length;
      if(i>=3&&w.length-i>=3) cand.push(i); if(e>=3&&w.length-e>=3) cand.push(e); i=w.indexOf(p,i+1); } });
    let last=-9; [...new Set(cand)].sort((a,b)=>a-b).forEach(i=>{ if(i-last>=3){ out.add(m.index+i); last=i; } }); }
  HY_CACHE.set(s,out); return out; }
// Text als HTML: escaped, weiche Trennstellen, optional Treffer (Bereiche [a,b) im Original) als <mark>
function hyHtml(s, rg){ s=String(s==null?'':s); const sh=hyIdx(s), r=rg||[]; let h='', inM=false;
  for(let i=0;i<s.length;i++){ const m=r.some(([a,b])=>i>=a&&i<b);
    if(m!==inM){ h+=m?'<mark>':'</mark>'; inM=m; }
    if(sh.has(i)) h+='\u00AD'; h+=esc(s[i]); }
  return h+(inM?'</mark>':''); }
// Trefferbereiche der Suchwoerter im Original (ueber die Normalisierung abgebildet)
function hlRanges(s, terms){ if(!terms||!terms.length) return []; const {f,m}=foldMap(s), r=[];
  terms.forEach(t=>{ let i=f.indexOf(t); while(i>=0){ r.push([m[i], m[i+t.length-1]+1]); i=f.indexOf(t,i+t.length); } });
  return r; }
// Zuletzt gewaehlte Bausteine (nur dieser Browser, Komfort): neueste zuerst, hoechstens 8
const PICK_RECENT_KEY='lp_cfg_pick_recent';
function pickRecent(){ try{ const a=JSON.parse(localStorage.getItem(PICK_RECENT_KEY)||'[]'); return Array.isArray(a)?a.filter(x=>typeof x==='string'):[]; }catch(e){ return []; } }
function pickRecentAdd(ids){ if(!ids||!ids.length) return; try{ const a=ids.slice().reverse().concat(pickRecent().filter(u=>ids.indexOf(u)<0)).slice(0,8);
  localStorage.setItem(PICK_RECENT_KEY, JSON.stringify(a)); }catch(e){} }
// Standard-Auswahldialog fuer Bausteine (Statusleiste, Status-Ampel, Schnellstart).
// o: {title, ctx, list, chip(c)->[key,label], chipOrder, tlabel(c), hint, empty, max, multi, sel, cur, onOk(neueIds), onPick(uuid)}
// Mehrfach: fuegt nur hinzu (sel ist gesperrt), Grenze max; Abbrechen, Escape und Browser-Zurueck fragen bei Aenderungen nach.
// Einzel: ein Tipp uebernimmt und schliesst. Hintergrund schliesst nie.
// Suche: mehrere Woerter (UND) ueber Name, Raum, Kategorie, Typ; ohne Gross-/Kleinschreibung und Akzente. Mit Suchtext flache Liste nach Relevanz.
// Tastatur: ↓ aus der Suche in die Liste, ↑/↓/Pos1/Ende in der Liste, Enter/Leertaste waehlt, Enter in der Suche bei genau einem Treffer.
// Verlauf: beim Oeffnen eigener Eintrag (gleiche Adresse, kein hashchange); Schliessen nimmt ihn zurueck, Rueckrufe laufen danach.
// ---- Verlaufsschutz fuer Dialoge (Auswahldialog, Panel-Assistent, Betriebsmodus-Assistent) ----
// Beim Oeffnen ein eigener Verlaufseintrag (gleiche Adresse, kein hashchange): Browser-Zurueck bzw. Zurueck-Geste schliesst den Dialog
// statt die Seite zu wechseln. Mit ungespeicherten Eingaben (dirty) wird erst nachgefragt; der Schutz bleibt dabei bestehen.
// o: {alive()->bool, dirty()->bool, ask()->Promise<bool>, close()}. Liefert {leave(fn), tryClose(), asking()}:
//   leave(fn) schliesst sofort, nimmt den Eintrag zurueck und ruft fn erst danach (sonst ueberholt history.back() ein navHashWrite).
//   tryClose() fragt bei dirty nach und schliesst dann (fuer ✕, Abbrechen, Escape, Hintergrund).
function dlgHist(o){
  let hist=false, after=null, afterT=0, asking=false;
  const off=()=>window.removeEventListener('popstate',onPop);
  const push=()=>{ try{ history.pushState(Object.assign({},history.state||{},{lpDlg:1}),'',location.href); hist=true; }catch(e){ hist=false; } };
  const ask=async()=>{ if(asking) return false; asking=true; try{ return !!(await o.ask()); }finally{ asking=false; } };
  const onPop=async()=>{ if(!hist) return; hist=false;
    if(after){ const f=after; after=null; clearTimeout(afterT); off(); f(); return; }
    if(!o.alive()){ off(); return; }
    if(o.dirty&&o.dirty()){ push(); if(asking) return; if(await ask()) leave(null); return; }   // Schutz sofort wieder herstellen, dann fragen
    off(); o.close(); };
  const leave=fn=>{ o.close(); const f=fn||(()=>{});
    if(hist){ after=f; try{ history.back(); }catch(e){} afterT=setTimeout(()=>{ if(after){ hist=false; after=null; off(); f(); } },600); }
    else { off(); f(); } };
  const tryClose=async()=>{ if(asking) return; if(o.dirty&&o.dirty()&&!(await ask())) return; leave(null); };
  push(); window.addEventListener('popstate',onPop);
  return {leave, tryClose, asking:()=>asking};
}
// Einzelauswahl-Feld fuer den Auswahldialog: zeigt den gewaehlten Baustein (Name, Typ · Raum) wie ein select
// ✕-Entfernen (gemeinsame Komponente): attrs = Datenattribute, name = Bezeichnung fuer „<Name> entfernen“, badge = Ecke auf gewaehltem Objekt
// span=true: ✕ in einem tippbaren Element (z. B. Tab-Chip <button>), da <button> nicht in <button> darf
function rmBtn(attrs, name, badge, label, cls, span){ const al=esc((label||T('{n} entfernen')).replace('{n}',name||'')), c='rmx'+(badge?' badge':'')+(cls?' '+cls:'');
  return span ? '<span class="'+c+'" role="button" tabindex="0" '+(attrs||'')+' title="'+al+'" aria-label="'+al+'">✕</span>'
    : '<button type="button" class="'+c+'" '+(attrs||'')+' title="'+al+'" aria-label="'+al+'">✕</button>'; }
// Leerzustand (Standard 0.20.38): ganzer Satz mit Punkt (text bereits escaped), optional ein Knopf darunter;
// live=true (role=status) nur bei Such-/Filterergebnissen; cls = Ortskennung ohne eigene Optik
function leerHtml(text, btn, live, cls){ return '<div class="leer'+(cls?' '+cls:'')+'"'+(live?' role="status"':'')+'><span>'+text+'</span>'+(btn||'')+'</div>'; }
// Haekchen-Liste ab SEL_MIN Eintraegen: „Alle auswählen“ / „Keine auswählen“ ueber der Liste; Knopf ohne Wirkung gesperrt
const SEL_MIN=2;
function selAllHtml(listId, on, n, attr){ if(n<SEL_MIN) return ''; const a=attr||'data-selall';
  return '<div class="selall" role="group" aria-label="'+esc(T('Auswahl'))+'">'+
    '<button type="button" class="minibtn" '+a+'="1" aria-controls="'+listId+'"'+(on===n?' disabled':'')+'>'+T('Alle auswählen')+'</button>'+
    '<button type="button" class="minibtn" '+a+'="0" aria-controls="'+listId+'"'+(on===0?' disabled':'')+'>'+T('Keine auswählen')+'</button></div>'; }
// onAll(v): eigene Uebernahme nach Massenaktion; ohne onAll bekommt jeder geaenderte Haken ein change-Ereignis
function selAllBind(list, onAll){ if(!list) return;
  const bs=[...document.querySelectorAll('[aria-controls="'+list.id+'"]')].filter(b=>b.closest('.selall'));
  const cbs=()=>[...list.querySelectorAll('input[type=checkbox]')];
  const sync=()=>{ const all=cbs(), n=all.filter(c=>c.checked).length; bs.forEach(b=>{ b.disabled=(b.getAttribute('data-selall')||b.getAttribute('data-blkall'))==='1'?n===all.length:n===0; }); };
  bs.forEach(b=>b.onclick=()=>{ const v=(b.getAttribute('data-selall')||b.getAttribute('data-blkall'))==='1';
    cbs().forEach(c=>{ if(c.checked!==v){ c.checked=v; if(!onAll) c.dispatchEvent(new Event('change',{bubbles:true})); } }); if(onAll) onAll(v); sync(); });
  list.addEventListener('change',sync); sync(); }
function pickCat(c){ const k=(META.cats||[]).find(x=>x&&x.uuid===c.cat); return k?k.name||'':''; }
function pickFld(id, c, lblId){
  return '<button type="button" class="pickfld" id="'+id+'" aria-haspopup="dialog"'+(lblId?' aria-labelledby="'+lblId+' '+id+'N"':'')+'>'+
    (c?'<span class="pfn" id="'+id+'N">'+hyHtml(c.name)+'<small>'+hyHtml([pickCat(c),c.roomName].filter(Boolean).join(' · '))+'</small></span>'
      :'<span class="pfn empty" id="'+id+'N">'+T('Baustein wählen')+' …</span>')+'</button>'; }
const PICK_CHUNK=80;   // so viele Zeilen sofort, der Rest beim Scrollen (600+ Bausteine bleiben fluessig)
const PICK_RK='\u0001recent';   // Schluessel des Chips „Zuletzt“
// ==== Gemeinsame Such- und Filterliste (Standard 0.20.39): Auswahldialog ctlPick UND Bausteinbibliothek im Raster-Editor ====
// pickIdx(all, o): Suchfelder einmal normalisieren. o: {chip(c)->[key,label], chipOrder, tlabel(c)->Typtext}
//   .run(q, ty, {pre(c), rec:[uuid], rank(c)}) -> {list, terms, cnt (je Chip, folgen Suche und pre), nRec, flat}
//   Suche: mehrere Woerter (UND) ueber Name, Raum, Kategorie, Typ; ohne Gross-/Kleinschreibung, Akzente, sz=ss.
//   Sortierung: mit Suchtext nach Relevanz (Name beginnt mit > Wortanfang > im Namen > nur Raum/Kategorie/Typ),
//   „Zuletzt“ in Verlaufsreihenfolge, sonst rank (z. B. „In diesem Tab“ zuerst), dann Raum, dann Name.
function pickIdx(all, o){ o=o||{};
  const catN={}; (META.cats||[]).forEach(c=>{ if(c&&c.uuid) catN[c.uuid]=c.name||''; });
  const ck=c=>(o.chip&&o.chip(c))||['',''];
  const lbl={}, base={}; all.forEach(c=>{ const [k,l]=ck(c); lbl[k]=l; base[k]=(base[k]||0)+1; });
  const keys=(o.chipOrder||Object.keys(base)).filter(k=>k&&base[k]);
  const IX=all.map(c=>({c, k:ck(c)[0], nm:fold(c.name), rm:fold(c.roomName), ct:fold(catN[c.cat]), ty:fold(o.tlabel?o.tlabel(c):'')}));
  const match=(x,ts)=>ts.every(t=>x.nm.includes(t)||x.rm.includes(t)||x.ct.includes(t)||x.ty.includes(t));
  const score=(x,ts)=>x.nm.startsWith(ts[0])?0:ts.every(t=>(' '+x.nm).includes(' '+t))?1:ts.every(t=>x.nm.includes(t))?2:3;
  const byRoom=(a,b)=>(a.c.roomName?0:1)-(b.c.roomName?0:1)||(a.c.roomName||'').localeCompare(b.c.roomName||'')||(a.c.name||'').localeCompare(b.c.name||'');
  const run=(q, ty, f)=>{ f=f||{}; const rec=f.rec||[], terms=fold(q).split(/[\s,\/·]+/).filter(Boolean);
    const hit=IX.filter(x=>(!f.pre||f.pre(x.c))&&(!terms.length||match(x,terms)));
    const cnt={}; let nRec=0; hit.forEach(x=>{ cnt[x.k]=(cnt[x.k]||0)+1; if(rec.indexOf(x.c.uuid)>=0) nRec++; });
    let v=hit.filter(x=>!ty||(ty===PICK_RK?rec.indexOf(x.c.uuid)>=0:x.k===ty)); if(f.raw) return v;
    if(ty===PICK_RK&&!terms.length) v.sort((a,b)=>rec.indexOf(a.c.uuid)-rec.indexOf(b.c.uuid));
    else if(terms.length){ const sc=new Map(v.map(x=>[x,score(x,terms)])); v.sort((a,b)=>sc.get(a)-sc.get(b)||(a.c.name||'').localeCompare(b.c.name||'')||byRoom(a,b)); }
    else if(f.rank){ const rk=new Map(v.map(x=>[x,f.rank(x.c)])); v.sort((a,b)=>rk.get(a)-rk.get(b)||byRoom(a,b)); }
    else v.sort(byRoom);
    return {list:v, terms, cnt, nRec, flat:!!terms.length||ty===PICK_RK}; };
  // Zweite Zeile bei flacher Liste: „Raum · Kategorie“
  const sub=c=>[c.roomName,catN[c.cat]].filter(Boolean).join(' · ');
  return {run, sub, keys, lbl, n:all.length, cat:u=>catN[u]||''};
}
// Chip-Reihe „Alle“ / „Zuletzt“ / je Typ bzw. Kategorie mit Anzahl (folgt der Suche). Nur ab 3 Typen oder mit „Zuletzt“.
// lblFn(k): Anzeigetext eines Chips (Standard T(idx.lbl[k])); grp = aria-label der Gruppe; cls = zusaetzliche Ortsklasse
function pickChipsHtml(idx, rec, grp, lblFn, cls, ty){ const keys=idx.keys.length>=3?idx.keys:[]; if(!keys.length&&!rec) return '';
  const lf=lblFn||(k=>T(idx.lbl[k])), on=k=>(ty||'')===k;
  const ch=(k,t,n)=>'<button type="button" class="mzchip'+(on(k)?' on':'')+'" data-qt="'+esc(k)+'" aria-pressed="'+on(k)+'">'+t+(n?' <span class="qsn"></span>':'')+'</button>';
  return '<div class="mzchips qschips'+(cls?' '+cls:'')+'" role="group" aria-label="'+esc(grp)+'">'+ch('',T('Alle'),false)+
    (rec?ch(PICK_RK,T('Zuletzt'),true):'')+keys.map(k=>ch(k,esc(lf(k)),true)).join('')+'</div>'; }
// pickView(o): Liste zu einer pickIdx-Suche - Gruppenkoepfe (ohne Suche), Bloecke zu PICK_CHUNK beim Scrollen, Entprellung ab 200,
// Chip-Zaehler, Live-Region, Leerzustand mit Zuruecksetzen, Tastatur (nav). Zeilen tragen data-u (Schluessel) und tabindex=-1.
// o: {L, qi, SR, chips, n, q, ty, foc, run(q,ty)->R, row(x,R)->HTML, grp(x)->Text|null, sel (fokussierbare Zeilen),
//     say(R)->Text, empty(R,q,ty)->HTML mit .qsreset, onQ(q), onTy(ty), onReset(), after(R)}
function pickView(o){
  const L=o.L, qi=o.qi;
  let q=o.q||'', ty=o.ty||'', shown=0, R={list:[],terms:[],cnt:{},nRec:0,flat:false}, foc=o.foc||'';
  const items=()=>[...L.querySelectorAll(o.sel)];
  // genau ein Eintrag per Tab erreichbar (zuletzt fokussierter oder erster)
  const roving=()=>{ const bs=items(); if(!bs.length) return; let a=foc&&bs.find(b=>b.dataset.u===foc);
    if(!a){ const t=bs.find(b=>b.tabIndex===0); if(t) a=t; } if(!a) a=bs[0];
    bs.forEach(b=>{ if(b!==a&&b.tabIndex!==-1) b.tabIndex=-1; }); a.tabIndex=0; };
  const io=('IntersectionObserver' in window)?new IntersectionObserver(es=>{ if(es.some(e=>e.isIntersecting)) more(); },{root:L,rootMargin:'300px'}):null;
  // Zeilen ab shown anhaengen (Gruppenkoepfe nur ohne Suche/Zuletzt)
  const more=()=>{ const end=Math.min(R.list.length, shown+PICK_CHUNK); let h='', g=shown&&o.grp?o.grp(R.list[shown-1]):null;
    for(let i=shown;i<end;i++){ const x=R.list[i];
      if(!R.flat&&o.grp){ const r=o.grp(x); if(r!==g){ g=r; if(r) h+='<div class="qsgrp'+(o.gcls?' '+o.gcls:'')+'" aria-hidden="true">'+hyHtml(r)+'</div>'; } }
      h+=o.row(x,R); }
    const s=L.querySelector('.qsmore'); if(s) s.remove();
    L.insertAdjacentHTML('beforeend', h+(end<R.list.length?'<div class="qsmore" aria-hidden="true"></div>':''));
    shown=end; const m=L.querySelector('.qsmore'); if(m&&io) io.observe(m); roving(); };
  const chipSync=()=>{ if(!o.chips) return; o.chips.querySelectorAll('[data-qt]').forEach(b=>{ const k=b.dataset.qt, a=k===ty;
    b.classList.toggle('on',a); b.setAttribute('aria-pressed',a); if(!k) return;
    const n=k===PICK_RK?R.nRec:(R.cnt[k]||0), s=b.querySelector('.qsn'); if(s) s.textContent=n; b.classList.toggle('zero',!n); }); };
  const say=()=>{ if(o.SR) o.SR.textContent=o.say?o.say(R):(R.list.length===1?T('1 Baustein'):T('{n} Bausteine').replace('{n}',R.list.length)); };
  const draw=()=>{ R=o.run(q,ty); shown=0; L.innerHTML=''; L.scrollTop=0; chipSync();
    if(R.list.length) more();
    else { L.innerHTML=o.empty(R,q,ty); const rs=L.querySelector('.qsreset'); if(rs) rs.onclick=()=>reset(); }
    say(); if(o.after) o.after(R); };
  // alle bisher gezeigten Zeilen neu zeichnen, Scrollstand halten (z. B. Grenze erreicht)
  const redraw=()=>{ const st=L.scrollTop, cnt=shown; L.innerHTML=''; shown=0; while(shown<cnt&&shown<R.list.length) more(); L.scrollTop=st; };
  const setTy=k=>{ ty=k; if(o.onTy) o.onTy(k); };
  const reset=()=>{ q=''; if(qi) qi.value=''; setTy(''); if(o.onQ) o.onQ(''); if(o.onReset) o.onReset(); draw(); if(qi) qi.focus(); };
  // Zeile mit Schluessel u nachladen (Bloecke) und liefern
  const find=u=>{ const s=o.sel+'[data-u="'+CSS.escape(u)+'"]'; let g=0; while(!L.querySelector(s)&&shown<R.list.length&&g++<50) more(); return L.querySelector(s); };
  // Tastatur: ↓ aus der Suche in die Liste, ↑/↓/Pos1/Ende in der Liste, ↑ am Anfang zurueck in die Suche,
  // Enter in der Suche bei genau einem Treffer. Liefert true, wenn die Taste verarbeitet wurde.
  const nav=e=>{
    if(e.key==='Enter'&&qi&&e.target===qi){ const bs=items(); if(bs.length===1&&shown>=R.list.length){ e.preventDefault(); bs[0].click(); return true; } return false; }
    const inL=e.target.closest&&e.target.closest(o.sel);
    if(!((e.key==='ArrowDown'&&qi&&e.target===qi)||(inL&&L.contains(inL)&&['ArrowDown','ArrowUp','Home','End'].indexOf(e.key)>=0))) return false;
    let bs=items(); if(!bs.length) return false; e.preventDefault();
    const go=b=>{ b.focus(); b.scrollIntoView({block:'nearest'}); };
    if(e.target===qi){ go(bs[0]); return true; }
    if(e.key==='End'){ while(shown<R.list.length) more(); bs=items(); go(bs[bs.length-1]); return true; }
    if(e.key==='Home'){ go(bs[0]); return true; }
    const i=bs.indexOf(e.target), j=i+(e.key==='ArrowDown'?1:-1);
    if(j<0){ if(qi) qi.focus(); return true; } if(j>=bs.length&&shown<R.list.length){ more(); bs=items(); }
    if(bs[j]) go(bs[j]); return true; };
  L.addEventListener('focusin',e=>{ const b=e.target.closest(o.sel); if(b){ foc=b.dataset.u; roving(); } });
  // Eingabe bei grossen Listen kurz entprellen
  let qt=0; if(qi) qi.oninput=()=>{ q=qi.value; if(o.onQ) o.onQ(q); clearTimeout(qt); if((o.n||0)>200) qt=setTimeout(()=>{ if(L.isConnected) draw(); },120); else draw(); };
  if(o.chips){ o.chips.querySelectorAll('[data-qt]').forEach(b=>b.onclick=()=>{ setTy(b.dataset.qt); b.scrollIntoView({block:'nearest',inline:'nearest'}); draw(); });
    // Mausrad scrollt die Chip-Reihe am Desktop seitlich
    const ch=o.chips; ch.addEventListener('wheel',e=>{ if(Math.abs(e.deltaY)>Math.abs(e.deltaX)&&ch.scrollWidth>ch.clientWidth){ e.preventDefault(); ch.scrollLeft+=e.deltaY; } },{passive:false}); }
  return {draw, redraw, more, items, roving, nav, reset, find, setFoc:u=>{ foc=u; },
    R:()=>R, shown:()=>shown, q:()=>q, ty:()=>ty, stop:()=>{ if(io) io.disconnect(); }};
}
// Leerzustand einer gefilterten Liste (Standard: „Kein Baustein passt zu „x“.“, Filter nennen, passender Zuruecksetzen-Knopf)
// tn = Namen der aktiven Filter (Chip, Raum …), noQ = Text ohne Suchwort
function pickEmpty(q, tn, noQ, cls, noBtn){ q=q.trim();
  return leerHtml(esc(q?T('Kein Baustein passt zu „{q}“.').replace('{q}',q)+(tn?' '+T('Filter: {t}.').replace('{t}',tn):''):noQ),
    noBtn?'':'<button type="button" class="minibtn qsreset">'+(q&&tn?T('Suche und Filter zurücksetzen'):q?T('Suche zurücksetzen'):T('Filter zurücksetzen'))+'</button>',true,cls); }
function ctlPick(o){
  const multi=o.multi!==false, max=o.max||999, all=o.list||[];
  const inAll=new Set(all.map(c=>c.uuid)), locked=(o.sel||[]).filter(u=>inAll.has(u));
  const ck=c=>(o.chip&&o.chip(c))||['',''], tl=c=>T((o.tlabel&&o.tlabel(c))||ck(c)[1]||c.type);
  const idx=pickIdx(all,{chip:o.chip, chipOrder:o.chipOrder, tlabel:tl});
  const rec=pickRecent().filter(u=>inAll.has(u)), RK=PICK_RK;
  let add=[];
  const prev=document.activeElement;
  const ov=document.createElement('div'); ov.className='wzov qspick'+(multi?'':' single');
  ov.setAttribute('role','dialog'); ov.setAttribute('aria-modal','true'); ov.setAttribute('aria-labelledby','qsTi');
  if(o.hint) ov.setAttribute('aria-describedby','qsHint');
  const chipsH=pickChipsHtml(idx, rec.length>0, T('Typ'));
  ov.innerHTML='<div class="wzbox" tabindex="-1"><div class="wzhd qshd"><div class="qsti"><b id="qsTi">'+esc(o.title||T('Baustein hinzufügen'))+'</b>'+
      (o.ctx?'<small>'+esc(o.ctx)+'</small>':'')+'</div><span class="wzstep qspn"></span>'+
      '<button type="button" class="wzx" aria-label="'+esc(T('Schließen'))+'">✕</button></div>'+
    '<div class="wzbody"><input type="search" class="qsq" placeholder="'+esc(T('Name, Raum oder Typ suchen …'))+'" aria-label="'+esc(T('Name, Raum oder Typ suchen …'))+'" autocomplete="off">'+
      chipsH+(o.hint?'<div class="qshint" id="qsHint">'+esc(o.hint)+'</div>':'')+
      '<div class="qsplist" role="'+(multi?'group':'radiogroup')+'" aria-labelledby="qsTi"></div><div class="qssr" role="status" aria-live="polite"></div></div>'+
    '<div class="wzft">'+(multi?'<button type="button" class="btn ghost qscancel">'+T('Abbrechen')+'</button><button type="button" class="btn qsok">'+T('Übernehmen')+'</button>'
      :'<button type="button" class="btn ghost qscancel">'+T('Abbrechen')+'</button>')+'</div></div>';
  document.body.appendChild(ov);
  const L=ov.querySelector('.qsplist'), qi=ov.querySelector('.qsq'), ok=ov.querySelector('.qsok');
  // ---- Verlauf (Browser-Zurueck / Zurueck-Geste): gemeinsame Logik dlgHist ----
  const H=dlgHist({alive:()=>ov.isConnected, dirty:()=>multi&&add.length>0, close:()=>close(),
    ask:()=>dlgAsk(T('Auswahl verwerfen?'),T('Die neu gewählten Bausteine werden nicht übernommen.'),T('Verwerfen'),true,T('Weiter auswählen'))});
  const leave=H.leave;
  const close=()=>{ if(!ov.isConnected) return; ov.remove(); document.removeEventListener('keydown',key,true); V.stop();
    try{ if(prev&&prev.isConnected&&prev.focus) prev.focus(); }catch(e){} };
  const tryClose=H.tryClose;
  const n=()=>locked.length+add.length;
  const rowH=(x,R)=>{ const c=x.c, sub=R.flat?idx.sub(c):'';
    const nmH='<span class="qsnm">'+hyHtml(c.name,hlRanges(c.name,R.terms))+'</span>'+(sub?'<span class="qsrm">'+hyHtml(sub,hlRanges(sub,R.terms))+'</span>':'');
    if(!multi){ const on=c.uuid===o.cur;
      return '<button type="button" class="qspi'+(on?' on':'')+'" data-u="'+esc(c.uuid)+'" role="radio" aria-checked="'+on+'" tabindex="-1"><span class="qsrad" aria-hidden="true"></span>'+
        '<span class="qspn2">'+nmH+'</span><small>'+esc(tl(c))+'</small></button>'; }
    const lk=locked.indexOf(c.uuid)>=0, on=lk||add.indexOf(c.uuid)>=0, full=!on&&n()>=max;
    return '<button type="button" class="qspi'+(on?' on':'')+(lk?' locked':'')+(full?' full':'')+'" data-u="'+esc(c.uuid)+'"'+(lk||full?' disabled':'')+' role="checkbox" aria-checked="'+on+'" tabindex="-1">'+
      '<span class="qschk" aria-hidden="true"></span><span class="qspn2">'+nmH+'</span><small>'+esc(lk?T('schon in der Liste'):full?T('Grenze erreicht'):tl(c))+'</small></button>'; };
  const head=()=>{ const k=n(); const e=ov.querySelector('.qspn');
    e.textContent=!multi?T('Antippen übernimmt'):o.max?k+'/'+max:String(k); e.classList.toggle('full',multi&&k>=max);
    if(ok){ ok.disabled=!add.length; } };
  const sayT=R=>(R.list.length===1?T('1 Baustein'):T('{n} Bausteine').replace('{n}',R.list.length))+(multi&&o.max?', '+T('{a} von {b} gewählt').replace('{a}',n()).replace('{b}',max):'');
  const V=pickView({L, qi, SR:ov.querySelector('.qssr'), chips:ov.querySelector('.qschips'), n:all.length, foc:'',
    run:(q,ty)=>idx.run(q,ty,{rec}), row:rowH, grp:x=>x.c.roomName||T('Ohne Raum'), sel:'.qspi:not(:disabled)', say:sayT,
    empty:(R,q,ty)=>{ if(!all.length) return leerHtml(esc(o.empty||T('Keine Treffer.')));
      const tn=ty===RK?T('Zuletzt'):idx.lbl[ty]?T(idx.lbl[ty]):''; return pickEmpty(q,tn,T('Keine Bausteine vom Typ {t}.').replace('{t}',tn),'qsnone'); },
    after:()=>head()});
  // Ein Tipp schaltet nur die eine Zeile um; neu gezeichnet wird nur beim Erreichen/Verlassen der Grenze
  L.addEventListener('click',e=>{ const b=e.target.closest('.qspi'); if(!b||b.disabled) return; const u=b.dataset.u; V.setFoc(u);
    if(!multi){ pickRecentAdd([u]); leave(()=>{ if(o.onPick) o.onPick(u); }); return; }
    const i=add.indexOf(u), wasFull=n()>=max; if(i>=0) add.splice(i,1); else if(n()<max) add.push(u); else return;
    if(wasFull!==(n()>=max)){ V.redraw(); const nb=L.querySelector('.qspi[data-u="'+CSS.escape(u)+'"]'); if(nb) nb.focus(); }
    else { const on=add.indexOf(u)>=0; b.classList.toggle('on',on); b.setAttribute('aria-checked',on); }
    V.roving(); head(); ov.querySelector('.qssr').textContent=sayT(V.R()); });
  const key=e=>{ if(!ov.isConnected||H.asking()) return;
    if(e.key==='Escape'){ e.preventDefault(); e.stopPropagation(); tryClose(); return; }
    if(V.nav(e)) return;
    if(e.key==='Tab'){ const f=[...ov.querySelectorAll('button:not(:disabled),input')].filter(x=>x.tabIndex>=0&&x.offsetParent!==null); if(!f.length) return;
      const a=f[0], z=f[f.length-1];
      if(e.shiftKey&&(document.activeElement===a||!ov.contains(document.activeElement))){ e.preventDefault(); z.focus(); }
      else if(!e.shiftKey&&(document.activeElement===z||!ov.contains(document.activeElement))){ e.preventDefault(); a.focus(); } } };
  document.addEventListener('keydown',key,true);
  ov.querySelector('.wzx').onclick=tryClose; ov.querySelector('.qscancel').onclick=tryClose;
  if(ok) ok.onclick=()=>{ const a=add.slice(); if(!a.length) return; pickRecentAdd(a); leave(()=>{ if(o.onOk) o.onOk(a); }); };
  V.draw();
  // Einzelauswahl: aktuellen Baustein nachladen und sichtbar machen
  if(!multi&&o.cur&&inAll.has(o.cur)){ V.setFoc(o.cur); const cb=V.find(o.cur); V.roving();
    if(cb) requestAnimationFrame(()=>{ const r=cb.getBoundingClientRect(), lr=L.getBoundingClientRect(); L.scrollTop+=r.top-lr.top-(lr.height-r.height)/2; }); }
  // Autofokus nur am Desktop (am Handy klappt sonst sofort die Tastatur auf)
  setTimeout(()=>{ if(!ov.isConnected) return; if(matchMedia('(min-width:601px) and (pointer:fine)').matches) qi.focus(); else ov.querySelector('.wzbox').focus(); },30);
  return ov;
}
// Panel, dessen Dashboard globale Standardansicht ist (Vorlage fuer neue Panels)
function dashStdId(){ return Object.keys(PANELS).find(id=>id!=='__global__'&&PANELS[id]&&PANELS[id].saver&&PANELS[id].saver.std&&(PANELS[id].saver.items||[]).length)||''; }
// Dashboard-Eigenschaften (statt Typ/Name/Symbol): Raster, Schliessen, Standardansicht
let dBarIcoFor='';   // Statusleiste: Baustein, dessen Symbolwaehler in der Detailkarte offen ist
let dBarIcoTab='builtin';   // zuletzt gewaehlte Quelle im Symbolwaehler
// Symbol eines Statusleisten-Bausteins wie im Panel: eigenes > Loxone-Symbol des Bausteins (iconUrl) > Ersatz je Typ
function barIcoHtml(c,ic){
  if(ic&&ic.src==='builtin') return svg(BICONS[ic.id]||BICONS.info);
  if(ic&&ic.src==='loxone') return '<span class="loxi" style="--u:url(\'/icon?p='+encodeURIComponent(ic.p)+'\')"></span>';
  if(ic&&ic.src==='loxlib') return '<span class="loxi" style="--u:url(\'/loxlib?n='+encodeURIComponent(ic.name)+'\')"></span>';
  if(c&&c.iconUrl) return '<span class="loxi" style="--u:url(\''+esc(c.iconUrl)+'\')"></span>';   // wie im Panel: Loxone-Symbol des Bausteins
  return svg(BICONS[stDefIco(c)]||BICONS.info); }
// Standardsymbol je Typ wie im Panel (status_chip in webvisu.py)
function stDefIco(c){ return ({WindowMonitor:'window',Alarm:'shield',CentralAlarm:'shield',SmokeAlarm:'alarm'})[(c||{}).type]||'info'; }
let dBarOpen=false;   // Haken "Statusleiste" gesetzt, aber noch nichts gewaehlt
let dPropsOpen=false;
let dBarBox=false;   // Unterabschnitt "Statusleiste" in den Dashboard-Einstellungen aufgeklappt
let tPropsOpen=false;    // Block "Tab-Einstellungen" aufgeklappt    // Block "Dashboard-Einstellungen" aufgeklappt   // Bausteinauswahl der Statusleiste aufgeklappt
// Kurzinfo im Faltkopf (Guide: Werte in Feldnamen, Reihenfolge wie im Inhalt): „2 × 2 · Schließen: ✕ + Wischen ↑↓ · Statusleiste 2/6 · Standard für neue Panels“
function dashSum(g,ex,nBar,std){
  const sw=SV_EXITS.slice(1).filter(e=>ex.indexOf(e[0])>=0).map(e=>e[2]).join('');
  const cl=[ex.indexOf('x')>=0?'✕':'', sw?T('Wischen {r}').replace('{r}',sw):''].filter(Boolean).join(' + ')||T('Tippen');
  return [g+' × '+g, T('Schließen: {v}').replace('{v}',cl), nBar!=null?T('Statusleiste {n}').replace('{n}',nBar+'/6'):T('Statusleiste aus'),
    std?T('Standard für neue Panels'):''].filter(Boolean).join(' · ');
}
function renderDashProps(p){
  const box=$('#tbProps'), sv=p.saver||{}, ex=sv.exit||[], g=svGrid(p), two=tbDashPages(p)===2;
  const barOn=dBarOpen||(sv.bar||[]).length>0;
  box.innerHTML='<div class="dpwrap'+(dPropsOpen?' open':'')+'"><button type="button" class="dphd" aria-expanded="'+(dPropsOpen?'true':'false')+'" aria-controls="dPropsBody"><span>'+T('Dashboard-Einstellungen')+'</span>'+
      '<small>'+dashSum(g,ex,barOn?(sv.bar||[]).length:null,sv.std)+'</small>'+
      '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg></button>'+
    '<div class="dpbody" id="dPropsBody"><div'+(dPropsOpen?'':' inert')+'><div class="tbprops dashprops">'+
    '<div class="field dgridf" role="group" aria-labelledby="dGridLbl"><span class="lbl" id="dGridLbl">'+T('Raster')+'</span><div class="seg dseg">'+
      '<button type="button" class="minibtn'+(g===3?' on':'')+'" data-dgrid="3" aria-pressed="'+(g===3)+'">3 × 3</button>'+
      '<button type="button" class="minibtn'+(g===2?' on':'')+'" data-dgrid="2" aria-pressed="'+(g===2)+'">2 × 2</button></div>'+
      '<div class="hint">'+(two?T('Zwei Hälften'):T('Eine Hälfte'))+'</div>'+
      // Zugehoeriger Schalter: steht unter dem Bedienelement, ohne eigene Ueberschrift
      '<label class="chk mt12"><input type="checkbox" id="dStd" aria-describedby="dStdHint"'+(sv.std?' checked':'')+((sv.items||[]).length?'':' disabled')+'> <span>'+T('Als Standard für neue Panels verwenden')+'</span></label>'+
      '<div class="hint" id="dStdHint">'+((sv.items||[]).length?T('Neue Panels starten mit diesem Dashboard. Nur ein Dashboard kann Standard sein.'):T('Ziehe zuerst Widgets ins Dashboard.'))+
        (()=>{ const o=dashStdId(); return (o&&o!==cur)?' '+T('Derzeit Standard:')+' „'+esc((PANELS[o]||{}).title||o)+'“.':''; })()+'</div></div>'+
    // Dashboard schliessen: ✕-Knopf als eigene Haekchenzeile, darunter "Wischen" als 2×2-Richtungswahl (Datenformat exit unveraendert)
    (()=>{ const it=([k,l,ar])=>'<label class="apit"><input type="checkbox" data-exit="'+k+'"'+(k==='x'?' aria-label="'+esc(T('Schließen-Knopf oben rechts'))+'"':'')+(ex.indexOf(k)>=0?' checked':'')+'><span class="apdir">'+(ar?'<i aria-hidden="true">'+ar+'</i>':'')+esc(T(l))+'</span></label>';
      return '<div class="field dexits" role="group" aria-labelledby="dExLbl"><span class="lbl" id="dExLbl">'+T('Dashboard schließen')+'</span>'+
        it(SV_EXITS[0])+'<span class="fsub" id="dSwLbl">'+T('Wischen')+'</span>'+
        '<div class="apgrid" role="group" aria-labelledby="dSwLbl">'+SV_EXITS.slice(1).map(it).join('')+'</div>'+
        '<div class="hint">'+T('Ohne Haken schließt nur ein Tipp auf eine freie Stelle.')+'</div></div>'; })()+
    '<div class="field damb" role="group" aria-labelledby="dAmbLbl"><span class="lbl" id="dAmbLbl">'+T('Farbstimmung')+'</span>'+
      '<p class="fhelp">'+T('„Nach Tageslicht“: morgens leicht hell, mittags hell, abends dunkler, nachts dunkel (Sonnenzeiten vom Miniserver). „Nach Außentemperatur“: kalt blau, mild grün, warm gelb, heiß orange bis rot; ohne Wetterdaten bleiben die Design-Farben. „Eigenes Bild“ zeigt ein hochgeladenes Foto als Hintergrund.')+'</p>'+
      [['ambBg',T('Hintergrund')],['ambClock',T('Uhrzeit')]].map(([k,l])=>
        '<div class="dambrow"><label for="dAmb_'+k+'">'+l+'</label><select id="dAmb_'+k+'" data-amb="'+k+'">'+
        [['',T('Design-Farben')],['light',T('Nach Tageslicht')],['temp',T('Nach Außentemperatur')]].concat(k==='ambBg'?[['image',T('Eigenes Bild')]]:[]).map(([v,t])=>
          '<option value="'+v+'"'+(((p.ui||{})[k]||'')===v?' selected':'')+'>'+t+'</option>').join('')+'</select></div>').join('')+
      ((p.ui||{}).ambBg==='image'?'<div class="dbgimg" id="dBgImg"><span class="dbgthumb" id="dBgThumb" aria-hidden="true"></span>'+
        '<button type="button" class="minibtn" id="dBgPick" data-live="1">'+T('Bild wählen …')+'</button><input type="file" id="dBgFile" accept="image/jpeg,image/png,image/webp" hidden data-live="1" tabindex="-1">'+
        rmBtn('id="dBgDel" data-live="1" hidden','',false,T('Hintergrundbild entfernen'))+'</div>'+
        '<div class="hint">'+T('JPG, PNG oder WebP, höchstens 12 MB. Wird sofort hochgeladen. Querformat passt am besten.')+'</div>':'')+'</div>'+
    // Statusleiste: Unterabschnitt im Faltblock, volle Breite, standardmaessig zu; Schalter als erste Zeile im Inhalt
    '<div class="field dbar dbarbox'+(dBarBox?' open':'')+'"><button type="button" class="dbarhd" id="dBarHd" aria-expanded="'+(dBarBox?'true':'false')+'" aria-controls="dBarBody">'+
      '<span>'+T('Statusleiste')+'<small>'+(barOn?(sv.bar||[]).length+'/6':T('aus'))+'</small></span>'+
      '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg></button>'+
      '<div class="dbarbody" id="dBarBody" role="region" aria-labelledby="dBarHd"><div'+(dBarBox?'':' inert')+'>'+
      '<label class="chk"><input type="checkbox" id="dBarOn"'+(barOn?' checked':'')+'> <span>'+T('Oben im Dashboard anzeigen')+'</span></label>'+
      (barOn?sbListHTML(sv.bar,{id:'dBar',max:6,lbl:T('Statusleiste'),icons:true,ics:sv.barIcons,show:sv.barShow,icoFor:dBarIcoFor,det:(()=>{
        const u=dBarIcoFor, c=u&&(sv.bar||[]).indexOf(u)>=0&&sbCtl(u); if(!c) return '';
        const tb=(k,l)=>'<span class="itab'+(dBarIcoTab===k?' on':'')+'" data-bsrc="'+k+'">'+l+'</span>';
        return '<div id="dBarIcoPick" class="tbicopick sbpick">'+
          (stIsText(c)?'<label class="chk" title="'+esc(T('Loxone-Statussymbol statt festem Symbol'))+'"><input type="checkbox" data-bsl'+((((sv.barShow||{})[u])||{}).lox?' checked':'')+'> <span>'+T('Loxone-Statussymbol verwenden')+'</span></label>':'')+
          '<div class="itabs">'+tb('builtin',T('Mitgeliefert'))+tb('loxone','Loxone')+(((META.icons||{}).loxlib)?tb('loxlib',T('Bibliothek')):'')+
          '</div><div class="ipick" id="dBarIpick"></div></div>'; })()}):'')+
      '<div class="hint">'+T('Die Symbole stehen oben und bleiben neutral, bis etwas passiert.')+'</div></div></div></div>'+
    '</div></div></div></div>';
  { const hd=box.querySelector('.dphd'); hd.onclick=()=>{ const w=hd.parentNode; dPropsOpen=!w.classList.contains('open');
      w.classList.toggle('open',dPropsOpen); hd.setAttribute('aria-expanded',dPropsOpen?'true':'false'); w.querySelector('.dpbody>div').inert=!dPropsOpen; }; }
  { const hd=$('#dBarHd'); if(hd) hd.onclick=()=>{ const w=hd.parentNode; dBarBox=!w.classList.contains('open');
      w.classList.toggle('open',dBarBox); hd.setAttribute('aria-expanded',dBarBox?'true':'false'); w.querySelector('.dbarbody>div').inert=!dBarBox; }; }
  const items=()=>tbEff[DK]||tbDashLoad(p);
  box.querySelectorAll('[data-dgrid]').forEach(b=>b.onclick=()=>{ const ng=+b.dataset.dgrid; if(ng===g) return;
    undoable(p, T('Raster auf {n} × {n} umgestellt.').replace(/\{n\}/g,ng), ()=>{
      const s2=svCfg(p), cur0=items(); s2.grid=ng; s2.items=[];
      tbEff[DK]=gridReflow(cur0, tbDashPages(p)*ng, ng, ng, t=>gridSizes(t,ng,false));
      tbHist[DK]=[]; delete tbLast[DK]; tbSel=-1; tbCommit(p); renderTabList(p); }); });
  // Statusleiste: Liste der Gewaehlten (bar), Anzeige je Status-Baustein (barShow), eigenes Symbol (barIcons) - Datenformat unveraendert
  const barFocus=f=>sbFocus('dBar',f);
  sbListBind($('#dBar'), {max:6, ctx:T('Statusleiste · Dashboard'), get:()=>((p.saver||{}).bar||[]).slice(), set:(ids,f)=>{ const s2=svCfg(p);
    if(ids.length) s2.bar=ids; else delete s2.bar;
    if(s2.barIcons){ Object.keys(s2.barIcons).forEach(u=>{ if((s2.bar||[]).indexOf(u)<0) delete s2.barIcons[u]; }); if(!Object.keys(s2.barIcons).length) delete s2.barIcons; }
    if(s2.barShow){ Object.keys(s2.barShow).forEach(u=>{ if((s2.bar||[]).indexOf(u)<0) delete s2.barShow[u]; }); if(!Object.keys(s2.barShow).length) delete s2.barShow; }
    if(dBarIcoFor&&(s2.bar||[]).indexOf(dBarIcoFor)<0) dBarIcoFor='';
    dBarOpen=true; markDirty(); renderDashProps(p); renderTabEditor(); barFocus(f); },
    redraw:f=>{ renderDashProps(p); barFocus(f); }, onSel:u=>{ if(dBarIcoFor!==u) dBarIcoFor=''; },
    snap:()=>{ const s2=svCfg(p); return JSON.stringify({i:s2.barIcons||null, s:s2.barShow||null}); },
    restore:j=>{ const s2=svCfg(p), v=JSON.parse(j); if(v.i) s2.barIcons=v.i; else delete s2.barIcons; if(v.s) s2.barShow=v.s; else delete s2.barShow; }});
  // Anzeige je Status-Baustein (barShow {uuid:{mode,lox}}); Standard (Symbol, fest) wird nicht gespeichert
  { const setShow=(u,fn)=>{ const s2=svCfg(p); s2.barShow=s2.barShow||{}; const e=s2.barShow[u]||{mode:'icon',lox:false}; fn(e);
      if(e.mode==='icon'&&!e.lox) delete s2.barShow[u]; else s2.barShow[u]=e; if(!Object.keys(s2.barShow).length) delete s2.barShow; markDirty(); };
    box.querySelectorAll('[data-bsm]').forEach(b=>b.onclick=()=>{ setShow(b.dataset.bs,e=>{ e.mode=b.dataset.bsm; });
      b.parentNode.querySelectorAll('[data-bsm]').forEach(x=>{ x.classList.toggle('on',x===b); x.setAttribute('aria-checked',x===b?'true':'false'); x.tabIndex=x===b?0:-1; });
      const sm=box.querySelector('#dBar .sbchip.on small'); if(sm) sm.textContent=T(SB_MODE[b.dataset.bsm]); });
    // Radiogruppe: ein Tab-Stopp, Pfeiltasten waehlen (Roving-Tabindex)
    box.querySelectorAll('[data-bsm]').forEach(b=>b.onkeydown=e=>{ const l=[...b.parentNode.querySelectorAll('[data-bsm]')], i=l.indexOf(b);
      const t=e.key==='ArrowRight'||e.key==='ArrowDown'?i+1:e.key==='ArrowLeft'||e.key==='ArrowUp'?i-1:e.key==='Home'?0:e.key==='End'?l.length-1:null;
      if(t===null) return; e.preventDefault(); const nb=l[(t+l.length)%l.length]; nb.click(); nb.focus(); });
    const l=box.querySelector('[data-bsl]'); if(l) l.onchange=()=>setShow(dBarIcoFor,e=>{ e.lox=l.checked; }); }
  // Eigenes Symbol des gewaehlten Bausteins (gleicher Waehler wie bei den Tabs), klappt in der Detailkarte auf
  { const su=()=>sbSel.dBar||'';
    const tgt=()=>({box:'dBarIpick', get:()=>((svCfg(p).barIcons)||{})[su()],
      set:ic=>{ const u=su(), s2=svCfg(p); s2.barIcons=s2.barIcons||{}; if(ic) s2.barIcons[u]=ic; else delete s2.barIcons[u];
        if(!Object.keys(s2.barIcons).length) delete s2.barIcons; markDirty();
        const ih=barIcoHtml(sbCtl(u)||{},(s2.barIcons||{})[u]); box.querySelectorAll('#dBar .sbchip.on .tbico,#dBar .sbdico .tbico').forEach(x=>x.innerHTML=ih);
        const sd=$('#dBarIcoStd'); if(sd) sd.disabled=!ic; const hs=box.querySelector('#dBar .sbstd'); if(hs) hs.hidden=!!ic; }});
    box.querySelectorAll('[data-sic]').forEach(b=>b.onclick=()=>{ const u=b.dataset.sic; dBarIcoFor=(dBarIcoFor===u)?'':u; renderDashProps(p);
      const nb=box.querySelector('[data-sic]'); if(nb) nb.focus();
      const pk=$('#dBarIcoPick'); if(pk) pk.scrollIntoView({block:'nearest',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'}); });
    box.querySelectorAll('[data-bsrc]').forEach(t=>t.onclick=()=>{ box.querySelectorAll('[data-bsrc]').forEach(x=>x.classList.remove('on'));
      t.classList.add('on'); dBarIcoTab=t.dataset.bsrc; renderIconPick(dBarIcoTab,tgt()); });
    { const sd=$('#dBarIcoStd'); if(sd) sd.onclick=()=>{ tgt().set(null); if($('#dBarIpick')) renderIconPick(dBarIcoTab,tgt()); const nb=box.querySelector('[data-sic]'); if(nb) nb.focus(); }; }
    if(dBarIcoFor && $('#dBarIpick') && !$('#dBarIpick').children.length) renderIconPick(dBarIcoTab,tgt()); }
  { const on=$('#dBarOn'); if(on) on.onchange=()=>{ if(on.checked){ dBarOpen=true; }
      else { dBarOpen=false; const s2=svCfg(p); if(s2.bar){ const old=JSON.stringify({b:s2.bar,i:s2.barIcons||null,s:s2.barShow||null}), n=s2.bar.length;
        delete s2.bar; delete s2.barIcons; delete s2.barShow; if(!s2.items.length&&!s2.exit.length) delete p.saver; markDirty();
        // Ausschalten entfernt die Bausteine im Entwurf: Rueckgaengig nach Standard
        snack((n===1?T('Statusleiste mit 1 Baustein ausgeschaltet. Wirksam nach dem Speichern.'):T('Statusleiste mit {n} Bausteinen ausgeschaltet. Wirksam nach dem Speichern.').replace('{n}',n)), ()=>{ const v=JSON.parse(old), s3=svCfg(p);
          s3.bar=v.b; if(v.i) s3.barIcons=v.i; if(v.s) s3.barShow=v.s; dBarOpen=true; markDirty(); renderDashProps(p); renderTabEditor(); const c=$('#dBarOn'); if(c) c.focus(); }); } }
      renderDashProps(p); renderTabEditor(); const c=$('#dBarOn'); if(c) c.focus(); }; }
  box.querySelectorAll('[data-amb]').forEach(sel=>sel.onchange=()=>{ p.ui=p.ui||{};
    if(sel.value) p.ui[sel.dataset.amb]=sel.value; else delete p.ui[sel.dataset.amb]; markDirty();
    if(sel.dataset.amb==='ambBg') renderDashProps(p); });
  // Eigenes Hintergrundbild: Vorschau, Hochladen/Entfernen wirken sofort (wie Klingelton)
  { const th=$('#dBgThumb'), fi=$('#dBgFile'), del=$('#dBgDel'), pk=$('#dBgPick'); if(pk&&fi) pk.onclick=()=>fi.click();
    const show=url=>{ if(th) th.style.backgroundImage=url?'url("'+url+'")':''; if(th) th.classList.toggle('empty',!url); if(del) del.hidden=!url; };
    if(th){ fetch('/api/panel/bg?panel='+encodeURIComponent(cur)).then(r=>r.json()).then(j=>show(j.url||'')).catch(()=>show('')); }
    if(fi) fi.onchange=async()=>{ const f=fi.files&&fi.files[0]; if(!f) return; const fd=new FormData(); fd.append('file',f);
      try{ const j=await (await fetch('/api/panel/bg?panel='+encodeURIComponent(cur),{method:'POST',body:fd})).json();
        if(j.ok){ show(j.url); snack(T('Hintergrundbild gespeichert.')); } else snack(fehlerText(T('Hochladen fehlgeschlagen.'),j)); }catch(e){ snack(fehlerText(T('Hochladen fehlgeschlagen.'),e)); } fi.value=''; };
    if(del) del.onclick=async()=>{ if(!(await dlgAsk(T('Hintergrundbild entfernen?'),T('Das Bild wird vom Server gelöscht.'),T('Entfernen'),true))) return; try{ await fetch('/api/panel/bg?panel='+encodeURIComponent(cur)+'&delete=1',{method:'POST'}); show(''); snack(T('Hintergrundbild entfernt.')); }catch(e){} }; }
  box.querySelectorAll('[data-exit]').forEach(cb=>cb.onchange=()=>{ const s2=svCfg(p);
    s2.exit=SV_EXITS.map(e=>e[0]).filter(k=>box.querySelector('[data-exit="'+k+'"]').checked);
    s2.items=s2.items||[]; if(!s2.items.length && !s2.exit.length && !(s2.bar||[]).length) delete p.saver; markDirty();
    const sv2=p.saver||{}, hs=box.querySelector('.dphd small');   // Kurzinfo im Kopf mitfuehren (kein Neuzeichnen: Fokus bleibt)
    if(hs) hs.textContent=dashSum(g,sv2.exit||[],(dBarOpen||(sv2.bar||[]).length)?(sv2.bar||[]).length:null,sv2.std); });
  { const sd=$('#dStd'); if(sd) sd.onchange=()=>{
    if(sd.checked){ Object.keys(PANELS).forEach(id=>{ const q=PANELS[id]; if(q&&q.saver&&q.saver.std) delete q.saver.std; }); svCfg(p).std=true; }
    else if(p.saver) delete p.saver.std;
    markDirty(); renderDashProps(p); }; }
}
function renderTabProps(p){
  const box=$('#tbProps'); if(!box) return;
  const k=tbTab; if(!k){ box.innerHTML=''; return; }
  if(k===DK){ renderDashProps(p); return; }
  const i=p.tabs.indexOf(k), ty=tbType(k), g=tbGrid(p,k);
  const rooms=(META.tabs||[]).filter(t=>t.room), cats=(META.tabs||[]).filter(t=>t.cat);
  const opts=list=>list.map(t=>'<option value="'+esc(t.tab)+'"'+(t.tab===k?' selected':'')+'>'+esc(t.label)+'</option>').join('');
  const tyL=(TB_TYPES.find(x=>x[0]===ty)||[,''])[1];
  box.innerHTML='<div class="dpwrap'+(tPropsOpen?' open':'')+'"><button type="button" class="dphd" aria-expanded="'+(tPropsOpen?'true':'false')+'" aria-controls="tPropsBody"><span>'+T('Tab-Einstellungen')+'</span>'+
      '<small>'+[T(tyL), tbIsLayout(k)?g+' × '+g:''].filter(Boolean).join(' · ')+'</small>'+
      '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg></button>'+
    '<div class="dpbody" id="tPropsBody"><div'+(tPropsOpen?'':' inert')+'><div class="tbprops">'+
    '<div class="field"><label class="lbl">'+T('Typ')+'</label><select id="tbType">'+
      TB_TYPES.map(([v,l])=>'<option value="'+v+'"'+(v===ty?' selected':'')+'>'+T(l)+'</option>').join('')+'</select></div>'+
    (ty==='room'?'<div class="field"><label class="lbl">'+T('Raum')+'</label><select id="tbRef">'+opts(rooms)+'</select></div>'
     :ty==='cat'?'<div class="field"><label class="lbl">'+T('Kategorie')+'</label><select id="tbRef">'+opts(cats)+'</select></div>'
     :(ty==='free'||ty==='raeume'||ty==='kategorien'||ty==='zentral')?'<div class="field"><label class="lbl">'+T('Name')+'</label><input type="text" id="tbName" maxlength="24" value="'+esc(tbLabel(p,k))+'"></div>':'')+
    '<div class="field"><label class="lbl">'+T('Symbol')+'</label><button type="button" class="tbicobtn" id="tbIcoBtn">'+
      '<span class="tbico">'+tbIconHtml(p,k)+'</span>'+T((p.tabIcons||{})[k]?'ändern':'Standard · ändern')+'</button></div>'+
    (tbIsLayout(k)?'<div class="field"><label class="lbl">'+T('Raster')+'</label><div class="seg" style="display:flex;gap:4px">'+
      '<button type="button" class="minibtn'+(g===3?' on':'')+'" data-tbgrid="3">3 × 3</button>'+
      '<button type="button" class="minibtn'+(g===2?' on':'')+'" data-tbgrid="2">2 × 2</button></div></div>':'')+
    '</div>'+
    '<div id="tbIcoPick" class="tbicopick"'+(tbIconOpen?'':' hidden')+'><div class="itabs">'+
      '<span class="itab on" data-tsrc="builtin">'+T('Mitgeliefert')+'</span>'+
      '<span class="itab" data-tsrc="loxone">Loxone</span>'+
      (((META.icons||{}).loxlib)?'<span class="itab" data-tsrc="loxlib">'+T('Bibliothek')+'</span>':'')+
    '</div><div class="ipick" id="tbIpick"></div></div></div></div></div>';
  { const hd=box.querySelector('.dphd'); hd.onclick=()=>{ const w=hd.parentNode; tPropsOpen=!w.classList.contains('open');
      w.classList.toggle('open',tPropsOpen); hd.setAttribute('aria-expanded',tPropsOpen?'true':'false'); w.querySelector('.dpbody>div').inert=!tPropsOpen; }; }
  const redo=()=>{ markDirty(); renderTabList(p); };
  const dropLay=o=>{ if(p.tabs.indexOf(o)<0){ if(p.layouts) delete p.layouts[o]; if(p.tabIcons) delete p.tabIcons[o]; delete tbEff[o]; delete tbHist[o]; delete tbLast[o]; delete tbLoadErr[o]; } };
  const setKey=nk=>{ if(p.tabs.indexOf(nk)>=0 && nk!==k){ snack(T('Dieser Tab ist schon vorhanden. Wähle einen anderen.')); renderTabProps(p); return; }
    p.tabs[i]=nk; dropLay(k); tbTab=nk; tbSel=-1; redo(); };
  $('#tbType').onchange=e=>{ const v=e.target.value, fr=l=>(l.find(t=>p.tabs.indexOf(t.tab)<0)||l[0]||{}).tab;
    const nk = v==='free' ? tbNewId(p) : v==='room' ? fr(rooms) : v==='cat' ? fr(cats) : tbMultiKey(p,v);
    if(!nk){ snack(T('In Loxone gibt es dafür keine Einträge. Prüfe Räume und Kategorien in Loxone Config.')); renderTabProps(p); return; } setKey(nk); };
  const rf=$('#tbRef'); if(rf) rf.onchange=()=>setKey(rf.value);
  const nm=$('#tbName'); if(nm) nm.oninput=()=>{ const lay=tbLay(p,k), v=nm.value.trim(); if(v) lay.label=v; else delete lay.label; markDirty();
    const ch=$('#tbStrip').querySelector('.tbchip.on b'); if(ch) ch.textContent=v||tbLabel(p,k); const h=$('#tbEdHead'); if(h) h.textContent=T('Raster')+' · '+(v||tbLabel(p,k)); };
  const tgt={box:'tbIpick', get:()=>(p.tabIcons||{})[k], set:ic=>{ p.tabIcons=p.tabIcons||{}; if(ic) p.tabIcons[k]=ic; else delete p.tabIcons[k];
    markDirty(); const ch=$('#tbStrip').querySelector('.tbchip.on .tbico'); if(ch) ch.innerHTML=tbIconHtml(p,k);
    const bi=$('#tbIcoBtn .tbico'); if(bi) bi.innerHTML=tbIconHtml(p,k); }};
  $('#tbIcoBtn').onclick=()=>{ tbIconOpen=!tbIconOpen; $('#tbIcoPick').hidden=!tbIconOpen; if(tbIconOpen) renderIconPick('builtin',tgt); };
  box.querySelectorAll('[data-tsrc]').forEach(t=>t.onclick=()=>{ box.querySelectorAll('[data-tsrc]').forEach(x=>x.classList.remove('on'));
    t.classList.add('on'); renderIconPick(t.dataset.tsrc,tgt); });
  if(tbIconOpen) renderIconPick('builtin',tgt);
  box.querySelectorAll('[data-tbgrid]').forEach(b=>b.onclick=()=>{ const ng=+b.dataset.tbgrid; if(ng===g) return;
    const items=tbEff[k]||[];
    // zu breite Groessen (ueber beide Haelften) vorher aussortieren, sonst faellt das Widget weg
    const out=gridReflow(items, ng, 60, ng, t=>{ const sz=gridSizes(t,ng,true), fit=sz.filter(([w])=>w<=ng); return fit.length?fit:sz; });
    const lost=items.length-out.length;
    undoable(p, T('Raster auf {n} × {n} umgestellt.').replace(/\{n\}/g,ng)+(lost?' '+T('Ohne Platz entfallen: {n}.').replace('{n}',lost):''), ()=>{
      const lay=tbLay(p,k); lay.grid=ng;
      tbEff[k]=out; tbSel=-1; tbCommit(p); tbHist[k]=[]; renderTabList(p); }); });   // Verlauf passt nicht zum neuen Raster
}
// Seiten im Editor nebeneinander: Spalte = Seite*(g+1)+x (+1 Trennspalte je Seite)
