// ---- Screensaver: Uhr als Startseite, Tippen -> Favoriten ----
const SAVER_IDLE_MS = 60000;   // nach 60 s Inaktivitaet zurueck zur Uhr
let idleTimer=null;
// Angezeigt werden nur Stunde:Minute und Datum (Sekunden nirgends): Takt auf die naechste
// Minutengrenze statt jede Sekunde. Zusaetzliche Aufrufe (Sprache, Saver, Serveruhr) rechnen sofort.
let _clockT=null, _clockMin=-1;
function tickClock(){
  clearTimeout(_clockT);
  const n=Date.now()+CLOCK_OFF; _clockMin=Math.floor(n/60000);
  _clockT=setTimeout(tickClock, 60050-n%60000);
  lpMark('Uhr');
  const d=nowDate();
  const t=el('svTime'), dd=el('svDate');
  // Nur schreiben, wenn sich der Text aendert (sonst jede Sekunde neues Layout)
  const ts=fmtCached('t').format(d);
  if(t&&t.textContent!==ts) t.textContent=ts;
  const ds=fmtCached('dl').format(d);
  if(dd&&dd.textContent!==ds) dd.textContent=ds;
  tickSaverClocks(d);   // Uhr-Widgets im Screensaver und in Tabs
}
// ---- Front-Extras (Kalender/Wetter) auf dem Screensaver ----
// Daten kommen vom Server ({t:'front', weather, events, calName}); das Panel
// zeigt nur an. Wetter-Icons im gleichen Strichstil wie die uebrigen Icons.
let frontData=null;
// ---- Dashboard-Farbverlauf (Einstellung je Panel: Hintergrund / Uhrzeit) ----
// "light": nach Tageslicht (Sonnenauf-/-untergang aus dem Wetter; morgens leicht
// hell, mittags hell, abends dunkler, nachts ganz dunkel, Daemmerung warm).
// "temp": nach Aussentemperatur (kalt blau -> warm gelb -> heiss orange/rot).
// Hintergruende bleiben so dunkel, dass die helle Dashboard-Schrift lesbar
// bleibt; Uhr-Farben so hell, dass sie auf dunklem Grund tragen.
const AMB={bg:'',clock:''};
const ambMix=(a,b,t)=>a.map((v,i)=>v+(b[i]-v)*Math.max(0,Math.min(1,t)));
const ambHex=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16));
const ambRgb=c=>'rgb('+c.map(v=>Math.round(v)).join(',')+')';
function ambStops(stops,x){   // stops: [[wert,'#rrggbb'],...] aufsteigend
  if(x<=stops[0][0]) return ambHex(stops[0][1]);
  for(let i=1;i<stops.length;i++){ const [x1,c1]=stops[i]; if(x<=x1){ const [x0,c0]=stops[i-1];
    return ambMix(ambHex(c0),ambHex(c1),(x-x0)/(x1-x0)); } }
  return ambHex(stops[stops.length-1][1]);
}
function ambSun(){   // [Aufgang, Untergang] in Minuten; Sonnenzeiten des Servers (ohne Internet), sonst Wetter, sonst 6:30 / 19:30
  const fd=frontData||{}, w=fd.weather||{}, su=fd.sun||{}, m=v=>{ const r=/^(\d{1,2}):(\d{2})/.exec(v||''); return r?(+r[1])*60+(+r[2]):null; };
  const a=m(su.rise)!=null?m(su.rise):m(w.sunrise), b=m(su.set)!=null?m(su.set):m(w.sunset);
  return (a!=null&&b!=null&&b>a) ? [a,b] : [390,1170];
}
function ambLight(){   // {L: 0 Nacht .. 1 Mittag, warm: 0..1 Naehe zur Daemmerung}
  const d=nowDate(), t=d.getHours()*60+d.getMinutes(), [r,s]=ambSun(), a=r-45, b=s+45;
  const L=(t<=a||t>=b) ? 0 : Math.pow(Math.sin(Math.PI*(t-a)/(b-a)),0.7);
  const warm=Math.max(0,1-Math.abs(t-r)/90,1-Math.abs(t-s)/90);
  return {L,warm};
}
const AMB_TEMP_BG=[[-10,'#14245e'],[0,'#1d4580'],[10,'#1d5a66'],[16,'#2c5248'],[22,'#6a4a14'],[28,'#7a3412'],[35,'#6e1616']];
const AMB_TEMP_FG=[[-10,'#8fb4ff'],[0,'#9fd0ff'],[10,'#8fe6e0'],[16,'#d6f0a0'],[22,'#ffd36a'],[28,'#ff9a4a'],[35,'#ff5f4f']];
function ambientColors(mode){   // -> {top,bot,fg} oder null (keine Daten)
  if(mode==='temp'){
    const tp=((frontData||{}).weather||{}).temp; if(tp==null||isNaN(+tp)) return null;
    const c=ambStops(AMB_TEMP_BG,+tp);
    return {top:ambMix(c,[0,0,0],.35), bot:c, fg:ambStops(AMB_TEMP_FG,+tp)};
  }
  if(mode==='light'){
    const {L,warm}=ambLight();
    let top=ambMix(ambHex('#03050b'),ambHex('#24598c'),L), bot=ambMix(ambHex('#080d1a'),ambHex('#4f86b3'),L);
    top=ambMix(top,ambHex('#2b2650'),warm*.6); bot=ambMix(bot,ambHex('#8a4a4a'),warm*.6);
    let fg=ambMix(ambHex('#7d8bb0'),ambHex('#fff8e0'),L); fg=ambMix(fg,ambHex('#ffb070'),warm*.55);
    return {top,bot,fg};
  }
  return null;
}
function ambientApply(){
  lpMark('Farbe');
  const sv=document.getElementById('saver'); if(!sv) return;
  const bg=ambientColors(AMB.bg), ck=ambientColors(AMB.clock);
  // Eigenes Bild: formatfuellend, leicht abgedunkelt (Uhr/Widgets bleiben lesbar)
  sv.style.background = (AMB.bg==='image' && AMB.img)
    ? 'linear-gradient(180deg,rgba(0,0,0,.18),rgba(0,0,0,.42)),url("'+AMB.img.replace(/"/g,'')+'") center/cover no-repeat'
    : bg ? 'linear-gradient(180deg,'+ambRgb(bg.top)+','+ambRgb(bg.bot)+')' : '';
  sv.classList.toggle('ambclk', !!ck);
  // Dunkler Himmel/Bild hinter der Uhr: Schrift hell, auch im hellen Theme (dort ist die
  // Rahmen-Tinte dunkel und waere auf dem Nachthimmel unlesbar)
  const lum=c=>c?(0.2126*c[0]+0.7152*c[1]+0.0722*c[2])/255:1;
  sv.classList.toggle('ambdark', (AMB.bg==='image'&&!!AMB.img) || (!!bg && (lum(bg.top)+lum(bg.bot))/2<0.45));
  if(ck) sv.style.setProperty('--amb-clock', ambRgb(ck.fg)); else sv.style.removeProperty('--amb-clock');
  svDeck();   // Hintergrund neu: deckt er die Seite darunter noch?
}
setInterval(ambientApply, 60000);
let screensaverCam=null;   // {uuid,name} | null - "Fenster zur Aussenwelt" (Screensaver-Kamera statt Kalender)
const WXI={
  sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2.4M12 19.6V22M2 12h2.4M19.6 12H22M4.9 4.9l1.7 1.7M17.4 17.4l1.7 1.7M19.1 4.9l-1.7 1.7M6.6 17.4l-1.7 1.7"/>',
  cloud:'<path d="M17.5 19a4.5 4.5 0 0 0 0-9 6 6 0 0 0-11.6 1.5A4 4 0 0 0 6.5 19z"/>',
  rain:'<path d="M17.5 15a4.5 4.5 0 0 0 0-9 6 6 0 0 0-11.6 1.5A4 4 0 0 0 6.5 15z"/><path d="M8 18v2M12 18v2.6M16 18v2"/>',
  drizzle:'<path d="M17.5 15a4.5 4.5 0 0 0 0-9 6 6 0 0 0-11.6 1.5A4 4 0 0 0 6.5 15z"/><path d="M9 18v1.4M13 18v1.4M15 18v1.4"/>',
  snow:'<path d="M17.5 15a4.5 4.5 0 0 0 0-9 6 6 0 0 0-11.6 1.5A4 4 0 0 0 6.5 15z"/><path d="M8 19h.01M12 20h.01M16 19h.01"/>',
  fog:'<path d="M17.5 14a4.5 4.5 0 0 0 0-9 6 6 0 0 0-11.6 1.5A4 4 0 0 0 6.5 14z"/><path d="M6 18h12M8 21h8"/>',
  storm:'<path d="M17.5 14a4.5 4.5 0 0 0 0-9 6 6 0 0 0-11.6 1.5A4 4 0 0 0 6.5 14z"/><path d="m13 14-3 4h3.5l-2.5 4"/>',
};
function wxSvg(k){ return svg(WXI[k]||WXI.cloud); }
// ---- Kalenderfarben (mehrere iCal-Abos) ----
// Der Server schickt je Termin Name und Farbe seines Kalenders mit; `calColors`
// schaltet die Farben ab (schlichte Anzeige, nur noch der Name als Tag).
function calDot(d,e){
  return (d && d.calColors!==false && e && e.color)
    ? '<span class="cdot" style="background:'+esc(e.color)+'"></span>' : '';
}
// Tag am Termin: der Kalender, aus dem er kommt. Bei nur einem Abo bleibt es
// die Ueberschrift — sonst stuende an jedem Termin dasselbe Wort.
function evTag(d,e){
  const n=(Array.isArray(d.cals)?d.cals.length:0);
  if(n>1) return (e&&e.cal)||'';
  return (d&&d.calName)||'';
}
function svCount(d){ const n=parseInt(d&&d.svEvents); return (n>=1&&n<=10)?n:3; }
// Die eingestellte Zahl ist eine OBERGRENZE — den Rest entscheidet der Schirm.
// Auf dem 480x480-Panel passen neben Wetter und Uhr etwa drei Termine; mehr
// wuerde oben das Wetter und unten die Termine abschneiden. Darum nach dem
// Zeichnen messen und von unten so lange Zeilen wegnehmen, bis es passt.
function svFit(){
  const saver=el('saver'), cal=el('svCal');
  if(!saver||!cal||cal.hidden) return;
  const platz=saver.clientHeight;
  const wrap=saver.querySelector('.sv-wrap');
  if(!platz||!wrap) return;                      // versteckt/noch nicht gemessen
  const zeilen=[...cal.querySelectorAll('.sv-ev')];
  for(let i=zeilen.length-1; i>=1 && wrap.getBoundingClientRect().height>platz; i--){
    zeilen[i].remove();
  }
}
// Legende: nur wenn es mehrere Kalender gibt UND die Farben an sind.
function fpLegendHTML(d){
  const cals=Array.isArray(d.cals)?d.cals:[];
  if(d.calColors===false || cals.length<2) return '';
  return '<div class="fp-leg">'+cals.map(c=>
    '<span><i style="background:'+esc(c.color||'')+'"></i>'+esc(c.name||'')+'</span>').join('')+'</div>';
}
function fmtTemp(t){ if(t==null||isNaN(t)) return '–'; return Number(t).toLocaleString(LANG,{minimumFractionDigits:1,maximumFractionDigits:1}); }
function tdeg(v){ return v==null?'–':(Math.round(v)+'°'); }
// Wetter (aktuell + Vorschau) als HTML - fuer den klassischen Screensaver und
// das Wetter-Widget im Screensaver-Raster.
function svWxHTML(w, days, det){
  const fc=(Array.isArray(w.forecast)?w.forecast:[]).slice(0, days||4);   // Widget: 1-3 Tage
  let html='<div class="now"><span class="ico '+esc(w.icon||'cloud')+'">'+wxSvg(w.icon)+'</span>'+
    '<span class="t">'+fmtTemp(w.temp)+'°</span>'+
    '<span class="meta"><span class="cond">'+esc(w.cond||'')+'</span>';
  if(w.hi!=null||w.lo!=null) html+='<span class="hl">Heute '+tdeg(w.hi)+' / '+tdeg(w.lo)+'</span>';
  html+='</span></div>';
  if(fc.length) html+='<div class="fore">'+fc.map((f,i)=>
    '<div class="fc'+(det&&f.det?' wxtap" data-fi="'+i+'"':'"')+'><span class="d">'+esc(f.day||'')+'</span>'+
    '<span class="ico '+esc(f.icon||'cloud')+'">'+wxSvg(f.icon)+'</span>'+
    '<span class="tt"><span class="mx">'+tdeg(f.hi)+'</span> <span class="mn">'+tdeg(f.lo)+'</span></span></div>').join('')+'</div>';
  return html;
}
// Termine als HTML (Ueberschrift + Eintraege).
function svEvHTML(evs, d){
  return '<div class="lbl">Nächste Termine</div>'+evs.map(e=>{
    const tag=evTag(d,e);
    return '<div class="sv-ev"><span class="when"><span class="day">'+esc(e.day||'')+'</span>'+
    '<span class="tm">'+esc(e.time||'')+'</span></span>'+
    '<span class="ttl">'+calDot(d,e)+esc(e.title||'')+'</span>'+
    (tag?'<span class="tag">'+esc(tag)+'</span>':'')+'</div>'; }).join('');
}
// Nur schreiben, wenn sich der Inhalt aendert: ein Neuaufbau kostet auf schwachen
// Panels Layout und Neuzeichnen des ganzen Bereichs, auch bei identischem Text.
function setHTML(node, html){ if(node._html!==html){ node.innerHTML=html; node._html=html; } }
function renderFront(){
  if(saverLayoutOn()){ renderSaverGrid(); return; }   // eigene Belegung statt klassischem Screensaver
  const wxEl=el('svWx'), calEl=el('svCal'), camEl=el('svCam'); if(!wxEl||!calEl) return;
  const d=frontData||{}, w=d.weather;
  if(w){
    const fc=Array.isArray(w.forecast)?w.forecast:[];
    wxEl.style.setProperty('--fc', Math.max(1,Math.min(7,fc.length))||4);
    setHTML(wxEl, svWxHTML(w)); wxEl.hidden=false;
  } else { wxEl.hidden=true; setHTML(wxEl, ''); }
  // Wie viele Termine auf die Uhr-Seite passen, sagt die Einstellung — mit
  // mehreren Kalendern sind drei schnell zu wenig, um den Tag zu sehen.
  const evs=(Array.isArray(d.events)?d.events:[]).slice(0,svCount(d));
  let camShown=false;
  if(evs.length){
    setHTML(calEl, svEvHTML(evs, d));
    calEl.hidden=false;
    if(camEl){ camEl.hidden=true; stopScreensaverCam(); }
  } else {
    calEl.hidden=true; setHTML(calEl, '');
    // "Fenster zur Aussenwelt": nur starten, wenn der Screensaver auch wirklich
    // sichtbar ist - renderFront() laeuft sonst auch im Hintergrund mit jedem
    // periodischen Wetter/Kalender-Push (alle ~15 Min), das soll den MJPEG-
    // Stream nicht unnoetig auf jeder normalen Tab-Ansicht mitlaufen lassen.
    if(camEl && screensaverCam && screensaverCam.uuid && saverOn()){
      renderScreensaverCam(camEl); camShown=true;
    } else if(camEl){ camEl.hidden=true; stopScreensaverCam(); }
  }
  // Kompakt-Layout aktivieren, sobald Wetter, Termine oder die Kamera angezeigt werden.
  const wrap=document.querySelector('.sv-wrap');
  if(wrap) wrap.classList.toggle('rich', !!w || evs.length>0 || camShown);
  svFit();
}
// ---- Screensaver-Raster (eigene Belegung je Panel-Profil) ----
// Raster 3x3 je 480er-Display bzw. 6x3 bei Split (X2i). Widgets: Uhr, Wetter,
// Kalender, Tuerstation und Loxone-Kacheln (gleiche Kacheln/Bedienung wie im
// Raster). Ohne Belegung bleibt der klassische Screensaver. Schliessen per X
// und/oder Wischgesten (je Profil waehlbar); ist nichts gewaehlt, schliesst
// wie bisher ein Tipp auf eine freie Stelle.
let saverCfg=null;    // {items:[{type,x,y,w,h,...}], exit:[...]} | null
let saverData=null;   // {tiles:{uuid:item}, intercoms:{uuid:{name,blocks}}}
const SWIPE_MIN_PX=80;
function saverLayoutOn(){ return !!(saverCfg && saverCfg.items && saverCfg.items.length); }
function saverGrid(){ return (saverCfg && saverCfg.grid===2) ? 2 : 3; }   // Dashboard-Raster 2x2 oder 3x3
function saverCols(){ return ((themeSplit && window.innerWidth > window.innerHeight && !isPhone()) ? 2 : 1) * saverGrid(); }
// Handy: beide Dashboard-Flaechen untereinander (rechte unter die linke)
function saverRows(){ return (isPhone() && themeSplit ? 2 : 1) * saverGrid(); }
function saverExit(k){ return !!(saverCfg && (saverCfg.exit||[]).indexOf(k)>=0); }
function svClockHTML(it){
  return '<div class="svw-clock al-'+esc(it.align||'center')+'"><div class="t"></div>'+
    (it.date!=='none'?'<div class="d" data-fmt="'+esc(it.date||'short')+'"></div>':'')+'</div>';
}
function tickSaverClocks(d){
  d=d||nowDate();
  document.querySelectorAll('.svw-clock').forEach(c=>{
    const t=c.querySelector('.t'), ts=fmtCached('t').format(d);
    if(t&&t.textContent!==ts){ t.textContent=ts; c.style.setProperty('--n', ts.length); }
    const dd=c.querySelector('.d'); if(dd){ const ds=dd.dataset.fmt==='long'
      ? fmtCached('dl').format(d)
      : fmtCached('ds').format(d);
      if(dd.textContent!==ds) dd.textContent=ds; }
  });
}
function svWidgetHTML(it, sd){
  sd=sd||saverData;
  const d=frontData||{};
  if(it.type==='clock') return svClockHTML(it);
  if(it.type==='weather'){ const nd=Math.min(it.days||3,3);   // max. 3 Tage (alte Konfig mit 4 -> 3)
    return d.weather
    ? '<div class="sv-wx svw-wx'+(it.h>1&&Array.isArray(d.weather.hourly)?' wx-curve':'')+'" style="--fc:'+Math.max(1,Math.min(nd,(d.weather.forecast||[]).length))+'">'+svWxHTML(d.weather, nd, !!it.detail)+
        (it.h>1&&Array.isArray(d.weather.hourly)?'<div class="fp-curve svw-curve">'+fpCurve(d.weather.hourly)+'</div>':'')+'</div>'
    : '<div class="svw-empty">Kein Wetter konfiguriert</div>'; }
  if(it.type==='calendar'){
    const n=it.h===1?2:(it.h===2?4:6), evs=(Array.isArray(d.events)?d.events:[]).slice(0,n);
    return evs.length ? '<div class="sv-cal svw-cal">'+svEvHTML(evs, d)+'</div>'
                      : '<div class="svw-empty">Keine Termine</div>';
  }
  if(it.type==='status'){
    const st=((sd&&sd.statuses)||{})[(it.ctls||[]).join(',')+'#'+(it.trk||'')];
    if(!st||!(st.chips||[]).length) return '<div class="svw-empty">'+((it.ctls||[]).length?'Status lädt …':'Keine Bausteine gewählt')+'</div>';
    const wide=it.w>1, tall=it.h>1;
    const chip=c=>'<button type="button" class="stchip lv-'+esc(c.level)+'" data-stid="'+esc(c.id)+'" title="'+esc(c.name+': '+c.text)+'">'+stIco(c)+
      '<span class="stn">'+esc(c.name)+'</span>'+(wide?'<span class="stt">'+esc(c.text)+'</span>':'')+'</button>';
    const list=wide?'<div class="stlist">'+(st.chips||[]).filter(c=>c.level!=='ok').flatMap(c=>(c.detail&&c.detail.length?c.detail:[c.name+': '+c.text]).map(d=>
      '<div class="stli lv-'+esc(c.level)+'">'+stDet(d)+'</div>')).slice(0,6).join('')+
      ((st.log||[]).length&&tall?'<div class="stlog">'+st.log.slice(0,3).map(esc).join(' · ')+'</div>':'')+'</div>':'';
    return '<div class="stw lv-'+esc(st.level)+(it.look==='color'?' look-color':' look-auto')+(wide?' wide':'')+(tall?' tall':'')+'" data-stkey="'+esc((it.ctls||[]).join(',')+'#'+(it.trk||''))+'">'+
      '<div class="sthd">'+stHeadIco(st.level)+'<span>'+esc(st.head)+'</span></div>'+
      '<div class="stbody"><div class="stchips">'+(st.chips||[]).slice(0,4).map(chip).join('')+'</div>'+list+'</div>'+
      '<div class="stft">'+esc(st.foot||'')+'</div></div>';
  }
  if(it.type==='quick') return qsHTML(it, sd);
  if(it.type==='camera'){
    const cams=camList(it,sd);
    if(!cams.length) return '<div class="svw-empty">Keine Kamera eingerichtet</div>';
    // je Kamera ein Bild uebereinander: Umschalten blendet nur um (bis 3 Kameras laufen parallel)
    return '<div class="sv-cam svw-cam svw-camsw" data-cams="'+esc(cams.map(c=>c.id).join(','))+'"><div class="sv-cam-frame">'+
      '<div class="camskel" aria-hidden="true">'+svg(ICONS.cam)+'</div>'+
      cams.map((c,i)=>'<img class="sv-cam-img camimg" data-ci="'+i+'" alt="">').join('')+'<div class="sv-cam-status"></div><div class="camlbl"></div>'+
      (cams.length>1?'<div class="campills">'+cams.map((c,i)=>'<button type="button" class="campill" data-ci="'+i+'" title="'+esc(c.name||'')+'">'+(i+1)+'</button>').join('')+'</div>':'')+
      '</div></div>';
  }
  if(it.type==='intercom'){
    const ic=(sd&&sd.intercoms||{})[it.uuid];
    if(!ic) return '<div class="svw-empty">Türstation lädt …</div>';
    const video=(ic.blocks||[]).find(b=>b.k==='video');
    // Aktionen der Tuerstation (Tueroeffner, Licht ...) wie in der Detailansicht
    const row=(ic.blocks||[]).find(b=>b.k==='row'&&b.act), acts=((row&&row.cells)||[]).filter(c=>c&&c.cmd);
    return '<div class="sv-cam svw-cam"><div class="lbl">'+esc(ic.name||'Kamera')+'</div>'+
      '<div class="sv-cam-frame">'+(video?'<img class="sv-cam-img" alt=""><div class="sv-cam-status"></div>'
        :'<div class="sv-cam-status">Kein Video konfiguriert</div>')+
      (acts.length?'<div class="icacts">'+acts.map(c=>'<button type="button" class="icab" data-u="'+esc(c.cmd.uuid)+'" data-c="'+esc(c.cmd.cmd)+'">'+esc(c.label||'')+'</button>').join('')+'</div>':'')+
      '</div></div>';
  }
  if(it.type==='tile'||it.type==='room'||it.type==='cat'){   // Baustein- oder Raum-/Kategorie-Kachel
    const t=(sd&&sd.tiles||{})[it.uuid];
    return t ? tileHtml(t,'') : '<div class="svw-empty">…</div>';
  }
  if(it.type==='wxdetail'){
    const w=d.weather; if(!w) return '<div class="svw-empty">Kein Wetter konfiguriert</div>';
    return '<div class="svw-card svw-wxd"><div class="lbl">Wetter</div>'+
      (Array.isArray(w.hourly)?'<div class="fp-curve">'+fpCurve(w.hourly)+'</div>':'')+
      (it.h>1||!Array.isArray(w.hourly)?fpWeatherDetailHTML(w):'')+'</div>';
  }
  // Live-Widgets: hier nur das Geruest (aendert sich selten), die Werte zeichnet
  // svPaintLive() bei jedem Push nach - Energiefluss-Punkte laufen so weiter.
  if(it.type==='energy') return svLive(it, sd)
    ? '<div class="svw-card svw-energy"><div class="epane-host"></div></div>' : '<div class="svw-empty">Energiefluss lädt …</div>';
  if(it.type==='chart'){
    const c=svLive(it, sd); if(!c) return '<div class="svw-empty">Verlauf lädt …</div>';
    // Zeitraum ist im Konfigurator fest gewaehlt -> keine Zeitraum-Knoepfe
    return '<div class="svw-card svw-chart"><div class="cphead"><div class="cpname"></div><div class="cpval"></div></div>'+
      (c.blocks||[]).map(b=>chartBoxHtml(Object.assign({},b,{ranges:null}))).join('')+'</div>';
  }
  // Audio wie die Detailansicht des Audio-Bausteins: Cover blass im Hintergrund,
  // Kopf (Raum + Zone), Titel mittig, Lautstaerke-Balken rechts, Pillen unten.
  if(it.type==='player') return svLive(it, sd) ? (it.w*it.h===1?playerMiniHtml():playerCardHtml())
    : '<div class="svw-empty">Audio lädt …</div>';
  return '';
}
// Geruest des Audio-Widgets (auch Split-Player): Bausteine der Audio-Detailansicht
// Audio 1x1: Cover und Titel zuerst, die Zone klein. Im 3er-Raster nur Play/Pause, im 2er auch Zurueck/Weiter.
// Lautstaerke und Quellen oeffnet ein Tipp auf die Karte (Musikseite).
function playerMiniHtml(){
  return '<div class="svw-card svw-player mini"><div class="dcover" aria-hidden="true"><img alt=""></div>'+
      '<div class="pmc" aria-hidden="true">'+svg(ICONS.music)+'<img alt=""></div><span class="pmr"></span><b class="spt"></b>'+
      '<div class="sptr">'+['prev','play','next'].map(k=>'<div class="btn" data-pm="'+k+'" role="button"></div>').join('')+'</div></div>';
}
function svPaintMini(cell, card, d, id){
  const pick=k=>d.find(b=>b.k===k), hd=pick('dhead')||{}, title=pick('title')||{}, cells=(pick('row')||{}).cells||[];
  const wort=title.state||'', laeuft=wort==='Spielt', da=laeuft||wort==='Pause', src=da&&(pick('cover')||{}).src;
  if(!card._id){ card.addEventListener('click',ev=>{ ev.stopPropagation(); if(!ev.target.closest('[data-pm]')) qsGo(cell,card._id); });
    card.querySelectorAll('[data-pm]').forEach(n=>tippen(n,()=>n._c&&n._c.cmd,c=>sendCmd(c.uuid,c.cmd))); }
  card._id=id; card.classList.toggle('hascov',!!src);
  card.querySelectorAll('img').forEach(img=>{ if(!src){ img.removeAttribute('src'); img.style.opacity='0'; if(img.closest('.dcover')) covTintOff(card); }
    else if(img.getAttribute('src')!==src){ img.style.opacity='0'; img.onload=()=>{ img.style.opacity=''; if(img.closest('.dcover')) covTint(card,img); }; img.onerror=()=>img.style.opacity='0'; img.src=src; } });
  const ort=hd.room||hd.name||'', t=title.text||wort; card.querySelector('.spt').textContent=t;
  card.querySelector('.pmr').textContent=(wort==='Pause'&&t!=='Pause'?'Pause · ':'')+ort;
  card.querySelectorAll('[data-pm]').forEach(n=>{ const k=n.dataset.pm, c=cells.find(c=>k==='play'?(c.icon==='play'||c.icon==='pause'):c.icon===k); n._c=c; n.hidden=!c; if(!c) return;
    if(n._i!==c.icon){ n._i=c.icon; n.innerHTML=cellIco(c.icon); n.setAttribute('aria-label',dsT({prev:'Zurück',next:'Weiter',play:'Abspielen',pause:'Pause'}[c.icon])); } });
}
function playerCardHtml(){
  return '<div class="svw-card svw-player"><div class="dcover" aria-hidden="true"><img alt=""></div>'+
      '<div class="dhead"><div class="droom"></div><div class="dname"></div></div>'+
      '<div class="amid"><div class="amsp"></div><div class="amt"><b class="spt"></b><span class="sps"></span></div>'+
      '<div class="avol"><div class="btn" data-av="1" role="button" aria-label="'+esc(dsT('Lauter'))+'">'+svg(ICONS.plus)+'</div>'+
      '<div class="avbar"><i></i><b></b></div><div class="btn" data-av="-1" role="button" aria-label="'+esc(dsT('Leiser'))+'">'+svg(ICONS.minus)+'</div></div></div>'+
      '<div class="brow act sptr"></div></div>';
}
function svLive(it, sd){
  sd=sd||saverData||{};
  if(it.type==='energy') return (sd.energy||{})[it.uuid]||null;
  if(it.type==='chart') return (sd.charts||{})[it.uuid+'|'+(it.range||'24h')]||null;
  if(it.type==='player') return (sd.players||{})[it.uuid]||null;
  return null;
}
// Werte der Live-Widgets in das bestehende Geruest zeichnen.
function svPaintLive(cell, it, sd){
  const d=svLive(it, sd); if(!d) return;
  if(it.type==='energy'){ const h=cell.querySelector('.epane-host'); if(h) paintEnergy(h,d,2); return; }
  const key=loxIcoN+JSON.stringify(d); if(cell._live===key) return; cell._live=key;
  if(it.type==='chart'){
    const pg=cell.querySelector('.svw-chart'); if(!pg) return;
    pg.querySelector('.cpname').textContent=d.name||''; pg.querySelector('.cpval').textContent=d.value||'';
    paintCharts(pg, d.blocks||[]); return;
  }
  if(it.type==='player') svPaintPlayer(cell, d, it.uuid);
}
// lite (Shelly, ohne Weichzeichner): statt des Covers nur ein Ton in seiner kraeftigsten Farbe.
// 16x16 abtasten, Pixel mit hoechster Saettigung x Helligkeit; durchsichtige Pixel zaehlen nicht,
// graue/weisse/schwarze Cover (Saettigung < 0,2) bekommen keinen Ton. Einmal je Coverwechsel.
function covTintOff(card){ card.classList.remove('covtint'); card.style.removeProperty('--cov-tint-rgb'); }
function covTint(card,img){
  covTintOff(card);
  try{ const n=16, c=document.createElement('canvas'); c.width=c.height=n; const g=c.getContext('2d');
    g.drawImage(img,0,0,n,n); const d=g.getImageData(0,0,n,n).data; let best=null, bs=0;
    for(let i=0;i<d.length;i+=4){ if(d[i+3]<128) continue;
      const r=d[i]/255, gg=d[i+1]/255, b=d[i+2]/255, mx=Math.max(r,gg,b), mn=Math.min(r,gg,b), sat=mx?(mx-mn)/mx:0;
      if(sat>=0.2 && sat*mx>bs){ bs=sat*mx; best=[d[i],d[i+1],d[i+2]]; } }
    if(best){ card.style.setProperty('--cov-tint-rgb',best.join(',')); card.classList.add('covtint'); } }
  catch(e){}   // fremde Quelle ohne CORS: ohne Ton
}
// Audio-Widget: Bloecke wie der Split-Player ({k:dhead|cover|title|row|slider}),
// gezeichnet mit den Bausteinen der Audio-Detailansicht (dcover, amid, avol, brow.act).
function svPaintPlayer(cell, d, id){
  const pick=k=>d.find(b=>b.k===k);
  const hd=pick('dhead'), cover=pick('cover'), title=pick('title'), row=pick('row'), sl=pick('slider');
  const card=cell.querySelector('.svw-player'); if(!card) return;
  if(card.classList.contains('mini')){ svPaintMini(cell, card, d, id); return; }
  // Kopf/Titel antippen -> Detailansicht wie bei der Kachel (Lautstaerke/Pillen bedienen sich selbst)
  if(id&&card._id!==id){ if(!card._id) card.querySelectorAll('.dhead,.amt').forEach(n=>n.addEventListener('click',ev=>{ ev.stopPropagation(); qsGo(cell, card._id); })); card._id=id; }
  const img=card.querySelector('.dcover img'), src=cover&&cover.src;
  card.classList.toggle('hascov', !!src);
  if(src){ if(img.getAttribute('src')!==src){ covTintOff(card); img.style.opacity='0'; img.onload=()=>{ img.style.opacity=''; covTint(card,img); }; img.onerror=()=>img.style.opacity='0'; img.src=src; } }
  else { img.removeAttribute('src'); covTintOff(card); }
  card.querySelector('.dhead .droom').textContent=hd?(hd.room||''):'';
  card.querySelector('.dhead .dname').textContent=hd?(hd.name||''):'';
  card.querySelector('.spt').textContent=title?(title.text||''):'';
  card.querySelector('.sps').textContent=title?(title.sub||''):'';
  // Knoepfe nur bei geaendertem Aufbau neu (Lautstaerke/Titel aendern sich oft); Befehl haengt am Knoten (_c)
  const tr=card.querySelector('.sptr'), cells=(row&&row.cells)||[];
  const th=cells.map(cellHtml).join('');
  if(tr._h!==th){ tr._h=th; tr.innerHTML=th; tr.className='brow act sptr'+actCls(cells);
    tr.querySelectorAll('[data-c]').forEach(n=>n.addEventListener('pointerdown',ev=>{ ev.preventDefault(); const c=n._c; if(c&&c.cmd) sendCmdQ(c.cmd.uuid,c.cmd.cmd); })); }
  tr.querySelectorAll('[data-c]').forEach(n=>{ n._c=cells[+n.dataset.c]; });
  // Lautstaerke: derselbe Balken wie in der Detailansicht (einmal binden, dann nur Werte)
  const av=card.querySelector('.avol'); av.hidden=!(sl&&sl.cmd);
  if(sl&&sl.cmd){ const vol={value:+sl.value||0, min:sl.min??0, max:sl.max??100, cmd:sl.cmd, lock:!!sl.lock};
    if(!card._am) bindAudio(card,{vol}); else avSoll(card,vol); }
}
// ---- Schnellstart (Widget "quick") ----
// Zeilen kommen vom Server (wd.quick[uuid] = {name, room, kind, state, on, move, pct, hold, secured,
// b:[{k, cmd, on, stop}]}). Das Geruest (qsHTML) aendert sich nur mit der Belegung; Werte zeichnet
// qsPaint bei jedem Push in die bestehenden Knoten - ein laufendes Halten (Tor) bleibt so erhalten.
// Anzahl fest je Groesse: 2x2 -> 4 je Feldhoehe; 3x3 Breite 1 -> 2 je Feldhoehe (geteilte Zeile),
// Breite 2 -> 2 / 5 / 8 (Zeile wie im 2x2-Raster). Mehr Gespeichertes wird nicht gezeigt.
const QS_IC={up:'<path d="M12 19V5"/><path d="m6 11 6-6 6 6"/>', down:'<path d="M12 5v14"/><path d="m6 13 6 6 6-6"/>',
  prev:'<path d="m15 6-6 6 6 6"/>', next:'<path d="m9 6 6 6-6 6"/>',
  tap:'<circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="1.6" fill="currentColor"/>', ok:'<path d="m5 12.5 4.5 4.5L19 7.5"/>',
  play:'<path d="M8 5.5v13l10.5-6.5z"/>', pause:'<path d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z"/>', stop:'<rect x="7" y="7" width="10" height="10" rx="1.5"/>'};
const QS_TXT={off:'Aus',on:'Ein',open:'Auf',close:'Zu'};
const QS_ARIA={up:'Auf',down:'Ab',prev:'Vorherige',next:'Nächste',tap:'Auslösen',play:'Abspielen',pause:'Pause',off:'Aus',on:'Ein',open:'Auf',close:'Zu'};
const QS_HOLD_MS=1000, QS_LP_MS=550, QS_SLOP=10;
function qsGrid(sd){ return (sd&&sd===saverData) ? saverGrid() : (view&&view.grid===2?2:3); }
function qsCount(g,w,h){ return g===2 ? 4*h : (w>=2 ? ([0,2,5,8][h]||2) : 2*h); }
function qsKeyHTML(b){
  if(b.stop) return svgF(QS_IC.stop);
  if(b.k==='play'||b.k==='pause') return svgF(QS_IC[b.k]);
  if(QS_TXT[b.k]) return '<span>'+QS_TXT[b.k]+'</span>';
  return svg(QS_IC[b.k]||QS_IC.tap); }
function qsHTML(it, sd){
  const g=qsGrid(sd), n=qsCount(g,it.w,it.h), split=g===3&&it.w===1, Q=(sd&&sd.quick)||{};
  const cls='qsw '+(split?'qs-split':'qs-line');
  const rows=(it.ctls||[]).filter(u=>Q[u]).slice(0,n);   // fehlende/ausgeblendete ruecken nach
  if(!rows.length) return '<div class="'+cls+'" style="--qn:1"><div class="svw-empty">'+(!(it.ctls||[]).length?'Keine Bausteine gewählt':(sd&&sd.quick?'Bausteine nicht verfügbar':'Schnellstart lädt …'))+'</div></div>';
  return '<div class="'+cls+'" style="--qn:'+n+'">'+rows.map(u=>{ const r=Q[u], bs=r.b||[];
    const lb=bs.some(b=>QS_TXT[b.k]);
    return '<div class="qsr k-'+esc(r.kind)+(lb?' lb':'')+'" data-u="'+esc(u)+'"><div class="qsn"><span class="qsnm">'+esc((it.names||{})[u]||r.name||'')+'</span><span class="qst"></span><span class="qss"></span></div>'+
      (bs.length?'<div class="qsb'+(bs.length===1?' one':'')+(lb?' lbl':'')+'">'+
        bs.map((b,j)=>'<button type="button" class="qsk" data-j="'+j+'"><span class="qsic"></span></button>').join('')+'<span class="qsm"></span></div>':'')+
      '<i class="qsp"></i></div>'; }).join('')+'</div>';
}
function qsPaint(cell, it, sd){
  const Q=(sd&&sd.quick)||{};
  cell.querySelectorAll('.qsr').forEach(row=>{ const r=Q[row.dataset.u]; if(!r) return; row._r=r;
    const st=String(r.state||''), on=!!r.on;
    const sub = r.kind==='light' ? (on?'Szene <b>'+esc(st)+'</b>':'Aus')
      : r.kind==='radio' ? esc(st)
      : (r.room&&!r.move?esc(r.room)+' · ':'')+(on?'<b>'+esc(st)+'</b>':esc(st));
    const ss=row.querySelector('.qss'); if(ss&&!ss._hint&&ss._h!==sub){ ss._h=sub; ss.innerHTML=sub; }
    const mid=(r.move&&r.pct!=null)?r.pct+(r.kind==='shade'?' % zu':' % offen'):st;
    const m=row.querySelector('.qsm'); if(m&&!m._hint&&m.textContent!==mid) m.textContent=mid;
    const qt=row.querySelector('.qst'); if(qt&&!qt._hint&&qt.textContent!==mid) qt.textContent=mid;
    row.classList.toggle('on', on); row.classList.toggle('mv', !!r.move);
    // Linie = Oeffnungsgrad (Rollladen: pct ist der Schliessgrad)
    const pl=row.querySelector('.qsp'); if(pl) pl.style.width=(r.move&&r.pct!=null?Math.max(2,r.kind==='shade'?100-r.pct:r.pct):0)+'%';
    row.querySelectorAll('.qsk').forEach(k=>{ const b=(r.b||[])[+k.dataset.j]; if(!b) return;
      k.classList.toggle('on', !!(b.on&&(b.stop||b.k==='on')));
      k.setAttribute('aria-label', b.stop?'Stopp':(QS_ARIA[b.k]||b.k));
      const h=qsKeyHTML(b); k._h=h;
      if(!k._okT){ const ic=k.firstChild; if(ic._h!==h){ ic._h=h; ic.innerHTML=h; } } });
  });
}
function qsGo(cell, id){ if(cell.closest('#saver')) saverNav({view:'control', id}); else { zoomFrom(cell); nav({view:'control', id}); } }
// Rueckmeldung: sofort kurz gruen (Taster: Haken 600 ms). Bei PIN-Bausteinen erst nach der Abfrage nichts vortaeuschen.
function qsFire(k, row){
  const r=row._r, b=r&&(r.b||[])[+k.dataset.j]; if(!b||!b.cmd) return;
  const sec=r.secured||isSec(b.cmd.uuid);
  row._fired=Date.now(); _pressEl=null; sendCmd(b.cmd.uuid, b.cmd.cmd, r.secured);
  if(sec) return;
  const ic=k.firstChild, tap=b.k==='tap', ms=tap?600:320;
  k.classList.add('ok'); clearTimeout(k._okT);
  if(tap){ ic._h=''; ic.innerHTML=svg(QS_IC.ok); }
  k._okT=setTimeout(()=>{ k._okT=0; k.classList.remove('ok'); if(ic._h!==k._h){ ic._h=k._h; ic.innerHTML=k._h; } }, ms);
}
// Tor ohne Halten angetippt: kurzer Hinweis statt Befehl
function qsHint(row){
  const ss=row.querySelector('.qss'), t=row.classList.contains('qs-hint');
  const el2=(row.closest('.qs-split')?row.querySelector('.qst'):ss); if(!el2) return;
  clearTimeout(row._hintT); if(!t){ el2._hint=1; el2._prev=el2.innerHTML; }
  row.classList.add('qs-hint'); el2.textContent=el2===ss?'1 s halten':'halten';
  row._hintT=setTimeout(()=>{ row.classList.remove('qs-hint'); el2._hint=0; el2.innerHTML=el2._prev||''; if(el2===ss) ss._h=el2._prev; }, 1400);
}
// Nach Halten/langem Druecken: das Loslassen darf nicht als Tipp auf das landen, was inzwischen
// darunter liegt (PIN-Tastatur, Detailansicht). Den naechsten Klick einmalig verschlucken.
function qsEatClick(){
  const off=()=>{ document.removeEventListener('click',eat,true); document.removeEventListener('pointerup',up,true); clearTimeout(tm); };
  const eat=e=>{ off(); e.stopImmediatePropagation(); e.preventDefault(); };
  const up=()=>{ document.removeEventListener('pointerup',up,true); setTimeout(off,350); };   // Klick folgt direkt aufs Loslassen
  const tm=setTimeout(off,10000);
  document.addEventListener('click',eat,true); document.addEventListener('pointerup',up,true); }
function qsBind(cell){
  const w=cell.querySelector('.qsw'); if(!w||w._bound) return; w._bound=true;
  const split=w.classList.contains('qs-split');
  let P=null;   // laufende Beruehrung {x,y,k,row,ht,lt}
  const stop=()=>{ if(!P) return; clearTimeout(P.ht); clearTimeout(P.lt); if(P.k) P.k.classList.remove('hold'); P=null; };
  w.addEventListener('pointerdown', e=>{
    if(e.button>0) return; stop();
    const row=e.target.closest('.qsr'); if(!row||!row._r) return;
    const k=e.target.closest('.qsk'), b=k&&(row._r.b||[])[+k.dataset.j];
    P={x:e.clientX, y:e.clientY, k:null, row};
    if(k&&b&&row._r.hold&&!b.stop){   // Tor: Fuellung laeuft, Befehl erst nach 1 s
      P.k=k; void k.offsetWidth; k.classList.add('hold');
      P.ht=setTimeout(()=>{ const kk=P&&P.k; if(!kk||!kk.isConnected) return; kk.classList.remove('hold'); P.fired=true;
        qsEatClick(); if(!justLeftSaver()) qsFire(kk,row); }, QS_HOLD_MS);
    } else if(split){                  // 3x3: Detailansicht per langem Druecken
      P.lt=setTimeout(()=>{ if(!P) return; qsEatClick(); const id=row.dataset.u; stop(); qsGo(cell,id); }, QS_LP_MS);
    }
  });
  w.addEventListener('pointermove', e=>{ if(P&&Math.hypot(e.clientX-P.x,e.clientY-P.y)>QS_SLOP) stop(); });
  ['pointerup','pointercancel','pointerleave'].forEach(t=>w.addEventListener(t, ()=>stop()));
  w.addEventListener('contextmenu', e=>e.preventDefault());
  w.addEventListener('click', e=>{
    e.stopPropagation();
    if(justLeftSaver()) return;
    const row=e.target.closest('.qsr'); if(!row||!row._r) return;
    const k=e.target.closest('.qsk');
    if(k){ const b=(row._r.b||[])[+k.dataset.j]; if(!b) return;
      if(row._r.hold&&!b.stop){ qsHint(row); return; }
      // Doppeltipp auf den Rollladen: der Knopf ist sofort Stopp - der zweite Tipp (< 600 ms) haelt ihn sonst gleich wieder an
      if(b.stop&&(row._r.kind==='shade'||row._r.kind==='window')&&Date.now()-(row._fired||0)<600) return;
      qsFire(k,row); return; }
  });
  // Name: eigener Klick-Empfaenger. 2x2/Breite 2 oeffnet die Detailansicht; in der geteilten Zeile
  // (3x3) bewusst ohne Wirkung - der Empfaenger verhindert aber, dass die Touch-Korrektur des
  // Browsers einen Tipp auf den Namen auf den Knopf darunter umlenkt.
  w.querySelectorAll('.qsn').forEach(n=>n.addEventListener('click', e=>{ e.stopPropagation();
    if(split||justLeftSaver()) return; const row=n.closest('.qsr'); if(row) qsGo(cell,row.dataset.u); }));
}
// Statusleiste oben im Dashboard (Profil: saver.bar, bis zu 4 Bausteine).
// Neutral, solange alles normal ist; faerbt sich bei Hinweis/Alarm/scharf und
// zeigt dann einen kurzen Text. Tipp -> Status-Seite mit allen Details.
let _svStPrev={};
function svStRender(){
  const host=el('svSt'); if(!host) return;
  const had=host.children.length>0;
  queueMicrotask(()=>{ if((host.children.length>0)!==had && (document.documentElement.classList.contains('sqfit') || document.documentElement.classList.contains('adaptive'))) applyScale(); });
  const b=saverData&&saverData.bar, chips=(b&&b.chips)||[];
  // Nur Symbole: Anzahl (z.B. offene Fenster) als Plakette oben rechts wie bei
  // Mail-Apps; reine Zustaende (scharf, ausgeloest ...) nur ueber die Symbolfarbe.
  // Status-Bausteine (Loxone-Statusbaustein): je Eintrag Symbol, Text oder beides
  // (Profil: barShow). Text/Symbol/Farbe liefert der Miniserver, hier nur Anzeige.
  const stMode=c=>(c.stext&&(c.smode==='text'||c.smode==='both'))?c.smode:'icon';
  const html=chips.map(c=>{ const n=+c.count||0, md=stMode(c);
    let ico=n>0?cbHtml(stIco(c),n,'',0,true):'<span class="svsico">'+stIco(c)+'</span>';
    if(c.slox&&c.sicon) ico='<span class="svsico"><span class="stci" style="--u:url(\''+esc(c.sicon)+'\')'+(c.scolor?';color:'+esc(c.scolor):'')+'"></span></span>';
    return '<button type="button" class="svsti lv-'+esc(c.level)+(md!=='icon'?' sttxt':'')+'" data-stid="'+esc(c.id)+'" title="'+esc(c.name+(c.text?': '+c.text:''))+'">'+
      (md==='text'?'':ico)+(md!=='icon'?'<span class="svstt">'+esc(c.stext)+'</span>':'')+'</button>'; }).join('');
  const hasTxt=chips.some(c=>stMode(c)!=='icon');
  host.classList.toggle('txt', hasTxt);
  // Leiste mit Texten darf zweizeilig werden: Raster darunter um die echte Hoehe verschieben
  { const sv=el('saver'), bar=el('svBar');
    if(sv&&bar) requestAnimationFrame(()=>{ const h=hasTxt&&host.parentNode===bar ? bar.scrollHeight : 0;
      sv.classList.toggle('bar2', h>56); if(h>56) sv.style.setProperty('--svbar-h', h+'px'); }); }
  if(host._html!==html){ host._html=html; host.innerHTML=html;
    // 480 px: ab 5 Eintraegen kompakter; passt es dann noch nicht, nur Symbole
    // (Zustand bleibt ueber Farbe/Hintergrund sichtbar, Text steht im Info-Fenster).
    host.classList.toggle('many', chips.length>4); host.classList.remove('tight');
    if(!hasTxt && host.scrollWidth>host.clientWidth+1) host.classList.add('tight');
    host.querySelectorAll('.svsti').forEach(n=>{ const id=n.dataset.stid, l=[...n.classList].find(x=>x.startsWith('lv-'));
      if(_svStPrev[id]&&_svStPrev[id]!==l) animOnce(n,'an-pop'); _svStPrev[id]=l; }); }
  if(!host._bound){ host._bound=true;
    ['pointerdown','touchstart','mousedown'].forEach(ev=>host.addEventListener(ev,e=>e.stopPropagation()));
    host.addEventListener('click',e=>{ e.stopPropagation(); const bb=saverData&&saverData.bar; if(!bb||!e.target.closest('.svsti')) return;
      stSheet(bb, id=>saverNav({view:'control', id})); }); }
}
// Aufbauen bzw. aktualisieren. Eine Zelle wird nur neu gezeichnet, wenn sich
// ihr Inhalt geaendert hat (Kamerabild laeuft sonst ununterbrochen weiter).
function renderSaverGrid(){
  const sv=el('saver'), g=el('svGrid'); if(!sv||!g) return;
  const on=saverLayoutOn();
  sv.classList.toggle('layout', on);
  el('svClose').hidden=!(on && saverExit('x'));
  if(!on){ g.querySelectorAll('.svw-cam img').forEach(camStop); g.innerHTML=''; el('svSt').innerHTML=''; return; }
  svStRender();
  const cols=saverCols(), gs=saverGrid(), ph=isPhone() && themeSplit;
  g.classList.add('cells'); g.classList.toggle('g3', gs===3);   // Kachelmasse wie im Tab
  g.style.setProperty('--svc', cols); g.style.setProperty('--svr', saverRows());
  const its = ph ? saverCfg.items.map(it=>(it.x<gs&&it.x+it.w>gs)?Object.assign({},it,{w:gs-it.x}):it)
                 : saverCfg.items.filter(it=>it.x+it.w<=cols);
  let place = ph ? (it=>it.x>=gs ? {c:it.x-gs, r:it.y+gs} : {c:it.x, r:it.y}) : null;
  let rows=saverRows(), phPortrait=false;
  // Handy hochkant: leere Zeilen entfallen (kein Loch zwischen Wetter und Kamera) und eine
  // Uhr ohne Nachbarn ueber die ganze Breite, mittig (wie auf iPad/quer). Nur Darstellung, Panels unberuehrt.
  let lay0=its;
  if(ph && !phoneLandscape()){
    const pl2=its.map(it=>{ const q=place(it); return Object.assign({},it,{x:q.c,y:q.r}); });
    const used=[...new Set(pl2.flatMap(it=>Array.from({length:it.h},(_,k)=>it.y+k)))].sort((a,b)=>a-b);
    if(used.length){
      const idx=r=>used.indexOf(r);
      lay0=pl2.map(it=>{ const rs=used.filter(r=>r>=it.y&&r<it.y+it.h);
        const o=Object.assign({},it,{y:idx(rs[0]),h:rs.length});
        if(it.type==='clock' && !pl2.some(o2=>o2!==it&&o2.y<it.y+it.h&&it.y<o2.y+o2.h)){ o.x=0; o.w=gs; o.align='center'; }
        return o; });
      rows=used.length; place=null; phPortrait=true; g.style.setProperty('--svr', rows); } }
  const pl=phoneLandscape()&&!place&&!phPortrait, lay=pl ? fillGaps(its, cols, rows) : lay0;
  // Handy quer: Reihen nach Inhalt gewichten - eine reine Uhr-Reihe braucht wenig Hoehe
  // (0,618 : 1, goldener Schnitt), Wetter/Kamera bekommen den Rest statt gequetscht zu werden.
  g.style.gridTemplateRows = (pl||phPortrait) ? Array.from({length:rows},(_,r)=>{
      const inRow=lay.filter(it=>it.y<=r&&r<it.y+it.h);
      return (inRow.length&&inRow.every(it=>it.type==='clock'&&it.h===1)) ? 'minmax(0,.618fr)' : 'minmax(0,1fr)'; }).join(' ') : '';
  renderLayout(g, lay, saverData, place, saverOn());
}
// Handy quer (flach, Touch): Widgets wachsen in leere Nachbarzellen ihrer Zeile,
// damit ein nicht voll belegtes Dashboard keine Loecher zeigt. Nur Darstellung -
// gespeichert wird nichts. Panels (Shelly 960x480) sind hoeher und bleiben unberuehrt.
// Testweise NUR auf Handys: Handy-Profil oder Handy-Browser (iPhone / Android Mobile) - nie Panels oder Tablets.
// Handy quer: Handy-Profil, Handy-Browser oder ein Fenster unter 430 px Hoehe (kein Wandpanel
// ist so niedrig - z.B. ein kleines Browserfenster, das sonst Kacheln abschneidet).
function phoneLandscape(){ return window.innerHeight<450 && window.innerWidth>window.innerHeight &&
  (themePhone || window.innerHeight<=430 || /iPhone|iPod|Android.+Mobile/i.test(navigator.userAgent)); }
function fillGaps(items, cols, rows){
  const occ=[...Array(rows)].map(()=>Array(cols).fill(false));
  const out=items.map(it=>Object.assign({},it));
  out.forEach(it=>{ for(let r=it.y;r<it.y+it.h&&r<rows;r++) for(let c=it.x;c<it.x+it.w&&c<cols;c++) occ[r][c]=true; });
  const free=(c,it)=>{ if(c<0||c>=cols) return false; for(let r=it.y;r<it.y+it.h&&r<rows;r++) if(occ[r][c]) return false; return true; };
  const take=(c,it)=>{ for(let r=it.y;r<it.y+it.h&&r<rows;r++) occ[r][c]=true; };
  [...out].sort((a,b)=>a.y-b.y||a.x-b.x).forEach(it=>{
    let grew=true; while(grew){ grew=false;
      if(free(it.x+it.w,it)){ take(it.x+it.w,it); it.w++; grew=true; }
      if(free(it.x-1,it)){ take(it.x-1,it); it.x--; it.w++; grew=true; } } });
  return out;
}
// Raster-Eintraege in ein Grid zeichnen bzw. abgleichen (Screensaver und Tabs).
// place(it) -> {c,r} (0-basiert) fuer abweichende Anordnung (breite Tabs: Seiten
// nebeneinander). Eine Zelle wird nur neu gezeichnet, wenn sich ihr Inhalt
// geaendert hat - Kamerabilder laufen sonst ununterbrochen weiter.
function renderLayout(g, items, sd, place, camsOn){
  const keys=new Set();
  items.forEach(it=>{
    const key=it.type+':'+(it.uuid||'')+':'+it.x+':'+it.y+':'+it.w+'x'+it.h;
    keys.add(key);
    let cell=g.querySelector('.svw[data-k="'+key+'"]');
    if(!cell){ cell=document.createElement('div'); cell.className='svw svw-'+it.type+'-cell'; cell.dataset.k=key; g.appendChild(cell); }
    const p=place?place(it):{c:it.x,r:it.y};
    cell.style.gridColumn=(p.c+1)+' / span '+it.w; cell.style.gridRow=(p.r+1)+' / span '+it.h;
    if(cell._full){ cell._pos=[cell.style.gridColumn, cell.style.gridRow]; camFullPos(cell,g); }
    cell.classList.toggle('big', it.w*it.h>=4);
    cell.dataset.sz=it.w+'x'+it.h;
    cell._it=it; cell._sd=sd;
    if(it.type==='clock'){ if(!cell.firstChild) cell.innerHTML=svClockHTML(it); return; }
    const html=svWidgetHTML(it, sd);
    if(cell._html!==html){
      cell.querySelectorAll('.svw-cam img').forEach(camStop);
      cell._html=html; cell.innerHTML=html; cell._live=null;
      if(it.type==='tile'||it.type==='room'||it.type==='cat'){ const n=cell.querySelector('.tile'), nt=((sd||{}).tiles||{})[it.uuid], pt=cell._tileIt;
        if(n) bindTile(n,nt);
        if(n&&n.classList.contains('tbig')) fitBigVals(cell);
        // Animierte Symbole: eingeschaltet -> Symbol ploppt; neuer Wert -> Statuszeile tickt
        if(n&&pt&&nt){ if(!pt.on&&nt.on) animOnce(n.querySelector('.head>:first-child'),'an-pop');
          else if(pt.sublabel&&nt.sublabel&&pt.sublabel!==nt.sublabel) animOnce(n.querySelector('.body .sub'),'an-val'); }
        cell._tileIt=nt; }
      if(it.type==='intercom' && camsOn) svStartCams(cell);
      if(it.type==='camera' && camsOn) camSwStart(cell);
      if(it.type==='camera') camFullBind(cell);
      if(it.type==='status') stBind(cell);
      if(it.type==='weather') wxFit(cell);
      if(it.type==='quick') qsBind(cell);
    }
    if(it.type==='quick') qsPaint(cell,it,sd);
    if(it.type==='energy'||it.type==='chart'||it.type==='player') svPaintLive(cell,it,sd);
  });
  g.querySelectorAll('.svw').forEach(c=>{ if(!keys.has(c.dataset.k)){ c.querySelectorAll('.svw-cam img').forEach(camStop); c.remove(); } });
  tickSaverClocks();
}
// Wetter-Kachel: passt "Max Min" nicht in die Breite einer Tageskachel, nur Max zeigen.
// Gemessen statt per CSS geraten - haengt von Kachelgroesse und Vorschau-Schrift ab.
function wxFit(cell){
  const wx=cell&&cell.querySelector('.svw-wx'); if(!wx||!cell.clientWidth) return;
  wx.classList.remove('wx-maxonly');
  const over=[...wx.querySelectorAll('.fc')].some(fc=>{ const t=fc.querySelector('.tt'); if(!t) return false;
    const a=fc.getBoundingClientRect(), b=t.getBoundingClientRect();
    return b.right>a.right+0.5||b.left<a.left-0.5; });   // nur Breite: Min weglassen hilft nur dort
  if(over) wx.classList.add('wx-maxonly');
}
addEventListener('resize', ()=>{ clearTimeout(wxFit._t); wxFit._t=setTimeout(()=>document.querySelectorAll('.svw-weather-cell').forEach(wxFit),150); });
// Kamerabilder nur bei sichtbarem Screensaver laufen lassen.
function svStartCams(root){
  const r=root||el('svGrid');
  (r.classList.contains('svw-intercom-cell') ? [r] : r.querySelectorAll('.svw-intercom-cell')).forEach(cell=>{
    const it=cell._it; if(!it) return;
    const ic=((cell._sd||saverData)&&(cell._sd||saverData).intercoms||{})[it.uuid];
    const video=ic&&(ic.blocks||[]).find(b=>b.k==='video'), img=cell.querySelector('.svw-cam img'),
      stat=cell.querySelector('.sv-cam-status');
    if(video&&img&&!img.getAttribute('src')) camStream(img, video.src, video.reconnectH||0,
      ()=>{ if(stat) stat.textContent='Kamera nicht erreichbar …'; }, ()=>{ if(stat) stat.textContent=''; });
  });
  (r.classList.contains('svw-camera-cell') ? [r] : r.querySelectorAll('.svw-camera-cell')).forEach(cell=>{
    const img=cell.querySelector('.svw-cam img'); if(img&&!img.getAttribute('src')) camSwStart(cell); });
}
// Tuerstation-Widget: Aktionsknoepfe (Capture-Phase, damit das Dashboard den
// Tipp nicht als "schliessen" liest)
document.addEventListener('click', e=>{ const b=e.target.closest&&e.target.closest('.icab'); if(!b) return;
  e.stopPropagation(); e.preventDefault(); _pressEl=b; sendCmd(b.dataset.u, b.dataset.c); }, true);
// ---- Animierte Symbole ----
// Einmal-Animation neu starten (Klasse ab, Reflow, wieder dran). Ob sie
// ueberhaupt laeuft, entscheidet das CSS (html.ianim + Animationsstufe).
function animOnce(e,cls){ if(e) animBatch([[e,cls]]); }
// Mehrere Einmal-Animationen mit EINEM erzwungenen Neuberechnen neu starten (statt je Element);
// ohne aktive Symbol-Animation (CSS greift nur bei html.ianim, nicht motion=off) gar keins.
// Verdecktes (Seite unter dem Dashboard, ausgeblendetes Dashboard) wird nicht animiert.
function animBatch(list){ list=list.filter(x=>x[0]&&!verdeckt(x[0])); if(!list.length) return;
  // Neu berechnen muss der Browser nur, wenn eine Animation noch laeuft (Klasse haengt noch dran)
  // und neu starten soll; ohne die Klasse startet sie von selbst.
  const de=document.documentElement, laeuft=list.filter(([e,c])=>e.classList.contains(c));
  laeuft.forEach(([e,c])=>e.classList.remove(c));
  if(laeuft.length && de.classList.contains('ianim') && de.dataset.motion!=='off') void de.offsetWidth;
  list.forEach(([e,c])=>{ e.classList.add(c); clearTimeout(e['_t'+c]); e['_t'+c]=setTimeout(()=>e.classList.remove(c),1200); }); }
const VBELL='<span class="vbico">'+svg('<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.7 21a2 2 0 0 1-3.4 0"/>')+'</span>Es klingelt';
const _stPrev={};   // letzter Stand je Ampel (Gesamtstufe + Stufe je Chip)
// ---- Status-Widget (Ampel) ----
// Symbole: Kopf = Haken / i / !, Chips = Loxone-Icon des Bausteins (sonst eigenes Symbol).
function stHeadIco(l){
  const p=l==='alarm'?'<path d="M12 7v6"/><path d="M12 17h.01"/>':(l==='hint'||l==='info'?'<path d="M12 11v6"/><path d="M12 7h.01"/>':'<path d="m7.5 12.5 3 3 6-6.5"/>');
  return '<span class="sthi">'+svg('<circle cx="12" cy="12" r="9"/>'+p)+'</span>';
}
function stIco(c){ return c.iconUrl ? '<span class="stci" style="--u:url(\''+esc(c.iconUrl)+'\')"></span>'
                                    : '<span class="stci svg">'+svg(ICONS[c.icon]||ICONS.info)+'</span>'; }
// Tipp auf einen Chip -> Detailseite des Bausteins (auch wenn er in keinem Tab liegt);
// Tipp auf die Kachel -> Status-Seite mit allen Chips groß und dem Verlauf.
function stBind(cell){
  const w=cell.querySelector('.stw'); if(!w) return;
  { // Zustandswechsel -> Kopf-Symbol ploppt, betroffener Chip leuchtet einmal auf
    const k=w.dataset.stkey, lv=[...w.classList].find(c=>c.startsWith('lv-')), p=_stPrev[k], chips={};
    w.querySelectorAll('.stchip[data-stid]').forEach(c=>{ const l=[...c.classList].find(x=>x.startsWith('lv-'));
      chips[c.dataset.stid]=l; if(p&&p.chips[c.dataset.stid]&&p.chips[c.dataset.stid]!==l) animOnce(c,'an-chg'); });
    if(p&&p.lv!==lv) animOnce(w.querySelector('.sthd .sthi'),'an-pop');
    _stPrev[k]={lv,chips}; }
  const go=id=>{ if(cell.closest('#saver')) saverNav({view:'control', id}); else { zoomFrom(cell); nav({view:'control', id}); } };
  w.querySelectorAll('[data-stid]').forEach(b=>{
    ['pointerdown','touchstart','mousedown'].forEach(ev=>b.addEventListener(ev,e=>e.stopPropagation()));
    b.addEventListener('click',e=>{ e.stopPropagation(); if(justLeftSaver&&justLeftSaver()) return; go(b.dataset.stid); }); });
  w.addEventListener('click',()=>{ if(typeof justLeftSaver==='function'&&justLeftSaver()) return;
    const st=((cell._sd||saverData||{}).statuses||{})[w.dataset.stkey]; if(st) stSheet(st, go); });
}
const ST_ORD={alarm:0,hint:1,info:2,ok:3};
// ---- Wetter: Tagesdetails (Widget-Option "Detailansicht", Antippen eines Tages) ----
// Kopf mit Symbol/Wetterlage und Hoch/Tief, Temperaturkurve ueber den Tag (zeichnet
// sich ein), Regen je Stunde als Balken (wachsen nacheinander), darunter Kennzahlen.
// Temperatur -> Farbe: kalt blau, mild hellblau/gelb, warm orange, heiss rot -
// bewusst pastellig/kuehl wie die Design-Flaechen. Fuer Text wird zur Schrift-
// farbe des Designs gemischt (hell: dunkler, dunkel: heller), damit er lesbar bleibt.
const WX_TC=[[-10,'#7f9cf0'],[0,'#8ab8f2'],[8,'#93d3e6'],[14,'#f0d07e'],[22,'#f2ab74'],[30,'#ee8a86'],[38,'#dc6b6b']];
const wxTc=t=>ambRgb(ambStops(WX_TC,t));
function wxInk(){ const v=getComputedStyle(document.documentElement).getPropertyValue('--ink').trim();
  return /^#[0-9a-f]{6}$/i.test(v)?ambHex(v):[31,36,64]; }
const wxTcTxt=t=>ambRgb(ambMix(ambStops(WX_TC,t),wxInk(),.78));   // stark Richtung Schriftfarbe: Kontrast >= 4,5:1 auf der Blattfarbe
// Kennzahlen, die der Graph zeigen kann (Antippen eines Chips schaltet um):
// Linie (lc: nach Temperatur gefaerbt, sonst feste Pastellfarbe) oder Balken.
const WXM={
  temp:{k:'temp',u:'°',t:'Temperaturverlauf'},
  feels:{k:'feels',u:'°',t:'Gefühlte Temperatur'},
  rain:{k:'rain',u:' mm',bar:1,t:'Regen je Stunde',d:1},
  pop:{k:'pop',u:' %',bar:1,t:'Regenrisiko je Stunde'},
  wind:{k:'wind',u:' km/h',col:'#86cfc4',t:'Wind'},
  hum:{k:'hum',u:' %',col:'#8ab8f2',t:'Luftfeuchte'},
  press:{k:'press',u:' hPa',col:'#b9a6ec',t:'Luftdruck',sp:4}
};
// Sonnenbogen ueber 24 h: Nacht abgedunkelt, Bogen von Auf- bis Untergang
// (Hoehe ~ Sonnenstand), dahinter die erwartete Einstrahlung je Stunde, bei
// "heute" die Sonne an ihrer aktuellen Position.
function wxSunHTML(hrs, dt, today){
  const W=400,H=170,pL=8,pR=8,pT=30,pB=24, ch=H-pT-pB, r=v=>Math.round(v*10)/10, base=H-pB;
  const mm=v=>{ const x=/^(\d{1,2}):(\d{2})/.exec(v||''); return x?(+x[1])*60+(+x[2]):null; };
  const rise=mm(dt.sunrise), set=mm(dt.sunset); if(rise==null||set==null||set<=rise) return '';
  const Xt=t=>pL+t/1440*(W-pL-pR), amp=ch*0.78;
  const Ys=t=>base-Math.sin(Math.PI*(t-rise)/(set-rise))*amp;
  let arc=''; for(let k=0;k<=40;k++){ const t=rise+(set-rise)*k/40; arc+=(k?'L':'M')+r(Xt(t))+' '+r(Ys(t))+' '; }
  const area=arc+'L'+r(Xt(set))+' '+base+' L'+r(Xt(rise))+' '+base+' Z';
  const night='<rect class="wxnight" x="'+pL+'" y="'+pT+'" width="'+r(Xt(rise)-pL)+'" height="'+ch+'"/>'+
    '<rect class="wxnight" x="'+r(Xt(set))+'" y="'+pT+'" width="'+r(W-pR-Xt(set))+'" height="'+ch+'"/>';
  const rv=hrs.filter(h=>h.rad!=null), rmx=Math.max(400,...rv.map(h=>h.rad)), bw=Math.max(2,(W-pL-pR)/24-2);
  const bars=rv.map((h,i)=>h.rad>0?'<rect class="wxbar wxrad" style="animation-delay:'+(300+i*18)+'ms" x="'+r(Xt(h.h*60+30)-bw/2)+'" y="'+r(base-h.rad/rmx*amp*0.7)+'" width="'+r(bw)+'" height="'+r(h.rad/rmx*amp*0.7)+'" rx="1.5"/>':'').join('');
  const now=nowDate(), tn=now.getHours()*60+now.getMinutes();
  const sun=(today&&tn>rise&&tn<set)?'<circle class="wxsun" cx="'+r(Xt(tn))+'" cy="'+r(Ys(tn))+'" r="7"/>':'';
  const dl=set-rise, dur=Math.floor(dl/60)+' h '+String(dl%60).padStart(2,'0')+' min';
  const ticks=[0,6,12,18,24].map(h=>{ const x=Xt(h*60), an=h===0?'start':(h===24?'end':'middle');
    return '<text class="wxax" text-anchor="'+an+'" x="'+r(x)+'" y="'+(H-6)+'">'+h+' Uhr</text>'; }).join('');
  return '<svg class="wxchart" viewBox="0 0 '+W+' '+H+'">'+
    '<defs><linearGradient id="wxsg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f6d27a" stop-opacity=".55"/><stop offset="1" stop-color="#f6d27a" stop-opacity="0"/></linearGradient></defs>'+
    night+'<text class="wxttl" x="'+(pL+4)+'" y="16">Tageslicht '+dur+'</text>'+bars+
    '<path class="wxarea" d="'+area+'" fill="url(#wxsg)"/><path class="wxline" stroke="#efb94f" d="'+arc+'" pathLength="1"/>'+
    '<line class="wxhz" x1="'+pL+'" x2="'+(W-pR)+'" y1="'+base+'" y2="'+base+'"/>'+
    // Zeiten im Nachtbereich neben dem Bogen (nicht auf ihm)
    '<text class="wxlab" text-anchor="end" x="'+r(Math.max(52,Xt(rise)-6))+'" y="'+(base-8)+'">↑ '+esc(dt.sunrise)+'</text>'+
    '<text class="wxlab" text-anchor="start" x="'+r(Math.min(W-52,Xt(set)+6))+'" y="'+(base-8)+'">↓ '+esc(dt.sunset)+'</text>'+
    sun+ticks+'</svg>';
}
function wxChartHTML(hrs, m, dt, today){
  if(m==='sun') return wxSunHTML(hrs, dt||{}, today);
  // pT: Platz unter dem Titel - Werte (auch die Beschriftung des Hoechstwerts) stehen immer darunter
  const M=WXM[m]||WXM.temp, W=400,H=170,pL=8,pR=8,pT=M.t?42:26,pB=24, ch=H-pT-pB, r=v=>Math.round(v*10)/10;
  const X=i=>pL+i*(W-pL-pR)/Math.max(1,hrs.length-1);
  const fmt=v=>(M.d?String(Math.round(v*10)/10).replace('.',','):Math.round(v))+M.u;
  // Zeitachse: Abstand nach Laenge (abends zeigt "Heute" nur noch wenige Stunden), erste Stunde immer
  const tstep=hrs.length>12?6:(hrs.length>6?3:1);
  const ticks=hrs.map((h,i)=>{ if(i&&h.h%tstep) return ''; if(i&&i<2&&h.h%tstep===0&&hrs[0].h%tstep) return ''; const x=X(i), an=x<34?'start':(x>W-34?'end':'middle');
    return '<text class="wxax" text-anchor="'+an+'" x="'+r(x)+'" y="'+(H-6)+'">'+h.h+' Uhr</text>'; }).join('');
  const title=M.t?'<text class="wxttl" x="'+(pL+4)+'" y="16">'+M.t+'</text>':'';
  // Balkenbreite begrenzen und Balken im Diagramm halten: abends hat "Heute" nur noch
  // wenige Stunden - die Balken wurden dann sehr breit und ragten links/rechts hinaus.
  const bw=Math.max(2,Math.min(22,(W-pL-pR)/hrs.length-2));
  const barX=i=>Math.min(W-pR-bw, Math.max(pL, X(i)-bw/2));
  const barsOf=(vals,hf,col)=>{ const mx=Math.max(M.bar?0.1:2,...vals.map(v=>v||0)); return vals.map((v,i)=>v>0?'<rect class="wxbar" style="animation-delay:'+(300+i*18)+'ms'+(col?';fill:'+col:'')+'" x="'+r(barX(i))+'" y="'+r(H-pB-v/mx*ch*hf)+'" width="'+r(bw)+'" height="'+r(v/mx*ch*hf)+'" rx="1.5"/>':'').join(''); };
  if(M.bar){   // nur Balken, Hoechstwert beschriftet
    const vals=hrs.map(h=>h[M.k]!=null?h[M.k]:0), mx=Math.max(...vals);
    if(!(mx>0)) return '<svg class="wxchart" viewBox="0 0 '+W+' '+H+'">'+title+'<text class="wxlab" x="'+W/2+'" y="'+H/2+'">kein Niederschlag</text>'+ticks+'</svg>';
    const im=vals.indexOf(mx);
    return '<svg class="wxchart" viewBox="0 0 '+W+' '+H+'">'+title+barsOf(vals,0.78)+
      '<text class="wxlab" x="'+r(Math.min(W-26,Math.max(26,X(im))))+'" y="'+r(H-pB-ch*0.78-6)+'">'+fmt(mx)+'</text>'+ticks+'</svg>';
  }
  const idx=hrs.map((h,i)=>h[M.k]!=null?i:-1).filter(i=>i>=0); if(idx.length<2) return '';
  const t=idx.map(i=>hrs[i][M.k]), lo=Math.min(...t), hi=Math.max(...t), sp=Math.max(M.sp||1,hi-lo), mid=(hi+lo)/2;
  const Y=v=>pT+(1-(v-(mid-sp/2))/sp)*(ch*0.62);
  const pts=idx.map(i=>[X(i),Y(hrs[i][M.k])]);
  const line=pts.map((p,i)=>(i?'L':'M')+r(p[0])+' '+r(p[1])).join(' ');
  const area=line+' L'+r(pts[pts.length-1][0])+' '+(H-pB)+' L'+r(pts[0][0])+' '+(H-pB)+' Z';
  const tc=(m==='temp'||m==='feels'), cHi=tc?wxTc(hi):M.col, cLo=tc?wxTc(lo):M.col;
  const iHi=idx[t.indexOf(hi)], iLo=idx[t.indexOf(lo)];
  const lab=(i,v,up)=>'<text class="wxlab" x="'+r(Math.min(W-26,Math.max(26,X(i))))+'" y="'+r(Y(v)+(up?-9:17))+'">'+fmt(v)+'</text><circle class="wxpt" style="stroke:'+(tc?wxTc(v):M.col)+'" cx="'+r(X(i))+'" cy="'+r(Y(v))+'" r="3.5"/>';
  const yH=r(Y(hi)), yL=r(Y(lo)), st=[];
  for(let k=0;k<=4;k++){ const v=hi-(hi-lo)*k/4; st.push('<stop offset="'+(k/4)+'" stop-color="'+(tc?wxTc(v):M.col)+'"/>'); }
  // Eine Kurve je Ansicht: Niederschlag hat seine eigene Ansicht (keine Balken unter der Temperatur)
  const bars='';
  return '<svg class="wxchart" viewBox="0 0 '+W+' '+H+'">'+
    '<defs><linearGradient id="wxl" gradientUnits="userSpaceOnUse" x1="0" y1="'+yH+'" x2="0" y2="'+(yL===yH?yH+1:yL)+'">'+st.join('')+'</linearGradient>'+
    '<linearGradient id="wxg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="'+cHi+'" stop-opacity=".5"/><stop offset="1" stop-color="'+cLo+'" stop-opacity="0"/></linearGradient></defs>'+
    title+bars+'<path class="wxarea" d="'+area+'" fill="url(#wxg)"/><path class="wxline" stroke="url(#wxl)" d="'+line+'" pathLength="1"/>'+
    lab(iHi,hi,true)+(iLo!==iHi?lab(iLo,lo,false):'')+ticks+'</svg>';
}
function wxSheet(fi, swap){
  const w=(frontData||{}).weather||{}, f=(w.forecast||[])[fi]; if(!f||!f.det) return;
  const dt=f.det, hrs=(dt.hours||[]).filter(h=>h&&h.temp!=null);
  let ov=el('wxSheet'); if(!ov){ ov=document.createElement('div'); ov.id='wxSheet'; ov.className='stsheet wxs'; document.querySelector('.screen').appendChild(ov); }
  const has=k=>hrs.filter(h=>h[k]!=null).length>1;
  // [Titel, Wert, Kennzahl fuer den Graphen (nur wenn Stundenwerte da sind)]
  const chips=[];
  // Start-Chip: heute der aktuelle Wert (Hoch/Tief stehen schon im Kopf), sonst die Spanne
  if(fi===0&&w.temp!=null) chips.push(['Temperatur jetzt', String(Math.round(w.temp*10)/10).replace('.',',')+'°', hrs.length>1?'temp':'']);
  else if(f.hi!=null&&f.lo!=null) chips.push(['Temperatur', tdeg(f.lo)+' – '+tdeg(f.hi), hrs.length>1?'temp':'']);
  if(dt.rain!=null) chips.push(['Regen gesamt', (String(dt.rain).replace('.',','))+' mm', has('rain')?'rain':'']);
  if(f.pop!=null) chips.push(['Regenrisiko', f.pop+' %', has('pop')?'pop':'']);
  if(dt.wind!=null) chips.push(['Wind max.', dt.wind+' '+(dt.wind_unit||'km/h'), has('wind')?'wind':'']);
  if(dt.feels_lo!=null&&dt.feels_hi!=null) chips.push(['Gefühlte Temperatur', dt.feels_lo+'° – '+dt.feels_hi+'°', has('feels')?'feels':'']);
  if(dt.humidity!=null) chips.push(['Luftfeuchte Ø', dt.humidity+' %', has('hum')?'hum':'']);
  if(dt.sunrise&&dt.sunset) chips.push(['Sonnenschein', dt.sunrise+' – '+dt.sunset, 'sun']);
  // Heute wie auf dem Dashboard: aktuelles Wetter (Symbol + Text); die Tagesvorhersage
  // steht klein dahinter, wenn sie abweicht. Folgetage: Tagesvorhersage.
  const now0=fi===0&&(w.cond||w.icon), hIco=now0?(w.icon||f.icon):f.icon,
        hTxt=now0?((w.cond||'')+(dt.cond&&dt.cond!==w.cond?' · Tagesvorhersage: '+dt.cond:'')):(dt.cond||'');
  ov.innerHTML='<div class="wxsbox"><div class="wxhd"><span class="wxico ico '+esc(hIco||'cloud')+'">'+wxSvg(hIco)+'</span>'+
    '<span class="wxtt"><b>'+esc(f.day||'')+'</b><small>'+esc(hTxt)+'</small></span>'+
    '<span class="wxhl"><b'+(f.hi!=null?' style="color:'+wxTcTxt(f.hi)+'"':'')+'>'+tdeg(f.hi)+'</b><small'+(f.lo!=null?' style="color:'+wxTcTxt(f.lo)+'"':'')+'>'+tdeg(f.lo)+'</small></span>'+
    '<button type="button" class="stsx" aria-label="Schließen">✕</button></div>'+
    '<div class="wxch">'+(hrs.length>1?wxChartHTML(hrs,'temp'):'')+'</div>'+
    (chips.length?'<div class="wxchips">'+chips.map(([k,v,m],i)=>'<div class="wxc'+(m?' wxsel':'')+(m==='temp'?' on':'')+'"'+(m?' data-m="'+m+'"':'')+' style="animation-delay:'+(250+i*60)+'ms"><span>'+k+'</span><b>'+esc(v)+'</b></div>').join('')+'</div>':'')+'</div>';
  // Tag wechseln: Pfeile (Nebenaktionen) und Punkte, dazu Wischen
  const nf=(w.forecast||[]).filter(x=>x&&x.det).length;
  if(nf>1){ ov.querySelector('.wxsbox').insertAdjacentHTML('beforeend','<div class="wxnav">'+
    '<button type="button" class="wxar" data-d="-1" aria-label="Vorheriger Tag"'+(fi>0?'':' disabled')+'>'+svg('<path d="M15 5l-7 7 7 7"/>')+'</button>'+
    '<span class="wxdots">'+Array.from({length:nf},(_,i)=>'<i'+(i===fi?' class="on"':'')+'></i>').join('')+'</span>'+
    '<button type="button" class="wxar" data-d="1" aria-label="Nächster Tag"'+(fi<nf-1?'':' disabled')+'>'+svg('<path d="M9 5l7 7-7 7"/>')+'</button></div>');
    const go=d=>{ const n=fi+d; if(n>=0&&n<nf) wxSheet(n,true); };
    ov.querySelectorAll('.wxar').forEach(b=>b.onclick=e=>{ e.stopPropagation(); go(+b.dataset.d); });
    const bx=ov.querySelector('.wxsbox'); let x0=null;
    let y0=0; bx.onpointerdown=e=>{ x0=e.clientX; y0=e.clientY; }; bx.onpointerup=e=>{ if(x0==null) return; const dx=e.clientX-x0, dy=e.clientY-y0; x0=null; if(Math.abs(dx)>50 && Math.abs(dx)>Math.abs(dy)) go(dx<0?1:-1); };
  }
  closeMenu(); ov.hidden=false; sheetFit(ov,true); if(!swap) popZoomIn(ov.querySelector('.wxsbox'));
  // Chip antippen: Graph zeigt diese Kennzahl; nochmal (oder Kopf) -> zurueck zur Temperatur
  let cur='temp';
  const show=m=>{ cur=m; const host=ov.querySelector('.wxch'); if(host&&hrs.length>1) host.innerHTML=wxChartHTML(hrs,m,dt,fi===0);
    ov.querySelectorAll('.wxc[data-m]').forEach(c=>c.classList.toggle('on',c.dataset.m===m)); };
  ov.querySelectorAll('.wxc[data-m]').forEach(c=>c.onclick=e=>{ e.stopPropagation(); show(cur===c.dataset.m?'temp':c.dataset.m); });
  ov.querySelector('.wxhd').onclick=e=>{ if(!e.target.closest('.stsx') && cur!=='temp') show('temp'); };
  const close=()=>popZoomOut(ov.querySelector('.wxsbox'), ()=>{ ov.hidden=true; });
  ov.querySelector('.stsx').onclick=e=>{ e.stopPropagation(); close(); };
  ov.onclick=e=>{ e.stopPropagation(); if(e.target===ov) close(); };
  sheetSwipe(ov.querySelector('.wxsbox'), close);
}
// Antippen eines Vorschau-Tags (nur mit aktivierter Detailansicht, .wxtap):
// in der Capture-Phase, damit das Dashboard den Tipp nicht als "schliessen" liest.
document.addEventListener('click', e=>{ const t=e.target.closest&&e.target.closest('.wxtap[data-fi]'); if(!t) return;
  e.stopPropagation(); e.preventDefault(); wxSheet(+t.dataset.fi); }, true);
// Detail-Eintrag "Raum<TAB>Name": Raum fett vorangestellt
function stDet(d){ const i=String(d).indexOf('\t');
  return i<0 ? esc(d) : '<b class="stroom">'+esc(d.slice(0,i))+':</b> '+esc(d.slice(i+1)); }
// Info-Popups (Status, Wetter) zoomen aus dem angetippten Element auf - wie die
// Detailseiten, nur mit eingeschalteten Animationen (zoomOn); Schliessen zoomt zurueck.
let _popSrc=null;
document.addEventListener('pointerdown', e=>{ _popSrc=e.target; }, true);
function popZoomIn(box){
  const src=_popSrc&&_popSrc.closest&&(_popSrc.closest('.svsti,.stw,.wxtap,.tile,.svw')||_popSrc);
  box._zsrc=null;
  if(!box.animate) return;
  if(!zoomOn()||!src||!src.getBoundingClientRect){   // Animation "nur Ueberblendungen": sanft einblenden
    if(motionLvl()!=='off') box.animate([{opacity:0,transform:'scale(.97)'},{opacity:1,transform:'none'}],{duration:220,easing:'ease-out'});
    return; }
  const a=src.getBoundingClientRect(), b=box.getBoundingClientRect(); if(!a.width||!b.width) return;
  const fr='translate('+((a.left+a.width/2)-(b.left+b.width/2))+'px,'+((a.top+a.height/2)-(b.top+b.height/2))+'px) scale('+Math.max(.12,Math.min(a.width/b.width,a.height/b.height))+')';
  box._zsrc=fr;
  box.animate([{transform:fr,opacity:.25},{transform:'none',opacity:1}],{duration:260,easing:'cubic-bezier(.2,0,0,1)'});
}
// Schliessen spiegelt das Oeffnen: "Viel" zoomt zurueck auf die Quelle, "Mittel" (oder ohne Quelle)
// blendet kurz aus, "Keine" schliesst sofort. Abdunklung blendet mit. Nur transform/opacity.
function popZoomOut(box, done){
  const lv=motionLvl(); if(lv==='off'||!box||!box.animate){ done(); return; }
  if(box._closing) return; box._closing=true;
  const zoom=lv==='full'&&box._zsrc, ms=zoom?200:160, ov=box.parentNode;
  const an=box.animate(zoom?[{transform:'none',opacity:1},{transform:box._zsrc,opacity:0}]
                           :[{transform:'none',opacity:1},{transform:'translateY(8px) scale(.97)',opacity:0}],
                      {duration:ms,easing:'cubic-bezier(.4,0,1,1)',fill:'forwards'});
  const oa=ov&&ov.animate?ov.animate([{opacity:1},{opacity:0}],{duration:ms,easing:'linear',fill:'forwards'}):null;
  let fin=false; const end=()=>{ if(fin) return; fin=true; box._closing=false; done(); an.cancel(); if(oa) oa.cancel(); };   // Element wird wiederverwendet: Endzustand nicht stehen lassen
  an.onfinish=end; setTimeout(end, ms+250);
}
function stSheet(st, go){
  let ov=el('stSheet'); if(!ov){ ov=document.createElement('div'); ov.id='stSheet'; ov.className='stsheet'; document.querySelector('.screen').appendChild(ov); }
  ov.innerHTML='<div class="stsbox lv-'+esc(st.level)+'"><div class="sthd">'+stHeadIco(st.level)+'<span>'+esc(st.head)+'</span>'+
    '<button type="button" class="stsx" aria-label="Schließen">✕</button></div>'+
    // Bausteine mit Meldung zuerst (Alarm > Hinweis > scharf > ok), sonst Reihenfolge wie eingestellt
    (st.chips||[]).map((c,i)=>[c,i]).sort((a,b)=>(ST_ORD[a[0].level]??9)-(ST_ORD[b[0].level]??9)||a[1]-b[1]).map(([c])=>'<button type="button" class="strow lv-'+esc(c.level)+'" data-stid="'+esc(c.id)+'">'+stIco(c)+
      '<span class="stn">'+esc(c.name)+(c.detail&&c.detail.length?c.detail.map(d=>'<small>'+stDet(d)+'</small>').join(''):'')+'</span>'+
      '<span class="stt">'+esc(c.text)+'</span><span class="stgo">›</span></button>').join('')+
    ((st.log||[]).length?'<div class="stlog"><b>Verlauf</b>'+st.log.map(x=>'<div>'+esc(x)+'</div>').join('')+'</div>':'')+'</div>';
  closeMenu(); ov.hidden=false; sheetFit(ov,false); popZoomIn(ov.querySelector('.stsbox'));
  const close=()=>popZoomOut(ov.querySelector('.stsbox'), ()=>{ ov.hidden=true; });
  ov.querySelector(".stsx").onclick=e=>{ e.stopPropagation(); close(); };
  ov.onclick=e=>{ if(e.target===ov) close(); };
  sheetSwipe(ov.querySelector('.stsbox'), close);
  ov.querySelectorAll('[data-stid]').forEach(b=>b.onclick=e=>{ e.stopPropagation(); ov.hidden=true; go(b.dataset.stid); });
}
// Kamera-Widget: Live-Bild einer Kamera (Intercoms + eigene), Pillen oben rechts
// schalten durch. Die Wahl bleibt je Widget erhalten, solange die Seite offen ist.
const camSel={};
// Kameras eines Widgets: Auswahl + Reihenfolge aus dem Editor (it.cams), sonst alle
function camList(it, sd){
  const all=(sd&&sd.cameras)||[];
  if(!Array.isArray(it.cams)||!it.cams.length) return all;
  return it.cams.map(id=>all.find(c=>c.id===id)).filter(Boolean);
}
function camSwStart(cell){
  const it=cell._it||{}, sd=cell._sd||saverData, cams=camList(it,sd); if(!cams.length) return;
  const imgs=[...cell.querySelectorAll('.svw-cam img.camimg')], stat=cell.querySelector('.sv-cam-status'), lbl=cell.querySelector('.camlbl');
  if(!imgs.length) return;
  // Nur die sichtbare Kamera streamen: versteckte Vorlade-Streams kosten auf schwachen
  // Panels (Shelly, 2 GB) dauernd Dekodier- und Grafikspeicher. Der Server haelt das
  // letzte Bild jeder Kamera bereit, ein Umschalten zeigt also sofort ein Bild.
  const preload=false;
  let cur=-1; const err={}, frame=cell.querySelector('.sv-cam-frame');
  const loading=on=>{ if(frame.classList.contains('camloading')===on) return; frame.classList.toggle('camloading',on); frame.setAttribute('aria-busy',String(on)); };
  const start=i=>{ const img=imgs[i], c=cams[i]; if(!img||!c||img.getAttribute('src')) return;
    err[i]=false; if(i===cur) loading(true);
    camStream(img, c.src, c.reconnectH||0,
      ()=>{ err[i]=true; if(i===cur){ loading(false); if(stat) stat.textContent='Kamera nicht erreichbar …'; } },
      ()=>{ err[i]=false; if(i===cur){ loading(false); if(stat) stat.textContent=''; } }); };
  const show=i=>{ const c=cams[i]; if(!c) return; camSel[cell.dataset.k]=c.id;
    if(!preload && cur>=0 && cur!==i) camStop(imgs[cur]);
    cur=i; start(i);
    imgs.forEach((im,j)=>im.classList.toggle('on',j===i)); if(imgs[i]) camCrop(imgs[i]);   // Randfuellung der neuen Kamera
    if(stat) stat.textContent=err[i]?'Kamera nicht erreichbar …':''; if(lbl) lbl.textContent=c.name||'';
    cell.querySelectorAll('.campill').forEach((b,j)=>b.classList.toggle('on',j===i)); };
  cell.querySelectorAll('.campill').forEach(b=>{
    // Tipp auf eine Pille schaltet nur um - nicht das Dashboard schliessen oder wischen
    ['pointerdown','pointerup','touchstart','touchend','mousedown'].forEach(ev=>b.addEventListener(ev,e=>e.stopPropagation()));
    b.addEventListener('click',e=>{ e.stopPropagation(); show(+b.dataset.ci); idle(); }); });
  // Ohne Bedienung nach n Minuten (Widget-Einstellung, Standard 3, 0 = aus) zurueck zur ersten Kamera
  const back=(it.back==null?3:+it.back), first=Math.max(0, cams.findIndex(c=>c.id===it.cam));
  const idle=()=>{ clearTimeout(cell._camBack); if(back>0 && cams.length>1 && cur!==first)
    cell._camBack=setTimeout(()=>{ if(cell.isConnected) show(first); }, back*60000); };
  cell._camIdle=idle;   // bei erneutem Start nur die aktuelle Funktion nutzen, Listener einmal
  if(!cell._camIdleOn){ cell._camIdleOn=true; cell.addEventListener('pointerdown', ()=>cell._camIdle&&cell._camIdle(), true); }
  show(Math.max(0, cams.findIndex(c=>c.id===(camSel[cell.dataset.k]||it.cam)))); idle();
  if(preload) setTimeout(()=>cams.forEach((c,i)=>start(i)), 400);   // uebrige Kameras im Hintergrund vorladen
  camPillsDodge(cell);
}
// Pillen nicht unter den ✕-Schliessknopf des Dashboards legen: ueberlappen sie,
// ruecken sie nach links neben den Knopf.
function camPillsDodge(cell){
  requestAnimationFrame(()=>{
    const pills=cell.querySelector('.campills'), cx=cell._full&&cell.querySelector('.camx'), x=cx||el('svClose'); if(!pills) return;
    pills.style.right='';
    if(!x||x.hidden||(!cx&&!cell.closest('#svGrid'))) return;
    const a=pills.getBoundingClientRect(), b=x.getBoundingClientRect();
    if(a.right>b.left && a.left<b.right && a.bottom>b.top && a.top<b.bottom)
      pills.style.right=(8+a.right-b.left+6)+'px';
  });
}
function svStopCams(){ document.querySelectorAll('#svGrid .svw-cam img').forEach(camStop); }
// Kamera-Widget kleiner als das Raster: Antippen zieht es ueber das ganze Raster
// (Shelly 4x2), erneutes Antippen zurueck. Gleicher Stream, kein Neuaufbau.
function camGridSize(g){ const cs=getComputedStyle(g), n=v=>v&&v!=='none'?v.trim().split(/\s+/).length:1;
  return {c:n(cs.gridTemplateColumns), r:n(cs.gridTemplateRows)}; }
function camFullPos(cell,g){ const s=camGridSize(g); cell.style.gridColumn='1 / span '+s.c; cell.style.gridRow='1 / span '+s.r; }
function camFull(cell,on){
  const g=cell.parentElement, it=cell._it;
  if(!g||!it) return false;
  if(on){ const s=camGridSize(g); if(it.w>=s.c&&it.h>=s.r) return false;   // fuellt das Raster schon
    cell._pos=[cell.style.gridColumn, cell.style.gridRow]; }
  cell._full=on; cell.classList.toggle('camfull',on);
  if(on) camFullPos(cell,g); else if(cell._pos){ cell.style.gridColumn=cell._pos[0]; cell.style.gridRow=cell._pos[1]; }
  camFullX(cell); camZoomMark();
  cell.querySelectorAll('img.camimg.on').forEach(camCrop); camPillsDodge(cell);
  return true;
}
// Grosse Kamera wie ein Blatt: eigener Schliessen-Kreis oben rechts; das Dashboard-✕
// ist solange ausgeblendet (sonst wirkt es wie "Kamera schliessen").
function camFullX(cell){
  const fr=cell.querySelector('.sv-cam-frame'); if(!fr) return;
  let x=fr.querySelector(':scope>.camx');
  if(cell._full&&!x){ x=document.createElement('button'); x.type='button'; x.className='camx';
    x.setAttribute('aria-label',dsT('Schließen')); fr.appendChild(x); }   // Klick geht an den Zellen-Handler: verkleinert
  if(x) x.hidden=!cell._full;
}
function camZoomMark(){ el('saver').classList.toggle('camzoom', !!document.querySelector('#svGrid .svw.camfull')); }
function camFullBind(cell){
  if(!cell._fullOn){ cell._fullOn=true;
    cell.addEventListener('click',e=>{
      if(e.target.closest('.campill')||(typeof justLeftSaver==='function'&&justLeftSaver())) return;
      if(camFull(cell,!cell._full)) e.stopPropagation(); }); }   // umgeschaltet: nicht als "Dashboard schliessen" werten
  camFullX(cell);   // nach Neuaufbau des Inhalts: Schliessen-Kreis wieder anlegen
}
function camFullOff(){ document.querySelectorAll('.svw.camfull').forEach(c=>camFull(c,false)); }
// Wischgesten + erster Tipp nach Display-aus/Nacht nur zum Aufwecken.
let _svSwipe=null, _svSwallow=false, _screenWasOff=false;
function nightDimmed(){ return !!(nightEl && parseFloat(nightEl.style.opacity||'0')>0); }
el('saver').addEventListener('pointerdown', e=>{
  _svSwipe={x:e.clientX,y:e.clientY,t:Date.now()};
  if(saverLayoutOn() && (nightDimmed() || _screenWasOff)){
    _screenWasOff=false; _svSwallow=true; nightWake();
    e.stopPropagation(); e.preventDefault();   // erreicht keine Kachel darunter
  }
}, true);
el('saver').addEventListener('pointerup', e=>{
  const s0=_svSwipe; _svSwipe=null; if(!s0||!saverLayoutOn()) return;
  const dx=e.clientX-s0.x, dy=e.clientY-s0.y, ax=Math.abs(dx), ay=Math.abs(dy);
  if(Math.max(ax,ay)<SWIPE_MIN_PX || Date.now()-s0.t>1200) return;
  if(Math.max(ax,ay) < 1.5*Math.min(ax,ay)) return;           // keine klare Richtung
  const dir = ax>ay ? (dx<0?'left':'right') : (dy<0?'up':'down');
  _svSwallow=true;                                            // folgenden click nicht als Tipp werten
  if(document.querySelector('#svGrid .svw.camfull')){ camFullOff(); return; }   // grosse Kamera: Wischen verkleinert sie, wie ein Blatt
  if(saverExit(dir)){ hideSaver(); resetIdle(); }
}, true);
el('saver').addEventListener('click', e=>{
  if(_svSwallow){ _svSwallow=false; e.stopPropagation(); e.preventDefault(); }
}, true);
el('svClose').addEventListener('click', e=>{ e.stopPropagation(); hideSaver(); resetIdle(); });
