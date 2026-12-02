"""Kacheln: Energie.
Aus App._control_item_build verschoben; app ist die
App (frueher self), W die Modulnamen aus webvisu (Konstanten, Helfer)."""
from __future__ import annotations

from . import W, kachel, kachel_wenn  # noqa: F401


@kachel("Fronius", rang=11)
def kachel_fronius(app, uuid, c, it, t):
    prod = app._state(c, "prodCurr")
    it.update(icon="central", nav={"view": "control", "id": uuid},
              sublabel=(app._fmt_num(prod, "%.2fkW") if prod is not None else "PV-Anlage"))


@kachel("SpotPriceOptimizer", rang=36)
def kachel_spotpriceoptimizer(app, uuid, c, it, t):
    preis = app._fmt_num(app._spot_num(c, "current"), (c.get("details") or {}).get("format"))
    an = bool(app._state(c, "active"))
    it.update(icon="central", on=an, nav={"view": "control", "id": uuid},
              sublabel=" · ".join(x for x in ("Ein" if an else "", preis) if x) or "Aus")


@kachel("EFM", rang=41)
def kachel_efm(app, uuid, c, it, t):
    # Energieflussmonitor: Ppwr Erzeugung, Gpwr Netz (+Bezug/-Einspeisung),
    # Spwr Speicher (+Entladen/-Laden), actual0..5 = Knoten aus details.nodes
    fmt = (c.get("details") or {}).get("actualFormat") or "%.2f kW"
    bits = []
    p = app._fmt_num(app._state(c, "Ppwr"), fmt) if app._state(c, "Ppwr") is not None else ""
    if p:
        bits.append("PV " + p)
    g = app._flow_text(app._state(c, "Gpwr"), fmt, "Bezug", "Einspeisung")
    if g:
        bits.append(g)
    it.update(icon="central", nav={"view": "control", "id": uuid},
              sublabel=" · ".join(bits) or "Energiefluss")


@kachel("EnergyManager2", rang=42)
def kachel_energymanager2(app, uuid, c, it, t):
    bits = []
    p = app._fmt_num(app._state(c, "Ppwr"), "%.2f kW") if app._state(c, "Ppwr") is not None else ""
    if p:
        bits.append("PV " + p)
    soc = app._state(c, "Ssoc")
    if soc is not None and (c.get("details") or {}).get("HasSsoc", True):
        bits.append("Speicher " + app._fmt_num(soc, "%.0f") + " %")
    it.update(icon="central", nav={"view": "control", "id": uuid},
              sublabel=" · ".join(bits) or "Energiemanager")


@kachel("PvProductionForecast", rang=43)
def kachel_pvproductionforecast(app, uuid, c, it, t):
    bits = [f"{lbl} {app._fmt_num(v, '%.1f kWh')}"
            for lbl, v in (("Heute", app._state(c, "today")), ("Morgen", app._state(c, "tomorrow")))
            if v is not None]
    it.update(icon="central", nav={"view": "control", "id": uuid},
              sublabel=" · ".join(bits) or "PV-Prognose")
