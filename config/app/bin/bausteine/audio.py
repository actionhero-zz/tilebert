"""Kacheln und Detailseiten: Audio.
Aus App._control_item_build und App._view_control_body
verschoben; app ist die App (frueher self), W die Modulnamen aus webvisu
(Konstanten, Helfer)."""
from __future__ import annotations

from . import W, detail, detail_wenn, kachel, kachel_wenn  # noqa: F401


@kachel("AudioZone", rang=17)
def kachel_audiozone(app, uuid, c, it, t):
    playing = app._state(c, "playState") == 2
    ua = c.get("uuidAction")
    it.update(on=playing, sublabel=(app._song(c) or ("Spielt" if playing else ("Pause" if app._state(c, "playState") == 1 else "Aus"))),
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
    song = app._song(c)
    sm = app._sonn_for(c)          # Sonn liefert Titel/Status, wo Loxone leer ist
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
    title = app._song(c) or "Radio"
    sub = app._text(c, "artist") or app._text(c, "album")
    vol = int(app._state(c, "volume") or 0)
    cover = app._state(c, "cover")
    blocks = []
    if cover:
        blocks.append({"k": "cover", "src": "/cover?u=" + W.quote(str(cover), safe="")})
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
    blocks = app._audio_extras(c, blocks)
    # Bedienleiste (Transport + Lautstaerke) unten andocken; Cover/Titel
    # oben zentriert. Ohne laufende Musik rutscht so nichts nach oben.
    return {"t": "view", "title": W._clean(c.get("name")), "route": route,
            "anchor": "bottom", "blocks": blocks}


@detail("AudioZoneV2", rang=7)
def detail_audiozonev2(app, uuid, c, t, route, tab, reihe):
    ua = c.get("uuidAction")
    playing = app._state(c, "playState") == 2
    title = app._song(c)
    sub = app._text(c, "artist") or app._text(c, "album")
    vol = int(app._state(c, "volume") or 0)
    cover = app._state(c, "cover")
    # Sonn/Audioserver4Home reicht Track-Metadaten NICHT ueber das
    # Loxone-Protokoll durch -> per Namensabgleich aus der Sonn-API
    # ergaenzen (nur wo Loxone leer ist).
    sm = app._sonn_for(c)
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
        dyn = app._song_cover(art, title)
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
        blocks.append({"k": "cover", "src": "/cover?u=" + W.quote(str(cover), safe="")})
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
    blocks = app._audio_extras(c, blocks)
    return {"t": "view", "title": W._clean(c.get("name")), "route": route,
            "anchor": "bottom", "blocks": blocks}
