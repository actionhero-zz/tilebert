// ---- Neues Panel: Assistent in 3 Schritten ----
// 1 Name und Geraet -> 2 Was soll das Panel zeigen? -> 3 Zusammenfassung (Panel anlegen und speichern).
// Gespeichert wird NUR das neue Panel (Stand der uebrigen Panels = zuletzt gespeicherter Stand SAVED_SNAP);
// weitere ungespeicherte Aenderungen bleiben offen und werden im Dialog genannt.
const PW={};
function pwId(s){ return String(s||'').trim().toLowerCase().replace(/ä/g,'ae').replace(/ö/g,'oe').replace(/ü/g,'ue').normalize('NFD').replace(/[̀-ͯ]/g,'')
  .replace(/ß/g,'ss').replace(/[^a-z0-9]+/g,'-').replace(/^-+|-+$/g,'').slice(0,32); }
function pwFreeId(base){ let id=base||'panel', n=2; while(pTaken(id)) id=(base||'panel')+'-'+(n++); return id; }
const PW_STEPS=['Name und Gerät','Was soll das Panel zeigen?','Zusammenfassung'];
const PW_TABS=[['favoriten','Favoriten'],['raeume','Räume'],['kategorien','Kategorien'],['zentral','Zentral'],['room','Ein Raum'],['free','Freier Tab']];
const PW_DESIGN=[['','Wie die anderen Panels'],['bunt','Bunt'],['hell','Hell'],['dunkel','Dunkel']];
const PW_FOCUSABLE='button:not([disabled]),input:not([disabled]),select:not([disabled]),summary,a[href],textarea:not([disabled])';
function pwRooms(){ return (META.tabs||[]).filter(t=>t.room); }
// Panels, die als Vorlage taugen ("Wie ein vorhandenes Panel")
function pwPanels(){ return Object.keys(PANELS).filter(k=>k!=='__global__'&&!P_RESERVED.has(k)&&PANELS[k]); }
function pwPanelName(k){ const t=(PANELS[k]||{}).title||''; return t&&t!==k?t+' ('+k+')':k; }
function pFormOf(p){ const ui=(p&&p.ui)||{}; return ui.phone?'phone':(ui.split===false?'one':'two'); }
// Vorauswahl der Form: ein bekanntes Shelly X2/X2i -> zwei Haelften, sonst eine Haelfte
function pwDefaultForm(){ try{ return devNames().some(n=>/^shelly-x2/.test(gdModelKey(n)||''))?'two':'one'; }catch(e){ return 'one'; } }
function pwTabsFor(c){ return c==='room'?['room']:(c==='empty'?['free']:['favoriten','raeume']); }
function pwDash(){ let d=PW.dash||(PW.content==='empty'?'leer':'uhrwetter'); if(d==='termine'&&PW.split) d='uhrwetter'; return d; }
function pwDashList(){ const sp=PW.split, l=[];
  l.push(['uhrwetter',sp?T('Uhr, Wetter und Kalender'):T('Uhr und Wetter')]);
  l.push(['kamera',sp?T('Uhr, Wetter und Kamera'):T('Uhr und Kamera')]);
  if(!sp) l.push(['termine',T('Uhr und Kalender')]);
  l.push(['leer',T('Leer')]); return l; }
function pwTabLabel(k){ if(k==='room'){ const t=pwRooms().find(x=>x.tab===PW.room); return t?t.label:T('Ein Raum'); }
  return T((PW_TABS.find(x=>x[0]===k)||[k,k])[1]); }
function pwFormObj(k){ return PF_FORMS.find(x=>x.k===k)||PF_FORMS[0]; }
function pwDevLabel(){ const f=pwFormObj(PW.device); return T(f.t)+' · '+T(f.px); }
function pwDesignLabel(){ return T((PW_DESIGN.find(x=>x[0]===PW.design)||PW_DESIGN[0])[1]); }
function pwSetDevice(k){ PW.device=k; PW.split=k==='two'; PW.phone=k==='phone'; }
function pwFresh(){
  Object.assign(PW,{step:1,title:'',content:'rec',src:'',tabs:pwTabsFor('rec'),room:'',dash:'',grid:2,design:'',
    after:'now',assignDev:'',advMore:false,touched:false,busy:false,err:{},saveErr:''});
  pwSetDevice(pwDefaultForm()); }
// Kennung nur automatisch aus dem Namen; ist sie vergeben, wird durchgezaehlt (flur, flur-2 ...)
function pwAutoId(){ return pwFreeId(pwId(PW.title)||'panel'); }
function pwCurId(){ return pwAutoId(); }
function pwAddrHtml(){
  const named=!!PW.title.trim(), u=startUrl(pwCurId());
  // Ohne Namen noch keine fertige Adresse: Ende gedaempft als „…“
  const code=named?'<code>'+esc(u)+'</code>':'<code class="dim">'+esc(u.replace(/\?panel=.*$/,'?panel='))+'…</code>';
  // Ueber localhost/127.0.0.1 erreichen Geraete diese Adresse nicht (wie npLan())
  const lan=npLocalHost(location.host)&&!npServerAddr()?'<span class="pwlan">'+T('Am Gerät brauchst du statt localhost die Adresse des Servers im Heimnetz, z. B. 192.168.1.10:8099.')+'</span>':'';
  return '<span class="pwurll">'+T('Start-Adresse')+'</span>'+code+lan; }
function pwHasInput(){ return PW.touched||!!PW.title.trim()||PW.step>1; }
function pwFocusables(){ const bx=$('#pwOv .wzbox'); return bx?Array.from(bx.querySelectorAll(PW_FOCUSABLE)).filter(e=>e.getClientRects().length&&!e.closest('[hidden]')):[]; }
function pwOpen(){
  pwFresh(); PW.opener=document.activeElement;
  let ov=$('#pwOv');
  if(!ov){ ov=document.createElement('div'); ov.id='pwOv'; ov.className='wzov pwov';
    ov.innerHTML='<div class="wzbox pwbox" role="dialog" aria-modal="true" aria-labelledby="pwHd">'+
      '<div class="wzhd"><b id="pwHd">'+T('Panel hinzufügen')+'</b><span class="wzstep" id="pwStep" aria-live="polite"></span>'+
      '<button class="wzx" id="pwX" type="button" aria-label="'+T('Schließen')+'">✕</button></div>'+
      '<div class="pwprog" id="pwProg" aria-hidden="true"><i></i><i></i><i></i></div><div class="wzbody" id="pwBody"></div>'+
      '<div class="pwerr pwsaveerr" id="pwSaveErr" role="alert" hidden></div>'+
      '<div class="wzft"><button class="btn ghost" id="pwBack" type="button"></button>'+
      '<button class="btn" id="pwNext" type="button"></button></div></div>';
    document.body.appendChild(ov);
    $('#pwX').onclick=pwTryClose; $('#pwBack').onclick=pwBack; $('#pwNext').onclick=pwNext;
    ov.addEventListener('mousedown',e=>{ if(e.target===ov) pwTryClose(); });
    ov.addEventListener('keydown',e=>{
      if(e.key==='Escape'){ e.preventDefault(); e.stopPropagation(); pwTryClose(); return; }
      if(e.key==='Tab'){ const f=pwFocusables(); if(!f.length) return; const a=document.activeElement, i=f.indexOf(a);
        if(e.shiftKey&&(i<=0)){ e.preventDefault(); f[f.length-1].focus(); }
        else if(!e.shiftKey&&(i<0||i===f.length-1)){ e.preventDefault(); f[0].focus(); } return; }
      if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){ const t=e.target;
        if(t&&t.tagName==='INPUT'&&t.type==='text'){ e.preventDefault(); if(!PW.busy) pwNext(); } }
      const r=e.target&&e.target.closest&&e.target.closest('[role=radiogroup]');
      if(r&&e.target.getAttribute('role')==='radio'&&/^Arrow(Down|Right|Up|Left)$/.test(e.key)){
        const o=Array.from(r.querySelectorAll('[role=radio]:not([disabled])')), i=o.indexOf(e.target), d=/Down|Right/.test(e.key)?1:-1;
        if(o.length){ e.preventDefault(); const n=o[(i+d+o.length)%o.length]; n.focus(); n.click(); } }
    });
  }
  ov.hidden=false; document.body.classList.add('pwopen'); pwRender(true);
  // Browser-Zurueck schliesst den Assistenten (mit Rueckfrage, sobald etwas eingegeben ist)
  PW.h=dlgHist({alive:()=>!$('#pwOv').hidden, dirty:()=>PW.busy||pwHasInput(), close:pwHide,
    ask:()=>PW.busy?Promise.resolve(false):dlgAsk(T('Eingaben verwerfen?'),T('Das Panel ist noch nicht angelegt. Deine Eingaben gehen verloren.'),T('Verwerfen'),true,T('Weiter bearbeiten'))});
}
// Schliessen ueber den Verlaufsschutz; fn laeuft erst, wenn der Verlaufseintrag zurueckgenommen ist
function pwClose(fn){ const h=PW.h; if(h) h.leave(fn); else { pwHide(); if(fn) fn(); } }
function pwHide(){ PW.h=null; const ov=$('#pwOv'); if(ov) ov.hidden=true; document.body.classList.remove('pwopen');
  try{ if(PW.opener&&PW.opener.focus&&document.contains(PW.opener)) PW.opener.focus(); else { const a=$('#addBtn'); if(a) a.focus(); } }catch(e){} }
function pwTryClose(){ if(PW.busy) return; if(PW.h) PW.h.tryClose(); else pwHide(); }
function pwSaveErrHide(){ const se=$('#pwSaveErr'); if(se){ se.hidden=true; se.textContent=''; } }
function pwBack(){ if(PW.busy) return; if(PW.step===1) return pwTryClose(); pwReadDom(); PW.step--; pwSaveErrHide(); pwRender(true); }
function pwOpt(on,attr,title,sub,dis,ico){ return '<button type="button" role="radio" aria-checked="'+(on?'true':'false')+'" tabindex="'+(on?0:-1)+'" class="mzopt'+(ico?' pwo':'')+(on?' on':'')+'" '+attr+(dis?' disabled':'')+'>'+
  (ico?'<span class="pwico">'+ico+'</span><span class="pwtx"><b>'+title+'</b><span>'+sub+'</span></span>':'<b>'+title+'</b><span>'+sub+'</span>')+'</button>'; }
// Kompakte Karte (Piktogramm oben): Raster, Dashboard-Varianten
function pwMini(on,attr,title,sub,ico){ return '<button type="button" role="radio" aria-checked="'+(on?'true':'false')+'" tabindex="'+(on?0:-1)+'" class="mzopt pwo pwv'+(on?' on':'')+'" '+attr+'><span class="pwico">'+ico+'</span><span class="pwtx"><b>'+title+'</b>'+(sub?'<span>'+sub+'</span>':'')+'</span></button>'; }
function pwErrHtml(id,msg){ return '<div class="pwerr" id="'+id+'"'+(msg?'':' hidden')+'>'+esc(msg||'')+'</div>'; }
function pwErrSet(inp,errId,msg){ const e=$('#'+errId); if(e){ e.textContent=msg||''; e.hidden=!msg; }
  if(inp){ if(msg) inp.setAttribute('aria-invalid','true'); else inp.removeAttribute('aria-invalid'); } }
function pwReadDom(){ const t=$('#pwTitle'); if(t) PW.title=t.value.trim(); }
function pwRender(focusFirst){
  const b=$('#pwBody'), s=PW.step;
  // Fokus ueber das Neuzeichnen retten (Auswahl per Tastatur)
  let keep=''; const ae=document.activeElement;
  if(!focusFirst&&ae&&b.contains(ae)){ if(ae.id) keep='#'+ae.id; else { const a=Array.from(ae.attributes||[]).find(x=>/^data-pw/.test(x.name)); if(a) keep='['+a.name+'="'+a.value+'"]'; } }
  $('#pwStep').textContent=T('Schritt {n} von 3').replace('{n}',s);
  document.querySelectorAll('#pwProg i').forEach((i,k)=>i.classList.toggle('on',k<s));
  let h='<h2 class="pwh" id="pwH2" tabindex="-1">'+T(PW_STEPS[s-1])+'</h2>';
  if(s===1){
    h+='<div class="field pwf"><label class="lbl" for="pwTitle">'+T('Name des Panels')+'</label>'+
      '<input type="text" id="pwTitle" maxlength="40" autocomplete="off" value="'+esc(PW.title)+'" placeholder="'+T('z. B. Flur')+'" aria-describedby="pwNameErr pwAddr">'+
      pwErrHtml('pwNameErr',PW.err.name)+'<div class="pwurl" id="pwAddr">'+pwAddrHtml()+'</div></div>'+
      '<p class="wzq pwgq" id="pwDevQ">'+T('Welches Gerät zeigt das Panel?')+'</p><div class="pwopts pwdevs" role="radiogroup" aria-labelledby="pwDevQ">'+
      PF_FORMS.map(f=>'<button type="button" role="radio" aria-checked="'+(PW.device===f.k)+'" tabindex="'+(PW.device===f.k?0:-1)+'" class="mzopt pwo pwv'+(PW.device===f.k?' on':'')+'" data-pwdev="'+f.k+'">'+
        '<span class="pwico">'+pfIcon(f.k)+'</span><span class="pwtx"><b>'+T(f.t)+'</b><span class="pwpx">'+T(f.px)+'</span><span>'+T(f.ex)+'</span></span></button>').join('')+'</div>';
  } else if(s===2){
    const rooms=pwRooms(), noRooms=!rooms.length, panels=pwPanels(), dl=(pwDashList().find(x=>x[0]===pwDash())||['',''])[1];
    const recTxt=T('Dashboard mit {x}, dazu die Tabs Favoriten und Räume.').replace('{x}',dl);
    h+='<div class="pwopts pwgrp"><div role="radiogroup" aria-label="'+T('Was soll das Panel zeigen?')+'">'+
      pwOpt(PW.content==='rec','data-pwcontent="rec" style="order:1"',T('Empfohlen'),recTxt,false,pcIcon('rec'))+
      (panels.length?pwOpt(PW.content==='panel','data-pwcontent="panel" style="order:2"',T('Wie ein vorhandenes Panel'),T('Kopiert Tabs, Dashboard und Design.'),false,pcIcon('panel')):'')+
      pwOpt(PW.content==='room','data-pwcontent="room" style="order:4"',T('Ein Raum'),noRooms?T('Verbinde zuerst den Miniserver unter System → Loxone.'):T('Dashboard und ein Tab mit den Kacheln eines Raums.'),noRooms,pcIcon('room'))+
      pwOpt(PW.content==='empty','data-pwcontent="empty" style="order:6"',T('Leer'),T('Du baust alles selbst.'),false,pcIcon('empty'))+'</div>'+(PW.content==='panel'&&panels.length?pwSrcField(3):'')+(PW.content==='room'&&!noRooms?pwRoomField('pwRoomA',5):'')+'</div>';
    if(PW.content!=='panel') h+='<details class="pwadv" id="pwAdvMore"'+(PW.advMore?' open':'')+'><summary>'+T('Weitere Optionen')+'</summary><div class="pwmore">'+
      '<p class="wzq" id="pwGridQ">'+T('Raster')+'</p><div class="pwopts pwopts2" role="radiogroup" aria-labelledby="pwGridQ">'+
      pwMini(PW.grid===2,'data-pwgrid="2"','2 × 2',T('4 große Kacheln, leicht zu treffen'),pgIcon(2))+pwMini(PW.grid===3,'data-pwgrid="3"','3 × 3',T('mehr Kacheln auf einen Blick'),pgIcon(3))+'</div>'+
      '<p class="wzq" id="pwDesQ">'+T('Design')+'</p><div class="pwchips" role="radiogroup" aria-labelledby="pwDesQ">'+
      PW_DESIGN.map(([k,l])=>'<button type="button" role="radio" aria-checked="'+(PW.design===k)+'" tabindex="'+(PW.design===k?0:-1)+'" class="mzchip'+(PW.design===k?' on':'')+'" data-pwdesign="'+k+'">'+T(l)+'</button>').join('')+'</div>'+
      '<p class="wzq" id="pwTabQ">'+T('Tabs')+' <span class="pwcnt">'+PW.tabs.length+' '+T('von 4')+'</span></p><div class="pwchips" role="group" aria-labelledby="pwTabQ">'+
      PW_TABS.map(([k])=>{ const on=PW.tabs.indexOf(k)>=0, full=!on&&PW.tabs.length>=4;
        return '<button type="button" aria-pressed="'+on+'" class="mzchip'+(on?' on':'')+'" data-pwtab="'+k+'"'+(full||(k==='room'&&!pwRooms().length)?' disabled':'')+'>'+esc(on?pwTabLabel(k):T((PW_TABS.find(x=>x[0]===k))[1]))+'</button>'; }).join('')+'</div>'+
      (PW.tabs.indexOf('room')>=0&&PW.content!=='room'?pwRoomField('pwRoomB'):'')+pwErrHtml('pwTabErr',PW.err.tabs)+
      '<p class="wzq" id="pwDashQ">'+T('Dashboard')+'</p><div class="pwopts pwopts4" role="radiogroup" aria-labelledby="pwDashQ">'+
      pwDashList().map(([k,l])=>pwMini(pwDash()===k,'data-pwdash="'+k+'"',esc(l),'',pdIcon(k,PW.split))).join('')+'</div>'+
      '</div></details>';
  } else {
    const id=pwCurId(), names=devSort(devNames()), none=!names.length;
    const tabs=[T('Dashboard')].concat(PW.tabs.map(pwTabLabel)).join(', ');
    const dl=(pwDashList().find(x=>x[0]===pwDash())||['',''])[1];
    const row=(k,v)=>'<div class="pwsr"><dt>'+k+'</dt><dd>'+esc(v)+'</dd></div>';
    const base=row(T('Name'),PW.title)+row(T('Start-Adresse'),startUrl(id))+row(T('Gerät'),pwDevLabel());
    h+='<dl class="pwsum">'+(PW.content==='panel'
      ?base+row(T('Inhalt'),T('Wie {n}: Tabs, Dashboard und Design').replace('{n}',pwPanelName(PW.src)))
      :base+row(T('Tabs'),tabs)+row(T('Dashboard'),dl)+row(T('Raster'),PW.grid+' × '+PW.grid)+row(T('Design'),pwDesignLabel()))+'</dl>'+
      '<p class="wzq pwgq" id="pwAfterQ">'+T('Danach')+'</p><div class="pwopts" role="radiogroup" aria-labelledby="pwAfterQ">'+
      pwOpt(PW.after==='now','data-pwafter="now"',T('Gerät jetzt einrichten'),T('Öffnet Geräte → Hinzufügen mit diesem Panel.'))+
      pwOpt(PW.after==='assign','data-pwafter="assign"',T('Bekanntes Gerät zuordnen'),none?T('Es ist noch kein Gerät bekannt.'):T('Das Gerät zeigt dann dieses Panel.'),none)+
      (PW.after==='assign'&&!none?'<div class="field pwf pwsub"><label class="lbl" for="pwAssign">'+T('Gerät')+'</label><select id="pwAssign" aria-describedby="pwAssignErr"><option value="">'+T('Gerät wählen …')+'</option>'+
        names.map(n=>'<option value="'+esc(n)+'"'+(PW.assignDev===n?' selected':'')+'>'+esc(n)+(gdPanelTitle((gdLive(n).profile)||(((DEV[n]||{}).prefs||{}).panel)||'')?' · '+esc(gdPanelTitle((gdLive(n).profile)||(((DEV[n]||{}).prefs||{}).panel)||'')):'')+'</option>').join('')+'</select>'+pwErrHtml('pwAssignErr',PW.err.assign)+'</div>':'')+
      pwOpt(PW.after==='later','data-pwafter="later"',T('Später'),T('Das Panel öffnet sich zum Bearbeiten.'))+'</div>'+
      '<p class="pwhint">'+T('Gespeichert wird nur dieses Panel.')+((dirty||SECT_DIRTY.size)?' '+T('Andere Änderungen bleiben ungespeichert.'):'')+'</p>';
  }
  b.innerHTML=h;
  [['#pwTitle','name'],['#pwSrc','src'],['.pwroom','room'],['#pwAssign','assign']].forEach(([q,k])=>{ const e=b.querySelector(q); if(e&&PW.err[k]) e.setAttribute('aria-invalid','true'); });
  $('#pwBack').textContent=s===1?T('Abbrechen'):T('Zurück');
  $('#pwNext').textContent=s===3?T('Panel anlegen und speichern'):T('Weiter'); pwBtnState();
  pwBind(b);
  if(focusFirst){ b.scrollTop=0; const f=s===1?$('#pwTitle'):(b.querySelector('[role=radio][aria-checked=true]')||b.querySelector(PW_FOCUSABLE)); if(f) setTimeout(()=>f.focus(),0); }
  else if(keep){ const k=b.querySelector(keep); if(k) k.focus(); }
}
function pwSrcField(ord){ return '<div class="field pwf pwsub"'+(ord?' style="order:'+ord+'"':'')+'><label class="lbl" for="pwSrc">'+T('Panel')+'</label><select id="pwSrc" aria-describedby="pwSrcErr">'+
  '<option value="">'+T('Panel wählen …')+'</option>'+pwPanels().map(k=>'<option value="'+esc(k)+'"'+(PW.src===k?' selected':'')+'>'+esc(pwPanelName(k))+'</option>').join('')+'</select>'+pwErrHtml('pwSrcErr',PW.err.src)+
  (PW.src&&PANELS[PW.src]&&pFormOf(PANELS[PW.src])!==PW.device?'<div class="pwhint">'+T('Dieses Panel hat eine andere Form. Prüfe das Dashboard danach.')+'</div>':'')+'</div>'; }
function pwRoomField(id,ord){ return '<div class="field pwf pwsub"'+(ord?' style="order:'+ord+'"':'')+'><label class="lbl" for="'+id+'">'+T('Raum')+'</label><select id="'+id+'" class="pwroom" aria-describedby="pwRoomErr">'+
  '<option value="">'+T('Raum wählen …')+'</option>'+pwRooms().map(t=>'<option value="'+esc(t.tab)+'"'+(PW.room===t.tab?' selected':'')+'>'+esc(t.label)+'</option>').join('')+'</select>'+pwErrHtml('pwRoomErr',PW.err.room)+'</div>'; }
function pwBtnState(){ const x=PW.busy; ['#pwNext','#pwBack','#pwX'].forEach(i=>{ const e=$(i); if(e) e.disabled=x; });
  if(x) $('#pwNext').textContent=T('Wird gespeichert …'); }
function pwBind(b){
  const touch=()=>{ PW.touched=true; };
  const ti=$('#pwTitle');
  if(ti){ const addr=()=>{ $('#pwAddr').innerHTML=pwAddrHtml(); };
    ti.oninput=()=>{ touch(); PW.title=ti.value.trim(); if(PW.err.name){ PW.err.name=''; pwErrSet(ti,'pwNameErr',''); } addr(); }; addr(); }
  const d2=$('#pwAdvMore'); if(d2) d2.ontoggle=()=>{ PW.advMore=d2.open; };
  b.querySelectorAll('[data-pwdev]').forEach(x=>x.onclick=()=>{ touch(); pwReadDom(); pwSetDevice(x.dataset.pwdev); pwRender(); });
  b.querySelectorAll('[data-pwcontent]').forEach(x=>x.onclick=()=>{ touch(); const k=x.dataset.pwcontent; PW.content=k; PW.tabs=pwTabsFor(k); PW.dash=''; PW.err={}; pwRender(); });
  const sr=$('#pwSrc'); if(sr) sr.onchange=()=>{ touch(); PW.src=sr.value; PW.err.src=''; pwRender(); };
  b.querySelectorAll('[data-pwgrid]').forEach(x=>x.onclick=()=>{ touch(); PW.grid=+x.dataset.pwgrid; pwRender(); });
  b.querySelectorAll('[data-pwdesign]').forEach(x=>x.onclick=()=>{ touch(); PW.design=x.dataset.pwdesign; pwRender(); });
  b.querySelectorAll('[data-pwdash]').forEach(x=>x.onclick=()=>{ touch(); PW.dash=x.dataset.pwdash; pwRender(); });
  b.querySelectorAll('[data-pwtab]').forEach(x=>x.onclick=()=>{ touch(); const k=x.dataset.pwtab, i=PW.tabs.indexOf(k);
    if(i>=0) PW.tabs.splice(i,1); else if(PW.tabs.length<4) PW.tabs.push(k); PW.err.tabs=''; PW.err.room=''; pwRender(); });
  b.querySelectorAll('[data-pwafter]').forEach(x=>x.onclick=()=>{ touch(); PW.after=x.dataset.pwafter; PW.err={}; pwRender(); });
  b.querySelectorAll('.pwroom').forEach(r=>r.onchange=()=>{ touch(); PW.room=r.value; PW.err.room=''; pwErrSet(r,'pwRoomErr',''); });
  const as=$('#pwAssign'); if(as) as.onchange=()=>{ touch(); PW.assignDev=as.value; PW.err.assign=''; pwErrSet(as,'pwAssignErr',''); };
}
// Pruefung je Schritt; gibt die Stelle zurueck, an der der Fokus landen soll (oder '' = alles gut)
function pwCheck(s){
  PW.err={}; let foc='';
  if(s===1){ pwReadDom();
    if(!PW.title){ PW.err.name=T('Gib dem Panel einen Namen.'); foc='#pwTitle'; }
    else if(!pwId(PW.title)){ PW.err.name=T('Der Name braucht mindestens einen Buchstaben oder eine Ziffer.'); foc='#pwTitle'; }
  } else if(s===2){
    if(PW.content==='panel'){ if(!PW.src||!PANELS[PW.src]){ PW.err.src=T('Wähle ein Panel.'); foc='#pwSrc'; } }
    else if(!PW.tabs.length){ PW.err.tabs=T('Wähle mindestens einen Tab.'); PW.advMore=true; foc='[data-pwtab]'; }
    if(PW.content!=='panel'&&PW.tabs.indexOf('room')>=0&&!PW.room){ PW.err.room=T('Wähle einen Raum.'); if(PW.content!=='room') PW.advMore=true; foc='.pwroom'; }
  } else if(s===3){
    if(PW.after==='assign'&&!PW.assignDev){ PW.err.assign=T('Wähle ein Gerät.'); foc='#pwAssign'; }
  }
  return foc;
}
function pwNext(){
  if(PW.busy) return;
  const foc=pwCheck(PW.step);
  if(foc){ pwRender(); const f=$('#pwBody').querySelector(foc); if(f) f.focus(); return; }
  if(PW.step<3){ PW.step++; pwSaveErrHide(); pwRender(true); return; }
  pwCreate();
}
// Dashboard-Vorlage im Raster (x ueber beide Haelften bei 2 Haelften)
function pwDashItems(){
  const g=PW.grid, two=PW.split, k=pwDash(); if(k==='leer') return [];
  const third=k==='kamera'?'camera':(k==='termine'?'calendar':null);
  if(g===2){ const it=[{type:'clock',x:0,y:0,w:2,h:1,align:'center',date:'long'},{type:'weather',x:0,y:1,w:2,h:1}];
    if(third){ if(two) it.push({type:third,x:2,y:0,w:2,h:2}); else it[1]={type:third,x:0,y:1,w:2,h:1}; }
    else if(two) it.push({type:'calendar',x:2,y:0,w:2,h:2});
    return it; }
  const it=[{type:'clock',x:0,y:0,w:3,h:1,align:'center',date:'long'},{type:'weather',x:0,y:1,w:3,h:2}];
  if(third){ if(two) it.push({type:third,x:3,y:0,w:3,h:3}); else it[1]={type:third,x:0,y:1,w:3,h:2}; }
  else if(two) it.push({type:'calendar',x:3,y:0,w:3,h:3});
  return it;
}
function pwBuild(id){
  if(PW.content==='panel'&&PANELS[PW.src]){   // Kopie des vorhandenen Panels: Tabs, Dashboard, Design; Form aus Schritt 1
    const c=JSON.parse(JSON.stringify(PANELS[PW.src])); c.title=PW.title||id; if(c.saver) delete c.saver.std;
    c.ui=c.ui||{}; delete c.ui.split; delete c.ui.phone; if(!PW.split) c.ui.split=false; if(PW.phone) c.ui.phone=true;
    return c; }
  const tabs=PW.tabs.map(k=>k==='room'?(PW.room||null):(k==='free'?tbNewId({tabs:[]}):k)).filter(Boolean);
  const ui={grid:PW.grid}; if(!PW.split) ui.split=false; if(PW.phone) ui.phone=true;
  if(PW.design) ui.design={preset:PW.design,colors:{}};
  const p={title:PW.title||id, tabs, rooms:[], cats:[], ui, states:{}, tiles:{}};
  { const items=pwDashItems(); if(items.length) p.saver={grid:PW.grid, exit:['x'], items}; }
  return p;
}
// Speichert NUR das neue Panel: Grundlage ist der zuletzt gespeicherte Stand aller anderen Panels.
async function pwPost(id,p){
  if(SAVE_RUN) await SAVE_RUN.catch(()=>{});
  const src=SAVED_SNAP||PANELS, panels={};
  // Ein Standard-Panel, das der Server nicht kennt, bleibt draussen: sonst stellte der Assistent die Wand von 3x3 auf 2x2 um
  Object.keys(src).forEach(k=>{ if(k!=='__global__'&&!P_RESERVED.has(k)&&!(k==='default'&&DEFAULT_ERFUNDEN)) panels[k]=src[k]; });
  panels[id]=p;
  SAVE_DEPTH++;
  try{ return await konfPost('/api/panels',{panels}); }
  finally{ SAVE_DEPTH--; }
}
async function pwCreate(){
  const id=pwCurId(), p=pwBuild(id);
  PW.busy=true; pwBtnState(); const se=$('#pwSaveErr'); se.hidden=true; se.textContent='';
  let j, fail='';
  try{ j=await pwPost(id,p); if(!j||!j.ok) fail=speicherText(j); }
  catch(e){ fail=fehlerText(T('Speichern fehlgeschlagen.'),e); }
  PW.busy=false;
  if(fail){ se.textContent=fail; se.hidden=false; pwBtnState(); $('#pwNext').textContent=T('Panel anlegen und speichern'); $('#pwNext').focus(); return; }
  PANELS[id]=p;
  if(SAVED_SNAP) SAVED_SNAP[id]=JSON.parse(JSON.stringify(p)); else { snapSaved(); dirty=false; dirtyN=0; }
  const weg=(j.verworfen||[]);
  const name=PW.title||id, after=PW.after, dev=PW.assignDev;
  await new Promise(r=>pwClose(r)); cur=id; tileSel=null; tbReset(); renderList(); saveInfo();
  let msg=T('Panel „{n}“ angelegt und gespeichert').replace('{n}',name);
  if(after==='assign'){
    let ok=false;
    try{ const r=await postJson('/api/device/prefs',{device:dev,prefs:{panel:id}}); ok=!!(r&&r.ok); }catch(e){}
    if(ok){ msg=T('Panel „{n}“ angelegt, gespeichert und „{d}“ zugeordnet').replace('{n}',name).replace('{d}',dev); delete DEVP[dev]; try{ pollDevices(); }catch(e){} }
    else msg=T('Panel „{n}“ gespeichert. Die Zuordnung zu „{d}“ hat nicht geklappt. Ordne es unter Geräte zu.').replace('{n}',name).replace('{d}',dev);
  }
  if(weg.length) msg+=' · '+T('Nicht gespeichert:')+' '+weg.join('; ');
  if(after==='now'){ goTo('devices','add'); npShow('android'); { const n=$('#np_name'); if(n) n.value=name; const q=$('#np_panel'); if(q) q.value=id; } }
  else { subPconf='tabs'; tbTab=DK; renderList(); setRubric('pconf'); }
  snack(msg);
}
$('#addBtn').onclick=()=>pwOpen();

window.addEventListener('beforeunload',e=>{ if(dirty||SECT_DIRTY.size){ e.preventDefault(); e.returnValue=''; } });

/* ============================================================
   SETTINGS-Rubrik (frühere /settings-Seite als Reiter)
   ============================================================ */
let SET=null;
function flash(el,msg,ok){ if(!el)return; el.textContent=msg; el.className='toast show '+(ok?'ok':'err'); clearTimeout(el._t); if(ok) el._t=setTimeout(()=>{ if(!el.classList.contains('warn')) el.classList.remove('show'); },4000); }   // Fehler mit Ursache und Abhilfe bleiben stehen
// Technische Rohtexte (Errno, Exception) hinter "Details", sichtbar steht, was zu tun ist
function rohFehler(e,klar){ return /\[Errno|Traceback|Exception|\w+Error\b/.test(String(e||''))?T(klar)+' <details class="rohd"><summary>'+T('Details')+'</summary>'+esc(e)+'</details>':esc(e); }
// Zentrale Fehlertexte: "<Was> fehlgeschlagen. <Ursache>. <Abhilfe>." Typische Fälle werden erkannt:
// Server/Netzwerk nicht erreichbar, adb nicht freigegeben, Gerät offline, ungültige Eingabe.
function fehlerGrund(src){
  const raw=(src==null)?'':(typeof src==='string'?src:(src.error||src.message||''));
  const low=String(raw).toLowerCase();
  if((src&&(src.name==='TimeoutError'||src.name==='AbortError'))||/timeouterror|signal is aborted|operation was aborted/.test(low))
    return T('Der Server antwortet nicht (Zeitüberschreitung).')+' '+T('Prüfe, ob tilebert läuft, und versuche es noch einmal.');
  if((typeof TypeError!=='undefined'&&src instanceof TypeError)||/failed to fetch|networkerror|load failed|network request/.test(low))
    return T('Der Server ist nicht erreichbar.')+' '+T('Prüfe die Netzwerkverbindung und ob tilebert läuft.');
  if(/adb nicht freigegeben|unauthorized/.test(low))
    return T('ADB ist nicht freigegeben.')+' '+T('Tippe am Gerät bei „USB-Debugging zulassen?“ auf „Immer erlauben“ und versuche es noch einmal.');
  if(/nicht per adb erreichbar|adb nicht erreichbar|nicht online|nicht erreicht|nicht erreichbar|offline/.test(low))
    return T('Das Gerät ist offline.')+' '+T('Prüfe Strom und WLAN, bei Android außerdem „ADB über WLAN“.');
  if((src&&src.login)||/anmeldung nötig/.test(low))
    return T('Anmeldung abgelaufen')+'. '+T('Melde dich in einem neuen Tab an und speichere danach hier.');
  if(/ung(ü|ue)ltig|nötig|noetig|(name|host|adresse|passwort|feld|text|device) fehlt|unbekannt|zu groß|nicht unterstützt|muss mit/.test(low))
    return T('Ungültige Eingabe.')+' '+T(String(raw).replace(/[.\s]+$/,''))+'. '+T('Prüfe die Felder und versuche es noch einmal.');
  return raw?T('Grund:')+' '+T(String(raw).replace(/[.\s]+$/,''))+'. '+T('Versuche es noch einmal oder prüfe System → Diagnose.')
            :T('Unbekannte Ursache.')+' '+T('Versuche es noch einmal oder prüfe System → Diagnose.');
}
function fehlerText(was,src){ return was+' '+fehlerGrund(src); }
function sentText(n){ return n===1?T('Gesendet an 1 Gerät'):T('Gesendet an {n} Geräte').replace('{n}',n); }
function flashErr(el,was,src){ flash(el,fehlerText(was,src),false); }

async function loadSettings(force){
  if(SECT_SAVING&&force!==true){ SECT_RELOAD=true; return; }   // sectSaveAll laedt am Ende einmal neu
  const r=await fetch('/api/settings'); SET=await r.json(); if(rubric==='overview') renderOverview();
  // Bereiche mit ungespeicherten Aenderungen nicht mit dem Serverstand ueberschreiben
  // (Neuladen nach Sofort-Aktionen wie Klingelton hochladen oder zeitversetzt nach dem Speichern)
  const keep=k=>SECT_DIRTY.has(k);
  const m=SET.miniserver||{};
  if(!keep('ms')){ $('#ms_host').value=m.host||''; $('#ms_user').value=m.user||'';
    $('#ms_port').value=m.port||443; $('#ms_tls').checked=!!m.verify_tls;
    $('#ms_proto').value=['auto','https','http'].includes(m.httpsMode)?m.httpsMode:'auto'; msProtoUi(); }
  $('#ms_pass').placeholder = m.hasPass ? T('Leer lassen, um das Passwort zu behalten') : T('Passwort eingeben');
  // Tatsaechlich laufender Code-Stand - unabhaengig von der Plugin-Version,
  // die LoxBerry anzeigt (die kennt nur plugin.cfg, nicht den Docker-Build).
  // Einziger Weg, ein haengendes Build-Cache-Problem direkt sichtbar zu machen.
  // Version · Commit · Installiert (Commit/Zeit stempelt preroot.sh bei der Installation)
window.SHOWN_VER=window.SHOWN_VER||'';
function loadVersion(){ fetch('/api/version').then(r=>r.json()).then(v=>{ const e=$('#appVersion'); window.SHOWN_VER=v.version||'';
  const bt=v.built?new Date(v.built):null, bts=bt&&!isNaN(bt)?bt.toLocaleString((window.I18N&&I18N.lang)==='de'?'de-DE':'en-GB',{day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit'}):'';
  if(e){ e.innerHTML='<b>'+esc(v.version)+'</b>';   // einzeilig; Commit und Installationszeit nur im title
    e.title='tilebert '+v.version+(v.commit?'\nCommit '+v.commit:'')+(bts?'\nInstalliert '+bts:'')+'\n'+T('GitHub öffnen'); }
  const b=$('#brand'); if(b) b.title='Version '+v.version; }).catch(()=>{}); }
loadVersion();
// Neuere Version im Repo? -> Hinweis ueber der Versionsnummer, fuehrt zur
// LoxBerry-Pluginverwaltung (LoxBerry installiert; gleiche Adresse wie diese Config, Port 80)
// Bei jedem Laden und jedem Seitenwechsel neu fragen (Server puffert 5 min);
// nach dem Update verschwindet die Pille wieder.
function checkUpdate(){ fetch('/api/update').then(r=>r.json()).then(u=>{ const a=$('#appUpdate'); if(!a||!u) return;
  UPD=u; if(rubric==='overview') ovWarnSync();
  if(u.current && window.SHOWN_VER && u.current!==window.SHOWN_VER) loadVersion();   // inzwischen aktualisiert -> Versionsstand neu anzeigen
  if(!u.newer){ a.hidden=true; return; }
  a.href=location.protocol+'//'+location.hostname+'/admin/system/plugininstall.cgi';
  a.innerHTML='<i></i>'+esc(T('Update'))+' '+esc(u.latest);
  a.title=T('Neue Version')+' '+u.latest+' '+T('verfügbar. Installation in der LoxBerry-Pluginverwaltung.');
  a.hidden=false; }).catch(()=>{}); }
window.checkUpdate=checkUpdate; window.loadVersion=loadVersion;   // global: setRubric ruft es bei jedem Seitenwechsel
checkUpdate();
  if(!keep('ic')){ CAMS=(SET.cameras||[]).map(c=>Object.assign({},c)); renderCams(); }
  const box=keep('ic')?null:$('#ic_list');
  { const icc=$('#icCard'); if(icc) icc.classList.toggle('icnone',!(SET.intercoms||[]).length); }   // ohne Tuerstationen nur der Einzeiler
  if(box){
    if(!(SET.intercoms||[]).length){ box.innerHTML='<div class="muted">'+T('Keine Türstationen gefunden. Ist der Miniserver verbunden?')+'</div>'; }
    else {
      box.innerHTML=SET.intercoms.map(ic=>{ const op=IC_OPEN.has(ic.uuid);
        return '<div class="ic icbox xfold'+(op?' open':'')+'" data-uuid="'+esc(ic.uuid)+'">'+
        '<div class="xhd"><button type="button" class="xtg" aria-expanded="'+(op?'true':'false')+'"><i class="sdot'+(ic.url?' on':'')+'"></i><b class="icname">'+esc(ic.name)+'</b>'+
          '<small class="icsum"><span class="ichost">'+esc(ic.url?camHost(ic.url):T('kein Video'))+'</span>'+[ic.sound?T('Ton an'):'', ic.hasCustomSound?T('eigener Klingelton'):'', icRingSum(ic)].filter(Boolean).map(x=>' · '+x).join('')+'</small><span class="chev" aria-hidden="true">›</span></button></div>'+
        '<div class="xbd"><div><div class="icb">'+
        '<div class="field"><label class="lbl">'+T('Video-Adresse (MJPEG)')+'</label><input type="text" class="ic_url" value="'+esc(ic.url)+'" placeholder="http://192.168.1.201/cgi-bin/faststream.jpg?stream=full&fps=8"><div class="hint camhint">'+T('Passwörter werden als •••••• angezeigt. Zum Ändern überschreiben.')+'</div></div>'+
        '<div class="row2"><div class="field"><label class="lbl">'+T('Benutzer')+'</label><input type="text" class="ic_user" value="'+esc(ic.user)+'" autocomplete="off"></div>'+
        '<div class="field"><label class="lbl">'+T('Passwort')+'</label><input type="password" class="ic_pass" autocomplete="new-password" placeholder="'+(ic.hasPass?T('Leer lassen, um das Passwort zu behalten'):'')+'"></div></div>'+
        '<div class="field mt8"><label class="lbl">'+T('Kameraverbindung automatisch erneuern')+'</label>'+
          '<select class="ic_reconnect">'+[[0,T('aus')],[6,T('alle 6 Stunden')],[12,T('alle 12 Stunden')],[24,T('alle 24 Stunden')]]
            .map(o=>'<option value="'+o[0]+'"'+((ic.reconnect||0)===o[0]?' selected':'')+'>'+o[1]+'</option>').join('')+'</select></div>'+
        icRingHTML(ic)+
        '<div class="icsnd">'+
          '<div class="lbl">'+T('Klingelton')+'</div>'+
          '<label class="chk"><input type="checkbox" class="ic_sound"'+(ic.sound?' checked':'')+'>'+
            '<span>'+T('Ton beim Klingeln')+'</span></label>'+
          '<div class="icsndrow">'+
            '<span class="icsndst'+(ic.hasCustomSound?' own':'')+'"><svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/></svg>'+
              '<span class="ic_soundstatus">'+(ic.hasCustomSound?T('Eigene Datei'):T('Standardton (Wecker-Piep)'))+'</span>'+(ic.hasCustomSound?rmBtn('','',false,T('Eigenen Klingelton entfernen'),'ic_soundrm'):'')+'</span>'+
            '<span class="icsndbtns">'+
              '<label class="minibtn icsndup">'+T(ic.hasCustomSound?'Ersetzen…':'Eigene Datei…')+
                '<input type="file" class="ic_soundfile" hidden accept="audio/mpeg,audio/mp3,audio/ogg,audio/wav,audio/mp4,audio/aac,.mp3,.ogg,.wav,.m4a,.aac"></label>'+
              '<button type="button" class="minibtn ic_soundtest">'+T('Klingeln testen')+'</button>'+
            '</span></div>'+
          '<span class="toast ic_soundtoast"></span>'+
          '<p class="hint">'+T('MP3, OGG, WAV, M4A oder AAC, höchstens 5 MB, wird sofort hochgeladen. Der Test läutet auf allen Geräten aus „Klingelt an“; auf ein Panel beschränken: System → Diagnose → Test-Ton.')+'</p>'+
        '</div>'+
        (ic.url?crpHTML(ic):'')+
        '<div class="camfoot"><span class="hint">'+T('Aus Loxone, nicht löschbar')+'</span></div></div></div></div></div>'; }
      ).join('');
      box.querySelectorAll('.ic').forEach(row=>{
        const uuid=row.dataset.uuid;
        xfoldBind(row, IC_OPEN, uuid);
        icRingBind(row);
        { const ur=row.querySelector('.ic_url'), hu=row.querySelector('.ichost');   // Kopf zeigt nur den Host (ohne Zugangsdaten)
          ur.addEventListener('input',()=>{ hu.textContent=camHost(ur.value)||T('kein Video'); }); }
        crpBind(row, SET.intercoms.find(x=>x.uuid===uuid));
        const fi=row.querySelector('.ic_soundfile');
        if(fi) fi.onchange=async()=>{
          const f=fi.files&&fi.files[0]; if(!f) return;
          const st=row.querySelector('.ic_soundstatus');
          if(st) st.textContent=T('Lädt hoch …');
          const fd=new FormData(); fd.append('id',uuid); fd.append('file',f);
          try{
            const r=await fetch('/api/settings/intercom/sound',{method:'POST',body:fd});
            const j=await r.json();
            if(j.ok){ if(st) st.textContent=T('Eigene Datei hochgeladen'); loadSettings(); }
            else { if(st) st.textContent=fehlerText(T('Hochladen fehlgeschlagen.'),j); }
          }catch(e){ if(st) st.textContent=fehlerText(T('Hochladen fehlgeschlagen.'),e); }
        };
        const rm=row.querySelector('.ic_soundrm');
        if(rm) rm.onclick=async()=>{
          if(!(await dlgAsk(T('Eigenen Klingelton entfernen?'),T('Die Datei wird vom Server gelöscht. Danach gilt wieder der Standardton.'),T('Entfernen'),true))) return;
          try{
            await fetch('/api/settings/intercom/sound/delete',{method:'POST',
              headers:{'Content-Type':'application/json'}, body:JSON.stringify({id:uuid})});
          }catch(e){}
          loadSettings();
        };
        const tb=row.querySelector('.ic_soundtest');
        if(tb) tb.onclick=async()=>{
          const tt=row.querySelector('.ic_soundtoast');
          const panel=($('#at_panel')&&$('#at_panel').value)||'';
          tb.disabled=true;
          try{
            const r=await fetch('/api/testring',{method:'POST',headers:{'Content-Type':'application/json'},
              body:JSON.stringify({id:uuid, panel})});
            const j=await r.json();
            if(j.ok){
              if(!j.sent) flash(tt, T('Kein Gerät verbunden. Öffne das Panel zuerst am Gerät.'), false);
              else if(!j.sound) flash(tt, T('Gesendet, aber ohne Ton. Schalte „Ton beim Klingeln“ ein und speichere.'), false);
              else flash(tt, sentText(j.sent)+' ('+T(j.hasCustomSound?'eigene Datei':'Standardton')+', 4 s)', true);
            } else flashErr(tt,T('Klingeln fehlgeschlagen.'),j);
          }catch(e){ flashErr(tt,T('Klingeln fehlgeschlagen.'),e); }
          tb.disabled=false;
        };
      });
    }
  }
  const am=SET.audiometa||{};
  const srv=keep('am')?null:$('#am_servers');
  { const amc=$('#amCard'); if(amc) amc.classList.toggle('amnone',!(am.servers||[]).length); }   // ohne Audioserver nur der Einzeiler
  if(srv){
    // Je erkanntem Audioserver ein Schalter, darunter Adresse und Zustand (verbunden / nicht erreichbar)
    // und ein Feld fuer eine eigene Adresse (leer = Adresse von Loxone, audiometa.addr)
    srv.innerHTML=(am.servers||[]).map(s=>{ const st=String(s.state||'').split(' (')[0];
      return '<div class="amsrv"><label class="apit amrow'+(s.off?' off':'')+'"><input type="checkbox" class="am_srv" data-host="'+esc(s.host)+'"'+(s.off?'':' checked')+'>'+
        '<span><b>'+T('Live-Daten von {n}').replace('{n}',esc(s.name||T('Audioserver')))+'</b><small>'+esc(s.addr||s.host)+
        (st&&st!=='aus'?' · <i style="font-style:normal;color:var('+(st==='verbunden'?'--good':st==='startet'?'--muted':'--crit')+')">'+esc(T(st))+'</i>':'')+'</small></span></label>'+
        (s.uuid?'<div class="field"><label class="lbl">'+T('Adresse')+'</label><input type="text" class="am_addr" data-uuid="'+esc(s.uuid)+'" maxlength="120" spellcheck="false" autocomplete="off" value="'+esc(s.custom||'')+'" placeholder="'+esc(s.loxAddr||'')+'">'+
          '<div class="hint">'+T('leer = von Loxone')+'</div>'+
          (s.resolvable===false&&!s.custom?'<div class="hint amwarn">'+T('Name nicht gefunden. Trage die IP-Adresse ein.')+'</div>':'')+'</div>':'')+'</div>'; }).join('');
    srv.querySelectorAll('.am_srv').forEach(c=>c.onchange=()=>{ c.closest('.apit').classList.toggle('off',!c.checked); });
  }
  // Nachtquelle: Loxone-Betriebsmodus/Baustein | Sonne | feste Uhrzeit
  const nt=SET.night||{}, ntSel=$('#nt_control'), ntSrc=$('#nt_src');
  if(ntSel && ntSrc && !keep('nt')){
    ntSel.innerHTML='<option value="">'+T('Bitte wählen')+'</option>'
      + (nt.options||[]).map(o=>'<option value="'+esc(o.uuid)+'"'+(o.uuid===nt.control?' selected':'')+'>'
          + esc(o.mode?T('Betriebsmodus')+': '+o.name.replace(/^Betriebsmodus: /,''):(o.room?o.room+' · ':'')+o.name+' ('+o.type+')')+'</option>').join('');
    ntSrc.innerHTML=[['loxone','Loxone-Betriebsmodus (oder Baustein)'],['sun','Sonnenuntergang bis Sonnenaufgang'],['clock','Feste Uhrzeit']]
      .map(([v,l])=>'<option value="'+v+'"'+(v===(nt.source||'sun')?' selected':'')+'>'+T(l)+'</option>').join('');
    $('#nt_from').value=nt.from||'22:00'; $('#nt_to').value=nt.to||'06:00';
    ntShow();
  }
  // Kalender & Wetter
  const cal=SET.calendar||{};
  if($('#cal_name')){
    if(!keep('cal')){ $('#cal_name').value=cal.name||'Family';
      if($('#cal_holurl')) $('#cal_holurl').value=cal.holiday_url||'';
      $('#cal_days').value=cal.days||14;
      if($('#cal_svevents')) $('#cal_svevents').value=cal.sv_events||3;
      if($('#cal_colors')) $('#cal_colors').checked=cal.colors!==false; }
    if(!keep('wx')){ $('#wx_om').checked=!!cal.weather_om;
      $('#cal_lat').value=(cal.lat==null?'':cal.lat);
      $('#cal_lon').value=(cal.lon==null?'':cal.lon); }
    const st=cal.status||{};
    // Kalenderliste aus der gespeicherten Config aufbauen; der Status kommt je
    // Quelle ueber ihren Schluessel dazu.
    CAL_PALETTE=cal.palette||CAL_PALETTE;
    CAL_MAX=cal.max_sources||CAL_MAX;
    CAL_STAT={}; (st.cal_sources||[]).forEach(q=>{ if(q&&q.key) CAL_STAT[q.key]=q; });
    // Nur uebernehmen, solange nichts Ungespeichertes in der Liste steht.
    if(!CAL_DIRTY && !keep('cal')){
      CALS=(cal.sources||[]).map(q=>({name:q.name||'',url:q.url||'',color:q.color||'',key:q.key||''}));
    }
    renderCals();
    const cs=$('#cal_status');
    if(cs){
      // Bei einem Aussetzer zeigt das Panel weiter den letzten guten Stand —
      // das muss hier dabeistehen, sonst sieht man einen Fehler und gleichzeitig
      // Termine am Panel und hält eines von beidem für falsch.
      // Ganzer Satz statt zusammengesetzter Fragmente: im Englischen steht die
      // Uhrzeit an anderer Stelle im Satz, und "Uhr." hat dort keine Entsprechung.
      const stale=st.events_stale?'<br><span class="ccmut">'
        +T('Das Panel zeigt weiter den Stand von {zeit} Uhr.').replace('{zeit}',esc(st.events_stale))
        +'</span>':'';
      const qs=st.cal_sources||[], kaputt=qs.filter(q=>q&&q.error).length;
      if(!CALS.length) cs.innerHTML='';
      // Der genaue Fehler steht schon oben beim betroffenen Kalender — hier
      // nur noch, wie viele betroffen sind.
      else if(kaputt) cs.innerHTML='<b class="bad">'
        +T('{n} von {gesamt} Kalendern nicht geladen').replace('{n}',kaputt).replace('{gesamt}',qs.length)
        +'</b> <span class="ccmut">· '+T('Den Grund nennt der jeweilige Kalender.')+'</span>'
        +' · '+(st.cal_count||0)+' '+T('Termine')+stale;
      else if(st.cal_error) cs.innerHTML='<b class="bad">'+T('Fehler:')+'</b> '+rohFehler(st.cal_error,'Kalender nicht geladen. Prüfe die Adresse.')+stale;
      else cs.innerHTML='<b class="ok">'+T('Kalender geladen')+'</b> · '+(st.cal_count||0)+' '+T('Termine')
        +(CALS.length>1?' <span class="ccmut">'+T('aus {n} Kalendern').replace('{n}',CALS.length)+'</span>':'');
    }
    // Auto-Standort vom Miniserver als Platzhalter zeigen (falls keine Koordinaten gesetzt)
    const autoGeo=(cal.ms_lat!=null&&cal.ms_lon!=null);
    if(autoGeo){ $('#cal_lat').placeholder=cal.ms_lat; $('#cal_lon').placeholder=cal.ms_lon; }
    wxRender(cal, st, autoGeo);
  }
}

// Wetterkarte: aktive Quelle mit Zustand, gelieferte Werte, Open-Meteo-Option
// (nur ohne Loxone-Wetterdienst), Sonnenzeiten mit Herkunft.
const WX_VALS=[['temp','Temperatur'],['feels','Gefühlt'],['humidity','Luftfeuchte'],['wind','Wind'],['pressure','Luftdruck'],
  ['rain','Regenmenge'],['cond','Wetterlage'],['hilo','Hoch/Tief'],['hourly','Stundenverlauf'],['days','Vorschau (Tage)'],
  ['radiation','Sonneneinstrahlung'],['pop','Regenwahrscheinlichkeit'],['uv','UV-Index']];
function wxRender(cal, st, autoGeo){
  const ws=$('#cal_wxstatus'); if(!ws) return;
  const lox=!!cal.wx_lox, om=!lox&&!!cal.weather_om;
  $('#wx_omrow').hidden=lox;
  const ok=t=>'<b class="ok">'+t+'</b>', bad=t=>'<b class="bad">'+t+'</b>', mut=t=>'<span class="ccmut">'+t+'</span>';
  const stale=st.weather_stale?' '+mut('· '+T('Das Panel zeigt weiter den Stand von {zeit} Uhr.').replace('{zeit}',esc(st.weather_stale))):'';
  let h;
  if(lox){
    h='<span class="wxname">'+T('Loxone-Wetterdienst')+'</span> ';
    if(st.wx_error) h+=bad(T(st.wx_error))+stale;
    else if(cal.wx_active==='miniserver'&&!st.wx_wait) h+=ok(T('aktiv'));
    else h+=mut(T('wartet auf Daten'));
  } else if(om){
    h='<span class="wxname">Open-Meteo</span> ';
    if(st.wx_error) h+=bad(T('Fehler:'))+' '+rohFehler(st.wx_error,'Wetter nicht geladen. Prüfe die Internetverbindung.')+stale;
    else if(cal.wx_active==='open-meteo') h+=ok(T('aktiv'));
    else if(!autoGeo&&!(cal.lat!=null&&cal.lat!=='')) h+=mut(T('Kein Standort eingetragen.'));
    else h+=mut(T('wartet auf Daten'));
  } else {
    h='<span class="wxname">'+T('Kein Loxone-Wetterdienst')+'</span> '+mut(T('Schalte Open-Meteo ein, um Wetter zu sehen.'));
  }
  ws.innerHTML=h;
  // Gelieferte Werte der aktiven Quelle
  const f=cal.wx_fields||{}, dl=$('#wx_vals'), an=WX_VALS.filter(v=>f[v[0]]), aus=WX_VALS.filter(v=>!f[v[0]]);
  if(dl){ dl.hidden=!an.length;
    dl.innerHTML=an.length?'<dt>'+T('Liefert')+'</dt><dd>'+an.map(v=>esc(T(v[1]))).join(' · ')+'</dd>'
      +(aus.length?'<dt>'+T('Fehlt')+'</dt><dd class="ccmut">'+aus.map(v=>esc(T(v[1]))).join(' · ')+'</dd>':''):''; }
  // Sonnenzeiten: immer ohne Internet
  const sun=cal.sun, se=$('#wx_sun');
  if(se){ const src={miniserver:'vom Miniserver',berechnet:'berechnet aus dem Standort des Miniservers',standort:'berechnet aus deinem Standort',wetter:'aus dem Wetter'};
    se.textContent=sun?T('Sonnenzeiten heute:')+' '+sun.rise+' – '+sun.set+' · '+T(src[sun.src]||''):T('Keine Sonnenzeiten: Standort fehlt.'); }
  const gh=$('#wx_geohint');
  if(gh) gh.textContent=T('Leer: Standort des Miniservers.')
    +(autoGeo?' '+(cal.ms_location?cal.ms_location+' ':'')+'('+cal.ms_lat+' / '+cal.ms_lon+').':'')
    +' '+(lox?T('Gilt für die Sonnenzeiten.'):T('Gilt für Sonnenzeiten und Open-Meteo.'));
}

// Protokoll: Automatisch (Server erkennt TLS/Klartext am Port) | HTTPS | HTTP.
// Zertifikat pruefen gibt es nur mit TLS; Port 80/443 springt beim Wechsel mit.
function msProtoUi(){ const p=$('#ms_proto').value, tls=$('#ms_tls'); tls.disabled=p==='http';
  const l=tls.closest('label'); if(l) l.style.opacity=p==='http'?'.5':''; }
$('#ms_proto').addEventListener('change',()=>{ const p=$('#ms_proto').value, port=$('#ms_port');
  if(p!=='auto'&&(port.value==='80'||port.value==='443'||port.value==='')) port.value=p==='http'?'80':'443';
  msProtoUi(); });
function msProtoText(pr){ return pr&&pr.mode==='auto'&&pr.detected
  ? ' '+T('Erkannt: {p} auf Port {n}.').replace('{p}',pr.https?'HTTPS':'HTTP').replace('{n}',pr.port) : ''; }
async function msSave(force){
  const g0=SECT_GEN.ms||0;
  const proto=$('#ms_proto').value;
  const body={host:$('#ms_host').value.trim(),user:$('#ms_user').value.trim(),
    port:parseInt($('#ms_port').value)||443,verify_tls:$('#ms_tls').checked,
    https:proto==='auto'?'auto':proto==='https'};
  const pw=$('#ms_pass').value; if(pw) body.pass=pw;
  if(force) body.force=true;
  let saved;
  $('#ms_save').disabled=true; $('#ms_force').hidden=true;
  try{
    const r=await fetch('/api/settings/miniserver',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const j=await r.json();
    if(j.ok&&j.connected===false){ saved=true; flash($('#ms_toast'),T('Gespeichert, aber nicht verbunden.')+' '+T(String(j.warning||'').replace(/[.\s]+$/,''))+'.'+msProtoText(j.proto),false); if((SECT_GEN.ms||0)===g0) SECT_DIRTY.delete('ms'); saveInfo(); loadSettings(); }   // gespeichert (nur nicht verbunden)
    else if(j.ok){ flash($('#ms_toast'),T('Verbunden. {n} Bausteine gefunden.').replace('{n}',j.nControls)+msProtoText(j.proto),true); $('#ms_pass').value=''; loadSettings(); metaNachladen(); }
    else if(j.canForce){   // Pruefung fehlgeschlagen: nichts gespeichert, auf Wunsch trotzdem
      flash($('#ms_toast'),T('Nicht gespeichert.')+' '+T(String(j.error||'').replace(/[.\s]+$/,''))+'.'+msProtoText(j.proto),false);
      $('#ms_force').hidden=false;
    }
    else flashErr($('#ms_toast'),T('Verbindung fehlgeschlagen.'),j);
  }catch(e){ flashErr($('#ms_toast'),T('Verbindung fehlgeschlagen.'),e); }
  $('#ms_save').disabled=false;
  return saved;
}
$('#ms_save').onclick=()=>msSave(false);
$('#ms_force').onclick=()=>msSave(true);

// Bildausschnitt einer Tuerstation: Fokuspunkt antippen/ziehen, Zoom, oder
// ganzes Bild. Die Rahmen zeigen, was das Klingel-Popup davon zeigt.
const CRP_FRAMES=[{k:'2',l:'Popup breit',a:2.9},{k:'1',l:'Popup quadratisch',a:1.4},{k:'w',l:'Widget 2 × 1',a:2.5}];
function crpHTML(ic){
  const c=ic.crop, sum=!c?T('Standard (Mitte)'):(c.fit==='contain'?T('ganzes Bild'):T('Fokus')+' '+Math.round(c.x)+' / '+Math.round(c.y)+' %'+(c.z>1?' · '+T('Zoom')+' '+(+c.z).toFixed(1).replace(/\.0$/,'')+'×':''));
  return '<div class="crp"><div class="crphead"><label class="lbl m0">'+T('Bildausschnitt')+'</label><span class="crpsum">'+esc(sum)+'</span>'+
    '<button type="button" class="minibtn crptog">'+T('Bildausschnitt einstellen')+'</button></div><div class="crpbody" hidden>'+
    '<p class="hint" style="margin:0 0 6px">'+T('Tippe oder ziehe ins Bild, um den wichtigen Bereich zu wählen. Die Rahmen zeigen, was davon zu sehen ist.')+'</p>'+
    '<div class="crpbox"><img alt="" class="crpimg">'+CRP_FRAMES.map(f=>'<div class="crpfr f'+f.k+'"><span>'+T(f.l)+'</span></div>').join('')+'<i class="crpdot"></i></div>'+
    '<div class="crpctl"><label class="lbl m0">'+T('Zoom')+'</label><input type="range" class="crpz" min="1" max="3" step="0.05">'+
    '<span class="crpzv"></span>'+
    '<label class="chk m0"><input type="checkbox" class="crpfit"><span>'+T('Ganzes Bild zeigen (nicht beschneiden)')+'</span></label>'+
    '<button type="button" class="minibtn crprst">'+T('Zurücksetzen')+'</button></div>'+
    '<div class="crpbgw"><div class="lbl" style="margin:8px 0 6px">'+T('Freie Ränder füllen')+'</div><div class="crpbg">'+
      '<label class="crpopt"><input type="radio" name="crpbg_'+(ic.uuid||'x')+'" value="card"><span class="crpmini mcard"><i></i></span>'+
        '<b>'+T('Kartenfarbe')+'</b><small>'+T('Einfarbig, passend zum Tab.')+'</small></label>'+
      '<label class="crpopt"><input type="radio" name="crpbg_'+(ic.uuid||'x')+'" value="blur"><span class="crpmini mblur"><em></em><i></i></span>'+
        '<b>'+T('Bild verwischt')+'</b><small>'+T('Das Bild läuft unscharf in die Ränder aus.')+'</small></label>'+
    '</div><p class="hint" style="margin-top:6px">'+T('Auf schwachen Geräten (z. B. Shelly) besser „Kartenfarbe“ wählen.')+'</p></div>'+
    '<p class="hint mt4">'+T('Gilt für Popup, Widget und Kameraansicht.')+'</p></div></div>';
}
function crpBind(row, ic){
  const box=row.querySelector('.crpbox'); if(!box||!ic) return;
  const img=box.querySelector('.crpimg'), dot=box.querySelector('.crpdot'), zr=row.querySelector('.crpz'),
    zv=row.querySelector('.crpzv'), fit=row.querySelector('.crpfit');
  let c=Object.assign({x:50,y:50,z:1,fit:'cover'}, ic.crop||{});
  const A=()=> (img.naturalWidth&&img.naturalHeight)?img.naturalWidth/img.naturalHeight:16/9;
  const paint=()=>{
    box.style.aspectRatio=String(A()); zr.value=c.z; zv.textContent=(+c.z).toFixed(2).replace(/\.?0+$/,'')+'×';
    fit.checked=c.fit==='contain'; zr.disabled=fit.checked; box.classList.toggle('whole',fit.checked);
    const bgw=row.querySelector('.crpbgw'); if(bgw){ bgw.hidden=!fit.checked;
      bgw.querySelectorAll('input[type=radio]').forEach(r=>{ r.checked=r.value===(c.bg==='blur'?'blur':'card'); }); }
    dot.style.left=c.x+'%'; dot.style.top=c.y+'%';
    CRP_FRAMES.forEach(f=>{ const fr=box.querySelector('.crpfr.f'+f.k), a=A(), x=c.x/100, y=c.y/100;
      let fw=1, fh=1;
      if(c.fit==='contain'){ fr.style.cssText='left:0;top:0;width:100%;height:100%'; return; }
      if(f.a>a) fh=a/f.a; else fw=f.a/a;
      let l=(1-fw)*x, t=(1-fh)*y; const z=+c.z||1;
      if(z>1){ const px=l+x*fw, py=t+y*fh; fw/=z; fh/=z; l=px-x*fw; t=py-y*fh; }
      fr.style.cssText='left:'+(l*100)+'%;top:'+(t*100)+'%;width:'+(fw*100)+'%;height:'+(fh*100)+'%'; });
    row._crop=c;
    const sm=row.querySelector('.crpsum'); if(sm) sm.textContent=c.fit==='contain'?T('ganzes Bild'):((c.x===50&&c.y===50&&c.z<=1)?T('Standard (Mitte)'):
      T('Fokus')+' '+Math.round(c.x)+' / '+Math.round(c.y)+' %'+(c.z>1?' · '+T('Zoom')+' '+(+c.z).toFixed(1).replace(/\.0$/,'')+'×':''));
  };
  img.onload=paint;
  // Live-Bild nur, solange der Editor offen ist (immer nur einer): jeder
  // MJPEG-Stream belegt eine der ~6 Browser-Verbindungen zum Server.
  const body=row.querySelector('.crpbody'), tog=row.querySelector('.crptog');
  const close=()=>{ body.hidden=true; img.removeAttribute('src'); tog.textContent=T('Bildausschnitt einstellen'); };
  row._crpClose=close;
  tog.onclick=()=>{ if(!body.hidden){ close(); return; }
    document.querySelectorAll('.ic,.camrow').forEach(r=>{ if(r!==row&&r._crpClose) r._crpClose(); });
    body.hidden=false; tog.textContent=T('Fertig'); img.src='/mjpeg?id='+encodeURIComponent(ic.uuid)+'&_t='+Date.now(); paint(); };
  const at=e=>{ const r=box.getBoundingClientRect(), p=e.touches?e.touches[0]:e;
    c.x=Math.round(Math.max(0,Math.min(100,(p.clientX-r.left)/r.width*100)));
    c.y=Math.round(Math.max(0,Math.min(100,(p.clientY-r.top)/r.height*100))); paint(); };
  let drag=false;
  box.addEventListener('pointerdown',e=>{ drag=true; box.setPointerCapture(e.pointerId); at(e); e.preventDefault(); });
  box.addEventListener('pointermove',e=>{ if(drag) at(e); });
  box.addEventListener('pointerup',()=>{ drag=false; });
  zr.oninput=()=>{ c.z=+zr.value; paint(); };
  fit.onchange=()=>{ c.fit=fit.checked?'contain':'cover'; paint(); };
  row.querySelectorAll('.crpbg input[type=radio]').forEach(r=>{ r.onchange=()=>{ if(r.checked){ c.bg=r.value; paint(); } }; });
  row.querySelector('.crprst').onclick=()=>{ c={x:50,y:50,z:1,fit:'cover'}; paint(); };
  paint();
}
// Weitere Kameras (System → Kameras): je Kamera eine Box wie die Tuerstationen
let CAMS=[];
const CAM_OPEN=new Set();   // aufgeklappte Kamera-Zeilen (neue/leere immer offen)
function camHost(u){ u=String(u||'').trim(); if(!u) return ''; try{ return new URL(/^[a-z][a-z0-9+.-]*:\/\//i.test(u)?u:'http://'+u).host; }catch(e){ return u.replace(/^[a-z][a-z0-9+.-]*:\/\//i,'').split(/[\/?#]/)[0].replace(/^[^@]*@/,''); } }
function camRow(c,i){
  const op=CAM_OPEN.has(i)||!c.url;
  return '<div class="camrow icbox xfold'+(op?' open':'')+'" data-i="'+i+'">'+
    '<div class="xhd"><button type="button" class="xtg" aria-expanded="'+(op?'true':'false')+'"><b class="camhn">'+esc(c.name||T('Kamera')+' '+(i+1))+'</b>'+
      '<small class="camhu">'+esc(camHost(c.url))+'</small>'+'<span class="chev" aria-hidden="true">›</span>'+'</button>'+rmBtn('',c.name||c.url||T('Kamera'),false,T('Kamera „{n}“ entfernen'),'camdel')+'</div>'+
    '<div class="xbd"><div><div class="camb">'+
    '<div class="field"><label class="lbl">'+T('Name')+'</label><input type="text" class="cam_name" maxlength="40" value="'+esc(c.name||'')+'" placeholder="'+T('z. B. Garten')+'"></div>'+
    '<div class="field camurl"><label class="lbl">'+T('Video-Adresse (MJPEG)')+'</label><input type="text" class="cam_url" value="'+esc(c.url||'')+'" placeholder="http://192.168.1.60/mjpg/video.mjpg"><div class="hint camhint">'+T('Passwörter werden als •••••• angezeigt. Zum Ändern überschreiben.')+'</div></div>'+
    '<div class="field"><label class="lbl">'+T('Benutzer')+'</label><input type="text" class="cam_user" value="'+esc(c.user||'')+'" autocomplete="off"></div>'+
    '<div class="field"><label class="lbl">'+T('Passwort')+'</label><input type="password" class="cam_pass" autocomplete="new-password" placeholder="'+(c.hasPass?T('Leer lassen, um das Passwort zu behalten'):'')+'"></div>'+
    (c.id&&c.url?'<div class="camcrop">'+crpHTML({uuid:c.id,crop:c.crop})+'</div>':'')+
    '</div></div></div></div>';
}
function readCams(){ document.querySelectorAll('#cam_list .camrow').forEach(r=>{ const c=CAMS[+r.dataset.i]; if(!c) return;
  c.name=r.querySelector('.cam_name').value.trim(); c.url=r.querySelector('.cam_url').value.trim();
  c.user=r.querySelector('.cam_user').value.trim(); const pw=r.querySelector('.cam_pass').value; if(pw) c.pass=pw;
  if(r._crop) c.crop=r._crop; }); }
function renderCams(){
  const box=$('#cam_list'); if(!box) return;
  box.innerHTML=CAMS.length?CAMS.map(camRow).join(''):leerHtml(T('Noch keine weiteren Kameras.'));
  box.querySelectorAll('.camrow').forEach(r=>{ const c=CAMS[+r.dataset.i]; if(c&&c.id&&c.url) crpBind(r,{uuid:c.id,crop:c.crop});
    xfoldBind(r, CAM_OPEN, +r.dataset.i);
    const nm=r.querySelector('.cam_name'), hn=r.querySelector('.camhn'), ur=r.querySelector('.cam_url'), hu=r.querySelector('.camhu');
    nm.addEventListener('input',()=>{ hn.textContent=nm.value.trim()||T('Kamera')+' '+(+r.dataset.i+1); });
    ur.addEventListener('input',()=>{ hu.textContent=camHost(ur.value); }); });
  box.querySelectorAll('.camdel').forEach(b=>b.onclick=()=>{ readCams(); const i=+b.closest('.camrow').dataset.i, gone=CAMS.splice(i,1)[0]; renderCams();
    snack(T('Kamera „{n}“ entfernt. Wirksam nach dem Speichern.').replace('{n}',gone.name||gone.url||''), ()=>{ readCams(); CAMS.splice(i,0,gone); renderCams(); }); });
}
$('#cam_add').onclick=()=>{ readCams(); CAMS.push({name:'',url:'',user:''}); renderCams();
  const r=[...document.querySelectorAll('#cam_list .camrow')].pop(); if(r) r.querySelector('.cam_name').focus(); };
// "Klingelt an": Alle Wandgeraete (Standard) oder Auswahl. Geraeteliste = konfigurierte + bekannte Geraete.
function icRingDevs(sel){
  const m={}; Object.keys((META&&META.devices)||{}).forEach(n=>{ m[n]={name:n,model:((META.devices[n]||{}).model)||''}; });
  (((LAST_DEVS||{}).devices)||[]).forEach(d=>{ m[d.name]={name:d.name,model:d.model||((d.detected||{}).guess)||''}; });
  (sel||[]).forEach(n=>{ if(!m[n]) m[n]={name:n,model:''}; });
  return devSort(Object.values(m));
}
const icWalls=ic=>!Array.isArray(ic.ringTargets);
function icRingSum(ic){ return icWalls(ic)?'':T('Klingelt an: Auswahl'); }
function icRingDevsHTML(sel){ return icRingDevs(sel).map(d=>'<label class="apit"><input type="checkbox" class="ic_rdev" value="'+esc(d.name)+'"'+(sel.indexOf(d.name)>=0?' checked':'')+'>'+
  '<span>'+esc(d.name)+((d.model==='phone'||d.model==='other')?'<small>'+T('Handy / PC')+'</small>':'')+'</span></label>').join('')
  || leerHtml(T('Noch keine Geräte.')); }
function icRingHTML(ic){ const walls=icWalls(ic), sel=walls?[]:ic.ringTargets, nm='icrm_'+esc(ic.uuid);
  return '<div class="icring"><div class="lbl">'+T('Klingelt an')+'</div>'+
    '<label class="chk"><input type="radio" class="ic_rmode" name="'+nm+'" value="walls"'+(walls?' checked':'')+'><span>'+T('Alle Wandgeräte')+'</span></label>'+
    '<label class="chk"><input type="radio" class="ic_rmode" name="'+nm+'" value="pick"'+(walls?'':' checked')+'><span>'+T('Auswahl')+'</span></label>'+
    '<div class="icrdevs"'+(walls?' hidden':'')+'>'+icRingDevsHTML(sel)+'</div>'+
    '<p class="icrwarn" role="status" hidden>'+T('Klingelt nirgends')+'</p>'+
    '<p class="hint">'+T('Wandgeräte sind alle außer Handy und PC-Browser, auch iPads. Den Ton schaltest du je Gerät ein.')+'</p></div>'; }
function icRingRead(n){ const m=n.querySelector('.ic_rmode:checked');
  return (m&&m.value==='pick')?[...n.querySelectorAll('.ic_rdev:checked')].map(x=>x.value):'walls'; }
function icRingBind(row){
  const sync=()=>{ const pick=icRingRead(row)!=='walls', dv=row.querySelector('.icrdevs'), w=row.querySelector('.icrwarn');
    if(dv) dv.hidden=!pick; if(w) w.hidden=!(pick&&!row.querySelector('.ic_rdev:checked')); };
  const box=row.querySelector('.icring'); if(box&&!box._bound){ box._bound=true; box.addEventListener('change',sync); }
  sync(); }
// Geraeteliste kam nach dem Aufbau: Auswahlfelder nachziehen, gesetzte Haken bleiben
function icRingRefresh(){ document.querySelectorAll('#ic_list .ic[data-uuid]').forEach(row=>{ const dv=row.querySelector('.icrdevs'); if(!dv) return;
  const sel=[...row.querySelectorAll('.ic_rdev:checked')].map(x=>x.value), cnt=row.querySelectorAll('.ic_rdev').length;
  if(icRingDevs(sel).length===cnt) return; dv.innerHTML=icRingDevsHTML(sel); icRingBind(row); }); }
$('#ic_save').onclick=async()=>{
  const intercoms={};
  document.querySelectorAll('.ic[data-uuid]').forEach(n=>{
    const e={url:n.querySelector('.ic_url').value.trim(),user:n.querySelector('.ic_user').value.trim(),
             sound:n.querySelector('.ic_sound').checked,
             ringTargets:icRingRead(n),
             reconnect:+(n.querySelector('.ic_reconnect')||{}).value||0};
    if(n._crop) e.crop=n._crop;
    const p=n.querySelector('.ic_pass').value; if(p)e.pass=p;
    intercoms[n.dataset.uuid]=e;
  });
  try{
    readCams();
    const cameras=CAMS.filter(c=>c.url).map(c=>{ const o={id:c.id||'',name:c.name||'Kamera',url:c.url,user:c.user||''}; if(c.pass) o.pass=c.pass; if(c.crop) o.crop=c.crop; return o; });
    const r=await fetch('/api/settings/intercom',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({intercoms,cameras})});
    const j=await r.json();
    if(j.ok){ flash($('#ic_toast'),T('Gespeichert'),true); loadSettings(); } else flashErr($('#ic_toast'),T('Speichern fehlgeschlagen.'),j);
  }catch(e){ flashErr($('#ic_toast'),T('Speichern fehlgeschlagen.'),e); }
};

function ntClockWarn(){ const w=$('#nt_clockwarn'); if(w) w.hidden=!($('#nt_src').value==='clock' && $('#nt_from').value && $('#nt_from').value===$('#nt_to').value); }
function ntShow(){ const v=$('#nt_src').value; ntClockWarn();
  $('#nt_f_loxone').hidden=v!=='loxone'; $('#nt_f_clock').hidden=v!=='clock'; $('#nt_f_sun').hidden=v!=='sun'; }
$('#nt_src').onchange=ntShow; $('#nt_from').oninput=$('#nt_to').oninput=ntClockWarn;
$('#nt_save').onclick=async()=>{
  const src=$('#nt_src').value;
  if(src==='loxone' && !$('#nt_control').value){ flashErr($('#nt_toast'),T('Bitte einen Betriebsmodus wählen.'),{}); return; }
  if(src==='clock' && (!$('#nt_from').value || !$('#nt_to').value)){ flashErr($('#nt_toast'),T('Bitte Uhrzeit von und bis angeben.'),{}); return; }
  // Rueckfrage im eigenen Dialog; bei Abbruch bleibt die Karte ungespeichert (false fuer sectSaveAll)
  if(src==='clock' && $('#nt_from').value===$('#nt_to').value &&
     !(await dlgAsk(T('Nachtmodus trotzdem speichern?'),T('Nacht ab und Nacht bis sind gleich. Dann ist nie Nacht.'),T('Speichern')))){
    flash($('#nt_toast'),T('Nicht gespeichert.'),false); return false; }
  // Loxone-Auswahl immer mitsenden: bleibt bei Sonne/Uhrzeit gespeichert (Rueckwechsel), wirkt nur bei Loxone
  const body={source:src, control:$('#nt_control').value||'', from:$('#nt_from').value||'', to:$('#nt_to').value||''};
  $('#nt_save').disabled=true;
  try{
    const r=await fetch('/api/settings/night',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const j=await r.json();
    if(j.ok){ flash($('#nt_toast'),T('Gespeichert'),true); loadSettings(); } else flashErr($('#nt_toast'),T('Speichern fehlgeschlagen.'),j);
  }catch(e){ flashErr($('#nt_toast'),T('Speichern fehlgeschlagen.'),e); }
  $('#nt_save').disabled=false;
};
$('#am_save').onclick=async()=>{
  const body={off:[...document.querySelectorAll('#am_servers .am_srv')].filter(c=>!c.checked).map(c=>c.dataset.host),
    addr:Object.fromEntries([...document.querySelectorAll('#am_servers .am_addr')].map(i=>[i.dataset.uuid,i.value.trim()]))};
  $('#am_save').disabled=true;
  try{
    const r=await fetch('/api/settings/audiometa',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const j=await r.json();
    if(j.ok){ flash($('#am_toast'),T('Gespeichert'),true); loadSettings(); } else flashErr($('#am_toast'),T('Speichern fehlgeschlagen.'),j);
  }catch(e){ flashErr($('#am_toast'),T('Speichern fehlgeschlagen.'),e); }
  $('#am_save').disabled=false;
};

