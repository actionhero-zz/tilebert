const ICONS = {
  folder:'<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  bulb:'<path d="M9 18h6"/><path d="M10 21h4"/><path d="M12 3a6 6 0 0 0-4 10.5c.7.8 1 1.4 1 2.5h6c0-1.1.3-1.7 1-2.5A6 6 0 0 0 12 3Z"/>',
  switch:'<rect x="3" y="7" width="18" height="10" rx="5"/><circle cx="8" cy="12" r="2.5"/>',
  kreise:'<path d="M3 4h18M6 4v5M12 4v8M18 4v5"/><circle cx="6" cy="11.5" r="2.5"/><circle cx="12" cy="14.5" r="2.5"/><circle cx="18" cy="11.5" r="2.5"/>',
  punkt:'<circle cx="12" cy="12" r="4"/>',weg:'<path d="M6 6l12 12M18 6 6 18"/>',loesch:'<path d="M9 5h11a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H9l-6-7z"/><path d="m12 9.5 5 5M17 9.5l-5 5"/>',
  mood:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5 19 19M19 5l-1.5 1.5M6.5 17.5 5 19"/>',
  plug:'<path d="M9 3v5"/><path d="M15 3v5"/><path d="M6 8h12v3a6 6 0 0 1-12 0z"/><path d="M12 17v4"/>',   // Wallbox
  central:'<path d="M3 11 12 4l9 7"/><path d="M5 10v9a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-9"/>',
  info:'<circle cx="12" cy="12" r="9"/><path d="M12 8h.01M11 12h1v4h1"/>',
  blind:'<rect x="5" y="3" width="14" height="18" rx="1.5"/><path d="M12 3v18M5 12h14" stroke-width="1" opacity=".3"/><path d="M5 7.5h14M5 12h14M5 16.5h14"/>',
  window:'<rect x="4" y="4" width="16" height="16" rx="1"/><path d="M12 4v16M4 12h16"/>',
  up:'<path d="m6 15 6-6 6 6"/>',
  down:'<path d="m6 9 6 6 6-6"/>',
  stop:'<rect x="6" y="6" width="12" height="12" rx="2"/>',
  music:'<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
  vol:'<path d="M4 9v6h4l5 4V5L8 9z"/><path d="M16 8a5 5 0 0 1 0 8"/>',
  prev:'<path d="M6 6h2v12H6zM20 6v12l-9-6z"/>',
  next:'<path d="M16 6h2v12h-2zM4 6l9 6-9 6z"/>',
  play:'<path d="M8 5v14l11-7z"/>',
  pause:'<path d="M7 5h3v14H7zM14 5h3v14h-3z"/>',
  alarm:'<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.7 21a2 2 0 0 1-3.4 0"/>',
  gate:'<path d="M3 10 12 4l9 6v11H3z"/><path d="M6 21v-7h12v7"/><path d="M6 17.5h12"/>',
  thermo:'<path d="M14 14.76V5a2 2 0 0 0-4 0v9.76a4 4 0 1 0 4 0Z"/>',
  fan:'<path d="M10.83 16.38a6.08 6.08 0 0 1-8.62-7l5.41 1.45a6.08 6.08 0 0 1 7-8.62l-1.45 5.41a6.08 6.08 0 0 1 8.62 7l-5.41-1.45a6.08 6.08 0 0 1-7 8.62l1.45-5.41Z"/><path d="M12 12v.01"/>',
  cam:'<rect x="2" y="6" width="14" height="12" rx="2"/><path d="m16 10 6-3v10l-6-3z"/>',
  list:'<path d="M8 6h13M8 12h13M8 18h13"/><path d="M3 6h.01M3 12h.01M3 18h.01"/>',
  power:'<path d="M12 3v9"/><path d="M6.3 7.3a8 8 0 1 0 11.4 0"/>',
  shield:'<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z"/>',
  drop:'<path d="M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11z"/>',
  minus:'<path d="M6 12h12"/>',
  more:'<circle cx="5.5" cy="12" r="1.4" fill="currentColor"/><circle cx="12" cy="12" r="1.4" fill="currentColor"/><circle cx="18.5" cy="12" r="1.4" fill="currentColor"/>',
  chart:'<path d="M3 3v18h18"/><path d="m7 15 4-5 4 3 5-7"/>',
  link:'<circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="18" cy="18" r="2.5"/><path d="m8.2 10.8 7.6-3.6M8.2 13.2l7.6 3.6"/>',
  plus:'<path d="M12 6v12M6 12h12"/>',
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
const TABS = [
  {tab:'favoriten', label:'Favoriten', icon:'<path d="m12 3 2.9 5.9 6.1.9-4.5 4.4 1 6.1L12 17.8 6.5 20.3l1-6.1L3 9.8l6.1-.9z"/>'},
  {tab:'zentral',   label:'Zentral',   icon:'<path d="M3 11 12 4l9 7"/><path d="M5 10v9a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-9"/>'},
  {tab:'raeume',    label:'Räume',     icon:'<rect x="4" y="4" width="16" height="16" rx="2"/><path d="M14 4v16"/>'},
  {tab:'kategorien',label:'Kategorien',icon:'<path d="m12 3 8 4.5v9L12 21l-8-4.5v-9z"/>'},
];

const el = id => document.getElementById(id);
let ws, stack = [{view:'tab',tab:'favoriten'}], view = null;
let _wsFails=0, _wsErrs=0;   // Verbindungsfehler in Folge (Wartezeit) / Fehler bei Nachrichten in Folge
// Touch-Panel: nach der ersten Beruehrung den Mauszeiger ausblenden (Desktop-Maus bleibt)
addEventListener('touchstart', ()=>document.body.classList.add('touch'), {once:true, passive:true});
let tabsCfg = ['favoriten','zentral','raeume','kategorien'];
// Wirksame Bewegungsstufe: 'off' auch bei prefers-reduced-motion (--anim-scale 0), sonst mid/full
function motionLvl(){ const de=document.documentElement;
  if(de.dataset.motion==='off'||getComputedStyle(de).getPropertyValue('--anim-scale').trim()==='0') return 'off';
  return de.dataset.motion||'full'; }
let tabMeta = {};   // Label/Icon fuer dynamische Tabs (Kategorien), vom Server
let gridCols = 2;   // effektive Spalten der aktuellen Ansicht (Vollbreit-Pane -> 4)
let gridRows = 2;   // effektive sichtbare Zeilen pro Seite
let profCols = 2, profRows = 2;   // Profil-Standard (aus dem Theme); Vollbreit ueberschreibt auf 4x2
let _lastWide = null;   // zuletzt gerenderte Quer/Hoch-Entscheidung (fuer resize-Nachzug, s. render())
let themeFill = false;   // "Bildschirm fuellen"
let themePhone = false;  // Handy-Profil (Profil -> Panel-Groesse "Handy")
// Handy-Modus: Handy-Profil ODER schmales Hochformat-Display (jedes Panel auf
// dem Handy): Flaechen untereinander, Tabs unten, volle Hoehe.
function isPhone(){ return themePhone || (window.innerWidth < 600 && window.innerHeight > window.innerWidth); }
function applyPhone(){ const on=isPhone(); document.documentElement.classList.toggle('phone', on);
  // Handy quer (flach): eigene Klasse 'pls' - nur Handys, nie Wandpanels/Tablets (siehe phoneLandscape)
  document.documentElement.classList.toggle('pls', phoneLandscape()); return on; }
let themeSplit = true;   // Split-Screen an/aus (aus = 4"-Panel: nur die Panel-Seite, keine Pane 2)

// Dashboard-Symbol oben links: zeichnet die Kachel-Anordnung des eigenen
// Dashboards grob nach (eine Flaeche, saverCfg.items); ohne eigene Belegung
// das feste Symbol.
function dashIconInner(){
  let its=[]; try{ its=(saverCfg&&saverCfg.items)||[]; }catch(e){}   // saverCfg evtl. noch nicht angelegt
  if(!its.length) return '<rect x="3" y="3" width="7.5" height="9" rx="1.5"/><rect x="13.5" y="3" width="7.5" height="5" rx="1.5"/><rect x="13.5" y="11" width="7.5" height="10" rx="1.5"/><rect x="3" y="15" width="7.5" height="6" rx="1.5"/>';
  // Rahmen im Panel-Format (1 Panel quadratisch, 2 Panels 2:1), darin die
  // Kacheln gefuellt - so bleiben sie auch bei 6x3 im kleinen Symbol lesbar.
  const rows=saverGrid(), cols=saverCols(), list=its.filter(it=>it.x+it.w<=cols);
  const fw=cols>rows?22:20, fh=fw*rows/cols, fx=12-fw/2, fy=12-fh/2, pad=3.1, gap=1.0;
  const uw=(fw-2*pad+gap)/cols, uh=(fh-2*pad+gap)/rows, f=v=>Math.round(v*10)/10;
  return '<rect stroke-width="0.9" x="'+f(fx)+'" y="'+f(fy)+'" width="'+f(fw)+'" height="'+f(fh)+'" rx="2.6"/>'+
    list.map(it=>'<rect fill="currentColor" stroke="none" x="'+f(fx+pad+it.x*uw)+'" y="'+f(fy+pad+it.y*uh)+'" width="'+f(it.w*uw-gap)+'" height="'+f(it.h*uh-gap)+'" rx="0.8"/>').join('');
}
function svg(inner){return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'+inner+'</svg>';}
function svgF(inner){return '<svg viewBox="0 0 24 24" fill="currentColor">'+inner+'</svg>';}
let sldDragging=false;
function esc(s){return (s==null?'':String(s)).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
function key(r){return JSON.stringify(r||{});}

// ---- Weckton (Loxone-Wecker klingelt / Intercom-Klingel) ----
// Synthetischer Piep-Loop per Web Audio API: kein Audio-Asset noetig, laeuft bis
// der Server das Ende meldet ({t:'alarm',on:false}, nach 'dismiss' in Loxone/App
// oder ueber den "Wecker aus"-Button am Panel; bzw. {t:'ring',on:false,sound:true},
// sobald der bell-Impuls am Miniserver endet). Der Kiosk startet Chromium mit
// --autoplay-policy=no-user-gesture-required, darum spielt der Ton ohne vorherige
// Nutzergeste. Zusaetzlich ein Failsafe, der nach 5 Min stoppt, falls das
// Aus-Event mal ausbleibt (sonst piepte das Panel endlos).
let _actx=null, _alarmTimer=null, _alarmFailsafe=null;
// Ton fuer Wecker/Klingel/Alarm - so gebaut, dass er auch auf Tablets,
// NSPanel & Co. (Android-WebView, Kiosk-Apps, Safari) zuverlaessig spielt:
//  1. Browser geben Audio erst nach einer Beruehrung frei. Darum wird beim
//     ERSTEN Antippen des Panels der Ton vorab freigeschaltet (WebAudio +
//     <audio>-Element, beides stumm angespielt) - Wandpanels werden ohnehin
//     regelmaessig beruehrt, danach darf das Panel jederzeit von selbst piepen.
//  2. Weg A: erzeugter Piepton per WebAudio (keine Datei noetig).
//     Weg B, falls WebAudio gesperrt/nicht da: derselbe Piepton als kleine
//     WAV (im Browser erzeugt) in einem <audio>-Element in Schleife.
//  3. Ist beides gesperrt, zeigt das Panel "Ton antippen" - die naechste
//     Beruehrung startet den Ton sofort.
let _toneEl=null, _toneBlocked=false;
function _beepWavUrl(){
  // 0,7 s Zyklus: 0,4 s Rechteck 880 Hz (leicht ein-/ausgeblendet), Rest Stille; 8 kHz 8 bit mono
  const sr=8000, n=Math.round(sr*0.7), on=Math.round(sr*0.4), b=new Uint8Array(44+n), dv=new DataView(b.buffer);
  const w=(o,t)=>{ for(let i=0;i<t.length;i++) b[o+i]=t.charCodeAt(i); };
  w(0,'RIFF'); dv.setUint32(4,36+n,true); w(8,'WAVEfmt '); dv.setUint32(16,16,true); dv.setUint16(20,1,true);
  dv.setUint16(22,1,true); dv.setUint32(24,sr,true); dv.setUint32(28,sr,true); dv.setUint16(32,1,true);
  dv.setUint16(34,8,true); w(36,'data'); dv.setUint32(40,n,true);
  for(let i=0;i<n;i++){ let v=0; if(i<on){ const env=Math.min(1,i/80,(on-i)/400); v=((Math.floor(i*880*2/sr)%2)?1:-1)*0.6*env; }
    b[44+i]=Math.round(128+v*127); }
  let bin=''; for(let i=0;i<b.length;i++) bin+=String.fromCharCode(b[i]);
  return 'data:audio/wav;base64,'+btoa(bin);
}
function _toneElGet(){
  if(!_toneEl){ try{ _toneEl=new Audio(_beepWavUrl()); _toneEl.loop=true; _toneEl.preload='auto'; }catch(e){ _toneEl=null; } }
  return _toneEl;
}
function _actxGet(){
  try{ _actx=_actx||new (window.AudioContext||window.webkitAudioContext)(); }catch(e){ _actx=null; }
  return _actx;
}
// Bei jeder Beruehrung (billig): Audio freischalten bzw. gesperrten Ton nachholen
function audioUnlock(){
  const a=_actxGet();
  if(a&&a.state!=='running'){ try{ a.resume(); const bf=a.createBuffer(1,1,22050), s=a.createBufferSource(); s.buffer=bf; s.connect(a.destination); s.start(0); }catch(e){} }
  const el2=_toneElGet();
  if(el2&&!el2._unlocked&&!_alarmTimer){ el2.muted=true;
    const p=el2.play(); const done=()=>{ el2.pause(); el2.currentTime=0; el2.muted=false; };
    if(p&&p.then) p.then(()=>{ el2._unlocked=true; done(); }).catch(done); else done(); }
  if(_toneBlocked&&_toneSources.size){ _toneBlocked=false; document.documentElement.classList.remove('tone-blocked'); _alarmTimer=null; startAlarmTone(); }
}
['pointerdown','touchstart','keydown'].forEach(ev=>document.addEventListener(ev,audioUnlock,{capture:true,passive:true}));
function startAlarmTone(){
  if(_alarmTimer) return;               // laeuft schon
  const blocked=()=>{ _toneBlocked=true; document.documentElement.classList.add('tone-blocked'); };
  const viaEl=()=>{ const e=_toneElGet(); if(!e){ blocked(); return; }
    e.muted=false; e.currentTime=0; const p=e.play();
    if(p&&p.catch) p.catch(blocked); };
  const viaCtx=()=>{
    const beep=()=>{
      if(_actx.state!=='running'){ _actx.resume(); return; }
      const t=_actx.currentTime, o=_actx.createOscillator(), g=_actx.createGain();
      o.type='square'; o.frequency.value=880;
      g.gain.setValueAtTime(0.0001,t);
      g.gain.exponentialRampToValueAtTime(0.35,t+0.02);
      g.gain.exponentialRampToValueAtTime(0.0001,t+0.4);
      o.connect(g); g.connect(_actx.destination);
      o.start(t); o.stop(t+0.45);
    };
    beep(); _alarmTimer=setInterval(beep,700);
  };
  _alarmTimer=-1;                       // Merker "Ton gewuenscht" (auch fuer Weg B)
  const a=_actxGet();
  if(a&&a.state==='running'){ _alarmTimer=null; viaCtx(); }
  else if(a){ Promise.race([a.resume(), new Promise(r=>setTimeout(r,400))]).then(()=>{
      if(_alarmTimer!==-1) return;      // inzwischen gestoppt
      if(a.state==='running'){ _alarmTimer=null; viaCtx(); } else viaEl(); }).catch(viaEl); }
  else viaEl();
  clearTimeout(_alarmFailsafe);
  _alarmFailsafe=setTimeout(stopAlarmTone,5*60*1000);
}
function stopAlarmTone(){
  _toneSources.clear();   // "Ton aus" ist immer vollstaendig - auch beim Failsafe (unten) synchron halten
  if(_alarmTimer&&_alarmTimer!==-1) clearInterval(_alarmTimer);
  _alarmTimer=null; _toneBlocked=false; document.documentElement.classList.remove('tone-blocked');
  if(_toneEl&&!_toneEl.paused){ _toneEl.pause(); _toneEl.currentTime=0; }
  clearTimeout(_alarmFailsafe); _alarmFailsafe=null;
}
// Mehrere Quellen koennen gleichzeitig einen Ton wollen (Wecker UND Klingel).
// startAlarmTone()/stopAlarmTone() steuern nur die Hardware (den Oszillator);
// hier wird gezaehlt, WER gerade Ton will, damit z.B. eine endende Klingel
// nicht versehentlich einen noch laufenden Weckton abwuergt (und umgekehrt).
let _toneSources=new Set();
function toneOn(src){ _toneSources.add(src); startAlarmTone(); }
function toneOff(src){ _toneSources.delete(src); if(!_toneSources.size) stopAlarmTone(); }
// ---- Eigener Klingelton (Upload je Intercom, s. Settings) ----
// Laeuft als Endlosschleife, solange der bell-Impuls ansteht (wie der
// synthetische Ton), plus eigenem 5-Min-Failsafe fuer den Fall, dass das
// Aus-Event mal ausbleibt. Nutzt das statische <audio id="ringAudio"> aus dem
// Markup (siehe Kommentar dort) - falls Autoplay dafuer trotzdem blockiert
// ist (play() liefert eine abgelehnte Promise), faellt automatisch auf den
// synthetischen Wecker-Ton zurueck, statt komplett stumm zu bleiben.
let _ringFailsafe=null;
function playRingAudio(url){
  const a=el('ringAudio');
  if(!a){ toneOn('ring'); return; }   // Markup fehlt aus irgendeinem Grund -> wenigstens Synth-Ton
  if(a.getAttribute('src')!==url) a.src=url;
  a.currentTime=0;
  const p=a.play();
  if(p && p.catch) p.catch(()=>{ toneOn('ring'); });   // Autoplay blockiert -> Fallback auf Synth-Ton
  clearTimeout(_ringFailsafe);
  _ringFailsafe=setTimeout(stopRingAudio,5*60*1000);
}
function stopRingAudio(){
  clearTimeout(_ringFailsafe); _ringFailsafe=null;
  const a=el('ringAudio'); if(a){ a.pause(); a.currentTime=0; }
  toneOff('ring');   // raeumt auch den Fallback-Synth-Ton (falls aktiv) sauber ab
}
// Sichtbarer Hinweis oben am Panel — bestaetigt, dass ein Test-Ton-Event
// tatsaechlich ankam, und meldet den AudioContext-Status. So laesst sich
// "Push kommt nicht an" von "Audio-Ausgabe stumm" trennen.
function flashAudioBadge(txt, ok){
  lpToast('audiobadge', txt, ok ? 'ok' : 'crit', 3.5);
}
// Kurzer Test-Ton (3 Pieptoene) von der Einstellungen-Seite ausgeloest. Eigener
// AudioContext (stoert einen evtl. laufenden echten Weckton nicht). resume()
// wird abgewartet, damit der Ton auch bei anfangs suspendiertem Context spielt;
// der Badge meldet, ob der Context wirklich laeuft.
function playTestTone(){
  let actx;
  try{ actx=new (window.AudioContext||window.webkitAudioContext)(); }
  catch(e){ flashAudioBadge('🔊 Test-Ton empfangen — Web Audio nicht verfügbar', false); return; }
  const boom=()=>{
    try{
      let t=actx.currentTime;
      for(let i=0;i<3;i++){
        const o=actx.createOscillator(), g=actx.createGain();
        o.type='square'; o.frequency.value=880;
        g.gain.setValueAtTime(0.0001,t);
        g.gain.exponentialRampToValueAtTime(0.4,t+0.02);
        g.gain.exponentialRampToValueAtTime(0.0001,t+0.35);
        o.connect(g); g.connect(actx.destination);
        o.start(t); o.stop(t+0.4); t+=0.5;
      }
    }catch(e){}
    const running = actx.state==='running';
    flashAudioBadge(running ? '🔊 Test-Ton — Audio läuft' : '🔊 empfangen, Audio blockiert ('+actx.state+')', running);
    setTimeout(()=>{ try{ actx.close(); }catch(e){} }, 2200);
  };
  if(actx.state==='suspended'){ actx.resume().then(boom, boom); }
  else boom();
}

let _cmdZeit=0;   // letzter eigener Befehl (Tausch-Sperre der Aktionsreihe, 12-detail.js)
function send(o){
  if(o.t==='cmd') _cmdZeit=Date.now();
  if(o.t==='cmd' && cmdWatch && o.pin==null) return sendWatched(o);
  if(o.t==='cmd' && (!ws || ws.readyState!==1)){ keineVerbindung(o.uuid); if(o.pin!=null){ pendingSecure=null; window.dispatchEvent(new Event('pinweg')); } return; }
  ws && ws.readyState===1 && ws.send(JSON.stringify(o)); }
// Befehls-Monitoring (System -> Miniserver): jeder Befehl bekommt eine Nummer,
// der Server quittiert, sobald der Miniserver geantwortet hat. Fehlt die
// Quittung nach 12 s (Miniserver-Timeout 10 s + Puffer), kommt ein Hinweis.
// Je Baustein zaehlt nur der letzte Befehl (Schieberegler: keine Meldungsflut).
// Die Bedienung wartet nie darauf.
let cmdWatch=false, cmdSeq=0;
const cmdPend=new Map();   // uuid -> {id, el, t}
function keineVerbindung(uuid){ secMeld(uuid,'Keine Verbindung. Befehl nicht gesendet.'); showNotify('Keine Verbindung – Befehl nicht gesendet','warn',4); }
function sendWatched(o){
  if(!ws || ws.readyState!==1){ keineVerbindung(o.uuid); return; }
  const id=++cmdSeq, key=o.uuid||'', old=cmdPend.get(key);
  if(old) clearTimeout(old.t);
  const ent={id, el:_pressEl, t:setTimeout(()=>{
    if(cmdPend.get(key)===ent){ cmdPend.delete(key); secMeld(key,'Keine Antwort. Befehl evtl. nicht ausgeführt.'); showNotify('Keine Antwort – Befehl evtl. nicht ausgeführt','warn',4); } },12000)};
  cmdPend.set(key,ent);
  ws.send(JSON.stringify({...o,id}));
}
function cmdAck(m){
  for(const [k,e] of cmdPend){ if(e.id!==m.id) continue;
    clearTimeout(e.t); cmdPend.delete(k);
    secMeld(k, m.ok?'':'Befehl nicht ausgeführt.');
    // bestaetigt -> "gesendet"-Puls sofort beenden (Fehler meldet der Server selbst)
    if(m.ok && e.el){ clearTimeout(e.el._sentT); e.el.classList.remove('sent'); }
    break; }
}
