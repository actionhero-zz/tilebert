"""Kacheln und Detailseiten: Audio.
Aus App._control_item_build und App._view_control_body
verschoben; app ist die App (frueher self), W die Modulnamen aus webvisu
(Konstanten, Helfer)."""
from __future__ import annotations

import time
from urllib.parse import quote, urlencode

import aiohttp
import dienste.audio
import seiten.ansicht
from gemeinsam import _clean, log

from . import detail, detail_wenn, kachel, kachel_wenn  # noqa: F401


@kachel("AudioZone", rang=17)
def kachel_audiozone(app, uuid, c, it, t):
    playing = app._state(c, "playState") == 2
    ua = c.get("uuidAction")
    it.update(on=playing, sublabel=(dienste.audio._song(app, c) or ("Spielt" if playing else ("Pause" if app._state(c, "playState") == 1 else "Aus"))),
              icon="music", nav={"view": "control", "id": uuid},
              controls=[
                  {"icon": "prev", "cmd": {"uuid": ua, "cmd": "queueminus"}},
                  {"icon": "pause" if playing else "play",
                   "cmd": {"uuid": ua, "cmd": "pause" if playing else "play"}},
                  {"icon": "next", "cmd": {"uuid": ua, "cmd": "queueplus"}},
              ])


@kachel("AudioZoneV2", rang=18)
def kachel_audiozonev2(app, uuid, c, it, t):
    # Audioserver Gen 2: wird ueber den Miniserver gesteuert (play/pause/
    # prev/next/volume) — nicht ueber das Gen-1-Audio-Backend (kein playerid).
    playing = app._state(c, "playState") == 2
    song = dienste.audio._song(app, c)
    sm = dienste.audio._sonn_for(app, c)          # Sonn liefert Titel/Status, wo Loxone leer ist
    if sm:
        playing = playing or bool(sm.get("playing"))
        song = song or sm.get("title") or ""
    ua = c.get("uuidAction")
    it.update(on=playing, sublabel=(song or ("Spielt" if playing else ("Pause" if app._state(c, "playState") == 1 else "Aus"))),
              icon="music", nav={"view": "control", "id": uuid},
              controls=[
                  {"icon": "prev", "cmd": {"uuid": ua, "cmd": "prev"}},
                  {"icon": "pause" if playing else "play",
                   "cmd": {"uuid": ua, "cmd": "pause" if playing else "play"}},
                  {"icon": "next", "cmd": {"uuid": ua, "cmd": "next"}},
              ])


# ---- Detailseiten ----

@detail("AudioZone", rang=6)
def detail_audiozone(app, uuid, c, t, route, tab, reihe):
    ua = c.get("uuidAction")
    playing = app._state(c, "playState") == 2
    title = dienste.audio._song(app, c) or "Radio"
    sub = app._text(c, "artist") or app._text(c, "album")
    vol = int(app._state(c, "volume") or 0)
    cover = app._state(c, "cover")
    blocks = []
    if cover:
        blocks.append({"k": "cover", "src": "/cover?u=" + quote(str(cover), safe="")})
    blocks += [
        {"k": "title", "text": title, "sub": sub},
        {"k": "row", "cells": [
            {"icon": "prev", "cmd": {"uuid": ua, "cmd": "queueminus"}},
            {"icon": "pause" if playing else "play", "big": True,
             "cmd": {"uuid": ua, "cmd": "pause" if playing else "play"}},
            {"icon": "next", "cmd": {"uuid": ua, "cmd": "queueplus"}},
        ]},
        {"k": "slider", "icon": "vol", "value": vol, "min": 0, "max": 100,
         "cmd": {"uuid": ua, "tmpl": "volume/{v}"}},
    ]
    # Quellen (Radio/Playlist/Spotify) immer auf Unterseite erreichbar
    # (Favoriten werden dort per prime_favs frisch angefordert).
    blocks.append({"k": "more", "route": {"view": "sources", "id": uuid}})
    blocks = _audio_extras(app, c, blocks)
    # Bedienleiste (Transport + Lautstaerke) unten andocken; Cover/Titel
    # oben zentriert. Ohne laufende Musik rutscht so nichts nach oben.
    return {"t": "view", "title": _clean(c.get("name")), "route": route,
            "anchor": "bottom", "blocks": blocks}


@detail("AudioZoneV2", rang=7)
def detail_audiozonev2(app, uuid, c, t, route, tab, reihe):
    ua = c.get("uuidAction")
    playing = app._state(c, "playState") == 2
    title = dienste.audio._song(app, c)
    sub = app._text(c, "artist") or app._text(c, "album")
    vol = int(app._state(c, "volume") or 0)
    cover = app._state(c, "cover")
    # Sonn/Audioserver4Home reicht Track-Metadaten NICHT ueber das
    # Loxone-Protokoll durch -> per Namensabgleich aus der Sonn-API
    # ergaenzen (nur wo Loxone leer ist).
    sm = dienste.audio._sonn_for(app, c)
    if sm:
        playing = playing or bool(sm.get("playing"))
        title = title or sm.get("title") or ""
        sub = sub or sm.get("artist") or sm.get("album") or ""
        cover = cover or sm.get("cover")
        if not vol and sm.get("volume") is not None:
            try:
                vol = int(sm.get("volume"))
            except (TypeError, ValueError):
                pass
    # Dynamisches Song-Cover: Der Audioserver (Sonn) liefert bei Radio oft
    # nur das Sender-Logo. Laeuft ein echter Titel, das passende Album-
    # Cover (iTunes) nachschlagen und statt des Logos zeigen. Bei
    # Wortbeitraegen (kein Treffer) bleibt das Sender-Logo.
    art = (app._text(c, "artist") or (sm.get("artist") if sm else "") or "").strip()
    if playing and title and art:
        dyn = _song_cover(app, art, title)
        if dyn:
            blocks_cover_dyn = dyn
            cover = None  # dyn ist bereits eine fertige /cover-URL
        else:
            blocks_cover_dyn = None
    else:
        blocks_cover_dyn = None
    if not title:
        title = "Spielt" if playing else ("Pause" if app._state(c, "playState") == 1 else "Aus")
    blocks = []
    if blocks_cover_dyn:
        blocks.append({"k": "cover", "src": blocks_cover_dyn})
    elif cover:
        blocks.append({"k": "cover", "src": "/cover?u=" + quote(str(cover), safe="")})
    else:
        blocks.append({"k": "hero", "icon": "music"})
    blocks += [
        {"k": "title", "text": title, "sub": sub},
        {"k": "row", "cells": [
            {"icon": "prev", "cmd": {"uuid": ua, "cmd": "prev"}},
            {"icon": "pause" if playing else "play", "big": True,
             "cmd": {"uuid": ua, "cmd": "pause" if playing else "play"}},
            {"icon": "next", "cmd": {"uuid": ua, "cmd": "next"}},
        ]},
        {"k": "slider", "icon": "vol", "value": vol, "min": 0, "max": 100,
         "cmd": {"uuid": ua, "tmpl": "volume/{v}"}},
    ]
    # 3-Punkte -> Quellen/Favoriten (Sonn via API, sonst Loxone-roomfav)
    blocks.append({"k": "more", "route": {"view": "sources", "id": uuid}})
    blocks = _audio_extras(app, c, blocks)
    return {"t": "view", "title": _clean(c.get("name")), "route": route,
            "anchor": "bottom", "blocks": blocks}


# ---- Hilfen (frueher App-Methoden) ----

def _song_cover(app, artist: str, title: str) -> str | None:
    """Album-Cover (ueber /cover-Proxy) zu Interpret+Titel, gecacht.

    Cache-Treffer -> URL bzw. None (kein Album, z.B. Wortbeitrag). Bei einem
    Miss wird der Lookup einmalig im Hintergrund angestossen; das Ergebnis
    erscheint beim naechsten Render (der Lookup setzt _dirty)."""
    artist = (artist or "").strip()
    title = (title or "").strip()
    if not artist or not title:
        return None
    key = f"{artist}\n{title}".lower()
    hit = app._cover_cache.get(key)
    if hit and hit[1] > time.time():
        return ("/cover?u=" + quote(hit[0], safe="")) if hit[0] else None
    if key not in app._cover_pending:
        app._cover_pending.add(key)
        app._spawn(_lookup_cover(app, artist, title, key))
    return None


async def _lookup_cover(app, artist: str, title: str, key: str) -> None:
    """iTunes-Suche nach Interpret+Titel -> Album-Cover-URL (600px)."""
    url = None
    try:
        sess = app.icon_session
        if sess is not None:
            api = "https://itunes.apple.com/search?" + urlencode(
                {"term": f"{artist} {title}", "media": "music",
                 "entity": "song", "limit": 1})
            async with sess.get(api, timeout=aiohttp.ClientTimeout(total=6)) as r:
                if r.status == 200:
                    data = await r.json(content_type=None)
                    res = data.get("results") or []
                    if res:
                        art = res[0].get("artworkUrl100") or ""
                        url = art.replace("100x100bb", "600x600bb") or None
    except Exception as err:
        log.debug("Cover-Lookup (%s): %s", key, err)
    # Treffer lange cachen (gleicher Song -> gleiches Cover), Fehlschlag kurz
    # (aus Wortbeitrag wird spaeter wieder ein Titel).
    now = time.time()
    if len(app._cover_cache) > 300:          # ueber Tage nicht unbegrenzt wachsen: Abgelaufenes raus
        app._cover_cache = {k: v for k, v in app._cover_cache.items() if v[1] > now}
    app._cover_cache[key] = (url, now + (24 * 3600 if url else 900))
    app._cover_pending.discard(key)
    if url:
        app._dirty = True


def _audio_modes(app, c: dict) -> dict:
    """Zufall/Wiederholen/Ein einer Zone + Befehle. Gen. 1 (AudioZone): States und
    Befehle des Miniservers (shuffle = umschalten, repeat/<0|1|3>, on/off). Gen. 2:
    nur wenn der Audioserver die Werte meldet UND Befehle annimmt (shuffle/<0|1>,
    repeat/<n>, on/off ueber audio/<zone>/...). Leeres dict = nichts anbieten."""
    ua = c.get("uuidAction")
    if c.get("type") == "AudioZone":
        st = c.get("states") or {}
        out = {}
        if st.get("shuffle"):
            sh = bool(app._state(c, "shuffle"))
            out["shuffle"] = {"on": sh, "cmd": {"uuid": ua, "cmd": "shuffle"}}
        if st.get("repeat"):
            rp = int(app._state(c, "repeat") or 0)
            out["repeat"] = {"on": rp != 0, "mode": rp, "cmd": {"uuid": ua, "cmd": f"repeat/{ {0: 1, 1: 3}.get(rp, 0) }"}}
        if st.get("power"):
            pw = bool(app._state(c, "power"))
            out["power"] = {"on": pw, "cmd": {"uuid": ua, "cmd": "off" if pw else "on"}}
        return out
    if c.get("isSecured"):   # gesicherte Zone: der Audioserver-Kanal kennt keine PIN
        return {}
    cl, pid = dienste.audio._audio_client_for(app, c)
    sm = cl.now.get(pid) if cl else None
    if not sm or not cl.can_send():
        return {}
    out = {}
    if sm.get("shuffle") is not None:
        sh = bool(sm.get("shuffle"))
        out["shuffle"] = {"on": sh, "cmd": {"uuid": ua, "cmd": f"shuffle/{0 if sh else 1}"}}
    if sm.get("repeat") is not None:
        try:
            rp = int(sm.get("repeat") or 0)
        except (TypeError, ValueError):
            rp = 0
        out["repeat"] = {"on": rp != 0, "mode": rp, "cmd": {"uuid": ua, "cmd": f"repeat/{ {0: 1, 1: 3}.get(rp, 0) }"}}
    if sm.get("power") is not None:
        pw = sm.get("power") in (True, 1, "on", "1")
        out["power"] = {"on": pw, "cmd": {"uuid": ua, "cmd": "off" if pw else "on"}}
    return out


def _audio_extras(app, c: dict, blocks: list) -> list:
    """Transportreihe um Zufall/Wiederholen (kleine runde Knoepfe) und Ein/Aus ergaenzen,
    Zeile "Gruppe mit ..." (details.groupObjects) unter den Titel. Nur Anzeige der Gruppe."""
    m = _audio_modes(app, c)
    for b in blocks:
        if b.get("k") == "row" and any(x.get("icon") in ("prev", "next") for x in b.get("cells") or []):
            cells = b["cells"]
            if "shuffle" in m:
                cells.insert(0, {"icon": "shuffle", "mini": True, "label": "Zufall", "on": m["shuffle"]["on"], "cmd": m["shuffle"]["cmd"]})
            if "repeat" in m:
                cells.append({"icon": "repeat1" if m["repeat"]["mode"] == 3 else "repeat", "mini": True, "label": "Wiederholen",
                              "on": m["repeat"]["on"], "cmd": m["repeat"]["cmd"]})
            if "power" in m:
                cells.append({"icon": "power", "mini": True, "label": "Ein/Aus", "on": m["power"]["on"], "cmd": m["power"]["cmd"]})
            break
    grp = []
    for g in ((c.get("details") or {}).get("groupObjects") or []):
        gu = g.get("uuid") if isinstance(g, dict) else g
        gc = seiten.ansicht._resolve_control_by_action(app, str(gu)) if gu else None
        if gc and gc is not c:
            grp.append(_clean((app.rooms.get(gc.get("room")) or {}).get("name")) or _clean(gc.get("name")))
    if grp:   # unter Titel/Interpret (audiomid), nur Anzeige
        for b in blocks:
            if b.get("k") == "title":
                b["grp"] = "Gruppe mit " + ", ".join(x for x in grp if x)
    return blocks
