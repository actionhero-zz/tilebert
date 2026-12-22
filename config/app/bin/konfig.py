"""Konfiguration an EINER Stelle: Pfade (Programm- und Konfigurationsordner) und
Laden/Schreiben der Dateien im Config-Volume. Ohne Abhaengigkeit von webvisu, damit
der Server-Kern auch ausserhalb von LoxBerry/Docker laufen kann (Android-Plan).

_BINDIR  bin/ (Programm)            _APPDIR  Programmordner (bin/, webfrontend/, ...)
_CFGDIR  Config-Volume (panels.json, loxpanel.cfg, ...)"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

_BINDIR = Path(__file__).resolve().parent
_APPDIR = _BINDIR.parent
_CFGDIR = _APPDIR / "config"


_WEB = _APPDIR / "webfrontend" / "html"
HTML = _WEB / "panel.html"
CONFIG_HTML = _WEB / "config.html"
SETTINGS_HTML = _WEB / "settings.html"
I18N_JS = _WEB / "i18n.js"
# Eine Oberflaechen-Seite (panel.html ...) kann Teile aus dem Ordner <name>/ daneben
# einbinden: eine Zeile `<!--#teil panel/01-grund.css-->` wird durch die Datei ersetzt.
# Der Server liefert weiter EINE Datei aus (gleiche Bytes wie vor dem Aufteilen).
_TEIL_RE = re.compile(rb"^<!--#teil ([A-Za-z0-9_-]+/[A-Za-z0-9_-]+\.(?:css|js))-->\n", re.M)


def seite_teile(path: Path) -> list:
    """Teil-Dateien einer Seite (Ordner neben der HTML-Datei, gleicher Name ohne Endung)."""
    d = path.with_suffix("")
    return sorted(p for p in d.iterdir() if p.suffix in (".css", ".js")) if d.is_dir() else []


def seite_stand(path: Path) -> tuple:
    """Stand der Seite samt Teilen (Aenderungszeit, Groesse) - fuer Cache und Build-Kennung."""
    return tuple((p.stat().st_mtime_ns, p.stat().st_size) for p in [path, *seite_teile(path)])


def seite_bauen(path: Path) -> bytes:
    """Seite mit eingesetzten Teilen. Fehlt ein Teil, OSError (wie eine fehlende Seite)."""
    return _TEIL_RE.sub(lambda m: (path.parent / m.group(1).decode()).read_bytes(), path.read_bytes())
INSTALL_SH = _APPDIR / "deploy" / "install-agent.sh"
PANELS_FILE = _CFGDIR / "panels.json"
# Gelerntes Licht je Lichtszene (Helligkeit + Farbe), s. App._scene_light_learn
SCENE_LIGHT_FILE = _CFGDIR / "scene_light.json"
IRR_TIMER_FILE = _CFGDIR / "irrigation_timer.json"   # Bewaesserung: Ende der von tilebert gestarteten Zonen
CFG_FILE = _CFGDIR / "loxpanel.cfg"
CFG_EXAMPLE = _CFGDIR / "loxpanel.cfg.example"
# Eigene Klingelton-Dateien (Upload je Intercom) - persistiert im selben
# Volume wie loxpanel.cfg/panels.json, ueberlebt also Updates/Neustarts.
SOUNDS_DIR = _CFGDIR / "sounds"
BG_DIR = _CFGDIR / "bg"                 # eigene Dashboard-Hintergrundbilder je Panel (<id>.<ext>)
# Android-Panel-Launcher (android/panel-launcher, fertig gebaut) und der
# adb-Schluessel: der Schluessel liegt im Config-Volume, damit das einmal auf
# dem Panel bestaetigte "USB-Debugging zulassen" Container-Updates ueberlebt.
LAUNCHER_APK = _APPDIR / "android" / "LoxPanel-Launcher.apk"
LAUNCHER_VERSION_FILE = LAUNCHER_APK.with_suffix(".version")   # 1. Zeile versionCode, 2. versionName (schreibt build.sh)
ADB_HOME = _CFGDIR / "adb"
FULLY_DIR = ADB_HOME / "fully"   # geladene / hochgeladene Fully-Kiosk-APKs
MS_STATE_FILE = _CFGDIR / "ms_state.json"   # Gelerntes je Miniserver (IRCv2-Zeitbasis)


def _load_cfg() -> dict:
    for f in (CFG_FILE, CFG_EXAMPLE):
        if f.is_file():
            try:
                return json.loads(f.read_text(encoding="utf-8"))
            except ValueError:
                pass
    return {}


def _atomic_write(path: Path, text: str) -> None:
    """Schreibt text atomar: erst nach <datei>.tmp, fsync, dann os.replace, zum
    Schluss fsync auf das Verzeichnis (macht auch das Umbenennen dauerhaft). Ein
    Crash/Stromausfall mitten im Schreiben laesst so die alte, vollstaendige
    Datei stehen statt einer halben, kaputten (F5). Die .tmp wird bei einem
    Fehler wieder entfernt, damit keine Bruchstuecke liegen bleiben."""
    tmp = path.with_name(path.name + ".tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise
    try:                       # Verzeichnis-fsync: macht os.replace dauerhaft
        dfd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    except OSError:
        pass                   # nicht auf jeder Plattform/FS moeglich, best effort


def _write_cfg(cfg: dict) -> None:
    _atomic_write(CFG_FILE, json.dumps(cfg, indent=2, ensure_ascii=False) + "\n")

# ---- Geraete-Erkennung ----
# Jede Panel-Seite meldet beim Verbinden eine dauerhafte Kennung (uid) und einen
# Steckbrief (Bildschirm, Browser, Betriebssystem, Hardware; bei Fully Kiosk
# auch Hersteller/Modell/Android-ID/MAC). Browser kennen keine MAC-Adresse und
# die IP wechselt - Standard ist daher eine zufaellige ID, die das Geraet selbst
# speichert (localStorage + Cookie); Fully liefert eine feste Geraete-ID. Der
# Server merkt sich uid -> Name in config/devinfo.json, erkennt den Geraetetyp
# und legt das Geraet beim ersten Mal mit passenden Einstellungen an.
DEVINFO_FILE = _CFGDIR / "devinfo.json"
# Zuletzt gemeldeter Kiosk-Typ je Geraetename (tbview|fully), uebersteht Offline/Neustart
KIOSKLAST_FILE = _CFGDIR / "kiosk_last.json"


def load_devinfo() -> dict:
    try:
        d = json.loads(DEVINFO_FILE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def load_kiosk_last() -> dict:
    """kiosk_last.json laden (Name -> 'tbview'|'fully'; Reihenfolge = zuletzt gesehen am Ende)."""
    try:
        d = json.loads(KIOSKLAST_FILE.read_text(encoding="utf-8"))
        out = {str(k): v for k, v in d.items() if v in ("tbview", "fully")} if isinstance(d, dict) else {}
    except (OSError, ValueError):
        out = {}
    return out

# Loxone-Icon-Bibliothek: SVGs des LoxBerry-Plugins "loxoneicons", read-only in
# den Container gemountet (docker-compose). Fehlt der Mount/das Plugin, ist der
# Ordner leer -> die Icon-Quelle erscheint gar nicht. Ueber Env ueberschreibbar.
LOXLIB_DIR = os.environ.get("LOXPANEL_LOXLIB_DIR", "/app/loxone-icons/filled")
# Komplettkatalog der Loxone-Standard-Icons (IconsFilled/*.svg). Der Miniserver
# liefert JEDES davon ueber /icon aus, auch wenn es in der Struktur nicht benutzt
# wird - so steht die ganze Auswahl ohne Zusatz-Plugin bereit. Liste: Loxone-
# Konfigurator-Verzeichnis (via LoxBerry-Plugin LoxoneIcons), gegen einen
# Miniserver geprueft.
_MSICONS_FILE = _BINDIR / "loxone_icons.txt"
# ---- Taster-Historie: die letzten Ausloesungen je Taster (Detailansicht) ----
# Nur Anzeige: was ueber ein Panel gesendet wurde (mit Antwort des Miniservers)
# und was Loxone selbst meldet (App, Wandtaster, Logik: State "active" 0->1).
PUSHLOG_FILE = _CFGDIR / "pushlog.json"
# ---- Diagnose-Log (System -> Diagnose) ----
# Ausfuehrliches Protokoll zum Fehlersuchen: Server-Meldungen ab DEBUG, Panel-
# Ereignisse (Verbindungsabbrueche, JS-Fehler) und eine Statistik je Minute.
# Begrenzt auf DIAG_MAX * (DIAG_KEEP + 1) Byte, liegt im Konfig-Ordner (bleibt
# beim Update erhalten, wird nicht ins Backup aufgenommen).
DIAG_FILE = _CFGDIR / "diag.log"
DEFAULT_THEME = {"states": {"active": "#e0a24d", "good": "#52b881",
                            "warn": "#d6a24a", "crit": "#e2695f"}}


def vorgabe_kategorien() -> dict:
    """Mitgelieferte Kategorie-Farben (theme.example.json); {} ohne Datei."""
    try:
        v = json.loads((_CFGDIR / "theme.example.json").read_text(encoding="utf-8")).get("categories")
    except (OSError, ValueError, AttributeError):
        return {}
    return v if isinstance(v, dict) else {}


def load_theme() -> dict:
    theme = {"states": dict(DEFAULT_THEME["states"]), "categories": {},
             "ui": {"tabs": ["favoriten", "zentral", "raeume", "kategorien"],
                    "iconSize": 38, "nameSize": 18, "subSize": 15, "font": ""}}
    base = _CFGDIR
    f = base / "theme.json"
    if not f.is_file():
        f = base / "theme.example.json"   # Vorlage fuer frische Installationen
    if f.is_file():
        try:
            user = json.loads(f.read_text(encoding="utf-8"))
            for k in ("states", "categories", "ui"):
                v = user.get(k)
                if isinstance(v, dict):
                    theme[k].update({kk: vv for kk, vv in v.items() if not kk.startswith("_")})
        except ValueError:
            pass
    return theme


def load_panels() -> dict:
    """Panel-Profile aus config/panels.json (Auswahl per URL ?panel=<id>).

    Jedes Profil kann Theme-Overrides (ui/states) + Sichtbarkeits-Whitelists
    (rooms/cats als UUID ODER Name) + Tab-Auswahl tragen. Leere/fehlende
    Whitelist = alles sichtbar. Wird später von der LoxBerry-Config-Seite
    befuellt (Räume/Kategorien anklickbar pro Gerät).
    """
    f = _CFGDIR / "panels.json"
    if f.is_file():
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            p = data.get("panels")
            if isinstance(p, dict):
                return {k: v for k, v in p.items() if not k.startswith("_")}
        except ValueError:
            pass
    return {}


def load_devices() -> dict:
    """Geraete-Automatik aus config/panels.json (`devices`): pro physischem
    Panel (Schluessel = Agent-Name) eine Zuordnung Betriebsmodus -> Panel-Profil.
    Loxone schickt per virtuellem Ausgang nur den Modusnamen an /api/mode; der
    Server schaltet dann jedes Panel mit passender Zuordnung auf sein Profil um.
    """
    f = _CFGDIR / "panels.json"
    if f.is_file():
        try:
            d = json.loads(f.read_text(encoding="utf-8")).get("devices")
            if isinstance(d, dict):
                return d
        except ValueError:
            pass
    return {}

_FONT_DIR = _APPDIR / "webfrontend" / "fonts"
_APPICON_DIR = _APPDIR / "webfrontend" / "appicons"
CGI_TOKEN_FILE = _CFGDIR / ".cgi_token"
