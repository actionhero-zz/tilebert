// ---- Einheitliche Popups: Sheet (Status, Wetter, PIN), Menue, Hinweis ----
// Breite nach Geraet: Panel 960 = 440 (breit 720), 480er/Handy = Bildschirm - 32, Tablet (gezoomt) 480 (breit 640);
// Innenabstand 18 (14 unter 400 px); Radius r-xl, bei Hoehe > 70 % des Bildschirms r-l.
function sheetFit(ov, wide){
  const s=document.querySelector('.screen'); if(!s||!ov) return;
  const sw=s.clientWidth, sh=s.clientHeight;
  const big=parseFloat(getComputedStyle(s).getPropertyValue('--ui-scale'))>1.05;
  const w = sw<=520 ? (sw-32)+'px' : (big ? (wide?640:480) : (wide?720:440))+'px';
  ov.style.setProperty('--shw', w);
  ov.style.setProperty('--shp', (sw<400?14:18)+'px');
  ov.classList.toggle('short', sh<480);
  ov.classList.toggle('two', !!wide && sw>520);
  const box=ov.firstElementChild;
  if(box) box.style.borderRadius = box.offsetHeight>sh*0.7 ? 'var(--r-l)' : '';
}
// Wischen nach unten schliesst das Sheet (nur Handy, nur senkrecht, nicht im gescrollten Inhalt)
function sheetSwipe(box, close){
  let y0=null, x0=0;
  box.addEventListener('touchstart',e=>{ if(!isPhone()||e.touches.length!==1){ y0=null; return; } y0=e.touches[0].clientY; x0=e.touches[0].clientX; },{passive:true});
  box.addEventListener('touchend',e=>{ if(y0==null) return; const t=e.changedTouches[0], dy=t.clientY-y0, dx=t.clientX-x0; y0=null;
    if(dy>80 && dy>Math.abs(dx)*2 && box.scrollTop<=0) close(); },{passive:true});
}
// Hinweis oben (eine Klasse fuer Meldung, Verbindung, Audio); secs 0 = bleibt, bis er entfernt wird
function lpToast(id, text, level, secs){
  const s=document.querySelector('.screen')||document.body;
  let c=document.getElementById('lptoasts');
  if(!c){ c=document.createElement('div'); c.id='lptoasts'; c.setAttribute('role','status'); s.appendChild(c); }
  let n=document.getElementById(id);
  if(!n){ n=document.createElement('div'); n.id=id; c.appendChild(n); }
  n.className='lpnotify lv-'+(level||'ok'); n.textContent=text;
  clearTimeout(n._t);
  if(secs>0) n._t=setTimeout(()=>{ if(n.parentNode) n.parentNode.removeChild(n); }, secs*1000);
  return n;
}
function closeSheets(){
  ['wxSheet','stSheet'].forEach(id=>{ const o=el(id); if(o) o.hidden=true; });
  const ask=document.querySelector('.spotask'); if(ask) ask.close();
  const p=document.querySelector('.pinov'); if(p&&p._cancel) p._cancel();
  closeMenu();
}
// Scrollposition je Ansicht merken: beim Zurueck aus einer Detailansicht steht
// Kachelraster/Raum wieder an derselben Stelle (Tab-Wechsel beginnt oben).
const _scrollMem={}; let _scrollRestore=null;
function memScroll(){ const t=stack[stack.length-1], g=el('grid');
  if(t && view && g && !g.classList.contains('panel') && key(t)===key(view.route)) _scrollMem[key(t)]=g.scrollTop; }
let _navN=0;   // zaehlt Seitenaufrufe (Gluehen atmet je Aufruf einmal, nicht bei Live-Neuaufbau)
function nav(route){
  _navN++;
  memScroll();
  closeSheets();   // Wetter-/Status-Blatt nicht ueber der neuen Seite stehen lassen
  stack.push(route);
  const c=_crumbNext; _crumbNext=null;
  _crumbs.length=stack.length-1; _crumbs[stack.length-1]=(c&&c.lvl===stack.length-1)?c.html:'';
  send({t:'nav',route});
}
// ---- Zoom-Uebergang Kachel <-> Detail (UI-Mockup) ----
// Leichtgewichtig fuer schwache Panels (Shelly): Es wird KEINE Kopie der Seite
// und keine clip-path-Maske animiert (beides zeichnet der Browser jedes Bild
// neu), sondern EINE einfarbige Flaeche in Kachelfarbe, und zwar nur ueber
// transform und opacity - das erledigt der Grafikprozessor ohne Neuzeichnen.
// Oeffnen: Flaeche waechst aus der angetippten Kachel auf die volle Karte,
// darunter steht die neue Seite schon bereit und erscheint, wenn die Flaeche
// ausblendet. Zurueck: Flaeche deckt die Karte ab und schrumpft auf die
// Ursprungs-Kachel, waehrenddessen erscheint die Kachelseite darunter.
let _zoomPending=null;        // Kachel-Rechteck bis die neue Seite gezeichnet ist
const _zoomRects=[];          // je Stapel-Ebene: Rechteck der Kachel, aus der sie geoeffnet wurde
function zoomOn(){ return motionLvl()==='full'; }
// Flaeche ueber der Karte; tr() liefert das transform fuer ein Kachel-Rechteck.
function zoomGhost(g){
  // Rechtecke kommen in Bildschirm-Pixeln; die Flaeche liegt im gezoomten
  // Kasten (.screen, scale k auf Tablets) -> Positionen und Groessen durch k.
  const sc=g.parentNode, gb=g.getBoundingClientRect(), sb=sc.getBoundingClientRect(), k=uiScaleEff||1;
  const gh=document.createElement('div'); gh.className='zghost';
  gh.style.gridArea='auto';   // Bezug = Kastenrand (nicht der Grid-Bereich hinter dem Innenabstand)
  gh.style.left=((gb.left-sb.left)/k)+'px'; gh.style.top=((gb.top-sb.top)/k)+'px';
  gh.style.width=(gb.width/k)+'px'; gh.style.height=(gb.height/k)+'px';
  sc.appendChild(gh);
  gh.tr=r=>'translate('+((r.left-gb.left)/k)+'px,'+((r.top-gb.top)/k)+'px) scale('+
    ((r.right-r.left)/gb.width)+','+((r.bottom-r.top)/gb.height)+')';
  return gh;
}
function zoomFrom(tile){
  if(!zoomOn()||!tile) return;
  const r=tile.getBoundingClientRect();
  _zoomPending={r:{top:r.top,left:r.left,right:r.right,bottom:r.bottom}, t:Date.now(), lvl:stack.length};
}
function zoomOpen(){
  const z=_zoomPending; _zoomPending=null;
  if(!z||Date.now()-z.t>4000||stack.length!==z.lvl+1) return;
  _zoomRects[z.lvl]=z.r;
  const g=el('grid'), gh=zoomGhost(g);
  g.classList.add('zhide');   // neue Seite erst zeigen, wenn die Flaeche die Karte deckt
  gh.style.transform=gh.tr(z.r); gh.getBoundingClientRect();
  gh.classList.add('grow'); gh.style.transform='none';
  // Flaeche ist ganz aufgezogen -> Seite zeigen, Flaeche ausblenden
  setTimeout(()=>{ g.classList.remove('zhide'); gh.classList.add('fade'); setTimeout(()=>gh.remove(),200); }, 240);
}
function zoomBack(){
  const r=_zoomRects[stack.length-1]; _zoomRects.length=stack.length-1;
  if(!r||!zoomOn()) return;
  const g=el('grid'); if(!g.parentNode) return;
  const gh=zoomGhost(g);
  g.classList.add('zhide'); setTimeout(()=>g.classList.remove('zhide'),1200);   // bis die Kachelseite da ist
  gh.getBoundingClientRect();
  gh.classList.add('shrink'); gh.style.transform=gh.tr(r);
  setTimeout(()=>{ gh.classList.add('fade'); setTimeout(()=>gh.remove(),200); }, 260);
}
// Tabwechsel mit Richtung (nur Stufe "Viel"): die Karte gleitet ein Stueck aus der Richtung des
// neuen Tabs herein. Eine Ebene (das Grid), nur transform; die Kacheln blenden wie immer ein.
let _tabDir=null;
function goTab(tab){
  const a=tabsCfg.indexOf(stack[0]&&stack[0].tab), b=tabsCfg.indexOf(tab);
  _tabDir=(a>=0&&b>=0&&a!==b)?{tab,d:b>a?1:-1,t:Date.now()}:null;
  closeSheets(); stack=[{view:'tab',tab}]; _crumbs.length=0; send({t:'nav',route:stack[0]}); }
function tabSlide(route){ const z=_tabDir; _tabDir=null;
  if(!z||!route||route.view!=='tab'||route.tab!==z.tab||Date.now()-z.t>3000||!zoomOn()) return;
  const g=el('grid'); if(g&&g.animate) g.animate([{transform:'translateX('+(z.d*28)+'px)'},{transform:'none'}],{duration:200,easing:'cubic-bezier(.2,0,0,1)'}); }
// ---- Pfad-Symbole ("Breadcrumbs") in der Leiste ----
// Rechts neben dem Zurueck-Knopf die Piktogramme der Kacheln, ueber die man
// in die aktuelle Ansicht gekommen ist (z.B. Bad > Licht), in der Punktfarbe
// des aktiven Tabs. Antippen springt direkt auf diese Ebene. Die Tabs bleiben
// dabei immer an ihrem Platz. Platz: bis 3 Tabs alle drei moeglichen Ebenen,
// bei 4 Tabs die letzten zwei (im Split mit 960 px immer drei).
const _crumbs=[];   // _crumbs[i] = Piktogramm (HTML) der Kachel, die stack[i] geoeffnet hat
let _crumbNext=null;
function crumbFrom(tile){
  const i=tile&&tile.querySelector('.head .ico,.head .icowrap,.head .blindico,.head .windowico');
  _crumbNext={lvl:stack.length, html:i?i.outerHTML:''};
}
function crumbsHtml(nTabs){
  if(stack.length<2) return '';
  const wide=document.querySelector('.screen.split')||window.innerWidth>=900;
  const max=wide?3:(nTabs<=3?3:2);   // tiefste Seite: Tab > Raum > Baustein > Verlauf = 3 Ebenen
  if(!max) return '';
  const lv=[]; for(let i=stack.length-1;i>=1&&lv.length<max;i--) if(stack[i].view!=='saver') lv.unshift(i);
  const sep='<span class="crsep" aria-hidden="true">'+svg('<path d="m9 6 6 6-6 6"/>')+'</span>';
  return lv.map((i,k)=>(k?sep:'')+'<div class="crumb'+(i===stack.length-1?' cur':'')+'" data-lvl="'+i+'">'+
    (_crumbs[i]||svg('<circle cx="12" cy="12" r="3"/>'))+'</div>').join('');
}
function crumbJump(i){
  if(i>=stack.length-1){ send({t:'nav',route:stack[stack.length-1]}); return; }   // aktuelle Ebene: neu laden
  if(i===stack.length-2){ back(); return; }
  stack=stack.slice(0,i+1); _crumbs.length=i+1; _zoomRects.length=Math.min(_zoomRects.length,i+1);
  send({t:'nav',route:stack[i]});
}
// ---- Alarm-Vollbild (Alarmanlage / Rauchmelder) ----
// Der Server schickt nur Alarme, die dieses Panel zeigen soll (Profil -> Alarme).
// Stumm/Quittieren/Unscharf gehen direkt an den Baustein; abgesicherte Bausteine
// fragen wie ueblich den PIN ab. "Ausblenden" schliesst nur hier am Panel.
// Laufende Wecker. Nicht am Ton erkennen, der kann am Geraet aus sein: solange einer weckt, kommt
// kein Ruhebild (resetIdle, armDpms) ueber "Schlummern" und "Aus".
const _weckt=new Set();
function wecker(id,on){
  if(on){ if(_weckt.has(id)) return;   // schon bekannt (Meldung beim Wiederverbinden): nicht erneut hinspringen
    _weckt.add(id); wake(); if(sndOn('wake')) toneOn('alarm'); if(id) nav({view:'control',id}); return; }
  const lief=_weckt.delete(id); if(!_weckt.size) toneOff('alarm'); if(lief&&!saverOn()) resetIdle(); }
const _secAl={}; let _secNeu=0;   // _secNeu: wann zuletzt ein Alarm neu ins Bild kam
function secAlarm(m){
  // Ton (falls fuer dieses Panel an): bis Stumm/Quittieren/Ausblenden oder Alarm-Ende
  if(m.on){ const ask=document.querySelector('.spotask'); if(ask) ask.close(); const v=_secAl[m.id];
    if(v&&v.seit&&v.seit===m.seit) return;   // derselbe Alarm, erneut gemeldet (Wiederverbinden): Ausblenden, Stumm und Rueckmeldung bleiben
    _secNeu=Date.now(); if(v) clearTimeout(v._t); _secAl[m.id]=m; wake(); if(m.sound && sndOn('alarm')) toneOn('sec:'+m.id); } else { if(_secAl[m.id]) clearTimeout(_secAl[m.id]._t); delete _secAl[m.id]; toneOff('sec:'+m.id); }
  secRender();
}
// Rueckmeldung zu einem Befehl aus dem Alarmbild. Hinweise (lpToast) liegen unter dem Bild und
// waeren unsichtbar. text: Fehler sofort zeigen; '' = angenommen, nach 4 s nachsehen; null = offen
function secMeld(uuid,text){
  Object.values(_secAl).forEach(a=>{ if(a.uuid!==uuid||!a.cmd) return; clearTimeout(a._t); a.meld=text||'';
    if(text==='' && a.cmd!=='mute') a._t=setTimeout(()=>{ if(_secAl[a.id]===a){ a.meld='Befehl angenommen. Alarm noch aktiv.'; secRender(); } },4000);
    secRender(); });
}
// Gross: was. Melder nennen die Ursache (Rauch, Wasser ...), sonst der Name des Bausteins - nicht
// "Einbruch": Bausteine vom Typ Alarm ueberwachen auch Regen, Pumpen ... Darunter: wo.
function secWas(a){ return a.kind==='smoke'&&a.sub&&a.sub!=='Melder ausgelöst' ? a.sub : a.name; }
function secWo(a){ return [secWas(a)!==a.name?a.name:'',a.room].filter(Boolean).join(' · '); }
function secRender(){
  const s=document.querySelector('.screen'); let ov=el('secAl');
  const alle=Object.values(_secAl), list=alle.filter(a=>!a.hidden), weg=alle.filter(a=>a.hidden);
  // Ausgeblendet, aber noch aktiv: Hinweis unten, bis der Alarm endet
  let hin=el('sechint'); if(!weg.length){ if(hin) hin.remove(); }
  else { if(!hin){ hin=document.createElement('div'); hin.id='sechint'; hin.setAttribute('role','status'); s.appendChild(hin); } hin.textContent='Alarm läuft: '+weg.map(a=>a.name).join(', '); }
  if(!list.length){ if(ov){ ov.remove(); applyNight(false); nightWake(); } return; }   // Alarm vorbei: nachts nach der Aufhellzeit wieder dunkel
  if(!ov){ ov=document.createElement('div'); ov.id='secAl'; ov.className='secal'; s.appendChild(ov); applyNight(true); }
  const shield='<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z"/><path d="M12 8v5"/><path d="M12 16.5h.01"/>';
  ov.innerHTML=list.map(a=>'<div class="secbox" data-id="'+esc(a.id)+'">'+
    '<div class="dhead"><div class="dname">Alarm</div></div>'+
    '<div class="secstate"><div class="secico">'+svg(a.kind==='smoke'?ICONS.alarm:shield)+'</div>'+
      '<div class="sectx"><div class="secbig'+(secWas(a).length>12?(secWas(a).length>18?' lang':' mittel'):'')+'">'+esc(secWas(a))+'</div>'+
      '<div class="secwo">'+esc(secWo(a))+'</div>'+(a.meld?'<div class="secmeld" role="alert">'+esc(a.meld)+'</div>':'')+
      '<div class="sectap">🔇 Ton gesperrt – Bildschirm antippen</div></div></div>'+
    '<div class="secrow"><button type="button" class="secpill" data-go><span class="secopt">Zum </span>Baustein</button>'+
      (a.acts||[]).map(x=>'<button type="button" class="secpill main" data-cmd="'+esc(x.cmd)+'">'+esc(x.label)+'</button>').join('')+
      '<button type="button" class="secpill" data-hide>Ausblenden</button></div>'+
    '</div>').join('');
  const zuFrueh=()=>Date.now()-_secNeu<1000;   // Tipp galt noch der Seite darunter
  ov.querySelectorAll('.secbox').forEach(b=>{
    const a=_secAl[b.dataset.id]; if(!a) return;
    b.querySelectorAll('[data-cmd]').forEach(x=>x.onclick=()=>{ if(zuFrueh()) return; toneOff('sec:'+a.id); clearTimeout(a._t); a.cmd=x.dataset.cmd; a.meld='';
      if(!ws||ws.readyState!==1){ secMeld(a.uuid,'Keine Verbindung. Befehl nicht gesendet.'); return; }
      sendCmd(a.uuid,x.dataset.cmd,a.secured); x.classList.add('sent'); setTimeout(()=>x.classList.remove('sent'),1500); });
    b.querySelector('[data-go]').onclick=()=>{ if(zuFrueh()) return; toneOff('sec:'+a.id); a.hidden=true; secRender(); nav({view:'control',id:a.id}); };
    b.querySelector('[data-hide]').onclick=()=>{ if(zuFrueh()) return; toneOff('sec:'+a.id); a.hidden=true; secRender(); };
  });
}
// Vom Dashboard aus geoeffnet: "Zurueck" fuehrt wieder zum Dashboard.
// Der Dashboard-Merker ist die unterste Ebene -> in der Tab-Leiste ist dann
// kein Tab aktiv (man kommt ja vom Dashboard, nicht aus einem Tab). Der
// Stand darunter wird gemerkt und beim Zurueck wiederhergestellt.
let _saverPrevStack=null;
function saverNav(route){ hideSaver(); _saverPrevStack=stack.filter(x=>x.view!=='saver'); stack=[{view:'saver'}]; _crumbs.length=0; nav(route); }
function back(){
  const ask=document.querySelector('.spotask[open]'); if(ask){ ask.close(); return; }
  if(stack.length>1){
    zoomBack();
    stack.pop(); _crumbs.length=stack.length;
    const top=stack[stack.length-1];
    _scrollRestore=top?key(top):null;
    // {view:'saver'} ist ein rein clientseitiger Merker (kein Server-Route).
    if(top && top.view==='saver'){
      // Merker entfernen, Seite darunter (vor dem Dashboard) wiederherstellen
      stack=(_saverPrevStack&&_saverPrevStack.length)?_saverPrevStack:[{view:'tab',tab:tabsCfg[0]||'favoriten'}];
      _saverPrevStack=null; _crumbs.length=stack.length;
      send({t:'nav',route:stack[stack.length-1]});
      showSaver(); renderTabs(); return;
    }
    send({t:'nav',route:top});
    return;
  }
  // Oberste Ebene (z.B. Favoriten) erreicht -> von hier immer zurueck zum
  // Screensaver, unabhaengig davon, ob man ueber Idle-Timeout, Kiosk-Start
  // oder direkten Tab-Wechsel hierher kam (kein Stack-Sentinel noetig).
  showSaver(); renderTabs();
}

// Zurueck-Pfeil: ein Tipp geht sofort eine Ebene zurueck, ein zweiter innerhalb von 400 ms direkt zum Dashboard.
// Danach nimmt das Dashboard kurz keinen Tipp an, sonst traefe der letzte Tipp eine Kachel, die gerade erst erschienen ist.
const ZUR_MS=400, DASH_RUHE=500;
let _zurT=0, _zurAuf=false, _dashRuhe=0;
function zurueckTipp(ev){
  if(document.querySelector('.spotask[open]')){ _zurT=0; back(); return; }
  const t=ev.timeStamp||performance.now(), zwei=_zurT&&t-_zurT<ZUR_MS; _zurT=t;
  if(zwei&&stack.length>1&&!_weckt.size) zumDashboard(); else back();   // laeuft ein Wecker, bleiben Schlummern und Aus sichtbar
  if(saverOn()){ _zurT=0; _dashRuhe=performance.now()+DASH_RUHE; } }
function zumDashboard(){
  closeSheets();
  stack=stack[0].view==='saver' ? ((_saverPrevStack&&_saverPrevStack.length)?_saverPrevStack:[{view:'tab',tab:tabsCfg[0]||'favoriten'}]) : [stack[0]];
  _saverPrevStack=null; _crumbs.length=stack.length; _zoomRects.length=0; _scrollRestore=null;
  send({t:'nav',route:stack[stack.length-1]}); showSaver(); renderTabs(); }
let _dashAuf=false;   // Aufsetzen geschluckt: der zugehoerige Klick auch, selbst wenn die Ruhe inzwischen um ist
['pointerdown','click'].forEach(n=>document.addEventListener(n,ev=>{ const auf=n==='pointerdown', zu=performance.now()<_dashRuhe||(!auf&&_dashAuf); _dashAuf=auf&&zu; if(zu&&ev.target.closest&&ev.target.closest('#saver')){ ev.stopImmediatePropagation(); ev.preventDefault(); } },true));
// An der Leiste gebunden: der erste Tipp zeichnet sie neu, ein Klick auf den ersetzten Pfeil ginge sonst verloren
el('tabs').addEventListener('pointerdown',ev=>{ _zurAuf=!!ev.target.closest('#tabback'); });
el('tabs').addEventListener('click',ev=>{ if((ev.target.closest('#tabback')||(_zurAuf&&ev.target===el('tabs')))&&!justLeftSaver()) zurueckTipp(ev); _zurAuf=false; });

let pendingSecure=null;
// wozu: Name des Bausteins, damit man die PIN nicht fuer den falschen eingibt
function askPin(cb,msg,wozu){
  const s=document.querySelector('.screen'); let ov=s.querySelector('.pinov'); if(ov)ov.remove();
  ov=document.createElement('div'); ov.className='pinov';
  let val='';
  const keys=['1','2','3','4','5','6','7','8','9','del','0','ok'];
  ov.innerHTML='<div class="pinbox" role="dialog" aria-modal="true" aria-label="PIN eingeben"><div class="pinhd"><div class="pinttl">PIN eingeben'+(wozu?'<small>'+esc(wozu)+'</small>':'')+'</div><div class="pinx" role="button" aria-label="Schließen">'+svg(ICONS.weg)+'</div></div>'+
    '<div class="pindisp" id="pindisp"></div>'+
    '<div class="pinmsg" role="status">'+esc(msg||'')+'</div>'+
    '<div class="pinpad">'+keys.map(k=>{
      const cls='pinkey'+(k==='ok'?' ok':'')+(k==='del'?' del':'');
      const lbl=k==='del'?svg(ICONS.loesch):(k==='ok'?'OK':k);
      return '<div class="'+cls+'" data-k="'+k+'" role="button"'+(k==='del'?' aria-label="Letzte Ziffer löschen"':'')+'>'+lbl+'</div>';
    }).join('')+'</div></div>';
  s.appendChild(ov); sheetFit(ov,false); popZoomIn(ov.querySelector('.pinbox'));
  const disp=ov.querySelector('#pindisp');
  const ok=ov.querySelector('.pinkey.ok'), draw=()=>{ disp.textContent='•'.repeat(val.length); ok.classList.toggle('leer',!val); ok.setAttribute('aria-disabled',String(!val)); }; draw();
  const done=v=>{ ov.remove(); cb(v); };
  ov._cancel=()=>done(null);
  const closeAnim=()=>popZoomOut(ov.querySelector('.pinbox'),()=>done(null));
  sheetSwipe(ov.querySelector('.pinbox'),closeAnim);
  ov.querySelectorAll('.pinkey').forEach(b=>{ b.onclick=()=>{
    const k=b.dataset.k;
    if(k==='ok'){ if(val) done(val); }   // leere PIN zaehlte als Fehlversuch
    else if(k==='del'){ val=val.slice(0,-1); draw(); }
    else if(val.length<12){ val+=k; draw(); }
  };});
  ov.querySelector('.pinx').onclick=closeAnim;
  ov.onclick=e=>{ if(e.target===ov) closeAnim(); };   // neben die Karte tippen = abbrechen
}
// ---- Einstellungen am Geraet (Overlay) ----
// Oeffnen: 5x Tippen (Browser, nicht Handy), Zahnrad im Panelkopf (je Panel schaltbar) oder
// lpHost-Ereignis 'settings' (TbViewer: Knopf auf der Infoseite). Daten: /api/device/prefs mit dem
// Geraete-Token dieser Verbindung (devTok aus dem theme, nur eigenes Geraet). Ist ein Config-Passwort
// gesetzt, fragt die Seite zuerst danach (/api/device/unlock). Die Seite baut sich aus caps/std/effective
// zusammen; spaeter ergaenzbar (Einrichtungs-Assistent, Quellenwahl prefs.sources) ueber weitere Abschnitte in dsMain().
let DEV_TOK='', DEV_BTN=false;
const DS={el:null, d:null, view:'', panelSel:null, idle:0, q:Promise.resolve(), err:''};
const DS_IDLE_MS=60000;
const DS_EN={"Zyklus":"Cycle",'Zurück':'Previous','Weiter':'Next','Abspielen':'Play','Pause':'Pause','Aus':'Off','Mehr':'More','Weniger':'Less','Stopp':'Stop','Leiser':'Volume down','Lauter':'Volume up',"Bedarf":"Demand","Zeitraum":"Period","Mindestlaufzeit":"Minimum runtime","von der Logik vorgegeben":"Defined by logic","Zyklus starten":"Start cycle","Zyklus abbrechen":"Cancel cycle","Zyklus wirklich abbrechen?":"Really cancel the cycle?","Der geplante Zyklus wird beendet.":"The scheduled cycle will end.","Weiterlaufen lassen":"Keep running","Schließen":"Close",'Gesperrt':'Locked','Typ nicht unterstützt':'Type not supported','Senden':'Send','Zeichen / ? # \\ sind nicht möglich':'Characters / ? # \\ are not possible','Rot':'Red','Orange':'Orange','Gelb':'Yellow','Grün':'Green','Türkis':'Cyan','Blau':'Blue','Violett':'Violet','Pink':'Pink','Einstellungen':'Settings','Einmal':'Once','Täglich':'Daily','Aktiv':'Active','Abbrechen':'Cancel','Übernehmen':'Apply','Effekte':'Effects','Animation':'Animation','Keine':'None','Mittel':'Medium','Viel':'High',
  'Kontrast':'Contrast','Lichtszenen':'Light scenes','Werte groß':'Large values','Animierte Symbole':'Animated icons','‹ Zurück':'‹ Back','Panel':'Panel','Töne':'Sounds','Klingel':'Doorbell','Alarm':'Alarm','Wecker':'Alarm clock',
  'Hinweis':'Notice','Tipp':'Tap','Nachts abdunkeln':'Dim at night','Präsenzerkennung':'Presence detection','Helligkeit':'Brightness','Auto':'Auto','Fest':'Fixed',
  'Standard':'Default','Helligkeit fest':'Fixed brightness','geändert':'changed','Auf Standard zurücksetzen':'Reset to default','Alarm ausschalten?':'Turn alarm off?',
  'Ton aus – das Vollbild bleibt.':'Sound off – the full screen stays.','Abdunkeln auf {n} %':'Dim to {n} %','System':'System',
  'Alarm bleibt an':'Keep alarm on','Ausschalten':'Turn off','Lade …':'Loading …',
  'Geschützt. Bitte Passwort eingeben.':'Protected. Please enter the password.','Passwort':'Password','Entsperren':'Unlock',
  'Passwort falsch':'Wrong password','Zu viele Versuche. Bitte warten.':'Too many attempts. Please wait.',
  'Nicht gespeichert. Verbindung prüfen.':'Not saved. Check the connection.','Einstellungen gerade nicht verfügbar. Versuche es später noch einmal.':'Settings currently not available. Try again later.','Anzeige':'Display','Standard-Panel':'Default panel',
  'Dieses Gerät hat noch keinen Namen. Vergib ihn in der Konfiguration unter Geräte.':'This device has no name yet. Assign one in the configuration under Devices.',
  };
function dsT(s){ return /^en/i.test(LANG||'')?(DS_EN[s]||s):s; }
async function dsApi(path,method,body){
  try{
    const r=await fetch(path,{method,cache:'no-store',headers:Object.assign({'X-Device-Token':DEV_TOK},body?{'Content-Type':'application/json'}:{}),body:body?JSON.stringify(body):undefined});
    const j=await r.json().catch(()=>({})); j.status=r.status; if(j.ok===undefined) j.ok=r.ok; return j;
  }catch(e){ return {ok:false,status:0,error:'net'}; }
}
function dsPoke(){ clearTimeout(DS.idle); DS.idle=setTimeout(()=>dsClose(),window.__dsIdleMs||DS_IDLE_MS); }
const DS_MARK='<svg class="dsmk" viewBox="0 0 48 48" aria-hidden="true" focusable="false"><rect x="4" y="4" width="19.137" height="19.137" rx="7.31" fill="#ffc145"/><rect x="24.863" y="4" width="19.137" height="19.137" rx="7.31" fill="#7db7ff"/><rect x="4" y="24.863" width="19.137" height="19.137" rx="7.31" fill="#ff9e7a"/><rect x="24.863" y="24.863" width="19.137" height="19.137" rx="7.31" fill="#5cd6a4"/><circle cx="13.569" cy="13.569" r="2.259" fill="#1f2440"/><rect x="28.518" y="10.612" width="11.827" height="5.914" rx="2.957" fill="#1f2440"/><circle cx="37.388" cy="13.569" r="1.921" fill="#7db7ff"/><path d="M19.276 31.475H28.724A1.07 1.07 0 0 1 29.768 32.781A5.914 5.914 0 0 1 18.232 32.781A1.07 1.07 0 0 1 19.276 31.475Z" fill="#1f2440"/></svg>';   // Marke wie #boot (kein Request)
const DS_GEAR='<svg viewBox="0 0 24 24"><path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/></svg>';   // Zahnrad wie Tab-Zahnrad (#dsgear)
function dsOpen(){
  if(DS.el||phoneDev()) return;
  try{ if(typeof wake==='function') wake(); }catch(e){}
  const s=document.querySelector('.screen')||document.body, o=document.createElement('div');
  o.className='dsov'; o.setAttribute('role','dialog'); o.setAttribute('aria-modal','true'); o.setAttribute('aria-label',dsT('Einstellungen'));
  o.innerHTML='<div class="dsbox"><div class="dsl"><div class="dshd">'+DS_MARK+'<div><h2>'+esc(dsT('Einstellungen'))+'</h2><p class="dsdev">'+esc(DEVICE_ID||'')+'</p></div></div>'+
    '<button type="button" class="dsback">'+esc(dsT('‹ Zurück'))+'</button></div><div class="dsrw"><div class="dswm" aria-hidden="true">'+DS_GEAR+'</div><div class="dsr" id="dsr"></div></div></div>';
  s.appendChild(o); DS.el=o; DS.d=null; DS.panelSel=null; DS.err=''; DS.view='load';
  ['pointerdown','keydown','input','scroll'].forEach(ev=>o.addEventListener(ev,dsPoke,true));
  o.addEventListener('click',dsClick);
    o.addEventListener('submit',e=>{ e.preventDefault(); dsUnlock(); });
  o.addEventListener('keydown',e=>{ if(e.key==='Escape'&&!o.querySelector('.dsdlg')){ e.preventDefault(); dsClose(); } });
  dsPoke(); dsRender(); dsLoad();
}
async function dsClose(abbruch){
  const o=DS.el; if(!o) return;
  if(abbruch) DS.panelSel=null;   // durch Ereignis (Klingel/Alarm) geschlossen: Panelwahl verwerfen, kein Neuladen
  clearTimeout(DS.idle); DS.el=null;
  const ps=DS.panelSel, cur=DS.d&&DS.d.current, had=DS.view==='main';
  o.remove();
  if(had&&ps&&ps!==cur) await dsApi('/api/device/prefs','POST',{prefs:{panel:ps}});   // Panel wechseln erst beim Schliessen (Server laedt das Panel neu)
  if(had||DS.view==='pw') dsApi('/api/device/unlock','POST',{lock:true});
  DS.d=null; DS.panelSel=null;
}
async function dsLoad(){
  const j=await dsApi('/api/device/prefs','GET');
  if(!DS.el) return;
  if(j.ok){ DS.d=j; DS.view='main'; }
  else if(j.status===401&&j.login) DS.view='pw';
  else if(j.status===400&&/Name/.test(j.error||'')) DS.view='noname';
  else if(j.status===401){ DS.view='gone'; }
  else DS.view='fail';
  dsRender();
}
async function dsUnlock(){
  const o=DS.el, i=o&&o.querySelector('#dspw'); if(!i||!i.value) return;
  const m=o.querySelector('.dsmsg'), b=o.querySelector('.dsbtn'); if(b) b.disabled=true;
  const j=await dsApi('/api/device/unlock','POST',{password:i.value});
  if(!DS.el) return;
  if(j.ok){ DS.view='load'; dsRender(); dsLoad(); return; }
  if(b) b.disabled=false;
  if(m) m.textContent=dsT(j.status===429?'Zu viele Versuche. Bitte warten.':'Passwort falsch');
  i.value=''; i.focus();
}
function dsRender(){
  const r=DS.el&&DS.el.querySelector('#dsr'); if(!r) return;
  const y=r.scrollTop, v=DS.view;
  if(v==='load') r.innerHTML='<p class="dsstd">'+esc(dsT('Lade …'))+'</p>';
  else if(v==='pw') r.innerHTML='<form class="dspw dstile"><p>'+esc(dsT('Geschützt. Bitte Passwort eingeben.'))+'</p><input type="password" id="dspw" autocomplete="off" aria-label="'+esc(dsT('Passwort'))+'">'+
    '<button class="dsbtn" type="submit">'+esc(dsT('Entsperren'))+'</button><div class="dsmsg" role="alert"></div></form>';
  else if(v==='noname') r.innerHTML='<p class="dsstd">'+esc(dsT('Dieses Gerät hat noch keinen Namen. Vergib ihn in der Konfiguration unter Geräte.'))+'</p>';
  else if(v==='main') r.innerHTML=dsMain();
  else r.innerHTML='<p class="dsstd">'+esc(dsT('Einstellungen gerade nicht verfügbar. Versuche es später noch einmal.'))+'</p>';
  r.scrollTop=y;
  if(v==='pw'){ const i=r.querySelector('#dspw'); if(i) i.focus(); }
}
function dsMain(){
  const d=DS.d, E=d.effective||{}, caps=d.caps||{}, tb=lpHost.type==='tbview';
  const val=k=>E[k]?E[k].value:undefined, chg=k=>!!E[k]&&E[k].src==='geändert';
  const pres=!!(caps.prox||caps.light), lite=!!caps.light, bri=lite||(tb&&!!caps.win);   // TbViewer setzt die Fensterhelligkeit auch ohne Sensor
  const rst=k=>chg(k)?'<button type="button" class="dsrst" data-rst="'+k+'" aria-label="'+esc(dsT('Auf Standard zurücksetzen'))+'" title="'+esc(dsT('Auf Standard zurücksetzen'))+'">↺</button>':'';
  // Zeile: Name (+ Zusatzzeile, "geändert") links, Bedienelement (+ Zuruecksetzen) rechts - wie die Eintraege der Detailseiten
  const row=(lb,k,ctl,sub)=>'<div class="dsrow"><div class="dslb"><b>'+esc(dsT(lb))+'</b>'+(chg(k)?'<small class="dschg">'+esc(dsT('geändert'))+'</small>':'')+(sub?'<small class="dsrest">'+esc(sub)+'</small>':'')+'</div>'+
    '<div class="dsctl">'+rst(k)+ctl+'</div></div>';
  // Schalter: dieselbe Komponente wie auf den Kacheln (.tswitch, Tippflaeche per ::after auf 44 px erweitert)
  const sw=(k,on,lb)=>'<button type="button" class="tswitch dssw'+(on?' on':'')+'" role="switch" aria-checked="'+(!!on)+'" data-k="'+k+'" aria-label="'+esc(dsT(lb))+'"><span class="knob"></span></button>';
  const pill=(attr,on,txt)=>'<button type="button" class="dspill" '+attr+' aria-pressed="'+(!!on)+'">'+esc(txt)+'</button>';
  let h='<div class="dsmain">';
  // Panel (nur wenn es etwas zu waehlen gibt): Panel-Titel, nicht die Kennung
  const pn=p=>(p.title&&p.title!==p.id)?p.title:(p.id==='default'?dsT('Standard-Panel'):(p.title||p.id));
  const pl=(d.panels||[]).filter(p=>p.id!=='__global__'), cur=DS.panelSel!==null?DS.panelSel:(d.current||val('panel')||'');
  if(pl.length>1){
    if(cur&&!pl.some(p=>p.id===cur)) pl.push({id:cur,title:cur});   // unbekannte Wahl nicht verlieren
    h+='<section class="dstile dst-p"><div class="dsh">'+esc(dsT('Panel'))+'</div><div class="dspills" role="group" aria-label="'+esc(dsT('Panel'))+'">'+
      pl.map(p=>pill('data-panel="'+esc(p.id)+'"',p.id===cur,pn(p))).join('')+'</div></section>';
  }
  // Toene
  const snd=[['ring','Klingel'],['alarm','Alarm'],['wake','Wecker'],['notify','Hinweis']].concat(tb?[['touch','Tipp']]:[])
    .filter(x=>x[0]!=='ring'||d.intercom!==false||chg('sound.ring'));   // Klingel ohne Tuerstation ausblenden
  h+='<section class="dstile dst-t"><div class="dsh">'+esc(dsT('Töne'))+'</div>'+snd.map(([k,lb])=>{ const key='sound.'+k; return row(lb,key,sw(key,val(key)!==false,lb)); }).join('')+'</section>';
  // Anzeige: Nachts, Praesenz, Helligkeit (nur mit passender Faehigkeit)
  const nd=val('nightDim')||0;
  h+='<section class="dstile dst-a"><div class="dsh">'+esc(dsT('Anzeige'))+'</div>'+
    row('Nachts abdunkeln','nightDim',sw('nightDim',nd>0,'Nachts abdunkeln'),nd>0?dsT('Abdunkeln auf {n} %').replace('{n}',100-nd):'');
  if(pres) h+=row('Präsenzerkennung','prox',sw('prox',val('prox')!==false,'Präsenzerkennung'));
  if(bri){ const ab=val('autoBright')!==false;
    h+=row('Helligkeit','autoBright','<div class="dspills" role="group" aria-label="'+esc(dsT('Helligkeit'))+'">'+
      '<button type="button" class="dspill" data-seg="1" aria-pressed="'+ab+'">'+esc(dsT(lite?'Auto':'System'))+'</button><button type="button" class="dspill" data-seg="0" aria-pressed="'+!ab+'">'+esc(dsT('Fest'))+'</button></div>');
    if(!ab){ const fx=val('brightFix')||80, vs=[20,40,60,70,80,90,100]; if(vs.indexOf(fx)<0) vs.push(fx); vs.sort((a,b)=>a-b);
      h+=row('Helligkeit fest','brightFix','<button type="button" class="dsstep" data-fixstep="-1" aria-label="−">−</button><span class="dsval" data-fixval="'+fx+'" aria-live="polite">'+fx+' %</span><button type="button" class="dsstep" data-fixstep="1" aria-label="+">+</button>'); } }
  h+='</section>';
  // Effekte (Werte gross baut der Server neu auf)
  const mv=val('motion')||'full';
  h+='<section class="dstile dst-f"><div class="dsh">'+esc(dsT('Effekte'))+'</div>'+
    row('Animation','motion','<div class="dspills" role="group" aria-label="'+esc(dsT('Animation'))+'">'+
      [['off','Keine'],['mid','Mittel'],['full','Viel']].map(([v,t])=>pill('data-motion="'+v+'"',v===mv,dsT(t))).join('')+'</div>')+
    [['contrast','Kontrast'],['sceneLight','Lichtszenen'],['bigValues','Werte groß']].map(([k,lb])=>row(lb,k,sw(k,val(k)===true,lb))).join('')+
    row('Animierte Symbole','iconAnim',sw('iconAnim',val('iconAnim')!==false,'Animierte Symbole'))+'</section>';
  h+='<div class="dsmsg" role="alert">'+esc(DS.err?dsT(DS.err):'')+'</div></div>';
  return h;
}
function dsClick(e){
  const t=e.target, o=DS.el; if(!o) return;
  if(t.closest('.dsback')){ dsClose(); return; }
  if(o.querySelector('.dsdlg')) return;
  const rb=t.closest('[data-rst]'); if(rb){ dsSet(rb.dataset.rst,null); return; }
  const sb=t.closest('.dssw'); if(sb){ dsToggle(sb.dataset.k,sb.getAttribute('aria-checked')!=='true'); return; }
  const sg=t.closest('[data-seg]'); if(sg){ dsSet('autoBright',sg.dataset.seg==='1'); return; }
  const mo=t.closest('[data-motion]'); if(mo){ dsSet('motion',mo.dataset.motion); return; }
  const pp=t.closest('[data-panel]'); if(pp){ DS.panelSel=pp.dataset.panel; dsRender(); return; }
  const fs=t.closest('[data-fixstep]'); if(fs){ dsFix(+fs.dataset.fixstep); return; }
  if(t===o) dsClose();
}
// Fest-Helligkeit: eine Stufe der Liste weiter/zurueck (20 ... 100 %)
function dsFix(dir){
  const d=DS.d; if(!d) return;
  const e=d.effective.brightFix, fx=(e&&e.value)||80, vs=[20,40,60,70,80,90,100]; if(vs.indexOf(fx)<0) vs.push(fx); vs.sort((a,b)=>a-b);
  const n=vs[Math.max(0,Math.min(vs.length-1,vs.indexOf(fx)+dir))]; if(n!==fx) dsSet('brightFix',n);
}
function dsConfirmAlarm(){
  return new Promise(res=>{
    const o=DS.el; if(!o) return res(false);
    const c=document.createElement('div'); c.className='dsdlg';
    c.innerHTML='<div role="alertdialog" aria-modal="true" aria-label="'+esc(dsT('Alarm ausschalten?'))+'"><h3>'+esc(dsT('Alarm ausschalten?'))+'</h3><p>'+
      esc(dsT('Ton aus – das Vollbild bleibt.'))+'</p><div class="dsbtns"><button type="button" class="dsbtn" data-no>'+
      esc(dsT('Alarm bleibt an'))+'</button><button type="button" class="dsbtn warn" data-yes>'+esc(dsT('Ausschalten'))+'</button></div></div>';
    const done=v=>{ c.remove(); res(v); };
    c.addEventListener('click',ev=>{ if(ev.target.closest('[data-yes]')) done(true); else if(ev.target.closest('[data-no]')||ev.target===c) done(false); });
    c.addEventListener('keydown',ev=>{ if(ev.key==='Escape'){ ev.preventDefault(); ev.stopPropagation(); done(false); } });
    o.appendChild(c); c.querySelector('[data-no]').focus();
  });
}
async function dsToggle(k,on){
  if(k==='sound.alarm'&&!on&&!(await dsConfirmAlarm())) return;   // Alarm aus: erst nachfragen
  let v=on;
  if(k==='nightDim'){ const s=(DS.d.std||{}).nightDim; v=on?(s>0?s:65):0; }
  dsSet(k,v);
}
// Wert setzen (null = zurueck auf Standard); entspricht er dem Standard, wird er nicht als "geaendert" gespeichert
function dsSet(k,v){
  const d=DS.d; if(!d) return Promise.resolve();
  const s=(d.std||{})[k]; if(v!==null&&s!==undefined&&v===s) v=null;
  d.effective[k]={value:v===null?s:v,src:v===null?'standard':'geändert'};   // sofort anzeigen
  DS.err=''; dsRender();
  const patch=k.indexOf('sound.')===0?{sound:{[k.slice(6)]:v}}:{[k]:v};
  DS.q=DS.q.then(async()=>{
    const j=await dsApi('/api/device/prefs','POST',{prefs:patch});
    if(!DS.el) return;
    if(j.ok) DS.d=j; else { DS.err='Nicht gespeichert. Verbindung prüfen.'; const g=await dsApi('/api/device/prefs','GET'); if(g.ok&&DS.el) DS.d=g; }
    dsRender();
  });
  return DS.q;
}
// 5 schnelle Tipps (Abstand < 500 ms, alle innerhalb 40 px) auf einer NICHT bedienbaren Flaeche
// (Dashboard-Hintergrund/Uhr, Leerflaeche der Tab-Leiste) oeffnen die Einstellungen - nicht am Handy;
// im TbViewer laeuft das nativ (Infoseite, dort der Knopf "Einstellungen"). Gesperrt, solange
// ein Dialog/Overlay (PIN, Alarm, Menue, Einstellungen) offen ist.
(function(){
  let n=0,last=0,px=0,py=0,swC=false,swT=0;
  const BEDIENBAR='button,a,input,select,textarea,label,summary,[role=button],[role=switch],[role=tab],[data-uuid],.tile,.tab';
  const OFFEN='.pinov,.dsov,.secal,.menuov,.stsheet:not([hidden]),[role=dialog],[role=alertdialog]';
  function frei(t){
    if(!t||!t.closest) return false;
    if(t.closest(OFFEN)||document.querySelector(OFFEN)) return false;
    if(t.id==='tabs') return true;                                   // Leerflaeche zwischen den Tabs
    if(t.closest(BEDIENBAR)) return false;
    // Dashboard: eigener Hintergrund (Fenster, Raster zwischen den Widgets, Kopfleiste) und Uhr/Datum - nie die Widgets selbst
    // (der erste Tipp schliesst das Dashboard: die folgenden landen auf leerem Raster/Hintergrund darunter)
    return t.id==='saver'||t.id==='svGrid'||t.id==='svBar'||!!t.closest('.sv-clock,.sv-hint')||
      t.id==='grid'||t.classList.contains('empty')||t.classList.contains('screen');
  }
  document.addEventListener('pointerdown',e=>{
    if(lpHost.type==='tbview'||DS.el||phoneDev()) return;
    const t=Date.now(), near=Math.hypot(e.clientX-px,e.clientY-py)<=40;
    if(n>0&&t-last<500&&near&&!document.querySelector(OFFEN)){
      // Durchtippsperre: Folgetipp einer laufenden Serie zaehlt und erreicht nichts darunter
      // (egal, was dort liegt) - Muster wie _svSwallow beim Verlassen des Dashboards
      e.stopImmediatePropagation(); e.preventDefault(); swC=true; clearTimeout(swT); swT=setTimeout(()=>{swC=false;},600);
      n++; last=t; px=e.clientX; py=e.clientY;
      if(n>=5){ n=0; dsOpen(); }
      return;
    }
    if(!frei(e.target)){ n=0; return; }
    n=1; last=t; px=e.clientX; py=e.clientY;
  },true);
  // den auf einen verschluckten Tipp folgenden click ebenfalls verschlucken
  document.addEventListener('click',e=>{ if(swC){ swC=false; clearTimeout(swT); e.stopImmediatePropagation(); e.preventDefault(); } },true);
})();
// Vom Miniserver als gesichert gemeldete Bausteine (Server: {t:'sec'}). Jeder Bedienweg
// (Pane, Slider, Widget, Szene ...) geht ueber sendCmd/sendCmdQ und fragt dann die PIN ab.
let SEC=new Set();
function isSec(uuid){ return SEC.has(uuid); }
function sendCmdQ(uuid,cmd,secured){ if(secured||isSec(uuid)) doSecure(uuid,cmd,''); else send({t:'cmd',uuid,cmd}); }
// rel: Loslassen einer Halten-Taste; geht nach dem Druck mit derselben PIN raus
// (das Loslassen waehrend der Abfrage darf sie nicht ersetzen, Upstream #99).
function pinName(uuid){ const r=stack[stack.length-1]||{}; if(view&&view.title&&!saverOn()&&r.view==='control'&&(r.id===uuid||String(uuid).startsWith(r.id+'/'))) return view.title;
  const t=[...((view&&view.items)||[]),...Object.values((saverData&&saverData.tiles)||{})].find(x=>x&&(x.id===uuid||x.uuid===uuid||(x.nav&&x.nav.id===uuid))); return (t&&(t.label||t.name))||''; }
function doSecure(uuid,cmd,msg,rel){
  askPin(pin=>{ if(pin==null){pendingSecure=null;window.dispatchEvent(new Event('pinweg'));return;} pendingSecure={uuid,cmd,rel}; send({t:'cmd',uuid,cmd,pin});
    if(rel) send({t:'cmd',uuid:rel.uuid,cmd:rel.cmd,pin}); }, msg, pinName(uuid));
}
function sendCmd(uuid,cmd,secured){ markSent(); sendCmdQ(uuid,cmd,secured); }
// Rueckmeldung (Mockup): Knopf reagiert sofort (:active ohne Verzoegerung) und
// pulsiert als "gesendet", bis der Miniserver mit einer neuen Ansicht antwortet
// (hoechstens 1,5 s). Gilt fuer Knoepfe, Kacheln, Szenen und Mini-Buttons.
let _pressEl=null;
document.addEventListener('pointerdown',e=>{ _pressEl=e.target.closest&&e.target.closest('.btn,.scene,.sbar,.tile,.ub,.tswitch,.tapbtn,.tb'); },true);
// Schalten beim Loslassen: nur, wenn der Finger auf DERSELBEN Taste aufgesetzt hat (Menue und
// Navigation reagieren schon beim Aufsetzen, der click traefe sonst die Taste darunter) und ihr
// Befehl noch derselbe ist (haelt der Rollladen dazwischen an, wuerde aus "Stopp" eine neue Fahrt).
// Ein Wisch loest keinen click aus. befehl() -> {uuid,cmd} | null
function tippen(n,befehl,tun){
  const sig=()=>{ const c=befehl(); return c?c.uuid+'/'+c.cmd:''; }; let vor='';
  n.addEventListener('pointerdown',ev=>{ ev.preventDefault(); vor=sig(); });
  n.addEventListener('click',ev=>{ ev.stopPropagation(); if(_pressEl!==n||!vor||sig()!==vor) return; tun(befehl()); }); }
function markSent(){ const n=_pressEl; if(!n) return; n.classList.add('sent'); clearTimeout(n._sentT);
  n._sentT=setTimeout(()=>n.classList.remove('sent'),1500); }
function clearSent(){ document.querySelectorAll('.sent').forEach(n=>{ clearTimeout(n._sentT); n.classList.remove('sent'); }); }
const SLD_STEP=5;   // Schrittweite der -/+ Tasten am Schieberegler (Lautstaerke etc.)
// Fuellstand der Leiste als CSS-Var --p (Prozent) setzen -> gefuellte Anzeige
// unabhaengig vom nativen accent-color-Rendering des jeweiligen WebViews.
function sldFill(sld){ if(!sld)return;
  const min=+sld.min||0, max=(sld.max!==''?+sld.max:100);
  const p=max>min?((+sld.value-min)/(max-min))*100:0;
  sld.style.setProperty('--p', Math.max(0,Math.min(100,p))+'%'); }
// ---- Grosse Zahlen (Mockup): Ganzzahl gross, Nachkommastelle + Einheit
// kleiner und heller ("21" + ",5°"). Texte ohne fuehrende Zahl bleiben wie sie sind.
function fmtBig(t){
  t=(t==null?'':String(t));
  const m=t.match(/^(\s*[-−]?\d+)((?:[.,]\d+)?)(.*)$/);
  if(!m) return esc(t);
  const rest=m[2]+m[3];
  return esc(m[1])+(rest.trim()?'<small>'+esc(rest)+'</small>':'');
}
// Grosse Zahl so weit verkleinern, dass sie in ihre Zeile passt (lange Werte).
function fitBig(g){
  g.querySelectorAll('.pbig:not(.lst)').forEach(e=>{ e.style.fontSize='';
    let fs=parseFloat(getComputedStyle(e).fontSize)||100;
    for(let i=0;i<8&&e.scrollWidth>e.clientWidth+1&&fs>36;i++){ fs*=0.85; e.style.fontSize=fs+'px'; } });
  // ... und in die Hoehe: steht unter dem Wert noch etwas (z.B. Weckzeiten-
  // Liste), darf der obere Bereich nicht ueberlaufen. Erst die Zahl kleiner,
  // reicht das nicht, das Symbol-Kreis weglassen.
  // Regler-Flaeche: Zahl samt Beschriftung muss in die Flaeche passen
  g.querySelectorAll('.dimcard').forEach(card=>{ const tx=card.querySelector('.dimtxt'), b=tx&&tx.querySelector('.pbig'); if(!b) return;
    let f=parseFloat(getComputedStyle(b).fontSize)||100;
    for(let i=0;i<10&&tx.offsetHeight>card.clientHeight-8&&f>36;i++){ f*=0.85; b.style.fontSize=f+'px'; } });
  const top=g.querySelector('.pantop'), pb=top&&top.querySelector(':scope>.pbig:not(.lst)'); if(!top||!pb) return;
  const hero=top.querySelector(':scope>.hero'); if(hero) hero.style.display='';
  let fs=parseFloat(getComputedStyle(pb).fontSize)||100;
  for(let i=0;i<10&&top.scrollHeight>top.clientHeight+1;i++){
    if(fs>48){ fs*=0.85; pb.style.fontSize=fs+'px'; } else if(hero&&hero.style.display!=='none'){ hero.style.display='none'; } else break; }
}
