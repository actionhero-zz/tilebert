"""Kacheln und Detailseiten: Wecker.
Aus App._control_item_build und App._view_control_body
verschoben; app ist die App (frueher self)."""
from __future__ import annotations

import re
from datetime import timedelta
from urllib.parse import quote

from gemeinsam import _EPOCH_2009, _clean
from mszeit import _ms_dt, _ms_now_dt

from . import detail, detail_wenn, kachel, kachel_wenn  # noqa: F401


@kachel("AlarmClock", rang=34)
def kachel_alarmclock(app, uuid, c, it, t):
    ringing = bool(app._state(c, "isAlarmActive"))
    nxt = _alarm_next_text(app, c)
    has = bool(app._alarm_entries(c))
    rn = _clean((app.rooms.get(c.get("room")) or {}).get("name"))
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
    nxt = _alarm_next_text(app, c)
    entries = app._alarm_entries(c)
    if ringing:
        return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom", "blocks": [
            {"k": "state", "icon": "alarm", "tone": "crit", "text": "Weckt",
             "sub": " · ".join(x for x in next(((e["hm"], e["name"]) for e in entries
                                                if e["id"] == str(app._state(c, "currentEntry"))), ("",)) if x)},
            {"k": "row", "act": True, "cells": [
                {"label": "Schlummern", "cmd": {"uuid": ua, "cmd": "snooze"}},
                {"label": "Aus", "cmd": {"uuid": ua, "cmd": "dismiss"}}]}]}

    def _sub(e):
        # Tage zuerst, der Name nur, wenn er mehr sagt als "Wecker"; Ein/Aus zeigt der Schalter
        name = "" if e["name"].lower() in ("wecker", "weckzeit", "täglicher alarm") and e["repeat"] else e["name"]
        return " · ".join(x for x in (e["repeat"], name) if x)
    # Je Wecker eine Zeile: Schalter = ein/aus (entryList/put mit isActive),
    # Antippen der Zeile oeffnet "Weckzeit stellen". Anlegen/Loeschen gibt es nicht.
    items = [{"id": f"{uuid}:{e['id']}", "label": e["hm"], "sub": _sub(e),
              "on": e["active"], "icon": "alarm",
              "tog": {"on": e["active"], "cmd": {"uuid": ua, "cmd": _alarm_put(e, not e["active"])}},
              "nav": {"view": "control", "id": uuid, "entry": e["id"]}} for e in entries]
    for it in items:   # Name nicht uebertragbar: nur Anzeige (statt still abgelehnter Befehle)
        if it["tog"]["cmd"]["cmd"] is None:
            it.pop("tog")
            it.update(val="Ein" if it["on"] else "Aus", vc="b" if it["on"] else "")
            it.pop("nav")
    # Ueberschrift passend zum Loxone-Zustand: ohne naechste Weckzeit "Wecker"
    # Eingeschaltet, aber keine Zeit gemeldet: nicht "Kein Wecker aktiv" ueber einen aktiven Wecker schreiben
    blocks = [{"k": "big", "text": nxt or ("Nächster Wecktermin unbekannt" if any(e["active"] for e in entries) else "Kein Wecker aktiv")},
              {"k": "status", "text": "Nächster Wecker" if nxt else "" if any(e["active"] for e in entries) else "Wecker"}]
    if items:
        blocks.append({"k": "mlist", "rows": items})
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom", "blocks": blocks}


# ---- Hilfen (frueher App-Methoden) ----

def _alarm_next_text(app, c: dict) -> str:
    """Naechste Weckzeit eines Weckers (AlarmClock) als Text. Loxone liefert
    `nextEntryTime` in Sekunden seit dem 1.1.2009 in UTC (wie beim Briefkasten,
    dort Z. mit _EPOCH_2009); als Wanduhr gelesen stand die Kachel um den
    UTC-Abstand zu frueh. Umrechnung ueber Unix-Zeit in die Ortszeit des
    Miniservers (_ms_dt). 0/leer = kein aktiver Eintrag. Ausgabe z.B.
    'Heute 06:30', 'Morgen 06:30', 'Mo 06:30' oder '24.12. 06:30'."""
    v = app._state(c, "nextEntryTime")
    try:
        ts = int(float(v))
    except (TypeError, ValueError, OverflowError):
        return ""
    if ts <= 0:
        return ""
    try:
        dt = _ms_dt(_EPOCH_2009 + ts)
    except (OverflowError, OSError, ValueError):   # ausserhalb dessen, was die Uhr kennt
        return ""
    jetzt = _ms_now_dt()
    if dt < jetzt - timedelta(minutes=1) and not app._state(c, "isAlarmActive"):
        # Der Miniserver stellt nextEntryTime nicht immer weiter ("Heute 09:00" am Abend).
        # Nur taegliche Weckzeiten: naechste ausrechnen; sonst Uhrzeit ohne falschen Tag.
        aktiv = [e for e in app._alarm_entries(c) if e["active"]]
        if not aktiv or not all(e["daily"] for e in aktiv):
            return dt.strftime("%H:%M")
        tag = jetzt.replace(hour=0, minute=0, second=0, microsecond=0)
        dt = min(z if z > jetzt else z + timedelta(days=1) for z in (tag + timedelta(seconds=e["secs"]) for e in aktiv))
    today = jetzt.date()
    d = (dt.date() - today).days
    hm = dt.strftime("%H:%M")
    if d == 0:
        return "Heute " + hm
    if d == 1:
        return "Morgen " + hm
    if 2 <= d <= 6:
        return ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"][dt.weekday()] + " " + hm
    return dt.strftime("%d.%m.") + " " + hm


def _alarm_put(e: dict, active: bool | None = None, secs: int | None = None) -> str | None:
    """entryList/put/{id}/{name}/{alarmTime s}/{isActive}/{modes|daily} (Doku AlarmClock).
    Eintraege mit Nachtlicht tragen statt der Betriebsarten "daily" (0/1). None, wenn der
    Name Zeichen enthaelt, die kein Befehl transportieren darf (Schraegstrich, ?, #, Backslash, "..", Steuerzeichen)."""
    if not e.get("raw", e["name"]) or re.search(r"[/?#\\\x00-\x1f\x7f]|\.\.", e.get("raw", e["name"])):
        return None
    act = e["active"] if active is None else active
    last = ("1" if e.get("daily") else "0") if e.get("nightLight") else ",".join(e.get("modes") or [])
    return "entryList/put/%s/%s/%d/%d/%s" % (quote(str(e["id"]), safe=""), quote(e.get("raw", e["name"]), safe="-_.()").replace("~", "%7E"),
                                             e["secs"] if secs is None else secs, 1 if act else 0, last)
