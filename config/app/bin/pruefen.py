"""Pruefen der Konfiguration vor dem Speichern: Panel-Profile, Geraete, Design (theme.ui),
Kategorien. Reine Funktionen (Eingabe -> bereinigte Kopie), ohne App. Liegt ueber gemeinsam
und konfig (beide importieren pruefen nie)."""
from __future__ import annotations

import math
import re

import theme_colors
from gemeinsam import (
    _UUID_RE,
    AMBIENT_BG_MODES,
    AMBIENT_MODES,
    DEVICE_MODELS,
    DISPLAY_DRIVERS,
    PANEL_ID_RESERVED,
    PANEL_STANDARD,
    STAT_RANGES,
    STAT_TILE_STYLES,
    TILE_NAME_MAX,
    VALID_TABS,
    _clean,
    _clean_icon,
    _clean_lang,
    _clean_prefs,
    _clean_scale,
    _color_ok,
    _grid,
    _is_layout_tab,
    _is_tab,
    _sanitize_layout,
    _sanitize_saver,
)


def _sanitize_panels(panels: dict) -> dict:
    out: dict = {}
    for pid, p in panels.items():
        if not isinstance(pid, str) or not pid or pid.startswith("_") \
                or pid in PANEL_ID_RESERVED or not isinstance(p, dict):
            continue
        e: dict = {}
        if p.get("title"):
            e["title"] = str(p["title"])[:40]
        tabs = [t for t in (p.get("tabs") or []) if _is_tab(t)][:4]
        e["tabs"] = tabs or list(VALID_TABS)
        e["rooms"] = [str(x) for x in (p.get("rooms") or []) if isinstance(x, str)]
        e["cats"] = [str(x) for x in (p.get("cats") or []) if isinstance(x, str)]
        # Raum-Panel: welche Kategorien des Raums als untere Tabs dienen
        # (max 4). Leer/fehlt = automatisch (erste 4 im Raum).
        rc = [str(x) for x in (p.get("roomCats") or []) if isinstance(x, str)][:4]
        if rc:
            e["roomCats"] = rc
        hide = [str(x) for x in (p.get("hide") or []) if isinstance(x, str)]
        if hide:
            e["hide"] = hide           # einzeln ausgeblendete Kacheln (panelweit)
        # Eigene Favoriten: Reihenfolge = Auswahlreihenfolge, Duplikate raus.
        # isinstance-Pruefung (nicht "if fav:") haelt eine bewusst geleerte
        # Liste von "noch nie konfiguriert" auseinander (siehe _panel_export).
        if isinstance(p.get("favorites"), list):
            seen: set = set()
            fav = []
            for x in p["favorites"]:
                if isinstance(x, str) and x not in seen:
                    seen.add(x)
                    fav.append(x)
            e["favorites"] = fav[:300]
        if isinstance(p.get("alarmPop"), dict):
            ap = {k: v for k, v in p["alarmPop"].items()
                  if isinstance(k, str) and _UUID_RE.match(k) and isinstance(v, bool)}
            if ap:
                e["alarmPop"] = dict(list(ap.items())[:100])
        if p.get("alarmTone") is True:
            e["alarmTone"] = True
        # Kachel-Anordnung je Scope: Dict scope->Liste UUIDs, dedupliziert,
        # pro Scope gedeckelt. Nicht-String-Keys/Werte fallen raus.
        if isinstance(p.get("tileOrder"), dict):
            to = {}
            for k, v in p["tileOrder"].items():
                if not isinstance(k, str) or not isinstance(v, list):
                    continue
                seen2: set = set()
                lst = []
                for x in v:
                    if isinstance(x, str) and x not in seen2:
                        seen2.add(x); lst.append(x)
                if lst:
                    to[k] = lst[:300]
            if to:
                e["tileOrder"] = to
        dg = _grid((p.get("ui") or {}).get("grid"))    # Standardraster des Profils
        sv = _sanitize_saver(p.get("saver"), dg)
        if sv:
            e["saver"] = sv            # eigene Screensaver-Belegung
        if isinstance(p.get("tabIcons"), dict):
            ti = {k: ic for k, ic in ((k, _clean_icon(v)) for k, v in p["tabIcons"].items() if _is_tab(k)) if ic}
            if ti:
                e["tabIcons"] = ti     # eigenes Symbol je Tab
        if isinstance(p.get("layouts"), dict):
            lays = {}
            for k, v in p["layouts"].items():
                if _is_tab(k) and _is_layout_tab(k):
                    lay = _sanitize_layout(v, dg)
                    if lay:
                        lays[k] = lay
            if lays:
                e["layouts"] = lays    # Kachel-Raster je Tab
        ui = p.get("ui") or {}
        # Groessen genauso klemmen wie der globale Pfad (_sanitize_theme_ui)
        # und wie die Nachbarfelder unten - sonst nimmt der Panel-Override
        # jeden Wert an, waehrend die globale Einstellung auf 8..80 begrenzt
        # ist.
        cui = {k: max(8, min(32 if k == "saverFcSize" else 80, int(ui[k])))
               for k in ("iconSize", "nameSize", "subSize", "saverFcSize")
               if isinstance(ui.get(k), (int, float))}
        if ui.get("tileShadow"):
            cui["tileShadow"] = str(ui["tileShadow"])[:200]
        if ui.get("font"):
            cui["font"] = str(ui["font"])[:120]
        if ui.get("fontNum"):
            cui["fontNum"] = str(ui["fontNum"])[:120]
        if isinstance(ui.get("nudgeX"), (int, float)):
            cui["nudgeX"] = max(-40, min(40, ui["nudgeX"]))  # horiz. Versatz px
        if isinstance(ui.get("dpmsOff"), (int, float)):
            cui["dpmsOff"] = max(0, min(3600, int(ui["dpmsOff"])))  # Display aus nach Sek.
        if isinstance(ui.get("reloadHours"), (int, float)):
            cui["reloadHours"] = max(0, min(168, float(ui["reloadHours"])))  # Auto-Neustart Std.
        if isinstance(ui.get("nightDim"), (int, float)):
            cui["nightDim"] = max(0, min(90, int(ui["nightDim"])))    # Nachts abdunkeln in %
        if isinstance(ui.get("nightWake"), (int, float)):
            cui["nightWake"] = max(0, min(300, int(ui["nightWake"])))  # Aufhellen bei Beruehrung, Sek.
        if ui.get("prox") in ("open", "off"):
            cui["prox"] = ui["prox"]                 # Annaeherung (Standard "wake" wird nicht gespeichert)
        if ui.get("autoBright") is False:
            cui["autoBright"] = False                # Helligkeit nach Systemeinstellung statt Lichtsensor
        if ui.get("nightCam") is False:
            cui["nightCam"] = False                  # Kamera nachts immer live (Standard: nur bei Annaeherung)
        for k in ("brightMin", "brightMax"):
            if isinstance(ui.get(k), (int, float)) and not isinstance(ui.get(k), bool):
                cui[k] = max(1, min(100, int(ui[k])))   # Helligkeitsbereich in %
        if ui.get("cols") in (2, 3):
            cui["cols"] = int(ui["cols"])   # Spalten: 2 oder 3
        if ui.get("rows") in (2, 3):
            cui["rows"] = int(ui["rows"])   # Zeilen: 2 oder 3 (2x3 / 3x3)
        if ui.get("fill"):
            cui["fill"] = True              # Panel-Seite fuellt grosse Screens (quadratische Kacheln)
        if ui.get("split") is False:
            cui["split"] = False            # Split-Screen aus (4"-Panel: nur Panel-Seite)
        if ui.get("phone") is True:
            cui["phone"] = True             # Handy: Flaechen untereinander, Tabs unten
        if ui.get("bigValues") in (True, "on", "off"):
            cui["bigValues"] = "on" if ui["bigValues"] in (True, "on") else "off"   # Werte gross: Panel-Override
        if ui.get("devBtn") is True:
            cui["devBtn"] = True            # Zahnrad im Panelkopf (Einstellungen am Geraet), Standard aus
        if isinstance(ui.get("player"), str) and ui.get("player"):
            cui["player"] = ui["player"]    # Split-Layout: AudioZone-UUID fuer den festen Player
        if _color_ok(ui.get("textColor")):
            cui["textColor"] = ui["textColor"].strip()   # globale Schriftfarbe (Name)
        if _color_ok(ui.get("baseColor")):
            # Grundfarbe des Panel-Themes. Nur uebernehmen, wenn sich daraus
            # ueberhaupt ein tragfaehiger Satz bauen laesst - sonst stuende
            # eine Farbe in der Konfiguration, die das Panel ignoriert.
            _base = ui["baseColor"].strip()
            if theme_colors.derive(_base):
                cui["baseColor"] = _base
        _dz = theme_colors.clean_design(ui.get("design"))
        if _dz:
            cui["design"] = _dz             # Design: Vorlage + eigene Farben
        if ui.get("bold"):
            cui["bold"] = True                            # Kachel-Namen fett
        if ui.get("motion") in ("off", "mid", "full"):
            cui["motion"] = ui["motion"]    # Animationsstufe NUR fuer dieses Panel (Override)
        if ui.get("contrast") in ("on", "off"):
            cui["contrast"] = ui["contrast"]  # Mehr Kontrast NUR fuer dieses Panel (Override)
        if ui.get("sceneLight") in ("on", "off"):
            cui["sceneLight"] = ui["sceneLight"]  # Szenen-Licht NUR fuer dieses Panel (Override)
        if ui.get("iconAnim") in ("on", "off"):
            cui["iconAnim"] = ui["iconAnim"]      # Animierte Symbole NUR fuer dieses Panel (Override)
        if ui.get("ambBg") in AMBIENT_BG_MODES:
            cui["ambBg"] = ui["ambBg"]              # Dashboard-Hintergrund (Verlauf oder eigenes Bild)
        if ui.get("ambClock") in AMBIENT_MODES:
            cui["ambClock"] = ui["ambClock"]        # Farbverlauf der Uhrzeit
        if ui.get("grid") in (2, "2"):
            cui["grid"] = 2                         # Standardraster 2x2 (Tabs + Dashboard)
        lang = _clean_lang(ui.get("lang"))
        if lang:
            cui["lang"] = lang                            # Panel-Sprache (Datum/Uhr, i18n)
        if cui:
            e["ui"] = cui
        st = p.get("states") or {}
        cst = {k: str(st[k]) for k in ("active", "good", "warn", "crit")
               if isinstance(st.get(k), str)}
        if cst:
            e["states"] = cst
        tiles = p.get("tiles")
        if isinstance(tiles, dict):
            ct = {}
            for cu, ov in tiles.items():
                if not isinstance(cu, str) or not isinstance(ov, dict):
                    continue
                e2 = {}
                for k in ("iconColor", "textColor", "bg", "border"):
                    if _color_ok(ov.get(k)):
                        e2[k] = ov[k].strip()
                if ov.get("font"):
                    e2["font"] = str(ov["font"])[:120]
                for bk in ("bold", "italic"):
                    if ov.get(bk) is True:
                        e2[bk] = True
                icc = _clean_icon(ov.get("icon"))
                if icc:
                    e2["icon"] = icc
                if ov.get("big") in ("on", "off"):
                    e2["big"] = ov["big"]       # Werte gross: immer / nie (fehlt = Panel-Standard)
                nm = ov.get("name")
                if isinstance(nm, str) and nm.strip():
                    e2["name"] = _clean(nm.strip())[:TILE_NAME_MAX]   # Kurzname auf der Kachel
                if ov.get("warn") in ("on", "off"):
                    e2["warn"] = ov["warn"]     # Warnen, solange an / aus
                lim = ov.get("limits")
                if isinstance(lim, dict):
                    cl = {k: float(lim[k]) for k in ("lo", "hi")
                          if isinstance(lim.get(k), (int, float)) and not isinstance(lim.get(k), bool)
                          and math.isfinite(lim[k])}
                    if cl:
                        e2["limits"] = cl       # Grenzwerte: unter lo / ueber hi = Hinweis
                if ov.get("chart") in STAT_RANGES:
                    e2["chart"] = ov["chart"]   # Mini-Verlauf in der Kachel, Wert = Zeitraum
                    if ov.get("chartStyle") in STAT_TILE_STYLES and ov["chartStyle"] != "trend":
                        e2["chartStyle"] = ov["chartStyle"]   # Tagesmuster / Tagesspanne
                if e2:
                    ct[cu] = e2
            if ct:
                e["tiles"] = ct
        out[pid] = e
    return out


def _panels_verworfen(roh: dict, sauber: dict, namen: dict | None = None) -> list[str]:
    """Was _sanitize_panels nicht uebernommen hat, als lesbare Pfade
    ("<Panel>: ui.cols", "<Panel>: tabs: foo"), damit der Konfigurator es
    meldet statt es still zu verlieren. Gemeldet wird nur, was einen Inhalt
    hatte: leere Werte (None, False, "", [], {}) nicht, begrenzte oder
    gekuerzte Werte (Groesse 100 -> 80, Titel auf 40 Zeichen) auch nicht -
    die kommen ja an. Standardwerte, die bewusst nicht gespeichert werden,
    stehen in PANEL_STANDARD. namen: UUID -> Bausteinname fuer lesbare
    Pfade (Kachel-Einstellungen stehen unter der UUID)."""
    namen = namen or {}

    def leer(v) -> bool:
        return v is None or v is False or (isinstance(v, str) and not v.strip()) \
            or (isinstance(v, (list, dict)) and not any(not leer(x) for x in
                                                        (v.values() if isinstance(v, dict) else v)))

    def standard(pfad: tuple, v) -> bool:
        for muster, wert in PANEL_STANDARD.items():
            if len(muster) == len(pfad) and all(m in ("*", p) for m, p in zip(muster, pfad)) \
                    and v == wert:
                return True
        return False

    def kurz(xs: list) -> str:
        return ", ".join(str(x) for x in xs[:3]) + (f" … (+{len(xs) - 3})" if len(xs) > 3 else "")

    out: list[str] = []

    def vergleich(r, s, pfad: tuple, name: str):
        if isinstance(r, dict):
            for k, v in r.items():
                if leer(v) or standard(pfad + (str(k),), v):
                    continue
                p = pfad + (str(k),)
                if isinstance(s, dict) and k in s:
                    vergleich(v, s[k], p, name)
                elif isinstance(v, (dict, list)):
                    # ganz weggefallen (z. B. ui nur mit Unbekanntem): die
                    # einzelnen Angaben darin nennen
                    vergleich(v, {} if isinstance(v, dict) else [], p, name)
                else:
                    out.append(f"{name}: {'.'.join(namen.get(x, x) for x in p)}")
        elif isinstance(r, list) and isinstance(s, list):
            werte = [x for x in r if not leer(x)]
            if all(isinstance(x, (str, int, float)) for x in werte):
                fehlt = [x for x in werte if x not in s]
                if fehlt:
                    out.append(f"{name}: {'.'.join(namen.get(x, x) for x in pfad)}: "
                               f"{kurz([namen.get(x, x) for x in fehlt])}")
            elif len(s) < len(werte):
                out.append(f"{name}: {'.'.join(namen.get(x, x) for x in pfad)}: "
                           f"{len(werte) - len(s)} von {len(werte)}")
            else:
                for i, (x, y) in enumerate(zip(werte, s)):
                    vergleich(x, y, pfad + (str(i + 1),), name)

    for pid, p in (roh or {}).items():
        if leer(p):
            continue
        if pid not in sauber:
            out.append(f"Panel „{pid}“")
        else:
            titel = str(p.get("title") or "").strip() if isinstance(p, dict) else ""
            vergleich(p, sauber[pid], (), titel or pid)
    return out


def _sanitize_devices(devices: dict, panel_ids: set) -> dict:
    """Geraete-Automatik validieren: Schluessel = Agent-Name; je Panel `auto`
    (bool) + `modes` = {Modusname -> Profil-Id}. Nur existierende Profile
    werden uebernommen; leere Geraete fallen weg."""
    out: dict = {}
    if not isinstance(devices, dict):
        return out
    for name, cfg in devices.items():
        if not isinstance(name, str) or not name.strip() or not isinstance(cfg, dict):
            continue
        modes = {}
        for mode, prof in (cfg.get("modes") or {}).items():
            if not isinstance(mode, str) or not isinstance(prof, str):
                continue
            mode = mode.strip()[:40]
            prof = prof.strip()
            if mode and prof and prof in panel_ids:
                modes[mode] = prof
        display = _sanitize_display(cfg.get("display"))
        model = cfg.get("model") if cfg.get("model") in DEVICE_MODELS else ""
        scale = _clean_scale(cfg.get("scale"))
        prefs = _clean_prefs(cfg.get("prefs"), panel_ids)
        if not modes and not display and not model and scale is None and not prefs and not cfg.get("fxm"):
            continue
        entry = {"auto": bool(cfg.get("auto", True)), "modes": modes}
        if display:
            entry["display"] = display
        if model:
            entry["model"] = model                 # Geraetetyp (s. DEVICE_MODELS)
            if DEVICE_MODELS[model]["os"] == "android" and cfg.get("fully"):
                entry["fully"] = True              # Fully Kiosk laeuft darauf
                if "nrestart" in cfg:              # Fully nachts neu starten (Vorgabe: Shelly an)
                    entry["nrestart"] = bool(cfg.get("nrestart"))
        if scale is not None:
            entry["scale"] = scale                 # Skalierung (sonst Vorgabe des Geraetetyps)
        if cfg.get("pm"):
            entry["pm"] = True                     # Panel-Werte schon auf das Geraet uebertragen (einmalig)
        if cfg.get("fxm"):
            entry["fxm"] = True                    # Effekte schon auf das Geraet uebertragen (einmalig)
        if prefs:
            entry["prefs"] = prefs                 # Toene, Abdunkeln, Praesenz, Helligkeit ... (s. _clean_prefs)
        out[name.strip()[:60]] = entry
    return out


def _sanitize_display(d) -> dict | None:
    """Display-Treiber eines Geraets: {driver: fully|wallpanel, host, port,
    password}. Ohne gueltigen Treiber oder Host -> None."""
    if not isinstance(d, dict):
        return None
    drv = str(d.get("driver") or "").strip().lower()
    if drv not in DISPLAY_DRIVERS:
        return None
    host = str(d.get("host") or "").strip()[:100]
    if not host:
        return None
    try:
        port = int(d.get("port") or DISPLAY_DRIVERS[drv])
    except (TypeError, ValueError):
        port = DISPLAY_DRIVERS[drv]
    return {"driver": drv, "host": host, "port": max(1, min(65535, port)),
            "password": str(d.get("password") or "")[:100]}


def _sanitize_theme_ui(ui: dict) -> dict:
    """Globale Darstellungs-ui (theme.json) validieren: nur bekannte Keys."""
    ui = ui or {}
    out: dict = {}
    for k in ("iconSize", "nameSize", "subSize", "saverFcSize"):
        if isinstance(ui.get(k), (int, float)):
            out[k] = max(8, min(32 if k == "saverFcSize" else 80, int(ui[k])))   # Wettervorschau: max. 32
    if ui.get("tileShadow"):
        out["tileShadow"] = str(ui["tileShadow"])[:200]
    if ui.get("font"):
        out["font"] = str(ui["font"])[:120]
    if ui.get("fontNum"):
        out["fontNum"] = str(ui["fontNum"])[:120]
    if _color_ok(ui.get("textColor")):
        out["textColor"] = ui["textColor"].strip()
    if _color_ok(ui.get("baseColor")) and theme_colors.derive(ui["baseColor"].strip()):
        out["baseColor"] = ui["baseColor"].strip()
    _dz = theme_colors.clean_design(ui.get("design"))
    if _dz:
        out["design"] = _dz
    if ui.get("bold"):
        out["bold"] = True
    lang = _clean_lang(ui.get("lang"))
    if lang:
        out["lang"] = lang
    # Wecker global aus (Ton + Aufwecken/Sprung zur Wecker-Ansicht). Default
    # an; nur bei explizitem False gespeichert (kompaktes JSON, wie bold).
    if ui.get("alarmsEnabled") is False:
        out["alarmsEnabled"] = False
    # Abgeschaltete Alarmbausteine (Alarm/Rauchmelder): nur Abgeschaltete speichern, neue sind automatisch aktiv
    if isinstance(ui.get("alarmOff"), list):
        ao = sorted({x.strip() for x in ui["alarmOff"] if isinstance(x, str) and re.fullmatch(r"[0-9A-Za-z_.-]{8,64}", x.strip())})[:200]
        if ao:
            out["alarmOff"] = ao
    # Animationen global an/aus (ein Schalter fuer alle --anim-*-Dauern im
    # Panel). Default an; nur bei explizitem "off" gespeichert.
    if ui.get("motion") in ("off", "mid"):
        out["motion"] = ui["motion"]
    # Mehr Kontrast (Schatten an Kacheln/Knoepfen). Default aus.
    if ui.get("contrast") == "on":
        out["contrast"] = "on"
    if ui.get("sceneLight") == "on":
        out["sceneLight"] = "on"
    if ui.get("bigValues") in (True, "on"):
        out["bigValues"] = "on"       # Werte gross auf Wert-Kacheln, Standard aus
    # Animierte Symbole: Default an; nur explizites "off" speichern.
    if ui.get("iconAnim") == "off":
        out["iconAnim"] = "off"
    # Licht per Doppeltipp aus. Default an; nur explizites False speichern.
    if ui.get("dblTapOff") is False:
        out["dblTapOff"] = False
    return out


def _sanitize_categories(cats) -> dict:
    """categories aus dem Config-Editor validieren. Wert = Farbe (nur Icon)
    oder {on,off} (Zustands-Ampel). Ungueltiges/leeres wird verworfen."""
    out: dict = {}
    if not isinstance(cats, dict):
        return out
    for k, v in cats.items():
        k = str(k).strip()
        if not k or k.startswith("_"):
            continue
        if isinstance(v, dict):
            e = {}
            if _color_ok(v.get("on")):
                e["on"] = str(v["on"]).strip()
            if _color_ok(v.get("off")):
                e["off"] = str(v["off"]).strip()
            if e:
                out[k[:40]] = e
        elif _color_ok(v):
            out[k[:40]] = str(v).strip()
    return out
