"""Kacheln und Detailseiten: Schalter, Taster, Eingaben.
Aus App._control_item_build und App._view_control_body
verschoben; app ist die App (frueher self)."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from urllib.parse import quote, unquote

from gemeinsam import SWITCHY, _clean
from mszeit import _ms_now_dt

from . import detail, detail_wenn, kachel, kachel_wenn  # noqa: F401


@kachel_wenn(lambda t: t in SWITCHY, rang=5)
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
    if dd > 0:   # Restzeit-Balken auf der Kachel (Gesamtdauer aus deactivationDelayTotal)
        tot = app._num(app._state(c, "deactivationDelayTotal"), 0) or 0
        it["timer"] = {"left": int(dd), "total": int(max(tot, dd))}


@kachel("Daytimer", rang=7)
def kachel_daytimer(app, uuid, c, it, t):
    # Wochenschaltuhr: aktueller Wert + ob ein manueller Timer (override) laeuft.
    ov = bool(app._state(c, "override"))
    it.update(icon="info", on=bool(app._state(c, "value")),
              nav={"view": "control", "id": uuid},
              sublabel=_daytimer_value(app, c) + (" · Timer läuft" if ov else ""))


@kachel("ValueSelector", "UpDownAnalog", "LeftRightAnalog", rang=9)
def kachel_valueselector_updownanalog_leftrightanalog(app, uuid, c, it, t):
    det = c.get("details") or {}
    it.update(icon="switch", nav={"view": "control", "id": uuid},
              sublabel=app._fmt_num(app._state(c, "value"), det.get("format") or "%.1f"))


@kachel("TextInput", rang=10)
def kachel_textinput(app, uuid, c, it, t):
    it.update(icon="info", nav={"view": "control", "id": uuid},
              sublabel=unquote(str(app._state(c, "text") or "")))


@kachel("Webpage", rang=14)
def kachel_webpage(app, uuid, c, it, t):
    det = c.get("details") or {}
    host = re.sub(r"^https?://", "", det.get("url") or "").split("/")[0]
    it.update(icon="info", nav={"view": "control", "id": uuid},
              sublabel=(host or "Webseite"))
    img = det.get("image")
    if img and not it.get("iconUrl"):
        it["iconUrl"] = "/icon?p=" + quote(img)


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
    nxt = _pulse_when(app, c)
    it.update(icon="info", on=on, nav={"view": "control", "id": uuid},
              sublabel=("Impuls aktiv" if on else (nxt or "Kein Zeitpunkt")))


@kachel("Radio", rang=29)
def kachel_radio(app, uuid, c, it, t):
    det = c.get("details") or {}
    outs = det.get("outputs") or {}
    aoi = int(app._state(c, "activeOutput") or 0)
    # Kein Ausgang aktiv: der Text, den Loxone dafuer vergibt (allOff,
    # etwa "Automatik"), wie in der Detailseite; ohne ihn ein Strich (LoxPanel #80).
    ruhe = _clean(det.get("allOff")) or "–"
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
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom",
            "blocks": ([{"k": "big", "text": cur}] if cur else []) + [{"k": "scenes", "items": items}]}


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
                   {"k": "status", "text": _push_day(h0["ts"]) + " " + _push_time(h0["ts"])
                    + ("" if h0.get("ok", True) else " · nicht erfolgreich")}]
        # Die letzten Ausloesungen als reine Anzeige-Zeilen (kein Befehl)
        blocks.append({"k": "scenes", "items": [{
            "id": f"{uuid}:h{i}", "icon": "check" if h.get("ok", True) else "fail",
            "label": _push_day(h["ts"]) + " " + _push_time(h["ts"]),
            "sub": ("erfolgreich" if h.get("ok", True) else "nicht erfolgreich") + " · " + (h.get("src") or "Loxone"),
            "tone": "" if h.get("ok", True) else "crit"} for i, h in enumerate(hist)]})
    else:
        blocks += [{"k": "state", "icon": "switch", "tone": "idle", "text": "Bereit",
                    "sub": "Noch keine Auslösung erfasst"}]
    blocks.append({"k": "row", "act": True, "cells": [{"label": "Auslösen", "cmd": {"uuid": ua, "cmd": "pulse"}}]})
    return {"t": "view", "title": _clean(c.get("name")), "route": route,
            "anchor": "bottom", "blocks": blocks}


@detail_wenn(lambda t: t in SWITCHY, rang=9)
def detail_switchy(app, uuid, c, t, route, tab, reihe):
    ua = c.get("uuidAction")
    on = bool(app._state(c, "active"))
    return {"t": "view", "title": _clean(c.get("name")), "route": route,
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
    return {"t": "view", "title": _clean(c.get("name")), "route": route,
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
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "blocks": [
        {"k": "hero", "icon": "info"},
        {"k": "big", "text": app._fmt_num(val, fmt) or "–"},
        {"k": "slider", "icon": "vol", "value": _n(cur), "min": _n(mn),
         "max": _n(mx), "step": _n(stp), "cmd": {"uuid": ua, "tmpl": "{v}"}},
    ]}


@detail("PulseAt", rang=24)
def detail_pulseat(app, uuid, c, t, route, tab, reihe):
    return _pulse_view(app, uuid, c, route)


@detail("Daytimer", rang=28)
def detail_daytimer(app, uuid, c, t, route, tab, reihe):
    return _daytimer_view(app, c, route)


@detail("ValueSelector", rang=30)
def detail_valueselector(app, uuid, c, t, route, tab, reihe):
    ua = c.get("uuidAction")
    det = c.get("details") or {}
    val = app._state(c, "value") or 0
    mn = app._state(c, "min"); mx = app._state(c, "max"); stp = app._state(c, "step")
    mn = 0 if mn is None else mn
    mx = 100 if mx is None else mx
    stp = stp if isinstance(stp, (int, float)) and stp else 1
    return {"t": "view", "title": _clean(c.get("name")), "route": route,
            "anchor": "bottom", "blocks": [
        {"k": "hero", "icon": "switch"},
        {"k": "big", "text": app._fmt_num(val, det.get("format") or "%.1f")},
        {"k": "slider", "icon": "vol", "value": val, "min": mn,
         "max": mx, "step": stp, "cmd": {"uuid": ua, "tmpl": "{v}"}},
    ]}


@detail("UpDownAnalog", "LeftRightAnalog", rang=33)
def detail_updownanalog(app, uuid, c, t, route, tab, reihe):
    return _updown_analog_view(app, c, route)


@detail("TextInput", rang=34)
def detail_textinput(app, uuid, c, t, route, tab, reihe):
    return _text_view(app, c, route)


@detail("Webpage", rang=36)
def detail_webpage(app, uuid, c, t, route, tab, reihe):
    det = c.get("details") or {}
    url = (det.get("urlHd") or det.get("url") or "").strip()
    if url and not re.match(r"^https?://", url):
        url = "http://" + url
    return {"t": "view", "title": _clean(c.get("name")), "route": route,
            "blocks": [{"k": "web", "url": url}]}


@detail("UpDownDigital", "LeftRightDigital", rang=37)
def detail_updowndigital(app, uuid, c, t, route, tab, reihe):
    return _updown_digital_view(app, c, route)


# ---- Hilfen (frueher App-Methoden) ----

def _daytimer_value(app, c: dict) -> str:
    """Aktueller Wert eines Daytimers als Text: 0/leer -> „Aus"; analog ->
    formatiert (details.format); digital -> „Ein"."""
    val = app._state(c, "value")
    if not val:
        return "Aus"
    det = c.get("details") or {}
    if det.get("analog"):
        return app._fmt_num(val, det.get("format") or "%.1f")
    return "Ein"


# Schaltuhr: Zustand "Aktiv seit 18:00 bis 23:00" + Tageszeitleiste wie die App; Timer per
# startOverride/<wert>/<s>, stopOverride. Analog: EIN Wert (Timer-Wert mit -/+), der aktuelle
# Wert steht in der Zustandszeile (vorher doppelt).
def _daytimer_view(app, c: dict, route: dict) -> dict:
    ua = c.get("uuidAction")
    det = c.get("details") or {}
    analog = bool(det.get("analog"))
    fmt = det.get("format") or "%.1f"
    ovs = app._num(app._state(c, "override"), 0) or 0
    ov = ovs > 0 or bool(app._state(c, "override"))
    mode = app._daytimer_mode(c)

    def kindf(v, dflt):
        # digital: jeder Eintrag ist eine Ein-Zeit (Wert ohne Bedeutung); analog: Wert != Vorgabe
        on = (v != dflt) if analog else True
        return ("comfort" if on else "eco"), (app._fmt_num(v, fmt) if analog else "Ein")
    plan = app._irc_schedule(c, {}, kindf)
    if plan and not analog:
        plan.update(dk="eco", dname="Aus")         # digital: ausserhalb der Eintraege aus
    now = _ms_now_dt()
    m = now.hour * 60 + now.minute
    segs = [x for x in ((plan or {}).get("segs") or []) if x["k"] == "comfort"]
    cur = next((x for x in segs if x["a"] <= m < x["b"]), None)
    nxt = next((x for x in sorted(segs, key=lambda x: x["a"]) if x["a"] > m), None)
    hm = lambda mi: f"{mi // 60:02d}:{mi % 60:02d}"
    val = _daytimer_value(app, c)
    if ov:
        st = f"Timer bis {app._hm_rel(now + timedelta(seconds=int(ovs)))}" if ovs > 0 else "Timer läuft"
    elif analog:
        st = f"Jetzt {val}" + (f" bis {hm(cur['b'])}" if cur else (f" · ab {hm(nxt['a'])} {nxt['name']}" if nxt else ""))
    elif app._state(c, "value"):     # Zustand aus dem Ausgang (value), der Plan liefert nur die Zeiten
        st = f"Aktiv seit {hm(cur['a'])} bis {hm(cur['b'])}" if cur else "Ein"
    else:
        st = "Aus" + (f" · nächster Start {hm(nxt['a'])}" if nxt else "")
    on = bool(app._state(c, "value"))
    blocks = []
    if not (analog and not ov):
        blocks.append({"k": "big", "text": val})
    card = {"k": "setp", "card": True, "items": [], "st": {"text": st, "dot": "comfort" if (on or ov) else "other"}}
    if plan and plan.get("segs"):
        card["tl"] = plan
    if mode:
        card["sub"] = mode
    val_t = 1
    if analog and not ov:
        mm = re.search(r"%\.(\d+)f", fmt)
        stp = 0.5 if (mm and int(mm.group(1)) > 0) else 1
        curv = app._num(app._state(c, "value"), 0)
        vv = app._dt_val.get(ua)
        vv = curv if vv is None else vv
        vv = round(round(vv / stp) * stp, 2)
        g = lambda x: f"{x:g}"
        card["items"] = [{"text": app._fmt_num(vv, fmt), "label": "Wert im Timer",
                          "minus": {"uuid": ua, "cmd": f"__dtval/{g(round(vv - stp, 2))}"},
                          "plus": {"uuid": ua, "cmd": f"__dtval/{g(round(vv + stp, 2))}"}}]
        val_t = g(vv)
    blocks.append(card)
    if ov:
        blocks.append({"k": "row", "cells": [{"label": "Timer beenden", "cmd": {"uuid": ua, "cmd": "stopOverride"}}]})
    else:
        blocks.append({"k": "row", "wrap": True, "cells": [
            {"label": f"{m_} min", "cmd": {"uuid": ua, "cmd": f"startOverride/{val_t}/{m_ * 60}"}} for m_ in (15, 30, 60, 90)]})
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom", "blocks": blocks}


# Texteingabe: aktueller Text, Freitext senden (nur grosse Geraete, das Panel entscheidet)
def _text_view(app, c: dict, route: dict) -> dict:
    txt = unquote(str(app._state(c, "text") or ""))
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom", "blocks": [
        {"k": "minput", "capt": "Aktuell", "cur": txt or "–", "ph": "Text eingeben", "max": 120,
         "cmd": {"uuid": c.get("uuidAction")}}]}


# Auf/Ab, Links/Rechts: je Baustein ein Pfeil-Paar. Digital: gedrueckt halten (…On/…Off);
# Links/Rechts: Up = rechts, Down = links (Doku). Analog: Wert ± step in min..max.
def _updown_digital_view(app, c: dict, route: dict) -> dict:
    ua = c.get("uuidAction")
    lr = c.get("type") == "LeftRightDigital"
    a = {"icon": "left" if lr else "up", "label": "Links" if lr else "Auf", "hold": True,
         "cmd": {"uuid": ua, "cmd": "DownOn" if lr else "UpOn"}, "release": {"uuid": ua, "cmd": "DownOff" if lr else "UpOff"}}
    b = {"icon": "right" if lr else "down", "label": "Rechts" if lr else "Ab", "hold": True,
         "cmd": {"uuid": ua, "cmd": "UpOn" if lr else "DownOn"}, "release": {"uuid": ua, "cmd": "UpOff" if lr else "DownOff"}}
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom", "blocks": [
        {"k": "hero", "icon": "switch" if lr else "blind"},
        {"k": "status", "text": "Gedrückt halten"},
        {"k": "row", "cells": [a, b], "pad": True}]}


def _updown_analog_view(app, c: dict, route: dict) -> dict:
    ua = c.get("uuidAction")
    det = c.get("details") or {}
    v = app._num(app._state(c, "value"), 0)
    mn, mx = app._num(det.get("min"), 0), app._num(det.get("max"), 100)
    st = app._num(det.get("step"), 1) or 1
    fmt = det.get("format") or "%.1f"
    nd = lambda x: ("%g" % round(x, 6))
    lr = c.get("type") == "LeftRightAnalog"
    ist = {"k": "ist", "text": app._fmt_num(v, fmt) or "–"}
    if v - st >= mn - 1e-9:
        ist["minus"] = {"uuid": ua, "cmd": nd(max(mn, v - st))}
    if v + st <= mx + 1e-9:
        ist["plus"] = {"uuid": ua, "cmd": nd(min(mx, v + st))}
    if lr:   # Links/Rechts: Pfeile statt -/+ (Symbole kommen ueber die Schluessel)
        ist["lr"] = True
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom", "blocks": [
        ist, {"k": "mline", "text": f"{app._fmt_num(mn, fmt)} … {app._fmt_num(mx, fmt)} · Schritt {app._fmt_num(st, fmt)}"}]}


def _pulse_when(app, c: dict) -> str:
    """PulseAt: Zeitpunkt des Impulses ('HH:MM' taeglich, sonst 'TT.MM.JJJJ HH:MM')."""
    try:
        sec = int(float(app._state(c, "startTime"))) % 86400
    except (TypeError, ValueError):
        return ""
    hm = "%02d:%02d" % (sec // 3600, (sec % 3600) // 60)
    try:
        otp = int(float(app._state(c, "oneTimePulseDate") or 0))
    except (TypeError, ValueError):
        otp = 0
    if otp > 0:   # Sekunden seit 2009 (Ortszeit des Miniservers)
        d = datetime(2009, 1, 1) + timedelta(seconds=otp)
        return f"{d:%d.%m.%Y} {hm}"
    return hm


def _pulse_view(app, uuid: str, c: dict, route: dict) -> dict:
    """Impuls zu Zeitpunkt: Zeitpunkt, Art (taeglich/einmalig), Impulsdauer,
    Ausgang; Bedienung nur `pulse` (Zeit/Dauer/Typ stellt Loxone Config)."""
    ua = c.get("uuidAction") or uuid
    on = bool(app._state(c, "isActive"))
    when = _pulse_when(app, c)
    try:
        dur = float(app._state(c, "pulseDuration"))
    except (TypeError, ValueError):
        dur = None
    once = len(when) > 5
    bits = ["Einmaliger Impuls" if once else "Täglicher Impuls"]
    if dur is not None and dur > 0:
        bits.append("Dauer " + (app._fmt_num(dur, "%.0f s") if dur < 120 else app._fmt_num(dur / 60, "%.0f min")))
    bits.append("Ausgang an" if on else "Ausgang aus")
    big = {"k": "big", "text": (when[-5:] if once else when) or "–"}
    if on:
        big["tone"] = "good"
    blocks = [big, {"k": "status", "text": " · ".join(([when[:10]] if once else []) + bits)},
              {"k": "row", "act": True, "cells": [
                  {"label": "Impuls jetzt", "cmd": {"uuid": ua, "cmd": "pulse"}}]}]
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom",
            "blocks": blocks}


def _push_time(ts: float) -> str:
    return datetime.fromtimestamp(ts).strftime("%H:%M")


def _push_day(ts: float) -> str:
    d = datetime.fromtimestamp(ts).date(), date.today()
    return "heute" if d[0] == d[1] else ("gestern" if (d[1] - d[0]).days == 1 else d[0].strftime("%d.%m."))
