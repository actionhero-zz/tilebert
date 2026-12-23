"""Geraete-Dienst: adb, Launcher-Versionen, Geraete-Logs (maskiert). Nur hier
haengt etwas an adb (darf spaeter fehlen, Android-Plan)."""
from __future__ import annotations

import asyncio
import contextlib
import ipaddress
import json
import os
import re
import shutil
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

import aiohttp
import seiten.modus
import verteilung
from gemeinsam import (
    _FULLY_APK_RE,
    _PERSONAL_MODELS,
    APP_VERSION,
    BASE_SOUND,
    DEVICE_MODELS,
    FULLY_MAX_BYTES,
    FULLY_PAGE,
    FULLY_UPLOAD,
    FX_BASE,
    FX_KEYS,
    KIOSKLAST_MAX,
    LAUNCHER_PKG,
    PREF_BASE,
    PREF_SOUNDS,
    SEC_ALARM_TYPES,
    _clean,
    _clean_prefs,
    _clean_scale,
    _connect_err,
    _intercom_config,
    _ua_parts,
    _ver_tuple,
    device_auto_name,
    guess_device_model,
    log,
    lies_bis,
)
from konfig import (
    ADB_HOME,
    DEVINFO_FILE,
    FULLY_DIR,
    KIOSKLAST_FILE,
    LAUNCHER_VERSION_FILE,
    _atomic_write,
    _load_cfg,
    _write_cfg,
)

# ---- Android-Panel einrichten (Shelly Wall Display u.a.) ----
_adb_lock = asyncio.Lock()   # adb-Server im Container nur einmal gleichzeitig benutzen


async def _adb(*args: str, timeout: float = 30) -> tuple[int, str]:
    """adb im Container ausfuehren -> (Returncode, Ausgabe). HOME zeigt auf das
    Config-Volume, dort legt adb seinen Schluessel (~/.android/adbkey) ab."""
    ADB_HOME.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "HOME": str(ADB_HOME)}
    try:
        proc = await asyncio.create_subprocess_exec(
            "adb", *args, env=env, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    except OSError as e:
        return 127, f"adb nicht startbar: {e}"
    try:
        out, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        return 124, f"Zeitueberschreitung nach {timeout:.0f}s"
    except BaseException:
        # Aufrufer abgebrochen (Seite zu, Server stoppt): adb nicht verwaist zuruecklassen
        with contextlib.suppress(ProcessLookupError):
            proc.kill()
        raise
    return proc.returncode or 0, out.decode("utf-8", "replace").strip()


def _launcher_bundled_name() -> str:
    """versionName der mitgelieferten Launcher-APK ("" = unbekannt, dann nie "veraltet")."""
    try:
        return LAUNCHER_VERSION_FILE.read_text().split()[1]    # 2. Zeile: versionName (build.sh)
    except (OSError, IndexError):
        return ""


def _launcher_bundled_ver() -> int:
    """versionCode der mitgelieferten Launcher-APK (0 = unbekannt)."""
    try:
        return int(LAUNCHER_VERSION_FILE.read_text().split()[0])
    except (OSError, ValueError):
        return 0

# Geraete-Log: logcat ohne Dauer-Rauschen (Shelly-Firmware "APP NOT YET STARTED" ~1/s,
# WLAN-Treiber), damit der Ausschnitt Stunden statt Minuten abdeckt; dazu ein Auszug
# nur mit Kiosk-/WebView-Zeilen (Seitenkonsole = Tag "chromium", "[INFO:CONSOLE").
_LOGCAT_LINES = 6000
_LOGCAT_NOISE = ("ShellyWallDisplay", "WifiVendorHal", "WifiHAL", "wificond", "chatty", "wpa_supplicant")
_LOGCAT_ALL = ("logcat -d -v time -t %d %s '*:V'"
               % (_LOGCAT_LINES, " ".join(f"'{t}:S'" for t in _LOGCAT_NOISE)))
_LOGCAT_APP = ("logcat -d -v time | grep -iE "
               "'chromium|CONSOLE|cr_|WebView|loxpanel|tilebert|tbview|ozerov|AndroidRuntime|FATAL|ANR in' "
               "| tail -n 2000")
# Schluessel, deren Wert ein Geraet identifiziert (getprop "[k]: [v]", settings "k=v",
# dumpsys "k: v"). Bewusst eng: Build-Kennungen wie ro.build.id bleiben lesbar.
_DEVLOG_ID_KEY = re.compile(
    r"(?i)(serial(no|_?number)?|stable_secret|android_id|advertising_id|imei|meid|iccid|imsi|"
    r"mac_?addr(ess)?|wifimac|wlan_?mac|eth_?mac|btmac|bt_?addr|bdaddr|bluetooth_address|"
    r"bluetooth_addr|cpuid|device_?id|hw_?id|chipid|cloud\.shelly\.(id|serial|mac|device|key))")
_DEVLOG_KV = re.compile(
    r"(?m)(\[(?P<k1>[^\]\n]{1,120})\]:\s*\[(?P<v1>[^\]\n]*)\])"         # getprop
    r"|(^\s*(?P<k2>[A-Za-z0-9_.\-]{2,80})\s*[=:]\s*(?P<v2>\S[^\n]{0,200}?)\s*$)")   # k=v / k: v
_DEVLOG_MAC = re.compile(r"(?i)(?<![0-9a-f:])(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}(?![0-9a-f:])")
_DEVLOG_MASK = "[geschwärzt]"


def _devlog_redact(text: str) -> str:
    """Geraetekennungen im Geraete-Log schwaerzen: Werte bekannter ID-Schluessel und
    jedes weitere Vorkommen dieser Werte im Text, dazu alle MAC-Adressen."""
    secrets_found: set[str] = set()

    def kv(m: re.Match) -> str:
        g = "v1" if m.group("k1") is not None else "v2"
        k = m.group("k1") if g == "v1" else m.group("k2")
        v = (m.group(g) or "").strip()
        if not k or not _DEVLOG_ID_KEY.search(k) or len(v) < 4 or v.startswith("/") \
                or v.lower() in ("unknown", "null", "00:00:00:00:00:00", "02:00:00:00:00:00"):
            return m.group(0)
        if len(v) >= 6:
            secrets_found.add(v)
        a, b = m.span(g)
        a0 = m.start(0)
        return m.group(0)[:a - a0] + _DEVLOG_MASK + m.group(0)[b - a0:]

    out = _DEVLOG_KV.sub(kv, text)
    for v in sorted(secrets_found, key=len, reverse=True):
        out = out.replace(v, _DEVLOG_MASK)
    return _DEVLOG_MAC.sub(lambda m: m.group(0) if m.group(0) in ("00:00:00:00:00:00", "02:00:00:00:00:00")
                           else "xx:xx:xx:xx:xx:xx", out)


def _launcher_ver_of(dumpsys: str) -> int:
    """versionCode aus "dumpsys package" (0 = nicht installiert)."""
    m = re.search(r"versionCode=(\d+)", dumpsys)
    return int(m.group(1)) if m else 0


def _launcher_name_of(dumpsys: str) -> str:
    """versionName aus "dumpsys package" ("" = unbekannt)."""
    m = re.search(r"versionName=([\w.\-+]+)", dumpsys)
    return m.group(1) if m else ""


# ---- Geraete (frueher App-Methoden) ----


def _dev_source_override(app, dev: str, kind: str):
    d = app.devices.get(dev) if dev else None
    src = ((d or {}).get("prefs") or {}).get("sources") if isinstance(d, dict) else None
    v = src.get(kind) if isinstance(src, dict) else None
    return v if isinstance(v, list) else None


def is_wall_device(app, dev: str) -> bool:
    """Wandgeraet/Tablet = alles ausser Handy und PC-Browser (Typ-Vorgabe 'persoenlich')."""
    d = app.devices.get(dev) if dev else None
    mk = (d or {}).get("model") if isinstance(d, dict) else ""
    mk = mk or ((device_summary(app, dev) or {}).get("guess") if dev else "") or ""
    return mk not in _PERSONAL_MODELS


def device_reach(app, dev: str, prof: dict | None, memo: dict | None = None) -> dict:
    """Trockenlauf fuer die Anzeige am Geraet: welche Bausteine erreichen es?
    {ring: [Namen], wake: [Namen], alarm: Anzahl, alarmNames: [Namen]}. Nur Anzeige."""
    memo = memo if memo is not None else {}
    # Bausteine einmal je memo nach Typ vorsortieren (Geraeteliste: sonst je Geraet 4x alle Controls)
    by = memo.get(("_typ",))
    if by is None:
        by = memo[("_typ",)] = {"Intercom": [], "AlarmClock": [], "sec": []}
        for u, c in app.controls.items():
            t = c.get("type")
            if t in ("Intercom", "AlarmClock"):
                by[t].append((u, c))
            if t in SEC_ALARM_TYPES:
                by["sec"].append((u, c))

    def names(typ, kind):
        return sorted(_clean(c.get("name")) for u, c in by[typ]
                      if app._wants(kind, dev, prof, u, memo))
    al = sorted(_clean(c.get("name")) for u, c in by["sec"] if app._wants("alarm", dev, prof, u, memo))
    return {"ring": names("Intercom", "ring"), "wake": names("AlarmClock", "wake"), "alarm": len(al),
            "alarmNames": al, "intercoms": len(by["Intercom"])}


def _has_agent(app, name: str) -> bool:
    """True, wenn zu einer Geraetekennung (?device=) ein Panel-Agent bekannt
    ist, der sich in den letzten 10 Minuten gemeldet hat. Dann schaltet der
    Agent das Display und startet Chromium neu; die Visu haelt sich mit
    eigener Abschaltung und eigenem Reload zurueck."""
    if not name:
        return False
    now = time.time()
    return any(a.get("name") == name and (now - a.get("ts", 0)) < 600
               for a in app.agents.values())


def device_list(app) -> dict:
    """Alle bekannten Anzeigegeraete, zusammengefuehrt ueber den Namen:
    Panel-Agenten (Announce), verbundene Browser (?device=) und die in
    panels.json konfigurierten Geraete (Betriebsmodus-Automatik). Browser
    ohne Kennung stehen getrennt unter `anonymous` (nach IP) und koennen
    aus den Einstellungen benannt werden (`/api/device/name`)."""
    now = time.time()
    devs: dict[str, dict] = {}

    def entry(name: str) -> dict:
        return devs.setdefault(name, {
            "name": name, "agent": None, "connections": 0, "online": False,
            "profile": "", "kiosk": "", "ip": "", "lastSeen": 0.0, "configured": False})

    for a in app.agents.values():
        if (now - a["ts"]) >= 600:
            continue
        e = entry(a["name"])
        e["agent"] = {"ip": a["ip"], "port": a["port"], "kiosk": a["kiosk"],
                      "panel": a["panel"], "online": (now - a["ts"]) < 60}
        e["ip"] = a["ip"]
        e["lastSeen"] = max(e["lastSeen"], a["ts"])
        e["online"] = e["online"] or e["agent"]["online"]
    anonymous = []
    for ws, info in list(app.conn_info.items()):
        prof = (app.conn_prof.get(ws) or {}).get("id", "")
        if not info.get("dev"):
            anonymous.append({"ip": info.get("ip", ""), "profile": prof,
                              "kiosk": info.get("kiosk", ""), "since": info.get("ts", 0)})
            continue
        e = entry(info["dev"])
        e["connections"] += 1
        e["online"] = True
        e["profile"] = prof
        e["kiosk"] = info.get("kiosk") or e["kiosk"]
        e["ip"] = e["ip"] or info.get("ip", "")
        e["lastSeen"] = max(e["lastSeen"], info.get("ts", 0))
    for name in app.devices:
        entry(name)["configured"] = True
    for name, t in list(app._dev_gone.items()):
        if name in devs and not devs[name]["online"]:
            devs[name]["lastSeen"] = max(devs[name]["lastSeen"], t)
    memo: dict = {}
    idx = _devinfo_index(app, devs)                # devinfo einmal statt je Geraet zweimal durchlaufen
    profs: dict = {}                               # aufgeloeste Profile je pid (gleich fuer alle Geraete)
    for e in devs.values():
        e["detected"] = device_summary(app, e["name"], idx)
        if not e["ip"] and e["detected"] and e["detected"].get("ip"):
            e["ip"] = e["detected"]["ip"]       # offline: letzte bekannte IP (auch aus der Sicherung)
            e["ipLast"] = True
        cfg = app.devices.get(e["name"]) if isinstance(app.devices.get(e["name"]), dict) else {}
        model = cfg.get("model") or ""
        e["kiosk_last"] = app.kiosk_last.get(e["name"], "")
        fully = e["kiosk"] == "fully" or (e["kiosk_last"] != "tbview" and bool(cfg.get("fully")))
        # Fully-Neustart nur, wenn das Geraet wirklich mit Fully laeuft
        fully_run = e["kiosk"] == "fully" or (e["kiosk"] != "tbview" and e["kiosk_last"] == "fully")
        e["model"] = model
        tbver = str(_tb_info(app, e["name"], idx).get("ver") or "")
        e["tbver"] = tbver                             # gemeldete TbViewer-Version (versionName)
        e["tbold"] = bool(tbver) and _ver_tuple(tbver) < _ver_tuple(_launcher_bundled_name())
        tbv = e["kiosk"] == "tbview" or (not e["kiosk"] and e["kiosk_last"] == "tbview")   # offline: zuletzt TbViewer
        e["type"] = "agent" if e["agent"] else ("tbview" if tbv else ("fully" if fully else "browser"))
        # Aktionen je Geraetetyp: Android -> adb; Fully nur wenn angegeben
        os_ = (DEVICE_MODELS.get(model) or {}).get("os")
        e["caps"] = ([c for c, ok in (("kioskrestart", os_ == "android" and fully_run),
                                      ("fullyinstall", os_ == "android"),
                                      ("brightness", os_ == "android"),
                                      ("reboot", os_ == "android")) if ok])
        if e["agent"] and not e["profile"]:
            e["profile"] = e["agent"]["panel"]
        pid = e["profile"] or cfg.get("prefs", {}).get("panel") if isinstance(cfg.get("prefs"), dict) else e["profile"]
        try:
            prof = profs.get(pid or None)
            if prof is None:
                prof = profs[pid or None] = app.resolve_profile(pid or None)
            e["reach"] = device_reach(app, e["name"], prof, memo)
        except Exception:
            log.exception("Reichweite fuer Geraet %s fehlgeschlagen", e["name"])
            e["reach"] = {"ring": [], "wake": [], "alarm": 0}
    anonymous.sort(key=lambda a: a["ip"])
    return {"devices": sorted(devs.values(), key=lambda e: e["name"].lower()),
            "anonymous": anonymous, "profiles": sorted(app.panels)}


async def display_drivers(app, on: bool, device: str = "", panel: str = "") -> list:
    """Display ueber die HTTP-Schnittstelle der Kiosk-App schalten (Fully
    Kiosk Remote Admin, WallPanel). Betroffen sind Geraete mit `display`-
    Treiber in panels.json: bei `device` genau dieses, bei `panel` die, die
    das Profil gerade zeigen, sonst alle. Liefert je Geraet ein Ergebnis."""
    showing = {}
    for ws, info in list(app.conn_info.items()):
        if info.get("dev"):
            showing[info["dev"]] = (app.conn_prof.get(ws) or {}).get("id", "")
    out = []
    for name, cfg in app.devices.items():
        disp = cfg.get("display") if isinstance(cfg, dict) else None
        if not disp:
            continue
        if device and name != device:
            continue
        if panel and not device and showing.get(name) != panel:
            continue
        out.append(await _drive_display(app, name, disp, on))
    return out


async def _drive_display(app, name: str, disp: dict, on: bool) -> dict:
    sess = app._drv_session
    if sess is None or sess.closed:
        sess = app._drv_session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=6))
    drv = disp.get("driver")
    res = {"device": name, "driver": drv, "on": on}
    pw = str(disp.get("password") or "")

    def von_gegenstelle(text: str) -> str:
        # Gibt die Gegenstelle die Anfrage wieder (Echo, Fehlerseite), stuende
        # das Kennwort im Klartext darin. Nur hier ersetzen: In selbst
        # gebildeten Meldungen ("Cannot connect to host h:port") verriete die
        # Ersetzung ueber den frei waehlbaren Port, ob er das Kennwort enthaelt.
        return text.replace(pw, "***") if pw else text
    try:
        if drv == "fully":
            # Fully Kiosk Browser, Remote Admin: GET /?cmd=screenOn|screenOff&password=...
            url = (f"http://{disp['host']}:{disp['port']}/?cmd="
                   f"{'screenOn' if on else 'screenOff'}&type=json"
                   f"&password={quote(str(disp.get('password') or ''), safe='')}")
            async with sess.get(url) as r:
                txt = (await r.text())[:300]
                ok = r.status == 200
                try:
                    j = json.loads(txt)
                    if isinstance(j, dict) and str(j.get("status", "")).lower() == "error":
                        ok, txt = False, str(j.get("statustext") or txt)
                except ValueError:
                    pass
        else:
            # WallPanel: POST /api/command {"wake": true|false}. false gibt nur
            # den Bildschirmschoner von WallPanel frei (eigene Abschaltzeit dort).
            url = f"http://{disp['host']}:{disp['port']}/api/command"
            async with sess.post(url, json={"wake": bool(on)}) as r:
                txt = (await r.text())[:300]
                ok = r.status == 200
        if not ok:
            res["error"] = f"HTTP {r.status}: {von_gegenstelle(txt)}".strip()
    except (aiohttp.ClientError, asyncio.TimeoutError, OSError, ValueError) as err:
        # ValueError: Host, den die Namensaufloesung nicht annimmt
        ok = False
        # Ohne die Adresse: InvalidURL und ClientResponseError nennen sie
        # ganz, bei Fully samt Kennwort.
        if isinstance(err, aiohttp.InvalidURL):
            res["error"] = f"ungültige Adresse {disp['host']}:{disp['port']}"
        elif isinstance(err, aiohttp.ClientResponseError):
            res["error"] = f"HTTP {err.status}: {von_gegenstelle(err.message)}"
        else:
            res["error"] = str(err) or err.__class__.__name__
    res["ok"] = ok
    if not ok:
        # Das Kennwort so, wie es verschickt wurde: aus einem Echo der
        # Anfrage oder einer Meldung mit der ganzen Adresse. Ersetzt den
        # ganzen Wert, das Ergebnis haengt also nicht vom Kennwort ab.
        res["error"] = re.sub(r"password=[^&\s]*", "password=***", res["error"])
        log.warning("Display-Treiber %s (%s): %s", name, drv, res["error"])
    return res


def _device_ip(app, device: str) -> str:
    """Letzte bekannte IP eines Geraets: offene Visu-Verbindung, sonst
    Display-Treiber oder Agent."""
    for info in app.conn_info.values():
        if info.get("dev") == device and info.get("ip"):
            return info["ip"]
    cfg = app.devices.get(device)
    disp = cfg.get("display") if isinstance(cfg, dict) else None
    if isinstance(disp, dict) and disp.get("host"):
        return str(disp["host"])
    for a in app.agents.values():
        if a.get("name") == device and a.get("ip"):
            return a["ip"]
    return device_last_ip(app, device)


def device_last_ip(app, device: str) -> str:
    """Zuletzt bekannte IP aus devinfo.json (ueberlebt Neustart und Sicherung/Wiederherstellung)."""
    best = None
    for e in app.devinfo.values():
        if isinstance(e, dict) and e.get("name") == device and e.get("ip") and (best is None or e.get("last", 0) > best.get("last", 0)):
            best = e
    return str(best["ip"]) if best else ""


def set_device_ip(app, device: str, ip: str) -> bool:
    """IP eines Geraets von Hand setzen (bei allen devinfo-Eintraegen des Namens); wirkt, solange das Geraet offline ist."""
    n = 0
    for e in app.devinfo.values():
        if isinstance(e, dict) and e.get("name") == device:
            e["ip"] = ip
            n += 1
    if n:
        _save_devinfo(app)
    return n > 0


def fully_source(app) -> dict:
    """Woher kommt die Fully-APK? Reihenfolge: eigene hochgeladene Datei >
    eigene Adresse (Download-Seite oder direkter .apk-Link) > offizielle
    Seite fully-kiosk.com. Dazu die zuletzt geladene Version."""
    cfg = _load_cfg().get("fully") or {}
    url = cfg.get("url") if isinstance(cfg, dict) else ""
    up = FULLY_DIR / FULLY_UPLOAD
    cached = sorted(FULLY_DIR.glob("Fully-Kiosk-Browser-v*.apk")) if FULLY_DIR.is_dir() else []
    return {
        "default": FULLY_PAGE,
        "url": url or "",
        "upload": ({"size": up.stat().st_size, "date": int(up.stat().st_mtime * 1000)} if up.is_file() else None),
        "cached": (cached[-1].name.replace("Fully-Kiosk-Browser-v", "").replace(".apk", "") if cached else ""),
        "mode": "upload" if up.is_file() else ("url" if url else "default"),
    }


async def _fully_apk(app) -> tuple[Path | None, str, str]:
    """Fully-Kiosk-APK bereitstellen -> (Datei, Version, Quelle) bzw.
    (None, Fehlertext, Quelle). Offizielle Seite: der Download-Link traegt die
    Version im Namen (".../Fully-Kiosk-Browser-v1.61.3.apk"), genommen wird
    die hoechste. Geladene Dateien bleiben liegen, bis eine neuere erscheint."""
    src = fully_source(app)
    FULLY_DIR.mkdir(parents=True, exist_ok=True)
    if src["mode"] == "upload":
        return FULLY_DIR / FULLY_UPLOAD, "eigene Datei", "Eigene hochgeladene Datei"
    page = src["url"] or FULLY_PAGE
    hint = (" - Verbindung des Servers prüfen und später erneut versuchen")
    sess = app._drv_session
    if sess is None or sess.closed:
        sess = app._drv_session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=6))
    hdr = {"User-Agent": "Mozilla/5.0 LoxPanel"}
    if re.search(r"\.apk(\?.*)?$", page, re.I):   # direkter Link
        url = page
        m = re.search(r"v?(\d+(?:\.\d+){1,3})", page.rsplit("/", 1)[-1])
        ver = m.group(1) if m else "unbekannt"
    else:
        try:
            async with sess.get(page, timeout=aiohttp.ClientTimeout(total=20), headers=hdr) as r:
                html = await r.text()
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as err:
            return None, f"Download-Seite nicht erreichbar ({err}){hint}", page
        links = {}
        for m in _FULLY_APK_RE.finditer(html):
            links[tuple(int(x) for x in m.group(2).split("."))] = (m.group(1), m.group(2))
        if not links:
            return None, "Kein Fully-Download-Link auf der Seite gefunden (Seite geändert?)" + hint, page
        url, ver = links[max(links)]
    f = FULLY_DIR / f"Fully-Kiosk-Browser-v{ver}.apk"
    if ver != "unbekannt" and f.is_file() and f.stat().st_size > 1_000_000:
        return f, ver, url
    try:
        async with sess.get(url, timeout=aiohttp.ClientTimeout(total=180), headers=hdr) as r:
            if r.status != 200:
                return None, f"Download fehlgeschlagen (HTTP {r.status}){hint}", url
            data = await lies_bis(r.content, FULLY_MAX_BYTES)
    except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as err:
        return None, f"Download fehlgeschlagen ({err}){hint}", url
    if len(data) > FULLY_MAX_BYTES or not data.startswith(b"PK"):
        return None, "Download ist keine gültige APK" + hint, url
    for old in FULLY_DIR.glob("Fully-Kiosk-Browser-v*.apk"):   # aeltere Versionen aufraeumen
        old.unlink(missing_ok=True)
    f.write_bytes(data)
    log.info("Fully Kiosk %s heruntergeladen von %s (%d KB)", ver, url, len(data) // 1024)
    return f, ver, url


async def fully_install(app, device: str, ip: str = "") -> dict:
    """Fully Kiosk Browser per adb auf ein Android-Panel installieren bzw.
    aktualisieren. Voraussetzung wie beim Launcher: adb ueber WLAN am Panel
    aktiv und diesem Server erlaubt."""
    ip = ip or _device_ip(app, device)
    try:
        ip = str(ipaddress.ip_address(ip.strip()))
    except (ValueError, AttributeError):
        return {"ok": False, "error": "IP-Adresse des Geräts unbekannt. Öffne das Panel einmal am Gerät."}
    if not shutil.which("adb"):
        return {"ok": False, "error": "adb ist auf dem Server nicht installiert"}
    apk, ver, src = await _fully_apk(app)
    if apk is None:
        return {"ok": False, "error": ver, "source": src}
    target = f"{ip}:5555"
    async with _adb_lock:
        code, out = await _adb("connect", target, timeout=15)
        if "connected" not in out or "failed" in out:
            return {"ok": False, "error": _connect_err(out, "Gerät per adb nicht erreichbar. Ist ADB über WLAN am Gerät eingeschaltet?")}
        code, out = await _adb("-s", target, "get-state", timeout=10)
        if out != "device":
            return {"ok": False, "error": "adb nicht freigegeben. Tippe am Gerät bei „USB-Debugging zulassen?“ auf „Immer erlauben“."}
        # -g: App-Rechte (Kamera, Mikrofon, Speicher ...) gleich erteilen; alte
        # Android-Versionen (< 6) kennen -g nicht -> ohne wiederholen.
        code, out = await _adb("-s", target, "install", "-r", "-g", str(apk), timeout=240)
        if "Success" not in out and ("-g" in out or "Unknown option" in out or "unknown option" in out):
            code, out = await _adb("-s", target, "install", "-r", str(apk), timeout=240)
    ok = "Success" in out
    log.info("Fully Kiosk %s auf %s (%s): %s", ver, device or ip, target, "ok" if ok else out[-200:])
    return {"ok": ok, "version": ver, "source": src,
            **({} if ok else {"error": "Installation fehlgeschlagen: " + out[-200:]})}


async def device_touch_sound(app, device: str, ip: str = "", on=None) -> dict:
    """Android-Tipp-Toene ("Toene bei Beruehrung", sound_effects_enabled) per
    adb lesen bzw. setzen. Sie klicken bei jedem Antippen eines Bedienelements."""
    ip = ip or _device_ip(app, device)
    try:
        ip = str(ipaddress.ip_address(ip.strip()))
    except (ValueError, AttributeError):
        return {"ok": False, "error": "IP-Adresse des Geräts unbekannt. Öffne das Panel einmal am Gerät."}
    if not shutil.which("adb"):
        return {"ok": False, "error": "adb ist auf dem Server nicht installiert"}
    target = f"{ip}:5555"
    async with _adb_lock:
        code, out = await _adb("connect", target, timeout=15)
        if "connected" not in out or "failed" in out:
            return {"ok": False, "error": _connect_err(out, "Gerät per adb nicht erreichbar. Ist ADB über WLAN am Gerät eingeschaltet?")}
        code, out = await _adb("-s", target, "get-state", timeout=10)
        if out != "device":
            return {"ok": False, "error": "adb nicht freigegeben. Tippe am Gerät bei „USB-Debugging zulassen?“ auf „Immer erlauben“."}
        if on is not None:
            code, out = await _adb("-s", target, "shell", "settings", "put", "system",
                                   "sound_effects_enabled", "1" if on else "0", timeout=10)
            if code != 0:
                return {"ok": False, "error": "Tipp-Töne nicht gesetzt: " + out[-200:]}
            log.info("Tipp-Toene %s (%s): %s", device or ip, target, "an" if on else "aus")
        code, out = await _adb("-s", target, "shell", "settings", "get", "system", "sound_effects_enabled", timeout=10)
    v = out.strip().splitlines()[-1] if out.strip() else ""
    return {"ok": True, "on": v != "0"}   # nicht gesetzt ("null") = Android-Standard an


async def device_brightness(app, device: str, ip: str = "", value=None, auto=None) -> dict:
    """Display-Helligkeit eines Android-Panels per adb lesen bzw. setzen.
    auto=True: das Geraet regelt selbst (screen_brightness_mode 1).
    value (1-255): fester Wert - schaltet die Automatik ab, sonst
    ueberschreibt Android den Wert gleich wieder. Ohne beides: nur lesen.
    Antwort: {value, auto}."""
    ip = ip or _device_ip(app, device)
    try:
        ip = str(ipaddress.ip_address(ip.strip()))
    except (ValueError, AttributeError):
        return {"ok": False, "error": "IP-Adresse des Geräts unbekannt. Öffne das Panel einmal am Gerät."}
    if not shutil.which("adb"):
        return {"ok": False, "error": "adb ist auf dem Server nicht installiert"}
    target = f"{ip}:5555"
    async with _adb_lock:
        code, out = await _adb("connect", target, timeout=15)
        if "connected" not in out or "failed" in out:
            return {"ok": False, "error": _connect_err(out, "Gerät per adb nicht erreichbar. Ist ADB über WLAN am Gerät eingeschaltet?")}
        code, out = await _adb("-s", target, "get-state", timeout=10)
        if out != "device":
            return {"ok": False, "error": "adb nicht freigegeben. Tippe am Gerät bei „USB-Debugging zulassen?“ auf „Immer erlauben“."}
        if auto is True:
            code, out = await _adb("-s", target, "shell", "settings", "put", "system", "screen_brightness_mode", "1", timeout=10)
            if code != 0:
                return {"ok": False, "error": "Automatik nicht gesetzt: " + out[-200:]}
            log.info("Helligkeit %s (%s) auf automatisch gestellt", device or ip, target)
        elif value is not None:
            v = max(1, min(255, int(value)))
            await _adb("-s", target, "shell", "settings", "put", "system", "screen_brightness_mode", "0", timeout=10)
            code, out = await _adb("-s", target, "shell", "settings", "put", "system", "screen_brightness", str(v), timeout=10)
            if code != 0:
                return {"ok": False, "error": "Helligkeit nicht gesetzt: " + out[-200:]}
            log.info("Helligkeit %s (%s) auf %d gesetzt", device or ip, target, v)
        code, out = await _adb("-s", target, "shell", "settings", "get", "system", "screen_brightness", timeout=10)
        _c, mode = await _adb("-s", target, "shell", "settings", "get", "system", "screen_brightness_mode", timeout=10)
    try:
        cur = int(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"ok": value is not None or auto is True,
                "error": None if (value is not None or auto is True) else "Helligkeit nicht lesbar"}
    return {"ok": True, "value": cur, "auto": mode.strip().endswith("1")}


async def kiosk_restart(app, device: str, action: str = "app", ip: str = "") -> dict:
    """Android-Panel per adb neu starten (ohne Fully-PLUS-Lizenz):
    action "app"    - Fully beenden und ueber den LoxPanel-Launcher (mit der
                      gespeicherten Panel-URL) neu starten,
    action "reboot" - ganzes Geraet neu starten (wenn das Display haengt).
    Voraussetzung: adb ueber WLAN am Panel aktiv und diesem Server erlaubt
    (einmalig bei der Einrichtung des Launchers bestaetigt)."""
    ip = ip or _device_ip(app, device)
    try:
        ip = str(ipaddress.ip_address(ip.strip()))
    except (ValueError, AttributeError):
        return {"ok": False, "error": "IP-Adresse des Geräts unbekannt. Öffne das Panel einmal am Gerät."}
    model = ((app.devices.get(device) or {}) if isinstance(app.devices.get(device), dict) else {}).get("model")
    if action == "reboot" and (DEVICE_MODELS.get(model) or {}).get("shelly"):
        # Shelly Wall Display: eigene lokale Schnittstelle (Shelly-RPC) -
        # klappt ohne adb; sonst weiter unten per adb.
        try:
            sess = app._drv_session
            if sess is None or sess.closed:
                sess = app._drv_session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=6))
            async with sess.get(f"http://{ip}/rpc/Shelly.Reboot") as r:
                if r.status == 200:
                    log.info("Shelly %s (%s) per Shelly-RPC neu gestartet", device, ip)
                    return {"ok": True, "via": "shelly"}
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError):
            pass
    if not shutil.which("adb"):
        return {"ok": False, "error": "adb ist auf dem Server nicht installiert"}
    target = f"{ip}:5555"
    async with _adb_lock:
        code, out = await _adb("connect", target, timeout=15)
        if "connected" not in out or "failed" in out:
            return {"ok": False, "error": _connect_err(out, "Gerät per adb nicht erreichbar. Ist ADB über WLAN am Gerät eingeschaltet?")}
        code, out = await _adb("-s", target, "get-state", timeout=10)
        if out != "device":
            return {"ok": False, "error": "adb nicht freigegeben. Tippe am Gerät bei „USB-Debugging zulassen?“ auf „Immer erlauben“."}
        if action == "reboot":
            code, out = await _adb("-s", target, "reboot", timeout=15)
            log.info("Geraet %s (%s) per adb neu gestartet: %s", device, target, out or code)
            return {"ok": code == 0, "via": "adb", **({} if code == 0 else {"error": out})}
        await _adb("-s", target, "shell", "am", "force-stop", "de.ozerov.fully", timeout=15)
        # Ueber den Launcher starten (oeffnet Fully mit der Panel-URL); fehlt er,
        # Fully direkt starten - es laedt dann seine eigene Start-URL.
        code, out = await _adb("-s", target, "shell", "am", "start", "-n", f"{LAUNCHER_PKG}/.Main", timeout=15)
        if code != 0 or "rror" in out:
            code, out = await _adb("-s", target, "shell", "monkey", "-p", "de.ozerov.fully",
                                   "-c", "android.intent.category.LAUNCHER", "1", timeout=15)
    ok = code == 0 and "rror" not in out
    log.info("Fully auf %s (%s) neu gestartet: %s", device, target, "ok" if ok else out)
    return {"ok": ok, "via": "adb", **({} if ok else {"error": out[-300:]})}


async def launcher_version(app, device: str, ip: str = "") -> dict:
    """Installierte LoxPanel-Launcher-Version per adb lesen (nur lesend) und
    mit der im Update mitgelieferten vergleichen -> {ok, installed, bundled}.
    installed 0 = nicht installiert."""
    ip = ip or _device_ip(app, device)
    try:
        ip = str(ipaddress.ip_address(ip.strip()))
    except (ValueError, AttributeError):
        return {"ok": False, "error": "IP-Adresse des Geräts unbekannt. Öffne das Panel einmal am Gerät."}
    if not shutil.which("adb"):
        return {"ok": False, "error": "adb ist auf dem Server nicht installiert"}
    target = f"{ip}:5555"
    async with _adb_lock:
        code, out = await _adb("connect", target, timeout=15)
        if "connected" not in out or "failed" in out:
            return {"ok": False, "error": _connect_err(out, "Gerät per adb nicht erreichbar")}
        code, out = await _adb("-s", target, "get-state", timeout=10)
        if out != "device":
            return {"ok": False, "error": "adb nicht freigegeben"}
        code, out = await _adb("-s", target, "shell", "dumpsys", "package", LAUNCHER_PKG, timeout=15)
    return {"ok": True, "installed": _launcher_ver_of(out) if code == 0 else 0,
            "installedName": _launcher_name_of(out) if code == 0 else "",
            "bundled": _launcher_bundled_ver()}


async def device_adblog(app, device: str, ip: str = "") -> dict:
    """Android-Geraet (Shelly, Tablet) per adb auslesen - NUR lesend: Sensoren (inkl.
    10 s Mitschnitt Naeherungssensor), Systemprotokoll, ANR-Eintraege ("isn't
    responding"), Speicher, CPU, Laufzeit. -> {ok, text|error}"""
    ip = ip or _device_ip(app, device)
    try:
        ip = str(ipaddress.ip_address(ip.strip()))
    except (ValueError, AttributeError):
        return {"ok": False, "error": "IP-Adresse des Geräts unbekannt. Öffne das Panel einmal am Gerät."}
    if not shutil.which("adb"):
        return {"ok": False, "error": "adb ist auf dem Server nicht installiert"}
    target = f"{ip}:5555"
    parts = [f"tilebert Geräte-Log · {device} ({ip}) · {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} · Version {APP_VERSION}"]
    # Naeherungssensor 10 s mitschneiden (gleich zu Beginn - die Config bittet
    # dann um Annaeherung): Roh-Eingaben per getevent im Hintergrund, parallel
    # jede Sekunde die Proximity-Zeilen aus dumpsys sensorservice.
    prox = ("echo '--- Eingabegeraete mit Abstand/Proximity (getevent -pl) ---'; "
            "getevent -pl 2>&1 | grep -iE 'add device|name:|ABS_DISTANCE|prox'; "
            "f=/data/local/tmp/loxpanel_getevent.txt; getevent -lt > $f 2>&1 & p=$!; "
            "i=0; while [ $i -lt 10 ]; do echo \"--- dumpsys sensorservice, Sekunde $i ---\"; "
            "dumpsys sensorservice | grep -iE -A6 'prox' | head -n 40; sleep 1; i=$((i+1)); done; "
            "kill $p 2>/dev/null; echo '--- getevent -lt (10 s, ohne SYN_REPORT) ---'; "
            "grep -v SYN_REPORT $f | head -n 400; rm -f $f")
    steps = [
        ("Sensoren: Näherungssensor 10 s Mitschnitt (Hand annähern und wegnehmen)", [prox]),
        ("Sensoren (Liste + letzte Werte, dumpsys sensorservice)", ["dumpsys", "sensorservice"]),
        ("Laufzeit", ["uptime"]),
        ("Android", ["getprop", "ro.build.display.id"]),
        ("Speicher", ["cat", "/proc/meminfo"]),
        ("Speicher je App", ["dumpsys", "meminfo", "-c"]),
        ("Speicher Kiosk-Browser (Fully)", ["dumpsys", "meminfo", "de.ozerov.fully"]),
        # Wer spielt Ton ab (Tipp-Toene, Klingel)? Abspiel-Verlauf je App + Einstellung
        ("Tipp-Töne (Android-Einstellung)", ["settings", "get", "system", "sound_effects_enabled"]),
        ("Audio (Abspiel-Verlauf je App)", ["dumpsys", "audio"]),
        # Herstellereigene Schalter finden (z.B. Shelly-Tippton am Android-Schalter vorbei)
        ("Einstellungen system", ["settings", "list", "system"]),
        ("Einstellungen global", ["settings", "list", "global"]),
        ("Einstellungen secure", ["settings", "list", "secure"]),
        ("Systemeigenschaften", ["getprop"]),
        ("CPU", ["dumpsys", "cpuinfo"]),
        ("Prozesse (top)", ["top", "-b", "-n", "1", "-m", "25"]),
        # Wakelocks, Display an/aus, Bildschirm-Timeout (wer haelt das Geraet wach?)
        ("Energie (dumpsys power: Wakelocks, Display)", ["dumpsys", "power"]),
        ("ANR / Abstürze (dropbox)", ["dumpsys", "dropbox", "--print", "system_server_anr",
                                     "system_app_anr", "data_app_anr", "system_app_crash", "data_app_crash"]),
        # Kiosk/WebView zuerst und ueber den ganzen Puffer: die Konsole der Seite steht
        # unter "chromium"/"cr_*", der Kiosk unter seinem Paketnamen
        ("Systemprotokoll Kiosk/WebView (logcat, gefiltert)", [_LOGCAT_APP]),
        # Rauschen der Shelly-Firmware (~1/s) und des WLAN-Treibers ausblenden, sonst
        # reichen 3000 Zeilen keine Stunde zurueck
        (f"Systemprotokoll (logcat, ohne Firmware-/WLAN-Rauschen, letzte {_LOGCAT_LINES} Zeilen)", [_LOGCAT_ALL]),
    ]
    async with _adb_lock:
        code, out = await _adb("connect", target, timeout=15)
        if "connected" not in out or "failed" in out:
            return {"ok": False, "error": _connect_err(out, "Gerät per adb nicht erreichbar. Ist ADB über WLAN am Gerät eingeschaltet?")}
        code, out = await _adb("-s", target, "get-state", timeout=10)
        if out != "device":
            return {"ok": False, "error": "adb nicht freigegeben. Tippe am Gerät bei „USB-Debugging zulassen?“ auf „Immer erlauben“."}
        for title, cmd in steps:
            code, out = await _adb("-s", target, "shell", *cmd, timeout=40)
            parts.append(f"\n===== {title} =====\n{out[-400000:] if out else '(leer)'}")
    log.info("Geräte-Log von %s (%s) geholt", device, ip)
    # Das Log landet u. U. im Forum: Geraetekennungen (Seriennummer, android_id,
    # MAC-Adressen, IPv6-Privacy-Secret ...) schwaerzen
    return {"ok": True, "text": _devlog_redact("\n".join(parts))}


async def _agent_start(app, agent: dict, profile: str) -> bool:
    """Startet den Kiosk eines Panel-Agenten mit einem Profil (Fernbefehl)."""
    url = f"http://{agent['ip']}:{agent['port']}/start"
    try:
        async with aiohttp.ClientSession() as s:
            async with s.post(url, json={"panel": profile},
                              timeout=aiohttp.ClientTimeout(total=8)) as r:
                return r.status == 200
    except Exception as err:
        log.warning("Agent %s Start(%s) fehlgeschlagen: %s",
                    agent.get("name"), profile, err)
        return False


def note_kiosk(app, dev: str, kiosk: str) -> None:
    """Kiosk-Typ eines Geraets beim Verbinden merken (nur bei Aenderung schreiben)."""
    if not dev or kiosk not in ("tbview", "fully"):
        return
    if app.kiosk_last.get(dev) == kiosk:          # unveraendert: nur ans Ende schieben (zuletzt gesehen), nicht schreiben
        app.kiosk_last[dev] = app.kiosk_last.pop(dev)
        return
    app.kiosk_last.pop(dev, None)
    app.kiosk_last[dev] = kiosk          # ans Ende = zuletzt gesehen
    while len(app.kiosk_last) > KIOSKLAST_MAX:
        del app.kiosk_last[next(iter(app.kiosk_last))]   # aeltesten raus
    _save_kiosk_last(app)


def _save_kiosk_last(app) -> None:
    try:
        _atomic_write(KIOSKLAST_FILE, json.dumps(app.kiosk_last, indent=1, ensure_ascii=False) + "\n")
    except OSError as err:
        log.warning("kiosk_last.json nicht geschrieben: %s", err)


def drop_kiosk_last(app, old: str, new: str = "") -> None:
    """Eintrag beim Loeschen (new leer) bzw. Umbenennen uebernehmen."""
    if old not in app.kiosk_last:
        return
    v = app.kiosk_last.pop(old)
    if new:
        app.kiosk_last[new] = v
    _save_kiosk_last(app)


def _save_devinfo(app) -> None:
    try:
        # ohne indent: der C-Encoder ist ~4x schneller (266 KB blockierten sonst ~40 ms den Event-Loop)
        _atomic_write(DEVINFO_FILE, json.dumps(app.devinfo, ensure_ascii=False) + "\n")
    except OSError as err:
        log.warning("devinfo.json nicht geschrieben: %s", err)


def devinfo_name(app, uid: str) -> str:
    """Gespeicherter Name zu einer Geraete-ID (falls schon erkannt)."""
    e = app.devinfo.get(uid) if uid else None
    return (e or {}).get("name", "") if isinstance(e, dict) else ""


def device_detect(app, uid: str, dev: str, info: dict, ip: str, srv: str = "") -> tuple[str, bool]:
    """Steckbrief eines Geraets verarbeiten. Liefert (Name, neu angelegt).
    Ohne Namen bekommt das Geraet einen Vorschlag (eindeutig gemacht); ist
    der Geraetetyp noch nicht gesetzt, wird er aus dem Steckbrief erkannt
    und mit seinen Vorgaben (Fully, Zoom ueber den Typ) eingetragen."""
    now = time.time()
    e = app.devinfo.get(uid) if isinstance(app.devinfo.get(uid), dict) else {}
    name = dev or e.get("name") or ""
    created = False
    if not name:
        # Uebernahme: genau ein schon angelegtes Geraet (z. B. frueher mit
        # ?device= benannt) ohne Steckbrief, gerade offline und vom selben Typ
        # -> das ist dieses Geraet; Name und Einstellungen bleiben.
        named = {v.get("name") for v in app.devinfo.values() if isinstance(v, dict)}
        online = {i.get("dev") for i in app.conn_info.values() if i.get("dev")}
        guess = guess_device_model(info)
        cand = [n for n, c in app.devices.items() if isinstance(c, dict) and n not in named
                and n not in online and guess != "other" and c.get("model") == guess]
        if len(cand) == 1:
            name = cand[0]
    if not name:
        base = device_auto_name(info)
        taken = set(app.devices) | {v.get("name") for v in app.devinfo.values() if isinstance(v, dict)}
        name, n = base, 2
        while name in taken:
            name, n = f"{base} {n}", n + 1
        created = True
    # "zuletzt gesehen" mind. taeglich speichern: sonst bliebe auf der Platte der
    # alte Stand und das Aufraeumen nach einem Neustart hielte aktive Geraete
    # fuer 90 Tage verschwunden und loeschte sie.
    srv = srv[:120] if re.match(r"^[A-Za-z0-9.\-\[\]:]{1,120}$", srv or "") else (e.get("srv") or "")
    changed = (e.get("name") != name or e.get("info") != info or e.get("ip") != ip
               or e.get("srv") != srv or now - (e.get("last") or 0) > 86400)
    # srv = Adresse (Host:Port), unter der das Geraet diesen Server zuletzt erreicht hat;
    # nach Umzug/Sicherung erkennt die Config daran, dass das Geraet die neue Adresse nicht kennt
    app.devinfo[uid] = {"name": name, "info": info, "ip": ip, "srv": srv,
                         "first": e.get("first") or now, "last": now}
    cfg = app.devices.get(name) if isinstance(app.devices.get(name), dict) else None
    if cfg is None or not cfg.get("model"):
        model = guess_device_model(info)
        ncfg = dict(cfg or {"auto": True, "modes": {}})
        ncfg["model"] = model
        if info.get("fully") and DEVICE_MODELS[model]["os"] == "android":
            ncfg["fully"] = True
        devs = dict(app.devices)
        devs[name] = ncfg
        try:
            _write_devices(app, devs)
            log.info("Geraet erkannt: '%s' -> %s", name, model)
        except Exception as err:
            log.warning("Geraet '%s' nicht gespeichert: %s", name, err)
        created = created or cfg is None
    if changed or created:
        _save_devinfo(app)
    return name, created


async def device_rename(app, old: str, new: str) -> dict:
    """Geraet umbenennen: Einstellungen und Steckbriefe ziehen mit; verbundene
    Visu bekommt den neuen Namen (merkt ihn sich, verbindet neu)."""
    if not new or new == old:
        return {"ok": False, "error": "Der neue Name fehlt."}
    if new in app.devices or any(isinstance(e, dict) and e.get("name") == new for e in app.devinfo.values()):
        return {"ok": False, "error": "Dieser Name ist schon vergeben."}
    devs = {(new if k == old else k): v for k, v in app.devices.items()}
    n_info = 0
    for e in app.devinfo.values():
        if isinstance(e, dict) and e.get("name") == old:
            e["name"] = new
            n_info += 1
    if old in app.devices:
        _write_devices(app, devs)
    if n_info:
        _save_devinfo(app)
    drop_kiosk_last(app, old, new)
    _ring_targets_rename(app, old, new)
    n = await verteilung._push(app, {"t": "setdevice", "name": new}, "", old)
    log.info("Geraet umbenannt: '%s' -> '%s' (%d verbunden)", old, new, n)
    return {"ok": old in devs or new in devs or n_info > 0 or n > 0, "online": n}


def _ring_targets_rename(app, old: str, new: str = "") -> None:
    """Gerätename in intercom[*].ringTargets mitziehen (new) bzw. entfernen (leer)."""
    try:
        cfg = _load_cfg()
        ic = cfg.get("intercom")
        hit = False
        for e in (ic.values() if isinstance(ic, dict) else []):
            rt = e.get("ringTargets") if isinstance(e, dict) else None
            if isinstance(rt, list) and old in rt:
                e["ringTargets"] = sorted({(new if n == old else n) for n in rt} - {""})
                hit = True
        if hit:
            _write_cfg(cfg)
            app.intercom_cfg = _intercom_config()
    except Exception:
        log.exception("ringTargets fuer Geraet %s nicht nachgezogen", old)


async def device_delete(app, name: str) -> dict:
    """Geraet vergessen: Einstellungen und Steckbriefe. Ist es gerade
    verbunden, vergisst es seinen Namen und meldet sich neu an."""
    devs = {k: v for k, v in app.devices.items() if k != name}
    had = name in app.devices
    uids = [u for u, e in app.devinfo.items() if isinstance(e, dict) and e.get("name") == name]
    for u in uids:
        del app.devinfo[u]
    if had:
        _write_devices(app, devs)
    if uids:
        _save_devinfo(app)
    drop_kiosk_last(app, name)
    _ring_targets_rename(app, name, "")
    n = await verteilung._push(app, {"t": "forget"}, "", name)
    log.info("Geraet geloescht: '%s' (%d Steckbrief(e), %d verbunden)", name, len(uids), n)
    return {"ok": had or bool(uids) or n > 0, "online": n}


def _devinfo_index(app, names) -> dict:
    """name -> (uid, juengster devinfo-Eintrag) fuer die angefragten Namen; gleiche Auswahl
    wie device_summary/_tb_info, aber EIN Durchlauf (Geraeteliste: sonst Geraete x devinfo)."""
    idx: dict = {}
    for uid, e in app.devinfo.items():
        if isinstance(e, dict) and isinstance(e.get("name"), str) and e["name"] in names:
            b = idx.get(e["name"])
            if b is None or e.get("last", 0) > b[1].get("last", 0):
                idx[e.get("name")] = (uid, e)
    return idx


def device_summary(app, name: str, idx: dict | None = None) -> dict | None:
    """Erkannte Eigenschaften eines Geraets fuer die Geraeteliste (idx: _devinfo_index)."""
    best = None
    if idx is not None:
        best = idx.get(name)
    else:
        for uid, e in app.devinfo.items():
            if isinstance(e, dict) and e.get("name") == name and (best is None or e.get("last", 0) > best[1].get("last", 0)):
                best = (uid, e)
    if not best:
        return None
    uid, e = best
    i = e.get("info") or {}
    osn, br = _ua_parts(i)
    f = i.get("fully") or {}
    hw = " ".join(x for x in (f.get("manuf"), f.get("model") or i.get("model")) if x)
    scr = ""
    if i.get("sw") and i.get("sh"):
        scr = f"{i['sw']}×{i['sh']}" + (f" @{i['dpr']:g}x" if i.get("dpr") and i["dpr"] != 1 else "")
    return {"uid": uid, "os": osn, "browser": br, "hw": hw, "screen": scr,
            "view": f"{i['vw']}×{i['vh']}" if i.get("vw") else "",
            "cores": i.get("cores"), "mem": i.get("mem"), "touch": bool(i.get("touch")),
            "mac": f.get("mac", ""), "pwa": bool(i.get("pwa")), "ip": e.get("ip", ""), "srv": e.get("srv", ""),
            "first": e.get("first"), "last": e.get("last"), "guess": guess_device_model(i)}


def effective_scale(app, dev: str) -> str | float:
    """Wirksame Skalierung eines Geraets: eigene Einstellung, sonst die
    Vorgabe seines Geraetetyps (Tablet/iPad: auto), sonst aus."""
    d = app.devices.get(dev) if dev else None
    if not isinstance(d, dict):
        return "off"
    sc = _clean_scale(d.get("scale"))
    if sc is not None:
        return sc
    return (DEVICE_MODELS.get(d.get("model") or "") or {}).get("scale", "off")


def _tb_info(app, name: str, idx: dict | None = None) -> dict:
    """Zuletzt gemeldete TbViewer-Angaben (getDeviceInfo) eines Geraets."""
    best = None
    if idx is not None:
        best = (idx.get(name) or (None, None))[1]
        return ((best or {}).get("info") or {}).get("tbview") or {}
    for e in app.devinfo.values():
        if isinstance(e, dict) and e.get("name") == name and (best is None or e.get("last", 0) > best.get("last", 0)):
            best = e
    return ((best or {}).get("info") or {}).get("tbview") or {}


def device_caps(app, name: str) -> dict:
    """Zuletzt gemeldete Faehigkeiten eines Geraets (TbViewer getDeviceInfo):
    {prox, light} als bool (unbekannt = Schluessel fehlt) und win = TbViewer kann die
    Fensterhelligkeit setzen (auch ohne Lichtsensor)."""
    tb = _tb_info(app, name)
    c = {k: tb[k] for k in ("prox", "light") if isinstance(tb.get(k), bool)}
    if app.kiosk_last.get(name) == "tbview":
        c["win"] = True
    return c


def _type_defaults(app, dev: str, d: dict) -> dict:
    """Typ-Vorgabe eines Geraets (DEVICE_MODELS[..]["defaults"]); ohne gewaehlten Typ der
    erkannte (Steckbrief), Tablet je nach Sensor (caps) bzw. Browser statt TbViewer."""
    mk = d.get("model") or ((device_summary(app, dev) or {}).get("guess") if dev else "") or ""
    m = DEVICE_MODELS.get(mk) or {}
    td = dict(m.get("defaults") or {})
    cp = device_caps(app, dev)
    if m.get("defaults_sensor") and (cp.get("prox") or cp.get("light")):
        td.update(m["defaults_sensor"])
    if m.get("defaults_browser") and app.kiosk_last.get(dev) != "tbview":
        for k, v in m["defaults_browser"].items():
            td[k] = ({**(td.get("sound") or {}), **v} if k == "sound" else v)
        td.pop("autoBright", None); td.pop("brightFix", None)
    if app.kiosk_last.get(dev) not in ("tbview", "fully"):
        td.pop("autoBright", None); td.pop("brightFix", None)   # Browser: Helligkeit bleibt beim System
    return td


def effective_prefs(app, dev: str, pid: str | None, ignore_dev: bool = False) -> dict:
    """Wirksame Geraete-Einstellungen: {"v": {...}, "src": {schluessel: standard|geaendert}}.
    Geraet -> Typ-Vorgabe (wo definiert) -> Panel -> Global -> fest."""
    d = app.devices.get(dev) if dev else None
    d = d if isinstance(d, dict) else {}
    p = d.get("prefs") if isinstance(d.get("prefs"), dict) and not ignore_dev else {}
    td = _type_defaults(app, dev, d)
    dp = seiten.modus.panel_dpms(app, pid)
    base = {**PREF_BASE, **FX_BASE}
    if not dev:                                    # Browser ohne Kennung: Panel-Werte wie bisher
        night, sens = seiten.modus.panel_night(app, pid), seiten.modus.panel_sensors(app, pid)
        base.update({"nightDim": night["dim"], "prox": sens["prox"] != "off", "autoBright": sens["auto"],
                     "brightMin": sens["min"], "brightMax": sens["max"]})
    v: dict = {"sound": {}}
    src: dict = {}
    for k in PREF_SOUNDS:
        if k in (p.get("sound") or {}):
            v["sound"][k], src["sound." + k] = p["sound"][k], "geändert"
        else:
            v["sound"][k] = (td.get("sound") or {}).get(k, BASE_SOUND[k])
            src["sound." + k] = "standard"

    def pick(key):
        if key in p:
            src[key] = "geändert"
            return p[key]
        src[key] = "standard"
        return td[key] if key in td else base[key]

    v["nightDim"] = pick("nightDim")
    v["dpmsOff"] = dp if dp is not None else 0     # nur am Panel
    src["dpmsOff"] = "standard"
    v["prox"] = pick("prox")
    v["autoBright"] = pick("autoBright")
    v["brightMin"] = pick("brightMin")
    v["brightMax"] = max(v["brightMin"], pick("brightMax"))
    v["brightFix"] = pick("brightFix")
    v["panel"] = p.get("panel", "")
    src["panel"] = "geändert" if p.get("panel") else "standard"
    for k in FX_KEYS:                              # Effekte (Animation, Kontrast ...)
        v[k] = pick(k)
    return {"v": v, "src": src}


def _fx_mig_init(app) -> set:
    """Einmalig beim ersten Start mit Effekten je Geraet (Marke `fxMig` in der Config): die
    bis dahin bekannten Geraete merken. Nur sie uebernehmen beim naechsten Verbinden die alten
    Panel-/Global-Effekte (migrate_fx); spaeter neue Geraete starten mit der Typ-Vorgabe."""
    try:
        cfg = _load_cfg()
        if isinstance(cfg.get("fxMig"), list):
            return {n for n in cfg["fxMig"] if isinstance(n, str)}
        names = {n for n in app.devices if isinstance(n, str)}
        names |= {e.get("name") for e in app.devinfo.values() if isinstance(e, dict) and isinstance(e.get("name"), str)}
        names = {n for n in names if n and not (app.devices.get(n) or {}).get("fxm")}
        cfg["fxMig"] = sorted(names)
        _write_cfg(cfg)
        return names
    except Exception:
        log.exception("Effekte-Migration: Start fehlgeschlagen")
        return set()


def _fx_mig_done(app, dev: str) -> None:
    app._fx_pending.discard(dev)
    try:
        cfg = _load_cfg()
        cfg["fxMig"] = sorted(app._fx_pending)
        _write_cfg(cfg)
    except Exception as err:
        log.warning("Effekte-Migration: Merker nicht gespeichert: %s", err)


def migrate_fx(app, dev: str, pid: str | None) -> None:
    """Einmalig je Geraet (Marke `fxm`): Effekte, die bisher global oder am Panel standen
    (ui.motion/contrast/sceneLight/bigValues/iconAnim), auf das Geraet uebertragen, das
    dieses Panel zeigt. Gleich der Typ-Vorgabe -> nichts speichern. Danach zaehlt nur das Geraet."""
    if not dev or dev not in getattr(app, "_fx_pending", ()):
        return
    cfg = app.devices.get(dev)
    if isinstance(cfg, dict) and cfg.get("fxm"):
        _fx_mig_done(app, dev)
        return
    cfg = cfg if isinstance(cfg, dict) else {}
    ui = {**app.theme.get("ui", {}), **((app.panels.get(pid or "") or app.panels.get("default") or {}).get("ui") or {})}
    old: dict = {}
    if ui.get("motion") in ("off", "mid", "full"):
        old["motion"] = ui["motion"]
    if ui.get("contrast") in ("on", "off"):
        old["contrast"] = ui["contrast"] == "on"
    if ui.get("sceneLight") in ("on", "off"):
        old["sceneLight"] = ui["sceneLight"] == "on"
    if ui.get("bigValues") in (True, "on", "off"):
        old["bigValues"] = ui["bigValues"] in (True, "on")
    if ui.get("iconAnim") in ("on", "off"):
        old["iconAnim"] = ui["iconAnim"] == "on"
    std = effective_prefs(app, dev, pid, True)["v"]
    have = cfg.get("prefs") or {}
    mig = {k: v for k, v in old.items() if k not in have and std.get(k) != v}
    if not mig and not cfg:
        _fx_mig_done(app, dev)
        return
    ent = dict(cfg) if cfg else {"auto": True, "modes": {}}
    ent["fxm"] = True
    pr = _clean_prefs({**have, **mig}, set(app.panels))
    if pr:
        ent["prefs"] = pr
    try:
        devs = dict(app.devices)
        devs[dev] = ent
        _write_devices(app, devs)
        _fx_mig_done(app, dev)
        log.info("Geraet %s: Effekte uebernommen: %s", dev, ", ".join(mig) or "-")
    except Exception as err:
        log.warning("Effekte von %s nicht uebernommen: %s", dev, err)


def fx_of(app, dev: str, pid: str | None) -> dict:
    """Wirksame Effekte eines Geraets fuer das Panel (Browser ohne Kennung: Standard)."""
    v = effective_prefs(app, dev, pid)["v"]
    return {k: v[k] for k in FX_KEYS}


def migrate_panel_prefs(app, dev: str, pid: str | None) -> None:
    """Einmalig je Geraet (Marke `pm`): Abdunkeln, Praesenz und Helligkeit, die bisher am
    Panel standen, auf das Geraet uebertragen, das dieses Panel zeigt und dafuer keinen
    eigenen Wert hat. Typ-Vorgaben (Handy/PC) gehen vor. Danach gelten sie nur noch am Geraet."""
    if not dev or not pid:
        return
    cfg = app.devices.get(dev)
    if isinstance(cfg, dict) and cfg.get("pm"):
        return
    cfg = cfg if isinstance(cfg, dict) else {}
    ui = {**app.theme.get("ui", {}), **((app.panels.get(pid) or {}).get("ui") or {})}
    mk = cfg.get("model") or ((device_summary(app, dev) or {}).get("guess")) or ""
    td = (DEVICE_MODELS.get(mk) or {}).get("defaults") or {} if mk in ("phone", "other") else {}   # Handy/PC: Typ-Vorgabe geht vor
    have = cfg.get("prefs") or {}
    mig: dict = {}
    # nightDim wird bewusst NICHT uebernommen: das alte Panel-Abdunkeln war eine Staerke auf
    # die Auto-Helligkeit, jetzt ist es die Rest-Helligkeit nachts (andere Bedeutung) -> Typ-Standard
    if ui.get("prox") == "off":
        mig["prox"] = False
    if ui.get("autoBright") is False:
        mig["autoBright"] = False
    for k in ("brightMin", "brightMax"):
        if isinstance(ui.get(k), (int, float)):
            mig[k] = ui[k]
    mig = {k: v for k, v in mig.items() if k not in have and k not in td}
    if not mig and not cfg:
        return
    ent = dict(cfg) if cfg else {"auto": True, "modes": {}}
    ent["pm"] = True
    pr = _clean_prefs({**have, **mig}, set(app.panels))
    if pr:
        ent["prefs"] = pr
    try:
        devs = dict(app.devices)
        devs[dev] = ent
        _write_devices(app, devs)
        log.info("Geraet %s: Panel-Werte uebernommen: %s", dev, ", ".join(mig) or "-")
    except Exception as err:
        log.warning("Panel-Werte von %s nicht uebernommen: %s", dev, err)


def migrate_ring_targets(app) -> None:
    """Einmalig (Marke `ringMig` in der Config): Handy/PC, die Klingel ausdruecklich an
    haben (prefs.sound.ring === true), in ringTargets aller Tuerstationen aufnehmen.
    Aus "walls" (Eintrag fehlt) wird "Wandgeraete + dieses Geraet". Erst wenn die
    Bausteine bekannt sind; danach nie wieder (Aenderungen macht der Nutzer in der Config)."""
    if getattr(app, "_ring_mig", False) or not app.controls:
        return
    app._ring_mig = True
    try:
        cfg = _load_cfg()
        if cfg.get("ringMig"):
            return
        pers = sorted(n for n, e in app.devices.items() if isinstance(e, dict)
                      and ((e.get("prefs") or {}).get("sound") or {}).get("ring") is True
                      and not is_wall_device(app, n))
        cfg["ringMig"] = True
        if pers:
            known = set(app.devices) | {x.get("name") for x in app.devinfo.values() if isinstance(x, dict)}
            walls = sorted(n for n in known if n and is_wall_device(app, n))
            ic = dict(cfg.get("intercom") or {})
            for u, c in app.controls.items():
                if c.get("type") != "Intercom":
                    continue
                cur = ic.get(u)
                cur = dict(cur) if isinstance(cur, dict) else ({"url": cur} if isinstance(cur, str) else {})
                rt = cur.get("ringTargets")
                cur["ringTargets"] = sorted(set(rt if isinstance(rt, list) else walls) | set(pers))
                ic[u] = cur
            cfg["intercom"] = ic
            log.info("Klingel-Migration: %s in ringTargets aufgenommen", ", ".join(pers))
        _write_cfg(cfg)
        app.intercom_cfg = _intercom_config()
    except Exception:
        log.exception("Klingel-Migration fehlgeschlagen")


def prefs_msg(app, dev: str, pid: str | None) -> dict:
    """Teil der theme-/prefs-Nachricht ans Panel: wirksame Werte."""
    e = effective_prefs(app, dev, pid)
    v = e["v"]
    sens = seiten.modus.panel_sensors(app, pid)
    return {"prefs": {"sound": v["sound"], "chg": [k for k, s in e["src"].items() if s == "geändert"],
                      "caps": device_caps(app, dev) if dev else {}},
            "night": {**seiten.modus.panel_night(app, pid), "dim": min(90, v["nightDim"])},
            "sensors": {**sens, "prox": "wake" if v["prox"] else "off", "auto": bool(v["autoBright"]),
                        "min": v["brightMin"], "max": v["brightMax"], "fix": v["brightFix"]},
            "dpmsOff": v["dpmsOff"], "fx": {k: v[k] for k in FX_KEYS}}


async def prefs_push(app, dev: str) -> int:
    """Geaenderte Einstellungen live an die Panels des Geraets (ohne Neuladen)."""
    n = 0
    for ws in [w for w in list(app.conn_prof) if app.conn_dev.get(w) == dev]:
        pid = (app.conn_prof.get(ws) or {}).get("id")
        m = prefs_msg(app, dev, pid)
        prof = app.conn_prof.get(ws)
        if isinstance(prof, dict) and prof.get("bigValues") != m["fx"]["bigValues"]:
            prof["bigValues"] = m["fx"]["bigValues"]   # Werte gross: Kacheln neu aufbauen
            app._dirty = True
        n += await verteilung._send_all(app, [ws], {"t": "prefs", "prefs": m["prefs"], "night": m["night"],
                                         "sensors": m["sensors"], "dpmsOff": m["dpmsOff"], "fx": m["fx"]})
    return n


def _write_devices(app, devices: dict) -> None:
    # Erst schreiben, dann uebernehmen: scheitert das Schreiben, laeuft der
    # Server mit dem Stand der Datei weiter
    app._persist_panels_file(app.panels, devices)
    app.devices = devices


def _devices_export(devices: dict) -> dict:
    """Geraete fuer den Konfigurator (/api/meta, Antwort von POST
    /api/devices): das Display-Kennwort nur als hasPass, wie Miniserver
    und Kamera in /api/settings. Leer zurueck heisst es "unveraendert"
    (api_save_devices)."""
    out = {}
    for name, e in devices.items():
        if isinstance(e, dict) and isinstance(e.get("display"), dict):
            disp = {k: v for k, v in e["display"].items() if str(k).lower() not in ("pass", "password")}
            e = {**e, "display": {**disp, "hasPass": bool(e["display"].get("password"))}}
        out[name] = e
    return out
