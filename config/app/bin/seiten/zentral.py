"""Seiten: Zentral-Ansichten (Licht, Beschattung, Fenster ... je Kategorie/Raum), Mitglieder,
Sammelbefehle, Fenster-Sammelansicht. Aus App verschoben; app = App."""
from __future__ import annotations

import re

import dienste.audio
import miniserver
from gemeinsam import LIGHT, _clean, _nach_reihe

import seiten.ansicht
from mszeit import _ms_now_dt


def _win_counts(app, c: dict, uuid: str | None = None) -> tuple[int, int, int]:
    """(offen, gekippt, ohne Meldung) einer Fensterueberwachung. Massgeblich ist
    windowStates je Fenster (_fenster_bits) - die Zaehler numOpen/numTilted bleiben
    bei manchen Miniservern auf 0 haengen und zaehlen nur, solange windowStates fehlt.
    Mit uuid zaehlt eine Sammel-Ueberwachung die Fenster der enthaltenen
    Ueberwachungen (wie die Seite)."""
    if not _fenster_da(app, c):
        try:
            return int(app._state(c, "numOpen") or 0), int(app._state(c, "numTilted") or 0), 0
        except (TypeError, ValueError):
            return 0, 0, 0
    bits = _fenster_bits(app, c)
    if uuid:
        wins = (c.get("details") or {}).get("windows") or []
        top = [{"label": _clean(w.get("name")), "on": bool(b and b & 6), "val": _fenster_wort(b)} for w, b in zip(wins, bits)]
        sm = _fenster_sammel(app, uuid, top)
        if sm is not None:
            return tuple(sum(1 for x in sm if x["val"] == v) for v in ("offen", "gekippt", OHNE_MELDUNG))
    return (sum(1 for b in bits if b and b & 4), sum(1 for b in bits if b and not b & 4 and b & 2),
            sum(1 for b in bits if b is None))


def _jal_offen(app, u: str) -> bool:
    """Jalousie ganz offen? Ohne Position (noch) nicht."""
    p = app._state(app.controls[u], "position")
    return isinstance(p, (int, float)) and p < 0.02


def _jal_summe(app, uuids: list) -> str:
    """Zusammenfassung der Zentral-Beschattung, gleich auf Kachel und Seite.
    "Alle zu" erst, wenn alle zu sind (ab 98 %), nicht schon bei 10 %."""
    n, offen = len(uuids), sum(1 for u in uuids if _jal_offen(app, u))
    zu = sum(1 for u in uuids if isinstance(p := app._state(app.controls[u], "position"), (int, float)) and p >= 0.98)
    if not n:
        return ""
    if offen == n:
        return "Alle offen"
    if zu == n:
        return "Alle zu"
    return f"{offen} von {n} offen" if offen else (f"{zu} von {n} zu" if zu else "Teilweise zu")


def _central_sum(t: str, n: int, total: int) -> str:
    """Zusammenfassung eines Zentralbausteins - gleiche Worte auf Kachel und Detail."""
    if t == "CentralLightController":   # Wortlaut der App: "In 3 Räumen aktiv"
        return "Aus" if not n else ("In 1 Raum aktiv" if n == 1 else f"In {n} Räumen aktiv")
    if t == "CentralAudioZone":
        return (f"{n} spielt" if n == 1 else f"{n} spielen") if n else "Nichts spielt"
    if t in ("CentralGate", "CentralWindow"):
        return f"{n} offen" if n else "Alle zu"
    if t == "CentralAlarm":
        return (f"{n} scharf" if n else "Alle unscharf") if total else "Keine Anlagen"
    return ""


def _zentral_mitglieder(app, c: dict) -> list[str]:
    """UUIDs der Mitglieder eines Zentral-Bausteins (details.controls) in
    der Folge der Struktur, nur die, die es in der Struktur gibt."""
    return [m.get("uuid") for m in ((c.get("details") or {}).get("controls") or [])
            if m.get("uuid") in app.controls]


def _zentral_mitglied_an(app, t: str, mu: str) -> bool:
    """Ist das Mitglied mu einer Zentrale vom Typ t an - dieselbe Regel wie
    die Zeile seiner Seite (_central_view/_central_list): Lichtsteuerung
    mit aktiver Stimmung, Zone spielt, Tor/Fenster offen ab gerundet 1 %
    (sonst stuende ein Fenster vorn, das "Geschlossen" zeigt), Alarmanlage
    scharf. Zentralen ausserhalb _ZENTRAL_STATE: nie."""
    mc = app.controls.get(mu) or {}
    if t == "CentralLightController":
        return bool(LIGHT.render(app._with_uuid(mu), app.states)["on"])
    if t == "CentralAudioZone":
        return dienste.audio._audio_playing(app, mc)
    if t in ("CentralGate", "CentralWindow"):
        try:
            return round(float(app._state(mc, "position") or 0) * 100) > 0
        except (TypeError, ValueError):
            return False
    if t == "CentralAlarm":
        return bool(app._state(mc, "armed"))
    return False


def _zentral_stand_da(app, c: dict) -> bool:
    """Kennt der Server schon, ob die Mitglieder einer Zentrale an sind: Hat
    der State aus _ZENTRAL_STATE bei ALLEN Mitgliedern, die ihn in der
    Struktur haben, einen Wert? Vorher, etwa gleich nach einem Neustart,
    ergaebe eine Reihenfolge nur die Folge der Struktur; die Startwerte
    kommen in mehreren Tabellen, ein Mitglied ohne Wert stuende sonst fest
    hinter einem, das schon einen hat. Mitglieder ohne den State melden nie
    einen Wert und zaehlen nicht."""
    name = "position" if c.get("type") == "CentralJalousie" else app._ZENTRAL_STATE.get(c.get("type"))
    mit = [app.controls[mu] for mu in _zentral_mitglieder(app, c)
           if (app.controls[mu].get("states") or {}).get(name)]
    return bool(name) and bool(mit) and all(app._state(m, name) is not None for m in mit)


def alarm_wird_scharf(app, c: dict) -> bool:
    """Laeuft die Verzoegerung einer Alarmanlage? armedAt = Unix-Zeit in der Zukunft (Doku ab
    13.0), armedDelay ist veraltet. Eine Quelle fuer Kachel, Seite, Zentrale und Statusleiste."""
    at = app._num(app._state(c, "armedAt"), 0) or 0
    atd = app._ts_any(at) if at else None
    return bool(atd and atd > _ms_now_dt()) or bool(app._state(c, "armedDelay") or 0)


def _zentral_reihe(app, c: dict) -> list[str] | None:
    """Reihenfolge der Seite eines Zentral-Bausteins: die Mitglieder, die
    an sind, zuerst (wie bisher beim Live-Sort), sonst und untereinander
    wie in der Struktur. Jalousien: die kleinere Gruppe (offen oder nicht)
    zuerst. None fuer Zentralen ohne "an" (Strukturfolge)."""
    t = c.get("type")
    if t == "CentralJalousie":
        mit = _zentral_mitglieder(app, c)
        offen = [mu for mu in mit if _jal_offen(app, mu)]
        erst = len(offen) * 2 <= len(mit)
        return sorted(mit, key=lambda mu: (mu in offen) != erst)
    if t not in app._ZENTRAL_STATE:
        return None
    return sorted(_zentral_mitglieder(app, c), key=lambda mu: not _zentral_mitglied_an(app, t, mu))


OHNE_MELDUNG = "ohne Meldung"


def _fenster_da(app, c: dict) -> bool:
    """Hat der Miniserver windowStates ueberhaupt schon geliefert?"""
    return str(app._state(c, "windowStates") or "").strip() != ""


def _fenster_bits(app, c: dict) -> list[int | None]:
    """Bitmaske je Fenster (details.windows) aus windowStates (mit Komma getrennt):
    1 zu, 2 gekippt, 4 offen, 8 verriegelt, 16 entriegelt. None = ohne Meldung: laut Doku
    steht dort keine Zahl; ebenso gelten leer, 0 und Bit 32. Jeder Wert behaelt seinen
    Platz - ein leerer darf die folgenden Fenster nicht vorruecken."""
    codes = str(app._state(c, "windowStates") or "").split(",")
    bits: list[int | None] = []
    for i in range(len((c.get("details") or {}).get("windows") or [])):
        try:
            b = int(float(codes[i])) if i < len(codes) else 0
        except (ValueError, TypeError, OverflowError):
            b = 0
        bits.append(None if b <= 0 or b & 32 else b)
    return bits


def _fenster_wort(b: int | None) -> str:
    """Zustandswort eines Fensters."""
    if b is None:
        return OHNE_MELDUNG
    return ("offen" if b & 4 else "gekippt" if b & 2 else "verriegelt" if b & 8
            else "geschlossen" if b & 1 else "entriegelt")


def _fenster_sammel(app, uuid: str, items: list[dict]) -> list[dict] | None:
    """Fenster einer Sammel-Ueberwachung: Eintraege, die eine andere
    WindowMonitor-Kachel sind (gleicher Name), werden durch deren Fenster
    ersetzt (Raum · Etage); zurueck kommen nur offene, gekippte und solche ohne
    Meldung, in dieser Folge. None = kein Eintrag ist eine Ueberwachung (normale Liste)."""
    namen = [_clean(x.get("name")) for x in app.controls.values() if x.get("type") == "WindowMonitor"]
    unter = {_clean(x.get("name")): (u, x) for u, x in app.controls.items()
             if x.get("type") == "WindowMonitor" and u != uuid and namen.count(_clean(x.get("name"))) == 1}
    if not any(it["label"] in unter for it in items):
        return None
    out = []
    for it in items:
        hit = unter.get(it["label"])
        if not hit:
            out.append(it)
            continue
        u2, c2 = hit
        kurz = it["label"].replace("Fensterüberwachung", "").replace("Fenster- und Türüberwachung", "").strip() \
            or it["label"]
        for j, (w, b) in enumerate(zip((c2.get("details") or {}).get("windows") or [], _fenster_bits(app, c2))):
            room = (_clean((app.rooms.get(w.get("room")) or {}).get("name")) if w.get("room") else "") \
                or _clean(w.get("installPlace"))
            out.append({"id": f"{uuid}:{u2}:{j}", "icon": "blind", "on": bool(b and b & 6),
                        "label": _clean(w.get("name") or f"Fenster {j + 1}"),
                        "val": _fenster_wort(b),
                        "room": " · ".join(x for x in (room, kurz) if x)})
    folge = {"offen": 0, "gekippt": 1, OHNE_MELDUNG: 2}
    return sorted((x for x in out if x["val"] in folge), key=lambda x: folge[x["val"]])


def _fenster_reihe(app, c: dict) -> list[int]:
    """Reihenfolge der Fenster-/Tuerueberwachung als Positionen in
    details.windows: offene, gekippte, ohne Meldung, dann der Rest - dieselbe
    Sortierung, die die Seite bisher bei jedem Tick live machte."""
    bits = _fenster_bits(app, c)
    return sorted(range(len(bits)), key=lambda i: 2 if bits[i] is None else 0 if bits[i] & 4 else 1 if bits[i] & 2 else 3)


def _central_cmd(app, uuid: str, cmd: str) -> str:
    """Befehl an einen Zentralbaustein auf selectedcontrols/<alle ids>/<befehl> umstellen.
    Andere Bausteine, schon vollstaendige oder nicht dokumentierte Befehle bleiben."""
    c = seiten.ansicht._resolve_control_by_action(app, uuid) or {}
    rx = app._CENTRAL_CMDS.get(c.get("type"))
    if rx is None or not rx.fullmatch(cmd):
        return cmd
    ids = [str(m.get("id")) for m in ((c.get("details") or {}).get("controls") or [])
           if isinstance(m, dict) and str(m.get("id", "")).isdigit()]
    return f"selectedcontrols/{','.join(ids)}/{cmd}" if ids else cmd


def _ohne_raum(name: str, room: str) -> str:
    """Raum am Anfang oder Ende eines Namens weglassen, wenn er schon in der Unterzeile
    steht ("Schiebetür - EG Wohnzimmer"); bleibt nichts uebrig, gilt der ganze Name."""
    if not room or room not in name:
        return name
    kurz = re.sub(rf"^{re.escape(room)}\s*[-–·,:]\s+|\s+[-–·]\s*{re.escape(room)}$|\s*[·,:]\s*{re.escape(room)}$", "", name).strip()
    return kurz or name


def _central_view(app, gid: str, c: dict, uuids: list, prof, route: dict) -> dict | None:
    """Zentralbaustein als Seite: Zusammenfassung gross, Mitglieder als
    Kacheln (antippen = Mitglied oeffnen), Sammelaktion(en) unten."""
    t = c.get("type")
    # Aktive zuerst (Licht an, Zone spielt, offen, scharf), in der beim
    # Aufruf gemerkten Reihenfolge (route reihe, aufruf_route): wer hier
    # tippt, sieht keine Zeile springen. Ohne gemerkte Folge ordnet die
    # Seite selbst (Jalousie ohne "an" bleibt in Strukturfolge).
    reihe = route.get("reihe") if isinstance(route, dict) else None
    uuids = _nach_reihe(uuids, reihe if isinstance(reihe, list) else _zentral_reihe(app, c))
    items, on = [], 0
    its = [seiten.ansicht._control_item(app, u, prof, show_room=True) for u in uuids]
    rooms = [it.get("room") or "" for it in its]
    by_room = all(rooms) and len(set(rooms)) == len(rooms)   # Raum nur, wenn eindeutig
    for u, it in zip(uuids, its):
        lbl = (it.get("room") if by_room else it.get("label")) or it.get("label") or ""
        items.append({"id": u, "label": lbl, "sub": it.get("sublabel") or "", "on": bool(it.get("on")),
                      "icon": it.get("icon") or "info", "nav": {"view": "control", "id": u}})
        on += 1 if it.get("on") else 0
    # gleiche Beschriftung mehrfach -> mit Raum/Name der Zone unterscheiden
    # (nur was Loxone liefert; ohne Raum bleibt die Nummer der Zone)
    cnt = {}
    for x in items:
        cnt[x["label"]] = cnt.get(x["label"], 0) + 1
    for x, it in zip(items, its):
        if cnt[x["label"]] > 1:
            alt = [y for y in (it.get("room"), it.get("label")) if y and y != x["label"]]
            x["label"] = " · ".join(alt + [x["label"]]) if alt else x["label"]
    if t in ("CentralLightController", "CentralJalousie"):
        # Zustand rechts, Unterzeile = Raum (Designsystem "Listen")
        for x, it in zip(items, its):
            room = it.get("room") or ""
            x["label"] = _ohne_raum((it.get("room") if by_room else it.get("label")) or x["label"], "" if by_room else room)
            # In Fahrt: "Öffnet · 62 % zu" ohne Pfeil; "Auto" gehoert als Zusatz nach unten
            stand = re.sub(r"^[▲▼]\s*", "", x["sub"])
            auto = stand.endswith(" · Auto")
            x["val"] = stand.removesuffix(" · Auto") or "–"
            da = room and re.search(rf"(?<!\w){re.escape(room)}(?!\w)", x["label"])
            x["sub"] = " · ".join(y for y in ("" if da else room, "Automatik" if auto else "") if y)
    cells = []
    if t == "CentralLightController":
        summary = _central_sum(t, on, len(uuids))
        # Doku Central Objects: CentralLightController on (selectedcontrols/<ids>/on)
        cells = [{"label": "Alle an", "cmd": {"uuid": c.get("uuidAction") or gid, "cmd": "on"}},
                 {"label": "Alle aus", "cmd": {"uuid": gid, "cmd": "__central/lightoff"}}]
    elif t == "CentralJalousie":
        summary = _jal_summe(app, uuids) or "–"
        for x in items:   # hervorgehoben wird, was die Zustandszeile zaehlt: offen
            x["on"] = _jal_offen(app, x["id"])
        cells = [{"label": "Alle auf", "cmd": {"uuid": gid, "cmd": "__central/up"}},
                 {"label": "Beschatten", "cmd": {"uuid": gid, "cmd": "__central/shade"}},
                 {"label": "Automatik", "cmd": {"uuid": gid, "cmd": "__central/auto"}},
                 {"label": "Alle zu", "cmd": {"uuid": gid, "cmd": "__central/down"}}]
    elif t in app._CENTRAL_DIRECT:
        return _central_list(app, gid, c, uuids, items, its, route)
    else:
        return None
    # Licht/Jalousie/Audio/Tor/Fenster/Alarm: die Folge ist oben schon "aktive
    # zuerst" (gemerkt beim Aufruf), hier nicht mehr live sortieren.
    for x in items:
        x["vb"] = x["on"]
    blocks = [{"k": "dhead", "room": "Zentral", "name": _clean(c.get("name"))},
              {"k": "big", "text": summary, "line": True, "extra": f"{len(items)} Lichter" if t == "CentralLightController" and len(items) > 1 else ""},
              {"k": "scenes", "items": items},
              {"k": "row", "act": True, "cells": cells}]
    return {"t": "view", "title": _clean(c.get("name")), "tab": "zentral", "route": route,
            "anchor": "bottom", "blocks": blocks}


def _central_list(app, gid: str, c: dict, uuids: list, items: list, its: list, route: dict) -> dict:
    """Zentral Audio/Alarm/Tor/Fenster: Uebersicht als Liste (Zustand rechts, Pfeil oeffnet
    das Mitglied) und Sammelbefehle direkt an den Zentralbaustein. Gesicherte Mitglieder ->
    Seite gesichert (PIN wie beim Einzelbaustein, keine zusaetzliche Rueckfrage)."""
    t = c.get("type")
    ua = c.get("uuidAction") or gid
    rows, n = [], 0
    for x, it in zip(items, its):
        mc = app.controls.get(x["id"]) or {}
        row = {"id": x["id"], "icon": x["icon"], "label": x["label"], "nav": x["nav"]}
        if t == "CentralAudioZone":
            sm = dienste.audio._sonn_for(app, mc) if mc.get("type") == "AudioZoneV2" else None
            play = dienste.audio._audio_playing(app, mc)
            row["sub"] = dienste.audio._song(app, mc) or ((sm or {}).get("title") or "")
            row["sub"] = row["sub"] if play and row["sub"] else dienste.audio._audio_wort(app, mc)
            row["on"] = play
            za = mc.get("uuidAction")
            if mc.get("type") in ("AudioZone", "AudioZoneV2") and za:   # Steuerung nur dieser Zone
                row["btn"] = {"icon": "pause" if play else "play", "label": "Pause" if play else "Abspielen",
                              "cmd": {"uuid": za, "cmd": "pause" if play else "play"}}
                row["vol"] = dienste.audio._audio_vol_regler(app, mc)
            else:   # z. B. MediaClient: nicht bedienbar, keine tote Zeile zwischen den Zonen
                continue
        elif t == "CentralAlarm":
            lvl = app._state(mc, "level") or 0
            armed = bool(app._state(mc, "armed"))
            row["val"] = "Alarm!" if lvl else ("Scharf" if armed else ("Wird scharf" if alarm_wird_scharf(app, mc) else "Unscharf"))
            row["vc"] = "crit" if lvl else ("b" if armed else "")
            row["on"] = armed
            row["sub"] = x.get("sub") if x.get("sub") not in ("Scharf", "Unscharf", "Wird scharf", "Alarm!") else ""
        else:   # Tor / Fenster: Oeffnung 0..1
            try:
                pos = float(app._state(mc, "position") or 0)
            except (TypeError, ValueError):
                pos = 0.0
            pct = round(pos * 100)
            row["val"] = "Geschlossen" if pct <= 0 else ("Offen" if pct >= 100 and t == "CentralGate" else f"{pct} % offen")
            row["vc"] = "b" if pct > 0 else ""
            row["on"] = pct > 0
            row["sub"] = (it.get("room") or "") if it.get("room") != x["label"] else ""
        n += 1 if row.get("on") else 0
        rows.append(row)
    # Keine Live-Sortierung ("aktive zuerst") mehr: die Folge steht seit dem
    # Aufruf der Seite fest (aufruf_route/_zentral_reihe, in _central_view
    # angewendet) - sonst springt die Zeile weg, waehrend man tippen will.
    word = {"CentralAudioZone": "Zonen", "CentralAlarm": "Anlagen", "CentralGate": "Tore", "CentralWindow": "Fenster"}[t]
    summary = _central_sum(t, n, len(rows)) if rows else "Keine Mitglieder"
    if t == "CentralAudioZone":
        # Eine Taste je nach Zustand (Loxone: Eingang Tg). "Alle aus" nur mit Gen.-1-Zonen:
        # bei Gen. 2 schaltet Pause die Zone ab.
        cells = [{"icon": "pause" if n else "play", "big": True, "label": "Alle pausieren" if n else "Alle abspielen",
                  "cmd": {"uuid": ua, "cmd": "pause" if n else "play"}}]
        if any((app.controls.get(x["id"]) or {}).get("type") == "AudioZone" for x in items):
            cells.append({"label": "Alle aus", "cmd": {"uuid": gid, "cmd": "__central/off"}})
    elif t == "CentralAlarm":
        cells = [{"label": "Alle scharf", "cmd": {"uuid": ua, "cmd": "on"}},
                 {"label": "Verzögert", "cmd": {"uuid": ua, "cmd": "delayedon"}},
                 {"label": "Alle unscharf", "cmd": {"uuid": ua, "cmd": "off"}}]
    elif t == "CentralGate":
        cells = [{"label": "Alle auf", "cmd": {"uuid": ua, "cmd": "open"}},
                 {"label": "Stopp", "cmd": {"uuid": ua, "cmd": "stop"}},
                 {"label": "Alle zu", "cmd": {"uuid": ua, "cmd": "close"}}]
    else:
        cells = [{"label": "Alle auf", "cmd": {"uuid": ua, "cmd": "fullopen"}},
                 {"label": "Stopp", "cmd": {"uuid": ua, "cmd": "stop"}},
                 {"label": "Alle zu", "cmd": {"uuid": ua, "cmd": "fullclose"}}]
    blocks = [{"k": "dhead", "room": "Zentral", "name": _clean(c.get("name"))},
              {"k": "big", "text": summary, "line": True, "extra": f"{len(rows)} {'Zone' if word == 'Zonen' and len(rows) == 1 else word}" if rows else ""}]
    # Gemeinsame Lautstaerke (Loxone: V+/V-) der spielenden Zonen: Balken zeigt ihren Mittelwert,
    # geaendert werden alle um denselben Betrag. Spielt nichts, ist er gesperrt.
    alle = [r["vol"]["value"] for r in rows if r.get("vol")]
    laut = [r["vol"]["value"] for r in rows if r.get("vol") and r["on"]] or alle
    if alle:
        blocks.append({"k": "avol", "vol": {"value": round(sum(laut) / len(laut)), "min": 0, "max": 100,
                                             "cmd": {"uuid": gid, "tmpl": "__central/vol/{d}"}, **({} if n else {"lock": True})}})
    if rows:   # ohne Mitglieder keine Liste und keine Sammeltasten
        blocks += [{"k": "mlist", "rows": rows}, {"k": "row", "act": True, "cells": cells}]
    v = {"t": "view", "title": _clean(c.get("name")), "tab": "zentral", "route": route,
         "anchor": "bottom", "blocks": blocks}
    if gid in miniserver.sec_uuids(app):
        v["secured"] = True
    return v


async def _central_laut(app, c: dict, d: int, pin: str | None) -> str:
    """Alle spielenden Zonen um denselben Betrag lauter/leiser. Der Betrag schrumpft, bevor eine Zone
    an 0 oder 100 anstoesst: sonst ginge das Verhaeltnis der Zonen verloren. Gesperrte bleiben aussen vor."""
    zonen = []
    for m in ((c.get("details") or {}).get("controls") or []):
        mc = app.controls.get(m.get("uuid")) or {}
        if mc.get("type") in ("AudioZone", "AudioZoneV2") and mc.get("uuidAction") and dienste.audio._audio_playing(app, mc) \
                and not app._sperre_text(mc["uuidAction"]):
            zonen.append((mc, dienste.audio._audio_vol_ist(app, mc)))
    frei = [(100 - v if d > 0 else v) for _, v in zonen if (v < 100 if d > 0 else v > 0)]
    d = max(-min(frei), d) if d < 0 and frei else min([d, *frei])
    res = "200"
    for mc, v in zonen:
        neu = max(0, min(100, v + d))
        if neu != v:
            r = await app.command(mc["uuidAction"], f"volume/{neu}", pin if mc.get("isSecured") else None)
            res = (r or "500") if r != "200" and res == "200" else res
    return res


async def _central_do(app, gid: str, action: str, pin: str | None = None) -> str:
    """Sammelaktion je Mitglied; gesicherte Mitglieder bekommen die PIN der Seite.
    -> "200", oder der erste Fehlercode eines Mitglieds (Rueckmeldung ans Panel)."""
    c = app.controls.get(gid) or {}
    by_type = app._CENTRAL_ACT.get(action) or {}
    if c.get("type") == "CentralAudioZone" and (m := re.fullmatch(r"vol/(-?\d{1,3})", action)):
        return await _central_laut(app, c, int(m[1]), pin)
    res = "200"
    for m in ((c.get("details") or {}).get("controls") or []):
        mc = app.controls.get(m.get("uuid")) or {}
        cmd = by_type.get(mc.get("type"))
        if cmd and mc.get("uuidAction"):
            r = await app.command(mc["uuidAction"], cmd, pin if mc.get("isSecured") else None)
            if r != "200" and res == "200":
                res = r or "500"
    return res
