"""Kacheln und Detailseiten: Klima und Lueftung.
Aus App._control_item_build und App._view_control_body
verschoben; app ist die App (frueher self), W die Modulnamen aus webvisu
(Konstanten, Helfer)."""
from __future__ import annotations

import json
from datetime import datetime, timedelta

import mszeit
from gemeinsam import (
    _EPOCH_2009,
    IRC1_BETRIEBSARTEN,
    IRC1_ECO,
    IRC1_KOMFORT_HEIZEN,
    IRC1_KOMFORT_KUEHLEN,
    IRC1_KUEHL_MODI,
    IRC1_MANUELL,
    IRC1_MANUELL_MODI,
    IRC1_NUR_HEIZEN,
    IRC1_NUR_KUEHLEN,
    IRC1_TEMPS,
    IRC1_TIMER_S,
    IRC2_BETRIEBSARTEN,
    IRC2_MANUELL,
    IRC_OVERRIDE_S,
    _clean,
    _kurz_modus,
)
from mszeit import _ms_dt, _ms_now_dt

from . import W, detail, detail_wenn, kachel, kachel_wenn  # noqa: F401


@kachel("IRoomControllerV2", "IRoomController", rang=3)
def kachel_iroomcontrollerv2_iroomcontroller(app, uuid, c, it, t):
    # Kachel wie die App-Zeile: "22,9° · Eco 22,0°" (Ist · aktiver Modus + gueltiger
    # Sollwert). Farbe/Flackern nur bei echter Arbeit (glow, siehe _irc2/_irc1_glow).
    if t == "IRoomControllerV2":
        z = _irc2(app, c)
        ta, nm = z["ta"], z["name"]
        tv = z["lo"] if (z["heat_ok"] and not z["cool_ok"]) else (z["hi"] if (z["cool_ok"] and not z["heat_ok"]) else z["tt"])
        if z["aus"]:
            tv = None
        glow, win, prep = z["glow"], z["win"], z["prep"]
    else:
        z1 = _irc1(app, c)
        ta, tv, nm = app._num(app._state(c, "tempActual")), app._num(app._state(c, "tempTarget")), _kurz_modus(z1["name"] or "")
        glow, win, prep = _irc1_glow(app, c, z1), bool(app._state(c, "openWindow")), 0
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
    modes = _ac_modes(app, c)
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
    active = [e for e in _klima_einheiten(app, c) if e["demand"]]
    if active and (dh or dc):
        it["sublabel"] += " · " + _klima_anzahl(active)


# ---- Detailseiten ----

@detail("IRoomControllerV2", rang=12)
def detail_iroomcontrollerv2(app, uuid, c, t, route, tab, reihe):
    return _irc2_view(app, c, route)


@detail("IRoomController", rang=13)
def detail_iroomcontroller(app, uuid, c, t, route, tab, reihe):
    return _irc1_view(app, c, route)


@detail("Ventilation", rang=32)
def detail_ventilation(app, uuid, c, t, route, tab, reihe):
    return _vent_view(app, c, route)


@detail("ACControl", rang=39)
def detail_accontrol(app, uuid, c, t, route, tab, reihe):
    ua = c.get("uuidAction")
    # An die IRR-Detailseite angeglichen: grosse Ist-Temp oben, Status-
    # zeile, dann 2 Bedienzeilen. Modus/Fan klappen ihre Auswahl inline
    # auf (viele Optionen passen nicht in eine feste Zeile).
    modes = _ac_modes(app, c)                           # {id: name}
    fans = _json_list_map(app, c, "fanspeeds")          # {id: name}
    on = (app._state(c, "status") or 0) != 0
    def _as_int(v, d=0):
        try:
            return int(float(v))
        except (TypeError, ValueError):
            return d
    cur_mode = _as_int(app._state(c, "mode"))
    cur_fan = _as_int(app._state(c, "fan"))
    tgt = app._state(c, "targetTemperature")
    ist = app._state(c, "temperature")
    try:
        cur_t = float(tgt)
    except (TypeError, ValueError):
        cur_t = 22.0
    try:
        lo = float(app._state(c, "minTemp"))
    except (TypeError, ValueError):
        lo = 5.0
    try:
        hi = float(app._state(c, "maxTemp"))
    except (TypeError, ValueError):
        hi = 40.0
    dn = max(lo, cur_t - 0.5); up = min(hi, cur_t + 0.5)
    # grosse Anzeige = Ist-Temp (wie IRR); Fallback Soll, wenn kein Ist
    try:
        ist_ok = ist is not None and float(ist) > -50
    except (TypeError, ValueError):
        ist_ok = False
    big = (app._fmt_num(ist, "%.1f") + " °C") if ist_ok else "–"   # Soll steht in der Soll-Gruppe, nie als Messwert
    # Zustand eindeutig: aus = "Aus", an = "Läuft · <Modus>" (Modus steht nicht neben "Aus")
    status = ("Läuft · " + modes[cur_mode] if cur_mode in modes else "Läuft") if on else "Aus"
    # Zeile 2: Auto (Schnellzugriff Auto-Modus) + Modus/Fan-Aufklapper
    auto_id = next((mid for mid, nm in modes.items()
                    if (nm or "").strip().lower() == "auto"), None)
    row2 = []
    if auto_id is not None:
        row2.append({"label": modes[auto_id], "on": cur_mode == auto_id,
                     "cmd": {"uuid": ua, "cmd": f"setMode/{auto_id}"}})
    # Modus/Fan oeffnen ein Popup mit der Auswahl (statt Inline-Zeilen)
    if modes:
        row2.append({"label": "Modus", "menu": [
            {"label": nm, "on": mid == cur_mode, "cmd": {"uuid": ua, "cmd": f"setMode/{mid}"}}
            for mid, nm in sorted(modes.items())]})
    if fans:
        row2.append({"label": "Lüfter", "menu": [
            {"label": nm, "on": fid == cur_fan, "cmd": {"uuid": ua, "cmd": f"setFan/{fid}"}}
            for fid, nm in sorted(fans.items())]})
    # Ist gross (Messwert, ohne -/+), Soll als eigene Gruppe "- 22,0° SOLL +",
    # unten eine Reihe: Ein (umschalten), Auto, Modus, Fan
    blocks = [
        {"k": "ist", "text": big},
        {"k": "status", "text": status},
        {"k": "setp", "card": True, "items": [{"text": f"{app._fmt_num(cur_t, '%.1f')}°", "label": "Soll",
                                 "minus": {"uuid": ua, "cmd": f"setTarget/{dn:.1f}"},
                                 "plus": {"uuid": ua, "cmd": f"setTarget/{up:.1f}"},
                                 "b": cur_t, "st": 0.5, "mn": lo, "mx": hi, "cmd": {"uuid": ua, "tmpl": "setTarget/{v}"}}]},
        {"k": "row", "cells": [{"label": "Ein", "on": on, "cmd": {"uuid": ua, "cmd": "off" if on else "on"}}] + row2},
    ]
    return {"t": "view", "title": _clean(c.get("name")), "route": route,
            "anchor": "bottom", "blocks": blocks}


@detail("ClimateControllerUS", rang=41)
def detail_climatecontrollerus(app, uuid, c, t, route, tab, reihe):
    return _ccus_view(app, c, route)


# ---- Hilfen (frueher App-Methoden) ----

def _json_list_map(app, c: dict, name: str) -> dict:
    """State-Wert = JSON-Array [{id,name}] -> {id:name}."""
    raw = app._state(c, name)
    try:
        arr = json.loads(raw) if isinstance(raw, str) else raw
    except (ValueError, TypeError):
        return {}
    return {int(x["id"]): x.get("name") for x in (arr or [])
            if isinstance(x, dict) and x.get("id") is not None}


def _ac_modes(app, c: dict) -> dict:
    """ACControl: Modi {id: Name}. Doku 16.0 nennt den State "operatingmodes",
    aeltere Anlagen liefern "operatingModes" - beide annehmen."""
    return _json_list_map(app, c, "operatingmodes") or _json_list_map(app, c, "operatingModes")


def _irc_modes(app, c: dict) -> dict:
    """IRoomControllerV2: Temperatur-/Timer-Modi aus details.timerModes ->
    {id: Name} (z. B. 0=Eco, 1=Komfort, 2=Gebaeudeschutz)."""
    tm = (c.get("details") or {}).get("timerModes") or []
    return {int(m["id"]): _clean(m.get("name"))
            for m in tm if isinstance(m, dict) and m.get("id") is not None}


def _irc_art_short(opm) -> tuple[str, str]:
    """operatingMode -> kurzer Chip-Text + Farbton. Manuell/Automatik steht nur im Menue."""
    if opm is None:
        return "", ""
    if opm < 0:
        return "Aus", ""
    if opm in (0, 3):
        return "Heizen & Kühlen", ""
    if opm in (1, 4):
        return "Heizen", "heat"
    return "Kühlen", "cool"


def _irc_end_dt(end):
    """overrideEntries.end (Sekunden seit 2009, Basis kalibriert) -> Wanduhr des Miniservers."""
    try:
        e = int(float(end))
    except (TypeError, ValueError):
        return None
    if e <= 0:
        return None
    return _ms_dt(e + _EPOCH_2009) if mszeit._IRC_BASE == "utc" else datetime(2009, 1, 1) + timedelta(seconds=e)


def _plan_at(plan: dict, m: int):
    """Tagesplan an Minute m -> (kind, name, bis_min|None, (kind, name) danach|None)."""
    segs = sorted(plan.get("segs") or [], key=lambda s: s["a"])
    cur = next((s for s in segs if s["a"] <= m < s["b"]), None)
    if cur:
        nxt = next((s for s in segs if s["a"] == cur["b"]), None)
        nk = (nxt["k"], nxt["name"]) if nxt else (plan.get("dk"), plan.get("dname"))
        return cur["k"], cur["name"], (cur["b"] if cur["b"] < 1440 else None), nk
    nxt = next((s for s in segs if s["a"] > m), None)
    return (plan.get("dk"), plan.get("dname"), nxt["a"] if nxt else None,
            (nxt["k"], nxt["name"]) if nxt else None)


def _irc2(app, c: dict) -> dict:
    """Zustand IRoomControllerV2 (Strukturdoku v16):
      lo/hi   gueltiger Heiz-/Kuehl-Sollwert des aktiven Modus ("MIN"/"MAX").
              Nur Heizen bzw. nur Kuehlen: tempTarget (belegt). Heizen & Kuehlen:
              aus Komfort/Offsets abgeleitet (Eco = Komfort - absentMinOffset bzw.
              Komfort Kuehlen + absentMaxOffset, Gebaeudeschutz = Frost-/Hitzeschutz).
      glow    "heat"/"cool" nur bei echter Arbeit: Ist unter MIN (Heizbetrieb) bzw.
              ueber MAX (Kuehlbetrieb) oder Vorheizen/Vorkuehlen (prepareState).
              Nie bei Fenster offen, Aus, oder wenn capabilities es gerade ausschliesst.
      ov/man  laufender Override (overrideEntries) bzw. davon von Hand (App/Panel)."""
    n = lambda k: app._num(app._state(c, k))
    det = c.get("details") or {}
    modes = _irc_modes(app, c)
    ta, tt = n("tempActual"), n("tempTarget")
    am = n("activeMode")
    am = int(am) if am is not None else None
    opm = n("operatingMode")
    opm = int(opm) if opm is not None else None
    heat_ok = opm is None or opm in (0, 1, 3, 4)
    cool_ok = opm in (0, 2, 3, 5)
    if opm is None and n("capabilities") is not None:     # ohne operatingMode: aktuelle Faehigkeiten
        heat_ok, cool_ok = bool(int(n("capabilities")) & 1), bool(int(n("capabilities")) & 2)
    single = bool(det.get("singleComfortTemperature", det.get("SingleComfortTemperature")))
    comfort, off = n("comfortTemperature"), n("comfortTemperatureOffset") or 0.0
    ccool, tol = n("comfortTemperatureCool"), n("comfortTolerance") or 0.0
    mino, maxo = n("absentMinOffset") or 0.0, n("absentMaxOffset") or 0.0
    kc = comfort + off if comfort is not None else None
    lo = hi = None
    if am == 1:
        lo, hi = ((kc - tol, kc + tol) if (single and kc is not None) else (kc, ccool))
    elif am == 0:
        lo = comfort - mino if comfort is not None else None
        base = comfort if single else ccool
        hi = base + (mino if single else maxo) if base is not None else None
    elif am == 2:
        lo, hi = n("frostProtectTemperature"), n("heatProtectTemperature")
    elif am == 3:
        lo = hi = tt
    if tt is not None and am != 4:
        if heat_ok and not cool_ok:
            lo = tt
        elif cool_ok and not heat_ok:
            hi = tt
    win = bool(app._state(c, "openWindow"))
    aus = opm == -1 or am == 4
    prep = n("prepareState") or 0
    caps = n("capabilities")
    hcap = caps is None or bool(int(caps) & 1)
    ccap = caps is None or bool(int(caps) & 2)
    glow = ""
    if ta is not None and not win and not aus:
        if heat_ok and hcap and (prep > 0 or (lo is not None and round(ta, 1) < round(lo, 1))):
            glow = "heat"
        elif cool_ok and ccap and (prep < 0 or (hi is not None and round(ta, 1) > round(hi, 1))):
            glow = "cool"
    ents = app._json_state(c, "overrideEntries")
    ents = [ents] if isinstance(ents, dict) else (ents if isinstance(ents, list) else [])
    ents = [e for e in ents if isinstance(e, dict) and int(app._num(e.get("reason"), 0) or 0) not in (6, 7)]
    # mehrere Eintraege: der zuletzt gestartete gilt, bei Gleichstand der von Hand (isTimer)
    ent = max(ents, key=lambda e: (app._num(e.get("start"), 0) or 0, bool(e.get("isTimer")))) if ents else None
    reason = int(n("overrideReason") or 0)
    if ent:
        reason = int(app._num(ent.get("reason"), reason) or 0)
    # Kein eigenes Ablauf-Pruefen: die Zeitbasis von end ist erst nach der Kalibrierung sicher,
    # und der Miniserver leert overrideEntries selbst.
    end_dt = _irc_end_dt(ent.get("end")) if ent else None
    ov = ent is not None and reason not in (6, 7)          # Vorheizen ist kein Override
    name = _kurz_modus(modes.get(am)) if am in modes else {3: "Manuell", 4: "Aus"}.get(am, "")
    hum = n("humidityActual")
    return {"modes": modes, "ta": ta, "tt": tt, "am": am, "opm": opm, "heat_ok": heat_ok, "cool_ok": cool_ok,
            "single": single, "comfort": comfort, "kc": kc, "ccool": ccool, "tol": tol, "mino": mino,
            "lo": lo, "hi": hi, "win": win, "aus": aus, "prep": prep, "glow": glow, "ov": ov,
            # von Hand: Doku overrideEntries.isTimer ("timer has been started via the app"); fehlt das Feld, Grund 0/3/4/5
            "man": ov and (bool(ent.get("isTimer")) if "isTimer" in ent else reason in app.IRC_MANUAL_REASONS), "reason": reason,
            "src": _clean((ent or {}).get("source")) if ent else "",
            "end": end_dt, "name": name,
            "hum": hum if hum is not None and hum > 0 else None,
            "frost": n("frostProtectTemperature")}


def _irc2_target(app, z: dict, kind: str):
    """Sollwert eines Plan-Modus (fuer "Danach Komfort 24,0°")."""
    if kind == "comfort":
        return z["kc"] if not (z["cool_ok"] and not z["heat_ok"]) else z["ccool"]
    if kind == "eco" and z["comfort"] is not None:
        return z["comfort"] - z["mino"]
    return None


def _irc2_lines(app, z: dict, plan: dict | None) -> tuple[str, str, str, str]:
    """(Zustandszeile, Punktfarbe, Fusszeile, Text fuer den Override-Chip)."""
    deg = lambda v: f"{app._fmt_num(v, '%.1f')}°"
    now = _ms_now_dt()
    m = now.hour * 60 + now.minute
    name = z["name"]
    dot = "comfort" if z["am"] == 1 else ("eco" if z["am"] == 0 else "other")
    bits, sub = [], []
    if z["opm"] == -1:
        bits.append("Aus")
    elif z["ov"]:
        bits.append(f"{name} bis {app._hm_rel(z['end'])}" if (z["end"] and name) else name)
        why = (app.IRC_REASON.get(z["reason"]) or (z["src"] if z["reason"] == 8 and z["src"] else "")
               or ("von Hand" if z["man"] else ""))
        if why:
            bits.append(why)
        if z["end"] and plan and plan.get("segs") and z["end"].date() == now.date():
            k, nm, _, _ = _plan_at(plan, z["end"].hour * 60 + z["end"].minute)
            sub.append(f"Danach {nm} nach Zeitplan" if nm else "Danach Zeitplan")
        elif z["man"]:
            sub.append("Danach Zeitplan")
    else:
        bis, nxt = None, None
        if plan and plan.get("segs"):
            _, pnm, bis, nxt = _plan_at(plan, m)
            if pnm and name and pnm != name:      # Modus kommt nicht aus dem Plan (z. B. Praesenz): kein "bis"
                bis = nxt = None
        bits.append(f"{name} bis {bis // 60:02d}:{bis % 60:02d}" if (name and bis is not None) else name)
        if nxt and nxt[1] and nxt[1] != name:
            tv = _irc2_target(app, z, nxt[0])
            d = (z["kc"] - z["comfort"]) if (nxt[0] == "comfort" and z["kc"] is not None and z["comfort"] is not None) else 0
            # -/+ im Eco verstellt den kommenden Komfort: Abweichung sichtbar machen ("+0,5")
            sub.append(f"Danach {nxt[1]}" + (f" {deg(tv)}" if tv is not None else "")
                       + (f" ({'+' if d > 0 else '−'}{app._fmt_num(abs(d), '%.1f')})" if abs(d) >= 0.05 else ""))
    if z["win"] and z["reason"] != 2:
        bits.append("Fenster offen")
    if not z["aus"] and not z["win"]:
        if z["prep"] > 0:
            bits.append("heizt auf Komfort vor")
        elif z["prep"] < 0:
            bits.append("kühlt auf Komfort vor")
        elif z["glow"]:
            bits.append("heizt" if z["glow"] == "heat" else "kühlt")
    if z["single"] and z["heat_ok"] and z["cool_ok"] and z["lo"] is not None and z["hi"] is not None and not z["aus"]:
        sub.insert(0, f"Heizt unter {deg(z['lo'])} · kühlt über {deg(z['hi'])}")
    # -/+ verstellt den Komfort (temporaer). Gilt gerade nicht Komfort und folgt er nicht als Naechstes,
    # steht der Komfortwert trotzdem in der Fusszeile, damit die Aenderung sichtbar ist.
    if (z["am"] in (0,) and z["heat_ok"] and z["kc"] is not None and not z["win"] and not z["aus"]
            and not any(x.startswith("Danach Komfort") for x in sub)):
        d = z["kc"] - (z["comfort"] if z["comfort"] is not None else z["kc"])
        sub.insert(0, f"Komfort {deg(z['kc'])}" + (f" ({'+' if d > 0 else '−'}{app._fmt_num(abs(d), '%.1f')})" if abs(d) >= 0.05 else ""))
    if z["hum"] is not None:
        sub.append(f"Feuchte {app._fmt_num(z['hum'], '%.0f')} %")
    chip = (((f"{name} bis {app._hm_rel(z['end'])}" if z["end"] else name) or "Von Hand") if z["man"] else "Nach Zeitplan")
    return " · ".join(b for b in bits if b), dot, " · ".join(sub), chip


def _irc2_view(app, c: dict, route: dict) -> dict:
    ua = c.get("uuidAction")
    z = _irc2(app, c)
    deg = lambda v: f"{app._fmt_num(v, '%.1f')}°"
    ist = {"k": "ist", "text": f"{app._fmt_num(z['ta'], '%.1f')} °C" if z["ta"] is not None else "–"}
    if z["glow"]:
        ist["glow"] = z["glow"]
    blocks = [ist]
    plan = app._irc_schedule(c, z["modes"])
    line, dot, sub, ovchip = _irc2_lines(app, z, plan)
    art, _ = _irc_betriebsart(app, c)
    txt, tone = _irc_art_short(z["opm"])
    chips = []
    if art:
        chips.append({"text": txt or "Betriebsart", "tone": tone, "menu": art["menu"]})
    elif txt:
        chips.append({"text": txt, "tone": tone})
    chips.append({"text": ovchip, "ph": 1})          # nur Handy: Zeitplan/Override als zweiter Chip
    blocks.append({"k": "chips", "items": chips})
    # Sollwert-Karte: -/+ nur, wenn sie gerade wirken (nicht bei Fenster offen,
    # Gebaeudeschutz, Aus). Heizen: setComfortModeTemp (temporaer, Wert = Komfort-
    # Offset +- 0,5). Kuehlen: Doku kennt keinen temporaeren Befehl -> MAX nur Anzeige
    # (ausser SingleComfortTemperature). Manuell: setManualTemperature.
    adj = not z["win"] and not z["aus"] and z["am"] != 2
    st = 0.5

    def pm(cmd, v):
        # b/st/tmpl: das Panel zaehlt bei schnellem Mehrfach-Tippen lokal weiter (sonst ginge ein Schritt verloren)
        return ({"minus": {"uuid": ua, "cmd": f"{cmd}/{v - st:.1f}"}, "plus": {"uuid": ua, "cmd": f"{cmd}/{v + st:.1f}"},
                 "b": round(v, 2), "st": st, "cmd": {"uuid": ua, "tmpl": cmd + "/{v}"}}
                if (adj and v is not None) else {})
    # setComfortModeTemp erwartet am echten Miniserver (17.1, geprueft 19.10.2026) den
    # Komfort-OFFSET, nicht die Zieltemperatur: /24.5 ergab Komfort 24 + 24,5 = 48,5.
    # Daher Offset +- 0,5 senden (Basis b = aktueller Offset).
    off = (z["kc"] - z["comfort"]) if (z["kc"] is not None and z["comfort"] is not None) else 0.0

    def pmo(v):
        # Offset begrenzen (+-5 K): der Miniserver weist selbst nichts ab (auch 24,5 nicht)
        if not (adj and v is not None):
            return {}
        r = pm("setComfortModeTemp", off)
        r["mn"], r["mx"] = -5, 5
        if off - st < -5:
            r.pop("minus", None)
        if off + st > 5:
            r.pop("plus", None)
        return r
    sets = []
    if z["aus"]:
        pass
    elif z["am"] == 3:
        if z["tt"] is not None:
            sets.append({"text": deg(z["tt"]), "label": "Soll", **pm("setManualTemperature", z["tt"])})
    elif z["single"] and z["heat_ok"] and z["cool_ok"]:
        if z["kc"] is not None:
            sets.append({"text": deg(z["kc"]), "label": "Komfort", **pmo(z["kc"])})
    else:
        if z["heat_ok"] and z["lo"] is not None:
            sets.append({"text": deg(z["lo"]), "label": "MIN", **pmo(z["kc"])})
        if z["cool_ok"] and z["hi"] is not None:
            # Kuehlen: die Doku v16 kennt keinen temporaeren Befehl (setComfortTemperatureCool waere
            # dauerhaft = Konfiguration) -> MAX nur anzeigen; bei SingleComfortTemperature wirkt der Komfort.
            sets.append({"text": deg(z["hi"]), "label": "MAX", **(pmo(z["kc"]) if z["single"] else {})})
    card = {"k": "setp", "card": True, "items": sets, "st": {"text": line, "dot": dot}}
    if plan and plan.get("segs"):
        card["tl"] = plan
    if sub:
        card["sub"] = sub
    blocks.append(card)
    # Komfort | Eco als 1-h-Override (Namen aus details.timerModes), Zeitplan beendet ihn.
    # Gedrueckt ist, was gerade gilt: ein Modus nur bei Override von Hand, sonst Zeitplan.
    if z["modes"]:
        order = sorted(z["modes"].items(), key=lambda x: (0 if "komfort" in (x[1] or "").lower() else 1, x[0]))
        cells = [{"label": _kurz_modus(nm), "on": z["man"] and mid == z["am"],
                  "cmd": {"uuid": ua, "cmd": f"__ircov/{mid}/{IRC_OVERRIDE_S}"}}
                 for mid, nm in order if "schutz" not in (nm or "").lower()]
        cells.append({"label": "Zeitplan", "on": not z["man"], "cmd": {"uuid": ua, "cmd": "stopOverride"}})
        blocks.append({"k": "row", "cells": cells})
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom", "blocks": blocks}


def _irc1_view(app, c: dict, route: dict) -> dict:
    """Alte Raumregelung (v1) sinngemaess wie V2. Befehle laut Strukturdoku:
    settemp/<Nr>/<Wert>, starttimer/<Nr>/<Sekunden>, stoptimer, mode/<Nr>.
    Keine temporaere Komfort-Aenderung und kein Tagesplan in der Doku: -/+
    verstellt Komfort der Periode (bzw. manuell die manuelle Temperatur)."""
    ua = c.get("uuidAction")
    z = _irc1(app, c)
    zz = _irc1_glow(app, c, z)
    art, manuell = _irc_betriebsart(app, c)
    n = lambda k: app._num(app._state(c, k))
    ta, tt = n("tempActual"), n("tempTarget")
    deg = lambda v: f"{app._fmt_num(v, '%.1f')}°"
    ist = {"k": "ist", "text": f"{app._fmt_num(ta, '%.1f')} °C" if ta is not None else "–"}
    if zz:
        ist["glow"] = zz
    blocks = [ist]
    rest = n("override") or 0
    timer = rest > 0
    txt = "Kühlen" if z["kuehlen"] else "Heizen"
    chip = {"text": txt + (" · manuell" if manuell else ""), "tone": "cool" if z["kuehlen"] else "heat"}
    if art:
        chip["menu"] = art["menu"]
    win = bool(app._state(c, "openWindow"))
    name = _kurz_modus(z["name"] or "")
    bits = []
    if name:
        bits.append(f"{name} bis {app._hm_rel(_ms_now_dt() + timedelta(seconds=int(rest)))}" if timer else name)
    mm = int(n("manualMode") or 0)
    if timer and mm in (1, 2, 3):
        bits.append("von Hand")
    elif mm == 4:
        bits.append("Präsenz")
    if win:
        bits.append("Fenster offen")
    blocks.append({"k": "chips", "items": [chip, {"text": (f"{name} bis {bits[0].split(' bis ')[-1]}" if timer and name else "Nach Zeitplan"), "ph": 1}]})
    sets, sub = [], []
    if tt is not None:
        it = {"text": deg(tt), "label": "MAX" if z["kuehlen"] else "MIN"}
        if z["stell"] is not None and not win:
            ix, v = z["stell_ix"], z["stell"]
            it.update(minus={"uuid": ua, "cmd": f"settemp/{ix}/{v - 0.5:.1f}"},
                      plus={"uuid": ua, "cmd": f"settemp/{ix}/{v + 0.5:.1f}"},
                      b=round(v, 2), st=0.5, cmd={"uuid": ua, "tmpl": f"settemp/{ix}/" + "{v}"})
            if ix != IRC1_MANUELL and z["ix"] != z["komfort_ix"]:
                sub.append(f"Komfort {deg(v)}")      # sichtbar machen, was -/+ verstellt
        sets.append(it)
    card = {"k": "setp", "card": True, "items": sets,
            "st": {"text": " · ".join(bits), "dot": "comfort" if z["ix"] == z["komfort_ix"] else ("eco" if z["ix"] == IRC1_ECO else "other")}}
    if sub:
        card["sub"] = " · ".join(sub)
    blocks.append(card)
    blocks.append({"k": "row", "cells": [
        {"label": "Komfort", "on": timer and z["ix"] == z["komfort_ix"],
         "cmd": {"uuid": ua, "cmd": f"starttimer/{z['komfort_ix']}/{IRC1_TIMER_S}"}},
        {"label": IRC1_TEMPS[IRC1_ECO], "on": timer and z["ix"] == IRC1_ECO,
         "cmd": {"uuid": ua, "cmd": f"starttimer/{IRC1_ECO}/{IRC1_TIMER_S}"}},
        {"label": "Zeitplan", "on": not timer, "cmd": {"uuid": ua, "cmd": "stoptimer"}},
    ]})
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom", "blocks": blocks}


def _irc1_glow(app, c: dict, z: dict) -> str:
    """v1: Ventile (falls vorhanden) melden echte Arbeit, sonst Ist gegen Soll der Periode.
    Nie bei Fenster offen oder Stopp."""
    if app._state(c, "openWindow") or app._state(c, "stop"):
        return ""
    if z["prep"]:
        return "heat" if z["prep"] > 0 else "cool"
    ta, tt = app._num(app._state(c, "tempActual")), app._num(app._state(c, "tempTarget"))
    if ta is None or tt is None:
        return ""
    if not z["kuehlen"] and round(ta, 1) < round(tt, 1):
        return "heat"
    if z["kuehlen"] and round(ta, 1) > round(tt, 1):
        return "cool"
    return ""


def _irc1(app, c: dict) -> dict:
    """Zustand der alten Raumregelung (IRoomController, v1):
      kuehlen   laeuft die Kuehlperiode (State mode, IRC1_KUEHL_MODI)
      ix/name   aktive Temperatur (currCoolTempIx bzw. currHeatTempIx)
      stell_ix  Temperatur, die -/+ verstellt: manuell die manuelle, sonst
                Komfort der Periode
      stell     ihr aktueller Wert; None, wenn unbekannt oder relativ zu
                Komfort (dann gibt es kein -/+, statt einen Wert zu raten)
      komfort_ix Komfort der Periode (fuer den Komfort-Knopf)
      prep      fuer _irc_activity: Ventil Heizen > 0 = 1, Kuehlen > 0 = -1"""
    def num(name):
        try:
            return float(app._state(c, name))
        except (TypeError, ValueError):
            return None

    mode = num("mode")
    mode = int(mode) if mode is not None else None
    kuehlen = mode in IRC1_KUEHL_MODI
    ix = num("currCoolTempIx" if kuehlen else "currHeatTempIx")
    ix = int(ix) if ix is not None else None
    komfort_ix = IRC1_KOMFORT_KUEHLEN if kuehlen else IRC1_KOMFORT_HEIZEN
    if mode in IRC1_MANUELL_MODI:
        stell_ix, stell = IRC1_MANUELL, num("tempTarget")
    else:
        stell_ix = komfort_ix
        stell = _irc1_temp(app, c, komfort_ix) if _irc1_absolut(c, komfort_ix) else None
    prep = 1 if (num("valveHeat") or 0) > 0 else (-1 if (num("valveCool") or 0) > 0 else 0)
    return {"kuehlen": kuehlen, "ix": ix, "name": IRC1_TEMPS.get(ix), "stell_ix": stell_ix,
            "stell": stell, "komfort_ix": komfort_ix, "prep": prep}


def _irc_betriebsart(app, c: dict) -> tuple[dict | None, str | None]:
    """Aufklapper "Betriebsart" einer Raumregelung und der Name fuer die
    Statuszeile, wenn manuell geregelt wird (dann laeuft kein Zeitplan).
    V2: State operatingMode, setOperatingMode/<Nr>. Alt: State mode,
    mode/<Nr>; "Automatik, heizt/kuehlt gerade" (1/2) gilt als Automatik,
    details.restrictedToMode blendet Heizen bzw. Kuehlen aus.
    (None, None), wenn der Baustein den State nicht hat."""
    v2 = c.get("type") == "IRoomControllerV2"
    name = "operatingMode" if v2 else "mode"
    ua = c.get("uuidAction")
    if not ua or name not in (c.get("states") or {}):
        return None, None
    try:
        cur = int(float(app._state(c, name)))
    except (TypeError, ValueError):
        cur = None
    if v2:
        arten, befehl, manuell = IRC2_BETRIEBSARTEN, "setOperatingMode", IRC2_MANUELL
        markiert = cur
    else:
        nur = (c.get("details") or {}).get("restrictedToMode")
        weg = {IRC1_NUR_KUEHLEN: {3, 5}, IRC1_NUR_HEIZEN: {4, 6}}.get(nur, set())
        arten = {n: nm for n, nm in IRC1_BETRIEBSARTEN.items() if n not in weg}
        befehl, manuell = "mode", IRC1_MANUELL_MODI
        markiert = 0 if cur in (1, 2) else cur
    zelle = {"label": "Betriebsart", "menu": [
        {"label": nm, "on": n == markiert, "cmd": {"uuid": ua, "cmd": f"{befehl}/{n}"}}
        for n, nm in arten.items()]}
    return zelle, (arten.get(cur) if cur in manuell else None)


def _irc1_temp(app, c: dict, ix: int):
    """Wert der Temperatur Nr. ix: der State "temperatures" ist bei der
    alten Raumregelung eine Liste mit einer UUID je Nummer."""
    lst = (c.get("states") or {}).get("temperatures")
    if not isinstance(lst, list) or not 0 <= ix < len(lst):
        return None
    try:
        return float(app.states.get(lst[ix]))
    except (TypeError, ValueError):
        return None


def _irc1_absolut(c: dict, ix: int) -> bool:
    """details.temperatures[ix].isAbsolute: True = fester Wert, False =
    haengt von Komfort ab. Nummern als Schluessel ("0".."6") oder Liste."""
    tt = (c.get("details") or {}).get("temperatures")
    if isinstance(tt, dict):
        e = tt.get(str(ix), tt.get(ix))
    elif isinstance(tt, list) and 0 <= ix < len(tt):
        e = tt[ix]
    else:
        e = None
    return bool(isinstance(e, dict) and e.get("isAbsolute"))


def _vent_view(app, c: dict, route: dict) -> dict:
    ua = c.get("uuidAction")
    det = c.get("details") or {}
    spd = round(app._num(app._state(c, "speed"), 0))
    modes = [m for m in (det.get("modes") or []) if isinstance(m, dict) and m.get("id") is not None]
    cur = app._state(c, "mode")
    if cur is None:
        cur = app._state(c, "activeMode")
    mname = next((_clean(m.get("name")) for m in modes if str(m.get("id")) == str(cur)), "")
    mid = cur if cur is not None else (modes[0]["id"] if modes else 0)
    try:
        mid = int(float(mid))
    except (TypeError, ValueError):
        mid = 0
    man = lambda sp, md=None: {"uuid": ua, "cmd": f"setTimer/{app.VENT_MANUAL_S}/{max(0, min(100, sp))}/{mid if md is None else md}/-1"}
    bits = []
    try:
        rs = int(float(app._state(c, "ventReason")))
        if rs in app.VENT_REASON:
            bits.append(app.VENT_REASON[rs])
    except (TypeError, ValueError):
        pass
    hu = app._state(c, "humidityIndoor")
    if (det.get("hasIndoorHumidity") or det.get("hasIndorHumidity")) and hu is not None:   # Doku schreibt "hasIndorHumidity"
        bits.append(f"Feuchte {app._fmt_num(hu, '%.0f')} %")
    aq = app._state(c, "airQualityIndoor")
    if aq is not None and (det.get("hasAirQuality") or app._num(aq, 0) > 0):
        bits.append(f"CO₂ {app._fmt_num(aq, '%.0f')} ppm")
    profs = [p for p in (det.get("timerProfiles") or []) if isinstance(p, dict)]
    try:
        atp = int(float(app._state(c, "activeTimerProfile")))
    except (TypeError, ValueError):
        atp = -2
    until = app._ts_any(app._state(c, "overwriteUntil"))
    timer_on = atp != -2 and until is not None and until > _ms_now_dt()
    blocks = [{"k": "ist", "text": f"{spd} %", "minus": man(spd - 10), "plus": man(spd + 10)}]
    line = " · ".join(bits)
    if timer_on:
        pn = "Manuell" if atp == -1 else _clean((profs[atp] if 0 <= atp < len(profs) else {}).get("name")) or "Timer"
        rest = int((until - _ms_now_dt()).total_seconds())
        line = " · ".join(x for x in (pn, "noch " + app._dur(rest), mname) if x)
    ml = {"k": "mline", "text": line}
    info = app._json_state(c, "controlInfo")
    if isinstance(info, dict) and int(app._num(info.get("level"), 0) or 0) > 0:
        ml["text"] = _clean(info.get("title")) or "Hinweis"
        dt = {1: "crit", 2: "glow"}.get(int(app._num(info.get("level"), 0)))   # 1 Fehler, 2 Warnung, 3 Info
        if dt:
            ml["dot"] = dt
    blocks.append(ml)
    # Stosslueften & Co.: die Timer-Profile der Anlage (Namen aus Loxone)
    seg = []
    for i, p in enumerate(profs[:3]):
        sp = p.get("speed") if isinstance(p.get("speed"), dict) else {}
        pm = int(app._num(p.get("defaultMode", (p.get("modes") or [mid])[0] if p.get("modes") else mid), mid))
        seg.append({"label": _clean(p.get("name")) or f"Profil {i + 1}", "on": timer_on and atp == i,
                    "cmd": {"uuid": ua, "cmd": f"setTimer/{int(app._num(p.get('interval'), 900))}/"
                                               f"{int(app._num(sp.get('value'), spd))}/{pm}/{i}"}})
    if seg:
        blocks.append({"k": "mseg", "items": seg})
    cells = []
    if modes:
        cells.append({"label": "Modus", "menu": [{"label": _clean(m.get("name")) or str(m.get("id")),
                                                  "on": str(m.get("id")) == str(cur), "cmd": man(spd, m.get("id"))}
                                                 for m in modes]})
    cells.append({"label": "Automatik", "on": not timer_on, "cmd": {"uuid": ua, "cmd": "setTimer/0"}})
    if isinstance(info, dict) and isinstance(info.get("action"), dict) and info["action"].get("cmd"):
        cells.append({"label": _clean(info["action"].get("name")) or "Quittieren",
                      "cmd": {"uuid": ua, "cmd": str(info["action"]["cmd"])}})
    blocks.append({"k": "row", "act": True, "cells": cells})
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom", "blocks": blocks}


def _klima_einheiten(app, c):
    units = app._json_state(c, "controls")
    out = []
    for e in units if isinstance(units, list) else []:
        u = e.get("uuid") if isinstance(e, dict) else None
        ec = app.controls.get(u) if isinstance(u, str) else None
        if ec:
            out.append({"uuid": u, "demand": bool(e.get("demand")),
                        "name": _clean(ec.get("name")), "typ": ec.get("type"), "room": ec.get("room")})
    names = [e["name"] for e in out]
    for e in out:
        room = _clean((app.rooms.get(e["room"]) or {}).get("name"))
        if names.count(e["name"]) > 1 and room:
            e["name"] += f" ({room})"
    return out


def _klima_anzahl(units):
    n = len(units)
    rooms = all(e["typ"] in ("IRoomController", "IRoomControllerV2") for e in units)
    return f"{n} " + (("Raum" if n == 1 else "Räume") if rooms else ("Anlage" if n == 1 else "Anlagen"))


def _ccus_view(app, c: dict, route: dict) -> dict:
    ua = c.get("uuidAction")
    mode = int(app._num(app._state(c, "mode"), -1))
    dh, dc = app._num(app._state(c, "demandHeat"), 0), app._num(app._state(c, "demandCool"), 0)
    rooms = _klima_einheiten(app, c)
    rooms.sort(key=lambda e: not e["demand"])
    rows, temps = [], []
    for r in rooms:
        ru = r.get("uuid") if isinstance(r, dict) else None
        rc = app.controls.get(ru) or {}
        if not rc:
            continue
        ta = app._num(app._state(rc, "tempActual"))
        if ta is not None:
            temps.append(ta)
        cool = mode == 3 or (mode == 1 and dc > dh)
        key = "comfortTemperatureCool" if cool and app._state(rc, "comfortTemperatureCool") is not None else "comfortTemperature"
        sv = app._num(app._state(rc, key))
        row = {"id": ru, "icon": "thermo", "label": r["name"],
               "sub": (f"Ist {app._fmt_num(ta, '%.1f')} °C" if ta is not None else ""), "nav": {"view": "control", "id": ru}}
        if sv is not None:
            cmd = "setComfortTemperatureCool" if key == "comfortTemperatureCool" else "setComfortTemperature"
            row["val"] = f"Soll {app._fmt_num(sv, '%.1f')}°"
            row["vc"] = "b"
            row["btns"] = [{"icon": "minus", "label": "Soll −0,5", "cmd": {"uuid": rc.get("uuidAction") or ru, "cmd": f"{cmd}/{sv - 0.5:.1f}"}},
                           {"icon": "plus", "label": "Soll +0,5", "cmd": {"uuid": rc.get("uuidAction") or ru, "cmd": f"{cmd}/{sv + 0.5:.1f}"}}]
            row.pop("nav")
        row["sub"] = " · ".join(x for x in ("Mit Anforderung" if r["demand"] else "Ohne Anforderung", row["sub"]) if x)
        # Navigation bleibt neben den Sollwert-Tasten erreichbar.
        row["nav"] = {"view": "control", "id": ru}
        rows.append(row)
    ist = (sum(temps) / len(temps)) if temps else None
    state = "Heizt" if dh else ("Kühlt" if dc else "Bereit")
    bits = [state]
    if rooms:
        bits.append(f"{sum(e['demand'] for e in rooms)}/{_klima_anzahl(rooms)} aktiv")
    hum = app._num(app._state(c, "humidity"))
    if hum:
        bits.append(f"Feuchte {app._fmt_num(hum, '%.0f')} %")
    out = app._num(app._state(c, "actualOutdoorTemp"))
    if out is not None and out > -100:
        bits.append(f"Außen {app._fmt_num(out, '%.1f')} °C")
    tone = "heat" if dh else ("cool" if dc else None)
    blocks = [{"k": "ist", "text": f"{app._fmt_num(ist, '%.1f')} °C" if ist is not None else state, **({"tone": tone} if tone else {})},
              {"k": "mline", "text": " · ".join(bits)}]
    if rows:
        blocks.append({"k": "mlist", "rows": rows, "fade": len(rows) > 2})
    ci = int(app._num((c.get("details") or {}).get("connectedInputs"), 0) or 0)
    if not (ci & 1):   # Doku: details.connectedInputs Bit 0 = Modus per Logik -> dann nicht stellbar
        blocks.append({"k": "mseg", "items": [{"label": nm, "on": mode == m, "cmd": {"uuid": ua, "cmd": f"setMode/{m}"}}
                                              for m, nm in app.CCUS_MODES]})
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom", "blocks": blocks}
