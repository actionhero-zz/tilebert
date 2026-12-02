"""Zugang: Passwortschutz der Konfiguration, Admin-Sitzungen, CGI-Token, Herkunftspruefung,
Entsperren von Geraeten."""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import os
import time
from urllib.parse import urlparse

from aiohttp import web

from gemeinsam import log
from konfig import CGI_TOKEN_FILE, _load_cfg

# ---- Zugriffsschutz (optional) und Schutz vor fremden Webseiten ----
# Passwort (optional, Startseite der Konfiguration): schuetzt /config, /settings und
# die Einstellungs-APIs. Panels, Loxone-Befehle (/api/mode, /api/notify ...), Bilder
# und der WebSocket bleiben frei. Die LoxBerry-Plugin-Seite ruft die API ueber ein
# lokales Token (config/.cgi_token) auf.
_ADMIN_PAGES = ("/config", "/settings")
_ADMIN_API = ("/api/settings", "/api/panels", "/api/theme", "/api/devices", "/api/device/",
              "/api/kiosk/", "/api/panel/launcher", "/api/agent/command",
              "/api/tablayout", "/api/meta", "/api/types", "/api/testtone", "/api/testring",
              "/api/loxicons", "/api/admin/password", "/api/msstatus", "/api/msio",
              "/api/panel/bg")
_ADMIN_TTL = 30 * 86400                     # Anmeldung haelt 30 Tage (bis Server-Neustart)
_ADMIN_SESSIONS: dict[str, float] = {}


def _admin_hash() -> str:
    a = _load_cfg().get("admin")
    return a.get("hash", "") if isinstance(a, dict) else ""

_PW_LOCK = asyncio.Lock()


def _pw_ok(pw: str, stored: str) -> bool:
    try:
        _, it, salt, dk = stored.split("$")
        got = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), bytes.fromhex(salt), int(it))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(got.hex(), dk)


def _cgi_token() -> str:
    try:
        return CGI_TOKEN_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def _ensure_cgi_token() -> None:
    if _cgi_token():
        return
    try:
        CGI_TOKEN_FILE.write_text(os.urandom(24).hex(), encoding="utf-8")
        os.chmod(CGI_TOKEN_FILE, 0o644)       # LoxBerry-Plugin-Seite (Benutzer loxberry) liest es
    except OSError as e:
        log.warning("CGI-Token nicht schreibbar: %s", e)


def _is_admin(request: web.Request) -> bool:
    if not _admin_hash():
        return True                           # kein Passwort gesetzt -> frei wie bisher
    tok = request.headers.get("X-LoxPanel-Token", "")
    if tok and hmac.compare_digest(tok, _cgi_token() or "-"):
        return True
    sid = request.cookies.get("lp_admin", "")
    exp = _ADMIN_SESSIONS.get(sid)
    return bool(exp and exp > time.time())


def _needs_admin(path: str) -> bool:
    return path in _ADMIN_PAGES or path.startswith(_ADMIN_API)


def _foreign_origin(request: web.Request) -> bool:
    """True, wenn ein Browser die Anfrage von einer FREMDEN Seite schickt (Origin
    passt nicht zur aufgerufenen Adresse). Ohne Origin (Miniserver, LoxBerry,
    Agent, curl) ist alles wie bisher erlaubt."""
    o = request.headers.get("Origin")
    if o is None:
        return False
    try:
        return urlparse(o).netloc.lower() != (request.host or "").lower()
    except ValueError:
        return True

_LOGIN_HTML = """<!doctype html><html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>tilebert – Anmeldung</title>
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#0d0f1a;font-family:system-ui,sans-serif;color:#1f2440}
form{background:#fff;border-radius:22px;padding:28px 26px;width:min(340px,90vw);box-shadow:0 20px 50px rgba(0,0,0,.35)}
h1{font-size:20px;margin:0 0 4px}p{margin:0 0 18px;color:#5d6282;font-size:14px}
input{width:100%;box-sizing:border-box;padding:12px 14px;border-radius:12px;border:1px solid #d8d6e8;font-size:16px}
button{margin-top:14px;width:100%;padding:12px;border:0;border-radius:999px;background:#1f2440;color:#fff;font-size:15px;font-weight:600;cursor:pointer}
.err{color:#c0392b;font-size:13px;min-height:18px;margin-top:8px}</style></head><body>
<form id="f"><h1>tilebert</h1><p>Die Konfiguration ist mit einem Passwort geschützt.</p>
<input type="password" id="pw" placeholder="Passwort" autocomplete="current-password" autofocus>
<button>Anmelden</button><div class="err" id="e"></div></form>
<script>document.getElementById('f').onsubmit=async e=>{e.preventDefault();
const r=await fetch('/api/admin/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({password:document.getElementById('pw').value})});
const j=await r.json().catch(()=>({}));if(j.ok)location.reload();else document.getElementById('e').textContent=j.error||'Anmeldung fehlgeschlagen';};</script>
</body></html>"""
# ---- Einstellungen am Geraet: Zugriff nur auf die EIGENEN prefs ----
# Jede Panel-Verbindung bekommt beim Verbinden ein Token (conn_info[ws]["tok"], geht nur ueber
# die eigene WebSocket-Verbindung ans Panel). Mit Kopf X-Device-Token duerfen /api/device/prefs
# und /api/device/unlock ohne Admin-Anmeldung genutzt werden, aber nur fuer das Geraet dieser
# Verbindung. Ist ein Config-Passwort gesetzt, muss das Panel es vorher an /api/device/unlock
# geben (gleiche Pruefung wie die Admin-Anmeldung); die Freigabe gilt je Token, laeuft nach
# DEV_UNLOCK_TTL ohne Nutzung ab und endet mit der Verbindung.
DEV_SELF_PATHS = ("/api/device/prefs", "/api/device/unlock")
DEV_UNLOCK_TTL = 300
_DEV_UNLOCK: dict[str, float] = {}               # Token -> freigegeben bis
_DEV_FAILS: dict[str, tuple[int, float]] = {}    # IP+Geraet -> (Fehlversuche, gesperrt bis)


def _dev_self(app, request: web.Request) -> dict | None:
    """Geraet der Verbindung zum Kopf X-Device-Token: {"dev", "tok", "ip"} oder None."""
    tok = request.headers.get("X-Device-Token", "")
    if not tok or len(tok) > 64:
        return None
    for info in list(app.conn_info.values()):
        if hmac.compare_digest(str(info.get("tok", "")), tok):
            return {"dev": info.get("dev") or "", "tok": tok, "ip": request.remote or ""}
    return None
