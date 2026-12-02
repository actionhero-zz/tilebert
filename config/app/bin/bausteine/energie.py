"""Kacheln und Detailseiten: Energie.
Aus App._control_item_build und App._view_control_body
verschoben; app ist die App (frueher self), W die Modulnamen aus webvisu
(Konstanten, Helfer)."""
from __future__ import annotations

from . import W, detail, detail_wenn, kachel, kachel_wenn  # noqa: F401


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


# ---- Detailseiten ----

@detail("Fronius", rang=35)
def detail_fronius(app, uuid, c, t, route, tab, reihe):
    prod = app._state(c, "prodCurr")
    rows = []
    for nm, lbl, unit in (("consCurr", "Verbrauch", "%.2fkW"),
                          ("prodCurrDay", "Heute erzeugt", "%.1fkWh"),
                          ("deliveryDay", "Heute eingespeist", "%.1fkWh")):
        v = app._state(c, nm)
        if v is not None:
            rows.append({"l": lbl, "v": app._fmt_num(v, unit)})   # Kennzahl-Kachel
    return {"t": "view", "title": W._clean(c.get("name")), "route": route, "blocks": [
        {"k": "hero", "icon": "central"},
        {"k": "big", "text": (app._fmt_num(prod, "%.2fkW") if prod is not None else "–")},
        {"k": "status", "text": "Aktuelle Erzeugung"},
        *([{"k": "kpis", "items": rows[:3]}] if rows else []),
    ]}


@detail("SpotPriceOptimizer", rang=40)
def detail_spotpriceoptimizer(app, uuid, c, t, route, tab, reihe):
    return app._spot_view(uuid, c, route)


@detail("EFM", rang=43)
def detail_efm(app, uuid, c, t, route, tab, reihe):
    det = c.get("details") or {}
    fmt = det.get("actualFormat") or "%.2f kW"
    p = app._state(c, "Ppwr")
    rows = []
    g = app._flow_text(app._state(c, "Gpwr"), fmt, "Netzbezug", "Einspeisung")
    if g:
        rows.append({"k": "status", "text": g})
    sp = app._flow_text(app._state(c, "Spwr"), det.get("storageFormat") or fmt,
                         "Speicher entlädt", "Speicher lädt", "Speicher")
    if sp:
        rows.append({"k": "status", "text": sp})
    nodes = app._named_items(det.get("nodes"))
    vals = [(label, app._state(c, f"actual{i}")) for i, (label, _n) in enumerate(nodes[:6])]
    vals = [(label, v) for label, v in vals if v is not None]
    if vals:
        rows.append({"k": "head", "text": "Verbraucher und Quellen"})
        rows += [{"k": "status", "text": f"{label}: {app._fmt_num(v, fmt)}"} for label, v in vals]
    eb = app.energy_blocks(uuid)   # Radial auch beim Antippen (4"-Panel ohne Split)
    if eb:
        # Radial gross, darunter bis zu drei Kennzahlen als kleine Kacheln
        kp = []
        if p is not None:
            kp.append({"l": "Erzeugung", "v": app._fmt_num(p, fmt)})
        gp = app._state(c, "Gpwr")
        if gp is not None:
            kp.append({"l": "Netzbezug" if gp >= 0 else "Einspeisung", "v": app._fmt_num(abs(gp), fmt)})
        sc = app._state(c, "selfConsumption")
        if sc is not None:
            # Loxone liefert ohne Erzeugung Unsinn (z.B. 90514) und je nach
            # Version einen Anteil 0..1 statt Prozent -> plausibel machen
            try:
                scv = float(sc)
            except (TypeError, ValueError):
                scv = None
            if scv is not None and 0 <= scv <= 1.0001 and scv != 0:
                scv *= 100
            ok = scv is not None and 0 <= scv <= 100 and (p is None or float(p or 0) > 0)
            kp.append({"l": "PV-Eigenverbrauch", "v": app._fmt_num(scv, "%.0f %%") if ok else "–"})
        blocks = [{"k": "eflow", "e": eb}] + ([{"k": "kpis", "items": kp[:3]}] if kp else [])
    else:
        blocks = [{"k": "hero", "icon": "central"},
                  {"k": "big", "text": (app._fmt_num(p, fmt) if p is not None else "–")},
                  {"k": "status", "text": "Aktuelle Erzeugung"}, *rows]
    return {"t": "view", "title": W._clean(c.get("name")), "route": route, "blocks": blocks}


@detail("EnergyManager2", rang=44)
def detail_energymanager2(app, uuid, c, t, route, tab, reihe):
    v = app._em2_view(uuid, c, route)
    if v:
        return v
    return app._em2_view_old(uuid, c, route)


@detail("PvProductionForecast", rang=45)
def detail_pvproductionforecast(app, uuid, c, t, route, tab, reihe):
    det = c.get("details") or {}
    today = app._state(c, "today")
    rows = []
    for nm, lbl in (("tomorrow", "Morgen"), ("period", "Aktueller Zeitraum"), ("after", "Danach")):
        v = app._state(c, nm)
        if v is not None:
            rows.append({"k": "status", "text": f"{lbl}: {app._fmt_num(v, '%.1f kWh')}"})
    mp = det.get("maxPower")
    if mp is not None:
        rows.append({"k": "status", "text": f"Anlagenleistung {app._fmt_num(mp, '%.1f kW')}"})
    err = app._text(c, "errorInfo")
    if err:
        rows.append({"k": "status", "text": err})
    return {"t": "view", "title": W._clean(c.get("name")), "route": route, "blocks": [
        {"k": "hero", "icon": "central"},
        {"k": "big", "text": (app._fmt_num(today, "%.1f kWh") if today is not None else "–")},
        {"k": "status", "text": "Erwartete Erzeugung heute"},
        *rows,
    ]}
