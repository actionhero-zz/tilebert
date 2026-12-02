"""HTTP: Seiten und Dateien (Panel, Config, Symbole, Schriften, Manifest, Version). Aus webvisu.py verschoben; W = Modulnamen von webvisu."""
from __future__ import annotations

from bausteine import W


def _web_load(path: W.Path, key: tuple) -> tuple:
    raw = path.read_bytes()
    raw.decode("utf-8")                                   # kaputte Datei -> 404 wie bisher
    return (key, raw, W.gzip.compress(raw, 6, mtime=0), '"' + W.hashlib.sha1(raw).hexdigest()[:24] + '"')


def _accepts_gzip(request: W.web.Request) -> bool:
    """gzip im Accept-Encoding angeboten (q=0 = ausdruecklich abgelehnt)?"""
    for part in request.headers.get("Accept-Encoding", "").lower().split(","):
        tok, _, prm = part.strip().partition(";")
        if tok.strip() == "gzip":
            q = prm.strip()
            return not (q.startswith("q=") and q[2:].strip() in ("0", "0.0", "0.00", "0.000"))
    return False


async def _web_file(request: W.web.Request, path: W.Path, ctype: str, store: bool = True) -> W.web.Response:
    """Eine der Oberflaechen-Dateien ausliefern. Fehlt sie (kaputtes Image,
    falsch gemountetes Volume), gibt es einen 404 mit Dateinamen statt eines
    Stacktrace als 500."""
    try:
        st = path.stat()
        key = (st.st_mtime_ns, st.st_size)
        c = W._WEB_CACHE.get(path)
        if not c or c[0] != key:
            c = W._WEB_CACHE[path] = await W.asyncio.to_thread(_web_load, path, key)   # Komprimieren nicht im Event-Loop
    except (OSError, UnicodeDecodeError) as err:
        W.log.error("%s nicht lesbar: %s", path, err)
        return W.web.Response(status=404, text=f"{path.name} fehlt im tilebert-Image")
    gz = _accepts_gzip(request)
    if not store:
        # Admin-Seiten (/config, /settings) wie bisher no-store: nicht aus dem Back/Forward-
        # Cache mit altem Stand (oder nach dem Abmelden) wieder anzeigen. Nur komprimiert.
        hdr = {**W._NOCACHE, "Vary": "Accept-Encoding"}
    else:
        etag = c[3][:-1] + '-gz"' if gz else c[3]           # je Kodierung eigener Validator
        hdr = {**W._WEB_HDR, "ETag": etag}
        if etag in [x.strip() for x in request.headers.get("If-None-Match", "").split(",")]:
            return W.web.Response(status=304, headers=hdr)
    if gz:
        hdr["Content-Encoding"] = "gzip"
    return W.web.Response(body=c[2] if gz else c[1], content_type=ctype, charset="utf-8", headers=hdr)


async def index(request: W.web.Request) -> W.web.Response:
    return await _web_file(request, W.HTML, "text/html")


async def update_handler(request: W.web.Request) -> W.web.Response:
    """{current, latest, newer}: neuere Version im Repo? Ergebnis 5 min gepuffert
    (die Config fragt bei jedem Seitenwechsel - GitHub nicht bei jedem Klick)."""
    now = W.time.time()
    if now - W._UPD_CACHE["ts"] > 300 or (request.query.get("force") and now - W._UPD_CACHE["ts"] > 30):
        try:
            async with W.aiohttp.ClientSession(timeout=W.aiohttp.ClientTimeout(total=8)) as sess:
                async with sess.get(W.RELEASE_CFG_URL, headers={"Cache-Control": "no-cache"}) as r:
                    txt = await r.text() if r.status == 200 else ""
            m = W.re.search(r"^VERSION=([0-9.]+)", txt, W.re.M)
            W._UPD_CACHE.update(ts=now, latest=m.group(1) if m else W._UPD_CACHE["latest"])
        except (W.aiohttp.ClientError, W.asyncio.TimeoutError, OSError):
            W._UPD_CACHE["ts"] = now - 240           # Fehler: in einer Minute erneut
    latest = W._UPD_CACHE["latest"]
    return W.web.json_response({"current": W.APP_VERSION, "latest": latest,
                              "newer": bool(latest) and W._ver_tuple(latest) > W._ver_tuple(W.APP_VERSION)},
                             headers=W._NOCACHE)


async def version_handler(request: W.web.Request) -> W.web.Response:
    """Welcher Code-Stand laeuft TATSAECHLICH im Container - unabhaengig davon,
    was die LoxBerry-Pluginverwaltung als installierte Version anzeigt (die
    kennt nur plugin.cfg, nicht den Docker-Build). Einfachster Weg, ein
    haengendes Docker-Build-Cache-Problem von einem echten Code-Bug zu
    unterscheiden: Browser -> /api/version, kein Werkzeug noetig."""
    # Commit und Installationszeit stempelt preroot.sh bei der Installation in
    # bin/version.json (aus dem GitHub-ZIP); ohne die Datei nur die Version.
    out = {"version": W.APP_VERSION, "commit": "", "built": ""}
    try:
        vj = W.json.loads((W.Path(W.__file__).resolve().parent / "version.json").read_text())
        out["commit"] = str(vj.get("commit") or "")[:40]
        out["built"] = str(vj.get("built") or "")[:32]
    except (OSError, ValueError, AttributeError):
        pass
    return W.web.json_response(out, headers=W._NOCACHE)


async def config_index(request: W.web.Request) -> W.web.Response:
    return await _web_file(request, W.CONFIG_HTML, "text/html", store=False)


async def i18n_js(request: W.web.Request) -> W.web.Response:
    """Gemeinsamer Uebersetzungs-Katalog fuer /settings und /config."""
    return await _web_file(request, W.I18N_JS, "application/javascript")


async def settings_index(request: W.web.Request) -> W.web.Response:
    return await _web_file(request, W.SETTINGS_HTML, "text/html", store=False)


async def install_script(request: W.web.Request) -> W.web.Response:
    """Liefert das Panel-Installer-Skript (fuer 'curl ... | bash' vom Panel aus)."""
    try:
        txt = W.INSTALL_SH.read_text(encoding="utf-8").replace("\r\n", "\n")
    except OSError:
        return W.web.Response(status=404, text="install-agent.sh nicht gefunden")
    return W.web.Response(text=txt, content_type="text/plain")


async def bg_handler(request: W.web.Request) -> W.web.Response:
    """Hintergrundbild ausliefern (URL traegt ?v=<Zeit>, daher lange cachebar)."""
    f = W.bg_file(request.match_info.get("pid", ""))
    if not f:
        raise W.web.HTTPNotFound()
    return W.web.Response(body=f.read_bytes(), content_type=W._BG_TYPES[f.suffix[1:]],
                        headers={"Cache-Control": "max-age=2592000, immutable"})


async def appicon_handler(request: W.web.Request) -> W.web.Response:
    """App-Symbol fuer "Zum Home-Bildschirm" (Handy-Web-App)."""
    size = request.match_info.get("size", "")
    if size not in ("256", "512"):
        return W.web.Response(status=404)
    f = W._APPICON_DIR / f"icon_{size}.png"
    if not f.is_file():
        return W.web.Response(status=404)
    return W.web.Response(body=f.read_bytes(), content_type="image/png",
                        headers={"Cache-Control": "max-age=604800"})


async def favicon_handler(request: W.web.Request) -> W.web.Response:
    """/favicon.ico fuer Safari, Lesezeichen und Tabs ohne Data-URI-Icon."""
    f = W._APPICON_DIR / "favicon.ico"
    if not f.is_file():
        return W.web.Response(status=404)
    return W.web.Response(body=f.read_bytes(), content_type="image/x-icon",
                        headers={"Cache-Control": "max-age=604800"})


async def manifest_handler(request: W.web.Request) -> W.web.Response:
    """Web-App-Manifest: Panel als App vom Home-Bildschirm starten (Vollbild,
    ohne Browserleiste). Startet mit dem Panel, aus dem es angelegt wurde."""
    app: W.App = request.app["app"]
    pid = str(request.query.get("panel") or "")
    if not W.re.match(r"^[a-z0-9_-]{1,40}$", pid):
        pid = ""
    dev = str(request.query.get("device") or "").strip()[:60]   # Geraetename bleibt in der Home-Bildschirm-App
    prof = app.panels.get(pid or "default") or {}
    name = W._clean(prof.get("title") or "")
    if name == "LoxPanel":                 # Altbestand wie leer
        name = ""
    name = name or "tilebert"
    bg = "#0d0f1a"
    return W.web.json_response({
        "name": name, "short_name": name[:12],
        "start_url": "/" + ("?" + "&".join(x for x in (f"panel={W.quote(pid)}" if pid else "",
                                                        f"device={W.quote(dev)}" if dev else "") if x) if (pid or dev) else ""),
        "scope": "/",
        # "any": Wandtablets laufen quer, Handys hochkant - nicht festlegen
        "display": "standalone", "orientation": "any",
        "background_color": bg, "theme_color": bg,
        "icons": [{"src": "/appicon/256.png", "sizes": "256x256", "type": "image/png"},
                  {"src": "/appicon/512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"}],
    }, content_type="application/manifest+json", headers=W._NOCACHE)


async def font_handler(request: W.web.Request) -> W.web.Response:
    """Self-gehostete Schriftdatei (Manrope, SIL OFL - frei redistributierbar)
    ausliefern. Kein CDN/Google Fonts: das Panel muss auch ohne Internet-
    zugang funktionieren (Kiosk-Geraet im lokalen Netz)."""
    name = request.match_info.get("name", "")
    if ".." in name or "/" in name or not name.endswith(".woff2"):
        return W.web.Response(status=400)
    f = W._FONT_DIR / name
    if not f.is_file():
        return W.web.Response(status=404)
    return W.web.Response(body=f.read_bytes(), content_type="font/woff2",
                        headers={"Cache-Control": "max-age=2592000, immutable"})


async def icon_handler(request: W.web.Request) -> W.web.Response:
    app: W.App = request.app["app"]
    p = request.query.get("p", "")
    if not W._icon_path_ok(p):
        return W.web.Response(status=400, text="bad icon")
    res = await app.fetch_icon(p)
    if not res:
        return W.web.Response(status=404)
    body, ctype = res
    if not (ctype.lower().startswith("image/") or ctype.lower().startswith("application/octet-stream")):
        return W.web.Response(status=404)
    return W.web.Response(body=body, content_type=ctype.split(";")[0],
                        headers={"Cache-Control": "max-age=86400"})


async def loxicons_handler(request: W.web.Request) -> W.web.Response:
    """Namen der Loxone-Bibliothek (fuer den Kachel-Editor, lazy geladen)."""
    return W.web.json_response({"icons": W._loxlib_names(),
                              "ms": ["IconsFilled/" + n for n in W._msicons_names()]})


async def loxlib_handler(request: W.web.Request) -> W.web.Response:
    """Ein SVG der Loxone-Bibliothek aus dem gemounteten Ordner ausliefern.
    Nur flache, validierte Dateinamen - kein Pfad-Ausbruch."""
    n = request.query.get("n", "")
    if not W._LOXLIB_NAME.match(n) or ".." in n:
        return W.web.Response(status=400, text="bad")
    path = W.os.path.join(W.LOXLIB_DIR, n)
    if W.os.path.dirname(W.os.path.abspath(path)) != W.os.path.abspath(W.LOXLIB_DIR):
        return W.web.Response(status=400, text="bad")
    try:
        with open(path, "rb") as f:
            body = f.read()
    except OSError:
        return W.web.Response(status=404)
    return W.web.Response(body=body, content_type="image/svg+xml",
                        headers={"Cache-Control": "max-age=86400"})


def _cover_host_ok(u: str) -> bool:
    """Cover-Bilder kommen vom Audioserver (LAN) oder aus dem Internet - aber nie
    von localhost/Link-Local (z.B. Dienste auf dem LoxBerry selbst)."""
    try:
        host = (W.urlparse(u).hostname or "").lower()
    except ValueError:
        return False
    if not host or host == "localhost" or host.endswith(".localhost"):
        return False
    try:
        ip = W.ipaddress.ip_address(host)
    except ValueError:
        return True                                   # Name: wird normal aufgeloest
    return not (ip.is_loopback or ip.is_link_local or ip.is_unspecified or ip.is_multicast)


async def cover_handler(request: W.web.Request) -> W.web.Response:
    app: W.App = request.app["app"]
    u = request.query.get("u", "")
    if not (u.startswith("http://") or u.startswith("https://")) or not _cover_host_ok(u):
        return W.web.Response(status=400, text="bad cover")
    res = await app.fetch_cover(u)
    if not res:
        return W.web.Response(status=404)
    body, ctype = res
    return W.web.Response(body=body, content_type=ctype.split(";")[0],
                        headers={"Cache-Control": "max-age=60"})
