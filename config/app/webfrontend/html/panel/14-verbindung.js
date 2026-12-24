// ---- Skalierung je Geraet ("scale" vom Server: off | auto | Faktor) ----
// Die Panel-Seite rechnet mit festen 240er Kacheln (2 Panels = 960x480). Auf einem
// 7"-Tablet oder iPad mini stand der Kasten bisher mit Rand; "auto" zoomt ihn
// gleichmaessig, bis er an Breite oder Hoehe anstoesst (Schrift/Icons wachsen
// mit). Ein Faktor gilt fest, aber nie groesser als der Schirm hergibt.
// Handy-Modus und "Bildschirm fuellen" fuellen schon selbst -> dort 1.
let uiScaleCfg='off', uiScaleEff=0;
function scaleCfg(v){ return (v==='auto' || (typeof v==='number' && v>0)) ? v : 'off'; }
// Der Kasten behaelt dabei sein Seitenverhaeltnis (quadratische Kacheln); was
// auf iPad (3:2) oder 16:10-Tablets uebrig bleibt, fuellt der Hintergrund.
// Desktop-Safari auf iPad meldet sich als Mac; Touch trennt ihn vom Mac.
// Schmale Split-View-Fenster nutzen weiterhin das vorhandene Handy-Layout.
function adaptiveTablet(){ return !isPhone() && (DEV_MODEL==='ipad' || /iPad/.test(navigator.userAgent)
  || (/Mac/.test(navigator.platform) && navigator.maxTouchPoints>1)); }
function applyScale(){
  const s=document.querySelector('.screen'); if(!s) return;
  s.style.width=''; s.style.height=''; s.style.maxWidth=''; s.style.maxHeight='';
  document.documentElement.classList.remove('sqfit','sqbig','sqst');   // natuerliche Groesse messen
  const adaptive=adaptiveTablet(), root=document.documentElement, st=el('svSt'), bar=el('svBar');
  root.classList.toggle('adaptive', adaptive);
  root.classList.toggle('adaptive-st', adaptive && !!st?.children.length);
  if(adaptive){
    uiScaleEff=1; s.style.setProperty('--ui-scale','1'); root.classList.remove('scaled');
    if(st && st.parentNode!==s) s.appendChild(st);
    return;
  }
  // Nach schmaler Split View oder Wechsel des Geraetetyps wieder normale Statusleiste.
  if(st && bar && st.parentNode===s) bar.insertBefore(st,bar.firstChild);
  const w=s.offsetWidth, h=s.offsetHeight;          // Layout-Groesse, vom transform unberuehrt
  const passt=(w&&h) ? Math.min(innerWidth/w, innerHeight/h) : 1;
  let k=1;
  if(!isPhone()){
    if(uiScaleCfg==='auto') k=Math.max(1,passt);    // nur vergroessern
    else if(typeof uiScaleCfg==='number') k=Math.min(uiScaleCfg,passt);
  }
  k=Math.round(k*1000)/1000;
  // Bleibt in der Hoehe Platz (Breite begrenzt den Zoom, iPad 3:2, Tablet
  // 16:10): Ebene 0 (Hintergrund, Tab-Leiste, Statusleiste) fuellt den ganzen
  // Schirm - keine Balken. Kachelflaeche, Panes und Dashboard-Raster bleiben
  // quadratisch (Pane so hoch wie breit) und stehen mittig im freien Platz.
  let fill=false;
  if(k>1){
    const g=el('grid'), panes=(s.classList.contains('split')||w>=900)?2:1;
    const chrome=g?Math.max(0,h-g.clientHeight):0, frei=Math.floor(innerHeight/k);
    if(frei>h+4){
      s.style.maxHeight='none'; s.style.height=frei+'px';
      // Vom Platz ueber den quadratischen Kacheln: etwas Abstand oben (iPad-
      // Statuszeile) und eine groessere Tab-/Statusleiste (+8 px, Symbole 30/24 px)
      const sqw=Math.round(w/panes), spare=Math.max(0, frei-chrome-sqw);
      const top=Math.round(Math.min(16, spare*0.3)), boost=(spare-top>=20)?20:0;
      s.style.setProperty('--sqtop', top+'px');
      const stH=(el('svSt')&&el('svSt').children.length)?60:0;   // Status-Zeile unten
      document.documentElement.classList.toggle('sqst', !!stH);
      document.documentElement.classList.toggle('sqbig', !!boost);
      // Vertikaler Rhythmus: Rand E oben/unten gleich, Abstand G zwischen den
      // Bereichen (Tab-Leiste | Kacheln | Status-Zeile) im goldenen Schnitt
      // G = E * 1,618 - zusammengehoerige Teile enger, Rand ruhiger.
      const PHI=1.618, T=boost?72:52;
      const sq=Math.min(sqw, frei-top-T-stH-24);                  // Kachelflaeche (quadratisch)
      const L=Math.max(0, frei-top-T-sq-stH);                        // was bleibt
      const E=Math.max(6, Math.round(stH ? L/(2+2*PHI) : L/(2+PHI))), G=Math.max(8, Math.round(E*PHI));
      s.style.setProperty('--sq-h', sq+'px');
      s.style.setProperty('--sq-sv', Math.min(sq, Math.round((w-24)/panes))+'px');
      s.style.setProperty('--sq-e', E+'px'); s.style.setProperty('--sq-g', G+'px'); s.style.setProperty('--sq-t', T+'px');
      fill=true;
    }
  }
  document.documentElement.classList.toggle('sqfit', fill);
  // Status-Symbole: auf Tablets an den unteren Rand (eigene Zeile im Dashboard),
  // sonst zurueck in die obere Leiste vor das ✕
  { const st=el('svSt'), bar=el('svBar');
    if(st&&bar){ if(fill&&st.parentNode!==s) s.appendChild(st);
      else if(!fill&&st.parentNode!==bar) bar.insertBefore(st, bar.firstChild); } }
  if(k!==uiScaleEff){
    uiScaleEff=k;
    s.style.setProperty('--ui-scale', String(k));
    document.documentElement.classList.toggle('scaled', k!==1);
  }
}
window.addEventListener('resize',()=>{
  applyScale();
  clearTimeout(window._fbT); window._fbT=setTimeout(()=>fitBigVals(),120);
  document.querySelectorAll('.epane').forEach(eOvFit);   // Punkte-Overlay an neue Groesse
  clearTimeout(window._efT); window._efT=setTimeout(()=>{ const d=document.querySelector('[data-eflow]'); if(d&&d._ed) paintEnergy(d,d._ed,true); },250);   // Energie-Radial an neue Groesse
  if(el('grid').classList.contains('scheme')&&schemeFit) schemeFit();
  // Screensaver-Spaltigkeit nachziehen, wenn das Fenster (Kiosk-Start, Rotation,
  // Auto-Reload) erst spaet die echte Groesse meldet -> kein Haengenbleiben in 2-spaltig.
  if(saverOn()){ applySaverSplit(); renderFront(); }
  // Kachel-Grid nur neu rendern, wenn die Quer/Hoch-Entscheidung tatsaechlich
  // kippt (kein Neuzeichnen bei jedem Pixel) -> 4"-Panel bleibt 2x2 statt in der
  // Startmessung 4x2 haengenzubleiben.
  const _ph=document.documentElement.classList.contains('phone');
  const phoneChanged=applyPhone()!==_ph;
  if(view?.blocks){
    // Nur Geometrie: kein innerHTML-Neuaufbau, keine verlorenen Eingaben/Streams.
    if(phoneChanged) renderTabs();
    el('grid').classList.toggle('wide',el('grid').clientWidth>700);
    paintCharts(el('grid'),view.blocks);
  } else if(view && view.layout!=='scheme' && (phoneChanged || el('grid').classList.contains('ipfit') ||
     (window.innerWidth > window.innerHeight) !== _lastWide)) render();
  if(phoneChanged) renderSaverGrid();
  updateScrollInd(); listenPflege();
  // Grosse Werte an die neue Breite anpassen (Kiosk meldet die echte Groesse oft spaet)
  if(el('grid').classList.contains('panel')) fitBig(el('grid'));
  panelEinpassen();
});

// Eigene Scroll-Anzeige (siehe CSS-Kommentar bei .scrollind): Hoehe/Position
// des Balkens folgen scrollTop/scrollHeight, eingeblendet nur bei
// tatsaechlichem Overflow. Ein 1px-Toleranzwert gegen Rundungsjitter, der
// sonst bei exakt passender Kachelzahl minimal flackern liesse.
// Lange Kachel-Listen in Detailansichten (z.B. Zentral mit 20 Lichtern):
// unten weich ausblenden, solange noch etwas folgt - statt hart angeschnittener Reihe
// Grosser Zustand: Zahl/Wort gross; Auswahlbausteine (line) einzeilig "An · Szene"
function bigCls(b){ return 'pbig'+bigTone(b.tone)+(b.small?' sm':'')+(b.line?' lst':''); }
function bigInner(b){ return b.line ? '<b>'+esc(b.text||'')+'</b>'+(b.extra?'<span class="lx"> · '+esc(b.extra)+'</span>':'') : fmtBig(b.text); }
// Auswahlliste: die gewaehlte Zeile in den sichtbaren Bereich holen (Reihenfolge bleibt wie in Loxone), beim
// Oeffnen und wenn die Wahl wechselt. Sonst bleibt die Liste, wo der Nutzer sie hingescrollt hat.
function sceneAutoScroll(){
  el('grid').querySelectorAll('.scenes').forEach(sc=>{
    const on=sc.querySelector('.z-wahl.on'); if(!on||sc._asId===on.dataset.s) return; sc._asId=on.dataset.s;
    const t=on.offsetTop-sc.offsetTop, h=sc.clientHeight;
    if(t<sc.scrollTop||t+on.offsetHeight>sc.scrollTop+h) sc.scrollTop=Math.max(0,t-(h-on.offsetHeight)/2); });
}
// Alle Listen: weiche Blende oben/unten nur, solange dort etwas folgt; gekuerzte Namen -> eine Spalte, wenn das ohne Scrollen passt
function listenPflege(){
  el('grid').querySelectorAll('.liste').forEach(l=>{ const h=l.clientHeight; l.style.setProperty('--bl', h<76?'0px':h<140?'12px':'32px');   // niedrige Liste: kleinere Blende, damit ganze Zeilen lesbar bleiben
    if(!l.classList.contains('l-log')){ const n=[...l.querySelectorAll('.stx b,.mt b,.ssub,.mt>span')], k=l.clientWidth+'x'+l.clientHeight+n.map(b=>b.textContent).join('|');
      if(l._ln!==k){ l._ln=k; l.classList.remove('l-lang'); if(n.some(b=>b.scrollWidth>b.clientWidth+1)){ l.classList.add('l-lang'); if(l.scrollHeight>l.clientHeight+1) l.classList.remove('l-lang'); } } }
    const upd=()=>{ const mehr=l.scrollHeight-l.clientHeight-l.scrollTop>4, u=l.scrollTop+l.clientHeight+l.offsetTop;
      l.classList.toggle('more', mehr); l.classList.toggle('oben', l.scrollTop>4);
      // Endet die Liste genau zwischen zwei Zeilen (hoechstens 4 px Rand fehlen), sieht sie vollstaendig aus -> Winkel unten; sonst Blende
      l.classList.toggle('knapp', mehr&&!l.classList.contains('karte')&&![...l.querySelectorAll('.lz')].some(z=>z.offsetTop<u-14&&z.offsetTop+z.offsetHeight>u+4)); };
    upd(); if(!l._fadeB){ l._fadeB=true; l.addEventListener('scroll',upd,{passive:true}); } });
}
// Detailseite auf Panel/Tablet, die nur knapp nicht passt (Schrift-/Rundungsunterschiede am Geraet,
// z. B. Raumregelung auf dem X2i): nicht scrollen, untere Abstaende etwas enger. Einmal je Seite
// entscheiden, nicht bei jedem Live-Update (sonst springt der Abstand hin und her).
const PFIT_MAX=24;
function panelFit(g){
  const k=g.classList.contains('panel')&&!isPhone()&&view&&view.route?key(view.route)+'@'+innerWidth+'x'+innerHeight:'';   // Drehen/Groesse: neu entscheiden
  if(g._pfitKey===k) return; g._pfitKey=k; g.classList.remove('pfit'); if(!k) return;
  const d=g.scrollHeight-g.clientHeight; if(d>1&&d<=PFIT_MAX){ g.classList.add('pfit'); g.scrollTop=0; } }
function updateScrollInd(){
  const g=el('grid'), ind=el('scrollInd'); if(!g||!ind) return;
  panelFit(g);
  const over = g.classList.contains('pfit') ? 0 : g.scrollHeight - g.clientHeight;
  if(over<=1){ ind.classList.remove('show','dots'); g.classList.remove('hasdots'); return; }
  ind.classList.add('show');
  // Seitenpunkte statt Scrollbalken (0.19.98): geblaettert = eine Seite je Bildschirmhoehe,
  // sonst so viele Punkte wie Bildschirmhoehen, der Punkt folgt der Scrollposition.
  { const paged=g.classList.contains('paged'), an=g.classList.contains('ipfit')?g.querySelectorAll(':scope>.cpage,:scope>.tile.snap'):[];
    const ch=Math.max(1, an.length>1 ? an[1].offsetTop-an[0].offsetTop : g.clientHeight);
    const n=paged ? (g.querySelectorAll(':scope>.cpage').length||g.querySelectorAll(':scope>.tile.snap').length||1) : Math.max(2,Math.ceil(g.scrollHeight/ch-0.05));
    const cur=g.scrollTop>=over-2 ? n-1 : Math.min(n-1, paged ? Math.round(g.scrollTop/ch) : Math.round(g.scrollTop/over*(n-1)));
    if(ind._n!==n){ ind._n=n; ind.innerHTML='<div class="thumb"></div>'+Array.from({length:n},()=>'<i></i>').join(''); }
    ind.classList.add('dots'); g.classList.add('hasdots');
    ind.querySelectorAll('i').forEach((d,i)=>d.classList.toggle('on',i===cur)); return; }
  const thumb=ind.querySelector('.thumb');
  const h=Math.max(24, g.clientHeight * g.clientHeight / g.scrollHeight);
  const top=(g.clientHeight-h) * (g.scrollTop/over);
  // Hoehe nur bei Aenderung (Layout), Position per transform (kein Layout je Bild)
  const hs=Math.round(h)+'px'; if(thumb.style.height!==hs) thumb.style.height=hs;
  thumb.style.transform='translateY('+Math.round(top)+'px)';
}
// Beim Scrollen hoechstens einmal pro Bild nachziehen
function takeScroll(route){ const k=key(route), r=_scrollRestore===k; _scrollRestore=null; return r&&_scrollMem[k]||0; }
let _sindRaf=0;
function onGridScroll(){ if(_sindRaf) return; _sindRaf=requestAnimationFrame(()=>{ _sindRaf=0; updateScrollInd(); }); }

// Wisch nach rechts = zurueck (vertikales Scrollen bleibt unberuehrt)
let sx=null, sy=null;
const g=el('grid');
g.addEventListener('scroll', onGridScroll, {passive:true});
g.addEventListener('touchstart',e=>{sx=e.touches[0].clientX;sy=e.touches[0].clientY;},{passive:true});
g.addEventListener('touchend',e=>{
  if(sx==null)return; const dx=e.changedTouches[0].clientX-sx, dy=e.changedTouches[0].clientY-sy; sx=null;
  if(g.classList.contains('scheme')) return;   // im Schema pant der Finger, kein "zurueck"
  if(dx>60 && Math.abs(dy)<45) back();
});

// Bruecken-Token (TbViewer): die App haengt ?tbtok=... an die Panel-URL. Hier einlesen, in sessionStorage
// merken (Panel-Wechsel/Neuladen ohne Query) und aus der sichtbaren URL entfernen. Fremde iframes
// (Web-Kacheln) kennen es nicht -> ihre Aufrufe der Bruecke bleiben wirkungslos.
const TB_TOK=(function(){
  let t='';
  try{ const q=new URLSearchParams(location.search); t=q.get('tbtok')||'';
    if(t){ try{ sessionStorage.setItem('tbtok',t); }catch(e){}
      q.delete('tbtok'); const qs=q.toString();
      try{ history.replaceState(history.state,'',location.pathname+(qs?'?'+qs:'')+location.hash); }catch(e){} } }catch(e){}
  if(!t){ try{ t=sessionStorage.getItem('tbtok')||''; }catch(e){} }
  return t;
})();
// Wrapper um window.TbView: jede Methode bekommt das Token als ersten Parameter. Fully kennt kein Token (nicht gewrappt).
function tbWrap(t){
  if(!t) return null;
  if(!TB_TOK){   // kein Token: TbViewer bis 5.3 (Bruecke direkt); ab 5.4 ohne Token -> Bruecke nicht nutzbar
    const m=/TbView\/(\d+)\.(\d+)/.exec(navigator.userAgent||'');
    return (m && (+m[1]>5 || (+m[1]===5 && +m[2]>=4))) ? null : t; }
  const names=['turnScreenOn','turnScreenOff','isScreenOn','getDeviceId','setDisplayOff','setSaver','setDisplayBrightness',
    'setAutoBrightness','setFixedBrightness','setTouchSound','setProximityWake','getProximity','getLightLevel','getDeviceInfo','reload'];
  const w={};
  names.forEach(n=>{ w[n]=function(){ return t[n].apply(t,[TB_TOK].concat([].slice.call(arguments))); }; });
  return w;
}
const TB_API=tbWrap(window.TbView);

let booted=false;
// Erststart-Marke (#boot) einmalig entfernen: erste Ansicht, Nacht oder Timeout. Der Start-Screensaver
// (Uhr, z 30) liegt darueber; sie zeigt sich nur beim Laden und wenn er vor den ersten Daten weggetippt wird.
function bootDone(){ const b=document.getElementById('boot'); if(b) b.remove(); }
setTimeout(bootDone, 20000);
// Geraete-Bruecke: TbView (eigene App) -> Fully (Fallback) -> Browser. TbView hat die
// Fully-Namen (turnScreenOn/Off, isScreenOn), kiosk() liefert also fuer beide dasselbe.
// Ereignisse der App kommen ueber lpHost._ev(name, wert): 'prox' (nah), 'light' (0..16), 'screen'.
const lpHost=(()=>{
  const t=TB_API, f=window.fully;
  const type=t?'tbview':((f&&typeof f.turnScreenOff==='function'&&typeof f.turnScreenOn==='function')?'fully':'browser');
  const on={};
  let lightLevel=-1;   // -1 = noch kein Lichtwert der App
  if(type==='tbview'){ try{ if(typeof t.getLightLevel==='function') lightLevel=+t.getLightLevel(); if(!(lightLevel>=0)) lightLevel=-1; }catch(e){} }
  return { type, api:type==='tbview'?t:(type==='fully'?f:null), lightLevel,
    on(ev,fn){ (on[ev]=on[ev]||[]).push(fn); },
    _ev(ev,v){ (on[ev]||[]).forEach(fn=>{ try{ fn(v); }catch(e){} }); } };
})();
window.lpHost=lpHost;   // die App ruft window.lpHost._ev (const haengt nicht an window)
lpHost.on('settings',()=>dsOpen());   // TbViewer: Knopf "Einstellungen" auf der Infoseite
const PANEL_ID = new URLSearchParams(location.search).get('panel') || '';
// Geraete-Kennung (physisches Panel). Darueber adressiert der Server dieses
// Geraet (Betriebsmodus, Display, Ansicht wechseln) und listet es unter
// Einstellungen -> Panels. Quelle: ?device=<name> in der Kiosk-URL, sonst ein
// unter Einstellungen -> Panels vergebener Name (t:'setdevice', localStorage).
let DEVICE_ID = new URLSearchParams(location.search).get('device') || '';
// Kennung aus der URL merken: spaeter ohne ?device= geoeffnet (anderes Panel,
// Lesezeichen) bleibt das Geraet dasselbe.
try{ if(DEVICE_ID) localStorage.setItem('lp_device', DEVICE_ID); else DEVICE_ID = localStorage.getItem('lp_device') || ''; }catch(e){}
// Dauerhafte Geraete-ID (Standard im Web: Browser kennen keine MAC-Adresse,
// die IP kann wechseln). Fully Kiosk liefert eine feste Geraete-ID; sonst eine
// einmal erzeugte Zufalls-ID in localStorage, gespiegelt in einem Cookie (falls
// einer von beiden geleert wird). Der Server ordnet darueber Name und Einstellungen zu.
const DEVICE_UID=(function(){
  const ok=v=>typeof v==='string'&&/^[A-Za-z0-9._:-]{6,80}$/.test(v);
  let u='';
  let tbNoId=!!TB_API;   // TbViewer da: Zufalls-UID nie dauerhaft speichern, solange keine gueltige ID kommt (auch bei Fehler)
  try{ const t=TB_API, f=window.fully, src=t||f, pre=t?'tb-':'fk-';
    if(src&&typeof src.getDeviceId==='function'){ const d=String(src.getDeviceId()||'').replace(/[^A-Za-z0-9]/g,''); if(d.length>=6) u=pre+d.slice(0,40); }
    if(u) tbNoId=false; }catch(e){}
  if(!u){ try{ u=localStorage.getItem('lp_uid')||''; }catch(e){} }
  if(!ok(u)){ const m=document.cookie.match(/(?:^|; )lp_uid=([^;]+)/); u=m?decodeURIComponent(m[1]):''; }
  if(!ok(u)){ const r=new Uint8Array(12); (window.crypto||{}).getRandomValues ? crypto.getRandomValues(r) : r.forEach((x,i)=>r[i]=Math.random()*256|0);
    u='lp-'+[...r].map(b=>b.toString(16).padStart(2,'0')).join('');
    if(tbNoId){   // nur diese Sitzung; kurz spaeter erneut nach der echten ID fragen (einmal neu laden)
      try{ if(!sessionStorage.getItem('tbid_retry')) setTimeout(()=>{ try{ const d=String(TB_API.getDeviceId()||'').replace(/[^A-Za-z0-9]/g,'');
        if(d.length>=6){ sessionStorage.setItem('tbid_retry','1'); location.reload(); } }catch(e){} }, 4000); }catch(e){}
      return u; } }
  try{ localStorage.setItem('lp_uid',u); }catch(e){}
  try{ document.cookie='lp_uid='+encodeURIComponent(u)+'; max-age=315360000; path=/; SameSite=Lax'; }catch(e){}
  return u;
})();
// Steckbrief des Geraets fuer die Auto-Erkennung (Bildschirm, Browser, OS, Hardware)
async function deviceInfo(){
  const n=navigator, sc=window.screen||{}, i={ua:n.userAgent||'', lang:n.language||'',
    tz:(Intl.DateTimeFormat().resolvedOptions().timeZone)||'', sw:sc.width||0, sh:sc.height||0, dpr:window.devicePixelRatio||1,
    vw:innerWidth, vh:innerHeight, touch:n.maxTouchPoints||0, cores:n.hardwareConcurrency||0, mem:n.deviceMemory||0,
    pwa:!!(matchMedia&&matchMedia('(display-mode: standalone)').matches)||n.standalone===true,
    orient:((sc.orientation||{}).type)||''};
  try{ const d=n.userAgentData; if(d){ i.plat=d.platform||''; i.mob=!!d.mobile;
    if(d.getHighEntropyValues){ const h=await d.getHighEntropyValues(['model','platformVersion','architecture']);
      i.model=h.model||''; i.pver=h.platformVersion||''; i.arch=h.architecture||''; } } }catch(e){}
  try{ const f=window.fully; if(f){ const g=k=>{ try{ return typeof f[k]==='function'?String(f[k]()||''):''; }catch(e){ return ''; } };
    i.fully={manuf:g('getDeviceManufacturer'), model:g('getDeviceModel'), android:g('getAndroidVersion'), ver:g('getFullyVersion'),
      mac:g('getMacAddress'), devid:g('getDeviceId'), ssid:g('getWifiSsid')}; } }catch(e){}
  try{ if(TB_API) i.tbview=JSON.parse(TB_API.getDeviceInfo()); }catch(e){}
  return i;
}
// Uhrzeit vom Server (LoxBerry/Miniserver) statt der Geraeteuhr: falsch
// gestellte Geraete (z. B. iPad ohne automatische Zeit) zeigen sonst eine
// falsche Uhr, falsches Datum und falsche Tageszeit-Farben. CLOCK_OFF =
// Abstand Server - Geraet (ms, per Ping nachgefuehrt), SRV_TZ = Zeitzone des
// Servers. nowDate() liefert ein Date, dessen getHours()/getDate()... die
// Wanduhr des Servers zeigen.
let CLOCK_OFF=0, SRV_TZ='', SRV_UTCOFF=null, _tzFmt=null, _tzChk='', CODE_BUILD='';
function setServerClock(now, sent, tz, utcoff){
  if(typeof now!=='number') return;
  const rtt=sent?Math.max(0,Date.now()-sent):0, off=now+rtt/2-Date.now();
  // kleine Schwankungen ignorieren (sonst springt die Sekunde)
  const jump=Math.abs(off-CLOCK_OFF)>1500;
  if(jump || !sent) CLOCK_OFF=off;
  const oldTz=SRV_TZ, oldUo=SRV_UTCOFF;
  if(typeof utcoff==='number') SRV_UTCOFF=utcoff;
  if(tz && tz!==SRV_TZ){ try{ _tzFmt=new Intl.DateTimeFormat('en-US',{timeZone:tz,hourCycle:'h23',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit'}); SRV_TZ=tz; }catch(e){ _tzFmt=null; } }
  // Zonen-Name passt nicht zum tatsaechlichen UTC-Abstand des Servers (z. B.
  // "Etc/UTC" aus dem Container-Image)? Dann zaehlt der Abstand, nicht der Name.
  // nur pruefen, wenn sich Zone oder Abstand geaendert haben (Pong kommt alle 10 s, die Werte fast nie)
  const chk=SRV_TZ+'|'+SRV_UTCOFF;
  if(_tzFmt && SRV_UTCOFF!==null && chk!==_tzChk){ _tzChk=chk; try{ const p=_tzFmt.formatToParts(new Date()), g=k=>+(p.find(x=>x.type===k)||{}).value;
    const off=Math.round((Date.UTC(g('year'),g('month')-1,g('day'),g('hour')%24,g('minute'))-Math.floor(Date.now()/60000)*60000)/60000);
    if(Math.abs(off-SRV_UTCOFF)>1) _tzFmt=null; }catch(e){ _tzFmt=null; } }
  // Uhr laeuft nur noch je Minute: Sprung der Serveruhr oder neue Zone/neuer Abstand sofort anzeigen
  if(jump || SRV_TZ!==oldTz || SRV_UTCOFF!==oldUo) tickClock();
}
function nowDate(){
  const t=Date.now()+CLOCK_OFF;
  if(_tzFmt){ try{ const p=_tzFmt.formatToParts(new Date(t)), g=k=>+(p.find(x=>x.type===k)||{}).value;
    return new Date(g('year'),g('month')-1,g('day'),g('hour')%24,g('minute'),g('second'),t%1000); }catch(e){} }
  if(SRV_UTCOFF!==null){ const u=new Date(t+SRV_UTCOFF*60000);   // feste Abweichung von UTC (Minuten)
    return new Date(u.getUTCFullYear(),u.getUTCMonth(),u.getUTCDate(),u.getUTCHours(),u.getUTCMinutes(),u.getUTCSeconds()); }
  return new Date(t);
}
let LANG='de-DE';
// Uhr/Datum laufen jede Sekunde: Formatierer einmal je Sprache anlegen statt bei jedem Aufruf
const _FMT={}, _FMT_OPT={t:{hour:'2-digit',minute:'2-digit'}, dl:{weekday:'long',day:'numeric',month:'long',year:'numeric'},
  ds:{weekday:'short',day:'numeric',month:'long'}};
function fmtCached(k){ const id=LANG+'|'+k; return _FMT[id]||(_FMT[id]=new Intl.DateTimeFormat(LANG,_FMT_OPT[k])); }   // Panel-Sprache (aus dem Profil, Server sendet sie im theme); steuert Datum/Uhr
// Horizontaler Feinversatz der ganzen Panel-Seite — live einstellbar ohne Redeploy:
//   ?x=-6  -> 6px nach links     ?x=8 -> nach rechts     ?x=0 -> zuruecksetzen
// Der Wert wird gemerkt (localStorage) und gilt dann auch ohne Parameter weiter.
(function(){
  const p=new URLSearchParams(location.search).get('x');
  if(p!==null) localStorage.setItem('lp_nudge_x', p);
  const v=localStorage.getItem('lp_nudge_x');
  if(v!==null && v!=='') document.documentElement.style.setProperty('--nudge-x',(parseFloat(v)||0)+'px');
})();
// Strichstaerke des Positionsrings live am echten Display einstellen (verschiedene
// Panels zeichnen duenne Linien unterschiedlich – Shelly braucht mehr fuer eine
// sichtbare Linie): ?ring=4 duenner · ?ring=8 dicker · ?ring=6 Standard. Gemerkt.
// Verbindungsueberwachung: Ping alle 10 s; kommt 25 s gar nichts (auch kein
// Pong), ist die Verbindung tot (z.B. WLAN weg ohne sauberes Schliessen) ->
// sofort neu verbinden. Ausfaelle (Server > 5 s, Miniserver laut Server)
// zeigt ein Hinweisbalken; Bedienung bleibt frei, Werte werden blass.
let wsRx=0, srvOk=true, srvDownT=null, msOk=true, msSince=0, msWhy="";
function wsLost(){ el('conn').classList.remove('ok');
  if(!srvDownT && srvOk) srvDownT=setTimeout(()=>{ srvOk=false; linkBanner(); },5000); }
// Diagnose (Config -> System -> Diagnose-Log): Ereignisse dieses Panels an den
// Server melden. Offline gesammelt (max. 40) und beim Wiederverbinden nachgereicht.
let DIAG=false; const _clogQ=[];
function clog(m){ if(!DIAG) return; const t=new Date().toTimeString().slice(0,8)+' '+String(m).slice(0,400);
  if(ws&&ws.readyState===1){ try{ ws.send(JSON.stringify({t:'clog',msg:t})); return; }catch(e){} }
  _clogQ.push(t); if(_clogQ.length>40) _clogQ.shift(); }
// Bei Diagnose alle 10 min Speicherstand melden: JS-Speicher, laufende Kamera-Streams,
// DOM-Groesse - zeigt im Diagnose-Log, ob das Panel ueber Tage "zulaeuft".
// Lange Rechenschritte (>50 ms, "Hänger") zaehlen: zeigt auf dem Geraet selbst, ob
// die Seite ruckelt - Anzahl, Summe und laengster je 10 Minuten.
// lpMark(name): Quelle der gerade laufenden Aufgabe merken (Ring, 24 Eintraege); der Hänger-Zähler
// ordnet jeden Hänger der ersten Marke zu, die in seinem Zeitfenster liegt (sonst "sonst", kurz nach Start "Start").
const _MK=[]; let LT_SRC={};
function lpMark(n){ _MK.push([performance.now(),n]); if(_MK.length>24) _MK.shift(); }
const LT={n:0,ms:0,max:0,drift:0,driftT:-1e9};   // drift: Haenger bis 1 s nach einem Einbrennschutz-Schritt (svDrift), nur Diagnose
try{ new PerformanceObserver(l=>l.getEntries().forEach(e=>{ LT.n++; LT.ms+=e.duration; LT.max=Math.max(LT.max,e.duration);
    if(e.startTime>=LT.driftT && e.startTime-LT.driftT<1000) LT.drift++;
    const m=_MK.find(x=>x[0]>=e.startTime-2 && x[0]<=e.startTime+e.duration), k=m?m[1]:(e.startTime<8000?'Start':'sonst');
    LT_SRC[k]=(LT_SRC[k]||0)+1; }))
  .observe({type:'longtask', buffered:false}); }catch(e){ LT.n=-1; }
setInterval(()=>{ if(!DIAG) return; const m=performance.memory, mb=b=>Math.round(b/1048576);
  clog('Speicher · JS '+(m?mb(m.usedJSHeapSize)+'/'+mb(m.jsHeapSizeLimit)+' MB':'?')+' · Kamera-Streams '+camImgs.size+(CAM_DARK?' (angehalten)':'')+
    ' · DOM '+document.getElementsByTagName('*').length+' · offen '+Math.round(performance.now()/3600000)+' h'+
    ' · Hänger '+(LT.n<0?'?':LT.n+'× / '+Math.round(LT.ms)+' ms (max '+Math.round(LT.max)+' ms, '+LT.drift+'× nach Drift)')+
    (LT.n>0?' · Quellen '+Object.entries(LT_SRC).sort((a,b)=>b[1]-a[1]).map(x=>x[0]+' '+x[1]+'×').join(', '):''));
  if(LT.n>=0){ LT.n=0; LT.ms=0; LT.max=0; LT.drift=0; LT_SRC={}; } }, 600000);
function clogFlush(){ while(DIAG&&_clogQ.length&&ws&&ws.readyState===1){ try{ ws.send(JSON.stringify({t:'clog',msg:'(nachgereicht) '+_clogQ.shift()})); }catch(e){ break; } } }
window.addEventListener('error',e=>clog('JS-Fehler: '+(e.message||e)+' @'+String(e.filename||'').split('/').pop()+':'+(e.lineno||'')));
window.addEventListener('unhandledrejection',e=>clog('Promise-Fehler: '+((e.reason&&e.reason.message)||e.reason)));
// Verbindung verwerfen und sofort neu aufbauen (ohne auf onclose zu warten)
function wsRestart(why){ clog('Verbindung neu aufgebaut: '+(why||'?')+' (letzte Nachricht vor '+Math.round((Date.now()-wsRx)/1000)+' s)');
  const w=ws; ws=null;
  if(w){ w.onclose=null; w.onmessage=null; w.onopen=null; try{ w.close(); }catch(e){} }
  wsLost(); connect(); }
// Pruefung, auch ausserhalb des Takts aufrufbar: haengt der Aufbau (> 15 s CONNECTING),
// ist die Verbindung zu/geschlossen ohne onclose, oder kam 25 s nichts -> neu verbinden.
function wsCheck(){
  lpMark('Ping');
  if(Math.floor((Date.now()+CLOCK_OFF)/60000)!==_clockMin) tickClock();   // Wachhund: Minutentimer nach Standby/Drosselung verspaetet -> nachziehen
  if(!ws){ connect(); return; }
  // Ausgeblendet (Tab im Hintergrund, Display dunkel): der Browser drosselt die Timer
  // auf ~1x/Minute - Pings gehen dann selten raus und "lange nichts gehoert" waere ein
  // Fehlalarm. Nur anstupsen; geprueft wird beim Sichtbarwerden (wsWake).
  if(document.hidden){ if(ws.readyState===1) send({t:'ping', at:Date.now()}); return; }
  const age=Date.now()-wsRx;
  if(ws.readyState===0){ if(age>15000) wsRestart('Aufbau haengt'); return; }
  if(ws.readyState!==1 || age>25000){ wsRestart(ws.readyState!==1?'Verbindung zu':'keine Antwort'); return; }
  send({t:'ping', at:Date.now()});
}
setInterval(wsCheck,10000);
// Display wieder an / App wieder sichtbar / Netz zurueck: Timer werden auf schwacher
// Hardware (Shelly, Android-WebView) im Hintergrund stark gedrosselt - deshalb sofort
// pruefen statt auf den naechsten Takt zu warten (sonst laufen Werte unbemerkt alt).
['visibilitychange','pageshow','focus','online'].forEach(ev=>(ev==='visibilitychange'?document:window).addEventListener(ev,()=>{
  if(document.hidden){ clog('Seite verborgen ('+ev+')'); return; }
  wsWake(ev); }));
// Wieder sichtbar: Verbindung offen? -> Ping und kurz auf Antwort warten (4 s); erst
// wenn keine kommt, neu verbinden. Ohne offene Verbindung sofort neu.
function wsWake(ev){
  if(!ws || ws.readyState!==1){ wsRestart('wieder sichtbar ('+ev+'), Verbindung zu'); return; }
  const t0=Date.now(); send({t:'ping', at:t0});
  setTimeout(()=>{ if(!document.hidden && ws && ws.readyState===1 && wsRx<t0) wsRestart('wieder sichtbar ('+ev+'), keine Antwort'); }, 4000);
}
function linkBanner(){
  const txt = !srvOk ? 'Keine Verbindung zum tilebert-Server'
    : !msOk ? (msWhy==='update'?'Miniserver startet neu':'Miniserver nicht erreichbar')+(msSince?' seit '+new Date(msSince).toLocaleTimeString(LANG||undefined,{hour:'2-digit',minute:'2-digit'}):'')+' – Werte evtl. veraltet'
    : '';
  document.documentElement.classList.toggle('stale', !!txt);
  const b=document.getElementById('linkbar');
  if(!txt){ if(b) b.remove(); return; }
  lpToast('linkbar', txt, 'warn', 0);
}
function connect(){
  if(ws && (ws.readyState===0 || ws.readyState===1)) return;   // schon (im Aufbau) verbunden: keine Doppelverbindung
  const q=[];
  if(PANEL_ID) q.push('panel='+encodeURIComponent(PANEL_ID));
  if(DEVICE_ID) q.push('device='+encodeURIComponent(DEVICE_ID));
  q.push('uid='+encodeURIComponent(DEVICE_UID));
  if(kiosk()) q.push('kiosk='+lpHost.type);   // Kiosk-App melden (tbview|fully) -> Typ in der Geraeteliste
  ws=new WebSocket((location.protocol==='https:'?'wss://':'ws://')+location.host+'/ws'
                   +(q.length?('?'+q.join('&')):''));
  // Erststart: Startseite kommt vom Server (erster Tab des Profils). Nach einem
  // Reconnect stattdessen die zuletzt betrachtete Seite wiederherstellen.
  wsRx=Date.now();
  ws.onopen=()=>{ _wsFails=0; el('conn').classList.add('ok'); wsRx=Date.now(); clearTimeout(srvDownT); srvDownT=null; srvOk=true; linkBanner();
    if(booted) send({t:'nav',route:stack[stack.length-1]});
    deviceInfo().then(info=>send({t:'devinfo', info})).catch(()=>{});
    // Wieder verbunden (z.B. Laptop aufgewacht): ein Klingeln, dessen Ende
    // waehrend der Trennung verpasst wurde, beenden. Klingelt es noch, schickt
    // der Server das Klingeln beim Verbinden erneut.
    [..._toneSources].filter(x=>String(x).indexOf('ring')===0).forEach(x=>toneOff(x)); stopRingAudio(); };
  // Neu verbinden: erst schnell, bei Dauerausfall wachsend bis 15 s (mit Streuung)
  ws.onclose=e=>{ clog('Verbindung geschlossen (Code '+(e&&e.code)+')'); wsLost();
    _wsFails++; setTimeout(connect, Math.min(15000, 1500*Math.pow(1.6, Math.max(0,_wsFails-1)))*(0.8+Math.random()*0.4)); };
  ws.onmessage=e=>{
    // Ein Fehler beim Verarbeiten einer Nachricht darf die naechsten nicht blockieren;
    // wiederholt er sich, Seite neu aufbauen statt eingefroren stehen zu bleiben.
    try{ onWsMessage(e); _wsErrs=0; }
    catch(err){ _wsErrs++; clog('Fehler bei Nachricht: '+(err&&err.message)+' ('+_wsErrs+'×)'); console.error(err);
      if(_wsErrs>=5){ _wsErrs=0; try{ view=null; send({t:'nav', route:(stack[stack.length-1]||{view:'tab',tab:tabsCfg[0]})}); }catch(e2){} } }
  };
  function onWsMessage(e){
    wsRx=Date.now();
    let msg;
    try{ msg=JSON.parse(e.data); }
    catch(err){ console.warn('LoxPanel: unlesbare Nachricht verworfen', err); return; }
    if(!msg || typeof msg!=='object') return;
    lpMark(msg.t);
    if(msg.t==='camcrop'){ CAM_CROP=msg.map||{}; camCropAll(); return; }
    if(msg.t==='scale'){ uiScaleCfg=scaleCfg(msg.scale); applyScale(); return; }   // Geraete-Skalierung geaendert (ohne Neuladen)
    if(msg.t==='theme'){ LITE=!!msg.lite; document.documentElement.classList.toggle('lite',LITE); if(msg.camCrop){ CAM_CROP=msg.camCrop; camCropAll(); } const v=msg.vars||{}; for(const k in v){ if(v[k]) document.documentElement.style.setProperty(k,v[k]); }
      profCols = (v['--cols']?(parseInt(v['--cols'])||2):2);
      profRows = (v['--rows']?(parseInt(v['--rows'])||2):2);
      gridCols = profCols; gridRows = profRows;
      themeFill = !!msg.fill;
      themeSplit = (msg.split !== false);   // Default an; nur explizit aus (4"-Panel)
      themePhone = !!msg.phone; applyPhone();
      uiScaleCfg = scaleCfg(msg.scale); requestAnimationFrame(applyScale);
      if(msg.screensaverCam!==undefined){ screensaverCam=msg.screensaverCam||null; if(saverOn()) renderFront(); }
      saverCfg = (msg.saver && Array.isArray(msg.saver.items)) ? msg.saver : null;
      AMB.bg = msg.ambBg||''; AMB.clock = msg.ambClock||''; AMB.img = msg.bgImg||''; ambientApply();
      if(saverLayoutOn()) stopScreensaverCam();
      renderSaverGrid();
      // Design-Variante ("classic"/"loxone") + Animationsgeschwindigkeit
      // ("normal"/"slow"/"off") sind reine CSS-Schalter (body[data-*]) - alle
      // Form-/Bewegungs-Variablen dahinter sitzen im :root (s. <style>).
      // Animationen: nur noch an/aus (ein Multiplikator fuer alle --anim-*-Dauern).
      // Animationsstufe: off = keine, mid = nur Ueberblendungen, full = alles
      applyFx(msg);   // Effekte je Geraet (Animation, Kontrast, Lichtszenen, Animierte Symbole)
      if(saverOn()) applySaverSplit();      // Split-Erlaubnis kann sich geaendert haben -> Screensaver-Spaltigkeit nachziehen
      if(msg.missing) lpToast('noprof', 'Panel „'+msg.missing+'“ nicht gefunden. Das Standard-Panel wird angezeigt.', 'warn', 15);   // ?panel=<unbekannt>
      if(msg.lang){ LANG=msg.lang; document.documentElement.lang=LANG.split('-')[0]; tickClock(); }   // lang: Silbentrennung   // Panel-Sprache -> Datum/Uhr sofort aktualisieren
      if(msg.title) document.title=msg.title;
      if(msg.tabMeta) tabMeta=msg.tabMeta;
      DEV_TOK=msg.devTok||''; DEV_BTN=!!msg.devBtn;   // Einstellungen am Geraet: Token dieser Verbindung, Zahnrad im Panelkopf
      DEV_MODEL=msg.devModel||''; applyPrefs(msg.prefs);
      if(msg.night){ NIGHT.dim=+msg.night.dim||0; NIGHT.wake=+msg.night.wake||0; setNight(msg.night.on); }
      if(msg.sensors) applySensors(msg.sensors);
      if(Array.isArray(msg.tabs)&&msg.tabs.length) tabsCfg=msg.tabs;
      applyDisplayCfg(msg);   // Display aus / Auto-Neustart ohne Agent (Kiosk-App)
      renderTabs(); return; }
    if(msg.t==='ring'){
      if(msg.on) dsClose(true);   // Einstellungen weg, wenn es klingelt
      if(msg.on){
        // Nur der Beginn weckt und oeffnet die Tuerstation - das Ende nicht
        // (sonst sprang das Panel beim Aufhoeren erneut zur Intercom)
        if(msg.id && !(view&&view.route&&view.route.view==='control'&&view.route.id===msg.id)){ wake(); nav({view:'control',id:msg.id}); }
        else wake();
        if(msg.sound && sndOn('ring')){ if(msg.soundUrl) playRingAudio(msg.soundUrl); else toneOn('ring:'+msg.id); }
      } else { stopRingAudio(); toneOff('ring:'+msg.id); }   // Ende: Ton immer aus, egal ob mit Ton angekuendigt
      return;
    }   // Klingel: Display an, Uhr weg, optional (je Intercom) eigener Ton oder Wecker-Ton solange der bell-Impuls ansteht
    if(msg.t==='alarm'){ wecker(msg.id,msg.on); return; }
    if(msg.t==='evsync'){ (msg.secOff||[]).forEach(id=>{ if(_secAl[id]) secAlarm({id,on:false}); }); (msg.wakeOff||[]).forEach(id=>{ if(_weckt.has(id)) wecker(id,false); }); return; }   // nach dem Verbinden: Beendetes wegraeumen
    if(msg.t==='secalarm'){ if(msg.on) dsClose(true); secAlarm(msg); return; }   // Alarmanlage/Rauchmelder ausgeloest -> Vollbild
    if(msg.t==='testtone'){ playTestTone(); return; }
    if(msg.t==='front'){ frontData=(msg.part==='weather'&&frontData) ? Object.assign({}, frontData, {weather:msg.weather}) : msg;   /* Nur-Wetter-Nachricht: Rest bleibt */ ambientApply(); renderFront(); if(view&&view.layout==='cells'&&el('grid').classList.contains('cells')) render(); if(FRONT_TEST) renderFrontRich(el('frontPage')); applyPane(); return; }   // Kalender/Wetter fuer die Uhr-Seite
    if(msg.t==='saver'){ saverData=msg; renderSaverGrid(); return; }   // Live-Daten der Screensaver-Belegung
    if(msg.t==='switch'){ if(msg.panel!==undefined){ const u=new URL(location.href);
        if(msg.panel) u.searchParams.set('panel',msg.panel); else u.searchParams.delete('panel');
        location.replace(u.toString()); } return; }   // Betriebsmodus -> Profil live wechseln
    if(msg.t==='reload'){ location.reload(); return; }                       // Server -> Panel neu laden
    if(msg.t==='prefs'){ applyPrefs(msg.prefs);   // Geraete-Einstellungen live geaendert
      if(msg.fx){ const sl=SCENE_LIGHT; applyFx(msg.fx); if(sl!==SCENE_LIGHT&&view) render(); }   // Effekte live
      if(msg.night){ NIGHT.dim=+msg.night.dim||0; applyNight(false); }
      if(msg.sensors) applySensors(msg.sensors);
      if(typeof msg.dpmsOff==='number'){ DISP.dpmsOff=msg.dpmsOff>0?msg.dpmsOff:0; armDpms(); }
      return; }
    if(msg.t==='night'){ setNight(msg.on); return; }                         // Tag/Nacht gewechselt
    if(msg.t==='goto'){ if(msg.route){ wake(); nav(msg.route); } return; }  // auf Seite springen
    if(msg.t==='pong'){ setServerClock(msg.now, msg.at, msg.tz, msg.utcoff); return; }
    if(msg.t==='clock'){ setServerClock(msg.now, 0, msg.tz, msg.utcoff);
      // Nach einem Update (neuer Code auf dem Server) neu laden - sonst laeuft
      // das offene Panel mit altem Code weiter, bis jemand es neu startet.
      if(msg.build){ if(CODE_BUILD && msg.build!==CODE_BUILD){ location.reload(); return; } CODE_BUILD=msg.build; }
      return; }
    if(msg.t==='cmdack'){ cmdAck(msg); return; }
    if(msg.t==='diag'){ DIAG=!!msg.on; if(DIAG){ clog('Diagnose an · '+innerWidth+'x'+innerHeight+' · '+navigator.userAgent.slice(0,120)); clogFlush(); } return; }
    if(msg.t==='cmdwatch'){ cmdWatch=!!msg.on; if(!cmdWatch){ cmdPend.forEach(e=>clearTimeout(e.t)); cmdPend.clear(); } return; }
    if(msg.t==='ms'){ msOk=!!msg.ok; msSince=msg.since||0; msWhy=msg.why||''; linkBanner(); return; }
    if(msg.t==='notify'){ wake(); showNotify(msg.text, msg.level, msg.secs); if(sndOn('notify')) notifyBeep(); return; }  // Nachricht einblenden
    if(msg.t==='display'){ if(msg.on) wake(); else screenOff(); return; }   // Server schaltet Display (Kiosk-App)
    if(msg.t==='forget'){ try{ localStorage.removeItem('lp_device'); }catch(e){}   // in der Config geloescht -> neu anmelden
      DEVICE_ID=''; ws.close(); return; }
    if(msg.t==='setdevice'){ if(msg.name){ try{ localStorage.setItem('lp_device', msg.name); }catch(e){}
        DEVICE_ID=msg.name; ws.close(); } return; }   // in den Einstellungen benannt -> mit Kennung neu verbinden
    if(msg.t==='sec'){ SEC=new Set(msg.u||[]); return; }
    if(msg.t==='cmdresult'&&msg.needPin){ secMeld(msg.uuid,null); if(!document.querySelector('.pinov')&&msg.uuid&&msg.cmd) doSecure(msg.uuid,msg.cmd,''); return; }   // Server verlangt PIN (Weg ohne PIN-Abfrage)
    if(msg.t==='cmdresult'){ if(pendingSecure) secMeld(pendingSecure.uuid, msg.ok?'':(msg.np||msg.gesperrt)?'Befehl nicht ausgeführt.':null);
      if(msg.np||msg.gesperrt){ pendingSecure=null; return; }   // 423 bzw. jLocked: PIN stimmte, nicht erneut fragen (Meldung kommt als notify)
      if(msg.ok===false && pendingSecure){ const p=pendingSecure; pendingSecure=null; doSecure(p.uuid,p.cmd,'PIN falsch – nochmal',p.rel); } else pendingSecure=null; return; }
    if(msg.t!=='view') return;
    clearSent();
    if(!booted){ booted=true; bootDone(); if(msg.route&&msg.route.view==='tab') stack=[msg.route]; }
    if(msg.layout==='scheme'){
      const sameS = view && key(view.route)===key(msg.route) && el('grid').classList.contains('scheme');
      view=msg;
      if(!(sameS && updateScheme(msg))) renderScheme(msg);   // gleiche Seite: nur Werte patchen (Zoom bleibt)
      requestAnimationFrame(updateScrollInd);
      if(!sameS){ el('grid').classList.remove('zhide'); zoomOpen(); }
      return;
    }
    const same = view && key(view.route)===key(msg.route);
    if(msg.blocks){
      msg.blocks=normSide(msg.blocks);
      view=msg; _scrollRestore=null;
      if(same && el('grid').classList.contains('panel')) updatePanel(msg.blocks);
      else renderPanel(msg.blocks);
      requestAnimationFrame(()=>{ updateScrollInd(); listenPflege(); sceneAutoScroll(); });   // Detailansicht: Scroll-Anzeige der vorigen Seite nicht stehen lassen
    } else if(msg.layout==='cells'){
      view=msg; render();
      if(!same) g.scrollTop=takeScroll(msg.route);
    } else {
      const st=same?g.scrollTop:takeScroll(msg.route);
      view=msg;
      // Gleiche Kachel-Seite: nur die veraenderlichen Teile patchen (kein
      // innerHTML-Neuaufbau -> kein Flackern/Neuladen der Icons, z.B. Fully Kiosk).
      // Struktur geaendert (andere/mehr Kacheln) -> voller Neuaufbau.
      if(!(same && updateGrid(view.items||[]))){ render(); g.scrollTop=st;
        if(!same && st) requestAnimationFrame(()=>{ if(view===msg){ g.scrollTop=st; updateScrollInd(); } }); }
      else onGridScroll();   // nur fuer den Patch-Pfad (render() ruft es selbst auf); einmal vor dem naechsten Bild messen
    }
    if(!same){ el('grid').classList.remove('zhide'); zoomOpen(); tabSlide(msg.route); }
  };
}
