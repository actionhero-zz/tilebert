"""Kacheln und Detailseiten: Klima und Lueftung.
Aus App._control_item_build und App._view_control_body
verschoben; app ist die App (frueher self), W die Modulnamen aus webvisu
(Konstanten, Helfer)."""
from __future__ import annotations

from . import W, detail, detail_wenn, kachel, kachel_wenn  # noqa: F401


@kachel("IRoomControllerV2", "IRoomController", rang=3)
def kachel_iroomcontrollerv2_iroomcontroller(app, uuid, c, it, t):
    # Kachel wie die App-Zeile: "22,9° · Eco 22,0°" (Ist · aktiver Modus + gueltiger
    # Sollwert). Farbe/Flackern nur bei echter Arbeit (glow, siehe _irc2/_irc1_glow).
    if t == "IRoomControllerV2":
        z = app._irc2(c)
        ta, nm = z["ta"], z["name"]
        tv = z["lo"] if (z["heat_ok"] and not z["cool_ok"]) else (z["hi"] if (z["cool_ok"] and not z["heat_ok"]) else z["tt"])
        if z["aus"]:
            tv = None
        glow, win, prep = z["glow"], z["win"], z["prep"]
    else:
        z1 = app._irc1(c)
        ta, tv, nm = app._num(app._state(c, "tempActual")), app._num(app._state(c, "tempTarget")), W._kurz_modus(z1["name"] or "")
        glow, win, prep = app._irc1_glow(c, z1), bool(app._state(c, "openWindow")), 0
    parts = [f"{app._fmt_num(ta, '%.1f')}°"] if ta is not None else []
    if nm or tv is not None:
        parts.append(" ".join(x for x in (nm, f"{app._fmt_num(tv, '%.1f')}°" if tv is not None else "") if x))
    if win:
        parts.append("Fenster offen")
    elif prep:
        parts.append("heizt vor" if prep > 0 else "kühlt vor")
    it.update(icon="thermo", nav={"view": "control", "id": uuid},
              on=bool(glow), sublabel=" · ".join(parts) or "Heizung")
    if glow:
        it["glow"] = glow                         # Kachelwert dezent gefaerbt (statisch)
    if glow == "heat":
        it["anim"] = "heat"                       # Symbol flackert dezent (nur Animationsstufe Viel)


@kachel("Ventilation", rang=13)
def kachel_ventilation(app, uuid, c, it, t):
    spd = app._state(c, "speed") or 0
    it.update(icon="fan", on=spd > 0, nav={"view": "control", "id": uuid},
              sublabel=(f"{round(spd)} %" if spd > 0 else "Aus"))


@kachel("ACControl", rang=35)
def kachel_accontrol(app, uuid, c, it, t):
    modes = app._ac_modes(c)
    tt = app._fmt_num(app._state(c, "targetTemperature"), "%.1f")
    it.update(icon="thermo", on=(app._state(c, "status") or 0) != 0,
              nav={"view": "control", "id": uuid},
              sublabel=(" · ".join(x for x in (modes.get(int(app._state(c, "mode") or 0)),
                                               (tt + " °C" if tt else "")) if x) or "Klima"))


@kachel("ClimateControllerUS", rang=37)
def kachel_climatecontrollerus(app, uuid, c, it, t):
    dh = app._state(c, "demandHeat") or 0
    dc = app._state(c, "demandCool") or 0
    it.update(icon="thermo", on=bool(dh or dc),
              nav={"view": "control", "id": uuid},
              sublabel=("Heizt" if dh else ("Kühlt" if dc else "Bereit")))
    active = [e for e in app._klima_einheiten(c) if e["demand"]]
    if active and (dh or dc):
        it["sublabel"] += " · " + app._klima_anzahl(active)


# ---- Detailseiten ----

@detail("IRoomControllerV2", rang=12)
def detail_iroomcontrollerv2(app, uuid, c, t, route, tab, reihe):
    return app._irc2_view(c, route)


@detail("IRoomController", rang=13)
def detail_iroomcontroller(app, uuid, c, t, route, tab, reihe):
    return app._irc1_view(c, route)


@detail("Ventilation", rang=32)
def detail_ventilation(app, uuid, c, t, route, tab, reihe):
    return app._vent_view(c, route)


@detail("ACControl", rang=39)
def detail_accontrol(app, uuid, c, t, route, tab, reihe):
    ua = c.get("uuidAction")
    # An die IRR-Detailseite angeglichen: grosse Ist-Temp oben, Status-
    # zeile, dann 2 Bedienzeilen. Modus/Fan klappen ihre Auswahl inline
    # auf (viele Optionen passen nicht in eine feste Zeile).
    modes = app._ac_modes(c)                           # {id: name}
    fans = app._json_list_map(c, "fanspeeds")          # {id: name}
    on = (app._state(c, "status") or 0) != 0
    def _as_int(v, d=0):
        try:
            return int(float(v))
        except (TypeError, ValueError):
            return d
    cur_mode = _as_int(app._state(c, "mode"))
    cur_fan = _as_int(app._state(c, "fan"))
    tgt = app._state(c, "targetTemperature")
    ist = app._state(c, "temperature")
    try:
        cur_t = float(tgt)
    except (TypeError, ValueError):
        cur_t = 22.0
    try:
        lo = float(app._state(c, "minTemp"))
    except (TypeError, ValueError):
        lo = 5.0
    try:
        hi = float(app._state(c, "maxTemp"))
    except (TypeError, ValueError):
        hi = 40.0
    dn = max(lo, cur_t - 0.5); up = min(hi, cur_t + 0.5)
    # grosse Anzeige = Ist-Temp (wie IRR); Fallback Soll, wenn kein Ist
    try:
        ist_ok = ist is not None and float(ist) > -50
    except (TypeError, ValueError):
        ist_ok = False
    big = (app._fmt_num(ist, "%.1f") + " °C") if ist_ok else "–"   # Soll steht in der Soll-Gruppe, nie als Messwert
    # Zustand eindeutig: aus = "Aus", an = "Läuft · <Modus>" (Modus steht nicht neben "Aus")
    status = ("Läuft · " + modes[cur_mode] if cur_mode in modes else "Läuft") if on else "Aus"
    # Zeile 2: Auto (Schnellzugriff Auto-Modus) + Modus/Fan-Aufklapper
    auto_id = next((mid for mid, nm in modes.items()
                    if (nm or "").strip().lower() == "auto"), None)
    row2 = []
    if auto_id is not None:
        row2.append({"label": modes[auto_id], "on": cur_mode == auto_id,
                     "cmd": {"uuid": ua, "cmd": f"setMode/{auto_id}"}})
    # Modus/Fan oeffnen ein Popup mit der Auswahl (statt Inline-Zeilen)
    if modes:
        row2.append({"label": "Modus", "menu": [
            {"label": nm, "on": mid == cur_mode, "cmd": {"uuid": ua, "cmd": f"setMode/{mid}"}}
            for mid, nm in sorted(modes.items())]})
    if fans:
        row2.append({"label": "Lüfter", "menu": [
            {"label": nm, "on": fid == cur_fan, "cmd": {"uuid": ua, "cmd": f"setFan/{fid}"}}
            for fid, nm in sorted(fans.items())]})
    # Ist gross (Messwert, ohne -/+), Soll als eigene Gruppe "- 22,0° SOLL +",
    # unten eine Reihe: Ein (umschalten), Auto, Modus, Fan
    blocks = [
        {"k": "ist", "text": big},
        {"k": "status", "text": status},
        {"k": "setp", "card": True, "items": [{"text": f"{app._fmt_num(cur_t, '%.1f')}°", "label": "Soll",
                                 "minus": {"uuid": ua, "cmd": f"setTarget/{dn:.1f}"},
                                 "plus": {"uuid": ua, "cmd": f"setTarget/{up:.1f}"},
                                 "b": cur_t, "st": 0.5, "mn": lo, "mx": hi, "cmd": {"uuid": ua, "tmpl": "setTarget/{v}"}}]},
        {"k": "row", "cells": [{"label": "Ein", "on": on, "cmd": {"uuid": ua, "cmd": "off" if on else "on"}}] + row2},
    ]
    return {"t": "view", "title": W._clean(c.get("name")), "route": route,
            "anchor": "bottom", "blocks": blocks}


@detail("ClimateControllerUS", rang=41)
def detail_climatecontrollerus(app, uuid, c, t, route, tab, reihe):
    return app._ccus_view(c, route)
