"""Kacheln und Detailseiten: Sicherheit (Alarm, Rauch, Fenster, Briefkasten, Praesenz).
Aus App._control_item_build und App._view_control_body
verschoben; app ist die App (frueher self)."""
from __future__ import annotations

import json
import re
from urllib.parse import unquote

import miniserver
import seiten.ansicht
import seiten.zentral
from gemeinsam import (
    _EPOCH_2009,
    AAL_STATUS,
    NFC_DENIED,
    NFC_HIST_MAX,
    NFC_MEDIUM,
    _clean,
    _nach_reihe,
    _presence_de,
    log,
)
from mszeit import _ms_dt, _ms_now_dt

from . import detail, detail_wenn, kachel, kachel_wenn  # noqa: F401


@kachel("SmokeAlarm", rang=25)
def kachel_smokealarm(app, uuid, c, it, t):
    ok = (app._state(c, "level") or 0) == 0
    # Ruhe neutral (wie die App), Farbe nur bei Alarm
    it.update(icon="alarm", sublabel=("Alles ok" if ok else "Alarm!"),
              tone=(None if ok else "crit"))


@kachel("AalEmergency", rang=26)
def kachel_aalemergency(app, uuid, c, it, t):
    stt = _aal_status(app, c)
    if stt == 1:
        it["anim"] = "ring"
    it.update(icon="alarm", on=stt == 1, tone=("crit" if stt == 1 else ("warn" if stt == 3 else None)),   # Bereit = Ruhe, neutral; pausiert = Hinweis
              nav={"view": "control", "id": uuid}, sublabel=AAL_STATUS.get(stt, "Bereit"))


@kachel("NfcCodeTouch", rang=27)
def kachel_nfccodetouch(app, uuid, c, it, t):
    who = _nfc_last(app, c)
    off = _nfc_offline(app, c)
    it.update(icon="lock", nav={"view": "control", "id": uuid},
              sublabel=("Offline" if off else (who or "Bereit")))
    if off:
        it["tone"] = "warn"


def _presence_zusatz(txt: str) -> str:
    """Infotext des Praesenzmelders ohne das, was der Zustand schon sagt: Loxone meldet
    "Off / Lock" auch bei erkannter Anwesenheit (Ausgang aus, weil gesperrt) -> "Gesperrt"."""
    teile = [x.strip() for x in _presence_de(txt or "").split("/")]
    return " / ".join(x for x in teile if x and x.lower() not in ("an", "aus", "anwesend", "abwesend"))


@kachel("PresenceDetector", rang=31)
def kachel_presencedetector(app, uuid, c, it, t):
    on = bool(app._state(c, "active"))
    zu = _presence_zusatz(app._text(c, "infoText"))
    it.update(icon="info", on=on, sublabel=("Anwesend" if on else "Abwesend") + (f" · {zu}" if zu else ""))
    if on:
        it["colorFixed"] = "#52b881"        # gruen, solange Anwesenheit erkannt


@kachel("WindowMonitor", rang=32)
def kachel_windowmonitor(app, uuid, c, it, t):
    wo, wt, wn = seiten.zentral._win_counts(app, c, uuid)
    it.update(icon="window", on=(wo + wt) > 0, nav={"view": "control", "id": uuid},
              # Gleiches Fenster-Piktogramm wie beim einzelnen Fenster -
              # Sammelmelder ueber mehrere Fenster, daher nur binaer
              # (irgendeines offen -> kein Kreuz), keine Prozentangabe.
              winpos=(0 if (wo + wt) else 100),
              sublabel=" · ".join(x for x in (f"{wo} offen" if wo else "",
                                              f"{wt} gekippt" if wt else "",
                                              f"{wn} {seiten.zentral.OHNE_MELDUNG}" if wn else "") if x) or "Alle geschlossen")


@kachel("Alarm", rang=33)
def kachel_alarm(app, uuid, c, it, t):
    armed = bool(app._state(c, "armed"))
    lvl = app._state(c, "level") or 0
    it.update(icon="alarm", on=armed, tone=("crit" if lvl else None),
              nav={"view": "control", "id": uuid},
              sublabel=("Alarm!" if lvl else ("Scharf" if armed else
                                              "Wird scharf" if seiten.zentral.alarm_wird_scharf(app, c) else "Unscharf")))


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
    da = seiten.zentral._fenster_da(app, c)
    items = []
    for i, (w, b) in enumerate(zip(windows, seiten.zentral._fenster_bits(app, c))):
        ent = {"id": f"{uuid}:{i}", "icon": "blind", "on": bool(b and b & 6),
               "label": _clean(w.get("name") or f"Fenster {i + 1}"),
               "val": seiten.zentral._fenster_wort(b) if da else "–"}
        # Nur der Raum (Loxone: window.room = Raum-UUID), sonst der Einbauort
        ent["room"] = (_clean((app.rooms.get(w.get("room")) or {}).get("name")) if w.get("room") else "") \
            or _clean(w.get("installPlace"))
        if w.get("uuid") in app.controls and w.get("uuid") != uuid:   # Loxone: dorthin springen
            ent["nav"] = {"view": "control", "id": w["uuid"]}
        items.append(ent)
    # Offene zuerst, dann gekippte, dann der Rest (sonst Loxone-Reihenfolge),
    # in der beim Aufruf gemerkten Reihenfolge (route reihe, aufruf_route):
    # schliesst jemand ein Fenster, springt keine Zeile mehr weg
    reihe = route.get("reihe")
    folge = _nach_reihe(list(range(len(items))),
                        reihe if isinstance(reihe, list) else seiten.zentral._fenster_reihe(app, c))
    items = [items[i] for i in folge]
    # Sammel-Ueberwachung: ist ein Eintrag selbst eine Fensterueberwachung
    # (gleicher Name, z. B. "Fensterueberwachung OG"), stehen hier deren
    # Fenster mit der Etage dahinter - und nur, was offen oder gekippt ist
    sammel = seiten.zentral._fenster_sammel(app, uuid, items)
    if sammel is not None:
        items = [{k: v for k, v in x.items() if k != "nav"} for x in sammel]   # Zeilen kommen und gehen: nur Anzeige
    # Detail-Schema: grosser Wert, Zeile darunter, Fenster als reine Anzeige-Zeilen
    n_open, n_tilt, n_ohne = seiten.zentral._win_counts(app, c, uuid)
    teile = [f"{n} {wort}" for n, wort in ((n_open, "offen"), (n_tilt, "gekippt"), (n_ohne, seiten.zentral.OHNE_MELDUNG)) if n]
    big = teile[0] if teile else ("Alle geschlossen" if da else "Noch keine Werte")
    sub = " · ".join(teile[1:] + ([f"{len(items)} Fenster"] if sammel is None else []))
    # val = Zustandswort rechts in der Zeile, vb = hervorgehoben (offen/gekippt)
    rows = [{"id": x["id"], "label": seiten.zentral._ohne_raum(x["label"], x.get("room", "")), "icon": "window", "on": x["on"],
             "sub": x.get("room", ""), "val": x["val"], "vb": x["on"], **({"nav": x["nav"]} if x.get("nav") else {})} for x in items]
    blocks = [{"k": "big", "text": big}, {"k": "status", "text": sub}]
    if rows:
        blocks.append({"k": "scenes", "items": rows})
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "blocks": blocks}


@detail("SmokeAlarm", rang=21)
def detail_smokealarm(app, uuid, c, t, route, tab, reihe):
    return _smoke_view(app, uuid, c, route)


@detail("AalEmergency", rang=22)
def detail_aalemergency(app, uuid, c, t, route, tab, reihe):
    return _aal_view(app, uuid, c, route)


@detail("NfcCodeTouch", rang=23)
def detail_nfccodetouch(app, uuid, c, t, route, tab, reihe):
    return _nfc_view(app, uuid, c, route)


@detail("PresenceDetector", rang=25)
def detail_presencedetector(app, uuid, c, t, route, tab, reihe):
    on = bool(app._state(c, "active"))
    zu = _presence_zusatz(app._text(c, "infoText"))
    # Wortlaut der App: "Präsenz aktiv" / "Keine Präsenz", dazu "Aktiv seit 09:24 Uhr"
    # (State activeSince, Doku v16). "Deaktivieren bis"/"Präsenz beenden" stehen nicht in der Doku.
    since = app._ts_any(app._state(c, "activeSince")) if on else None
    bits = [f"Aktiv seit {app._hm_rel(since)} Uhr"] if since else []
    if zu:
        bits.append(zu)
    return seiten.ansicht._big_view(app, uuid, "info", "Präsenz aktiv" if on else "Keine Präsenz", " · ".join(bits))


@detail("Alarm", rang=26)
def detail_alarm(app, uuid, c, t, route, tab, reihe):
    ua = c.get("uuidAction")
    armed = bool(app._state(c, "armed"))
    lvl = app._state(c, "level") or 0
    delay = seiten.zentral.alarm_wird_scharf(app, c)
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
    if not lvl:                 # Doppeltipp darf den eigenen Befehl nicht aufheben (Panel sperrt nach dem Tausch 1 s)
        for z in cells:
            z["swap"] = True
    blocks = [{"k": "big", "text": big, **({"tone": tone} if tone else {})}]
    if sub:
        blocks.append({"k": "status", "text": sub})
    # Schalter "Präsenz berücksichtigen" (dismv/0|1, State disabledMove), nur wenn ein
    # Bewegungsmelder angeschlossen ist (details.presenceConnected)
    if (c.get("details") or {}).get("presenceConnected") and "disabledMove" in (c.get("states") or {}):
        pon = not bool(app._state(c, "disabledMove"))
        blocks.append({"k": "mline", "text": "", "chip": {"label": "Präsenz berücksichtigen", "on": pon,
                                                           "cmd": {"uuid": ua, "cmd": "dismv/0" if pon else "dismv/1"}}})
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom",
            "blocks": blocks + [{"k": "row", "act": True, "cells": cells}]}


@detail("MailBox", rang=47)
def detail_mailbox(app, uuid, c, t, route, tab, reihe):
    return _mail_view(app, uuid, c, route)


# ---- Hilfen (frueher App-Methoden) ----

# Postkasten / Paketsafe
def _mail_view(app, uuid: str, c: dict, route: dict) -> dict:
    ua = c.get("uuidAction")
    mail, pk = bool(app._state(c, "mailReceived")), bool(app._state(c, "packetReceived"))
    # Wortlaute der App: "Post zugestellt", Aktion "Briefkasten entleert" (confirmMail)
    big = ("Post und Paket" if (mail and pk) else ("Post zugestellt" if mail else ("Paket zugestellt" if pk else "Keine Post")))
    blocks = [{"k": "state", "icon": "mailbox", "tone": "good" if (mail or pk) else "idle", "text": big, "sub": ""}]
    cells = []
    if mail:
        cells.append({"label": "Briefkasten entleert", "cmd": {"uuid": ua, "cmd": "confirmMail"}})
    if pk:
        cells.append({"label": "Paket entnommen", "cmd": {"uuid": ua, "cmd": "confirmPacket"}})
    # Benachrichtigungen deaktivieren (disableNotifications/<s>, 0 = beenden; Doku v16)
    end = app._num(app._state(c, "disableEndTime"), 0) or 0
    until = _ms_dt(end + _EPOCH_2009) if end > 0 else None     # Doku: UTC, Sekunden seit 2009
    if until and until > _ms_now_dt():
        blocks[0]["sub"] = f"Benachrichtigungen aus bis {app._hm_rel(until)}"
        cells.append({"label": "Hinweise an", "cmd": {"uuid": ua, "cmd": "disableNotifications/0"}})
    elif "disableEndTime" in (c.get("states") or {}):
        cells.append({"label": "Hinweise aus …", "menu": [{"label": f"Benachrichtigungen aus für {lb}",
                                                     "cmd": {"uuid": ua, "cmd": f"disableNotifications/{sec}"}}
                                                    for lb, sec in (("1 Stunde", 3600), ("4 Stunden", 14400), ("1 Tag", 86400))]})
    if cells:
        blocks.append({"k": "row", "act": True, "cells": cells})
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom", "blocks": blocks}


# Brandmelder: "Alles ok" wie die App; Alarmunterdrueckung (servicemode/<s>, 0 = aus,
# Doku v16) mit Dauer-Menue, Restzeit aus timeServiceMode (99999 = unbegrenzt)
def _smoke_view(app, uuid: str, c: dict, route: dict) -> dict:
    ua = c.get("uuidAction")
    lvl = app._state(c, "level") or 0
    if lvl:
        cause = app._smoke_cause(c)
        return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom", "blocks": [
            {"k": "state", "icon": "alarm", "tone": "crit", "text": "Alarm", "sub": cause or "Melder ausgelöst"},
            {"k": "row", "act": True, "cells": [
                {"label": "Stumm", "cmd": {"uuid": ua, "cmd": "mute"}},
                {"label": "Quittieren", "cmd": {"uuid": ua, "cmd": "confirm"}}]},
        ]}
    sm = int(app._num(app._state(c, "timeServiceMode"), 0) or 0)
    blocks = [{"k": "state", "icon": "alarm", "tone": "idle", "text": "Alles ok",
               "sub": ("Alarmunterdrückung aktiv" + ("" if sm >= 99999 else f" · noch {app._dur(sm)}")) if sm else ""}]
    if "timeServiceMode" in (c.get("states") or {}):
        cell = ({"label": "Unterdrückung beenden", "cmd": {"uuid": ua, "cmd": "servicemode/0"}} if sm else
                {"label": "Alarmunterdrückung …", "menu": [{"label": f"Alarmunterdrückung für {lb}", "cmd": {"uuid": ua, "cmd": f"servicemode/{sec}"}}
                                                           for lb, sec in (("15 Minuten", 900), ("30 Minuten", 1800), ("1 Stunde", 3600))]})
        blocks.append({"k": "row", "act": True, "cells": [cell]})
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom", "blocks": blocks}


# ---- Panikalarm, NFC Code Touch, Impuls zu Zeitpunkt ----
# tilebert schaltet und informiert, konfiguriert aber nicht: keine Codes,
# Tags, Zeiten oder Dauern setzen, nur die Bedienbefehle aus der Doku.
def _when_text(ts) -> str:
    """Unix-Zeit -> 'HH:MM' (heute) bzw. 'TT.MM. HH:MM'; leer bei 0/ungueltig."""
    try:
        ts = float(ts)
        if ts <= 0:
            return ""
        dt = _ms_dt(ts)
    except (TypeError, ValueError, OverflowError, OSError):
        return ""
    return dt.strftime("%H:%M") if dt.date() == _ms_now_dt().date() else dt.strftime("%d.%m. %H:%M")


def _aal_status(app, c: dict) -> int:
    try:
        return int(float(app._state(c, "status") or 0))
    except (TypeError, ValueError):
        return 0


def _aal_view(app, uuid: str, c: dict, route: dict) -> dict:
    """Panikalarm: Zustand gross; Ausloesen (mit Rueckfrage im Menue), Quittieren,
    nach einer Pause wieder aktivieren (disable/0). Pausieren selbst bietet
    tilebert nicht an (Notruf soll nicht versehentlich ausfallen)."""
    ua = c.get("uuidAction") or uuid
    stt = _aal_status(app, c)
    if stt == 1:
        blocks = [{"k": "big", "text": "Notruf ausgelöst", "tone": "crit"},
                  {"k": "status", "text": "Panikalarm aktiv"},
                  {"k": "row", "act": True, "cells": [
                      {"label": "Quittieren", "cmd": {"uuid": ua, "cmd": "quit"}}]}]
    elif stt == 2:
        why = app._text(c, "resetActive")
        blocks = [{"k": "big", "text": "Gesperrt"},
                  {"k": "status", "text": "Reset-Eingang aktiv" + (f" · {why}" if why else "")}]
    elif stt == 3:
        bis = _when_text(app._state(c, "disableEndTime"))
        blocks = [{"k": "big", "text": "Pausiert"},
                  {"k": "status", "text": ("Pausiert bis " + bis) if bis else "Vorübergehend pausiert"},
                  {"k": "row", "act": True, "cells": [
                      {"label": "Wieder aktivieren", "cmd": {"uuid": ua, "cmd": "disable/0"}}]}]
    else:
        blocks = [{"k": "big", "text": "Bereit"},   # Ruhezustand neutral (App), Farbe nur bei Notruf
                  {"k": "status", "text": "Kein Notruf"},
                  {"k": "row", "act": True, "cells": [
                      {"label": "Notruf auslösen", "menu": [
                          {"label": "Jetzt Notruf auslösen", "icon": "alarm",
                           "cmd": {"uuid": ua, "cmd": "trigger"}}]}]}]
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom",
            "blocks": blocks}


def _nfc_last(app, c: dict) -> str:
    """Wer zuletzt Zutritt hatte (Benutzer, sonst Tag-Name)."""
    for k in ("lastuser", "lasttag"):
        v = _clean(app._text(c, k))
        if v and v != "0":
            return v
    return ""


def _nfc_offline(app, c: dict) -> bool:
    try:
        return bool(int(float(app._state(c, "deviceState") or 0)) & 1)
    except (TypeError, ValueError):
        return False


def _nfc_outputs(c: dict) -> list[tuple[int, str]]:
    """details.accessOutputs {q1..q6: Name} -> [(Nr, Name)]; ungenutzte fehlen."""
    outs = (c.get("details") or {}).get("accessOutputs") or {}
    res = []
    if isinstance(outs, dict):
        for k, v in outs.items():
            m = re.fullmatch(r"[qQ]?([1-6])", str(k).strip())
            if not m:
                continue
            if isinstance(v, dict):
                v = v.get("name")
            n = int(m.group(1))
            res.append((n, _clean(str(v)) if v not in (None, "") else f"Ausgang {n}"))
    return sorted(res)


def _nfc_rows(app, c: dict, raw) -> list[dict]:
    """Antwort von `history` (JSON-Array) -> Log-Zeilen, neueste zuerst."""
    if isinstance(raw, str):
        try:
            raw = json.loads(unquote(raw))
        except ValueError:
            return []
    if not isinstance(raw, list):
        return []
    outs = dict(_nfc_outputs(c))
    ents = [e for e in raw if isinstance(e, dict)]
    def _ts(e):
        try:
            return float(e.get("ts") or 0)
        except (TypeError, ValueError):
            return 0.0
    rows = []
    for e in sorted(ents, key=_ts, reverse=True)[:NFC_HIST_MAX]:
        try:
            typ = int(e.get("type"))
        except (TypeError, ValueError):
            typ = -1
        try:
            out = int(e.get("output"))
        except (TypeError, ValueError):
            out = None
        medium = _clean(str(e.get("extMedium") or "")) or NFC_MEDIUM.get(typ, "")
        who = _clean(str(e.get("user") or "")) or _clean(str(e.get("description") or ""))
        if typ in NFC_DENIED or out == -1:
            res = "abgelehnt"
        elif out == 0:
            res = "1. Faktor"
        elif out is not None:
            res = outs.get(out) or f"Ausgang {out}"
        else:
            res = ""
        bits = [who or medium, medium if who and medium else "", res]
        rows.append({"t": _when_text(_ts(e)), "text": " · ".join(x for x in bits if x)})
    return rows


async def _nfc_fetch(app, uuid: str, hd) -> None:
    """Zutrittsverlauf (`history`, nur lesend) im Hintergrund holen."""
    c = app.controls.get(uuid) or {}
    ua = c.get("uuidAction") or uuid
    rows: list = []
    try:
        code, val = await miniserver._ms_jdev(app, f"sps/io/{ua}/history")
        if code == "200":
            rows = _nfc_rows(app, c, val)
        else:
            log.info("NFC-Verlauf %s -> Code %s", uuid, code)
    except Exception as err:
        log.info("NFC-Verlauf %s: %s", uuid, err or type(err).__name__)
    app._nfc_hist[uuid] = (hd, rows)
    app._nfc_pending.discard(uuid)
    app._dirty = True


def _nfc_history(app, uuid: str, c: dict) -> list | None:
    """Verlauf aus dem Zwischenspeicher; aendert sich historyDate, wird er im
    Hintergrund neu geholt (Ergebnis -> _dirty). None = noch nicht geladen."""
    hd = app._state(c, "historyDate")
    hit = app._nfc_hist.get(uuid)
    if (hit is None or hit[0] != hd) and uuid not in app._nfc_pending and app.ms_up:
        app._nfc_pending.add(uuid)
        app._spawn(_nfc_fetch(app, uuid, hd))
    return hit[1] if hit else None


def _nfc_view(app, uuid: str, c: dict, route: dict) -> dict:
    """NFC Code Touch: letzter Zutritt, Ausgaenge oeffnen (output/n), Verlauf.
    Codes/Tags anlegen oder aendern bleibt der Loxone-App vorbehalten."""
    ua = c.get("uuidAction") or uuid
    who = _nfc_last(app, c)
    off = _nfc_offline(app, c)
    place = _clean((c.get("details") or {}).get("place") or "")
    sub = " · ".join(x for x in ("Letzter Zutritt" if who else "Noch kein Zutritt",
                                  place, "Gerät offline" if off else "") if x)
    blocks: list = [{"k": "big", "text": who or "–"}, {"k": "status", "text": sub}]
    outs = _nfc_outputs(c)
    if outs:
        blocks.append({"k": "row", "act": True, "wrap": len(outs) > 3, "cells": [
            {"label": nm, "cmd": {"uuid": ua, "cmd": f"output/{n}"}} for n, nm in outs]})
    rows = _nfc_history(app, uuid, c)
    if rows:
        blocks.append({"k": "log", "rows": rows})
    else:
        blocks.append({"k": "status", "text": "Verlauf wird geladen …" if rows is None and app.ms_up
                       else "Kein Verlauf"})
    return {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom",
            "blocks": blocks}
