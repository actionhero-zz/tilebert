"""Seiten: Ansichten rendern (Route -> Nachricht): Tab, Gruppe, Quellen, Gross-Ansicht,
Detailseite je Baustein (Registry in bausteine/), Kacheln mit Stil/Warnung, Links, Aufruf per Route. Aus App verschoben; app = App."""
from __future__ import annotations

import re
from urllib.parse import quote

import bausteine.energie
import dienste.audio
import dienste.statistik
import theme_colors
from bausteine import detail_fuer, kachel_fuer
from gemeinsam import (
    _ANALOG,
    _BIGNUM_RE,
    BIG_TYPES,
    SPERRE_KURZ,
    STAT_DEFAULT_RANGE,
    STAT_RANGES,
    STAT_TILE_STYLES,
    STATUS_BIG,
    TYP_UNBEKANNT,
    _apply_order,
    _clean,
    _grid,
    _hex_rgb,
    _is_layout_tab,
    _tile_number,
    cover_link,
    log,
)

import seiten.tabs
import seiten.zentral


def _room_ok(app, uuid: str, prof: dict | None) -> bool:
    ar = prof.get("rooms") if prof else None
    if ar is None:
        return True
    return app.controls.get(uuid, {}).get("room") in ar


def _cat_ok(app, uuid: str, prof: dict | None) -> bool:
    ac = prof.get("cats") if prof else None
    if ac is None:
        return True
    return app.controls.get(uuid, {}).get("cat") in ac


def _shown(app, uuid: str, prof: dict | None) -> bool:
    """False, wenn diese Kachel auf dem Panel einzeln ausgeblendet wurde
    (zusaetzlich zum Raum-/Kategorie-Filter). Gilt panelweit."""
    return not (prof and uuid in prof.get("hide", ()))


# ---- Kachel fuer ein Control ----
def _spans_rooms(app, uuids) -> bool:
    """True, wenn die Bausteine ueber mehr als einen bekannten Raum verteilt
    sind. Dann lohnt es sich, den Raum je Kachel zu zeigen (Kategorie Licht
    ueber mehrere Raeume). Bausteine ohne Raum (z.B. Zentral) zaehlen nicht."""
    rooms = {app.controls[u].get("room") for u in uuids
             if u in app.controls and app.controls[u].get("room") in app.rooms}
    return len(rooms) > 1


def _control_item(app, uuid: str, prof: dict | None = None,
                  show_room: bool = False) -> dict:
    """Kachel eines Bausteins - fehlertolerant: wirft der Aufbau (z.B. ein
    unerwarteter State-Wert nach einem Firmware-Update), faellt nur DIESE
    Kachel auf eine schlichte Namenskachel zurueck statt der ganzen Seite.
    Protokolliert wird je Baustein nur einmal (der Tick laeuft oft)."""
    try:
        return _control_item_build(app, uuid, prof, show_room)
    except Exception:
        if uuid not in app._item_errors:
            app._item_errors.add(uuid)
            log.exception("Kachel fuer %s fehlgeschlagen - zeige Ersatzkachel", uuid)
        c = app.controls.get(uuid) or {}
        return {"id": uuid, "label": _clean(c.get("name")) or "?", "icon": "info", "on": False,
                "nav": {"view": "control", "id": uuid}}


def _control_item_build(app, uuid: str, prof: dict | None = None,
                        show_room: bool = False) -> dict:
    c = app.controls.get(uuid)
    if not c:
        return {"id": uuid, "label": "?", "icon": "info", "on": False}
    t = c.get("type")
    name = _clean(c.get("name"))
    it: dict = {"id": uuid, "label": name, "on": False, "icon": "info"}
    # Raum-Kennzeichnung: nur wenn die Ansicht mehrere Raeume umfasst (z.B.
    # Kategorie Licht ueber alle Raeume). Zentralbausteine haben keinen Raum.
    if show_room:
        rn = _clean((app.rooms.get(c.get("room")) or {}).get("name"))
        if rn:
            it["room"] = rn
    if c.get("isSecured"):
        it["secured"] = True
    iu = app._control_icon_url(c)
    if iu:
        it["iconUrl"] = iu
    cc = app._cat_color(c.get("cat"))
    if cc:
        it["color"] = cc
    # Typ-eigene Kachel: Funktionen je Familie in bausteine/ (erster Treffer
    # in der Reihenfolge der frueheren if/elif-Kette gewinnt)
    fn = kachel_fuer(t)
    if fn is not None:
        fn(app, uuid, c, it, t)
    if it.get("icon") == "bulb" and it.get("colorFixed"):
        it["colorFixed"] = _lampe_sichtbar(it["colorFixed"], prof)
    # Licht aus: neutrales Symbol. Die Kategoriefarbe (Beleuchtung = Orange) saehe
    # aus wie eine brennende Lampe; eine selbst gewaehlte Kategorie- oder Kachelfarbe gewinnt.
    if not it["on"] and (it["icon"] == "bulb" or t == "CentralLightController") and not app._cat_eigen(c.get("cat")):
        it.pop("color", None)
    # Status-Bausteine antippbar machen -> grosse Wertseite
    if t in STATUS_BIG and "nav" not in it and "cmd" not in it:
        it["nav"] = {"view": "control", "id": uuid}
    # Typ, den tilebert nicht kennt: sagen statt einer leeren Kachel. Der
    # Text beschreibt nur; ausblenden wie jede Kachel ueber hide.
    # unbekannt: /api/types zaehlt ihn trotz Zweitzeile als nicht unterstuetzt
    if not any(k in it for k in ("nav", "cmd", "controls", "sublabel")):
        it.update(sublabel=TYP_UNBEKANNT, unbekannt=True)
    # Gesperrt (jLocked): die Kachel schaltet nicht und zeigt keine
    # Mini-Tasten; ein Tipp oeffnet die Detailseite, die nennt, wer
    # gesperrt hat und warum
    if app._sperre_text(uuid):
        it["sublabel"] = SPERRE_KURZ
        for k in ("cmd", "controls", "toggle", "tap", "prevnext", "updown", "dblOff"):
            it.pop(k, None)
        it.setdefault("nav", {"view": "control", "id": uuid})
    # Kategorie-Ampel: Bausteine mit an/aus-Zustand einer Kategorie mit
    # Zustandsfarben leuchten aktiv (on-Farbe) bzw. ok (off-Farbe). Analoge
    # Anzeigen, Zentralbausteine und Bausteine mit eigenem tone (Rauch/…)
    # bleiben unberuehrt.
    cs = app._cat_states(c.get("cat"))
    if cs and t not in _ANALOG and not (t or "").startswith("Central") and not it.get("tone"):
        rgb = _hex_rgb(cs.get("on") if it.get("on") else cs.get("off"))
        if rgb:
            st = it.setdefault("style", {})
            # Deckkraft folgt den Overlay-Reglern (--ov-fill/--ov-bord, Panel-
            # bzw. Pro-Kachel-Einstellung, inkl. Modus nur-Rahmen/nur-Fuellung)
            # statt fest .16/.55 -> "Hintergrund/Rahmen transparenter" wirkt
            # damit auch auf die Kategorie-Ampel-Kacheln. Fallback = altes
            # Aussehen, wenn kein Overlay konfiguriert ist.
            st.setdefault("bg", "rgba(%s,var(--ov-fill,.16))" % rgb)
            st.setdefault("border", "rgba(%s,var(--ov-bord,.55))" % rgb)
    return _apply_big(app, _apply_tile_style(app, it, uuid, prof), c, uuid, prof)


def _lampe_sichtbar(farbe: str, prof: dict | None) -> str:
    """Live-Farbe einer eingeschalteten Lampe: Weisses oder graues Licht ist auf einer hellen
    Kachel nicht zu sehen -> Lampengelb wie ohne Farbwahl. Echte Farben bleiben."""
    rgb = _hex_rgb(farbe)
    if not rgb:
        return farbe
    w = [int(x) for x in rgb.split(",")]
    kachel = ((prof or {}).get("vars") or {}).get("--tile") or "#ffffff"
    if max(w) - min(w) >= 60 or not _hex_rgb(kachel) or theme_colors.kontrast(farbe, kachel) >= 1.5:
        return farbe
    return "#f2c14e"


def _apply_big(app, it: dict, c: dict, uuid: str, prof: dict | None) -> dict:
    """"Werte gross": reine Wert-Kachel bekommt it["big"] = {"v": Zahl, "u": Einheit}.
    Format, Skalierung und Einheit kommen aus Loxone (_fmt_num); hier wird der
    fertige Text nur an der Zahl getrennt. Panel-Schalter ui.bigValues, je Kachel
    tiles.<uuid>.big = "on"/"off" gewinnt. Keine Wertkachel (Text, Bedienung,
    Mini-Verlauf, kein Messwert) -> unveraendert."""
    if c.get("type") not in BIG_TYPES or it.get("spark") or it.get("toggle") or it.get("controls"):
        return it
    ov = ((prof.get("tiles") or {}).get(uuid) if prof else None) or {}
    mode = ov.get("big") if isinstance(ov, dict) else None
    if not (mode == "on" or (mode != "off" and prof and prof.get("bigValues"))):
        return it
    if c.get("type") == "Meter":
        det = c.get("details") or {}
        txt = app._fmt_num(app._state(c, "actual"), det.get("actualFormat", "%.1f"))
    else:
        txt = it.get("sublabel") or ""
    m = _BIGNUM_RE.match(txt)
    if m:
        it["big"] = {"v": m.group(1), "u": m.group(2)[:12]}
    return it


def _apply_tile_style(app, it: dict, uuid: str, prof: dict | None) -> dict:
    """Pro-Kachel-Overrides (Farben/Icon/Schrift) aus dem Panel-Profil."""
    ov = (prof.get("tiles") if prof else {}).get(uuid) if prof else None
    if not isinstance(ov, dict):
        return it
    _apply_tile_warn(it, ov)
    if ov.get("iconColor"):
        it["color"] = ov["iconColor"]           # Icon-Farbe (--ico)
        it["colorFixed"] = ov["iconColor"]      # gewinnt auch im Aktiv-Zustand
    style = dict(it.get("style") or {})         # Kategorie-Ampel als Basis, manuell ueberschreibt
    for src, dst in (("bg", "bg"), ("border", "border"),
                     ("textColor", "txt"), ("font", "font")):
        if ov.get(src):
            style[dst] = ov[src]
    if ov.get("bold"):
        style["weight"] = 700
    if ov.get("italic"):
        style["italic"] = True
    if style:
        it["style"] = style
    ic = ov.get("icon")
    if isinstance(ic, dict):
        s = ic.get("src")
        if s == "builtin" and ic.get("id"):
            it["icon"] = ic["id"]
            it.pop("iconUrl", None)
        elif s == "loxone" and ic.get("p"):
            u = app._icon_url(ic["p"])
            if u:
                it["iconUrl"] = u
        elif s == "loxlib" and ic.get("name"):
            it["iconUrl"] = "/loxlib?n=" + quote(str(ic["name"]))
    # Mini-Verlauf in der Kachel (tiles.<uuid>.chart = Zeitraum), nur fuer
    # Bausteine mit Aufzeichnung. Ein Tipp oeffnet wie bisher die Detailseite.
    rng = ov.get("chart")
    c = app.controls.get(uuid) or {}
    if rng in STAT_RANGES and (c.get("statistic") or c.get("statisticV2")):
        style = ov.get("chartStyle") if ov.get("chartStyle") in STAT_TILE_STYLES else "trend"
        sp = dienste.statistik._stat_spark(app, c, rng, style)
        if sp:
            it["spark"] = sp
    return it


def _apply_tile_warn(it: dict, ov: dict) -> None:
    """Kurzname, Warnen (an/aus) und Grenzwerte einer Kachel. Eine Warnung macht
    die Kachel rot (tone crit), ein verletzter Grenzwert gelb (tone warn); mark
    setzt zusaetzlich ein Zeichen, damit es nicht nur an der Farbe haengt.
    Grenzwerte lesen die Zahl, die die Kachel zeigt (sublabel)."""
    if ov.get("name"):
        it["label"] = ov["name"]
    w = ov.get("warn")
    if w in ("on", "off") and bool(it.get("on")) == (w == "on"):
        it["tone"], it["mark"] = "crit", True
        return
    lim = ov.get("limits")
    if not isinstance(lim, dict):
        return
    v = _tile_number(it)
    if v is None:
        return
    lo, hi = lim.get("lo"), lim.get("hi")
    if (lo is not None and v < lo) or (hi is not None and v > hi):
        if it.get("tone") != "crit":
            it["tone"] = "warn"
        it["mark"] = True


# ---- Views ----
def _view_tab(app, tab: str, prof: dict | None = None) -> dict:
    if _is_layout_tab(tab):
        # Kachel-Raster (2x2 oder 3x3 je Seite) wie das Dashboard: Kacheln und
        # Widgets. Raum-Tab: Raumname steht schon im Tab, nicht an jeder Kachel.
        cells = seiten.tabs._tab_layout(app, tab, prof)
        wd = seiten.tabs._widgets_data(app, cells, prof, show_room=not tab.startswith("room:"))
        g = _grid((((prof or {}).get("layouts") or {}).get(tab) or {}).get("grid"), (prof or {}).get("grid", 3))
        return {"t": "view", "layout": "cells", "grid": g, "title": seiten.tabs._tab_title(app, tab, prof), "tab": tab,
                "route": {"view": "tab", "tab": tab}, "cells": cells, "wd": wd,
                "items": list(wd["tiles"].values())}
    return {"t": "view", "title": "", "tab": tab, "route": {"view": "tab", "tab": tab}, "items": []}


def _view_group(app, route: dict, prof: dict | None = None) -> dict:
    kind, gid = route.get("kind"), route.get("id")
    layout = None
    if kind == "cat":
        uuids = [u for u, c in app.controls.items()
                 if c.get("cat") == gid and _room_ok(app, u, prof) and _shown(app, u, prof)]
        uuids = _apply_order(uuids, ((prof.get("tileOrder") or {}) if prof else {}).get(f"cat:{gid}"))
        title = _clean(app.cats.get(gid, {}).get("name")); tab = "kategorien"
        sr = _spans_rooms(app, uuids)
        return {"t": "view", "title": title, "tab": tab, "route": route,
                "layout": layout,
                "items": [_control_item(app, u, prof, show_room=sr) for u in uuids]}
    elif kind == "room":
        uuids = [u for u, c in app.controls.items()
                 if c.get("room") == gid and _cat_ok(app, u, prof) and _shown(app, u, prof)]
        uuids = _apply_order(uuids, ((prof.get("tileOrder") or {}) if prof else {}).get(f"room:{gid}"))
        title = _clean(app.rooms.get(gid, {}).get("name")); tab = "raeume"
    elif kind == "central":
        c = app.controls.get(gid, {})
        members = (c.get("details") or {}).get("controls") or []
        uuids = [m.get("uuid") for m in members
                 if m.get("uuid") in app.controls and _shown(app, m.get("uuid"), prof)]
        title = _clean(c.get("name")); tab = "zentral"
        cv = seiten.zentral._central_view(app, gid, c, uuids, prof, route)
        if cv:
            return cv
        if c.get("type") == "CentralAudioZone":
            layout = "list"
    else:
        uuids, title, tab = [], "", None
    return {"t": "view", "title": title, "tab": tab, "route": route,
            "layout": layout, "items": [_control_item(app, u, prof) for u in uuids]}


def _view_sources(app, uuid: str) -> dict:
    """Musikauswahl einer AudioZone: die Favoriten der Zone.

    'Favoriten' = die Zonen-Favoriten (roomfavs, vom Miniserver).
    """
    c = app.controls.get(uuid, {})
    ua = c.get("uuidAction")

    # Favoriten aus dem Audioserver-Event-Kanal (Port 7091) — fuer Gen1
    # (Musikserver) UND Gen2 (Audioserver/Sonn). Der Loxone-sourceList-State
    # ist bei vielen Setups leer, dies ist der zuverlaessige Weg. Der
    # Abspiel-Index (`play`) beruecksichtigt, dass Musikserver per `slot` und
    # Sonn per Item-`id` adressiert (siehe AudioEventClient._apply_favs).
    # Nur wenn der Kanal die Favoriten auch liefern darf: ein gekoppelter
    # Audioserver ohne geglueckte Anmeldung (oder unklare Kopplung) schickt keine (dieselbe Bedingung
    # wie beim Anfordern in prime_favs) -> dann die des Miniservers.
    _cl, _pid = dienste.audio._audio_client_for(app, c) if c.get("type") in ("AudioZone", "AudioZoneV2") else (None, None)
    if _cl is not None and _pid is not None and (_cl.paired is False or _cl.authed):
        favs = _cl.favs.get(_pid, [])
        items = [{"label": f["name"],
                  "cmd": {"uuid": ua, "cmd": f"roomfav/play/{f.get('play', f['slot'])}"},
                  "cover": cover_link(f["cover"])}
                 for f in favs if f.get("slot") is not None]
        body = ({"k": "favs", "wrap": True, "items": items} if items else
                {"k": "status", "text": "Noch keine Favoriten. Lege sie in der Loxone-App an."})
        return {"t": "view", "title": _clean(c.get("name")),
                "route": {"view": "sources", "id": uuid},
                "blocks": [{"k": "dhead", "room": "Musikauswahl", "name": _clean(c.get("name"))},
                           {"k": "head", "text": "Favoriten"}, body]}

    favs = dienste.audio._audio_favs(app, c)

    def strip(items):
        return {"k": "favs", "wrap": True, "items": [
            {"label": f["name"], "cmd": {"uuid": ua, "cmd": f"roomfav/play/{f['slot']}"},
             "cover": cover_link(f["cover"])}
            for f in items]}

    empty = {"k": "status", "text": "Noch keine Favoriten. Lege sie in der Loxone-App an."}
    blocks = [{"k": "dhead", "room": "Musikauswahl", "name": _clean(c.get("name"))},
              {"k": "head", "text": "Favoriten"},
              strip(favs) if favs else dict(empty)]
    return {"t": "view", "title": _clean(c.get("name")),
            "route": {"view": "sources", "id": uuid}, "blocks": blocks}


def _big_view(app, uuid: str, icon: str, big: str, sub: str = "", tone=None) -> dict:
    """Grosse 1/1-Wertseite fuer reine Status-Bausteine. Das Hero-Icon ist
    dasselbe wie auf der Kachel vorne: Loxone-eigenes Icon, falls vorhanden,
    sonst das Builtin-Icon (`icon`)."""
    c = app.controls.get(uuid, {})
    hero = {"k": "hero", "icon": icon}
    iu = app._control_icon_url(c)
    if iu:
        hero["iconUrl"] = iu
    blk = {"k": "big", "text": big}
    if tone:
        blk["tone"] = tone
    blocks = [hero, blk]
    if sub:
        blocks.append({"k": "status", "text": sub})
    return {"t": "view", "title": _clean(c.get("name")),
            "route": {"view": "control", "id": uuid}, "blocks": blocks}


# ---- Anlagenschema (SystemScheme) -----------------------------------
def _resolve_control(app, uuid: str | None) -> dict | None:
    """Baustein zu einer UUID liefern – auch wenn es ein Subcontrol ist.
    self.controls enthaelt nur die Top-Level-Bausteine; die Referenzen im
    Anlagenschema zeigen teils auf Subcontrols (z.B. InfoOnly eines Oelkessels)."""
    if not uuid:
        return None
    c = app.controls.get(uuid)
    if c:
        return c
    for pc in app.controls.values():
        sub = (pc.get("subControls") or {}).get(uuid)
        if sub:
            return sub
    return None


def _audio_view(v: dict, c: dict) -> dict:
    """Audio-Seiten nach dem Entwurf: Cover transparent im Hintergrund,
    Titel mittig, Lautstaerke als schmaler Balken rechts (+ ueber, - unter),
    unten Transport + klein "Quellen"."""
    if c.get("type") not in ("AudioZone", "AudioZoneV2") or not isinstance(v.get("blocks"), list):
        return v
    out, vol, more = [], None, None
    for b in v["blocks"]:
        k = b.get("k")
        if k == "cover":
            v["bgCover"] = b.get("src")
        elif k == "hero":
            continue
        elif k == "slider":
            vol = b
        elif k == "more":
            more = b.get("route")
        else:
            out.append(b)
    title = next((b for b in out if b.get("k") == "title"), None)
    rows = [b for b in out if b.get("k") == "row"]
    rest = [b for b in out if b.get("k") not in ("title", "row")]
    mid = {"k": "audiomid", "title": (title or {}).get("text", ""), "sub": (title or {}).get("sub", "")}
    if (title or {}).get("grp"):
        mid["grp"] = title["grp"]
    if vol:
        mid["vol"] = {"value": vol.get("value", 0), "min": vol.get("min", 0), "max": vol.get("max", 100),
                      "cmd": vol.get("cmd"), **({"lock": True} if vol.get("lock") else {})}
    if rows and more:
        rows[-1]["cells"] = rows[-1]["cells"] + [{"label": "Quellen", "icon": "list", "nav": more}]
    v["blocks"] = rest + [mid] + rows
    v["anchor"] = "bottom"
    return v


def _alarm_edit_view(app, uuid: str, eid: str) -> dict:
    """Wecker-Eintrag bearbeiten: Uhrzeit (+/- ueber/unter Stunde und Minute),
    Wochentage, An/Aus, Speichern. Wochentage = Betriebsarten der Anlage
    (operatingModes) mit Wochentag-Namen."""
    c = app.controls.get(uuid, {})
    e = next((x for x in app._alarm_entries(c) if x["id"] == str(eid)), None)
    if not e:
        return _view_control(app, uuid)
    order = ["montag", "dienstag", "mittwoch", "donnerstag", "freitag", "samstag", "sonntag"]
    wd = {}
    _en = {"monday": "montag", "tuesday": "dienstag", "wednesday": "mittwoch", "thursday": "donnerstag",
           "friday": "freitag", "saturday": "samstag", "sunday": "sonntag"}
    for mid, nm in (app.op_modes or {}).items():
        n = str(nm).strip().lower()
        n = _en.get(n, n)
        if n in order:
            wd[n] = str(mid)
    days = [{"k": app._WD_ABBR[n], "mode": wd.get(n, ""), "on": e["daily"] or (wd.get(n, "") in e["modes"])}
            for n in order]
    return {"t": "view", "title": e["name"], "anchor": "bottom",
            "route": {"view": "control", "id": uuid, "entry": str(eid)},
            "blocks": [{"k": "dhead", "room": " · ".join(x for x in (_clean((app.rooms.get(c.get("room")) or {}).get("name")),
                                                                     _clean(c.get("name"))) if x), "name": e["name"]},
                       {"k": "alarmedit", "uuid": c.get("uuidAction"), "eid": str(eid), "name": e["raw"],
                        "secs": e["secs"], "active": e["active"], "days": days,
                        "nl": e.get("nightLight", False), "daily": e.get("daily", False),
                        "other": [m for m in e["modes"] if m not in wd.values()]}]}


def _view_control(app, uuid: str, rng: str | None = None, chart: bool = False,
                  tab: str | None = None, reihe: list | None = None) -> dict:
    # Auch Unterbausteine (Lichtkreis einer Lichtsteuerung) haben eine Detailseite
    c = app.controls.get(uuid) or _resolve_control(app, uuid) or {}
    if tab == "prognose" and c.get("type") == "SpotPriceOptimizer":
        return _with_head(app, {"t": "view", "title": _clean(c.get("name")),
                "route": {"view": "control", "id": uuid, "tab": "prognose"},
                "blocks": dienste.statistik.prognose_bloecke(app, uuid, c)}, c)
    if chart and (c.get("statistic") or c.get("statisticV2")):
        # Eigene Verlaufs-Seite (aus der Aktionsreihe der Detailseite geoeffnet)
        cb = dienste.statistik.chart_blocks(app, uuid, rng) or {}
        blocks = ([{"k": "status", "text": cb["value"]}] if cb.get("value") else []) + (cb.get("blocks") or [])
        return _with_head(app, {"t": "view", "title": _clean(c.get("name")),
                "route": {"view": "control", "id": uuid, "chart": 1, "range": cb.get("range") or STAT_DEFAULT_RANGE},
                "blocks": blocks}, c)
    v = _audio_view(_std_view(app, _view_control_inner(app, uuid, tab, reihe)), c)
    if c.get("isSecured") or (uuid not in app.controls and (_parent_of(app, uuid) or {}).get("isSecured")):
        v["secured"] = True   # Client fragt vor Befehlen die Visu-PIN ab
    # Ebenso gesperrt (jLocked): oben steht, wer gesperrt hat und warum, die
    # Visu nimmt der Bedienung dieses Bausteins die Wirkung (Klasse
    # "gesperrt" im Panel); was nur weiterfuehrt (nav), bleibt bedienbar
    sperre = app._sperre_text(uuid)
    if sperre:
        v["gesperrt"] = sperre
        bl = v.get("blocks")
        if isinstance(bl, list):
            bereit = next((b for b in bl if b.get("k") == "big" and b.get("line") and b.get("text") == "Bereit"), None)
            if bereit and sperre.startswith("Gesperrt "):   # "Bereit" waere falsch: die Sperre ist der Zustand
                bereit.update(text="Gesperrt", extra=sperre[9:])
            else:
                i = next((n for n, b in enumerate(bl) if b.get("k") not in ("hero", "cover", "video")), len(bl))
                bl.insert(i, {"k": "status", "text": sperre})
    # Verlaufs-Diagramme unter die Detailseite haengen, wenn der Baustein eine
    # Aufzeichnung hat. Nur bei Block-Seiten; die Route traegt dann den Zeitraum.
    if (c.get("statistic") or c.get("statisticV2")) and isinstance(v.get("blocks"), list):
        rng = rng if rng in STAT_RANGES else STAT_DEFAULT_RANGE
        charts = dienste.statistik._stat_blocks(app, c, rng)
        if charts:
            # Verlauf NIE unter dem Wert, sondern immer eine Ebene tiefer: Nebenaktion
            # rechts oben im Kopf (siehe _with_head), kein Knopf in der Aktionsreihe.
            v.setdefault("side", []).append({"icon": "chart", "label": "Verlauf",
                                             "nav": {"view": "control", "id": uuid, "chart": 1}})
    # Verknuepfte Objekte (Loxone Config): Nebenaktion im Kopf, wie der
    # Verlauf eine Ebene tiefer -> Seite mit den Objekten als Kacheln
    if _links_of(app, c) and isinstance(v.get("blocks"), list):
        v.setdefault("side", []).append({"icon": "link", "label": "Verknüpft",
                                         "nav": {"view": "links", "id": uuid}})
    hv = _with_head(app, v, c)
    if uuid not in app.controls:
        # Unterbaustein (Lichtkreis): Kopf = Lichtsteuerung + Kreisname
        par = _parent_of(app, uuid)
        if par:
            for b in hv.get("blocks") or []:
                if b.get("k") == "dhead":
                    b["room"] = _clean(par.get("name"))
                    b["name"] = _circuit_name(app, par, uuid, c)
            hv["title"] = _circuit_name(app, par, uuid, c)
    return hv


def _resolve_control_by_action(app, ua: str) -> dict | None:
    c = app.controls.get(ua)
    if c:
        return c
    return next((x for x in app.controls.values() if x.get("uuidAction") == ua), None)


def _parent_of(app, uuid: str) -> dict | None:
    """Elternbaustein eines Unterbausteins (None bei Top-Level/unbekannt)."""
    for pc in app.controls.values():
        if uuid in (pc.get("subControls") or {}):
            return pc
    return None


def _circuit_name(app, parent: dict, sub_uuid: str, sc: dict) -> str:
    """Name eines Lichtkreises: State circuitNames der Lichtsteuerung (Key-Value-JSON,
    Schluessel = Kreis-ID wie "AI1" bzw. "<uuid>/AI1"), sonst der Strukturname."""
    names = app._json_state(parent, "circuitNames")
    if isinstance(names, dict):
        for k in (sub_uuid, sc.get("uuidAction"), str(sub_uuid).rsplit("/", 1)[-1]):
            if k and names.get(k):
                return _clean(str(names[k]))
    return _clean(sc.get("name")) or "Lichtkreis"


def _with_head(app, v: dict, c: dict) -> dict:
    """Kopf jeder Detailseite: Raum + Bausteinname oben, kein Symbol-Kreis.
    Reine Anzeigen (nur Wert/Status, hoechstens der Verlaufs-Knopf) bekommen
    stattdessen ihr Piktogramm uebergross im Hintergrund (v["bgIcon"])."""
    blocks = v.get("blocks") if isinstance(v, dict) else None
    if not isinstance(blocks, list):
        v.pop("side", None)
        return v
    # Nebenaktionen (Verlauf, Verknuepft, Quellen = Knoepfe, die eine Unterseite
    # oeffnen) wandern aus den Aktionsreihen in den Kopf. Reihenfolge von links:
    # Quellen, Verknuepft, Verlauf; eine dadurch leere Reihe entfaellt.
    side = list(v.pop("side", None) or [])
    nb = []
    for b in blocks:
        if b.get("k") == "row":
            keep = []
            for cell in b.get("cells") or []:
                if cell.get("nav") and cell.get("icon") in app._SIDE_LABEL:
                    side.append({"icon": cell["icon"], "label": cell.get("label") or app._SIDE_LABEL[cell["icon"]],
                                 "nav": cell["nav"]})
                else:
                    keep.append(cell)
            if not keep:
                continue
            b = {**b, "cells": keep}
        nb.append(b)
    blocks = nb
    side.sort(key=lambda x: app._SIDE_ORDER.index(x["icon"]))
    hero = next((b for b in blocks if b.get("k") == "hero"), None)
    blocks = [b for b in blocks if b.get("k") not in ("hero", "dhead")]
    # Seiten mit Eintragsliste (Szenen, Fenster, Zonen, Zentral-Mitglieder): der Zustand
    # steht EINZEILIG ("2 offen · 1 gekippt · 16 Fenster") statt als grosse Zahl, damit
    # die Liste Platz hat (Designsystem: Auswahl-/Sammelbausteine). Grosse Zahl bleibt
    # Seiten ohne Liste vorbehalten.
    if any(b.get("k") in ("scenes", "mlist") for b in blocks):
        nb2, i = [], 0
        while i < len(blocks):
            b = blocks[i]
            if b.get("k") == "big" and not b.get("line"):
                b = {**b, "line": True, "small": False}
                nx = blocks[i + 1] if i + 1 < len(blocks) else None
                if nx and nx.get("k") == "status" and nx.get("text"):
                    b["extra"] = nx["text"]; i += 1
            nb2.append(b); i += 1
        blocks = nb2
    kinds = {b.get("k") for b in blocks}
    rows = [b for b in blocks if b.get("k") == "row"]
    simple = not (kinds & app._SPECIAL_KINDS) and all(
        all(cell.get("nav") for cell in (r.get("cells") or [])) for r in rows)
    if simple and hero:
        v["bgIcon"] = {k: hero[k] for k in ("icon", "iconUrl") if hero.get(k)}
    room = _clean((app.rooms.get(c.get("room")) or {}).get("name"))
    name = _clean(c.get("name"))
    # Raumzeile weglassen, wenn sie nichts sagt: gleich dem Namen ("OG Bad /
    # OG Bad") oder Loxone-Platzhalter "nicht zugeordnet"
    if room and (room.casefold() == (name or "").casefold() or room.casefold() in ("nicht zugeordnet", "unassigned")):
        room = ""
    dh = {"k": "dhead", "room": room, "name": name}
    if side:
        dh["acts"] = side
    blocks.insert(0, dh)
    v["blocks"] = blocks
    v["anchor"] = "bottom"   # Kopf immer oben, Wert mittig, Aktionsreihe unten
    return v


def _std_view(app, v: dict) -> dict:
    """Mockup-Standards fuer JEDE Detailseite an einer Stelle durchsetzen,
    statt sie in jedem Baustein-Zweig einzeln nachzuziehen:
      * Zustandstext ("value") wird zur grossen Zahl/zum grossen Wort, wenn
        die Seite noch keinen grossen Wert hat.
      * Grosser Wert + Schieberegler -> Regler-Flaeche wie beim Dimmer
        (Ziehen stellt ein, grosse Zahl darin). Nicht bei Audio (Titel).
      * Knopf-Zeilen -> Aktionsreihe (runde Icon-Knoepfe, Text als Pille),
        lange Beschriftungen gekuerzt. Aufklapp- und Umbruch-Zeilen
        (Farbvorwahl, Wochentage) bleiben wie sie sind.
    Der Verlauf wandert dadurch automatisch auf eine eigene Seite (siehe
    _view_control)."""
    blocks = v.get("blocks") if isinstance(v, dict) else None
    if not isinstance(blocks, list):
        return v
    kinds = {b.get("k") for b in blocks}
    has_big = bool(kinds & {"big", "dim", "shade", "scenes", "state", "audiomid", "alarmedit", "log"})
    out = []
    for b in blocks:
        if b.get("k") == "value" and not has_big:
            b = {"k": "big", "text": b.get("text", "")}
            has_big = True
        elif b.get("k") == "astat" and not has_big:
            # Status-Wert (Wecker, Schaltuhr) ebenfalls gross, Zusatz darunter
            nb = {"k": "big", "text": b.get("text", "")}
            if b.get("tone"):
                nb["tone"] = b["tone"]
            out.append(nb)
            has_big = True
            if b.get("sub"):
                out.append({"k": "status", "text": b["sub"]})
            continue
        out.append(b)
    # grosser Wert + Schieberegler -> Regler-Flaeche
    if "title" not in kinds and "dim" not in kinds:
        bi = next((i for i, b in enumerate(out) if b.get("k") == "big"), None)
        si = next((i for i, b in enumerate(out) if b.get("k") == "slider"
                   and isinstance((b.get("cmd") or {}).get("tmpl"), str)), None)
        if bi is not None and si is not None:
            bt, sl = str(out[bi].get("text") or ""), out[si]
            m = re.match(r"^\s*[-−]?\d+(?:[.,]\d+)?(.*)$", bt)
            unit = m.group(1) if m else " %"
            try:
                dim = {"k": "dim", "value": float(sl.get("value") or 0),
                       "min": float(sl.get("min") or 0), "max": float(sl.get("max") if sl.get("max") is not None else 100),
                       "step": float(sl.get("step") or 1), "unit": unit, "cmd": sl["cmd"]}
                dim["pm"] = dim["step"]   # -/+ rechts an der Flaeche (+ oben, - unten), Schritt = details.step
                if dim["step"] >= 1:
                    dim.update(value=round(dim["value"]), min=round(dim["min"]), max=round(dim["max"]), step=round(dim["step"]),
                               pm=round(dim["step"]))
                out[bi] = dim
                out = [b for i, b in enumerate(out) if i != si and b.get("k") != "hero"]
                v["anchor"] = "bottom"
            except (TypeError, ValueError):
                pass
    # Statuszeile, die nur den grossen Wert wiederholt, entfaellt
    bigt = {str(b.get("text") or "").strip().lower() for b in out if b.get("k") == "big"}
    out = [b for b in out if not (b.get("k") == "status" and str(b.get("text") or "").strip().lower() in bigt)]
    for b in out:
        # Umbruch-Zeilen mit bis zu 4 Knoepfen (z.B. Timer 15/30/60/90 min)
        # passen ebenfalls in die Aktionsreihe; laengere (Farbvorwahl) nicht.
        if b.get("k") == "row" and b.get("wrap") and len(b.get("cells") or []) <= 4:
            b.pop("wrap")
        if b.get("k") == "row" and not b.get("wrap") and not b.get("hidden") and not b.get("id"):
            b["act"] = True
            for c in b.get("cells") or []:
                if c.get("label") in app._ACT_SHORT:
                    c["label"] = app._ACT_SHORT[c["label"]]
    v["blocks"] = out
    return v


def aufruf_route(app, route: dict) -> dict:
    """Route, mit der eine Verbindung eine Seite aufruft (nav). Seiten, die
    ihre aktiven Mitglieder zuerst zeigen (Zentralbausteine Licht/Audio/
    Tor/Fenster/Alarm, Fenster-/Tuerueberwachung), merken sich dabei die
    Reihenfolge von jetzt (reihe). Mit ihr rendert der Tick die Seite, bis
    sie neu aufgerufen wird (auch ein Neuverbinden ruft sie neu auf): Wer
    dort tippt, sieht keine Zeile springen. Gemerkt wird erst, wenn
    Baustein und die States ALLER Mitglieder bekannt sind; kommt das nav
    vorher (Neustart des Servers), traegt der Tick die Reihenfolge nach.
    Eine reihe vom Client gilt nie; render() schickt sie nicht an die Visu.
    Wirft nie: Ohne reihe ordnet die Seite beim Rendern selbst."""
    r = {k: v for k, v in route.items() if k != "reihe"}
    try:
        uid = r.get("id")
        c = app.controls.get(uid) if isinstance(uid, str) else None
        reihe = None
        if c and r.get("view") == "group" and r.get("kind") == "central" and seiten.zentral._zentral_stand_da(app, c):
            reihe = seiten.zentral._zentral_reihe(app, c)
        elif c and r.get("view") == "control" and c.get("type") == "WindowMonitor" \
                and app._state(c, "windowStates") is not None:
            reihe = seiten.zentral._fenster_reihe(app, c)
    except Exception:
        log.exception("aufruf_route fehlgeschlagen fuer route %s", r)
        reihe = None
    if reihe is not None:
        r["reihe"] = reihe
    return r


def _view_control_inner(app, uuid: str, tab: str | None = None,
                        reihe: list | None = None) -> dict:
    """Duenner Wrapper um _view_control_body: haengt die Kategoriefarbe
    (falls gesetzt) einmalig zentral an JEDE Detailansicht an, statt sie
    einzeln in jeden der vielen 'hero'-Bloecke unten einzutragen. Client
    faerbt damit den Icon-Kreis passend zur Kategorie (an die Loxone-TPD-
    Optik angelehnt: farbige Icon-Kreise statt neutralem Grau)."""
    r = _view_control_body(app, uuid, tab, reihe)
    cc = app._cat_color(app.controls.get(uuid, {}).get("cat"))
    if cc and isinstance(r, dict) and "blocks" in r:
        r["catColor"] = cc
    return r


def _view_control_body(app, uuid: str, tab: str | None = None,
                       reihe: list | None = None) -> dict:
    c = app.controls.get(uuid) or _resolve_control(app, uuid) or {}
    t = c.get("type")
    route = {"view": "control", "id": uuid}
    if reihe is not None:
        route["reihe"] = reihe   # gemerkte Reihenfolge (aufruf_route), render() schickt sie nicht mit
    # Typ-eigene Detailseite: Funktionen je Familie in bausteine/ (erster Treffer
    # in der Reihenfolge der frueheren if-Kette gewinnt)
    fn = detail_fuer(t)
    if fn is not None:
        return fn(app, uuid, c, t, route, tab, reihe)
    return {"t": "view", "title": _clean(c.get("name")), "route": route,
            "items": [_control_item(app, uuid)]}


def _render_route(app, route: dict, prof: dict | None = None) -> dict:
    v = (route or {}).get("view", "tab")
    if v == "group":
        return _view_group(app, route, prof)
    if v == "control":
        if route.get("entry") is not None:
            return _alarm_edit_view(app, route.get("id"), route.get("entry"))
        if isinstance(route.get("gruppe"), list):   # Gruppe im Energiefluss; gibt es sie nicht mehr: Hauptseite
            gv = bausteine.energie.gruppe_efm(app, route.get("id"), route["gruppe"])
            if gv:
                return gv
        return _view_control(app, route.get("id"), route.get("range"), bool(route.get("chart")),
                                  route.get("tab") if isinstance(route.get("tab"), str) else None,
                                  route.get("reihe"))
    if v == "sources":
        return _view_sources(app, route.get("id"))
    if v == "links":
        return _view_links(app, route.get("id"), prof)
    return _view_tab(app, route.get("tab", "favoriten"), prof)


def _links_of(app, c: dict) -> list:
    """In Loxone Config verknuepfte Objekte eines Bausteins (LoxAPP3 "links"),
    nur solche, die es in der Struktur gibt."""
    out = []
    for u in (c.get("links") or []):
        if isinstance(u, str) and u in app.controls and u not in out:
            out.append(u)
    return out


def _view_links(app, uuid: str, prof: dict | None = None) -> dict:
    """Seite "Verknuepft": die verknuepften Objekte als normale Kacheln. Ein
    Tipp oeffnet deren Detailseite - auch wenn sie in keinem Tab liegen (wie
    die Status-Symbole der Statusleiste)."""
    c = app.controls.get(uuid) or {}
    links = _links_of(app, c)
    return {"t": "view", "title": _clean(c.get("name")), "sub": "Verknüpft",
            "route": {"view": "links", "id": uuid},
            "items": [_control_item(app, u, prof, show_room=True) for u in links]}
