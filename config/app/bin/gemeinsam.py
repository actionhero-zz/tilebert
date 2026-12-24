"""Gemeinsame Konstanten und reine Helfer des Servers (Typen, Geraetemodelle, Tabs, Raster,
Statistik, Formatieren, Pruefen). Haengt nur von der Standardbibliothek, loxone_* und konfig ab,
nie von webvisu (App)."""
from __future__ import annotations

import calendar
import functools
import json
import logging
import math
import os
import re
from urllib.parse import quote
import time
from datetime import datetime
from pathlib import Path

import aiohttp
from adapters import JalousieAdapter, LightControllerV2Adapter
from aiohttp import web
from konfig import (
    _APPDIR,
    _CFGDIR,
    _MSICONS_FILE,
    BG_DIR,
    DIAG_FILE,
    LOXLIB_DIR,
    PUSHLOG_FILE,
    SOUNDS_DIR,
    _load_cfg,
    seite_stand,
)

# Raumregelung (IRCv2): Dauer eines Eco/Komfort-Overrides aus dem Panel (override/<modus>/<bis>)
IRC_OVERRIDE_S = 3600
# Zeitbasis des Miniservers. Loxone-Zeiten "Sekunden seit 2009" sind je nach Feld
# Ortszeit des Miniservers (Doku: Statistik "local Miniserver-time") oder UTC. Die
# Ortszeit kommt NICHT aus der Container-Uhr, sondern aus dem UTC-Abstand im globalen
# State miniserverTime ("2017-07-03 13:01:36 +02:00:00", aktualisiert bei
# Sommerzeitwechsel). Solange er fehlt: Container-Zeitzone wie bisher.
_EPOCH_2009 = 1230768000          # 1.1.2009 00:00 als Unix-Zeit (Wanduhr-Basis)
# Basis fuer IRCv2 override/<modus>/<until>: "local" (Ortszeit) oder "utc". Die Doku
# nennt keine Zone; korrigiert wird per Selbstkalibrierung an overrideEntries.start.
# Startwert "utc": am echten Miniserver (17.1) dreimal so gelernt. Das Gelernte wird je
# Miniserver in ms_state.json gemerkt (_irc_base_load/_irc_base_store), damit nach
# einem Neustart nicht wieder der erste Override mit falscher Endzeit rausgeht.
_IRC_BASE_DEFAULT = "utc"
_MSTIME_RE = re.compile(r"([+-])(\d{1,2}):(\d{2})(?::(\d{2}))?\s*$")
log = logging.getLogger("loxpanel.webvisu")
# Vom Docker-Image ausgefuehrter Code-Stand, unabhaengig von der Plugin-Version
# in plugin.cfg (die liegt AUSSERHALB des Docker-Build-Kontexts, der Container
# kennt sie nicht). Bei jedem Release-Bump hier mitziehen - einziger
# zuverlaessiger Weg zu pruefen, ob ein Update den Container tatsaechlich neu
# gebaut hat (z.B. bei einem haengenden Docker-Build-Cache).
APP_VERSION = "0.21.30"
_BG_MAX_BYTES = 12 * 1024 * 1024
_BG_TYPES = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


def bg_file(pid: str):
    """Gespeichertes Hintergrundbild eines Panels (oder None)."""
    if not pid or not re.match(r"^[a-z0-9_-]{1,40}$", pid) or not BG_DIR.is_dir():
        return None
    for ext in _BG_TYPES:
        f = BG_DIR / f"{pid}.{ext}"
        if f.is_file():
            return f
    return None


def bg_url(pid: str) -> str:
    """URL des Hintergrundbilds mit Versions-Anhang (neues Bild = neue URL)."""
    f = bg_file(pid)
    return f"/bg/{pid}?v={int(f.stat().st_mtime)}" if f else ""

LAUNCHER_PKG = "de.loxpanel.launcher"
_SOUND_EXT_BY_MIME = {"audio/mpeg": "mp3", "audio/mp3": "mp3", "audio/ogg": "ogg",
                      "audio/wav": "wav", "audio/x-wav": "wav", "audio/wave": "wav",
                      "audio/mp4": "m4a", "audio/x-m4a": "m4a", "audio/aac": "aac"}
_SOUND_MIME_BY_EXT = {"mp3": "audio/mpeg", "ogg": "audio/ogg", "wav": "audio/wav",
                      "m4a": "audio/mp4", "aac": "audio/aac"}
_SOUND_MAX_BYTES = 5 * 1024 * 1024   # 5 MB reichen locker fuer einen kurzen Klingelton
_UUID_RE = re.compile(r"^[0-9a-fA-F-]{4,64}$")


def _sound_file_for(uuid: str) -> Path | None:
    """Eigene Klingelton-Datei fuer eine Intercom-UUID, falls hochgeladen."""
    if not uuid or not _UUID_RE.match(uuid) or not SOUNDS_DIR.is_dir():
        return None
    for ext in _SOUND_MIME_BY_EXT:
        p = SOUNDS_DIR / f"{uuid}.{ext}"
        if p.is_file():
            return p
    return None

LIGHT = LightControllerV2Adapter()
JAL = JalousieAdapter()
SWITCHY = {"Switch"}   # TimedSwitch wird eigen behandelt (anderer State)
VALID_TABS = ["favoriten", "zentral", "raeume", "kategorien"]
SEC_ALARM_TYPES = ("Alarm", "SmokeAlarm")   # Vollbild bei Ausloesung (s. sec_alarm_msg)
# Display-Treiber fuer Kiosk-Apps (Android) mit Standard-Port ihrer HTTP-Schnittstelle
DISPLAY_DRIVERS = {"fully": 2323, "wallpanel": 2971}
# Geraetetypen (wie "Unterstuetzte Geraete" in der Config): Betriebssystem
# bestimmt, was sich fernsteuern laesst - Android per adb (Fully neu starten,
# Geraet neu starten), Shelly zusaetzlich per eigener Schnittstelle, Linux per Agent.
# ---- Standardwerte je Geraetetyp (Quelle: audit/geraete-defaults.md) ----
# nightDim = Abdunkel-Staerke in % (100 - Restleuchtkraft; 75 = nachts 25 % der vollen Helligkeit),
# 0 = nicht abdunkeln. autoBright False = feste Helligkeit brightFix %. Hier zentral aendern;
# fehlender Schluessel faellt auf PREF_BASE zurueck. Tablet: mit Sensor (getDeviceInfo prox/light)
# gilt zusaetzlich *_sensor, im Browser (ohne TbViewer) *_browser.
_SND_WALL = {"ring": True, "alarm": True, "wake": True, "notify": False, "touch": False}
_SND_PERSONAL = {"ring": False, "alarm": True, "wake": False, "notify": False, "touch": False}
_D_SHELLY = {"nightDim": 75, "prox": True, "autoBright": True, "brightMin": 20, "brightMax": 90, "sound": _SND_WALL}
_D_WALL = {"nightDim": 65, "prox": False, "autoBright": False, "brightFix": 80, "sound": _SND_WALL}
# Effekte: schwache Wandpanels (Shelly, NSPanel, SM41/SM55) mit Animation "Mittel" und ohne Schatten
_FX_WEAK = {"motion": "mid", "contrast": False}
_D_SHELLY = {**_D_SHELLY, **_FX_WEAK}
_D_WALL_WEAK = {**_D_WALL, **_FX_WEAK}
DEVICE_MODELS = {
    # scale: Vorgabe-Zoom (auto = 480er-Raster gleichmaessig auf den Schirm),
    # wake: Wach-Sperre der Seite (Browser ohne Kiosk-App), tips: Hinweise unter
    # Einrichtung (Konfigurator). Eigenheiten je Geraet stehen in den Tipps.
    "shelly-x2": {"label": "Shelly Wall Display X2 / X2i", "os": "android", "defaults": _D_SHELLY, "shelly": True, "scale": "auto",
                  "panes": 2,
                  "tips": ["Querformat, zwei Hälften nebeneinander (Panel-Format „Zwei Hälften“).",
                           "TbViewer: Gerät hinzufügen → Shelly oder Android-Tablet.",
                           "Dashboard und Abdunkeln übernimmt TbViewer, die Helligkeit regelt der Lichtsensor."]},
    "shelly-x1": {"label": "Shelly Wall Display X1i", "os": "android", "defaults": _D_SHELLY, "shelly": True, "scale": "auto",
                  "panes": 1,
                  "tips": ["720 × 720: Zoom „Automatisch“ vergrößert das 480er-Raster auf den ganzen Schirm.",
                           "Panel-Format „Eine Hälfte“.",
                           "TbViewer per ADB (Gerät hinzufügen)."]},
    "nspro86": {"label": "Sonoff NSPanel Pro 86", "os": "android", "defaults": _D_WALL_WEAK, "scale": "off", "panes": 1,
                "tips": ["480 × 480: passt 1:1, kein Zoom nötig. Panel-Format „Eine Hälfte“.",
                         "TbViewer mit Start-Adresse inkl. ?device=… einrichten."]},
    "nspro120": {"label": "Sonoff NSPanel Pro 120", "os": "android", "defaults": _D_WALL_WEAK, "scale": "auto", "panes": 1,
                 "tips": ["Hochformat: Zoom „Automatisch“ füllt die Breite. Panel-Format „Eine Hälfte“.",
                          "TbViewer mit Start-Adresse inkl. ?device=… einrichten."]},
    "sm41-android": {"label": "4″-Standardgerät YC-SM41 (Android)", "os": "android", "defaults": _D_WALL_WEAK, "scale": "off", "panes": 1,
                     "tips": ["480 × 480: Referenzgröße, kein Zoom. Panel-Format „Eine Hälfte“."]},
    "sm41-debian": {"label": "4″-Standardgerät YC-SM41 (Debian + Agent)", "os": "linux", "defaults": _D_WALL_WEAK, "scale": "off", "panes": 1,
                    "tips": ["480 × 480: Referenzgröße. Agent per SSH (Gerät hinzufügen → Linux-Gerät).",
                             "Display und Neustart übernimmt der Agent."]},
    "sm55": {"label": "YC-SM55P", "os": "android", "defaults": _D_WALL_WEAK, "scale": "auto", "panes": 2,
             "tips": ["720 × 1280 quer: Zoom „Automatisch“, Panel-Format „Zwei Hälften“.",
                      "LAN/PoE: feste IP-Adresse im Router vergeben (für ADB)."]},
    "tablet": {"label": "Android-Tablet (7–10″)", "os": "android", "defaults": _D_WALL, "defaults_sensor": {"nightDim": 70, "prox": True, "autoBright": True, "brightMin": 20, "brightMax": 100}, "defaults_browser": {"nightDim": 60, "sound": {**_SND_WALL, "notify": False}}, "scale": "auto", "wake": True, "panes": 2,
               "tips": ["Querformat, Panel-Format „Zwei Hälften“; Zoom „Automatisch“ füllt den Schirm.",
                        "Mit TbViewer lassen sich Display und Helligkeit steuern; die App startet nach einem Neustart nicht von selbst. Ohne sie hält die Seite den Schirm wach, bis die Leerlaufzeit abläuft.",
                        "Hochkant zeigt das Tablet nur eine Hälfte; unter 600 px Breite greift der Handy-Modus."]},
    "ipad": {"label": "iPad / iPad mini", "os": "browser", "defaults": {"nightDim": 60, "sound": {**_SND_WALL, "notify": False}}, "scale": "auto", "wake": True, "panes": 2,
             "tips": ["Safari: Teilen → „Zum Home-Bildschirm“. Startet ohne Adressleiste als Vollbild-App (Start-Adresse mit ?device=…).",
                      "Querformat, Panel-Format „Zwei Hälften“; Zoom „Automatisch“ füllt den Schirm (iPad mini ≈ 118 %).",
                      "Die Seite hält den Schirm wach bis zur Leerlaufzeit (Panel → Aussehen); danach greift die iOS-Sperre.",
                      "Für Wandbetrieb: Einstellungen → Bedienungshilfen → Geführter Zugriff (App fixieren), Automatische Sperre nach Wunsch.",
                      "Ton (Klingel) erst nach einmaligem Antippen: iOS gibt Audio nur nach Berührung frei."]},
    "phone": {"label": "Smartphone", "os": "browser", "scale": "off", "panes": 1,
              "defaults": {"nightDim": 0, "sound": _SND_PERSONAL},
              "tips": ["Als App installieren: iPhone Safari → Teilen → „Zum Home-Bildschirm“, Android Chrome → Menü → „App installieren“.",
                       "Panel-Format „Hochkant“ (Tabs unten, volle Höhe); hochkant greift der Handy-Modus auch automatisch."]},
    "other": {"label": "Anderes Gerät / PC-Browser", "os": "browser", "scale": "off",
              "defaults": {"nightDim": 0, "sound": _SND_PERSONAL},
              "tips": ["Die Fenstergröße bestimmt das Format; Zoom bei Bedarf manuell setzen."]},
}
# Skalierung je Geraet: "off" | "auto" | Faktor. Die Panel-Seite rechnet mit festen
# 240er Kacheln (2 Panels = 960x480); auf groesseren Schirmen (7"-Tablet,
# iPad mini) zoomt sie gleichmaessig hoch, statt mit Rand zu stehen.
SCALE_MIN, SCALE_MAX = 0.5, 3.0


def _clean_scale(v):
    """"off" | "auto" | Zahl in [SCALE_MIN, SCALE_MAX] (deutsches Komma erlaubt);
    Ungueltiges -> None (= nicht gesetzt)."""
    if isinstance(v, str):
        v = v.strip().lower()
        if v in ("off", "auto"):
            return v
        try:
            v = float(v.replace(",", "."))
        except ValueError:
            return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v:
        return None
    return round(min(SCALE_MAX, max(SCALE_MIN, float(v))), 2)

# ---- Geraete-Einstellungen (devices[name].prefs) ----
# Fehlender Schluessel = Standard. Aufloesung (App.effective_prefs): Geraet ->
# Typ-Vorgabe (DEVICE_MODELS[..]["defaults"], nur wo definiert) -> PREF_BASE. Kein Panel mehr
# (nur der Dashboard-Zeitraum dpmsOff bleibt am Panel). Ausnahme: Browser ohne Kennung
# (kein Geraetename) nutzen weiter die Panel-Werte (Altverhalten).
# STANDARDWERTE: hier PREF_BASE/BASE_SOUND, je Typ DEVICE_MODELS[..]["defaults"] aendern.
PREF_SOUNDS = ("ring", "alarm", "wake", "notify", "touch")
PREF_SOURCES = ("ring", "alarm", "wake")      # Geraete-Override der Quellen (prefs.sources), null = zentrale Regel
_PERSONAL_MODELS = ("phone", "other")         # Handy/PC-Browser: Klingel nur auf ausdrueckliche Wahl
BASE_SOUND = {"ring": True, "alarm": True, "wake": True, "notify": False, "touch": False}   # Hinweiston: nur per Geraet an
PREF_BASE = {"nightDim": 0, "prox": True, "autoBright": True, "brightMin": 10, "brightMax": 100, "brightFix": 80}
# Effekte je Geraet (frueher ui.* global/je Panel): Standard ohne Typ-Vorgabe
FX_BASE = {"motion": "full", "contrast": False, "sceneLight": False, "bigValues": False, "iconAnim": True}
FX_KEYS = tuple(FX_BASE)


def _clean_prefs(raw, panel_ids=None) -> dict:
    """Geraete-Einstellungen pruefen: nur bekannte Schluessel, Bereiche begrenzt.
    nightDim/dpmsOff/panel: None = Panel-Standard = Schluessel fehlt."""
    out: dict = {}
    if not isinstance(raw, dict):
        return out

    def num(v, lo, hi):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v:
            return None
        return max(lo, min(hi, int(v)))

    snd = raw.get("sound")
    if isinstance(snd, dict):
        so = {k: snd[k] for k in PREF_SOUNDS if isinstance(snd.get(k), bool)}
        if so:
            out["sound"] = so
    srcs = raw.get("sources")
    if isinstance(srcs, dict):
        so2 = {}
        for k in PREF_SOURCES:
            v = srcs.get(k)
            if isinstance(v, list):                  # [] = bewusst keine Quelle; None/fehlt = zentrale Regel
                so2[k] = sorted({x.strip()[:64] for x in v if isinstance(x, str) and x.strip()})[:100]
        if so2:
            out["sources"] = so2
    for k, lo, hi in (("nightDim", 0, 90), ("brightMin", 1, 100), ("brightMax", 1, 100), ("brightFix", 1, 100)):
        v = num(raw.get(k), lo, hi)
        if v is not None:
            out[k] = v
    for k in ("prox", "autoBright", "contrast", "sceneLight", "bigValues", "iconAnim"):
        if isinstance(raw.get(k), bool):
            out[k] = raw[k]
    if raw.get("motion") in ("off", "mid", "full"):
        out["motion"] = raw["motion"]
    pn = raw.get("panel")
    if isinstance(pn, str) and pn.strip() and (panel_ids is None or pn.strip() in panel_ids):
        out["panel"] = pn.strip()[:40]
        # Quelle der Wahl: 'device' = am Geraet (faellt beim naechsten Moduswechsel), sonst fest (Config)
        out["panelSrc"] = "device" if raw.get("panelSrc") == "device" else "config"
    return out

_UID_RE = re.compile(r"^[A-Za-z0-9._:-]{6,80}$")


def _clean_devinfo(d) -> dict:
    """Steckbrief vom Client pruefen: nur bekannte Felder, kurze Strings/Zahlen."""
    if not isinstance(d, dict):
        return {}
    out: dict = {}
    for k in ("ua", "plat", "pver", "model", "lang", "tz", "arch", "orient"):
        v = d.get(k)
        if isinstance(v, str) and v.strip():
            out[k] = v.strip()[:300 if k == "ua" else 60]
    for k in ("sw", "sh", "vw", "vh", "dpr", "touch", "cores", "mem"):
        v = d.get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v < 100000:
            out[k] = round(float(v), 2) if k == "dpr" else int(v)
    for k in ("mob", "pwa"):
        if isinstance(d.get(k), bool):
            out[k] = d[k]
    f = d.get("fully")
    if isinstance(f, dict):
        fo = {k: str(f.get(k)).strip()[:60] for k in ("manuf", "model", "android", "ver", "mac", "devid", "ssid")
              if f.get(k) not in (None, "") and str(f.get(k)).strip()}
        if fo:
            out["fully"] = fo
    t = d.get("tbview")                           # eigene Kiosk-App (getDeviceInfo)
    if isinstance(t, dict):
        to = {k: str(t.get(k)).strip()[:60] for k in ("model", "android", "ver")
              if t.get(k) not in (None, "") and str(t.get(k)).strip()}
        for k in ("prox", "light"):               # Sensoren des Geraets (Rueckkanal fuer prefs-Faehigkeiten)
            if isinstance(t.get(k), bool):
                to[k] = t[k]
        if to:
            out["tbview"] = to
    return out


def _ua_parts(info: dict) -> tuple[str, str]:
    """(Betriebssystem, Browser) aus User-Agent/Client-Hints, kurz und lesbar."""
    ua = info.get("ua", "")
    touch = info.get("touch", 0) or 0
    if info.get("fully"):
        osn = "Android " + info["fully"].get("android", "") if info["fully"].get("android") else "Android"
        return osn.strip(), "Fully Kiosk " + info["fully"].get("ver", "")
    if info.get("tbview"):
        t = info["tbview"]
        return ("Android " + t.get("android", "")).strip(), ("TbViewer " + t.get("ver", "")).strip()
    if "iPad" in ua or ("Macintosh" in ua and touch > 1):
        osn = "iPadOS"
    elif "iPhone" in ua:
        osn = "iOS"
    elif "Android" in ua:
        m = re.search(r"Android ([\d.]+)", ua)
        osn = "Android " + (m.group(1) if m else "")
    elif "Windows" in ua:
        osn = "Windows"
    elif "Mac OS X" in ua or "Macintosh" in ua:
        osn = "macOS"
    elif "CrOS" in ua:
        osn = "ChromeOS"
    elif "Linux" in ua:
        osn = "Linux"
    else:
        osn = info.get("plat", "") or "unbekannt"
    pv = (info.get("pver") or "").split(".")
    if osn == "macOS" and pv[0] and pv[0] != "0" and not info.get("fully"):
        osn += " " + pv[0] + ("." + pv[1] if len(pv) > 1 and pv[1] != "0" else "")
    if "wv)" in ua or "; wv" in ua:
        br = "WebView"
    elif "Edg/" in ua:
        br = "Edge"
    elif "Firefox/" in ua or "FxiOS" in ua:
        br = "Firefox"
    elif "CriOS" in ua or ("Chrome/" in ua and "Chromium" not in ua):
        br = "Chrome"
    elif "Chromium" in ua:
        br = "Chromium"
    elif "Safari/" in ua:
        br = "Safari"
    else:
        br = "Browser"
    return osn.strip(), br


def guess_device_model(info: dict) -> str:
    """Geraetetyp (DEVICE_MODELS-Schluessel) aus dem Steckbrief schaetzen."""
    f = info.get("fully") or info.get("tbview") or {}
    man = (f.get("manuf") or "").lower()
    mdl = (f.get("model") or info.get("model") or "").lower()
    ua = info.get("ua", "")
    sw, sh = info.get("sw", 0) or 0, info.get("sh", 0) or 0
    square = sw and sh and abs(sw - sh) <= 8
    short = min(sw, sh) if sw and sh else 0
    # Shelly-Codenamen (Build.MODEL unter TbView, z. B. X2i = "Jenna")
    if "shelly" in man or "shelly" in mdl or mdl.startswith("sawd") or "wall display" in mdl \
            or mdl in ("jenna", "blake", "maverick", "cally", "dayna"):
        return "shelly-x1" if square else "shelly-x2"
    if "sonoff" in man or "itead" in man or "nspanel" in mdl:
        return "nspro86" if square else "nspro120"
    if "rk3566" in mdl or "sm55" in mdl:
        return "sm55"
    if "iPad" in ua or ("Macintosh" in ua and (info.get("touch") or 0) > 1):
        return "ipad"
    if "iPhone" in ua:
        return "phone"
    if "Android" in ua or f:
        if square and short <= 520:
            return "sm41-android"
        if (info.get("mob") or "Mobile" in ua) and short and short < 600:
            return "phone"
        return "tablet"
    if "Linux" in ua and square and short <= 520:
        return "sm41-debian"
    return "other"


def device_auto_name(info: dict) -> str:
    """Lesbarer Vorschlag fuer ein neu erkanntes Geraet."""
    model = guess_device_model(info)
    if model == "other":
        osn, br = _ua_parts(info)
        return f"{br} ({osn})"
    if model == "phone":
        return "iPhone" if "iPhone" in info.get("ua", "") else "Android-Handy"
    if model == "ipad":
        return "iPad"
    return DEVICE_MODELS[model]["label"].split(" / ")[0].split(" (")[0]


def _server_tz() -> str:
    """IANA-Zeitzone des Servers (TZ oder /etc/localtime-Link). /etc/timezone
    NICHT: im Container stammt sie aus dem Image ("Etc/UTC"), waehrend die
    echte Zeit ueber das gemountete /etc/localtime des LoxBerry kommt."""
    tz = os.environ.get("TZ", "").strip().lstrip(":")
    if tz and "/" in tz:
        return tz
    try:
        lk = os.path.realpath("/etc/localtime")
        if "zoneinfo/" in lk:
            return lk.split("zoneinfo/", 1)[1]
    except OSError:
        pass
    return ""

_SRV_TZ = _server_tz()


def _code_build() -> str:
    """Kennung des ausgelieferten Oberflaechen-Codes (Version + Aenderungszeit
    der Panel-Datei samt Teilen). Aendert sie sich (Update), laden offene Panels neu."""
    try:
        mt = max(ns for ns, _ in seite_stand(_APPDIR / "webfrontend" / "html" / "panel.html")) // 10**9
    except OSError:
        mt = 0
    return f"{APP_VERSION}-{mt}"

_BUILD = _code_build()


def server_clock() -> dict:
    """Serverzeit fuer die Panels: ms seit 1970, Zeitzone, UTC-Abstand (Minuten),
    dazu die Code-Kennung (build) fuer das automatische Neuladen nach Updates."""
    off = datetime.now().astimezone().utcoffset()
    return {"now": int(time.time() * 1000), "tz": _SRV_TZ, "build": _BUILD,
            "utcoff": int(off.total_seconds() // 60) if off is not None else 0}

KIOSKLAST_MAX = 200


def seed_kiosk_last(kl: dict, devinfo: dict) -> bool:
    """Leere Eintraege aus den Steckbriefen vorbelegen (info.tbview -> tbview, info.fully -> fully)."""
    changed = False
    for e in devinfo.values():
        if not isinstance(e, dict) or not e.get("name") or kl.get(e["name"]):
            continue
        i = e.get("info") if isinstance(e.get("info"), dict) else {}
        k = "tbview" if i.get("tbview") else ("fully" if i.get("fully") else "")
        if k:
            kl[e["name"]] = k
            changed = True
    return changed

# Nachtmodus: Rueckfall-Fenster, wenn keine Sonnenzeiten vorliegen (kein Wetter
# konfiguriert). Sobald Sonnenauf-/-untergang bekannt sind, gelten die.
NIGHT_FROM, NIGHT_TO = "22:00", "06:00"
_FREE_TAB = re.compile(r"^free:[a-z0-9]{1,12}$")
# Weitere Instanzen von Uebersicht/Zentral (z.B. zwei Raum-Uebersichten "EG"/"OG")
_MULTI_TAB = re.compile(r"^(raeume|kategorien|zentral):[a-z0-9]{1,12}$")


def _tab_base(t) -> str:
    """Grundtyp eines Tabs: "raeume:ab12" -> "raeume"; sonst unveraendert."""
    return t.split(":", 1)[0] if isinstance(t, str) and _MULTI_TAB.match(t) else t


def _is_tab(t) -> bool:
    """Gueltiges Tab-Kennzeichen: einer der 4 Standard-Tabs, eine einzelne
    Kategorie bzw. ein einzelner Raum als Direkt-Tab (`cat:<uuid>`/`room:<uuid>`)
    ODER ein frei belegter Tab (`free:<id>`)."""
    if t in VALID_TABS:
        return True
    if not isinstance(t, str):
        return False
    return ((t.startswith("cat:") and len(t) > 4)
            or (t.startswith("room:") and len(t) > 5)
            or bool(_FREE_TAB.match(t)) or bool(_MULTI_TAB.match(t)))


def _is_layout_tab(t) -> bool:
    """Tabs mit frei belegbarem Kachel-Raster (Editor wie das Dashboard):
    Frei (favoriten/free:), Raum, Kategorie, Zentral und die Uebersichten
    "raeume"/"kategorien" (Raum- bzw. Kategorie-Kacheln, antippen oeffnet sie)."""
    return _tab_base(t) in ("favoriten", "zentral", "raeume", "kategorien") or (isinstance(t, str) and (
        t.startswith("room:") or t.startswith("cat:") or bool(_FREE_TAB.match(t))))

# Reine Anzeige-Bausteine: keine Steuer-2.-Ebene -> Antippen zeigt eine
# grosse 1/1-Wertseite (_view_control -> _big_view).
STATUS_BIG = {"Meter", "InfoOnlyAnalog", "TextState", "InfoOnlyText",
              "InfoOnlyDigital", "SmokeAlarm", "PresenceDetector",
              "ClimateControllerUS", "Hourcounter"}
# Verlaufs-Diagramme fuer Bausteine mit `statistic` in der Struktur. Die Daten
# liegen am Miniserver als Monatsdateien /stats/<uuidAction>.<JJJJMM>.xml (so
# listet sie /stats/, und so fuehrt sie die Loxone-App: STATISTIC-Befehle in
# scripts4.js, ermittelt mit bin/statistic_probe.py). Der Zeitraum laeuft in der
# Route mit: {"view": "control", "id": uuid, "range": "7d"}.
STAT_RANGES = {"24h": ("24 h", 86400), "7d": ("7 Tage", 7 * 86400), "30d": ("30 Tage", 30 * 86400)}
STAT_DEFAULT_RANGE = "24h"
STAT_MAX_POINTS = 240    # Punkte je Linie nach dem Ausduennen (Diagramm ~440 px breit)
STAT_REFRESH = 300       # Monatsdatei, die noch waechst, nach so vielen Sekunden neu holen
STAT_RETRY = 60          # nach einem Abruffehler fruehestens wieder versuchen
STAT_CACHE_MAX = 240     # Monatsdateien im Speicher (abgeschlossene Monate aendern sich nicht)
STAT_ROWS_MAX = 1_500_000  # zusaetzlich: Messpunkte gesamt (Minutenwerte sind ~40k je Monat) - Speicher auf dem Pi


def _rows_total(entries, idx: int) -> int:
    return sum(len(e[idx] or ()) for e in entries)

# visuType der Statistik-Ausgaenge, wie an der Anlage beobachtet: 0 Analogwert
# (Temperatur, Leistung ...), 1 Digitalwert (Regen, Sonnenschein), 2 Zaehlerstand
# (Gesamtverbrauch kWh). Zaehlerstaende zeigen den Verbrauch je Stunde/Tag als Balken.
STAT_KIND = {1: "digital", 2: "counter"}
# Darstellung des Mini-Verlaufs in der Kachel (tiles.<uuid>.chartStyle). Fehlt der
# Schluessel, gilt "trend". Tagesmuster und Tagesspanne zeigen immer 7 Tage.
STAT_TILE_STYLES = ("trend", "pattern", "span")
STAT_WEEKDAYS = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")
SINGLE_WAIT_S = 1.5        # ?single=1&after=: so lange auf ein neues Kamerabild warten, sonst 204
WIDGET_CAM_FPS = 5        # Bilder/s fuer Kamera-Widgets (Dashboard); Klingel-Vollansicht ungebremst
ICON_CACHE_MAX = 800     # Icons im Speicher (Loxone-SVGs, je wenige KB)
COVER_TIMEOUT = 10       # s: Albumcover vom Audioserver/aus dem Netz (sonst haengt die Anfrage offen)
FRONT_INTERVAL = 900     # s: Kalender + Open-Meteo so oft neu holen; Wetter-Pushes dazwischen ohne Abruf
# Reine Wert-/Analog-Anzeigen (kein an/aus) -> keine Kategorie-Ampel, neutral.
_ANALOG = {"InfoOnlyAnalog", "Slider", "Meter", "TextState", "InfoOnlyText", "Hourcounter",
           "EFM", "EnergyManager2", "PvProductionForecast", "SteakThermo"}
# Betriebsarten des Sauna-Bausteins (State "mode", 0..6), Zuordnung aus der
# offiziellen Loxone-Sauna-Dokumentation (Structure File 16.0: 0 = Aus). Als Klartext auf Kachel und Detailseite.
SAUNA_MODES = {0: "Aus", 1: "Finnisch manuell", 2: "Feuchte manuell",
               3: "Finnische Sauna", 4: "Kräutersauna", 5: "Sanftdampfbad", 6: "Warmluftbad"}
# Alte Raumregelung (IRoomController, v1) laut Loxone-Strukturdoku: Nummern der
# Temperaturen fuer settemp/starttimer und currHeatTempIx/currCoolTempIx. Die
# Struktur liefert dazu je Nummer einen State (Liste "temperatures") und in
# details.temperatures, ob der Wert absolut ist oder von Komfort abhaengt.
IRC1_TEMPS = {0: "Eco", 1: "Komfort Heizen", 2: "Komfort Kühlen", 3: "Haus leer",
              4: "Hitzeschutz", 5: "Erhöhte Wärme", 6: "Party", 7: "Manuell"}
IRC1_ECO, IRC1_KOMFORT_HEIZEN, IRC1_KOMFORT_KUEHLEN = 0, 1, 2
# State "mode": 2 = Autopilot kuehlt gerade, 4 = Autopilot Kuehlen, 6 = Manuell
# Kuehlen; alle anderen Betriebsarten heizen (bzw. 0 = keine Periode aktiv).
IRC1_KUEHL_MODI = {2, 4, 6}
# 5 = Manuell Heizen, 6 = Manuell Kuehlen: dann gilt die manuelle Temperatur.
IRC1_MANUELL_MODI, IRC1_MANUELL = {5, 6}, 7
# Eco/Komfort-Knoepfe halten die Temperatur so lange wie der Override beim V2.
IRC1_TIMER_S = 3600
# Betriebsart der alten Raumregelung, waehlbar per mode/<Nr> (Loxone-Strukturdoku):
# 1 und 2 ("Automatik, heizt/kuehlt gerade") meldet nur der State, gesendet
# werden 3 und 4. details.restrictedToMode: 1 = nur Kuehlen, 2 = nur Heizen.
IRC1_BETRIEBSARTEN = {0: "Automatik", 3: "Automatik Heizen", 4: "Automatik Kühlen",
                      5: "Manuell Heizen", 6: "Manuell Kühlen"}
IRC1_NUR_KUEHLEN, IRC1_NUR_HEIZEN = 1, 2
# Betriebsart des IRoomControllerV2 (State operatingMode, setOperatingMode/<Nr>),
# Bedeutung wie in der openHAB-Loxone-Anbindung; 3..5 sind manuell.
IRC2_BETRIEBSARTEN = {0: "Automatik Heizen & Kühlen", 1: "Automatik nur Heizen",
                      2: "Automatik nur Kühlen", 3: "Manuell Heizen & Kühlen",
                      4: "Manuell nur Heizen", 5: "Manuell nur Kühlen"}
IRC2_MANUELL = {3, 4, 5}


def _kurz_modus(nm):
    """Modusname fuer Pillen: "Eco-Temperatur" -> "Eco", "Komfort-Temperatur" -> "Komfort"."""
    low = (nm or "").lower()
    return "Eco" if "eco" in low else ("Komfort" if "komfort" in low else (nm or ""))

# Bausteintypen, die nur teilweise umgesetzt sind (Anzeige ohne volle Bedienung);
# Grundlage fuer den Status in /api/types. Vollstaendig = Kachel hat nav/cmd/
# controls/sublabel, unbekannt = nichts davon (tote Kachel).
PARTIAL_TYPES = {"Intercom"}   # Intercom: kein Gegensprechen (Ausbau-Runden 1-3, 10/2026)
# Gesperrte Bausteine (Strukturdoku "Locking and Unlocking Controls", seit
# 11.3.2.11): details.jLockable sagt, ob ein Baustein sich sperren laesst, der
# Text-State jLocked haelt bei einer Sperre ein JSON {locked, reason}. locked:
# 0 nicht gesperrt, 1 ueber die Visualisierung, 2 durch die Logik; leerer Text
# = nicht gesperrt. Gesperrt nimmt der Baustein keine Befehle an.
SPERRE_DURCH = {1: "über die Visualisierung", 2: "durch die Logik"}
SPERRE_KURZ = "Gesperrt"
# Zweitzeile einer Kachel, deren Bausteintyp tilebert nicht kennt
TYP_UNBEKANNT = "Typ nicht unterstützt"


@functools.lru_cache(maxsize=256)
def _sperre_lesen(text: str) -> tuple | None:
    """(locked, Grund) aus dem Text des States jLocked, None = nicht gesperrt.
    Zwischengespeichert, denn jede Kachel fragt bei jedem Rendern."""
    try:
        d = json.loads(text) if text else None
    except ValueError:
        return None
    if not isinstance(d, dict):
        return None
    art = d.get("locked")
    if isinstance(art, bool):
        art = int(art)
    if not isinstance(art, int) or not art:
        return None
    return art, str(d.get("reason") or "").strip()

# Panikalarm (AalEmergency): State status -> Anzeige (Structure File 16.0)
AAL_STATUS = {0: "Bereit", 1: "Notruf!", 2: "Gesperrt", 3: "Pausiert"}
# NFC Code Touch: Zutrittsart im Verlauf (history, Feld type) -> Medium; abgelehnt
NFC_MEDIUM = {0: "Code", 1: "Code", 2: "Code", 3: "NFC-Tag", 4: "NFC-Tag", 5: "NFC-Tag",
              6: "App", 7: "Code", 8: "NFC-Tag", 9: "App", 10: "Extern", 11: "Extern"}
NFC_DENIED = {7, 8, 9, 11}
NFC_HIST_MAX = 30
# Typkennungen, deren Schreibweise je nach Firmware/Doku abweicht: kleingeschrieben ->
# massgebliche Schreibweise (Loxone Structure File 16.0). _apply_structure setzt die
# Kennung beim Laden einmal um; Kachel, Detailseite, Befehle und /api/types pruefen
# danach nur noch die massgebliche Schreibweise.
TYPE_CANON = {"accontrol": "ACControl", "colorpicker": "Colorpicker"}   # Doku V1: "ColorPicker"; Code nutzt "Colorpicker"


def _canon_type(t):
    """Bausteintyp in massgeblicher Schreibweise (case-insensitiv ueber TYPE_CANON)."""
    return TYPE_CANON.get(t.lower(), t) if isinstance(t, str) else t


def _canon_types(controls) -> None:
    """Typkennungen aller Bausteine und Unterbausteine vereinheitlichen (in place)."""
    for c in (controls or {}).values():
        if not isinstance(c, dict):
            continue
        if "type" in c:
            c["type"] = _canon_type(c["type"])
        _canon_types(c.get("subControls"))

# Panel-Angaben, die _sanitize_panels bewusst NICHT speichert, weil sie der
# Standard sind - beim Speichern kein Verlust (siehe _panels_verworfen).
# Pfad-Muster, "*" steht fuer einen beliebigen Schluessel (z. B. Kachel-UUID).
PANEL_STANDARD = {("ui", "split"): True, ("tiles", "*", "chartStyle"): "trend"}
# Panel-Kennungen, die im Browser Eigenschaften von Object.prototype waeren
# (Konfigurator/Panel greifen per PANELS[id] zu). Beim Speichern abgelehnt.
PANEL_ID_RESERVED = frozenset((
    "__proto__", "constructor", "prototype", "toString", "toLocaleString", "valueOf",
    "hasOwnProperty", "isPrototypeOf", "propertyIsEnumerable", "__defineGetter__",
    "__defineSetter__", "__lookupGetter__", "__lookupSetter__"))
# "Werte gross" (prefs.bigValues je Geraet, tiles.<uuid>.big = "on"|"off"): reine
# Wert-Bausteine zeigen ihren Messwert gross, Piktogramm als Wasserzeichen.
# Zahl und Einheit kommen unveraendert aus dem Loxone-Format, nur getrennt.
BIG_TYPES = ("InfoOnlyAnalog", "Meter")
_BIGNUM_RE = re.compile(r"^\s*([+\-\u2212]?\d[\d.,]*)\s*(.*?)\s*$")
TILE_NAME_MAX = 24      # Kurzname einer Kachel (tiles.<uuid>.name)


def _tile_number(it: dict) -> float | None:
    """Die Zahl, die eine Kachel zeigt ("21,5 °C" -> 21.5), sonst None. Deutsches
    Format: Punkt = Tausender, Komma = Dezimal."""
    m = _BIGNUM_RE.match(str(it.get("sublabel") or ""))
    if not m:
        return None
    raw = m.group(1).replace("\u2212", "-")
    if "," in raw:
        raw = raw.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"-?\d{1,3}(\.\d{3})+", raw):
        raw = raw.replace(".", "")
    try:
        v = float(raw)
    except ValueError:
        return None
    return v if math.isfinite(v) else None

_COLOR_RE = re.compile(r"^(#[0-9a-fA-F]{3,8}|rgba?\([0-9.,%\s]+\)|[a-zA-Z]{3,20})$")
# Tracker-Zeile: fuehrender Zeitstempel (TT.MM.JJ[JJ] HH:MM[:SS]) wird vom Text
# getrennt, damit er als Untertitel erscheint. Matcht sonst nichts -> ganze Zeile.
_TS_RE = re.compile(r"^\s*(\d{1,2}[.\-/]\d{1,2}[.\-/]\d{2,4}[ ,]+\d{1,2}:\d{2}(?::\d{2})?"
                    r"|\d{4}-\d{2}-\d{2}[ T]\d{1,2}:\d{2}(?::\d{2})?)\s+(.+)$")
# Tracker-Eintrag "<Eingang>: 0|1" (Loxone protokolliert Digitalwerte roh). Eingang
# ohne Namen (technische Kennung wie O2370, AQ1, VI3) -> nur Ein/Aus zeigen.
_TRK_BIN_RE = re.compile(r"^\s*(.*?)\s*:\s*([01])\s*$")
_TRK_TECH_RE = re.compile(r"^[A-Z]{1,3}\d{1,5}$")


def _parse_ts(ts: str | None):
    """Zeitstempel des Protokolls -> datetime oder None."""
    if not ts:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%d.%m.%Y %H:%M:%S",
                "%d.%m.%Y %H:%M", "%d.%m.%y %H:%M:%S", "%d.%m.%y %H:%M"):
        try:
            return datetime.strptime(ts.strip(), fmt)
        except ValueError:
            continue
    return None


def _short_ts(ts: str | None) -> str:
    """Zeitstempel des Protokolls kurz: heute nur 'HH:MM', sonst 'TT.MM. HH:MM'."""
    if not ts:
        return ""
    dt = _parse_ts(ts)
    if dt is None:
        return ts
    return dt.strftime("%H:%M") if dt.date() == datetime.now().date() else dt.strftime("%d.%m. %H:%M")


def _trk_text(txt: str) -> tuple[str, bool | None]:
    """Tracker-Text lesbar: "<Eingang>: 1" -> "Ein" bzw. "<Name>: Ein".
    Rueckgabe (Text, Ein/Aus oder None, wenn kein Digitalwert)."""
    m = _TRK_BIN_RE.match(txt or "")
    if not m:
        return txt, None
    on = m.group(2) == "1"
    val = "Ein" if on else "Aus"
    lab = m.group(1)
    return (val if (not lab or _TRK_TECH_RE.match(lab)) else f"{lab}: {val}"), on


def _color_ok(v) -> bool:
    return isinstance(v, str) and bool(_COLOR_RE.match(v.strip()))

# Unterstuetzte Panel-Sprachen (Basis-Codes). Steuert vorerst nur Datum/Uhr am
# Panel; die Uebersetzung der festen UI-/Statustexte folgt (i18n-Ausbau).
SUPPORTED_LANGS = ("de", "en", "fr", "it", "es", "nl")


def _clean_lang(v):
    """Sprach-Code validieren (z.B. 'de', 'en', 'en-US'); '' wenn nicht unterstuetzt."""
    if not isinstance(v, str):
        return ""
    v = v.strip().lower()[:8]
    return v if v.split("-")[0] in SUPPORTED_LANGS else ""

_LOXLIB_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}\.svg$")
# Globale Darstellungs-Schluessel in theme.json "ui" - EINE Liste fuer
# Speichern (_write_theme) und Ausliefern an den Editor (api_meta).
# ---- Dashboard-Raster je Panel-Profil ----
# 3x3 (Standard) oder 2x2 Zellen je 480er-Flaeche, bei 2 Flaechen (z.B. Shelly
# X2i) doppelt so breit. Widgets belegen ganze Zellen; erlaubt sind nur diese
# Groessen (w, h) - fuer 2x2 siehe GRID_SIZES.
SAVER_SIZES = {
    "clock": ((1, 1), (2, 1), (3, 1), (2, 2)),
    "weather": ((3, 1), (3, 2)),
    "calendar": ((3, 1), (3, 2), (3, 3)),
    "intercom": ((2, 2), (3, 2), (3, 3)),
    "tile": ((1, 1), (2, 1)),
    # Widgets wie im Original 0.6 (dort Pane 2 / Uhr-Seite), hier frei im Raster
    "wxdetail": ((3, 1), (3, 2)),                     # Wetter-Details (Verlauf, Wind, Sonne ...)
    "energy": ((2, 2), (3, 2), (3, 3)),               # Energiefluss (EFM / EnergyManager2)
    "chart": ((2, 1), (3, 1), (2, 2), (3, 2)),        # Verlauf eines Bausteins mit Statistik
    "player": ((1, 1), (2, 2), (3, 2), (3, 3)),               # Audio-Zone (Cover, Titel, Steuerung)
    "camera": ((1, 1), (2, 1), (2, 2), (3, 2), (3, 3)),   # Kameras (Intercoms + eigene), per Pillen umschaltbar
    "status": ((1, 1), (2, 1), (2, 2), (3, 1), (3, 2)),   # Status-Ampel aus bis zu 4 Bausteinen
    # Schnellstart: Liste von Bausteinen mit Schnellfunktion (Auf/Ab, Szene, Ein/Aus ...).
    # Breite 1 = geteilte Zeile (Name oben, Knoepfe darunter), Breite 2 = Zeile wie im 2x2-Raster.
    "quick": ((1, 1), (1, 2), (1, 3), (2, 1), (2, 2), (2, 3)),
}
# Schnellstart: erlaubte Bausteintypen -> Art der Zeile (Heizung, Alarm, Zutritt, Sensoren bewusst nicht)
QUICK_KINDS = {"Jalousie": "shade", "Window": "window", "LightControllerV2": "light", "LightController": "light",
               "Radio": "radio", "Switch": "switch", "TimedSwitch": "switch", "Dimmer": "dimmer",
               "EIBDimmer": "dimmer", "Pushbutton": "tap", "AudioZone": "audio", "AudioZoneV2": "audio",
               "Gate": "gate"}
QUICK_MAX = 8                          # gespeicherte Bausteine je Schnellstart (groesste Kachel)
SAVER_UUID_TYPES = ("tile", "intercom", "energy", "chart", "player")
SAVER_EXITS = ("x", "up", "down", "left", "right")   # Schliessen: X-Button und Wischrichtungen
# ---- Tab-Raster: dasselbe 3x3-Grundraster wie der Screensaver ----
# Ein Tab ist eine Folge von Seiten zu je 3x3 Zellen (y 0-2 = Seite 1, 3-5 =
# Seite 2 ...). Kacheln 1x1 (Standard), 2x1 oder 2x2; Widgets wie im Screensaver.
TAB_MAX_ROWS = 60                      # Zeilen je Tab (= 20 Seiten bei 3x3)
FOLDER_TYPES = ("room", "cat")          # Raum-/Kategorie-Kachel der Uebersichten
# Erlaubte Groessen je Raster: 3x3 (160 px-Zellen) wie bisher, 2x2 (240 px-Zellen,
# grosse Kacheln wie die Detailseiten) - dort hoechstens 2 Zellen breit/hoch.
GRID_SIZES = {
    3: {**SAVER_SIZES, "tile": ((1, 1), (2, 1), (2, 2))},
    2: {"clock": ((1, 1), (2, 1), (2, 2)), "weather": ((2, 1), (2, 2)), "calendar": ((2, 1), (2, 2)),
        "intercom": ((2, 1), (2, 2)), "tile": ((1, 1), (2, 1), (2, 2)), "wxdetail": ((2, 1), (2, 2)),
        "energy": ((1, 1), (2, 1), (2, 2)), "chart": ((1, 1), (2, 1), (2, 2)), "player": ((1, 1), (2, 1), (2, 2)),
        "camera": ((1, 1), (2, 1), (2, 2)), "status": ((1, 1), (2, 1), (2, 2)),
        "quick": ((1, 1), (1, 2))},
}
# Bei zwei Panels nebeneinander (z.B. Shelly X2): Kamera/Intercom ueber BEIDE Panels -
# im Dashboard wie in den Tabs (dort von der linken, geraden Seite in die rechte).
# Bei 1-Panel-Profil bleiben solche Widgets gespeichert, aber unsichtbar.
SAVER_WIDE_SIZES = {3: {"camera": ((6, 3),), "intercom": ((6, 3),)},
                    2: {"camera": ((4, 2),), "intercom": ((4, 2),)}}


def _tab_cells(x: int, y: int, w: int, h: int, g: int) -> set:
    """Belegte Zellen eines Tab-Eintrags. Ein breites Widget (ueber beide Panels)
    beginnt auf einer geraden Seite; sein Teil rechts von Spalte g liegt auf der
    folgenden (ungeraden) Seite, die am Panel rechts daneben steht."""
    return {(cx, cy) if cx < g else (cx - g, cy + g) for cx in range(x, x + w) for cy in range(y, y + h)}


def _fc_size(v) -> float:
    """Schriftgroesse der Wettervorschau: 8..32 (aeltere Stande erlaubten bis 80)."""
    try:
        return max(8.0, min(32.0, float(v)))
    except (TypeError, ValueError):
        return 12.5


def _grid(v, default: int = 3) -> int:
    """Rastermass eines Tabs/Dashboards: 2 (2x2) oder 3 (3x3). Ohne eigene
    Angabe gilt das Standardraster des Panel-Profils (ui.grid, sonst 3x3)."""
    if v in (2, "2"):
        return 2
    if v in (3, "3"):
        return 3
    return 2 if default == 2 else 3


def _widget_entry(it: dict, x: int, y: int, w: int, h: int) -> dict | None:
    """Gepruefter Raster-Eintrag (Screensaver und Tabs) mit den typabhaengigen
    Zusatzfeldern; None bei ungueltigem Baustein-Bezug."""
    e = {"type": it["type"], "x": x, "y": y, "w": w, "h": h}
    if it["type"] == "camera":
        cam = it.get("cam")
        if isinstance(cam, str) and _CAM_ID_RE.match(cam):
            e["cam"] = cam                        # Startkamera (sonst die erste)
        sel = it.get("cams")
        if isinstance(sel, list):                 # Auswahl + Reihenfolge der Kameras (leer = alle)
            ids = []
            for c in sel[:16]:
                if isinstance(c, str) and _CAM_ID_RE.match(c) and c not in ids:
                    ids.append(c)
            if ids:
                e["cams"] = ids
        back = it.get("back")                     # Ruecksprung zur ersten Kamera nach n Minuten (0 = aus, Standard 3)
        if isinstance(back, (int, float)) and not isinstance(back, bool) and 0 <= back <= 240 and int(back) != 3:
            e["back"] = int(back)
    if it["type"] == "status":
        ids = []
        for u in (it.get("ctls") or [])[:32]:
            if isinstance(u, str) and _UUID_RE.match(u) and u not in ids:
                ids.append(u)
                if len(ids) == 4:
                    break
        e["ctls"] = ids                           # Chips (max. 4) in dieser Reihenfolge
        if isinstance(it.get("trk"), str) and _UUID_RE.match(it["trk"]):
            e["trk"] = it["trk"]                  # optional: Tracker fuer den Verlauf
        if it.get("look") == "color":
            e["look"] = "color"                   # kraeftig farbig statt passend zum Hintergrund
    if it["type"] == "quick":
        ids = []
        for u in (it.get("ctls") or [])[:32]:
            if isinstance(u, str) and _UUID_RE.match(u) and u not in ids:
                ids.append(u)
                if len(ids) == QUICK_MAX:
                    break
        e["ctls"] = ids                           # Reihenfolge = Zeilen; mehr als die Groesse fasst bleibt gespeichert
        nm = it.get("names")
        if isinstance(nm, dict):                  # eigener Anzeigename je Zeile (Loxone-Name bleibt)
            names = {u: re.sub(r"\s+", " ", v).strip()[:40] for u, v in nm.items()
                     if u in ids and isinstance(v, str) and v.strip()}
            if names:
                e["names"] = names
    if it["type"] == "weather":
        try:
            d = int(it.get("days"))
        except (TypeError, ValueError):
            d = 0
        if d in (1, 2):
            e["days"] = d                         # Vorschau-Tage (Standard 3 = Maximum; alte 4 -> 3)
        if it.get("detail") is True:
            e["detail"] = True                    # Antippen eines Tages oeffnet die Tagesdetails
    if it["type"] == "clock":
        e["align"] = it.get("align") if it.get("align") in ("left", "center", "right") else "center"
        e["date"] = it.get("date") if it.get("date") in ("none", "short", "long") else "short"
    elif it["type"] in SAVER_UUID_TYPES or it["type"] in FOLDER_TYPES:
        if not (isinstance(it.get("uuid"), str) and _UUID_RE.match(it["uuid"])):
            return None
        e["uuid"] = it["uuid"]
        if it["type"] == "chart":
            e["range"] = it.get("range") if it.get("range") in STAT_RANGES else STAT_DEFAULT_RANGE
    return e


def _sanitize_layout(lay, dg: int = 3) -> dict | None:
    """Belegung eines Tabs pruefen: {items:[...], removed:[uuid], label}.
    items wie beim Screensaver, aber 3 Spalten und beliebig viele Seiten; ein
    Eintrag darf keine Seitengrenze ueberragen. removed = aus einer Vorbefuellung
    (Raum/Kategorie/Zentral/Favoriten) bewusst entfernte Bausteine."""
    if not isinstance(lay, dict):
        return None
    g = _grid(lay.get("grid"), dg)
    sizes = GRID_SIZES[g]
    taken: set = set()
    items = []
    for it in (lay.get("items") or [])[:g * TAB_MAX_ROWS]:
        if not isinstance(it, dict) or it.get("type") not in sizes:
            continue
        try:
            x, y, w, h = (int(it.get(k)) for k in ("x", "y", "w", "h"))
        except (TypeError, ValueError):
            continue
        wide = (w, h) in SAVER_WIDE_SIZES[g].get(it["type"], ()) and (y // g) % 2 == 0
        if ((w, h) not in sizes[it["type"]] and not wide) or x < 0 or y < 0 \
                or x + w > (2 * g if wide else g) or y + h > TAB_MAX_ROWS \
                or y // g != (y + h - 1) // g:
            continue
        cells = _tab_cells(x, y, w, h, g)
        if cells & taken:
            continue
        e = _widget_entry(it, x, y, w, h)
        if e is None:
            continue
        taken |= cells
        items.append(e)
    out: dict = {"items": items}
    if lay.get("grid") in (2, 3, "2", "3"):
        out["grid"] = g                    # eigenes Raster; sonst Standard des Profils
    pick = [u for u in (lay.get("pick") or []) if isinstance(u, str) and _UUID_RE.match(u)][:300]
    if pick:
        out["pick"] = pick                 # Uebersicht: ausgewaehlte Raeume/Kategorien
    rem = [u for u in (lay.get("removed") or []) if isinstance(u, str) and _UUID_RE.match(u)][:500]
    if rem:
        out["removed"] = rem
    label = str(lay.get("label") or "").strip()[:24]
    if label:
        out["label"] = label
    return out


def _sanitize_saver(sv, dg: int = 3) -> dict | None:
    """Screensaver-Belegung eines Profils pruefen: {items:[...], exit:[...]}.
    Ungueltige, zu grosse oder ueberlappende Widgets fallen weg. None = keine
    eigene Belegung (das Panel zeigt dann den bisherigen Screensaver)."""
    if not isinstance(sv, dict):
        return None
    g = _grid(sv.get("grid"), dg)
    sizes = GRID_SIZES[g] if g == 2 else SAVER_SIZES
    cols, rows = 2 * g, g                    # breite Displays: zwei Flaechen nebeneinander
    taken: set = set()
    items = []
    for it in (sv.get("items") or [])[:cols * rows]:
        if not isinstance(it, dict) or it.get("type") not in sizes:
            continue
        try:
            x, y, w, h = (int(it.get(k)) for k in ("x", "y", "w", "h"))
        except (TypeError, ValueError):
            continue
        if ((w, h) not in sizes[it["type"]] and (w, h) not in SAVER_WIDE_SIZES[g].get(it["type"], ())) \
                or x < 0 or y < 0 or x + w > cols or y + h > rows:
            continue
        cells = {(cx, cy) for cx in range(x, x + w) for cy in range(y, y + h)}
        if cells & taken:
            continue
        e = _widget_entry(it, x, y, w, h)
        if e is None:
            continue
        taken |= cells
        items.append(e)
    exits = [x for x in SAVER_EXITS if x in (sv.get("exit") or [])]
    if not items:
        return None
    out = {"items": items, "exit": exits}
    if sv.get("std") is True:
        out["std"] = True                    # Vorlage fuer neue Panels (Konfigurator)
    if sv.get("grid") in (2, 3, "2", "3"):
        out["grid"] = g
    # Statusleiste oben im Dashboard: bis zu BAR_MAX Bausteine (unabhaengig vom
    # Ampel-Widget, gleiche Logik - s. App.status_data), je Baustein optional
    # ein eigenes Symbol (barIcons).
    bar = []
    for u in (sv.get("bar") or [])[:32]:
        if isinstance(u, str) and _UUID_RE.match(u) and u not in bar:
            bar.append(u)
            if len(bar) == BAR_MAX:
                break
    if bar:
        out["bar"] = bar
        bi = sv.get("barIcons") if isinstance(sv.get("barIcons"), dict) else {}
        icons = {u: ic for u, ic in ((u, _clean_icon(bi.get(u))) for u in bar) if ic}
        if icons:
            out["barIcons"] = icons
        # Anzeige je Baustein (nur Status-Bausteine): mode icon|text|both, lox = Loxone-Statussymbol
        bs = sv.get("barShow") if isinstance(sv.get("barShow"), dict) else {}
        show = {}
        for u in bar:
            e = bs.get(u)
            if not isinstance(e, dict):
                continue
            mode = e.get("mode") if e.get("mode") in ("icon", "text", "both") else "icon"
            lox = e.get("lox") is True
            if mode != "icon" or lox:
                show[u] = {"mode": mode, "lox": lox}
        if show:
            out["barShow"] = show
    return out

BAR_MAX = 6   # Statusleiste: hoechstens so viele Bausteine (480 px: kompakt ab 5)
# Neuladen gegen Einfrieren ohne Agent (Android, Tablet): Ist reloadHours nicht
# eingestellt, laedt die Panel-Seite einmal je Nacht ab dieser Stunde neu, sobald ihre
# Uhr-/Dashboard-Seite steht (aus LoxPanel #82).
NEULADEN_STUNDE = 3
AMBIENT_MODES = ("light", "temp")
AMBIENT_BG_MODES = AMBIENT_MODES + ("image",)   # Hintergrund zusaetzlich: eigenes Bild   # Dashboard-Farbverlauf: nach Tageslicht / Aussentemperatur
# Fully Kiosk Browser: offizielle Download-Seite, Link mit Version im Namen
FULLY_PAGE = "https://www.fully-kiosk.com/en/"
_FULLY_APK_RE = re.compile(r'(https://www\.fully-kiosk\.com/files/\d{4}/\d{2}/Fully-Kiosk-Browser-v(\d+(?:\.\d+){1,3})\.apk)')
FULLY_MAX_BYTES = 80 * 1024 * 1024
FULLY_UPLOAD = "eigene-fully.apk"   # selbst hochgeladene APK (hat Vorrang)
CAM_RECONNECT_HOURS = (6, 12, 24)   # waehlbare Intervalle fuer den Kamera-Neuaufbau
_COVER_MAX_BYTES = 5 * 1024 * 1024   # Obergrenze fuer /cover-Bilder
THEME_UI_KEYS = ("iconSize", "nameSize", "subSize", "saverFcSize",
                 "tileShadow", "font", "fontNum", "textColor", "baseColor", "design", "bold", "lang",
                 "alarmsEnabled", "alarmOff", "motion", "contrast", "sceneLight", "dblTapOff", "iconAnim", "bigValues")


def _loxlib_names() -> list:
    """Dateinamen der Loxone-Bibliothek (flache .svg im gemounteten Ordner)."""
    try:
        return sorted(fn for fn in os.listdir(LOXLIB_DIR)
                      if _LOXLIB_NAME.match(fn) and ".." not in fn)
    except OSError:
        return []


def _clean_icon(ic):
    """Icon-Referenz einer Kachel validieren (Quelle + sicherer Bezeichner).
    Nur die Quellen, die der Kachel-Editor anbietet und der Server ausliefert:
    eingebaut, Loxone-Icon des Miniservers (/icon) und Loxone-Bibliothek
    (/loxlib). Die Quellen "google" (/gicon) und "custom" (/uicon) aus Upstream
    liefert der Server nie aus und der Editor bot sie nie an - entfernt."""
    if not isinstance(ic, dict):
        return None
    s = ic.get("src")
    if s == "builtin" and isinstance(ic.get("id"), str) and re.match(r"^[A-Za-z0-9_]{1,32}$", ic["id"]):
        return {"src": "builtin", "id": ic["id"]}
    if s == "loxone" and isinstance(ic.get("p"), str) and ".." not in ic["p"] \
            and (ic["p"].endswith(".svg") or ic["p"].endswith(".png")):
        return {"src": "loxone", "p": ic["p"]}
    if s == "loxlib" and isinstance(ic.get("name"), str) and _LOXLIB_NAME.match(ic["name"]) \
            and ".." not in ic["name"]:
        return {"src": "loxlib", "name": ic["name"]}
    return None

# Zustandstexte generischer Fensterkontakte (InfoOnlyDigital), ganze Woerter.
_WIN_CLOSED = {"geschlossen", "zu", "dicht", "verschlossen", "closed", "shut"}
_WIN_OPEN = {"offen", "auf", "geöffnet", "geoeffnet", "gekippt", "open", "opened", "tilted"}


def _is_sentinel(v) -> bool:
    """Loxone-Fehlwert: INT32_MAX bzw. INT32_MAX/1000 (2147483,647) - echte Zaehlerstaende bleiben.
    NaN/Inf zaehlen ebenfalls als Fehlwert (sonst ungueltiges JSON, das Panel verwirft die Nachricht)."""
    if not math.isfinite(v):
        return True
    a = abs(v)
    return abs(a - 2147483.647) < 0.01 or abs(a - 2147483647) < 1


def _json_sicher(obj) -> str:
    """JSON fuers Panel: NaN/Inf sind kein gueltiges JSON (JSON.parse verwirft die ganze
    Nachricht). Normalfall ohne Umweg; sonst werden solche Zahlen rekursiv zu null."""
    try:
        return json.dumps(obj, allow_nan=False)
    except ValueError:
        def clean(o):
            if isinstance(o, float):
                return o if math.isfinite(o) else None
            if isinstance(o, dict):
                return {k: clean(v) for k, v in o.items()}
            if isinstance(o, (list, tuple)):
                return [clean(v) for v in o]
            return o
        return json.dumps(clean(obj), allow_nan=False)

_NUMFMT = re.compile(r"^(%[-+ 0-9.]*[dfeg])(.*)$")
_PREFIX = ["k", "M", "G", "T"]


def _dim_yellow(pct) -> str:
    """Gluehbirne nach Helligkeit abgestuft: gleicher Gelbton, mit steigender
    Helligkeit heller und kraeftiger. 1 % ist noch deutlich als "an" zu
    erkennen, 100 % entspricht dem Gelb der Lichtsteuerung (#f2c14e)."""
    try:
        p = max(0.0, min(100.0, float(pct)))
    except (TypeError, ValueError):
        p = 100.0
    return f"hsl(43,{55 + 0.30 * p:.0f}%,{34 + 0.28 * p:.0f}%)"


def _pos_pct(value) -> int | None:
    """Stellung als ganze Prozent 0..100 fuer den Ring auf der Kachel.

    None bedeutet "dieser Baustein hat keine Stellung" - dann zeichnet das
    Panel gar keinen Ring. Der Wert ist immer derselbe, den auch die
    Zweitzeile nennt, damit Ring und Text nicht auseinanderlaufen.
    """
    try:
        return max(0, min(100, int(round(float(value)))))
    except (TypeError, ValueError):
        return None


def _apply_order(uuids: list, order: list | None) -> list:
    """Wendet eine gespeicherte Wunsch-Reihenfolge auf eine natuerliche Liste
    an: erst die Eintraege aus 'order' (in dieser Reihenfolge, nur soweit noch
    vorhanden), danach alle uebrigen (neue/noch nicht einsortierte) in ihrer
    natuerlichen Reihenfolge - die verschwinden also nicht, sondern haengen
    sich hinten an. Kein 'order' -> unveraendert."""
    if not order:
        return uuids
    present = set(uuids)
    chosen = [u for u in order if u in present]
    chosen_set = set(chosen)
    return chosen + [u for u in uuids if u not in chosen_set]


def _nach_reihe(werte: list, reihe) -> list:
    """werte in der Folge von reihe, der Reihenfolge, die sich eine Seite beim
    Aufruf gemerkt hat (App.aufruf_route: aktive Mitglieder zuerst, eingefroren,
    damit beim Live-Tick keine Zeile springt). Was reihe nicht kennt (seitdem
    dazugekommen), steht dahinter in der bisherigen Folge. Ohne reihe (keine
    Liste) unveraendert."""
    if not isinstance(reihe, list):
        return list(werte)
    rang: dict = {}
    for i, w in enumerate(reihe):
        rang.setdefault(w, i)
    return sorted(werte, key=lambda w: rang.get(w, len(reihe)))


@functools.lru_cache(maxsize=4096)   # Namen der Anlage, je Takt vielfach gebraucht
def _clean(name: str) -> str:
    return re.sub(r"^[^0-9A-Za-zÄÖÜäöü]+", "", name or "").strip() or (name or "")

_STAT_ROW = re.compile(r"<S\s([^>]*?)/?>")
_STAT_ATTR = re.compile(r'(\w+)="([^"]*)"')


def _parse_stat_xml(text: str) -> list:
    """Loxone-Statistik-Monatsdatei -> [(sekunden, [werte ...])], zeitlich sortiert.

    Jede Zeile ist <S T="JJJJ-MM-TT hh:mm:ss" V="1.23"/>; bei mehreren
    Ausgaengen stehen weitere Wert-Attribute in Ausgangsreihenfolge dahinter.
    Gelesen wird deshalb jedes Attribut ausser T in Dokumentreihenfolge, ohne
    Annahme ueber seinen Namen. Per Regex statt XML-Parser: die Datei ist flach,
    und so gibt es keine Entitaeten-Aufloesung. Zeitstempel sind Ortszeit des
    Miniservers und werden als Wanduhr-Sekunden (timegm) gefuehrt, damit Server
    und Panel ohne Zeitzonenrechnung dieselbe Uhrzeit zeigen."""
    out = []
    for m in _STAT_ROW.finditer(text or ""):
        ts, vals = None, []
        for name, raw in _STAT_ATTR.findall(m.group(1)):
            if name == "T":
                try:
                    ts = calendar.timegm(datetime.strptime(raw, "%Y-%m-%d %H:%M:%S").timetuple())
                except ValueError:
                    ts = None
            else:
                try:
                    vals.append(float(raw))
                except ValueError:
                    vals.append(None)
        if ts is not None and vals:
            out.append((ts, vals))
    out.sort(key=lambda r: r[0])
    return out


def _stat_fmt(fmt) -> tuple[int, str]:
    """Loxone-Zahlenformat -> (Nachkommastellen, Einheit). Zwei Schreibweisen:
    printf wie bei `statistic` ("%.1f °C", "%.0f%", "%.0fLx") und die Maske von
    `statisticV2` ("0,000kW", "0,0kWh", "0,00€"). Ohne Format -> (0, "")."""
    s = str(fmt or "")
    m = re.search(r"%(?:\.(\d+))?[fd]", s)
    if m:
        return int(m.group(1) or 0), s[m.end():].replace("%%", "%").strip()
    m = re.match(r"^[#0]+(?:[.,]([#0]+))?(.*)$", s.strip())
    if m:
        return len(m.group(1) or ""), m.group(2).strip()
    return 0, ""


def _stat_thin(pts: list, t0: int, t1: int, n: int, digital: bool) -> list:
    """Linie auf hoechstens n Punkte ausduennen: je Zeitfenster der Mittelwert
    (Analog) bzw. das Maximum (Digital: ein kurzes "Ein" soll sichtbar bleiben)."""
    if len(pts) <= n or t1 <= t0:
        return pts
    w = (t1 - t0) / n
    buckets: dict[int, list] = {}
    for t, v in pts:
        buckets.setdefault(min(n - 1, max(0, int((t - t0) / w))), []).append((t, v))
    out = []
    for b in sorted(buckets):
        items = buckets[b]
        if digital:
            out.append((items[-1][0], max(v for _, v in items)))
        else:
            out.append((int(sum(t for t, _ in items) / len(items)),
                        sum(v for _, v in items) / len(items)))
    return out


def _stat_buckets(pts: list, edges: list, t_end: int) -> list:
    """Zeitgewichteter Mittelwert je Abschnitt [edges[i], edges[i+1]). Ein Messwert
    gilt bis zum naechsten (Treppe) - so stimmt das auch fuer Digitalwerte, die nur
    bei Aenderung aufgezeichnet werden: der Mittelwert ist dann der Ein-Anteil.
    Abschnitte ohne bekannten Wert oder nach t_end -> None."""
    out, k, n = [], 0, len(pts)
    for a, b in zip(edges, edges[1:]):
        b2 = min(b, t_end)
        while k + 1 < n and pts[k + 1][0] <= a:
            k += 1
        if b2 <= a or not n or pts[0][0] >= b2:
            out.append(None)
            continue
        acc = dur = 0.0
        j = k
        while j < n and pts[j][0] < b2:
            t, v = pts[j]
            lo, hi = max(a, t), min(b2, pts[j + 1][0] if j + 1 < n else t_end)
            if hi > lo:
                acc += v * (hi - lo)
                dur += hi - lo
            j += 1
        out.append(acc / dur if dur else None)
    return out


def _stat_day_range(pts: list, edges: list, t_end: int) -> list:
    """Tiefst- und Hoechstwert je Abschnitt, mit dem Stand, der zu Beginn des
    Abschnitts galt. Abschnitte ohne bekannten Wert oder nach t_end -> None."""
    out = []
    for a, b in zip(edges, edges[1:]):
        if a >= t_end:
            out.append(None)
            continue
        vals = [v for t, v in pts if a <= t < min(b, t_end + 1)]
        prev = [v for t, v in pts if t < a]
        if prev:
            vals.append(prev[-1])
        out.append((min(vals), max(vals)) if vals else None)
    return out


def _stat_bars(pts: list, edges: list) -> list:
    """Zaehlerstaende -> Verbrauch je Abschnitt [edges[i], edges[i+1]).

    Summiert von Messpunkt zu Messpunkt: Grundlage ist der letzte Stand davor
    (pts beginnt mit dem letzten Wert vor dem Fenster, falls bekannt; sonst ist
    der erste Stand die Basis). Faellt der Stand auf weniger als die Haelfte,
    wurde der Zaehler zurueckgesetzt und zaehlt ab 0 weiter. Ein kleiner
    Ruecksprung (Rundung, 1000,5 -> 1000,4) ist kein Verbrauch, sonst ergaebe
    er einen Balken in Hoehe des ganzen Zaehlerstands."""
    out, i, prev = [], 0, None
    while i < len(pts) and pts[i][0] < edges[0]:
        prev = pts[i][1]
        i += 1
    for a, b in zip(edges, edges[1:]):
        use = 0.0
        while i < len(pts) and pts[i][0] < b:
            v = pts[i][1]
            if prev is not None:
                if v >= prev:
                    use += v - prev
                elif v < prev / 2:
                    use += v              # zurueckgesetzt: ab 0 weitergezaehlt
            prev = v
            i += 1
        out.append((a, use))
    return out


def _hex_rgb(value) -> str | None:
    """#RRGGBB / #RGB -> \"r,g,b\" (fuer rgba() mit variabler Deckkraft). None bei ungueltig."""
    h = str(value or "").lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return None
    try:
        return f"{int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)}"
    except ValueError:
        return None


def _config() -> dict:
    # Reihenfolge: geschriebene loxpanel.cfg (Settings-Seite) -> Env (Docker) -> Beispiel.
    base = _CFGDIR
    f = base / "loxpanel.cfg"
    if f.is_file():
        try:
            ms = json.loads(f.read_text(encoding="utf-8")).get("miniserver", {})
        except ValueError:
            ms = {}
        if ms.get("host"):
            return ms
    env = os.environ
    if env.get("LOXPANEL_MS_HOST"):
        return {
            "host": env["LOXPANEL_MS_HOST"],
            "user": env.get("LOXPANEL_MS_USER", ""),
            "pass": env.get("LOXPANEL_MS_PASS", ""),
            "port": int(env.get("LOXPANEL_MS_PORT") or 443),
            "verify_tls": env.get("LOXPANEL_MS_VERIFY_TLS", "false").lower() in ("1", "true", "yes"),
        }
    # Beispiel-Config nur nutzen, wenn vorhanden. Beim LoxBerry-Plugin verdeckt
    # das (leere) Daten-Volume die Image-Beispieldatei -> darf NICHT crashen.
    # Ohne jede Config startet der Server trotzdem (Zugang via /settings).
    ex = base / "loxpanel.cfg.example"
    if ex.is_file():
        try:
            return json.loads(ex.read_text(encoding="utf-8")).get("miniserver", {})
        except ValueError:
            pass
    return {}


def _audio_config() -> dict:
    """Audio-Backend-Config (Loxone-Audioserver / MS4H auf Port 7091).

    Aus loxpanel.cfg `audio`-Block: {"host": "10.0.2.2", "port": 7091}.
    Fehlt `host`, wird er aus einer roomfav-Cover-URL abgeleitet (die zeigen
    auf den Audioserver, z.B. http://10.0.2.2:7092/...), sobald verfügbar.
    """
    base = _CFGDIR
    f = base / "loxpanel.cfg"
    if not f.is_file():
        f = base / "loxpanel.cfg.example"
    try:
        cfg = json.loads(f.read_text(encoding="utf-8")).get("audio", {})
    except (ValueError, OSError):
        return {}
    return cfg if isinstance(cfg, dict) else {}


def _audiometa_config() -> dict:
    """Metadaten-Quelle Audioserver4Home/Sonn (REST /api/v1/zones, Port 7090).

    Aus loxpanel.cfg `audiometa`-Block: {"host": "10.0.0.55", "port": 7090,
    "enabled": true}. Sonns AudioZoneV2-Ausgaenge liefern ueber das Loxone-
    Protokoll KEINE Track-Metadaten; dieser Block fuellt Cover/Titel/Interpret
    per Namensabgleich aus der Sonn-API nach.
    """
    base = _CFGDIR
    f = base / "loxpanel.cfg"
    if not f.is_file():
        f = base / "loxpanel.cfg.example"
    try:
        cfg = json.loads(f.read_text(encoding="utf-8")).get("audiometa", {})
    except (ValueError, OSError):
        return {}
    return cfg if isinstance(cfg, dict) else {}

# Eigene Kameras (reine Ueberwachungskameras) liegen mit im intercom-Block der
# loxpanel.cfg unter "cam_<id>" mit Namen; Intercoms unter ihrer Loxone-UUID.
_CAM_ID_RE = re.compile(r"^(cam_[a-z0-9]{4,16}|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{16})$")


def _audiometa_sekunden(am: dict, schluessel: str, standard: float) -> float:
    """Eine Zeit (s) des Audioserver-Ereignis-Clients aus loxpanel.cfg
    audiometa.<schluessel> (retry_interval, response_timeout). Ohne gueltigen
    Wert `standard` (AudioEventClient.NEU_VERSUCH_S bzw. PRUEF_ZEITLIMIT_S)."""
    wert = am.get(schluessel) if isinstance(am, dict) else None
    if isinstance(wert, (int, float)) and not isinstance(wert, bool) and math.isfinite(wert) and wert > 0:
        return float(wert)
    if wert is not None:
        log.warning("loxpanel.cfg: audiometa.%s %r ungueltig, es gelten %s s", schluessel, wert, standard)
    return float(standard)


def _intercom_config() -> dict:
    base = _CFGDIR
    f = base / "loxpanel.cfg"
    if not f.is_file():
        f = base / "loxpanel.cfg.example"
    try:
        cfg = json.loads(f.read_text(encoding="utf-8")).get("intercom", {})
    except (ValueError, OSError):
        return {}
    for k, v in cfg.items():
        if isinstance(v, dict) and isinstance(v.get("url"), str):
            v["url"] = v["url"].strip()
        elif isinstance(v, str):
            cfg[k] = v.strip()
    return cfg

# Zugangsdaten in Kamera-URLs (user:pass@host oder ?-pwd=...): an die Config nur maskiert
# ausliefern; beim Speichern stehen gebliebene Platzhalter durch die gespeicherten Werte ersetzen.
URL_MASK = "\u2022" * 6
# Parameternamen mit Zugangsdaten (Vergleich nach unquote, ohne Gross/Klein): feste Namen
# gaengiger Kameras (Hikvision -pwd, Instar loginpas, Base64 auth=...) und Namen, die auf
# pass/pwd/secret/token enden (user_password, loginpass ...)
_URL_PW_NAME_RE = re.compile(
    r"-?(?:pwd|pass|password|passwd|pw|psw|pin|token|key|loginpas|auth|apikey|api_key|"
    r"access_token|secret)|[a-z0-9_.-]*(?:pass|passwd|password|pwd|psw|secret|token)", re.I)
_URL_Q_RE = re.compile(r"([?&;])([^=&#;?]+)=([^&#;]*)")
_URL_SCHEME_RE = re.compile(r"^[a-z][a-z0-9+.-]*://", re.I)
_URL_HOST_RE = re.compile(r"(?:\[[0-9a-f:.]+\]|[a-z0-9._~%-]+)(?::\d*)?", re.I)


def _clean_crop(v) -> dict | None:
    """Bildausschnitt einer Kamera: Fokuspunkt x/y (0..100 %), Zoom z (1..3),
    fit "cover" (fuellen, Standard) oder "contain" (ganzes Bild), bei "contain" bg
    "card"/"blur" fuer die freien Raender. None = Standard."""
    if not isinstance(v, dict):
        return None
    try:
        x = max(0.0, min(100.0, float(v.get("x", 50))))
        y = max(0.0, min(100.0, float(v.get("y", 50))))
        z = max(1.0, min(3.0, float(v.get("z", 1))))
    except (TypeError, ValueError):
        return None
    fit = "contain" if v.get("fit") == "contain" else "cover"
    if fit == "cover" and abs(x - 50) < 0.5 and abs(y - 50) < 0.5 and z < 1.01:
        return None
    out = {"x": round(x, 1), "y": round(y, 1), "z": round(z, 2), "fit": fit}
    if fit == "contain":   # freie Raender: Kartenfarbe (Standard) oder Bild verwischt fortgesetzt
        out["bg"] = "blur" if v.get("bg") == "blur" else "card"
    return out

PUSHLOG_KEEP = 3


def _pushlog_load() -> dict:
    try:
        d = json.loads(PUSHLOG_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: v[:PUSHLOG_KEEP] for k, v in d.items() if isinstance(v, list)} if isinstance(d, dict) else {}

DIAG_MAX = 5 * 1024 * 1024
DIAG_KEEP = 2


def _diag_config() -> bool:
    try:
        d = _load_cfg().get("diag")
    except Exception:
        return False
    return bool(d.get("on")) if isinstance(d, dict) else False


def _cmd_watch_config() -> bool:
    """Befehls-Monitoring: das Panel wartet auf die Quittung jedes Befehls und
    meldet, wenn keine kommt. In der Config ausgeblendet, immer an: ein
    gespeichertes `cmdwatch.on=false` wird ignoriert (Einstellung und API
    /api/settings/cmdwatch bleiben im Code)."""
    return True


def _night_config() -> dict:
    """Nachtmodus-Block aus loxpanel.cfg `night`: {"control": "<uuid>"}. Der
    `active`-State dieses Bausteins schaltet den Nachtmodus. Leer = kein
    Ausloeser, dann entscheiden die Sonnenzeiten."""
    base = _CFGDIR
    f = base / "loxpanel.cfg"
    if not f.is_file():
        f = base / "loxpanel.cfg.example"
    try:
        cfg = json.loads(f.read_text(encoding="utf-8")).get("night", {})
    except (ValueError, OSError):
        return {}
    return cfg if isinstance(cfg, dict) else {}

_HHMM_RE = re.compile(r"^\s*([01]?\d|2[0-3]):([0-5]\d)\s*$")


def _hhmm_clean(v, default: str) -> str | None:
    """'H:MM'/'HH:MM' -> 'HH:MM'. Leer/None -> default, ungueltig -> None."""
    if v is None or str(v).strip() == "":
        return default
    m = _HHMM_RE.match(str(v))
    return f"{int(m.group(1)):02d}:{m.group(2)}" if m else None


def _hhmm_min(v: str) -> int:
    h, _, m = v.partition(":")
    return int(h) * 60 + int(m)


def _clock_night(cur_min: int, frm: str, to: str) -> bool:
    """Feste Uhrzeit: Nacht von `frm` (inkl.) bis `to` (exkl.), auch ueber
    Mitternacht (22:00-06:30). frm == to bedeutet: nie Nacht."""
    a, b = _hhmm_min(frm), _hhmm_min(to)
    if a == b:
        return False
    return (a <= cur_min < b) if a < b else (cur_min >= a or cur_min < b)


def _night_source(cfg: dict | None) -> str:
    """Nachtquelle aus dem night-Block: 'loxone' | 'sun' | 'clock'.
    Migration: ohne `source` zaehlt ein gesetzter `control` als Loxone-Quelle,
    sonst Sonnenzeiten (bisheriges Verhalten)."""
    cfg = cfg if isinstance(cfg, dict) else {}
    src = cfg.get("source")
    if src in ("loxone", "sun", "clock"):
        return src
    return "loxone" if str(cfg.get("control") or "").strip() else "sun"


def _wx_override_coords(cal) -> tuple[float, float] | None:
    """In der Config eingetragener Standort (calendar.lat/lon) als Paar, sonst None.
    Uebersteuert den Standort des Miniservers (Sonnenzeiten, Open-Meteo)."""
    if not isinstance(cal, dict):
        return None
    try:
        lat, lon = float(cal.get("lat")), float(cal.get("lon"))
    except (TypeError, ValueError):
        return None
    if -90 <= lat <= 90 and -180 <= lon <= 180:
        return lat, lon
    return None


def _calendar_config() -> dict:
    """Kalender-/Wetter-Block aus loxpanel.cfg `calendar`:
    {"sources": [{"name": "Familie", "url": "...", "color": "#e0a24d"}, ...],
     "holiday_url": "...", "name": "Family", "colors": true, "sv_events": 3,
     "lat": 47.07, "lon": 15.44, "days": 14, "fore_days": 4}.
    Steuert die Front (Screensaver). Eine aeltere einzelne `ical_url` wird von
    front_info.calendar_sources() als erste Quelle mitgelesen."""
    base = _CFGDIR
    f = base / "loxpanel.cfg"
    if not f.is_file():
        f = base / "loxpanel.cfg.example"
    try:
        cfg = json.loads(f.read_text(encoding="utf-8")).get("calendar", {})
    except (ValueError, OSError):
        return {}
    return cfg if isinstance(cfg, dict) else {}


def _spot_zeit(dt):
    return dt.strftime("%d.%m. %H:%M")


def _prognose_lesen(wert) -> list | None:
    """Antwort von getForecasts (Strompreis-Optimierer, Strukturdoku 16.0): eine
    JSON-Liste [{u, v, s, e, planned}] mit dem Wert je Intervall, Start und Ende
    in Unix-UTC und planned, wenn der Baustein den Ausgang dann einschaltet;
    als Text oder schon als Liste. -> [(start, ende, wert, geplant)] nach Start
    sortiert; Eintraege ohne endliche Zahl oder mit Ende nicht nach dem Start
    fallen weg. None, wenn die Antwort keine Liste ist."""
    if isinstance(wert, str):
        try:
            wert = json.loads(wert)
        except ValueError:
            return None
    if not isinstance(wert, list):
        return None
    out = []
    for e in wert:
        if not isinstance(e, dict):
            continue
        try:
            s, en, v = int(e["s"]), int(e["e"]), float(e["v"])
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        if math.isfinite(v) and en > s:
            out.append((s, en, v, e.get("planned") is True))
    return sorted(out)

# Panel-/Config-/Settings-HTML immer frisch ausliefern: der Kiosk-Chromium
# cachte die Seite sonst heuristisch und zeigte nach einem Update die alte
# Version (aufklappende Auswahl etc. griff nicht) bis der Profil-Cache geleert
# wurde. no-cache erzwingt Revalidierung -> Updates greifen sofort.
_NOCACHE = {"Cache-Control": "no-cache, no-store, must-revalidate"}
# Oberflaechen-Dateien je Dateistand (mtime/Groesse) einmal lesen und vorkomprimieren.
# Statt no-store: no-cache + ETag -> der Browser fragt bei JEDEM Laden nach (Updates
# greifen sofort wie bisher), bekommt bei unveraendertem Stand aber nur 304 ohne Inhalt.
_WEB_CACHE: dict = {}   # path -> (stand, roh, gzip, etag)
_WEB_HDR = {"Cache-Control": "no-cache, must-revalidate", "Vary": "Accept-Encoding"}
# Update-Pruefung fuer die Config-Anzeige: dieselbe release.cfg, die LoxBerrys
# Auto-Update liest (plugin.cfg -> RELEASECFG). Installiert wird weiter nur ueber
# die LoxBerry-Pluginverwaltung - hier nur der Hinweis.
RELEASE_CFG_URL = ("https://raw.githubusercontent.com/actionhero-zz/tilebert/"
                   "main/release.cfg")
_UPD_CACHE: dict = {"ts": 0.0, "latest": ""}


def _ver_tuple(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v or "")[:4])


def _push_filter(request: web.Request, d: dict) -> tuple:
    """panel/device-Filter aus Query ODER JSON lesen."""
    return (str(d.get("panel") or request.query.get("panel") or ""),
            str(d.get("device") or request.query.get("device") or ""))


async def _json_or_empty(request: web.Request) -> dict:
    if request.method == "POST":
        try:
            return await request.json()
        except (ValueError, aiohttp.ContentTypeError):
            return {}
    return {}

# Fehler in der Live-Schleife (alle 0,3 s je Panel) nur einmal je 5 min mit
# Traceback melden - eine dauerhaft kaputte Ansicht fuellte sonst das Log.
_EXC_SEEN: dict = {}
_WARN_SEEN: set = set()


def _log_once_warn(key, msg: str, *args) -> None:
    """Warnung je Schluessel nur einmal (Render laeuft ~3x/s je Panel)."""
    if key in _WARN_SEEN:
        return
    if len(_WARN_SEEN) > 1000:
        _WARN_SEEN.clear()
    _WARN_SEEN.add(key)
    log.warning(msg, *args)

# Loxone-UUID (ggf. mit Unterbaustein "/AI1"), Befehl nur aus harmlosen Zeichen
IRC_COMFORT_OFF_MAX = 5.0   # K: setComfortModeTemp ist ein Offset zur Komforttemperatur


def _cmd_plausible(cmd: str) -> bool:
    """Serverseitige Grenzen fuer Werte, die der Miniserver ungeprueft uebernimmt.
    setComfortModeTemp/<v> (IRCv2) ist ein Offset; das Panel bietet nur +-5 K an.
    0.20.34 sandte versehentlich die Zieltemperatur (/24.5 -> Komfort 48,5 °C)."""
    if cmd.startswith("setComfortModeTemp/"):
        try:
            v = float(cmd.split("/", 1)[1])
        except ValueError:
            return False
        return math.isfinite(v) and abs(v) <= IRC_COMFORT_OFF_MAX + 1e-9
    return True

_UUID_CMD_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{16}(/[A-Za-z0-9_]+)?$")
# /cover holt nur Adressen, die der Server selbst als Cover ins Panel gegeben hat (cover_link). Sonst
# waere /cover?u=<beliebig> ein Abrufdienst im Heimnetz, auch fuer fremde Webseiten (<img src=...>).
_COVER_LINKS: dict[str, None] = {}
_COVER_LINKS_MAX = 2000


def cover_link(url) -> str:
    """Cover-Adresse (Audioserver, Netz) -> /cover?u=... fuers Panel, "" ohne Adresse."""
    url = str(url or "")
    if not url:
        return ""
    _COVER_LINKS.pop(url, None)
    _COVER_LINKS[url] = None
    while len(_COVER_LINKS) > _COVER_LINKS_MAX:
        _COVER_LINKS.pop(next(iter(_COVER_LINKS)))
    return "/cover?u=" + quote(url, safe="")


def cover_bekannt(url: str) -> bool:
    return url in _COVER_LINKS


async def lies_bis(strom, grenze: int) -> bytes:
    """Antwort ganz lesen, hoechstens grenze + 1 Byte. strom.read(n) allein liefert nur das
    erste angekommene Stueck: Cover fehlte dann der untere Teil."""
    buf = bytearray()
    while len(buf) <= grenze and (teil := await strom.read(grenze + 1 - len(buf))):
        buf += teil
    return bytes(buf)


_AUDIO_V2_EXTRA_RE = re.compile(r"^(?:shuffle/[01]|repeat/[013])$")
_CMD_OK_RE = re.compile(r"^(?:-\d+(?:\.\d+)?|[A-Za-z0-9_%][A-Za-z0-9_ .,:;/+()=%\-]*)$")   # % am Anfang: kodierter Text (z. B. "Über")   # temp(..), hsv(..), %XX (Weckername)
# Prozentkodierung nur als %XX und nie fuer Pfad-/Query-Zeichen (/ . \ ? # NUL)
_CMD_BAD_PCT_RE = re.compile(r"%(?![0-9A-Fa-f]{2})|%(?:2[EeFf]|5[Cc]|3[Ff]|23|[01][0-9A-Fa-f]|7[Ff])")


def _presence_de(txt: str) -> str:
    """Infotext des Praesenzmelders: Loxone liefert ihn teils englisch ("Off / Lock")
    -> eindeutschen (Kachel und Detailseite gleich)."""
    _de = {"on": "An", "off": "Aus", "lock": "Gesperrt", "locked": "Gesperrt",
           "presence": "Anwesend", "absence": "Abwesend", "active": "Aktiv"}
    return re.sub(r"[A-Za-z]+", lambda m: _de.get(m.group(0).lower(), m.group(0)), txt or "")


def _log_exc_limited(key, msg: str, *args) -> None:
    now = time.monotonic()
    if now - _EXC_SEEN.get(key, -1e9) >= 300:
        if len(_EXC_SEEN) > 500:
            _EXC_SEEN.clear()
        _EXC_SEEN[key] = now
        log.exception(msg + " (weitere gleiche Meldungen 5 min still)", *args)
    else:
        log.debug(msg, *args, exc_info=True)


def _connect_err(out: str, default: str) -> str:
    """Fehlertext zu 'adb connect': neuer Server = neuer adb-Schluessel -> Gerät fragt erst 'USB-Debugging zulassen?'."""
    if re.search(r"authenticat|unauthorized", out or "", re.I):
        return "adb nicht freigegeben. Tippe am Gerät bei „USB-Debugging zulassen?“ auf „Immer erlauben“ und versuche es noch einmal."
    return default

# Icons vom Miniserver: nur Dateinamen bzw. EIN Ordner (IconsFilled/x.svg) und
# keine Befehls-/Datenpfade. Sonst liesse sich ueber /icon?p=jdev/sps/io/<uuid>/On.png
# mit dem Token des Servers jeder Miniserver-Befehl ausloesen (Sicherheits-Audit).
_ICON_PATH_RE = re.compile(r"^[A-Za-z0-9_\- ]+(/[A-Za-z0-9_\-. ]+)?\.(svg|png)$")
_ICON_DENY = {"jdev", "dev", "data", "stats", "sps", "audio", "admin", "upgrade", "update", "ws", "binstatisticdata"}


def _icon_path_ok(p: str) -> bool:
    return bool(p) and ".." not in p and bool(_ICON_PATH_RE.match(p)) \
        and p.split("/", 1)[0].lower() not in _ICON_DENY


for _g in GRID_SIZES.values():               # Raum-/Kategorie-Kacheln wie Baustein-Kacheln
    _g["room"] = _g["cat"] = _g["tile"]


_MSICONS: list | None = None


def _msicons_names() -> list:
    global _MSICONS
    if _MSICONS is None:
        try:
            _MSICONS = sorted({ln.strip() for ln in _MSICONS_FILE.read_text().splitlines()
                               if _LOXLIB_NAME.match(ln.strip())})
        except OSError:
            _MSICONS = []
    return _MSICONS


_diag_handler: logging.Handler | None = None


def _diag_apply(on: bool) -> None:
    """Datei-Protokoll an-/abschalten (wirkt sofort, ohne Neustart)."""
    global _diag_handler
    import logging.handlers
    lp = logging.getLogger("loxpanel")
    if on and _diag_handler is None:
        try:
            h = logging.handlers.RotatingFileHandler(DIAG_FILE, maxBytes=DIAG_MAX,
                                                     backupCount=DIAG_KEEP, encoding="utf-8")
        except OSError as err:
            log.warning("Diagnose-Log nicht moeglich: %s", err)
            return
        h.setLevel(logging.DEBUG)
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s"))
        root = logging.getLogger()
        for other in root.handlers:              # Konsole (LoxBerry-Log) bleibt bei INFO
            if other.level == logging.NOTSET:
                other.setLevel(logging.INFO)
        root.addHandler(h)
        lp.setLevel(logging.DEBUG)
        _diag_handler = h
        log.info("Diagnose-Log an (%s, Version %s)", DIAG_FILE.name, APP_VERSION)
    elif not on and _diag_handler is not None:
        log.info("Diagnose-Log aus")
        logging.getLogger().removeHandler(_diag_handler)
        _diag_handler.close()
        _diag_handler = None
        lp.setLevel(logging.NOTSET)
