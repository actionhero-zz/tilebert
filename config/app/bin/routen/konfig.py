"""HTTP: Konfiguration (Profile, Design, Bausteintypen, Raster, Hintergrund). Aus webvisu.py verschoben; W = Modulnamen von webvisu."""
from __future__ import annotations

from bausteine import W


async def api_meta(request: W.web.Request) -> W.web.Response:
    """Alle Räume/Kategorien der Anlage + aktuelle Profile (für den Editor)."""
    app: W.App = request.app["app"]
    rooms = [{"uuid": ru, "name": W._clean(app.rooms[ru].get("name", ""))} for ru in app.rooms_with]
    cats = [{"uuid": cu, "name": W._clean(app.cats[cu].get("name", "")),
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
            "uuid": u, "name": W._clean(c.get("name")), "type": c.get("type"),
            "room": room,
            "roomName": W._clean((app.rooms.get(room) or {}).get("name", "")) if room else "",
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
            "statKind": (app._stat_primary(c) or (None, None))[1],
        })
    return W.web.json_response({
        "rooms": rooms, "cats": cats, "controls": controls,
        # Zeitraeume der Verlaufs-Diagramme (Schluessel, Anzeige) fuer die Auswahl
        # "Verlauf in der Kachel" — eine Quelle mit der Panel-Seite (STAT_RANGES).
        "statRanges": [[k, v[0]] for k, v in W.STAT_RANGES.items()],
        # Design-Vorlagen (Farbwaehler im Konfigurator): eine Quelle mit dem Server.
        "designPresets": W.theme_colors.DESIGN_PRESETS,
        "deviceModels": [{"key": k, **v} for k, v in W.DEVICE_MODELS.items()],
        "designKeys": list(W.theme_colors.DESIGN_KEYS),
        "icons": {"loxone": app._loxone_icons(), "loxlib": len(W._loxlib_names()),
                  "ms": len(W._msicons_names())},
        "tabs": [{"tab": "favoriten", "label": "Favoriten"},
                 {"tab": "zentral", "label": "Zentral"},
                 {"tab": "raeume", "label": "Räume"},
                 {"tab": "kategorien", "label": "Kategorien"}]
        + [{"tab": "cat:" + cu, "label": W._clean(app.cats[cu].get("name", "")),
            "iconUrl": app._icon_url(app.cats[cu].get("image")), "cat": True}
           for cu in app.cats_with]
        + [{"tab": "room:" + ru, "label": W._clean(app.rooms[ru].get("name", "")),
            "iconUrl": app._icon_url(app.rooms[ru].get("image")), "room": True}
           for ru in app.rooms_with],
        "panels": panels,
        "devices": W.App._devices_export(app.devices),
        "wsDevices": sorted({d for d in app.conn_dev.values() if d}),
        "theme": {"ui": {k: v for k, v in (app.theme.get("ui") or {}).items()
                         if k in W.THEME_UI_KEYS},
                  "categories": {k: v for k, v in (app.theme.get("categories") or {}).items()
                                 if not str(k).startswith("_")}},
    })


async def api_save_panels(request: W.web.Request) -> W.web.Response:
    app: W.App = request.app["app"]
    try:
        data = await request.json()
    except (ValueError, W.aiohttp.ContentTypeError):
        return W.web.json_response({"ok": False, "error": "kein gültiges JSON"}, status=400)
    panels = data.get("panels")
    if not isinstance(panels, dict):
        return W.web.json_response({"ok": False, "error": "Feld 'panels' fehlt"}, status=400)
    clean = W.App._sanitize_panels(panels)
    # Was der Server nicht uebernimmt, meldet er (Konfigurator zeigt es an),
    # statt es still zu verlieren.
    weg = W.App._panels_verworfen(panels, clean,
                                {u: W._clean(c.get("name")) or u for u, c in app.controls.items()})
    try:
        app._write_panels(clean)
    except OSError as err:
        return W.web.json_response({"ok": False, "error": str(err)}, status=500)
    n = await W._push(app, {"t": "reload"})   # offene Panels sofort neu laden
    W.log.info("panels.json gespeichert: %d Profile (%d Panels neu geladen)", len(clean), n)
    if weg:
        W.log.warning("panels.json: nicht übernommen: %s", "; ".join(weg))
    return W.web.json_response({"ok": True, "count": len(clean), "reloaded": n, "verworfen": weg})


async def api_save_theme(request: W.web.Request) -> W.web.Response:
    """Globale Darstellung (theme.json ui) speichern — gilt fuer alle Panels."""
    app: W.App = request.app["app"]
    try:
        data = await request.json()
    except (ValueError, W.aiohttp.ContentTypeError):
        return W.web.json_response({"ok": False, "error": "kein gültiges JSON"}, status=400)
    ui = data.get("ui")
    if not isinstance(ui, dict):
        return W.web.json_response({"ok": False, "error": "Feld 'ui' fehlt"}, status=400)
    clean = W.App._sanitize_theme_ui(ui)
    cats = data.get("categories")
    clean_cats = W.App._sanitize_categories(cats) if isinstance(cats, dict) else None
    try:
        app._write_theme(clean, clean_cats)
    except OSError as err:
        return W.web.json_response({"ok": False, "error": str(err)}, status=500)
    n = await W._push(app, {"t": "reload"})   # offene Panels sofort neu laden
    W.log.info("theme.json (globale Darstellung%s) gespeichert (%d Panels neu geladen)",
             " + Kategorie-Farben" if clean_cats is not None else "", n)
    return W.web.json_response({"ok": True, "reloaded": n})


async def api_types(request: W.web.Request) -> W.web.Response:
    """Diagnose: Bausteintypen der Anlage mit Unterstuetzungsstatus. JSON,
    mit ?format=text als lesbare Tabelle fuer den Browser."""
    app: W.App = request.app["app"]
    if not app.controls:
        data = {"connected": app.client is not None, "controls": 0, "typeCount": 0,
                "typesByStatus": {"full": 0, "partial": 0, "none": 0}, "types": [],
                "unsupportedControls": [],
                "hint": "Keine Struktur geladen. Miniserver unter /config verbinden."}
    else:
        data = app.types_overview()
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
        return W.web.Response(text="\n".join(lines) + "\n", content_type="text/plain", charset="utf-8")
    return W.web.json_response(data, dumps=lambda d: W.json.dumps(d, ensure_ascii=False, indent=2))


async def api_panel_bg(request: W.web.Request) -> W.web.Response:
    """Dashboard-Hintergrundbild eines Panels: GET -> {url}; POST multipart (file)
    speichert (JPG/PNG/WebP, max. 12 MB); POST ?delete=1 entfernt es."""
    pid = str(request.query.get("panel") or "")
    if not W.re.match(r"^[a-z0-9_-]{1,40}$", pid):
        return W.web.json_response({"ok": False, "error": "panel fehlt"}, status=400)
    if request.method == "GET":
        return W.web.json_response({"ok": True, "url": W.bg_url(pid)})
    if request.query.get("delete"):
        for ext in W._BG_TYPES:
            (W.BG_DIR / f"{pid}.{ext}").unlink(missing_ok=True)
        await W._push(request.app["app"], {"t": "reload"}, pid)
        return W.web.json_response({"ok": True, "url": ""})
    try:
        reader = await request.multipart()
        part = None
        async for p in reader:
            if p.name == "file":
                part = p
                break
        if part is None:
            return W.web.json_response({"ok": False, "error": "keine Datei"}, status=400)
        data = await part.read(decode=False)
    except Exception:
        return W.web.json_response({"ok": False, "error": "Upload fehlgeschlagen"}, status=400)
    if len(data) > W._BG_MAX_BYTES:
        return W.web.json_response({"ok": False, "error": "Bild zu groß. Höchstens 12 MB."}, status=400)
    ext = ("jpg" if data[:3] == b"\xff\xd8\xff" else "png" if data[:8] == b"\x89PNG\r\n\x1a\n"
           else "webp" if data[:4] == b"RIFF" and data[8:12] == b"WEBP" else "")
    if not ext:
        return W.web.json_response({"ok": False, "error": "Nur JPG, PNG oder WebP erlaubt."}, status=400)
    W.BG_DIR.mkdir(parents=True, exist_ok=True)
    for e in W._BG_TYPES:
        (W.BG_DIR / f"{pid}.{e}").unlink(missing_ok=True)
    _atomic_bytes = W.BG_DIR / f".{pid}.tmp"
    _atomic_bytes.write_bytes(data)
    _atomic_bytes.replace(W.BG_DIR / f"{pid}.{ext}")
    await W._push(request.app["app"], {"t": "reload"}, pid)   # Panels mit diesem Profil zeigen es sofort
    return W.web.json_response({"ok": True, "url": W.bg_url(pid)})


async def api_tab_layout(request: W.web.Request) -> W.web.Response:
    """Tab-Editor: wirksame Belegung eines Tabs (gespeicherte Eintraege +
    Vorbefuellung aus Loxone, auto=True) fuer das mitgeschickte, evtl. noch
    ungespeicherte Profil. POST {panel, tab, profile}."""
    app: W.App = request.app["app"]
    d = await W._json_or_empty(request)
    tab = str(d.get("tab") or "")
    if not (W._is_tab(tab) and W._is_layout_tab(tab)):
        return W.web.json_response({"ok": False, "error": "kein Raster-Tab"}, status=400)
    raw = d.get("profile")
    raw = (W.App._sanitize_panels({"x": raw}).get("x") or {}) if isinstance(raw, dict) else None
    prof = app.resolve_profile(str(d.get("panel") or ""), raw)
    return W.web.json_response({"ok": True, "items": app._tab_layout(tab, prof)})
