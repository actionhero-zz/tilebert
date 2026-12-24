// ---- Kamera-Streams (MJPEG) robust halten ----
// Ein MJPEG-<img> zeigt nach einem Stream-Ende einfach das letzte Bild weiter -
// ohne Fehler, ohne Neuaufbau ("eingefroren"). Enden kann der Stream z.B., wenn
// die Kamera/das WLAN kurz weg ist oder der Browser bei ausgeschaltetem Display
// nicht mehr mitliest (der Server gibt die Kamera dann nach 15 s frei). Deshalb:
//  - Ladefehler -> nach 8 s neuer Versuch
//  - Rueckkehr ans Panel (Screensaver weg / Seite wieder sichtbar) -> Neuaufbau
//  - optional alle N Stunden Neuaufbau (Settings -> Kamera, je Intercom)
const CAM_RETRY_MS=8000;
// Schwaches Panel (Shelly): Kamera als Einzelbilder statt MJPEG-Dauerstrom. Ein
// Dauerstrom wird im WebView Bild fuer Bild dekodiert und belegte dort ueber Tage
// immer mehr Grafikspeicher; Einzelbilder ersetzen sich sauber. Klingel 4/s, sonst 2/s.
let LITE=false;
const camImgs=new Set();
// Bildausschnitt je Kamera (System -> Intercom): Fokuspunkt + Zoom bzw. ganzes Bild.
let CAM_CROP={};
function camCrop(img){
  const c=CAM_CROP[img.dataset.camid||'']||null, st=img.style;
  st.objectFit=c&&c.fit==='contain'?'contain':'';
  st.objectPosition=c?(c.x+'% '+c.y+'%'):'';
  st.transformOrigin=c?(c.x+'% '+c.y+'%'):'';
  st.transform=(c&&c.fit!=='contain'&&c.z>1)?'scale('+c.z+')':'';
  camFill(img, c&&c.fit==='contain' ? (c.bg==='blur'?'blur':'card') : '');
}
// Freie Raender bei "ganzes Bild": Kartenfarbe (nur CSS) oder das Bild selbst
// verwischt dahinter. Fuer "verwischt" wird das laufende Kamerabild ~1x/s in
// ein 32x18-Canvas gezeichnet und weich hochskaliert - das wirkt wie Unschaerfe,
// kostet fast nichts und braucht keinen zweiten Stream.
function camFill(img, mode){
  const host=img.parentElement; if(!host) return;
  // Mehrere Kameras in einem Rahmen (Pillen): nur die gerade sichtbare bestimmt die Fuellung
  if(img.classList.contains('camimg')&&!img.classList.contains('on')&&host.querySelector(':scope>img.camimg.on')) return;
  host.classList.toggle('camfill-card', mode==='card');
  host.classList.toggle('camfill-blur', mode==='blur');
  let cv=host.querySelector(':scope>canvas.camblur');
  if(mode!=='blur'){ if(cv){ clearInterval(cv._t); cv.remove(); } return; }
  if(!cv){ cv=document.createElement('canvas'); cv.className='camblur'; cv.width=32; cv.height=18; host.insertBefore(cv, host.firstChild); }
  clearInterval(cv._t);
  const draw=()=>{ if(!cv.isConnected||!img.isConnected){ clearInterval(cv._t); return; }
    const src=host.querySelector(':scope>img.camimg.on')||img;
    if(document.hidden||!src.naturalWidth) return;
    try{ cv.getContext('2d').drawImage(src,0,0,32,18); }catch(e){ clearInterval(cv._t); } };
  draw(); cv._t=setInterval(draw,1000);
}
function camCropAll(){ document.querySelectorAll('img[data-camid]').forEach(camCrop); }
function camStream(img, src, reconnectH, onErr, onOk){
  if(!img||!src) return;
  const mid=/[?&]id=([^&]+)/.exec(src); img.dataset.camid=mid?decodeURIComponent(mid[1]):''; camCrop(img);
  img._camSeq=null;
  const single=LITE && src.indexOf('/mjpeg?')===0, tick=/[?&]fps=/.test(src)?500:250;
  const load=()=>{
    clearTimeout(img._camRetry); clearTimeout(img._camCycle); clearTimeout(img._camTick);
    if(CAM_DARK) return;                       // Display aus: erst beim Aufwecken (camsDark) laden
    const u=src+(src.indexOf('?')<0?'?':'&')+(single?'single=1&':'')+'_t='+Date.now();
    if(single) camFetch(img, u); else img.src=u;
    if(reconnectH>0) img._camCycle=setTimeout(()=>{ if(img.isConnected) load(); }, reconnectH*3600*1000);
  };
  img._camLoad=load;
  // Fehler: neuer Versuch nach 8 s, bei Dauerausfall wachsend bis 60 s; bei
  // ausgeblendeter Seite gar nicht (die Rueckkehr ans Panel baut ohnehin neu auf).
  img.onerror=()=>{ img._camSeq=null; img.classList.add('camleer'); if(onErr) onErr(); clearTimeout(img._camRetry);
    img._camFails=(img._camFails||0)+1;
    const wait=Math.min(60000, CAM_RETRY_MS*Math.pow(2, img._camFails-1));
    img._camRetry=setTimeout(function again(){ if(!img.isConnected) return;
      if(document.hidden||CAM_DARK){ img._camRetry=setTimeout(again, 5000); return; } load(); }, wait); };
  img.onload=()=>{ img._camFails=0; img.classList.remove('camleer'); if(onOk) onOk();
    // Einzelbild-Modus: naechstes Bild nach `tick`, bei ausgeblendeter Seite pausieren
    if(single) img._camTick=setTimeout(function next(){ if(!img.isConnected||!img._camLoad) return;
      if(document.hidden||CAM_DARK){ img._camTick=setTimeout(next, 2000); return; }
      camFetch(img, src+'&single=1&_t='+Date.now()); }, tick); };
  camImgs.add(img);
  img.classList.add('camleer');   // bis zum ersten Bild unsichtbar (kein Lade-/Fehlersymbol des Browsers)
  load();
  if(_camNight) camStills();   // neu gezeichnete Kamera waehrend der Nachtsperre: Hinweis gleich zeigen
}
// Einzelbild erst komplett laden, dann zeigen (Blob): das <img> dekodiert und zeichnet so jedes
// Bild einmal statt bei jedem eintreffenden Netzwerkpaket ein Teilbild neu. Sichtbar gleich.
function camFetch(img, u){
  lpMark('Kamera');
  if(typeof AbortController!=='function'||!window.fetch||!window.URL||!URL.createObjectURL){ img.src=u; return; }   // alte WebViews: wie bisher
  if(img._camAbort) img._camAbort.abort();
  const ac=new AbortController(); img._camAbort=ac;
  const to=setTimeout(()=>{ ac._to=true; ac.abort(); }, 10000);   // haengender Server: als Fehler werten (Retry)
  // after=<Nummer des gezeigten Bildes>: der Server antwortet erst mit einem neuen Bild (oder 204 = unveraendert)
  if(img._camSeq) u+='&after='+img._camSeq;
  fetch(u,{cache:'no-store',signal:ac.signal}).then(r=>{ if(!r.ok) throw new Error('http '+r.status);
      if(img._camAbort===ac) img._camSeq=r.headers.get('X-Seq')||null;
      return r.status===204 ? null : r.blob(); })
    .then(b=>{ clearTimeout(to); if(img._camAbort!==ac) return; img._camAbort=null;
      if(!img._camLoad||CAM_DARK||!img.isConnected) return;
      if(!b){ if(img.onload) img.onload(); return; }   // Bild unveraendert: nichts neu dekodieren/zeichnen, naechste Abfrage
      const old=img._camBlob; img._camBlob=URL.createObjectURL(b); img.src=img._camBlob;
      if(old) URL.revokeObjectURL(old); })   // altes Bild bleibt bis zum neuen sichtbar (schon dekodiert)
    .catch(e=>{ clearTimeout(to); if(img._camAbort!==ac) return; img._camAbort=null;
      if(e&&e.name==='AbortError'&&!ac._to) return; if(img.onerror) img.onerror(); });
}
function camFetchStop(img){
  img._camSeq=null;   // Bild wird entfernt -> beim naechsten Laden sofort das aktuelle holen
  if(img._camAbort){ img._camAbort.abort(); img._camAbort=null; }
  if(img._camBlob){ URL.revokeObjectURL(img._camBlob); img._camBlob=null; }
}
function camStop(img){ if(!img) return;
  clearTimeout(img._camRetry); clearTimeout(img._camCycle); clearTimeout(img._camTick);
  img.onerror=null; img.onload=null; img._camLoad=null; camFetchStop(img); img.src=''; img.classList.remove('camleer'); camImgs.delete(img); }
// Alle noch angezeigten Streams neu aufbauen (entfernte Bilder vergessen).
// Aus dem DOM entfernte Bilder (Neuaufbau der Seite, Widget weg) laden ihren
// MJPEG-Stream sonst weiter, bis der Browser sie irgendwann aufraeumt - auf dem
// Shelly liefen so unbemerkt mehrere Streams parallel und fuellten den Speicher.
function camsSweep(){ camImgs.forEach(img=>{ if(!img.isConnected) camStop(img); }); }
setInterval(camsSweep, 3000);
function camsRefresh(){
  camsSweep();
  camImgs.forEach(img=>{
    if(!img._camLoad){ camImgs.delete(img); return; }
    img._camLoad();
  });
}
document.addEventListener('visibilitychange',()=>{ if(!document.hidden) camsRefresh(); });
// Display aus (Leerlauf, Server, Fully): Kamerabilder anhalten statt im Dunkeln
// weiter zu holen und zu dekodieren; beim Aufwecken sofort neu aufbauen.
// Zwei Gruende, die Kameras anzuhalten: Display aus (_camScreenOff) und Nacht ohne
// Annaeherung (_camNight, nur TbView mit Naeherungssensor). CAM_DARK = einer davon.
let CAM_DARK=false, _camScreenOff=false, _camNight=false;
function camsDark(on){ _camScreenOff=!!on;
  // Animationen nur bei TbViewer anhalten: der meldet das Einschalten sofort (Fully erst ueber den 5-s-Abruf)
  document.documentElement.classList.toggle('scroff', _camScreenOff && lpHost.type==='tbview'); camsApply(); }
function camsApply(){ const on=_camScreenOff||_camNight;
  document.documentElement.classList.toggle('camnight', _camNight && !_camScreenOff);
  if(CAM_DARK===on){ if(on) camStills(); return; }
  CAM_DARK=on; presMute(8000);   // Kamerabild an/aus aendert das Licht am Sensor
  if(on){ camStills(); camImgs.forEach(img=>{ clearTimeout(img._camTick); clearTimeout(img._camRetry); clearTimeout(img._camCycle);
    camFetchStop(img); if(img.getAttribute('src')) img.removeAttribute('src'); }); }   // ohne src: Laden bricht ab, ohne Fehler-Ereignis
  else { camStills(true); camsRefresh(); }
  clog(_camScreenOff?'Display aus – Kamera angehalten':(_camNight?'Nacht – Kamera bis zur Annäherung angehalten':'Kamera läuft')+(_camNightWhy?' ('+_camNightWhy+')':''));
}
// Nacht-Pause sichtbar machen: letztes Bild als abgedunkeltes Standbild + Hinweis.
// Wird VOR dem Abbrechen des Streams gezeichnet (danach ist das Bild leer).
const CAM_NIGHT_HTML='<div class="camnightov">'+svg('<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>')+'<span data-i18n>Live-Bild bei Annäherung</span></div>';
function camStills(clear){
  camImgs.forEach(img=>{ const host=img.parentElement; if(!host||!img.isConnected) return;
    let st=host.querySelector(':scope>canvas.camstill'), ov=host.querySelector(':scope>.camnightov');
    if(clear){ if(st) st.remove(); if(ov) ov.remove(); return; }
    if(!_camNight) return;   // Display aus: dunkel genuegt, kein Standbild
    if(!st && img.naturalWidth){ st=document.createElement('canvas'); st.className='camstill'; st.width=160; st.height=90;
      try{ st.getContext('2d').drawImage(img,0,0,160,90); host.appendChild(st); }catch(e){} }
    if(!ov){ host.insertAdjacentHTML('beforeend', CAM_NIGHT_HTML); }
  });
}
// Nachts zeigt die Kamera nur live, wenn jemand da ist: Annaeherung, Beruehrung oder
// Klingel oeffnen, CAM_NIGHT_HOLD_MS nach dem Weggehen schliesst es wieder.
// "nah" ohne Folge-Ereignis wirkt hoechstens CAM_NIGHT_NEAR_MAX_MS (haengender Sensor/falsche Semantik, z. B. TbViewer < 5.15 am Shelly).
const CAM_NIGHT_HOLD_MS=30000, CAM_NIGHT_NEAR_MAX_MS=120000;
let _camNightNear=false, _camNightT=null;
var _camNightWhy='';   // var: camsApply (weiter oben) darf es schon vorher lesen
function camNightGate(){   // ob die Regel gerade greift
  return lpHost.type==='tbview' && SENS.nightCam!==false && NIGHT.on && lpHost.shelly && (lpHost.prox||lpHost.light);   // nur Shelly (Speicher/Performance); Tablets zeigen die Kamera nachts weiter live
}
function camNightUpdate(){
  const gate=camNightGate(), pause=gate && !_camNightNear && !_camNightT;   // Praesenz (Annaeherung/Lichtaenderung) oeffnet ueber camNightOpen
  if(pause===_camNight) return; _camNight=pause;
  // Grund fuers Diagnose-Log (nur bei Wechsel, also ohne Spam)
  _camNightWhy=pause?'niemand da':!gate?(lpHost.type!=='tbview'||!lpHost.shelly?'':!NIGHT.on?'Tag':SENS.nightCam===false?'Nacht-Pause aus':'ohne Sensor')
    :_camNightNear?'Annäherung':'Nachlauf';
  camsApply();
}
function camNightOpen(near, touch){   // near: jemand da; weg -> Nachlauf; touch: Beruehrung/Klingel = jemand da gewesen
  if(!near && !touch && !_camNightNear){ camNightUpdate(); return; }   // "fern" ohne vorheriges "nah" (z. B. beim Laden)
  clearTimeout(_camNightT); _camNightT=null; _camNightNear=!!near;
  // fern/Beruehrung: Nachlauf; nah: Obergrenze, jedes neue "nah" verlaengert
  _camNightT=setTimeout(()=>{ _camNightT=null;
    if(_camNightNear){ _camNightNear=false; clog('Annäherung ohne „fern“ seit '+CAM_NIGHT_NEAR_MAX_MS/1000+' s – als weg gewertet'); }
    camNightUpdate(); }, near?CAM_NIGHT_NEAR_MAX_MS:CAM_NIGHT_HOLD_MS);
  camNightUpdate();
}
// Fully meldet den echten Schirmzustand (auch wenn Fully selbst abgeschaltet hat)
setInterval(()=>{ const f=kiosk(); if(f&&typeof f.isScreenOn==='function'){ try{ camsDark(!f.isScreenOn()); }catch(e){} } }, 5000);
// Live-MJPEG-Bild der gewaehlten Intercom fuer den Screensaver. Wird nicht neu
// aufgebaut, solange dieselbe Kamera schon laeuft (sonst reisst der Stream bei
// jedem periodischen Front-Push unnoetig ab). Bei Ladefehler (Kamera kurz
// nicht erreichbar) alle 8s ein neuer Versuch, solange die Kachel sichtbar ist.
function renderScreensaverCam(camEl){
  if(!camEl||!screensaverCam||!screensaverCam.uuid) return;
  if(camEl.dataset.camuuid===screensaverCam.uuid && !camEl.hidden && camEl.querySelector('.sv-cam-img')){
    camEl.hidden=false; return;
  }
  camEl.dataset.camuuid=screensaverCam.uuid;
  camEl.innerHTML='<div class="lbl">'+esc(screensaverCam.name||'Kamera')+'</div>'+
    '<div class="sv-cam-frame"><img class="sv-cam-img" alt=""><div class="sv-cam-status"></div></div>';
  camEl.hidden=false;
  const img=camEl.querySelector('.sv-cam-img'), stat=camEl.querySelector('.sv-cam-status');
  camStream(img, '/mjpeg?id='+encodeURIComponent(screensaverCam.uuid)+'&fps=5', screensaverCam.reconnectH||0,
    ()=>{ if(stat) stat.textContent='Kamera nicht erreichbar …'; },
    ()=>{ if(stat) stat.textContent=''; });
}
function stopScreensaverCam(){
  const camEl=el('svCam'); if(!camEl) return;
  const img=camEl.querySelector('.sv-cam-img');
  camStop(img);
  camEl.innerHTML=''; delete camEl.dataset.camuuid;
}
// ---- Ausfuehrliche "Wetter & Kalender"-Ansicht (fuer eigene Seite / Split-Pane) ----
// Zeichnet den Stunden-Temperaturverlauf als Inline-SVG (Regenband + Kurve),
// Vorschaukarten mit Regenwahrscheinlichkeit und die Termine als Tages-Agenda.
function fpCurve(hourly){
  const pts=hourly.filter(h=>h && h.temp!=null);
  if(pts.length<2) return '';
  const W=700,H=150,padT=24,padB=32,padX=12,n=pts.length;
  const temps=pts.map(p=>p.temp);
  let mn=Math.min(...temps), mx=Math.max(...temps);
  if(mx-mn<4){ const c=(mx+mn)/2; mn=c-2; mx=c+2; }
  const X=i=> padX + i*(W-2*padX)/(n-1);
  const Y=t=> padT + (mx-t)*(H-padT-padB)/(mx-mn);
  const barW=Math.max(3,(W-2*padX)/n*0.55);
  const bars=pts.map((p,i)=>{ if(p.pop==null||p.pop<=0) return '';
    const bh=(p.pop/100)*(H-padB-padT)*0.55;
    return '<rect x="'+(X(i)-barW/2).toFixed(1)+'" y="'+(H-padB-bh).toFixed(1)+'" width="'+barW.toFixed(1)+'" height="'+bh.toFixed(1)+'" rx="1.5" fill="#7fb2e6" opacity=".2"/>'; }).join('');
  const line=pts.map((p,i)=>X(i).toFixed(1)+','+Y(p.temp).toFixed(1)).join(' ');
  const area=X(0).toFixed(1)+','+(H-padB)+' '+line+' '+X(n-1).toFixed(1)+','+(H-padB);
  let lbl='';
  pts.forEach((p,i)=>{ if(i%3===0||i===n-1){
    lbl+='<text x="'+X(i).toFixed(1)+'" y="'+(H-12)+'" text-anchor="middle" class="fpx">'+p.h+'</text>';
    lbl+='<text x="'+X(i).toFixed(1)+'" y="'+(Y(p.temp)-9).toFixed(1)+'" text-anchor="middle" class="fpt">'+p.temp+'°</text>'; }});
  return '<svg viewBox="0 0 '+W+' '+H+'">'+
    '<defs><linearGradient id="fpgrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="currentColor" stop-opacity=".22"/><stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs>'+
    bars+
    '<polygon points="'+area+'" fill="url(#fpgrad)"/>'+
    '<polyline points="'+line+'" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>'+
    '<circle cx="'+X(0).toFixed(1)+'" cy="'+Y(pts[0].temp).toFixed(1)+'" r="4" fill="currentColor"/>'+
    lbl+'</svg>';
}
// Windeinheit: der Server schickt sie mit (Open-Meteo km/h, der Loxone-
// Wetterserver das, was die Anlage in ihren Formatstrings fuehrt).
function wUnit(w){ return (w&&w.wind_unit)?w.wind_unit:'km/h'; }
function windDir(deg){ const C=['N','NO','O','SO','S','SW','W','NW']; return (deg==null)?'':(C[Math.round(deg/45)%8]||''); }
// Seite 1 (fuellt die 2x2-Kachelhoehe): Aktuell + Kurve + Vorschau.
function fpWeatherMainHTML(w){
  if(!w) return '';
  let html='<div class="fp-h" data-i18n>Wetter</div>';
  html+='<div class="fp-now"><span class="ico '+esc(w.icon||'cloud')+'">'+wxSvg(w.icon)+'</span>'+
    '<span class="t">'+fmtTemp(w.temp)+'°</span><span class="meta">'+
    '<span class="cond">'+esc(w.cond||'')+'</span>'+
    '<span class="sub">'+(w.feels!=null?'Gefühlt '+tdeg(w.feels):'')+(w.wind!=null?' · Wind '+w.wind+' '+wUnit(w):'')+'</span>'+
    '<span class="sub">Heute '+tdeg(w.hi)+' / '+tdeg(w.lo)+'</span></span></div>';
  const hh=Array.isArray(w.hourly)?w.hourly:[];
  if(hh.length>=2) html+='<div class="fp-curve">'+fpCurve(hh)+'</div>';
  const fc=Array.isArray(w.forecast)?w.forecast:[];
  if(fc.length) html+='<div class="fp-fore" style="--fc:'+Math.max(1,Math.min(7,fc.length))+'">'+fc.map(f=>
    '<div class="fp-fc"><span class="d">'+esc(f.day||'')+'</span>'+
    '<span class="ico '+esc(f.icon||'cloud')+'">'+wxSvg(f.icon)+'</span>'+
    '<span class="tt"><span class="mx">'+tdeg(f.hi)+'</span> <span class="mn">'+tdeg(f.lo)+'</span></span>'+
    (f.pop!=null?'<span class="pop">'+f.pop+'%</span>':'')+'</div>').join('')+'</div>';
  return html;
}
// Seite 2: Detailkacheln (nur vorhandene Werte).
function fpWeatherDetailHTML(w){
  if(!w) return '';
  const det=[];
  if(w.humidity!=null) det.push(['Luftfeuchte', w.humidity+' %']);
  if(w.wind!=null) det.push(['Wind', w.wind+' '+wUnit(w)+(w.wind_dir!=null?' '+windDir(w.wind_dir):'')]);
  if(w.sunrise&&w.sunset) det.push(['Sonne', w.sunrise+' – '+w.sunset]);
  if(w.uv!=null) det.push(['UV-Index', String(w.uv)]);
  if(w.precip_sum!=null) det.push(['Niederschlag', String(w.precip_sum).replace('.',',')+' mm']);
  if(w.pressure!=null) det.push(['Luftdruck', w.pressure+' hPa']);
  return det.length ? '<div class="fp-det">'+det.map(x=>'<div><span>'+esc(x[0])+'</span><b>'+esc(x[1])+'</b></div>').join('')+'</div>' : '';
}
function fpWeatherHTML(w){ if(!w) return ''; return fpWeatherMainHTML(w)+fpWeatherDetailHTML(w);
}
let calSel='';   // gewaehlter Kalendertag (ISO)
function isoDay(dt){ const p=n=>String(n).padStart(2,'0'); return dt.getFullYear()+'-'+p(dt.getMonth()+1)+'-'+p(dt.getDate()); }
function evRow(d,e){
  // Sind die Farben abgeschaltet, sagt sonst nichts mehr, aus welchem Kalender
  // der Termin kommt — dann traegt die Zeile den Namen, wie es die Einstellung
  // ankuendigt ("nur der Kalendername steht daneben").
  const n=(Array.isArray(d.cals)?d.cals.length:0);
  const nam=(d.calColors===false && n>1 && e.cal)
    ? '<span class="cal">'+esc(e.cal)+'</span>' : '';
  return '<div class="fp-ev"><span class="tm'+(e.allday?' all':'')+'">'+esc(e.time||'')+'</span>'+
    '<span class="ttl">'+calDot(d,e)+esc(e.title||'')+nam+
    (e.note?'<span class="note">'+esc(e.note)+'</span>':'')+'</span></div>'; }
function fpCalHTML(d){
  const evs=Array.isArray(d.events)?d.events:[], hol=d.holidays||{};
  if(calSel){   // ein Tag gewaehlt -> nur dessen Termine (+ Feiertag)
    let dt; try{ dt=new Date(calSel+'T00:00'); }catch(e){ dt=nowDate(); }
    const lbl=dt.toLocaleDateString(LANG,{weekday:'long',day:'numeric',month:'long'});
    let html='<div class="fp-h"><span>'+esc(lbl)+'</span><button class="fp-allbtn" data-calall="1">Alle ›</button></div>';
    if(hol[calSel]) html+='<div class="fp-ev holi"><span class="tm all">Feiertag</span><span class="ttl">'+esc(hol[calSel])+'</span></div>';
    const day=evs.filter(e=>e.date===calSel);
    if(day.length) html+=day.map(e=>evRow(d,e)).join('');
    else if(!hol[calSel]) html+='<div class="fp-empty">Keine Termine an diesem Tag.</div>';
    return html;
  }
  let html='<div class="fp-h">'+esc(d.calName||'Termine')+'</div>'+fpLegendHTML(d);
  if(evs.length){
    html+='<div class="fp-cal">'; let curDay=null;
    evs.forEach(e=>{ if(e.day!==curDay){ curDay=e.day; html+='<div class="fp-day">'+esc(e.day||'')+'</div>'; } html+=evRow(d,e); });
    html+='</div>';
  } else { html+='<div class="fp-empty" data-i18n>Keine Termine.</div>'; }
  return html;
}
// Vollseite (Test ?front=1): Wetter + Kalender kombiniert.
function renderFrontRich(elc){ if(!elc) return; const d=frontData||{}; elc.innerHTML=fpWeatherHTML(d.weather)+fpCalHTML(d); }
// Split-Panes: je eine eigene Pane.
// Energiefluss-Pane (Radial, Loxone-Standard): Daten vom Server ({t:'energy'});
// das Panel zeichnet Knoten + animierte Fluss-Punkte. Zahlen deutsch, W/kW auto.
function fmtPower(w){ if(w==null||!isFinite(w)||isSentinel(w)) return '–'; const a=Math.abs(w);   // Sentinel/Int-Ueberlauf aus Loxone (>= 2,1 MW) = Fehlwert
  return a<1000 ? Math.round(w)+' W' : (w/1000).toFixed(1).replace('.',',')+' kW'; }
const EICONS={
  pv:'<circle cx="12" cy="8" r="3.2"/><path d="M12 1.6v1.6M6.7 3.3l1 1M17.3 3.3l-1 1M4.5 8h1.4M18.1 8h1.4"/><path d="M6 14l1.6 6.4h8.8L18 14z"/><path d="M7.4 17.2h9.2M11 14v6.4"/>',
  grid:'<path d="M12 2 5.5 22M12 2l6.5 20M8 15h8M9.3 9h5.4"/>',
  battery:'<rect x="2" y="7" width="16" height="11" rx="2.4"/><path d="M21 11v3"/>',
  load:'<path d="M13 2 4 14h7l-1 8 10-12h-7z"/>'
};
// Knoten-Icon: echtes Loxone-Icon (in Flussfarbe eingefaerbt), sonst das
// eingebaute Symbol als Fallback. So gibt der Miniserver Icon UND Name vor
// (siehe energy_blocks/_node_icon_url im Server).
// Einfaerben rein in SVG: das Bild ist Alpha-Maske eines Rechtecks in
// Rollenfarbe. KEIN foreignObject mit CSS-mask: WebKit (Safari, iPad,
// Panel-WebViews) legt HTML mit eigener Render-Ebene im foreignObject ohne
// die translate() der Knotengruppe ab -> alle Icons landeten oben links.
// Masken-IDs sind dokumentweit eindeutig (Pane, Detailansicht und
// Screensaver koennen das Radial gleichzeitig zeigen).
let eMaskSeq=0;
function eIconMarkup(n,cls,i,sz,ring){
  const tag='data-ic="'+i+'"', z=sz||19, h=z/2;   // Symbol ca. 20 % kleiner als frueher (26)
  if(n && n.iconUrl){
    const u=esc(String(n.iconUrl)), id='emk'+(++eMaskSeq);
    return '<mask id="'+id+'" maskUnits="userSpaceOnUse" maskContentUnits="userSpaceOnUse" '+
      'x="-'+h+'" y="-'+h+'" width="'+z+'" height="'+z+'" style="mask-type:alpha">'+
      '<image href="'+u+'" xlink:href="'+u+'" x="-'+h+'" y="-'+h+'" width="'+z+'" height="'+z+'" preserveAspectRatio="xMidYMid meet"/></mask>'+
      '<rect '+tag+' class="emask '+cls+'" x="-'+h+'" y="-'+h+'" width="'+z+'" height="'+z+'" mask="url(#'+id+')"/>';
  }
  const icon=EICONS[n&&n.icon]||EICONS.load;
  return '<g '+tag+' class="eic '+cls+'" style="stroke-width:'+((ring||E_RING)/EPHI*26/z).toFixed(2)+'" transform="scale('+(z/26).toFixed(3)+') translate(-12,-12)">'+icon+'</g>';
}
// Farbe nach ROLLE (kind vom Server): prod=Quelle gruen, grid=Netzbezug ROT,
// load=Verbraucher orange, idle=0 W grau. (Fallback aus flow, falls kein kind.)
function isSentinel(v){ const a=Math.abs(v); return Math.abs(a-2147483.647)<0.01||Math.abs(a-2147483647)<1; }   // Loxone-Fehlwert (INT32_MAX bzw. /1000)
function eBad(n){ return n.w==null || !isFinite(n.w) || isSentinel(n.w); }   // Fehlwert/Sentinel -> "–", Knoten grau
function eVal(n){ return eBad(n) ? '–' : (n.flow?fmtPower(n.w):'0 W'); }
function fitTxt(t,mc){ t=String(t==null?'':t); return (mc&&t.length>mc)?t.slice(0,Math.max(1,mc-1)).trimEnd()+'…':t; }
function eColorCls(n){ if(eBad(n)) return 'idle'; const k=n.kind||(n.flow==='out'?'load':(n.flow==='in'?'prod':'idle'));
  return k==='grid'?'grid':(k==='load'?'cons':(k==='prod'?'prod':'idle')); }
// Animationsrichtung nach ECHTEM Fluss (flow), entkoppelt von der Farbe:
// in = zur Mitte, out = nach aussen (in den Knoten, z.B. Einspeisung).
function eDirCls(n){ if(eBad(n)) return ''; return n.flow==='in'?' fin':(n.flow==='out'?' fout':''); }
// Gekuerzt wird nur der Name, der Ladestand steht immer ganz da
// (mw = Platz in px, gemessen in der Panelschrift; ohne mw ungekuerzt)
let _eCtx=null, _eFont=''; const _eBr=new Map();   // gemessene Breiten je Text und Schrift (Live-Werte kommen oft)
function eTextW(t,fs,b){ if(!_eCtx){ _eCtx=document.createElement('canvas').getContext('2d'); _eFont=getComputedStyle(document.body).fontFamily; }
  const k=fs+(b?'b':'')+t; let w=_eBr.get(k); if(w===undefined){ if(_eBr.size>500) _eBr.clear(); _eCtx.font=(b?'600 ':'')+fs+'px '+_eFont; w=_eCtx.measureText(t).width; _eBr.set(k,w); } return w; }
// Schrift erst nach dem Zeichnen da: neu messen und zeichnen
if(document.fonts&&document.fonts.ready) document.fonts.ready.then(()=>{ _eCtx=null; _eBr.clear(); document.querySelectorAll('[data-eflow],.epane-host').forEach(e=>{ if(e._ed){ e._esig=''; paintEnergy(e,e._ed,e._px); } }); });
// Kachel: Netz und Speicher sagen ihre Richtung als Wort (dieselben wie in der Auflistung), das Symbol sagt schon, was es ist
function eWort(n,einer){ const f=eBad(n)?null:n.flow; if(!f||!einer) return n; const w=n.role==='grid'?(f==='in'?'Bezug':'Einspeisung'):n.role==='storage'?(f==='in'?'Entlädt':'Lädt'):''; return w?Object.assign({},n,{name:w,wort:1}):n; }
function eWorte(d){ return d.tipp?d:Object.assign({},d,{nodes:(d.nodes||[]).map(n=>eWort(n,d.nodes.filter(x=>x.role===n.role).length===1))}); }
function nodeLabel(n,mw,fs){ const p=n.soc!=null?(n.wort?' ':' · ')+Math.round(n.soc)+' %':'', nm=n.name||''; let k=nm.length, t=nm+p;
  while(mw&&k>1&&eTextW(t,fs)>mw) t=fitTxt(nm,k--)+p;
  return t; }
// Nur Werte, die der Server kennt: unbekannter Verbrauch (null) fehlt, statt "0 W".
function efooter(tt,eng){ const t=[];   // eng: kleine Kachel, nur der Verbrauch (einzeilig)
  if(tt.prod!=null&&!(eng&&tt.cons!=null)) t.push('Erzeugung <b>'+esc(fmtPower(tt.prod))+'</b>');
  if(tt.cons!=null) t.push('Verbrauch <b>'+esc(fmtPower(tt.cons))+'</b>');
  return t.join(' · '); }
// Baut das Radial als HTML-String (fuer Pane UND Detailansicht). Knoten tragen
// data-Attribute, damit updateEnergyPane() nur Werte/Farben aendert und die
// Fluss-Punkte NICHT neu erzeugt werden (Animation laeuft sonst nie durch).
// Detailansicht: Zeichnung in echten Pixeln (viewBox = Hostgroesse), Knoten auf
// einer Ellipse, die die Flaeche fuellt. Breit: Name + Wert NEBEN dem Knoten
// (zwei Zeilen), schmal/hoch: unter dem Knoten. Nichts ueberlappt, Schrift 13/17 px.
// Fluss-Punkt als HTML-Element (Position in viewBox-Einheiten im Overlay .eov)
// Energie-Masse nach goldenem Schnitt (alles relativ zum Knotenradius rn; Ring-Strich 3 = Basis, siehe CSS):
// Hub rn/phi^2, Symbol-Glyph (2/3 der Symbolbox) = rn/phi, Symbol-Strich = Ring/phi, Punkt-Durchmesser rn/phi^3,
// Chevron-Hoehe = Punkt*phi, Abstand Ring-Text rn/phi, Schrift Name 12 : Wert 12*phi = 19, Zeilenabstand Name->Wert = 12*phi.
const EPHI=1.618, E_RING=3, E_FS=12, E_FV=Math.round(E_FS*EPHI);
function eDim(rn,fs){ const ring=+Math.max(2,Math.min(E_RING,rn/Math.pow(EPHI,5))).toFixed(2), dot=Math.max(2.5,rn/(2*EPHI*EPHI*EPHI)); return {rn:rn, ring:ring, spoke:+(ring/EPHI).toFixed(2), hubw:+(ring/EPHI/EPHI).toFixed(2), hub:+(rn/(EPHI*EPHI)).toFixed(1), dot:+dot.toFixed(2), sc:+(2*dot*EPHI/10).toFixed(3),
  ic:Math.round(1.5*rn/EPHI), gap:Math.round(rn/EPHI), step:+((fs||E_FS)*EPHI).toFixed(1)}; }
function eDotHtml(i,k,col,dir,x,y,r,dx,dy,live){
  return '<i data-nd="'+i+'-'+k+'" class="edot d-'+col+dir+'" style="left:'+(x-r).toFixed(1)+'px;top:'+(y-r).toFixed(1)+'px;width:'+(2*r).toFixed(1)+'px;height:'+(2*r).toFixed(1)+'px;--dx:'+dx+'px;--dy:'+dy+'px;animation-delay:'+(k*1.3)+'s'+(live?'':';display:none')+'"></i>'; }
// Overlay an die tatsaechliche Zeichenflaeche (viewBox "meet") anpassen; nach Neuaufbau und bei Groessenaenderung
function eOvFit(elc){
  const wr=elc&&elc.querySelector('.ewrap'), ov=wr&&wr.querySelector('.eov'); if(!ov) return;
  const w=wr.clientWidth, h=wr.clientHeight, vw=+ov.dataset.vw, vh=+ov.dataset.vh; if(!w||!h) return;
  const key=w+'x'+h; if(ov._k===key) return; ov._k=key;
  const sc=Math.min(w/vw,h/vh);
  ov.style.transform='translate('+((w-vw*sc)/2).toFixed(1)+'px,'+((h-vh*sc)/2).toFixed(1)+'px) scale('+sc.toFixed(4)+')'; }
// Stehende Chevrons (Stufe "Keine"): Anzahl nach Leistung (2/3/4 bei <1 / <2,5 / >=2,5 kW), Spitze in Flussrichtung.
// Geometrie je Linie: Start/Ende der freien Strecke (a..b) entlang Einheitsvektor; Abstand begrenzt, damit kurze Linien nicht ueberlaufen.
function eChevGeo(cx,cy,tx,ty,hub,rn,sc,sub){
  const dx=tx-cx, dy=ty-cy, L=Math.hypot(dx,dy)||1;
  return [cx,cy,dx/L,dy/L,hub+4,Math.max(hub+8,L-rn-4-(sub||0)),sc].map(v=>+(+v).toFixed(2)).join(','); }
function eChevCnt(geo,n){ const g=geo.split(',').map(Number), c=Math.abs(n.w)<1000?2:(Math.abs(n.w)<2500?3:4);
  return Math.min(c,Math.max(2,Math.floor((g[5]-g[4])/9))); }   // kurze Linien: weniger Chevrons, damit sie sich nicht beruehren
function eChevHtml(geo,n,col,dir){
  const g=geo.split(',').map(Number), cnt=eChevCnt(geo,n);
  const span=g[5]-g[4], step=Math.min(22,span/(cnt+.5)), mid=(g[4]+g[5])/2;
  const ang=Math.atan2(g[3],g[2])*180/Math.PI+(dir===' fin'?180:0); let o='';
  for(let i=0;i<cnt;i++){ const s=mid+(i-(cnt-1)/2)*step, k=dir===' fin'?cnt-1-i:i;   // k = Reihenfolge Quelle -> Ziel (Welle)
    o+='<path class="chev '+col+'" style="--k:'+k+'" transform="translate('+(g[0]+g[2]*s).toFixed(1)+','+(g[1]+g[3]*s).toFixed(1)+') rotate('+ang.toFixed(1)+') scale('+g[6]+')" d="M-3.5-5L3 0L-3.5 5"/>'; }
  return o; }
function eChevSet(ge,n,col,dir){
  const live=n.flow&&!eBad(n), cnt=live?eChevCnt(ge.dataset.g,n):0, key=live?col+dir+cnt:'';
  if(ge._key!==key){ ge._key=key; ge.innerHTML=live?eChevHtml(ge.dataset.g,n,col,dir):''; }
  // einmalige Helligkeitswelle nur bei Richtungswechsel oder deutlicher Wertaenderung (Erstzeichnung/Neuaufbau: keine)
  const base=ge._w, d0=ge._d; ge._d=dir;
  if(!live){ ge._w=null; return; }
  if(base==null||d0===undefined){ ge._w=n.w; return; }
  if(d0!==dir || Math.abs(n.w-base)>Math.max(100,.25*Math.abs(base))){
    ge._w=n.w;
    if(document.documentElement.dataset.motion==='off'){
      ge.classList.remove('once'); void ge.getBoundingClientRect();   // Reflow, damit die Animation neu startet
      ge.classList.add('once'); clearTimeout(ge._t); ge._t=setTimeout(()=>ge.classList.remove('once'),2000); } } }
// Gruppe (n.nav): Antippen oeffnet ihre Seite wie in der Loxone-App. Tippflaeche mind. 44 px, dazu Name und Wert;
// der Winkel am Ring zeigt, dass es weitergeht. Nur in der Detailansicht (d.tipp), nicht in der Dashboard-Kachel.
// Knoten mit eigenem Baustein (n.ziel, z. B. Zaehler) oeffnen diesen, ohne Winkel.
function eTipp(n,i,d,rn){ return n.nav||n.ziel ? (d.tipp&&n.nav?'<g class="emehr" transform="translate('+((rn+2)*.75).toFixed(1)+','+((rn+2)*.75).toFixed(1)+') scale('+(rn<22?.82:1)+')"><circle r="11"/><path d="M-2.2-5L2.8 0L-2.2 5"/></g>':'')+'<circle class="ehit" data-ek="'+i+'" r="'+Math.max(23,rn)+'" role="button" aria-label="'+esc(n.name||'')+'"/>' : ''; }
function eKlick(elc){ if(elc._ek) return; elc._ek=true; elc.addEventListener('click',ev=>{ if(justLeftSaver()) return;
  const z=ev.target.closest&&ev.target.closest('[data-ek]'), d=elc._ed||{}, n=z&&(d.nodes||[])[+z.dataset.ek], svw=elc.closest('.svw');
  const ziel=n&&(n.nav||n.ziel)||(svw&&d.control?{view:'control',id:d.control}:null); if(!ziel) return;   // Kachel: neben einem Eintrag oeffnet der Energiefluss selbst
  ev.stopPropagation(); if(svw&&elc.closest('#saver')) saverNav(ziel); else if(key(stack[stack.length-1])!==key(ziel)){ if(svw) zoomFrom(svw); nav(ziel); } }); }
// Flussrichtung als zwei Winkel, wie die stehenden Winkel im Kreis: vom Symbol weg = liefert, zum Symbol hin = nimmt auf.
// Farbe = Rolle. Ohne Fluss bleibt der Platz leer. Klassen mit f-, denn .grid gehoert dem Kachelraster.
function eFluss(n){ const da=n.flow&&!eBad(n), ein=n.flow==='in';
  return '<span class="efl f-'+eColorCls(n)+(da?ein?' lief':' nimmt':'')+'"'+(da?' role="img" aria-label="'+(ein?'liefert':'nimmt auf')+'"':'')+'><svg viewBox="0 0 16 12">'+(da?'<path d="'+(ein?'M3 2l4 4-4 4M10 2l4 4-4 4':'M6 2 2 6l4 4M13 2 9 6l4 4')+'"/>':'')+'</svg></span>'; }
function energyPx(d,dm){
  d=eWorte(d); const nodes=(d.nodes||[]).slice(0,9), N=nodes.length, W=dm.w, H=dm.h, fs=d.tipp?13:E_FS, fv=d.tipp?20:(!d.tipp&&N>4?(dm.w<300?14:18):E_FV), kl=!d.tipp&&W<300&&N>4;   // kl: kleine Dashboard-Kachel mit vielen Knoten -> Werte neben die Knoten, kleinere Schrift
  const side=W/H>=1.6||kl||!!dm.seit, compact=W<300||(Math.min(W,H)<170&&!(d.tipp&&side&&H>=120&&N<=6));   // kompakt (kleine Kachel): nur Wert, Name entfaellt (Symbol + Farbe tragen die Rolle)
  const labs=nodes.map(n=>nodeLabel(n)), vals=nodes.map(eVal), breit=nodes.map((n,i)=>n.wort?(n.role==='grid'?'Einspeisung':n.soc!=null?'Entlädt 100 %':'Entlädt'):labs[i]);   // breit: laengstes Wort, sonst wechselte die Lage mit der Richtung
  const rn0=Math.max(30/EPHI,Math.min(30,Math.round((Math.min(W,H)/2-6)/(1+EPHI*EPHI))));   // Ellipsen-Radius = phi^2 * rn, solange nicht begrenzt (18,5..30)
  // Anordnung: rn so lange verkleinern, bis der Kreis-Kreis-Abstand >= 1,6 rn ist (Mindestmass rn/phi) (dann waechst die Ellipse mit)
  const lay=rn=>{
    const q=eDim(rn,fs), g=q.gap, tn=Math.round(g+fs*.75), tv=Math.round(tn+q.step);
    let lw=Math.max(kl?40:60,...(compact?[]:breit.map(t=>eTextW(t,fs)+2)),...vals.map(t=>eTextW(t,fv,1)+2));
    lw=Math.min(lw,side?W*.3:W*.4);
    let cy,rx,ry;
    if(side){ rx=W/2-rn-g-lw; ry=H/2-rn-(d.tipp?9:6); cy=H/2; }
    else if(compact){ const top=rn+4, bot=H-rn-6; ry=(bot-top)/2; cy=(top+bot)/2; rx=W/2-Math.max(rn,lw/2)-6; }
    else { const top=rn+4, bot=H-rn-(tv+6); ry=(bot-top)/2; cy=(top+bot)/2; rx=W/2-Math.max(rn,lw/2)-6; }
    rx=Math.max(24,rx); ry=Math.max(24,ry);
    const P=nodes.map((n,i)=>{ const a=-Math.PI/2+i*2*Math.PI/N; return [W/2+rx*Math.cos(a), cy+ry*Math.sin(a)]; });
    let md=1e9; for(let i=0;i<N;i++) for(let j=i+1;j<N;j++) md=Math.min(md,Math.hypot(P[i][0]-P[j][0],P[i][1]-P[j][1]));
    return {rn,q,g,tn,tv,lw,cy,rx,ry,md,ok:md>=rn*3.6};
  };
  let L=lay(rn0); for(let r=rn0-1;!L.ok&&r>=14;r--){ const t=lay(r); if(t.md/r>L.md/L.rn) L=t; if(t.ok){ L=t; break; } }
  const {rn,q,g,tn,tv,lw,cy,rx,ry}=L;
  const cx=W/2;
  // Kachel: Beschriftungen der oberen Nachbarn nach aussen ruecken, bis sie neben dem Text des obersten Knotens stehen; passt das nicht: Text neben die Knoten
  const bw=i=>Math.max(eTextW(breit[i].replace(/\d+ %$/,'100 %'),fs),eTextW(vals[i],fv,1),eTextW('99,9 kW',fv,1));   // Mindestbreite: sonst wechselte die Darstellung mit dem Messwert
  const oben=!d.tipp&&!side&&!compact&&N===6?cx+rn+g+bw(0)+20:0;
  if(oben&&nodes.some((n,i)=>{ const a=-Math.PI/2+i*2*Math.PI/N; return i&&Math.cos(a)>.1&&cy+ry*Math.sin(a)<cy-4&&W-4-bw(i)<oben; })) return energyPx(d,Object.assign({},dm,{seit:true}));
  const eng=side&&!d.tipp&&!compact&&N===6&&ry<100;   // flache Kachel, sechs Knoten: seitliche Paare naeher zur Mitte, oben und unten braucht der Text Platz
  const spokes=[],dots=[],chev=[],ng=[],txts=[], rw=' style="stroke-width:'+q.ring+'"';
  nodes.forEach((n,i)=>{
    const ang=-Math.PI/2+i*2*Math.PI/N, nx=cx+rx*Math.cos(ang), ny=cy+ry*Math.sin(ang)*(eng&&i%3?.72:1);
    const col=eColorCls(n), dir=eDirCls(n), tx=nx.toFixed(1), ty=ny.toFixed(1);
    spokes.push('<line class="spoke" style="stroke-width:'+q.spoke+'" x1="'+cx+'" y1="'+cy+'" x2="'+tx+'" y2="'+ty+'"/>');
    const dx=((nx-cx)*.72).toFixed(1), dy=((ny-cy)*.72).toFixed(1), live=n.flow&&!eBad(n);
    for(let k=0;k<2;k++) dots.push(eDotHtml(i,k,col,dir,cx,cy,q.dot,dx,dy,live));
    const top=!side&&N<=6&&Math.abs(nx-cx)<rn/2&&ny<cy-4, bes=side||top;   // oberer Knoten (hoch/schmal, wenige Knoten): Text rechts neben dem Knoten, nicht auf der Linie
    const auf=!bes&&!compact&&ny<cy-4&&(d.tipp||N!==5);   // Kachel mit 5 Knoten: flache Linien, darunter ist Platz und oben steht der Text des obersten Knotens
      // obere Haelfte (hoch/schmal): Beschriftung ueber dem Knoten, unten laege sie auf der Linie
    const geo=eChevGeo(cx,cy,nx,ny,q.hub,rn,q.sc,0);
    chev.push('<g class="echev" data-ch="'+i+'" data-g="'+geo+'">'+(live?eChevHtml(geo,n,col,dir):'')+'</g>');
    ng.push('<g transform="translate('+tx+','+ty+')"><g class="ekn"><circle class="ering '+col+'" data-ri="'+i+'" r="'+rn+'"'+rw+'/>'+eIconMarkup(n,col,i,q.ic,q.ring)+eTipp(n,i,d,rn)+'</g></g>');
    const ek=n.nav||n.ziel?' data-ek="'+i+'"':'', vcls='enval'+(col==='idle'?' idle':''), nm=esc(oben?labs[i]:nodeLabel(n,lw,fs)), val=esc(vals[i]);
    if(bes){
      const right=nx>=cx-4, ax=right?nx+rn+g:nx-rn-g, st='text-anchor:'+(right?'start':'end');
      if(compact) txts.push('<text class="'+vcls+'" data-vv="'+i+'"'+ek+' style="'+st+'" x="'+ax.toFixed(1)+'" y="'+(ny+fv*.35).toFixed(1)+'">'+val+'</text>');
      else txts.push('<text class="enlab" data-vl="'+i+'"'+ek+' data-mw="'+lw.toFixed(1)+'" data-fs="'+fs+'" style="'+st+'" x="'+ax.toFixed(1)+'" y="'+(ny-fs/3).toFixed(1)+'">'+nm+'</text>'+
        '<text class="'+vcls+'" data-vv="'+i+'"'+ek+' style="'+st+'" x="'+ax.toFixed(1)+'" y="'+(ny-fs/3+q.step).toFixed(1)+'">'+val+'</text>');
    } else if(compact){
      txts.push('<text class="'+vcls+'" data-vv="'+i+'"'+ek+' x="'+tx+'" y="'+(ny+rn+g+fv*.75).toFixed(1)+'">'+val+'</text>');
    } else {
      const lx=(oben&&auf&&nx>cx?Math.min(W-4-bw(i)/2,Math.max(nx,oben+bw(i)/2)):nx).toFixed(1);
      txts.push('<text class="enlab" data-vl="'+i+'"'+ek+' data-mw="'+(oben?999:lw).toFixed(1)+'" data-fs="'+fs+'" x="'+lx+'" y="'+(auf?ny-rn-g*.6-q.step:ny+rn+tn).toFixed(1)+'">'+nm+'</text>'+
        '<text class="'+vcls+'" data-vv="'+i+'"'+ek+' x="'+lx+'" y="'+(auf?ny-rn-g*.6:ny+rn+tv).toFixed(1)+'">'+val+'</text>');
    }
  });
  return '<div class="epane"><div class="etop"><span class="ettl">'+esc(d.name||'Energiefluss')+'</span></div>'+
    '<div class="ewrap"><div class="eov" data-vw="'+W+'" data-vh="'+H+'" style="width:'+W+'px;height:'+H+'px">'+dots.join('')+'</div><svg class="px'+(d.tipp?' gr':kl?' kl':N>4?' n5':'')+'" viewBox="0 0 '+W+' '+H+'" preserveAspectRatio="xMidYMid meet">'+
    spokes.join('')+chev.join('')+'<circle class="ehub" style="stroke-width:'+q.hubw+'" cx="'+cx+'" cy="'+cy+'" r="'+q.hub+'"/>'+ng.join('')+txts.join('')+
    '</svg></div><div class="ebot">'+efooter(d.totals||{},W<260)+'</div></div>';
}
function energyInner(d,dm){
  d=d||{};
  const nodes=(d.nodes||[]).slice(0,9), N=nodes.length;
  if(!N) return '<div class="epane"><div class="ebot">Energiefluss lädt …</div></div>';
  if(dm && dm.w>=120 && dm.h>=80) return energyPx(d,dm);
  const C=240,R=140,rn=(N>6?28:33), q=eDim(rn), spokes=[],dots=[],chev=[],ng=[],txts=[];   // C=240 in 480er-viewBox -> Rand fuer Beschriftung ausserhalb der Ringe
  nodes.forEach((n,i)=>{
    const ang=-Math.PI/2 + i*2*Math.PI/N, nx=C+R*Math.cos(ang), ny=C+R*Math.sin(ang);
    const col=eColorCls(n), dir=eDirCls(n), tx=nx.toFixed(1), ty=ny.toFixed(1);
    spokes.push('<line class="spoke" x1="'+C+'" y1="'+C+'" x2="'+tx+'" y2="'+ty+'"/>');
    const dx=((nx-C)*0.72).toFixed(1), dy=((ny-C)*0.72).toFixed(1);
    const live=n.flow&&!eBad(n);
    for(let k=0;k<2;k++) dots.push(eDotHtml(i,k,col,dir,C,C,q.dot,dx,dy,live));
    const geo=eChevGeo(C,C,nx,ny,q.hub,rn,q.sc,0);
    chev.push('<g class="echev" data-ch="'+i+'" data-g="'+geo+'">'+(live?eChevHtml(geo,n,col,dir):'')+'</g>');
    ng.push('<g transform="translate('+tx+','+ty+')"><circle class="ering '+col+'" data-ri="'+i+'" r="'+rn+'"/>'+eIconMarkup(n,col,i,q.ic)+'</g>');
    const above=ny<C-4, nm=esc(nodeLabel(n));
    const val=esc(eVal(n)), vcls='enval'+(col==='idle'?' idle':'');
    txts.push(above
      ? '<text class="'+vcls+'" data-vv="'+i+'" x="'+tx+'" y="'+(ny-rn-q.gap-E_FS*1.2).toFixed(1)+'">'+val+'</text><text class="enlab" data-vl="'+i+'" x="'+tx+'" y="'+(ny-rn-q.gap).toFixed(1)+'">'+nm+'</text>'
      : '<text class="enlab" data-vl="'+i+'" x="'+tx+'" y="'+(ny+rn+q.gap+E_FS*.75).toFixed(1)+'">'+nm+'</text><text class="'+vcls+'" data-vv="'+i+'" x="'+tx+'" y="'+(ny+rn+q.gap+E_FS*.75+q.step).toFixed(1)+'">'+val+'</text>');
  });
  return '<div class="epane"><div class="etop"><span class="ettl">'+esc(d.name||'Energiefluss')+'</span></div>'+
    '<div class="ewrap"><div class="eov" data-vw="480" data-vh="480" style="width:480px;height:480px">'+dots.join('')+'</div><svg viewBox="0 0 480 480" preserveAspectRatio="xMidYMid meet">'+
    spokes.join('')+chev.join('')+'<circle class="ehub" cx="'+C+'" cy="'+C+'" r="'+q.hub+'"/>'+ng.join('')+txts.join('')+
    '</svg></div><div class="ebot">'+efooter(d.totals||{})+'</div></div>';
}
// Struktur-Signatur: nur bei Aenderung (Knotensatz/Icons) neu zeichnen.
function energySig(d,dm){ return (dm?dm.w+'x'+dm.h+'@':'')+((d.nodes||[]).map(n=>(n.name||'')+'§'+(n.icon||'')+'§'+(n.iconUrl||'')+(n.nav&&d.tipp?'§k':n.nav||n.ziel?'§z':'')).join('¦'))+'#'+((d.nodes||[]).length); }
function updateEnergyPane(elc,d){ d=eWorte(d);
  (d.nodes||[]).slice(0,9).forEach((n,i)=>{
    const col=eColorCls(n), dir=eDirCls(n);
    const ring=elc.querySelector('.ering[data-ri="'+i+'"]'); if(ring){ const w='ering '+col; if(ring.getAttribute('class')!==w) ring.setAttribute('class',w); }
    const ic=elc.querySelector('[data-ic="'+i+'"]'); if(ic){ const base=ic.classList.contains('emask')?'emask':'eic'; const w=base+' '+col; if(ic.getAttribute('class')!==w) ic.setAttribute('class',w); }
    const vv=elc.querySelector('[data-vv="'+i+'"]'); if(vv){ const t=eVal(n); if(vv.textContent!==t) vv.textContent=t; const w='enval'+(col==='idle'?' idle':''); if(vv.getAttribute('class')!==w) vv.setAttribute('class',w); }
    const vl=elc.querySelector('[data-vl="'+i+'"]'); if(vl){ const t=nodeLabel(n,+vl.dataset.mw||0,+vl.dataset.fs); if(vl.textContent!==t) vl.textContent=t; }
    for(let k=0;k<2;k++){ const dot=elc.querySelector('.edot[data-nd="'+i+'-'+k+'"]'); if(dot){ const w='edot d-'+col+dir; if(dot.getAttribute('class')!==w) dot.setAttribute('class',w); const disp=(n.flow&&!eBad(n))?'':'none'; if(dot.style.display!==disp) dot.style.display=disp; } }
    const ge=elc.querySelector('.echev[data-ch="'+i+'"]'); if(ge) eChevSet(ge,n,col,dir);
  });
  eOvFit(elc);
  const bot=elc.querySelector('.ebot'); if(bot){ const h=efooter(d.totals||{},elc.clientWidth<260); if(bot.innerHTML!==h) bot.innerHTML=h; }
}
// Aendert sich die Flaeche nach dem Zeichnen (Bildlaufleiste, Drehen), neu zeichnen, sonst laufen die Punkte neben den Linien
function eGroesse(elc){ if(elc._ro||!window.ResizeObserver) return; elc._ro=new ResizeObserver(()=>{ if(elc.isConnected&&elc.clientWidth&&elc._ed) paintEnergy(elc,elc._ed,elc._px); }); elc._ro.observe(elc); }
// Kleine Dashboard-Kachel: Auflistung statt Kreis (Namen und Werte waeren im Kreis nicht lesbar). Reihenfolge fest:
// Netz, PV, Speicher, Verbrauch, dann Verbraucher wie beim ersten Zeichnen. Richtung als Wort, Farbe nur am Symbol.
// Grosse Formate zeigen immer den Kreis: 3x2, 3x3 und 2x2 im 2x2-Raster (dort die volle Seite). Kleinere die Auflistung,
// ausser die Flaeche reicht wie bei 3x2 (hohes 2x1 am Handy, grosse Zellen am Tablet). Abgestimmt im Team, siehe Designsystem.
const E_KREIS=[340,215];
function eGross(elc){ const c=elc.closest('.svw[data-sz]'), [w,h]=c?c.dataset.sz.split('x').map(Number):[0,0];
  return h>=2&&(w>=3||(w===2&&!c.closest('.g3')))||(elc.clientWidth>=E_KREIS[0]&&elc.clientHeight>=E_KREIS[1]); }
function eListe(elc,d){
  const W=elc.clientWidth, H=elc.clientHeight, all=(d.nodes||[]); if(!all.length) return '<div class="eliste"><div class="ebot">Energiefluss lädt …</div></div>';
  const netz=all.filter(n=>n.role==='grid'), pv=all.filter(n=>n.role==='production'), sp=all.filter(n=>n.role==='storage'), rest=all.filter(n=>!netz.includes(n)&&!pv.includes(n)&&!sp.includes(n));
  const o=elc._ord||(elc._ord=[]); rest.forEach(n=>{ if(!o.includes(n.name)) o.push(n.name); }); rest.sort((a,b)=>o.indexOf(a.name)-o.indexOf(b.name));
  const schmal=W<180, Z=[], z=(n,name,val)=>Z.push({n,name,val:val||eVal(n),i:all.indexOf(n)}), fl=n=>eBad(n)?null:n.flow;
  netz.forEach(n=>z(n,fl(n)==='in'?'Bezug':fl(n)==='out'?(schmal?'Einsp.':'Einspeisung'):'Netz'));
  pv.forEach(n=>z(n,pv.length>1?n.name:'PV'));
  sp.forEach(n=>{ const s=n.soc!=null?Math.round(n.soc)+' %':'', w=fl(n)==='out'?'Lädt':fl(n)==='in'?'Entlädt':'Speicher'; if(schmal&&s) z(n,w,s); else z(n,w+(s?' '+s:'')); });   // das Symbol sagt schon Speicher
  const cons=(d.totals||{}).cons; if(cons!=null&&(netz.length||pv.length)) { z({w:cons,flow:cons?'out':null,kind:cons?'load':'idle',icon:'load'},W<130?'Verbr.':'Verbrauch',fmtPower(cons)); Z[Z.length-1].summe=1; }
  const rollen=Z.length; rest.forEach(n=>z(n,n.name));
  const titel=H>=150, hoch=H-(titel?24:0), sp2=W>=380&&H<E_KREIS[1]&&rest.length>1&&rollen>1, je=Math.max(Math.min(4,Math.floor(hoch/20)),Math.floor(hoch/(schmal?23:28)),1);
  const su=Z.findIndex(z=>z.summe), li=sp2?(su>0?su:rollen):0;   // zweispaltig: links Netz, PV, Speicher, rechts der Verbrauch mit seinen Teilen
  const rows=sp2?[...Z.slice(0,Math.min(li,je)),...Z.slice(li,li+je)]:Z.slice(0,je), reihen=sp2?Math.max(Math.min(li,je),rows.length-Math.min(li,je)):rows.length;
  const fehlt=Z.length-rows.length, zh=hoch/reihen, tipp=zh>=30;   // niedrigere Zeilen trifft kein Finger: dann oeffnet die Kachel den Energiefluss
  return '<div class="eliste'+(schmal?' schmal':W<260||sp2?' eng':'')+(sp2?' zwei':'')+'" style="--n:'+reihen+'">'+(titel?'<div class="ettl">'+esc(d.name||'Energie')+(fehlt?'<i>+'+fehlt+' weitere</i>':'')+'</div>':'')+
    '<div class="ezn">'+rows.map(r=>{ const c=eColorCls(r.n), k=Z.indexOf(r), rechts=sp2&&k>=li, teil=su>=0&&k>su;
      return '<div class="ez'+(c==='idle'?' idle':'')+(rechts&&teil?' ohne':'')+(r.summe?' summe':'')+(teil?' teil':'')+'"'+(sp2?' style="grid-column:'+(rechts?2:1)+'"':'')+(tipp&&r.i>=0&&(r.n.nav||r.n.ziel)?' data-ek="'+r.i+'" role="button"':'')+'><svg class="ezi" viewBox="-12 -12 24 24">'+eIconMarkup(r.n,c,0,24,2)+'</svg>'+eFluss(r.n)+'<span class="ezt">'+esc(r.name)+(r.summe&&fehlt&&!titel&&!schmal?' <i>+'+fehlt+' weitere</i>':'')+'</span><b>'+esc(r.val)+'</b></div>'; }).join('')+'</div></div>'; }
// Zeichnet in elc: nur bei Strukturaenderung Neuaufbau, sonst in-place -> Punkte laufen weiter.
function paintEnergy(elc,d,px){
  d=d||{}; if(px){ elc._ed=d; elc._px=px; eGroesse(elc); } if(px) eKlick(elc); if(px===true){ d=Object.assign({},d,{tipp:true}); }   // Gruppen nur in der Detailansicht antippbar
  // Nur der Wert neu: Text tauschen, sonst faengt die Bewegung der Winkel bei jeder Messung von vorn an
  const alsListe=()=>{ const roh=eListe(elc,d), h=roh.replace(/emk\d+/g,'emkL'), ohne=h.replace(/<b>[^<]*<\/b>/g,'<b></b>');
    if(elc._lh!==h){ if(elc._lo===ohne&&elc._lh){ const v=[...h.matchAll(/<b>([^<]*)<\/b>/g)]; elc.querySelectorAll('.ez>b').forEach((b,i)=>{ if(v[i]&&b.innerHTML!==v[i][1]) b.innerHTML=v[i][1]; }); } else elc.innerHTML=roh; }
    elc._lh=h; elc._lo=ohne; elc._esig=''; };
  if(px===2&&(!eGross(elc)||(d.nodes||[]).length>6)) return alsListe();
  const dm=px?{w:Math.round(elc.clientWidth),h:Math.round(elc.clientHeight)-(px===2?34:0)}:null;   // px===2: Kachel mit Titel- und Summenzeile (ca. 34 px), Detail blendet beide aus
  const sig=energySig(d,dm);
  if(elc._esig===sig && elc.querySelector('.ewrap svg')){ updateEnergyPane(elc,d); return; }
  const html=energyInner(d,dm); if(px===2&&!html.includes('enlab')) return alsListe();   // Kreis nur mit Namen
  elc._esig=sig; elc._lh='';
  elc.innerHTML=html;
  eOvFit(elc);
  elc.querySelectorAll('.echev').forEach(ge=>{ const n=(d.nodes||[])[+ge.dataset.ch]; if(n){ const live=n.flow&&!eBad(n), cnt=eChevCnt(ge.dataset.g,n); ge._key=live?eColorCls(n)+eDirCls(n)+cnt:''; ge._d=eDirCls(n); ge._w=live?n.w:null; } });   // Ausgangsstand fuer die Wellen-Erkennung
}

// Test-/Vorschau-Schalter: ?front=1 zeigt die ausfuehrliche Ansicht als Vollseite.
const FRONT_TEST=new URLSearchParams(location.search).has('front');
if(FRONT_TEST){ const fp=el('frontPage'); if(fp) fp.classList.remove('hidden'); }
function saverOn(){ return !el('saver').classList.contains('hidden'); }
// Was gerade verdeckt ist (Seite unter dem Dashboard bzw. das ausgeblendete Dashboard), nach der
// Blende als Klasse an <html> (svcover/svhid) -> CSS haelt dort die Endlos-Animationen an.
let _svCoverT=null;
function svCover(){ clearTimeout(_svCoverT); const on=saverOn(), h=document.documentElement.classList;
  h.remove(on?'svhid':'svcover'); if(!on) h.remove('svdeck');   // sofort: was jetzt sichtbar wird, laeuft wieder
  _svCoverT=setTimeout(()=>{ if(saverOn()===on) h.add(on?'svcover':'svhid'); svDeck(); }, 1500); }   // nach der Blende (anim-slow)
// svdeck: das Dashboard deckt die Seite darunter vollstaendig (Verlauf oder Grundfarbe ohne Durchsicht) -> CSS verbirgt
// sie, damit der Browser verdeckte Kacheln bei neuen Werten nicht mitzeichnet.
function svDeck(){ const h=document.documentElement.classList;
  h.toggle('svdeck', h.contains('svcover') && ((AMB.bg!=='image'&&!!ambientColors(AMB.bg)) ||   // Farbverlauf: immer deckend
    /^rgb\(/.test(getComputedStyle(el('saver')).backgroundColor))); }
// Finger auf dem Dashboard: Seite darunter schon jetzt zeichnen, damit die Blende beim Loslassen ohne
// Ruck startet. Bleibt das Dashboard offen, wird sie danach wieder verborgen.
let _svDeckT=null;
document.addEventListener('pointerdown',()=>{ const h=document.documentElement.classList; if(!h.contains('svcover')) return;
  h.remove('svdeck'); clearTimeout(_svDeckT); _svDeckT=setTimeout(svDeck,3000); },true);
// Liegt das Element gerade hinter der Blende (Seite unter dem Dashboard bzw. ausgeblendetes Dashboard)?
function verdeckt(e){ const h=document.documentElement.classList;
  return h.contains('svhid') ? !!e.closest('#saver') : h.contains('svcover') && !!e.closest('#grid,#tabs'); }
// Einbrennschutz-Drift per Takt statt CSS-Daueranimation: eine laufende (auch step-end) Animation
// laesst den Kompositor im WebView jede Bildschirmaktualisierung (60/s) arbeiten, hier gibt es nur
// einen Stilwechsel je Stufe. Gleiche Positionen und Stufenlaengen wie bisher (Uhr 4x90 s, Raster 4x120 s).
// Die Stufe sitzt als transform direkt an den bewegten Elementen (nicht als vererbte CSS-Variable am #saver:
// die liess bei jedem Schritt Stil/Layout/Paint des ganzen Dashboards neu rechnen -> Haenger am Shelly).
// Das Raster hat bei sichtbarem Dashboard eine eigene Ebene: der Schritt ist dann reine Kompositor-Arbeit.
const SV_DRIFT=[[['#saver .sv-wrap'],90000,['-14px,-5px','14px,-5px','14px,5px','-14px,5px']],
  [['#svGrid','#svBar'],120000,['-3px,-2px','3px,-2px','3px,2px','-3px,2px']]];
function svDrift(){ const now=Date.now(); let next=Infinity; lpMark('Drift');
  SV_DRIFT.forEach(([sel,ms,pos])=>{ const v='translate('+pos[Math.floor(now/ms)%4]+')';
    sel.forEach(q=>{ const e=document.querySelector(q); if(e && e._svd!==v){ if(e._svd!==undefined) LT.driftT=performance.now(); e._svd=v; e.style.transform=v; } });
    next=Math.min(next, ms-now%ms); });
  setTimeout(svDrift, next+50); }
svDrift();
// Screensaver zweispaltig NUR im Querformat (breites 2-Pane-Tablet, z.B. Shelly
// X2) – gleiches Kriterium wie das Kachel-Grid (s. render()). Das quadratische
// 4"-Panel bleibt einspaltig (Wetter oben, Uhr, Termine untereinander).
// WICHTIG: Die Entscheidung haengt an der aktuellen Fenstergroesse, die beim
// Kiosk-Start / nach dem Auto-Reload (Speichern) kurz falsch (quer) sein kann,
// bevor die echte 480x480-Flaeche steht. Darum gekapselt und bei jedem resize
// neu getroffen – sonst bleibt die Anzeige in der beim Start zufaellig
// gemessenen Spaltigkeit haengen (2-spaltig direkt nach dem Speichern, erst
// spaeter wieder einspaltig).
function applySaverSplit(){
  el('saver').classList.toggle('split', !!themeSplit && window.innerWidth > window.innerHeight && !isPhone());
}
function showSaver(){ tickClock(); presMute();
  if(el('saver').classList.contains('hidden')) closeSheets();   // Popups nicht ueber dem Dashboard stehen lassen
  applySaverSplit();
  el('saver').classList.remove('hidden'); svCover();
  if(saverLayoutOn()) svStartCams();
  renderFront();   // ggf. Screensaver-Kamera jetzt erst starten (war waehrend der Ausblendung bewusst aus)
}
// Timer-basierte Sperre gegen "durchgereichte" Beruehrungen: manche Kiosk-
// Browser/Touch-Stacks (insb. auf schwaecherer Hardware) liefern nach dem
// Aufwecken-Tap noch ein Nachlauf-Event an die darunterliegende Kachel,
// unabhaengig von der genauen Event-Reihenfolge (click/pointerdown) im Code -
// das laesst sich nicht zuverlaessig ueber Event-Handling allein abfangen.
// Darum zusaetzlich eine kurze "Totzeit" direkt nach dem Ausblenden: jede
// Kachel-/Schalter-Interaktion in diesem Fenster wird ignoriert. 500ms sind
// fuer eine zweite, bewusste Beruehrung kein spuerbares Hindernis.
let _saverClosedAt = 0;
const SAVER_GUARD_MS = 500;
function justLeftSaver(){ return (Date.now() - _saverClosedAt) < SAVER_GUARD_MS; }
function hideSaver(){
  presMute();
  const wasOn=!el('saver').classList.contains('hidden');
  el('saver').classList.add('hidden'); svCover();
  camFullOff();           // grosse Kamera beim naechsten Oeffnen wieder in ihrer Kachel
  stopScreensaverCam();   // MJPEG-Stream sofort stoppen, sobald der Screensaver weg ist (spart Bandbreite/CPU)
  svStopCams();
  // Zurueck am Panel: Kamerabilder neu aufbauen. ERST nach dem Stoppen des
  // Screensaver-Streams - der Server laesst je Kamera nur einen Stream zu, und
  // der Screensaver hat den der Kamera-Ansicht darunter ohnehin verdraengt.
  if(wasOn) camsRefresh();
  _saverClosedAt = Date.now();
}
// Kurze Nachricht/Banner vom Server (t:'notify') oben im Panel einblenden.
function showNotify(text, level, secs){
  if(!text) return;
  lpToast('lpnotifyMsg', text, level==='crit'?'crit':(level==='warn'?'warn':'ok'), Math.max(1,(secs||5)));
  hideSaver();
}
function resetIdle(){ clearTimeout(idleTimer);
  idleTimer=setTimeout(()=>{ if(_weckt.size){ resetIdle(); return; } goTab(tabsCfg[0]||'favoriten'); showSaver(); }, SAVER_IDLE_MS);
  armDpms(); }
// Antippen zum Aufwecken: NICHT auf pointerdown schon ausblenden (opacity:0 +
// pointer-events:none), sonst hat der Browser beim spaeter folgenden 'click'
// (selbe Beruehrung) schon "durch" den Screensaver hindurch auf die Kachel
// darunter gezielt - genau das Problem, dass ein Tippen auf den Screensaver
// gleich als Tipp auf die erste Kachel durchschlaegt. Der Screensaver bleibt
// bis zum eigentlichen 'click' voll da und faengt ihn ab; erst DANACH wird er
// ausgeblendet. nightWake() (Nachtmodus-Aufhellen) darf weiter sofort auf
// pointerdown reagieren, das aendert an der Interaktivitaet nichts.
el('saver').addEventListener('pointerdown', e=>{ nightWake(); });
el('saver').addEventListener('click', e=>{ e.preventDefault(); e.stopPropagation();
  // Eigene Belegung: Kacheln bedienen sich selbst; geschlossen wird
  // per X/Wischen - oder, wenn nichts davon gewaehlt ist, per Tipp auf eine
  // freie Stelle (Uhr, Wetter, Kalender, Hintergrund).
  if(saverLayoutOn()){
    if((saverCfg.exit||[]).length) return;
    if(e.target.closest('.tile,.svw-player,.qsw')) return;
  }
  hideSaver(); resetIdle(); });
['pointerdown','keydown','wheel'].forEach(ev=>document.addEventListener(ev, ()=>{ nightWake(); if(!saverOn()) resetIdle(); }, {passive:true}));
// ---- Nachtmodus: Panel abdunkeln ----
// Tag/Nacht meldet der Server ({t:"night"}), Staerke und Aufhelldauer kommen je
// Panel im theme. Gedimmt wird ueber eine schwarze Auflage statt per CSS-Filter:
// ein Filter auf dem Seitenrumpf zerschiesst die Positionierung von
// position:fixed-Elementen, und die Auflage wirkt wie heruntergeregelte
// Hintergrundbeleuchtung (Weiss wird grau, nicht nur dunkler).
const NIGHT = { on:false, dim:0, wake:20 };
// Handy (Typ "phone" aus der Geraeteliste; unbekanntes Geraet: Handy-UA, nie TbViewer): regelt Helligkeit selbst ->
// nachts kein Abdunkeln, kein Leerlauf-Aus, Nacht-Kamera laeuft normal (Browser hat keinen Annaeherungssensor).
let DEV_MODEL='';
// Geraete-Einstellungen vom Server (wirksam: Geraet > Typ > Panel > Global). chg = Schluessel, die am Geraet geaendert sind.
// Unbekanntes Geraet mit Handy-UA: Handy-Vorgaben (Klingel/Wecker/Hinweis aus, Alarm an), solange nicht geaendert.
const PREFS={ sound:{ring:true,alarm:true,wake:true,notify:false,touch:false}, chg:[], caps:{} };
// Effekte des Geraets (Server: prefs motion/contrast/sceneLight/iconAnim; Werte gross rendert der Server)
function applyFx(f){ const de=document.documentElement;
  de.style.setProperty('--anim-scale', f.motion==='off' ? 0 : 1);   // off = keine, mid = nur Ueberblendungen, full = alles
  de.dataset.motion = f.motion||'full';
  de.classList.toggle('ianim', f.iconAnim!==false);                // Animierte Symbole
  de.dataset.contrast = f.contrast ? '1' : '0';                     // Mehr Kontrast: Schatten an Kacheln/Knoepfen
  SCENE_LIGHT = !!f.sceneLight; }                                    // Lichtszenen: Piktogramm zeigt Lichtfarbe + Helligkeit
function applyPrefs(p){ if(p && typeof p==='object'){ Object.assign(PREFS.sound,p.sound||{}); PREFS.chg=p.chg||[]; PREFS.caps=p.caps||{};
  if(lpHost.type==='tbview'){ try{ lpHost.api.setTouchSound(PREFS.sound.touch===true); }catch(e){} } } }   // Tipp-Ton: Android-Klickton der App
function sndOn(k){
  if(!DEV_MODEL && !PREFS.chg.includes('sound.'+k) && phoneDev()) return k==='alarm';
  return PREFS.sound[k]!==false;
}
function notifyBeep(){   // kurzer Hinweiston (nur wenn Audio schon freigeschaltet ist)
  try{ const a=_actxGet(); if(!a||a.state!=='running') return;
    const t=a.currentTime,o=a.createOscillator(),g=a.createGain(); o.type='sine'; o.frequency.value=660;
    g.gain.setValueAtTime(0.0001,t); g.gain.exponentialRampToValueAtTime(0.25,t+0.02); g.gain.exponentialRampToValueAtTime(0.0001,t+0.3);
    o.connect(g); g.connect(a.destination); o.start(t); o.stop(t+0.35); }catch(e){}
}
function phoneDev(){ return DEV_MODEL ? DEV_MODEL==='phone'
  : (lpHost.type!=='tbview' && /iPhone|iPod|Android.+Mobile/i.test(navigator.userAgent)); }
const PRES = { last:-1, t:0, mute:0, h:[], raw:false }, PRES_MIN_STEP=1, PRES_GAP_MS=2000, PRES_MUTE_MS=4000, PRES_MUTE_DIM_MS=20000;   // Praesenzerkennung: Lichtaenderung (Stufen 0..16), Entprellung
let _dpmsIdle=false;   // TbViewer: Leerlauf am Tag erreicht (Dashboard statt aus), s. armDpms
let nightEl=null, nightWakeTimer=null;
function nightLayer(){
  if(!nightEl){
    nightEl=document.createElement('div'); nightEl.id='nightdim';
    nightEl.style.cssText='position:fixed;inset:0;background:#000;opacity:0;'+
      'pointer-events:none;z-index:var(--z-night,100000);transition:opacity .8s ease';
    document.body.appendChild(nightEl);
  }
  return nightEl;
}
// Nachts dunkelt jedes Geraet nach "Abdunkeln um" ab (TbViewer schaltet nie ganz aus). Aufgehoben, solange
// kurz nach Praesenz (Annaeherung/Lichtaenderung) bzw. Beruehrung (awake, nightWake).
// Tagsueber regelt auf dem Shelly die Auto-Helligkeit (App) nach dem Lichtsensor.
let _lastDim=-1;
function presMute(ms){ try{ PRES.mute=Math.max(PRES.mute, Date.now()+(ms||PRES_MUTE_MS)); }catch(e){} }   // eigene Aenderung am Display (Helligkeit, Kamerabild, Schoner) nicht als Praesenz werten (auch frueh im Start, vor PRES)
function applyNight(awake){   // nie abdunkeln, solange das Alarmbild steht
  const dim=(NIGHT.on && NIGHT.dim>0 && !awake && !phoneDev() && !el('secAl')) ? Math.min(90,NIGHT.dim) : 0;
  // TbView: echte Fensterhelligkeit (Schwarz bleibt schwarz); lehnt die App ab, dunkelt das Overlay
  let real=false;
  if(lpHost.type==='tbview'){ if(dim!==_lastDim){ _lastDim=dim; presMute(dim>0?PRES_MUTE_DIM_MS:0); }   // eigene Helligkeitsaenderung nicht als Praesenz werten
    try{ real=!!lpHost.api.setDisplayBrightness(100-dim); }catch(e){} }
  nightLayer().style.opacity = real ? 0 : dim/100;
}
function setNight(on){ NIGHT.on=!!on; clearTimeout(nightWakeTimer); if(NIGHT.on) bootDone();
  PRES.last=lpHost.lightLevel;
  applyNight(false); camNightUpdate(); }   // Nacht nur ueber den Betriebsmodus (Config)
function nightWake(){          // Beruehrung -> kurz voll aufhellen, dann zurueck
  if(!NIGHT.on || NIGHT.dim<=0 || NIGHT.wake<=0) return;
  clearTimeout(nightWakeTimer);
  applyNight(true);
  nightWakeTimer=setTimeout(()=>applyNight(false), NIGHT.wake*1000);
}
// ---- Display ohne Agent: Kiosk-App-Anbindung (Android) ----
// Auf einem Linux-Panel schaltet der Agent das Display (Server meldet agent:true,
// die Seite haelt sich dann raus). Ohne Agent uebernimmt die Seite: nach dpmsOff
// Sekunden Inaktivitaet Display aus ueber die JS-Schnittstelle der Kiosk-App,
// bei Klingel / Wecker / Notify / Goto wieder an. Erkannt wird Fully Kiosk
// Browser (window.fully; dort "Enable JavaScript Interface" einschalten).
// Neu laden gegen Einfrieren erledigt die Seite ohne Agent selbst (s. neuladenFaellig).
const DISP = { dpmsOff: 0, reloadHours: 0, reloadAt: null, agent: false, wake: false };
let dpmsTimer=null;
function kiosk(){ return lpHost.api; }
// Sensoren der Kiosk-App (nur TbView): Annaeherung und Helligkeit aus dem Lichtsensor.
const SENS={ prox:'wake', nightCam:true, auto:true };
function applySensors(s){
  SENS.prox=(s.prox==='off')?'off':'wake'; SENS.nightCam=s.nightCam!==false; SENS.auto=s.auto!==false;   // prox 'open' (alt) = 'wake'
  if(lpHost.type==='tbview'){ try{ const i=JSON.parse(lpHost.api.getDeviceInfo()); lpHost.prox=!!i.prox; lpHost.light=!!i.light; lpHost.lux=!!i.lux; lpHost.shelly=i.shelly===true||/\b(jenna|blake|maverick|cally|dayna|stargate)\b|shelly|sawd/i.test(String(i.model||''));
    }catch(e){} }
  applyNight(false);   // Helligkeit: Sensor ersetzt ggf. das naechtliche Abdunkeln
  if(typeof camNightUpdate==='function') camNightUpdate();
  if(lpHost.type!=='tbview') return;
  try{ lpHost.api.setProximityWake(SENS.prox!=='off'); }catch(e){}
  try{ lpHost.api.setAutoBrightness(s.auto!==false && !!lpHost.light, +s.min||10, +s.max||100); }catch(e){}
  try{ lpHost.api.setFixedBrightness((s.auto===false && +s.fix>0) ? Math.min(100,+s.fix) : 0); }catch(e){}   // Fest: feste Helligkeit (%), nachts gilt der Nachtwert direkt
}
// Praesenzerkennung: Annaeherung "nah" ODER "Licht an" (Anstieg >= 2 Stufen, max. 1 Ereignis je PRES_GAP_MS)
// = Praesenz. Weckt wie eine Beruehrung (nachts hell + Kamera live, dann Nachlauf). Aus bei SENS.prox==='off'.
// Licht zaehlt nur nachts (tagsueber wechselt es durch Wolken/Auto-Helligkeit); Tag/Nacht kommt nie aus dem Lichtsensor.
function presence(src){
  if(SENS.prox==='off') return;
  nightWake();   // Dashboard bleibt Startpunkt: Praesenz schliesst es nie (nur Wischen/Tippen)
  if(src==='light') camNightOpen(false, true);   // jemand war da: oeffnen mit Nachlauf (nicht den letzten prox-Zustand uebernehmen)
}
lpHost.on('proxraw', v=>{ lpHost.proxRaw=v; });   // TbViewer >= 5.15: Rohwert kommt direkt vor 'prox'
const PROX_LOG={t:0,skip:0};
lpHost.on('prox', near=>{ lpHost.prox=true; lpHost.near=!!near;
  const now=Date.now();   // Diagnose: hoechstens 1 Zeile je 5 s, Rest gezaehlt
  if(now-PROX_LOG.t>=5000){ clog('Annäherung '+(near?'nah':'fern')+(lpHost.proxRaw!=null?' (roh '+lpHost.proxRaw+')':'')+(PROX_LOG.skip?' (+'+PROX_LOG.skip+' weitere)':'')); PROX_LOG.t=now; PROX_LOG.skip=0; }
  else PROX_LOG.skip++;
  if(near) presence('prox');
  if(SENS.prox!=='off') camNightOpen(near); });   // "Nichts tun": Annaeherung oeffnet die Nacht-Kamera nicht
// Praesenz aus Licht (nur Licht an, Stufen 0..16): TbViewer >= 5.16 liefert 'lightraw' (jede Stufe, gedrosselt); aeltere nur 'light' (mit Hysterese).
// Verlauf PRES.h = [Zeit, Stufe] (ca. 12 s, dazu der letzte stabile Wert davor). Praesenz nur bei "Licht an": Rampe aufwaerts um >= 2 Stufen innerhalb 3 s
// (mit laufendem Kamerabild >= 3, das flackert selbst). Licht aus, Abdunkeln und Abschatten (fallende Stufen) zaehlen nie. Langsame Drift (z. B. Daemmerung, +1 Stufe je 30 s)
// erreicht die Rampe nie. Waehrend der Stummzeit wird der Verlauf verworfen.
function camLive(){ try{ return !!(typeof camImgs!=='undefined' && [...camImgs].some(i=>i.getAttribute('src'))); }catch(e){ return false; } }
function lightPres(lv, src){
  const now=Date.now();
  if(lpHost.lux || lpHost.type!=='tbview' || lv<0) return;
  if(now<PRES.mute){ PRES.h=[[now,lv]]; return; }
  let h=PRES.h||[]; while(h.length>1 && now-h[1][0]>12000) h.shift(); PRES.h=h;   // ein Eintrag vor dem Fenster bleibt (stabiler Bezug)
  if(h.length && h[h.length-1][1]===lv) return;
  let why='';
  const ramp=camLive()?3:2;
  if(h.some((e,i)=>(i+1<h.length?h[i+1][0]:now)>=now-3000 && lv-e[1]>=ramp)) why='Licht an';
  h.push([now,lv]);
  if(!why || !NIGHT.on || now-PRES.t<PRES_GAP_MS) return;
  PRES.t=now; clog('Lichtaenderung '+(h.length>1?h[h.length-2][1]:lv)+' -> '+lv+' ('+why+') – Praesenz'); presence('light');
}
lpHost.on('lightraw', v=>{ PRES.raw=true; lightPres((+v>=0)?+v:-1, 'raw'); });
lpHost.on('lightref', v=>{ PRES.h=[[Date.now(),(+v>=0)?+v:-1]]; });   // TbViewer: Display wurde gerade heller/dunkler gestellt -> Sensorwert nur als Bezug, keine Praesenz
lpHost.on('light', v=>{ const lv=(+v>=0)?+v:-1; lpHost.lightLevel=lv; lpHost.light=lv>=0||lpHost.light; PRES.last=lv;
  if(!PRES.raw) lightPres(lv, 'light'); });   // Rueckfall fuer aeltere TbViewer
lpHost.on('lux', ()=>{ const now=Date.now();
  if(!NIGHT.on || lpHost.type!=='tbview' || now<PRES.mute || now-PRES.t<PRES_GAP_MS) return;
  PRES.t=now; clog('Lichtaenderung (Lux) – Praesenz'); presence('light'); });
// Annaeherung/App-Wecken: Leerlauf neu starten, naechster Tipp wird nicht verschluckt
lpHost.on('screen', on=>{ camsDark(!on); if(on){ _screenWasOff=false; resetIdle(); } });
// Tipp bei sichtbarem Display: Nacht-Kamera live (wie Beruehrung)
document.addEventListener('pointerdown', ()=>{ if(lpHost.type==='tbview') camNightOpen(false,true); }, true);
function screenOff(){ const f=kiosk(); if(!f) return; _screenWasOff=true; camsDark(true); try{ f.turnScreenOff(); }catch(e){} }
function screenOn(){ camsDark(false); const f=kiosk(); if(!f) return; _screenWasOff=false;
  try{ if(typeof f.isScreenOn!=='function' || !f.isScreenOn()) f.turnScreenOn(); }catch(e){} }
// Wach-Sperre (Screen Wake Lock) fuer Tablets/iPad ohne Kiosk-App: das Geraet
// geht sonst nach der System-Sperrzeit schlafen. Gehalten, solange das Panel
// genutzt wird; nach der Leerlaufzeit (dpmsOff) losgelassen, damit das System
// den Schirm abschalten darf. Ohne Leerlaufzeit bleibt der Schirm an.
let _wake=null;
function wakeOn(){
  if(!DISP.wake || kiosk() || _wake || !navigator.wakeLock || document.visibilityState!=='visible') return;
  navigator.wakeLock.request('screen').then(l=>{ _wake=l; l.addEventListener('release',()=>{ if(_wake===l) _wake=null; }); }).catch(()=>{});
}
function wakeOff(){ const l=_wake; _wake=null; if(l) l.release().catch(()=>{}); }
document.addEventListener('visibilitychange',()=>{ if(document.visibilityState==='visible') armDpms(); });
// TbViewer schaltet bei Leerlauf nie aus (Tag und Nacht): nach der Leerlaufzeit steht das Dashboard,
// nachts gedimmt (applyNight). Ausschalten nur auf ausdruecklichen Befehl (Server/Loxone).
function dpmsDayOnly(){ return lpHost.type==='tbview'; }
function armDpms(){ clearTimeout(dpmsTimer); _dpmsIdle=false;
  wakeOn(); camsDark(false);
  if(DISP.agent || !(DISP.dpmsOff>0) || phoneDev()) return;
  // Mit Kiosk-JS (Fully) direkt abschalten; sonst dem Server Leerlauf melden,
  // der schaltet ueber den Display-Treiber des Geraets (Fully REST / WallPanel).
  // Kamera nur anhalten, wenn das Display wirklich ausgeht (Kiosk-App, screenOff).
  // Ein normaler Browser (Laptop, Tablet ohne Fully) bleibt sichtbar - dort haelt
  // nur ein tatsaechlich verborgener Tab die Kamera an (document.hidden).
  dpmsTimer=setTimeout(()=>{ if(_weckt.size||el('secAl')){ armDpms(); return; } wakeOff();
    if(dpmsDayOnly()){ _dpmsIdle=true; if(!saverOn()){ goTab(tabsCfg[0]||'favoriten'); showSaver(); } return; }   // TbViewer: Dashboard statt aus
    if(kiosk()) screenOff(); else send({t:'idle'}); }, DISP.dpmsOff*1000); }
function applyDisplayCfg(msg){
  DISP.dpmsOff = (typeof msg.dpmsOff==='number' && msg.dpmsOff>0) ? msg.dpmsOff : 0;
  // Neu laden: null = nicht eingestellt (nachts um reloadAt Uhr), sonst Stunden, 0 = aus
  DISP.reloadHours = (typeof msg.reloadHours==='number') ? Math.max(0, msg.reloadHours) : null;
  DISP.reloadAt = (typeof msg.reloadAt==='number') ? msg.reloadAt : null;
  DISP.agent = !!msg.agent;
  DISP.wake = !!msg.wake;
  armDpms();
}
// Neu laden gegen Einfrieren, nur ohne Agent (der startet den Browser selbst
// neu). reloadHours nicht eingestellt: einmal je Nacht, sobald es nach dem
// Laden der Seite reloadAt Uhr geworden ist; eine Zahl: so viele Stunden nach
// dem Laden; 0: nie. Geladen wird nur, waehrend das Dashboard (Uhr-Seite)
// steht, nie unter den Fingern; ein dunkles Display bleibt dunkel (aus LoxPanel #82).
const SEITE_GELADEN = Date.now();
function neuladenFaellig(jetzt){
  if(DISP.agent) return false;
  if(DISP.reloadHours===null){
    if(DISP.reloadAt===null) return false;
    const nacht=new Date(SEITE_GELADEN); nacht.setHours(DISP.reloadAt,0,0,0);
    if(nacht.getTime()<=SEITE_GELADEN) nacht.setDate(nacht.getDate()+1);
    return jetzt>=nacht.getTime();
  }
  return DISP.reloadHours>0 && jetzt-SEITE_GELADEN >= DISP.reloadHours*3600*1000;
}
setInterval(()=>{ if(saverOn() && neuladenFaellig(Date.now())) location.reload(); }, 60*1000);
// Server-Ereignis, das Aufmerksamkeit braucht: Display an, Uhr weg, Timer neu.
function wake(){ screenOn(); nightWake(); hideSaver(); resetIdle(); camNightOpen(false, true); }
tickClock();    // startet auch den Minutentakt
// Nach Standby/Hintergrund laufen Timer verspaetet: beim Sichtbarwerden sofort nachziehen
document.addEventListener('visibilitychange',()=>{ if(!document.hidden) tickClock(); });
showSaver();     // Startseite = Uhr
resetIdle();

connect();
