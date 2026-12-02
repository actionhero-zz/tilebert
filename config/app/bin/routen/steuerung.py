"""HTTP: Steuerung aus Loxone (Modus, Neu laden, Seite, Hinweis, Testtoene). Aus webvisu.py verschoben; W = Modulnamen von webvisu."""
from __future__ import annotations

from bausteine import W


async def api_mode(request: W.web.Request) -> W.web.Response:
    """Betriebsmodus-Wechsel von Loxone (virtueller Ausgang). Loxone schickt nur
    den Modusnamen, z.B.  GET /api/mode/gaeste  oder  /api/mode?name=gaeste .
    Die Zuordnung Modus -> Profil je Panel liegt in den Panel-Einstellungen."""
    app: W.App = request.app["app"]
    mode = request.match_info.get("mode", "")
    if not mode:
        mode = request.query.get("name") or request.query.get("mode") or ""
    if not mode and request.method == "POST":
        try:
            d = await request.json()
            mode = str(d.get("name") or d.get("mode") or "")
        except (ValueError, W.aiohttp.ContentTypeError):
            pass
    if not mode:
        return W.web.json_response({"ok": False, "error": "kein Modus angegeben"},
                                 status=400)
    results = await W.switch_mode(app, mode)
    W.log.info("Betriebsmodus '%s' -> %d Panel(s) umgeschaltet", mode, len(results))
    return W.web.json_response({"ok": True, "mode": mode, "switched": results})


async def api_reload(request: W.web.Request) -> W.web.Response:
    """Laedt offene Panels neu (Server -> Browser). Optional ?panel= / ?device=.
    Auch aus Loxone per virtuellem Ausgang nutzbar."""
    app: W.App = request.app["app"]
    d = await W._json_or_empty(request)
    panel, device = W._push_filter(request, d)
    n = await W._push(app, {"t": "reload"}, panel, device)
    return W.web.json_response({"ok": True, "reloaded": n})


async def api_goto(request: W.web.Request) -> W.web.Response:
    """Schickt offene Panels auf eine Seite. ?control=<uuid> (Detailseite) ODER
    ?tab=<favoriten|zentral|raeume|kategorien>. Optional ?panel= / ?device=."""
    app: W.App = request.app["app"]
    d = await W._json_or_empty(request)
    control = str(d.get("control") or d.get("uuid") or request.query.get("control")
                  or request.query.get("uuid") or "").strip()
    tab = str(d.get("tab") or request.query.get("tab") or "").strip()
    if control:
        route = {"view": "control", "id": control}
    elif W._is_tab(tab):
        route = {"view": "tab", "tab": tab}
    else:
        return W.web.json_response({"ok": False, "error": "control oder gueltiges tab noetig"},
                                 status=400)
    panel, device = W._push_filter(request, d)
    n = await W._push(app, {"t": "goto", "route": route}, panel, device)
    app._spawn(W.display_drivers(app, True, device, panel))   # Kiosk-Apps wecken
    return W.web.json_response({"ok": True, "route": route, "sent": n})


async def api_notify(request: W.web.Request) -> W.web.Response:
    """Blendet auf offenen Panels eine kurze Nachricht ein.
    ?text=... [&level=info|warn|crit] [&secs=5] [&panel=|&device=]."""
    app: W.App = request.app["app"]
    d = await W._json_or_empty(request)
    text = str(d.get("text") or request.query.get("text") or "").strip()[:200]
    if not text:
        return W.web.json_response({"ok": False, "error": "text fehlt"}, status=400)
    level = str(d.get("level") or request.query.get("level") or "info").strip()
    if level not in ("info", "warn", "crit"):
        level = "info"
    try:
        secs = int(float(d.get("secs") or request.query.get("secs") or 5))
    except (TypeError, ValueError):
        secs = 5
    secs = max(1, min(60, secs))
    panel, device = W._push_filter(request, d)
    app._spawn(W.display_drivers(app, True, device, panel))   # Kiosk-Apps wecken
    n = await W._push(app, {"t": "notify", "text": text, "level": level, "secs": secs},
                    panel, device)
    return W.web.json_response({"ok": True, "sent": n})


async def api_testtone(request: W.web.Request) -> W.web.Response:
    """Schickt einen kurzen Test-Weckton an die Panel-Browser (zum Pruefen der
    Audio-Ausgabe am Geraet, z.B. YC-41PM). Mit `panel` auf ein Profil begrenzt,
    sonst an alle offenen Visu-Verbindungen. Der Ton wird im Browser per Web
    Audio erzeugt (derselbe Weg wie der echte Weckton)."""
    app: W.App = request.app["app"]
    try:
        d = await request.json()
    except (ValueError, W.aiohttp.ContentTypeError):
        d = {}
    target = str(d.get("panel") or "").strip()
    dev = str(d.get("device") or "").strip()[:60]       # nur dieses Geraet (Geraetedetail)
    n = 0
    for ws, prof in list(app.conn_prof.items()):
        if target and (prof or {}).get("id") != target:
            continue
        if dev and app.conn_dev.get(ws) != dev:
            continue
        if await W._send_or_drop(app, ws, {"t": "testtone"}):
            n += 1
    return W.web.json_response({"ok": True, "sent": n})


async def api_testring(request: W.web.Request) -> W.web.Response:
    """Schickt ein echtes Test-Klingel-Event an die Panel-Browser - Diagnose,
    ob ein hochgeladener Klingelton auf dem jeweiligen Geraet auch wirklich
    abspielt (manche Kiosk-Apps/WebViews auf schwacher Hardware wie dem Shelly
    Wall Display blockieren Autoplay fuer dynamisch erzeugte <audio>-Elemente
    strenger als fuer den synthetischen Weckton). Mit `panel` auf ein Profil
    begrenzt, sonst an alle offenen Visu-Verbindungen. Schickt nach 4s
    automatisch das Aus-Event hinterher, damit der Test nicht endlos klingelt."""
    app: W.App = request.app["app"]
    try:
        d = await request.json()
    except (ValueError, W.aiohttp.ContentTypeError):
        d = {}
    uuid = str(d.get("id") or "").strip()
    if not uuid or uuid not in app.controls or app.controls[uuid].get("type") != "Intercom":
        return W.web.json_response({"ok": False, "error": "unbekannte Intercom"}, status=400)
    target = str(d.get("panel") or "").strip()
    # WICHTIG: denselben Weg wie der echte Klingel-Event-Pfad nehmen (_on_value)
    # - nicht "sound" fest auf True setzen. Sonst wuerde der Test selbst dann
    # Ton abspielen, wenn "Ton bei Klingeln" fuer diese Intercom (noch) gar
    # nicht gespeichert ist, und taeuscht eine funktionierende Konfiguration
    # nur vor.
    ent = app.intercom_cfg.get(uuid)
    snd = bool(ent.get("sound")) if isinstance(ent, dict) else False
    sf = W._sound_file_for(uuid) if snd else None
    sound_url = f"/api/sound?id={uuid}" if sf else None

    async def _send(on: bool) -> int:
        n = 0
        for ws, prof in list(app.conn_prof.items()):
            if target and (prof or {}).get("id") != target:
                continue
            if not app._wants("ring", app.conn_dev.get(ws, ""), prof, uuid):   # Test respektiert "Klingelt an"
                continue
            if await W._send_or_drop(app, ws, {"t": "ring", "id": uuid, "on": on,
                                            "sound": snd, "soundUrl": sound_url}):
                n += 1
        return n

    n = await _send(True)

    async def _stop_after():
        await W.asyncio.sleep(4)
        await _send(False)
    if n:
        app._spawn(_stop_after())
    return W.web.json_response({"ok": True, "sent": n, "sound": snd, "hasCustomSound": sf is not None})
