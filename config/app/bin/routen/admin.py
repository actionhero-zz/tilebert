"""HTTP: Passwortschutz der Konfiguration. Aus webvisu.py verschoben; W = Modulnamen von webvisu."""
from __future__ import annotations

from bausteine import W


def _pw_hash(pw: str, salt: bytes | None = None) -> str:
    salt = salt or W.os.urandom(16)
    dk = W.hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt, 200_000)
    return f"pbkdf2_sha256$200000${salt.hex()}${dk.hex()}"


async def api_admin_status(request: W.web.Request) -> W.web.Response:
    return W.web.json_response({"enabled": bool(W._admin_hash()), "authed": W._is_admin(request)})


async def api_admin_login(request: W.web.Request) -> W.web.Response:
    try:
        d = await request.json()
    except (ValueError, W.aiohttp.ContentTypeError):
        d = {}
    h = W._admin_hash()
    if not h:
        return W.web.json_response({"ok": True})
    async with W._PW_LOCK:                          # nacheinander wie bisher (Raten nicht parallel)
        ok = await W.asyncio.to_thread(W._pw_ok, str(d.get("password") or ""), h)   # pbkdf2 (~0,3 s) nicht im Event-Loop
    if not ok:
        await W.asyncio.sleep(1.0)                  # Raten bremsen
        return W.web.json_response({"ok": False, "error": "Passwort falsch"}, status=403)
    now = W.time.time()
    for k in [k for k, v in W._ADMIN_SESSIONS.items() if v < now]:
        W._ADMIN_SESSIONS.pop(k, None)
    sid = W.os.urandom(24).hex()
    W._ADMIN_SESSIONS[sid] = now + W._ADMIN_TTL
    resp = W.web.json_response({"ok": True})
    resp.set_cookie("lp_admin", sid, max_age=W._ADMIN_TTL, httponly=True, samesite="Lax", path="/")
    return resp


async def api_admin_logout(request: W.web.Request) -> W.web.Response:
    W._ADMIN_SESSIONS.pop(request.cookies.get("lp_admin", ""), None)
    resp = W.web.json_response({"ok": True})
    resp.del_cookie("lp_admin", path="/")
    return resp


async def api_admin_password(request: W.web.Request) -> W.web.Response:
    """Passwort setzen/aendern/entfernen: {current?, new}. new leer = Schutz aus.
    Ist schon eins gesetzt, muss current stimmen."""
    try:
        d = await request.json()
    except (ValueError, W.aiohttp.ContentTypeError):
        return W.web.json_response({"ok": False, "error": "kein gültiges JSON"}, status=400)
    cfg = W._load_cfg()
    old = (cfg.get("admin") or {}).get("hash", "") if isinstance(cfg.get("admin"), dict) else ""
    if old and not await W.asyncio.to_thread(W._pw_ok, str(d.get("current") or ""), old):   # pbkdf2 im Thread
        await W.asyncio.sleep(1.0)
        return W.web.json_response({"ok": False, "error": "Aktuelles Passwort falsch"}, status=403)
    new = str(d.get("new") or "")
    if new and len(new) < 6:
        return W.web.json_response({"ok": False, "error": "Mindestens 6 Zeichen"}, status=400)
    nh = await W.asyncio.to_thread(_pw_hash, new) if new else ""
    cfg = W._load_cfg()                             # nach dem Warten frisch lesen (keine fremde Aenderung ueberschreiben)
    if new:
        cfg["admin"] = {"hash": nh}
    else:
        cfg.pop("admin", None)
    try:
        W._write_cfg(cfg)
    except OSError as err:
        return W.web.json_response({"ok": False, "error": str(err)}, status=500)
    W._ADMIN_SESSIONS.clear()
    resp = W.web.json_response({"ok": True, "enabled": bool(new)})
    if new:                                     # gleich angemeldet bleiben
        sid = W.os.urandom(24).hex()
        W._ADMIN_SESSIONS[sid] = W.time.time() + W._ADMIN_TTL
        resp.set_cookie("lp_admin", sid, max_age=W._ADMIN_TTL, httponly=True, samesite="Lax", path="/")
    W.log.info("Zugriffsschutz der Konfiguration %s", "gesetzt" if new else "entfernt")
    return resp
