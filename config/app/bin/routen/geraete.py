"""HTTP: Geraete (Agent, Kiosk, adb, Display, Launcher). Aus webvisu.py verschoben; W = Modulnamen von webvisu."""
from __future__ import annotations

import asyncio
import ipaddress
import re
import shlex
import shutil
import time
from datetime import datetime
from typing import TYPE_CHECKING
from urllib.parse import quote

import aiohttp
import dienste.geraete
import seiten.modus
import verteilung
from aiohttp import web
from gemeinsam import (
    _NOCACHE,
    DEVICE_MODELS,
    FULLY_MAX_BYTES,
    FULLY_UPLOAD,
    FX_KEYS,
    LAUNCHER_PKG,
    PREF_SOUNDS,
    _clean_prefs,
    _connect_err,
    _json_or_empty,
    _push_filter,
    log,
)
from konfig import FULLY_DIR, LAUNCHER_APK, _load_cfg, _write_cfg
from pruefen import _sanitize_devices
from zugang import _DEV_FAILS, _DEV_UNLOCK, DEV_UNLOCK_TTL, _admin_hash, _pw_ok

if TYPE_CHECKING:
    from app import App


def _merge_prefs(old: dict, patch: dict) -> dict:
    """Teil-Aenderung einarbeiten: None = Override entfernen (zurueck auf Standard)."""
    new = {k: (dict(v) if isinstance(v, dict) else v) for k, v in (old or {}).items()}
    for k, v in (patch or {}).items():
        if k == "sound":
            if v is None:
                new.pop("sound", None)
            elif isinstance(v, dict):
                so = dict(new.get("sound") or {})
                for sk, sv in v.items():
                    if sv is None:
                        so.pop(sk, None)
                    else:
                        so[sk] = sv
                if so:
                    new["sound"] = so
                else:
                    new.pop("sound", None)
        elif k == "sources":
            if v is None:
                new.pop("sources", None)
            elif isinstance(v, dict):
                so = dict(new.get("sources") or {})
                for sk, sv in v.items():
                    if sv is None:
                        so.pop(sk, None)
                    else:
                        so[sk] = sv
                if so:
                    new["sources"] = so
                else:
                    new.pop("sources", None)
        elif v is None:
            new.pop(k, None)
        else:
            new[k] = v
    return new


# ---- Panel-Agenten (Fernstart der Displays) ----
async def api_agent_announce(request: web.Request) -> web.Response:
    """Panel-Agent meldet sich periodisch (Auto-Discovery)."""
    app: App = request.app["app"]
    try:
        d = await request.json()
    except (ValueError, aiohttp.ContentTypeError):
        d = {}
    # IP/Port gehen spaeter in eine URL (api_agent_command) - deshalb streng
    # pruefen: nur echte IP-Adressen und gueltige Ports, sonst liesse sich per
    # Announce ein beliebiges Ziel eintragen, an das der Server Anfragen schickt.
    ip = str(d.get("ip") or "").strip() or (request.remote or "")
    try:
        ip = str(ipaddress.ip_address(ip))
        port = int(d.get("port") or 8130)
    except (ValueError, TypeError):
        return web.json_response({"ok": False, "error": "Ungültige IP-Adresse oder ungültiger Port"}, status=400)
    if not 1 <= port <= 65535:
        return web.json_response({"ok": False, "error": "Ungültiger Port"}, status=400)
    now = time.time()
    for k in [k for k, v in app.agents.items() if now - v["ts"] > 600]:
        del app.agents[k]   # verwaiste Eintraege aufraeumen
    app.agents[ip] = {"ip": ip, "name": str(d.get("name") or ip)[:60],
                      "panel": str(d.get("panel") or "")[:60], "port": port,
                      "kiosk": bool(d.get("kiosk")), "ts": now}
    # Panel-spezifische Geraeteeinstellungen an den Agenten zurueckgeben
    # (der wendet sie am Geraet an, z.B. Display-Abschaltung per xset).
    return web.json_response({"ok": True, "dpmsOff": seiten.modus.panel_dpms(app, d.get("panel")),
                              "reloadHours": seiten.modus.panel_reload(app, d.get("panel"))})


async def api_agent_command(request: web.Request) -> web.Response:
    """Leitet Start/Reload/Stop an den Panel-Agenten weiter."""
    app: App = request.app["app"]
    try:
        d = await request.json()
    except (ValueError, aiohttp.ContentTypeError):
        return web.json_response({"ok": False, "error": "kein JSON"}, status=400)
    ip = str(d.get("ip", ""))
    action = str(d.get("action", ""))
    a = app.agents.get(ip)
    if not a:
        return web.json_response({"ok": False, "error": "Gerät nicht bekannt"}, status=404)
    if action not in ("start", "reload", "stop"):
        return web.json_response({"ok": False, "error": "unbekannte Aktion"}, status=400)
    host = f"[{a['ip']}]" if ":" in a["ip"] else a["ip"]   # IPv6 in URLs geklammert
    url = f"http://{host}:{a['port']}/{action}"
    payload = {"panel": str(d.get("panel") or "")} if action == "start" else {}
    try:
        async with aiohttp.ClientSession() as s:
            async with s.post(url, json=payload, timeout=aiohttp.ClientTimeout(total=8)) as r:
                body = await r.text()
                log.info("Agent %s %s -> %s", ip, action, r.status)
                return web.json_response({"ok": r.status == 200, "status": r.status,
                                          "body": body[:200]})
    except Exception as err:
        return web.json_response({"ok": False, "error": str(err)})


async def api_save_devices(request: web.Request) -> web.Response:
    """Speichert die Betriebsmodus-Automatik je Panel (aus den Einstellungen)."""
    app: App = request.app["app"]
    try:
        d = await request.json()
    except (ValueError, aiohttp.ContentTypeError):
        return web.json_response({"ok": False, "error": "kein JSON"}, status=400)
    raw = d.get("devices") if isinstance(d.get("devices"), dict) else {}
    for n, e in raw.items():                       # Config ohne prefs-Feld (alte Oberflaeche) lassen sie unangetastet
        old_p = (app.devices.get(n) or {}).get("prefs") if isinstance(app.devices.get(n), dict) else None
        if isinstance(e, dict) and "prefs" not in e and old_p:
            e["prefs"] = old_p
        if isinstance(e, dict) and (app.devices.get(n) or {}).get("pm"):
            e["pm"] = True
        if isinstance(e, dict) and (app.devices.get(n) or {}).get("fxm"):
            e["fxm"] = True
    devices = _sanitize_devices(raw, set(app.panels))
    # Leeres Display-Kennwort = unveraendert (/api/meta gibt es nicht heraus),
    # aber nur beim selben Ziel (Treiber und Host), sonst ginge das gespeicherte
    # an einen anderen Host. "verworfen": eines war da, das Ziel ist ein anderes.
    # Vor _write_devices, das app.devices ersetzt.
    verworfen = []
    for n, e in devices.items():
        disp = e.get("display") if isinstance(e, dict) else None
        alt = (app.devices.get(n) or {}).get("display") if isinstance(app.devices.get(n), dict) else None
        if not isinstance(disp, dict) or disp.get("password") or not isinstance(alt, dict) or not alt.get("password"):
            continue
        if alt.get("driver") == disp.get("driver") and alt.get("host") == disp.get("host"):
            disp["password"] = alt["password"]
        else:
            verworfen.append(n)
    old = {n: dienste.geraete.effective_scale(app, n) for n in set(app.devices) | set(devices)}
    try:
        dienste.geraete._write_devices(app, devices)
    except Exception as err:
        return web.json_response({"ok": False, "error": str(err)}, status=500)
    for n, sc in old.items():                      # Skalierung live nachziehen (ohne Neuladen)
        if dienste.geraete.effective_scale(app, n) != sc:
            await verteilung._push(app, {"t": "scale", "scale": dienste.geraete.effective_scale(app, n)}, "", n)
    return web.json_response({"ok": True, "devices": dienste.geraete._devices_export(devices),
                              "kennwortVerworfen": verworfen})


async def api_devices_get(request: web.Request) -> web.Response:
    """Alle Anzeigegeraete (Agent, Kiosk-App, Browser) mit Online-Status,
    Ansicht und Typ; Browser ohne Kennung getrennt nach IP."""
    app: App = request.app["app"]
    return web.json_response(dienste.geraete.device_list(app))


async def api_device_prefs(request: web.Request) -> web.Response:
    """Geraete-Einstellungen. GET ?device=NAME -> gespeicherte `prefs`, wirksame Werte
    `effective` {schluessel: {value, src: standard|geändert}}, `caps` (Sensoren), `model`.
    POST {device, prefs: {teil-aenderung; null = zurueck auf Standard}, reset?: true}
    Gleiche API fuer Config und (Etappe 4) Einstellungen am Geraet."""
    app: App = request.app["app"]
    d = await _json_or_empty(request)
    name = str(d.get("device") or request.query.get("device") or "").strip()[:60]
    ds = request.get("devauth")                     # Zugriff vom Geraet selbst (nicht Admin)
    if ds:
        if not ds["dev"]:
            return web.json_response({"ok": False, "error": "Dieses Gerät hat noch keinen Namen"}, status=400)
        if name and name != ds["dev"]:
            return web.json_response({"ok": False, "error": "Nur das eigene Gerät"}, status=403)
        if not _dev_unlocked(ds["tok"]):
            return web.json_response({"ok": False, "error": "Passwort nötig", "login": True}, status=401)
        name = ds["dev"]
    if not name:
        return web.json_response({"ok": False, "error": "device fehlt"}, status=400)
    if request.method == "POST":
        known = name in app.devices or any(isinstance(e, dict) and e.get("name") == name for e in app.devinfo.values())
        if not known:
            return web.json_response({"ok": False, "error": "unbekanntes Gerät"}, status=404)
        cur = app.devices.get(name) if isinstance(app.devices.get(name), dict) else {"auto": True, "modes": {}}
        patch = d.get("prefs") if isinstance(d.get("prefs"), dict) else {}
        merged = {} if d.get("reset") is True else _merge_prefs(cur.get("prefs") or {}, patch)
        if patch.get("panel"):
            merged["panelSrc"] = "device" if ds else "config"       # Quelle der Wahl merken
        new = _clean_prefs(merged, set(app.panels))
        ent = {k: v for k, v in cur.items() if k != "prefs"}
        if new:
            ent["prefs"] = new
        devs = dict(app.devices)
        devs[name] = ent
        try:
            dienste.geraete._write_devices(app, devs)
        except Exception as err:
            return web.json_response({"ok": False, "error": str(err)}, status=500)
        await dienste.geraete.prefs_push(app, name)
        if (cur.get("prefs") or {}).get("panel") != new.get("panel"):
            await verteilung._push(app, {"t": "switch", "panel": new.get("panel", "")}, "", name)   # Panel am Geraet gewechselt
    cfg = app.devices.get(name) if isinstance(app.devices.get(name), dict) else {}
    pid = next(((app.conn_prof.get(w) or {}).get("id") for w in app.conn_prof if app.conn_dev.get(w) == name), None)
    pid = pid or (cfg.get("prefs") or {}).get("panel") or None
    e = dienste.geraete.effective_prefs(app, name, pid)
    flat = {"sound." + k: e["v"]["sound"][k] for k in PREF_SOUNDS}
    flat.update({k: e["v"][k] for k in ("nightDim", "prox", "autoBright", "brightMin", "brightMax", "brightFix", "panel", *FX_KEYS)})
    es = dienste.geraete.effective_prefs(app, name, pid, True)["v"]          # Standard: ohne Geraete-Aenderungen
    std = {"sound." + k: es["sound"][k] for k in PREF_SOUNDS}
    std.update({k: es[k] for k in ("nightDim", "prox", "autoBright", "brightMin", "brightMax", "brightFix", *FX_KEYS)})
    extra = {"panels": [{"id": k, "title": str((v or {}).get("title") or k)[:40]} for k, v in app.panels.items()],
             "current": pid or ""} if ds else {}
    return web.json_response({"ok": True, "device": name, "model": cfg.get("model") or "", **extra,
                              "prefs": cfg.get("prefs") or {}, "caps": dienste.geraete.device_caps(app, name), "std": std,
                              "intercom": any(c.get("type") == "Intercom" for c in app.controls.values()),
                              "effective": {k: {"value": flat[k], "src": e["src"][k]} for k in flat}})


async def api_device_switch(request: web.Request) -> web.Response:
    """Ansicht eines Geraets wechseln: {device, panel}. Zuerst per WebSocket-
    Push (Browser laedt sich mit neuem Profil neu), sonst ueber den Agenten."""
    app: App = request.app["app"]
    try:
        d = await request.json()
    except (ValueError, aiohttp.ContentTypeError):
        return web.json_response({"ok": False, "error": "kein JSON"}, status=400)
    device = str(d.get("device") or "").strip()
    panel = str(d.get("panel") or "").strip()
    if not device:
        return web.json_response({"ok": False, "error": "device fehlt"}, status=400)
    if panel and panel not in app.panels:
        return web.json_response({"ok": False, "error": "Unbekanntes Panel"}, status=400)
    n = await verteilung._push(app, {"t": "switch", "panel": panel}, "", device)
    if n:
        return web.json_response({"ok": True, "sent": n, "via": "ws"})
    now = time.time()
    agent = next((a for a in app.agents.values()
                  if a.get("name") == device and (now - a["ts"]) < 600), None)
    if agent:
        ok = await dienste.geraete._agent_start(app, agent, panel)
        return web.json_response({"ok": ok, "sent": 1 if ok else 0, "via": "agent"})
    return web.json_response({"ok": False, "sent": 0, "error": "Gerät nicht online"})


async def api_device_name(request: web.Request) -> web.Response:
    """Gibt einem Browser ohne Kennung einen Geraetenamen: {ip, name}. Die
    Visu merkt sich den Namen (localStorage) und verbindet sich neu."""
    app: App = request.app["app"]
    try:
        d = await request.json()
    except (ValueError, aiohttp.ContentTypeError):
        return web.json_response({"ok": False, "error": "kein JSON"}, status=400)
    ip = str(d.get("ip") or "").strip()
    name = str(d.get("name") or "").strip()[:60]
    if not ip or not name:
        return web.json_response({"ok": False, "error": "IP-Adresse und Name nötig."}, status=400)
    n = 0
    for ws, info in list(app.conn_info.items()):
        if info.get("ip") != ip or info.get("dev"):
            continue
        if await verteilung._send_or_drop(app, ws, {"t": "setdevice", "name": name}):
            n += 1
    return web.json_response({"ok": n > 0, "sent": n,
                              **({} if n else {"error": "Kein Gerät ohne Namen unter dieser IP gefunden."})})


async def api_device_ip(request: web.Request) -> web.Response:
    """IP-Adresse eines Geraets von Hand aendern: {device, ip}. Gilt fuer adb-Aktionen,
    solange das Geraet offline ist (online zaehlt die echte Verbindungs-IP)."""
    app: App = request.app["app"]
    try:
        d = await request.json()
    except (ValueError, aiohttp.ContentTypeError):
        return web.json_response({"ok": False, "error": "kein JSON"}, status=400)
    name = str(d.get("device") or "").strip()
    try:
        a = ipaddress.ip_address(str(d.get("ip") or "").strip())
        if a.version != 4 or a.is_unspecified or a.is_multicast or a.is_loopback:
            raise ValueError("ip")
        ip = str(a)
    except ValueError:
        return web.json_response({"ok": False, "error": "Das ist keine gültige IP-Adresse. Beispiel: 192.168.1.77."}, status=400)
    if not dienste.geraete.set_device_ip(app, name, ip):
        return web.json_response({"ok": False, "error": "Gerät noch nicht erkannt. Öffne das Panel einmal am Gerät oder lege es unter „Gerät hinzufügen“ mit IP an."}, status=404)
    return web.json_response({"ok": True, "ip": ip})


async def api_device_rename(request: web.Request) -> web.Response:
    """Geraet umbenennen: {old, new}."""
    app: App = request.app["app"]
    d = await _json_or_empty(request)
    old = str(d.get("old") or "").strip()[:60]
    new = str(d.get("new") or "").strip()[:60]
    if not old or not new:
        return web.json_response({"ok": False, "error": "Alter und neuer Name nötig."}, status=400)
    return web.json_response(await dienste.geraete.device_rename(app, old, new))


async def api_device_delete(request: web.Request) -> web.Response:
    """Geraet loeschen: {name}."""
    app: App = request.app["app"]
    d = await _json_or_empty(request)
    name = str(d.get("name") or "").strip()[:60]
    if not name:
        return web.json_response({"ok": False, "error": "name fehlt"}, status=400)
    return web.json_response(await dienste.geraete.device_delete(app, name))


async def api_device_adblog(request: web.Request) -> web.Response:
    """Geraete-Log per adb als Textdatei: GET ?device=&ip= (nur lesend)."""
    app: App = request.app["app"]
    dev = str(request.query.get("device") or "").strip()
    if not dev:
        return web.json_response({"ok": False, "error": "device fehlt"}, status=400)
    res = await dienste.geraete.device_adblog(app, dev, str(request.query.get("ip") or ""))
    if not res.get("ok"):
        return web.json_response(res)
    name = "geraet-" + re.sub(r"[^A-Za-z0-9_-]+", "-", dev)[:40] + datetime.now().strftime("-%Y%m%d-%H%M") + ".log"
    return web.Response(text=res["text"], content_type="text/plain", charset="utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{name}"', **_NOCACHE})


async def api_kiosk_restart(request: web.Request) -> web.Response:
    """Panel per adb neu starten: POST {device, action: app|reboot, ip?}.
    app = Fully neu starten, reboot = Geraet neu starten."""
    app: App = request.app["app"]
    d = await _json_or_empty(request)
    dev = str(d.get("device") or request.query.get("device") or "").strip()
    action = "reboot" if str(d.get("action") or request.query.get("action") or "") == "reboot" else "app"
    if not dev:
        return web.json_response({"ok": False, "error": "device fehlt"}, status=400)
    return web.json_response(await dienste.geraete.kiosk_restart(app, dev, action, str(d.get("ip") or "")))


async def api_kiosk_fully(request: web.Request) -> web.Response:
    """Fully Kiosk per adb installieren/aktualisieren: POST {device, ip?}."""
    app: App = request.app["app"]
    d = await _json_or_empty(request)
    dev = str(d.get("device") or "").strip()
    return web.json_response(await dienste.geraete.fully_install(app, dev, str(d.get("ip") or "")))


async def api_kiosk_brightness(request: web.Request) -> web.Response:
    """Display-Helligkeit per adb: POST {device, ip?, value?} (value 1-255; ohne = nur lesen)."""
    app: App = request.app["app"]
    d = await _json_or_empty(request)
    v = d.get("value")
    if v is not None:
        try:
            v = int(v)
        except (TypeError, ValueError):
            return web.json_response({"ok": False, "error": "ungültiger Wert"}, status=400)
    return web.json_response(await dienste.geraete.device_brightness(app, str(d.get("device") or "").strip(), str(d.get("ip") or ""), v,
                                                         True if d.get("auto") is True else None))


async def api_kiosk_touchsound(request: web.Request) -> web.Response:
    """Android-Tipp-Toene per adb: POST {device, ip?, on?} (ohne on = nur lesen)."""
    app: App = request.app["app"]
    d = await _json_or_empty(request)
    on = d.get("on")
    return web.json_response(await dienste.geraete.device_touch_sound(app, str(d.get("device") or "").strip(), str(d.get("ip") or ""),
                                                          on if isinstance(on, bool) else None))


async def api_kiosk_fully_source(request: web.Request) -> web.Response:
    """GET: aktuelle Fully-Quelle. POST {url}: eigene Adresse setzen ("" = offizielle Seite)."""
    app: App = request.app["app"]
    if request.method == "POST":
        d = await _json_or_empty(request)
        url = str(d.get("url") or "").strip()
        if url and not re.match(r"^https?://[^\s]{4,500}$", url):
            return web.json_response({"ok": False, "error": "Adresse muss mit http:// oder https:// beginnen"}, status=400)
        cfg = _load_cfg()
        if url:
            cfg["fully"] = {"url": url}
        else:
            cfg.pop("fully", None)
        try:
            _write_cfg(cfg)
        except OSError as err:
            return web.json_response({"ok": False, "error": str(err)}, status=500)
    return web.json_response({"ok": True, **dienste.geraete.fully_source(app)})


async def api_kiosk_fully_upload(request: web.Request) -> web.Response:
    """Eigene Fully-APK hochladen (multipart, Feld 'file', max. 80 MB) bzw.
    mit ?delete=1 wieder entfernen. Die eigene Datei hat Vorrang vor jeder Adresse."""
    app: App = request.app["app"]
    dest = FULLY_DIR / FULLY_UPLOAD
    if request.query.get("delete"):
        dest.unlink(missing_ok=True)
        return web.json_response({"ok": True, **dienste.geraete.fully_source(app)})
    try:
        reader = await request.multipart()
    except Exception:
        return web.json_response({"ok": False, "error": "kein multipart/form-data"}, status=400)
    field = None
    async for part in reader:
        if part.name == "file":
            field = part
            break
    if field is None:
        return web.json_response({"ok": False, "error": "Keine Datei erhalten."}, status=400)
    FULLY_DIR.mkdir(parents=True, exist_ok=True)
    tmp = FULLY_DIR / (FULLY_UPLOAD + ".tmp")
    size, head = 0, b""
    try:
        with open(tmp, "wb") as f:
            while True:
                chunk = await field.read_chunk(262144)
                if not chunk:
                    break
                if not head:
                    head = chunk[:2]
                size += len(chunk)
                if size > FULLY_MAX_BYTES:
                    break
                f.write(chunk)
    except OSError as err:
        tmp.unlink(missing_ok=True)
        return web.json_response({"ok": False, "error": str(err)}, status=500)
    if size > FULLY_MAX_BYTES or head != b"PK":
        tmp.unlink(missing_ok=True)
        return web.json_response({"ok": False, "error": "keine gültige APK (max. 80 MB)"}, status=400)
    tmp.replace(dest)
    log.info("Eigene Fully-APK hochgeladen (%d KB)", size // 1024)
    return web.json_response({"ok": True, **dienste.geraete.fully_source(app)})


async def api_display(request: web.Request) -> web.Response:
    """Display der Panels schalten: ?on=1|0, optional ?panel= / ?device=.
    Wirkt auf Geraete mit Kiosk-App (Fully Kiosk), die die Visu offen haben;
    Linux-Panels mit Agent regeln das Display selbst. Auch aus Loxone nutzbar."""
    app: App = request.app["app"]
    d = await _json_or_empty(request)
    raw = d.get("on", request.query.get("on"))
    if isinstance(raw, bool):
        on = raw
    else:
        v = str(raw if raw is not None else "").strip().lower()
        if v in ("1", "true", "on", "an", "ein"):
            on = True
        elif v in ("0", "false", "off", "aus"):
            on = False
        else:
            return web.json_response({"ok": False, "error": "on=1|0 fehlt"}, status=400)
    panel, device = _push_filter(request, d)
    n = await verteilung._push(app, {"t": "display", "on": on}, panel, device)
    drivers = await dienste.geraete.display_drivers(app, on, device, panel)
    return web.json_response({"ok": True, "sent": n, "on": on, "drivers": drivers})


async def api_panel_launcher_version(request: web.Request) -> web.Response:
    """Launcher-Version am Panel vs. Update: POST {device, ip?}."""
    app: App = request.app["app"]
    d = await _json_or_empty(request)
    return web.json_response(await dienste.geraete.launcher_version(app, str(d.get("device") or "").strip(), str(d.get("ip") or "")))


async def api_panel_launcher(request: web.Request) -> web.Response:
    """LoxPanel-Launcher per adb auf ein Android-Panel installieren und
    einrichten: {ip, port?, server, panel?, device?}. device "shelly" (Shelly
    Wall Display, Standard) setzt den Launcher als Startbildschirm - die
    Shelly-Oberflaeche hat kein App-Menue. device "android" (andere Tablets,
    Testing) laesst den Startbildschirm in Ruhe; dort erscheint die App normal
    im App-Menue. `server` ist die Adresse, unter der
    die Panels diesen Server erreichen (z.B. "192.168.1.10:8098") - die kennt
    nur der Aufrufer (LoxBerry-Seite), nicht der Container selbst.

    Schritte: verbinden -> installieren -> als Startbildschirm setzen -> URL
    eintragen (startet Fully). Antwort mit Protokoll je Schritt. Fully Kiosk
    selbst ist kommerziell und wird nicht mitgeliefert - fehlt es, gibt es
    einen Hinweis."""
    d = await _json_or_empty(request)
    try:
        ip = str(ipaddress.ip_address(str(d.get("ip") or "").strip()))
        port = int(d.get("port") or 5555)
    except (ValueError, TypeError):
        return web.json_response({"ok": False, "error": "Ungültige IP-Adresse oder ungültiger Port"}, status=400)
    server = str(d.get("server") or "").strip()
    panel = str(d.get("panel") or "").strip()
    device = str(d.get("device") or "shelly").strip()
    if device not in ("shelly", "android"):
        return web.json_response({"ok": False, "error": "Unbekannter Gerätetyp"}, status=400)
    if not re.match(r"^[A-Za-z0-9.\-]{1,253}(:\d{1,5})?$", server):
        return web.json_response({"ok": False, "error": "Server-Adresse fehlt oder ist ungültig"}, status=400)
    if panel and not re.match(r"^[a-z0-9-]{1,60}$", panel):
        return web.json_response({"ok": False, "error": "Ungültige Panel-ID"}, status=400)
    if not 1 <= port <= 65535:
        return web.json_response({"ok": False, "error": "Ungültiger Port"}, status=400)
    if not shutil.which("adb"):
        return web.json_response({"ok": False, "error": "adb ist auf dem Server nicht installiert (Image neu bauen)"})
    if not LAUNCHER_APK.is_file():
        return web.json_response({"ok": False, "error": "Die TbViewer-App (APK) fehlt auf dem Server"})

    target = f"{ip}:{port}"
    app: App = request.app["app"]
    name = str(d.get("name") or "").strip()[:60]   # Geraetename -> erscheint unter Geraete
    # Shelly erkennen, auch wenn die Oberflaeche "android" schickt: bekannter Typ (Shelly) des Geraets
    # oder (unten) der Launcher ist am Geraet schon Startbildschirm. Nur Shelly bekommt den HOME-Alias.
    shelly = device == "shelly" or bool((DEVICE_MODELS.get((app.devices.get(name) or {}).get("model") or "") or {}).get("shelly"))
    display = d.get("display") if d.get("display") in ("tbview", "fully") else ""   # Anzeige; leer = unveraendert
    q = ([f"panel={panel}"] if panel else []) + ([f"device={quote(name)}"] if name else [])
    url = f"http://{server}/" + ("?" + "&".join(q) if q else "")
    steps: list[dict] = []

    def step(name: str, code: int, out: str, ok: bool | None = None) -> bool:
        ok = (code == 0) if ok is None else ok
        steps.append({"step": name, "ok": ok, "out": out[-400:]})
        return ok

    async with dienste.geraete._adb_lock:
        code, out = await dienste.geraete._adb("connect", target, timeout=15)
        # "connected to" / "already connected" - sonst (z.B. "failed to connect") Abbruch.
        if not step("Verbinden", code, out, ok=("connected" in out and "failed" not in out)):
            return web.json_response({"ok": False, "steps": steps,
                                      "error": _connect_err(out, "Gerät nicht erreichbar. Ist ADB über WLAN am Gerät eingeschaltet?")})
        code, out = await dienste.geraete._adb("-s", target, "get-state", timeout=10)
        if not step("Freigabe", code, out, ok=(out == "device")):
            return web.json_response({"ok": False, "steps": steps,
                                      "error": "adb nicht freigegeben. Tippe am Gerät bei „USB-Debugging zulassen?“ auf „Immer erlauben“ und versuche es noch einmal."})
        if not shelly:                       # war der Launcher bisher Startbildschirm? Dann ist es ein Shelly-Aufbau
            code, out = await dienste.geraete._adb("-s", target, "shell", "cmd", "package", "resolve-activity", "--brief",
                                   "-a", "android.intent.action.MAIN", "-c", "android.intent.category.HOME", timeout=15)
            shelly = code == 0 and f"{LAUNCHER_PKG}/" in out
        # Schon gleiche/neuere Version drauf? Dann Installieren ueberspringen.
        apk_ver = dienste.geraete._launcher_bundled_ver()   # 0 = unbekannt -> immer installieren
        code, out = await dienste.geraete._adb("-s", target, "shell", "dumpsys", "package", LAUNCHER_PKG, timeout=15)
        have_ver = dienste.geraete._launcher_ver_of(out) if code == 0 else 0
        if apk_ver and have_ver >= apk_ver:
            step("Installieren", 0, f"Version {have_ver} schon installiert - uebersprungen")
        else:
            code, out = await dienste.geraete._adb("-s", target, "install", "-r", str(LAUNCHER_APK), timeout=120)
            if not step("Installieren", code, out, ok=("Success" in out)):
                return web.json_response({"ok": False, "steps": steps, "error": "Installation fehlgeschlagen"})
        has_fully = False
        if display != "tbview":
            # Nutzungsstatistik erlauben: Launcher erkennt laufendes Fully und holt es
            # nur nach vorn statt neu zu laden. Fehlt das Recht, laedt er wie bisher.
            code, out = await dienste.geraete._adb("-s", target, "shell", "appops", "set", LAUNCHER_PKG,
                                   "GET_USAGE_STATS", "allow", timeout=10)
            step("Nutzungsstatistik", code, out or "erlaubt", ok=(code == 0 and "rror" not in out))
            # Fully Kiosk vorhanden? Nicht mitgeliefert (kommerziell) -> nur Hinweis.
            code, out = await dienste.geraete._adb("-s", target, "shell", "pm", "path", "de.ozerov.fully", timeout=10)
            has_fully = "package:" in out
            step("Fully Kiosk", 0, "installiert" if has_fully
                 else "fehlt - bitte von fully-kiosk.com installieren", ok=has_fully)
        if shelly:
            # Startbildschirm: schlaegt auf alten Android-Versionen fehl - dann
            # waehlt man ihn beim ersten Druck auf Home ("Immer"). Kein Abbruch.
            # HOME-Filter traegt .Home (auf Tablets schaltet die App sie selbst ab) ->
            # einschalten und als Startbildschirm setzen.
            await dienste.geraete._adb("-s", target, "shell", "pm", "enable", f"{LAUNCHER_PKG}/.Home", timeout=15)
            code, out = await dienste.geraete._adb("-s", target, "shell", "cmd", "package", "set-home-activity",
                                   f"{LAUNCHER_PKG}/.Home", timeout=15)
            step("Startbildschirm", code, out, ok=(code == 0 and "rror" not in out))
            # App neu starten, damit sie als Startbildschirm laeuft
            await dienste.geraete._adb("-s", target, "shell", "am", "force-stop", LAUNCHER_PKG, timeout=15)
        # URL speichern (startet dabei Fully). adb shell setzt die Argumente zu
        # einer Kommandozeile zusammen -> URL fuer die Shell am Panel quoten.
        code, out = await dienste.geraete._adb("-s", target, "shell",
                               f"am start -n {LAUNCHER_PKG}/.Main --es url {shlex.quote(url)}" + (f" --es mode {display}" if display else ""), timeout=15)
        if not step("Start-Adresse eintragen", code, out, ok=(code == 0 and "rror" not in out)):
            return web.json_response({"ok": False, "steps": steps, "error": "Start-Adresse konnte nicht gesetzt werden"})
    if display == "tbview" and name:   # Fully-Altlast zuruecksetzen (kein Fully-Neustart/-Nachtneustart mehr)
        cfg = app.devices.get(name)
        if isinstance(cfg, dict) and cfg.get("fully"):
            try:
                dienste.geraete._write_devices(app, {**app.devices, name: {k: v for k, v in cfg.items() if k != "fully"}})
            except Exception as err:
                log.warning("fully bei '%s' nicht zurueckgesetzt: %s", name, err)
    log.info("TbViewer auf %s eingerichtet (%s, %s, URL %s)", target, device, display or "Anzeige unveraendert", url)
    return web.json_response({"ok": True, "steps": steps, "url": url, "fully": has_fully, "display": display,
                              "version": max(apk_ver, have_ver)})


def _dev_unlocked(tok: str) -> bool:
    if not _admin_hash():
        return True
    exp = _DEV_UNLOCK.get(tok, 0)
    if exp > time.time():
        _DEV_UNLOCK[tok] = time.time() + DEV_UNLOCK_TTL
        return True
    _DEV_UNLOCK.pop(tok, None)
    return False


async def api_device_unlock(request: web.Request) -> web.Response:
    """Einstellungen am Geraet freischalten: {password} (ohne Config-Passwort immer ok);
    {lock: true} nimmt die Freigabe zurueck. Nur mit gueltigem Geraete-Token (Middleware)."""
    ds = request.get("devauth")
    if not ds:
        return web.json_response({"ok": False, "error": "Geräte-Kennung nötig"}, status=401)
    d = await _json_or_empty(request)
    if d.get("lock") is True:
        _DEV_UNLOCK.pop(ds["tok"], None)
        return web.json_response({"ok": True, "unlocked": False})
    h = _admin_hash()
    if not h:
        return web.json_response({"ok": True, "unlocked": True, "protected": False})
    key = ds["ip"] + "|" + ds["dev"]
    now = time.time()
    fails, until = _DEV_FAILS.get(key, (0, 0.0))
    if until > now:
        return web.json_response({"ok": False, "error": "Zu viele Versuche. Bitte warten.",
                                  "retry": int(until - now) + 1}, status=429)
    pw = str(d.get("password") or "")[:200]
    if not await asyncio.to_thread(_pw_ok, pw, h):
        fails += 1
        _DEV_FAILS[key] = (fails, now + (60 * 2 ** min(fails - 5, 4) if fails >= 5 else 0))
        if len(_DEV_FAILS) > 500:
            for k in [k for k, v in _DEV_FAILS.items() if v[1] < now][:250]:
                _DEV_FAILS.pop(k, None)
        await asyncio.sleep(1.0)                  # Raten bremsen
        return web.json_response({"ok": False, "error": "Passwort falsch"}, status=401)
    _DEV_FAILS.pop(key, None)
    _DEV_UNLOCK[ds["tok"]] = now + DEV_UNLOCK_TTL
    return web.json_response({"ok": True, "unlocked": True, "protected": True})
