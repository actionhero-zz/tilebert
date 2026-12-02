"""Kacheln und Detailseiten: Sauna und Grillthermometer.
Aus App._control_item_build und App._view_control_body
verschoben; app ist die App (frueher self), W die Modulnamen aus webvisu
(Konstanten, Helfer)."""
from __future__ import annotations

import re
from urllib.parse import quote

from gemeinsam import SAUNA_MODES, _clean

from . import W, detail, detail_wenn, kachel, kachel_wenn  # noqa: F401


@kachel("Sauna", rang=46)
def kachel_sauna(app, uuid, c, it, t):
    act = bool(app._state(c, "active"))
    ta = app._state(c, "tempActual")
    sub = "Ein" if act else "Aus"
    if ta is not None:
        sub += f" · {app._fmt_num(ta, '%.0f')} °C"
    if act:
        tt = app._state(c, "tempTarget")
        if tt is not None:
            sub += f" → {app._fmt_num(tt, '%.0f')} °C"
        md = app._state(c, "mode")
        if isinstance(md, (int, float)) and int(md) in SAUNA_MODES and int(md) != 0:
            sub += f" · {SAUNA_MODES[int(md)]}"
    if (c.get("details") or {}).get("hasVaporizer") and app._state(c, "lessWater"):
        it["tone"] = "warn"
    if app._state(c, "error") or app._state(c, "saunaError"):
        it["tone"] = "crit"
    it.update(icon="thermo", on=act, nav={"view": "control", "id": uuid}, sublabel=sub)


@kachel("SteakThermo", rang=47)
def kachel_steakthermo(app, uuid, c, it, t):
    act = bool(app._state(c, "isActive"))
    temps = _steak_temps(app, c)
    sub = " · ".join(f"{app._fmt_num(v, '%.0f')} °C" for _, v in temps[:2]) if temps else ("Aktiv" if act else "Aus")
    if app._state(c, "greenAlarmActive") or app._state(c, "yellowAlarmActive") or app._state(c, "timerAlarmActive"):
        it["tone"] = "good"
    it.update(icon="thermo", on=act, nav={"view": "control", "id": uuid}, sublabel=sub)


# ---- Detailseiten ----

@detail("Sauna", rang=48)
def detail_sauna(app, uuid, c, t, route, tab, reihe):
    return _sauna_view(app, c, route)


@detail("SteakThermo", rang=49)
def detail_steakthermo(app, uuid, c, t, route, tab, reihe):
    return _steak_view(app, c, route)


# ---- Hilfen (frueher App-Methoden) ----

def _steak_temps(app, c: dict) -> list[tuple[str, float]]:
    """Fuehler-Temperaturen des Grillthermometers aus currentTemperatures
    (Liste von Zahlen oder Objekten mit name/value)."""
    data = app._json_state(c, "currentTemperatures")
    out = []
    for label, e in app._named_items(data):
        v = e.get("value", e.get("temperature", e.get("temp")))
        try:
            out.append((label if not label.isdigit() else f"Fühler {label}", float(v)))
        except (TypeError, ValueError):
            continue
    return out


# Sauna
def _sauna_view(app, c: dict, route: dict) -> dict:
    ua = c.get("uuidAction")
    det = c.get("details") or {}
    act = bool(app._state(c, "active"))
    ta, tt = app._num(app._state(c, "tempActual")), app._num(app._state(c, "tempTarget"))
    err = app._state(c, "error") or app._state(c, "saunaError")
    md = app._state(c, "mode")
    bits = []
    if isinstance(md, (int, float)) and int(md) in SAUNA_MODES and int(md) != 0 and det.get("hasVaporizer"):
        bits.append(SAUNA_MODES[int(md)])
    bits.append("Störung" if err else ("heizt auf" if app._state(c, "power") else
                                       ("Trocknung" if app._state(c, "drying") else
                                        ("Lüftet" if app._state(c, "fan") else ("bereit" if act else "aus")))))
    if det.get("hasDoorSensor") and app._state(c, "doorClosed") == 0:
        bits.append("Tür offen")
    if det.get("hasVaporizer") and app._state(c, "lessWater"):
        bits.append("Wasser nachfüllen")
    ist = {"k": "ist", "text": f"{app._fmt_num(ta, '%.0f')} °C" if ta is not None else "–",
           **({"tone": "crit"} if err else ({"tone": "heat"} if act else {}))}
    sp = None
    if tt is not None:
        # Soll als eigene Gruppe (- 80° SOLL +); der Ist-Wert ist ein Messwert ohne -/+
        base = int(round(tt))
        sp = {"k": "setp", "card": True, "items": [{"text": f"{base}°", "label": "Soll",
                                      "minus": {"uuid": ua, "cmd": f"temp/{base - 1}"},
                                      "plus": {"uuid": ua, "cmd": f"temp/{base + 1}"},
                                      "b": base, "st": 1, "cmd": {"uuid": ua, "tmpl": "temp/{v}"}}]}
    kp = []
    hum = app._num(app._state(c, "humidityActual"))
    if hum is not None and det.get("hasVaporizer"):
        ht = app._num(app._state(c, "humidityTarget"))
        kp.append({"l": "Feuchte", "v": f"{app._fmt_num(hum, '%.0f')} %" + (f" → {app._fmt_num(ht, '%.0f')} %" if ht else "")})
    tb = app._num(app._state(c, "tempBench"))
    if tb is not None:
        kp.append({"l": "Bank", "v": f"{app._fmt_num(tb, '%.0f')} °C"})
    tr = app._num(app._state(c, "timer"), 0)
    tt_tot = app._num(app._state(c, "timerTotal"), 0)
    if tr or tt_tot:
        kp.append({"l": "Timer", "v": app._dur(tr) if tr else app._dur(tt_tot)})
    blocks = [ist, {"k": "mline", "text": " · ".join(bits), **({"dot": "crit"} if err else {})}]
    if sp:
        blocks.append(sp)
    if kp:
        blocks.append({"k": "kpis", "items": kp[:3]})
    cells = [{"label": "Ein", "on": act, "cmd": {"uuid": ua, "cmd": "off" if act else "on"}}]   # Ein-Taste schaltet um (aktiv = an)
    if det.get("hasVaporizer"):
        cells.append({"label": "Programm", "menu": [{"label": nm, "on": isinstance(md, (int, float)) and int(md) == n,
                                                     "cmd": {"uuid": ua, "cmd": f"mode/{n}"}} for n, nm in SAUNA_MODES.items() if n]})   # 0 = Aus (Doku)
    if tt_tot or tr:
        cells.append({"label": "Timer", "on": bool(tr), "cmd": {"uuid": ua, "cmd": "starttimer"}})
    if act:
        fan = bool(app._state(c, "fan"))
        cells.append({"label": "Lüften", "on": fan, "cmd": {"uuid": ua, "cmd": "fanoff" if fan else "fanon"}})
    blocks.append({"k": "row", "act": True, "cells": cells})
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom", "blocks": blocks}


# Touch & Grill
def _steak_view(app, c: dict, route: dict) -> dict:
    ua = c.get("uuidAction")
    info = app._json_state(c, "sensorInfo")
    info = info if isinstance(info, list) else []
    cur = app._json_state(c, "currentTemperatures")
    cur = cur if isinstance(cur, list) else []
    rows = []
    for i in range(max(len(info), len(cur), 0)):
        si = info[i] if i < len(info) and isinstance(info[i], dict) else {}
        if si and si.get("connected") is False:
            continue
        nm = _clean(si.get("name")) or f"Fühler {i + 1}"
        tv = app._num(cur[i] if i < len(cur) else None)
        tg = app._num(si.get("target"))
        if tg is None:
            tg = app._num(app._state(c, "targetYellow" if i == 0 else "targetGreen"))
        row = {"id": f"s{i}", "icon": "flame", "label": nm, "on": tv is not None,
               "sub": f"Ziel {app._fmt_num(tg, '%.0f')} °C" if tg is not None else "",
               "val": f"{app._fmt_num(tv, '%.0f')} °C" if tv is not None else "–", "vc": "b"}
        if tg is not None and not re.search(r"[/?#\\]|\.\.", str(si.get("name") or nm)):   # Name muss mit; nicht uebertragbar -> nur Anzeige
            raw = quote(str(si.get("name") or nm), safe="").replace("~", "%7E")
            row["btns"] = [{"icon": "minus", "label": "Ziel −1", "cmd": {"uuid": ua, "cmd": f"setSensor/{i}/{int(tg) - 1}/{raw}"}},
                           {"icon": "plus", "label": "Ziel +1", "cmd": {"uuid": ua, "cmd": f"setSensor/{i}/{int(tg) + 1}/{raw}"}}]
        rows.append(row)
    ti = app._json_state(c, "timerInfo")
    ti = ti if isinstance(ti, dict) else {}
    trem = app._num(app._state(c, "timerRemaining"), 0) or 0
    tdur = app._num(ti.get("duration"), 0) or 0
    t_on = bool(ti.get("active"))
    shown = trem if t_on else tdur
    mm, ss = divmod(int(shown), 60)
    rows.append({"id": "timer", "icon": "alarm", "label": "Timer", "on": t_on, "sub": "läuft" if t_on else "",
                 "val": f"{mm}:{ss:02d}", "vc": "b",
                 "btns": [] if t_on else [{"icon": "minus", "label": "Timer −1 min", "cmd": {"uuid": ua, "cmd": f"setTimerDuration/{max(60, int(tdur) - 60)}"}},
                                          {"icon": "plus", "label": "Timer +1 min", "cmd": {"uuid": ua, "cmd": f"setTimerDuration/{int(tdur) + 60}"}}]})
    ds = int(app._num(app._state(c, "deviceState"), 0) or 0)
    al = app._text(c, "activeAlarmText")
    line = al or {1: "Gerät offline", 2: "Gerät aus", 3: "Gerätefehler", 4: "Gerät schläft"}.get(ds, "")
    bat = app._num(app._state(c, "batteryStateOfCharge"))
    if bat is not None and not al:
        line = " · ".join(x for x in (line, f"Akku {app._fmt_num(bat, '%.0f')} %") if x)
    blocks = []
    if line:
        blocks.append({"k": "mline", "text": line, **({"dot": "glow"} if al else {})})
    blocks.append({"k": "mlist", "rows": rows})
    cells = [{"label": "Timer starten", "on": t_on, "cmd": {"uuid": ua, "cmd": "startTimer"}},
             {"label": "Timer stoppen", "cmd": {"uuid": ua, "cmd": "stopTimer"}}]
    if al or app._state(c, "yellowAlarmActive") or app._state(c, "greenAlarmActive") or app._state(c, "timerAlarmActive"):
        cells.insert(0, {"label": "Alarm aus", "cmd": {"uuid": ua, "cmd": "quitAlarm"}})
    blocks.append({"k": "row", "act": True, "cells": cells})
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom", "blocks": blocks}
