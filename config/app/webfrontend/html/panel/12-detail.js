// ---- Listenstandard (Designsystem "Listen"): eine Zeile fuer scenes, mlist und log ----
// Auswahl (z-wahl) = einzelne Felder; jede andere Liste ist EINE Karte mit Haarlinien (karte), Zustand immer rechts.
// Art einer Zeile = was ein Tipp tut. z-wahl waehlt (Befehl), z-auf oeffnet eine Seite (Pfeil), z-tun hat eigene
// Tasten/Regler, z-zeig zeigt nur an. "tun" zusaetzlich an z-auf, wenn die Zeile auch Tasten traegt.
function zeilenArt(r){ const tun=r.sld||r.vol||r.pill||r.btn||(r.btns||[]).length||(r.tog&&r.tog.cmd);
  return 'lz '+(r.nav?'z-auf'+(tun?' tun':''):tun?'z-tun tun':r.cmd?'z-wahl':'z-zeig')+(r.tone?' t-'+esc(r.tone):''); }
// Klassen der Liste: Mindestbreite einer Spalte (l-name, l-wort, l-tun), Haarlinien-Liste, Anzahl
function listenArt(rows){ const a=(rows||[]).map(zeilenArt), n=a.length, tun=a.some(x=>/ tun/.test(x)), wort=(rows||[]).some(r=>r.nav||(r.val!=null&&r.val!==''));
  return ' liste '+(tun?'l-tun':wort||n<3?'l-wort':'l-name')+(a.some(x=>/z-wahl/.test(x))?'':' karte'+((rows||[]).some(r=>r.nav)?' l-pfeil':'')+((rows||[]).some(r=>r.icon)?' l-ico':''))+(n>4?' l-viele':'')+(n===1?' l-eins':''); }
// Zustandswort immer gross ("Offen", "Unscharf"); Werte bleiben, wie sie sind
function gross(s){ s=String(s==null?'':s); return /^[a-zäöü]/.test(s)?s[0].toUpperCase()+s.slice(1):s; }
function logHtml(b){ const w=Math.max(0,...(b.rows||[]).map(r=>(r.t||'').length)); return (b.rows||[]).map(r=>'<div class="lz z-zeig'+(r.tone?' t-'+esc(r.tone):'')+'"><b style="--zw:'+w+'ch">'+esc(r.t||'')+'</b><span>'+esc(r.text||'')+'</span></div>').join(''); }
function kpisHtml(b){ return (b.items||[]).map(k=>'<div><span>'+esc(k.l)+'</span><b>'+esc(k.v==null||k.v===''?'–':k.v)+'</b></div>').join(''); }
// ---- Detailseiten im Mockup-Stil: Szenen, Beschattung, Dimmen ----
function bindLive(g,blocks){
  const sc=blocks.find(b=>b.k==='scenes');
  // 'click' statt 'pointerdown': der Browser loest click nur aus, wenn der
  // Finger nicht gewischt hat - so laesst sich durch die Szenen scrollen, ohne
  // die Szene unter dem Finger zu schalten (wie bei den Kacheln).
  if(sc){ g._scenes=sc.items; g.querySelectorAll('.scene').forEach(n=>n.addEventListener('click',()=>{
    if(justLeftSaver()) return;
    const it=(g._scenes||[])[+n.dataset.s]; if(!it) return;
    if(it.nav){ zoomFrom(n); _crumbNext={lvl:stack.length, html:svg(ICONS[it.icon]||ICONS.info)}; nav(it.nav); return; }
    if(it.cmd){ _pressEl=n; sendCmd(it.cmd.uuid,it.cmd.cmd,view&&view.secured); } })); }
  const sh=blocks.find(b=>b.k==='shade');
  if(sh){ g._shade=sh; g.querySelectorAll('.sbar[data-dir]').forEach(n=>tippen(n, ()=>((g._shade||{})[n.dataset.dir]||{}).cmd, c=>sendCmd(c.uuid,c.cmd,view&&view.secured))); }
  const dm=blocks.find(b=>b.k==='dim'), card=g.querySelector('.dimcard');
  if(dm&&card&&dm.ro){ g._dim=dm; dimPaint(card,dm.value,dm); }
  else if(dm&&card){ g._dim=dm; dimPaint(card,dm.value,dm);
    let drag=false, v=dm.value;
    const at=y=>{ const r=card.getBoundingClientRect(), d=g._dim;
      let x=d.min+(1-(y-r.top)/r.height)*(d.max-d.min); const st=+d.step||1;
      return Math.round(Math.max(d.min,Math.min(d.max,x))/st)*st; };
    card.addEventListener('pointerdown',e=>{ e.preventDefault(); if(e.target.closest('.dimpm')) return; drag=true; card._drag=true; card.setPointerCapture(e.pointerId); v=at(e.clientY); dimPaint(card,v,g._dim); });
    // -/+ an der Flaeche (+ oben, - unten): ein Schritt (pm) vom angezeigten Wert, sofort senden
    card.querySelectorAll('.dimpm [data-dpm]').forEach(n=>n.addEventListener('pointerdown',e=>{ e.preventDefault(); e.stopPropagation();
      const d=g._dim, st=+d.step||1, cur=card._v!=null?card._v:d.value;
      const nv=+(Math.round(Math.max(d.min,Math.min(d.max,cur+(+n.dataset.dpm)*(+d.pm||st)))/st)*st).toFixed(stellen(st));
      if(nv===cur) return; v=nv; const b=card.querySelector('.pbig'), old=b?b.textContent:''; dimPaint(card,nv,d);
      if(b&&!rollDigits(b,old)){ b.classList.remove('an-val'); void b.offsetWidth; b.classList.add('an-val'); }
      _pressEl=n; sendCmdQ(d.cmd.uuid,d.cmd.tmpl.replace('{v}',nv),view&&view.secured); }));
    card.addEventListener('pointermove',e=>{ if(drag){ v=at(e.clientY); dimPaint(card,v,g._dim); } });
    const end=()=>{ if(!drag) return; drag=false; card._drag=false; const d=g._dim; sendCmdQ(d.cmd.uuid,d.cmd.tmpl.replace('{v}',v)); };
    card.addEventListener('pointerup',end); card.addEventListener('pointercancel',end); }
}
// ---- Lichtszenen: Piktogramm zeigt das Licht der Szene (Option "sceneLight") ----
// Kern = Lichtfarbe, Bogen um den Kern = Helligkeit (Anteil des Rings). Alle
// Szenen haben dieselbe Grundform und Groesse (24er Raster, ein Ring + Kern);
// "Aus"/unbekannt = leerer gestrichelter Kern ohne Bogen. Werte liefert der
// Server: live, gelernt oder aus dem Namen geschaetzt (dann ohne %-Angabe).
let SCENE_LIGHT = false;
function sceneLightIco(l){
  l=l||{}; const b=Math.max(0,Math.min(100,+l.b||0)), C=2*Math.PI*10, on=b>0;
  return '<svg class="sli" viewBox="0 0 24 24" aria-hidden="true">'+
    '<circle cx="12" cy="12" r="10" style="fill:none;stroke:currentColor;stroke-width:2;opacity:.22"/>'+
    (on?'<circle cx="12" cy="12" r="10" transform="rotate(-90 12 12)" style="fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-dasharray:'+(C*b/100).toFixed(1)+' '+C.toFixed(1)+'"/>':'')+
    (on?'<circle cx="12" cy="12" r="5" style="fill:'+esc(l.c||'#ffe2b0')+';stroke:currentColor;stroke-width:1.6"/>'
       :'<circle cx="12" cy="12" r="5" style="fill:none;stroke:currentColor;stroke-width:1.6;stroke-dasharray:2.4 2.4;opacity:.6"/>')+
    '</svg>';
}
function sceneIco(it){ return (SCENE_LIGHT&&it.icon==='mood') ? sceneLightIco(it.light) : svg(ICONS[it.icon]||ICONS.mood); }
// Unterzeile einer Szene: nur ein Text vom Server (keine Helligkeit in %,
// die zeigt bei "Lichtszenen" schon das Symbol)
function sceneSub(it){ return it.sub||''; }
// Beschattung: Stellung in %; Tor: Oeffnung ("40 % offen")
function shadeTxt(b){ return b.pct==null?'–':(b.pct+(b.dir==='open'&&!b.lbl?' % offen':' %')); }   // beschriftet (Tor): Zustand steht darunter
// Audio: Lautstaerke-Balken (+ ueber, - unter, Ziehen stellt ein). lock: Zone steht - ein Lautstaerkebefehl
// wuerde sie einschalten, deshalb ausgegraut
function avPaint(g,vol,roll){ const bar=g.querySelector('.avbar'); if(!bar||!vol) return;
  const p=vol.max>vol.min?(vol.value-vol.min)/(vol.max-vol.min)*100:0, av=bar.parentNode;
  av.classList.toggle('lock',!!vol.lock); av.setAttribute('aria-disabled',vol.lock?'true':'false');
  bar.querySelector('i').style.height=Math.max(0,Math.min(100,p))+'%';
  const t=String(Math.round(vol.value)); const b=bar.querySelector('b'); b.classList.toggle('auf',p/100*bar.clientHeight>16);   // Zahl liegt auf der Fuellung
  if(b.textContent!==t){ const old=b.textContent; b.textContent=t; if(roll) rollDigits(b,old); } }
// Lautstaerke vom Server zeigen. Kurz nach einem eigenen Tipp und waehrend des Ziehens gilt der eigene
// Wert: die Bestaetigung des ersten Tipps setzte sonst den zweiten zurueck. Danach zaehlt die letzte Meldung.
function avSoll(g,vol){ const a=g._am; a.echt=vol; if(Date.now()<(a.bis||0)&&!vol.lock){ a.srv=vol; return; } a.vol=Object.assign({},vol); avPaint(g,vol); }
function avEigen(g){ const a=g._am; a.srv=null; a.bis=Date.now()+1500; clearTimeout(a.t);
  a.t=setTimeout(()=>{ a.bis=0; if(g._am===a&&a.srv) avSoll(g,a.srv); },1500); }
function avZurueck(g){ const a=g._am; if(!a||!a.echt) return; clearTimeout(a.t); a.bis=0; avSoll(g,a.echt); }
function avolHtml(cls){ return '<div class="avol'+(cls||'')+'"><div class="btn" data-av="1" role="button" aria-label="'+esc(dsT('Lauter'))+'">'+svg(ICONS.plus)+'</div><div class="avbar"><i></i><b></b></div><div class="btn" data-av="-1" role="button" aria-label="'+esc(dsT('Leiser'))+'">'+svg(ICONS.minus)+'</div></div>'; }
// Gesendet wird immer die Aenderung ({d}), der Server rechnet: Tipps an zwei Panels zaehlen zusammen.
function bindAudio(g,am){
  if(!am||!am.vol) return; g._am={vol:Object.assign({},am.vol),echt:am.vol}; avPaint(g,am.vol);
  const setV=(v,roll,alt)=>{ const vol=g._am.vol; v=Math.round(Math.max(vol.min,Math.min(vol.max,v))); alt=Math.round(alt); vol.value=v; avPaint(g,vol,roll); avEigen(g);
    if(v!==alt) sendCmdQ(vol.cmd.uuid,vol.cmd.tmpl.replace('{d}',v-alt),view&&view.secured); };
  g.querySelectorAll('.avol [data-av]').forEach(b=>b.addEventListener('click',()=>{ const vol=g._am.vol; if(vol.lock) return; _pressEl=b; markSent(); setV(vol.value+5*(+b.dataset.av),true,vol.value); }));
  // Ziehen zaehlt ab dem jetzigen Wert (nicht ab der Fingerposition: ein Streifen am oberen Ende
  // machte sonst schlagartig laut). Tipp allein aendert nichts, abgebrochene Geste sendet nichts.
  const bar=g.querySelector('.avbar'); let drag=false, y0=0, v0=0, weit=false;
  bar.addEventListener('pointerdown',e=>{ e.preventDefault(); const a=g._am; if(a.vol.lock) return; drag=true; weit=false; y0=e.clientY; v0=a.vol.value; clearTimeout(a.t); a.bis=Infinity; bar.setPointerCapture(e.pointerId); });
  bar.addEventListener('pointermove',e=>{ if(!drag) return; const d=y0-e.clientY; if(!weit&&Math.abs(d)<6) return; weit=true;
    const vol=g._am.vol, h=Math.max(100,bar.clientHeight); vol.value=Math.max(vol.min,Math.min(vol.max,v0+d/h*(vol.max-vol.min))); avPaint(g,vol); });
  bar.addEventListener('pointerup',()=>{ if(!drag) return; drag=false; if(weit) setV(g._am.vol.value,false,v0); else avZurueck(g); });
  bar.addEventListener('pointercancel',()=>{ if(!drag) return; drag=false; avZurueck(g); });
}
// PIN abgebrochen: nichts gesendet, also wieder der echte Wert
window.addEventListener('pinweg',()=>{ avZurueck(el('grid')); document.querySelectorAll('.svw-player').forEach(c=>c._am&&avZurueck(c));
  document.querySelectorAll('[data-mk="mlist"]').forEach(mVolEnde); });
// ---- Wecker-Eintrag bearbeiten (lokal aendern, "Speichern" schickt ihn) ----
function alarmEditHtml(b){
  const col=(k,val)=>'<div class="aecol"><b class="pbig aev" data-aev="'+k+'">'+val+'</b>'+
    '<div class="aepm"><span class="mbtn" data-ae="'+k+'-" role="button" aria-label="−">'+svg(ICONS.minus)+'</span>'+
    '<span class="mbtn" data-ae="'+k+'+" role="button" aria-label="+">'+svg(ICONS.plus)+'</span></div></div>';
  const h=Math.floor(b.secs/3600)%24, m=Math.floor((b.secs%3600)/60);
  // Nachtlicht-Eintraege kennen keine Wochentage, nur einmal/taeglich (Doku AlarmClock: daily)
  const days=b.nl
    ? '<div class="mseg aenl"><div class="'+(b.daily?'':'on')+'" data-anl="0">'+esc(dsT('Einmal'))+'</div><div class="'+(b.daily?'on':'')+'" data-anl="1">'+esc(dsT('Täglich'))+'</div></div>'
    : '<div class="aedays">'+b.days.map((d,i)=>'<div class="btn'+(d.on?' on':'')+(d.mode?'':' ro')+'" data-ad="'+i+'">'+esc(d.k)+'</div>').join('')+'</div>';
  return '<div class="aedit">'+
    '<div class="aetime">'+col('h',String(h).padStart(2,'0'))+'<b class="pbig aesep">:</b>'+col('m',String(m).padStart(2,'0'))+'</div>'+
    days+'<div class="mline"><span class="mchip" data-aa="1" role="switch" aria-checked="'+(b.active?'true':'false')+'">'+esc(dsT('Aktiv'))+mTog(b.active,false)+'</span></div>'+
    '<div class="brow act n2"><div class="btn" data-acancel="1">'+esc(dsT('Abbrechen'))+'</div><div class="btn on" data-asave="1">'+esc(dsT('Übernehmen'))+'</div></div></div>';
}
// Loxone nimmt im Befehl nur harmlose Zeichen: Name prozentkodiert, auch ! ' * ~
function encCmd(t){ return encodeURIComponent(t).replace(/[!'*~]/g,c=>'%'+c.charCodeAt(0).toString(16).toUpperCase()); }
function bindAlarmEdit(g,blocks){
  const b=blocks.find(x=>x.k==='alarmedit'); if(!b) return;
  const st={secs:b.secs, active:b.active, daily:!!b.daily, days:b.days.map(d=>Object.assign({},d))};
  const paint=()=>{ const h=Math.floor(st.secs/3600)%24, m=Math.floor((st.secs%3600)/60);
    g.querySelector('[data-aev="h"]').textContent=String(h).padStart(2,'0');
    g.querySelector('[data-aev="m"]').textContent=String(m).padStart(2,'0');
    g.querySelectorAll('[data-ad]').forEach(n=>n.classList.toggle('on',!!st.days[+n.dataset.ad].on));
    g.querySelectorAll('[data-anl]').forEach(n=>n.classList.toggle('on',(n.dataset.anl==='1')===st.daily));
    const t=g.querySelector('[data-aa] .mtog'); if(t){ t.classList.toggle('on',st.active); t.parentNode.setAttribute('aria-checked',String(!!st.active)); } };
  // - / +: Stunde in 1er-, Minute in 5er-Schritten; gedrueckt halten wiederholt
  g.querySelectorAll('[data-ae]').forEach(n=>{ const k=n.dataset.ae[0], dir=n.dataset.ae[1]==='+'?1:-1; let t=null, r=null;
    const step=()=>{ st.secs=((st.secs+(k==='h'?3600:300)*dir)%86400+86400)%86400; paint(); };
    const stop=()=>{ clearTimeout(t); clearInterval(r); if(_aeStop===stop) _aeStop=null; };
    n.addEventListener('pointerdown',e=>{ e.preventDefault(); if(_aeStop) _aeStop(); stop(); try{ n.setPointerCapture(e.pointerId); }catch(_){}
      step(); _aeStop=stop; t=setTimeout(()=>{ r=setInterval(step,120); },450); });   // stop(): zweiter Druck vor dem Loslassen liesse sonst ein Intervall laufen
    n.addEventListener('pointerup',stop); n.addEventListener('pointerleave',stop); n.addEventListener('pointercancel',stop); n.addEventListener('lostpointercapture',stop); });
  g.querySelectorAll('[data-ad]').forEach(n=>n.addEventListener('click',()=>{ const d=st.days[+n.dataset.ad]; if(!d.mode) return; d.on=!d.on; paint(); }));
  g.querySelectorAll('[data-anl]').forEach(n=>n.addEventListener('click',()=>{ st.daily=n.dataset.anl==='1'; paint(); }));
  g.querySelectorAll('[data-aa]').forEach(n=>n.addEventListener('click',()=>{ st.active=!st.active; paint(); }));
  const cn=g.querySelector('[data-acancel]'); if(cn) cn.addEventListener('click',()=>back());
  const sv=g.querySelector('[data-asave]');
  if(sv) sv.addEventListener('click',()=>{ _pressEl=sv; markSent();
    const last=b.nl?(st.daily?'1':'0'):st.days.filter(d=>d.on&&d.mode).map(d=>d.mode).concat(b.other||[]).join(',');
    const cmd='entryList/put/'+encCmd(b.eid)+'/'+encCmd(b.name)+'/'+st.secs+'/'+(st.active?1:0)+'/'+last;
    // Gesicherter Wecker: erst nach der PIN zurueck (Abbruch laesst die Aenderungen stehen)
    const go=()=>{ if(ws&&ws.readyState===1) setTimeout(()=>back(),400); };   // ohne Verbindung stehen bleiben, die Eingabe ginge sonst verloren
    if((view&&view.secured)||isSec(b.uuid)) askPin(pin=>{ if(pin==null) return; pendingSecure={uuid:b.uuid,cmd}; send({t:'cmd',uuid:b.uuid,cmd,pin}); go(); },'',pinName(b.uuid));
    else { sendCmdQ(b.uuid,cmd); go(); } });
}
var _aeStop=null;   // laufende Wiederholung von -/+ (Wecker); renderPanel beendet sie
// Pfeil der Beschattung/des Tors; mit lbl darunter beschriftet ("Auf"/"Ab", "Öffnen"/"Schließen")
function shArrow(b,k){ const c=b[k]||{}, lb=c.label||'';
  const a='<div class="sbar'+(c.on?' on':'')+'" data-dir="'+k+'" role="button"'+(lb?' aria-label="'+esc(lb)+'"':'')+'>'+svg(ICONS[k])+'</div>';
  return b.lbl&&lb?'<div class="shb">'+a+'<span>'+esc(lb)+'</span></div>':a; }
function dimPaint(card,v,d){
  card._v=v;
  const p=d.max>d.min?(v-d.min)/(d.max-d.min)*100:0;
  const f=card.querySelector('i'); if(f) f.style.height=Math.max(0,Math.min(100,p))+'%';
  const b=card.querySelector('.pbig'); const h=fmtBig(dimText(v,d)); if(b&&b._h!==h){ b._h=h; b.innerHTML=h; }   // _h statt innerHTML: gerollte Ziffern bleiben stehen
}
// Wert fuer die Flaeche: Prozent (Dimmer) oder z.B. 22,5° (Klima, 0,5er-Schritte)
function dimText(v,d){ const st=+d.step||1;
  const n=st<1?Number(v).toFixed(1).replace('.',','):String(Math.round(v));
  return n+(d.unit!=null?d.unit:' %'); }
// In-place: Werte der Mockup-Bloecke nachziehen (Struktur ist gleich).
function patchLive(g,blocks){
  const stt=blocks.find(b=>b.k==='state'), se=g.querySelector('.dstate');
  if(stt&&se){ const cls='dstate tone-'+(stt.tone||'idle'); if(se.className!==cls) se.className=cls;
    const pb=se.querySelector('.pbig'), h=fmtBig(stt.text); if(pb&&pb.innerHTML!==h) pb.innerHTML=h;
    const su=se.querySelector('.ssub'); if(su&&su.textContent!==(stt.sub||'')) su.textContent=stt.sub||''; }
  const am=blocks.find(b=>b.k==='audiomid');
  if(am){ const t=g.querySelector('.amt b'), u=g.querySelector('.amt span');
    if(t&&t.textContent!==am.title) t.textContent=am.title; if(u&&u.textContent!==am.sub) u.textContent=am.sub;
    const gi=g.querySelector('.amt .agrp i'); if(gi&&gi.textContent!==(am.grp||'')) gi.textContent=am.grp||'';
    if(am.vol&&g._am) avSoll(g,am.vol); }
  const za=blocks.find(b=>b.k==='avol'); if(za&&g._am) avSoll(g,za.vol);
  const lg=blocks.find(b=>b.k==='log'), le=g.querySelector('.dlog');
  if(lg&&le){ const h=logHtml(lg); if(le.innerHTML!==h) le.innerHTML=h; }
  const kp=blocks.find(b=>b.k==='kpis'), ke=g.querySelector('.kpis');
  if(kp&&ke){ const h=kpisHtml(kp); if(ke.innerHTML!==h) ke.innerHTML=h; }
  const vd=blocks.find(b=>b.k==='video'), ve=g.querySelector('.video');
  if(vd&&ve){ let bl=ve.querySelector('.vbell'); if(vd.bell&&!bl){ bl=document.createElement('span'); bl.className='vbell'; bl.innerHTML=VBELL; ve.appendChild(bl); } else if(!vd.bell&&bl) bl.remove(); }
  const sc=blocks.find(b=>b.k==='scenes');
  if(sc){ g._scenes=sc.items; g.querySelectorAll('.scene').forEach(n=>{ const it=sc.items[+n.dataset.s]; if(!it) return;
    n.classList.toggle('on',!!it.on); const lb=n.querySelector('b'); if(lb&&lb.textContent!==it.label) lb.textContent=it.label;
    const su=n.querySelector('.ssub'), st=sceneSub(it); if(su&&su.textContent!==st) su.textContent=st;
    const sv=n.querySelector('.sv'); if(sv&&it.val!=null){ const w=gross(it.val); if(sv.textContent!==w) sv.textContent=w; sv.classList.toggle('b',!!it.vb); }   // Zustandswort (Fenster offen/geschlossen)
    const ic=n.querySelector('.sico'), ih=sceneIco(it); if(ic&&ic._h!==ih){ ic.innerHTML=ih; ic._h=ih; } }); }
  const sh=blocks.find(b=>b.k==='shade');
  if(sh){ g._shade=sh; const f=g.querySelector('.sbar.pos i'); if(f) f.style.height=(sh.pct==null?0:sh.pct)+'%';
    const b=g.querySelector('.sbar.pos .pbig'); const h=fmtBig(shadeTxt(sh)); if(b&&b.innerHTML!==h) b.innerHTML=h;
    const u=g.querySelector('.sbar[data-dir="up"]'), d=g.querySelector('.sbar[data-dir="down"]');
    [[u,sh.up],[d,sh.down]].forEach(([n,c])=>{ if(!n||!c) return; n.classList.toggle('on',!!c.on);
      const lb=c.label||'', w=n.parentNode.querySelector('.shb>span'); if(lb&&n.getAttribute('aria-label')!==lb) n.setAttribute('aria-label',lb); if(w&&w.textContent!==lb) w.textContent=lb; }); }
  const ib=blocks.find(b=>b.k==='ist');
  if(ib){ g._ist=ib; const e=g.querySelector('.istrow .pbig'), h=fmtBig(ib.text);
    if(e){ if((e._h||e.innerHTML)!==h){ const old=e.textContent; e.innerHTML=h; e._h=h; if(g._istT&&Date.now()-g._istT<3000) rollDigits(e,old); }   // nur nach eigenem -/+, nicht bei Live-Werten
      e.className='pbig'+bigTone(ib.tone); }
    const r=g.querySelector('.istrow'), rc=istCls(ib); if(r&&r.className.replace(' glq','')!==rc) r.className=rc; }
  const sl=blocks.find(b=>b.k==='sline');
  if(sl){ g._sline=sl; const e=g.querySelector('.sline .sltx'); if(e&&e.textContent!==(sl.text||'')) e.textContent=sl.text||'';
    const ch=g.querySelector('.sline .pchip.tap'); if(ch&&sl.chip&&ch.textContent!==(sl.chip.text||'')) ch.textContent=sl.chip.text||''; }
  const dm=blocks.find(b=>b.k==='dim'), card=g.querySelector('.dimcard');
  if(dm&&card){ g._dim=dm; if(!card._drag) dimPaint(card,dm.value,dm);
    const su=card.querySelector('.dsub'); if(su&&dm.sub!=null&&su.textContent!==dm.sub) su.textContent=dm.sub; }
}
// Nachkommastellen einer Zahl (0.5 -> 1, 5 -> 0)
function stellen(x){ const s=String(Math.abs(+x)), i=s.indexOf('.'); return i<0?0:s.length-i-1; }
// Auf die Stellen der Schrittweite runden: 0,5er-Schritte bleiben 0,5er-Schritte
// (frueher Math.round: 20 + 0,5 ergab 21, "-" tat nichts), Rechenreste wie
// 20.000000000000004 fallen weg (aus LoxPanel #81).
function nudgeSld(sld,delta,valEl){ if(!sld)return;
  const min=+sld.min||0, max=(sld.max!==''?+sld.max:100);
  let v=+((+sld.value||0)+delta).toFixed(stellen(delta)); v=Math.max(min,Math.min(max,v));
  if(v===(+sld.value)) return;
  sld.value=v; sldFill(sld); if(valEl){ const old=valEl.textContent; valEl.textContent=v; rollDigits(valEl,old); }
  if(sld._uuid&&sld._tmpl) sendCmdQ(sld._uuid,sld._tmpl.replace('{v}',v)); }

// Sollwert nach -/+: nur die geaenderten Ziffern rollen in Schrittrichtung (Kilometerzaehler).
// Eigenbau, nur transform/opacity; CSS greift wie an-val nur bei html.ianim und nicht motion=off.
// false = nicht anwendbar (keine Zahl), dann bleibt es beim einfachen an-val.
function rollDigits(el,old){
  const num=s=>parseFloat(String(s).replace(',','.').replace('\u2212','-').replace(/[^\d.+-]/g,''));
  const nu=el.textContent, a=num(old), b=num(nu); if(isNaN(a)||isNaN(b)||a===b) return false;
  const dir=b>a?'up':'dn', same=old.length===nu.length; let pos=0, hit=false;
  const walk=n=>{ [...n.childNodes].forEach(c=>{
    if(c.nodeType===1){ walk(c); return; } if(c.nodeType!==3) return;
    const s=c.nodeValue, f=document.createDocumentFragment(); let buf='';
    for(let k=0;k<s.length;k++,pos++){ const ch=s[k], oc=same?old[pos]:'';
      if(/\d/.test(ch)&&(!same||oc!==ch)){
        if(buf){ f.appendChild(document.createTextNode(buf)); buf=''; }
        const r=document.createElement('span'); r.className='rd '+dir; r.dataset.o=(oc&&/\d/.test(oc))?oc:''; r.setAttribute('aria-hidden','true');
        const i=document.createElement('span'); i.className='rz'; i.textContent=ch; r.appendChild(i);   // kein <i>: Fuellbalken-Regeln (.avbar i, .dimcard i) blendeten die Ziffer aus
        f.appendChild(r); hit=true; }
      else buf+=ch; }
    if(buf) f.appendChild(document.createTextNode(buf)); c.replaceWith(f); }); };
  walk(el);
  if(hit) el.setAttribute('aria-label',nu);   // gerollte Ziffern sind aria-hidden: Wert als Ganzes ansagen
  return hit;
}

let holdRelease=null;
// (kein Video-Stopp-Timer noetig: g.innerHTML wird bei jeder Navigation neu
// gesetzt, das entfernt ein laufendes MJPEG-<img> automatisch aus dem DOM und
// bricht damit dessen Stream ab.)
function stopVideo(){}
function setMore(route){ const s=document.querySelector('.screen'); if(!s)return; let mb=s.querySelector('.moreb');
  if(route){ if(!mb){ mb=document.createElement('div'); mb.className='moreb'; mb.textContent='⋮'; s.appendChild(mb);} mb.onclick=()=>nav(route); }
  else if(mb){ mb.remove(); } }
function endHold(){ if(holdRelease){ sendCmdQ(holdRelease.uuid,holdRelease.cmd); holdRelease=null; } }
window.addEventListener('pointerup', endHold);
window.addEventListener('pointercancel', endHold);
// Halten-Taste (Auf/Ab, Links/Rechts): Loslassen darf nie verloren gehen - auch beim
// Wechsel des Tabs/App oder wenn das Fenster den Fokus verliert, sofort "...Off" senden.
document.addEventListener('visibilitychange', ()=>{ if(document.hidden) endHold(); });
window.addEventListener('blur', endHold);

function bindCell(btn,c){ btn._cmd=c.cmd||null; btn._release=c.release||null; btn._hold=!!c.hold; btn._menu=c.menu||null; btn._swap=!!c.swap; btn._sagt=c.sagt||''; btn._route=c.route||null; }
// Alarmanlage: Nach "Scharf" steht an derselben Stelle "Unscharf" und umgekehrt. Tauscht die Reihe nach
// einem eigenen Befehl, nehmen Tasten mit swap 1 s lang nichts an - ein Doppeltipp hoebe ihn sonst auf.
let _swapBis=0;
function rowSig(blocks){ return blocks.filter(b=>b.k==='row').map(b=>b.cells.map(c=>c.cmd?c.cmd.cmd:'').join(',')).join('|'); }
// Strich-Icons der Aktionsreihe (power/minus/plus) als Linie zeichnen, die
// uebrigen Knopf-Icons (play/pause ...) wie bisher gefuellt.
const STROKE_ICONS={kreise:1,power:1,minus:1,plus:1,chart:1,shield:1,link:1,bolt:1,list:1,check:1,fail:1};   // als Linie zeichnen (nicht gefuellt)
ICONS.check=ICONS.check||'<path d="M5 12.5l4.5 4.5L19 7"/>'; ICONS.fail=ICONS.fail||'<path d="M6 6l12 12M18 6L6 18"/>';   // Taster-Historie
ICONS.shuffle=ICONS.shuffle||'<path d="M16 3h5v5"/><path d="M4 20 21 3"/><path d="M21 16v5h-5"/><path d="m15 15 6 6"/><path d="M4 4l5 5"/>';
ICONS.repeat=ICONS.repeat||'<path d="m17 2 4 4-4 4"/><path d="M3 11v-1a4 4 0 0 1 4-4h14"/><path d="m7 22-4-4 4-4"/><path d="M21 13v1a4 4 0 0 1-4 4H3"/>';
ICONS.repeat1=ICONS.repeat1||'<path d="m17 2 4 4-4 4"/><path d="M3 11v-1a4 4 0 0 1 4-4h14"/><path d="m7 22-4-4 4-4"/><path d="M21 13v1a4 4 0 0 1-4 4H3"/><path d="M10.5 10.5 12 9.5v5.5" stroke-width="2.4"/>';   // Titel wiederholen: deutliche "1" in der Mitte
ICONS.left=ICONS.left||'<path d="m15 6-6 6 6 6"/>'; ICONS.right=ICONS.right||'<path d="m9 6 6 6-6 6"/>';
STROKE_ICONS.left=STROKE_ICONS.right=STROKE_ICONS.up=STROKE_ICONS.down=1;
ICONS.volup=ICONS.volup||'<path d="M4 9v6h4l5 4V5L8 9z"/><path d="M17 12h5M19.5 9.5v5"/>';   // Lautstaerke alle lauter
ICONS.voldn=ICONS.voldn||'<path d="M4 9v6h4l5 4V5L8 9z"/><path d="M17 12h5"/>';
STROKE_ICONS.shuffle=STROKE_ICONS.repeat=STROKE_ICONS.repeat1=STROKE_ICONS.volup=STROKE_ICONS.voldn=1;
ICONS.bolt=ICONS.bolt||'<path d="M13 3L5 14h6l-1 7 8-11h-6l1-7z"/>';   // Erzwingen (Rueckfall ohne Miniserver)
// Loxone-Symbole statt eigener: der Miniserver liefert seine IconsFilled-SVGs
// (Linien-Icons wie unsere). Sie werden zur Laufzeit geholt - nicht mitgeliefert -,
// streng bereinigt (nur Formen, keine Skripte/Links), eingefaerbt und im Browser
// zwischengespeichert. Ohne Miniserver bleibt das eigene Symbol stehen.
const LOX_ICONS={bulb:'lightbulb-2',kreise:'ceiling-lights',central:'central',blind:'blinds-half-closed',window:'window-1',music:'music-note',
  alarm:'alarm-1',gate:'gate-closed-1',thermo:'thermometer',fan:'fan-1',cam:'cc-camera',shield:'shield-2',drop:'water-drop',
  mailbox:'mailbox-1',person:'person-1',people:'presence',home:'home-3',door:'door-open',lock:'lock-close-1',bell:'bell',
  trash:'bin-1',plug:'electricity-outlet-1',sun:'sun',moon:'night-mode',car:'car',leaf:'plant',bed:'bed-double',
  battery:'battery-high',flame:'flame',mood:'party-mode',info:'information-circle',switch:'button-switch-on-off',
  play:'control-play',pause:'control-pause',stop:'control-stop',prev:'control-previous',next:'control-next',
  chart:'graph-line-3',bolt:'flash-1'};   // 'list' bleibt eigenes Symbol: playlist-3 ist eine Musikliste
const LOXSVG_TAGS={path:1,circle:1,rect:1,line:1,polyline:1,polygon:1,ellipse:1,g:1};
const LOXSVG_ATTR={d:1,cx:1,cy:1,r:1,rx:1,ry:1,x:1,y:1,x1:1,y1:1,x2:1,y2:1,width:1,height:1,points:1,transform:1,
  'fill-rule':1,'clip-rule':1,'stroke-width':1,'stroke-linecap':1,'stroke-linejoin':1,'stroke-miterlimit':1,opacity:1};
function loxSvgClean(txt){
  const doc=new DOMParser().parseFromString(txt,'image/svg+xml'), root=doc.documentElement;
  if(!root||root.nodeName!=='svg') return null;
  // fill/stroke erben wie in SVG (Wurzel: fill schwarz, stroke keiner), dann einfaerben
  const walk=(el,pf,ps)=>{ let out=''; for(const c of el.children){ const t=c.nodeName; if(!LOXSVG_TAGS[t]) continue;
      let a=''; for(const at of c.attributes){ if(LOXSVG_ATTR[at.name]&&!/[<>"]|url\(/i.test(at.value)) a+=' '+at.name+'="'+at.value+'"'; }
      const f=c.getAttribute('fill')||pf, st=c.getAttribute('stroke')||ps;
      a+=' fill="'+(f!=='none'?'currentColor':'none')+'" stroke="'+(st!=='none'?'currentColor':'none')+'"';
      out+='<'+t+a+'>'+walk(c,f,st)+'</'+t+'>'; } return out; };
  const inner=walk(root,root.getAttribute('fill')||'black',root.getAttribute('stroke')||'none'); return inner.length>20&&inner.length<20000?inner:null;
}
let loxIcoN=0;
async function loadLoxIcons(){
  let changed=false;
  await Promise.all(Object.entries(LOX_ICONS).map(async([k,n])=>{
    const key='loxi2:'+n; let inner=null;   // loxi2: alte Eintraege (auch falsche) verwerfen
    try{ inner=localStorage.getItem(key); }catch(e){}
    if(!inner){ try{ const r=await fetch('/icon?p=IconsFilled/'+n+'.svg'); if(r.ok){ inner=loxSvgClean(await r.text());
        if(inner){ try{ localStorage.setItem(key,inner); }catch(e){} } } }catch(e){} }
    if(inner){ ICONS[k]=inner; STROKE_ICONS[k]=1; changed=true; }
  }));
  if(changed){ loxIcoN++;   // Live-Widgets zeichnen sonst bei gleichen Daten nicht neu
    if(typeof render==='function'){ try{ render(); }catch(e){} }
    if(typeof renderSaverGrid==='function'){ try{ renderSaverGrid(); }catch(e){} } }
}
setTimeout(loadLoxIcons,0);
function cellIco(n){ return STROKE_ICONS[n]?svg(ICONS[n]):svgF(ICONS[n]||ICONS.info); }
// Aktionsreihe: Verlaufs-Knopf erkennen und Breiten-Klassen setzen
// (n = Zahl der uebrigen Knoepfe, hasc = Verlauf dabei), siehe CSS .brow.act.
function isChartCell(c){ return !!(c&&(((c.icon==='chart'||c.icon==='link')&&c.nav)||c.minor)); }   // Verlauf / Verknuepft / "Quellen ›": Nebenaktionen, kleiner   // Verlauf / "Quellen ›": Nebenaktionen, kleiner
function actCls(cells){ const n=cells.filter(c=>!isChartCell(c)).length, h=cells.some(isChartCell);
  return ' n'+Math.min(n,5)+(h?' hasc':''); }
// ---- Nebenaktionen im Kopf der Detailansicht: Verlauf, Verknuepft, Quellen (Knoepfe, die eine
// Unterseite oeffnen) stehen rechts oben auf Hoehe von Raum + Name, nicht in der Aktionsreihe.
// Von links nach rechts: Quellen, Verknuepft, Verlauf. Hoechstens 2 sichtbar; bei 3+ steht links
// von Verlauf ein "..."-Knopf mit Menue. normSide zieht sie auch aus aelteren Server-Bloecken
// (Zellen in der Aktionsreihe) in den Kopf; "Erzwingen" (ohne nav) wird eine normale Pille.
const SIDE_LBL={list:'Quellen',link:'Verknüpft',chart:'Verlauf'}, SIDE_ORD=['list','link','chart'];
function isSideCell(c){ return !!(c&&c.nav&&SIDE_LBL[c.icon]); }
function normSide(blocks){
  const dh=blocks.find(b=>b.k==='dhead'); if(!dh) return blocks;
  const acts=(dh.acts||[]).slice(); let ch=false;
  const out=[];
  for(const b of blocks){
    if(b.k!=='row'||!b.cells){ out.push(b); continue; }
    const keep=[]; let mod=false;
    for(const c of b.cells){
      if(isSideCell(c)){ acts.push({icon:c.icon,label:c.label||SIDE_LBL[c.icon],nav:c.nav}); mod=true; }
      else if(c.minor&&!c.nav){ keep.push(Object.assign({},c,{icon:undefined,minor:undefined})); mod=true; }   // alte Nebenaktion ohne Unterseite
      else keep.push(c); }
    if(!mod){ out.push(b); continue; }
    ch=true; if(keep.length) out.push(Object.assign({},b,{cells:keep})); }
  if(!ch&&!acts.length) return blocks;
  acts.sort((x,y)=>SIDE_ORD.indexOf(x.icon)-SIDE_ORD.indexOf(y.icon));
  const i=out.indexOf(dh); out[i]=Object.assign({},dh,{acts});
  return out; }
// sichtbare Knoepfe (links nach rechts) und Menue-Eintraege (bei 3+: Verlauf bleibt, Rest im Menue)
function sideSplit(acts){ acts=acts||[];
  if(acts.length<=2) return {vis:acts,menu:null};
  return {vis:[{icon:'more',label:'Mehr',menu:true},acts[acts.length-1]], menu:acts.slice(0,-1).reverse()}; }
function dheadHtml(b){
  const sp=sideSplit(b.acts), n=sp.vis.length;
  const tx=(b.room?'<div class="droom">'+esc(b.room)+'</div>':'')+'<div class="dname">'+esc(b.name||'')+'</div>';
  if(!n) return '<div class="dhead">'+tx+'</div>';
  return '<div class="dhead hasa" style="--dn:'+n+'"><i class="dsp"></i><div class="dtx">'+tx+'</div><div class="dacts">'+
    sp.vis.map((a,i)=>'<div class="dact" role="button" data-da="'+i+'" title="'+esc(a.label)+'" aria-label="'+esc(a.label)+'">'+svg(ICONS[a.icon]||ICONS.info)+'</div>').join('')+'</div></div>'; }
function bindDhead(g,blocks){
  const b=blocks.find(x=>x.k==='dhead'); if(!b||!b.acts||!b.acts.length) return;
  const sp=sideSplit(b.acts);
  g.querySelectorAll('.dhead .dact').forEach(n=>{ const a=sp.vis[+n.dataset.da]; if(!a) return;
    n.addEventListener('pointerdown',ev=>{ ev.preventDefault(); ev.stopPropagation();
      if(a.menu){ openMenu(n,sp.menu,true); return; }
      _crumbNext={lvl:stack.length, html:svg(ICONS[a.icon]||ICONS.info)}; nav(a.nav); }); }); }
// ---- Raumregelung: Zustands-Pillen, Sollwert-Zeile, Tagesplan (Bloecke chips/setp/tline) ----
function bigTone(t){ return t==='good'?' good':(t==='crit'?' crit':(t==='heat'?' heat':(t==='cool'?' cool':''))); }
function chipsHtml(b){ return '<div class="pchips">'+(b.items||[]).map((c,i)=>
  (c.menu?'<span class="pchiphit">':'')+'<span class="pchip'+(c.tone?' '+esc(c.tone):'')+(c.menu?' tap':'')+(c.ph?' phonly':'')+'" data-ch="'+i+'">'+esc(c.text||'')+'</span>'+(c.menu?'</span>':'')).join('')+'</div>'; }
// Ist-/Stellwert gross. -/+ daneben nur noch fuer Stellwerte (Luefter, Auf/Ab analog), nie fuer
// Messwerte (Raumregelung: Sollwert-Karte). glow = heizt/kuehlt gerade wirklich (Server entscheidet):
// statischer Schein am Wert; nur bei Animationsstufe "Viel" atmet eine eigene Ebene sehr langsam (opacity).
function istCls(b){ return 'istrow'+(b.glow==='heat'||b.glow==='cool'?' gl gl-'+b.glow:''); }
function istHtml(b){ const bt=(k,i)=>b[k]?'<div class="sbar" data-sp="'+k+'" role="button" aria-label="'+(k==='minus'?'−':'+')+'">'+svg(ICONS[i])+'</div>':'<i class="sbsp"></i>';
  const mid='<div class="sbar pos"><b class="pbig'+bigTone(b.tone)+'">'+fmtBig(b.text)+'</b></div>';
  if(!b.minus&&!b.plus) return '<div class="'+istCls(b)+'">'+mid+'</div>';
  if(b.lr) return '<div class="'+istCls(b)+'">'+bt('minus','left')+mid+bt('plus','right')+'</div>';   // Links/Rechts analog
  return '<div class="'+istCls(b)+'">'+bt('minus','minus')+mid+bt('plus','plus')+'</div>'; }
// Heizung: eine ruhige Textzeile + (nur) der tippbare Betriebsart-Chip
function slineHtml(b){ return '<div class="sline"><span class="sltx">'+esc(b.text||'')+'</span>'+
  (b.chip?'<span class="pchiphit"><span class="pchip tap">'+esc(b.chip.text||'')+'</span></span>':'')+'</div>'; }
// Sollwert-Gruppe (Regel: -/+ direkt am Wert, - links, + rechts, 44 px). Als Karte (card) der
// Raumregelung mit Tageszeitleiste (tl), Zustand (st: "Eco bis 17:30") und Fusszeile (sub).
// Bis zu zwei Werte nebeneinander (MIN | MAX); ohne -/+ steht der Wert allein (Anzeige).
function spItem(it,i){ const bt=k=>it[k]?'<div class="sbar sb" data-si="'+i+'" data-sp="'+k+'" role="button" aria-label="'+esc((it.label||'Soll')+' '+(k==='minus'?'−':'+'))+'">'+cellIco(k)+'</div>':'';
  return '<div class="spg'+(it.minus||it.plus?'':' ro')+'">'+bt('minus')+'<div class="spv"><b>'+fmtBig(it.text||'')+'</b>'+(it.label?'<span>'+esc(it.label)+'</span>':'')+'</div>'+bt('plus')+'</div>'; }
function setpHtml(b){
  const items=b.items||(b.text!=null?[{text:b.text,label:b.label,minus:b.minus,plus:b.plus}]:[]);
  const row=items.length?'<div class="psrow n'+items.length+'">'+items.map(spItem).join('')+'</div>':'';
  if(!b.card) return '<div class="psetp">'+row+'</div>';
  const st=b.st&&b.st.text?'<div class="psst"><i class="d '+esc(b.st.dot||'other')+'"></i><span>'+esc(b.st.text)+'</span></div>':'';
  return '<div class="psetp card">'+row+(b.tl?tlineHtml(b.tl,true):'')+st+(b.sub?'<div class="pssub">'+esc(b.sub)+'</div>':'')+'</div>'; }
function hhmm(m){ m=Math.min(1440,Math.max(0,Math.round(m))); return String(Math.floor(m/60)).padStart(2,'0')+':'+String(m%60).padStart(2,'0'); }
// Achse an den Schaltzeiten (wie die App: 00 04:30 08 17:30 21 24); zu dicht Liegendes entfaellt
function tlAxis(b){ const ts=[0,1440]; (b.segs||[]).forEach(s=>{ ts.push(s.a,s.b); });
  const u=[...new Set(ts.map(t=>Math.max(0,Math.min(1440,Math.round(t)))))].sort((x,y)=>x-y), out=[];
  for(const t of u){ if(t!==1440&&out.length&&t-out[out.length-1]<120) continue;
    if(t===1440&&out.length&&1440-out[out.length-1]<120) out.pop(); out.push(t); }
  return out.map(t=>{ const l=t%60?hhmm(t):String(t/60).padStart(2,'0'); return '<span style="left:'+(t/14.4)+'%">'+l+'</span>'; }).join(''); }
// Beschriftungen duerfen sich nicht beruehren (schmale Karte, 480 breit): Achsen-Zeiten, die an die
// vorige stossen, ausblenden (Enden bleiben); Modus-Text neben der Uhrzeit auf den freien Platz kuerzen.
function tlFit(e,tn,md){ const R=x=>x.getBoundingClientRect(), box=R(e); if(!box.width) return;
  const sp=[...e.querySelectorAll('.tlax span')]; sp.forEach(s=>{ s.style.visibility=''; });
  let last=null; sp.forEach((s,i)=>{ const r=R(s); if(last&&r.left<last.right+6){ if(i===sp.length-1&&sp[i-1]){ sp[i-1].style.visibility='hidden'; } else { s.style.visibility='hidden'; return; } } last=r; });
  if(!md||!tn||getComputedStyle(md).position!=='absolute') return; md.style.maxWidth=''; md.style.display='';
  const t=R(tn), free=md.classList.contains('ml')?t.left-box.left-10:box.right-t.right-10;
  if(free<48) md.style.display='none'; else md.style.maxWidth=Math.floor(free)+'px'; }
function tlineHtml(b,inCard){
  const segs=(b.segs||[]).map(s=>'<i class="'+esc(s.k)+'" style="left:'+(s.a/14.4)+'%;width:'+((s.b-s.a)/14.4)+'%"></i>').join('');
  return '<div class="ptl'+(inCard?' incard':'')+'">'+(inCard?'<div class="tlnow"><span></span></div>':'')+'<div class="tlbar'+(b.dk==='comfort'?' dflt':'')+'">'+segs+'<u class="now"></u></div>'+
    '<div class="tlax">'+(inCard?tlAxis(b):'<span style="left:0">0</span><span style="left:25%">6</span><span style="left:50%">12</span><span style="left:75%">18</span><span style="left:100%">24</span>')+'</div>'+
    (inCard&&b.mode?'<div class="tlmode">'+esc(b.mode)+'</div>':'')+
    (inCard?'':'<div class="tltx"></div>')+'</div>'; }
// Jetzt-Marke (+ in der Karte "So. 15:15" darueber; sonst Text Komfort bis / ab ...)
const TL_WD=['So','Mo','Di','Mi','Do','Fr','Sa'];
function paintTline(e,b){ if(!e||!b) return; const d=new Date(), m=d.getHours()*60+d.getMinutes();
  const nw=e.querySelector('.now'); if(nw) nw.style.left=(m/14.4)+'%';
  const tn=e.querySelector('.tlnow span'); if(tn){ tn.textContent=dsT(TL_WD[d.getDay()])+'. '+hhmm(m); tn.style.left=Math.min(88,Math.max(12,m/14.4))+'%'; }
  const md=e.querySelector('.tlmode'); if(md) md.classList.toggle('ml',m>720);   // niedrige Panels: Modus gegenueber der Uhrzeit
  tlFit(e,tn,md);
  const tx=e.querySelector('.tltx'); if(!tx) return;
  const cs=(b.segs||[]).filter(s=>s.k==='comfort'), nm=(cs[0]&&cs[0].name)||'Komfort';
  const in_=cs.find(s=>s.a<=m&&m<s.b), nx=cs.filter(s=>s.a>m).sort((x,y)=>x.a-y.a)[0];
  tx.textContent=in_?nm+' bis '+hhmm(in_.b):(nx?nm+' ab '+hhmm(nx.a):(cs.length?'Heute kein '+nm+' mehr':'')); }
function bindRegler(g,blocks){
  const cb=blocks.find(b=>b.k==='chips'), ce=g.querySelector('.pchips');
  if(cb&&ce) ce.querySelectorAll('.pchip.tap').forEach(n=>{ const c=cb.items[+n.dataset.ch]; if(!c)return;
    (n.parentNode||n).addEventListener('pointerdown',ev=>{ ev.preventDefault(); openMenu(n,c.menu); }); });
  const ib=blocks.find(b=>b.k==='ist'); g._ist=ib||null;
  if(ib) g.querySelectorAll('.istrow .sbar[data-sp]').forEach(n=>n.addEventListener('pointerdown',ev=>{ ev.preventDefault();
    const c=(g._ist||{})[n.dataset.sp]; if(c){ g._istT=Date.now(); sendCmd(c.uuid,c.cmd,view&&view.secured); } }));
  const sl=blocks.find(b=>b.k==='sline'); g._sline=sl||null;
  const sc_=g.querySelector('.sline .pchip.tap');
  if(sl&&sc_) (sc_.parentNode||sc_).addEventListener('pointerdown',ev=>{ ev.preventDefault(); const c=(g._sline||{}).chip; if(c&&c.menu) openMenu(sc_,c.menu); });
  const sb=blocks.find(b=>b.k==='setp'); g._setp=sb||null;
  // Mit b/st/cmd.tmpl zaehlt das Panel lokal weiter: zweimal + vor dem Live-Update = zwei Schritte (sonst ginge einer verloren)
  if(sb) g.querySelectorAll('.psetp .sb[data-sp]').forEach(n=>n.addEventListener('pointerdown',ev=>{ ev.preventDefault();
    const S=g._setp||{}, i=+(n.dataset.si||0), it=(S.items||[S])[i], c=it&&it[n.dataset.sp]; if(!c) return;
    if(it.cmd&&it.cmd.tmpl&&it.b!=null&&+it.st>0){ const acc=g._spAcc||(g._spAcc={}), key=g._spId+'|'+i, a=acc[key], st=+it.st, d=n.dataset.sp==='plus'?st:-st;
      // gezaehlter Wert ueberlebt den Neuaufbau durch die Antwort auf den ersten Tipp (2 s), danach gilt wieder der Server-Wert b
      const base=(a&&Date.now()-a.t<2000)?a.v:+it.b;
      let v=+(base+d).toFixed(stellen(st)); if(it.mn!=null) v=Math.max(+it.mn,v); if(it.mx!=null) v=Math.min(+it.mx,v);
      acc[key]={v,t:Date.now()}; _pressEl=n; sendCmd(it.cmd.uuid,it.cmd.tmpl.replace('{v}',String(v)),view&&view.secured); return; }
    sendCmd(c.uuid,c.cmd,view&&view.secured); }));
  // Einmal-Rueckmeldung: geaenderter Sollwert tickt kurz (an-val, nur mit animierten Symbolen)
  const prev=g._spPrev||{}; g._spPrev={};
  g.querySelectorAll('.psetp .spv b,.psetp .pssub').forEach((e,i)=>{ const t=e.textContent; g._spPrev[i]=t; if(prev[i]!=null&&prev[i]!==t&&g._spId===(view&&view.route&&view.route.id)){ if(!(e.tagName==='B'&&rollDigits(e,prev[i]))) e.classList.add('an-val'); } });
  g._spId=view&&view.route&&view.route.id;
  // Atmen nur beim Oeffnen bzw. Arbeitsbeginn, nicht bei jedem Neuaufbau (z. B. nach -/+)
  const gr=g.querySelector('.istrow.gl'), gk=gr?_navN+'|'+g._spId+'|'+(gr.classList.contains('gl-cool')?'cool':'heat'):'';
  if(gr&&g._glKey===gk) gr.classList.add('glq'); g._glKey=gk;
  const tb=sb&&sb.tl?sb.tl:blocks.find(b=>b.k==='tline'), te=g.querySelector('.ptl'); if(te){ te._b=tb; paintTline(te,tb); } }
setInterval(()=>{ const te=document.querySelector('.ptl'); if(te&&te._b) paintTline(te,te._b); },60000);
// Name einer Symboltaste fuer Vorlesehilfen (Handy, iPad)
const CELL_NAME={prev:'Zurück',next:'Weiter',play:'Abspielen',pause:'Pause',power:'Aus',plus:'Mehr',minus:'Weniger',stop:'Stopp'};
function cellName(c){ return c.icon?(c.label||dsT(CELL_NAME[c.icon]||'')):''; }
function cellHtml(c,i){
  const minor=isChartCell(c);
  const inner=minor?cellIco(c.icon||'info'):(c.icon?cellIco(c.icon):esc(c.label));
  const tip=minor&&c.label?' title="'+esc(c.label)+'" aria-label="'+esc(c.label)+'"':'';
  const cls='btn'+(c.icon?' icon':'')+(c.big?' big':'')+(c.mini?' mini':'')+(isChartCell(c)?' cht':'')+(c.menu?' toggler':'')+(c.on?' on':'')+(c.aus?' aus':'')+((c.nav||c.route)&&!c.cmd?' nav':'');
  const nm=cellName(c), al=!minor&&nm?' aria-label="'+esc(nm)+'"':'';
  return '<div class="'+cls+'" data-c="'+i+'"'+tip+al+(c.mini&&c.on!=null?' aria-pressed="'+!!c.on+'"':'')+' role="button">'+inner+'</div>';
}
// anim: Tipp daneben -> kurz ausblenden (wie das Oeffnen, nicht bei "Keine"); Auswahl/Navigation: sofort weg
function closeMenu(anim){ const m=document.querySelector('.menuov:not(.closing)'); if(!m) return;
  const b=m.firstElementChild;
  if(!anim||motionLvl()==='off'||!b||!b.animate){ m.remove(); return; }
  m.classList.add('closing'); b.animate([{opacity:1},{opacity:0}],{duration:120,easing:'linear',fill:'forwards'}).onfinish=()=>m.remove();
  setTimeout(()=>m.remove(),400); }
// Auswahl-Popup ueber einem Button (Klima Modus/Fan): oeffnet nach oben, Tipp
// daneben schliesst. Auswahl sendet den Befehl und schliesst.
// below: Menue unter dem Knopf, rechtsbuendig (Nebenaktionen im Kopf); Eintraege mit
// Symbol (icon) und/oder Unterseite (nav).
function openMenu(btn, items, below){
  const s=document.querySelector('.screen'); if(!s)return;
  closeMenu();
  const ov=document.createElement('div'); ov.className='menuov';
  const box=document.createElement('div'); box.className='menubox';
  box.innerHTML=items.map((it,i)=>'<div class="menuitem'+(it.on?' on':'')+'" data-m="'+i+'">'+(it.icon?svg(ICONS[it.icon]||ICONS.info):'')+'<span>'+esc(it.label)+'</span></div>').join('');
  ov.appendChild(box); s.appendChild(ov);
  const br=btn.getBoundingClientRect(), sr=s.getBoundingClientRect();
  let left=below?br.right-sr.left-box.offsetWidth:br.left-sr.left;
  left=Math.max(8, Math.min(left, sr.width-box.offsetWidth-8));
  box.style.left=left+'px';
  // ueber dem Knopf (below: darunter), aber immer ganz im Bild; reicht die Hoehe nicht, scrollt die Liste
  const top=below?br.bottom-sr.top+6:br.top-sr.top-6-box.offsetHeight;
  box.style.top=Math.max(8, Math.min(top, sr.height-box.offsetHeight-8))+'px';
  box.addEventListener('pointerdown',ev=>ev.stopPropagation());
  box.querySelectorAll('.menuitem').forEach(n=>{
    // Beim Loslassen, damit ein Wisch die Liste scrollt; nur, wenn der Finger auch hier aufgesetzt hat
    let hier=false; n.addEventListener('pointerdown',()=>{ hier=true; });
    n.addEventListener('click',ev=>{ ev.stopPropagation(); if(!hier) return;
      const it=items[+n.dataset.m]; closeMenu();
      if(it&&it.nav){ _crumbNext={lvl:stack.length, html:svg(ICONS[it.icon]||ICONS.info)}; nav(it.nav); return; }
      if(it&&it.cmd) sendCmd(it.cmd.uuid,it.cmd.cmd,view&&view.secured); });
  });
  ov.addEventListener('pointerdown',()=>closeMenu(true));
}
// ---- Bedienelemente der Bausteine: Liste (mlist), Regler (msld), Segmentwahl/Reiter (mseg),
// Statuszeile mit Schalter (mline). Regel: Schalter = schaltet, Pfeil = oeffnet, nur Text = Anzeige.
// Ereignisse haengen am Block-Container (Delegation), deshalb darf patchM den Inhalt
// einfach neu setzen. Regler senden erst beim Loslassen; ein senkrechter Wisch
// (Liste scrollen) bricht das Ziehen ab, ohne zu senden. Keine Timer, keine Animation.
const MK={mlist:1,msld:1,mseg:1,mline:1,mhero:1,minput:1};
// Farbton -> Name (statt Grad), Grenzen in Grad
const HUE_NAMES=[[15,'Rot'],[45,'Orange'],[70,'Gelb'],[160,'Grün'],[200,'Türkis'],[255,'Blau'],[290,'Violett'],[340,'Pink'],[361,'Rot']];
function hueName(h){ h=((+h%360)+360)%360; const n=HUE_NAMES.find(x=>h<x[0]); return dsT(n?n[1]:'Rot'); }
const M_CHEV='<path d="m9 6 6 6-6 6"/>';
function mTog(on,name){ return '<span class="mtog'+(on?' on':'')+'"'+(name===false?' aria-hidden="true"':' role="switch" aria-checked="'+(on?'true':'false')+'"'+(name?' aria-label="'+esc(name)+'"':''))+'></span>'; }   // name===false: der Rahmen ist schon der Schalter
function mRange(s){ const mn=+s.min||0, mx=(s.max!=null&&s.max!=='')?+s.max:100; return [mn,mx]; }
function mPct(s,v){ const [mn,mx]=mRange(s); return mx>mn?Math.max(0,Math.min(100,(v-mn)/(mx-mn)*100)):0; }
function mVal(s,v){ if(s.vtext!=null&&+v===+s.value) return s.vtext; if(s.hue) return hueName(v); const st=+s.step||1;
  return (st<1?Number(v).toFixed(stellen(st)).replace('.',','):String(Math.round(v)))+(s.unit!=null?s.unit:' %'); }
function mTrack(s,cls){ const p=mPct(s,s.value);
  return '<div class="mtrack'+(s.track?' '+esc(s.track):'')+(cls?' '+cls:'')+'"'+(s.bg?' style="background:'+esc(s.bg)+'"':'')+'>'+
    (s.track?'':'<i style="width:'+p+'%"></i>')+'<u style="left:'+p+'%'+(s.cur?';--cur:'+esc(s.cur):'')+'"></u></div>'; }
function mRowHtml(r,i){
  const right=(r.sld?mTrack(r.sld,'msl')+'<span class="mv b mvw">'+esc(mVal(r.sld,r.sld.value))+'</span>':'')+
    (r.val!=null&&r.val!==''?'<span class="mv'+(r.vc?' '+esc(r.vc):'')+'">'+esc(gross(r.val))+'</span>':'')+
    (r.vol?'<span class="mvol'+(r.vol.lock?' lock':'')+'"><span class="mbtn" data-mv="-1" role="button" aria-label="Leiser">'+svg(ICONS.minus)+'</span><b class="mvn">'+Math.round(r.vol.value)+'</b><span class="mbtn" data-mv="1" role="button" aria-label="Lauter">'+svg(ICONS.plus)+'</span></span>':'')+
    (r.swatch?'<span class="mswatch" style="background:'+esc(r.swatch)+'"></span>':'')+
    (r.pill?'<span class="mpill" data-mp="1">'+esc(r.pill.label)+(r.pill.menu?svg('<path d="m6 9 6 6 6-6"/>'):'')+'</span>':'')+
    (r.btn?'<span class="mbtn'+(r.btn.on?' on':'')+'" data-mb="0" role="button" aria-label="'+esc(r.btn.label||'')+'">'+(r.vol?cellIco(r.btn.icon):svg(ICONS[r.btn.icon]||ICONS.info))+'</span>':'')+
    (r.btns||[]).map((x,k)=>'<span class="mbtn'+(x.on?' on':'')+'" data-mb="'+(k+1)+'" role="button" aria-label="'+esc(x.label||'')+'">'+svg(ICONS[x.icon]||ICONS.info)+'</span>').join('')+

    (r.tog?mTog(r.tog.on,r.label):'')+
    (r.nav?'<span class="mchev">'+svg(M_CHEV)+'</span>':'');
  return '<div class="mrow '+zeilenArt(r)+(r.on?' on':'')+(r.icon?'':' noic')+(r.fluss?' mfl':'')+(r.nav?' nav':'')+(r.vol?' hvol':'')+(r.sld?' regler':'')+'" data-r="'+i+'">'+
    (r.icon?'<span class="mi">'+svg(ICONS[r.icon]||ICONS.info)+'</span>':'')+
    (r.fluss?eFluss(r.fluss):'')+'<span class="mt"><b>'+esc(r.label||'')+'</b>'+(r.sub?'<span>'+esc(r.sub)+'</span>':'')+'</span>'+
    '<span class="mr">'+right+'</span></div>'; }
function mInner(b){
  if(b.k==='mlist') return (b.head?'<div class="mhead"><span>'+esc(b.head[0]||'')+'</span><span>'+esc(b.head[1]||'')+'</span></div>':'')+(b.rows||[]).map(mRowHtml).join('');
  if(b.k==='minput') return (b.cur!=null?'<div class="minput-cur"><span>'+esc(b.capt||'')+'</span><b>'+esc(b.cur||'–')+'</b></div>':'')+
    (mInputOk()?'<form class="minput"><input class="mf" type="text" maxlength="'+(+b.max||120)+'" enterkeyhint="send" placeholder="'+esc(b.ph||'')+'" value=""><button type="submit" class="mpill send">'+esc(dsT('Senden'))+'</button></form>':'');
  if(b.k==='msld') return (b.items||[]).map((s,i)=>'<div class="mslid'+(s.label?'':' nol')+'" data-i="'+i+'">'+
    (s.label?'<span class="ml">'+esc(s.label)+'</span>':'')+mTrack(s)+'<span class="mvv">'+esc(mVal(s,s.value))+'</span></div>').join('');
  if(b.k==='mseg') return (b.items||[]).map((it,i)=>'<div class="'+(it.on?'on':'')+'" data-i="'+i+'" role="button">'+
    (it.icon?svg(ICONS[it.icon]||ICONS.info):esc(it.label||''))+'</div>').join('');
  if(b.k==='mhero') return (b.swatch!=null?'<span class="mswatch big"'+(b.swatch?' style="background:'+esc(b.swatch)+'"':'')+'></span>':'')+'<b class="pbig">'+fmtBig(b.text||'')+'</b>';
  if(b.k==='mline') return (b.dot?'<span class="mdot '+esc(b.dot)+'"></span>':'')+'<span class="t">'+esc(b.text||'')+'</span>'+
    (b.chip?'<span class="mchip" data-mc="1" role="switch" aria-checked="'+(b.chip.on?'true':'false')+'">'+esc(b.chip.label||'')+mTog(b.chip.on,false)+'</span>':'');
  return ''; }
// Freitext nur auf grossen Geraeten (Handy, Tablet, PC); kleine Wandpanels (480 px) nur Anzeige
function mInputOk(){ return isPhone() || Math.min(innerWidth, innerHeight) > 480; }
// Lautstaerke je Zeile: kurz nach dem eigenen Tipp gilt der eigene Wert (wie avSoll beim Balken)
function mVolHalt(box,b){ if(b.k!=='mlist'||!box._vl) return; const n=Date.now();
  (b.rows||[]).forEach(r=>{ const h=r.vol&&box._vl[r.id]; if(h&&n<h.bis&&!r.vol.lock){ h.echt=r.vol.value; r.vol.value=h.v; } }); }
function mVolEnde(box){ const v=box._vl; if(!v) return; box._vl=null; (box._b.rows||[]).forEach(r=>{ if(r.vol&&v[r.id]) r.vol.value=v[r.id].echt; }); box._h=null; patchMBox(box,box._b); }
function mVolTipp(box,it,row,k){ const vol=it.vol; if(vol.lock) return; const alt0=Math.round(vol.value), v=Math.max(vol.min,Math.min(vol.max,alt0+5*(+k.dataset.mv))); if(v===alt0) return;
  const n=row.querySelector('.mvn'), alt=n.textContent, vor=(box._vl||{})[it.id]; vol.value=v; n.textContent=v; rollDigits(n,alt); box._h=null;
  (box._vl=box._vl||{})[it.id]={v,bis:Date.now()+1500,echt:vor?vor.echt:alt0}; clearTimeout(box._vt); box._vt=setTimeout(()=>mVolEnde(box),1500);
  _pressEl=k; markSent(); sendCmdQ(vol.cmd.uuid,vol.cmd.tmpl.replace('{d}',v-alt0),view&&view.secured); }
function mCls(b){ return b.k==='minput'?'minputb':b.k==='mlist'?'mlist'+listenArt(b.rows):b.k==='msld'?'msldb':b.k==='mseg'?'mseg'+(b.tabs?' tabs':''):b.k==='mhero'?'mhero':'mline'; }
function mHtml(b){ return '<div class="'+mCls(b)+'" data-mk="'+b.k+'">'+mInner(b)+'</div>'; }
function mSend(c,n){ if(!c) return; _pressEl=n||null; sendCmd(c.uuid,c.cmd,view&&view.secured); }
// Regler ziehen: waagerecht ab 8 px, Tipp springt; Senden beim Loslassen (tmpl mit {v})
function mDrag(box,track,e,s,valEl){
  if(!s||!s.cmd) return;
  const [mn,mx]=mRange(s), st=+s.step||1, r=track.getBoundingClientRect(), x0=e.clientX, y0=e.clientY;
  let moved=false, v=+s.value;
  const at=x=>{ const p=Math.max(0,Math.min(1,(x-r.left)/(r.width||1))); return +(Math.round((mn+p*(mx-mn))/st)*st).toFixed(stellen(st)); };
  const paint=x=>{ const p=mPct(s,x), i=track.querySelector('i'), u=track.querySelector('u');
    if(i) i.style.width=p+'%'; if(u){ u.style.left=p+'%'; if(s.hue) u.style.setProperty('--cur','hsl('+x+',100%,50%)'); } if(valEl) valEl.textContent=mVal(s,x); };
  box._drag=true; try{ track.setPointerCapture(e.pointerId); }catch(_){}
  const mv=ev=>{ if(!moved){ if(Math.abs(ev.clientY-y0)>10&&Math.abs(ev.clientY-y0)>Math.abs(ev.clientX-x0)){ end(false); return; }
      if(Math.abs(ev.clientX-x0)<8) return; moved=true; } v=at(ev.clientX); paint(v); };
  const up=ev=>{ if(!moved) v=at(ev.clientX); end(true); };
  const end=send=>{ track.removeEventListener('pointermove',mv); track.removeEventListener('pointerup',up); track.removeEventListener('pointercancel',cc);
    box._drag=false;
    if(send&&v!==+s.value){ paint(v); box._h=null; s.value=v; sendCmdQ(s.cmd.uuid,s.cmd.tmpl.replace('{v}',v),view&&view.secured); }
    else paint(+s.value); };
  const cc=()=>end(false);
  track.addEventListener('pointermove',mv); track.addEventListener('pointerup',up); track.addEventListener('pointercancel',cc);
}
function bindM(g,blocks){
  const els=[...g.querySelectorAll('[data-mk]')], bs=blocks.filter(b=>MK[b.k]);
  bs.forEach((b,bi)=>{ const box=els[bi]; if(!box) return; box._b=b; box._h=mInner(b);
    const up=()=>{ box._down=0; }; box.addEventListener('pointerup',up); box.addEventListener('pointercancel',up);
    box.addEventListener('pointerdown',e=>{ box._down=Date.now(); const tr=e.target.closest('.mtrack'); if(!tr) return;
      const B=box._b; let s=null, ve=null;
      if(B.k==='msld'){ const row=tr.closest('[data-i]'); s=(B.items||[])[+row.dataset.i]; ve=row.querySelector('.mvv'); }
      else if(B.k==='mlist'){ const row=tr.closest('[data-r]'); const it=(B.rows||[])[+row.dataset.r]; s=it&&it.sld; ve=row.querySelector('.mvw'); }
      mDrag(box,tr,e,s,ve); });
    if(b.k==='minput') box.addEventListener('submit',e=>{ e.preventDefault(); const B=box._b, f=box.querySelector('.mf'); if(!f||!B.cmd) return;
      const t=f.value.trim(); if(!t) return;
      if(/[\/?#\\]/.test(t)){ showNotify(dsT('Zeichen / ? # \\ sind nicht möglich'),'warn',4); return; }
      // ".." darf in keinem Befehl stehen -> Auslassungszeichen; erstes Zeichen muss Buchstabe/Ziffer/% sein
      let enc=encCmd(t.replace(/\.{2,}/g,'…').replace(/^\./,'·')); if(/^[-().]/.test(enc)) enc='%'+enc.charCodeAt(0).toString(16).toUpperCase()+enc.slice(1);
      _pressEl=box.querySelector('.send'); sendCmd(B.cmd.uuid,enc,view&&view.secured); f.value=''; f.blur(); });
    box.addEventListener('click',e=>{ if(justLeftSaver&&justLeftSaver()) return; const B=box._b;
      if(B.k==='mline'){ const ch=e.target.closest('[data-mc]'); if(ch&&B.chip&&B.chip.cmd){ const t=ch.querySelector('.mtog'); if(t) ch.setAttribute('aria-checked',String(t.classList.toggle('on'))); box._h=null; mSend(B.chip.cmd,ch); } return; }
      if(B.k==='mseg'){ const n=e.target.closest('[data-i]'); const it=n&&(B.items||[])[+n.dataset.i]; if(!it) return;
        if(it.route){ if(it.on) return; const top=stack[stack.length-1]; if(!top) return; stack[stack.length-1]=it.route; send({t:'nav',route:it.route}); return; }
        if(it.cmd){ box.querySelectorAll('[data-i]').forEach(x=>x.classList.toggle('on',x===n)); box._h=null; mSend(it.cmd,n); } return; }
      if(B.k==='mlist'){ const row=e.target.closest('[data-r]'); const it=row&&(B.rows||[])[+row.dataset.r]; if(!it) return;
        if(e.target.closest('.mtrack')) return;
        const vk=e.target.closest('[data-mv]'); if(vk&&it.vol){ mVolTipp(box,it,row,vk); return; } if(e.target.closest('.mvol')) return;
        // Schalter: auch knapp daneben (rechter Bereich ausser Pfeil) schaltet, oeffnet nie versehentlich
        const tgl=row.querySelector('.mtog');
        const tz=!(view&&view.gesperrt)&&(e.target.closest('.mtog')||(it.tog&&tgl&&!e.target.closest('.mchev,.mbtn,.mpill,.mtrack')&&e.clientX>=tgl.getBoundingClientRect().left-16&&e.clientX<=tgl.getBoundingClientRect().right+4));
        if(tz&&it.tog){ const tg=row.querySelector('.mtog'); if(it.tog.cmd){ if(tg) tg.setAttribute('aria-checked',String(tg.classList.toggle('on'))); box._h=null; mSend(it.tog.cmd,row); } return; }
        const mb=e.target.closest('[data-mb]'); if(mb){ const k=+mb.dataset.mb, x=k?(it.btns||[])[k-1]:it.btn; if(x&&x.cmd) mSend(x.cmd,mb); return; }
        const mp=e.target.closest('[data-mp]'); if(mp&&it.pill){ if(it.pill.menu){ openMenu(mp,it.pill.menu); return; } mSend(it.pill.cmd,mp); return; }
        if(it.nav){ _crumbNext={lvl:stack.length, html:svg(ICONS[it.icon]||ICONS.info)}; nav(it.nav); } } });
  });
}
function patchM(g,blocks){
  const els=[...g.querySelectorAll('[data-mk]')];
  blocks.filter(b=>MK[b.k]).forEach((b,i)=>{ if(els[i]) patchMBox(els[i],b); });
}
function patchMBox(box,b){ mVolHalt(box,b); box._b=b; if(box._drag||(box._down&&Date.now()-box._down<1500)) return;
    if(b.k==='minput'&&box.contains(document.activeElement)){ const c=box.querySelector('.minput-cur b'); if(c) c.textContent=b.cur||'–'; return; }   // Eingabe nicht unter dem Tippen ersetzen   // Tipp laeuft: nicht unter dem Finger austauschen
    const h=mInner(b); if(h!==box._h){ const st=box.scrollTop; box.innerHTML=h; box._h=h; box.scrollTop=st; } }
// Struktur-Signatur der Bloecke: Art und Reihenfolge, dazu die Zaehlungen, die
// die Anzeige formen. Weicht sie vom zuletzt Gerenderten ab, muss komplett neu
// aufgebaut werden — in-place patchen wuerde neu dazugekommene Zeilen nie
// erzeugen (z.B. "Wasser nachfuellen" in der Sauna) und weggefallene stehen
// lassen.
function blockSig(blocks){
  return blocks.filter(b=>b.k!=='more').map(b=>
    b.k==='row' ? 'row'+b.cells.length+(b.hidden?'h':'')
    : b.k==='favs' ? 'favs'+(b.items?b.items.length:0)
    : b.k==='alarmlist' ? 'alarm'+JSON.stringify(b.entries||[])   // geaenderte Weckzeit -> neu zeichnen
    : b.k==='dhead' ? 'dhead'+(b.acts?b.acts.map(a=>a.icon).join(','):'')
    : b.k==='sline' ? 'sline'+(b.chip?1:0)
    : (b.k==='chips'||b.k==='setp'||b.k==='tline') ? b.k+JSON.stringify(b)   // Inhalt aendert sich -> neu zeichnen
    : b.k==='spotform' ? 'spot'+JSON.stringify([b.uuid,b.tmpl,b.cancel,b.fields.map(f=>[f.name,f.label,f.sub,f.min,f.step,f.name?null:f.value])])
    : b.k==='astat' ? 'astat'+(b.sub?1:0)
    : b.k==='audiomid' ? 'audiomid'+(b.grp?'g':'')
    : b.k==='scenes' ? 'scenes'+listenArt(b.items)+(b.items||[]).map(zeilenArt).join()
    : MK[b.k] ? b.k+(b.k==='mlist'?listenArt(b.rows):'')+((b.rows||b.items||[]).length)+(b.chip?'c':'')+(b.tabs?'t':'')
    : b.k).join('|');
}
// ---- Verlaufs-Diagramme (Block k:'chart'). Die Daten stammen aus den
// Statistik-Dateien des Miniservers und kommen fertig aufbereitet vom Server.
// Zeitstempel sind Wanduhr-Sekunden der Anlage, als UTC gefuehrt: mit getUTC*
// formatiert zeigt jedes Panel dieselbe Uhrzeit wie der Miniserver, egal in
// welcher Zeitzone der Browser laeuft. Farben per style, weil var() in
// SVG-Praesentationsattributen nicht ueberall greift.
// Erste Reihe in der Aktiv-Farbe des Themes (bunt: Petrol) - passt auf jede Kartenfarbe; weitere Reihen danach
const CH_COLORS=['var(--glow)','var(--accent)','var(--crit)','var(--muted)'];
function chNum(v,dec){ return (+v).toFixed(dec).replace('.',','); }
function chTime(t,span){ const d=new Date(t*1000), p=n=>String(n).padStart(2,'0');
  return span<=129600 ? p(d.getUTCHours())+':'+p(d.getUTCMinutes()) : p(d.getUTCDate())+'.'+p(d.getUTCMonth()+1)+'.'; }
function chDur(sec){ const h=Math.floor(sec/3600), m=Math.round(sec%3600/60);
  return h ? h+' h'+(m?' '+m+' min':'') : m+' min'; }
// Runde Zeitpunkte fuer die Zeitachse: der kleinste Abstand aus der Liste, der
// hoechstens 5 Beschriftungen ergibt (24 h -> alle 6 h, 7 Tage -> jeden 2. Tag,
// 30 Tage -> woechentlich). Die Sekunden sind Wanduhrzeit, t % Tag = 0 ist also
// Mitternacht; Wochen beginnen am Montag (der 1.1.1970 war ein Donnerstag).
function chTicks(t0,t1){
  const H=3600, D=86400;
  for(const st of [H,3*H,6*H,12*H,D,2*D,7*D]){
    const off=st===7*D?4*D:0, first=Math.ceil((t0-off)/st)*st+off;
    if(Math.floor((t1-first)/st)+1<=5){ const out=[]; for(let t=first;t<=t1;t+=st) out.push(t); return {ticks:out, day:st>=D}; }
  }
  return {ticks:[t0,t1], day:true};
}
let chSeq=0;
function paintChart(box,b){
  box.querySelectorAll('[data-rng]').forEach(c=>c.classList.toggle('on',c.dataset.rng===b.range));
  const body=box.querySelector('.chbody'); if(!body) return;
  if(b.state!=='ok'){
    box._ck=null;
    body.innerHTML='<div class="chmsg">'+(b.state==='loading'?'Verlauf wird geladen …'
      :b.state==='error'?'Verlauf nicht abrufbar':'Keine Aufzeichnung in diesem Zeitraum')+'</div>';
    return; }
  // Weniger als 3 Messwerte (alle Reihen zusammen): Hinweis statt leerem Raster
  if((b.series||[]).reduce((a,se)=>a+((se.pts||[]).length),0)<3){
    box._ck=null;
    body.innerHTML='<div class="chmsg">Noch zu wenig Messwerte</div>';
    return; }
  // Zeichenflaeche in echter Pixelgroesse: Beschriftung bleibt scharf und unverzerrt,
  // und das Diagramm fuellt genau den Platz, den die Seite ihm laesst (kein Scrollen).
  if(!body.querySelector(':scope>.chsvg')) body.innerHTML='<div class="chsvg"></div><div class="chleg"></div>';
  const cv=body.querySelector(':scope>.chsvg');
  // fit: die Seite gibt die Hoehe vor (Detailseite mit Verlauf, Verlaufs-Pane); sonst 440:150
  const W=Math.max(200,Math.round(cv.clientWidth||440)), fit=!cv.dataset.fixed&&cv.clientHeight>40,
        H=fit?Math.round(cv.clientHeight):Math.round(W*150/440);
  if(!fit){ cv.dataset.fixed='1'; cv.style.height=H+'px'; }
  const ck=JSON.stringify(b)+'|'+W+'x'+H; if(box._ck===ck) return; box._ck=ck;   // gleiche Daten + Groesse: nicht neu bauen
  const pL=40,pR=12,pT=20,pB=24, t0=b.t0, t1=b.t1, span=Math.max(1,t1-t0);
  const unit=b.unit?(' '+b.unit):'', dec=Math.max(0,...b.series.map(s=>s.dec||0));
  const vals=b.series.flatMap(s=>s.pts.map(p=>p[1]));
  let lo=vals.length?Math.min(...vals):0, hi=vals.length?Math.max(...vals):1, mn, mx;
  if(b.kind==='digital'){ mn=-0.08; mx=1.08; }
  else if(b.kind==='counter'){ lo=0; if(hi<=0) hi=1; mn=0; mx=hi*1.08; }
  else { if(hi-lo<1e-9){ lo-=1; hi+=1; } const pd=(hi-lo)*0.1; mn=lo-pd; mx=hi+pd; }
  const X=t=>pL+(t-t0)*(W-pL-pR)/span, Y=v=>pT+(mx-v)*(H-pT-pB)/(mx-mn), f=n=>n.toFixed(1);
  const id='chg'+(++chSeq), c0=CH_COLORS[0];
  let s='<defs><linearGradient id="'+id+'" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style="stop-color:'+c0+';stop-opacity:.28"/>'+
        '<stop offset="1" style="stop-color:'+c0+';stop-opacity:0"/></linearGradient></defs>';
  let yt=b.kind==='digital'?[[0,'Aus'],[1,'Ein']]:[lo,(lo+hi)/2,hi].map(v=>[v,chNum(v,dec)]);
  // Flache Diagramme (einzeilige Widgets): Achsenbeschriftung ausduennen statt uebereinander
  const ph=H-pT-pB; if(ph<28) yt=[]; else if(ph<56 && yt.length>2) yt=[yt[0],yt[yt.length-1]];
  yt.forEach(([v,l])=>{ s+='<line class="chgrid" x1="'+pL+'" x2="'+(W-pR)+'" y1="'+f(Y(v))+'" y2="'+f(Y(v))+'"/>'+
    '<text class="chax" x="2" y="'+f(Y(v)+4)+'" text-anchor="start">'+esc(l)+'</text>'; });
  const tk=chTicks(t0,t1);
  const tstep=(W-pL-pR)/Math.max(1,tk.ticks.length)<46?2:1;   // schmal: jede zweite Zeitmarke
  tk.ticks.filter((t,i)=>i%tstep===0).forEach(t=>{ const x=X(t), a=x<pL+18?'start':(x>W-pR-18?'end':'middle');
    s+='<line class="chvgrid" x1="'+f(x)+'" x2="'+f(x)+'" y1="'+pT+'" y2="'+(H-pB)+'"/>'+
       '<text class="chax" x="'+f(x)+'" y="'+(H-6)+'" text-anchor="'+a+'">'+chTime(t,tk.day?Infinity:0)+'</text>'; });
  const leg=[];
  b.series.forEach((se,si)=>{
    const col=CH_COLORS[si%CH_COLORS.length], p=se.pts; if(!p.length) return;
    let info='';
    if(b.kind==='counter'){           // Verbrauch je Stunde/Tag als Balken, mehrere Reihen nebeneinander
      const nS=b.series.length;
      p.forEach(([t,v],i)=>{ const x0=X(t), x1=i+1<p.length?X(p[i+1][0]):W-pR, g=Math.min(3,(x1-x0)*0.15),
          bw=Math.max(1,(x1-x0-2*g)/nS), y=Y(v);
        s+='<rect x="'+f(x0+g+si*bw)+'" y="'+f(y)+'" width="'+f(bw)+'" height="'+f(Math.max(0,Y(0)-y))+
           '" rx="2" style="fill:'+col+'"/>'; });
      info='Summe <b>'+chNum(p.reduce((a,q)=>a+q[1],0),se.dec)+unit+'</b>';
    } else if(b.kind==='digital'){    // Stufen, dazu die Ein-Dauer im Zeitraum
      let d='M'+f(X(p[0][0]))+' '+f(Y(p[0][1])), on=0;
      p.forEach(([t,v],i)=>{ const tn=i+1<p.length?p[i+1][0]:t1;
        if(v>=0.5) on+=Math.max(0,tn-t);
        d+=' H'+f(X(tn))+(i+1<p.length?' V'+f(Y(p[i+1][1])):''); });
      s+='<path d="'+d+' V'+f(Y(0))+' H'+f(X(p[0][0]))+' Z" style="fill:'+col+';opacity:.22"/>'+
         '<path d="'+d+'" style="fill:none;stroke:'+col+';stroke-width:2;stroke-linejoin:round"/>';
      info='Ein <b>'+chDur(on)+'</b>';
    } else {                          // Linie, erste Reihe mit Verlaufsflaeche
      const line=p.map(([t,v])=>f(X(t))+','+f(Y(v))).join(' ');
      if(si===0) s+='<polygon points="'+f(X(p[0][0]))+','+f(Y(mn))+' '+line+' '+f(X(p[p.length-1][0]))+','+f(Y(mn))+'" fill="url(#'+id+')"/>';
      s+='<polyline points="'+line+'" style="fill:none;stroke:'+col+';stroke-width:2.6;stroke-linejoin:round;stroke-linecap:round"/>';
      const vs=p.map(q=>q[1]);
      if(si===0 && b.series.length===1 && p.length>=3){   // Hoechst- und Tiefstwert direkt am Verlauf (wie im Wetter-Diagramm)
        const iH=vs.indexOf(Math.max(...vs)), iL=vs.indexOf(Math.min(...vs));
        const lab=(i,up)=>{ const x=Math.min(W-pR-22,Math.max(pL+22,X(p[i][0]))), y=Y(p[i][1]);
          return '<text class="chlab" x="'+f(x)+'" y="'+f(up?Math.max(pT+10,y-8):Math.min(H-pB-4,y+16))+'">'+esc(chNum(p[i][1],se.dec))+'</text>'; };
        if(vs[iH]!==vs[iL]) s+=lab(iH,true)+lab(iL,false); }
      const q=p[p.length-1]; s+='<circle class="chpt" cx="'+f(X(q[0]))+'" cy="'+f(Y(q[1]))+'" r="3.8" style="stroke:'+col+'"/>';
      info='min <b>'+chNum(Math.min(...vs),se.dec)+'</b> · max <b>'+chNum(Math.max(...vs),se.dec)+unit+'</b>';
    }
    leg.push('<span><span class="chdot" style="background:'+col+'"></span>'+esc(se.name)+' · '+info+'</span>');
  });
  cv.innerHTML='<svg width="'+W+'" height="'+H+'" viewBox="0 0 '+W+' '+H+'">'+s+'</svg>';
  const lg=body.querySelector(':scope>.chleg'), lh=leg.join('');
  if(lg.innerHTML!==lh){ lg.innerHTML=lh;
    // Legende hat die Flaeche veraendert (erste Zeichnung): einmal in der neuen Groesse zeichnen
    if(fit && Math.abs(cv.clientHeight-H)>2 && !box._again){ box._again=1; box._ck=null; paintChart(box,b); box._again=0; } }
}
// Rahmen eines Diagramms (Detailseite und Verlaufs-Pane); die Zeitraum-Knoepfe
// traegt nur das erste Diagramm einer Seite (b.ranges).
function chartBoxHtml(b){
  return '<div class="chart" data-chart>'+(b.ranges?'<div class="chrng">'+
    b.ranges.map(r=>'<button type="button" class="chip" data-rng="'+esc(r[0])+'">'+esc(r[1])+'</button>').join('')+
    '</div>':'')+'<div class="chbody"></div></div>';
}
// Mini-Verlauf in einer Kachel (it.spark, je Kachel im Konfigurator gewaehlt). Drei
// Stile, gezeichnet in der echten Pixelgroesse der freien Kachelmitte (paintSpark),
// damit Beschriftungen scharf und unverzerrt bleiben:
//   trend    Verlauf: Linie mit Tiefst-/Hoechstwert und Jetzt-Punkt, Digitalwert
//            als Stufen, Zaehlerstand als Verbrauchsbalken
//   pattern  Tagesmuster: 7 Tage (Zeilen, heute unten) x 24 Stunden, Deckkraft = Wert
//   span     Tagesspanne: je Tag ein Balken Tiefst- bis Hoechstwert, Strich = Mittel
// Ein Farbton (Akzent) fuer alle Werte, Beschriftung in der Textfarbe (--muted).
function sparkSvg(sp,W,H){
  if(!sp || sp.state!=='ok' || W<24 || H<18) return '';
  const f=n=>n.toFixed(1), dec=sp.dec||0, acc='var(--accent)';
  const txt=(x,y,t,anc,extra)=>'<text class="mm" x="'+f(x)+'" y="'+f(y)+'" text-anchor="'+(anc||'middle')+'"'+(extra||'')+'>'+esc(t)+'</text>';
  let s='';
  if(sp.style==='pattern'){
    const c=sp.cells||[], vs=c.filter(v=>v!=null); if(!vs.length) return '';
    let mn=sp.kind==='line'?Math.min(...vs):0, mx=Math.max(...vs); if(mx-mn<1e-9) mx=mn+1;
    const lab=H>=58?11:0, gap=W<150?.75:1.5, cw=(W-23*gap)/24, ch=Math.max(2,(H-lab-6*gap)/7);
    c.forEach((v,i)=>{ const d=Math.floor(i/24), h=i%24, x=h*(cw+gap), y=d*(ch+gap);
      s+= v==null
        ? '<rect x="'+f(x+.5)+'" y="'+f(y+.5)+'" width="'+f(cw-1)+'" height="'+f(ch-1)+'" rx="1.5" style="fill:none;stroke:var(--line)"/>'
        : '<rect x="'+f(x)+'" y="'+f(y)+'" width="'+f(cw)+'" height="'+f(ch)+'" rx="1.5" style="fill:'+acc+';opacity:'+(0.08+0.92*(v-mn)/(mx-mn)).toFixed(3)+'"/>'; });
    if(lab){ const y=H-1; s+=txt(0,y,'0 h','start')+txt(12*(cw+gap)-gap/2,y,'12 h')+txt(W,y,'24 h','end'); }
  } else if(sp.style==='span'){
    const sp7=sp.spans||[], ok=sp7.filter(Boolean); if(!ok.length) return '';
    let mn=Math.min(...ok.map(r=>r[0])), mx=Math.max(...ok.map(r=>r[1])); if(mx-mn<1e-9){ mn-=1; mx+=1; }
    const n=sp7.length, col=W/n, lab=(H>=48 && col>=16)?11:0, bw=Math.min(16,col*0.58), top=2, bot=H-lab-2;
    const Y=v=>bot-(v-mn)*(bot-top)/(mx-mn);
    sp7.forEach((r,i)=>{ const x=i*col+(col-bw)/2, today=i===n-1;
      if(r){ const y1=Y(r[1]), y0=Y(r[0]);
        s+='<rect x="'+f(x)+'" y="'+f(y1)+'" width="'+f(bw)+'" height="'+f(Math.max(3,y0-y1))+'" rx="'+f(Math.min(4,bw/2))+'" style="fill:'+acc+';opacity:'+(today?1:.3)+'"/>';
        if(r[2]!=null) s+='<line x1="'+f(x+2)+'" x2="'+f(x+bw-2)+'" y1="'+f(Y(r[2]))+'" y2="'+f(Y(r[2]))+'" style="stroke:'+(today?'var(--tile)':'var(--ink)')+';stroke-width:1.5;opacity:.75"/>'; }
      if(lab) s+=txt(i*col+col/2,H-1,(sp.days||[])[i]||'','middle',today?' style="fill:var(--ink);font-weight:600"':''); });
  } else {
    const p=sp.pts||[]; if(!p.length) return '';
    const t0=sp.t0, t1=sp.t1, span=Math.max(1,t1-t0), ln=sp.kind==='line';
    const vs=p.map(q=>q[1]); let mn=Math.min(...vs), mx=Math.max(...vs);
    if(sp.lo) mn=Math.min(mn,sp.lo[1]); if(sp.hi) mx=Math.max(mx,sp.hi[1]);
    if(!ln) mn=Math.min(0,mn); if(mx-mn<1e-9) mx=mn+1;
    const labs=ln&&H>=48, pt=labs?13:6, pb=labs?13:6, pl=ln?4:0, pr=ln?6:0;
    const X=t=>pl+(t-t0)*(W-pl-pr)/span, Y=v=>H-pb-(v-mn)*(H-pt-pb)/(mx-mn);
    if(sp.kind==='counter'){
      p.forEach(([t,v],i)=>{ const x=X(t), w=Math.max(1,(i+1<p.length?X(p[i+1][0]):W)-x-1.5), y=Y(v);
        s+='<rect x="'+f(x)+'" y="'+f(y)+'" width="'+f(w)+'" height="'+f(Math.max(0,Y(0)-y))+'" rx="1.5" style="fill:'+acc+';opacity:.85"/>'; });
    } else if(sp.kind==='digital'){
      let d='M'+f(X(p[0][0]))+' '+f(Y(p[0][1]));
      p.forEach(([t,v],i)=>{ const tn=i+1<p.length?p[i+1][0]:t1; d+=' H'+f(X(tn))+(i+1<p.length?' V'+f(Y(p[i+1][1])):''); });
      s='<path d="'+d+' V'+f(Y(0))+' H'+f(X(p[0][0]))+' Z" style="fill:'+acc+';opacity:.22"/>'+
        '<path d="'+d+'" style="fill:none;stroke:'+acc+';stroke-width:2"/>';
    } else {
      const line=p.map(([t,v])=>f(X(t))+','+f(Y(v))).join(' ');
      s='<polygon points="'+f(X(p[0][0]))+','+f(H)+' '+line+' '+f(X(p[p.length-1][0]))+','+f(H)+'" style="fill:'+acc+';opacity:.12"/>'+
        '<polyline points="'+line+'" style="fill:none;stroke:var(--muted);stroke-width:1.6;stroke-linejoin:round;stroke-linecap:round"/>';
      const mark=(q,above)=>{ const x=X(q[0]), y=Y(q[1]), a=x<18?'start':(x>W-18?'end':'middle');
        return '<circle cx="'+f(x)+'" cy="'+f(y)+'" r="3" style="fill:var(--tile);stroke:var(--ink);stroke-width:1.4"/>'+
               (labs?txt(x,above?y-5.5:y+12,chNum(q[1],dec),a):''); };
      if(sp.hi) s+=mark(sp.hi,true);
      if(sp.lo && (!sp.hi || sp.lo[0]!==sp.hi[0])) s+=mark(sp.lo,false);
      const q=p[p.length-1];
      s+='<circle cx="'+f(X(q[0]))+'" cy="'+f(Y(q[1]))+'" r="4.5" style="fill:'+acc+';stroke:var(--tile);stroke-width:2"/>';
    }
  }
  return '<svg viewBox="0 0 '+f(W)+' '+f(H)+'" width="'+f(W)+'" height="'+f(H)+'" aria-hidden="true">'+s+'</svg>';
}
// Mini-Verlauf in seinen Platz zeichnen; nur neu, wenn sich Daten oder Groesse aendern.
const SPARK_MIN_H=36;   // px: niedrigere Mitte -> Verlauf in die Kopfzeile (enge Kachel)
function paintSpark(el,sp){
  if(!el) return;
  const tile=el.closest('.tile');
  placeSpark(el,sp,tile);
  // Angabe im Kopf abgeschnitten -> in die Raumzeile (nur ohne enge Kachel, dort steht sie ohnehin da).
  // Ohne Raumzeile kommt die Zeile dabei neu dazu oder faellt weg: dann hat
  // die Mitte eine andere Hoehe, Platz und Zeichnung also neu bestimmen.
  const bd=tile&&tile.querySelector('.tsbadge');
  if(bd){
    const vorher=tile.classList.contains('sparkbadge');
    tile.classList.remove('sparkbadge');
    if(!tile.classList.contains('sparktight') && bd.scrollWidth>bd.clientWidth+1) tile.classList.add('sparkbadge');
    if(vorher!==tile.classList.contains('sparkbadge')) placeSpark(el,sp,tile);
  }
}
// Verlauf in die Mitte oder (zu niedrige Mitte) in die Kopfzeile setzen und zeichnen.
function placeSpark(el,sp,tile){
  const head=tile&&tile.querySelector('.head');
  if(head){
    // Freie Mitte = Innenhoehe der Kachel minus alles ausser dem Verlauf (und seinem Rand)
    const cs=getComputedStyle(tile);
    let free=tile.clientHeight-parseFloat(cs.paddingTop)-parseFloat(cs.paddingBottom)-10;
    for(const ch of tile.children) if(ch!==el) free-=ch.offsetHeight;
    const tight=free<SPARK_MIN_H;
    if(tight!==tile.classList.contains('sparktight') || tight!==(el.parentNode===head)){
      tile.classList.toggle('sparktight',tight);
      if(tight) head.insertBefore(el,head.firstElementChild.nextSibling);
      else tile.insertBefore(el,head.nextSibling);
      el.innerHTML=''; el._key=null;
    }
  }
  const W=el.clientWidth, H=el.clientHeight, key=W+'x'+H+JSON.stringify(sp);
  if(el._key!==key){ el._key=key; el.innerHTML=sparkSvg(sp,W,H); }
}
function paintCharts(g,blocks){
  const els=[...g.querySelectorAll('[data-chart]')];
  blocks.filter(b=>b.k==='chart').forEach((b,i)=>{ if(els[i]) paintChart(els[i],b); });
}
function spotFormHtml(b){
  return '<form class="spotform" data-spot="'+esc(b.uuid)+'" aria-label="'+esc(dsT('Zyklus'))+'"><fieldset'+(view&&view.gesperrt?' disabled':'')+'>'+
    b.fields.map(f=>f.name ? '<label>'+esc(dsT(f.label))+' (h)<input type="number" name="'+esc(f.name)+'" min="'+f.min+'" step="'+f.step+'" value="'+f.value+'" required></label>' :
      '<p>'+esc(dsT(f.label))+': '+esc(Number(f.value).toLocaleString(LANG||'de'))+' h'+(f.sub?' · '+esc(dsT(f.sub)):'')+'</p>').join('')+
    '<div class="brow act '+(b.tmpl&&b.cancel?'n2':'n1')+'">'+
    (b.tmpl?'<button type="submit" class="btn">'+esc(dsT('Zyklus starten'))+'</button>':'')+
    (b.cancel?'<button type="button" class="btn" data-cancel>'+esc(dsT('Zyklus abbrechen'))+'</button>':'')+'</div></fieldset></form>';
}
function spotCancel(uuid){
  if(view&&view.gesperrt) return;
  const ask=document.createElement('dialog'), route=key(view.route), secured=view.secured;
  ask.className='spotask'; ask.setAttribute('aria-labelledby','spotask-title'); ask.setAttribute('closedby','any');
  ask.innerHTML='<form method="dialog" class="pinbox"><div class="pinhd"><h1 class="pinttl" id="spotask-title">'+esc(dsT('Zyklus wirklich abbrechen?'))+'</h1><button class="pinx" value="no" aria-label="'+esc(dsT('Schließen'))+'">✕</button></div><p>'+esc(dsT('Der geplante Zyklus wird beendet.'))+'</p><div class="brow act n2"><button class="btn" value="no" autofocus>'+esc(dsT('Weiterlaufen lassen'))+'</button><button class="btn" value="yes">'+esc(dsT('Zyklus abbrechen'))+'</button></div></form>';
  ask.addEventListener('close',()=>{
    const yes=ask.returnValue==='yes'; ask.returnValue=''; document.body.appendChild(nightLayer()); ask.remove();
    if(yes&&view&&key(view.route)===route&&!view.gesperrt) sendCmd(uuid,'cancel',secured);
  });
  if(!('closedBy' in HTMLDialogElement.prototype)){
    const outside=e=>{const r=ask.getBoundingClientRect();return e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom;};
    let down=false; ask.addEventListener('pointerdown',e=>{down=outside(e);});
    ask.addEventListener('pointerup',e=>{if(down&&outside(e))ask.close();});
  }
  document.querySelector('.screen').appendChild(ask); sheetFit(ask,false);
  sheetSwipe(ask.firstElementChild,()=>ask.close());
  // Nachtabdunklung bleibt auch ueber der nativen Dialog-Ebene.
  ask.appendChild(nightLayer()); ask.showModal();
}
function spotFormBind(g,blocks,draft){
  const b=blocks.find(b=>b.k==='spotform'), f=g.querySelector('.spotform'); if(!b||!f) return;
  if(draft&&draft.uuid===b.uuid) for(const n of f.elements) if(n.name&&draft.values[n.name]!=null) n.value=draft.values[n.name];
  f.addEventListener('submit',e=>{ e.preventDefault(); if(!b.tmpl||(view&&view.gesperrt)||!f.reportValidity()) return;
    let cmd=b.tmpl; for(const n of f.elements) if(n.name) cmd=cmd.replace('{'+n.name+'}',String(n.valueAsNumber));
    if(!cmd.includes('{')) sendCmd(b.uuid,cmd,view&&view.secured); });
  const cancel=f.querySelector('[data-cancel]'); if(cancel) cancel.addEventListener('click',()=>spotCancel(b.uuid));
}
function renderPanel(blocks){
  const oldSpot=el('grid').querySelector('.spotform');
  const spotDraft=oldSpot?{uuid:oldSpot.dataset.spot,values:Object.fromEntries(new FormData(oldSpot))}:null;
  stopVideo();
  if(_aeStop) _aeStop();
  closeMenu();
  setMore((blocks.find(b=>b.k==='more')||{}).route||null);
  el('conn').classList.remove('vis');
  el('grid').classList.add('panel'); el('grid').classList.remove('paged'); el('grid').style.gridTemplateRows='';
  el('grid').querySelectorAll('.svw-cam img').forEach(camStop);   // Kameras eines Raster-Tabs beenden
  el('grid').classList.remove('list','snapy','scheme','cells','ipfit');
  el('grid').classList.toggle('bigpage', blocks.some(b=>b.k==='big'));
  el('grid').classList.toggle('chartpage', blocks.some(b=>b.k==='chart'));
  // Gesperrter Baustein (jLocked): seine Bedienung ohne Wirkung (CSS oben)
  el('grid').classList.toggle('gesperrt', !!(view && view.gesperrt));
  const g=el('grid');
  g.classList.toggle('wide', g.clientWidth>700);   // breite Detailseite (2 Flaechen) -> Szenen im 4er-Raster
  // anchor:bottom -> Anzeige (big/status) oben zentriert, Bedienung unten
  // verankert; aufklappende Auswahl waechst dann nach oben ueber die festen Zeilen.
  const anchorBot = !!(view && view.anchor==='bottom');
  g.classList.toggle('anchorbot', anchorBot);
  const TOPK = {dhead:1,hero:1,cover:1,video:1,status:1,title:1,value:1,big:1,astat:1,eflow:1,scenes:1,shade:1,dim:1,
    state:1,log:1,kpis:1,audiomid:1,avol:1,alarmedit:1,web:1,chips:1,setp:1,tline:1,ist:1,sline:1,mlist:1,msld:1,mseg:1,mline:1,mhero:1,minput:1};
  const bh = b => {
    if(b.k==='spotform') return spotFormHtml(b);
    if(b.k==='eflow') return '<div class="epane-detail" data-eflow></div>';   // Radial; wird nach dem Einfuegen von paintEnergy gefuellt
    if(b.k==='hero'){ const hic = b.iconUrl
        ? '<span class="himg" style="--u:url(\''+esc(b.iconUrl)+'\')"></span>'
        : svg(ICONS[b.icon]||ICONS.info);
      return '<div class="hero"><div class="circle">'+hic+'</div></div>'; }
    if(b.k==='dhead') return dheadHtml(b);
    if(MK[b.k]) return mHtml(b);
    if(b.k==='cover') return '<div class="cover"><div class="coverph">'+svg(ICONS.music)+'</div><img id="coverimg" alt=""></div>';
    if(b.k==='video') return '<div class="video"><img alt="">'+(b.bell?'<span class="vbell">'+VBELL+'</span>':'')+'</div>';
    if(b.k==='state') return '<div class="dstate tone-'+esc(b.tone||'idle')+'"><span class="sico">'+svg(ICONS[b.icon]||ICONS.info)+'</span>'+
      '<b class="pbig">'+fmtBig(b.text)+'</b>'+(b.sub?'<span class="ssub">'+esc(b.sub)+'</span>':'')+'</div>';
    if(b.k==='log') return '<div class="dlog liste karte l-log">'+logHtml(b)+'</div>';
    if(b.k==='kpis') return '<div class="kpis">'+kpisHtml(b)+'</div>';
    if(b.k==='audiomid') return '<div class="amid"><div class="amsp"></div><div class="amt"><b>'+esc(b.title||'')+'</b><span>'+esc(b.sub||'')+'</span>'+(b.grp!=null?'<span class="agrp">'+svg(ICONS.link)+'<i>'+esc(b.grp)+'</i></span>':'')+'</div>'+
      (b.vol?avolHtml():'<div class="amsp"></div>')+'</div>';
    if(b.k==='avol') return avolHtml(' avolc');
    if(b.k==='alarmedit') return alarmEditHtml(b);
    if(b.k==='web') return '<div class="webframe"><iframe src="'+esc(b.url||'')+'" referrerpolicy="no-referrer"></iframe></div>';
    if(b.k==='chips') return chipsHtml(b);
    if(b.k==='ist') return istHtml(b);
    if(b.k==='sline') return slineHtml(b);
    if(b.k==='setp') return setpHtml(b);
    if(b.k==='tline') return tlineHtml(b);
    if(b.k==='status') return '<div class="status">'+esc(b.text||'')+'</div>';
    if(b.k==='title') return '<div class="ptitle">'+esc(b.text||'')+'<div class="psub">'+esc(b.sub||'')+'</div></div>';
    if(b.k==='value') return '<div class="pbar">'+esc(b.text||'')+'</div>';
    if(b.k==='big') return '<div class="'+bigCls(b)+'">'+bigInner(b)+'</div>';
    if(b.k==='astat') return '<div class="astat'+(b.tone==='crit'?' crit':'')+'">'+esc(b.text||'')+(b.sub?'<div class="astatsub">'+esc(b.sub)+'</div>':'')+'</div>';
    if(b.k==='slider') return '<div class="srow"><span class="sico">'+svg(ICONS[b.icon]||ICONS.vol)+'</span><button type="button" class="sbtn" data-sd="dn">−</button><input type="range" class="sld" min="'+b.min+'" max="'+b.max+'"'+(b.step?' step="'+b.step+'"':'')+' value="'+b.value+'"><button type="button" class="sbtn" data-sd="up">+</button><span class="sval">'+b.value+'</span></div>';
    if(b.k==='scenes') return '<div class="scenes'+listenArt(b.items)+'">'+(b.items||[]).map((it,i)=>'<div class="scene '+zeilenArt(it)+(it.on?' on':'')+((it.cmd||it.nav)?'':' ro')+(it.nav&&!it.cmd?' nav':'')+(it.val?' wv':'')+'" data-s="'+i+'">'+
      '<span class="sico">'+sceneIco(it)+'</span><span class="stx"><b>'+esc(it.label)+'</b>'+(sceneSub(it)?'<span class="ssub">'+esc(sceneSub(it))+'</span>':'<span class="ssub"></span>')+'</span>'+
      (it.val?'<span class="sv'+(it.vb?' b':'')+'">'+esc(gross(it.val))+'</span>':'')+(it.nav?'<span class="mchev">'+svg(M_CHEV)+'</span>':'')+'</div>').join('')+'</div>';
    if(b.k==='shade') return '<div class="shade'+(b.dir==='open'?' open':'')+(b.lbl?' lbl':'')+'">'+shArrow(b,'up')+
      '<div class="sbar pos"><i style="height:'+(b.pct==null?0:b.pct)+'%"></i><b class="pbig">'+fmtBig(shadeTxt(b))+'</b></div>'+
      shArrow(b,'down')+'</div>';
    if(b.k==='dim') return '<div class="dimcard'+(b.tone?' '+esc(b.tone):'')+(b.ro?' ro':'')+(b.pm&&!b.ro?' haspm':'')+'"><i></i><div class="dimtxt">'+
      (b.cap?'<span class="dcap">'+esc(b.cap)+'</span>':'')+'<b class="pbig">'+fmtBig(dimText(b.value,b))+'</b>'+
      (b.sub?'<span class="dsub">'+esc(b.sub)+'</span>':'')+'</div>'+
      (b.pm&&!b.ro?'<div class="dimpm"><div class="sbar" data-dpm="1" role="button" aria-label="+">'+cellIco('plus')+'</div><div class="sbar" data-dpm="-1" role="button" aria-label="−">'+cellIco('minus')+'</div></div>':'')+'</div>';
    if(b.k==='row') return '<div class="brow'+(b.act?' act'+actCls(b.cells):(b.cells.some(c=>c.icon)?' transport':''))+(b.wrap?' wraprow':'')+(b.hidden?' collapsed':'')+'"'+(b.id?' data-rowid="'+esc(b.id)+'"':'')+'>'+b.cells.map(cellHtml).join('')+'</div>';
    if(b.k==='head') return '<div class="phead">'+esc(b.text||'')+'</div>';
    if(b.k==='chart') return chartBoxHtml(b);   // Inhalt zeichnet paintChart nach dem Einfuegen
    if(b.k==='favs') return '<div class="favs'+(b.wrap?' wrap':'')+'">'+b.items.map((f,i)=>'<div class="fav" data-f="'+i+'"><div class="favc">'+(f.cover?'<img loading="lazy" src="'+esc(f.cover)+'" alt="">':svg(ICONS.music))+'</div><div class="favn">'+esc(f.label)+'</div></div>').join('')+'</div>';
    if(b.k==='alarmlist'){
      if(!b.entries||!b.entries.length) return '<div class="status alist-empty">Keine Weckzeiten angelegt</div>';
      return '<div class="alist">'+b.entries.map(e=>
        '<div class="arow'+(e.active?'':' off')+'">'+
          '<span class="adot"></span>'+
          '<span class="anm">'+esc(e.name)+'</span>'+
          '<span class="atime">'+esc(e.hm)+'</span>'+
          (e.repeat?'<span class="arep">'+esc(e.repeat)+'</span>':'')+
        '</div>').join('')+'</div>';
    }
    return '';
  };
  // Reine Anzeige: Piktogramm uebergross, blass, links unten angeschnitten
  const bi=view&&view.bgIcon;
  const bgHtml = bi ? '<div class="dbg" aria-hidden="true">'+(bi.iconUrl
      ? '<span class="dbgm" style="--u:url(\''+esc(bi.iconUrl)+'\')"></span>'
      : svg(ICONS[bi.icon]||ICONS.info))+'</div>' : '';
  g.classList.toggle('hasbg', !!bi);
  // Piktogramm-Groesse relativ zur Karte (kleinere Seite), bei Groessenaenderung nachziehen
  const fitDbg=()=>{ const d=g.querySelector('.dbg'); if(!d||!d.clientWidth) return;
    d.style.setProperty('--dbs', Math.round(Math.min(d.clientWidth,d.clientHeight)*.85)+'px'); };
  const coverHtml = covHtml(view&&view.bgCover);
  if(anchorBot){
    let top='',bot='';
    for(const b of blocks){ if(b.k==='more')continue; if(TOPK[b.k]) top+=bh(b); else bot+=bh(b); }
    g.innerHTML=coverHtml+bgHtml+'<div class="pantop">'+top+'</div><div class="panbot">'+bot+'</div>';
    // Tuerstation: Tasten liegen auf dem Livebild, das Bild bekommt die volle Hoehe
    const ve=g.querySelector('.pantop>.video'), pb=g.querySelector('.panbot');
    if(ve&&pb&&pb.children.length){ const vr=document.createElement('div'); vr.className='vrow';
      while(pb.firstChild) vr.appendChild(pb.firstChild); ve.appendChild(vr); }
    const dh=ve&&g.querySelector('.pantop>.dhead');
    if(dh){ const vh=document.createElement('div'); vh.className='vhead'; vh.style.background=getComputedStyle(g).backgroundColor;
      // Nebenaktionen (Verknuepft ...) wie ueberall rechts oben, nicht in der Namens-Pille
      const da=dh.querySelector('.dacts'); if(da){ const va=document.createElement('div'); va.className='dhead vacts'; va.appendChild(da); ve.appendChild(va);
        dh.classList.remove('hasa'); const sp=dh.querySelector(':scope>.dsp'); if(sp) sp.remove(); }
      vh.appendChild(dh); ve.appendChild(vh); }
  } else {
    let html='';
    for(const b of blocks){ if(b.k!=='more') html+=bh(b); }
    g.innerHTML=bgHtml+html;
  }
  spotFormBind(g,blocks,spotDraft);
  fitDbg();
  if(bi&&window.ResizeObserver){ if(g._dbgRo) g._dbgRo.disconnect(); g._dbgRo=new ResizeObserver(fitDbg); g._dbgRo.observe(g); }
  else if(g._dbgRo){ g._dbgRo.disconnect(); g._dbgRo=null; }
  const efb=blocks.find(b=>b.k==='eflow'); if(efb){ const d=g.querySelector('[data-eflow]'); if(d){ paintEnergy(d, efb.e, true); } }   // Radial in der Detailansicht zeichnen (echte Pixel)
  const hc=g.querySelector('.hero .circle'); if(hc){
    const cc=(view&&view.catColor)||''; hc.style.color=cc; hc.style.borderColor=cc; }
  paintCharts(g,blocks);
  // Zeitraum-Wahl: die aktuelle Seite mit anderem Zeitraum ERSETZEN, nicht
  // stapeln - sonst fuellte jeder Wechsel den Zurueck-Stapel.
  g.querySelectorAll('.chrng [data-rng]').forEach(btn=>btn.addEventListener('pointerdown',ev=>{ ev.preventDefault();
    const top=stack[stack.length-1]; if(!top) return;
    const r=Object.assign({},top,{range:btn.dataset.rng}); stack[stack.length-1]=r; send({t:'nav',route:r}); }));
  const cov=blocks.find(b=>b.k==='cover'); if(cov){const img=g.querySelector('#coverimg'); if(img){img.onload=()=>img.style.opacity='1'; img.onerror=()=>img.style.opacity='0'; img.src=cov.src;}}
  const vid=blocks.find(b=>b.k==='video'); const vimg=g.querySelector('.video img');
  if(vid&&vimg) camStream(vimg, vid.src, vid.reconnectH||0);   // MJPEG live, mit Neuaufbau (siehe camStream)
  const sb=blocks.find(b=>b.k==='slider'); const sld=g.querySelector('.sld');
  if(sb&&sld){ sldDragging=false;   // neuer Regler: ein Ziehen am alten (Seite wechselte dabei) ist vorbei
    sld._uuid=sb.cmd.uuid; sld._tmpl=sb.cmd.tmpl; sldFill(sld);
    sld.addEventListener('input',()=>{ sldDragging=true; sldFill(sld); const sv=g.querySelector('.sval'); if(sv)sv.textContent=sld.value; });
    sld.addEventListener('change',()=>{ sldDragging=false; sendCmdQ(sld._uuid,sld._tmpl.replace('{v}',sld.value)); });
    const sdn=g.querySelector('.srow .sbtn[data-sd="dn"]'), sup=g.querySelector('.srow .sbtn[data-sd="up"]');
    const step=(sb.step&&+sb.step>0)?+sb.step:SLD_STEP;
    if(sdn) sdn.addEventListener('pointerdown',ev=>{ ev.preventDefault(); nudgeSld(sld,-step,g.querySelector('.sval')); });
    if(sup) sup.addEventListener('pointerdown',ev=>{ ev.preventDefault(); nudgeSld(sld,step,g.querySelector('.sval')); });
  }
  bindLive(g,blocks);
  bindRegler(g,blocks);
  bindDhead(g,blocks);
  bindAudio(g,blocks.find(b=>b.k==='audiomid'||b.k==='avol'));
  bindAlarmEdit(g,blocks);
  bindM(g,blocks);
  fitBig(g);
  const rows=[...g.querySelectorAll('.brow')]; let ri=0;
  for(const b of blocks){ if(b.k!=='row') continue; const rowEl=rows[ri++];
    b.cells.forEach((c,ci)=>{ const btn=rowEl.querySelector('[data-c="'+ci+'"]'); if(!btn)return;
      bindCell(btn,c);
      btn.addEventListener('pointerdown',ev=>{ ev.preventDefault();
        if(c.nav){ _crumbNext={lvl:stack.length, html:svg(ICONS[c.icon]||ICONS.info)}; nav(c.nav); return; }
        if(btn._menu){ openMenu(btn,btn._menu); return; }
        if(btn._cmd&&btn._hold&&btn._release&&((view&&view.secured)||isSec(btn._cmd.uuid))){
          markSent(); doSecure(btn._cmd.uuid,btn._cmd.cmd,'',btn._release); return; }
        if(btn._hold&&btn._cmd){ sendCmd(btn._cmd.uuid,btn._cmd.cmd,view&&view.secured); holdRelease=btn._release||null; }
      });
      if(c.route) btn.addEventListener('click',()=>{ if(justLeftSaver()||!btn._route||!stack.length) return; stack[stack.length-1]=btn._route; send({t:'nav',route:btn._route}); });   // andere Ansicht derselben Seite
      tippen(btn, ()=>(c.nav||btn._menu||btn._hold)?null:btn._cmd, x=>{ if(btn._swap&&Date.now()<_swapBis) return; const sagt=btn._sagt; sendCmd(x.uuid,x.cmd,view&&view.secured); if(sagt&&!(view&&view.secured)&&!isSec(x.uuid)) lpToast('sagt',dsT(sagt),'ok',2.5); });   // Symboltaste ohne Wort: sagen, was sie tut
    });
  }
  const fb=blocks.find(b=>b.k==='favs'); const fe=g.querySelector('.favs');
  if(fb&&fe){ fe.querySelectorAll('.fav').forEach(n=>{ const f=fb.items[+n.dataset.f]; if(!f)return;
    // Erst beim Tippen: die Favoriten liegen im scrollenden Raster, ein Wischer
    // darueber startet sonst einen Sender (aus LoxPanel #66).
    n.addEventListener('click',()=>{ if(f.cmd){ sendCmdQ(f.cmd.uuid,f.cmd.cmd,view&&view.secured); back(); } }); }); }
  g._rowSig=rowSig(blocks);
  g.dataset.bsig=blockSig(blocks);   // Grundlage fuer den In-place-Abgleich in updatePanel
  renderTabs();
  panelEinpassen();
}
// Grosse Anzeige ohne Ziffern (Status-Wort) -> .word (auf breiten Seiten kleiner)
// lang: Satz statt Wert (Textbaustein) -> kleiner und mit Umbruch statt abgeschnitten
function markWords(g){ g.querySelectorAll('.pbig').forEach(e=>{ e.classList.toggle('word', !/\d/.test(e.textContent));
  e.classList.toggle('lang', !e.classList.contains('lst') && e.textContent.length>18); }); }
function panelEinpassen(){
  const g=el('grid'); if(!g.classList.contains('panel')) return;
  markWords(g);
  g.classList.remove('eng');
  if(g.scrollHeight>g.clientHeight+1) g.classList.add('eng');
}
function covHtml(src){ return src?'<div class="dcover" aria-hidden="true"><img alt="" src="'+esc(src)+'"></div>':''; }
// Cover hinter der Musikseite: folgt Titel und Sender, ohne die Seite neu aufzubauen
function covPatch(g){ const src=(view&&view.bgCover)||'', d=g.querySelector(':scope>.dcover');
  if(!src){ if(d) d.remove(); return; }
  if(!d){ g.insertAdjacentHTML('afterbegin',covHtml(src)); return; }
  const i=d.firstElementChild; if(i.getAttribute('src')!==src) i.src=src; }
function updatePanel(blocks){
  const g=el('grid');
  // Struktur anders als zuletzt gerendert (Zeile/Status/Favorit dazu oder weg,
  // Favoriten per roomfav/get nachgeliefert)? Dann komplett neu aufbauen.
  g.classList.toggle('gesperrt', !!(view && view.gesperrt));
  const rs=rowSig(blocks); if(g._rowSig!=null&&g._rowSig!==rs&&Date.now()-_cmdZeit<15000) _swapBis=Date.now()+1000;
  g._rowSig=rs;
  if(g.dataset.bsig!==blockSig(blocks)){ renderPanel(blocks); return; }
  const rowBlocks=blocks.filter(b=>b.k==='row');
  const rows=[...g.querySelectorAll('.brow')];
  // Ab hier ist die Struktur nachweislich identisch -> jeden Block an SEINER
  // Position patchen, nicht nur den ersten seiner Art: Detailseiten wie die
  // Sauna haben mehrere Status-Zeilen (Tuer, Wasser, Stoerung ...), die sonst
  // auf dem Stand des ersten Renderns einfrieren.
  const nth=(k,sel,fn)=>{ const es=[...g.querySelectorAll(sel)];
    blocks.filter(b=>b.k===k).forEach((b,i)=>{ if(es[i]) fn(es[i],b); }); };
  nth('status','.status:not(.alist-empty)',(e,b)=>{ e.textContent=b.text||''; });
  nth('value','.pbar',(e,b)=>{ e.textContent=b.text||''; });
  nth('big','.pbig:not(.sbar .pbig):not(.dimcard .pbig):not(.dstate .pbig):not(.aedit .pbig)',(e,b)=>{ const h=bigInner(b); if(e.innerHTML!==h) e.innerHTML=h; e.className=bigCls(b); });
  nth('title','.ptitle',(e,b)=>{ leadText(e, b.text||''); const su=e.querySelector('.psub'); if(su)su.textContent=b.sub||''; });
  nth('astat','.astat',(e,b)=>{ leadText(e, b.text||''); e.className='astat'+(b.tone==='crit'?' crit':''); const su=e.querySelector('.astatsub'); if(su)su.textContent=b.sub||''; });
  const cov=blocks.find(b=>b.k==='cover'); if(cov){const img=g.querySelector('#coverimg'); if(img&&img.getAttribute('src')!==cov.src){img.style.opacity='0'; img.onload=()=>img.style.opacity='1'; img.onerror=()=>img.style.opacity='0'; img.src=cov.src;}}
  const sb=blocks.find(b=>b.k==='slider'); if(sb){const sld=g.querySelector('.sld'); if(sld&&!sldDragging){ sld.value=sb.value; sldFill(sld); const sv=g.querySelector('.sval'); if(sv&&sv.textContent!==String(sb.value))sv.textContent=sb.value; }}
  covPatch(g);
  patchLive(g,blocks);
  patchM(g,blocks);
  markWords(g);
  const efb=blocks.find(b=>b.k==='eflow'); if(efb){ const d=g.querySelector('[data-eflow]'); if(d){ paintEnergy(d, efb.e, true); } }   // Radial live aktualisieren (in-place)
  paintCharts(g,blocks);   // Verlauf nachgeladen oder Fenster vorgerueckt: neu zeichnen, Knoepfe bleiben
  rowBlocks.forEach((b,ri)=>{ const rowEl=rows[ri]; if(!rowEl)return;
    b.cells.forEach((c,ci)=>{ const btn=rowEl.querySelector('[data-c="'+ci+'"]'); if(!btn)return;
      if(c.icon){ const h=cellIco(c.icon); if(btn._ih!==h){ btn._ih=h; btn.innerHTML=h; } btn.className='btn icon'+(c.big?' big':'')+(c.mini?' mini':'')+(isChartCell(c)?' cht':'')+(c.on?' on':'')+(c.aus?' aus':'')+(c.route?' nav':''); if(c.mini&&c.on!=null) btn.setAttribute('aria-pressed',String(!!c.on)); const nm=cellName(c); if(nm&&btn.getAttribute('aria-label')!==nm) btn.setAttribute('aria-label',nm); }
      else { btn._ih=null; btn.textContent=c.label; btn.className='btn'+(c.menu?' toggler':'')+(c.on?' on':''); }
      bindCell(btn,c);
    });
  });
}

function activeTab(){ const b=stack.find(x=>x&&x.view==='tab'); return b?b.tab:null; }
