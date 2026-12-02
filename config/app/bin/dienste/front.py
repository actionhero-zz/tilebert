"""Front-Dienst: Daten fuer die Startseite (Termine, Wetter, Prognose) zyklisch holen und
puffern; Loxone-Wetter und Open-Meteo-Umschaltung. Aus App verschoben; app = App, W = Modulnamen von webvisu."""
from __future__ import annotations

import asyncio
import copy
import json
import math
import time
from datetime import date

import aiohttp
import front_info
import loxone_weather
import seiten.modus
from gemeinsam import (
    FRONT_INTERVAL,
    _calendar_config,
    _log_exc_limited,
    _wx_override_coords,
    log,
)
from konfig import _load_cfg, _write_cfg


def _weather_diag(app) -> dict:
    """Diagnose zum Loxone-Wetterserver: was die Anlage meldet und was davon
    ankommt. Sonst nirgends sichtbar — und die einzige verlaessliche Auskunft
    darueber, unter welchen Namen und in welchen Einheiten diese Anlage ihre
    Wetterwerte fuehrt."""
    cfg = app.weather_cfg or {}
    states = cfg.get("states") if isinstance(cfg.get("states"), dict) else {}
    eintraege = {rolle: len(app._lox_wx.get(u) or [])
                 for rolle, u in states.items() if isinstance(u, str)}
    akt = (app._lox_wx.get(states.get("actual")) or [None])[0]
    if isinstance(akt, dict):
        # NaN/Inf wuerde ungueltiges JSON ergeben — die Tabelle kann beides fuehren.
        akt = {k: (v if isinstance(v, int) or (isinstance(v, float) and math.isfinite(v)) else None)
               for k, v in akt.items()}
    return {
        "vorhanden": bool(cfg),
        "quelle": app._wx_source,
        "states": states,
        "eintraege": eintraege,
        "aktuellerEintrag": akt,      # Rohwerte: zeigt Einheiten und Groessenordnung
        "wetterlagen": loxone_weather.weather_texts(cfg),
        "format": cfg.get("format"),
        "feldtypen": cfg.get("weatherFieldTypes"),
    }


def _wx_om_active(app, cal: dict | None = None) -> bool:
    """Open-Meteo abfragen? Nur, wenn die Option bewusst eingeschaltet ist
    (calendar.weather_om) UND die Anlage keinen Loxone-Wetterdienst hat.
    Sonst gibt es keinerlei Anfrage an Open-Meteo."""
    cal = app.calendar_cfg if cal is None else cal
    return isinstance(cal, dict) and cal.get("weather_om") is True and not app.weather_cfg


def _wx_migrate(app) -> None:
    """Einmalig beim Update: Bestehende Anlagen, die bisher still Open-Meteo
    nutzten (kein Loxone-Wetterdienst, Standort vorhanden), bekommen die
    Option Open-Meteo eingeschaltet, damit ihr Wetter nicht verschwindet.
    Merker calendar.wx_migrated, danach nie wieder. Neuinstallationen (kein
    Miniserver, kein Standort eingetragen) bleiben bei "nur Loxone". Bei
    einer Bestandsanlage mit Miniserver wartet die Entscheidung auf die
    Struktur, erst dann steht fest, ob es einen Wetterdienst gibt."""
    raw = _load_cfg()
    if not isinstance(raw, dict):
        return
    rc = raw.get("calendar") if isinstance(raw.get("calendar"), dict) else {}
    if rc.get("wx_migrated"):
        return
    has_host = bool((raw.get("miniserver") or {}).get("host")) if isinstance(raw.get("miniserver"), dict) else False
    manual = _wx_override_coords(rc) is not None
    bestand = has_host or manual or rc.get("weather_ms") is False
    if bestand and has_host and not app._struct_loaded:
        return
    cal = dict(rc)
    cal["wx_migrated"] = True
    om = (bestand and not app.weather_cfg and "weather_om" not in cal
          and (manual or (app.ms_lat is not None and app.ms_lon is not None)))
    if om:
        cal["weather_om"] = True
    raw["calendar"] = cal
    try:
        _write_cfg(raw)
    except OSError:
        log.exception("Wetter-Umstellung nicht gespeichert")
        return
    app.calendar_cfg = _calendar_config()
    log.info("Wetterquelle umgestellt: %s", "Open-Meteo bleibt eingeschaltet (kein Loxone-Wetterdienst)"
             if om else "Loxone-Wetterdienst (Standard)")


def _loxone_weather(app) -> dict | None:
    """Wetter vom Loxone-Wetterserver aufbereitet — oder None, wenn die
    Anlage keinen hat bzw. die Daten (noch) nicht tragfaehig sind. Einen
    Rueckfall auf Open-Meteo gibt es dann nicht."""
    states = (app.weather_cfg or {}).get("states")
    if not isinstance(states, dict):
        return None
    actual = app._lox_wx.get(states.get("actual")) or []
    if not actual:
        return None
    forecast = app._lox_wx.get(states.get("forecast")) or []
    sun = seiten.modus._sun_block(app) or {}
    sr, ss = sun.get("rise"), sun.get("set")
    fore = 4                                  # Widgets zeigen 1-4 Tage davon
    try:
        return loxone_weather.build(app.weather_cfg, actual, forecast,
                                    sunrise=sr, sunset=ss, fore_days=fore,
                                    lat=app.ms_lat, lon=app.ms_lon)
    except Exception:
        log.exception("Wetterserver: Aufbereitung fehlgeschlagen — kein Wetter")
        return None


def _front_payload(app, data: dict) -> dict:
    return {"t": "front", "weather": data.get("weather"),
            # Sonnenzeiten ohne Internet (Miniserver bzw. berechnet), unabhaengig
            # vom Wetter: Ambient-Licht braucht sie auch ohne Wetterquelle.
            "sun": seiten.modus._sun_block(app),
            "events": data.get("events") or [], "holidays": data.get("holidays") or {},
            "calName": data.get("calName") or "Family",
            # Legende der Kalender (Name + Farbe, ohne die Abo-URLs) und
            # die Anzeigeoptionen, die das Panel dafuer braucht.
            "cals": data.get("cals") or [],
            "calColors": bool(data.get("colors", True)),
            "svEvents": data.get("sv_events") or 3}


def _front_cached_events(app, events: list) -> list:
    """Gespeicherte Termine auf HEUTE umschreiben.

    Der gespeicherte Stand kann von gestern sein — dauert der Aussetzer
    ueber Mitternacht, zeigt sein "Heute" auf den Vortag und laengst
    vergangene Tage stehen noch in der Liste. Beides hier richtigstellen,
    statt einen falschen Tag aufs Panel zu schicken.
    """
    heute = date.today()
    raus = []
    for e in events:
        try:
            d = date.fromisoformat(e.get("date") or "")
        except (ValueError, TypeError):
            continue
        if d < heute:
            continue
        label = front_info.day_label(d, heute)
        raus.append(e if e.get("day") == label else dict(e, day=label))
    return raus


def _front_wetter(app, data: dict, wx: dict | None) -> None:
    """Wetter vom Loxone-Wetterserver einsetzen und die aktive Quelle fuer die
    Diagnose festhalten. Mit Wetterdienst ist allein er zustaendig: liefert er
    (noch) nichts Brauchbares, gibt es kein Wetter, keinen Rueckfall."""
    meta = data["meta"]
    if wx is not None:
        data["weather"] = wx
        meta["wx_configured"] = True
        meta["wx_error"] = None
        meta["wx_source"] = "miniserver"
    elif app.weather_cfg:
        data["weather"] = None
        meta["wx_configured"] = True
        meta["wx_source"] = "miniserver"
        states = (app.weather_cfg or {}).get("states") or {}
        if app._lox_wx.get(states.get("actual") if isinstance(states, dict) else None):
            # Daten da, aber verworfen (Zeit, Einheit, Wetterlage, Vorhersage):
            # als Fehler melden, _front_keep haelt den letzten guten Stand.
            meta["wx_error"] = "Daten des Wetterdienstes nicht verwertbar"
        else:
            meta["wx_error"] = None
            meta["wx_wait"] = True      # Wetterdienst da, erster Push steht aus
    else:
        meta["wx_source"] = "open-meteo" if meta.get("wx_configured") else ""
    app._wx_source = meta["wx_source"]


def _front_nur_wetter(app, wx: dict | None) -> dict | None:
    """Front aus dem letzten Stand neu bauen, nur mit frischem Wetter.

    So reagiert die Front auf einen Wetter-Push des Miniservers, ohne
    den Kalender erneut abzufragen. Wie oft der Miniserver
    schickt, bestimmt er selbst. Hing daran ein Kalenderabruf, fragte
    tilebert iCloud Durchgang an Durchgang an, und iCloud sperrte das Abo
    mit 503 und Retry-After. Der letzte Stand ist schon durch _front_keep()
    gelaufen; ein zweiter Durchgang wuerde die Uhrzeit des letzten guten
    Kalenderstands verfaelschen.
    """
    if app._front_last is None:
        return None
    data = copy.deepcopy(app._front_last)
    # Liefert der Wetterserver gerade nichts Brauchbares, bleibt der letzte
    # Stand samt seiner Quelle stehen (kein Rueckfall auf Open-Meteo).
    if wx is not None:
        _front_wetter(app, data, wx)
    app._front_meta = data.get("meta", {})
    return _front_payload(app, data)


def _front_keep(app, data: dict) -> dict:
    """Bei einem fehlgeschlagenen Abruf den letzten guten Stand behalten.

    Ohne das loescht ein einzelner Aussetzer die Anzeige: `load_front()`
    faengt den Fehler ab und liefert eine LEERE Liste zurueck, der
    Diff-Vergleich sieht darin eine echte Aenderung und schickt sie los -
    der Kalender ist am Panel bis zu 15 Minuten weg, nur weil iCloud einmal
    503 gesagt hat. Der alte Stand ist in dem Fall die bessere Auskunft als
    gar keiner; die Einstellungsseite nennt den Fehler weiterhin und sagt
    jetzt dazu, von wann die gezeigten Daten sind.

    Die Termine werden JE KALENDER ueberbrueckt: bei mehreren Abos ist die
    Liste auch dann gefuellt, wenn eine Quelle ausfaellt — ein gemeinsamer
    Stand wuerde genau dann ueberschrieben und die Termine der ausgefallenen
    Quelle verschwinden lassen.
    """
    meta = data.get("meta") or {}

    quellen = meta.get("cal_sources") or []
    if quellen:
        frisch: dict = {}
        for e in data.get("events") or []:
            frisch.setdefault(e.get("ck") or "", []).append(e)
        zusammen, stale = [], None
        for q in quellen:
            k = q.get("key") or ""
            gut = app._front_good_cal.get(k)
            if q.get("error") and not frisch.get(k) and gut:
                zusammen.extend(_front_cached_events(app, gut["events"]))
                q["stale"] = gut["zeit"]
                stale = gut["zeit"]
            else:
                ev = frisch.get(k, [])
                zusammen.extend(ev)
                if not q.get("error"):
                    app._front_good_cal[k] = {"events": ev, "zeit": time.strftime("%H:%M")}
        # Quellen einzeln sortiert -> zusammengefuehrt neu ordnen.
        zusammen.sort(key=front_info.event_sort_key)
        data["events"] = zusammen
        meta["cal_count"] = len(zusammen)
        if stale:
            meta["events_stale"] = stale
    # Entfernte Kalender nicht ewig im Speicher mitschleppen.
    aktuell = {q.get("key") for q in quellen}
    for k in list(app._front_good_cal):
        if k not in aktuell:
            del app._front_good_cal[k]

    for fehler, feld in (("hol_error", "holidays"),
                         ("wx_error", "weather")):
        if meta.get(fehler) and not data.get(feld) and app._front_good.get(feld):
            data[feld] = app._front_good[feld]
            meta[f"{feld}_stale"] = app._front_good.get("_zeit")
        elif not meta.get(fehler) and data.get(feld):
            app._front_good[feld] = data[feld]
            app._front_good["_zeit"] = time.strftime("%H:%M")
    return data


async def front_task(app) -> None:
    """Kalender + Wetter periodisch laden und an die Panels schicken. Laeuft nur
    aktiv, wenn mindestens ein iCal-Abo ODER Koordinaten gesetzt sind.

    _front_refresh weckt die Schleife vorzeitig. Nach dem Speichern holt sie
    alles neu; bei neuem Wetter vom Miniserver tauscht sie nur das Wetter und
    laesst den Kalender bis zum naechsten Takt in Ruhe."""
    # Grenze je Host: mehrere Abos liegen oft beim selben Anbieter (iCloud,
    # Google). Acht gleichzeitige Verbindungen dorthin sehen nach einem
    # Ansturm aus — genau das beantwortet iCloud gern mit 503.
    app._front_session = aiohttp.ClientSession(
        connector=aiohttp.TCPConnector(limit_per_host=3))
    try:
        while True:
            _wx_migrate(app)                   # einmalig, ohne Miniserver sofort
            cfg = dict(app.calendar_cfg or {})
            # Wetterquelle: der Loxone-Wetterdienst, sonst Open-Meteo NUR als
            # bewusst gewaehlte Option. Ist sie aus, bleiben die Koordinaten
            # leer und load_front fragt Open-Meteo nicht an.
            om = _wx_om_active(app, cfg)
            geo = _wx_override_coords(cfg) or (
                (app.ms_lat, app.ms_lon) if app.ms_lat is not None and app.ms_lon is not None else None)
            cfg["lat"], cfg["lon"] = geo if (om and geo) else (None, None)
            cfg["fore_days"] = 4                 # Vorschau-Tage waehlt jedes Wetter-Widget selbst (max. 4)
            try:
                wx = _loxone_weather(app) if app.weather_cfg else None
                configured = (bool(front_info.calendar_sources(cfg)) or bool(app.weather_cfg)
                              or cfg.get("lat") is not None)
            except Exception:
                # Ungewoehnliche Wetterdaten duerfen Kalender/Wetter nicht bis zum
                # Neustart lahmlegen: diesen Durchgang auslassen, spaeter neu.
                _log_exc_limited(("front", "cfg"), "front_task: Wetter/Quellen nicht lesbar")
                wx, configured = None, False
                await asyncio.sleep(30)
                continue
            if configured:
                try:
                    if time.monotonic() < app._front_cal_due:
                        # Geweckt vom Wetter-Push, der Kalender ist noch nicht
                        # wieder faellig: nur das Wetter tauschen.
                        payload = _front_nur_wetter(app, wx)
                    else:
                        # Vor dem Abruf vormerken: auch ein unerwarteter Fehler
                        # darf keinen Abruf nach dem anderen nach sich ziehen.
                        app._front_cal_due = time.monotonic() + FRONT_INTERVAL
                        data = await front_info.load_front(app._front_session, cfg,
                                                           skip_weather=not om)
                        _front_wetter(app, data, wx)
                        data = _front_keep(app, data)   # Aussetzer loescht nichts
                        app._front_last = copy.deepcopy(data)
                        app._front_meta = data.get("meta", {})
                        payload = _front_payload(app, data)
                except Exception:
                    log.exception("front_task: Laden fehlgeschlagen")
                    payload = None
            else:
                app._front_meta = {}
                app._wx_source = ""
                payload = {"t": "front", "weather": None, "sun": seiten.modus._sun_block(app), "events": [],
                           "holidays": {}, "cals": [], "calColors": True,
                           "svEvents": 3,
                           "calName": (cfg.get("name") or "Family")}
            # Nur bei echter Aenderung senden (spart Broadcasts bei gleichem Stand).
            if payload is not None:
                key = json.dumps(payload, sort_keys=True, ensure_ascii=False)
                if key != app._front_key:
                    app._front = payload
                    app._front_key = key
                    app._front_dirty = True
            # Bis der Kalender wieder faellig ist (hoechstens FRONT_INTERVAL) ODER
            # bis ein Speichern oder neues Wetter vom Miniserver weckt. Nach einem
            # Wetter-Push nur die RESTzeit warten, sonst schoebe jeder Push den
            # naechsten Kalenderabruf weiter hinaus.
            warte = FRONT_INTERVAL
            if configured:
                warte = min(FRONT_INTERVAL, max(1.0, app._front_cal_due - time.monotonic()))
            try:
                await asyncio.wait_for(app._front_refresh.wait(), timeout=warte)
            except asyncio.TimeoutError:
                pass
            app._front_refresh.clear()
    finally:
        if app._front_session is not None:
            await app._front_session.close()
            app._front_session = None
