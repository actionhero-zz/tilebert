"""WebSocket der Panels: Verbindung annehmen, Navigation, Befehle, Geraete-Meldungen.
Aus webvisu verschoben."""
from __future__ import annotations

import asyncio
import json
import os
import time
from typing import TYPE_CHECKING

import dienste.audio
import dienste.geraete
import miniserver
import seiten.ansicht
import seiten.modus
import seiten.tabs
import verteilung
from aiohttp import WSMsgType, web
from gemeinsam import (
    _UID_RE,
    DEVICE_MODELS,
    NEULADEN_STUNDE,
    _clean_devinfo,
    _sound_file_for,
    bg_url,
    log,
    server_clock,
)

if TYPE_CHECKING:
    from app import App


def _ansicht(app: App, route: dict, prof: dict) -> dict:
    """Ansicht rendern. Wirft eine Seite, nicht die Verbindung abreissen lassen (sonst
    Reconnect-Loop): Fehler loggen, Hinweis anzeigen."""
    try:
        return app.render(route, prof)
    except Exception:
        log.exception("render() fehlgeschlagen fuer route %s", route)
        return {"t": "view", "title": "Fehler", "route": {k: v for k, v in route.items() if k != "reihe"},
                "blocks": [{"k": "status", "text": "Diese Ansicht konnte nicht geladen werden."}]}


async def ws_handler(request: web.Request) -> web.WebSocketResponse:
    app: App = request.app["app"]
    ws = web.WebSocketResponse(heartbeat=30)    # halb offene Verbindungen (WLAN weg) nach ~60 s erkennen
    await ws.prepare(request)
    dev = (request.query.get("device", "") or "").strip()[:60]
    uid = (request.query.get("uid", "") or "").strip()
    uid = uid if _UID_RE.match(uid) else ""
    if not dev and uid:
        dev = dienste.geraete.devinfo_name(app, uid)      # bekannt: Name ueber die Geraete-ID (IP egal)
    pid = request.query.get("panel", "")
    # Frisch verbundenes Geraet direkt auf den aktuell laufenden Betriebsmodus
    # setzen (statt der Start-Ansicht aus ?panel=), falls dafuer eine Zuordnung
    # existiert -> ohne Reload-Flackern gleich die richtige Panel-Seite.
    # Gewaehltes Panel (Config oder Geraet) geht vor; Moduszuordnung nur bei auto.
    if dev:
        cfg = app.devices.get(dev) or {}
        if (cfg.get("prefs") or {}).get("panel") in app.panels:
            pid = cfg["prefs"]["panel"]
        elif app.last_mode and cfg.get("auto", True):
            pid = (cfg.get("modes") or {}).get(app.last_mode) or pid
    prof = app.resolve_profile(pid)
    dienste.geraete.migrate_panel_prefs(app, dev, prof.get("id"))
    dienste.geraete.migrate_fx(app, dev, prof.get("id"))
    prof["bigValues"] = dienste.geraete.fx_of(app, dev, prof.get("id"))["bigValues"]   # Werte gross: je Geraet
    dienste.geraete.migrate_ring_targets(app)
    app.conn_prof[ws] = prof
    app.conn_dev[ws] = dev
    kiosk = request.query.get("kiosk", "")
    # Fully auch am Browser-Kennzeichen erkennen (ohne PLUS fehlt oft ?kiosk=fully)
    if not kiosk and "fully" in (request.headers.get("User-Agent") or "").lower():
        kiosk = "fully"
    dienste.geraete.note_kiosk(app, dev, kiosk)
    app.conn_info[ws] = {"dev": dev, "kiosk": kiosk if kiosk in ("fully", "tbview") else "",
                         "ip": request.remote or "", "ts": time.time(),
                         "tok": os.urandom(16).hex()}      # Geraete-Token dieser Verbindung (Einstellungen am Geraet)
    first_tab = prof["tabs"][0] if prof["tabs"] else "favoriten"
    app.conn_route[ws] = {"view": "tab", "tab": first_tab}
    log.info("Panel verbunden: '%s' (Tabs %s, Räume %s, Kategorien %s)", prof["id"],
             prof["tabs"], "alle" if prof["rooms"] is None else len(prof["rooms"]),
             "alle" if prof["cats"] is None else len(prof["cats"]))
    # Display-Einstellungen gehen auch an die Panel-Seite: ohne Agent (Android-Panel,
    # Tablet mit Kiosk-App) schaltet die Seite das Display selbst ab und laedt
    # sich periodisch neu. `agent` sagt ihr, ob ein Agent das uebernimmt.
    # Ab hier alles im try: bricht die Verbindung schon waehrend der ersten
    # Sendungen ab, raeumt finally die eben angelegten Eintraege trotzdem weg.
    try:
        _pm = dienste.geraete.prefs_msg(app, dev, prof["id"])          # wirksame Geraete-Einstellungen (Geraet > Typ > Panel > Global)
        await verteilung._send_or_drop(app, ws, {"t": "theme", "vars": prof["vars"], "tabs": prof["tabs"],
                            "tabMeta": seiten.tabs._tab_meta(app, prof["tabs"], prof), "title": prof["title"],
                            "lang": prof["lang"], "fill": prof["fill"], "split": prof["split"],
                            "phone": prof.get("phone", False),
                            "devBtn": bool(prof.get("devBtn")),
                            "devTok": app.conn_info[ws]["tok"],
                            "scale": dienste.geraete.effective_scale(app, dev),
                            "wake": bool((DEVICE_MODELS.get(((app.devices.get(dev) or {}) if dev else {}).get("model") or "") or {}).get("wake")),
                            # Schwache Panels (Shelly, 2 GB): Kamera als Einzelbilder, keine Glas-Unschaerfe
                            "lite": bool((DEVICE_MODELS.get(((app.devices.get(dev) or {}) if dev else {}).get("model") or "") or {}).get("shelly")),
                            "dpmsOff": _pm["dpmsOff"],
                            "prefs": _pm["prefs"],
                            "reloadHours": seiten.modus.panel_reload(app, prof["id"]),
                            "reloadAt": NEULADEN_STUNDE,   # nachts neu laden, wenn reloadHours fehlt
                            "night": {**_pm["night"], "on": app._night_on},
                            # Gerätetyp (leer = unbekannt): Handys regeln Helligkeit selbst, nachts kein Abdunkeln
                            "devModel": ((app.devices.get(dev) or {}) if dev else {}).get("model") or "",
                            "sensors": _pm["sensors"],
                            "screensaverCam": seiten.tabs._screensaver_cam(app),
                            "camCrop": seiten.tabs.cam_crops(app),
                            "motion": _pm["fx"]["motion"],          # Effekte: je Geraet (s. FX_KEYS)
                            "contrast": _pm["fx"]["contrast"],
                            "sceneLight": _pm["fx"]["sceneLight"],
                            "iconAnim": _pm["fx"]["iconAnim"],
                            "saver": prof.get("saver"),
                            "ambBg": prof.get("ambBg", ""), "ambClock": prof.get("ambClock", ""),
                            "bgImg": bg_url(prof["id"]) if prof.get("ambBg") == "image" else "",
                            "agent": dienste.geraete._has_agent(app, dev),
                            # ?panel=<unbekannt>: Standard wird gezeigt, Panel meldet das sichtbar
                            "missing": pid if (pid and pid not in app.panels) else ""})
        _first = _ansicht(app, app.conn_route[ws], prof)
        await verteilung._send_or_drop(app, ws, _first)
        app._last_sent.setdefault(ws, {})["view"] = _first
        # Player-Pane fordert der Client selbst an (setplayer), sobald ein Tab mit
        # Player-Pane aktiv ist — je Tab eine eigene Zone moeglich.
        # Kalender/Wetter fuer die Uhr-Startseite sofort mitschicken (falls schon geladen)
        if app._front is not None:
            await verteilung._send_or_drop(app, ws, app._front)
        _sv = seiten.tabs.saver_data(app, prof)
        if _sv is not None:
            await verteilung._send_or_drop(app, ws, _sv)
            app._last_sent.setdefault(ws, {})["saver"] = _sv
        _mok = miniserver.ms_ok(app)
        await verteilung._send_or_drop(app, ws, {"t": "ms", "ok": _mok, "since": int(app.ms_down_since * 1000),
                                     "why": "" if _mok else (app.ms_reason or "")})
        await verteilung._send_or_drop(app, ws, {"t": "cmdwatch", "on": app.cmd_watch})
        _sec = {"t": "sec", "u": miniserver.sec_uuids(app)}
        await verteilung._send_or_drop(app, ws, _sec)
        app._last_sent.setdefault(ws, {})["sec"] = _sec
        await verteilung._send_or_drop(app, ws, {"t": "diag", "on": app.diag})
        await verteilung._send_or_drop(app, ws, {"t": "clock", **server_clock()})
        # Klingelt es gerade noch (bell-Impuls steht an), bekommt auch ein neu
        # bzw. wieder verbundenes Panel das Klingeln. Ein Panel, das waehrend des
        # Klingelns schlief, hat sonst das Ende verpasst und klingelt ewig weiter
        # (Panel raeumt beim Verbinden selbst auf, s. ws.onopen).
        for _bu, _cid in app.bell_map.items():
            if app.states.get(_bu) and app._wants("ring", dev, prof, _cid):
                _ent = app.intercom_cfg.get(_cid)
                _snd = bool(_ent.get("sound")) if isinstance(_ent, dict) else False
                _sf = _sound_file_for(_cid) if _snd else None
                await verteilung._send_or_drop(app, ws, {"t": "ring", "id": _cid, "on": True, "sound": _snd,
                                    "soundUrl": (f"/api/sound?id={_cid}" if _sf else None)})
        # Laeuft gerade ein Alarm, zeigt auch ein neu verbundenes Panel das Vollbild
        for _au in app.sec_alarms_active():
            if app.sec_alarm_wanted(prof, _au, dev):
                await verteilung._send_or_drop(app, ws, {**app.sec_alarm_msg(_au, True), "sound": bool(prof.get("alarmTone"))})
        # Ebenso der Wecker (gleiche Regeln wie beim Beginn, s. App._on_value) ...
        if (app.theme.get("ui") or {}).get("alarmsEnabled", True):
            for _su, _wu in app.alarm_map.items():
                if app.states.get(_su) and app._wants("wake", dev, prof, _wu):
                    await verteilung._send_or_drop(app, ws, {"t": "alarm", "id": _wu, "on": True})
        # ... und was waehrend der Trennung geendet hat, raeumt das Panel weg
        await verteilung._send_or_drop(app, ws, app.ereignis_abgleich())
        cmd_q: asyncio.Queue = asyncio.Queue()
        cmd_task = None

        def _echter_stand() -> None:
            """Befehl nicht ausgefuehrt: Ansicht beim naechsten Tick erneut schicken. Regler zeigen
            den gezogenen Wert sofort; ohne neue Ansicht bliebe der falsche Wert stehen."""
            last = app._last_sent.get(ws) or {}
            last.pop("view", None)
            last.pop("saver", None)
            app._mark_dirty()

        async def _cmd_worker() -> None:
            """Fuehrt die Befehle dieses Panels nacheinander aus und quittiert sie."""
            while True:
                data = await cmd_q.get()
                if data is None:                 # Panel getrennt: Rest abgearbeitet, Ende
                    return
                pin = data.get("pin")
                sperre = app._sperre_text(str(data.get("uuid") or ""))
                if sperre:
                    # Gesperrter Baustein (jLocked) nimmt keine Befehle an: nicht
                    # schicken, sondern sagen, warum. gesperrt: die Visu fragt
                    # nicht erneut nach der PIN, die war nicht falsch.
                    if data.get("id") is not None:
                        await verteilung._send_or_drop(app, ws, {"t": "cmdack", "id": data.get("id"), "ok": False})
                    if pin is not None:
                        await verteilung._send_or_drop(app, ws, {"t": "cmdresult", "ok": False, "gesperrt": True})
                    await verteilung._send_or_drop(app, ws, {"t": "notify", "level": "warn", "secs": 4, "text": sperre})
                    _echter_stand()
                    continue
                if pin is None and miniserver.needs_pin(app, str(data.get("uuid") or ""), str(data.get("cmd") or "")):
                    # Gesicherter Baustein ohne PIN (Weg ohne eigene Abfrage): nicht senden, PIN verlangen
                    if data.get("id") is not None:
                        await verteilung._send_or_drop(app, ws, {"t": "cmdack", "id": data.get("id"), "ok": True})
                    await verteilung._send_or_drop(app, ws, {"t": "cmdresult", "ok": False, "needPin": True,
                                                 "uuid": str(data.get("uuid")), "cmd": str(data.get("cmd"))})
                    continue
                code = await app.command(str(data.get("uuid") or ""), str(data.get("cmd") or ""),
                                         None if pin is None else str(pin))
                gesperrt = miniserver.pin_sperre(app, str(data.get("uuid") or ""), str(data.get("cmd") or "")) if pin is not None else 0
                if code != "200":
                    _echter_stand()
                pu = verteilung.push_uuid(app, str(data.get("uuid") or "")) if data.get("cmd") == "pulse" else None
                if pu:                           # Taster: mit Ergebnis in die Historie
                    verteilung.push_record(app, pu, code == "200", dev or "Panel")
                if data.get("id") is not None:
                    # Quittung fuer das Befehls-Monitoring des Panels
                    await verteilung._send_or_drop(app, ws, {"t": "cmdack", "id": data.get("id"), "ok": code == "200"})
                if code == "423" and miniserver.not_permitted(app, str(data.get("uuid") or ""), str(data.get("cmd") or "")):
                    # NFC Code Touch output/<n>: 423 = Benutzer gerade nicht berechtigt (Doku),
                    # kein Fehler und keine falsche PIN -> klare Meldung statt Fehlerhinweis
                    if pin is not None:
                        await verteilung._send_or_drop(app, ws, {"t": "cmdresult", "ok": False, "np": True})
                    await verteilung._send_or_drop(app, ws, {"t": "notify", "level": "warn", "secs": 4,
                                                 "text": "Gerade nicht berechtigt"})
                elif pin is not None and (code is None or (gesperrt and code != "200")):
                    # Keine Antwort oder zu viele Versuche: die PIN war nicht falsch, also nicht erneut fragen
                    await verteilung._send_or_drop(app, ws, {"t": "cmdresult", "ok": False, "gesperrt": True})
                    await verteilung._send_or_drop(app, ws, {"t": "notify", "level": "warn", "secs": 5, "text":
                                        "Befehl nicht ausgeführt – Miniserver antwortet nicht" if code is None
                                        else f"Zu viele falsche PINs. In {gesperrt} min wieder möglich."})
                elif pin is not None:
                    await verteilung._send_or_drop(app, ws, {"t": "cmdresult", "ok": code == "200"})
                elif code != "200" and data.get("uuid") and data.get("cmd"):
                    # Sichtbar machen statt still verschlucken (Details im Log)
                    await verteilung._send_or_drop(app, ws, {"t": "notify", "level": "warn", "secs": 4, "text":
                                        "Befehl nicht ausgeführt – Miniserver antwortet nicht" if code is None
                                        else f"Befehl nicht ausgeführt (Miniserver meldet {code})"})

        async for msg in ws:
            if msg.type != WSMsgType.TEXT:
                continue
            try:
                data = json.loads(msg.data)
            except ValueError:
                continue
            if not isinstance(data, dict):
                continue
            if data.get("t") == "nav" and isinstance(data.get("route"), dict):
                # Reihenfolge der Seite beim Aufruf merken (aktive zuerst); eine
                # reihe vom Client faellt dabei weg
                route = seiten.ansicht.aufruf_route(app, data["route"])
                app.conn_route[ws] = route
                view_msg = _ansicht(app, route, app.conn_prof.get(ws, prof))
                await verteilung._send_or_drop(app, ws, view_msg)
                # Auch die Navigation sendet am Tick vorbei — eintragen, sonst
                # schickt der naechste Tick dieselbe Ansicht ein zweites Mal.
                app._last_sent.setdefault(ws, {})["view"] = view_msg
                # Beim Oeffnen einer AudioZone / Musikauswahl die Zonen-Favoriten
                # aktiv anfordern; das frische Ergebnis wird per broadcaster
                # nachgereicht (roomfav/get befuellt den sourceList-State).
                if route.get("view") in ("control", "sources") and route.get("id"):
                    app._spawn(dienste.audio.prime_favs(app, route["id"]))
            elif data.get("t") == "ping":
                # Lebenszeichen des Panels: es erkennt so eine tote Verbindung.
                # Dazu die Serverzeit, damit falsch gestellte Geraete richtig anzeigen.
                await verteilung._send_or_drop(app, ws, {"t": "pong", "at": data.get("at"), **server_clock()})
            elif data.get("t") == "devinfo" and uid:
                # Steckbrief -> Geraet erkennen/anlegen. Neu benannt: Name an die
                # Panel-Seite, die verbindet sich damit neu (Zoom/Wach-Sperre greifen).
                info = _clean_devinfo(data.get("info"))
                name, _new = dienste.geraete.device_detect(app, uid, dev, info, request.remote or "", request.host or "")
                if name != dev:
                    await verteilung._send_or_drop(app, ws, {"t": "setdevice", "name": name})
            elif data.get("t") == "clog":
                # Diagnose: Ereignis vom Panel (Verbindungsabbruch, JS-Fehler ...)
                if app.diag:
                    log.info("Panel '%s': %s", dev or request.remote or "?", str(data.get("msg") or "")[:500])
            elif data.get("t") == "idle":
                # Panel-Seite ohne Kiosk-JS meldet Leerlauf -> Display ueber Treiber aus
                if dev:
                    app._spawn(dienste.geraete.display_drivers(app, False, dev))
            elif data.get("t") == "cmd":
                # In die Befehls-Warteschlange dieses Panels: Befehle laufen der Reihe
                # nach (schnelle +/- Tipps bleiben in Ordnung), aber die Verbindung
                # bleibt waehrenddessen ansprechbar (Ping, Navigation).
                if cmd_task is None or cmd_task.done():
                    cmd_task = asyncio.create_task(_cmd_worker())
                cmd_q.put_nowait(data)
    finally:
        # Schon angetippte Befehle noch ausfuehren, dann endet die Warteschlange
        if locals().get("cmd_task") is not None:
            cmd_q.put_nowait(None)
        if app.diag:
            log.info("Panel '%s' Verbindung beendet (Close-Code %s)", dev or request.remote or "?", ws.close_code)
        app.drop_conn(ws)
    return ws
