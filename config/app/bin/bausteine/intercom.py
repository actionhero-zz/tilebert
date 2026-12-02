"""Kacheln und Detailseiten: Tuersprechanlage.
Aus App._control_item_build und App._view_control_body
verschoben; app ist die App (frueher self), W die Modulnamen aus webvisu
(Konstanten, Helfer)."""
from __future__ import annotations

from datetime import datetime
from urllib.parse import quote

import seiten.tabs
from gemeinsam import _clean

from . import detail, detail_wenn, kachel, kachel_wenn  # noqa: F401


@kachel("Intercom", rang=4)
def kachel_intercom(app, uuid, c, it, t):
    ring = bool(app._state(c, "bell"))
    _ev = _bell_events(app, c)
    it.update(icon="cam", on=ring,
              sublabel=("Es klingelt" if ring else (("zuletzt " + app._when(_ev[0])) if _ev else "Türsprechanlage")),
              nav={"view": "control", "id": uuid})
    if ring:
        it["tone"] = "crit"
        it["anim"] = "ring"                       # Symbol wackelt wie eine Glocke


# ---- Detailseiten ----

@detail("Intercom", rang=14)
def detail_intercom(app, uuid, c, t, route, tab, reihe):
    if tab == "hist":
        return _intercom_hist(app, uuid, c)
    v = _intercom_live(app, uuid, c, route)
    return v


# ---- Hilfen (frueher App-Methoden) ----

# Intercom (Gen. 1)
def _intercom_live(app, uuid: str, c: dict, route: dict) -> dict:
    ent = app.intercom_cfg.get(uuid)
    has_url = bool(ent.get("url") if isinstance(ent, dict) else ent)
    subs = c.get("subControls") or {}
    cells = [{"label": _clean(sc.get("name")),
              "cmd": {"uuid": sc.get("uuidAction"), "cmd": "pulse"}}
             for sc in subs.values()]
    # Livebild fuellt die Karte, Klingel-Hinweis im Bild; Tuer-Knoepfe
    # in der Aktionsreihe (einfacher Tipp). Klingelhistorie als Nebenaktion im Kopf.
    bell = bool(app._state(c, "bell"))
    blocks = [{"k": "video", "src": f"/mjpeg?id={quote(uuid)}", "bell": bell,
               "reconnectH": seiten.tabs._cam_reconnect_h(app, uuid)}] if has_url else \
             [{"k": "state", "icon": "cam", "tone": "crit" if bell else "idle",
               "text": "Es klingelt" if bell else "Kein Video", "sub": "" if bell else "Video-Adresse unter System → Kameras eintragen"}]
    if cells:
        blocks.append({"k": "row", "act": True, "cells": cells[:4]})
    v = {"t": "view", "title": _clean(c.get("name")), "route": route, "anchor": "bottom", "blocks": blocks}
    if _bell_events(app, c):
        v["side"] = [{"icon": "list", "label": "Klingelhistorie", "nav": {"view": "control", "id": uuid, "tab": "hist"}}]
    return v


def _bell_events(app, c: dict) -> list:
    out = []
    for t in str(app._state(c, "lastBellEvents") or "").split("|"):
        t = t.strip()
        try:
            out.append(datetime.strptime(t, "%Y%m%d%H%M%S"))
        except ValueError:
            continue
    return sorted(out, reverse=True)


def _intercom_hist(app, uuid: str, c: dict) -> dict:
    """Klingelhistorie: Loxone fuehrt in lastBellEvents die unbeantworteten Klingeln."""
    ev = _bell_events(app, c)[:20]
    rows = [{"id": f"b{i}", "icon": "person", "thumb": True, "label": app._when(d),
             "val": "verpasst", "vc": "crit"} for i, d in enumerate(ev)]   # Loxone liefert nur unbeantwortete
    subs = c.get("subControls") or {}
    cells = [{"label": "Live-Bild", "nav": {"view": "control", "id": uuid}}]
    cells += [{"label": _clean(sc.get("name")), "cmd": {"uuid": sc.get("uuidAction"), "cmd": "pulse"}}
              for sc in list(subs.values())[:2]]
    blocks = [{"k": "mlist", "rows": rows, "head": ["Klingelhistorie", f"{len(ev)} Einträge"], "fade": len(rows) > 3}
              if rows else {"k": "status", "text": "Keine verpassten Klingeln"},
              {"k": "row", "act": True, "cells": cells}]
    return {"t": "view", "title": _clean(c.get("name")), "anchor": "bottom",
            "route": {"view": "control", "id": uuid, "tab": "hist"}, "blocks": blocks}
