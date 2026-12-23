"""HTTP: Seiten und Dateien (Panel, Config, Symbole, Schriften, Manifest, Version). Aus webvisu.py verschoben."""
from __future__ import annotations

import asyncio
import gzip
import hashlib
import ipaddress
import json
import os
import re
import time
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import quote, urlparse

import aiohttp
from aiohttp import web
from gemeinsam import (
    cover_bekannt,
    _BG_TYPES,
    _LOXLIB_NAME,
    _NOCACHE,
    _UPD_CACHE,
    _WEB_CACHE,
    _WEB_HDR,
    APP_VERSION,
    RELEASE_CFG_URL,
    _clean,
    _icon_path_ok,
    _loxlib_names,
    _msicons_names,
    _ver_tuple,
    bg_file,
    log,
)
from konfig import (
    _APPICON_DIR,
    _BINDIR,
    _FONT_DIR,
    CONFIG_HTML,
    HTML,
    I18N_JS,
    INSTALL_SH,
    LOXLIB_DIR,
    SETTINGS_HTML,
    seite_bauen,
    seite_stand,
)

if TYPE_CHECKING:
    from app import App


def _web_load(path: Path, key: tuple) -> tuple:
    raw = seite_bauen(path)
    raw.decode("utf-8")                                   # kaputte Datei -> 404 wie bisher
    return (key, raw, gzip.compress(raw, 6, mtime=0), '"' + hashlib.sha1(raw).hexdigest()[:24] + '"')


def _accepts_gzip(request: web.Request) -> bool:
    """gzip im Accept-Encoding angeboten (q=0 = ausdruecklich abgelehnt)?"""
    for part in request.headers.get("Accept-Encoding", "").lower().split(","):
        tok, _, prm = part.strip().partition(";")
        if tok.strip() == "gzip":
            q = prm.strip()
            return not (q.startswith("q=") and q[2:].strip() in ("0", "0.0", "0.00", "0.000"))
    return False


async def _web_file(request: web.Request, path: Path, ctype: str, store: bool = True) -> web.Response:
    """Eine der Oberflaechen-Dateien ausliefern. Fehlt sie (kaputtes Image,
    falsch gemountetes Volume), gibt es einen 404 mit Dateinamen statt eines
    Stacktrace als 500."""
    try:
        key = seite_stand(path)                           # Seite samt Teilen
        c = _WEB_CACHE.get(path)
        if not c or c[0] != key:
            c = _WEB_CACHE[path] = await asyncio.to_thread(_web_load, path, key)   # Komprimieren nicht im Event-Loop
    except (OSError, UnicodeDecodeError) as err:
        log.error("%s nicht lesbar: %s", path, err)
        return web.Response(status=404, text=f"{path.name} fehlt im tilebert-Image")
    gz = _accepts_gzip(request)
    if not store:
        # Admin-Seiten (/config, /settings) wie bisher no-store: nicht aus dem Back/Forward-
        # Cache mit altem Stand (oder nach dem Abmelden) wieder anzeigen. Nur komprimiert.
        hdr = {**_NOCACHE, "Vary": "Accept-Encoding"}
    else:
        etag = c[3][:-1] + '-gz"' if gz else c[3]           # je Kodierung eigener Validator
        hdr = {**_WEB_HDR, "ETag": etag}
        if etag in [x.strip() for x in request.headers.get("If-None-Match", "").split(",")]:
            return web.Response(status=304, headers=hdr)
    if gz:
        hdr["Content-Encoding"] = "gzip"
    return web.Response(body=c[2] if gz else c[1], content_type=ctype, charset="utf-8", headers=hdr)


async def index(request: web.Request) -> web.Response:
    return await _web_file(request, HTML, "text/html")


async def update_handler(request: web.Request) -> web.Response:
    """{current, latest, newer}: neuere Version im Repo? Ergebnis 5 min gepuffert
    (die Config fragt bei jedem Seitenwechsel - GitHub nicht bei jedem Klick)."""
    now = time.time()
    if now - _UPD_CACHE["ts"] > 300 or (request.query.get("force") and now - _UPD_CACHE["ts"] > 30):
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8)) as sess:
                async with sess.get(RELEASE_CFG_URL, headers={"Cache-Control": "no-cache"}) as r:
                    txt = await r.text() if r.status == 200 else ""
            m = re.search(r"^VERSION=([0-9.]+)", txt, re.M)
            _UPD_CACHE.update(ts=now, latest=m.group(1) if m else _UPD_CACHE["latest"])
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError):
            _UPD_CACHE["ts"] = now - 240           # Fehler: in einer Minute erneut
    latest = _UPD_CACHE["latest"]
    return web.json_response({"current": APP_VERSION, "latest": latest,
                              "newer": bool(latest) and _ver_tuple(latest) > _ver_tuple(APP_VERSION)},
                             headers=_NOCACHE)


async def version_handler(request: web.Request) -> web.Response:
    """Welcher Code-Stand laeuft TATSAECHLICH im Container - unabhaengig davon,
    was die LoxBerry-Pluginverwaltung als installierte Version anzeigt (die
    kennt nur plugin.cfg, nicht den Docker-Build). Einfachster Weg, ein
    haengendes Docker-Build-Cache-Problem von einem echten Code-Bug zu
    unterscheiden: Browser -> /api/version, kein Werkzeug noetig."""
    # Commit und Installationszeit stempelt preroot.sh bei der Installation in
    # bin/version.json (aus dem GitHub-ZIP); ohne die Datei nur die Version.
    out = {"version": APP_VERSION, "commit": "", "built": ""}
    try:
        vj = json.loads((_BINDIR / "version.json").read_text())
        out["commit"] = str(vj.get("commit") or "")[:40]
        out["built"] = str(vj.get("built") or "")[:32]
    except (OSError, ValueError, AttributeError):
        pass
    return web.json_response(out, headers=_NOCACHE)


async def config_index(request: web.Request) -> web.Response:
    return await _web_file(request, CONFIG_HTML, "text/html", store=False)


async def i18n_js(request: web.Request) -> web.Response:
    """Gemeinsamer Uebersetzungs-Katalog fuer /settings und /config."""
    return await _web_file(request, I18N_JS, "application/javascript")


async def settings_index(request: web.Request) -> web.Response:
    return await _web_file(request, SETTINGS_HTML, "text/html", store=False)


async def install_script(request: web.Request) -> web.Response:
    """Liefert das Panel-Installer-Skript (fuer 'curl ... | bash' vom Panel aus)."""
    try:
        txt = INSTALL_SH.read_text(encoding="utf-8").replace("\r\n", "\n")
    except OSError:
        return web.Response(status=404, text="install-agent.sh nicht gefunden")
    return web.Response(text=txt, content_type="text/plain")


async def bg_handler(request: web.Request) -> web.Response:
    """Hintergrundbild ausliefern (URL traegt ?v=<Zeit>, daher lange cachebar)."""
    f = bg_file(request.match_info.get("pid", ""))
    if not f:
        raise web.HTTPNotFound()
    return web.Response(body=f.read_bytes(), content_type=_BG_TYPES[f.suffix[1:]],
                        headers={"Cache-Control": "max-age=2592000, immutable"})


async def appicon_handler(request: web.Request) -> web.Response:
    """App-Symbol fuer "Zum Home-Bildschirm" (Handy-Web-App)."""
    size = request.match_info.get("size", "")
    if size not in ("256", "512"):
        return web.Response(status=404)
    f = _APPICON_DIR / f"icon_{size}.png"
    if not f.is_file():
        return web.Response(status=404)
    return web.Response(body=f.read_bytes(), content_type="image/png",
                        headers={"Cache-Control": "max-age=604800"})


async def favicon_handler(request: web.Request) -> web.Response:
    """/favicon.ico fuer Safari, Lesezeichen und Tabs ohne Data-URI-Icon."""
    f = _APPICON_DIR / "favicon.ico"
    if not f.is_file():
        return web.Response(status=404)
    return web.Response(body=f.read_bytes(), content_type="image/x-icon",
                        headers={"Cache-Control": "max-age=604800"})


async def manifest_handler(request: web.Request) -> web.Response:
    """Web-App-Manifest: Panel als App vom Home-Bildschirm starten (Vollbild,
    ohne Browserleiste). Startet mit dem Panel, aus dem es angelegt wurde."""
    app: App = request.app["app"]
    pid = str(request.query.get("panel") or "")
    if not re.match(r"^[a-z0-9_-]{1,40}$", pid):
        pid = ""
    dev = str(request.query.get("device") or "").strip()[:60]   # Geraetename bleibt in der Home-Bildschirm-App
    prof = app.panels.get(pid or "default") or {}
    name = _clean(prof.get("title") or "")
    if name == "LoxPanel":                 # Altbestand wie leer
        name = ""
    name = name or "tilebert"
    bg = "#0d0f1a"
    return web.json_response({
        "name": name, "short_name": name[:12],
        "start_url": "/" + ("?" + "&".join(x for x in (f"panel={quote(pid)}" if pid else "",
                                                        f"device={quote(dev)}" if dev else "") if x) if (pid or dev) else ""),
        "scope": "/",
        # "any": Wandtablets laufen quer, Handys hochkant - nicht festlegen
        "display": "standalone", "orientation": "any",
        "background_color": bg, "theme_color": bg,
        "icons": [{"src": "/appicon/256.png", "sizes": "256x256", "type": "image/png"},
                  {"src": "/appicon/512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"}],
    }, content_type="application/manifest+json", headers=_NOCACHE)


async def font_handler(request: web.Request) -> web.Response:
    """Self-gehostete Schriftdatei (Manrope, SIL OFL - frei redistributierbar)
    ausliefern. Kein CDN/Google Fonts: das Panel muss auch ohne Internet-
    zugang funktionieren (Kiosk-Geraet im lokalen Netz)."""
    name = request.match_info.get("name", "")
    if ".." in name or "/" in name or not name.endswith(".woff2"):
        return web.Response(status=400)
    f = _FONT_DIR / name
    if not f.is_file():
        return web.Response(status=404)
    return web.Response(body=f.read_bytes(), content_type="font/woff2",
                        headers={"Cache-Control": "max-age=2592000, immutable"})


async def icon_handler(request: web.Request) -> web.Response:
    app: App = request.app["app"]
    p = request.query.get("p", "")
    if not _icon_path_ok(p):
        return web.Response(status=400, text="bad icon")
    res = await app.fetch_icon(p)
    if not res:
        return web.Response(status=404)
    body, ctype = res
    if not (ctype.lower().startswith("image/") or ctype.lower().startswith("application/octet-stream")):
        return web.Response(status=404)
    return web.Response(body=body, content_type=ctype.split(";")[0],
                        headers={"Cache-Control": "max-age=86400"})


async def loxicons_handler(request: web.Request) -> web.Response:
    """Namen der Loxone-Bibliothek (fuer den Kachel-Editor, lazy geladen)."""
    return web.json_response({"icons": _loxlib_names(),
                              "ms": ["IconsFilled/" + n for n in _msicons_names()]})


async def loxlib_handler(request: web.Request) -> web.Response:
    """Ein SVG der Loxone-Bibliothek aus dem gemounteten Ordner ausliefern.
    Nur flache, validierte Dateinamen - kein Pfad-Ausbruch."""
    n = request.query.get("n", "")
    if not _LOXLIB_NAME.match(n) or ".." in n:
        return web.Response(status=400, text="bad")
    path = os.path.join(LOXLIB_DIR, n)
    if os.path.dirname(os.path.abspath(path)) != os.path.abspath(LOXLIB_DIR):
        return web.Response(status=400, text="bad")
    try:
        with open(path, "rb") as f:
            body = f.read()
    except OSError:
        return web.Response(status=404)
    return web.Response(body=body, content_type="image/svg+xml",
                        headers={"Cache-Control": "max-age=86400"})


def _cover_host_ok(u: str) -> bool:
    """Cover-Bilder kommen vom Audioserver (LAN) oder aus dem Internet - aber nie
    von localhost/Link-Local (z.B. Dienste auf dem LoxBerry selbst)."""
    try:
        host = (urlparse(u).hostname or "").lower()
    except ValueError:
        return False
    if not host or host == "localhost" or host.endswith(".localhost"):
        return False
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return True                                   # Name: wird normal aufgeloest
    return not (ip.is_loopback or ip.is_link_local or ip.is_unspecified or ip.is_multicast)


async def cover_handler(request: web.Request) -> web.Response:
    app: App = request.app["app"]
    u = request.query.get("u", "")
    if not (u.startswith("http://") or u.startswith("https://")) or not _cover_host_ok(u) \
            or not cover_bekannt(u):
        return web.Response(status=400, text="bad cover")
    res = await app.fetch_cover(u)
    if not res:
        return web.Response(status=404)
    body, ctype = res
    return web.Response(body=body, content_type=ctype.split(";")[0],
                        headers={"Cache-Control": "max-age=60"})
