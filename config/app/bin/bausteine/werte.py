"""Kacheln und Detailseiten: Werte und Anzeigen.
Aus App._control_item_build und App._view_control_body
verschoben; app ist die App (frueher self), W die Modulnamen aus webvisu
(Konstanten, Helfer)."""
from __future__ import annotations

from . import W, detail, detail_wenn, kachel, kachel_wenn  # noqa: F401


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
        words = set(W.re.findall(r"\w+", (lbl_on if on else lbl_off).lower()))
        shut = bool(words & W._WIN_CLOSED)
        open_ = bool(words & W._WIN_OPEN)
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
    main = app._resolve_control((c.get("details") or {}).get("mainControl"))
    sub = (app._scheme_value(main).get("text") if main else "") or "Anlagenschema"
    it.update(icon="central", sublabel=sub, nav={"view": "control", "id": uuid})


@kachel("Hourcounter", rang=39)
def kachel_hourcounter(app, uuid, c, it, t):
    it["sublabel"] = ("Wartung fällig" if app._state(c, "overdue")
                      else app._hc_fmt(c, app._state(c, "total")))   # Loxone liefert Sekunden


@kachel("Tracker", rang=40)
def kachel_tracker(app, uuid, c, it, t):
    lines = app._tracker_lines(c)
    ts, last = app._split_ts(lines[0]) if lines else (None, "")
    last, on = W._trk_text(last)
    if on is not None and ts:
        last = f"{last} seit {W._short_ts(ts)}"   # Digitalwert: Zustand + Zeit
    it.update(icon="list", nav={"view": "control", "id": uuid},
              sublabel=(last or "Keine Einträge"))
    if on is not None:
        it["on"] = on


# ---- Detailseiten ----

@detail("SystemScheme", rang=0)
def detail_systemscheme(app, uuid, c, t, route, tab, reihe):
    return app._view_scheme(uuid, c, route)


@detail("Tracker", rang=15)
def detail_tracker(app, uuid, c, t, route, tab, reihe):
    lines = app._tracker_lines(c)
    if not lines:
        # Hinweis statt Riesenschrift: dezente Zustandsflaeche
        return {"t": "view", "title": W._clean(c.get("name")), "route": route, "anchor": "bottom",
                "blocks": [{"k": "state", "icon": "list", "tone": "idle", "text": "Keine Einträge",
                            "sub": "Hier erscheinen die Meldungen des Bausteins"}]}
    rows = []
    for ln in lines:
        ts, txt = app._split_ts(ln)
        rows.append({"t": W._short_ts(ts), "text": W._trk_text(txt)[0]})
    return {"t": "view", "title": W._clean(c.get("name")), "route": route, "anchor": "bottom",
            "blocks": [{"k": "log", "rows": rows}]}


@detail("Meter", rang=16)
def detail_meter(app, uuid, c, t, route, tab, reihe):
    det = c.get("details") or {}
    a = app._fmt_num(app._state(c, "actual"), det.get("actualFormat", "%.1f"))
    tf = det.get("totalFormat", "%.1f")
    tot = app._fmt_num(app._state(c, "total"), tf)
    v = app._big_view(uuid, "info", a or "–", ("Zählerstand " + tot) if tot else "")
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
    return app._big_view(uuid, "info",
                          app._fmt_num(app._state(c, "value"), det.get("format", "%.1f")) or "–",
                          app._text(c, "textAndIcon") or app._text(c, "text"))


@detail("TextState", "InfoOnlyText", rang=19)
def detail_textstate(app, uuid, c, t, route, tab, reihe):
    return app._big_view(uuid, "info",
                          str(app._state(c, "textAndIcon") or app._state(c, "text") or "–"))


@detail("InfoOnlyDigital", rang=20)
def detail_infoonlydigital(app, uuid, c, t, route, tab, reihe):
    on = bool(app._state(c, "active"))
    tx = (c.get("details") or {}).get("text") or {}
    return app._big_view(uuid, "info",
                          (tx.get("on") if on else tx.get("off")) or ("Ein" if on else "Aus"))


@detail("Hourcounter", rang=42)
def detail_hourcounter(app, uuid, c, t, route, tab, reihe):
    return app._hours_view(uuid, c, route)
