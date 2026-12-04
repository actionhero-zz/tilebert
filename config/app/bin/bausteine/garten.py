"""Kacheln und Detailseiten: Garten (Bewaesserung).
Aus App._control_item_build und App._view_control_body
verschoben; app ist die App (frueher self)."""
from __future__ import annotations

import time

from gemeinsam import _clean

from . import detail, detail_wenn, kachel, kachel_wenn  # noqa: F401


@kachel("Irrigation", rang=44)
def kachel_irrigation(app, uuid, c, it, t):
    act = app._irr_zone(c) != -1   # Doku: currentZone -1 = aus (State "active" gibt es nicht)
    rain = bool(app._state(c, "rainActive"))
    sub = "Bewässert" if act else ("Regenpause" if rain else "Bereit")
    zone = _irrigation_zone_name(app, c)
    if act and zone:
        sub += " · " + zone
    it.update(icon="drop", on=act, nav={"view": "control", "id": uuid}, sublabel=sub)
    # Restzeit-Balken nur, wenn das Panel die Zone selbst gestartet hat (Ende/Start bekannt)
    due = app._irr_due.get(f"{c.get('uuidAction')}|{app._irr_zone(c)}") if act else None
    if due and due.get("end", 0) > time.time() and due.get("start"):
        it["timer"] = {"left": int(due["end"] - time.time()), "total": int(max(1, due["end"] - due["start"]))}


# ---- Detailseiten ----

@detail("Irrigation", rang=46)
def detail_irrigation(app, uuid, c, t, route, tab, reihe):
    return _irr_view(app, uuid, c, route)


# ---- Hilfen (frueher App-Methoden) ----

def _irrigation_zone_name(app, c: dict) -> str:
    """Name der aktuellen Bewaesserungszone. Doku: currentZone -1 = aus, 0..7 = Zone
    (id im zones-JSON, 0-basiert), 8 = alle Zonen."""
    idx = app._irr_zone(c)
    if idx == -1:
        return ""
    if idx == 8:
        return "Alle Zonen"
    zones = app._named_items(app._json_state(c, "zones"))
    for i, (label, z) in enumerate(zones):
        try:
            zid = int(z.get("id", i))
        except (TypeError, ValueError):
            zid = i
        if zid == idx:
            return label
    return f"Zone {idx + 1}"


def _irr_view(app, uuid: str, c: dict, route: dict) -> dict:
    ua = c.get("uuidAction")
    cz = app._irr_zone(c)
    rain = bool(app._state(c, "rainActive"))
    zones = app._named_items(app._json_state(c, "zones"))
    rows, run_name = [], ""
    for i, (label, z) in enumerate(zones):
        try:
            zid = int(z.get("id", i))
        except (TypeError, ValueError):
            zid = i
        dur = app._num(z.get("duration"), 0) or 0
        dmin = min(240, max(1, round(dur / 60))) if dur else 10
        running = cz == zid or cz == 8
        row = {"id": f"{uuid}:{zid}", "icon": "drop", "label": label, "on": running}
        left = (app._irr_due.get(f"{ua}|{zid}") or {}).get("end")
        if running:
            run_name = run_name or label
            row["sub"] = "läuft" + (f" · noch {app._dur(left - time.time())}" if left and left > time.time() else "")
            row["btn"] = {"icon": "stop", "label": "Stopp", "on": True, "cmd": {"uuid": ua, "cmd": "stop"}}
        else:
            row["sub"] = f"Standard {dmin} min" if dur else ""
            row["pill"] = {"label": f"{dmin} min ▾", "menu": [{"label": f"{m} min", "cmd": {"uuid": ua, "cmd": f"__irrig/{zid}/{m * 60}"}}
                                                             for m in sorted(set(app.IRR_DURS) | {dmin})]}
            row["btn"] = {"icon": "play", "label": "Starten", "cmd": {"uuid": ua, "cmd": f"__irrig/{zid}/{dmin * 60}"}}
        rows.append(row)
    if cz == -1:
        big, extra = ("Regenpause" if rain else "Bereit"), ""
    else:
        big, extra = "Läuft", ("Alle Zonen" if cz == 8 else run_name)
    ep = app._state(c, "expectedPrecipitation")
    if ep is not None and cz == -1:
        extra = f"{app._fmt_num(ep, '%.1f mm')} Regen erwartet"
    blocks = [{"k": "big", "text": big, "line": True, "extra": extra}]
    if rows:
        blocks.append({"k": "mlist", "rows": rows, "fade": len(rows) > 3})
    blocks.append({"k": "row", "act": True, "cells": [
        {"label": "Trotz Regen starten" if rain else "Alle starten", "cmd": {"uuid": ua, "cmd": "startForce" if rain else "start"}},
        {"label": "Alle stoppen", "on": cz != -1, "cmd": {"uuid": ua, "cmd": "stop"}}]})
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom", "blocks": blocks}
