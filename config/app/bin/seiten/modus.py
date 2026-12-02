"""Seiten: Betriebsmodus des Panels (Tag/Nacht/Schoner), Nachtzeit aus Uhr, Sonne oder Loxone,
Display-Abschaltung, Sensoren, Neu laden. Aus App verschoben; app = App, W = Modulnamen von webvisu."""
from __future__ import annotations

import re
import time
from datetime import date, datetime

import dienste.geraete
import loxone_weather
import verteilung
from gemeinsam import (
    NIGHT_FROM,
    NIGHT_TO,
    _clean,
    _clock_night,
    _hhmm_clean,
    _night_source,
    _wx_override_coords,
    log,
)


def panel_dpms(app, pid: str | None):
    """Display-Abschaltzeit (Sek.) fuer ein Panel aus dem Profil (0=nie,
    None=nicht gesetzt -> Agent nutzt seinen kiosk.conf-Default). Wird dem
    Panel-Agenten in der Announce-Antwort mitgegeben (er fuehrt xset aus)."""
    ui = {**app.theme.get("ui", {}),
          **((app.panels.get(pid or "") or {}).get("ui") or {})}
    v = ui.get("dpmsOff")
    return max(0, min(3600, int(v))) if isinstance(v, (int, float)) else None


def panel_night(app, pid: str | None) -> dict:
    """Nachtmodus je Panel: `dim` = Abdunklung in Prozent (0 = aus), `wake` =
    Sekunden, die eine Beruehrung wieder voll aufhellt (0 = nicht aufhellen).
    Wie panel_dpms(): Theme-Vorgabe, vom Panel-Profil ueberschreibbar."""
    ui = {**app.theme.get("ui", {}),
          **((app.panels.get(pid or "") or {}).get("ui") or {})}

    def _num(key, lo, hi, default):
        v = ui.get(key)
        return max(lo, min(hi, int(v))) if isinstance(v, (int, float)) else default

    return {"dim": _num("nightDim", 0, 90, 0), "wake": _num("nightWake", 0, 300, 20)}


def panel_sensors(app, pid: str | None) -> dict:
    """Sensoren der Kiosk-App (TbView) je Panel: `prox` = Annaeherung (wake: Display an,
    open: Display an + Dashboard schliessen, off: aus), `auto` = Helligkeit aus dem
    Lichtsensor, `min`/`max` = Helligkeitsbereich in Prozent. Theme-Vorgabe, Profil ueberschreibt."""
    ui = {**app.theme.get("ui", {}),
          **((app.panels.get(pid or "") or {}).get("ui") or {})}
    lo = ui.get("brightMin")
    hi = ui.get("brightMax")
    lo = max(1, min(100, int(lo))) if isinstance(lo, (int, float)) else 10
    hi = max(lo, min(100, int(hi))) if isinstance(hi, (int, float)) else 100
    return {"prox": ui.get("prox") if ui.get("prox") in ("wake", "open", "off") else "wake",
            "auto": ui.get("autoBright") is not False, "min": lo, "max": hi,
            "nightCam": ui.get("nightCam") is not False}      # nachts Kamera nur bei Annaeherung


def night_control_options(app) -> list:
    """Bausteine, die als Nacht-Ausloeser taugen: alles mit einem `active`-State
    (Switch, InfoOnlyDigital, PresenceDetector ...). Damit laesst sich auch ein
    Loxone-Betriebsmodus nutzen, sobald er in der Visu auf so einem Baustein
    liegt — der Modus selbst steht nicht in der Struktur (s. ARCHITEKTUR.md)."""
    out = []
    # Loxone-Betriebsmodi der Anlage (Struktur `operatingModes`): Nacht, solange
    # der gewaehlte Modus laeuft. Ausloeser-Kennung "opmode:<Id>".
    for mid, mname in sorted((app.op_modes or {}).items(), key=lambda kv: str(kv[1]).lower()):
        nm = _clean(mname)
        if nm:
            out.append({"uuid": f"opmode:{mid}", "name": f"Betriebsmodus: {nm}",
                        "type": "", "room": "", "mode": True})
    # Nur Betriebsmodi anbieten (Nutzerwunsch). Ein frueher gewaehlter Baustein bleibt
    # sichtbar und gueltig, damit eine bestehende Einstellung nicht still verschwindet.
    cur = str((app.night_cfg or {}).get("control") or "") if isinstance(getattr(app, "night_cfg", None), dict) else ""
    if cur and not cur.startswith("opmode:") and cur in app.controls:
        c = app.controls[cur]
        out.append({"uuid": cur, "name": _clean(c.get("name")) + " (bisheriger Baustein)", "type": c.get("type"),
                    "room": _clean((app.rooms.get(c.get("room")) or {}).get("name"))})
    return out


def _opmode_active(app, mid: str) -> bool | None:
    """Laeuft der Loxone-Betriebsmodus `mid` gerade? Quelle: globaler State
    `operatingMode` (Wert = Id des aktiven Modus). None, wenn nicht bekannt."""
    u = (app.global_states or {}).get("operatingMode")
    v = app.states.get(u) if isinstance(u, str) else None
    if isinstance(v, bool) or not isinstance(v, (int, float, str)) or v == "":
        return None
    # Mehrere gleichzeitig aktive Modi kommen ggf. als Liste ("1,6") - dann Mitgliedschaft
    teile = [t for t in re.split(r"[\s,;|]+", str(v).strip()) if t]
    try:
        return any(int(float(t)) == int(mid) for t in teile)
    except (TypeError, ValueError):
        return str(mid) in teile


def _sun_info(app) -> tuple[int, int, str] | None:
    """Sonnenauf-/-untergang heute als Minuten seit Mitternacht plus Herkunft.

    Ohne Internet. Rangfolge: 1) eingetragener Standort (Config, Uebersteuerung)
    -> berechnet ("standort"); 2) Miniserver-States `sunrise`/`sunset`
    ("miniserver"); 3) Standort des Miniservers -> berechnet ("berechnet");
    4) Sonnenzeiten im Wetterblock ("wetter"). None ohne jede Quelle.
    Berechnet wird mit loxone_weather.sun_times (NOAA, Zeitzone des Servers)."""
    def _calc(lat, lon):
        try:
            st = loxone_weather.sun_times(date.today(), float(lat), float(lon))
        except (TypeError, ValueError):
            return None
        if not st:
            return None
        a, b = loxone_weather._hm_min(st[0]), loxone_weather._hm_min(st[1])
        return (a, b) if a is not None and b is not None and a < b else None
    ov = _wx_override_coords(app.calendar_cfg)
    if ov:
        r = _calc(*ov)
        if r:
            return r[0], r[1], "standort"
    gs = app.global_states or {}
    ms = []
    for key in ("sunrise", "sunset"):
        u = gs.get(key)
        v = app.states.get(u) if isinstance(u, str) else None
        ms.append(int(v) if isinstance(v, (int, float)) and 0 <= v < 1440 else None)
    if ms[0] is not None and ms[1] is not None:
        return ms[0], ms[1], "miniserver"
    if app.ms_lat is not None and app.ms_lon is not None:
        r = _calc(app.ms_lat, app.ms_lon)
        if r:
            return r[0], r[1], "berechnet"
    w = (app._front or {}).get("weather") or {}
    out = []
    for key in ("sunrise", "sunset"):
        hm = w.get(key)
        if not (isinstance(hm, str) and ":" in hm):
            return None
        h, _, m = hm.partition(":")
        try:
            out.append(int(h) * 60 + int(m))
        except ValueError:
            return None
    return out[0], out[1], "wetter"


def _sun_minutes(app) -> tuple[int, int] | None:
    """Sonnenauf-/-untergang als Minuten seit Mitternacht (Ortszeit), siehe
    _sun_info(). None, wenn keine Quelle brauchbare Werte hat."""
    r = _sun_info(app)
    return (r[0], r[1]) if r else None


def _sun_block(app) -> dict | None:
    """Sonnenzeiten fuer Panel und Config: {rise, set, src} als "HH:MM"."""
    r = _sun_info(app)
    if not r:
        return None
    hm = lambda v: f"{v // 60:02d}:{v % 60:02d}"
    return {"rise": hm(r[0]), "set": hm(r[1]), "src": r[2]}


def _night_now(app) -> bool:
    """Ist gerade Nacht?

    Quelle nach night.source (_night_source): "loxone" = gewaehlter Betriebsmodus
    ("opmode:<Id>", Nacht = Modus laeuft) oder Baustein (`active`-State),
    "clock" = feste Uhrzeit von-bis (night.from/to, auch ueber Mitternacht),
    "sun" = Sonnenzeiten nach _sun_minutes() (Miniserver vor Wetterdienst),
    zuletzt NIGHT_FROM..NIGHT_TO. Ein gewaehlter, aber nicht (mehr)
    vorhandener Baustein faellt still auf die Sonnenzeiten zurueck."""
    cfg = app.night_cfg if isinstance(app.night_cfg, dict) else {}
    src = _night_source(cfg)
    now = datetime.now()
    if src == "clock":
        frm = _hhmm_clean(cfg.get("from"), NIGHT_FROM) or NIGHT_FROM
        to = _hhmm_clean(cfg.get("to"), NIGHT_TO) or NIGHT_TO
        return _clock_night(now.hour * 60 + now.minute, frm, to)
    u = cfg.get("control") if src == "loxone" else None
    if u and str(u).startswith("opmode:"):
        r = _opmode_active(app, str(u)[7:])
        if r is not None and str(u)[7:] in (app.op_modes or {}):
            return r
    elif u:
        c = app.controls.get(u)
        if c:
            return bool(app._state(c, "active"))
    sun = _sun_minutes(app)
    if sun:
        cur = now.hour * 60 + now.minute
        return cur >= sun[1] or cur < sun[0]
    hm = now.strftime("%H:%M")
    return hm >= NIGHT_FROM or hm < NIGHT_TO


def panel_reload(app, pid: str | None):
    """Auto-Neustart-Intervall (Stunden) fuer ein Panel aus dem Profil
    (0/None = aus). Gegen Einfrieren; der Agent startet Chromium periodisch
    neu. Wird in der Announce-Antwort mitgegeben."""
    ui = {**app.theme.get("ui", {}),
          **((app.panels.get(pid or "") or {}).get("ui") or {})}
    v = ui.get("reloadHours")
    return max(0, min(168, float(v))) if isinstance(v, (int, float)) else None


async def switch_mode(app, mode: str) -> list:
    """Betriebsmodus-Wechsel (von Loxone via /api/mode): jedes Panel mit
    aktiver Automatik und einer Zuordnung fuer diesen Modus auf sein Profil
    umschalten. Zwei Wege je Panel (adressiert ueber seinen Namen):
    1. geraeteunabhaengig: offene Browser-Verbindung mit `?device=<name>`
       bekommt per WS ein `{t:'switch'}` -> laedt sich mit neuem Profil neu
       (funktioniert auf jedem Browser/Kiosk, kein Agent noetig);
    2. Fallback: Linux-Panel-Agent per Fernstart (`?device=` nicht gesetzt).
    """
    mode = (mode or "").strip()
    results: list = []
    if not mode:
        return results
    changed = bool(app.last_mode) and mode != app.last_mode   # echter Wechsel (nicht Erstmeldung/Wiederholung)
    app.last_mode = mode   # merken -> frisch verbundene Geraete ziehen darauf nach
    now = time.time()
    by_name = {a["name"]: a for a in app.agents.values() if (now - a["ts"]) < 600}
    for name, cfg in list(app.devices.items()):
        if not cfg.get("auto", True):
            continue
        profile = (cfg.get("modes") or {}).get(mode)
        if not profile:
            continue
        # Panel-Wahl aus der Config gilt fest (alte Moduszuordnung wirkt dann nicht).
        # Wahl am Geraet gilt nur bis zum naechsten Moduswechsel: danach uebernimmt wieder
        # die Zuordnung (Wahl wird verworfen); gleiche Meldung aendert nichts
        pp = (cfg.get("prefs") or {})
        if pp.get("panel"):
            if pp.get("panelSrc") != "device" or not changed:
                continue
            try:
                pr = {k: v for k, v in cfg["prefs"].items() if k not in ("panel", "panelSrc")}
                ent = {k: v for k, v in cfg.items() if k != "prefs"}
                if pr:
                    ent["prefs"] = pr
                devs = dict(app.devices)
                devs[name] = ent
                dienste.geraete._write_devices(app, devs)
            except Exception as err:
                log.warning("Panel-Wahl von %s nicht zurueckgesetzt: %s", name, err)
        ws_targets = [ws for ws, dev in app.conn_dev.items() if dev == name]
        if ws_targets:
            sent = 0
            for ws in ws_targets:
                if (app.conn_prof.get(ws) or {}).get("id") == profile:
                    sent += 1            # zeigt bereits das richtige Profil
                    continue
                if await verteilung._send_or_drop(app, ws, {"t": "switch", "panel": profile}):
                    sent += 1
            results.append({"panel": name, "profile": profile,
                            "ok": sent > 0, "via": "ws"})
            continue
        agent = by_name.get(name)
        if agent:
            ok = await dienste.geraete._agent_start(app, agent, profile)
            results.append({"panel": name, "profile": profile,
                            "ok": ok, "via": "agent"})
        else:
            results.append({"panel": name, "profile": profile,
                            "ok": False, "error": "Gerät nicht online"})
    return results
