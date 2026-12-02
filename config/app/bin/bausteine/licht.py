"""Kacheln: Licht.
Aus App._control_item_build verschoben; app ist die
App (frueher self), W die Modulnamen aus webvisu (Konstanten, Helfer)."""
from __future__ import annotations

from . import W, kachel, kachel_wenn  # noqa: F401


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
