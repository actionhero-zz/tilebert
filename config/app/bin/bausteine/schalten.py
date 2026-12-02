"""Kacheln und Detailseiten: Schalter, Taster, Eingaben.
Aus App._control_item_build und App._view_control_body
verschoben; app ist die App (frueher self), W die Modulnamen aus webvisu
(Konstanten, Helfer)."""
from __future__ import annotations

from . import W, detail, detail_wenn, kachel, kachel_wenn  # noqa: F401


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


# ---- Detailseiten ----

@detail("Radio", rang=2)
def detail_radio(app, uuid, c, t, route, tab, reihe):
    ua = c.get("uuidAction")
    det = c.get("details") or {}
    outs = det.get("outputs") or {}
    ao = int(app._state(c, "activeOutput") or 0)
    items = []
    if det.get("allOff"):
        items.append({"id": f"{uuid}:0", "label": det["allOff"], "on": ao == 0,
                      "icon": "stop", "cmd": {"uuid": ua, "cmd": "reset"}})
    for k in sorted(outs, key=lambda x: int(x)):
        items.append({"id": f"{uuid}:{k}", "label": outs[k], "on": ao == int(k),
                      "icon": "mood", "cmd": {"uuid": ua, "cmd": str(k)}})
    # Wie die Lichtszenen: grosse Auswahl-Kacheln 2x2, aktive dunkel.
    cur = next((i["label"] for i in items if i["on"]), "")
    return {"t": "view", "title": W._clean(c.get("name")), "route": route, "anchor": "bottom",
            "blocks": ([{"k": "status", "text": cur}] if cur else []) + [{"k": "scenes", "items": items}]}


@detail("Pushbutton", rang=8)
def detail_pushbutton(app, uuid, c, t, route, tab, reihe):
    ua = c.get("uuidAction")
    hist = app.push_hist.get(uuid) or []
    blocks = []
    if hist:
        h0 = hist[0]
        # Grosser Wert = letzte Ausloesung, darunter Tag + Ergebnis
        # ("small": Hinweis an den Client fuer kleinere Schrift, wo unterstuetzt)
        blocks += [{"k": "big", "text": "Zuletzt ausgelöst", "small": True},
                   {"k": "status", "text": app._push_day(h0["ts"]) + " " + app._push_time(h0["ts"])
                    + ("" if h0.get("ok", True) else " · nicht erfolgreich")}]
        # Die letzten Ausloesungen als reine Anzeige-Zeilen (kein Befehl)
        blocks.append({"k": "scenes", "items": [{
            "id": f"{uuid}:h{i}", "icon": "check" if h.get("ok", True) else "fail",
            "label": app._push_day(h["ts"]) + " " + app._push_time(h["ts"]),
            "sub": ("erfolgreich" if h.get("ok", True) else "nicht erfolgreich") + " · " + (h.get("src") or "Loxone"),
            "on": not h.get("ok", True)} for i, h in enumerate(hist)]})
    else:
        blocks += [{"k": "state", "icon": "switch", "tone": "idle", "text": "Bereit",
                    "sub": "Noch keine Auslösung erfasst"}]
    blocks.append({"k": "row", "act": True, "cells": [{"label": "Auslösen", "cmd": {"uuid": ua, "cmd": "pulse"}}]})
    return {"t": "view", "title": W._clean(c.get("name")), "route": route,
            "anchor": "bottom", "blocks": blocks}


@detail_wenn(lambda t: t in W.SWITCHY, rang=9)
def detail_switchy(app, uuid, c, t, route, tab, reihe):
    ua = c.get("uuidAction")
    on = bool(app._state(c, "active"))
    return {"t": "view", "title": W._clean(c.get("name")), "route": route,
            "anchor": "bottom", "blocks": [
        {"k": "hero", "icon": "switch"},
        {"k": "big", "text": "Ein" if on else "Aus"},
        {"k": "row", "act": True, "cells": [
            {"label": "Ein", "on": on, "cmd": {"uuid": ua, "cmd": "on"}},
            {"label": "Aus", "on": not on, "cmd": {"uuid": ua, "cmd": "off"}},
        ]},
    ]}


@detail("TimedSwitch", rang=10)
def detail_timedswitch(app, uuid, c, t, route, tab, reihe):
    ua = c.get("uuidAction")
    dd = app._state(c, "deactivationDelay")
    try:
        dd = float(dd if dd is not None else 0)
    except (TypeError, ValueError):
        dd = 0.0
    on = dd != 0
    # Gross wie beim Schalter nur "Ein"/"Aus", die Restzeit darunter
    if dd > 0:
        sub = "läuft noch %d:%02d" % (int(dd) // 60, int(dd) % 60)
    elif dd < 0:
        sub = "dauerhaft eingeschaltet"
    else:
        sub = ""
    return {"t": "view", "title": W._clean(c.get("name")), "route": route,
            "anchor": "bottom", "blocks": [
        {"k": "hero", "icon": "bulb"},
        {"k": "big", "text": "Ein" if on else "Aus"},
        *([{"k": "status", "text": sub}] if sub else []),
        {"k": "row", "act": True, "cells": [
            {"label": "Ein", "on": on, "cmd": {"uuid": ua, "cmd": "pulse"}},
            {"label": "Aus", "on": not on, "cmd": {"uuid": ua, "cmd": "off"}},
        ]},
    ]}


@detail("Slider", rang=17)
def detail_slider(app, uuid, c, t, route, tab, reihe):
    ua = c.get("uuidAction")
    det = c.get("details") or {}
    fmt = det.get("format", "%.1f")

    def _f(key, dflt):
        try:
            return float(det.get(key, dflt))
        except (TypeError, ValueError):
            return float(dflt)

    def _n(x):   # ganzzahlig darstellen, wenn ohne Nachkommastelle
        return int(x) if float(x).is_integer() else x
    mn, mx = _f("min", 0), _f("max", 100)
    stp = _f("step", 1) or 1
    val = app._state(c, "value")
    try:
        cur = float(val)
    except (TypeError, ValueError):
        cur = mn
    return {"t": "view", "title": W._clean(c.get("name")), "route": route, "blocks": [
        {"k": "hero", "icon": "info"},
        {"k": "big", "text": app._fmt_num(val, fmt) or "–"},
        {"k": "slider", "icon": "vol", "value": _n(cur), "min": _n(mn),
         "max": _n(mx), "step": _n(stp), "cmd": {"uuid": ua, "tmpl": "{v}"}},
    ]}


@detail("PulseAt", rang=24)
def detail_pulseat(app, uuid, c, t, route, tab, reihe):
    return app._pulse_view(uuid, c, route)


@detail("Daytimer", rang=28)
def detail_daytimer(app, uuid, c, t, route, tab, reihe):
    return app._daytimer_view(c, route)


@detail("ValueSelector", rang=30)
def detail_valueselector(app, uuid, c, t, route, tab, reihe):
    ua = c.get("uuidAction")
    det = c.get("details") or {}
    val = app._state(c, "value") or 0
    mn = app._state(c, "min"); mx = app._state(c, "max"); stp = app._state(c, "step")
    mn = 0 if mn is None else mn
    mx = 100 if mx is None else mx
    stp = stp if isinstance(stp, (int, float)) and stp else 1
    return {"t": "view", "title": W._clean(c.get("name")), "route": route,
            "anchor": "bottom", "blocks": [
        {"k": "hero", "icon": "switch"},
        {"k": "big", "text": app._fmt_num(val, det.get("format") or "%.1f")},
        {"k": "slider", "icon": "vol", "value": val, "min": mn,
         "max": mx, "step": stp, "cmd": {"uuid": ua, "tmpl": "{v}"}},
    ]}


@detail("UpDownAnalog", "LeftRightAnalog", rang=33)
def detail_updownanalog(app, uuid, c, t, route, tab, reihe):
    return app._updown_analog_view(c, route)


@detail("TextInput", rang=34)
def detail_textinput(app, uuid, c, t, route, tab, reihe):
    return app._text_view(c, route)


@detail("Webpage", rang=36)
def detail_webpage(app, uuid, c, t, route, tab, reihe):
    det = c.get("details") or {}
    url = (det.get("urlHd") or det.get("url") or "").strip()
    if url and not W.re.match(r"^https?://", url):
        url = "http://" + url
    return {"t": "view", "title": W._clean(c.get("name")), "route": route,
            "blocks": [{"k": "web", "url": url}]}


@detail("UpDownDigital", "LeftRightDigital", rang=37)
def detail_updowndigital(app, uuid, c, t, route, tab, reihe):
    return app._updown_digital_view(c, route)
