"""Kacheln und Detailseiten: Sauna und Grillthermometer.
Aus App._control_item_build und App._view_control_body
verschoben; app ist die App (frueher self), W die Modulnamen aus webvisu
(Konstanten, Helfer)."""
from __future__ import annotations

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
        if isinstance(md, (int, float)) and int(md) in W.SAUNA_MODES and int(md) != 0:
            sub += f" · {W.SAUNA_MODES[int(md)]}"
    if (c.get("details") or {}).get("hasVaporizer") and app._state(c, "lessWater"):
        it["tone"] = "warn"
    if app._state(c, "error") or app._state(c, "saunaError"):
        it["tone"] = "crit"
    it.update(icon="thermo", on=act, nav={"view": "control", "id": uuid}, sublabel=sub)


@kachel("SteakThermo", rang=47)
def kachel_steakthermo(app, uuid, c, it, t):
    act = bool(app._state(c, "isActive"))
    temps = app._steak_temps(c)
    sub = " · ".join(f"{app._fmt_num(v, '%.0f')} °C" for _, v in temps[:2]) if temps else ("Aktiv" if act else "Aus")
    if app._state(c, "greenAlarmActive") or app._state(c, "yellowAlarmActive") or app._state(c, "timerAlarmActive"):
        it["tone"] = "good"
    it.update(icon="thermo", on=act, nav={"view": "control", "id": uuid}, sublabel=sub)


# ---- Detailseiten ----

@detail("Sauna", rang=48)
def detail_sauna(app, uuid, c, t, route, tab, reihe):
    return app._sauna_view(c, route)


@detail("SteakThermo", rang=49)
def detail_steakthermo(app, uuid, c, t, route, tab, reihe):
    return app._steak_view(c, route)
