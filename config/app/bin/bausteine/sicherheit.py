"""Kacheln und Detailseiten: Sicherheit (Alarm, Rauch, Fenster, Briefkasten, Praesenz).
Aus App._control_item_build und App._view_control_body
verschoben; app ist die App (frueher self), W die Modulnamen aus webvisu
(Konstanten, Helfer)."""
from __future__ import annotations

from . import W, detail, detail_wenn, kachel, kachel_wenn  # noqa: F401


@kachel("SmokeAlarm", rang=25)
def kachel_smokealarm(app, uuid, c, it, t):
    ok = (app._state(c, "level") or 0) == 0
    # Ruhe neutral (wie die App), Farbe nur bei Alarm
    it.update(icon="alarm", sublabel=("Alles ok" if ok else "Alarm!"),
              tone=(None if ok else "crit"))


@kachel("AalEmergency", rang=26)
def kachel_aalemergency(app, uuid, c, it, t):
    stt = app._aal_status(c)
    if stt == 1:
        it["anim"] = "ring"
    it.update(icon="alarm", on=stt == 1, tone=("crit" if stt == 1 else ("warn" if stt == 3 else None)),   # Bereit = Ruhe, neutral; pausiert = Hinweis
              nav={"view": "control", "id": uuid}, sublabel=W.AAL_STATUS.get(stt, "Bereit"))


@kachel("NfcCodeTouch", rang=27)
def kachel_nfccodetouch(app, uuid, c, it, t):
    who = app._nfc_last(c)
    off = app._nfc_offline(c)
    it.update(icon="lock", nav={"view": "control", "id": uuid},
              sublabel=("Offline" if off else (who or "Bereit")))
    if off:
        it["tone"] = "warn"


@kachel("PresenceDetector", rang=31)
def kachel_presencedetector(app, uuid, c, it, t):
    on = bool(app._state(c, "active"))
    itxt = W._presence_de(app._text(c, "infoText"))
    it.update(icon="info", on=on,
              sublabel=(itxt if itxt and itxt.lower() not in ("an", "aus")
                        else ("Anwesend" if on else "Abwesend")))
    if on:
        it["colorFixed"] = "#52b881"        # gruen, solange Anwesenheit erkannt


@kachel("WindowMonitor", rang=32)
def kachel_windowmonitor(app, uuid, c, it, t):
    wo, wt = app._win_counts(c, uuid)
    it.update(icon="window", on=(wo + wt) > 0, nav={"view": "control", "id": uuid},
              # Gleiches Fenster-Piktogramm wie beim einzelnen Fenster -
              # Sammelmelder ueber mehrere Fenster, daher nur binaer
              # (irgendeines offen -> kein Kreuz), keine Prozentangabe.
              winpos=(0 if (wo + wt) else 100),
              sublabel=" · ".join(x for x in (f"{wo} offen" if wo else "",
                                              f"{wt} gekippt" if wt else "") if x) or "Alle geschlossen")


@kachel("Alarm", rang=33)
def kachel_alarm(app, uuid, c, it, t):
    armed = bool(app._state(c, "armed"))
    lvl = app._state(c, "level") or 0
    it.update(icon="alarm", on=armed, tone=("crit" if lvl else None),
              nav={"view": "control", "id": uuid},
              sublabel=("Alarm!" if lvl else ("Scharf" if armed else "Unscharf")))


@kachel("MailBox", rang=45)
def kachel_mailbox(app, uuid, c, it, t):
    mail = bool(app._state(c, "mailReceived"))
    pk = bool(app._state(c, "packetReceived"))
    sub = " · ".join(x for x, f in (("Post da", mail), ("Paket da", pk)) if f) or "Leer"
    it.update(icon="mailbox", on=(mail or pk), nav={"view": "control", "id": uuid}, sublabel=sub)
    if mail or pk:
        it["tone"] = "good"   # Kachel gruen getoent, solange Post da ist


# ---- Detailseiten ----

@detail("WindowMonitor", rang=4)
def detail_windowmonitor(app, uuid, c, t, route, tab, reihe):
    windows = (c.get("details") or {}).get("windows") or []
    codes = [x for x in str(app._state(c, "windowStates") or "").split(",") if x != ""]

    def wtext(b):
        return ("offen" if b & 4 else "gekippt" if b & 2 else "offline" if b & 32
                else "verriegelt" if b & 8 else "geschlossen" if b & 1 else "–")

    items = []
    for i, w in enumerate(windows):
        try:
            b = int(float(codes[i])) if i < len(codes) else 0
        except (ValueError, TypeError):
            b = 0
        ent = {"id": f"{uuid}:{i}", "icon": "blind", "on": bool(b & 6),
               "label": W._clean(w.get("name") or f"Fenster {i + 1}"),
               "val": wtext(b)}
        # Nur der Raum (Loxone: window.room = Raum-UUID), sonst der Einbauort
        ent["room"] = (W._clean((app.rooms.get(w.get("room")) or {}).get("name")) if w.get("room") else "") \
            or W._clean(w.get("installPlace"))
        items.append(ent)
    # Offene zuerst, dann gekippte, dann der Rest (sonst Loxone-Reihenfolge),
    # in der beim Aufruf gemerkten Reihenfolge (route reihe, aufruf_route):
    # schliesst jemand ein Fenster, springt keine Zeile mehr weg
    reihe = route.get("reihe")
    folge = W._nach_reihe(list(range(len(items))),
                        reihe if isinstance(reihe, list) else app._fenster_reihe(c))
    items = [items[i] for i in folge]
    # Sammel-Ueberwachung: ist ein Eintrag selbst eine Fensterueberwachung
    # (gleicher Name, z. B. "Fensterueberwachung OG"), stehen hier deren
    # Fenster mit der Etage dahinter - und nur, was offen oder gekippt ist
    sammel = app._fenster_sammel(uuid, items)
    if sammel is not None:
        items = sammel
    # Detail-Schema: grosser Wert, Zeile darunter, Fenster als reine Anzeige-Zeilen
    n_open = sum(1 for x in items if x["val"] == "offen")
    n_tilt = sum(1 for x in items if x["val"] == "gekippt")
    big = f"{n_open} offen" if n_open else ("Alle geschlossen" if not n_tilt else f"{n_tilt} gekippt")
    sub = " · ".join(x for x in (f"{n_tilt} gekippt" if n_open and n_tilt else "",
                                  f"{len(items)} Fenster" if sammel is None else "") if x)
    # val = Zustandswort rechts in der Zeile, vb = hervorgehoben (offen/gekippt)
    rows = [{"id": x["id"], "label": x["label"], "icon": "window", "on": x["on"],
             "sub": x.get("room", ""), "val": x["val"], "vb": x["on"]} for x in items]
    blocks = [{"k": "big", "text": big}, {"k": "status", "text": sub}]
    if rows:
        blocks.append({"k": "scenes", "items": rows})
    return {"t": "view", "title": W._clean(c.get("name")), "route": route, "blocks": blocks}


@detail("SmokeAlarm", rang=21)
def detail_smokealarm(app, uuid, c, t, route, tab, reihe):
    return app._smoke_view(uuid, c, route)


@detail("AalEmergency", rang=22)
def detail_aalemergency(app, uuid, c, t, route, tab, reihe):
    return app._aal_view(uuid, c, route)


@detail("NfcCodeTouch", rang=23)
def detail_nfccodetouch(app, uuid, c, t, route, tab, reihe):
    return app._nfc_view(uuid, c, route)


@detail("PresenceDetector", rang=25)
def detail_presencedetector(app, uuid, c, t, route, tab, reihe):
    on = bool(app._state(c, "active"))
    itxt = app._text(c, "infoText")
    if itxt:
        itxt = W._presence_de(itxt)
    # Wortlaut der App: "Präsenz aktiv" / "Keine Präsenz", dazu "Aktiv seit 09:24 Uhr"
    # (State activeSince, Doku v16). "Deaktivieren bis"/"Präsenz beenden" stehen nicht in der Doku.
    since = app._ts_any(app._state(c, "activeSince")) if on else None
    bits = [f"Aktiv seit {app._hm_rel(since)} Uhr"] if since else []
    if itxt and itxt.lower() not in ("an", "aus"):
        bits.append(itxt)
    return app._big_view(uuid, "info", "Präsenz aktiv" if on else "Keine Präsenz", " · ".join(bits))


@detail("Alarm", rang=26)
def detail_alarm(app, uuid, c, t, route, tab, reihe):
    ua = c.get("uuidAction")
    armed = bool(app._state(c, "armed"))
    lvl = app._state(c, "level") or 0
    # Verzoegerung: armedAt (Unix-Zeit, Doku ab 13.0; armedDelay ist veraltet) in der Zukunft
    at = app._num(app._state(c, "armedAt"), 0) or 0
    atd = app._ts_any(at) if at else None
    delay = bool(atd and atd > W._ms_now_dt()) or bool(app._state(c, "armedDelay") or 0)
    # Wie die App: nur die Aktionen, die im Zustand Sinn ergeben (Doku v16: on, delayedon, off, quit)
    if lvl:
        big, tone, sub = "Alarm", "crit", "Alarm ausgelöst"
        cells = [{"label": "Quittieren", "cmd": {"uuid": ua, "cmd": "quit"}},
                 {"label": "Unscharf stellen", "cmd": {"uuid": ua, "cmd": "off"}}]
    elif armed:
        big, tone, sub = "Scharf", "good", ""
        cells = [{"label": "Unscharf stellen", "cmd": {"uuid": ua, "cmd": "off"}}]
    elif delay:
        big, tone, sub = "Wird scharf", "", "Verzögerung läuft"
        cells = [{"label": "Sofort scharf", "cmd": {"uuid": ua, "cmd": "on"}},
                 {"label": "Unscharf stellen", "cmd": {"uuid": ua, "cmd": "off"}}]
    else:
        big, tone, sub = "Unscharf", "", ""
        cells = [{"label": "Scharf stellen", "cmd": {"uuid": ua, "cmd": "on"}},
                 {"label": "Verzögert scharf", "cmd": {"uuid": ua, "cmd": "delayedon"}}]
    blocks = [{"k": "big", "text": big, **({"tone": tone} if tone else {})}]
    if sub:
        blocks.append({"k": "status", "text": sub})
    # Schalter "Präsenz berücksichtigen" (dismv/0|1, State disabledMove), nur wenn ein
    # Bewegungsmelder angeschlossen ist (details.presenceConnected)
    if (c.get("details") or {}).get("presenceConnected") and "disabledMove" in (c.get("states") or {}):
        pon = not bool(app._state(c, "disabledMove"))
        blocks.append({"k": "mline", "text": "", "chip": {"label": "Präsenz berücksichtigen", "on": pon,
                                                           "cmd": {"uuid": ua, "cmd": "dismv/0" if pon else "dismv/1"}}})
    return {"t": "view", "title": W._clean(c.get("name")), "route": route, "anchor": "bottom",
            "blocks": blocks + [{"k": "row", "act": True, "cells": cells}]}


@detail("MailBox", rang=47)
def detail_mailbox(app, uuid, c, t, route, tab, reihe):
    return app._mail_view(uuid, c, route)
