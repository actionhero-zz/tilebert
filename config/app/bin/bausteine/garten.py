"""Kacheln und Detailseiten: Garten (Bewaesserung).
Aus App._control_item_build und App._view_control_body
verschoben; app ist die App (frueher self), W die Modulnamen aus webvisu
(Konstanten, Helfer)."""
from __future__ import annotations

from . import W, detail, detail_wenn, kachel, kachel_wenn  # noqa: F401


@kachel("Irrigation", rang=44)
def kachel_irrigation(app, uuid, c, it, t):
    act = app._irr_zone(c) != -1   # Doku: currentZone -1 = aus (State "active" gibt es nicht)
    rain = bool(app._state(c, "rainActive"))
    sub = "Bewässert" if act else ("Regenpause" if rain else "Bereit")
    zone = app._irrigation_zone_name(c)
    if act and zone:
        sub += " · " + zone
    it.update(icon="drop", on=act, nav={"view": "control", "id": uuid}, sublabel=sub)


# ---- Detailseiten ----

@detail("Irrigation", rang=46)
def detail_irrigation(app, uuid, c, t, route, tab, reihe):
    return app._irr_view(uuid, c, route)
