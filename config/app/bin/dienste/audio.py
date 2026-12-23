"""Audio-Dienst: Audioserver finden und verbinden (Ereignisse, Favoriten, Metadaten),
Backend je Zone, laufende Wiedergabe. Aus App verschoben; app = App."""
from __future__ import annotations

import asyncio
import ipaddress
import json
import re
import time
from urllib.parse import unquote

from audioserver import AudioBackend, make_backend
from audioserver_events import AudioEventClient
from gemeinsam import _audiometa_config, _audiometa_sekunden, log
from konfig import _load_cfg, _write_cfg

# Hostname nach RFC 1123 (Labels aus Buchstaben, Ziffern, Bindestrich; _ toleriert)
_HOSTNAME_RE = re.compile(r"^(?=.{1,253}$)[A-Za-z0-9_](?:[A-Za-z0-9_-]{0,62})(?:\.[A-Za-z0-9_](?:[A-Za-z0-9_-]{0,62}))*\.?$")


def _hostname(hp: str) -> str:
    """Host aus "host[:port]"; IPv6 bleibt in Klammern ("[fe80::1]"), damit
    URLs (ws://{host}:7091) gueltig bleiben."""
    hp = (hp or "").strip()
    if hp.startswith("["):
        return hp[:hp.find("]") + 1] if "]" in hp else ""
    return hp.split(":")[0].strip()


def _addr_norm(raw) -> str | None:
    """Eigene Audioserver-Adresse pruefen: Hostname, IPv4 oder IPv6 mit
    optionalem :port. "" = keine (Loxone-Adresse), None = ungueltig.
    Nackte IPv6 wird zu "[v6]"."""
    s = str(raw if raw is not None else "").strip()
    if not s:
        return ""
    if len(s) > 120 or any(ch.isspace() for ch in s) or "/" in s or "@" in s:
        return None
    try:                                     # nackte IPv6 (ohne Port)
        return f"[{ipaddress.IPv6Address(s)}]"
    except ValueError:
        pass
    if s.startswith("["):
        host, _, rest = s[1:].partition("]")
        try:
            ipaddress.IPv6Address(host)
        except ValueError:
            return None
        if rest and not re.fullmatch(r":\d{1,5}", rest):
            return None
        port = rest[1:]
        host = f"[{host}]"
    else:
        host, sep, port = s.partition(":")
        if not _HOSTNAME_RE.match(host) or (sep and not port):
            return None
    if port and not (port.isdigit() and 1 <= int(port) <= 65535):
        return None
    return s


# DNS-Pruefung der Loxone-Adressen: host -> (aufloesbar, Zeitpunkt). Nie blockierend:
# geprueft wird im Hintergrund, bis dahin gilt der Host als aufloesbar.
_RESOLV: dict[str, tuple[bool, float]] = {}
_RESOLV_TTL = 300.0


def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host.strip("[]"))
        return True
    except ValueError:
        return False


def _resolvable(app, host: str) -> bool:
    """Ist `host` per DNS aufloesbar? Gecacht; veraltete/fehlende Eintraege
    werden im Hintergrund neu geprueft."""
    if not host or _is_ip(host):
        return True
    hit = _RESOLV.get(host)
    if hit is None or time.monotonic() - hit[1] > _RESOLV_TTL:
        try:
            asyncio.get_running_loop()
        except RuntimeError:                 # keine laufende Schleife (Tests)
            return hit[0] if hit else True
        _RESOLV[host] = (hit[0] if hit else True, time.monotonic())   # Doppelpruefung vermeiden
        app._spawn(_resolv_check(host))
    return _RESOLV[host][0]


async def _resolv_check(host: str) -> None:
    try:
        await asyncio.wait_for(asyncio.get_running_loop().getaddrinfo(host, None), 5)
        ok = True
    except (OSError, asyncio.TimeoutError):   # aeltere Python: eigene Klasse
        ok = False
    _RESOLV[host] = (ok, time.monotonic())


def _audio_addr_cfg(app) -> dict:
    """audiometa.addr aus der Config: {serverUUID: eigene Adresse}."""
    own = (app.audiometa_cfg or {}).get("addr")
    return own if isinstance(own, dict) else {}


def _audio_addr_apply(app) -> None:
    """Wirksame Audioserver-Adressen: eigene Adresse (audiometa.addr) vor der
    Loxone-Adresse. Leitet mediaservers und audiohost_by_action neu ab (ohne
    Struktur-Neuladen); Backends fuer nicht mehr genutzte Hosts entfallen, die
    Event-Clients raeumt der audio_events_task auf."""
    own = _audio_addr_cfg(app)
    old = {_hostname(hp) for hp in app.mediaservers.values()}
    app.mediaservers = {u: (str(own.get(u) or "").strip() or lox) for u, lox in app.mediaserver_lox.items()}
    app.audiohost_by_action = {ua: _hostname(app.mediaservers[su])
                               for ua, su in app.audioserver_by_action.items() if app.mediaservers.get(su)}
    new = {_hostname(hp) for hp in app.mediaservers.values()}
    for host in old - new:
        be = app.audio_backends.pop(host, None)
        if be is not None:
            app._spawn(be.close())
    for hp in app.mediaserver_lox.values():  # DNS-Pruefung frueh anstossen
        _resolvable(app, _hostname(hp))


def _song(app, control: dict) -> str:
    """songName, aber rohe Stream-URLs (Radio) ausblenden."""
    s = app._text(control, "songName")
    return "" if s.startswith(("http://", "https://")) else s


def _audio_favs(app, c: dict) -> list:
    """Raum-Favoriten (Radio/Playlist/Spotify) aus dem sourceList-State.

    Loxone legt das Ergebnis von `roomfav/get` in den sourceList-Textstate.
    Die Struktur variiert je nach Firmware:
      {"getroomfavs_result":[{...,"items":[...]}]}  (Gruppe(n) mit items)
      {"getroomfavs_result":[{...item...}]}          (flache Item-Liste)
      {"items":[...]}                                 (direktes Listing)
    Der State ist ausserdem ein transienter Browse-Puffer: er ist nur
    verlaesslich befuellt, nachdem wir `roomfav/get` angefordert haben
    (siehe prime_favs). Wir sammeln alle Items mit gueltigem 'slot' ein.
    """
    raw = app._state(c, "sourceList")
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return []
    buckets = []
    res = data.get("getroomfavs_result")
    if isinstance(res, list):
        for grp in res:
            if isinstance(grp, dict) and isinstance(grp.get("items"), list):
                buckets.append(grp["items"])
            elif isinstance(grp, dict) and "slot" in grp:
                buckets.append([grp])
    if isinstance(data.get("items"), list):
        buckets.append(data["items"])
    out, seen = [], set()
    for items in buckets:
        for it in items:
            if not isinstance(it, dict):
                continue
            slot = it.get("slot")
            if slot is None or slot in seen:
                continue
            seen.add(slot)
            out.append({"slot": slot, "cover": it.get("coverurl") or "",
                        "type": (it.get("type") or "").lower(),
                        "name": unquote(str(it.get("name") or it.get("title") or f"Favorit {slot}"))})
    out.sort(key=lambda f: f["slot"])
    return out


async def prime_favs(app, uuid: str) -> None:
    """Fordert die Zonen-Favoriten aktiv an (`roomfav/get`), damit der
    sourceList-State frisch befuellt wird. Das Ergebnis kommt asynchron
    per WS -> _on_value setzt _dirty -> broadcaster re-rendert die offene
    Ansicht (Musikauswahl) mit den nun vorhandenen Favoriten."""
    c = app.controls.get(uuid, {})
    t = c.get("type")
    if t not in ("AudioZone", "AudioZoneV2"):
        return
    # Zone mit laufendem Audioserver-Event-Client (Gen1 Musikserver ODER
    # Gen2 Audioserver): Raumfavoriten direkt ueber den 7091-Kanal anfordern
    # (Ergebnis kommt async -> _dirty). Der Loxone-sourceList-State ist bei
    # vielen Setups leer, deshalb ist das der zuverlaessige Weg.
    cl, pid = _audio_client_for(app, c)
    if cl is not None and pid is not None and (cl.paired is False or cl.authed):
        await cl.request_favs(pid)
        return
    # Fallback ohne Event-Client (z.B. MS4H ohne 7091), bei gekoppeltem
    # Audioserver ohne Anmeldung oder unklarer Kopplung (paired None): Favoriten ueber den Miniserver holen.
    ua = c.get("uuidAction")
    if ua:
        await app.command(ua, "roomfav/get/0/20")


def _audio_playing(app, c: dict) -> bool:
    """Spielt die Zone? playState 2 bzw. (Gen. 2) der Audioserver meldet Wiedergabe."""
    if app._state(c, "playState") == 2:
        return True
    sm = _sonn_for(app, c) if c.get("type") == "AudioZoneV2" else None
    return bool(sm and sm.get("playing"))


def _audio_vol(app, c: dict) -> int:
    """Lautstaerke einer Zone in %."""
    vol = app._state(c, "volume")
    if c.get("type") == "AudioZoneV2" and not vol:
        sm = (_sonn_for(app, c) or {}).get("volume")
        vol = vol if sm is None else sm
    try:
        return max(0, min(100, int(float(vol or 0))))
    except (TypeError, ValueError):
        return 0


def _audio_vol_zu(app, c: dict) -> bool:
    """Lautstaerke gerade nicht verstellbar? Eine stehende Zone am Audioserver startet bei JEDEM
    Lautstaerkebefehl die Wiedergabe (Doku Audio Player, Eingang V; am Geraet geprueft, auch direkt
    ueber 7091) und beginnt ohnehin mit ihrer Standardlautstaerke."""
    return c.get("type") == "AudioZoneV2" and not _audio_playing(app, c)


def _audio_vol_ist(app, c: dict) -> int:
    """Ausgangswert fuer lauter/leiser: das zuletzt gesendete Ziel, solange dessen Rueckmeldung noch
    unterwegs sein kann, sonst der gemeldete Wert."""
    v, bis = app._vol_ziel.get(c.get("uuidAction"), (0, 0))
    return v if time.monotonic() < bis else _audio_vol(app, c)


def _audio_vol_regler(app, c: dict) -> dict:
    """Regler einer Zone. Gesendet wird die Aenderung, der Server rechnet: so zaehlen Tipps an zwei
    Panels zusammen, statt sich zu ueberschreiben."""
    return {"value": _audio_vol(app, c), "min": 0, "max": 100, "cmd": {"uuid": c.get("uuidAction"), "tmpl": "__vol/{d}"},
            **({"lock": True} if _audio_vol_zu(app, c) else {})}


def _audio_an(app, c: dict) -> bool | None:
    """Ist die Zone eingeschaltet? Zuerst der Miniserver (weiss es auch direkt nach einem
    Neustart), sonst die letzte Meldung des Audioservers. None = unbekannt."""
    v = app._state(c, "power")
    if v is None and c.get("type") == "AudioZoneV2":
        v = (_sonn_for(app, c) or {}).get("power")
    if v is None or v == "":
        return None
    return str(v).strip().lower() not in ("0", "0.0", "false", "off")


def _audio_wort(app, c: dict) -> str:
    """Zustand einer Zone, ueberall gleich. "Aus" nur, wenn sie wirklich aus (oder der Zustand
    unbekannt) ist: angehalten und noch eingeschaltet heisst "Gestoppt"."""
    if _audio_playing(app, c):
        return "Spielt"
    an = _audio_an(app, c)
    if an is False:
        return "Aus"
    if app._state(c, "playState") == 1:
        return "Pause"
    return "Gestoppt" if an else "Aus"


async def audio_events_task(app) -> None:
    """Verwaltet je Audioserver (aus /mediaServer der Struktur) einen
    Gen-2-Event-Client (WS 7091). Startet neue Server, stoppt verschwundene;
    reagiert so auf Struktur-/Config-Aenderungen. Abgeschaltet wird je
    Audioserver ueber audiometa.off (Hostliste). Adressen kommen automatisch aus der Struktur —
    keine IP-Eingabe noetig."""
    while True:
        off = set((app.audiometa_cfg or {}).get("off") or [])   # je Audioserver abgeschaltet
        want = set()
        for hp in app.mediaservers.values():
            host = _hostname(hp)
            if host and host not in off:
                want.add(host)
        for host in want:
            if host not in app.audio_clients:
                am = app.audiometa_cfg or {}
                cl = AudioEventClient(host, 7091, user=app.user,
                                      token_provider=lambda: app.jwt,
                                      neu_versuch_s=_audiometa_sekunden(
                                          am, "retry_interval", AudioEventClient.NEU_VERSUCH_S),
                                      pruef_zeitlimit_s=_audiometa_sekunden(
                                          am, "response_timeout", AudioEventClient.PRUEF_ZEITLIMIT_S))
                app.audio_clients[host] = cl
                app._spawn(_run_audio_client(app, host, cl))
                log.info("Audioserver-Event-Client gestartet: %s", host)
        for host in list(app.audio_clients):
            if host not in want:
                cl = app.audio_clients.pop(host, None)
                if cl:
                    await cl.close()
                    log.info("Audioserver-Event-Client gestoppt: %s", host)
        await asyncio.sleep(10)


async def _run_audio_client(app, host: str, cl: AudioEventClient) -> None:
    try:
        await cl.run(app._mark_dirty)
    except Exception as err:
        log.debug("audio client %s: %s", host, err)
    finally:
        if app.audio_clients.get(host) is cl:
            app.audio_clients.pop(host, None)


def _audiometa_migrate(app) -> None:
    """Einmalig: ein frueherer globaler Schalter `audiometa.enabled=false` wird
    zur off-Liste aller bekannten Audioserver (Verhalten bleibt gleich); das
    Flag entfaellt danach. Ohne bekannte Hosts wartet die Migration."""
    am = app.audiometa_cfg or {}
    if "enabled" not in am:
        return
    hosts = {_hostname(hp) for hp in app.mediaservers.values()}
    hosts.discard("")
    if am.get("enabled") is False and not hosts:
        return
    try:
        cfg = _load_cfg()
        cur = dict(cfg.get("audiometa", {}) if isinstance(cfg.get("audiometa"), dict) else {})
        if cur.pop("enabled", True) is False:
            cur["off"] = sorted(set(cur.get("off") or []) | hosts)
        cfg["audiometa"] = cur
        _write_cfg(cfg)
        app.audiometa_cfg = _audiometa_config()
        log.info("Audioserver-Schalter migriert: aus bei %s", ", ".join(sorted(cur.get("off") or [])) or "keinem")
    except Exception:
        log.exception("Audioserver-Migration fehlgeschlagen")


def _audio_server_info(app, uuid: str) -> dict:
    """Ein erkannter Audioserver fuer die Config: wirksame Adresse, Loxone-Adresse,
    eigene Adresse, abgeschaltet?, Zustand, Loxone-Name aufloesbar?"""
    hp = app.mediaservers.get(uuid, "")
    lox = app.mediaserver_lox.get(uuid, "")
    host = _hostname(hp)
    off = host in set((app.audiometa_cfg or {}).get("off") or [])
    cl = app.audio_clients.get(host)
    if off:
        state = "aus"
    elif cl is None:
        state = "startet"
    elif getattr(cl, "_ws", None) is not None:
        state = "verbunden"
    else:
        state = "nicht erreichbar" + (f" ({cl.last_err})" if getattr(cl, "last_err", None) else "")
    return {"uuid": uuid, "host": host, "addr": hp, "name": app.mediaserver_names.get(uuid, ""),
            "off": off, "state": state[:160], "loxAddr": lox, "custom": str(_audio_addr_cfg(app).get(uuid) or "").strip(),
            "resolvable": _resolvable(app, _hostname(lox))}


def _audio_client_for(app, c: dict):
    """(Event-Client, playerid) zur AudioZoneV2-Zone `c` — via
    details.server -> mediaServer-Host und details.playerid. (None, None),
    wenn kein passender Client laeuft."""
    det = c.get("details") or {}
    pid = det.get("playerid")
    hp = app.mediaservers.get(det.get("server"))
    if pid is None or not hp:
        return None, None
    host = _hostname(hp)
    return app.audio_clients.get(host), pid


def _sonn_for(app, c: dict) -> dict | None:
    """Now-Playing zur Zone `c` aus dem passenden Audioserver-Event-Client."""
    cl, pid = _audio_client_for(app, c)
    return cl.now.get(pid) if cl else None


def _detect_audio_host(app) -> str | None:
    """Audioserver-Host aus einer AudioZone-Cover/sourceList-URL ableiten.

    Loxone-Musik-Cover werden ueber den Audioserver-Proxy ausgeliefert
    (z.B. http://10.0.2.2:7092/...), die Host-IP ist also dort ablesbar.
    """
    for c in app.controls.values():
        if c.get("type") != "AudioZone":
            continue
        s = c.get("states") or {}
        for key in ("cover", "sourceList"):
            v = app.states.get(s.get(key))
            if isinstance(v, str):
                m = re.search(r"https?://(\d{1,3}(?:\.\d{1,3}){3}):\d+/", v)
                if m:
                    return m.group(1)
    return None


def _audio_backend_for(app, uuid: str) -> AudioBackend | None:
    """Liefert das Steuer-Backend fuer eine AudioZone (uuidAction).

    Host-Reihenfolge: manuell konfiguriert (audio_cfg) -> mediaServer-Host
    aus der Struktur (steht IMMER fest, auch wenn nichts spielt) -> als
    letzter Ausweg aus einer Cover-URL abgeleitet. Pro Host ein Backend.
    """
    if app.audio is not None:               # explizit konfiguriert
        return app.audio
    host = app.audiohost_by_action.get(uuid) or _detect_audio_host(app)
    if not host:
        return None
    be = app.audio_backends.get(host)
    if be is None:
        be = make_backend({"host": host, "port": app.audio_cfg.get("port", 7091)})
        if be is not None:
            app.audio_backends[host] = be
            log.info("Audioserver-Backend fuer %s", host)
    return be
