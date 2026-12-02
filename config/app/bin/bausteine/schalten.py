"""Kacheln: Schalter, Taster, Eingaben.
Aus App._control_item_build verschoben; app ist die
App (frueher self), W die Modulnamen aus webvisu (Konstanten, Helfer)."""
from __future__ import annotations

from . import W, kachel, kachel_wenn  # noqa: F401


@kachel_wenn(lambda t: t in W.SWITCHY, rang=5)
def kachel_switchy(app, uuid, c, it, t):
    on = bool(app._state(c, "active"))
    it.update(on=on, sublabel="Ein" if on else "Aus", icon="switch",
              # Wie in der Loxone-App: Tap auf die Kachel oeffnet die
              # Detailansicht (dort explizite Ein/Aus-Buttons); der
              # eigentliche Schnellschalter ist der kleine Schieber
              # oben rechts in der Kachel (toggle/.tswitch), der die
              # Navigation NICHT ausloest (siehe panel.html: n.onclick
              # prueft .tswitch zuerst, der Schalter selbst stoppt per
              # pointerdown/preventDefault).
              nav={"view": "control", "id": uuid},
              toggle={"on": on, "cmd": {"uuid": c.get("uuidAction"), "cmd": "off" if on else "on"}})


@kachel("TimedSwitch", rang=6)
def kachel_timedswitch(app, uuid, c, it, t):
    # Treppenhaus-/Zeitschalter: kein 'active'-State, sondern
    # 'deactivationDelay' (>0 = laeuft noch N Sek, -1 = dauerhaft an,
    # 0 = aus). 'pulse' startet den Timer, 'off' schaltet aus.
    dd = app._state(c, "deactivationDelay")
    try:
        dd = float(dd if dd is not None else 0)
    except (TypeError, ValueError):
        dd = 0.0
    on = dd != 0
    if dd > 0:
        sub = "noch %d:%02d" % (int(dd) // 60, int(dd) % 60)
    elif dd < 0:
        sub = "Ein"
    else:
        sub = "Aus"
    it.update(on=on, sublabel=sub, icon="bulb",
              nav={"view": "control", "id": uuid},
              toggle={"on": on, "cmd": {"uuid": c.get("uuidAction"), "cmd": "off" if on else "pulse"}})


@kachel("Daytimer", rang=7)
def kachel_daytimer(app, uuid, c, it, t):
    # Wochenschaltuhr: aktueller Wert + ob ein manueller Timer (override) laeuft.
    ov = bool(app._state(c, "override"))
    it.update(icon="info", on=bool(app._state(c, "value")),
              nav={"view": "control", "id": uuid},
              sublabel=app._daytimer_value(c) + (" · Timer läuft" if ov else ""))


@kachel("ValueSelector", "UpDownAnalog", "LeftRightAnalog", rang=9)
def kachel_valueselector_updownanalog_leftrightanalog(app, uuid, c, it, t):
    det = c.get("details") or {}
    it.update(icon="switch", nav={"view": "control", "id": uuid},
              sublabel=app._fmt_num(app._state(c, "value"), det.get("format") or "%.1f"))


@kachel("TextInput", rang=10)
def kachel_textinput(app, uuid, c, it, t):
    it.update(icon="info", nav={"view": "control", "id": uuid},
              sublabel=W.unquote(str(app._state(c, "text") or "")))


@kachel("Webpage", rang=14)
def kachel_webpage(app, uuid, c, it, t):
    det = c.get("details") or {}
    host = W.re.sub(r"^https?://", "", det.get("url") or "").split("/")[0]
    it.update(icon="info", nav={"view": "control", "id": uuid},
              sublabel=(host or "Webseite"))
    img = det.get("image")
    if img and not it.get("iconUrl"):
        it["iconUrl"] = "/icon?p=" + W.quote(img)


@kachel("UpDownDigital", "LeftRightDigital", rang=15)
def kachel_updowndigital_leftrightdigital(app, uuid, c, it, t):
    # Auf/Ab- bzw. Links/Rechts-Taster (keine States) -> Detailseite mit Pfeil-Paar.
    it.update(icon="blind" if t == "UpDownDigital" else "switch", nav={"view": "control", "id": uuid},
              sublabel="Auf / Ab" if t == "UpDownDigital" else "Links / Rechts")


@kachel("Pushbutton", rang=19)
def kachel_pushbutton(app, uuid, c, it, t):
    # Wie Switch/TimedSwitch: Tap auf die Kachel navigiert (Detail mit
    # explizitem "Ausloesen"-Button), der eigentliche Taster ist ein
    # runder Mini-Button oben rechts (siehe .tap im Client) - KEIN
    # Schieber wie bei Switch, da ein Taster keinen dauerhaften
    # Ein/Aus-Zustand hat, nur einen kurzen Impuls.
    it.update(icon="switch", sublabel="Taster",
              nav={"view": "control", "id": uuid},
              tap={"cmd": {"uuid": c.get("uuidAction"), "cmd": "pulse"}})


@kachel("Slider", rang=22)
def kachel_slider(app, uuid, c, it, t):
    det = c.get("details") or {}
    it.update(sublabel=app._fmt_num(app._state(c, "value"), det.get("format", "%.1f")),
              nav={"view": "control", "id": uuid})


@kachel("PulseAt", rang=28)
def kachel_pulseat(app, uuid, c, it, t):
    on = bool(app._state(c, "isActive"))
    nxt = app._pulse_when(c)
    it.update(icon="info", on=on, nav={"view": "control", "id": uuid},
              sublabel=("Impuls aktiv" if on else (nxt or "Kein Zeitpunkt")))


@kachel("Radio", rang=29)
def kachel_radio(app, uuid, c, it, t):
    det = c.get("details") or {}
    outs = det.get("outputs") or {}
    aoi = int(app._state(c, "activeOutput") or 0)
    # Kein Ausgang aktiv: der Text, den Loxone dafuer vergibt (allOff,
    # etwa "Automatik"), wie in der Detailseite; ohne ihn ein Strich (LoxPanel #80).
    ruhe = W._clean(det.get("allOff")) or "–"
    it.update(icon="switch", nav={"view": "control", "id": uuid},
              sublabel=(outs.get(str(aoi)) or (ruhe if aoi == 0 else f"Ausgang {aoi}")))
