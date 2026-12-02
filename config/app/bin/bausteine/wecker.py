"""Kacheln: Wecker.
Aus App._control_item_build verschoben; app ist die
App (frueher self), W die Modulnamen aus webvisu (Konstanten, Helfer)."""
from __future__ import annotations

from . import W, kachel, kachel_wenn  # noqa: F401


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
