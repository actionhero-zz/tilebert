// ---- Kalenderliste (mehrere iCal-Abos) ----
// CALS ist die Arbeitskopie: Eingaben schreiben direkt hinein, damit ein
// Hinzufuegen oder Loeschen die anderen Zeilen nicht zuruecksetzt.
let CALS=[], CAL_STAT={}, CAL_MAX=8;
// Gesetzt, sobald an der Liste etwas geaendert wurde. loadSettings() laeuft
// auch nach dem Speichern ANDERER Karten (Miniserver, Intercom ...) - ohne das
// Flag wuerde es die Arbeitskopie ueberschreiben und noch nicht gespeicherte
// Kalenderzeilen verschwinden lassen.
let CAL_DIRTY=false;
let CAL_PALETTE=['#e0a24d','#52b881','#6aa9e0','#c98ad4','#e2695f','#4fc3c3','#b2c94a','#9a8fe0'];
function calStatHTML(q){
  const st=q.key?CAL_STAT[q.key]:null;
  if(!st) return q.url?'<span class="calst">'+T('noch nicht geladen')+'</span>':'';
  if(st.error) return '<span class="calst err"><b class="bad">'+T('Fehler:')+'</b> '+esc(st.error)
    +(st.stale?' · '+T('Das Panel zeigt den Stand von {zeit} Uhr.').replace('{zeit}',esc(st.stale)):'')+'</span>';
  return '<span class="calst"><b class="ok">'+T('geladen')+'</b> · '+(st.count||0)+' '+T('Termine')+'</span>';
}
const CAL_OPEN=new Set();
// Zeile i entfernt (d=-1) oder wieder eingefuegt (d=1): offene Zeilen dahinter ruecken mit
function calShift(i,d){ const o=[...CAL_OPEN]; CAL_OPEN.clear(); o.forEach(x=>{ if(d<0&&x===i) return; CAL_OPEN.add(x>=i?x+d:x); }); }
const IC_OPEN=new Set();    // aufgeklappte Intercom-Boxen (uuid)   // aufgeklappte Kalender-Zeilen (neue/leere immer offen)
// Einklappbare Listenzeile: Kopf (.xtg) klappt den Inhalt (.xbd) auf, Zustand im Set
function xfoldBind(row, set, i){ const b=row.querySelector('.xtg'); if(!b) return;
  b.onclick=()=>{ const o=!row.classList.contains('open'); row.classList.toggle('open',o); b.setAttribute('aria-expanded',o?'true':'false');
    if(o) set.add(i); else set.delete(i); }; }
function renderCals(){
  const box=$('#cal_list'); if(!box) return;
  { const a=$('#cal_add'), c=$('#cal_cnt'); if(c) c.textContent=CALS.length+'/'+CAL_MAX; if(a) a.disabled=CALS.length>=CAL_MAX; }
  if(!CALS.length){ box.innerHTML=leerHtml(T('Noch kein Kalender.')); }
  else box.innerHTML=CALS.map((q,i)=>{ const op=CAL_OPEN.has(i)||!q.url; return ''+
    '<div class="cal xfold'+(op?' open':'')+'" data-i="'+i+'">'+
      '<div class="calh xhd"><button type="button" class="xtg" aria-expanded="'+(op?'true':'false')+'"><span class="caldot" style="background:'+esc(q.color||CAL_PALETTE[i%CAL_PALETTE.length])+'"></span>'+
      '<span class="caln">'+esc(q.name||(T('Kalender')+' '+(i+1)))+'</span>'+calStatHTML(q)+'<span class="chev" aria-hidden="true">›</span>'+'</button>'+
      rmBtn('data-caldel="'+i+'"',q.name||(T('Kalender')+' '+(i+1)),false,T('Kalender „{n}“ entfernen'))+'</div>'+
      '<div class="xbd"><div><div class="row2">'+
        '<div class="field" style="max-width:260px"><label class="lbl">'+T('Name')+'</label>'+
          '<input type="text" class="cal_n" data-i="'+i+'" value="'+esc(q.name||'')+'" placeholder="'+T('z. B. Müllabfuhr')+'"></div>'+
        '<div class="field" style="max-width:90px"><label class="lbl">'+T('Farbe')+'</label>'+
          '<input type="color" class="cal_c" data-i="'+i+'" value="'+esc(q.color||CAL_PALETTE[i%CAL_PALETTE.length])+'"></div>'+
      '</div>'+
      '<div class="field"><label class="lbl">'+T('iCal-Abo-Link')+'</label>'+
        '<input type="text" class="cal_u" data-i="'+i+'" value="'+esc(q.url||'')+'" placeholder="webcal://p…-caldav.icloud.com/published/2/…"></div>'+
    '</div></div></div>'; }).join('');
  box.querySelectorAll('.cal.xfold').forEach(r=>xfoldBind(r, CAL_OPEN, +r.dataset.i));
  // Eingaben laufen in die Arbeitskopie, ohne die Liste neu zu zeichnen (das
  // wuerde den Cursor aus dem Feld werfen).
  box.querySelectorAll('.cal_n').forEach(inp=>inp.oninput=()=>{
    const i=+inp.dataset.i; CALS[i].name=inp.value; CAL_DIRTY=true;
    const n=box.querySelector('.cal[data-i="'+i+'"] .caln');
    if(n) n.textContent=inp.value.trim()||(T('Kalender')+' '+(i+1));
  });
  box.querySelectorAll('.cal_u').forEach(inp=>inp.oninput=()=>{
    const i=+inp.dataset.i; CALS[i].url=inp.value; CAL_DIRTY=true;
    // Der Status haengt am Schluessel der ALTEN URL. Bleibt er stehen, behauptet
    // die Zeile weiter "geladen · 14 Termine" fuer einen Kalender, der so gar
    // nicht mehr eingetragen ist.
    CALS[i].key='';
    const st=box.querySelector('.cal[data-i="'+i+'"] .calst');
    if(st) st.remove();
  });
  box.querySelectorAll('.cal_c').forEach(inp=>inp.oninput=()=>{
    const i=+inp.dataset.i; CALS[i].color=inp.value; CAL_DIRTY=true;
    const d=box.querySelector('.cal[data-i="'+i+'"] .caldot');
    if(d) d.style.background=inp.value;
  });
  box.querySelectorAll('[data-caldel]').forEach(b=>b.onclick=()=>{
    const i=+b.dataset.caldel, gone=CALS.splice(i,1)[0]; calShift(i,-1); CAL_DIRTY=true; renderCals();
    snack(T('Kalender „{n}“ entfernt. Wirksam nach dem Speichern.').replace('{n}',(gone&&(gone.name||gone.url))||''), ()=>{ CALS.splice(i,0,gone); calShift(i,1); CAL_DIRTY=true; renderCals(); sectDirty('cal'); });
  });
}
// Erste noch freie Farbe der Palette. Ueber die Listenlaenge zu gehen waere
// falsch: nach dem Loeschen einer Zeile bekaeme die naechste neue die Farbe
// einer bestehenden.
function freieFarbe(){
  const vergeben=new Set(CALS.map(q=>(q.color||'').toLowerCase()));
  return CAL_PALETTE.find(c=>!vergeben.has(c.toLowerCase()))
      || CAL_PALETTE[CALS.length%CAL_PALETTE.length];
}
if($('#cal_add')) $('#cal_add').onclick=()=>{
  if(CALS.length>=CAL_MAX){ flash($('#cal_toast'),T('Es sind höchstens {max} Kalender möglich.').replace('{max}',CAL_MAX),false); return; }
  CAL_DIRTY=true;
  CALS.push({name:'',url:'',color:freieFarbe(),key:''});
  renderCals();
  const felder=$('#cal_list').querySelectorAll('.cal_n');
  if(felder.length) felder[felder.length-1].focus();
};

// Geraete-Logs (System -> Diagnose): alle per adb erreichbaren Geraete
async function devLogDownload(name, ip, toast){
  flash(toast, T('Lese Geräteprotokoll per adb (bis zu 1 Minute). Halte in den nächsten 10 s die Hand ans Gerät und nimm sie wieder weg (Test des Näherungssensors).'), true);
  try{ const r=await fetch('/api/device/adblog?device='+encodeURIComponent(name)+'&ip='+encodeURIComponent(ip||''));
    if((r.headers.get('Content-Type')||'').indexOf('text/plain')===0){
      const blob=await r.blob(), m=/filename="([^"]+)"/.exec(r.headers.get('Content-Disposition')||'');
      const a=document.createElement('a'); a.href=URL.createObjectURL(blob); a.download=m?m[1]:'geraet.log'; document.body.appendChild(a); a.click();
      setTimeout(()=>{ URL.revokeObjectURL(a.href); a.remove(); },1000);
      flash(toast, T('Protokoll von')+' '+name+' '+T('heruntergeladen'), true);
    } else { const j=await r.json(); flashErr(toast,T('Protokoll holen fehlgeschlagen.'),j); }
  }catch(e){ flashErr(toast,T('Protokoll holen fehlgeschlagen.'),e); }
}
function renderDiagDevices(){
  const box=$('#dg_devs'); if(!box) return;
  const devs=((LAST_DEVS&&LAST_DEVS.devices)||[]).filter(d=>(d.caps||[]).indexOf('reboot')>=0);
  const html=devs.length ? devSort(devs).map(d=>'<div class="dgdev"><i class="sdot'+(d.online?' on':devReconnecting(d)?' wait':'')+'"></i><b>'+esc(d.name)+'</b>'+
      '<small>'+esc((d.detected&&d.detected.ip)||d.ip||'')+'</small><button class="btn sm ghost" data-dglog="'+esc(d.name)+'">'+T('Protokoll holen')+'</button></div>').join('')
    : '<p class="hint">'+T('Kein Gerät mit adb gefunden. Android-Geräte erscheinen hier, sobald der Gerätetyp gesetzt ist (Geräte → Alle Geräte) und adb über WLAN läuft.')+'</p>';
  if(box._h===html) return;   // Abfrage alle 6 s: unveraendert -> kein Neuaufbau/Neubinden
  box._h=html; box.innerHTML=html;
  box.querySelectorAll('[data-dglog]').forEach(b=>b.onclick=()=>{ const d=devs.find(x=>x.name===b.dataset.dglog)||{};
    devLogDownload(d.name, (d.detected&&d.detected.ip)||d.ip||'', $('#dg_devtoast')); });
}
// Diagnose-Log (System): an/aus, Groesse, Herunterladen, Loeschen
const dgFmt=b=>b<1024?b+' B':b<1048576?(b/1024).toFixed(0)+' KB':(b/1048576).toFixed(1).replace('.',',')+' MB';
const dgShow=j=>{ if(!j||!j.ok) return; if(!SECT_DIRTY.has('dg')) $('#dg_on').checked=!!j.on;   // ungespeicherten Schalter nicht zuruecksetzen
  $('#dg_size').textContent=T('Speicher')+': '+dgFmt(j.size||0)+' '+T('von max.')+' '+dgFmt(j.max||0)+(j.on?' · '+T('läuft'):''); };
async function dgLoad(){ try{ dgShow(await (await fetch('/api/settings/diag')).json()); }catch(e){} }
$('#dg_save').onclick=async()=>{
  try{ const r=await fetch('/api/settings/diag',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({on:$('#dg_on').checked})});
    const j=await r.json(); if(j.ok){ dgShow(j); flash($('#dg_toast'),T('Gespeichert'),true); } else flashErr($('#dg_toast'),T('Speichern fehlgeschlagen.'),j);
  }catch(e){ flashErr($('#dg_toast'),T('Speichern fehlgeschlagen.'),e); } };
$('#dg_dl').onclick=()=>{ location.href='/api/settings/diag/download'; setTimeout(dgLoad,1500); };
$('#dg_clear').onclick=async()=>{ if(!(await dlgAsk(T('Server-Protokoll löschen?'),T('Das lässt sich nicht rückgängig machen.'),T('Löschen'),true))) return;
  try{ const j=await (await fetch('/api/settings/diag/clear',{method:'POST'})).json(); dgShow(j); flash($('#dg_toast'),T('Gelöscht'),true); }catch(e){ flashErr($('#dg_toast'),T('Löschen fehlgeschlagen.'),e); } };
dgLoad();

$('#wx_save').onclick=async()=>{
  const body={lat:$('#cal_lat').value.trim(), lon:$('#cal_lon').value.trim()};
  if(!$('#wx_omrow').hidden) body.om=$('#wx_om').checked;   // Open-Meteo nur ohne Loxone-Wetterdienst
  try{ const r=await fetch('/api/settings/weather',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const j=await r.json(); if(j.ok){ flash($('#wx_toast'),T('Gespeichert'),true); setTimeout(()=>loadSettings(),2500); } else flashErr($('#wx_toast'),T('Speichern fehlgeschlagen.'),j);
  }catch(e){ flashErr($('#wx_toast'),T('Speichern fehlgeschlagen.'),e); }
};
$('#cal_save').onclick=async()=>{
  const body={
    name:$('#cal_name').value.trim(),
    sources:CALS.filter(q=>(q.url||'').trim()).map(q=>({name:(q.name||'').trim(),url:q.url.trim(),color:q.color||''})),
    holiday_url:($('#cal_holurl')?$('#cal_holurl').value.trim():''),
    colors:($('#cal_colors')?$('#cal_colors').checked:true),
    sv_events:parseInt($('#cal_svevents')&&$('#cal_svevents').value)||3,
    days:parseInt($('#cal_days').value)||14,
    screensaverIntercom:''};   // frueher "Fenster zur Aussenwelt" - jetzt Kamera-Widget im Dashboard
  $('#cal_save').disabled=true;
  try{
    const r=await fetch('/api/settings/calendar',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const j=await r.json();
    if(j.ok){ flash($('#cal_toast'),T('Gespeichert'),true);
      CAL_DIRTY=false;    // Liste ist jetzt der Serverstand
      // Kurz warten, damit der Server einmal frisch geladen hat, dann Status zeigen.
      setTimeout(loadSettings,1500); }
    else flashErr($('#cal_toast'),T('Speichern fehlgeschlagen.'),j);
  }catch(e){ flashErr($('#cal_toast'),T('Speichern fehlgeschlagen.'),e); }
  $('#cal_save').disabled=false;
};

// ---- Panels (alle Anzeigegeraete: Agent, Kiosk-App, Browser) ----
let PANEL_IDS=[];
// Waehlbare Panels: Stand dieser Seite (auch gerade angelegte), vor dem Laden die Liste vom Server
function panelIds(){ const l=Object.keys(PANELS||{}).filter(pOwn); return l.length?l:PANEL_IDS.slice(); }
let DEV={};            // Panel-Name -> {auto, modes:[[modus,profil],...], display}  (Arbeitskopie)
const DEV_OPEN=new Set(), DEV_NEW=new Set();   // aufgeklappte / neu erkannte Geraete (Sitzung)
let DEV_POLLED=false;   // erst ab dem 2. Abruf gilt ein Name als "neu erkannt"
let KNOWN_NAMES=[];    // bisher gesehene Geraetenamen (Agent ODER Browser ?device=)
let DEVICE_IPS={};     // Geraetename -> zuletzt gesehene IP (Vorbelegung Display-Treiber)
let PASS_ZIEL={};      // Geraetename -> {driver, host}, fuer das der Server ein Display-Kennwort hat
// Das Kennwort selbst bekommt der Konfigurator nie, nur hasPass (wie beim Miniserver).
function passZielLesen(devices){
  PASS_ZIEL={};
  Object.entries(devices||{}).forEach(([name,d])=>{
    if(d && d.display && d.display.hasPass) PASS_ZIEL[name]={driver:d.display.driver, host:d.display.host};
  });
}
async function loadPanelIds(){
  try{
    const r=await fetch('/api/meta'); const m=await r.json();
    PANEL_IDS=Object.keys(m.panels||{});
    passZielLesen(m.devices);
    DEV={};
    Object.entries(m.devices||{}).forEach(([name,d])=>{
      DEV[name]={auto:d.auto!==false, modes:Object.entries(d.modes||{}), display:d.display||null,
                 model:d.model||'', fully:!!d.fully, nrestart:d.nrestart, scale:(d.scale===undefined?'':d.scale), prefs:d.prefs||{}};
    });
  }catch(e){ PANEL_IDS=[]; }
}
const TYPE_LABEL={agent:'Agent', tbview:'TbViewer', browser:'Browser'};
// Kurz getrennt (Server-Neustart, Seite laedt neu - schwache Panels brauchen 30-40 s):
// innerhalb von 2 min "verbindet …" statt sofort "offline".
function devReconnecting(d){ if(!d||d.online) return false;
  const last=Math.max(d.lastSeen||0, (d.detected&&d.detected.last)||0);
  return last>0 && (Date.now()/1000-last)<120; }
const DEV_LV={};   // je Geraet: {installed, bundled} - Launcher-Version (per adb gelesen)
// TbViewer-Block der Geraetekarte: eine Statuszeile + eine Hauptaktion (+ kleine Nebenaktion)
const TBV_ST={};   // je Geraet: {busy, msg, ok} - Fortschritt/Ergebnis der letzten Aktion
function tbvState(name,tbOn){ const v=DEV_LV[name];
  if(!v) return {k:'unknown'};
  if(!v.installed) return {k:'none'};
  const nm=v.installedName||String(v.installed);
  if(v.bundled>v.installed) return {k:'old', nm};
  return {k:tbOn?'active':'inactive', nm}; }
function tbvHTML(name,tbOn){
  const st=tbvState(name,tbOn), x=TBV_ST[name]||{}, busy=!!x.busy;
  let txt, main, mainLbl, side='';
  if(st.k==='none'){ txt=T('TbViewer ist nicht installiert'); mainLbl=T('TbViewer installieren'); }
  else if(st.k==='old'){ txt=T('TbViewer')+' '+st.nm+' '+T('installiert. Update verfügbar.'); mainLbl=T('Update installieren'); }
  else if(st.k==='active'){ txt=T('TbViewer')+' '+st.nm+' '+T('installiert und aktiv'); side=T('Erneut installieren'); }
  else if(st.k==='inactive'){ txt=T('TbViewer')+' '+st.nm+' '+T('installiert, aber nicht als Panel-Anzeige aktiv'); mainLbl=T('Als Panel-Anzeige einrichten'); }
  else { txt=T('TbViewer: Status unbekannt. Das Gerät ist per adb nicht erreichbar.'); mainLbl=T('TbViewer installieren'); }
  const dis=busy?' disabled':'';
  const hint=st.k==='unknown'?'<div class="dhint">'+T('Voraussetzung: ADB über WLAN ist am Gerät eingeschaltet und für diesen Server freigegeben.')+'</div>':'';
  return '<div class="tbv" data-tbon="'+(tbOn?1:0)+'"><div class="tbv_st tbv_'+st.k+'">'+txt+'</div>'+
    (mainLbl?'<div class="drow"><button class="btn sm tbv_main" data-act="launcher" data-tbmode="'+st.k+'"'+dis+'>'+mainLbl+'</button></div>':'')+
    (side?'<div class="drow"><button class="btn sm ghost tbv_side" data-act="launcher" data-tbmode="again"'+dis+'>'+side+'</button></div>':'')+
    hint+'<div class="dhint tbv_msg'+(x.ok===false?' bad':'')+'" role="status">'+esc(x.msg||'')+'</div></div>'; }
function tbvRefresh(name){
  const g=[...document.querySelectorAll('#dev_list .gd')].find(x=>x.dataset.name===name); if(!g) return;
  const el=g.querySelector('.tbv'); if(!el) return;
  const tmp=document.createElement('div'); tmp.innerHTML=tbvHTML(name, el.dataset.tbon==='1');
  el.replaceWith(tmp.firstChild);
}
async function devLauncherVer(row){
  const name=row.dataset.name;
  try{ const j=await postJson('/api/panel/launcher/version',{device:name, ip:row.dataset.devip||''});
    if(!j.ok){ delete DEV_LV[name]; }   // adb nicht erreichbar -> Status unbekannt
    else DEV_LV[name]={installed:j.installed||0, bundled:j.bundled||0, installedName:j.installedName||''};
  }catch(e){ delete DEV_LV[name]; }
  tbvRefresh(name);
}
function anonRow(a, typed){
  const info=[a.ip, a.kiosk==='tbview'?'TbViewer':T('Browser'), a.profile?(T('Panel')+' '+a.profile):''].filter(Boolean).join(' · ');
  return '<div class="ag" data-anon="'+esc(a.ip)+'">'+
    '<span class="dot on"></span><span class="agn">'+T('Ohne Namen')+'</span>'+
    '<span class="agip">'+esc(info)+'</span><span class="sp"></span>'+
    '<input type="text" class="anname" placeholder="'+T('Gerätename')+'" value="'+esc(typed||'')+'" style="max-width:180px">'+
    '<button class="btn sm" data-act="name">'+T('Namen vergeben')+'</button></div>';
}
let LAST_DEVS=null;
async function postJson(url, body){
  const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  return r.json();
}
async function deviceAction(act, name, ip, panel, devip, tbmode){
  try{
    let j;
    if(act==='start'||act==='reload'||act==='stop') j=await postJson('/api/agent/command',{ip,action:act,panel});
    else if(act==='switch') j=await postJson('/api/device/switch',{device:name,panel});
    else if(act==='testtone') j=await postJson('/api/testtone',{device:name});
    else if(act==='wsreload') j=await postJson('/api/reload',{device:name});
    else if(act==='dispoff') j=await postJson('/api/display',{device:name,on:false});
    else if(act==='dispon') j=await postJson('/api/display',{device:name,on:true});
    else if(act==='launcher'){
      const shelly=/^shelly/.test((DEV[name]||{}).model||'');
      const mode=tbmode||'none';
      const setOnly=mode==='inactive';
      if(!setOnly && !(await dlgAsk((mode==='old'?T('TbViewer auf „{n}“ aktualisieren?'):mode==='again'?T('TbViewer auf „{n}“ erneut installieren?'):T('TbViewer auf „{n}“ installieren?')).replace('{n}',name),
        T('Das Gerät startet dabei kurz neu.')+'\n'+
        T('Voraussetzung: ADB über WLAN (Port 5555) ist eingeschaltet. Beim ersten Mal fragt das Gerät „USB-Debugging zulassen?“. Bestätige mit „Immer erlauben“ und starte die Aktion noch einmal.'),
        mode==='old'?T('Aktualisieren'):T('Installieren')))) return;
      if(!devip){ TBV_ST[name]={busy:false,ok:false,msg:T('IP-Adresse des Geräts unbekannt. Öffne das Panel einmal am Gerät.')}; tbvRefresh(name); return; }
      const srv=npServerAddr();
      if(!srv){ TBV_ST[name]={busy:false,ok:false,msg:T('Du hast tilebert über localhost geöffnet. Trage unter „Gerät hinzufügen“ die Adresse des Servers im Heimnetz ein.')}; tbvRefresh(name); return; }
      TBV_ST[name]={busy:true,msg:setOnly?T('Richte die Anzeige ein …'):T('Installiere TbViewer …')}; tbvRefresh(name);
      try{ j=await postJson('/api/panel/launcher',{ip:devip, server:srv, panel:panel||'', device:shelly?'shelly':'android', name, display:'tbview'}); }
      catch(e){ j={ok:false,error:String(e)}; }
      TBV_ST[name]={busy:false, ok:!!j.ok, msg: j.ok ? T('TbViewer eingerichtet. Das Gerät startet neu.')
        : fehlerText(T('Einrichten fehlgeschlagen.'),j)+((j.steps||[]).length?' ('+j.steps.filter(x=>!x.ok).map(x=>x.step).join(', ')+')':'')};
      tbvRefresh(name);
      devLauncherVer({dataset:{name,devip:devip||''}});   // Zustand neu abfragen
      return; }
    else if(act==='adblog'){ await devLogDownload(name, devip||'', $('#ag_toast')); return; }
    else if(act==='devreboot'){
      if(!(await dlgAsk(T('Gerät neu starten?'),T('„{n}“ ist dabei etwa eine Minute nicht erreichbar.').replace('{n}',name),T('Neu starten')))) return;
      flash($('#ag_toast'), T('Verbinde per adb …'), true);
      j=await postJson('/api/kiosk/restart',{device:name, action:'reboot', ip:devip||''});
      if(j.ok) flash($('#ag_toast'),T('Gerät startet neu'),true); else flashErr($('#ag_toast'),T('Neustart fehlgeschlagen.'),j);
      return; }
    else return;
    const n=(j.sent!==undefined)?j.sent:j.reloaded;
    const ok=!!j.ok && (n===undefined || n>0);
    if(ok) flash($('#ag_toast'),T('Erledigt.')+(n!==undefined?' ('+n+' '+T(n===1?'Gerät':'Geräte')+')':''),true); else flashErr($('#ag_toast'),T('Aktion fehlgeschlagen.'),{error:j.error||(n===0?'nicht erreicht':'HTTP '+j.status)});
  }catch(e){ flashErr($('#ag_toast'),T('Aktion fehlgeschlagen.'),e); }
}
// ---- Betriebsmodus-Assistent ----
// Uebernommen aus LoxPanel (Lenardo1, PolyForm NC) und an diesen Fork angepasst.
// Gefuehrt: Geraete -> Modi -> Ansicht je Modus -> fertige Loxone-Adresse. Schreibt in
// dieselbe Struktur wie "Meine Geraete" (DEV[name].modes) und speichert ueber /api/devices.
const MZ_PRESETS=[
  {key:'anwesend',label:'Anwesend'},{key:'abwesend',label:'Abwesend'},
  {key:'gaeste',label:'Gäste'},{key:'putzen',label:'Putzen'},
  {key:'urlaub',label:'Urlaub'},{key:'nacht',label:'Nacht'}];
const MZ={devices:[],modes:[],step:0,benannt:''};
function mzKey(s){ return (s||'').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g,'').replace(/[^a-z0-9]+/g,''); }
const MZ_FLOW=['geraete','modi','zuordnung','fertig'];
function mzDevNames(){ return devSort(Array.from(new Set(KNOWN_NAMES.concat(Object.keys(DEV))))); }
function mzAnon(){ return ((LAST_DEVS||{}).anonymous)||[]; }
function mzCustom(){ return MZ.modes.filter(m=>!MZ_PRESETS.some(p=>p.key===m.key)); }
function mzOpen(){
  let ov=$('#mzOv');
  if(!ov){ ov=document.createElement('div'); ov.id='mzOv'; ov.className='wzov';
    ov.innerHTML='<div class="wzbox" role="dialog" aria-modal="true" aria-labelledby="mzHd">'+
      '<div class="wzhd"><b id="mzHd">'+T('Betriebsmodus-Assistent')+'</b><span class="wzstep" id="mzStep"></span>'+
      '<button class="wzx" id="mzX" type="button" aria-label="'+T('Schließen')+'">✕</button></div>'+
      '<div class="wzprog"><i id="mzProg"></i></div><div class="wzbody" id="mzBody"></div>'+
      '<div class="wzft"><button class="btn ghost" id="mzBack" type="button">← '+T('Zurück')+'</button>'+
      '<button class="btn" id="mzNext" type="button">'+T('Weiter')+' →</button></div></div>';
    document.body.appendChild(ov);
    $('#mzBack').onclick=()=>{ if(MZ.step>0){ MZ.step--; mzRender(); } };
    $('#mzNext').onclick=mzNext; $('#mzX').onclick=mzTryClose;
    ov.addEventListener('mousedown',e=>{ if(e.target===ov) mzTryClose(); });
    document.addEventListener('keydown',e=>{ if(e.key==='Escape'&&!$('#mzOv').hidden){ e.preventDefault(); mzTryClose(); } });
  }
  MZ.devices=[]; MZ.modes=[]; MZ.step=0; MZ.benannt='';
  // bestehende Modi der Geraete als Vorschlag uebernehmen
  ov.hidden=false; mzRender();
  // Browser-Zurueck schliesst den Assistenten (mit Rueckfrage, sobald etwas gewaehlt ist)
  MZ.h=dlgHist({alive:()=>!$('#mzOv').hidden, dirty:mzHasInput, close:mzHide,
    ask:()=>dlgAsk(T('Eingaben verwerfen?'),T('Deine Auswahl geht verloren.'),T('Verwerfen'),true,T('Weiter bearbeiten'))});
}
function mzHasInput(){ return MZ.devices.length>0||MZ.modes.length>0||MZ.step>0; }
function mzHide(){ MZ.h=null; const ov=$('#mzOv'); if(ov) ov.hidden=true; }
function mzClose(fn){ const h=MZ.h; if(h) h.leave(fn); else { mzHide(); if(fn) fn(); } }
function mzTryClose(){ if(MZ.h) MZ.h.tryClose(); else mzHide(); }
function mzRender(){
  const key=MZ_FLOW[MZ.step], b=$('#mzBody');
  $('#mzStep').textContent=T('Schritt')+' '+(MZ.step+1)+' / '+MZ_FLOW.length;
  $('#mzProg').style.width=((MZ.step+1)/MZ_FLOW.length*100)+'%';
  if(key==='geraete'){
    const names=mzDevNames(), anon=mzAnon();
    b.innerHTML='<p class="wzq">'+T('Für welche Geräte?')+'</p>'+
      (names.length?'<div class="mzchips">'+names.map(n=>'<button type="button" class="mzchip'+(MZ.devices.indexOf(n)>=0?' on':'')+'" data-mzdev="'+esc(n)+'">'+esc(n)+'</button>').join('')+'</div>'
        :(anon.length?'':'<div class="wznote">'+esc(T('Noch kein Gerät bekannt. Öffne das Panel einmal am Gerät mit ?device=<name> oder installiere den Agent.'))+'</div>'))+
      (anon.length?'<div class="wznote">'+T('Verbunden, aber ohne Namen. Vergib zuerst einen Namen, dann wähle das Gerät aus:')+'</div>'+anon.map(a=>
        '<div class="mzanon" data-mzanon="'+esc(a.ip)+'"><span class="agip">'+esc(a.ip)+'</span><input type="text" class="mzname" placeholder="'+T('Gerätename')+'">'+
        '<button type="button" class="btn ghost sm" data-mzname>'+T('Namen vergeben')+'</button></div>').join(''):'')+
      (MZ.benannt?'<div class="wznote">'+esc(T('Name vergeben. Das Gerät verbindet sich neu und erscheint gleich oben:')+' '+MZ.benannt)+'</div>':'')+
      '<div class="wznote">'+T('Die Zuordnung gilt für alle gewählten Geräte gleich. Feinabstimmung danach unter „Alle Geräte“.')+'</div>';
  } else if(key==='modi'){
    b.innerHTML='<p class="wzq">'+T('Welche Betriebsmodi?')+'</p><div class="mzopts">'+
      MZ_PRESETS.map(m=>{ const on=MZ.modes.some(x=>x.key===m.key);
        return '<button type="button" class="mzopt'+(on?' on':'')+'" data-mzmode="'+esc(m.key)+'" data-mzlabel="'+esc(m.label)+'"><b>'+esc(T(m.label))+'</b><span>'+T('Loxone sendet')+' <code>'+esc(m.key)+'</code></span></button>'; }).join('')+'</div>'+
      '<div class="mzadd"><div class="field"><label class="lbl">'+T('Eigener Modus')+'</label><input type="text" id="mzCustomIn" placeholder="'+T('z. B. Kino')+'"></div>'+
        '<button type="button" class="btn ghost" id="mzAdd">+ '+T('Modus hinzufügen')+'</button></div>'+
      (mzCustom().length?'<div class="mzchips">'+mzCustom().map(m=>'<span class="mzchip rmchip">'+esc(m.label)+'&nbsp;<code>'+esc(m.key)+'</code>'+rmBtn('data-mzdel="'+esc(m.key)+'"',m.label)+'</span>').join('')+'</div>':'');
  } else if(key==='zuordnung'){
    b.innerHTML='<p class="wzq">'+T('Welches Panel bei welchem Modus?')+'</p><div class="mztable">'+
      MZ.modes.map(m=>'<div class="mzrow"><span><b>'+esc(T(m.label))+'</b> <code>'+esc(m.key)+'</code></span>'+
        '<select class="mzprof" data-mzk="'+esc(m.key)+'"><option value="">'+T('nichts ändern')+'</option>'+
        panelIds().map(id=>'<option value="'+esc(id)+'"'+(m.profile===id?' selected':'')+'>'+esc((PANELS[id]||{}).title||id)+'</option>').join('')+'</select></div>').join('')+'</div>'+
      '<div class="wznote">'+T('Bei „nichts ändern“ schaltet dieser Modus die Geräte nicht um.')+'</div>';
  } else {
    const lines=MZ.modes.map(m=>'http://'+location.host+'/api/mode/'+m.key).join('\n');
    const zuo=MZ.modes.filter(m=>m.profile).map(m=>'<div class="mzrow"><span><b>'+esc(T(m.label))+'</b></span><b>→ '+esc((PANELS[m.profile]||{}).title||m.profile)+'</b></div>').join('')
      ||'<div class="wznote">'+T('Keine Zuordnung gewählt. Es würde nichts umgeschaltet.')+'</div>';
    b.innerHTML='<p class="wzq">'+T('Fertig. Jetzt in Loxone einrichten')+'</p>'+
      '<div class="wznote">'+T('Lege in Loxone Config je Betriebsmodus einen virtuellen HTTP-Ausgang mit dieser Adresse an. Am Ende steht der Modusname:')+'</div>'+
      '<pre class="cmdout" id="mzLines">'+esc(lines)+'</pre>'+
      '<button type="button" class="btn ghost sm" id="mzCopy">'+T('Adressen kopieren')+'</button>'+
      '<p class="wzq" style="margin-top:16px">'+T('Zuordnung')+'</p><div class="mztable">'+zuo+'</div>'+
      '<div class="wznote">'+T('Geräte:')+' <b>'+esc(MZ.devices.join(', ')||'—')+'</b>. '+T('„Übernehmen“ speichert das für alle gewählten Geräte.')+'</div>';
  }
  b.querySelectorAll('[data-mzdev]').forEach(el=>el.onclick=()=>{ const n=el.dataset.mzdev, i=MZ.devices.indexOf(n); if(i>=0) MZ.devices.splice(i,1); else MZ.devices.push(n); mzRender(); });
  b.querySelectorAll('[data-mzanon]').forEach(row=>{ const inp=row.querySelector('.mzname'), btn=row.querySelector('[data-mzname]');
    const go=async()=>{ const name=inp.value.trim(); if(!name){ inp.focus(); return; } btn.disabled=true;
      await nameDevice(row.dataset.mzanon,name); MZ.benannt=name; mzRender(); };
    btn.onclick=go; inp.onkeydown=e=>{ if(e.key==='Enter'){ e.preventDefault(); go(); } }; });
  b.querySelectorAll('[data-mzmode]').forEach(el=>el.onclick=()=>{ const k=el.dataset.mzmode, i=MZ.modes.findIndex(x=>x.key===k);
    if(i>=0) MZ.modes.splice(i,1); else MZ.modes.push({key:k,label:el.dataset.mzlabel,profile:mzGuess(k)}); mzRender(); });
  b.querySelectorAll('[data-mzdel]').forEach(el=>el.onclick=()=>{ const i=MZ.modes.findIndex(x=>x.key===el.dataset.mzdel); if(i>=0){ MZ.modes.splice(i,1); mzRender(); } });
  { const add=$('#mzAdd'), inp=$('#mzCustomIn');
    const go=()=>{ const lbl=(inp&&inp.value||'').trim(), k=mzKey(lbl); if(!k) return; if(!MZ.modes.some(x=>x.key===k)) MZ.modes.push({key:k,label:lbl,profile:mzGuess(k)}); mzRender(); };
    if(add) add.onclick=go; if(inp) inp.onkeydown=e=>{ if(e.key==='Enter'){ e.preventDefault(); go(); } }; }
  b.querySelectorAll('.mzprof').forEach(sel=>sel.onchange=()=>{ const m=MZ.modes.find(x=>x.key===sel.dataset.mzk); if(m) m.profile=sel.value; });
  { const cp=$('#mzCopy'); if(cp) cp.onclick=()=>{ copyText($('#mzLines').textContent).then(()=>snack(T('Adressen kopiert.')),()=>{}); }; }
  $('#mzBack').disabled=MZ.step===0;
  $('#mzNext').textContent=MZ.step===MZ_FLOW.length-1?T('Übernehmen'):T('Weiter')+' →';
  $('#mzNext').disabled=(key==='geraete'&&!MZ.devices.length)||(key==='modi'&&!MZ.modes.length);
}
// Vorbelegung: bisherige Zuordnung der gewaehlten Geraete fuer diesen Modus
function mzGuess(k){ for(const n of MZ.devices){ const hit=((DEV[n]||{}).modes||[]).find(([m])=>m===k); if(hit) return hit[1]; } return ''; }
function mzNext(){ if(MZ.step<MZ_FLOW.length-1){ MZ.step++; mzRender(); return; } mzApply(); }
// Neu benanntes Geraet: erscheint nach dem naechsten Abruf, gleich ausgewaehlt
function mzGeraeteNeu(){
  const ov=$('#mzOv'); if(!ov||ov.hidden||MZ_FLOW[MZ.step]!=='geraete') return;
  if(MZ.benannt && mzDevNames().indexOf(MZ.benannt)>=0){ if(MZ.devices.indexOf(MZ.benannt)<0) MZ.devices.push(MZ.benannt); MZ.benannt=''; }
  const b=$('#mzBody'); if(b&&b.contains(document.activeElement)&&document.activeElement.tagName==='INPUT') return;
  mzRender();
}
function mzApply(){
  gdReadDom();           // offene Aenderungen im Geraetedetail nicht verlieren
  MZ.devices.forEach(name=>{ const d=DEV[name]||(DEV[name]={auto:true,modes:[]});
    const map=new Map((d.modes||[]).filter(([m])=>m));
    MZ.modes.forEach(m=>{ if(m.profile) map.set(m.key,m.profile); else map.delete(m.key); });
    d.modes=Array.from(map.entries()); d.auto=true; });
  mzClose(()=>{ renderDevices(); $('#dev_save').click(); });   // speichert ueber /api/devices wie "Meine Geraete"
}
async function nameDevice(ip,name){
  if(!name){ snack(T('Name fehlt. Gib einen Namen ein.')); return; }
  try{
    const j=await postJson('/api/device/name',{ip,name});
    if(j.ok) snack(name); else snack(fehlerText(T('Namen vergeben fehlgeschlagen.'),j));
    if(document.activeElement) document.activeElement.blur();
    setTimeout(pollDevices,2500);   // Geraet verbindet sich mit Kennung neu
  }catch(e){ snack(fehlerText(T('Namen vergeben fehlgeschlagen.'),e)); }
}
async function pollDevices(){
  try{
    const r=await fetch('/api/devices'); const j=await r.json();
    LAST_DEVS=j; if(window.AG_DEEP){ window.AG_DEEP=false; if(agentsExist()&&rubric==='devices'&&getSub()!=='agents'){ devTabsSync(); navGo({r:'devices',k:'agents'}); } }
    if(rubric==='overview') renderOverview(); renderDiagDevices(); icRingRefresh();
    const names=(j.devices||[]).map(d=>d.name).filter(Boolean);
    (j.devices||[]).forEach(d=>{ if(d.ip) DEVICE_IPS[d.name]=d.ip; });
    const fresh=names.filter(n=>KNOWN_NAMES.indexOf(n)<0), isNew=fresh.length>0;
    if(DEV_POLLED) fresh.forEach(n=>{ DEV_NEW.add(n); DEV_OPEN.add(n); });
    DEV_POLLED=true;
    KNOWN_NAMES=Array.from(new Set(KNOWN_NAMES.concat(names)));
    if(isNew){ gdReadDom(); renderDevices(); }   // neues Panel -> Block ergaenzen (Eingaben behalten)
    renderDeviceList(j);
    if(typeof mzGeraeteNeu==='function') mzGeraeteNeu();   // Betriebsmodus-Assistent (ausgeblendet, Code bleibt)
  }catch(e){}
}

async function devRename(old, nw){
  nw=(nw||'').trim(); if(!nw||nw===old) return;
  try{ const r=await fetch('/api/device/rename',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({old,new:nw})}); const j=await r.json();
    if(!j.ok){ snack(fehlerText(T('Umbenennen fehlgeschlagen.'),j)); return; } }catch(e){ snack(fehlerText(T('Umbenennen fehlgeschlagen.'),e)); return; }
  if(DEV[old]){ DEV[nw]=DEV[old]; delete DEV[old]; }
  KNOWN_NAMES=KNOWN_NAMES.map(n=>n===old?nw:n);
  if(DEV_OPEN.delete(old)) DEV_OPEN.add(nw); DEV_NEW.delete(old);
  if(LAST_DEVS) (LAST_DEVS.devices||[]).forEach(d=>{ if(d.name===old) d.name=nw; });
  if(DEVP[old]){ DEVP[nw]=DEVP[old]; delete DEVP[old]; } if(DEVD[old]){ DEVD[nw]=DEVD[old]; delete DEVD[old]; }
  if(DEV_CUR===old){ DEV_CUR=nw; navHashWrite(); }
  renderDevices(); snack(T('Umbenannt in „{n}“.').replace('{n}',nw)); setTimeout(()=>pollDevices&&pollDevices(),1500);
}
// Gerät auf dem Server löschen: {ok} oder {ok:false, err} (err für fehlerText)
async function devDeleteNow(name){
  try{ const r=await fetch('/api/device/delete',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name})}); const j=await r.json();
    if(!j.ok&&j.error) return {ok:false,err:j};
    return {ok:true}; }catch(e){ return {ok:false,err:e}; }
}
function devDropLocal(name){
  delete DEV[name]; KNOWN_NAMES=KNOWN_NAMES.filter(n=>n!==name); DEV_OPEN.delete(name); DEV_NEW.delete(name); DEV_PEND.delete(name);
  if(LAST_DEVS) LAST_DEVS.devices=(LAST_DEVS.devices||[]).filter(d=>d.name!==name);
}
async function devDelete(name){
  if(!(await dlgAsk(T('Gerät entfernen?'),T('Typ, Einstellungen und Zoom von „{n}“ gehen verloren.').replace('{n}',name),T('Entfernen'),true))) return;
  const r=await devDeleteNow(name);
  if(!r.ok){ snack(fehlerText(T('Entfernen fehlgeschlagen.'),r.err)); return; }
  devDropLocal(name); delete DEVP[name]; delete DEVD[name];
  if(DEV_CUR===name) gdClose(true); else renderDevices();
  snack(T('Gerät „{n}“ entfernt.').replace('{n}',name)); setTimeout(()=>pollDevices&&pollDevices(),1500);
}
// ---- Offline-Geräte: Gruppierung und Aufräumen ----
const DEV_PEND=new Set();   // zum Entfernen vorgemerkt (10 s Rückgängig), noch nicht gelöscht
let DEV_SIG=null;   // Gruppierung der letzten Darstellung / Offline-Bereich offen (null = automatisch)
function devLive(n){ return ((LAST_DEVS||{}).devices||[]).find(d=>d.name===n); }
function devOnline(n){ const d=devLive(n); return !!d&&(!!d.online||devReconnecting(d)); }
// Einheitliche Reihenfolge jeder Geraeteliste: online (auch "verbindet …") oben, offline darunter, je alphabetisch. Eintraege: Namen oder Objekte mit .name.
function devSort(list){ const nm=x=>String(typeof x==='string'?x:(x&&x.name)||''), cmp=(a,b)=>nm(a).localeCompare(nm(b),undefined,{sensitivity:'base',numeric:true});
  return (list||[]).slice().sort((a,b)=>(devOnline(nm(b))-devOnline(nm(a)))||cmp(a,b)); }
function devNames(){ return Array.from(new Set(KNOWN_NAMES.concat(Object.keys(DEV)))).filter(n=>!DEV_PEND.has(n)); }
// zuletzt gesehen (Sekunden) oder 0, wenn unbekannt
function devLastSeen(n){ const d=devLive(n); return d?Math.max(d.lastSeen||0,(d.detected&&d.detected.last)||0):0; }
// ganze Tage seit dem letzten Mal, nur für Geräte, die nicht online sind und deren Zeitpunkt bekannt ist; sonst -1
// Auto-Erkennung: Steckbrief, den das Geraet beim Verbinden gemeldet hat
function devDetHTML(name,model){
  const live=((LAST_DEVS||{}).devices||[]).find(x=>x.name===name), d=live&&live.detected;
  if(!d) return '';
  const ago=t=>{ if(!t) return ''; const m=Math.round((Date.now()/1000-t)/60); return m<2?T('gerade eben'):m<60?m+' min':m<1440?Math.round(m/60)+' h':Math.round(m/1440)+' '+T('Tage'); };
  const chips=[d.hw, d.os, d.browser, d.screen&&(T('Bildschirm')+' '+d.screen), d.view&&(T('Fenster')+' '+d.view),
    d.cores?d.cores+' '+T('Kerne'):'', d.mem?d.mem+' GB':'', d.touch?T('Touch'):'', d.pwa?T('als App'):''].filter(Boolean);
  const gm=((META||{}).deviceModels||[]).find(m=>m.key===d.guess);
  const sug=(gm&&d.guess!==model)?'<button type="button" class="minibtn ddetuse" data-guess="'+esc(d.guess)+'">'+T('Als')+' „'+esc(T(gm.label))+'“ '+T('übernehmen')+'</button>':'';
  return '<div class="ddetbox"><div class="ddeth"><b>'+T('Automatisch erkannt')+'</b><small>'+(d.ip?'IP '+esc(d.ip)+' · ':'')+T('zuletzt')+' '+ago(d.last)+'</small></div>'+
    '<div class="ddetchips">'+chips.map(c=>'<span>'+esc(c)+'</span>').join('')+'</div>'+
    '<div class="ddetid" title="'+T('Feste Geräte-ID. Bleibt gleich, auch wenn sich die IP-Adresse ändert.')+'">ID '+esc(d.uid)+(d.mac?' · MAC '+esc(d.mac):'')+'</div>'+sug+'</div>';
}
// Hinweise je Geraetetyp (vom Server, DEVICE_MODELS.tips) + Abgleich mit dem
// gerade gezeigten Profil: 2-Panel-Geraet mit 1-Panel-Profil (oder umgekehrt)
function devTipsHTML(name,mo){
  if(!mo) return '';
  const live=((LAST_DEVS||{}).devices||[]).find(x=>x.name===name), prof=live&&live.profile, P=prof&&PANELS[prof];
  let warn='';
  if(P&&mo.panes){ const ui=P.ui||{}, one=ui.split===false&&!ui.phone;
    if(mo.panes===2&&one) warn=T('Zeigt gerade Panel „')+esc(P.title||prof)+T('“ mit einer Hälfte. Dieses Gerät hat zwei Hälften und braucht das Format „Zwei Hälften“.');
    if(mo.panes===1&&!one&&!ui.phone) warn=T('Zeigt gerade Panel „')+esc(P.title||prof)+T('“ mit zwei Hälften. Dieses Gerät hat eine Hälfte und braucht das Format „Eine Hälfte“.'); }
  const tips=(mo.tips||[]);
  if(!tips.length&&!warn) return '';
  return '<div class="dtip"><b>'+T('Tipps für')+' '+esc(T(mo.label))+'</b>'+
    (warn?'<p class="dwarn">'+warn+'</p>':'')+
    '<ul>'+tips.map(t=>'<li>'+esc(T(t))+'</li>').join('')+'</ul></div>';
}
// Zoom je Geraet: '' = Vorgabe des Geraetetyps (Tablet/iPad: auto), off, auto, Faktor
function devScaleOpts(cur,mo){
  const def=(mo&&mo.scale==='auto')?T('Automatisch'):T('Aus');
  cur=(cur===undefined||cur===null)?'':String(cur);
  return [['',T('Wie Gerätetyp')+' ('+def+')'],['off',T('Aus (feste Größe)')],['auto',T('Automatisch (Bildschirm füllen)')],
    ['1.1','110 %'],['1.25','125 %'],['1.5','150 %'],['2','200 %']]
    .map(([v,l])=>'<option value="'+v+'"'+(v===cur?' selected':'')+'>'+esc(l)+'</option>').join('');
}
const DRIVER_PORT={wallpanel:2971};
// Leeres Kennwortfeld: Der Server behaelt das gespeicherte Kennwort nur fuer
// dasselbe Ziel (Treiber und Host). Dieselbe Regel hier, damit der Platzhalter
// sagt, was beim Speichern passiert.
function pwHinweis(name, drv, host){
  const z=PASS_ZIEL[name];
  return (z && z.driver===drv && z.host===String(host||'').trim()) ? T('Leer lassen, um das Passwort zu behalten') : T('Passwort');
}
// ... fuer eine Zeile nach Treiber und Host, wie sie gerade im Formular stehen
function pwHinweisZeigen(row){
  row.querySelector('.dd_pw').placeholder=pwHinweis(row.dataset.name, row.querySelector('.dd_drv').value, row.querySelector('.dd_host').value);
}
function displayRow(disp, name){
  const x=disp||{driver:'',host:'',port:'',password:''};   // password: nur selbst Eingetipptes
  // Nur mit WallPanel noetig - daher eingeklappt, offen nur wenn eingerichtet
  return '<details class="ddwrap"'+(x.driver?' open':'')+'><summary>'+T('Erweitert: Display-Steuerung (externer Treiber)')+'</summary>'+
    '<div class="ddrow" style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin:8px 0 2px">'+
    '<select class="dd_drv"><option value="">'+T('keine (nur über die Seite)')+'</option>'+
      '<option value="wallpanel"'+(x.driver==='wallpanel'?' selected':'')+'>WallPanel (HTTP)</option></select>'+
    '<input type="text" class="dd_host" placeholder="IP" value="'+esc(x.host||'')+'" style="width:130px">'+
    '<input type="text" class="dd_port" placeholder="Port" value="'+esc(x.port||'')+'" style="width:70px">'+
    '<input class="dd_pw" type="password" placeholder="'+pwHinweis(name, x.driver, x.host)+'" value="'+esc(x.password||'')+'" style="width:140px" autocomplete="new-password">'+
  '</div><p class="hint" style="margin:4px 0 0">'+T('Ohne Treiber „keine“ wählen. Dann schaltet das Panel das Display selbst.')+'</p></details>';
}
// ---- Geraete: Liste und Detailseite ----
// Liste: Geraet · Typ · Panel · Status, Klick oeffnet die Detailseite (#devices:list:<name>).
// Detail: Panel, Toene, Nachts, Display, Erweitert. Einstellungen laufen ueber /api/device/prefs
// (Teil-Aenderung, null = Standard), der Rest (Typ, Zoom, Display-Treiber) ueber /api/devices.
let DEV_CUR='';            // Detailseite: Geraetename, '' = Liste
const DEVP={};             // je Geraet: Antwort von GET /api/device/prefs {prefs,caps,std,effective}
const DEVD={};             // je Geraet: ungespeicherte Aenderungen {schluessel: wert | null (= Standard)}
let GD_ADV=false, GD_SIG='', AG_SHOWN=false;
const GD_TRY=new Set();    // TbViewer-Version einmal je Sitzung per adb lesen
const GD_SOUNDS=[['ring','Klingel'],['alarm','Alarm'],['wake','Wecker'],['notify','Hinweis'],['touch','Tipp']];
function gdLive(n){ return devLive(n)||{}; }
function gdModelKey(n){ const l=gdLive(n); return (DEV[n]||{}).model||(l.detected&&l.detected.guess)||''; }
function gdModelObj(k){ return ((META||{}).deviceModels||[]).find(m=>m.key===k); }
function gdTypeLabel(n){ const m=gdModelObj(gdModelKey(n)); if(m) return T(m.label).split(' / ')[0].split(' (')[0];
  const l=gdLive(n); return l.type?T(TYPE_LABEL[l.type]||'Browser'):'–'; }
function gdIsTb(n){ const l=gdLive(n); return l.type==='tbview'||l.kiosk_last==='tbview'; }
function gdAgo(n){ const t=devLastSeen(n); if(!t) return '';
  const s=Date.now()/1000-t, m=Math.round(s/60);
  if(m<2) return T('gerade eben'); if(m<60) return T('{n} Min.').replace('{n}',m);
  const h=Math.round(m/60); if(h<48) return T('{n} Std.').replace('{n}',h);
  const d=Math.floor(s/86400); return d===1?T('1 Tag'):T('{n} Tagen').replace('{n}',d); }
function gdAlarmOff(n){ const p=(DEV[n]||{}).prefs||{}, a=(p.sources||{}).alarm;
  return (p.sound||{}).alarm===false||(Array.isArray(a)&&!a.length); }
// Status in der Liste: nur online, offline seit …, gelb Update, rot Alarm aus
function gdStatus(n){
  const d=gdLive(n), up=!!d.online, rc=devReconnecting(d), p=[];
  if(gdAlarmOff(n)) p.push('<span class="gs bad">'+T('Alarm aus')+'</span>');
  if(up&&d.tbold) p.push('<span class="gs warn">'+T('Update')+'</span>');
  if(!p.length){ const ago=gdAgo(n);
    p.push(up?'<span class="gs ok">'+T('online')+'</span>':rc?'<span class="gs off">'+T('verbindet …')+'</span>'
      :'<span class="gs off">'+(ago?T('offline seit')+' '+esc(ago):T('offline'))+'</span>'); }
  return p.join(' ');
}
// Offline-Bereich der Geraeteliste: auf/zu merkt sich der Browser (Standard zu)
const GD_OFF_KEY='lp_gd_off_open';
function gdOffOpen(){ try{ return localStorage.getItem(GD_OFF_KEY)==='1'; }catch(e){ return false; } }
function gdOffSave(o){ try{ localStorage.setItem(GD_OFF_KEY,o?'1':'0'); }catch(e){} }
function gdRowHTML(n){
  const d=gdLive(n), up=!!d.online, rc=devReconnecting(d), pn=gdPanelTitle(d.profile||(((DEV[n]||{}).prefs||{}).panel)||'');
  return '<button type="button" class="gdrow'+(devOnline(n)?'':' off')+'" data-name="'+esc(n)+'"><i class="sdot'+(up?' on':rc?' wait':'')+'"></i>'+
    '<b class="gdn">'+esc(n)+'</b><span class="gdt">'+esc(gdTypeLabel(n))+'</span><span class="gdp">'+(pn?esc(pn):'–')+'</span>'+
    '<span class="gst">'+gdStatus(n)+'</span><span class="gdc" aria-hidden="true">›</span></button>';
}
function gdListHTML(names){
  const on=devSort(names.filter(devOnline)), off=devSort(names.filter(n=>!devOnline(n))), open=gdOffOpen();
  return '<div class="card gdlistcard"><div class="gdhd" aria-hidden="true"><span></span><span>'+T('Gerät')+'</span><span>'+T('Typ')+'</span><span>'+T('Panel')+'</span><span>'+T('Status')+'</span><span></span></div>'+
    on.map(gdRowHTML).join('')+
    (off.length?'<button type="button" class="gdoffh" aria-expanded="'+open+'" aria-controls="gdoff"><span class="gdoffc" aria-hidden="true">›</span>'+T('Offline')+' ('+off.length+')</button>'+
      '<div id="gdoff" class="gdoff"'+(open?'':' hidden')+'>'+off.map(gdRowHTML).join('')+'</div>':'')+'</div>';
}
function gdSig(){ return devNames().sort().map(n=>[n,devOnline(n)?1:0,gdTypeLabel(n),gdLive(n).profile||'',gdStatus(n)].join('~')).join('|'); }
// Werte: ungespeicherte Aenderung > gespeicherter Stand; Standard = Wert ohne Geraete-Aenderung
function gdVal(n,k){ const d=DEVD[n]||{}, P=DEVP[n]||{};
  if(k in d) return d[k]===null?(k==='panel'?'':(P.std||{})[k]):d[k];
  const e=(P.effective||{})[k]; return e?e.value:undefined; }
function gdChg(n,k){ const d=DEVD[n]||{}; if(k in d) return d[k]!==null; const e=((DEVP[n]||{}).effective||{})[k]; return !!e&&e.src==='geändert'; }
function gdStd(n,k){ return ((DEVP[n]||{}).std||{})[k]; }
function gdOpts(vals,cur,fmt){ const a=vals.slice(); if(cur!=null&&a.indexOf(cur)<0) a.push(cur);
  a.sort((x,y)=>(x||1e9)-(y||1e9));
  return a.map(v=>'<option value="'+v+'"'+(v===cur?' selected':'')+'>'+esc(fmt(v))+'</option>').join(''); }
const gdPanelTitle=id=>id?(((PANELS||{})[id]||{}).title||id):'';
const gdPct=v=>v+' %', gdRestPct=v=>T('auf {n} %').replace('{n}',v), gdSec=v=>v===0?T('nie'):v+' s';
function gdHTML(n){
  const l=gdLive(n), P=DEVP[n], d=DEV[n]||{auto:true,modes:[]}, up=!!l.online, rc=devReconnecting(l);
  const mk=gdModelKey(n), mo=gdModelObj(mk), models=(META||{}).deviceModels||[];
  const phone=mk==='phone', tb=gdIsTb(n), caps=(P&&P.caps)||{}, has=c=>(l.caps||[]).indexOf(c)>=0;
  const pres=!!(caps.prox||caps.light), lite=!!caps.light, bri=lite||!!caps.win;   // TbViewer setzt die Fensterhelligkeit auch ohne Sensor
  const lv=DEV_LV[n], tbver=l.tbver||(lv&&lv.installedName)||'', tbold=!!l.tbold||(lv&&lv.bundled>lv.installed&&lv.installed>0);
  const stat=up?'<span class="gs ok">'+T('online')+'</span>':rc?'<span class="gs off">'+T('verbindet …')+'</span>':'<span class="gs off">'+(devLastSeen(n)?T('offline seit')+' '+esc(gdAgo(n)):T('offline'))+'</span>';
  const meta=[esc(gdTypeLabel(n))].concat(tb?['TbViewer'+(tbver?' '+esc(tbver):'')]:[]).concat(tbold?['<span class="gs warn">'+T('Update')+'</span>']:[]);
  let h='<button type="button" class="gdback">‹ '+T('Geräte')+'</button>'+
    '<div class="gdhead"><h2>'+esc(n)+'</h2><i class="sdot'+(up?' on':rc?' wait':'')+'"></i>'+stat+
      '<button type="button" class="gdlink gdrnb">'+T('Umbenennen')+'</button></div>'+
    '<div class="gdrn" hidden><input type="text" class="gdrn_in" data-live="1" maxlength="60" value="'+esc(n)+'" aria-label="'+T('Gerätename')+'">'+
      '<button type="button" class="btn sm gdrn_go" data-live="1">'+T('Umbenennen')+'</button><button type="button" class="btn ghost sm gdrn_x">'+T('Abbrechen')+'</button></div>'+
    '<div class="gdmeta">'+meta.join(' · ')+' · <button type="button" class="gdlink gdtypb">'+T('Typ ändern')+'</button></div>'+
    '<div class="gdmodel" hidden><select class="dev_model" title="'+T('Welches Gerät ist das?')+'" aria-label="'+T('Gerätetyp')+'"><option value="">'+T('– Gerätetyp wählen –')+'</option>'+
      models.map(m=>'<option value="'+esc(m.key)+'"'+(m.key===d.model?' selected':'')+'>'+esc(T(m.label))+'</option>').join('')+'</select></div>'+
    (up||rc?'':'<p class="gdnote">'+T('Gerät offline. Änderungen gelten beim nächsten Verbinden.')+'</p>');
  if(!P) return '<div class="gd" data-name="'+esc(n)+'">'+h+'<div class="muted">'+T('Lade …')+'</div></div>';
  if(P.ok===false) return '<div class="gd" data-name="'+esc(n)+'">'+h+'<div class="muted">'+T('Einstellungen nicht verfügbar.')+'</div></div>';
  const gr=(lbl,sub,ctl)=>'<div class="gr"><div class="grl"><span>'+lbl+'</span>'+(sub?'<small>'+sub+'</small>':'')+'</div><div class="grc">'+ctl+'</div></div>';
  const sw=(k,on,t,lb)=>'<label class="gdsw"><input type="checkbox" data-gk="'+k+'" data-gt="'+(t||'bool')+'"'+(on?' checked':'')+' aria-label="'+esc(lb||k)+'"><i></i></label>';
  const rst=k=>'<button type="button" class="gdreset" data-gr="'+k+'" title="'+T('Auf Standard zurücksetzen')+'" aria-label="'+T('Auf Standard zurücksetzen')+'">↺</button>';
  const stdSub=k=>gdChg(n,k)?'<span class="gchg">'+T('geändert')+'</span> '+rst(k):T('Standard');
  const sel=(k,opts)=>'<select data-gk="'+k+'" data-gt="num">'+opts+'</select>';
  // Panel
  const pcur=(DEVD[n]&&'panel' in DEVD[n])?(DEVD[n].panel||''):(l.profile||(((P.prefs||{}).panel))||'');
  const ids=panelIds(); if(pcur&&ids.indexOf(pcur)<0) ids.push(pcur);
  h+='<div class="gdgrid"><div class="gdmain"><div class="gds"><h3>'+T('Panel')+'</h3>'+
    gr(T('Panel'),'','<select data-gk="panel" data-gt="str">'+(pcur?'':'<option value="" selected>'+T('(Standard)')+'</option>')+
      ids.map(id=>'<option value="'+esc(id)+'"'+(id===pcur?' selected':'')+'>'+esc(gdPanelTitle(id))+'</option>').join('')+'</select>')+'</div>';
  // Toene
  // Zeilen wie bei Effekte: Name, darunter Standard/geaendert und Reichweite, Schalter rechts
  h+='<div class="gds"><h3>'+T('Töne')+'</h3>'+GD_SOUNDS.filter(s=>(s[0]!=='touch'||tb)&&(s[0]!=='ring'||!l.reach||l.reach.intercoms!==0||gdChg(n,'sound.ring'))).map(([k,lb])=>{ const key='sound.'+k;
    return '<div class="gr gdtone"><div class="grl"><span>'+T(lb)+'</span><small>'+stdSub(key)+gdReach(l,k,n)+'</small></div><div class="grc">'+sw(key,gdVal(n,key)!==false,'bool',T(lb))+'</div></div>'; }).join('')+'</div>';
  // Nachts
  const nd=gdVal(n,'nightDim')||0;
  if(!phone||pres){ h+='<div class="gds"><h3>'+T('Nachts')+'</h3>';
    if(!phone) h+=gr(T('Abdunkeln'),stdSub('nightDim'),
      (nd>0?'<select data-gk="nightDim" data-gt="rest" aria-label="'+T('Helligkeit nachts')+'">'+gdOpts([10,20,25,30,35,40,50,60,70,80,90],100-nd,gdRestPct)+'</select>':'')+sw('nightDim',nd>0,'dimsw',T('Abdunkeln')));
    if(pres) h+=gr(T('Präsenzerkennung'),stdSub('prox')+(mo&&mo.shelly?' · '+T('Nachts startet das Video erst, wenn jemand kommt.'):''),sw('prox',gdVal(n,'prox')!==false,'bool',T('Präsenzerkennung')));
    h+='</div>'; }
  // Display
  if(bri){ const ab=gdVal(n,'autoBright')!==false;
    h+='<div class="gds"><h3>'+T('Display')+'</h3>'+gr(T('Helligkeit'),stdSub('autoBright'),
      '<div class="gdseg" role="group" aria-label="'+T('Helligkeit')+'"><button type="button" data-gk="autoBright" data-gv="1" class="'+(ab?'on':'')+'" aria-pressed="'+ab+'">'+T(lite?'Auto':'System')+'</button>'+
      '<button type="button" data-gk="autoBright" data-gv="0" class="'+(ab?'':'on')+'" aria-pressed="'+!ab+'">'+T('Fest')+'</button></div>');
    if(ab&&lite) h+=gr(T('Helligkeit min. / max.'),(gdChg(n,'brightMin')||gdChg(n,'brightMax'))?'<span class="gchg">'+T('geändert')+'</span> '+rst('brightMin')+rst('brightMax'):T('Standard'),
      sel('brightMin',gdOpts([5,10,20,30,40,50],gdVal(n,'brightMin'),gdPct))+' '+sel('brightMax',gdOpts([50,60,70,80,90,100],gdVal(n,'brightMax'),gdPct)));
    else if(!ab) h+=gr(T('Helligkeit fest'),gdChg(n,'brightFix')?'<span class="gchg">'+T('geändert')+'</span> '+rst('brightFix'):T('Standard'),sel('brightFix',gdOpts([20,40,60,70,80,90,100],gdVal(n,'brightFix'),gdPct)));
    h+='</div>'; }
  // Effekte (Typ-Vorgabe: schwache Wandpanels Animation "Mittel", ohne Kontrast)
  { const mv=gdVal(n,'motion')||'full';
    h+='<div class="gds gdfx"><h3>'+T('Effekte')+'</h3>'+
      gr(T('Animation'),stdSub('motion'),'<select data-gk="motion" data-gt="str" aria-label="'+T('Animation')+'">'+
        [['off','Keine'],['mid','Mittel'],['full','Viel']].map(([v,t])=>'<option value="'+v+'"'+(v===mv?' selected':'')+'>'+T(t)+'</option>').join('')+'</select>')+
      gr(T('Kontrast'),stdSub('contrast'),sw('contrast',gdVal(n,'contrast')===true,'bool',T('Kontrast')))+
      gr(T('Lichtszenen'),stdSub('sceneLight'),sw('sceneLight',gdVal(n,'sceneLight')===true,'bool',T('Lichtszenen')))+
      gr(T('Werte groß'),stdSub('bigValues'),sw('bigValues',gdVal(n,'bigValues')===true,'bool',T('Werte groß')))+
      gr(T('Animierte Symbole'),stdSub('iconAnim'),sw('iconAnim',gdVal(n,'iconAnim')!==false,'bool',T('Animierte Symbole')))+
      '<p class="gdnote">'+T('Mittel: nur Überblendungen. Kontrast: Schatten an Kacheln. Lichtszenen: Symbol in Lichtfarbe. Werte groß: Messwerte groß, je Kachel änderbar.')+'</p></div>'; }
  // Erweitert
  if(!phone){ const dd=d.display||null;
    h+='<details class="gdadv"'+(GD_ADV?' open':'')+'><summary>'+T('Erweitert: Zoom, Display-Treiber')+'</summary>'+
      gr(T('Zoom'),'','<select class="dev_scale">'+devScaleOpts(d.scale,mo)+'</select>')+
      '<div class="ddhost">'+displayRow(dd,n)+'</div>'+devDetHTML(n,d.model)+devTipsHTML(n,mo)+'</details>'; }
  h+='</div>';
  // rechts: Aktionen
  const agIp=l.agent?l.agent.ip:'', b=(act,lb,ex)=>'<button type="button" class="btn ghost" data-act="'+act+'"'+(ex||'')+'>'+lb+'</button>';
  let ac=b('testtone',T('Test-Ton'),up?'':' disabled');
  if(has('reboot')) ac+=b('devreboot',T('Neustart'),up?'':' disabled');
  if(up&&l.connections) ac+=b('wsreload',T('Panel neu laden'));
  if(has('reboot')) ac+=b('adblog',T('Protokoll holen'),up?'':' disabled');
  if(l.agent) ac+=b('start',T('Browser starten'))+b('reload',T('Browser neu laden'))+b('stop',T('Browser beenden'));
  if(d.display) ac+=b('dispoff',T('Display ausschalten'))+b('dispon',T('Display einschalten'));
  const dsrv=(l.detected&&l.detected.srv)||'', moved=!up&&!!l.detected&&dsrv!==location.host&&!npLocalHost(location.host);
  const ipbox='<div class="gds"><h3>'+T('Verbindung')+'</h3><div class="gdrn gdip"><input type="text" class="gdip_in" inputmode="decimal" autocomplete="off" placeholder="192.168.1.77" value="'+esc(l.ip||'')+'" aria-label="'+T('IP-Adresse des Geräts')+'">'+
    '<button type="button" class="btn sm ghost gdip_go">'+T('Adresse speichern')+'</button></div>'+
    '<p class="note">'+(l.ipLast?T('Zuletzt bekannte Adresse. Damit erreicht tilebert das Gerät auch ohne Verbindung, z. B. für „TbViewer installieren“ und „Protokoll holen“.'):T('tilebert erkennt die Adresse selbst, solange das Gerät verbunden ist. Trage sie nur ein, wenn das Gerät nicht verbunden ist.'))+'</p>'+
    (moved?'<div class="dhint'+(dsrv?' bad':'')+'" role="status">'+(dsrv?T('Das Gerät kennt die neue Adresse von tilebert noch nicht (zuletzt: {a}). Tippe auf „TbViewer installieren“, dann übernimmt es die Adresse. Oder tippe am Gerät 5× aufs Display und wähle „Einstellungen“ oder „Adresse ändern“.').replace('{a}',esc(dsrv)):T('Gerät nicht verbunden. Ist tilebert umgezogen (neuer LoxBerry oder anderer Port), kennt das Gerät die neue Adresse nicht. Tippe auf „TbViewer installieren“, dann übernimmt es die Adresse. Oder tippe am Gerät 5× aufs Display und wähle „Einstellungen“ oder „Adresse ändern“.'))+' '+T('Danach fragt das Gerät einmal „USB-Debugging zulassen?“. Tippe dort auf „Immer erlauben“.')+'</div>':'')+'</div>';
  h+='<aside class="gdside">'+ipbox+'<div class="gds"><h3>'+T('Aktionen')+'</h3><div class="gdacts" data-ip="'+esc(agIp)+'" data-devip="'+esc(l.ip||'')+'">'+ac+'</div></div>'+
    (has('fullyinstall')?'<div class="gds"><h3>TbViewer</h3>'+tbvHTML(n,tb)+'</div>':'')+
    '<div class="gdtoast"></div>'+
    '<div class="gds gdplain"><button type="button" class="btn del ddel">'+T('Gerät entfernen')+'</button></div></aside></div>';
  return '<div class="gd" data-name="'+esc(n)+'">'+h+'</div>';
}
async function gdIpSave(n,g){
  const v=(g.querySelector('.gdip_in').value||'').trim(), tt=g.querySelector('.gdtoast');
  try{ const j=await postJson('/api/device/ip',{device:n,ip:v});
    if(j.ok){ snack(T('IP-Adresse gespeichert.')); const l=gdLive(n); l.ip=j.ip; l.ipLast=true; gdRender(); }
    else snack(fehlerText(T('IP-Adresse nicht gespeichert.'),j)); }
  catch(e){ snack(fehlerText(T('IP-Adresse nicht gespeichert.'),e)); } }
function gdToastHome(){ const t=$('#ag_toast'), a=document.querySelector('.devcards>.actions'); if(t&&a&&t.parentNode!==a) a.appendChild(t); }
function gdRender(){
  const box=$('#dev_list'); if(!box||!DEV_CUR) return;
  gdBind();
  gdToastHome();
  const n=DEV_CUR, known=devNames().indexOf(n)>=0;
  if(!known){ box.innerHTML='<div class="gd"><button type="button" class="gdback">‹ '+T('Geräte')+'</button><div class="muted">'+(LAST_DEVS?T('Gerät nicht gefunden.'):T('Lade …'))+'</div></div>'; GD_SIG=''; return; }
  const y=($('#scroll')||{}).scrollTop;
  box.innerHTML=gdHTML(n); GD_SIG=gdDetSig(n);
  const sl=box.querySelector('.gdtoast'), t=$('#ag_toast'); if(sl&&t) sl.appendChild(t);
  const g=box.querySelector('.gd'); if(g&&g.querySelector('.dd_pw')) pwHinweisZeigen(g);
  if($('#scroll')&&y) $('#scroll').scrollTop=y;
  if(has_fi(n)&&!GD_TRY.has(n)&&(gdLive(n).online)){ GD_TRY.add(n); devLauncherVer({dataset:{name:n,devip:gdLive(n).ip||''}}); }
}
function has_fi(n){ return (gdLive(n).caps||[]).indexOf('fullyinstall')>=0; }
function gdDetSig(n){ const l=gdLive(n), P=DEVP[n]||{}; return JSON.stringify([!!l.online,l.profile,!!l.tbold,l.tbver,l.connections,l.caps,l.ip,P.caps,!!P.ok,!!DEV_LV[n],l.reach]); }
// Graue Zeile unter dem Ton-Schalter: welche Bausteine dieses Geraet erreichen (nur Anzeige, der Server rechnet)
// Quellen ausgeschrieben; ab 4 Namen: 2 zeigen, Rest hinter "+n weitere" (Hover/Tippen)
function gdNames(a){ if(a.length<=3) return esc(a.join(', '));
  const rest=a.slice(2).join(', ');
  return esc(a.slice(0,2).join(', '))+' <span class="gdmore" tabindex="0" role="button" title="'+esc(a.join(', '))+'" data-rest="'+esc(rest)+'">'+esc(T('+{n} weitere').replace('{n}',a.length-2))+'</span>'; }
function gdReach(l,k,n){ const r=(l||{}).reach; if(!r) return '';
  let h='';
  if(k==='ring') h=(r.ring||[]).length?gdNames(r.ring):esc(r.intercoms?T('Nicht ausgewählt'):T('Keine Türstation'));
  else if(k==='wake') h=(r.wake||[]).length?gdNames(r.wake):esc(T('Kein Wecker'));
  else if(k==='alarm'){ if(n&&gdAlarmOff(n)) return '<small class="gdreach bad">'+esc(T('Kein Melder erreicht'))+'</small>';
    h=(r.alarmNames||[]).length?gdNames(r.alarmNames):esc(r.alarm===1?T('1 Melder'):T('{n} Melder').replace('{n}',r.alarm)); }
  else if(k==='notify') h=esc(T('Alle Hinweise'));
  return h?'<small class="gdreach">'+h+'</small>':''; }
document.addEventListener('click',e=>{ const m=e.target.closest&&e.target.closest('.gdmore'); if(!m) return;
  e.preventDefault(); e.stopPropagation(); const pv=m.previousSibling; if(pv&&pv.nodeType===3) pv.data=pv.data.replace(/\s+$/,''); m.replaceWith(document.createTextNode(', '+m.dataset.rest)); },true);
document.addEventListener('keydown',e=>{ if((e.key==='Enter'||e.key===' ')&&e.target.classList&&e.target.classList.contains('gdmore')){ e.preventDefault(); e.target.click(); } });
async function gdFetch(n){ try{ const j=await (await fetch('/api/device/prefs?device='+encodeURIComponent(n))).json(); DEVP[n]=j.ok?j:{ok:false}; }catch(e){ DEVP[n]={ok:false}; } }
function gdOpen(n){
  gdReadDom(); DEV_CUR=n; GD_TRY.delete(n);
  gdRender(); navHashWrite();
  gdFetch(n).then(()=>{ if(DEV_CUR===n) gdRender(); });
  const sc=$('#scroll'); if(sc) sc.scrollTop=0;
}
// verwerfen: Geraet geloescht, Detail-DOM nicht zurueckschreiben (legt es sonst in DEV neu an)
function gdClose(verwerfen){
  if(!verwerfen) gdReadDom(); DEV_CUR=''; renderDevices(); navHashWrite();
  const sc=$('#scroll'); if(sc) sc.scrollTop=0;
}
// Eingaben aus Erweitert (Typ, Zoom, Display-Treiber) in die Arbeitskopie DEV uebernehmen
function gdReadDom(){
  const g=document.querySelector('#dev_list .gd[data-name]'); if(!g) return;
  const n=g.dataset.name, o=DEV[n]=DEV[n]||{auto:true,modes:[]};
  const ms=g.querySelector('.dev_model'); if(ms) o.model=ms.value;
  const zs=g.querySelector('.dev_scale'); if(zs){ const sv=zs.value; o.scale=(sv===''||sv==='off'||sv==='auto')?sv:parseFloat(sv); }
  const dr=g.querySelector('.dd_drv');
  if(dr){ const drv=dr.value;
    o.display=drv?{driver:drv, host:g.querySelector('.dd_host').value.trim(), port:parseInt(g.querySelector('.dd_port').value)||DRIVER_PORT[drv]||0, password:g.querySelector('.dd_pw').value}:null; }
  const ad=g.querySelector('.gdadv'); if(ad) GD_ADV=ad.open;
}
function gdSet(n,k,v){ gdReadDom(); (DEVD[n]=DEVD[n]||{})[k]=v; sectDirty('dev'); gdRender(); }
function gdPatch(d){ const p={}; Object.entries(d).forEach(([k,v])=>{ if(k.indexOf('sound.')===0) (p.sound=p.sound||{})[k.slice(6)]=v; else p[k]=v; }); return p; }
// Agenten-Reiter nur, wenn es welche gibt (Browser ohne Kennung)
function agentsExist(){ try{ return !!(((LAST_DEVS||{}).anonymous)||[]).length; }catch(e){ return false; } }   // try: vor der Initialisierung von LAST_DEVS
function devTabsSync(){
  const s=agentsExist(); if(s===AG_SHOWN) return; AG_SHOWN=s;
  if(rubric==='devices'){ if(!s&&getSub()==='agents'){ setSub('list'); renderSubtabs(); showSub('list'); } else renderSubtabs(); }
}
function renderDevices(){
  const box=$('#dev_list'); if(!box) return;
  const names=devNames();
  { const act=$('#dev_save')&&$('#dev_save').closest('.actions'); if(act) act.hidden=!(names.length||DEV_CUR); }
  gdBind();
  if(DEV_CUR){ gdRender(); return; }
  gdToastHome();
  DEV_SIG=gdSig();
  box.innerHTML=names.length?gdListHTML(names):'<div class="muted">'+T('Noch kein Gerät bekannt. Es erscheint hier, sobald es das Panel mit Namen öffnet oder ein Agent läuft.')+'</div>';
  if(LAST_DEVS) renderAnon(LAST_DEVS);
}
// Listener der Geraeteseite (Liste und Detail) einmalig binden; auch fuer Direktlink/Neuladen auf das Detail
function gdBind(){
  const box=$('#dev_list'); if(!box||box._gd) return; box._gd=1;
  box.addEventListener('click',async e=>{
    const t=e.target, g=t.closest('.gd'), n=g?g.dataset.name:'';
    const row=t.closest('.gdrow'); if(row){ gdOpen(row.dataset.name); return; }
    const oh=t.closest('.gdoffh'); if(oh){ const w=box.querySelector('#gdoff'), o=oh.getAttribute('aria-expanded')!=='true'; oh.setAttribute('aria-expanded',o); if(w) w.hidden=!o; gdOffSave(o); return; }
    if(t.closest('.gdback')){ gdClose(); return; }
    if(!g) return;
    if(t.closest('.gdrnb')){ const r=g.querySelector('.gdrn'), i=g.querySelector('.gdrn_in'); r.hidden=!r.hidden; if(!r.hidden){ i.focus(); i.select(); } return; }
    if(t.closest('.gdrn_x')){ g.querySelector('.gdrn').hidden=true; return; }
    if(t.closest('.gdrn_go')){ devRename(n,g.querySelector('.gdrn_in').value); return; }
    if(t.closest('.gdip_go')){ gdIpSave(n,g); return; }
    if(t.closest('.gdtypb')){ const m=g.querySelector('.gdmodel'); m.hidden=!m.hidden; return; }
    const rs=t.closest('.gdreset'); if(rs){ const k=rs.dataset.gr; gdSet(n,k,null); if(k==='brightMin') gdSet(n,'brightMax',null); return; }
    const gv=t.closest('[data-gv]'); if(gv){ gdSet(n,gv.dataset.gk,gv.dataset.gv==='1'); return; }
    if(t.closest('.ddel')){ devDelete(n); return; }
    const us=t.closest('.ddetuse'); if(us){ gdReadDom(); (DEV[n]=DEV[n]||{auto:true,modes:[]}).model=us.dataset.guess; sectDirty('dev'); gdRender(); return; }
    const ab=t.closest('button[data-act]'); if(ab&&!ab.disabled){ const l=gdLive(n), ac=g.querySelector('.gdacts');
      deviceAction(ab.dataset.act, n, ac?ac.dataset.ip:'', gdVal(n,'panel')||l.profile||'', l.ip||'', ab.dataset.tbmode); } });
  box.addEventListener('change',async e=>{
    const el=e.target, g=el.closest('.gd'); if(!g) return; const n=g.dataset.name;
    if(el.classList.contains('dev_model')||el.classList.contains('dev_scale')){ gdReadDom(); gdRender(); return; }
    if(el.classList.contains('dd_drv')){ const drv=el.value, host=g.querySelector('.dd_host'), port=g.querySelector('.dd_port');
      if(drv){ if(!host.value&&DEVICE_IPS[n]) host.value=DEVICE_IPS[n]; if(!port.value) port.value=DRIVER_PORT[drv]||''; }
      pwHinweisZeigen(g); gdReadDom(); return; }
    if(!el.dataset.gk) return;
    const k=el.dataset.gk, t=el.dataset.gt; let v;
    if(t==='bool') v=el.checked; else if(t==='num') v=Number(el.value);
    else if(t==='dimsw'){ const s=gdStd(n,'nightDim'); v=el.checked?(s>0?s:65):0; }
    else if(t==='rest') v=100-Number(el.value);
    else { v=el.value; if(k==='panel'&&v==='') v=null; }
    if(k==='sound.alarm'&&v===false){
      el.checked=true;   // bleibt an, bis bestaetigt
      if(!(await dlgAsk(T('Alarm ausschalten?'),T('Ton aus – das Vollbild bleibt.'),T('Ausschalten'),true,T('Alarm bleibt an')))){ gdRender(); return; } }
    if(k==='brightMin'&&v>gdVal(n,'brightMax')) gdSet(n,'brightMax',v);
    if(k==='brightMax'&&v<gdVal(n,'brightMin')) gdSet(n,'brightMin',v);
    gdSet(n,k,v); });
  box.addEventListener('input',e=>{ if(e.target.classList.contains('dd_host')){ const g=e.target.closest('.gd'); if(g) pwHinweisZeigen(g); } });
  box.addEventListener('keydown',e=>{ if(e.target.classList.contains('gdip_in')&&e.key==='Enter'){ gdIpSave(e.target.closest('.gd').dataset.name,e.target.closest('.gd')); return; } if(!e.target.classList.contains('gdrn_in')) return; const g=e.target.closest('.gd');
    if(e.key==='Enter') devRename(g.dataset.name,e.target.value); else if(e.key==='Escape') g.querySelector('.gdrn').hidden=true; });
}
// Poll-Ergebnis anzeigen: Agenten-Liste (Browser ohne Kennung), Reiter, Liste bzw. Detail
function renderAnon(j){
  const box=$('#ag_list'); if(!box) return;
  const ae=document.activeElement; if(ae && ae.tagName!=='BUTTON' && ae.closest && ae.closest('#ag_list')) return;
  const prevName={}; box.querySelectorAll('.ag[data-anon]').forEach(n=>{ const i=n.querySelector('.anname'); if(i) prevName[n.dataset.anon]=i.value; });
  const anon=j.anonymous||[];
  box.innerHTML=anon.length?'<div class="devanon card"><h3>'+T('Ohne Namen')+'</h3><p class="note">'+T('An der IP-Adresse erkannt. Mit einem Namen bleibt das Gerät dauerhaft in der Liste.')+'</p>'+
    anon.map(a=>anonRow(a,prevName[a.ip])).join('')+'</div>':'';
  try{ helpify(box); }catch(e){}
  box.querySelectorAll('.ag[data-anon] button[data-act="name"]').forEach(b=>{
    const row=b.closest('.ag');
    b.onclick=()=>nameDevice(row.dataset.anon, row.querySelector('.anname').value.trim());
  });
}
function renderDeviceList(j){
  { const devs=(j&&j.devices)||[], any=devs.length>0||Object.keys(DEV).length>0;
    const act=$('#dev_save')&&$('#dev_save').closest('.actions'); if(act) act.hidden=!any; }
  const box=$('#dev_list'); if(!box) return;
  devTabsSync(); renderAnon(j);
  const ae=document.activeElement, typing=!!(ae&&ae.closest&&ae.closest('#dev_list')&&/^(INPUT|SELECT|TEXTAREA)$/.test(ae.tagName));
  if(typing) return;
  if(DEV_CUR){ if(gdDetSig(DEV_CUR)!==GD_SIG){ gdReadDom(); gdRender(); } }
  else if(gdSig()!==DEV_SIG) renderDevices();
}
// Nach dem Speichern: welche Kennwoerter der Server jetzt hat (auch in den
// Platzhaltern, "Speichern" zeichnet nicht neu); eines, das er wegen eines
// anderen Ziels verworfen hat, nennen (bleibt stehen).
function devGespeichert(j, text){
  passZielLesen(j.devices);
  document.querySelectorAll('#dev_list .gd').forEach(pwHinweisZeigen);
  const weg=j.kennwortVerworfen||[], t=$('#dev_toast');
  if(!weg.length){ flash(t,text,true); return; }
  t.className='toast show warn';
  t.textContent=text+' · '+T('Display-Passwort nicht gespeichert, weil Adresse oder Treiber geändert wurden:')+' '+weg.join(', ');
}
$('#dev_save').onclick=async()=>{
  gdReadDom();
  const devices={};
  Object.entries(DEV).forEach(([name,d])=>{
    const modes={};
    (d.modes||[]).forEach(([m,p])=>{ m=(m||'').trim(); if(m&&p) modes[m]=p; });
    const display=(d.display&&d.display.driver&&d.display.host)?d.display:null;
    const sc=(d.scale===undefined||d.scale===null)?'':d.scale, pf=(d.prefs&&Object.keys(d.prefs).length)?d.prefs:null;
    if(Object.keys(modes).length || display || d.model || sc!=='' || pf){ devices[name]={auto:d.auto!==false, modes}; if(display) devices[name].display=display;
      if(d.model){ devices[name].model=d.model; if(d.fully){ devices[name].fully=true; if(typeof d.nrestart==='boolean') devices[name].nrestart=d.nrestart; } }
      if(sc!=='') devices[name].scale=sc;
    }
  });
  $('#dev_save').disabled=true;
  let ok=false;
  try{
    const r=await fetch('/api/devices',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({devices})});
    const j=await r.json();
    if(!j.ok) flashErr($('#dev_toast'),T('Speichern fehlgeschlagen.'),j);
    else {
      // Geraete-Einstellungen: nur die Teil-Aenderungen (null = zurueck auf Standard)
      ok=true;
      for(const name of Object.keys(DEVD)){
        const pr=await postJson('/api/device/prefs',{device:name,prefs:gdPatch(DEVD[name])});
        if(!pr.ok){ ok=false; flashErr($('#dev_toast'),T('Speichern fehlgeschlagen.'),pr); break; }
        DEVP[name]=pr; (DEV[name]=DEV[name]||{auto:true,modes:[]}).prefs=pr.prefs||{}; delete DEVD[name];
      }
      if(ok){ devGespeichert(j,T('Gespeichert')); if(typeof pollDevices==='function') pollDevices(); renderDevices(); }
    }
  }catch(e){ flashErr($('#dev_toast'),T('Speichern fehlgeschlagen.'),e); }
  $('#dev_save').disabled=false;
  return ok;
};

// ---- Audio: Test-Ton ----
function fillAudioPanels(){
  const sel=$('#at_panel'); if(!sel) return;
  sel.innerHTML='<option value="">'+T('Alle Panels')+'</option>'+
    panelIds().map(id=>'<option value="'+esc(id)+'">'+esc(id)+'</option>').join('');
}
$('#at_send').onclick=async()=>{
  const panel=$('#at_panel').value;
  $('#at_send').disabled=true;
  try{
    const r=await fetch('/api/testtone',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({panel})});
    const j=await r.json();
    if(j.ok){ flash($('#at_toast'), j.sent? sentText(j.sent) : T('Kein Gerät verbunden. Das Panel muss am Gerät geöffnet sein.'), j.sent>0); }
    else flashErr($('#at_toast'),T('Test-Ton fehlgeschlagen.'),j);
  }catch(e){ flashErr($('#at_toast'),T('Test-Ton fehlgeschlagen.'),e); }
  $('#at_send').disabled=false;
};

// ---- Gerät hinzufügen: Gerätetyp wählen, dann ein Formular ----
const NP_KINDS={android:{t:'Shelly oder Android-Tablet',go:'TbViewer installieren',h:'TbViewer installieren',
    hint:'tilebert installiert die App TbViewer per ADB und trägt die Start-Adresse ein. Das Gerät startet dabei kurz neu.'},
  ios:{t:'iPad, iPhone oder Browser',h:'Adresse am Gerät öffnen',
    hint:'Öffne diese Adresse im Browser des Geräts (Safari, Chrome …). Mit „Zum Home-Bildschirm“ startet sie wie eine App. Mit Namen erscheint das Gerät unter „Alle Geräte“.'},
  linux:{t:'Linux-Gerät',go:'Befehl erzeugen',h:'Befehl im Terminal ausführen',
    hint:'Der Befehl überträgt Agent und Konfiguration aufs Gerät und richtet den Autostart ein. Führe ihn einmal im Terminal aus; er fragt nach dem SSH- und sudo-Passwort des Geräts.'}};
let NP_KIND='';
// Zugriff über localhost: Andere Geräte erreichen den Server nur über seine Adresse im Heimnetz
function npLocalHost(h){ h=String(h||'').trim().replace(/:\d+$/,'').replace(/^\[(.*)\]$/,'$1'); return /^(localhost|127(\.\d+){3}|0\.0\.0\.0|::1)$/i.test(h); }
function npServerOk(v){ return !!v && !npLocalHost(v); }
function npLan(){ const w=$('#np_lanwarn'), v=($('#np_server').value||'').trim(); if(w) w.hidden=!(v?npLocalHost(v):npLocalHost(location.host)); }
// Adresse für Aktionen aus der Gerätekarte: die geöffnete Adresse, bei localhost die eingetragene
function npServerAddr(){ if(!npLocalHost(location.host)) return location.host; const v=(($('#np_server')||{}).value||'').trim(); return npServerOk(v)?v:''; }
function fillNewPanel(){
  const srv=$('#np_server'); if(srv && !srv.value && !npLocalHost(location.host)) srv.value=location.host;
  const sel=$('#np_panel'); if(sel){ const cur=sel.value, ids=panelIds();
    sel.innerHTML='<option value="">'+T('(Standard)')+'</option>'+ids.map(p=>'<option value="'+esc(p)+'">'+esc(p)+'</option>').join('');
    if(cur) sel.value=cur; }
  npLan();
}
function npUrl(){
  const name=$('#np_name').value.trim(), panel=$('#np_panel').value, server=$('#np_server').value.trim();
  if(!server) return '';
  const q=[]; if(panel) q.push('panel='+encodeURIComponent(panel)); if(name) q.push('device='+encodeURIComponent(name));
  return 'http://'+server+'/'+(q.length?'?'+q.join('&'):'');
}
function npIos(){
  if(NP_KIND!=='ios') return;
  const u=npUrl(), o=$('#np_out'); o.textContent=u?decodeURIComponent(u):T('Server-Adresse fehlt.');   // lesbar zum Abtippen (Küche statt K%C3%BCche)
  o.hidden=false; $('#np_copyrow').hidden=!u;
}
function npNameOk(name){ if(name && !/^[\p{L}\p{N} _.-]+$/u.test(name)){ flash($('#np_toast'),T('Der Name darf nur Buchstaben, Ziffern, Leerzeichen sowie - _ . enthalten.'),false); return false; } return true; }
function npLinuxCmd(){
  const ip=$('#np_ip').value.trim(), user=($('#np_user').value.trim()||'linaro'), name=$('#np_name').value.trim(), panel=$('#np_panel').value, server=$('#np_server').value.trim();
  const miss=[]; if(!ip) miss.push(T('IP-Adresse')); if(!server) miss.push(T('Adresse dieses Servers'));
  if(miss.length){ flash($('#np_toast'),T('Bitte ausfüllen:')+' '+miss.join(', ')+'.',false); return; }
  const sq=v=>"'"+String(v).replace(/'/g,"'\\''")+"'";
  if(!npNameOk(name)) return;
  if(!/^[A-Za-z0-9_.-]+$/.test(user)){ flash($('#np_toast'),T('Ungültiger SSH-Benutzer.'),false); return; }
  if(!/^[A-Za-z0-9.:\[\]-]+$/.test(ip)){ flash($('#np_toast'),T('Ungültige IP-Adresse.'),false); return; }
  if(!/^[A-Za-z0-9.:\[\]-]+$/.test(server)){ flash($('#np_toast'),T('Ungültige Serveradresse.'),false); return; }
  const inner="curl -fsSL http://"+server+"/install-agent.sh -o /tmp/lp-install.sh && SERVER="+sq(server)+" AGENT_NAME="+sq(name)+" PANEL="+sq(panel)+" bash /tmp/lp-install.sh";
  const cmd="ssh -t "+user+"@"+ip+" "+sq(inner);
  const o=$('#np_out'); o.textContent=cmd; o.hidden=false; $('#np_copyrow').hidden=false;
}
async function npAndroid(){
  const name=$('#np_name').value.trim(), ip=$('#np_ip').value.trim(), panel=$('#np_panel').value, server=$('#np_server').value.trim();
  const t=$('#np_toast'), out=$('#np_prog');
  const miss=[]; if(!name) miss.push(T('Name')); if(!ip) miss.push(T('IP-Adresse')); if(!server) miss.push(T('Adresse dieses Servers'));
  if(miss.length){ flash(t,T('Bitte ausfüllen:')+' '+miss.join(', ')+'.',false); return; }
  if(!npNameOk(name)) return;
  const btn=$('#np_go'); btn.disabled=true; out.hidden=false; $('#np_done').hidden=true;
  const lines=[]; const show=()=>{ out.innerHTML=lines.map(l=>'<div>'+esc(l)+'</div>').join(''); };
  try{
    lines.push(T('Installiere TbViewer …')); show();
    const j=await postJson('/api/panel/launcher',{ip, server, panel:panel||'', device:$('#np_model').value||'android', name, display:'tbview'});
    lines.pop();
    if(j.ok){ lines.push(T('TbViewer eingerichtet. Das Gerät startet neu.')+' '+(j.url||''));
      lines.push(T('Sobald das Gerät das Panel geöffnet hat, erscheint es unter „Alle Geräte“.')); show();
      flash(t,name,true); $('#np_done').hidden=false; }
    else { const ft=fehlerText(T('Einrichten fehlgeschlagen.'),j)+((j.steps||[]).length?' ('+j.steps.filter(x=>!x.ok).map(x=>x.step).join(', ')+')':''); lines.push(ft); show(); flash(t,ft,false); }
  }catch(e){ const ft=fehlerText(T('Einrichten fehlgeschlagen.'),e); lines.push(ft); show(); flash(t,ft,false); }
  finally{ btn.disabled=false; }
}
function npShow(k){
  NP_KIND=NP_KINDS[k]?k:'';
  $('#np_choice').hidden=!!NP_KIND; $('#np_flow').hidden=!NP_KIND; $('#np_lead').hidden=!!NP_KIND;
  const m=x=>!!NP_KIND && x.dataset.npf.split(' ').indexOf(NP_KIND)>=0;
  document.querySelectorAll('#np_flow [data-npf]').forEach(c=>{ c.hidden=!m(c); });
  const K=NP_KINDS[NP_KIND]||{};
  $('#np_kind').textContent=NP_KIND?T(K.t):'';
  $('#np_goh').textContent=NP_KIND?T(K.h):''; $('#np_hint').textContent=NP_KIND?T(K.hint):'';
  const go=$('#np_go'); go.hidden=!K.go; go.textContent=K.go?T(K.go):'';
  ['#np_out','#np_prog','#np_copyrow','#np_done'].forEach(i=>{ $(i).hidden=true; }); $('#np_toast').className='toast';
  fillNewPanel(); npIos();
  const sc=$('#scroll'); if(sc) sc.scrollTop=0;
}
document.querySelectorAll('.nptile').forEach(b=>b.onclick=()=>npShow(b.dataset.npk));
$('#np_back').onclick=()=>npShow('');
['#np_name','#np_panel','#np_server'].forEach(i=>{ $(i).addEventListener('input',()=>{ npIos(); npLan(); }); $(i).addEventListener('change',npIos); });
$('#np_go').onclick=()=>{ if(NP_KIND==='linux') npLinuxCmd(); else if(NP_KIND==='android') npAndroid(); };
$('#np_copy').onclick=()=>{ copyText(NP_KIND==='ios'?npUrl():$('#np_out').textContent)   // mit Ersatzweg fuer http im LAN
  .then(()=>flash($('#np_toast'),T('Kopiert'),true))
  .catch(()=>flash($('#np_toast'),T('Kopieren nicht möglich. Markiere den Text und kopiere ihn von Hand.'),false)); };
$('#np_goto').onclick=()=>goTo('devices','list');
npShow('');

// ---- Start ----
load().catch(e=>{ $('#pconfHost').innerHTML=leerHtml(esc(T('Fehler: Daten nicht geladen ({e}).').replace('{e}',String(e)))); });
loadSettings().catch(e=>console.warn('Einstellungen nicht geladen:',e));
sectBind();
{ const mh=$('#mode_host'); if(mh) mh.textContent=location.host; }
loadPanelIds().then(()=>{ fillNewPanel(); fillAudioPanels(); renderDevices(); pollDevices(); setInterval(()=>{ if(!document.hidden) pollDevices(); },6000); });   // im Hintergrund-Tab nicht abfragen

if(window.I18N) I18N.autoChrome('h2, h3, label.lbl, .btn, .minibtn, .addbtn, .brand small, .itab, .cclbl, .ccmut, .leer, .muted, .note, .lead, .hint, .rub, .stab, .sectlbl, option, [data-i18n]');
