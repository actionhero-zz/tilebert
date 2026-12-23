#!/usr/bin/env python3
"""tilebert Server — Navigations-Shell und API fuer Panels und Konfiguration.

Baut die Loxone-App-Navigation nach, aber aufgeraeumt fuers 480x480-Panel:
kompakter Kopf (Titel + Uhr), 2x2-Kacheln, unten 4 Tabs
(Favoriten / Zentral / Raeume / Kategorien). Licht ist voll ausgebaut:
Kategorie/Raum/Zentral -> Raum-Lichtcontroller -> Stimmungen.

Client<->Server (WebSocket, JSON):
  Client: {t:'nav', route:{...}}     Server: {t:'view', ...}
  Client: {t:'cmd', uuid, cmd}

Start:  python webvisu.py   ->  http://localhost:8099
"""
from __future__ import annotations

import argparse
import asyncio
import contextlib
import html
import logging
import os
import sys
from pathlib import Path

import aiohttp
from aiohttp import web

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gemeinsam import (  # noqa: E402
    _log_once_warn,
    _audio_config,
    _audiometa_config,
    _config,
    _diag_apply,
)
from miniserver import (  # noqa: E402
    _Expected401,
)
from zugang import (  # noqa: E402
    _ADMIN_PAGES,
    _LOGIN_HTML,
    DEV_SELF_PATHS,
    _dev_self,
    _ensure_cgi_token,
    HOST_HTML,
    fremder_host,
    _foreign_origin,
    _is_admin,
    _needs_admin,
)

logging.getLogger("loxone_api.client").addFilter(_Expected401())


# App, Dienste und HTTP-Handler (Registrierung in main())
from app import (  # noqa: E402
    App,
)
from dienste.audio import (  # noqa: E402
    audio_events_task,
)
from dienste.front import (  # noqa: E402
    front_task,
)
from dienste.kamera import (  # noqa: E402
    mjpeg_handler,
)
from miniserver import (  # noqa: E402
    stream_task,
)
from routen.admin import (  # noqa: E402
    api_admin_login,
    api_admin_logout,
    api_admin_password,
    api_settings_hosts,
    api_admin_status,
)
from routen.einstellungen import (  # noqa: E402
    api_msio,
    api_msstatus,
    api_settings,
    api_settings_audiometa,
    api_settings_calendar,
    api_settings_cmdwatch,
    api_settings_diag,
    api_settings_diag_clear,
    api_settings_diag_download,
    api_settings_intercom,
    api_settings_intercom_sound,
    api_settings_intercom_sound_delete,
    api_settings_ms,
    api_settings_night,
    api_settings_weather,
    api_sound,
)
from routen.geraete import (  # noqa: E402
    api_agent_announce,
    api_agent_command,
    api_device_adblog,
    api_device_delete,
    api_device_ip,
    api_device_name,
    api_device_prefs,
    api_device_rename,
    api_device_switch,
    api_device_unlock,
    api_devices_get,
    api_display,
    api_kiosk_brightness,
    api_kiosk_fully,
    api_kiosk_fully_source,
    api_kiosk_fully_upload,
    api_kiosk_restart,
    api_kiosk_touchsound,
    api_panel_launcher,
    api_panel_launcher_version,
    api_save_devices,
)
from routen.konfig import (  # noqa: E402
    api_meta,
    api_panel_bg,
    api_save_panels,
    api_save_theme,
    api_tab_layout,
    api_types,
)
from routen.seiten import (  # noqa: E402
    appicon_handler,
    bg_handler,
    config_index,
    cover_handler,
    favicon_handler,
    font_handler,
    i18n_js,
    icon_handler,
    index,
    install_script,
    loxicons_handler,
    loxlib_handler,
    manifest_handler,
    settings_index,
    update_handler,
    version_handler,
)
from routen.steuerung import (  # noqa: E402
    api_goto,
    api_mode,
    api_notify,
    api_reload,
    api_testring,
    api_testtone,
)
from routen.ws import (  # noqa: E402
    ws_handler,
)
from verteilung import (  # noqa: E402
    broadcaster,
)


async def on_startup(a: web.Application) -> None:
    # HTTP-Server startet SOFORT; die Miniserver-Verbindung baut stream_task im
    # Hintergrund auf (mit Retry) — so ist /settings auch ohne/mit falschen
    # Zugangsdaten erreichbar.
    app: App = a["app"]
    _diag_apply(app.diag)
    a["tasks"] = [asyncio.create_task(stream_task(app)),
                  asyncio.create_task(broadcaster(app)),
                  asyncio.create_task(audio_events_task(app)),
                  asyncio.create_task(front_task(app))]


@web.middleware
async def security_mw(request: web.Request, handler):
    path = request.path
    fremd = fremder_host(request)
    if fremd:
        _log_once_warn(("host", fremd), "Aufruf mit dem Namen %r abgewiesen (Konfiguration -> System -> Passwortschutz -> Eigene Namen)", fremd)
        if path.startswith("/api/") or path == "/ws":
            return web.json_response({"ok": False, "error": "Name nicht freigegeben"}, status=403)
        return web.Response(text=HOST_HTML % html.escape(fremd), content_type="text/html", status=403, headers={"Cache-Control": "no-store"})
    # Schreibende Anfragen und WebSocket nur von der eigenen Seite (Schutz vor CSRF)
    if (request.method not in ("GET", "HEAD", "OPTIONS") or path == "/ws") and _foreign_origin(request):
        return web.json_response({"ok": False, "error": "fremde Herkunft abgelehnt"}, status=403)
    # Schaltende GET-Routen (fuer Loxone-Aufrufe gedacht) nicht von fremden Webseiten
    # ausloesen lassen (<img src=...>): Browser melden das per Sec-Fetch-Site; der
    # Miniserver schickt diesen Kopf nicht und bleibt unberuehrt.
    if (request.headers.get("Sec-Fetch-Site") == "cross-site"
            and path.startswith(("/api/", "/ws", "/cover", "/icon", "/mjpeg"))):
        return web.json_response({"ok": False, "error": "fremde Herkunft abgelehnt"}, status=403)
    if path in DEV_SELF_PATHS and "X-Device-Token" in request.headers:
        ds = _dev_self(request.app["app"], request)      # Geraet greift auf SEINE Einstellungen zu
        if not ds:
            return web.json_response({"ok": False, "error": "Geräte-Kennung ungültig"}, status=401)
        request["devauth"] = ds
    elif _needs_admin(path) and not _is_admin(request):
        if path in _ADMIN_PAGES:
            return web.Response(text=_LOGIN_HTML, content_type="text/html",
                                headers={"Cache-Control": "no-store", "X-Frame-Options": "DENY"})
        return web.json_response({"ok": False, "error": "Anmeldung nötig", "login": True}, status=401)
    resp = await handler(request)
    if path in _ADMIN_PAGES:
        resp.headers["X-Frame-Options"] = "SAMEORIGIN"       # Konfiguration nicht in fremde Rahmen
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    if resp.content_type == "image/svg+xml":   # direkt geoeffnet koennte ein SVG Skripte ausfuehren
        resp.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; sandbox"
    # Grosse JSON-Antworten (/api/devices alle 6 s, /api/meta) gzip-komprimieren, wenn der
    # Client es anbietet (aiohttp verhandelt Accept-Encoding; ohne Angebot unveraendert).
    if (type(resp) is web.Response and resp.content_type == "application/json"
            and isinstance(resp.body, bytes) and len(resp.body) > 4096):
        resp.enable_compression()
        resp.headers.setdefault("Vary", "Accept-Encoding")
    return resp


async def on_shutdown(a: web.Application) -> None:
    """Beim Stoppen (Update/Neustart) offene Dauerverbindungen sofort schliessen:
    Panel-WebSockets und Kamera-Streams. Sonst wartet der Server darauf, bis
    Docker ihn nach 10 s hart beendet. Die Panels verbinden sich danach selbst neu."""
    app: App = a["app"]
    for hub in list(app._cam_hubs.values()):
        hub.stop()
    for ws in list(app.conn_prof.keys()):
        with contextlib.suppress(Exception):
            await ws.close(code=aiohttp.WSCloseCode.GOING_AWAY, message=b"server restart")


async def on_cleanup(a: web.Application) -> None:
    for t in a.get("tasks", []):
        t.cancel()
    sess = a["app"]._drv_session
    if sess is not None and not sess.closed:
        await sess.close()
    await a["app"].close()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=int(os.environ.get("LOXPANEL_PORT", "8099")))
    args = p.parse_args()

    _ensure_cgi_token()
    a = web.Application(middlewares=[security_mw])
    a["app"] = App(_config(), _audio_config(), _audiometa_config())
    a.router.add_get("/", index)
    a.router.add_get("/api/version", version_handler)
    a.router.add_get("/api/update", update_handler)
    a.router.add_get("/config", config_index)
    a.router.add_get("/settings", settings_index)
    a.router.add_get("/i18n.js", i18n_js)
    a.router.add_get("/install-agent.sh", install_script)
    a.router.add_get("/api/meta", api_meta)
    a.router.add_post("/api/panels", api_save_panels)
    a.router.add_post("/api/theme", api_save_theme)
    a.router.add_get("/api/settings", api_settings)
    a.router.add_get("/api/msstatus", api_msstatus)
    a.router.add_get("/api/types", api_types)
    a.router.add_post("/api/settings/miniserver", api_settings_ms)
    a.router.add_post("/api/settings/cmdwatch", api_settings_cmdwatch)
    a.router.add_get("/api/settings/diag", api_settings_diag)
    a.router.add_post("/api/settings/diag", api_settings_diag)
    a.router.add_get("/api/settings/diag/download", api_settings_diag_download)
    a.router.add_post("/api/settings/diag/clear", api_settings_diag_clear)
    a.router.add_post("/api/settings/intercom", api_settings_intercom)
    a.router.add_post("/api/settings/intercom/sound", api_settings_intercom_sound)
    a.router.add_post("/api/settings/intercom/sound/delete", api_settings_intercom_sound_delete)
    a.router.add_get("/api/sound", api_sound)
    a.router.add_post("/api/settings/night", api_settings_night)
    a.router.add_post("/api/settings/audiometa", api_settings_audiometa)
    a.router.add_post("/api/settings/calendar", api_settings_calendar)
    a.router.add_post("/api/settings/weather", api_settings_weather)
    a.router.add_post("/api/agent/announce", api_agent_announce)
    a.router.add_post("/api/agent/command", api_agent_command)
    a.router.add_post("/api/devices", api_save_devices)
    a.router.add_get("/api/devices", api_devices_get)
    a.router.add_post("/api/device/switch", api_device_switch)
    a.router.add_get("/api/device/prefs", api_device_prefs)
    a.router.add_post("/api/device/prefs", api_device_prefs)
    a.router.add_post("/api/device/unlock", api_device_unlock)
    a.router.add_get("/api/device/adblog", api_device_adblog)
    a.router.add_post("/api/device/name", api_device_name)
    a.router.add_post("/api/device/ip", api_device_ip)
    a.router.add_post("/api/device/delete", api_device_delete)
    a.router.add_route("*", "/api/panel/bg", api_panel_bg)
    a.router.add_get("/bg/{pid}", bg_handler)
    a.router.add_post("/api/device/rename", api_device_rename)
    a.router.add_get("/api/msio", api_msio)
    a.router.add_get("/api/display", api_display)
    a.router.add_post("/api/display", api_display)
    a.router.add_post("/api/kiosk/restart", api_kiosk_restart)
    a.router.add_post("/api/kiosk/fully", api_kiosk_fully)
    a.router.add_route("*", "/api/kiosk/fully/source", api_kiosk_fully_source)
    a.router.add_post("/api/kiosk/fully/upload", api_kiosk_fully_upload)
    a.router.add_post("/api/kiosk/brightness", api_kiosk_brightness)
    a.router.add_post("/api/kiosk/touchsound", api_kiosk_touchsound)
    a.router.add_post("/api/tablayout", api_tab_layout)
    a.router.add_get("/api/mode", api_mode)
    a.router.add_post("/api/mode", api_mode)
    a.router.add_get("/api/mode/{mode}", api_mode)
    a.router.add_post("/api/mode/{mode}", api_mode)
    a.router.add_post("/api/testtone", api_testtone)
    a.router.add_post("/api/testring", api_testring)
    a.router.add_get("/api/reload", api_reload)
    a.router.add_post("/api/reload", api_reload)
    a.router.add_get("/api/goto", api_goto)
    a.router.add_post("/api/goto", api_goto)
    a.router.add_get("/api/notify", api_notify)
    a.router.add_post("/api/notify", api_notify)
    a.router.add_post("/api/panel/launcher", api_panel_launcher)
    a.router.add_post("/api/panel/launcher/version", api_panel_launcher_version)
    a.router.add_get("/icon", icon_handler)
    a.router.add_get("/fonts/{name}", font_handler)
    a.router.add_get("/appicon/{size}.png", appicon_handler)
    a.router.add_get("/favicon.ico", favicon_handler)
    a.router.add_get("/manifest.webmanifest", manifest_handler)
    a.router.add_get("/loxlib", loxlib_handler)
    a.router.add_get("/api/loxicons", loxicons_handler)
    a.router.add_get("/cover", cover_handler)
    a.router.add_get("/mjpeg", mjpeg_handler)
    a.router.add_get("/ws", ws_handler)
    a.router.add_get("/api/admin/status", api_admin_status)
    a.router.add_post("/api/admin/login", api_admin_login)
    a.router.add_post("/api/admin/logout", api_admin_logout)
    a.router.add_post("/api/admin/password", api_admin_password)
    a.router.add_post("/api/settings/hosts", api_settings_hosts)
    a.on_startup.append(on_startup)
    a.on_shutdown.append(on_shutdown)
    a.on_cleanup.append(on_cleanup)
    # kurze Gnadenfrist fuer laufende Anfragen, dann beenden (Docker gibt 10 s)
    # Kein Zugriffsprotokoll: jede Anfrage (Symbole, Healthcheck, Geraete-Abfrage
    # alle 6 s) waere eine Logzeile - ueber 90 % des Logs, ohne Nutzen.
    web.run_app(a, host="0.0.0.0", port=args.port, shutdown_timeout=3, access_log=None)


# Bausteinfamilien (bausteine/) bekommen Konstanten und Helfer dieses Moduls


if __name__ == "__main__":
    main()
