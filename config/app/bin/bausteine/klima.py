"""Kacheln: Klima und Lueftung.
Aus App._control_item_build verschoben; app ist die
App (frueher self), W die Modulnamen aus webvisu (Konstanten, Helfer)."""
from __future__ import annotations

from . import W, kachel, kachel_wenn  # noqa: F401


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
