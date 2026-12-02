"""Kacheln: Sicherheit (Alarm, Rauch, Fenster, Briefkasten, Praesenz).
Aus App._control_item_build verschoben; app ist die
App (frueher self), W die Modulnamen aus webvisu (Konstanten, Helfer)."""
from __future__ import annotations

from . import W, kachel, kachel_wenn  # noqa: F401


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
