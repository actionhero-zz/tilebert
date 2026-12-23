"""HTTP: Passwortschutz der Konfiguration. Aus webvisu.py verschoben."""
from __future__ import annotations

import asyncio
import hashlib
import os
import time

import aiohttp
from aiohttp import web

from gemeinsam import log
from konfig import _load_cfg, _write_cfg
from zugang import _ADMIN_SESSIONS, _ADMIN_TTL, _DEV_UNLOCK, _PW_LOCK, _admin_hash, _is_admin, _pw_ok, eigene_hosts, hosts_pruefen


def _pw_hash(pw: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt, 200_000)
    return f"pbkdf2_sha256$200000${salt.hex()}${dk.hex()}"


async def api_admin_status(request: web.Request) -> web.Response:
    adm = _is_admin(request)
    return web.json_response({"enabled": bool(_admin_hash()), "authed": adm, **({"hosts": eigene_hosts()} if adm else {})})


async def api_settings_hosts(request: web.Request) -> web.Response:
    """Eigene Host-Namen (Reverse Proxy, eigener DNS-Name) freigeben: {hosts: Liste oder Text}."""
    try:
        d = await request.json()
    except (ValueError, aiohttp.ContentTypeError):
        d = None
    if not isinstance(d, dict):
        return web.json_response({"ok": False, "error": "kein gültiges JSON"}, status=400)
    namen, falsch = hosts_pruefen(d.get("hosts"))
    if falsch is not None:
        return web.json_response({"ok": False, "error": f"„{falsch}“ ist kein gültiger Name"}, status=400)
    cfg = _load_cfg()
    cfg.pop("hosts", None)
    if namen:
        cfg["hosts"] = namen
    try:
        _write_cfg(cfg)
    except OSError as err:
        return web.json_response({"ok": False, "error": str(err)}, status=500)
    log.info("Eigene Namen: %s", ", ".join(namen) or "keine")
    return web.json_response({"ok": True, "hosts": namen})


async def api_admin_login(request: web.Request) -> web.Response:
    try:
        d = await request.json()
    except (ValueError, aiohttp.ContentTypeError):
        d = {}
    h = _admin_hash()
    if not h:
        return web.json_response({"ok": True})
    async with _PW_LOCK:                          # nacheinander wie bisher (Raten nicht parallel)
        ok = await asyncio.to_thread(_pw_ok, str(d.get("password") or ""), h)   # pbkdf2 (~0,3 s) nicht im Event-Loop
    if not ok:
        await asyncio.sleep(1.0)                  # Raten bremsen
        return web.json_response({"ok": False, "error": "Passwort falsch"}, status=403)
    now = time.time()
    for k in [k for k, v in _ADMIN_SESSIONS.items() if v < now]:
        _ADMIN_SESSIONS.pop(k, None)
    sid = os.urandom(24).hex()
    _ADMIN_SESSIONS[sid] = now + _ADMIN_TTL
    resp = web.json_response({"ok": True})
    resp.set_cookie("lp_admin", sid, max_age=_ADMIN_TTL, httponly=True, samesite="Lax", path="/")
    return resp


async def api_admin_logout(request: web.Request) -> web.Response:
    _ADMIN_SESSIONS.pop(request.cookies.get("lp_admin", ""), None)
    resp = web.json_response({"ok": True})
    resp.del_cookie("lp_admin", path="/")
    return resp


async def api_admin_password(request: web.Request) -> web.Response:
    """Passwort setzen/aendern/entfernen: {current?, new}. new leer = Schutz aus.
    Ist schon eins gesetzt, muss current stimmen."""
    try:
        d = await request.json()
    except (ValueError, aiohttp.ContentTypeError):
        return web.json_response({"ok": False, "error": "kein gültiges JSON"}, status=400)
    cfg = _load_cfg()
    old = (cfg.get("admin") or {}).get("hash", "") if isinstance(cfg.get("admin"), dict) else ""
    if old and not await asyncio.to_thread(_pw_ok, str(d.get("current") or ""), old):   # pbkdf2 im Thread
        await asyncio.sleep(1.0)
        return web.json_response({"ok": False, "error": "Aktuelles Passwort falsch"}, status=403)
    new = str(d.get("new") or "")
    if new and len(new) < 6:
        return web.json_response({"ok": False, "error": "Mindestens 6 Zeichen"}, status=400)
    nh = await asyncio.to_thread(_pw_hash, new) if new else ""
    cfg = _load_cfg()                             # nach dem Warten frisch lesen (keine fremde Aenderung ueberschreiben)
    if new:
        cfg["admin"] = {"hash": nh}
    else:
        cfg.pop("admin", None)
    try:
        _write_cfg(cfg)
    except OSError as err:
        return web.json_response({"ok": False, "error": str(err)}, status=500)
    _ADMIN_SESSIONS.clear()
    _DEV_UNLOCK.clear()                          # Freigaben am Geraet gelten fuer das alte Passwort
    resp = web.json_response({"ok": True, "enabled": bool(new)})
    if new:                                     # gleich angemeldet bleiben
        sid = os.urandom(24).hex()
        _ADMIN_SESSIONS[sid] = time.time() + _ADMIN_TTL
        resp.set_cookie("lp_admin", sid, max_age=_ADMIN_TTL, httponly=True, samesite="Lax", path="/")
    log.info("Zugriffsschutz der Konfiguration %s", "gesetzt" if new else "entfernt")
    return resp
