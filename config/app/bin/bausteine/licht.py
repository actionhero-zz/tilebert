"""Kacheln und Detailseiten: Licht.
Aus App._control_item_build und App._view_control_body
verschoben; app ist die App (frueher self)."""
from __future__ import annotations

import math

import seiten.ansicht
from gemeinsam import LIGHT, _clean, _dim_yellow

from . import detail, detail_wenn, kachel, kachel_wenn  # noqa: F401


@kachel("LightControllerV2", rang=0)
def kachel_lightcontrollerv2(app, uuid, c, it, t):
    r = LIGHT.render(app._with_uuid(uuid), app.states)
    it.update(on=r["on"], sublabel=r["label"], icon="bulb",
              nav={"view": "control", "id": uuid})
    if r["on"]:
        # Glühbirne gelb, solange an - egal welche Szene. Hat der
        # Baustein eine Colorpicker-Subcontrol (RGBW-Ausgang), wird
        # stattdessen deren tatsaechliche Live-Farbe genutzt (gleiche
        # Farb-Infrastruktur wie bei einem eigenstaendigen ColorPickerV2).
        it["colorFixed"] = "#f2c14e"
        for sc in (c.get("subControls") or {}).values():
            if sc.get("type") in ("Colorpicker", "ColorPickerV2"):
                mode, ca, cb, cv = app._color_parse(app._state(sc, "color"))
                if mode == "rgb" and cv > 0:
                    it["colorFixed"] = _icon_hex(app, ca, cb, cv)
                break
    # Horizontale </>-Mini-Buttons oben rechts zum Szenen-Durchschalten
    # (wie die Auf/Ab-Buttons bei Jalousien, nur seitlich statt
    # senkrecht) - ueberspringt die "Aus"-Stimmung beim Weiterschalten,
    # dafuer bleibt ja der Ein/Aus-Tap auf die Kachel selbst.
    _off = LIGHT._off_ids(app._with_uuid(uuid), app.states)
    moods = [m for m in LIGHT.moods(app._with_uuid(uuid), app.states)
             if m.get("id") not in _off]
    if moods:
        active = LIGHT.active_moods(app._with_uuid(uuid), app.states)
        cur = next((i for i, m in enumerate(moods) if m.get("id") in active), None)
        pv = moods[-1 if cur is None else (cur - 1) % len(moods)]["id"]
        nx = moods[0 if cur is None else (cur + 1) % len(moods)]["id"]
        ua = c.get("uuidAction")
        it["prevnext"] = {"prev": {"cmd": {"uuid": ua, "cmd": f"changeTo/{pv}"}},
                          "next": {"cmd": {"uuid": ua, "cmd": f"changeTo/{nx}"}}}
    # Doppeltipp auf die Kachel schaltet aus (nur solange an; global
    # abschaltbar). 778 ist die von Loxone reservierte Aus-Stimmung -
    # derselbe Befehl wie der Aus-Knopf der Loxone-App, unabhaengig
    # davon, wie die Szenen in der Anlage heissen.
    if r["on"] and app.theme.get("ui", {}).get("dblTapOff", True) and c.get("uuidAction"):
        it["dblOff"] = {"cmd": {"uuid": c.get("uuidAction"), "cmd": f"changeTo/{LIGHT.OFF_MOOD}"}}


@kachel("Dimmer", "EIBDimmer", rang=8)
def kachel_dimmer_eibdimmer(app, uuid, c, it, t):
    pos = app._state(c, "position") or 0
    it.update(icon="bulb", on=pos > 0, nav={"view": "control", "id": uuid},
              sublabel=(f"{round(pos)} %" if pos > 0 else "Aus"))
    if pos > 0:
        it["colorFixed"] = _dim_yellow(pos)   # Gelbton nach Helligkeit abgestuft


@kachel("Colorpicker", "ColorPickerV2", rang=16)
def kachel_colorpicker_colorpickerv2(app, uuid, c, it, t):
    mode, a, b, v = app._color_parse(app._state(c, "color"))
    bright = a if mode == "temp" else v
    on = bright > 0
    it.update(icon="bulb", on=on, nav={"view": "control", "id": uuid},
              sublabel=(f"{bright} %" if on else "Aus"))
    if mode == "rgb" and on:
        it["colorFixed"] = _icon_hex(app, a, b, v)   # Icon in aktueller Farbe


@kachel("LightController", rang=30)
def kachel_lightcontroller(app, uuid, c, it, t):
    scenes = app._lc_scenes(c)
    asc = int(app._state(c, "activeScene") or 0)
    it.update(icon="bulb", on=asc != 0, nav={"view": "control", "id": uuid},
              sublabel=(scenes.get(asc) or ("Aus" if asc == 0 else f"Szene {asc}")))
    if asc != 0:
        it["colorFixed"] = "#f2c14e"


# ---- Detailseiten ----

@detail("LightControllerV2", rang=1)
def detail_lightcontrollerv2(app, uuid, c, t, route, tab, reihe):
    cu = app._with_uuid(uuid)
    active = LIGHT.active_moods(cu, app.states)
    _off = LIGHT._off_ids(cu, app.states)
    items = [{"id": f"{uuid}:{m.get('id')}", "label": m.get("name", str(m.get("id"))),
              "on": m.get("id") in active, "icon": "mood",
              "light": _scene_light(app, uuid, c, m, active, _off),   # Szenen-Licht (Option am Panel)
              "cmd": {"uuid": c.get("uuidAction"), "cmd": f"changeTo/{m.get('id')}"}}
             for m in LIGHT.moods(cu, app.states)]
    r = LIGHT.render(cu, app.states)
    # Aktionsreihe nur mit dem, was der Baustein kann: "Aus" (es gibt eine
    # Aus-Szene) und heller/dunkler (es gibt dimmbare Leuchten; setzt alle
    # gemeinsam um 10 %, siehe command() "__dimall").
    off_ids = LIGHT._off_ids(cu, app.states)
    cells = []
    if any(m.get("id") in off_ids for m in LIGHT.moods(cu, app.states)) or 778 in off_ids:
        off_id = next((m.get("id") for m in LIGHT.moods(cu, app.states) if m.get("id") in off_ids), 778)
        cells.append({"icon": "power", "plain": True,
                      "cmd": {"uuid": c.get("uuidAction"), "cmd": f"changeTo/{off_id}"}})
    if app._dim_subs(c):
        cells += [{"icon": "minus", "cmd": {"uuid": c.get("uuidAction"), "cmd": "__dimall/-10"}},
                  {"icon": "plus", "cmd": {"uuid": c.get("uuidAction"), "cmd": "__dimall/10"}}]
    # Praesenzerkennung: Nebentaste rechts (getoent = an), auf beiden Reitern erreichbar
    pr = app._num(app._state(c, "presence"))
    if pr is not None and int(pr) & 4:
        pon = bool(int(pr) & 2)
        cells.append({"icon": "people", "mini": True, "on": pon, "aus": not pon, "label": "Präsenzerkennung",
                      "sagt": "Präsenzerkennung aus" if pon else "Präsenzerkennung an",
                      "cmd": {"uuid": c.get("uuidAction"), "cmd": "presence/off" if pon else "presence/on"}})
    # Aus-Szene steht schon in der Aktionsreihe -> nicht doppelt als Kachel
    scenes = [i for i in items if not (cells and cells[0].get("icon") == "power"
                                       and i["cmd"]["cmd"] == cells[0]["cmd"]["cmd"])]
    # Detail-Schema fuer Auswahlbausteine: Zustand EINZEILIG ("An · Tag / viel Licht"),
    # damit die Szenenliste Platz hat. Aus-Stimmung steht nur im Aus-Knopf, nie in der Liste;
    # bei Licht aus nennt die Zeile ihren Namen (ausser er lautet selbst "Aus").
    extra = r["label"] if r["on"] and r["label"] != "An" else ""
    if not r["on"]:
        _an = next((str(m.get("name") or "") for m in LIGHT.moods(cu, app.states)
                    if m.get("id") in active and m.get("id") in _off), "")
        if _an and _an.strip().lower() != "aus":
            extra = _an
    circ = _light_circuits(app, c)
    tabs = None
    if circ:
        # Reiter Szenen | Lichtkreise: Wechsel ersetzt die Route (tab), kein neuer Stapel-Eintrag
        tabs = {"k": "mseg", "tabs": True, "items": [
            {"label": "Szenen", "on": tab != "circ", "route": {"view": "control", "id": uuid}},
            {"label": "Lichtkreise", "on": tab == "circ", "route": {"view": "control", "id": uuid, "tab": "circ"}}]}
    if circ and tab == "circ":
        route = {"view": "control", "id": uuid, "tab": "circ"}
        blocks = [tabs, {"k": "mlist", "rows": circ}]
    else:
        if circ:
            n_on = sum(1 for x in circ if x.get("on"))
            extra = " · ".join(x for x in (extra, f"{n_on} von {len(circ)} Kreisen an") if x)
        blocks = [{"k": "big", "text": "An" if r["on"] else "Aus", "tone": "", "line": True, "extra": extra}]
        if tabs:
            blocks.append(tabs)
        blocks.append({"k": "scenes", "items": scenes})
    if cells:
        blocks.append({"k": "row", "act": True, "cells": cells})
    return {"t": "view", "title": _clean(c.get("name")), "subtitle": r["label"],
            "route": route, "anchor": "bottom", "blocks": blocks}


@detail("LightController", rang=3)
def detail_lightcontroller(app, uuid, c, t, route, tab, reihe):
    ua = c.get("uuidAction")
    scenes = app._lc_scenes(c)
    asc = int(app._state(c, "activeScene") or 0)
    items = [{"id": f"{uuid}:0", "label": "Aus", "on": asc == 0, "icon": "stop",
              "cmd": {"uuid": ua, "cmd": "0"}}]
    for sid in sorted(scenes):
        items.append({"id": f"{uuid}:{sid}", "label": scenes[sid], "on": asc == sid,
                      "icon": "mood", "cmd": {"uuid": ua, "cmd": str(sid)}})
    # Gleiches Detail-Schema wie LightControllerV2: Zustand gross, aktive
    # Szene klein, Szenen als Eintraege (Befehle unveraendert)
    cur = next((i["label"] for i in items if i["on"]), "")
    blocks = [{"k": "big", "text": "Aus" if asc == 0 else "An", "tone": ""}]
    if asc != 0 and cur:
        blocks.append({"k": "status", "text": "Szene: " + cur})
    blocks.append({"k": "scenes", "items": items})
    return {"t": "view", "title": _clean(c.get("name")), "route": route,
            "anchor": "bottom", "blocks": blocks}


@detail("Dimmer", "EIBDimmer", rang=29)
def detail_dimmer(app, uuid, c, t, route, tab, reihe):
    ua = c.get("uuidAction")
    pos = app._state(c, "position") or 0
    mn = app._state(c, "min"); mx = app._state(c, "max"); stp = app._state(c, "step")
    mn = 0 if mn is None else mn
    mx = 100 if mx is None else mx
    stp = stp if isinstance(stp, (int, float)) and stp else 1
    # Karte = Regler (Mockup): fuellt sich von unten bis zur Helligkeit,
    # grosse Zahl, Ziehen stellt ein; - / + in 10er-Schritten.
    step10 = max(stp, 10)
    return {"t": "view", "title": _clean(c.get("name")), "route": route,
            "anchor": "bottom", "blocks": [
        {"k": "dim", "value": round(pos), "min": round(mn), "max": round(mx), "step": stp, "pm": step10,
         "cmd": {"uuid": ua, "tmpl": "{v}"}},
        {"k": "row", "act": True, "cells": [
            {"icon": "power", "plain": True, "cmd": {"uuid": ua, "cmd": "off"}},
            {"label": f"{round(mx)} %", "cmd": {"uuid": ua, "cmd": "on"}}]},
    ]}


@detail("Colorpicker", "ColorPickerV2", rang=38)
def detail_colorpicker(app, uuid, c, t, route, tab, reihe):
    return {"t": "view", "title": _clean(c.get("name")), "route": route,
            "anchor": "bottom", "blocks": _color_blocks(app, c)}


# ---- Hilfen (frueher App-Methoden) ----

def _hsv_hex(h, s, v) -> str:
    """HSV (h 0-360, s/v 0-100) -> #rrggbb fuer die Farb-Vorschau."""
    import colorsys
    r, g, b = colorsys.hsv_to_rgb((h % 360) / 360.0, s / 100.0, v / 100.0)
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def _icon_hex(app, h, s, v) -> str:
    """Live-Farbe fuers Kachel-Piktogramm: wie _hsv_hex, aber mit
    Mindesthelligkeit (45 %..100 %), sonst verschwindet ein tief gedimmtes
    RGB-Licht (z.B. Nachtszene) auf dunklem Grund. Gleiche Idee wie
    _dim_yellow fuer Dimmer: dunkler bleibt dunkler, aber sichtbar."""
    return _hsv_hex(h, s, 45 + 0.55 * max(0, min(100, v)))


def _color_blocks(app, c: dict) -> list:
    """Farbwahl (Mockup 09): Farbfeld + Helligkeit gross, Segmentwahl Farbe/Weiss/Aus,
    bei Farbe Farbton-Leiste, Saettigung (Verlauf in der aktuellen Farbe), Helligkeit;
    bei Weiss Weisston (K) + Helligkeit + Warm/Neutral/Kalt. Regler senden beim Loslassen
    hsv(h,s,v) bzw. temp(b,k) mit den uebrigen Werten wie angezeigt. V1 (Colorpicker)
    nutzt lumitech(b,k) statt temp(b,k) (Doku)."""
    ua = c.get("uuidAction")
    det = c.get("details") or {}
    pt = str(det.get("pickerType") or "")
    tw = "lumitech" if c.get("type") == "Colorpicker" else "temp"
    raw = str(app._state(c, "color") or "")
    mode, a, b, v = app._color_parse(raw.replace("lumitech(", "temp("))
    try:
        kmin = int(det.get("minKelvin") or det.get("TWMin") or 2700)
        kmax = int(det.get("maxKelvin") or det.get("TWMax") or 6500)
    except (TypeError, ValueError):
        kmin, kmax = 2700, 6500
    if kmax <= kmin:
        kmin, kmax = 2700, 6500
    can_rgb = pt != "TunableWhite"
    can_white = c.get("type") == "ColorPickerV2" or pt != "Rgb" or mode == "temp"   # V2 Rgb/Lumitech: auch Weiss (Doku)
    if mode == "temp":
        bright, kelvin = a, max(kmin, min(kmax, b or kmin))
        hue, sat = 30, 100
    else:
        hue, sat, bright = a, (b if mode == "rgb" else 100), (v or 0)
        kelvin = kmin
    on = bright > 0
    white = mode == "temp" or not can_rgb
    sw = (_hsv_hex(*_kelvin_hsv(app, kelvin), 100) if white else _hsv_hex(hue, sat, 100)) if on else ""
    blocks = [{"k": "mhero", "swatch": sw, "text": f"{bright} %" if on else "Aus"}]
    seg = []
    bset = bright or 100
    if can_rgb:
        seg.append({"label": "Farbe", "on": on and not white, "cmd": {"uuid": ua, "cmd": f"hsv({hue},{sat},{bset})"}})
    if can_white:
        seg.append({"label": "Weiß", "on": on and white, "cmd": {"uuid": ua, "cmd": f"{tw}({bset},{kelvin})"}})
    seg.append({"label": "Aus", "on": not on, "cmd": {"uuid": ua, "cmd": f"{tw}(0,{kelvin})" if white else f"hsv({hue},{sat},0)"}})
    blocks.append({"k": "mseg", "items": seg})
    if white:
        blocks.append({"k": "msld", "items": [
            {"id": "k", "label": "Weißton", "value": kelvin, "min": kmin, "max": kmax, "step": 100, "unit": " K", "track": "kel",
             "cur": _hsv_hex(*_kelvin_hsv(app, kelvin), 100), "cmd": {"uuid": ua, "tmpl": f"{tw}({bset}," + "{v})"}},
            {"id": "b", "label": "Helligkeit", "value": bright, "min": 0, "max": 100, "step": 1, "unit": " %",
             "cmd": {"uuid": ua, "tmpl": tw + "({v}," + f"{kelvin})"}}]})
        pre, seen = [], set()
        for nm, k in (("Warm", 2700), ("Neutral", 4000), ("Kalt", 6500)):
            k = max(kmin, min(kmax, k))
            if k not in seen:   # enger Bereich: keine doppelten Voreinstellungen
                seen.add(k)
                pre.append({"label": nm, "cmd": {"uuid": ua, "cmd": f"{tw}({bset},{k})"}})
        blocks.append({"k": "row", "act": True, "cells": pre})
    else:
        blocks.append({"k": "msld", "items": [
            {"id": "h", "label": "Farbton", "value": hue, "min": 0, "max": 359, "step": 1, "unit": "°", "track": "hue", "hue": True,
             "cur": _hsv_hex(hue, 100, 100), "cmd": {"uuid": ua, "tmpl": "hsv({v}," + f"{sat},{bset})"}},
            {"id": "s", "label": "Sättigung", "value": sat, "min": 0, "max": 100, "step": 1, "unit": " %", "track": "sat",
             "bg": f"linear-gradient(90deg,#ffffff,{_hsv_hex(hue, 100, 100)})", "cur": _hsv_hex(hue, sat, 100),
             "cmd": {"uuid": ua, "tmpl": f"hsv({hue}," + "{v}" + f",{bset})"}},
            {"id": "b", "label": "Helligkeit", "value": bright, "min": 0, "max": 100, "step": 1, "unit": " %",
             "cmd": {"uuid": ua, "tmpl": f"hsv({hue},{sat}," + "{v})"}}]})
    return blocks


def _kelvin_hsv(app, k) -> tuple:
    """Farbtemperatur -> (h, s) fuer die Vorschau (Farbfeld/Daumen)."""
    import colorsys
    r, g, b = app._kelvin_rgb(k)
    h, s, _ = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    return round(h * 360), round(s * 55)   # Weisslicht wirkt heller als die reine Planck-Farbe


def _kelvin_hex(k) -> str:
    """Farbtemperatur grob als Vorschaufarbe (2700 K warm .. 6500 K kalt)."""
    try:
        k = float(k)
    except (TypeError, ValueError):
        k = 4000.0
    from app import App  # erst hier: app laedt beim Import die Bausteine (Zirkel)
    return "#%02x%02x%02x" % App._kelvin_rgb(k)


def _light_circuits(app, c: dict) -> list:
    """Lichtkreise einer Lichtsteuerung als Listenzeilen (mlist): alle Unterbausteine
    ausser Master-Helligkeit/-Farbe (details.masterValue/masterColor). Dimmer: Regler +
    Schalter, Schalter: Schalter, Farbe: Farbpunkt + Pfeil zur Farbwahl. Nur Bedienung,
    keine Konfiguration (Szenen lernen o. Ae. gibt es nicht)."""
    det = c.get("details") or {}
    master = {det.get("masterValue"), det.get("masterColor")} - {None}
    rows = []
    for su, sc in (c.get("subControls") or {}).items():
        if not isinstance(sc, dict) or su in master or sc.get("uuidAction") in master:
            continue
        st = sc.get("type")
        ua = sc.get("uuidAction") or su
        row = {"id": su, "icon": "bulb", "label": seiten.ansicht._circuit_name(app, c, su, sc)}
        if st in ("Dimmer", "EIBDimmer"):
            def _num(k, d):
                try:
                    v = float(app._state(sc, k))
                    return v if math.isfinite(v) else d
                except (TypeError, ValueError):
                    return d
            pos, mn, mx = _num("position", 0.0), _num("min", 0.0), _num("max", 100.0)
            stp = _num("step", 1.0) or 1.0
            on = pos > 0
            row.update(on=on,
                       sld={"value": round(pos), "min": round(mn), "max": round(mx), "step": stp, "unit": " %",
                            "cmd": {"uuid": ua, "tmpl": "{v}"}},
                       tog={"on": on, "cmd": {"uuid": ua, "cmd": "off" if on else "on"}})
        elif st == "Switch":
            on = bool(app._state(sc, "active"))
            row.update(on=on, tog={"on": on, "cmd": {"uuid": ua, "cmd": "off" if on else "on"}})
        elif st in ("ColorPickerV2", "Colorpicker"):
            mode, a, b, v = app._color_parse(app._state(sc, "color"))
            if mode == "temp":
                on, hell, sw = a > 0, a, _kelvin_hex(b)
            else:
                on = (v or 0) > 0
                hell, sw = v or 0, _hsv_hex(a, b, 100)
            row.update(val=f"{hell} %" if on else "Aus", vc="b" if on else "", on=on, swatch=sw if on else "", nav={"view": "control", "id": su})
        else:
            continue   # unbekannter Kreistyp: nicht zeigen statt toter Zeile
        rows.append(row)
    return rows


def _scene_guess(app, name: str) -> dict | None:
    n = (name or "").strip().lower()
    for keys, b, col in app._SL_GUESS:
        if any(k in n for k in keys):
            return {"b": b, "c": col}
    return None


def _scene_light(app, uuid: str, c: dict, mood: dict, active: list, off: set) -> dict | None:
    """Licht einer Szene fuers Piktogramm: live (aktiv), gelernt, geschaetzt."""
    mid = mood.get("id")
    if mid in off:
        return {"b": 0, "c": None, "k": "live"}
    if mid in active and len([m for m in active if m not in off]) == 1:
        val = app._lc_light_now(c)
        if val:
            return {**val, "k": "live"}
    val = (app.scene_light.get(uuid) or {}).get(str(mid))
    if val:
        return {**val, "k": "learned"}
    g = _scene_guess(app, mood.get("name"))
    return {**g, "k": "guess"} if g else None
