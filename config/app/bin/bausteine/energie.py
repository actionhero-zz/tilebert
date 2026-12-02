"""Kacheln und Detailseiten: Energie.
Aus App._control_item_build und App._view_control_body
verschoben; app ist die App (frueher self), W die Modulnamen aus webvisu
(Konstanten, Helfer)."""
from __future__ import annotations

import time
from datetime import datetime

import dienste.statistik
import seiten.tabs
from gemeinsam import _EPOCH_2009, _clean, _spot_zeit
from mszeit import _ms_dt

from . import detail, detail_wenn, kachel, kachel_wenn  # noqa: F401


@kachel("Fronius", rang=11)
def kachel_fronius(app, uuid, c, it, t):
    prod = app._state(c, "prodCurr")
    it.update(icon="central", nav={"view": "control", "id": uuid},
              sublabel=(app._fmt_num(prod, "%.2fkW") if prod is not None else "PV-Anlage"))


@kachel("SpotPriceOptimizer", rang=36)
def kachel_spotpriceoptimizer(app, uuid, c, it, t):
    preis = app._fmt_num(dienste.statistik._spot_num(app, c, "current"), (c.get("details") or {}).get("format"))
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
    g = _flow_text(app, app._state(c, "Gpwr"), fmt, "Bezug", "Einspeisung")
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
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "blocks": [
        {"k": "hero", "icon": "central"},
        {"k": "big", "text": (app._fmt_num(prod, "%.2fkW") if prod is not None else "–")},
        {"k": "status", "text": "Aktuelle Erzeugung"},
        *([{"k": "kpis", "items": rows[:3]}] if rows else []),
    ]}


@detail("SpotPriceOptimizer", rang=40)
def detail_spotpriceoptimizer(app, uuid, c, t, route, tab, reihe):
    return _spot_view(app, uuid, c, route)


@detail("EFM", rang=43)
def detail_efm(app, uuid, c, t, route, tab, reihe):
    det = c.get("details") or {}
    fmt = det.get("actualFormat") or "%.2f kW"
    p = app._state(c, "Ppwr")
    rows = []
    g = _flow_text(app, app._state(c, "Gpwr"), fmt, "Netzbezug", "Einspeisung")
    if g:
        rows.append({"k": "status", "text": g})
    sp = _flow_text(app, app._state(c, "Spwr"), det.get("storageFormat") or fmt,
                         "Speicher entlädt", "Speicher lädt", "Speicher")
    if sp:
        rows.append({"k": "status", "text": sp})
    nodes = app._named_items(det.get("nodes"))
    vals = [(label, app._state(c, f"actual{i}")) for i, (label, _n) in enumerate(nodes[:6])]
    vals = [(label, v) for label, v in vals if v is not None]
    if vals:
        rows.append({"k": "head", "text": "Verbraucher und Quellen"})
        rows += [{"k": "status", "text": f"{label}: {app._fmt_num(v, fmt)}"} for label, v in vals]
    eb = seiten.tabs.energy_blocks(app, uuid)   # Radial auch beim Antippen (4"-Panel ohne Split)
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
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "blocks": blocks}


@detail("EnergyManager2", rang=44)
def detail_energymanager2(app, uuid, c, t, route, tab, reihe):
    v = _em2_view(app, uuid, c, route)
    if v:
        return v
    return _em2_view_old(app, uuid, c, route)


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
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "blocks": [
        {"k": "hero", "icon": "central"},
        {"k": "big", "text": (app._fmt_num(today, "%.1f kWh") if today is not None else "–")},
        {"k": "status", "text": "Erwartete Erzeugung heute"},
        *rows,
    ]}


# ---- Hilfen (frueher App-Methoden) ----

def _flow_text(app, value, fmt: str, pos: str, neg: str, zero: str | None = None) -> str:
    """Leistung mit Richtung: Vorzeichen -> Text (z.B. Bezug/Einspeisung).
    Loxone zaehlt aus Sicht des Hauses: positiv = fliesst ins Haus, also
    Netzbezug bzw. Speicher entlaedt; negativ = Einspeisung bzw. Laden.
    zero: Text fuer 0 (ohne Richtung), sonst gilt 0 als positiv."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return ""
    num = app._fmt_num(abs(v), fmt)
    if not num:   # Fehlwert (Sentinel) -> kein Text
        return ""
    text = zero if (zero and v == 0) else (pos if v >= 0 else neg)
    return f"{text} {num}"


def _spot_zyklus_bis(app, c: dict) -> datetime | None:
    """Bis wann der laufende Zyklus eines Strompreis-Optimierers geht (State
    cycleUntil: Sekunden seit 2009 in UTC, auf Stunden gerundet) in
    Ortszeit; None ohne laufenden Zyklus."""
    ts = app._num(app._state(c, "cycleUntil"))
    if ts is None or ts <= 0 or _EPOCH_2009 + ts <= time.time():
        return None
    try:
        return _ms_dt(_EPOCH_2009 + ts)
    except (OverflowError, OSError, ValueError):   # ausserhalb dessen, was die Uhr kennt
        return None


def _spot_naechster_einsatz(app, uuid: str, c: dict) -> str:
    """Naechster eingeplanter Einsatz aus der Prognose (App.strompreis_prognose):
    aneinander anschliessende eingeplante Intervalle zaehlen als einer.
    Laeuft er schon, "Eingeplant bis 05:00", sonst "Nächster Einsatz 02:00
    bis 05:00"; leer ohne eingeplante Zeit, die noch nicht vorbei ist."""
    jetzt = time.time()
    von = bis = None
    for s, e, _, geplant in dienste.statistik.strompreis_prognose(app, uuid, c)[0] or []:
        if von is None:
            if geplant and e > jetzt:
                von, bis = s, e
        elif geplant and s <= bis:
            bis = max(bis, e)
        else:
            break
    if von is None:
        return ""
    a, z = _ms_dt(von), _ms_dt(bis)
    if von <= jetzt:
        return f"Eingeplant bis {_spot_zeit(z)}"
    return f"Nächster Einsatz {_spot_zeit(a)} bis " + (z.strftime("%H:%M") if z.date() == a.date()
                                                         else _spot_zeit(z))


def _spot_view(app, uuid, c, route):
    """Strompreis-Optimierer (Strukturdoku SpotPriceOptimizer): aktueller Preis,
    Ausgang, laufender Zyklus, naechster Einsatz und die Prognose (Preis und
    eingeplante Zeiten, App.prognose_bloecke), dazu einen Zyklus starten -
    Bedarf und Zeitraum waehlbar, ausser die Logik gibt sie vor - und
    abbrechen. Die Mindestlaufzeit hat keinen Befehl und steht nur da."""
    ua = c.get("uuidAction")
    det = c.get("details") or {}
    an = bool(app._state(c, "active"))
    preis = app._fmt_num(dienste.statistik._spot_num(app, c, "current"), det.get("format"))
    blocks = [{"k": "hero", "icon": "central"},
              {"k": "big", "text": preis or "–", **({"tone": "good"} if an else {})},
              {"k": "status", "text": "Ausgang ein" if an else "Ausgang aus"}]
    bis = _spot_zyklus_bis(app, c)
    if bis:
        blocks.append({"k": "status", "text": f"Zyklus läuft bis {_spot_zeit(bis)}"})
    einsatz = _spot_naechster_einsatz(app, uuid, c)
    if einsatz:
        blocks.append({"k": "status", "text": einsatz})
    # Bedarf und Zeitraum fuellen die Vorlage von "Zyklus starten" (Formular);
    # gibt die Logik einen vor, steht sein Wert fest darin (beim Bedarf 0)
    stufen, vorlage = [], {}
    for name, label, wert, logik, schritt, minimum in (
            ("bedarf", "Bedarf", dienste.statistik._spot_num(app, c, "demand"), det.get("demandByLogic"), 0.25,
             0.25),
            ("zeitraum", "Zeitraum", dienste.statistik._spot_num(app, c, "period"), det.get("periodByLogic"),
             1, 1)):
        if wert is None:
            continue
        b = {"k": "stepper", "label": label, "value": wert, "unit": "h"}
        if logik:
            b["sub"] = "von der Logik vorgegeben"
            vorlage[name] = "0" if name == "bedarf" else f"{wert:g}"
        else:
            # nie unter dem Minimum: Bedarf 0 hiesse "von der Logik", Zeitraum 0 gaebe es nicht
            b.update(name=name, value=max(wert, minimum), step=schritt, min=minimum)
            vorlage[name] = "{" + name + "}"
        stufen.append(b)
    mrt = dienste.statistik._spot_num(app, c, "minRuntime")
    if mrt is not None:
        stufen.append({"k": "stepper", "label": "Mindestlaufzeit", "value": mrt, "unit": "h",
                       **({"sub": "von der Logik vorgegeben"} if det.get("minRuntimeByLogic") else {})})
    tmpl = (f"start/{vorlage['bedarf']}/{vorlage['zeitraum']}"
            if "bedarf" in vorlage and "zeitraum" in vorlage else None)
    if stufen or bis:
        blocks.append({"k": "spotform", "uuid": ua, "fields": stufen,
                       "tmpl": tmpl, "cancel": bool(bis)})
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "blocks": blocks,
            "side": [{"icon": "chart", "label": "Prognose",
                      "nav": {"view": "control", "id": uuid, "tab": "prognose"}}]}


# Energiemanager 2: Lasten freigeben/sperren (activate/deactivate bis Mitternacht,
# automatic = zurueck auf Automatik), wie in der Loxone-App. Prioritaeten bleiben Konfiguration.
def _em2_view(app, uuid: str, c: dict, route: dict) -> dict | None:
    loads = app._json_state(c, "loads")
    loads = [x for x in (loads if isinstance(loads, list) else (list(loads.values()) if isinstance(loads, dict) else []))
             if isinstance(x, dict) and x.get("uuid")]
    if not loads:
        return None
    ua = c.get("uuidAction")
    kp = []
    pv = app._num(app._state(c, "Ppwr"))
    if pv is not None:
        kp.append({"l": "PV", "v": app._fmt_num(pv, "%.1f kW")})
    gv = app._num(app._state(c, "Gpwr"))
    if gv is not None:
        kp.append({"l": "Netzbezug" if gv >= 0 else "Einspeisung", "v": app._fmt_num(abs(gv), "%.1f kW")})
    soc = app._num(app._state(c, "Ssoc"))
    if soc is not None and (c.get("details") or {}).get("HasSsoc", True):
        kp.append({"l": "Speicher", "v": app._fmt_num(soc, "%.0f %%")})
    rows, n_on = [], 0
    for ld in sorted(loads, key=lambda x: app._num(x.get("prio"), 99)):
        on = bool(ld.get("active"))
        n_on += 1 if on else 0
        man_on, man_off = bool(ld.get("activatedManually")), bool(ld.get("deactivatedManually"))
        pw = app._num(ld.get("pwr"))
        bits = [f"Prio {int(app._num(ld.get('prio'), 0)) + 1}"]
        if man_on:
            bits.append("frei bis 24 Uhr")
        elif man_off:
            bits.append("gesperrt bis 24 Uhr")
        elif pw:
            bits.append(app._fmt_num(pw, "%.1f kW"))
        lu = str(ld.get("uuid"))
        row = {"id": lu, "icon": "plug", "label": _clean(ld.get("name")) or "Last", "on": on, "sub": " · ".join(bits),
               "tog": {"on": on, "cmd": {"uuid": ua, "cmd": f"{lu}/{'deactivate' if on else 'activate'}"}}}
        if man_on or man_off:
            row["pill"] = {"label": "Auto", "cmd": {"uuid": ua, "cmd": f"{lu}/automatic"}}
        rows.append(row)
    blocks = []
    if kp:
        blocks.append({"k": "kpis", "items": kp[:3]})
    blocks.append({"k": "mlist", "rows": rows, "head": ["Lasten", f"{n_on} von {len(rows)} frei"], "fade": len(rows) > 3})
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom", "blocks": blocks}


def _em2_view_old(app, uuid: str, c: dict, route: dict) -> dict:
    # Ohne Lasten: wie der Energieflussmonitor (Radial bzw. Kennzahlen)
    det = c.get("details") or {}
    p = app._state(c, "Ppwr")
    kp = []
    gv = app._state(c, "Gpwr")
    if gv is not None:
        kp.append({"l": "Netzbezug" if float(gv or 0) >= 0 else "Einspeisung",
                   "v": app._fmt_num(abs(float(gv or 0)), "%.2f kW")})
    if det.get("HasSpwr", True):
        sv = app._state(c, "Spwr")
        if sv is not None:
            f = float(sv or 0)
            kp.append({"l": "Speicher" if f == 0 else ("Speicher entlädt" if f > 0 else "Speicher lädt"),
                       "v": app._fmt_num(abs(f), "%.2f kW")})
    soc = app._state(c, "Ssoc")
    if soc is not None and det.get("HasSsoc", True):
        mn = app._state(c, "MinSoc")
        kp.append({"l": "Ladestand" + (f" · Reserve {app._fmt_num(mn, '%.0f')} %" if mn is not None else ""),
                   "v": app._fmt_num(soc, "%.0f %%")})
    eb = seiten.tabs.energy_blocks(app, uuid)
    head = ([{"k": "eflow", "e": eb}] if eb else
            [{"k": "big", "text": (app._fmt_num(p, "%.2f kW") if p is not None else "–")},
             {"k": "status", "text": "Aktuelle Erzeugung"}])
    blocks = [*head] + ([{"k": "kpis", "items": kp[:3]}] if kp else [])
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "blocks": blocks}
