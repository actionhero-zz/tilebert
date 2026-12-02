"""Kacheln: Tuersprechanlage.
Aus App._control_item_build verschoben; app ist die
App (frueher self), W die Modulnamen aus webvisu (Konstanten, Helfer)."""
from __future__ import annotations

from . import W, kachel, kachel_wenn  # noqa: F401


@kachel("Intercom", rang=4)
def kachel_intercom(app, uuid, c, it, t):
    ring = bool(app._state(c, "bell"))
    _ev = app._bell_events(c)
    it.update(icon="cam", on=ring,
              sublabel=("Es klingelt" if ring else (("zuletzt " + app._when(_ev[0])) if _ev else "Türsprechanlage")),
              nav={"view": "control", "id": uuid})
    if ring:
        it["tone"] = "crit"
        it["anim"] = "ring"                       # Symbol wackelt wie eine Glocke
