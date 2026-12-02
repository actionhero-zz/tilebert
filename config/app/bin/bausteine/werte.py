"""Kacheln und Detailseiten: Werte und Anzeigen.
Aus App._control_item_build und App._view_control_body
verschoben; app ist die App (frueher self), W die Modulnamen aus webvisu
(Konstanten, Helfer)."""
from __future__ import annotations

import re
from urllib.parse import quote, unquote

import seiten.ansicht
from gemeinsam import (
    _TS_RE,
    _WIN_CLOSED,
    _WIN_OPEN,
    _clean,
    _parse_ts,
    _short_ts,
    _trk_text,
)

from . import detail, detail_wenn, kachel, kachel_wenn  # noqa: F401


@kachel("InfoOnlyDigital", rang=20)
def kachel_infoonlydigital(app, uuid, c, it, t):
    on = bool(app._state(c, "active"))
    txt = (c.get("details") or {}).get("text") or {}
    lbl_on, lbl_off = str(txt.get("on") or ""), str(txt.get("off") or "")
    it.update(on=on, sublabel=(lbl_on if on else lbl_off) or ("Ein" if on else "Aus"))
    # Fenster-Piktogramm wie in der Loxone-App: erkannt am zugewiesenen
    # Icon (window-*.svg), NICHT am Bausteintyp - InfoOnlyDigital wird
    # fuer alles Moegliche verwendet. Ob "an" offen oder zu bedeutet,
    # ist je Anlage frei konfiguriert, deshalb an den in Loxone Config
    # hinterlegten Texten erkannt (ganze Woerter, keine Teilstrings wie
    # "zu" in "Zuluft"). Eindeutig nur, wenn genau eine Seite passt -
    # sonst bleibt es beim normalen Icon statt falsch zu raten.
    if "window" in (it.get("iconUrl") or "").lower():
        words = set(re.findall(r"\w+", (lbl_on if on else lbl_off).lower()))
        shut = bool(words & _WIN_CLOSED)
        open_ = bool(words & _WIN_OPEN)
        if shut != open_ and not (words & {"nicht", "not", "kein", "no"}):
            it["winpos"] = 100 if shut else 0


@kachel("Meter", rang=21)
def kachel_meter(app, uuid, c, it, t):
    det = c.get("details") or {}
    a = app._fmt_num(app._state(c, "actual"), det.get("actualFormat", "%.1f"))
    tot = app._fmt_num(app._state(c, "total"), det.get("totalFormat", "%.1f"))
    it["sublabel"] = " • ".join(x for x in (a, tot) if x)


@kachel("InfoOnlyAnalog", rang=23)
def kachel_infoonlyanalog(app, uuid, c, it, t):
    det = c.get("details") or {}
    it["sublabel"] = app._fmt_num(app._state(c, "value"), det.get("format", "%.1f"))


@kachel("TextState", "InfoOnlyText", rang=24)
def kachel_textstate_infoonlytext(app, uuid, c, it, t):
    it["sublabel"] = str(app._state(c, "textAndIcon") or app._state(c, "text") or "")


@kachel("SystemScheme", rang=38)
def kachel_systemscheme(app, uuid, c, it, t):
    # Kachel oeffnet die volle Schema-Ansicht (Hintergrundbild + Live-Werte).
    # Als Sublabel den Hauptbaustein (details.mainControl) zeigen, sonst Hinweis.
    main = seiten.ansicht._resolve_control(app, (c.get("details") or {}).get("mainControl"))
    sub = (_scheme_value(app, main).get("text") if main else "") or "Anlagenschema"
    it.update(icon="central", sublabel=sub, nav={"view": "control", "id": uuid})


@kachel("Hourcounter", rang=39)
def kachel_hourcounter(app, uuid, c, it, t):
    it["sublabel"] = ("Wartung fällig" if app._state(c, "overdue")
                      else _hc_fmt(app, c, app._state(c, "total")))   # Loxone liefert Sekunden


@kachel("Tracker", rang=40)
def kachel_tracker(app, uuid, c, it, t):
    lines = _tracker_lines(app, c)
    ts, last = _split_ts(lines[0]) if lines else (None, "")
    last, on = _trk_text(last)
    if on is not None and ts:
        last = f"{last} seit {_short_ts(ts)}"   # Digitalwert: Zustand + Zeit
    it.update(icon="list", nav={"view": "control", "id": uuid},
              sublabel=(last or "Keine Einträge"))
    if on is not None:
        it["on"] = on


# ---- Detailseiten ----

@detail("SystemScheme", rang=0)
def detail_systemscheme(app, uuid, c, t, route, tab, reihe):
    return _view_scheme(app, uuid, c, route)


@detail("Tracker", rang=15)
def detail_tracker(app, uuid, c, t, route, tab, reihe):
    lines = _tracker_lines(app, c)
    if not lines:
        # Hinweis statt Riesenschrift: dezente Zustandsflaeche
        return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom",
                "blocks": [{"k": "state", "icon": "list", "tone": "idle", "text": "Keine Einträge",
                            "sub": "Hier erscheinen die Meldungen des Bausteins"}]}
    rows = []
    for ln in lines:
        ts, txt = _split_ts(ln)
        rows.append({"t": _short_ts(ts), "text": _trk_text(txt)[0]})
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom",
            "blocks": [{"k": "log", "rows": rows}]}


@detail("Meter", rang=16)
def detail_meter(app, uuid, c, t, route, tab, reihe):
    det = c.get("details") or {}
    a = app._fmt_num(app._state(c, "actual"), det.get("actualFormat", "%.1f"))
    tf = det.get("totalFormat", "%.1f")
    tot = app._fmt_num(app._state(c, "total"), tf)
    v = seiten.ansicht._big_view(app, uuid, "info", a or "–", ("Zählerstand " + tot) if tot else "")
    # Wie die App: Tag/Monat/Jahr (States totalDay/totalMonth/totalYear, Doku v16, optional)
    kp = [{"l": lb, "v": app._fmt_num(app._state(c, k), tf)}
          for lb, k in (("Heute", "totalDay"), ("Monat", "totalMonth"), ("Jahr", "totalYear"))
          if app._fmt_num(app._state(c, k), tf)]
    if kp:
        v["blocks"].insert(2, {"k": "kpis", "items": kp})
    return v


@detail("InfoOnlyAnalog", rang=18)
def detail_infoonlyanalog(app, uuid, c, t, route, tab, reihe):
    det = c.get("details") or {}
    # Zahl mit Einheit gross; liefert Loxone zusaetzlich einen Text, steht der klein darunter
    return seiten.ansicht._big_view(app, uuid, "info",
                          app._fmt_num(app._state(c, "value"), det.get("format", "%.1f")) or "–",
                          app._text(c, "textAndIcon") or app._text(c, "text"))


@detail("TextState", "InfoOnlyText", rang=19)
def detail_textstate(app, uuid, c, t, route, tab, reihe):
    return seiten.ansicht._big_view(app, uuid, "info",
                          str(app._state(c, "textAndIcon") or app._state(c, "text") or "–"))


@detail("InfoOnlyDigital", rang=20)
def detail_infoonlydigital(app, uuid, c, t, route, tab, reihe):
    on = bool(app._state(c, "active"))
    tx = (c.get("details") or {}).get("text") or {}
    return seiten.ansicht._big_view(app, uuid, "info",
                          (tx.get("on") if on else tx.get("off")) or ("Ein" if on else "Aus"))


@detail("Hourcounter", rang=42)
def detail_hourcounter(app, uuid, c, t, route, tab, reihe):
    return _hours_view(app, uuid, c, route)


# ---- Hilfen (frueher App-Methoden) ----

def _tracker_lines(app, control: dict) -> list[str]:
    """Ereignis-Zeilen eines Tracker-Bausteins (State 'entries'). Loxone
    liefert einen mehrzeiligen, ggf. prozentkodierten Text; neueste zuerst.
    Der Zeilentrenner variiert je nach Firmware: echtes Newline, Literal
    "\\n"/"\\r" (Backslash+Buchstabe) oder CR -> alle normalisieren, sonst
    landet der ganze Verlauf in EINER Zeile."""
    raw = app._state(control, "entries")
    if raw in (None, ""):
        return []
    txt = unquote(str(raw))
    for sep in ("\r\n", "\\r\\n", "\\n", "\\r", "\r"):
        txt = txt.replace(sep, "\n")
    # Loxone-Standard: Eintraege im State "entries" mit "|" getrennt
    txt = txt.replace("|", "\n")
    lines = [ln.strip() for ln in txt.split("\n") if ln.strip()]
    # Reihenfolge ist nicht dokumentiert (echte Anlage: aelteste zuerst) ->
    # an den Zeitstempeln ausrichten, neueste zuerst.
    if len(lines) > 1:
        a = _parse_ts(_split_ts(lines[0])[0])
        b = _parse_ts(_split_ts(lines[-1])[0])
        if a and b and a < b:
            lines.reverse()
    return lines


def _split_ts(line: str) -> tuple[str | None, str]:
    """Fuehrenden Zeitstempel abtrennen -> (zeitstempel|None, text)."""
    m = _TS_RE.match(line or "")
    return (m.group(1), m.group(2)) if m else (None, line or "")


def _scheme_value(app, c: dict | None) -> dict:
    """Kompakter Anzeige-Wert eines im Schema referenzierten Bausteins:
    {text, on, tone}. Deckt die im Anlagenschema ueblichen Typen ab
    (Slider/InfoOnlyAnalog = Zahl, InfoOnlyDigital = Ein/Aus, TextState)."""
    if not c:
        return {"text": "", "on": False}
    t = c.get("type")
    det = c.get("details") or {}
    if t in ("Slider", "InfoOnlyAnalog", "Meter"):
        return {"text": app._fmt_num(app._state(c, "value") if t != "Meter"
                                      else app._state(c, "actual"),
                                      det.get("format", "%.1f")), "on": False}
    if t == "InfoOnlyDigital":
        on = bool(app._state(c, "active"))
        txt = det.get("text") or {}
        return {"text": (txt.get("on") if on else txt.get("off"))
                or ("Ein" if on else "Aus"), "on": on}
    if t in ("TextState", "InfoOnlyText"):
        return {"text": str(app._state(c, "textAndIcon")
                           or app._state(c, "text") or ""), "on": False}
    # Fallback: erster vorhandener State als Text.
    for name in (c.get("states") or {}):
        v = app._state(c, name)
        if v not in (None, ""):
            return {"text": str(v), "on": False}
    return {"text": "", "on": False}


def _view_scheme(app, uuid: str, c: dict, route: dict) -> dict:
    """Anlagenschema als Ansicht: Hintergrundbild vom Miniserver (ueber den
    /icon-Proxy) plus die Live-Werte der referenzierten Bausteine als Overlay
    an ihren Positionen. schemeSize ist das Original-Koordinatensystem, in dem
    pos/size angegeben sind – der Client skaliert es auf die Panelbreite."""
    det = c.get("details") or {}
    sz = det.get("schemeSize") or {}
    img = det.get("imagePath")
    # /icon liefert .png vom Miniserver (mit JWT); &v busted den Browser-Cache
    # bei geaenderter imageVersion. Hinweis: der Server-seitige icon_cache wird
    # per Pfad gehalten – aendert sich das Bild im Config, ggf. Server neu laden.
    src = None
    if img:
        src = "/icon?p=" + quote(img, safe="")
        if det.get("imageVersion"):
            src += "&v=" + str(det["imageVersion"])
    items = []
    for ref in (det.get("controlReferences") or []):
        rc = seiten.ansicht._resolve_control(app, ref.get("uuidAction"))
        if not rc:
            continue
        val = _scheme_value(app, rc)
        pos = ref.get("pos") or {}
        size = ref.get("size") or {}
        entry = {
            "x": pos.get("x", 0), "y": pos.get("y", 0),
            "w": size.get("width"), "h": size.get("height"),
            "text": (ref.get("text") or "") + val["text"],
            "on": val["on"],
        }
        # Bedienbare Referenzen (actionsVisible) sind antippbar -> Detailansicht
        # des Bausteins. Nur fuer Top-Level-Bausteine, die eine eigene View haben.
        ru = ref.get("uuidAction")
        if ref.get("actionsVisible") and ru in app.controls:
            entry["nav"] = {"view": "control", "id": ru}
        items.append(entry)
    return {"t": "view", "title": _clean(c.get("name")), "route": route,
            "layout": "scheme", "image": src,
            "sw": sz.get("width") or 1300, "sh": sz.get("height") or 866,
            "items": items}


def _hc_fmt(app, c: dict, sec) -> str:
    f = app._num(sec)
    if f is None:
        return "–"
    su = app._num(app._state(c, "stateUnit"), 2)
    div, u = app.HC_UNIT.get(int(su if su is not None else 2), (3600, "h"))
    val = f / div
    txt = f"{val:,.0f}".replace(",", ".") if val >= 100 or u in ("s", "min") else f"{val:.1f}".replace(".", ",")
    return f"{txt} {u}"


def _hours_view(app, uuid: str, c: dict, route: dict) -> dict:
    ov = bool(app._state(c, "overdue"))
    rem = app._num(app._state(c, "remaining"))
    mi = app._num(app._state(c, "maintenanceInterval"), 0)
    if ov:   # overdueSince = Dauer der Ueberschreitung in Sekunden (Doku)
        od = app._num(app._state(c, "overdueSince"), 0)
        line = "Wartung fällig" + (" seit " + _hc_fmt(app, c, od) if od else "")
    elif mi and rem is not None:
        line = "Wartung in " + _hc_fmt(app, c, rem)
    else:
        line = ""
    kp = [{"l": "Läuft", "v": "ja" if app._state(c, "active") else "nein"}]
    la = app._ts_any(app._state(c, "lastActivation"))
    if la:
        kp.append({"l": "Zuletzt an", "v": app._when(la)})
    if mi:
        kp.append({"l": "Intervall", "v": _hc_fmt(app, c, mi)})
    blocks = [{"k": "big", "text": _hc_fmt(app, c, app._state(c, "total")), **({"tone": "crit"} if ov else {})}]
    if line:
        blocks.append({"k": "status", "text": line})
    blocks.append({"k": "kpis", "items": kp})
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom", "blocks": blocks}
