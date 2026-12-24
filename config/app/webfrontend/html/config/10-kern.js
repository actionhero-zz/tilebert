const $ = (s,r=document)=>r.querySelector(s);
let META=null, PANELS=Object.create(null), cur=null, dirty=false, tileSel=null;
// Panel-Kennungen, die als Schluessel von Object.prototype gelten (Deep Link #panel:constructor,
// #panel:__proto__ ...) - nie als Panel behandeln; der Server lehnt sie beim Speichern ebenfalls ab
const P_RESERVED=new Set(Object.getOwnPropertyNames(Object.prototype).concat(['__proto__','prototype']));
// PANELS ohne Prototyp fuehren: PANELS[id] liefert nur eigene Panels
function pDict(o){ const d=Object.create(null);
  Object.keys(o||{}).forEach(k=>{ if(!P_RESERVED.has(k)) d[k]=o[k]; }); return d; }
// Eigenes Panel (ohne __global__)? Fuer IDs aus Hash, Liste, Suche oder Eingabe
function pOwn(id){ return typeof id==='string' && id!=='__global__' && !P_RESERVED.has(id) && Object.prototype.hasOwnProperty.call(PANELS,id); }
// Kennung belegt oder unzulaessig (Assistent)
function pTaken(id){ return P_RESERVED.has(id) || Object.prototype.hasOwnProperty.call(PANELS,id); }
let rubric='overview', subPconf='tabs', subSet='loxone', subDev='list', subGlob='panels';
function svg(inner){return '<svg viewBox="0 0 24 24">'+inner+'</svg>';}
const BICONS = {
  folder:'<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  bulb:'<path d="M9 18h6"/><path d="M10 21h4"/><path d="M12 3a6 6 0 0 0-4 10.5c.7.8 1 1.4 1 2.5h6c0-1.1.3-1.7 1-2.5A6 6 0 0 0 12 3Z"/>',
  switch:'<rect x="3" y="7" width="18" height="10" rx="5"/><circle cx="8" cy="12" r="2.5"/>',
  mood:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5 19 19M19 5l-1.5 1.5M6.5 17.5 5 19"/>',
  central:'<path d="M3 11 12 4l9 7"/><path d="M5 10v9a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-9"/>',
  info:'<circle cx="12" cy="12" r="9"/><path d="M12 8h.01M11 12h1v4h1"/>',
  blind:'<rect x="4" y="4" width="16" height="16" rx="1"/><path d="M4 9h16M4 13h16M4 17h16"/>',
  up:'<path d="m6 15 6-6 6 6"/>', down:'<path d="m6 9 6 6 6-6"/>',
  stop:'<rect x="6" y="6" width="12" height="12" rx="2"/>',
  music:'<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
  vol:'<path d="M4 9v6h4l5 4V5L8 9z"/><path d="M16 8a5 5 0 0 1 0 8"/>',
  prev:'<path d="M6 6h2v12H6zM20 6v12l-9-6z"/>', next:'<path d="M16 6h2v12h-2zM4 6l9 6-9 6z"/>',
  play:'<path d="M8 5v14l11-7z"/>', pause:'<path d="M7 5h3v14H7zM14 5h3v14h-3z"/>',
  alarm:'<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.7 21a2 2 0 0 1-3.4 0"/>',
  gate:'<path d="M3 10 12 4l9 6v11H3z"/><path d="M6 21v-7h12v7"/><path d="M6 17.5h12"/>',
  thermo:'<path d="M14 14.76V5a2 2 0 0 0-4 0v9.76a4 4 0 1 0 4 0Z"/>',
  cam:'<rect x="2" y="6" width="14" height="12" rx="2"/><path d="m16 10 6-3v10l-6-3z"/>',
  window:'<rect x="4" y="4" width="16" height="16" rx="1"/><path d="M12 4v16M4 12h16"/>',
  fan:'<path d="M10.83 16.38a6.08 6.08 0 0 1-8.62-7l5.41 1.45a6.08 6.08 0 0 1 7-8.62l-1.45 5.41a6.08 6.08 0 0 1 8.62 7l-5.41-1.45a6.08 6.08 0 0 1-7 8.62l1.45-5.41Z"/><path d="M12 12v.01"/>',
  power:'<path d="M12 3v9"/><path d="M6.3 7.3a8 8 0 1 0 11.4 0"/>',
  shield:'<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z"/>',
  drop:'<path d="M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11z"/>',
  mailbox:'<path d="M22 17a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9.5C2 7 4 5 6.5 5H18a4 4 0 0 1 4 4z"/><path d="M15 9h3v2"/><path d="M6.5 5A4.5 4.5 0 0 1 11 9.5V19"/><path d="M6 10h1"/>',
  person:'<circle cx="12" cy="7" r="4"/><path d="M5.5 21a6.5 6.5 0 0 1 13 0"/>',
  people:'<circle cx="9" cy="7" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0"/><path d="M16 3.5a3.5 3.5 0 0 1 0 7"/><path d="M18.5 20a6.5 6.5 0 0 0-3-5.5"/>',
  home:'<path d="M3 11 12 4l9 7"/><path d="M5 10v10h14V10"/><path d="M10 20v-6h4v6"/>',
  door:'<path d="M6 21V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v17"/><path d="M3 21h18"/><path d="M14.5 12h.01"/>',
  lock:'<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
  bell:'<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>',
  trash:'<path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="m19 6-1 14H6L5 6"/>',
  plug:'<path d="M9 2v6M15 2v6"/><path d="M6 8h12v3a6 6 0 0 1-12 0z"/><path d="M12 17v5"/>',
  sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  moon:'<path d="M21 12.8A9 9 0 1 1 11.2 3 7 7 0 0 0 21 12.8z"/>',
  car:'<path d="M5 17h14v-5l-2-5H7l-2 5z"/><path d="M3 12h18"/><circle cx="7.5" cy="17" r="1.5"/><circle cx="16.5" cy="17" r="1.5"/>',
  leaf:'<path d="M11 20A7 7 0 0 1 4 13c0-6 7-9 16-9 0 9-3 16-9 16z"/><path d="M4 21c4-4 7-7 11-10"/>',
  bed:'<path d="M2 20v-8a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v8"/><path d="M2 17h20"/><path d="M6 10V7a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v3"/>',
  battery:'<rect x="2" y="7" width="18" height="10" rx="2"/><path d="M22 11v2M6 10v4M10 10v4"/>',
  flame:'<path d="M12 22a7 7 0 0 0 7-7c0-4-3-6-4-9-1 2-2 3-3 3-1-2-1-4 0-7-4 2-7 6-7 11a7 7 0 0 0 7 9z"/>',
};
const FONTS = [
  {label:'Wie Standard', v:''},
  {label:'Manrope (Standard-Schrift)', v:'Manrope, sans-serif'},
  {label:'Sora (Zahlen & Titel)', v:'Sora, sans-serif'},
  {label:'Inter', v:'Inter, sans-serif'},
  {label:'Roboto', v:'Roboto, sans-serif'},
  {label:'System (Sans)', v:'system-ui, sans-serif'},
  {label:'Arial', v:'Arial, Helvetica, sans-serif'},
  {label:'Verdana', v:'Verdana, Geneva, sans-serif'},
  {label:'Tahoma', v:'Tahoma, sans-serif'},
  {label:'Trebuchet MS', v:'"Trebuchet MS", sans-serif'},
  {label:'Georgia (Serif)', v:'Georgia, serif'},
  {label:'Times (Serif)', v:'"Times New Roman", Times, serif'},
  {label:'Monospace', v:'ui-monospace, "Courier New", monospace'},
];
const sameFont=(f,v)=>((f||'')===(v||''));
const customFont=(f)=>!!f && !FONTS.some(x=>x.v===f);
function esc(s){return (s==null?'':String(s)).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}

// Alarm-Vollbild je Panel: Alarmanlagen und Rauchmelder. Standard = an (kein Raumfilter mehr);
// nur Ausnahmen landen in p.alarmPop {uuid: false}.
function alList(){ return (META.controls||[]).filter(c=>c.type==='Alarm'||c.type==='SmokeAlarm'); }
function alOff(){ const g=PANELS.__global__; return ((g&&g.ui)||{}).alarmOff||[]; }
// Karte "Alarmbausteine" (System -> Loxone): je Baustein ein Schalter; gespeichert werden nur die abgeschalteten
function alRender(){
  const card=$('#alCard'), box=$('#al_list'); if(!card||!box||!PANELS.__global__) return;
  const cs=alList(); card.hidden=!cs.length;
  const off=new Set(alOff());
  box.innerHTML=cs.map(c=>'<label class="apit alrow'+(off.has(c.uuid)?' off':'')+'"><input type="checkbox" data-alop="'+esc(c.uuid)+'"'+(off.has(c.uuid)?'':' checked')+'>'+
    '<span><b>'+esc(c.name)+'</b><small>'+esc((c.type==='SmokeAlarm'?T('Rauchmelder'):T('Alarmanlage'))+(c.roomName?' · '+c.roomName:''))+'</small></span>'+
    '<em class="altag">'+T('Alarm aus')+'</em></label>').join('');
  box.querySelectorAll('[data-alop]').forEach(b=>b.onchange=async()=>{
    const u=b.dataset.alop, ui=PANELS.__global__.ui=PANELS.__global__.ui||{}, name=((cs.find(x=>x.uuid===u))||{}).name||u;
    if(!b.checked && !(await dlgAsk(T('Alarm ausschalten?'),T('„{n}“ zeigt dann auf keinem Gerät ein Vollbild.').replace('{n}',name),T('Ausschalten'),true))){ b.checked=true; return; }
    const set=new Set(ui.alarmOff||[]); if(b.checked) set.delete(u); else set.add(u);
    if(set.size) ui.alarmOff=[...set].sort(); else delete ui.alarmOff;
    b.closest('.apit').classList.toggle('off',!b.checked); markDirty(); });
}
// Seite neu laden: Auswahl statt Zahlenfeld (leer = nachts um 3 Uhr, 0 = nie, Zahl = alle n Stunden)
function reloadOpts(v){
  const list=[3,6,12,24,72,168], cv=(typeof v==='number')?v:null;
  if(cv!=null && cv>0 && list.indexOf(cv)<0) list.push(cv), list.sort((a,b)=>a-b);
  return '<option value="">'+T('Nachts um 3 Uhr')+'</option>'+
    list.map(n=>'<option value="'+n+'"'+(cv===n?' selected':'')+'>'+T('Alle {n} Stunden').replace('{n}',n)+'</option>').join('')+
    '<option value="0"'+(cv===0?' selected':'')+'>'+T('Nie')+'</option>';
}
// Kurzstatus in der Summary: "Aus" (kein Baustein gewaehlt) oder "3 Bausteine · Piepton an"
function apStatus(p){ const ov=p.alarmPop||{}, off=new Set(alOff());
  const n=alList().filter(c=>ov[c.uuid]!==false&&!off.has(c.uuid)).length;
  if(!n) return T('Aus');
  return (n===1?T('1 Baustein'):T('{n} Bausteine').replace('{n}',n))+' · '+(p.alarmTone?T('Piepton an'):T('Piepton aus')); }
// Karte "Alarm-Vollbild" im Panel: Piepton; die Auswahl der Bausteine steht unter System -> Loxone, hier nur Ausnahmen
function apCardHTML(p){
  const cs=alList();
  if(!cs.length) return '';
  const ov=p.alarmPop||{}, nex=cs.filter(c=>ov[c.uuid]===false).length;
  return '<details class="card qhd" id="apCard"><summary><h3>'+T('Alarm-Vollbild')+'</h3><small class="apst">'+esc(apStatus(p))+'</small></summary>'+
    '<p class="note">'+T('„Quittieren“ und „Unscharf“ schalten sofort, nur in Loxone abgesicherte Bausteine fragen die PIN ab. Die Bausteine wählst du unter System → Loxone.')+'</p>'+
    '<label class="chk" style="margin:0 0 10px"><input type="checkbox" id="apTone"'+(p.alarmTone?' checked':'')+'>'+
      '<span>'+T('Piepton bei Alarm')+'</span></label>'+
    '<p class="hint" style="margin:-4px 0 10px">'+T('Auf dem iPad und im Browser musst du das Panel nach jedem Laden einmal antippen, sonst bleibt der Ton gesperrt. Testen: System → Diagnose → Test-Ton.')+'</p>'+
    '<details class="apex"'+(nex?' open':'')+'><summary>'+T('Ausnahmen für dieses Panel')+'<small>'+(nex?T('{n} abgewählt').replace('{n}',nex):T('keine'))+'</small></summary>'+
    '<p class="hint keep" style="margin:6px 0 8px">'+T('Abgewählte Bausteine zeigen auf Geräten mit diesem Panel kein Vollbild.')+'</p>'+
    selAllHtml('apList',cs.length-nex,cs.length)+'<div class="aplist" id="apList">'+cs.map(c=>{ const on=ov[c.uuid]!==false;
      return '<label class="apit"><input type="checkbox" data-apop="'+esc(c.uuid)+'"'+(on?' checked':'')+'>'+
        '<span><b>'+esc(c.name)+'</b><small>'+esc((c.type==='SmokeAlarm'?T('Rauchmelder'):T('Alarmanlage'))+(c.roomName?' · '+c.roomName:''))+'</small></span></label>'; }).join('')+
    '</div></details></details>';
}
// ---- Navigation: zentrale Tabelle (Rubrik -> Reiter -> Karten) ----
// Speist Reiterleiste, Hash (Deep Links), Weiterleitung alter Sprungziele und spaeter die Suche.
// Rubriken im Hash: start, system, devices, panel (#system:loxone, #devices:add, #panel:<id>:tabs).
// Intern heissen die Rubriken weiter overview, settings, global, devices, pconf.
//   k     Hash-Schluessel (englisch, kurz)        label  Reitername (T)
//   at    interner Ort 'rubrik:reiter'
//   cards Karten: k, label, sel (Element in der Karte, zum Scrollen), kw (alte Namen/Stichworte),
//         open (eingeklappte Karte aufklappen), need (Karte gibt es nur, wenn need() wahr ist; Suche; Panel-Karten bekommen die Panel-id)
// Reihenfolge = Zielstruktur. Panel: Arbeitsablauf, Standard beim Oeffnen ist der erste Reiter.
const NAV={
  start:[{k:'start',label:'Start',at:'overview'}],
  system:[
    {k:'loxone',label:'Loxone',at:'settings:loxone',cards:[
      {k:'ms',label:'Miniserver',sel:'#msCard',kw:'Zugangsdaten Zertifikat Protokoll HTTPS HTTP Port'},
      {k:'wx',label:'Wetter',sel:'#wxCard'},
      {k:'audio',label:'Audioserver',sel:'#amCard',kw:'Audio'},
      {k:'alarms',label:'Alarmbausteine',sel:'#alCard',kw:'Alarm Rauchmelder Alarmanlage Vollbild',need:()=>alList().length>0}]},
    {k:'calendar',label:'Kalender',at:'settings:calendar',cards:[
      {k:'cal',label:'iCal-Kalender',sel:'#calCard',kw:'iCal Kalender'},
      {k:'holidays',label:'Feiertage',sel:'#holCard'},
      {k:'calview',label:'Kalender-Anzeige',sel:'#calViewCard'}]},
    {k:'cameras',label:'Kameras',at:'settings:cameras',cards:[
      {k:'intercom',label:'Türstationen',sel:'#icCard',kw:'Kameras Intercom Klingel'},
      {k:'cams',label:'Weitere Kameras',sel:'#camCard',kw:'Kameras MJPEG'}]},
    {k:'panels',label:'Alle Panels',at:'global:panels',cards:[
      {k:'look',label:'Standard-Aussehen',sel:'#lookCard',kw:'Darstellung Aussehen'},
      {k:'night',label:'Nachtmodus',sel:'#ntCard'},
      {k:'behavior',label:'Bedienung',sel:'#bhCard',kw:'Doppeltipp Wecker'},
      {k:'catcolors',label:'Kategorie-Farben',sel:'#ccCard',open:true}]},
    {k:'password',label:'Passwortschutz',at:'settings:password',nosave:true,cards:[
      {k:'password',label:'Passwortschutz',sel:'#ovSec',kw:'Zugriffsschutz Host-Name Reverse Proxy Domain'}]},
    {k:'diagnose',label:'Diagnose',at:'settings:diagnose',cards:[
      {k:'log',label:'Server-Protokoll',sel:'#dgCard',kw:'Protokoll Log'},
      {k:'devlogs',label:'Geräteprotokolle',sel:'#dgDevCard',kw:'Protokoll Log'},
      {k:'tone',label:'Test-Ton',sel:'#toneCard'},
      {k:'types',label:'Bausteintypen',sel:'#typesCard'}]}],
  devices:[
    {k:'list',label:'Alle Geräte',at:'devices:list'},
    {k:'add',label:'Hinzufügen',at:'devices:add',nosave:true,cards:[
      {k:'kind',label:'Welches Gerät?',sel:'.nptiles'},
      {k:'supported',label:'Unterstützte Geräte',sel:'#supCard',kw:'Unterstützte Geräte',open:true}]},
    // Reiter nur, wenn es Agenten gibt (Browser ohne Kennung); show wird in navBar/navNorm/Suche beachtet
    {k:'agents',label:'Agenten',at:'devices:agents',nosave:true,show:()=>agentsExist()}],
  panel:[
    {k:'tabs',label:'Tabs & Dashboard',at:'pconf:tabs',cards:[
      {k:'grid',label:'Raster',sel:'#tbEdCard',kw:'Dashboard'},
      {k:'hidden',label:'Ausgeblendete Kacheln',sel:'#hidCard',need:id=>!!((PANELS[id]||{}).hide||[]).length}]},
    {k:'appearance',label:'Aussehen',at:'pconf:appearance',cards:[
      {k:'alarm',label:'Alarm-Vollbild',sel:'#apCard',kw:'Alarm Rauchmelder',open:true,
       need:()=>(META.controls||[]).some(c=>c.type==='Alarm'||c.type==='SmokeAlarm')},
      {k:'idle',label:'Display',sel:'#fReload',kw:'Dashboard Leerlauf Neuladen Nacht'}]},
    {k:'settings',label:'Einstellungen',at:'pconf:settings',cards:[
      {k:'general',label:'Allgemein',sel:'#fTitle'},
      {k:'screen',label:'Bildschirm',sel:'[data-psize]'}]}]};
// Alte Sprungziele (Hash, goTo, data-goto) -> neues Ziel 'rubrik:reiter[:karte]'
const NAV_OLD={
  'overview':'start', 'settings':'system:loxone', 'settings:miniserver':'system:loxone',
  'settings:audio':'system:loxone:audio',
  'settings:intercom':'system:cameras:intercom', 'settings:behavior':'system:panels:behavior',
  'settings:g:appearance':'system:panels', 'global':'system:panels', 'global:appearance':'system:panels',
  'global:catcolors':'system:panels:catcolors', 'settings:security':'system:password',
  'settings:diagnose':'system:diagnose', 'devices:panels':'devices:list', 'devices:newpanel':'devices:add',
  'devices:supported':'devices:add:supported', 'devices:devs':'devices:list', 'devices:mode':'devices:list'};
// frueherer Reiter "Kalender & Kameras" (content): Karten der Kameras -> Kameras, sonst Kalender
const NAV_CONTENT_CAM=['intercom','cams'];
const NAV_PTAB_OLD={profile:'settings', display:'appearance'};   // alter Panel-Reiter -> neuer
// Reiterleiste einer internen Rubrik
function navBar(r){
  const n=r==='devices'?'devices':r==='pconf'?'panel':'system';
  return NAV[n].filter(t=>!t.show||t.show()).map(t=>({at:t.at,label:t.label}));
}
const navSub=at=>at.slice(at.indexOf(':')+1);
// Heutige Reiterlisten (auch fuer QC/Werkzeuge): k = interner Reiter, System-Reiter der Rubrik global mit 'g:'
const PCONF_TABS=navBar('pconf').map(x=>({k:navSub(x.at),label:x.label}));
const DEV_TABS=navBar('devices').map(x=>({k:navSub(x.at),label:x.label}));

// Stand, auf dem diese Seite aufbaut (Server: konf_rev). Nur hier und nach eigenem Speichern
// setzen - wer ihn nebenbei auffrischt, ueberschreibt Aenderungen aus anderen Fenstern wieder still.
let KONF_REV='';
// Speichern von Panels/Design. Hat inzwischen ein anderes Fenster gespeichert (409): nachfragen.
// Selbst abgebrochen (Rueckfrage bei veraltetem Stand) ist kein Fehler
function speicherText(j){ return j&&j.konflikt?T('Nicht gespeichert.')+' '+j.error:fehlerText(T('Speichern fehlgeschlagen.'),j||{}); }
async function konfPost(url,body){
  const post=async rev=>{ const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(rev?{...body,rev}:body)}); return r.json(); };
  let j=await post(KONF_REV);
  if(j&&j.konflikt){
    if(!(await dlgAsk(T('Trotzdem speichern?'),T('Ein anderes Fenster hat die Konfiguration inzwischen geändert. Speichern überschreibt diese Änderungen, Neuladen der Seite verwirft deine.'),T('Trotzdem speichern'),true)))
      return {ok:false,konflikt:true,error:T('Deine Änderungen sind noch da.')};
    j=await post(''); }
  if(j&&j.rev) KONF_REV=j.rev;
  return j;
}
// Standard-Panel, das der Server noch nicht kennt: hier nur vorgeschlagen. Es wird erst
// gespeichert, wenn der Nutzer es aendert - sonst stellte schon ein neues Panel die Wand um.
let DEFAULT_ERFUNDEN=false;
function defaultVorschlag(){ return {title:'tilebert', tabs:defaultTabs(), rooms:[], cats:[], ui:{grid:2}, states:{}}; }   // frische Installation: 2x2 als Standard
function defaultUngespeichert(){ return DEFAULT_ERFUNDEN && !!SAVED_SNAP && stable(PANELS.default)===stable(SAVED_SNAP.default); }
// Kam die Seite vor der ersten Verbindung zum Miniserver, fehlen ihr alle Bausteine: nachholen.
let META_LAEDT=false;
async function metaNachladen(){
  if(META_LAEDT||!META||(META.controls||[]).length) return; META_LAEDT=true;
  try{ const m=await (await fetch('/api/meta')).json();
    if((m.controls||[]).length){ META=m;   // KONF_REV bleibt: PANELS bauen weiter auf dem alten Stand auf
      if(DEFAULT_ERFUNDEN&&!dirty){ PANELS.default=defaultVorschlag(); snapSaved(); tbReset(); }
      if(LAST_DEVS) renderDeviceList(LAST_DEVS);
      alRender(); renderList(); if(rubric==='pconf'||rubric==='global'||rubric==='overview') setRubric(rubric); } }catch(e){}
  META_LAEDT=false;
}

async function load(){
  const h0=location.hash;   // Direktlink lesen, bevor die Startseite den Hash ueberschreibt
  const r = await fetch('/api/meta'); META = await r.json(); KONF_REV=META.rev||'';
  if(typeof LAST_DEVS!=='undefined' && LAST_DEVS && typeof renderDeviceList==='function') renderDeviceList(LAST_DEVS);   // Geraeteliste kam vor META: Gerätetypen nachziehen
  PANELS = pDict(JSON.parse(JSON.stringify(META.panels||{})));
  DEFAULT_ERFUNDEN=!PANELS.default; if(DEFAULT_ERFUNDEN) PANELS.default=defaultVorschlag();
  PANELS.__global__ = {title:'Global (alle Panels)', ui: JSON.parse(JSON.stringify((META.theme||{}).ui||{})),
                       catColors: JSON.parse(JSON.stringify((META.theme||{}).categories||{})), __global:true};
  // Frueher separate Textfarbe fuer Kachelnamen - jetzt Design-Farbe "Schrift"
  Object.values(PANELS).forEach(pp=>{ if(pp&&pp.ui) delete pp.ui.textColor; });
  alRender();
  cur = PANELS.default ? 'default' : Object.keys(PANELS)[0];
  renderList(); setRubric('overview'); snapSaved();
  window.AG_DEEP=/^#devices:agents/.test(h0||'');
  if(h0&&h0!=='#') navGo(navParse(h0));   // Direktlink, auch alte Formen wie #devices:newpanel (LoxBerry-Seite)
  // Beim Laden wird nichts geschrieben: Die Sprache von Datum/Uhr am Panel gleicht syncPanelLang()
  // nur beim ausdruecklichen Umschalten der Sprache ab (i18n.js, Umschalter), nie beim blossen Oeffnen.
}

// In die Zwischenablage; ohne sicheren Kontext (http im LAN) ueber ein unsichtbares Textfeld
function copyText(t){
  if(navigator.clipboard&&window.isSecureContext) return navigator.clipboard.writeText(t);
  return new Promise((ok,bad)=>{ const a=document.createElement('textarea'); a.value=t; a.setAttribute('readonly','');
    a.style.cssText='position:fixed;top:0;left:0;opacity:0;pointer-events:none'; document.body.appendChild(a); a.select();
    let r=false; try{ r=document.execCommand('copy'); }catch(e){} a.remove(); r?ok():bad(); });
}
function panelUrl(id){ return (id==='default'||id==='__global__') ? '/' : '/?panel='+encodeURIComponent(id); }
// Piktogramme: Linien, Strich 1,7, runde Enden, Farbe ueber currentColor (CSS .pwic)
function PIC(vb,inner){ return '<svg class="pwic" viewBox="'+vb+'" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'+inner+'</svg>'; }
// Formen des Panels (Assistent und Reiter Einstellungen nutzen dieselben Woerter)
const PF_FORMS=[
  {k:'one',t:'Eine Hälfte',px:'480 × 480',ex:'z. B. Shelly Wall Display X1i und andere 4″-Displays'},
  {k:'two',t:'Zwei Hälften',px:'960 × 480',ex:'z. B. Shelly Wall Display X2i, Tablets im Querformat'},
  {k:'phone',t:'Hochkant',px:'z. B. 390 × 844',ex:'Optimiert für Handys'}];
function pfIcon(k){ const vb='0 0 64 48';
  return k==='two'?PIC(vb,'<rect x="4" y="10" width="56" height="28" rx="5"/><path d="M32 10v28"/>')
    :k==='phone'?PIC(vb,'<rect x="21" y="2" width="22" height="44" rx="5"/><path d="M28 7h8"/>')
    :PIC(vb,'<rect x="14" y="6" width="36" height="36" rx="6"/>'); }
function pgIcon(g){ let r='';
  if(g===2){ [8,26].forEach(y=>[8,26].forEach(x=>{ r+='<rect x="'+x+'" y="'+y+'" width="14" height="14" rx="3"/>'; })); }
  else { [6,19,32].forEach(y=>[6,19,32].forEach(x=>{ r+='<rect x="'+x+'" y="'+y+'" width="10" height="10" rx="2.5"/>'; })); }
  return PIC('0 0 48 48',r); }
function pcIcon(k){ const vb='0 0 48 48';
  return k==='panel'?PIC(vb,'<rect x="7" y="15" width="25" height="26" rx="5"/><path d="M16 15v-3a5 5 0 0 1 5-5h14a5 5 0 0 1 5 5v17a5 5 0 0 1-5 5h-3"/>')
    :k==='room'?PIC(vb,'<path d="M7 22 24 8l17 14"/><path d="M11 19v21h26V19"/><path d="M20 40V29h8v11"/>')
    :k==='empty'?PIC(vb,'<rect x="8" y="8" width="32" height="32" rx="6" stroke-dasharray="3 4"/>')
    :PIC(vb,'<rect x="6" y="6" width="36" height="36" rx="6"/><rect x="11" y="11" width="26" height="10" rx="3"/><rect x="11" y="25" width="11" height="12" rx="3"/><rect x="26" y="25" width="11" height="12" rx="3"/>'); }
// Dashboard-Skizze: Uhr / Wetter / Kalender / Kamera in quadratischem oder breitem Rahmen
function pdIcon(k,wide){ const vb='0 0 64 48';
  if(k==='leer') return PIC(vb,wide?'<rect x="4" y="10" width="56" height="28" rx="5" stroke-dasharray="3 4"/>':'<rect x="14" y="6" width="36" height="36" rx="6" stroke-dasharray="3 4"/>');
  const cam=(cx,cy,r)=>'<circle cx="'+cx+'" cy="'+cy+'" r="'+r+'"/>';
  if(wide){
    const left='<rect x="4" y="10" width="56" height="28" rx="5"/><rect x="9" y="15" width="21" height="7" rx="2.5"/><path d="M13 18.5h8"/><rect x="9" y="25" width="21" height="8" rx="2.5"/>'+cam(14.5,29,2);
    const right=k==='kamera'?'<rect x="34" y="15" width="21" height="18" rx="2.5"/>'+cam(44.5,24,4)
      :'<rect x="34" y="15" width="21" height="18" rx="2.5"/><path d="M34 21h21M41 21v12M48 21v12"/>';
    return PIC(vb,left+right); }
  const frame='<rect x="14" y="6" width="36" height="36" rx="6"/><rect x="19" y="11" width="26" height="9" rx="3"/><path d="M26 15.5h12"/><rect x="19" y="24" width="26" height="13" rx="3"/>';
  const low=k==='kamera'?cam(32,30.5,3.2):(k==='termine'?'<path d="M19 29h26M29 29v8M38 29v8"/>':cam(26.5,30.5,2.5)+'<path d="M33 30.5h7"/>');
  return PIC(vb,frame+low); }
// Volle Start-Adresse fuer Geraete: Server-Adresse wie unter Geraete (bei localhost die eingetragene), sonst die geoeffnete
function startUrl(id){ let h=location.host; try{ h=npServerAddr()||location.host; }catch(e){} return 'http://'+h+panelUrl(id); }
function renderList(){
  const box=$('#plist'); box.innerHTML='';
  if(!pOwn(cur)) cur=PANELS.default?'default':Object.keys(PANELS).find(k=>k!=='__global__');
  for(const id of Object.keys(PANELS)){
    if(id==='__global__') continue;
    const p=PANELS[id];
    const d=document.createElement('div');
    d.className='pitem'+(id===cur&&rubric==='pconf'?' active':'');
    const nm=p.title||id, ini=nm.split(/[\s_-]+/).filter(Boolean).map(w=>w[0]).join('').slice(0,2)||nm.slice(0,2);
    // Tooltip mit Tab-Zahl und Dashboard-Hinweis (frueher Panels-Karte auf Start)
    const nt=(p.tabs||[]).length, dash=!!(p.saver&&(p.saver.items||[]).length);
    d.title=nm+' · '+nt+' '+T(nt===1?'Tab':'Tabs')+(dash?' · '+T('Dashboard'):''); d.innerHTML='<span class="pini">'+esc(ini.toUpperCase())+'</span><span class="pn">'+hyHtml(nm)+'</span><span class="pid">?panel='+esc(id)+'</span>'+
      (id!=='default'?rmBtn('',nm,true,'','pdel'):'')+
      '<a class="popen" href="'+esc(panelUrl(id))+'" target="_blank" title="'+T('Panel öffnen')+'" aria-label="'+T('Panel öffnen')+'">'+
        '<svg viewBox="0 0 24 24"><path d="M7 17 17 7M9 7h8v8"/></svg></a>';
    d.onclick=e=>{ if(e.target.closest('.popen')){ e.stopPropagation(); return; }
      if(e.target.closest('.pdel')){ e.stopPropagation(); deletePanel(id); return; }
      cur=id; tileSel=null; tbReset(); renderList(); setRubric('pconf'); };
    box.appendChild(d);
  }
}

// Panel loeschen (✕ in der Liste): sofort, mit Rueckgaengig; wirksam mit Speichern.
// Das Standard-Panel "default" laesst sich nicht loeschen.
function deletePanel(id){
  if(id==='default'||!pOwn(id)) return;
  const snap=JSON.stringify(PANELS[id]), was=cur;
  delete PANELS[id]; if(cur===id){ cur='default'; tbReset(); }
  renderList(); if(rubric==='pconf') setRubric('pconf'); markDirty();
  snack(T('Panel „{n}“ entfernt. Wirksam nach dem Speichern.').replace('{n}',JSON.parse(snap).title||id), ()=>{ PANELS[id]=JSON.parse(snap); cur=was; tbReset(); renderList(); if(rubric==='pconf') setRubric('pconf'); markDirty(); });
}

// ---- ?-Hilfe: Hinweistexte einer Karte hinter einem ?-Knopf neben der Ueberschrift ----
// Schwebend am ?-Knopf verankert (position:fixed): schiebt keinen Inhalt; schliesst bei Klick daneben, Esc, Seitenwechsel
let qOpen=null;
function qClose(){ if(!qOpen) return; qOpen.pop.hidden=true; qOpen.b.classList.remove('on'); qOpen.b.setAttribute('aria-expanded','false'); qOpen=null; }
function qPlace(){ if(!qOpen) return; const {b,pop}=qOpen; if(!b.isConnected){ qClose(); return; }
  const r=b.getBoundingClientRect(), w=pop.offsetWidth, h=pop.offsetHeight, sc=$('#scroll').getBoundingClientRect();
  if(r.bottom<sc.top||r.top>sc.bottom){ qClose(); return; }   // Knopf weggescrollt: Popover schliessen
  let x=Math.min(Math.max(8,r.left-8), innerWidth-w-8), y=r.bottom+8;
  if(y+h>innerHeight-8 && r.top-8-h>8) y=r.top-8-h;   // unten kein Platz: oberhalb
  pop.style.left=x+'px'; pop.style.top=Math.max(8,y)+'px'; }
document.addEventListener('click',e=>{ if(qOpen&&!qOpen.pop.contains(e.target)&&!qOpen.b.contains(e.target)) qClose(); });
document.addEventListener('keydown',e=>{ if(e.key==='Escape'&&qOpen){ const b=qOpen.b; qClose(); b.focus(); } });
window.addEventListener('resize',qPlace); document.addEventListener('scroll',qPlace,true);
// Feldname <-> Feld verbinden (genau ein Feld), Meldungsplaetze ansagen
let _fldNr=0;
function beschriften(root){ root=root||document;
  root.querySelectorAll('.field').forEach(fd=>{ const l=fd.querySelector('label.lbl:not([for])'); if(!l||l.querySelector('input,select')) return;
    const f=fd.querySelectorAll('input:not([type=hidden]),select,textarea'); if(f.length!==1||(f[0].labels&&f[0].labels.length)) return; if(!f[0].id) f[0].id='fld'+(++_fldNr); l.htmlFor=f[0].id; });
  root.querySelectorAll('.toast:not([role])').forEach(t=>t.setAttribute('role','status')); }
function helpify(root){
  // Feldhilfe: .field > p.fhelp wandert hinter einen ?-Knopf neben dem Feldnamen (.lbl)
  (root||document).querySelectorAll('.field').forEach(fd=>{
    if(fd.dataset.help) return; const notes=[...fd.querySelectorAll(':scope > p.fhelp')], l=fd.querySelector(':scope > .lbl');
    if(!notes.length||!l) return; fd.dataset.help='1';
    const key=l.id||('fh'+Math.random().toString(36).slice(2,8)), name=l.textContent.trim();
    const row=document.createElement('div'); row.className='fhead'; fd.insertBefore(row,l); row.appendChild(l);
    const b=document.createElement('button'); b.type='button'; b.className='qhelp'; b.textContent='?';
    const al=T('Hilfe zu „{n}“').replace('{n}',name); b.title=al; b.setAttribute('aria-label',al); b.setAttribute('aria-expanded','false'); b.setAttribute('aria-controls','qp_'+key); row.appendChild(b);
    // Popover ausserhalb von Containern mit container-type (die waeren Bezugsrahmen fuer position:fixed); alte Kopie nach Neuzeichnen entfernen
    document.querySelectorAll('.qpop[data-fh="'+key+'"]').forEach(x=>x.remove());
    const pop=document.createElement('div'); pop.className='qpop'; pop.hidden=true; pop.id='qp_'+key; pop.dataset.fh=key; pop.setAttribute('role','dialog'); pop.setAttribute('aria-label',al);
    notes.forEach(n=>{ n.classList.remove('fhelp'); n.classList.add('note'); pop.appendChild(n); });
    let host=fd; for(let a=fd.parentElement;a&&a!==document.body;a=a.parentElement){ if(getComputedStyle(a).containerType!=='normal') host=a; }
    if(host===fd) row.after(pop); else host.after(pop);
    b.onclick=e=>{ e.stopPropagation(); if(qOpen&&qOpen.b===b){ qClose(); return; } qClose(); qOpen={b,pop}; pop.hidden=false; b.classList.add('on'); b.setAttribute('aria-expanded','true'); qPlace(); };
  });
  (root||document).querySelectorAll('.card,.gds').forEach(card=>{
    if(card.dataset.help) return;
    // Eingeklappte Karte mit Klasse qhd: ?-Knopf in der Summary hinter der Ueberschrift, Popover neben der Karte
    if(card.matches('details.qhd')){ const sm=card.querySelector(':scope > summary'), h=sm&&sm.querySelector('h3');
      const notes=[...card.querySelectorAll(':scope > p.note')].filter(n=>!n.classList.contains('keep'));
      if(!h||!notes.length) return; card.dataset.help='1';
      const b=document.createElement('button'); b.type='button'; b.className='qhelp'; b.textContent='?'; b.title=T('Hilfe'); b.setAttribute('aria-label',T('Hilfe')); h.after(b);
      const pop=document.createElement('div'); pop.className='qpop'; pop.hidden=true; pop.setAttribute('role','dialog'); notes.forEach(n=>pop.appendChild(n)); card.after(pop);
      b.onclick=e=>{ e.preventDefault(); e.stopPropagation(); if(qOpen&&qOpen.b===b){ qClose(); return; } qClose(); qOpen={b,pop}; pop.hidden=false; b.classList.add('on'); b.setAttribute('aria-expanded','true'); qPlace(); };
      return; }
    // Hinweise: Karten-Notizen; ohne Notiz ersatzweise die erklärenden Kurzhinweise (ohne id/keep: die sind Statusfelder)
    const keepers=n=>!n.classList.contains('keep')&&!n.id;
    let notes=[...card.querySelectorAll(':scope > p.note')].filter(n=>!n.classList.contains('keep'));
    if(!notes.length) notes=[...card.querySelectorAll(':scope > p.hint')].filter(keepers);
    let row=card.querySelector(':scope > .cardhead'); const h=row?null:card.querySelector(':scope > h3');
    if(!notes.length||(!row&&!h)) return;
    card.dataset.help='1';
    if(!row){ row=document.createElement('div'); row.className='cardhead'; card.insertBefore(row,h); row.appendChild(h); }
    const b=document.createElement('button'); b.type='button'; b.className='qhelp'; b.textContent='?'; b.title=T('Hilfe'); b.setAttribute('aria-label',T('Hilfe')); row.appendChild(b);
    const pop=document.createElement('div'); pop.className='qpop'; pop.hidden=true; pop.setAttribute('role','dialog'); notes.forEach(n=>pop.appendChild(n)); row.after(pop);
    b.onclick=e=>{ e.stopPropagation(); if(qOpen&&qOpen.b===b){ qClose(); return; } qClose(); qOpen={b,pop}; pop.hidden=false; b.classList.add('on'); b.setAttribute('aria-expanded','true'); qPlace(); };
  });
}
// Sofort wirkende Aktionen (nicht ueber "Speichern" unten): Nebenaktion mit kleinem Blitz (CSS .now) + title
const NOW_SEL='#dBgPick,#dBgDel,#at_send,#dg_dl,#np_go,#secSet,#secOff,#secOut,.dren_go,[data-dglog],[data-act],.dbri_get,.ddel,.ic_soundtest,.ddetuse';
function markNow(root){ (root||document).querySelectorAll(NOW_SEL).forEach(el=>{ if(el.classList.contains('now')) return;
  el.classList.add('now'); const t=T('Wirkt sofort, ohne Speichern'); el.title=el.title?el.title+' · '+t:t; }); }
setTimeout(()=>{ markNow(); beschriften(); },400);
{ let t=null; const mo=new MutationObserver(()=>{ clearTimeout(t); t=setTimeout(()=>{ helpify($('#scroll')); markNow($('#scroll')); beschriften($('#scroll')); },30); });
  mo.observe(document.querySelector('#scroll'),{childList:true,subtree:true}); }

// ---- Startseite: Warnzeile (nur bei Stoerung), Einrichtung (bis die Pflicht erledigt ist), Miniserver, Geraete ----
// Die fruehere Panels-Karte entfaellt: die Panels stehen in der Seitenleiste (Tab-Zahl/Dashboard als Tooltip).
const OV_OPT_KEY='lp_cfg_setup_opt_hidden';   // offene optionale Schritte per ✕ ausgeblendet
function ovOptHidden(){ try{ return localStorage.getItem(OV_OPT_KEY)==='1'; }catch(e){ return false; } }
function ovOptHide(){ try{ localStorage.setItem(OV_OPT_KEY,'1'); }catch(e){} }
let OV_OPT_GONE=false;   // ohne Speicher (privates Fenster): ausgeblendet bis zum Neuladen
// Warnzeile: nur bei Stoerung. Grau = Update; rot nur Miniserver getrennt. (Offline-Geraete stehen in der Geraetekachel.)
function ovWarnHTML(){
  const out=[];
  if(MSST&&MSST.configured&&!MSST.up&&!MSST.ok)
    out.push('<button class="ovwi crit" data-goto="system:loxone"><i class="sdot"></i>'+T('Miniserver getrennt')+'</button>');
  if(UPD&&UPD.newer) out.push('<a class="ovwi" href="'+esc(location.protocol+'//'+location.hostname+'/admin/system/plugininstall.cgi')+'" target="_blank" rel="noopener">'+
    '<i class="sdot wait"></i>'+T('Update')+' '+esc(UPD.latest||'')+' '+T('verfügbar')+'</a>');
  return out.join('');
}
function ovWarnSync(){ const w=$('#ovWarn'); if(!w) return; const h=ovWarnHTML(); if(w._h!==h){ w._h=h; w.innerHTML=h; } }
function renderOverview(){
  const box=$('#ovStatus'); if(!box) return;
  const devs=((LAST_DEVS||{}).devices)||[], online=devs.filter(d=>d.online), panels=Object.keys(PANELS).filter(k=>k!=='__global__');
  const ms=SET&&SET.connected, cal=SET&&SET.calendar&&(SET.calendar.sources||[]).length>0;
  const designed=panels.some(id=>{ const p=PANELS[id]; return (p.saver&&(p.saver.items||[]).length) || Object.values(p.layouts||{}).some(l=>(l.items||[]).length); });
  const typed=Object.keys(DEV).length>0 && Object.values(DEV).every(d=>d.model);
  // Pflicht in Arbeitsreihenfolge; Fortschritt zaehlt nur die Pflicht
  const must=[[!!ms,T('Miniserver verbinden'),'system:loxone'],[designed,T('Panel gestalten'),'panel:tabs'],
    [devs.length>0,T('Gerät verbinden'),'devices:add'],[typed,T('Gerätetyp festlegen'),'devices:list']];
  const opt=[[!!cal,T('Kalender einrichten'),'system:calendar'],[!!ADMIN.enabled,ADMIN.enabled?T('Passwort gesetzt'):T('Passwort setzen'),'system:password']];
  const done=must.filter(s=>s[0]).length, pct=Math.round(done/must.length*100), optOpen=opt.filter(s=>!s[0]);
  const dot=on=>'<i class="sdot'+(on?' on':'')+'"></i>';
  const step=([ok,l,g])=>'<button class="ovstep'+(ok?' ok':'')+'" data-goto="'+g+'"><span class="ck">'+(ok?svg('<path d="M5 12.5l4.5 4.5L19 7"/>'):'')+'</span>'+esc(l)+'</button>';
  let setup='';
  if(done<must.length)
    setup='<div class="ovcard ovcheck"><span class="ovk">'+T('Einrichtung')+' · '+done+'/'+must.length+'</span>'+
      '<div class="ovbar" role="progressbar" aria-valuemin="0" aria-valuemax="'+must.length+'" aria-valuenow="'+done+'" aria-label="'+T('Einrichtung')+'"><i style="width:'+pct+'%"></i></div>'+
      '<div class="ovsteps"><div class="ovgrp">'+must.map((s,i)=>step(s)+(i===1&&ms?'<button type="button" class="ovlnk ovneu" id="ovNeu">'+T('Neues Panel mit Assistent')+' ›</button>':'')).join('')+'</div>'+
      '<div class="ovgrp"><span class="ovk">'+T('Optional')+'</span>'+opt.map(step).join('')+'</div></div></div>';
  else if(optOpen.length&&!OV_OPT_GONE&&!ovOptHidden())
    setup='<div class="ovoptrow" id="ovOpt"><span class="ovk">'+T('Optional')+'</span>'+
      optOpen.map(([ok,l,g])=>'<button class="ovlnk" data-goto="'+g+'">'+esc(l)+'</button>').join('<span class="ovsep" aria-hidden="true">·</span>')+
      '<button type="button" class="ovx" id="ovOptX" title="'+T('Ausblenden')+'" aria-label="'+T('Ausblenden')+'">✕</button></div>';
  const html='<div class="ovwarn" id="ovWarn" role="status"></div>'+setup+
    '<button class="ovcard" data-goto="system:loxone"><span class="ovk">'+T('Miniserver')+'</span>'+
      '<b>'+dot(ms)+(SET?(ms?T('verbunden'):T('nicht verbunden')):'…')+'</b>'+
      '<small>'+(ms?(SET.nControls+' '+T('Bausteine')):T('Adresse und Zugangsdaten prüfen'))+'</small>'+
      '<small class="ovlink" id="ovMsLink">'+msLinkText()+'</small>'+
      '<small class="mswhy" id="ovMsWhy">'+msWhyText()+'</small>'+
      '<div class="msmon" id="ovMsMon">'+msMonHTML()+'</div></button>'+
    '<div class="ovcard ovpanels"><span class="ovk">'+T('Geräte')+'</span>'+
      '<b>'+dot(online.length>0)+online.length+' / '+devs.length+' '+T('online')+'</b>'+
      (devs.length?devSort(devs).map(d=>'<button class="ovp" data-goto="devices:list"><b class="ovpd">'+(devReconnecting(d)?'<i class="sdot wait"></i>':dot(d.online))+'<span class="ovpn">'+esc(d.name)+'</span></b>'+
        '<small>'+(d.online?(d.profile?esc(d.profile):T('kein Panel')):devReconnecting(d)?T('verbindet …'):T('offline'))+'</small></button>').join('')
        :'<button class="ovp" data-goto="devices:add"><b>'+T('Noch kein Gerät verbunden')+'</b><small>'+T('Gerät hinzufügen')+' ›</small></button>')+'</div>';
  // Abfrage alle 6 s: unveraendert (und noch im Dokument) -> kein Neuaufbau, Hover/Fokus bleiben
  if(box._h===html && box.querySelector('#ovWarn')){ ovWarnSync(); return; }
  box._h=html; box.innerHTML=html;
  ovWarnSync();
  const nu=$('#ovNeu'); if(nu) nu.onclick=()=>pwOpen();
  const x=$('#ovOptX'); if(x) x.onclick=()=>{ OV_OPT_GONE=true; ovOptHide(); const r=$('#ovOpt'); if(r) r.remove(); };
}

// Verbindungsstatus Miniserver (Startseite): alle 10 s, nur solange sichtbar
let MSST=null, UPD=null;   // UPD: letzter Update-Stand (/api/update) fuer die Warnzeile
function msLinkText(){
  const m=MSST; if(!m||!m.configured) return '';
  const hm=new Date(m.since).toLocaleTimeString(((window.I18N&&I18N.lang)==='de'?'de-DE':'en-GB'), {hour:'2-digit',minute:'2-digit',hour12:false});
  if(m.up) return '<i class="ldot ok"></i>'+T('Verbunden seit')+' '+hm+(m.lastRx!=null?' · '+T('letzte Meldung vor')+' '+Math.round(m.lastRx)+' s':'');
  if(m.ok) return '<i class="ldot wait"></i>'+T('Verbindung wird aufgebaut …');
  return '<i class="ldot"></i>'+T('Getrennt seit')+' '+hm;
}
// Grund der Trennung (feste Texte; der Server liefert nur einen Code, keine Roh-Fehlermeldung)
function msWhyText(){
  const m=MSST; if(!m||!m.configured||m.up||!m.reason) return '';
  const why={
    auth:'Anmeldung abgelehnt. Prüfe Benutzer und Passwort unter System → Loxone.',
    blocked:'Anmeldung am Miniserver gesperrt (zu viele Fehlversuche). Prüfe die Zugangsdaten und warte etwas.',
    disabled:'Der Benutzer ist am Miniserver deaktiviert.',
    update:'Miniserver startet neu oder wird aktualisiert.',
    slots:'Der Miniserver hat keine freien Live-Verbindungen mehr (höchstens 31).',
    user_changed:'Die Benutzer am Miniserver wurden geändert. tilebert meldet sich neu an.',
    net:'Der Miniserver ist nicht erreichbar. Prüfe Adresse, Port und Netzwerk.'
  }[m.reason]; if(!why) return '';
  const r=m.retryIn;
  const rt=r==null?'':' '+T('Nächster Versuch in')+' '+(r>=90?Math.round(r/60)+' min':r+' s')+'.';
  return esc(T(why)+rt);
}
// Systemwerte des Miniservers als kleine Kennzahl-Kacheln (Werte wie geliefert;
// Prozent-/kB-Angaben bekommen einen Balken bzw. lesbare Einheit).
function msMonHTML(){
  const y=MSST&&MSST.up&&MSST.sys; if(!y||!Object.keys(y).length) return '';
  const num=v=>{ const m=/-?\d+(?:[.,]\d+)?/.exec(String(v)); return m?parseFloat(m[0].replace(',','.')):null; };
  const cell=(k,v,bar)=>'<div class="mm"><span>'+k+'</span><b>'+v+'</b>'+(bar!=null?'<i class="mmbar"><i style="width:'+Math.max(2,Math.min(100,bar))+'%;--mmc:'+(bar>85?'var(--crit)':bar>60?'var(--accent)':'var(--good)')+'"></i></i>':'')+'</div>';
  const cpu=y.cpu!=null?num(y.cpu):null, out=[];
  if(y.cpu!=null) out.push(cell(T('CPU'), cpu!=null?Math.round(cpu)+' %':esc(y.cpu), cpu));
  if(y.tasks!=null) out.push(cell(T('Aufgaben'), esc(y.tasks)));
  if(y.rtt!=null) out.push(cell(T('Antwortzeit'), y.rtt+' ms', null));
  return out.join('')+(y.fw?'<div class="mmfw">'+T('Firmware')+' '+esc(y.fw)+'</div>':'');
}
async function pollMsStatus(){
  if(rubric==='overview' && !document.hidden){
    try{ MSST=await (await fetch('/api/msstatus')).json(); }catch(e){ MSST=null; }
    const n=$('#ovMsLink'); if(n) n.innerHTML=msLinkText(); const w=$('#ovMsWhy'); if(w) w.innerHTML=msWhyText();
    const m=$('#ovMsMon'); if(m){ const h=msMonHTML(); if(m._h!==h){ m._h=h; m.innerHTML=h; } }
    ovWarnSync(); if(MSST&&MSST.up) metaNachladen();
  }
  setTimeout(pollMsStatus,10000);
}
pollMsStatus();

// ---- Zugriffsschutz (optional): Passwort fuer die Konfiguration ----
let ADMIN={enabled:false};
// Status fuer die Startseite (Einrichtung): Passwortschutz an/aus
// Datum/Uhr am Panel = Sprache der Konfiguration: bei Abweichung still in die
// globale Darstellung (theme.json, ui.lang) uebernehmen. Nur aus dem Sprach-Umschalter
// aufgerufen (nie beim Laden); schreibt nur, wenn sich die Sprache wirklich aendert.
async function syncPanelLang(lang){
  const g=PANELS.__global__; if(!g||!lang) return;
  g.ui=g.ui||{}; if((g.ui.lang||'de')===lang) return;
  g.ui.lang=lang;
  if(SAVED_SNAP&&SAVED_SNAP.__global__){ SAVED_SNAP.__global__.ui=SAVED_SNAP.__global__.ui||{}; SAVED_SNAP.__global__.ui.lang=lang; }   // stille Angleichung zaehlt nicht als Aenderung
  try{ await konfPost('/api/theme',{ui:g.ui, categories:g.catColors||{}}); }catch(e){}
}
async function refreshAdmin(){ try{ ADMIN=await (await fetch('/api/admin/status')).json(); }catch(e){} if(rubric==='overview') renderOverview(); }
async function renderAdminCard(){
  const box=$('#ovSec'); if(!box) return;
  delete box.dataset.help;   // Inhalt wird neu gebaut: ?-Hilfe danach erneut anlegen
  try{ ADMIN=await (await fetch('/api/admin/status')).json(); }catch(e){}
  const on=!!ADMIN.enabled;
  box.innerHTML='<div class="cardhead"><h3>'+T('Passwortschutz')+'</h3><span class="secst'+(on?' on':'')+'">'+(on?T('An'):T('Aus'))+'</span></div>'+
    '<p class="note">'+(on?'':T('Ohne Passwort kann jeder im Heimnetz diese Konfiguration öffnen.')+' ')+
      T('Panels, Kamerabilder und Loxone-Befehle bleiben ohne Passwort erreichbar. Passwort vergessen? LoxBerry → Plugin → „Passwort zurücksetzen“.')+'</p>'+
    '<div class="secrow">'+
      (on?'<div class="field"><label class="lbl">'+T('Aktuelles Passwort')+'</label><input type="password" id="secCur" autocomplete="current-password"></div>':'')+
      '<div class="field"><label class="lbl">'+T(on?'Neues Passwort':'Passwort')+'</label><input type="password" id="secNew" autocomplete="new-password" placeholder="'+T('mind. 6 Zeichen')+'"></div>'+
      '<div class="field"><label class="lbl">'+T('Passwort wiederholen')+'</label><input type="password" id="secNew2" autocomplete="new-password"></div>'+
    '</div><div class="actions">'+
      '<button class="btn" id="secSet">'+T(on?'Passwort ändern':'Passwort setzen')+'</button>'+
      (on?'<button class="btn del" id="secOff">'+T('Passwortschutz entfernen')+'</button><button class="btn ghost" id="secOut">'+T('Abmelden')+'</button>':'')+
      '<span class="toast" id="secToast"></span></div>'+
    '<div class="field mt12"><label class="lbl" for="secHosts">'+T('Eigene Namen')+'</label><input type="text" id="secHosts" autocomplete="off" spellcheck="false" placeholder="panel.example.org" value="'+esc((ADMIN.hosts||[]).join(', '))+'"></div>'+
    '<p class="note">'+T('Nur nötig, wenn du tilebert über einen eigenen Internetnamen aufrufst, z. B. hinter einem Reverse Proxy. Ohne Eintrag weist tilebert ihn ab.')+'</p>'+
    '<div class="actions"><button class="btn ghost" id="secHostSet">'+T('Namen speichern')+'</button><span class="toast" id="secHostToast"></span></div>';
  const post=async(url,body)=>{ const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})}); return r.json().catch(()=>({ok:false})); };
  $('#secSet').onclick=async()=>{ const n=$('#secNew').value, n2=$('#secNew2').value;
    if(n.length<6) return flash($('#secToast'),T('Das Passwort braucht mindestens 6 Zeichen.'),false);
    if(n!==n2) return flash($('#secToast'),T('Die beiden Passwörter sind nicht gleich.'),false);
    const j=await post('/api/admin/password',{current:on?$('#secCur').value:'',new:n});
    if(j.ok){ snack(T('Passwort gespeichert. Die Konfiguration ist geschützt.')); renderAdminCard(); } else flashErr($('#secToast'),T('Passwort speichern fehlgeschlagen.'),j); };
  $('#secHostSet').onclick=async()=>{ const j=await post('/api/settings/hosts',{hosts:$('#secHosts').value});
    if(j.ok){ $('#secHosts').value=(j.hosts||[]).join(', '); flash($('#secHostToast'),T('Gespeichert'),true); } else flashErr($('#secHostToast'),T('Speichern fehlgeschlagen.'),j); };
  const off=$('#secOff'); if(off) off.onclick=async()=>{
    if(!(await dlgAsk(T('Passwortschutz entfernen?'),T('Danach kann jeder im Heimnetz die Konfiguration öffnen.'),T('Entfernen'),true))) return;
    const j=await post('/api/admin/password',{current:$('#secCur').value,new:''});
    if(j.ok){ snack(T('Passwortschutz entfernt.')); renderAdminCard(); } else flashErr($('#secToast'),T('Passwortschutz entfernen fehlgeschlagen.'),j); };
  const out=$('#secOut'); if(out) out.onclick=async()=>{ await post('/api/admin/logout'); location.reload(); };
}
// Abgelaufene Anmeldung: Server antwortet 401 -> Seite neu laden (zeigt die Anmeldung)
// ... ausser es gibt Ungespeichertes: dann nur sagen, wie man es rettet
let _abgem=false;
function abgemeldet(){ if(!(dirty||SECT_DIRTY.size)){ location.reload(); return; } if(_abgem) return; _abgem=true;
  dlgAsk(T('Anmeldung abgelaufen'),T('Melde dich in einem neuen Tab an und speichere danach hier. Beim Neuladen gehen deine Änderungen verloren.'),T('Neu laden'),true,T('Hier bleiben')).then(j=>{ if(j){ dirty=false; SECT_DIRTY.clear(); location.reload(); } else setTimeout(()=>{ _abgem=false; },60000); }); }
{ const f0=window.fetch.bind(window);
  window.fetch=async(...a)=>{ const r=await f0(...a); if(r.status===401){ try{ const j=await r.clone().json(); if(j&&j.login) abgemeldet();  }catch(e){} } return r; }; }

// ---- Befehlspalette (Strg/⌘+K): Seiten, Panels, Tabs, Geraete, Aktionen ----
// Suchbegriffe (Synonyme), die nicht im Titel stehen: Panel = Ansicht/Visu, Gerät = Wandpanel/Display
const PAL_KW_PANEL='Ansicht Visu view visualisation', PAL_KW_DEV='Wandpanel Wanddisplay Display Tablet wall panel';
// Eintraege aus NAV: je Reiter und je Karte (Sprung + Scroll + Markierung), alte Namen als Stichworte (kw)
const PAL_IC={home:'<path d="M4 11.5 12 5l8 6.5"/><path d="M6 10v9h12v-9"/>',gear:'<circle cx="12" cy="12" r="3"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1"/>',device:'<rect x="5" y="3" width="14" height="18" rx="2.5"/><path d="M11 17.5h2"/>',panel:'<rect x="3" y="5" width="18" height="14" rx="2.5"/>',grid:'<rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/><rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/>',tab:'<rect x="4" y="4" width="16" height="16" rx="2.5"/><path d="M4 9.5h16"/>',check:'<path d="m5 12.5 4.5 4.5L19 7.5"/>',open:'<path d="M7 17 17 7M9 7h8v8"/>',plus:'<path d="M12 5v14M5 12h14"/>',side:'<rect x="4" y="4" width="16" height="16" rx="2.5"/><path d="M10 4v16"/>',theme:'<circle cx="12" cy="12" r="8"/><path d="M12 4a8 8 0 0 1 0 16z"/>'};
const palIc=k=>svg(PAL_IC[k]||'');
// Sicherungen (taeglich, 14 Staende) verwaltet die Pluginseite des LoxBerry
function pluginSeite(){ return location.protocol+'//'+location.hostname+'/admin/plugins/loxpanelfav/index.cgi'; }
function palItems(){
  const L=[], rubName={system:T('System'),devices:T('Geräte')}, icon={system:'gear',devices:'device'};
  const kwOf=c=>{ const w=String(c.kw||'').split(/\s+/).filter(Boolean); return w.concat(w.map(x=>T(x))).join(' '); };
  L.push({t:T('Start'),s:T('Übersicht'),ic:'home',go:()=>goTo('start')});
  ['system','devices'].forEach(r=>NAV[r].filter(t=>!t.show||t.show()).forEach(t=>{ const kd=r==='devices'?PAL_KW_DEV:'';
    L.push({t:T(t.label),s:rubName[r],k:kd,ic:icon[r],go:()=>goTo(r,t.k)});
    (t.cards||[]).filter(c=>!c.need||c.need()).forEach(c=>{ if(c.label===t.label){ Object.assign(L[L.length-1],{k:(kd+' '+kwOf(c)).trim(),go:()=>goTo(r,t.k,c.k)}); return; }   // Karte = Reiter (Passwortschutz)
      L.push({t:T(c.label),s:rubName[r]+' → '+T(t.label),k:(kwOf(c)+' '+kd).trim(),ic:icon[r],go:()=>goTo(r,t.k,c.k)}); }); }));
  Object.keys(PANELS).filter(k=>k!=='__global__').forEach(id=>{ const p=PANELS[id], nm=p.title||id;
    NAV.panel.forEach(t=>{
      L.push({t:nm+' · '+T(t.label),s:T('Panel'),k:PAL_KW_PANEL,ic:'panel',go:()=>goTo('panel',id,t.k)});
      (t.cards||[]).filter(c=>!c.need||c.need(id)).forEach(c=>L.push({t:nm+' · '+T(c.label),s:T('Panel')+' → '+T(t.label),k:(kwOf(c)+' '+PAL_KW_PANEL).trim(),ic:'panel',go:()=>goTo('panel',id,t.k,c.k)})); });
    L.push({t:nm+' · '+T('Dashboard'),s:T('Panel'),k:PAL_KW_PANEL,ic:'grid',go:()=>{ cur=id; tbReset(); subPconf='tabs'; tbTab=DK; setRubric('pconf'); }});
    (p.tabs||[]).forEach(k=>L.push({t:nm+' · '+tbLabel(p,k),s:T('Tab'),k:PAL_KW_PANEL,ic:'tab',go:()=>{ cur=id; tbReset(); subPconf='tabs'; tbTab=k; setRubric('pconf'); }})); });
  devSort(Object.keys(DEV)).forEach(n=>L.push({t:n,s:T('Gerät'),k:PAL_KW_DEV,ic:'device',go:()=>goTo('devices','list',n)}));
  L.push({t:T('Speichern'),s:T('Aktion')+' · Strg/⌘ S',ic:'check',go:()=>{ if(dirty||SECT_DIRTY.size) save(); }});
  L.push({t:T('Panel öffnen'),s:T('Aktion'),k:PAL_KW_PANEL,ic:'open',go:()=>window.open(panelUrl(cur),'_blank')});
  L.push({t:T('Panel hinzufügen'),s:T('Aktion'),k:PAL_KW_PANEL,ic:'plus',go:()=>$('#addBtn').click()});
  L.push({t:T('Sicherungen'),s:T('LoxBerry-Pluginseite'),k:'Backup wiederherstellen früherer Stand restore Sicherung',ic:'open',go:()=>window.open(pluginSeite(),'_blank','noopener')});
  L.push({t:T('Menü ein-/ausklappen'),s:T('Aktion'),ic:'side',go:()=>$('#sideTog').click()});
  [['bunt','Bunt'],['hell','Hell'],['dunkel','Dunkel']].forEach(([k,l])=>L.push({t:T('Farbschema')+': '+T(l),s:T('Aktion'),k:'Theme',ic:'theme',go:()=>{
    const b=document.querySelector('#cfgTheme [data-cth="'+k+'"]'); if(b&&!b.classList.contains('on')) b.click(); }}));
  return L;
}
function openPalette(){
  let ov=$('#pal'); if(!ov){ ov=document.createElement('div'); ov.id='pal'; ov.className='palov';
    ov.innerHTML='<div class="palbox" role="dialog" aria-modal="true" aria-label="'+T('Suchen')+'"><input type="search" id="palQ" role="combobox" aria-autocomplete="list" aria-expanded="true" aria-controls="palL" aria-label="'+T('Suchen')+'" placeholder="'+T('Seite, Panel, Tab, Gerät oder Aktion suchen')+'" autocomplete="off"><div class="pallist" id="palL" role="listbox"></div><div class="palft">↑↓ '+T('wählen')+' · Enter '+T('öffnen')+' · Esc '+T('schließen')+'</div></div>';
    document.body.appendChild(ov); ov.addEventListener('mousedown',e=>{ if(e.target===ov) closePalette(true); }); }
  if(!ov.classList.contains('show')) openPalette.prev=document.activeElement;   // Fokus-Ruecksprung beim Schliessen
  const items=palItems(), q=$('#palQ'), list=$('#palL'); let sel=0, shown=[];
  const norm=x=>String(x).toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g,'');
  const draw=()=>{ const w=norm(q.value).split(/\s+/).filter(Boolean);
    shown=items.filter(it=>{ const h=norm(it.t+' '+it.s+' '+(it.k||'')); return w.every(x=>h.includes(x)); }).slice(0,40);
    sel=Math.min(sel,Math.max(0,shown.length-1));
    list.innerHTML=shown.length?shown.map((it,i)=>'<button type="button" class="palit'+(i===sel?' on':'')+'" data-i="'+i+'" id="palit'+i+'" role="option" tabindex="-1" aria-selected="'+(i===sel)+'"><span class="pic">'+palIc(it.ic)+'</span><span class="pt">'+esc(it.t)+'</span><small>'+esc(it.s)+'</small></button>').join('')
      :leerHtml(T('Keine Treffer.'),'',true,'palnone');
    list.querySelectorAll('.palit').forEach(b=>{ b.onclick=()=>run(+b.dataset.i); b.onmousemove=()=>{ if(sel!==+b.dataset.i){ sel=+b.dataset.i; mark(); } }; });
    actDesc(); };
  // Screenreader: aktiver Treffer ueber aria-activedescendant, Fokus bleibt im Suchfeld
  const actDesc=()=>{ if(shown.length) q.setAttribute('aria-activedescendant','palit'+sel); else q.removeAttribute('aria-activedescendant'); };
  const mark=()=>{ list.querySelectorAll('.palit').forEach((b,i)=>{ b.classList.toggle('on',i===sel); b.setAttribute('aria-selected',String(i===sel)); if(i===sel) b.scrollIntoView({block:'nearest'}); }); actDesc(); };
  const run=i=>{ const it=shown[i]; if(!it) return; closePalette(true); it.go(); };
  q.value=''; q.oninput=()=>{ sel=0; draw(); };
  q.onkeydown=e=>{ if(e.key==='ArrowDown'){ e.preventDefault(); sel=Math.min(sel+1,shown.length-1); mark(); }
    else if(e.key==='ArrowUp'){ e.preventDefault(); sel=Math.max(sel-1,0); mark(); }
    else if(e.key==='Enter'){ e.preventDefault(); run(sel); } else if(e.key==='Escape'){ e.preventDefault(); closePalette(true); }
    else if(e.key==='Tab') e.preventDefault(); };   // modal: einziges Fokusziel ist das Suchfeld
  draw(); ov.classList.add('show'); setTimeout(()=>q.focus(),0);
}
function closePalette(back){ const ov=$('#pal'); if(!ov||!ov.classList.contains('show')) return; ov.classList.remove('show');
  const p=openPalette.prev; openPalette.prev=null;
  if(back) try{ if(p&&p.isConnected&&p.focus) p.focus(); }catch(e){} }

