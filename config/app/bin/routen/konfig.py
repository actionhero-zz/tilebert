"""HTTP: Konfiguration (Profile, Design, Bausteintypen, Raster, Hintergrund). Aus webvisu.py verschoben."""
from __future__ import annotations

import hashlib
import json
import re
from typing import TYPE_CHECKING

import aiohttp
import dienste.geraete
import dienste.statistik
import seiten.tabs
import theme_colors
import verteilung
from aiohttp import web
from gemeinsam import (
    _BG_MAX_BYTES,
    _BG_TYPES,
    DEVICE_MODELS,
    STAT_RANGES,
    THEME_UI_KEYS,
    _clean,
    _is_layout_tab,
    _is_tab,
    _json_or_empty,
    _loxlib_names,
    _msicons_names,
    bg_url,
    log,
)
from konfig import BG_DIR
from pruefen import (
    _panels_verworfen,
    _sanitize_categories,
    _sanitize_panels,
    _sanitize_theme_ui,
)

if TYPE_CHECKING:
    from app import App


def konf_rev(app) -> str:
    """Stand von Panels und gemeinsamem Design als kurze Pruefsumme. Ohne Geraete: die
    schreibt der Server laufend selbst, sonst kaeme die Rueckfrage grundlos."""
    t = app.theme or {}
    roh = json.dumps([app.panels, t.get("ui"), t.get("categories")], sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha1(roh.encode("utf-8")).hexdigest()[:16]


def _konflikt(app, data: dict) -> web.Response | None:
    """Speichern auf veraltetem Stand (anderes Fenster war schneller) -> 409 statt still zu
    ueberschreiben. Ohne rev (alte Seite, bewusst "trotzdem") wird wie bisher gespeichert."""
    rev = data.get("rev")
    if not rev or rev == konf_rev(app):
        return None
    return web.json_response({"ok": False, "konflikt": True, "error": "Die Konfiguration wurde inzwischen an anderer Stelle geändert."}, status=409)


async def api_meta(request: web.Request) -> web.Response:
    """Alle Räume/Kategorien der Anlage + aktuelle Profile (für den Editor)."""
    app: App = request.app["app"]
    rooms = [{"uuid": ru, "name": _clean(app.rooms[ru].get("name", ""))} for ru in app.rooms_with]
    cats = [{"uuid": cu, "name": _clean(app.cats[cu].get("name", "")),
             "color": app.cats[cu].get("color")}         # Loxone-Voreinstellungsfarbe der Kategorie
            for cu in app.cats_with]
    panels = {pid: app._panel_export(raw) for pid, raw in app.panels.items()}
    for _pp in panels.values():       # Altbestand-Titel "LoxPanel" wie leer (wird beim naechsten Speichern migriert)
        if isinstance(_pp, dict) and _pp.get("title") == "LoxPanel":
            _pp["title"] = ""
    controls = []
    for u, c in app.controls.items():
        if not c.get("name"):
            continue
        room = c.get("room")
        controls.append({
            "uuid": u, "name": _clean(c.get("name")), "type": c.get("type"),
            "room": room,
            "roomName": _clean((app.rooms.get(room) or {}).get("name", "")) if room else "",
            "cat": c.get("cat"),
            # Zentralbausteine: Mitglieder (fuer "Bausteine ausblenden" im Editor)
            **({"members": [m.get("uuid") for m in ((c.get("details") or {}).get("controls") or [])
                            if m.get("uuid") in app.controls]}
               if (c.get("type") or "").startswith("Central") else {}),
            "iconUrl": app._control_icon_url(c),
            # Statusbaustein: aktueller Text der aktiven Zeile (nur Anzeige im Editor)
            **({"stext": str(app._state(c, "textAndIcon") or app._state(c, "text") or "")[:120]}
               if c.get("type") in ("TextState", "InfoOnlyText") else {}),
            # Zeichnet der Baustein auf? Dann bietet der Konfigurator ihn fuer
            # die Verlaufs-Pane und den Mini-Verlauf in der Kachel an.
            "stat": bool(c.get("statistic") or c.get("statisticV2")),
            # Art der Reihe, die die Kachel zeigt (line/digital/counter): die
            # Tagesspanne gibt es nur fuer Linien.
            "statKind": (dienste.statistik._stat_primary(app, c) or (None, None))[1],
        })
    return web.json_response({
        "rooms": rooms, "cats": cats, "controls": controls,
        # Zeitraeume der Verlaufs-Diagramme (Schluessel, Anzeige) fuer die Auswahl
        # "Verlauf in der Kachel" — eine Quelle mit der Panel-Seite (STAT_RANGES).
        "statRanges": [[k, v[0]] for k, v in STAT_RANGES.items()],
        # Design-Vorlagen (Farbwaehler im Konfigurator): eine Quelle mit dem Server.
        "designPresets": theme_colors.DESIGN_PRESETS,
        "deviceModels": [{"key": k, **v} for k, v in DEVICE_MODELS.items()],
        "designKeys": list(theme_colors.DESIGN_KEYS),
        "icons": {"loxone": app._loxone_icons(), "loxlib": len(_loxlib_names()),
                  "ms": len(_msicons_names())},
        "tabs": [{"tab": "favoriten", "label": "Favoriten"},
                 {"tab": "zentral", "label": "Zentral"},
                 {"tab": "raeume", "label": "Räume"},
                 {"tab": "kategorien", "label": "Kategorien"}]
        + [{"tab": "cat:" + cu, "label": _clean(app.cats[cu].get("name", "")),
            "iconUrl": app._icon_url(app.cats[cu].get("image")), "cat": True}
           for cu in app.cats_with]
        + [{"tab": "room:" + ru, "label": _clean(app.rooms[ru].get("name", "")),
            "iconUrl": app._icon_url(app.rooms[ru].get("image")), "room": True}
           for ru in app.rooms_with],
        "panels": panels,
        "rev": konf_rev(app),
        "devices": dienste.geraete._devices_export(app.devices),
        "wsDevices": sorted({d for d in app.conn_dev.values() if d}),
        "theme": {"ui": {k: v for k, v in (app.theme.get("ui") or {}).items()
                         if k in THEME_UI_KEYS},
                  "categories": {k: v for k, v in (app.theme.get("categories") or {}).items()
                                 if not str(k).startswith("_")}},
    })


async def api_save_panels(request: web.Request) -> web.Response:
    app: App = request.app["app"]
    try:
        data = await request.json()
    except (ValueError, aiohttp.ContentTypeError):
        return web.json_response({"ok": False, "error": "kein gültiges JSON"}, status=400)
    panels = data.get("panels")
    if not isinstance(panels, dict):
        return web.json_response({"ok": False, "error": "Feld 'panels' fehlt"}, status=400)
    if (k := _konflikt(app, data)) is not None:
        return k
    clean = _sanitize_panels(panels)
    # Was der Server nicht uebernimmt, meldet er (Konfigurator zeigt es an),
    # statt es still zu verlieren.
    weg = _panels_verworfen(panels, clean,
                                {u: _clean(c.get("name")) or u for u, c in app.controls.items()})
    try:
        app._write_panels(clean)
    except OSError as err:
        return web.json_response({"ok": False, "error": str(err)}, status=500)
    n = await verteilung._push(app, {"t": "reload"})   # offene Panels sofort neu laden
    log.info("panels.json gespeichert: %d Profile (%d Panels neu geladen)", len(clean), n)
    if weg:
        log.warning("panels.json: nicht übernommen: %s", "; ".join(weg))
    return web.json_response({"ok": True, "count": len(clean), "reloaded": n, "verworfen": weg, "rev": konf_rev(app)})


async def api_save_theme(request: web.Request) -> web.Response:
    """Globale Darstellung (theme.json ui) speichern — gilt fuer alle Panels."""
    app: App = request.app["app"]
    try:
        data = await request.json()
    except (ValueError, aiohttp.ContentTypeError):
        return web.json_response({"ok": False, "error": "kein gültiges JSON"}, status=400)
    ui = data.get("ui")
    if not isinstance(ui, dict):
        return web.json_response({"ok": False, "error": "Feld 'ui' fehlt"}, status=400)
    if (k := _konflikt(app, data)) is not None:
        return k
    clean = _sanitize_theme_ui(ui)
    cats = data.get("categories")
    clean_cats = _sanitize_categories(cats) if isinstance(cats, dict) else None
    try:
        app._write_theme(clean, clean_cats)
    except OSError as err:
        return web.json_response({"ok": False, "error": str(err)}, status=500)
    n = await verteilung._push(app, {"t": "reload"})   # offene Panels sofort neu laden
    log.info("theme.json (globale Darstellung%s) gespeichert (%d Panels neu geladen)",
             " + Kategorie-Farben" if clean_cats is not None else "", n)
    return web.json_response({"ok": True, "reloaded": n, "rev": konf_rev(app)})


async def api_types(request: web.Request) -> web.Response:
    """Diagnose: Bausteintypen der Anlage mit Unterstuetzungsstatus. JSON,
    mit ?format=text als lesbare Tabelle fuer den Browser."""
    app: App = request.app["app"]
    if not app.controls:
        data = {"connected": app.client is not None, "controls": 0, "typeCount": 0,
                "typesByStatus": {"full": 0, "partial": 0, "none": 0}, "types": [],
                "unsupportedControls": [],
                "hint": "Keine Struktur geladen. Miniserver unter /config verbinden."}
    else:
        data = seiten.tabs.types_overview(app)
    if request.query.get("format") == "text":
        lines = [f"tilebert Bausteintypen: {data['controls']} Controls, {data['typeCount']} Typen "
                 f"(voll {data['typesByStatus']['full']}, teilweise {data['typesByStatus']['partial']}, "
                 f"keine {data['typesByStatus']['none']})", ""]
        if data.get("hint"):
            lines.append(data["hint"])
        label = {"full": "voll", "partial": "teilw.", "none": "KEINE"}
        lines.append(f"{'Status':8} {'Anzahl':>6}  {'Typ':30} Beispiele")
        for e in data["types"]:
            lines.append(f"{label[e['status']]:8} {e['count']:6}  {e['type']:30} {', '.join(e['examples'])}")
        if data["unsupportedControls"]:
            lines += ["", "Nicht unterstuetzte Controls (tote Kacheln):"]
            lines += [f"  {d['room'] or '-':24} {d['name']:36} {d['type']}" for d in data["unsupportedControls"]]
        lines += ["", "States/Details je Typ:"]
        for e in data["types"]:
            lines.append(f"  {e['type']}: states={', '.join(e['states']) or '-'} | details={', '.join(e['details']) or '-'}")
        return web.Response(text="\n".join(lines) + "\n", content_type="text/plain", charset="utf-8")
    return web.json_response(data, dumps=lambda d: json.dumps(d, ensure_ascii=False, indent=2))


async def api_panel_bg(request: web.Request) -> web.Response:
    """Dashboard-Hintergrundbild eines Panels: GET -> {url}; POST multipart (file)
    speichert (JPG/PNG/WebP, max. 12 MB); POST ?delete=1 entfernt es."""
    pid = str(request.query.get("panel") or "")
    if not re.match(r"^[a-z0-9_-]{1,40}$", pid):
        return web.json_response({"ok": False, "error": "panel fehlt"}, status=400)
    if request.method == "GET":
        return web.json_response({"ok": True, "url": bg_url(pid)})
    if request.query.get("delete"):
        for ext in _BG_TYPES:
            (BG_DIR / f"{pid}.{ext}").unlink(missing_ok=True)
        await verteilung._push(request.app["app"], {"t": "reload"}, pid)
        return web.json_response({"ok": True, "url": ""})
    try:
        reader = await request.multipart()
        part = None
        async for p in reader:
            if p.name == "file":
                part = p
                break
        if part is None:
            return web.json_response({"ok": False, "error": "keine Datei"}, status=400)
        data = await part.read(decode=False)
    except Exception:
        return web.json_response({"ok": False, "error": "Upload fehlgeschlagen"}, status=400)
    if len(data) > _BG_MAX_BYTES:
        return web.json_response({"ok": False, "error": "Bild zu groß. Höchstens 12 MB."}, status=400)
    ext = ("jpg" if data[:3] == b"\xff\xd8\xff" else "png" if data[:8] == b"\x89PNG\r\n\x1a\n"
           else "webp" if data[:4] == b"RIFF" and data[8:12] == b"WEBP" else "")
    if not ext:
        return web.json_response({"ok": False, "error": "Nur JPG, PNG oder WebP erlaubt."}, status=400)
    BG_DIR.mkdir(parents=True, exist_ok=True)
    for e in _BG_TYPES:
        (BG_DIR / f"{pid}.{e}").unlink(missing_ok=True)
    _atomic_bytes = BG_DIR / f".{pid}.tmp"
    _atomic_bytes.write_bytes(data)
    _atomic_bytes.replace(BG_DIR / f"{pid}.{ext}")
    await verteilung._push(request.app["app"], {"t": "reload"}, pid)   # Panels mit diesem Profil zeigen es sofort
    return web.json_response({"ok": True, "url": bg_url(pid)})


async def api_tab_layout(request: web.Request) -> web.Response:
    """Tab-Editor: wirksame Belegung eines Tabs (gespeicherte Eintraege +
    Vorbefuellung aus Loxone, auto=True) fuer das mitgeschickte, evtl. noch
    ungespeicherte Profil. POST {panel, tab, profile}."""
    app: App = request.app["app"]
    d = await _json_or_empty(request)
    tab = str(d.get("tab") or "")
    if not (_is_tab(tab) and _is_layout_tab(tab)):
        return web.json_response({"ok": False, "error": "kein Raster-Tab"}, status=400)
    raw = d.get("profile")
    raw = (_sanitize_panels({"x": raw}).get("x") or {}) if isinstance(raw, dict) else None
    prof = app.resolve_profile(str(d.get("panel") or ""), raw)
    return web.json_response({"ok": True, "items": seiten.tabs._tab_layout(app, tab, prof)})
