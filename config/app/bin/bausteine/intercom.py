"""Kacheln und Detailseiten: Tuersprechanlage.
Aus App._control_item_build und App._view_control_body
verschoben; app ist die App (frueher self), W die Modulnamen aus webvisu
(Konstanten, Helfer)."""
from __future__ import annotations

from . import W, detail, detail_wenn, kachel, kachel_wenn  # noqa: F401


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


# ---- Detailseiten ----

@detail("Intercom", rang=14)
def detail_intercom(app, uuid, c, t, route, tab, reihe):
    if tab == "hist":
        return app._intercom_hist(uuid, c)
    v = app._intercom_live(uuid, c, route)
    return v
