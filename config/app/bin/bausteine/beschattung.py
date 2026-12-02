"""Kacheln: Beschattung, Tore, Fenster.
Aus App._control_item_build verschoben; app ist die
App (frueher self), W die Modulnamen aus webvisu (Konstanten, Helfer)."""
from __future__ import annotations

from . import W, kachel, kachel_wenn  # noqa: F401


@kachel("Jalousie", rang=1)
def kachel_jalousie(app, uuid, c, it, t):
    r = W.JAL.render(app._with_uuid(uuid), app.states)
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
    _p = W._pos_pct(r.get("pct"))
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
              blind=(100 - (W._pos_pct(pct) or 0)),   # Piktogramm faehrt zu, 100 = geschlossen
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
              winpos=(100 - (W._pos_pct(pct) or 0)),
              sublabel=("Offen" if pct >= 100 else
                        ("Geschlossen" if pct <= 0 else f"{pct}% offen")))
