"""Kacheln und Detailseiten: Wecker.
Aus App._control_item_build und App._view_control_body
verschoben; app ist die App (frueher self), W die Modulnamen aus webvisu
(Konstanten, Helfer)."""
from __future__ import annotations

from . import W, detail, detail_wenn, kachel, kachel_wenn  # noqa: F401


@kachel("AlarmClock", rang=34)
def kachel_alarmclock(app, uuid, c, it, t):
    ringing = bool(app._state(c, "isAlarmActive"))
    nxt = app._alarm_next_text(c)
    has = bool(app._alarm_entries(c))
    rn = W._clean((app.rooms.get(c.get("room")) or {}).get("name"))
    if rn:
        it["room"] = rn   # Raum auf der Kachel zeigen (mehrere Wecker unterscheidbar)
    if ringing:
        it["anim"] = "ring"
    it.update(icon="alarm", on=ringing, tone=("crit" if ringing else None),
              nav={"view": "control", "id": uuid},
              sublabel=("Weckt!" if ringing else
                        (nxt or ("Keine Weckzeit aktiv" if has else "Kein Wecker"))))


# ---- Detailseiten ----

@detail("AlarmClock", rang=27)
def detail_alarmclock(app, uuid, c, t, route, tab, reihe):
    ua = c.get("uuidAction")
    ringing = bool(app._state(c, "isAlarmActive"))
    nxt = app._alarm_next_text(c)
    entries = app._alarm_entries(c)
    if ringing:
        return {"t": "view", "title": W._clean(c.get("name")), "route": route, "anchor": "bottom", "blocks": [
            {"k": "state", "icon": "alarm", "tone": "crit", "text": "Weckt",
             "sub": " · ".join(x for x in next(((e["hm"], e["name"]) for e in entries
                                                if e["id"] == str(app._state(c, "currentEntry"))), ("",)) if x)},
            {"k": "row", "act": True, "cells": [
                {"label": "Schlummern", "cmd": {"uuid": ua, "cmd": "snooze"}},
                {"label": "Aus", "cmd": {"uuid": ua, "cmd": "dismiss"}}]}]}

    def _sub(e):
        return " · ".join(x for x in (e["name"], e["repeat"]) if x)   # Ein/Aus zeigt der Schalter
    # Je Wecker eine Zeile: Schalter = ein/aus (entryList/put mit isActive),
    # Antippen der Zeile oeffnet "Weckzeit stellen". Anlegen/Loeschen gibt es nicht.
    items = [{"id": f"{uuid}:{e['id']}", "label": e["hm"], "sub": _sub(e),
              "on": e["active"], "icon": "alarm",
              "tog": {"on": e["active"], "cmd": {"uuid": ua, "cmd": app._alarm_put(e, not e["active"])}},
              "nav": {"view": "control", "id": uuid, "entry": e["id"]}} for e in entries]
    for it in items:   # Name nicht uebertragbar: nur Anzeige (statt still abgelehnter Befehle)
        if it["tog"]["cmd"]["cmd"] is None:
            it["tog"] = {"on": it["on"]}
            it.pop("nav")
    # Ueberschrift passend zum Loxone-Zustand: ohne naechste Weckzeit "Wecker"
    blocks = [{"k": "big", "text": nxt or "Kein Wecker aktiv"},
              {"k": "status", "text": "Nächster Wecker" if nxt else "Wecker"}]
    if items:
        blocks.append({"k": "mlist", "rows": items})
    return {"t": "view", "title": W._clean(c.get("name")), "route": route, "anchor": "bottom", "blocks": blocks}
