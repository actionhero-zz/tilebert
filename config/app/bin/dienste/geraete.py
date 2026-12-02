"""Geraete-Dienst: adb, Launcher-Versionen, Geraete-Logs (maskiert). Nur hier
haengt etwas an adb (darf spaeter fehlen, Android-Plan)."""
from __future__ import annotations

import asyncio
import contextlib
import os
import re

from konfig import ADB_HOME, LAUNCHER_VERSION_FILE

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
