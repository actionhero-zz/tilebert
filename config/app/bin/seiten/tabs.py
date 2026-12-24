"""Seiten: Tabs (Startbelegung, Raster, Titel, Metadaten), Widget-Daten, Ordner, Schnellzeile,
Status-Chips, Energie-, Intercom- und Player-Bloecke, Bildschirmschoner, Kameras, Bausteintyp-Uebersicht. Aus App verschoben; app = App."""
from __future__ import annotations

import re
from urllib.parse import quote

import dienste.audio
import dienste.front
import dienste.statistik
import front_info
from gemeinsam import (
    _FREE_TAB,
    _MULTI_TAB,
    CAM_RECONNECT_HOURS,
    FOLDER_TYPES,
    JAL,
    LIGHT,
    PARTIAL_TYPES,
    QUICK_KINDS,
    SAVER_UUID_TYPES,
    STAT_DEFAULT_RANGE,
    TAB_MAX_ROWS,
    WIDGET_CAM_FPS,
    _apply_order,
    _clean,
    _clean_crop,
    _grid,
    _icon_path_ok,
    _is_layout_tab,
    _is_sentinel,
    _log_exc_limited,
    _tab_base,
    _tab_cells,
    log,
)

import seiten.ansicht
import seiten.zentral


def player_blocks(app, uuid: str):
    """Player-Bloecke (Cover/Titel/Transport/Lautstaerke) einer festen
    AudioZone fuer die linke Split-Player-Region. None, wenn keine gueltige
    Audio-Zone. Der `more`-Block (schwebender ⋮-Button) wird entfernt."""
    c = app.controls.get(uuid or "")
    if not c or c.get("type") not in ("AudioZone", "AudioZoneV2"):
        return None
    try:
        v = seiten.ansicht._view_control_inner(app, uuid)
    except Exception:
        log.exception("player_blocks fehlgeschlagen (%s)", uuid)
        return None
    out = [b for b in (v.get("blocks") or []) if b.get("k") not in ("more", "dhead")]
    # Kopf wie in der Detailansicht (Raum + Zone)
    room = _clean((app.rooms.get(c.get("room")) or {}).get("name"))
    name = _clean(c.get("name"))
    if room and room.casefold() in ((name or "").casefold(), "nicht zugeordnet", "unassigned"):
        room = ""
    return [{"k": "dhead", "room": room, "name": name}] + out


def saver_data(app, prof: dict) -> dict | None:
    """Live-Daten fuer die Screensaver-Belegung eines Profils: Kacheln der
    belegten Bausteine (gleiche Daten wie im Raster) und die Tuerstationen
    (Video + Tuer-Buttons). None, wenn das Profil keine eigene Belegung hat."""
    sv = (prof or {}).get("saver")
    if not sv:
        return None
    out = {"t": "saver", **_widgets_data(app, sv["items"], prof)}
    if sv.get("bar"):
        try:
            out["bar"] = status_data(app, sv["bar"], None)
            for ch in out["bar"].get("chips") or []:   # eigene Symbole je Baustein
                sh = (sv.get("barShow") or {}).get(ch.get("id"))
                if sh and "stext" in ch:             # nur Status-Bausteine
                    ch["smode"], ch["slox"] = sh["mode"], sh["lox"]
                ic = (sv.get("barIcons") or {}).get(ch.get("id"))
                ref = _icon_ref(app, ic) if ic else {}
                if ref:
                    for k in ("icon", "iconUrl"):
                        ch.pop(k, None)
                    ch.update(ref)
        except Exception:
            log.exception("Dashboard-Statusleiste fehlgeschlagen")
    return out


def status_chip(app, uuid: str) -> dict | None:
    c = app.controls.get(uuid)
    if not c:
        return None
    t = c.get("type") or ""
    name = _clean(c.get("name")) or t
    lvl, txt, icon, detail = "ok", "", "info", []
    count = 0                                 # Anzahl fuer die Plakette in der Statusleiste
    if t == "WindowMonitor":
        op, ti, ohne = seiten.zentral._win_counts(app, c, uuid)
        n = op + ti
        # Ohne Meldung: weder gruen noch Warnung - neutral, sonst leuchtet eine leere Batterie dauernd
        lvl, icon = ("hint" if n else "info" if ohne else "ok"), "window"
        count = n
        txt = f"{n} offen" if n else (f"{ohne} {seiten.zentral.OHNE_MELDUNG}" if ohne else "zu")
        # welche Fenster?
        wins = (c.get("details") or {}).get("windows") or []
        for w, bits in zip(wins, seiten.zentral._fenster_bits(app, c)):
            if bits and bits & 6:
                wloc = (_clean((app.rooms.get(w.get("room")) or {}).get("name")) if w.get("room") else "") \
                    or _clean(w.get("installPlace"))
                # "Raum<TAB>Fenster": das Panel setzt den Raum fett davor.
                # "offen" steht schon rechts ("n offen"), nur "gekippt" dazu.
                detail.append((f"{wloc}\t" if wloc else "")
                              + (_clean(w.get('name')) or 'Fenster')
                              + ("" if bits & 4 else " gekippt"))
        detail.sort(key=lambda d: (d.endswith(" gekippt"), d))   # offene vor gekippten, dann nach Raum
    elif t == "Alarm":
        armed, lv = bool(app._state(c, "armed")), app._state(c, "level") or 0
        icon = "shield"
        lvl, txt = ("alarm", "Ausgelöst") if lv else (("info", "Scharf") if armed else
                                                  ("info", "Wird scharf") if seiten.zentral.alarm_wird_scharf(app, c) else ("ok", "Unscharf"))
    elif t == "CentralAlarm":
        mem = [app.controls.get(m.get("uuid")) for m in ((c.get("details") or {}).get("controls") or [])]
        mem = [m for m in mem if m]
        icon = "shield"
        if any(app._state(m, "level") for m in mem):
            lvl, txt = "alarm", "Ausgelöst"
        elif any(app._state(m, "armed") for m in mem):
            lvl, txt = "info", "Scharf"
        elif any(seiten.zentral.alarm_wird_scharf(app, m) for m in mem):
            lvl, txt = "info", "Wird scharf"
        else:
            lvl, txt = "ok", "Unscharf"
    elif t == "SmokeAlarm":
        lv = app._state(c, "level") or 0
        icon = "alarm"
        lvl, txt = ("alarm", "Alarm") if lv else ("ok", "ok")
    elif t == "MailBox":
        mail, pk = bool(app._state(c, "mailReceived")), bool(app._state(c, "packetReceived"))
        icon = "info"
        txt = " · ".join(x for x, f in (("Post", mail), ("Paket", pk)) if f) or "leer"
        lvl = "hint" if (mail or pk) else "ok"
    elif t in ("TextState", "InfoOnlyText"):
        txt = str(app._state(c, "textAndIcon") or app._state(c, "text") or "")
        ic = app._json_state(c, "iconAndColor") if "iconAndColor" in (c.get("states") or {}) else None
        lvl = (app._color_level(ic.get("color")) if isinstance(ic, dict) else None) or "info"
    else:
        it = seiten.ansicht._control_item(app, uuid, None, show_room=False) or {}
        tone = it.get("tone")
        lvl = {"crit": "alarm", "warn": "hint", "good": "ok"}.get(tone) or ("info" if it.get("on") else "ok")
        txt, icon = str(it.get("sublabel") or ""), it.get("icon") or "info"
    ohne_meldung = t == "WindowMonitor" and lvl == "info"
    chip = {"id": uuid, "name": name, "level": lvl, "text": txt[:60], "icon": icon,
            "iconUrl": app._control_icon_url(c), "detail": detail[:6], "count": count,
            **({"ohne": True} if ohne_meldung else {})}
    if t in ("TextState", "InfoOnlyText"):
        # Statusbaustein: Text und Symbol/Farbe der aktiven Zeile, wie vom Miniserver geliefert
        ic = app._json_state(c, "iconAndColor") if "iconAndColor" in (c.get("states") or {}) else None
        ic = ic if isinstance(ic, dict) else {}
        col = str(ic.get("color") or "")
        chip["stext"] = txt[:120]
        chip["sicon"] = app._icon_url(ic["icon"]) if isinstance(ic.get("icon"), str) and _icon_path_ok(ic["icon"]) else None
        chip["scolor"] = col if re.match(r"^#[0-9a-fA-F]{6}$", col) else None
    return chip


# ---- Alarm-Vollbild ----
# Loest eine Alarmanlage oder ein Rauchmelder aus, zeigt jedes Panel, das
# diesen Baustein "sieht", ein Vollbild mit Stumm/Quittieren. Je Panel
# abweichend einstellbar (Profil -> Alarme): alarmPop {uuid: true|false}.
def cam_crops(app) -> dict:
    """Bildausschnitte je Kamera-ID (Intercom-UUID) fuer die Panels."""
    out = {}
    for k, e in app.intercom_cfg.items():
        cr = _clean_crop(e.get("crop")) if isinstance(e, dict) else None
        if cr:
            out[k] = cr
    return out


def _panel_cells(app, prof: dict | None, memo: dict | None = None) -> list:
    """Alle Kacheln/Ordner aller Tabs eines Panels - dieselbe Quelle wie das Rendering (_tab_layout)."""
    key = (prof or {}).get("id", "")
    if memo is not None and key in memo:
        return memo[key]
    cells: list = []
    for tab in (prof or {}).get("tabs") or []:
        if _is_layout_tab(tab):
            try:
                cells += _tab_layout(app, tab, prof)
            except Exception:
                log.exception("Kachelliste fuer Tab %s fehlgeschlagen", tab)
    if memo is not None:
        memo[key] = cells
    return cells


def _panel_has_tile(app, prof: dict | None, uuid: str, memo: dict | None = None) -> bool:
    """Kommt der Baustein im Panel vor? Direkte Kachel, oder ueber eine Raum-/Kategorie-Kachel
    (deren Ansicht filtert wie _view_group). Einzeln ausgeblendete Kacheln zaehlen nicht."""
    if not seiten.ansicht._shown(app, uuid, prof):
        return False
    c = app.controls.get(uuid) or {}
    for it in _panel_cells(app, prof, memo):
        t, u = it.get("type"), it.get("uuid")
        if t == "tile" and u == uuid:
            return True
        if t == "room" and u == c.get("room") and seiten.ansicht._cat_ok(app, uuid, prof):
            return True
        if t == "cat" and u == c.get("cat") and seiten.ansicht._room_ok(app, uuid, prof):
            return True
    return False


def status_data(app, ctls: list, trk: str | None) -> dict:
    chips = [x for x in (status_chip(app, u) for u in ctls) if x]
    worst = max((x["level"] for x in chips if x["level"] != "info"),
                key=lambda v: app._ST_RANK[v], default="ok")
    hints = [x for x in chips if x["level"] == "hint"]
    alarms = [x for x in chips if x["level"] == "alarm"]
    head = ("Alarm" if worst == "alarm" else
            ((f"{len(hints)} Hinweis" if len(hints) == 1 else f"{len(hints)} Hinweise") if worst == "hint" else "Alles ok"))
    lead = (alarms or hints or [None])[0]
    if lead:
        foot = (f"{lead['detail'][0].replace(chr(9), ': ')} · {lead['text']}" if lead["detail"] else f"{lead['name']}: {lead['text']}")
    else:
        foot = "Nichts offen, Haus im Normalbetrieb"
        ohne = next((x for x in chips if x.get("ohne")), None)
        if ohne:                # "Alles ok" waere geraten
            worst, head, foot = "info", "Nicht alles gemeldet", f"{ohne['name']}: {ohne['text']}"
    lines = []
    tc = app.controls.get(trk) if trk else None
    if tc:
        raw = app._text(tc, "entries")
        lines = [e.strip() for e in raw.split("|") if e.strip()][:6]
    return {"level": worst, "head": head, "foot": foot, "chips": chips, "log": lines}


# ---- Schnellstart (Widget "quick") ----
def quick_row(app, uuid: str) -> dict | None:
    """Eine Zeile des Schnellstarts: Name, Raum, Zustand und die Schnellknoepfe
    (b: [{k, cmd, on, stop}]) - nur fuer erlaubte Typen (QUICK_KINDS), sonst None.
    Befehle wie in Kachel und Detailansicht; PIN fragt der Client (secured/{t:'sec'})."""
    c = app.controls.get(uuid)
    kind = QUICK_KINDS.get((c or {}).get("type"))
    if not kind:
        return None
    t, ua = c.get("type"), c.get("uuidAction") or uuid
    st = c.get("states") or {}
    row: dict = {"id": uuid, "name": _clean(c.get("name")), "kind": kind,
                 "room": _clean((app.rooms.get(c.get("room")) or {}).get("name"))}
    if c.get("isSecured"):
        row["secured"] = True

    def b(k, cmd, on=False, stop=False):
        d = {"k": k, "cmd": {"uuid": ua, "cmd": cmd}}
        if on:
            d["on"] = True
        if stop:
            d["stop"] = True
        return d
    if kind == "shade":
        r = JAL.render(app._with_uuid(uuid), app.states)
        up = bool(app.states.get(st.get("up")))
        dn = bool(app.states.get(st.get("down")))
        pct = r.get("pct")
        row["state"] = "–" if pct is None else ("offen" if pct <= 0 else ("zu" if pct >= 100 else f"{pct} % zu"))
        if up or dn:
            row["move"] = "up" if up else "down"
            row["state"] = ("öffnet" if up else "schließt") + ("" if pct is None else f" · {pct} % zu")
        if pct is not None:
            row["pct"] = pct
        row["b"] = [b("up", "stop" if up else "up", up, up), b("down", "stop" if dn else "down", dn, dn)]
    elif kind in ("window", "gate"):
        pct = round((app._state(c, "position") or 0) * 100)
        d = app._state(c, "direction" if kind == "window" else "active") or 0
        try:
            d = int(float(d))
        except (TypeError, ValueError):
            d = 0
        row["pct"] = pct
        row["state"] = ("offen" if pct >= 100 else ("zu" if pct <= 0 else f"{pct} % offen"))
        if d:
            row["move"] = "up" if d > 0 else "down"
            row["state"] = ("öffnet" if d > 0 else "schließt") + f" · {pct} % offen"
        op, cl = ("fullopen", "fullclose") if kind == "window" else ("open", "close")
        # Waehrend der Fahrt stoppen BEIDE Knoepfe (wie die Tor-Detailansicht) - keine direkte Umkehr
        row["b"] = [b("open", "stop" if d else op, d > 0, bool(d)),
                    b("close", "stop" if d else cl, d < 0, bool(d))]
        if kind == "gate":
            row["hold"] = True                # Auf/Zu nur mit 1 s Halten (Stopp waehrend der Fahrt: Tipp)
    elif kind == "light":
        if t == "LightControllerV2":
            cu = app._with_uuid(uuid)
            r = LIGHT.render(cu, app.states)
            off = LIGHT._off_ids(cu, app.states)
            ids = [m.get("id") for m in LIGHT.moods(cu, app.states) if m.get("id") not in off]
            act = LIGHT.active_moods(cu, app.states)
            cur = next((i for i, m in enumerate(ids) if m in act), None)
            row["on"], row["state"] = bool(r["on"]), r["label"] or "Aus"
            mk = lambda m: f"changeTo/{m}"
        else:
            sc = app._lc_scenes(c)
            asc = int(app._state(c, "activeScene") or 0)
            ids = sorted(k for k in sc if k)
            cur = ids.index(asc) if asc in ids else None
            row["on"], row["state"] = asc != 0, (sc.get(asc) or ("Aus" if asc == 0 else f"Szene {asc}"))
            mk = str
        if ids:
            pv = ids[-1 if cur is None else (cur - 1) % len(ids)]
            nx = ids[0 if cur is None else (cur + 1) % len(ids)]
            row["b"] = [b("prev", mk(pv)), b("next", mk(nx))]
    elif kind == "radio":
        det = c.get("details") or {}
        outs = det.get("outputs") or {}
        ao = int(app._state(c, "activeOutput") or 0)
        seq = ([0] if det.get("allOff") else []) + sorted((int(k) for k in outs if str(k).isdigit()))
        row["state"] = outs.get(str(ao)) or (_clean(det.get("allOff")) or "–" if ao == 0 else f"Ausgang {ao}")
        if seq:
            i = seq.index(ao) if ao in seq else None
            pv = seq[-1 if i is None else (i - 1) % len(seq)]
            nx = seq[0 if i is None else (i + 1) % len(seq)]
            cm = lambda k: "reset" if k == 0 else str(k)
            row["b"] = [b("prev", cm(pv)), b("next", cm(nx))]
    elif kind == "switch":
        if t == "TimedSwitch":
            try:
                dd = float(app._state(c, "deactivationDelay") or 0)
            except (TypeError, ValueError):
                dd = 0.0
            on, oncmd = dd != 0, "pulse"
            row["state"] = ("noch %d:%02d" % (int(dd) // 60, int(dd) % 60)) if dd > 0 else ("Ein" if on else "Aus")
        else:
            on, oncmd = bool(app._state(c, "active")), "on"
            row["state"] = "Ein" if on else "Aus"
        row["on"] = on
        row["b"] = [b("off", "off", not on), b("on", oncmd, on)]
    elif kind == "dimmer":
        pos = app._state(c, "position") or 0
        on = pos > 0
        row["on"], row["state"] = on, (f"{round(pos)} %" if on else "Aus")
        row["b"] = [b("off", "off", not on), b("on", "on", on)]
    elif kind == "tap":
        row["state"] = "Taster"
        row["b"] = [b("tap", "pulse")]
    elif kind == "audio":
        ps = app._state(c, "playState")
        playing = ps == 2
        if t == "AudioZoneV2":
            sm = dienste.audio._sonn_for(app, c)
            playing = playing or bool(sm and sm.get("playing"))
        row["on"] = playing
        row["state"] = dienste.audio._audio_wort(app, c)
        row["b"] = [b("pause" if playing else "play", "pause" if playing else "play", playing)]
    return row


def camera_list(app) -> list:
    """Alle Kameras mit Video-URL fuer das Kamera-Widget: zuerst die
    Intercoms aus Loxone, dann die eigenen Kameras (Settings)."""
    out = []
    for u, c in app.controls.items():
        if c.get("type") == "Intercom":
            e = app.intercom_cfg.get(u)
            if (e.get("url") if isinstance(e, dict) else e):
                out.append({"id": u, "name": _clean(c.get("name")) or "Intercom",
                            "src": f"/mjpeg?id={quote(u)}&fps={WIDGET_CAM_FPS}", "reconnectH": _cam_reconnect_h(app, u)})
    for k, e in app.intercom_cfg.items():
        if k.startswith("cam_") and isinstance(e, dict) and e.get("url"):
            out.append({"id": k, "name": str(e.get("name") or "Kamera")[:40],
                        "src": f"/mjpeg?id={quote(k)}&fps={WIDGET_CAM_FPS}", "reconnectH": 0})
    return out


def _widgets_data(app, items: list, prof: dict | None, show_room: bool = True) -> dict:
    """Live-Daten der Raster-Eintraege (Screensaver und Tabs): Kacheln,
    Tuerstationen, Energiefluss, Verlaeufe, Audio, Kameras."""
    tiles, cams, energy, charts, players = {}, {}, {}, {}, {}
    cameras = camera_list(app) if any(it.get("type") == "camera" for it in items) else []
    statuses, quick = {}, {}
    for it in items:
        if it.get("type") == "quick":
            for u in it.get("ctls") or []:
                # wie die Kacheln: auf diesem Panel ausgeblendete Bausteine nicht zeigen
                if u not in quick and u in app.controls and seiten.ansicht._shown(app, u, prof):
                    try:
                        r = quick_row(app, u)
                    except Exception:
                        _log_exc_limited(("quick", u), "Schnellstart-Zeile %s fehlgeschlagen", u)
                        r = None
                    if r:
                        quick[u] = r
        if it.get("type") == "status":
            key = ",".join(it.get("ctls") or []) + "#" + (it.get("trk") or "")
            if key not in statuses:
                try:
                    statuses[key] = status_data(app, it.get("ctls") or [], it.get("trk"))
                except Exception:
                    log.exception("Status-Widget fehlgeschlagen")
    for it in items:
        if it.get("type") in FOLDER_TYPES:
            f = _folder_item(app, it["type"], it.get("uuid"))
            if f:
                # eigenes Aussehen je Raum-/Kategorie-Kachel (Designer im Raster-Editor)
                tiles[it["uuid"]] = seiten.ansicht._apply_tile_style(app, f, it["uuid"], prof)
            continue
        u = it.get("uuid")
        if u not in app.controls:
            continue
        try:
            if it["type"] == "tile":
                # Raum zeigen, wenn Kacheln aus verschiedenen Raeumen
                # gemischt sind (Screensaver, Favoriten, freie Tabs).
                tiles[u] = seiten.ansicht._control_item(app, u, prof, show_room=show_room)
            elif it["type"] == "intercom":
                # Widget wie das Kamera-Widget gebremst (&fps -> LITE 2 Abrufe/s statt bis 4);
                # die Klingel-/Detailansicht (control-View) bleibt ungebremst
                cams[u] = {"name": _clean(app.controls[u].get("name")),
                           "blocks": [({**b, "src": b["src"] + f"&fps={WIDGET_CAM_FPS}"}
                                      if b.get("k") == "video" and "fps=" not in str(b.get("src", "")) else b)
                                      for b in (intercom_blocks(app, u) or [])]}
            elif it["type"] == "energy":
                eb = energy_blocks(app, u)
                if eb is not None:
                    energy[u] = eb
            elif it["type"] == "chart":
                rng = it.get("range") or STAT_DEFAULT_RANGE
                cb = dienste.statistik.chart_blocks(app, u, rng)   # aus dem Cache, Abruf laeuft im Hintergrund
                if cb is not None:
                    charts[u + "|" + rng] = cb
            elif it["type"] == "player":
                pb = player_blocks(app, u)
                if pb is not None:
                    players[u] = pb
        except Exception:
            # Ein fehlerhaftes Widget darf den Rest des Screensavers nicht mitreissen.
            log.exception("Screensaver-Widget %s (%s) fehlgeschlagen", it["type"], u)
    return {"tiles": tiles, "intercoms": cams, "cameras": cameras, "statuses": statuses,
            "energy": energy, "charts": charts, "players": players, "quick": quick}


def _folder_item(app, kind: str, fid) -> dict | None:
    """Raum- bzw. Kategorie-Kachel (Ordner) wie in der Loxone-App: antippen
    oeffnet den Raum/die Kategorie."""
    if kind == "room" and fid in app.rooms:
        r = app.rooms[fid]
        return {"id": fid, "label": _clean(r.get("name")), "icon": "folder",
                "iconUrl": app._icon_url(r.get("image")),
                "on": False, "nav": {"view": "group", "kind": "room", "id": fid}}
    if kind == "cat" and fid in app.cats:
        c = app.cats[fid]
        return {"id": fid, "label": _clean(c.get("name")), "icon": "folder",
                "iconUrl": app._icon_url(c.get("image")), "color": app._cat_color(fid),
                "on": False, "nav": {"view": "group", "kind": "cat", "id": fid}}
    return None


# ---- Tabs mit Kachel-Raster -------------------------------------------
def _tab_seed(app, tab: str, prof: dict | None) -> list:
    """Vorbefuellung eines Tabs in Loxone-Reihenfolge (wie bisher der Tab):
    Favoriten = eigene Auswahl bzw. Loxone-Favoriten, Zentral = Zentral-
    bausteine, Raum/Kategorie = deren Bausteine. Freie Tabs: nichts."""
    to = ((prof or {}).get("tileOrder") or {})
    lay = (((prof or {}).get("layouts") or {}).get(tab) or {})
    pick = lay.get("pick") or None          # eigene Auswahl je Uebersichts-Tab
    tab = _tab_base(tab)
    if tab == "favoriten":
        fav = prof.get("favorites") if prof else None
        if fav is not None:
            return [u for u in fav if u in app.controls and seiten.ansicht._shown(app, u, prof)]
        return [u for u, c in app.controls.items()
                if c.get("isFavorite") and seiten.ansicht._room_ok(app, u, prof) and seiten.ansicht._shown(app, u, prof)]
    if tab == "zentral":
        uu = [u for u, c in app.controls.items()
              if (c.get("type") or "").startswith("Central") and seiten.ansicht._shown(app, u, prof)]
        return _apply_order(uu, to.get("tab:zentral"))
    if tab.startswith("cat:"):
        cu = tab[4:]
        uu = [u for u, c in app.controls.items()
              if c.get("cat") == cu and seiten.ansicht._room_ok(app, u, prof) and seiten.ansicht._shown(app, u, prof)]
        return _apply_order(uu, to.get(f"cat:{cu}"))
    ar = prof.get("rooms") if prof else None
    if tab == "raeume":
        if pick:
            return [ru for ru in pick if ru in app.rooms]
        return _apply_order([ru for ru in app.rooms_with if ar is None or ru in ar], to.get("tab:raeume"))
    if tab == "kategorien":
        if pick:
            return [cu for cu in pick if cu in app.cats]
        ac = prof.get("cats") if prof else None
        if ac is not None:
            cats = [cu for cu in app.cats_with if cu in ac]
        elif ar is not None:
            present = {c.get("cat") for c in app.controls.values() if c.get("room") in ar}
            cats = [cu for cu in app.cats_with if cu in present]
        else:
            cats = list(app.cats_with)
        return _apply_order(cats, to.get("tab:kategorien"))
    if tab.startswith("room:"):
        ru = tab[5:]
        uu = [u for u, c in app.controls.items()
              if c.get("room") == ru and seiten.ansicht._cat_ok(app, u, prof) and seiten.ansicht._shown(app, u, prof)]
        uu = _apply_order(uu, to.get(f"room:{ru}"))
        # Loxone-Standard: im Raum nach Kategorie gruppiert
        rank = {cu: i for i, cu in enumerate(app.cats_with)}
        return sorted(uu, key=lambda u: rank.get(app.controls[u].get("cat"), len(rank)))
    return []


def _tab_layout(app, tab: str, prof: dict | None) -> list:
    """Wirksame Belegung eines Tabs: gespeicherte Eintraege (geloeschte
    Bausteine fallen weg) + alle Bausteine der Vorbefuellung, die weder
    platziert noch bewusst entfernt sind, als 1x1-Kacheln hinten angehaengt
    (so erscheinen auch spaeter in Loxone angelegte Bausteine)."""
    lay = ((prof or {}).get("layouts") or {}).get(tab) or {}
    g = _grid(lay.get("grid"), (prof or {}).get("grid", 3))
    removed = set(lay.get("removed") or [])
    items, taken, placed = [], set(), set()
    seed_type = {"raeume": "room", "kategorien": "cat"}.get(_tab_base(tab), "tile")
    seeds = _tab_seed(app, tab, prof)
    seed_set = set(seeds)
    for it in lay.get("items") or []:
        u = it.get("uuid")
        if it["type"] in SAVER_UUID_TYPES and (u not in app.controls or
                                               (it["type"] == "tile" and not seiten.ansicht._shown(app, u, prof))):
            continue
        # Raum-/Kategorie-Kachel nur, solange Raum/Kategorie existiert und
        # (in der Uebersicht) ausgewaehlt ist
        if it["type"] in FOLDER_TYPES and (u not in (app.rooms if it["type"] == "room" else app.cats)
                                           or (it["type"] == seed_type and u not in seed_set)):
            continue
        items.append(dict(it))
        taken |= _tab_cells(it["x"], it["y"], it["w"], it["h"], g)
        if it["type"] == seed_type:
            placed.add(u)
    pos = (max(cy * g + cx for cx, cy in taken) + 1) if taken else 0
    for u in seeds:
        if u in placed or u in removed:
            continue
        while pos < g * TAB_MAX_ROWS and (pos % g, pos // g) in taken:
            pos += 1
        if pos >= g * TAB_MAX_ROWS:
            break
        x, y = pos % g, pos // g
        items.append({"type": seed_type, "uuid": u, "x": x, "y": y, "w": 1, "h": 1, "auto": True})
        taken.add((x, y))
        pos += 1
    return items


def _tab_title(app, tab: str, prof: dict | None) -> str:
    lbl = (((prof or {}).get("layouts") or {}).get(tab) or {}).get("label")
    if lbl:
        return lbl
    base = _tab_base(tab)
    if base == "favoriten":
        return "Favoriten"
    if base == "zentral":
        return "Zentral"
    if base in ("raeume", "kategorien"):
        return "Räume" if base == "raeume" else "Kategorien"
    if tab.startswith("cat:"):
        return _clean(app.cats.get(tab[4:], {}).get("name")) or "Kategorie"
    if tab.startswith("room:"):
        return _clean(app.rooms.get(tab[5:], {}).get("name")) or "Raum"
    return "Tab"


def _cam_reconnect_h(app, uuid: str) -> int:
    """Automatischer Neuaufbau des Kamera-Streams alle N Stunden (0 = aus),
    je Intercom in den Settings gewaehlt. Das Panel laedt den Stream dann
    komplett neu - der Server baut dabei auch die Verbindung zur Kamera neu auf."""
    ent = app.intercom_cfg.get(uuid)
    try:
        h = int(ent.get("reconnect") or 0) if isinstance(ent, dict) else 0
    except (TypeError, ValueError):
        return 0
    return h if h in CAM_RECONNECT_HOURS else 0


def intercom_blocks(app, uuid: str):
    """Volle Intercom-Ansicht (Video + Tuer-/Ausgang-Buttons + Klingel-Banner)
    einer Intercom-UUID fuer die Kamera-Pane. Gleiche Bloecke wie die
    Detailansicht -> das Bild wird wie beim Baustein direkt geladen (robust,
    auch wo ein nacktes MJPEG-<img> nicht anzeigt). None, wenn kein Intercom."""
    c = app.controls.get(uuid or "")
    if not c or c.get("type") != "Intercom":
        return None
    try:
        v = seiten.ansicht._view_control_inner(app, uuid)
    except Exception:
        log.exception("intercom_blocks fehlgeschlagen (%s)", uuid)
        return None
    return [b for b in (v.get("blocks") or []) if b.get("k") != "more"]


def _screensaver_cam(app) -> dict | None:
    """Intercom-Livebild fuer den Screensaver ("Fenster zur Aussenwelt"):
    nur wenn kein iCal-Kalender genutzt wird (Settings -> Kalender & Wetter)
    UND dort eine Intercom mit gesetzter Video-URL dafuer ausgewaehlt ist.
    None = aus (das Panel zeigt dann wie bisher nur Uhr/Wetter/Kalender)."""
    if front_info.calendar_sources(app.calendar_cfg or {}):
        return None
    uuid = (app.calendar_cfg or {}).get("screensaverIntercom") or ""
    if not uuid:
        return None
    c = app.controls.get(uuid)
    if not c or c.get("type") != "Intercom":
        return None
    ent = app.intercom_cfg.get(uuid)
    has_url = bool(ent.get("url") if isinstance(ent, dict) else ent)
    if not has_url:
        return None
    return {"uuid": uuid, "name": _clean(c.get("name")), "reconnectH": _cam_reconnect_h(app, uuid)}


def _efm_soc(app, nd: dict, efm: dict) -> float | None:
    """Ladestand (0..100 %) eines Speicherknotens: Zaehler am Knoten (ctrlUuid, Meter vom Typ
    storage, State storage). Mit Prozent-Format ist der Wert schon der Ladestand, sonst der Inhalt
    (storageMax = 100 %). Rueckfall Ssoc (ganze Anlage) nur bei einem einzigen Speicher.
    None = unbekannt. (Idee: LoxPanel, kriga88)"""
    def zahl(c, name):
        v = app._num(app._state(c, name))
        return None if v is None or _is_sentinel(v) else v

    def speicher(nodes, tiefe=0):
        return sum((_efm_typ(k) == "storage") + (speicher(k.get("nodes"), tiefe + 1) if tiefe < _EFM_TIEFE else 0)
                   for _, k in app._named_items(nodes))
    soc, m = None, app.controls.get(nd.get("ctrlUuid") or "") or {}
    if m.get("type") == "Meter":
        det, v = m.get("details") or {}, zahl(m, "storage")
        smax = app._num(det.get("storageMax")) or 0
        if v is not None and "%%" in str(det.get("storageFormat") or ""):
            soc = v
        elif v is not None and smax > 0:
            soc = v / smax * 100
    if soc is None and speicher((efm.get("details") or {}).get("nodes")) == 1:
        soc = zahl(efm, "Ssoc")
    return None if soc is None else max(0.0, min(100.0, soc))


_EFM_TIEFE = 6   # Gruppen in Gruppen: Schutz vor Endlosschleifen


def _efm_typ(nd: dict) -> str:
    t = str(nd.get("nodeType") or "").lower()
    return "storage" if t == "battery" else t


def _efm_last(typ: str, w: float) -> float:
    """Leistung als Last: Bei Erzeuger, Speicher und Netz heisst positiv "liefert", bei Verbraucher,
    Wallbox und Gruppe "verbraucht" (Structure File 17.0, S. 64). Nur so darf addiert werden."""
    return -w if typ in ("production", "storage", "grid") else w


def _efm_watt(app, nd: dict, to_w: float, tiefe: int = 0) -> float | None:
    """Leistung eines Unterknotens in W (Vorzeichen seines Typs): eigener Zaehler, sonst Summe der
    Kinder als Last. Fehlt ein Kind, ist die Summe unbekannt (None), keine zu kleine Zahl."""
    m = app.controls.get(nd.get("ctrlUuid") or "")
    if m:
        v = app._num(app._state(m, "actual"))
        if v is not None and not _is_sentinel(v):
            fmt = str((m.get("details") or {}).get("actualFormat") or "").lower()
            return v * (1000.0 if "kw" in fmt else (1.0 if "w" in fmt else to_w))
    kinder = [(_efm_typ(k), _efm_watt(app, k, to_w, tiefe + 1)) for _, k in app._named_items(nd.get("nodes"))] if tiefe < _EFM_TIEFE else []
    if not kinder or any(w is None for _, w in kinder):
        return None
    return _efm_last(_efm_typ(nd), sum(_efm_last(typ, w) for typ, w in kinder))


def _efm_art(nt, v):
    """Richtung (flow: in/out/None) UND Farbe/Rolle (kind) je Knoten aus
    Loxone-nodeType + Vorzeichen:
      kind "prod" = Quelle, gruen  (PV/Production; Netz-Einspeisung; Speicher entladen)
      kind "grid" = Netzbezug, ROT (Netz liefert Strom ins Haus)
      kind "load" = Verbraucher, orange (Load/Group; Speicher laden)
      kind "idle" = 0 W, grau
    PV/Production ist immer Quelle (kann nie beziehen). Netz: Bezug (v>0)
    rein/rot, Einspeisung (v<0) raus/gruen. Speicher wie das Netz aus
    Sicht des Hauses: entladen (v>0) rein/gruen, laden (v<0) raus/orange."""
    ntl = (nt or "").lower()
    if not v or abs(v) < 0.5:   # steht als "0 W" da, also auch kein Fluss
        return (None, "idle")
    if ntl == "production":
        return ("in", "prod")
    if ntl == "grid":
        return ("in", "grid") if v > 0 else ("out", "prod")
    if ntl in ("storage", "battery"):
        return ("in", "prod") if v > 0 else ("out", "load")
    return ("out", "load") if v > 0 else ("in", "prod")


def _efm_ziel(app, nd: dict) -> dict:
    """{"ziel": Route} zum Baustein hinter einem Knoten (Zaehler, ctrlUuid), {} wenn es keinen gibt."""
    u = nd.get("ctrlUuid") if isinstance(nd, dict) else None
    return {"ziel": {"view": "control", "id": u}} if u and u in app.controls else {}


def _efm_wert(c: dict, nd: dict, i: int) -> str:
    """State-Name mit dem Wert eines obersten Knotens: laut Loxone actualEfmState, sonst der Platz."""
    s = nd.get("actualEfmState")
    return s if isinstance(s, str) and s in (c.get("states") or {}) else f"actual{i}"


def energy_gruppe(app, uuid: str, pfad: list) -> dict | None:
    """Inhalt einer Gruppe des Energieflusses (pfad = Knoten-IDs von aussen nach innen), wie in der
    Loxone-App: {"namen", "w", "flow", "nodes"}. Alle Kinder in der Reihenfolge der Loxone
    Config, ohne Wert mit w=None. Mit rest=true zusaetzlich der nicht gemessene Teil. None = gibt es nicht."""
    c = app.controls.get(uuid or "") or {}
    det = c.get("details") or {}
    if c.get("type") != "EFM" or not pfad:
        return None
    to_w = 1000.0 if "kw" in str(det.get("actualFormat") or "%.2f kW").lower() else 1.0
    nodes, namen, w, nd = det.get("nodes"), [], None, {}
    for tiefe, nid in enumerate(pfad[:_EFM_TIEFE]):
        for i, (label, k) in enumerate(app._named_items(nodes)):
            if str(k.get("uuid") or "") == str(nid) and app._named_items(k.get("nodes")):
                break
        else:
            return None
        if tiefe == 0:
            v = app._num(app._state(c, _efm_wert(c, k, i)))
            w = v * to_w if v is not None and not _is_sentinel(v) else None
        else:
            w = _efm_watt(app, k, to_w)
        nd, nodes = k, k.get("nodes")
        namen.append(label)
    out, last = [], 0.0
    for label, k in app._named_items(nodes):
        kw = _efm_watt(app, k, to_w)
        flow, kind = _efm_art(k.get("nodeType"), kw)
        n = {"name": label, "icon": "load", "iconUrl": app._node_icon_url(k),
             "w": abs(kw) if kw is not None else None, "flow": flow, "kind": kind, **_efm_ziel(app, k)}
        if _efm_typ(k) == "storage" and (soc := _efm_soc(app, k, c)) is not None:
            n["soc"] = soc
        if k.get("uuid") and len(pfad) < _EFM_TIEFE and app._named_items(k.get("nodes")):
            n["nav"] = {"view": "control", "id": uuid, "gruppe": [*map(str, pfad), str(k["uuid"])]}
        last = None if last is None or kw is None else last + _efm_last(_efm_typ(k), kw)
        out.append(n)
    if nd.get("rest"):   # immer zeigen (sonst springt die Seite bei Zaehlerausfall), unbekannt als "–"
        r = _efm_last(_efm_typ(nd), w) - last if w is not None and last is not None else None
        r = 0.0 if r is not None and abs(r) < 1 else r   # Rundung der Zaehler ist kein Rest
        flow, kind = _efm_art("load", r)
        out.append({"name": _clean(nd.get("restName")) or "Rest", "icon": "load", "iconUrl": None, "w": abs(r) if r is not None else None, "flow": flow, "kind": kind})
    return {"namen": namen, "w": abs(w) if w is not None else None,
            "flow": _efm_art(nd.get("nodeType"), w)[0], "nodes": out}


def energy_blocks(app, uuid: str, max_cons: int = 6):
    """Energiefluss-Daten (Radial, Loxone-Standard) einer EFM/EnergyManager2-
    Kachel fuers Panel. EFM: genau die in der Loxone-Config angelegten Knoten
    (actual0..5, Name UND Icon vom Miniserver) – das ist wie in der Loxone-App
    die vollstaendige Liste inkl. PV/Netz/Speicher, daher KEINE zusaetzlichen
    Summen-Knoten (sonst Dopplung). EnergyManager2 (oder EFM ohne eigene
    Knoten): Summen-Knoten aus Ppwr/Gpwr/Spwr. 0-W-Knoten werden mitgezeigt
    (grau/inaktiv); nur nicht existierende (kein State) entfallen. Leistung in
    WATT, Flussrichtung fuers Diagramm. None bei ungueltiger Kachel. Reine
    Anzeige, keine Steuerung. max_cons = Loxones Grenze (actual0..5, max. 6).

    Vorzeichen wie bei Loxone aus Sicht des Hauses (siehe _flow_text):
    Gpwr>0 = Netzbezug (rein), <0 = Einspeisung (raus); Spwr>0 = Speicher
    entlaedt (rein), <0 = laedt (raus); Ppwr = Erzeugung (rein). Dasselbe
    gilt fuer EFM-Knoten mit nodeType Storage. flow: "in" = zur Mitte
    (gruen), "out" = nach aussen (orange), None = 0/inaktiv (grau)."""
    c = app.controls.get(uuid or "")
    if not c or c.get("type") not in ("EFM", "EnergyManager2"):
        return None
    det = c.get("details") or {}
    fmt = det.get("actualFormat") or "%.2f kW"
    to_w = 1000.0 if "kw" in fmt.lower() else 1.0   # States meist in kW -> Watt

    def watt(key):
        v = app._state(c, key)
        try:
            v = float(v)
        except (TypeError, ValueError):
            return None
        if _is_sentinel(v):   # Sentinel/Int-Ueberlauf aus Loxone -> Fehlwert (Panel zeigt "–")
            return None
        return v * to_w

    classify = _efm_art

    pv = watt("Ppwr")                       # Erzeugung
    g = watt("Gpwr")                        # Netz: >0 Bezug (rein), <0 Einspeisung (raus)
    sp = watt("Spwr")                       # Speicher: >0 entlaedt (rein), <0 laedt (raus)
    try:
        soc = float(app._state(c, "Ssoc"))
        if _is_sentinel(soc):
            soc = None
    except (TypeError, ValueError):
        soc = None

    def agg_nodes():
        """Feste Summen-Knoten (PV/Netz/Speicher) aus Ppwr/Gpwr/Spwr – fuer
        EnergyManager2 und als Rueckfall, wenn ein EFM keine eigenen Knoten hat."""
        def mk(name, icon, val, nt, extra=None):
            fl, kd = classify(nt, val)
            n = {"name": name, "icon": icon, "role": nt, "w": (abs(val) if val else 0.0) if val is not None else None,
                 "flow": fl, "kind": kd}
            if extra:
                n.update(extra)
            return n
        # Reihenfolge wie in der Loxone-App (im Uhrzeigersinn ab oben):
        # Netz, Speicher, PV
        ns = [mk("Netz", "grid", g, "grid")]
        if soc is not None or (sp not in (None, 0.0)):
            ns.append(mk("Speicher", "battery", sp, "storage",
                         {"soc": max(0.0, min(100.0, soc))} if soc is not None else None))
        ns.append(mk("PV", "pv", pv, "production"))
        return ns

    # EFM: die actual0..5-Knoten SIND – wie in der Loxone-App – die vollstaendige
    # Liste (inkl. PV/Netz/Speicher, falls dort angelegt). Daher KEINE
    # zusaetzlichen Summen-Knoten oben drauf (sonst Dopplung). Name, Icon UND
    # Rolle (nodeType) kommen vom Miniserver; 0-W-Knoten bleiben (grau).
    def bilanz():
        """Hausverbrauch aus der Energiebilanz (Sicht des Hauses: was
        hereinkommt, wird verbraucht) = Erzeugung + Netz + Speicher. Ohne
        Netzwert unbekannt (None), ebenso solange PV oder Speicher angelegt
        sind, aber noch keinen Wert haben. Fehlt der State ganz (beim EM2
        auch HasSpwr false), hat die Anlage keinen: Beitrag 0."""
        if g is None:
            return None
        summe = g
        for key, val, da in (("Ppwr", pv, True), ("Spwr", sp, det.get("HasSpwr", True))):
            if not da or key not in (c.get("states") or {}):
                continue
            if val is None:
                return None
            summe += val
        return max(0.0, summe)

    cons = []
    rang = {}          # id(Knoten) -> Platz im Kreis (Netz, Speicher, Erzeuger, Rest)
    prod_sum = cons_sum = 0.0
    hat_verbraucher = False
    if c.get("type") == "EFM":
        for i, (label, nd) in enumerate(app._named_items(det.get("nodes"))[:max_cons]):
            wert = _efm_wert(c, nd, i)
            v = watt(wert)
            if v is None and app._state(c, wert) is None:
                continue
            nt = nd.get("nodeType") if isinstance(nd, dict) else None
            flow, kind = classify(nt, v)
            ntl = (nt or "").lower()
            cons.append({"name": label or f"Knoten {i + 1}", "icon": "load",
                         "role": _efm_typ(nd) if ntl in ("grid", "storage", "battery", "production") else "load",
                         "iconUrl": app._node_icon_url(nd),
                         "w": abs(v) if v is not None else None, "flow": flow, "kind": kind, **_efm_ziel(app, nd)})
            if isinstance(nd, dict):
                if ntl in ("storage", "battery") and (ks := _efm_soc(app, nd, c)) is not None:
                    cons[-1]["soc"] = ks
                if nd.get("uuid") and app._named_items(nd.get("nodes")):   # Gruppe: eigene Seite (energy_gruppe)
                    cons[-1]["nav"] = {"view": "control", "id": uuid, "gruppe": [str(nd["uuid"])]}
            if v is None:   # Fehlwert: Knoten bleibt, Wert "–"
                rang[id(cons[-1])] = {"grid": 0, "storage": 1, "battery": 1, "production": 2}.get(ntl, 3)
                continue
            rang[id(cons[-1])] = {"grid": 0, "storage": 1, "battery": 1,
                                  "production": 2}.get(ntl, 3)
            if ntl == "production":
                prod_sum += abs(v)
            elif ntl in ("load", "group"):
                hat_verbraucher = True
                if v > 0:
                    cons_sum += abs(v)
    if cons:
        cons.sort(key=lambda n: (n["flow"] is None, -(n["w"] or 0)))   # aktiv zuerst, 0 W ans Ende
        # Anordnung wie die Loxone-App: das Panel setzt Knoten i im Uhrzeigersinn
        # ab oben -> Netz oben, dann Speicher, Erzeuger (rechts), danach Haus und
        # die uebrigen Verbraucher (links). Stabil: Rest bleibt wie oben sortiert.
        cons.sort(key=lambda n: rang.get(id(n), 3))
        nodes = cons
        prod_total = prod_sum or (abs(pv) if pv else 0.0)
        # gemessene Verbraucher-Knoten, sonst die Bilanz
        cons_total = cons_sum if hat_verbraucher else bilanz()
    else:
        nodes = agg_nodes()   # EM2 oder EFM ohne eigene Knoten
        prod_total = abs(pv) if pv else 0.0
        cons_total = bilanz()
    return {"control": uuid, "name": _clean(c.get("name")) or "Energiefluss",
            "nodes": nodes,
            "totals": {"prod": prod_total, "cons": cons_total, "grid": g or 0.0}}


def _icon_ref(app, ic) -> dict:
    """Symbol-Referenz (Konfigurator) -> {icon}|{iconUrl} fuers Panel."""
    s = ic.get("src") if isinstance(ic, dict) else None
    if s == "builtin" and ic.get("id"):
        return {"icon": ic["id"]}
    if s == "loxone" and ic.get("p"):
        u = app._icon_url(ic["p"])
        return {"iconUrl": u} if u else {}
    if s == "loxlib" and ic.get("name"):
        return {"iconUrl": "/loxlib?n=" + quote(str(ic["name"]))}
    return {}


def _tab_meta(app, tab_keys, prof: dict | None = None) -> dict:
    """Label + Symbol je Tab. Eigene Symbole (tabIcons) gehen vor; sonst Raum-/
    Kategorie-Symbol aus Loxone, die Standard-Tabs kennt das Frontend selbst."""
    meta = {}
    own = ((prof or {}).get("tabIcons") or {})
    for t in tab_keys or []:
        meta.update(_tab_meta_one(app, t, prof))
        if t in own:
            ref = _icon_ref(app, own[t])
            if ref:
                m = meta.setdefault(t, {"label": _tab_title(app, t, prof) if _is_layout_tab(t) else ""})
                m.pop("iconUrl", None)
                m.update(ref)
    return meta


def _tab_meta_one(app, t, prof: dict | None) -> dict:
    """Standard-Label/-Symbol eines Tabs (freier Tab, Kategorie, Raum)."""
    if not isinstance(t, str):
        return {}
    if _FREE_TAB.match(t) or _MULTI_TAB.match(t):
        return {t: {"label": _tab_title(app, t, prof), "iconUrl": ""}}
    if t.startswith("cat:"):
        cat = app.cats.get(t[4:], {})
        return {t: {"label": _clean(cat.get("name")) or "Kategorie",
                    "iconUrl": app._icon_url(cat.get("image")) or ""}}
    if t.startswith("room:"):
        room = app.rooms.get(t[5:], {})
        return {t: {"label": _clean(room.get("name")) or "Raum",
                    "iconUrl": app._icon_url(room.get("image")) or ""}}
    return {}


def types_overview(app) -> dict:
    """Diagnose fuer /api/types: alle Bausteintypen der geladenen Anlage mit
    Anzahl, Beispielnamen, Unterstuetzungsstatus (full / partial / none),
    den State-Namen und details-Schluesseln je Typ, dazu die Liste der
    Controls, die als tote Kachel enden. Der Status wird nicht aus einer
    Liste geraten, sondern aus dem Rendering: `_control_item()` liefert
    fuer unterstuetzte Typen nav, cmd, controls oder sublabel."""
    types: dict[str, dict] = {}
    for uuid, c in app.controls.items():
        t = str(c.get("type") or "?")
        e = types.setdefault(t, {"type": t, "count": 0, "examples": [], "states": set(),
                                 "details": set(), "supported": False, "controls": []})
        e["count"] += 1
        name = _clean(c.get("name"))
        if name and len(e["examples"]) < 3:
            e["examples"].append(name)
        e["states"].update(k for k in (c.get("states") or {}) if isinstance(k, str))
        e["details"].update(k for k in (c.get("details") or {}) if isinstance(k, str))
        room = _clean((app.rooms.get(c.get("room")) or {}).get("name"))
        e["controls"].append({"uuid": uuid, "name": name, "room": room})
        if not e["supported"]:
            try:
                it = seiten.ansicht._control_item_build(app, uuid)   # ungeschuetzt: Ersatzkachel zaehlt nicht als Unterstuetzung
            except Exception as err:  # Diagnose darf nie an einem Baustein scheitern
                log.warning("types_overview: %s (%s): %s", name, t, err)
                it = {}
            if not it.get("unbekannt") and any(k in it for k in ("nav", "cmd", "controls", "sublabel")):
                e["supported"] = True
    out, dead = [], []
    for t in sorted(types, key=str.lower):
        e = types[t]
        status = "none" if not e["supported"] else ("partial" if t in PARTIAL_TYPES else "full")
        if status == "none":
            dead.extend({**ctl, "type": t} for ctl in e["controls"])
        out.append({"type": t, "status": status, "count": e["count"], "examples": e["examples"],
                    "states": sorted(e["states"]), "details": sorted(e["details"])})
    counts = {s: sum(1 for e in out if e["status"] == s) for s in ("full", "partial", "none")}
    # Diagnose Energiefluss: rohe Knotenstruktur + aktuelle Werte je EFM/EM2.
    # Damit laesst sich die Rolle/Richtung je Knoten belegen (statt raten).
    energy = []
    for uuid, c in app.controls.items():
        if c.get("type") in ("EFM", "EnergyManager2"):
            det = c.get("details") or {}
            energy.append({
                "uuid": uuid, "name": _clean(c.get("name")), "type": c.get("type"),
                "actualFormat": det.get("actualFormat"), "storageFormat": det.get("storageFormat"),
                "Ppwr": app._state(c, "Ppwr"), "Gpwr": app._state(c, "Gpwr"),
                "Spwr": app._state(c, "Spwr"), "Ssoc": app._state(c, "Ssoc"),
                "nodes": det.get("nodes"),
                "actuals": {f"actual{i}": app._state(c, f"actual{i}") for i in range(6)},
            })
    # Diagnose globale States (Sonnenzeiten, aktive Betriebsmodi ...): Name,
    # UUID und aktueller Wert. Sonst nirgends sichtbar; Grundlage dafuer, die
    # Nacht-Erkennung an den Miniserver zu haengen statt an einen Wetterdienst.
    gstates = []
    for _n, _ref in (app.global_states or {}).items():
        if isinstance(_ref, str):
            gstates.append({"name": _n, "uuid": _ref, "value": app.states.get(_ref)})
        else:
            gstates.append({"name": _n, "raw": _ref})
    return {"connected": app.client is not None, "controls": len(app.controls),
            "typeCount": len(out), "typesByStatus": counts, "types": out,
            "energyDetails": energy,
            "globalStates": sorted(gstates, key=lambda g: g["name"]),
            "operatingModes": app.op_modes,
            "weatherServer": dienste.front._weather_diag(app),
            "unsupportedControls": sorted(dead, key=lambda d: (d["room"], d["name"]))}
