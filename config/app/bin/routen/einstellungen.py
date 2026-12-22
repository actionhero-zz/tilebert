"""HTTP: System-Einstellungen (Miniserver, Diagnose, Nacht, Audio, Intercom, Wetter, Kalender). Aus webvisu.py verschoben."""
from __future__ import annotations

import asyncio
import os
import re
import ssl as _ssl
import time
from datetime import datetime
from typing import TYPE_CHECKING
from urllib.parse import quote, unquote, urlsplit

import aiohttp
import dienste.audio
import front_info
import miniserver
import seiten.modus
import seiten.tabs
import verteilung
from aiohttp import web
from gemeinsam import (
    _NOCACHE,
    _SOUND_EXT_BY_MIME,
    _SOUND_MAX_BYTES,
    _SOUND_MIME_BY_EXT,
    _URL_HOST_RE,
    _URL_PW_NAME_RE,
    _URL_Q_RE,
    _URL_SCHEME_RE,
    APP_VERSION,
    CAM_RECONNECT_HOURS,
    DIAG_KEEP,
    DIAG_MAX,
    NIGHT_FROM,
    NIGHT_TO,
    URL_MASK,
    _audiometa_config,
    _calendar_config,
    _clean,
    _clean_crop,
    _cmd_watch_config,
    _diag_apply,
    _hhmm_clean,
    _intercom_config,
    _night_config,
    _night_source,
    _sound_file_for,
    log,
)
from konfig import DIAG_FILE, SOUNDS_DIR, _load_cfg, _write_cfg
from loxone_api.client import LoxoneAuthError

if TYPE_CHECKING:
    from app import App


def _ms_proto_mode(ms: dict) -> str:
    """Auswahl fuer die Oberflaechen: auto | https | http."""
    if miniserver._ms_proto_auto(ms):
        return "auto"
    return "https" if ms.get("https") else "http"


def _url_pw_name(name: str) -> bool:
    """Ist ein Query-Parametername ein Passwort/Schluessel?"""
    try:
        name = unquote(name)
    except (ValueError, TypeError):
        pass
    return bool(_URL_PW_NAME_RE.fullmatch(name.strip()))


def _url_split_ui(u: str):
    """URL in (Schema://, Userinfo, Rest ab Host) zerlegen; None ohne Userinfo.
    Fail-closed: Das Passwort darf unkodiert '@', '/', '?' oder '#' enthalten. Steht vor
    dem ersten '@' ein Passwort (user:...), endet die Userinfo am LETZTEN '@', auf das ein
    plausibler host[:port] folgt; passt kein Host, am letzten '@' der Authority (sonst der
    ganzen URL) - lieber zu viel maskieren als ein Passwortstueck zeigen."""
    m = _URL_SCHEME_RE.match(u or "")
    if not m:
        return None
    pre, a = m.group(0), u[m.end():]
    cut = len(a)
    for ch in "/?#":
        k = a.find(ch)
        if k >= 0:
            cut = min(cut, k)
    auth = a[:cut]

    def host_ok(j: int) -> bool:
        rest = a[j + 1:]
        hm = _URL_HOST_RE.match(rest)
        return bool(hm and hm.group(0) and (hm.end() == len(rest) or rest[hm.end()] in "/?#"))

    if "@" not in auth and _URL_HOST_RE.fullmatch(auth):   # host[:port] ohne Userinfo
        return None
    f = a.find("@")
    if f < 0:
        return None
    user, sep, _pw = a[:f].partition(":")
    if not sep:                                      # nur Benutzername, nichts Geheimes
        if "@" not in auth:
            return None
        j = auth.rfind("@")
        return (pre, a[:j], a[j + 1:]) if host_ok(j) else None
    if any(c in user for c in "/?#"):                # ':' gehoert zu Pfad/Query, keine Userinfo
        return None
    js = [k for k in range(f, len(a)) if a[k] == "@" and host_ok(k)]
    j = js[-1] if js else (auth.rfind("@") if "@" in auth else a.rfind("@"))
    return (pre, a[:j], a[j + 1:])


def _url_origin(u: str):
    """(Schema, Host, Port) einer URL fuer den Herkunftsvergleich; bei unparsbarem Host
    der rohe Authority-Text (gleiche Zerlegung wie beim Maskieren)."""
    sp = _url_split_ui(u)
    if sp:
        u = sp[0] + sp[2]
    try:
        p = urlsplit(u)
        return (p.scheme.lower(), (p.hostname or "").lower(), p.port)
    except ValueError:
        m = _URL_SCHEME_RE.match(u)
        if not m:
            return None
        return ("raw", re.split(r"[/?#]", u[m.end():], 1)[0].lower(), u[:m.end()].lower())


def _url_mask_q(rest: str) -> str:
    return _URL_Q_RE.sub(lambda m: m.group(1) + m.group(2) + "=" + (URL_MASK if m.group(3) else "")
                         if _url_pw_name(m.group(2)) else m.group(0), rest)


def _mask_url(u: str) -> str:
    """Passwort-Teile einer URL durch URL_MASK ersetzen (Benutzername bleibt sichtbar)."""
    if not u:
        return u
    sp = _url_split_ui(u)
    if not sp:
        return _url_mask_q(u)
    pre, ui, rest = sp
    user, sep, _pw = ui.partition(":")
    return pre + (user + ":" + URL_MASK if sep else ui) + "@" + _url_mask_q(rest)


def _unmask_url(new: str, old: str) -> str:
    """Platzhalter in einer aus der Config zurueckkommenden URL durch die alten Werte ersetzen -
    nur wenn Schema, Host und Port unveraendert sind (sonst bleibt die Maske stehen)."""
    if not new or URL_MASK not in new or not old:
        return new
    o1, o2 = _url_origin(old), _url_origin(new)
    if o1 is None or o1 != o2:
        return new
    so, sn = _url_split_ui(old), _url_split_ui(new)
    orest = so[2] if so else old
    olds = {m.group(2).lower(): m.group(3) for m in _URL_Q_RE.finditer(orest) if _url_pw_name(m.group(2))}

    def q(rest: str) -> str:
        return _URL_Q_RE.sub(lambda m: m.group(1) + m.group(2) + "=" + olds.get(m.group(2).lower(), "")
                             if m.group(3) == URL_MASK and _url_pw_name(m.group(2)) else m.group(0), rest)
    if not sn:
        return q(new)
    pre, ui, rest = sn
    user, sep, pw = ui.partition(":")
    if sep and pw == URL_MASK and so and ":" in so[1]:
        ui = user + ":" + so[1].partition(":")[2]
    return pre + ui + "@" + q(rest)


def _diag_files() -> list:
    """Vorhandene Log-Dateien, aelteste zuerst (diag.log.2, .1, diag.log)."""
    fs = [DIAG_FILE.with_name(f"diag.log.{i}") for i in range(DIAG_KEEP, 0, -1)] + [DIAG_FILE]
    return [f for f in fs if f.is_file()]


async def api_settings(request: web.Request) -> web.Response:
    app: App = request.app["app"]
    cfg = _load_cfg()
    ms = cfg.get("miniserver", {})
    ic = cfg.get("intercom", {})
    env_ms = bool(os.environ.get("LOXPANEL_MS_HOST"))

    def icv(uuid):
        e = ic.get(uuid) or {}
        if isinstance(e, str):
            e = {"url": e}
        return {"url": _mask_url((e.get("url") or "").strip()), "user": e.get("user", ""),
                "hasPass": bool(e.get("pass")),
                # Ton am Panel bei Klingeln (generischer Wecker-Ton, oder eigener
                # Upload s.u.) - je Intercom einzeln abschaltbar. Default AUS:
                # bestehende Installationen sollen nach dem Update nicht
                # ploetzlich unaufgefordert piepen.
                "sound": bool(e.get("sound")),
                "ringTargets": e.get("ringTargets") if isinstance(e.get("ringTargets"), list) else "walls",
                "reconnect": seiten.tabs._cam_reconnect_h(app, uuid),
                "crop": _clean_crop(e.get("crop")),
                # Eigener hochgeladener Klingelton (MP3/OGG/WAV/M4A/AAC) statt
                # des generischen Weckertons - nur der Vorhanden-Status, die
                # Datei selbst liefert /api/sound?id=<uuid>.
                "hasCustomSound": _sound_file_for(uuid) is not None}

    intercoms = [{"uuid": u, "name": _clean(c.get("name")), **icv(u)}
                 for u, c in app.controls.items() if c.get("type") == "Intercom"]
    cameras = [{"id": k, "name": str(e.get("name") or ""), "url": _mask_url((e.get("url") or "").strip()),
                "user": e.get("user", ""), "hasPass": bool(e.get("pass")), "crop": _clean_crop(e.get("crop"))}
               for k, e in ic.items() if k.startswith("cam_") and isinstance(e, dict)]
    cal = cfg.get("calendar", {}) if isinstance(cfg.get("calendar"), dict) else {}
    return web.json_response({
        "miniserver": {
            "host": ms.get("host") or os.environ.get("LOXPANEL_MS_HOST", ""),
            "user": ms.get("user") or os.environ.get("LOXPANEL_MS_USER", ""),
            "port": ms.get("port", 443),
            # wirksames Schema (gespeichert/erkannt oder alt aus dem Port) und Auswahl auto|https|http
            "https": miniserver._ms_https(ms.get("port", 443), ms.get("https")),
            "httpsMode": _ms_proto_mode(ms),
            "verify_tls": bool(ms.get("verify_tls", False)),
            "hasPass": bool(ms.get("pass")) or env_ms,
        },
        "intercoms": intercoms,
        "cameras": cameras,
        "audiometa": {"servers": [dienste.audio._audio_server_info(app, u)
                                  for u in sorted(app.mediaservers, key=lambda u: (app.mediaservers[u], u))]},
        "calendar": {
            # Quellen normalisiert (inkl. Migration einer alten einzelnen
            # ical_url), damit die Einstellungsseite genau das sieht, womit der
            # Server auch arbeitet.
            "sources": [{"name": q["name"], "url": q["url"], "color": q["color"],
                         "key": q["key"]}
                        for q in front_info.calendar_sources(cal)],
            "holiday_url": (cal.get("holiday_url") or "").strip(),
            "name": cal.get("name") or "Family",
            "colors": bool(cal.get("colors", True)),
            "sv_events": cal.get("sv_events", 3),
            "palette": front_info.CAL_COLORS,
            "max_sources": front_info.MAX_SOURCES,
            "lat": cal.get("lat"),
            "lon": cal.get("lon"),
            "days": cal.get("days", 14),
            "fore_days": cal.get("fore_days", 4),
            # Wetterquelle: wx_lox = Anlage hat den Loxone-Wetterdienst (dann ist er
            # die Quelle), weather_om = Option Open-Meteo (nur ohne Wetterdienst
            # wirksam und angeboten), wx_active = gerade aktive Quelle ("" = keine),
            # wx_fields = welche Werte sie gerade liefert, sun = Sonnenzeiten heute.
            "wx_lox": bool(app.weather_cfg),
            "weather_om": cal.get("weather_om") is True,
            "wx_active": app._wx_source,
            "wx_fields": _wx_fields((app._front or {}).get("weather")),
            "sun": seiten.modus._sun_block(app),
            # Screensaver-Kamera ("Fenster zur Aussenwelt"): nur relevant/anzeigbar,
            # wenn kein iCal genutzt wird - die UI blendet das Feld sonst aus.
            "screensaverIntercom": cal.get("screensaverIntercom") or "",
            "status": app._front_meta,
            # Auto-Standort vom Miniserver (Fallback, wenn keine Koordinaten gesetzt)
            "ms_lat": app.ms_lat, "ms_lon": app.ms_lon, "ms_location": app.ms_location,
        },
        "night": {"control": (app.night_cfg or {}).get("control") or "",
                  "source": _night_source(app.night_cfg),
                  "from": _hhmm_clean((app.night_cfg or {}).get("from"), NIGHT_FROM) or NIGHT_FROM,
                  "to": _hhmm_clean((app.night_cfg or {}).get("to"), NIGHT_TO) or NIGHT_TO,
                  "options": seiten.modus.night_control_options(app)},
        "connected": app.client is not None,
        "nControls": len(app.controls),
        "cmdWatch": app.cmd_watch,
    })


async def api_msstatus(request: web.Request) -> web.Response:
    """Verbindung zum Miniserver fuer die Startseite: up = Stream laeuft,
    since = Beginn des aktuellen Zustands (ms), lastRx = Sekunden seit der
    letzten Nachricht des Miniservers (None ohne Stream)."""
    app: App = request.app["app"]
    rx = getattr(app.ws, "_last_rx", 0) if app.ws else 0
    return web.json_response({
        "configured": bool(app.host), "up": app.ms_up, "ok": miniserver.ms_ok(app),
        "since": int((app.ms_up_since if app.ms_up else app.ms_down_since) * 1000),
        "lastRx": round(time.monotonic() - rx, 1) if (app.ms_up and rx) else None,
        # Nur bei Trennung: Grund-Code + Sekunden bis zum naechsten Versuch (None = laeuft gerade)
        "reason": None if app.ms_up else (app.ms_reason or None),
        "retryIn": (max(0, int(app.ms_next_retry - time.time()))
                    if (not app.ms_up and app.ms_next_retry) else None),
        "sys": await miniserver.ms_sysinfo(app),
    }, headers=_NOCACHE)


async def api_settings_ms(request: web.Request) -> web.Response:
    app: App = request.app["app"]
    try:
        data = await request.json()
    except (ValueError, aiohttp.ContentTypeError):
        return web.json_response({"ok": False, "error": "kein gültiges JSON"}, status=400)
    host = str(data.get("host", "")).strip()
    if not host:
        return web.json_response({"ok": False, "error": "Adresse fehlt."}, status=400)
    cfg = _load_cfg()
    ms = dict(cfg.get("miniserver", {}))
    user = str(data.get("user", "")).strip()
    # Gespeichertes Passwort nur fuer DENSELBEN Host/Benutzer weiterverwenden.
    # Sonst koennte jeder im Netz den Host auf einen eigenen Rechner umstellen
    # und der Server meldete sich dort mit dem hinterlegten Passwort an.
    if (host, user) != (ms.get("host"), ms.get("user")):
        ms.pop("pass", None)
    ms["host"] = host
    ms["user"] = user
    alt_port = ms.get("port")
    try:
        ms["port"] = int(data.get("port") or 443)
    except (TypeError, ValueError):
        ms["port"] = 443
    # Schema: explizit true/false gewinnt immer; "auto" = selbst erkennen. Ohne Angabe
    # (aeltere Oberflaechen): gespeicherte Wahl nur bei gleichem Port behalten, sonst auto.
    want = data.get("https")
    if isinstance(want, bool):
        ms["https"] = want
        ms.pop("https_auto", None)
    elif want == "auto" or ms["port"] != alt_port or miniserver._ms_proto_auto(ms):
        ms["https_auto"] = True
        ms.pop("https", None)
    found = None
    if ms.get("https_auto"):
        found = await miniserver._ms_detect_https(host, ms["port"])
        if found is not None:
            ms["https"] = found            # Ergebnis merken, Auswahl bleibt "Automatisch"
    proto = {"mode": _ms_proto_mode(ms), "https": miniserver._ms_https(ms["port"], ms.get("https")),
             "port": ms["port"], "detected": found is not None}
    ms["verify_tls"] = bool(data.get("verify_tls"))
    if data.get("pass"):                       # leer = altes Passwort behalten
        ms["pass"] = str(data["pass"])
    if not ms.get("pass"):
        return web.json_response({"ok": False, "error": "Passwort fehlt. Gib es bei geänderter Adresse oder geändertem Benutzer neu ein."},
                                 status=400)
    force = bool(data.get("force"))            # "trotzdem speichern"
    # Erst pruefen, dann speichern: falsches Kennwort/unerreichbarer Miniserver
    # darf die funktionierende Konfiguration nicht ueberschreiben.
    problem = await _ms_pruefen(ms)
    if problem and not force:
        return web.json_response({"ok": False, "saved": False, "kind": problem[0], "error": problem[1],
                                  "canForce": True, "proto": proto})
    cfg["miniserver"] = ms
    try:
        _write_cfg(cfg)
    except OSError as err:
        return web.json_response({"ok": False, "error": str(err)}, status=500)
    try:
        n = await miniserver.reconnect(app)
        log.info("Miniserver-Settings gespeichert, verbunden (%d Controls)", n)
        return web.json_response({"ok": True, "connected": True, "nControls": n, "proto": proto})
    except Exception as err:
        if problem and force:
            log.warning("Miniserver-Zugang trotz Fehler gespeichert: %s", problem[1])
            return web.json_response({"ok": True, "connected": False, "saved": True, "warning": problem[1],
                                      "nControls": 0, "proto": proto})
        return web.json_response({"ok": False, "saved": True, "error": f"Verbindung fehlgeschlagen: {err}",
                                  "proto": proto})


async def _ms_pruefen(ms: dict) -> tuple[str, str] | None:
    """Miniserver-Zugang probeweise anmelden (eigener Client, App-Zustand unberuehrt).
    None = ok, sonst (Art, Meldung): auth | cert | unreachable | other."""
    c = miniserver._make_client(ms["host"], ms["user"], ms["pass"], ms.get("port", 443), ms.get("verify_tls", False),
                     ms.get("https"))
    try:
        async with asyncio.timeout(20):
            await c.__aenter__()
            k2 = await c.getkey2()
            jwt = await miniserver._getjwt(c, probe=True)
            await miniserver._ms_token_frei(c, jwt, ms["user"], getattr(k2, "hashAlg", "SHA1"))
    except LoxoneAuthError:
        return ("auth", "Anmeldung abgelehnt: Benutzer oder Kennwort falsch.")
    except (_ssl.SSLCertVerificationError, aiohttp.ClientConnectorCertificateError):
        return ("cert", "Zertifikat des Miniservers nicht vertrauenswürdig (Zertifikat prüfen abschalten oder CA hinterlegen).")
    except (asyncio.TimeoutError, TimeoutError):
        return ("unreachable", "Miniserver antwortet nicht (Zeitüberschreitung). Adresse und Port prüfen.")
    except (aiohttp.ClientConnectionError, OSError) as err:
        if "CERTIFICATE_VERIFY_FAILED" in str(err):
            return ("cert", "Zertifikat des Miniservers nicht vertrauenswürdig (Zertifikat prüfen abschalten oder CA hinterlegen).")
        log.info("Miniserver-Pruefung: %s", err)
        return ("unreachable", "Miniserver nicht erreichbar. Adresse und Port prüfen.")
    except Exception as err:
        return ("other", f"Verbindung fehlgeschlagen: {err}")
    finally:
        try:
            await c.close()
        except Exception:
            pass
    return None


async def api_settings_cmdwatch(request: web.Request) -> web.Response:
    """Befehls-Monitoring (Zustellkontrolle) an/aus; wirkt sofort auf allen verbundenen Panels."""
    app: App = request.app["app"]
    try:
        data = await request.json()
    except (ValueError, aiohttp.ContentTypeError):
        return web.json_response({"ok": False, "error": "kein gültiges JSON"}, status=400)
    on = bool(data.get("on"))
    cfg = _load_cfg()
    cfg["cmdwatch"] = {"on": on}      # ausgeblendet, immer an: app.cmd_watch bleibt True (siehe _cmd_watch_config)
    try:
        _write_cfg(cfg)
    except OSError as err:
        return web.json_response({"ok": False, "error": str(err)}, status=500)
    app.cmd_watch = _cmd_watch_config()
    for ws in list(app.conn_route):
        await verteilung._send_or_drop(app, ws, {"t": "cmdwatch", "on": app.cmd_watch})
    log.info("Befehls-Monitoring %s", "an" if on else "aus")
    return web.json_response({"ok": True})


def _diag_info(app: "App") -> dict:
    files = _diag_files()
    return {"ok": True, "on": app.diag, "size": sum(f.stat().st_size for f in files),
            "max": DIAG_MAX * (DIAG_KEEP + 1)}


async def api_settings_diag(request: web.Request) -> web.Response:
    """Diagnose-Log: GET Zustand + Groesse, POST {on} an/aus (wirkt sofort, auch an den Panels)."""
    app: App = request.app["app"]
    if request.method == "POST":
        try:
            data = await request.json()
        except (ValueError, aiohttp.ContentTypeError):
            return web.json_response({"ok": False, "error": "kein gültiges JSON"}, status=400)
        on = bool(data.get("on"))
        cfg = _load_cfg()
        cfg["diag"] = {"on": on}
        try:
            _write_cfg(cfg)
        except OSError as err:
            return web.json_response({"ok": False, "error": str(err)}, status=500)
        app.diag = on
        app._diag_next = 0.0
        _diag_apply(on)
        await verteilung._send_all(app, app.conn_route, {"t": "diag", "on": on})
    return web.json_response(_diag_info(app))


async def api_settings_diag_download(request: web.Request) -> web.StreamResponse:
    """Alle Log-Dateien (aelteste zuerst) als eine Textdatei."""
    files = _diag_files()
    head = (f"tilebert Diagnose-Log · Version {APP_VERSION} · erstellt "
            f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n").encode()
    body = head + b"".join(f.read_bytes() for f in files) if files else head + "(leer)\n".encode()
    name = f"loxpanel-diagnose-{datetime.now().strftime('%Y%m%d-%H%M')}.log"
    return web.Response(body=body, content_type="text/plain", charset="utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{name}"', **_NOCACHE})


async def api_settings_diag_clear(request: web.Request) -> web.Response:
    """Log-Dateien loeschen; laeuft das Log, beginnt es leer weiter."""
    app: App = request.app["app"]
    was = app.diag
    _diag_apply(False)
    for f in _diag_files():
        try:
            f.unlink()
        except OSError as err:
            log.warning("Diagnose-Log nicht geloescht (%s): %s", f.name, err)
    if was:
        _diag_apply(True)
    return web.json_response(_diag_info(app))


async def api_settings_night(request: web.Request) -> web.Response:
    """Nachtquelle: source = loxone (Betriebsmodus/Baustein in `control`), sun
    (Sonnenzeiten) oder clock (feste Uhrzeit `from`..`to`, HH:MM)."""
    app: App = request.app["app"]
    try:
        data = await request.json()
    except (ValueError, aiohttp.ContentTypeError):
        return web.json_response({"ok": False, "error": "kein gültiges JSON"}, status=400)
    if not isinstance(data, dict):
        return web.json_response({"ok": False, "error": "kein gültiges JSON"}, status=400)
    src = str(data.get("source") or "").strip()
    if src and src not in ("loxone", "sun", "clock"):
        return web.json_response({"ok": False, "error": "Unbekannte Nachtquelle"}, status=400)
    u = str(data.get("control") or "").strip()
    cfg = _load_cfg()
    night = dict(cfg.get("night", {}) if isinstance(cfg.get("night"), dict) else {})
    # Auswahl bleibt bei sun/clock gespeichert (Rueckwechsel), wirkt nur bei source loxone.
    # Ist sie dort nicht (mehr) in der Struktur, bleibt der bisherige Wert stehen statt Fehler.
    fehlt = ("Betriebsmodus nicht gefunden" if u[7:] not in app.op_modes else "") if u.startswith("opmode:") \
        else ("Baustein nicht gefunden" if u and u not in app.controls else "")
    if fehlt:
        if src in ("sun", "clock"):
            u = str(night.get("control") or "").strip()
        else:
            return web.json_response({"ok": False, "error": fehlt}, status=400)
    frm = _hhmm_clean(data.get("from"), NIGHT_FROM)
    to = _hhmm_clean(data.get("to"), NIGHT_TO)
    if frm is None or to is None:
        return web.json_response({"ok": False, "error": "Uhrzeit bitte als HH:MM angeben"}, status=400)
    night["control"] = u
    if src:
        night["source"] = src
    night["from"], night["to"] = frm, to
    cfg["night"] = night
    try:
        _write_cfg(cfg)
    except OSError as err:
        return web.json_response({"ok": False, "error": str(err)}, status=500)
    app.night_cfg = _night_config()
    log.info("Nachtquelle gespeichert: %s (%s, %s-%s)", _night_source(app.night_cfg), u or "-", frm, to)
    return web.json_response({"ok": True})


async def api_settings_audiometa(request: web.Request) -> web.Response:
    """Audioserver-Live-Daten (Gen-2-Event-Kanal) je Audioserver an/aus (`off` =
    abgeschaltete Hostnamen) und eigene Adressen (`addr` = {serverUUID: Adresse},
    leer = Adresse aus der Loxone-Struktur)."""
    app: App = request.app["app"]
    try:
        data = await request.json()
    except (ValueError, aiohttp.ContentTypeError):
        return web.json_response({"ok": False, "error": "kein gültiges JSON"}, status=400)
    if not isinstance(data, dict):
        return web.json_response({"ok": False, "error": "kein gültiges JSON"}, status=400)
    addr_in = data.get("addr")
    if addr_in is not None and not isinstance(addr_in, dict):
        return web.json_response({"ok": False, "error": "Feld 'addr' ungültig"}, status=400)
    neu = {}
    for u, v in (addr_in or {}).items():
        norm = dienste.audio._addr_norm(v)
        if norm is None or not isinstance(v, (str, type(None))):
            return web.json_response({"ok": False, "error": f"Ungültige Adresse: {str(v)[:60]}"}, status=400)
        if norm and u not in app.mediaserver_lox:      # nur bekannte Audioserver
            continue
        neu[str(u)[:64]] = norm
    cfg = _load_cfg()
    am = dict(cfg.get("audiometa", {}) if isinstance(cfg.get("audiometa"), dict) else {})
    am.pop("enabled", None)          # globaler Schalter entfaellt (Migration: off-Liste)
    if isinstance(data.get("off"), list):        # je Audioserver abschalten (Hostnamen)
        am["off"] = sorted({str(h).strip()[:120] for h in data["off"] if str(h).strip()})
    if neu:
        # Adresswechsel: der An/Aus-Zustand haengt am Host (off-Liste) und zieht
        # mit, damit der Server nicht unbeabsichtigt an- oder ausgeht.
        hn = dienste.audio._hostname
        addr = dict(am.get("addr") if isinstance(am.get("addr"), dict) else {})
        vorher = {u: hn(str(addr.get(u) or "").strip() or lox) for u, lox in app.mediaserver_lox.items()}
        for u, a in neu.items():
            if a:
                addr[u] = a
            else:
                addr.pop(u, None)
        nachher = {u: hn(str(addr.get(u) or "").strip() or lox) for u, lox in app.mediaserver_lox.items()}
        off = set(am.get("off") or [])
        for u in neu:
            alt, nh = vorher.get(u), nachher.get(u)
            if alt is None or alt == nh:
                continue
            if alt in off:
                off.add(nh)
            else:
                off.discard(nh)
            if alt not in nachher.values():
                off.discard(alt)
        am["off"] = sorted(off)
        if addr:
            am["addr"] = addr
        else:
            am.pop("addr", None)
    cfg["audiometa"] = am
    try:
        _write_cfg(cfg)
    except OSError as err:
        return web.json_response({"ok": False, "error": str(err)}, status=500)
    app.audiometa_cfg = _audiometa_config()
    dienste.audio._audio_addr_apply(app)   # sofort wirksam, ohne Struktur neu zu laden
    # Abgeschaltete bzw. nicht mehr genutzte Hosts sofort schliessen; neue startet
    # der audio_events_task beim naechsten Durchlauf. Eingeschaltete laufen weiter
    # (sonst verwaiste Clients + Duplikate durch den audio_events_task).
    hosts = {dienste.audio._hostname(hp) for hp in app.mediaservers.values()}
    for host, cl in list(app.audio_clients.items()):
        if host in set(am.get("off") or []) or host not in hosts:
            app.audio_clients.pop(host, None)
            await cl.close()
    app._dirty = True
    log.info("Audioserver-Live-Daten aus bei: %s; eigene Adressen: %s", ", ".join(am.get("off") or []) or "keinem",
             ", ".join(f"{u[:8]}={a}" for u, a in (am.get("addr") or {}).items()) or "keine")
    return web.json_response({"ok": True})


async def api_settings_intercom(request: web.Request) -> web.Response:
    app: App = request.app["app"]
    try:
        data = await request.json()
    except (ValueError, aiohttp.ContentTypeError):
        return web.json_response({"ok": False, "error": "kein gültiges JSON"}, status=400)
    items = data.get("intercoms") or {}
    if not isinstance(items, dict):
        return web.json_response({"ok": False, "error": "Feld 'intercoms' ungültig"}, status=400)
    cfg = _load_cfg()
    ic = dict(cfg.get("intercom", {}))
    for uuid, e in items.items():
        if not isinstance(e, dict):
            continue
        cur = ic.get(uuid)
        cur = dict(cur) if isinstance(cur, dict) else ({"url": cur} if isinstance(cur, str) else {})
        url, user = _unmask_url(str(e.get("url", "")).strip(), cur.get("url", "")), str(e.get("user", "")).strip()
        if URL_MASK in url:
            return web.json_response({"ok": False, "error": "Adresse geändert – bitte Passwort neu eingeben"}, status=400)
        # Passwort nur fuer dieselbe URL/denselben Benutzer behalten - sonst
        # ginge das gespeicherte Kamera-Passwort an eine neu eingetragene Adresse.
        if (url, user) != (cur.get("url"), cur.get("user", "")):
            cur.pop("pass", None)
        cur["url"], cur["user"] = url, user
        if e.get("pass"):
            cur["pass"] = str(e["pass"])
        cur["sound"] = bool(e.get("sound"))   # Ton bei Klingeln (generischer Wecker-Ton)
        if "ringTargets" in e:                    # Klingelt an: "walls" (Standard, fehlt) | [Geraetenamen]
            rt = e.get("ringTargets")
            if isinstance(rt, list):
                known = set(app.devices) | {x.get("name") for x in app.devinfo.values() if isinstance(x, dict)}
                cur["ringTargets"] = sorted({str(n).strip()[:60] for n in rt if str(n).strip() in known})
            else:
                cur.pop("ringTargets", None)
        if "crop" in e:
            cr = _clean_crop(e.get("crop"))
            if cr:
                cur["crop"] = cr                  # Bildausschnitt (Fokus/Zoom)
            else:
                cur.pop("crop", None)
        try:
            rc = int(e.get("reconnect") or 0)
        except (TypeError, ValueError):
            rc = 0
        cur["reconnect"] = rc if rc in CAM_RECONNECT_HOURS else 0   # Stream-Neuaufbau alle N h
        if cur.get("url") or isinstance(cur.get("ringTargets"), list):
            ic[uuid] = cur
        else:
            ic.pop(uuid, None)
    # Eigene Kameras: Liste ersetzt die bisherigen cam_-Eintraege komplett
    cams = data.get("cameras")
    if isinstance(cams, list):
        keep = set()
        for e in cams[:16]:
            if not isinstance(e, dict):
                continue
            cid = str(e.get("id") or "")
            if not re.match(r"^cam_[a-z0-9]{4,16}$", cid):
                cid = "cam_" + os.urandom(4).hex()
            cur = ic.get(cid) if isinstance(ic.get(cid), dict) else {}
            url, user = _unmask_url(str(e.get("url", "")).strip(), cur.get("url", "")), str(e.get("user", "")).strip()
            if URL_MASK in url:
                return web.json_response({"ok": False, "error": "Adresse geändert – bitte Passwort neu eingeben"}, status=400)
            if not url:
                continue
            ent = {"name": str(e.get("name") or "Kamera").strip()[:40], "url": url, "user": user}
            cr = _clean_crop(e.get("crop")) if "crop" in e else _clean_crop(cur.get("crop"))
            if cr:
                ent["crop"] = cr                    # Bildausschnitt wie bei den Tuerstationen
            if e.get("pass"):
                ent["pass"] = str(e["pass"])
            elif cur.get("pass") and (url, user) == (cur.get("url"), cur.get("user", "")):
                ent["pass"] = cur["pass"]           # Passwort nur bei gleicher URL/gleichem Benutzer behalten
            ic[cid] = ent
            keep.add(cid)
        for k in [k for k in ic if k.startswith("cam_") and k not in keep]:
            ic.pop(k, None)
    cfg["intercom"] = ic
    try:
        _write_cfg(cfg)
    except OSError as err:
        return web.json_response({"ok": False, "error": str(err)}, status=500)
    app.intercom_cfg = _intercom_config()
    log.info("Intercom-Settings gespeichert (%d Einträge)", len(ic))
    _cm = {"t": "camcrop", "map": seiten.tabs.cam_crops(app)}
    for _ws in list(app.conn_route):
        app._spawn(verteilung._send_or_drop(app, _ws, _cm))     # Ausschnitt sofort an alle Panels
    return web.json_response({"ok": True})


async def api_settings_intercom_sound(request: web.Request) -> web.Response:
    """Eigenen Klingelton (Audiodatei) fuer eine Intercom hochladen. Ersetzt
    den generischen Wecker-Ton, solange 'Ton bei Klingeln' fuer sie aktiv ist
    (siehe api_settings_intercom). multipart/form-data: Feld 'id' (UUID) +
    Feld 'file' (Audiodatei, max. 5 MB, mp3/ogg/wav/m4a/aac)."""
    app: App = request.app["app"]
    try:
        reader = await request.multipart()
    except Exception:
        return web.json_response({"ok": False, "error": "kein multipart/form-data"}, status=400)
    uuid, field = "", None
    async for part in reader:
        if part.name == "id":
            uuid = (await part.text()).strip()
        elif part.name == "file":
            field = part
            break   # Datei kommt als letztes Feld im Client - danach nicht weiterlesen
    if not uuid or uuid not in app.controls or app.controls[uuid].get("type") != "Intercom":
        return web.json_response({"ok": False, "error": "unbekannte Intercom"}, status=400)
    if field is None:
        return web.json_response({"ok": False, "error": "Keine Datei erhalten."}, status=400)
    ctype = (field.headers.get("Content-Type") or "").split(";")[0].strip().lower()
    ext = _SOUND_EXT_BY_MIME.get(ctype)
    if not ext:
        # Manche Browser schicken bei mp3/wav z.B. "application/octet-stream" -
        # dann anhand der Dateiendung des Original-Namens entscheiden.
        fname = (field.filename or "").lower()
        ext = next((e for e in _SOUND_MIME_BY_EXT if fname.endswith("." + e)), None)
    if not ext:
        return web.json_response(
            {"ok": False, "error": "Dateiformat nicht unterstützt. Erlaubt: MP3, OGG, WAV, M4A, AAC."}, status=400)
    tmp = SOUNDS_DIR / f".{uuid}.tmp"
    try:
        SOUNDS_DIR.mkdir(parents=True, exist_ok=True)
        dest = SOUNDS_DIR / f"{uuid}.{ext}"
        size = 0
        with open(tmp, "wb") as f:
            while True:
                chunk = await field.read_chunk(65536)
                if not chunk:
                    break
                size += len(chunk)
                if size > _SOUND_MAX_BYTES:
                    return web.json_response(
                        {"ok": False, "error": "Datei zu groß. Höchstens 5 MB."}, status=400)
                f.write(chunk)
        for old in SOUNDS_DIR.glob(f"{uuid}.*"):   # vorherigen Upload erst jetzt ersetzen: bei Abbruch bleibt er
            old.unlink(missing_ok=True)
        tmp.replace(dest)
    except OSError as err:
        return web.json_response({"ok": False, "error": str(err)}, status=500)
    finally:
        tmp.unlink(missing_ok=True)
    log.info("Eigener Klingelton gespeichert: %s (.%s, %d Bytes)", uuid, ext, size)
    return web.json_response({"ok": True})


async def api_settings_intercom_sound_delete(request: web.Request) -> web.Response:
    """Eigenen Klingelton wieder entfernen -> faellt auf den generischen
    Wecker-Ton zurueck (sofern 'Ton bei Klingeln' weiter aktiv ist)."""
    try:
        data = await request.json()
    except (ValueError, aiohttp.ContentTypeError):
        return web.json_response({"ok": False, "error": "kein gültiges JSON"}, status=400)
    uuid = str(data.get("id", "")).strip()
    p = _sound_file_for(uuid)
    if p:
        try:
            p.unlink()
        except OSError as err:
            return web.json_response({"ok": False, "error": str(err)}, status=500)
        log.info("Eigener Klingelton entfernt: %s", uuid)
    return web.json_response({"ok": True})


async def api_sound(request: web.Request) -> web.Response:
    """Liefert den hochgeladenen Klingelton einer Intercom aus (Panel-Client,
    <audio src="/api/sound?id=...">). 404, wenn keiner hinterlegt ist."""
    p = _sound_file_for(request.query.get("id", ""))
    if not p:
        return web.Response(status=404)
    try:
        body = p.read_bytes()
    except OSError:
        return web.Response(status=404)
    ctype = _SOUND_MIME_BY_EXT.get(p.suffix.lstrip("."), "application/octet-stream")
    return web.Response(body=body, content_type=ctype, headers={"Cache-Control": "no-cache"})


def _wx_fields(w) -> dict:
    """Welche Werte der aktuelle Wetterblock fuehrt (fuer die Config-Karte)."""
    if not isinstance(w, dict):
        return {}
    fc = [f for f in (w.get("forecast") or []) if isinstance(f, dict)]
    det = [f.get("det") or {} for f in fc]
    hrs = [h for d in det for h in (d.get("hours") or []) if isinstance(h, dict)]
    hrs += [h for h in (w.get("hourly") or []) if isinstance(h, dict)]
    has = lambda v: v not in (None, "")
    return {
        "temp": has(w.get("temp")),
        "feels": has(w.get("feels")),
        "humidity": has(w.get("humidity")),
        "wind": has(w.get("wind")),
        "pressure": has(w.get("pressure")),
        "rain": has(w.get("precip_sum")) or any(has(d.get("rain")) for d in det),
        "cond": has(w.get("cond")),
        "hilo": has(w.get("hi")) and has(w.get("lo")),
        "hourly": bool(w.get("hourly")),
        "days": len(fc) > 1,
        "radiation": any(has(d.get("radiation")) for d in det) or any(has(h.get("rad")) for h in hrs),
        "pop": any(has(f.get("pop")) for f in fc) or any(has(h.get("pop")) for h in hrs),
        "uv": has(w.get("uv")) or any(has(d.get("uv")) for d in det),
    }


def _coord(v, lim):
    """Koordinate aus der Config: leer = nicht gesetzt; deutsches Komma erlauben;
    ausserhalb des Bereichs = ungueltig (None)."""
    if v in (None, ""):
        return None
    try:
        f = float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return None
    return f if -lim <= f <= lim else None


async def api_settings_weather(request: web.Request) -> web.Response:
    """Wetter (System -> Loxone): {om: bool, lat, lon}. om = Option Open-Meteo
    (wirkt nur ohne Loxone-Wetterdienst), lat/lon = eingetragener Standort
    (leer = Standort des Miniservers; gilt fuer Sonnenzeiten und Open-Meteo).
    Nur mitgeschickte Felder werden geschrieben; ein aelteres `ms` wird ignoriert."""
    app: App = request.app["app"]
    try:
        data = await request.json()
    except (ValueError, aiohttp.ContentTypeError):
        return web.json_response({"ok": False, "error": "kein gültiges JSON"}, status=400)

    cfg = _load_cfg()
    cal = dict(cfg.get("calendar") or {}) if isinstance(cfg.get("calendar"), dict) else {}
    if "om" in data:
        cal["weather_om"] = bool(data.get("om"))
        cal["wx_migrated"] = True       # bewusste Wahl: keine Umstellung mehr
    if "lat" in data or "lon" in data:
        lat, lon = _coord(data.get("lat"), 90.0), _coord(data.get("lon"), 180.0)
        cal["lat"] = lat if (lat is not None and lon is not None) else None
        cal["lon"] = lon if (lat is not None and lon is not None) else None
    cfg["calendar"] = cal
    try:
        _write_cfg(cfg)
    except OSError as err:
        return web.json_response({"ok": False, "error": str(err)}, status=500)
    app.calendar_cfg = _calendar_config()
    app._front_cal_due = 0.0   # voll neu laden: Quelle an/aus wirkt sofort
    app._front_refresh.set()
    log.info("Wetter gespeichert: Open-Meteo %s, Standort %s",
             "an" if cal.get("weather_om") is True else "aus",
             "eingetragen" if cal.get("lat") is not None else "Miniserver")
    return web.json_response({"ok": True})


async def api_settings_calendar(request: web.Request) -> web.Response:
    """Kalender (iCal-Abos) + Wetter (Open-Meteo-Koordinaten) fuer die Front."""
    app: App = request.app["app"]
    try:
        data = await request.json()
    except (ValueError, aiohttp.ContentTypeError):
        return web.json_response({"ok": False, "error": "kein gültiges JSON"}, status=400)

    def _int(v, default, lo, hi):
        try:
            return max(lo, min(hi, int(v)))
        except (TypeError, ValueError):
            return default

    cfg = _load_cfg()
    cal = dict(cfg.get("calendar", {}) if isinstance(cfg.get("calendar"), dict) else {})

    # Kalenderquellen NUR anfassen, wenn die Oberflaeche sie mitgeschickt hat.
    # Eine aeltere /config-Seite, die noch im Browser offen steht, kennt das
    # Feld nicht - ohne diese Pruefung loescht ihr "Speichern" saemtliche Abos.
    # Dasselbe gilt fuer die anderen neuen Felder weiter unten.
    roh = data.get("sources")
    if isinstance(roh, list):
        quellen, gesehen = [], set()
        for q in roh:
            if not isinstance(q, dict):
                continue
            url = front_info.normalize_ical_url(q.get("url"))
            # Doppelte URLs hier schon wegwerfen: calendar_sources() tut es
            # ohnehin, sonst stuenden sie in der Datei und die Oberflaeche
            # zeigte beim naechsten Laden weniger an, als gespeichert wurde.
            if not url or url in gesehen or len(quellen) >= front_info.MAX_SOURCES:
                continue
            gesehen.add(url)
            quellen.append({"name": str(q.get("name", "")).strip()[:40],
                            "url": url,
                            # Leer = spaeter die Vorschlagsfarbe der Position
                            "color": front_info.clean_color(q.get("color"), "")})
        cal["sources"] = quellen
        # Die alte Einzel-URL darf stehen bleiben, solange sie in der Liste
        # steht: calendar_sources() liest sie nur, wenn `sources` nichts
        # hergibt, ein Doppel-Kalender entsteht also nicht - und ein Downgrade
        # auf eine aeltere Version findet seinen Kalender noch vor. Erst wenn
        # der Benutzer sie aus der Liste genommen hat, verschwindet sie auch
        # hier, sonst kaeme sie beim Loeschen des letzten Abos zurueck.
        if front_info.normalize_ical_url(cal.get("ical_url")) not in gesehen:
            cal["ical_url"] = ""
    cal["holiday_url"] = str(data.get("holiday_url", "")).strip()
    cal["name"] = str(data.get("name", "")).strip() or "Family"
    if "colors" in data:
        cal["colors"] = bool(data.get("colors"))
    if "lat" in data or "lon" in data:       # Wetter steht jetzt unter System -> Miniserver
        lat, lon = _coord(data.get("lat"), 90.0), _coord(data.get("lon"), 180.0)
        # Nur ein vollstaendiges Koordinatenpaar speichern (halb gesetzt = kein Wetter).
        cal["lat"] = lat if (lat is not None and lon is not None) else None
        cal["lon"] = lon if (lat is not None and lon is not None) else None
    cal["days"] = _int(data.get("days"), 14, 1, 60)
    if "sv_events" in data:
        cal["sv_events"] = _int(data.get("sv_events"), 3, 1, 10)
    # Screensaver-Kamera ("Fenster zur Aussenwelt"): nur eine tatsaechliche
    # Intercom-UUID der Anlage akzeptieren, sonst leer (aus).
    sc = str(data.get("screensaverIntercom", "")).strip()
    cal["screensaverIntercom"] = sc if sc and app.controls.get(sc, {}).get("type") == "Intercom" else ""
    cfg["calendar"] = cal
    try:
        _write_cfg(cfg)
    except OSError as err:
        return web.json_response({"ok": False, "error": str(err)}, status=500)
    app.calendar_cfg = _calendar_config()
    app._front_cal_due = 0.0   # Kalender sofort neu holen, nicht erst im naechsten Takt
    app._front_refresh.set()   # sofort neu laden und an die Panels schicken
    # screensaverIntercom ist Teil des einmaligen "theme"-Handshakes (nicht des
    # periodischen Front-Pushes) - offene Panels bekommen eine Aenderung sonst
    # erst nach der naechsten eigenen Neuverbindung mit. Reload wie bei den
    # anderen Einstellungsseiten (Panels/Darstellung).
    n = await verteilung._push(app, {"t": "reload"})
    log.info("Kalender/Wetter gespeichert (%d iCal-Abo(s), Wetter %s, Screensaver-Kamera %s; %d Panels neu geladen)",
             len(front_info.calendar_sources(cal)),
             "gesetzt" if cal.get("lat") is not None else "leer",
             "gesetzt" if cal["screensaverIntercom"] else "aus", n)
    return web.json_response({"ok": True, "reloaded": n})


async def api_msio(request: web.Request) -> web.Response:
    """Nur lesend: Zustand eines Ein-/Ausgangs des Miniservers ueber seinen Namen
    (`?name=` -> jdev/sps/io/<name>/state) bzw. die Liste der Ein-/Ausgaenge
    (`?list=in|out` -> jdev/sps/enumin|enumout). Fuer Bewegungs-/Praesenz-
    melder ohne Visualisierungs-Haken. Schaltet nichts - es gibt keinen Pfad
    fuer Werte, nur /state und die beiden Listen."""
    app: App = request.app["app"]
    lst = request.query.get("list", "")
    name = (request.query.get("name") or "").strip()
    if lst in ("in", "out"):
        path = "sps/enumin" if lst == "in" else "sps/enumout"
    elif name and len(name) <= 120 and "/" not in name:
        path = f"sps/io/{quote(name, safe='')}/state"
    else:
        return web.json_response({"ok": False, "error": "name= oder list=in|out"}, status=400)
    try:
        code, val = await miniserver._ms_jdev(app, path, 8)
    except Exception as err:
        return web.json_response({"ok": False, "error": str(err)})
    return web.json_response({"ok": code == "200", "code": code, "path": path, "value": val})
