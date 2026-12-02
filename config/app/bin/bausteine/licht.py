"""Kacheln und Detailseiten: Licht.
Aus App._control_item_build und App._view_control_body
verschoben; app ist die App (frueher self), W die Modulnamen aus webvisu
(Konstanten, Helfer)."""
from __future__ import annotations

from . import W, detail, detail_wenn, kachel, kachel_wenn  # noqa: F401


@kachel("LightControllerV2", rang=0)
def kachel_lightcontrollerv2(app, uuid, c, it, t):
    r = W.LIGHT.render(app._with_uuid(uuid), app.states)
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
                    it["colorFixed"] = app._icon_hex(ca, cb, cv)
                break
    # Horizontale </>-Mini-Buttons oben rechts zum Szenen-Durchschalten
    # (wie die Auf/Ab-Buttons bei Jalousien, nur seitlich statt
    # senkrecht) - ueberspringt die "Aus"-Stimmung beim Weiterschalten,
    # dafuer bleibt ja der Ein/Aus-Tap auf die Kachel selbst.
    _off = W.LIGHT._off_ids(app._with_uuid(uuid), app.states)
    moods = [m for m in W.LIGHT.moods(app._with_uuid(uuid), app.states)
             if m.get("id") not in _off]
    if moods:
        active = W.LIGHT.active_moods(app._with_uuid(uuid), app.states)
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
        it["dblOff"] = {"cmd": {"uuid": c.get("uuidAction"), "cmd": f"changeTo/{W.LIGHT.OFF_MOOD}"}}


@kachel("Dimmer", "EIBDimmer", rang=8)
def kachel_dimmer_eibdimmer(app, uuid, c, it, t):
    pos = app._state(c, "position") or 0
    it.update(icon="bulb", on=pos > 0, nav={"view": "control", "id": uuid},
              sublabel=(f"{round(pos)} %" if pos > 0 else "Aus"))
    if pos > 0:
        it["colorFixed"] = W._dim_yellow(pos)   # Gelbton nach Helligkeit abgestuft


@kachel("Colorpicker", "ColorPickerV2", rang=16)
def kachel_colorpicker_colorpickerv2(app, uuid, c, it, t):
    mode, a, b, v = app._color_parse(app._state(c, "color"))
    bright = a if mode == "temp" else v
    on = bright > 0
    it.update(icon="bulb", on=on, nav={"view": "control", "id": uuid},
              sublabel=(f"{bright} %" if on else "Aus"))
    if mode == "rgb" and on:
        it["colorFixed"] = app._icon_hex(a, b, v)   # Icon in aktueller Farbe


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
    active = W.LIGHT.active_moods(cu, app.states)
    _off = W.LIGHT._off_ids(cu, app.states)
    items = [{"id": f"{uuid}:{m.get('id')}", "label": m.get("name", str(m.get("id"))),
              "on": m.get("id") in active, "icon": "mood",
              "light": app._scene_light(uuid, c, m, active, _off),   # Szenen-Licht (Option am Panel)
              "cmd": {"uuid": c.get("uuidAction"), "cmd": f"changeTo/{m.get('id')}"}}
             for m in W.LIGHT.moods(cu, app.states)]
    r = W.LIGHT.render(cu, app.states)
    # Aktionsreihe nur mit dem, was der Baustein kann: "Aus" (es gibt eine
    # Aus-Szene) und heller/dunkler (es gibt dimmbare Leuchten; setzt alle
    # gemeinsam um 10 %, siehe command() "__dimall").
    off_ids = W.LIGHT._off_ids(cu, app.states)
    cells = []
    if any(m.get("id") in off_ids for m in W.LIGHT.moods(cu, app.states)) or 778 in off_ids:
        off_id = next((m.get("id") for m in W.LIGHT.moods(cu, app.states) if m.get("id") in off_ids), 778)
        cells.append({"icon": "power", "plain": True,
                      "cmd": {"uuid": c.get("uuidAction"), "cmd": f"changeTo/{off_id}"}})
    if app._dim_subs(c):
        cells += [{"icon": "minus", "cmd": {"uuid": c.get("uuidAction"), "cmd": "__dimall/-10"}},
                  {"icon": "plus", "cmd": {"uuid": c.get("uuidAction"), "cmd": "__dimall/10"}}]
    # Aus-Szene steht schon in der Aktionsreihe -> nicht doppelt als Kachel
    scenes = [i for i in items if not (cells and cells[0].get("icon") == "power"
                                       and i["cmd"]["cmd"] == cells[0]["cmd"]["cmd"])]
    # Detail-Schema fuer Auswahlbausteine: Zustand EINZEILIG ("An · Tag / viel Licht"),
    # damit die Szenenliste Platz hat. Aus-Stimmung steht nur im Aus-Knopf, nie in der Liste;
    # bei Licht aus nennt die Zeile ihren Namen (ausser er lautet selbst "Aus").
    extra = r["label"] if r["on"] else ""
    if not r["on"]:
        _an = next((str(m.get("name") or "") for m in W.LIGHT.moods(cu, app.states)
                    if m.get("id") in active and m.get("id") in _off), "")
        if _an and _an.strip().lower() != "aus":
            extra = _an
    circ = app._light_circuits(c)
    tabs = None
    if circ:
        # Reiter Szenen | Lichtkreise: Wechsel ersetzt die Route (tab), kein neuer Stapel-Eintrag
        tabs = {"k": "mseg", "tabs": True, "items": [
            {"label": "Szenen", "on": tab != "circ", "route": {"view": "control", "id": uuid}},
            {"label": "Lichtkreise", "on": tab == "circ", "route": {"view": "control", "id": uuid, "tab": "circ"}}]}
    if circ and tab == "circ":
        route = {"view": "control", "id": uuid, "tab": "circ"}
        blocks = [tabs, {"k": "mlist", "rows": circ, "fade": len(circ) > 3}]
    else:
        if circ:
            n_on = sum(1 for x in circ if x.get("on"))
            extra = " · ".join(x for x in (extra, f"{n_on} von {len(circ)} Kreisen an") if x)
        blocks = [{"k": "big", "text": "An" if r["on"] else "Aus", "tone": "", "line": True, "extra": extra}]
        pr = app._num(app._state(c, "presence"))
        if pr is not None and int(pr) & 4:
            pon = bool(int(pr) & 2)
            blocks.append({"k": "mline", "text": "", "chip": {"label": "Präsenzerkennung", "on": pon,
                           "cmd": {"uuid": c.get("uuidAction"), "cmd": "presence/off" if pon else "presence/on"}}})
        if tabs:
            blocks.append(tabs)
        blocks.append({"k": "scenes", "items": scenes})
    if cells:
        blocks.append({"k": "row", "act": True, "cells": cells})
    return {"t": "view", "title": W._clean(c.get("name")), "subtitle": r["label"],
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
    return {"t": "view", "title": W._clean(c.get("name")), "route": route,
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
    return {"t": "view", "title": W._clean(c.get("name")), "route": route,
            "anchor": "bottom", "blocks": [
        {"k": "dim", "value": round(pos), "min": round(mn), "max": round(mx), "step": stp, "pm": step10,
         "cmd": {"uuid": ua, "tmpl": "{v}"}},
        {"k": "row", "act": True, "cells": [
            {"icon": "power", "plain": True, "cmd": {"uuid": ua, "cmd": "off"}},
            {"label": f"{round(mx)} %", "cmd": {"uuid": ua, "cmd": "on"}}]},
    ]}


@detail("Colorpicker", "ColorPickerV2", rang=38)
def detail_colorpicker(app, uuid, c, t, route, tab, reihe):
    return {"t": "view", "title": W._clean(c.get("name")), "route": route,
            "anchor": "bottom", "blocks": app._color_blocks(c)}
