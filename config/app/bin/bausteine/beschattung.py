"""Kacheln und Detailseiten: Beschattung, Tore, Fenster.
Aus App._control_item_build und App._view_control_body
verschoben; app ist die App (frueher self)."""
from __future__ import annotations

from urllib.parse import unquote

from gemeinsam import JAL, _clean, _pos_pct

from . import detail, detail_wenn, kachel, kachel_wenn  # noqa: F401


@kachel("Jalousie", rang=1)
def kachel_jalousie(app, uuid, c, it, t):
    r = JAL.render(app._with_uuid(uuid), app.states)
    # Fahrt auf der Kachel sichtbar machen: dieselben States, die die
    # Detailansicht schon liest (_view_control_inner). Ohne das steht die
    # Kachel waehrend einer halben Minute Fahrt reglos da.
    s = c.get("states") or {}
    up_move = bool(app.states.get(s.get("up")))
    down_move = bool(app.states.get(s.get("down")))
    # „fährt …" vor der Stellung las sich widerspruechlich: „▲ fährt …
    # 62% zu" wirkt, als sei sie beim Auffahren trotzdem zu. Beides
    # stimmt zwar - sie faehrt auf UND steht gerade auf 62 % geschlossen
    # -, nur stand nichts dazwischen, das die zwei Angaben trennt. Ein
    # Verb benennt die Richtung eindeutig (wie beim Tor, :3219), der
    # Trenner macht die Stellung als zweite Angabe kenntlich.
    sub = r["label"]
    if (c.get("details") or {}).get("isAutomatic") and app._state(c, "autoActive"):
        sub += " · Auto"
    if up_move:
        sub = "▲ öffnet · " + sub
    elif down_move:
        sub = "▼ schließt · " + sub
    # Mini-Buttons oben rechts (wie in der Loxone-App): bewusst per
    # CLICK statt pointerdown gebunden (siehe .updown im Client) -
    # anders als .tctrls, das schon beim Aufsetzen des Fingers
    # ausloest und dabei eine Wisch-Geste kapern wuerde. Ein 'click'
    # feuert nur, wenn kein Scroll/Wisch dazwischenkam - kein
    # Risiko mehr, die Jalousie beim Blättern aus Versehen loszufahren.
    # Gleiche "Tipp waehrend Fahrt = Stop"-Logik wie in der Detailansicht.
    it_updown = {"up": {"cmd": {"uuid": c.get("uuidAction"), "cmd": "stop" if up_move else "up"}},
                 "down": {"cmd": {"uuid": c.get("uuidAction"), "cmd": "stop" if down_move else "down"}}}
    it.update(on=r["on"], sublabel=sub, icon="blind",
              nav={"view": "control", "id": uuid}, updown=it_updown)
    if up_move or down_move:
        it["anim"] = "up" if up_move else "down"   # Symbol wippt in Fahrtrichtung
    _p = _pos_pct(r.get("pct"))
    if _p is not None:
        # Dynamisches Piktogramm statt Positionsring (wie in der
        # Loxone-App): das Fenster im Icon faehrt entsprechend der
        # Stellung zu. 0 = offen, 100 = ganz geschlossen. Der Ring
        # entfiele hier doppelt, deshalb kein "pos" fuer Jalousien.
        it["blind"] = _p


@kachel("Gate", rang=2)
def kachel_gate(app, uuid, c, it, t):
    pct = round((app._state(c, "position") or 0) * 100)
    it.update(on=pct > 0, icon="gate", nav={"view": "control", "id": uuid},
              blind=(100 - (_pos_pct(pct) or 0)),   # Piktogramm faehrt zu, 100 = geschlossen
              blindShape="gate",
              sublabel=("Offen" if pct >= 100 else
                        ("Geschlossen" if pct <= 0 else f"{pct}% offen")))


@kachel("Window", rang=12)
def kachel_window(app, uuid, c, it, t):
    pct = round((app._state(c, "position") or 0) * 100)
    it.update(icon="window", on=pct > 0, nav={"view": "control", "id": uuid},
              # Eigenes Fenster-Piktogramm (Rahmen+Kreuz) statt des
              # Jalousie-Lamellenstils - Kreuz verschwindet proportional
              # beim Oeffnen. 100 = ganz zu (volles Kreuz), 0 = offen.
              winpos=(100 - (_pos_pct(pct) or 0)),
              sublabel=("Offen" if pct >= 100 else
                        ("Geschlossen" if pct <= 0 else f"{pct}% offen")))


# ---- Detailseiten ----

@detail("Jalousie", rang=5)
def detail_jalousie(app, uuid, c, t, route, tab, reihe):
    ua = c.get("uuidAction")
    cu = app._with_uuid(uuid)
    s = c.get("states") or {}
    up_move = bool(app.states.get(s.get("up")))
    down_move = bool(app.states.get(s.get("down")))
    moving = up_move or down_move
    pct = JAL.render(cu, app.states).get("pct")
    # Position steht EINMAL (grosser Wert); die Zeile darunter nennt nur
    # Richtung/Ziel und den Grund (Automatik-, Sperr-, Sicherheitstext).
    det = c.get("details") or {}
    tgt = app._state(c, "targetPosition")
    try:
        tgt = round(float(tgt) * 100) if tgt is not None else None
    except (TypeError, ValueError):
        tgt = None
    if moving:
        line = ("▲ öffnet" if up_move else "▼ schließt") + (f" auf {tgt} %" if tgt is not None and tgt != pct else "")
    else:
        line = _jal_reason(app, c)
    # Im Stand startet die Richtung die Fahrt. Waehrend der Fahrt senden beide Tasten
    # Stop und heissen deshalb auch so (wie "Stopp" beim Tor).
    auf = {"label": "Stopp" if moving else "Auf", "on": up_move, "cmd": {"uuid": ua, "cmd": "stop" if moving else "up"}}
    ab = {"label": "Stopp" if moving else "Ab", "on": down_move, "cmd": {"uuid": ua, "cmd": "stop" if moving else "down"}}
    # Detail-Schema: grosse Stellung (Auf/Ab als runde Knoepfe daneben),
    # Loxone-Text darunter, Aktionspillen unten.
    blocks = [{"k": "shade", "pct": pct, "lbl": True, "up": auf, "down": ab}]
    if not moving and pct is not None:
        # Klartext wie die App ("Geschlossen"/"Geöffnet"), vor dem Loxone-Grund
        line = " · ".join(x for x in ("Geschlossen" if pct >= 100 else "Geöffnet" if pct <= 0 else "Teilweise geschlossen", line) if x)
    ml = {"k": "mline", "text": line}
    if app._state(c, "safetyActive") or app._state(c, "locked"):
        ml["dot"] = "crit"
    if det.get("isAutomatic") and s.get("autoActive"):
        aon = bool(app._state(c, "autoActive"))
        ml["chip"] = {"label": "Automatik", "on": aon, "cmd": {"uuid": ua, "cmd": "NoAuto" if aon else "auto"}}
    if ml.get("text") or ml.get("chip"):
        blocks.append(ml)
    # Lamellen nur beim Raffstore (animation 0); Senden beim Loslassen
    if det.get("animation") in (0, "0") and s.get("shadePosition"):
        try:
            lam = round(float(app._state(c, "shadePosition") or 0) * 100)
        except (TypeError, ValueError):
            lam = 0
        blocks.append({"k": "msld", "items": [{"id": "lam", "label": "Lamellen", "value": lam, "min": 0, "max": 100,
                                               "step": 1, "unit": " %", "track": "lam",
                                               "cmd": {"uuid": ua, "tmpl": "manualLamelle/{v}"}}]})
    blocks += [
        {"k": "row", "act": True, "cells": [
            {"label": "Ganz auf", "cmd": {"uuid": ua, "cmd": "FullUp"}},
            {"label": "Beschatten", "cmd": {"uuid": ua, "cmd": "shade"}},
            {"label": "Ganz ab", "cmd": {"uuid": ua, "cmd": "FullDown"}},
        ]},
    ]
    return {"t": "view", "title": _clean(c.get("name")), "route": route,
            "anchor": "bottom", "blocks": blocks}


@detail("Gate", rang=11)
def detail_gate(app, uuid, c, t, route, tab, reihe):
    ua = c.get("uuidAction")
    pct = round((app._state(c, "position") or 0) * 100)
    active = app._state(c, "active") or 0
    moving = active != 0
    # Wie die Loxone-App: beschriftete Richtungen "Öffnen"/"Schließen" (Pfeil + Text),
    # "Stopp" nur waehrend der Fahrt, sonst "Teilweise öffnen" (partiallyOpen, Doku ab 14.2).
    # Waehrend der Fahrt wippt der Pfeil der Fahrtrichtung (nur Animation an).
    up = {"label": "Öffnen", "on": active > 0, "cmd": {"uuid": ua, "cmd": "stop" if moving else "open"}}
    dn = {"label": "Schließen", "on": active < 0, "cmd": {"uuid": ua, "cmd": "stop" if moving else "close"}}
    status = "Öffnet …" if active > 0 else ("Schließt …" if active < 0 else
                                           ("Geöffnet" if pct >= 100 else ("Geschlossen" if pct <= 0 else "Teilweise geöffnet")))
    cell = ({"label": "Stopp", "cmd": {"uuid": ua, "cmd": "stop"}} if moving else
            {"label": "Teilweise öffnen", "cmd": {"uuid": ua, "cmd": "partiallyOpen"}})
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom", "blocks": [
        {"k": "shade", "pct": pct, "dir": "open", "lbl": True, "up": up, "down": dn},
        {"k": "status", "text": status},
        {"k": "row", "act": True, "cells": [cell]},
    ]}


@detail("Window", rang=31)
def detail_window(app, uuid, c, t, route, tab, reihe):
    ua = c.get("uuidAction")
    pct = round((app._state(c, "position") or 0) * 100)
    return {"t": "view", "title": _clean(c.get("name")), "route": route,
            "anchor": "bottom", "blocks": [
        {"k": "hero", "icon": "blind"},
        {"k": "big", "text": f"{pct}%"},
        {"k": "slider", "icon": "blind", "value": pct, "min": 0, "max": 100, "step": 1,
         "cmd": {"uuid": ua, "tmpl": "moveToPosition/{v}"}},
        {"k": "row", "cells": [
            {"label": "Zu", "cmd": {"uuid": ua, "cmd": "fullclose"}},
            {"label": "Auf", "cmd": {"uuid": ua, "cmd": "fullopen"}}]},
    ]}


# ---- Hilfen (frueher App-Methoden) ----

def _jal_reason(app, c: dict) -> str:
    """Zeile unter der Jalousie-Stellung ohne Prozent: Text der Automatik bzw.
    Grund einer Sperre/Sicherheitsfahrt. Leer, wenn es nichts zu sagen gibt (der
    Automatik-Zustand steht dann im Chip)."""
    for k in ("autoInfoText", "infoText"):
        v = app._state(c, k)
        if v not in (None, "", 0):
            return unquote(str(v))
    if app._state(c, "locked"):
        return "Gesperrt"
    if app._state(c, "safetyActive"):
        return "Sicherheitsfahrt aktiv"
    return ""
