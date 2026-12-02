"""Verteilung: Takt (broadcaster), Ansichten je Verbindung neu rendern und senden,
langsame Verbindungen drosseln/trennen, Push einzelner Werte, naechtliche Neustarts. Aus App verschoben; app = App, W = Modulnamen von webvisu."""
from __future__ import annotations

import asyncio
import json
import sys
import time

import dienste.geraete
import miniserver
import seiten.ansicht
import seiten.modus
import seiten.tabs
from gemeinsam import (
    DEVICE_MODELS,
    NEULADEN_STUNDE,
    PUSHLOG_KEEP,
    _json_sicher,
    _log_exc_limited,
    log,
)
from konfig import PUSHLOG_FILE, _atomic_write


def push_uuid(app, uuid: str) -> str | None:
    """Taster-UUID zu einer Befehls-UUID (uuidAction oder Control-UUID)."""
    c = app.controls.get(uuid)
    if c and c.get("type") == "Pushbutton":
        return uuid
    for cu, cc in app.controls.items():
        if cc.get("type") == "Pushbutton" and cc.get("uuidAction") == uuid:
            return cu
    return None


def push_record(app, cu: str, ok: bool, src: str) -> None:
    """Ausloesung eintragen (neueste zuerst, max. PUSHLOG_KEEP) und speichern."""
    lst = [{"ts": round(time.time(), 1), "ok": bool(ok), "src": (src or "")[:40]}] + (app.push_hist.get(cu) or [])
    app.push_hist[cu] = lst[:PUSHLOG_KEEP]
    app._dirty = True
    try:
        _atomic_write(PUSHLOG_FILE, json.dumps(app.push_hist, ensure_ascii=False))
    except OSError as err:
        log.debug("Taster-Historie nicht gespeichert: %s", err)


async def _send_or_drop(app, ws, payload, raw: str | None = None) -> bool:
    """Sendet an ein Panel; bei JEDEM Fehler ODER Haenger (Timeout) wird die
    Verbindung getrennt (nicht nur bei ConnectionError — aiohttp wirft bei
    sterbenden Sockets auch RuntimeError, oder send blockiert bei half-open).
    Das ws wird zusaetzlich geschlossen, damit das Panel den Abbruch bemerkt
    und sich neu verbindet (statt still ohne Live-Updates weiterzulaufen)."""
    if ws.closed:
        app.drop_conn(ws)
        return False
    lock = app._ws_locks.get(ws)
    if lock is None:
        lock = asyncio.Lock()
        if ws in app.conn_prof:                # nur fuer angemeldete Verbindungen merken (sonst Leck)
            app._ws_locks[ws] = lock

    async def _do():
        async with lock:
            await ws.send_str(raw if raw is not None else _json_sicher(payload))
    try:
        # Zeitlimit gilt fuer Warten auf die Sperre UND das Senden
        await asyncio.wait_for(_do(), timeout=5)
        return True
    except Exception as err:
        if ws in app.conn_route:
            log.info("Panel '%s' getrennt: Senden fehlgeschlagen (%s)",
                     app.conn_dev.get(ws) or (app.conn_info.get(ws) or {}).get("ip") or "?",
                     type(err).__name__ + (f": {err}" if str(err) else ""))
        app.drop_conn(ws)
        try:
            await ws.close()
        except Exception:
            pass
        return False


async def _send_all(app, targets, payload) -> int:
    """An mehrere Panels GLEICHZEITIG senden: ein haengendes Panel (z. B.
    schlafendes WLAN) darf die anderen nicht ausbremsen - nacheinander mit je
    5 s Zeitlimit stauten sich sonst die Live-Werte im ganzen Haus."""
    targets = list(targets)
    if not targets:
        return 0
    try:
        raw = _json_sicher(payload)               # einmal serialisieren statt je Panel
    except Exception:
        raw = None                                # Fehlerfall wie bisher je Verbindung
    res = await asyncio.gather(*(_send_or_drop(app, ws, payload, raw) for ws in targets))
    return sum(1 for r in res if r)


def _nrestart_on(app, name: str) -> bool:
    """Fully auf diesem Geraet nachts neu starten? Eigene Wahl, sonst Vorgabe
    des Geraetetyps (Shelly: ja - dort waechst der Speicher von Fully ueber Tage)."""
    cfg = app.devices.get(name) if isinstance(app.devices.get(name), dict) else {}
    mdl = DEVICE_MODELS.get(cfg.get("model") or "") or {}
    if mdl.get("os") != "android" or not cfg.get("fully"):
        return False
    if app.kiosk_last.get(name) != "fully":   # nur wenn das Geraet wirklich mit Fully laeuft
        return False
    return bool(cfg.get("nrestart", mdl.get("shelly", False)))


async def _nightly_restarts(app) -> None:
    """Einmal je Nacht (NEULADEN_STUNDE): Fully per adb neu starten. Das Neuladen
    der Seite raeumt nur die Seite auf; der Speicher des Fully-Prozesses (inkl.
    Grafik) wird erst durch einen Neustart der App frei. Nacheinander, adb ist
    ohnehin gesperrt; die Seite schaltet das Display danach wieder selbst ab."""
    for name in [n for n in app.devices if _nrestart_on(app, n)]:
        try:
            r = await dienste.geraete.kiosk_restart(app, name, "app")
            log.info("Nächtlicher Neustart von Fully auf %s: %s", name,
                     "ok" if r.get("ok") else r.get("error", "Fehler"))
        except Exception as e:                # ein Geraet darf die anderen nicht aufhalten
            log.warning("Nächtlicher Neustart %s fehlgeschlagen: %s", name, e)


async def _broadcast_tick(app) -> None:
    now = time.time()
    lt = time.localtime(now)
    if lt.tm_hour == NEULADEN_STUNDE and lt.tm_min >= 5 and app._nr_day != lt.tm_yday:
        app._nr_day = lt.tm_yday          # 3:05 - nach dem Neuladen der Seiten um 3:00
        app._spawn(_nightly_restarts(app))
    if app.diag and now >= app._diag_next:
        _diag_stats(app, now)
    ok = miniserver.ms_ok(app, now)
    if ok != app.ms_sent:
        app.ms_sent = ok
        if not ok:
            log.warning("Miniserver seit %ds nicht erreichbar -> Panels melden", int(now - app.ms_down_since))
        await _send_all(app, app.conn_route, {"t": "ms", "ok": ok, "since": int(app.ms_down_since * 1000),
                                               "why": "" if ok else (app.ms_reason or "")})
    if now >= app._sl_next:
        app._sl_next = now + 3
        app._scene_light_learn(now)
    if app._irr_due and now >= app._irr_try:
        app._irr_try = now + 5
        app._spawn(app._irr_check(now))
    while app._pending_ring:
        ev = app._pending_ring.pop(0)
        log.info("Klingel → %s: %s%s", "an" if ev["on"] else "aus", ev["id"],
                 (" (eigener Ton: %s)" % ev["soundUrl"]) if ev.get("soundUrl")
                 else (" (Standardton)" if ev.get("sound") else ""))
        if ev["on"]:
            app._spawn(dienste.geraete.display_drivers(app, True))   # Kiosk-Apps ueber HTTP wecken
        # Ziele zentral (Tuerstation: Wandgeraete/Auswahl); "aus" geht an alle, damit nichts haengen bleibt
        tg = app.event_targets("ring", ev["id"]) if ev["on"] else list(app.conn_route)
        await _send_all(app, tg, {"t": "ring", "id": ev["id"],
                                  "on": ev["on"], "sound": ev.get("sound", False),
                                  "soundUrl": ev.get("soundUrl")})
    while app._pending_alarm:
        ev = app._pending_alarm.pop(0)
        tg = app.event_targets("wake", ev["id"]) if ev["on"] else list(app.conn_route)   # "aus" an alle
        log.info("Wecker %s → %s (%d Geräte)", "an" if ev["on"] else "aus", ev["id"], len(tg))
        if ev["on"] and not tg:
            log.info("Wecker %s klingelt nirgends: keine Kachel in einem verbundenen Panel", ev["id"])
        if ev["on"] and tg:
            app._spawn(dienste.geraete.display_drivers(app, True))
        await _send_all(app, tg, {"t": "alarm", "id": ev["id"], "on": ev["on"]})
    while app._pending_sec:
        ev = app._pending_sec.pop(0)
        msg = app.sec_alarm_msg(ev["id"], ev["on"])
        # "aus" geht an alle Verbundenen (wie Klingel/Wecker), damit nichts stehen bleibt
        targets = app.event_targets("alarm", ev["id"]) if ev["on"] else list(app.conn_route)
        log.info("Sicherheits-Alarm %s → %s (%d Panels)", "an" if ev["on"] else "aus", ev["id"], len(targets))
        if ev["on"] and targets:
            app._spawn(dienste.geraete.display_drivers(app, True))
        # Ton je Panel (Profil -> Alarm-Vollbild -> "Ton am Panel"), alle gleichzeitig
        await asyncio.gather(*(_send_or_drop(app, ws, {**msg, "sound": bool((app.conn_prof.get(ws) or {}).get("alarmTone"))})
                               for ws in targets))
    if app._front_dirty:
        # Front (Kalender/Wetter) an alle Panels. Neu verbundene bekommen den
        # aktuellen Stand ausserdem direkt beim Verbinden (ws_handler).
        app._front_dirty = False
        if app._front is not None:
            # Meist hat sich nur das Wetter bewegt (Miniserver-Push, z.B. Wind):
            # dann nur das Wetter schicken statt erneut aller Termine (~14 KB).
            prev, cur = app._front_sent, app._front
            if prev and {k: v for k, v in prev.items() if k != "weather"} == \
                    {k: v for k, v in cur.items() if k != "weather"}:
                out = {"t": "front", "part": "weather", "weather": cur.get("weather")}
            else:
                out = cur
            app._front_sent = cur
            await _send_all(app, app.conn_route, out)
    if app._pending_reload:
        # Loxone-Struktur hat sich geaendert (Config) -> Panels neu laden, damit
        # neue/umbenannte Controls erscheinen. Nur bei echter Aenderung gesetzt.
        app._pending_reload = False
        await _send_all(app, app.conn_route, {"t": "reload"})
    night = seiten.modus._night_now(app)
    if night != app._night_on:
        # Nur beim Wechsel senden — die Panels halten den Zustand selbst.
        app._night_on = night
        log.info("Nachtmodus %s", "an" if night else "aus")
        await _send_all(app, app.conn_route, {"t": "night", "on": night})
    if app._dirty and app.conn_route:
        app._dirty = False
        # Gleiche Ansicht (Route + Profil) nur EINMAL je Takt aufbauen, auch wenn
        # mehrere Panels sie zeigen - das Rendern ist der teuerste Teil des Takts.
        app._tick_memo = {}
        for _ws, _rt in list(app.conn_route.items()):
            if "reihe" not in _rt:
                # Seite vor Struktur oder States aufgerufen (Neustart des
                # Servers): Reihenfolge nachtragen, sobald sie feststeht
                _nach = seiten.ansicht.aufruf_route(app, _rt)
                if "reihe" in _nach:
                    app.conn_route[_ws] = _nach
        # Jedes Panel einzeln und GLEICHZEITIG beliefern (siehe _send_all):
        # ein haengendes Panel verzoegert nur sich selbst, nicht das ganze Haus.
        await asyncio.gather(*(_push_conn(app, ws, route) for ws, route in list(app.conn_route.items())))


def _memo_json(memo: dict, key: tuple, obj) -> str | None:
    """JSON einer im Tick-Memo geteilten Nachricht nur einmal je Tick erzeugen
    (alle Panels mit gleicher Ansicht bekommen denselben Text)."""
    jk = ("json",) + key
    raw = memo.get(jk)
    if raw is None or memo.get(("obj",) + key) is not obj:
        try:
            raw = _json_sicher(obj)
        except Exception:
            return None                           # Fehlerfall wie bisher in _send_or_drop
        memo[jk], memo[("obj",) + key] = raw, obj
    return raw


async def _push_conn(app, ws, route) -> None:
    """Aktuelle Ansicht (plus Panes, Dashboard) an EIN Panel - nur was sich
    seit der letzten Zustellung an dieses Panel geaendert hat."""
    if ws not in app.conn_route:             # inzwischen getrennt
        return
    prof = app.conn_prof.get(ws)
    memo = app._tick_memo
    t0 = time.perf_counter()
    try:
        # Profil-Id statt Objekt: jede Verbindung haelt ihr eigenes (inhaltsgleiches) Profil-dict
        rk = ("view", json.dumps(route, sort_keys=True, default=str), (prof or {}).get("id"), bool((prof or {}).get("bigValues")))
        msg = memo.get(rk)
        if msg is None:
            msg = memo[rk] = app.render(route, prof)
            dt = time.perf_counter() - t0          # Diagnose: Renderzeit je Minute
            app._rt_sum += dt
            app._rt_n += 1
            app._rt_max = max(app._rt_max, dt)
    except Exception:
        # EINE fehlerhafte Kachel/Route darf NIEMALS die Live-Update-
        # Schleife killen. Fehler loggen, diese Verbindung ueberspringen.
        _log_exc_limited(("render", str(route)), "render() fehlgeschlagen (route=%s) — uebersprungen", route)
        return
    saver_msg = None
    try:
        sk = ("saver", (prof or {}).get("id"), bool((prof or {}).get("bigValues")))
        saver_msg = memo.get(sk)
        if saver_msg is None:
            saver_msg = memo[sk] = seiten.tabs.saver_data(app, prof or {})
    except Exception:
        _log_exc_limited(("saver", str(None)), "saver_data fehlgeschlagen")
    # Nur senden, was sich seit der letzten Zustellung an DIESE
    # Verbindung geaendert hat. Der Tick laeuft, sobald sich
    # irgendein Wert im Haus bewegt — meist betrifft das die
    # Ansicht dieses Panels gar nicht, und das Panel wuerde
    # dieselbe Ansicht erneut bekommen und komplett neu zeichnen.
    if app.conn_route.get(ws) is not route:
        return       # Panel hat inzwischen navigiert - die neue Ansicht kam schon per nav
    last = app._last_sent.setdefault(ws, {})
    if msg != last.get("view"):
        if not await _send_or_drop(app, ws, msg, _memo_json(memo, rk, msg)):
            return
        last["view"] = msg
    sec_msg = {"t": "sec", "u": miniserver.sec_uuids(app)}
    if sec_msg != last.get("sec"):
        if not await _send_or_drop(app, ws, sec_msg):
            return
        last["sec"] = sec_msg
    if saver_msg is not None and saver_msg != last.get("saver"):
        if not await _send_or_drop(app, ws, saver_msg, _memo_json(memo, sk, saver_msg)):
            return
        last["saver"] = saver_msg


def _diag_stats(app, now: float) -> None:
    """Diagnose: eine Zeile je Minute - Miniserver-Zustand, Werte/Minute,
    Alter der letzten Miniserver-Nachricht und die verbundenen Panels."""
    first = not app._diag_next
    app._diag_next = now + 60
    rx = getattr(app.ws, "_last_rx", 0) if app.ws else 0
    age = f"{time.monotonic() - rx:.0f}s" if rx else "-"
    panels = ", ".join(f"{app.conn_dev.get(w) or (app.conn_info.get(w) or {}).get('ip') or '?'}"
                       f"[{(r or {}).get('view')}:{(r or {}).get('tab') or (r or {}).get('id') or ''}]"
                       for w, r in list(app.conn_route.items())) or "keine"
    # Server selbst: Speicher (RSS) und CPU-Anteil seit der letzten Zeile - zeigt, ob
    # der Dienst ueber Tage waechst oder den LoxBerry belastet.
    cpu_now, wall_now = time.process_time(), time.monotonic()
    cpu_pct = (100.0 * (cpu_now - app._diag_cpu[0]) / max(1e-6, wall_now - app._diag_cpu[1])
               if app._diag_cpu else 0.0)
    app._diag_cpu = (cpu_now, wall_now)
    log.info("Diagnose: Miniserver %s, letzte Nachricht vor %s, %s Werte/min, %d States, "
             "Render %d× / %.0f ms (max %.0f ms), Server %s MB / %.1f %% CPU, Panels: %s",
             "verbunden" if app.ms_up else "GETRENNT", age,
             "?" if first else app._diag_vals, len(app.states),
             app._rt_n, app._rt_sum * 1000, app._rt_max * 1000,
             _rss_mb(), cpu_pct, panels)
    app._rt_sum, app._rt_n, app._rt_max = 0.0, 0, 0.0
    app._diag_vals = 0


async def broadcaster(app) -> None:
    # Diese Schleife darf NIEMALS sterben — sonst bekommen ALLE Panels keine
    # Live-Updates mehr (Symptom: Aktion wird ausgefuehrt, aber erst nach
    # Weg-/Zurueck-Navigieren angezeigt). Der ganze Tick ist deshalb gekapselt.
    while True:
        await asyncio.sleep(0.3)
        try:
            await _broadcast_tick(app)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("broadcaster-Tick fehlgeschlagen — Schleife laeuft weiter")


async def _push(app, msg: dict, panel: str = "", device: str = "") -> int:
    """Push an offene Visu-Verbindungen (Server -> Browser). Optional gefiltert
    auf ein Panel-Profil (`panel`) oder ein Geraet (`device`, aus ?device=).
    Gibt die Anzahl erreichter Panels zurueck."""
    panel = (panel or "").strip()
    device = (device or "").strip()
    targets = [ws for ws in list(app.conn_prof)
               if (not panel or (app.conn_prof.get(ws) or {}).get("id") == panel)
               and (not device or app.conn_dev.get(ws) == device)]
    return await _send_all(app, targets, msg)


def _rss_mb() -> str:
    """Aktueller Speicher des Servers in MB (Linux /proc; sonst Hoechstwert)."""
    try:
        with open("/proc/self/status") as f:
            for ln in f:
                if ln.startswith("VmRSS:"):
                    return str(round(int(ln.split()[1]) / 1024))
    except OSError:
        pass
    try:
        import resource
        m = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return str(round(m / (1024 * 1024 if sys.platform == "darwin" else 1024)))
    except Exception:
        return "?"
