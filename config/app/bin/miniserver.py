"""Miniserver: Konstanten und reine Helfer der Verbindung (Protokoll, Token, Client,
Fehlertexte). Die Verbindung selbst haelt noch App (Phase 1.5)."""
from __future__ import annotations

import asyncio
import contextlib
import hashlib
import hmac
import json
import logging
import math
import re
import ssl as _ssl
import time
from urllib.parse import quote

import aiohttp
import dienste.audio
import dienste.front
import dienste.statistik
import mszeit
import seiten.ansicht
from gemeinsam import (
    _EPOCH_2009,
    SEC_ALARM_TYPES,
    _canon_types,
    _config,
    _intercom_config,
    log,
)
from konfig import CFG_FILE, MS_STATE_FILE, _atomic_write, _load_cfg, _write_cfg
from loxone_api import LoxoneClient
from loxone_api.client import LoxoneAuthError
from loxone_ws import (
    WS_CLOSE_NO_HAMMER,
    LoxoneWS,
    TokenRejected,
    describe_close,
    ll_code,
    ll_obj,
    ll_part,
    lock_seconds,
)
from mszeit import _container_off, _irc_base_load, _ms_state, _s2009_local

MS_RETRY = (5, 10, 20, 40, 60)   # s: Wartezeiten zwischen Verbindungsversuchen zum Miniserver

MS_RETRY_OOS = 20                # s: erste Pause nach Out-of-Service/Close 4007 (Neustart, Update)

# Wartezeiten, wenn der Miniserver die ANMELDUNG ablehnt (401/403/423, WS-Close 4003/4006).
# Ein Minutentakt waere dauerhaftes Passwort-Raten: der Miniserver sperrt nach zu vielen
# Fehlversuchen (Close-Code 4003) - und das trifft dann auch die Loxone-App. Neue
# Zugangsdaten ueber /settings wecken die Schleife sofort (siehe _retry_now).
MS_RETRY_AUTH = (300, 900, 1800)   # s


def _ms_https(port, https=None) -> bool:
    """Schema-Wahl fuer den Miniserver. Explizites Feld `https` (true/false) aus
    der Miniserver-Konfiguration gewinnt. Fehlt es (alte Konfigurationen), wie
    bisher aus dem Port: 80 -> HTTP/ws, sonst HTTPS/wss."""
    if isinstance(https, bool):
        return https
    try:
        return int(port) != 80
    except (TypeError, ValueError):
        return True


def _ms_proto_auto(ms: dict) -> bool:
    """Protokoll automatisch erkennen? Ja bei https_auto oder fehlendem Feld (alte Config)."""
    return bool(ms.get("https_auto")) or not isinstance(ms.get("https"), bool)

PROTO_PROBE_TIMEOUT = 4.0     # s je Versuch (TLS-Handshake, Klartext-Anfrage)


async def _ms_detect_https(host: str, port, timeout: float = PROTO_PROBE_TIMEOUT) -> bool | None:
    """Welches Protokoll spricht der Port? True = TLS (HTTPS), False = Klartext-HTTP,
    None = nicht feststellbar (nicht erreichbar). Zuerst ein TLS-Handshake ohne
    Zertifikatspruefung; scheitert er an der TLS-Schicht (WRONG_VERSION_NUMBER o. Ae.)
    oder antwortet der Server im Klartext mit HTTP, gilt HTTP (Gen2 auf Port 8006 u. a.)."""
    try:
        port = int(port)
    except (TypeError, ValueError):
        return None
    try:                                     # erreichbar? (sonst nicht doppelt auf Zeitueberschreitung warten)
        _r, w = await asyncio.wait_for(asyncio.open_connection(host, port), timeout)
        w.close()
    except (asyncio.TimeoutError, TimeoutError, OSError):
        return None
    ctx = _ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = _ssl.CERT_NONE
    tls_err = None
    try:
        _r, w = await asyncio.wait_for(asyncio.open_connection(host, port, ssl=ctx), timeout)
        w.close()
        with contextlib.suppress(Exception):
            await asyncio.wait_for(w.wait_closed(), 1)
        return True
    except _ssl.SSLError as err:            # TLS-Schicht: Gegenstelle spricht kein TLS
        tls_err = err
    except (asyncio.TimeoutError, TimeoutError, OSError, EOFError) as err:
        tls_err = err                        # Abbruch/keine Antwort: Klartext-Gegenprobe entscheidet
    # Klartext-Gegenprobe: antwortet der Port auf eine HTTP-Anfrage mit HTTP/…?
    try:
        r, w = await asyncio.wait_for(asyncio.open_connection(host, port), timeout)
        try:
            w.write(f"GET / HTTP/1.0\r\nHost: {host}\r\n\r\n".encode())
            await w.drain()
            head = await asyncio.wait_for(r.read(5), timeout)
        finally:
            w.close()
            with contextlib.suppress(Exception):
                await asyncio.wait_for(w.wait_closed(), 1)
        if head.startswith(b"HTTP/"):
            return False
    except Exception:
        pass
    return False if isinstance(tls_err, _ssl.SSLError) else None


def _ms_proto_store(host: str, port, https: bool) -> None:
    """Erkanntes Protokoll in loxpanel.cfg merken (https + https_auto), nur bei
    automatischer Wahl und demselben Miniserver. Best effort."""
    if not CFG_FILE.is_file():
        return
    try:
        cfg = _load_cfg()
        ms = cfg.get("miniserver")
        if (not isinstance(ms, dict) or ms.get("host") != host or not _ms_proto_auto(ms)
                or int(ms.get("port", 443)) != int(port)):
            return
        if ms.get("https") is https and ms.get("https_auto") is True:
            return
        ms["https"], ms["https_auto"] = https, True
        _write_cfg(cfg)
    except (OSError, ValueError, TypeError) as err:
        log.warning("Erkanntes Miniserver-Protokoll nicht gespeichert: %s", err)


class _LoxClient(LoxoneClient):
    """loxone_api-Client, der Objekt-Werte auch als JSON-Text annimmt (getkey2, getjwt):
    manche Firmware liefert LL.value als Text, teils mit \\" (wie lxcommunicator)."""

    @staticmethod
    def _extract_ll_value(payload):
        return ll_obj(ll_part(payload).get("value"))

# Kennung dieses Clients fuer getjwt: die Doku verlangt eine feste UUID je Client
# (der Miniserver ordnet ihr alle Tokens zu) und einen lesbaren Namen.
TOKEN_INFO = "tilebert"
# Recht 2 = Web (kurzlebig, ~12,5 h), 4 = App (Wochen). Bleibt bei 2: das Token wird vor
# Ablauf per refreshjwt erneuert (loxone_ws._token_keeper), ein kurzlebiges Token ist bei
# Verlust weniger wert, und ob jeder Benutzer das App-Recht bekommt, ist nicht belegt
# (ein Wechsel koennte bestehende Anmeldungen brechen).
TOKEN_PERM = 2


class _Expected401(logging.Filter):
    """loxone_api meldet einen 401 beim Struktur-Abruf als ERROR ("Error loading structure:
    Non-JSON response (status 401)"). Bei abgelaufenem/abgelehntem Token ist das erwartet:
    tilebert holt dann ein neues Token. Solche Meldungen nur als DEBUG fuehren."""

    def filter(self, record: logging.LogRecord) -> bool:
        if record.levelno >= logging.WARNING and "(status 401)" in record.getMessage():
            record.levelno, record.levelname = logging.DEBUG, "DEBUG"
            return logging.getLogger(record.name).isEnabledFor(logging.DEBUG) or \
                logging.getLogger().isEnabledFor(logging.DEBUG)
        return True


def _client_uuid(host, user) -> str:
    """Stabile Client-UUID im Loxone-Format (8-4-4-16) aus Miniserver und Benutzer."""
    h = hashlib.sha1(f"tilebert|{host}|{user}".encode()).hexdigest()
    return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:32]}"


async def _getjwt(c, probe: bool = False) -> str:
    """Neues Token holen (getkey2 -> getjwt) mit fester Client-UUID (Probe-Anmeldung
    beim Speichern mit eigener UUID, damit sie die laufende Verbindung nicht beruehrt)."""
    return await c.authenticate(permission=TOKEN_PERM, uuid=_client_uuid(c.host, c.user + ("|probe" if probe else "")),
                                info=TOKEN_INFO + (" Probe" if probe else ""))


def _make_client(host, user, password, port, verify_tls, https=None) -> LoxoneClient:
    """LoxoneClient bauen und bei HTTP (Gen1, Port 80 oder https=false) umstellen –
    die loxone_api setzt die Basis-URL sonst fest auf https://…"""
    c = _LoxClient(host=host, user=user, password=password, port=port, verify_tls=verify_tls)
    if not _ms_https(port, https):
        c.base_url = f"http://{host}:{port}/"
    return c


def _irc_base_store(host: str, base: str) -> None:
    if not host or base not in ("utc", "local"):
        return
    d = _ms_state()
    m = d.get("irc_base") if isinstance(d.get("irc_base"), dict) else {}
    if m.get(host) == base:
        return
    m[host] = base
    d["irc_base"] = m
    try:
        _atomic_write(MS_STATE_FILE, json.dumps(d, indent=1, ensure_ascii=False) + "\n")
    except OSError as err:
        log.warning("IRCv2-Zeitbasis nicht gespeichert: %s", err)

# Anfragen an den Miniserver (Befehle, Verlaeufe, Icons) tragen das Token der
# Anmeldung. Es laeuft nach einiger Zeit ab, die WebSocket-Verbindung fuer die
# Anzeige braucht es danach aber nicht mehr - ohne Erneuerung zeigte das Panel
# nach 1-2 Tagen weiter Werte an, nahm aber keine Befehle mehr an. Meldet der
# Miniserver 401, meldet _ms_http() sich neu an und wiederholt die Anfrage.
MS_CMD_TIMEOUT = 10      # s: ein Befehl blockiert solange die Nachrichten seines Panels
TOKEN_RENEW_MIN = 60     # s: nicht oefter neu anmelden (401 kann auch fehlende Rechte heissen)
MS_OFFLINE_GRACE = 10   # s: so lange darf der Miniserver weg sein, bevor die Panels es anzeigen
_AUTH_REJECT_RE = re.compile(r"\b(?:status|HTTP|code=)\s*(401|403|423)\b")


def _auth_rejected(err: BaseException | None) -> bool:
    """True, wenn der Miniserver die Zugangsdaten/den Benutzer abgelehnt hat.
    Bewusst nur die Fehlerklassen der loxone_api (kein WS-'authwithtoken 401':
    das ist ein normal abgelaufenes Token, das _connect_ws ohnehin erneuert) und nur
    echte Ablehnungs-Codes - 5xx/503 beim Miniserver-Neustart gehoeren NICHT dazu."""
    if err is None or type(err).__name__ not in ("LoxoneAuthError", "LoxoneRequestError"):
        return False
    return bool(_AUTH_REJECT_RE.search(str(err)))


def _ms_reason_code(rejected: bool, close_code: int | None, out_of_service: bool) -> str:
    """Kurzer Grund-Code fuer die Anzeige (Texte stehen in config.html):
    blocked/disabled/auth = Anmeldung abgelehnt, update = Miniserver aktualisiert/startet,
    slots = keine Live-Slots frei, user_changed = Benutzer geaendert, net = sonstiges."""
    if close_code == 4003:
        return "blocked"
    if close_code == 4006:
        return "disabled"
    if rejected:
        return "auth"
    if close_code == 4007 or out_of_service:
        return "update"
    if close_code == 4008:
        return "slots"
    if close_code in (4004, 4005):
        return "user_changed"
    return "net"


async def _ms_token_frei(c, jwt: str, user: str, alg: str) -> None:
    """Token der Probe-Anmeldung wieder freigeben (jdev/sys/killtoken), damit ein Speichern
    keine Token-Leichen am Miniserver hinterlaesst. Best effort, Fehler sind egal."""
    try:
        import hashlib
        import hmac
        import urllib.parse
        st, pl = await c._get_json("/jdev/sys/getkey")
        key = str(((pl.get("LL") or {}).get("value")) or "").strip()
        dm = hashlib.sha256 if str(alg).upper() == "SHA256" else hashlib.sha1
        h = hmac.new(bytes.fromhex(key), jwt.encode(), dm).hexdigest()
        await c._get_text(f"/jdev/sys/killtoken/{h}/{urllib.parse.quote(user, safe='')}")
    except Exception as err:
        log.debug("Probe-Token nicht freigegeben: %s", type(err).__name__)


# ---- Miniserver-Verbindung (frueher App-Methoden) (frueher App-Methoden) ----


def _ssl_ctx(app) -> _ssl.SSLContext:
    ctx = _ssl.SSLContext(_ssl.PROTOCOL_TLS_CLIENT)
    if not app.verify_tls:
        ctx.check_hostname = False
        ctx.verify_mode = _ssl.CERT_NONE
    else:
        ctx.load_default_certs(_ssl.Purpose.SERVER_AUTH)   # System-CAs, sonst scheitert jedes Zertifikat
    return ctx


def _apply_structure(app, st: dict) -> None:
    app.controls = st.get("controls", {})
    _canon_types(app.controls)   # z. B. AcControl -> ACControl
    app.rooms = st.get("rooms", {})
    app.cats = st.get("cats", {})
    # Audioserver-Adressen fuer den Gen-2-Event-Kanal: {serverUUID: "host:port"}
    ms = st.get("mediaServer") or {}
    # mediaserver_lox = Adresse laut Loxone, mediaservers = wirksam (eigene Adresse
    # aus audiometa.addr hat Vorrang, siehe dienste.audio._audio_addr_apply)
    app.mediaserver_lox = {u: (v or {}).get("host", "")
                           for u, v in ms.items() if isinstance(v, dict) and (v or {}).get("host")}
    app.mediaserver_names = {u: str((v or {}).get("name") or "")[:60]
                              for u, v in ms.items() if isinstance(v, dict) and (v or {}).get("host")}
    app.audioserver_by_action = {}
    dienste.audio._audio_addr_apply(app)
    dienste.audio._audiometa_migrate(app)
    # Standort des Miniservers (Loxone setzt latitude/longitude immer, fuer
    # Astro/Sonnenstand) -> Wetter ohne Konfiguration (Fallback fuer loxpanel.cfg).
    info = st.get("msInfo") or {}
    try:
        app.ms_lat = float(info["latitude"]) if info.get("latitude") not in (None, "") else None
        app.ms_lon = float(info["longitude"]) if info.get("longitude") not in (None, "") else None
    except (TypeError, ValueError, KeyError):
        app.ms_lat = app.ms_lon = None
    app.ms_location = str(info.get("location") or "").strip()
    app.rooms_with = sorted(
        {c.get("room") for c in app.controls.values() if c.get("room") in app.rooms},
        key=lambda r: app.rooms[r].get("name", ""))
    app.cats_with = sorted(
        {c.get("cat") for c in app.controls.values() if c.get("cat") in app.cats},
        key=lambda c: app.cats[c].get("name", ""))
    app.bell_map = {}
    app.alarm_map = {}
    app.sec_map = {}
    # Sperre (jLocked): je Befehlsempfaenger der State, der fuer ihn gilt.
    # Ein Unterbaustein ohne eigenen jLocked folgt seinem Baustein.
    app.sperre_state = {}

    def _sperre_eintragen(u: str, c: dict, erbe: str | None) -> None:
        st = (c.get("states") or {}).get("jLocked") or erbe
        if st:
            for k in (u, c.get("uuidAction")):
                if isinstance(k, str) and k:
                    app.sperre_state[k] = st
        for su, s in (c.get("subControls") or {}).items():
            if isinstance(s, dict):
                _sperre_eintragen(su, s, st)
    for _u, _c in app.controls.items():
        if isinstance(_c, dict):
            _sperre_eintragen(_u, _c, None)
    app.push_state = {}
    for _pu, _pc in app.controls.items():
        if _pc.get("type") == "Pushbutton":
            _ps = (_pc.get("states") or {}).get("active")
            if isinstance(_ps, str):
                app.push_state[_ps] = _pu
    # Betriebsarten (id -> Name) fuer die Wecker-Wiederholung: die `modes`
    # eines Eintrags verweisen hierauf (z.B. Wochentage Mo-So).
    app.op_modes = {str(k): v for k, v in (st.get("operatingModes") or {}).items()}
    # Globale States der Anlage (Name -> UUID): u.a. Sonnenauf-/-untergang und
    # die aktiven Betriebsmodi. Die Werte kommen ueber den WS-Stream in
    # self.states. Roh uebernehmen, die Belegung ist je Anlage verschieden.
    app.global_states = dict(st.get("globalStates") or {})
    # UTC-Abstand des Miniservers (Zeitbasis fuer Loxone-Zeiten, siehe _ms_wall)
    app._mstime_uuid = str(app.global_states.get("miniserverTime") or "")
    # Loxone-Wetterdienst: nur vorhanden, wenn die Anlage ihn gebucht hat.
    # Enthaelt die State-UUIDs (actual/forecast), die Wetterlage-Texte und
    # die Formatstrings mit den Einheiten. Der Wetterpuffer gehoert zu diesen
    # UUIDs und wird mit der Struktur zusammen verworfen.
    wsrv = st.get("weatherServer")
    app.weather_cfg = wsrv if isinstance(wsrv, dict) else {}
    app._lox_wx = {}
    app._struct_loaded = True
    dienste.front._wx_migrate(app)
    app.playerid_by_action = {}
    for _u, _c in app.controls.items():
        if _c.get("type") == "Intercom":
            _bu = (_c.get("states") or {}).get("bell")
            if _bu:
                app.bell_map[_bu] = _u
        elif _c.get("type") in SEC_ALARM_TYPES:
            _lu = (_c.get("states") or {}).get("level")
            if _lu:
                app.sec_map[_lu] = _u
        elif _c.get("type") == "AlarmClock":
            _au = (_c.get("states") or {}).get("isAlarmActive")
            if _au:
                app.alarm_map[_au] = _u
        elif _c.get("type") in ("AudioZone", "AudioZoneV2"):
            # Beide Zonentypen werden direkt am Audioserver (7091) gesteuert:
            # AudioZone -> Musikserver, AudioZoneV2 -> Audioserver Gen2 (Sonn).
            # Der Umweg ueber den Miniserver (sps/io) reicht roomfav/play NICHT
            # zuverlaessig durch; der Direktkanal (auch beim Sonn, ohne Token
            # getestet) funktioniert fuer play/pause/next/volume/roomfav.
            _det = _c.get("details") or {}
            _pid = _det.get("playerid")
            _ua = _c.get("uuidAction")
            if _ua and _pid is not None:
                app.playerid_by_action[_ua] = int(_pid)
                if _det.get("server") in app.mediaserver_lox:
                    app.audioserver_by_action[_ua] = _det["server"]
    dienste.audio._audio_addr_apply(app)   # audiohost_by_action aus audioserver_by_action
    log.info("Struktur: %d Controls, %d Räume, %d Kategorien, %d Intercom-Klingeln, %d Wecker, %d AudioZones",
             len(app.controls), len(app.rooms_with), len(app.cats_with),
             len(app.bell_map), len(app.alarm_map), len(app.playerid_by_action))


def _structure_sig(st: dict) -> str:
    """Signatur der Loxone-Struktur (Controls/Raeume/Kategorien). Aendert sich
    nur bei Config-Aenderungen (Namen, neue/entfernte Controls …), nicht bei
    State-Werten – die kommen separat ueber den WS-Stream."""
    try:
        rel = {"controls": st.get("controls", {}), "rooms": st.get("rooms", {}),
               "cats": st.get("cats", {})}
        raw = json.dumps(rel, sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.md5(raw.encode("utf-8")).hexdigest()
    except (TypeError, ValueError):
        return ""


def _adopt_structure(app, st: dict) -> bool:
    """Struktur anwenden und melden, ob sie sich seit der letzten Verbindung
    geaendert hat (Grundlage fuer den Panel-Reload). Beim allerersten Anwenden
    (`_struct_sig` noch None) gilt sie nie als 'geaendert' — frisch verbundene
    Panels holen sich die Ansichten ohnehin neu."""
    sig = _structure_sig(st)
    changed = bool(app._struct_sig and sig and sig != app._struct_sig)
    _apply_structure(app, st)
    app._struct_sig = sig
    app.housekeeping()
    return changed


async def _refresh_structure(app) -> bool:
    """Struktur neu vom Miniserver laden und anwenden, WENN sie sich geaendert
    hat (Loxone-Config geaendert). Gibt True bei Aenderung zurueck. Rein lesend;
    Fehler werden vom Aufrufer isoliert, damit die Verbindungs-Schleife lebt."""
    if app.client is None:
        return False
    try:
        st = await app.client.load_structure()
    except Exception as err:
        if "401" not in str(err):
            raise
        # Token inzwischen abgelaufen (die Trennung kam evtl. genau deshalb): neues holen,
        # das alte freigeben (falls es doch noch gilt), Struktur einmal erneut laden
        log.info("Miniserver-Token beim Struktur-Abgleich abgelehnt -> neues Token")
        async with app._auth_lock:
            await _replace_token(app, app.client, kill_old=True)
        st = await app.client.load_structure()
    if not _adopt_structure(app, st):
        return False                      # unveraendert -> nichts tun (kein Panel-Reload)
    app.states = {}                      # nach Struktur-Wechsel States frisch (MS sendet neu)
    app._dirty = True
    return True


def _proto_from_cfg(app, ms: dict) -> None:
    """Protokoll-Zustand aus der Miniserver-Config: https = wirksames Schema (None =
    noch unbekannt, dann aus dem Port), https_auto = selbst erkennen. Ein gemerktes
    Ergebnis gilt bis zu einem Verbindungsfehler; alte Configs ohne Feld erkennen beim
    ersten Verbinden."""
    h = ms.get("https")
    app.https = h if isinstance(h, bool) else None
    app.https_auto = _ms_proto_auto(ms)
    app._proto_ok = not app.https_auto or app.https is not None
    app._proto_redetect = True          # einmal neu erkennen je erfolgreicher Verbindung


async def _proto_check(app) -> bool:
    """Bei automatischer Wahl das Protokoll des Ports erkennen, falls (noch) offen.
    -> True, wenn sich das Schema dadurch geaendert hat."""
    if not app.https_auto or app._proto_ok or not app.host:
        return False
    found = await _ms_detect_https(app.host, app.port)
    if found is None:
        return False                     # nicht erreichbar: naechster Versuch (nach Pause) prueft erneut
    app._proto_ok = True
    old, app.https = _ms_https(app.port, app.https), found
    _ms_proto_store(app.host, app.port, found)
    if old != found:
        log.info("Miniserver-Protokoll erkannt: %s auf Port %s", "HTTPS" if found else "HTTP", app.port)
        return True
    return False


async def _close_conn(app) -> None:
    for c in (app.ws, app.icon_session, app.client):
        try:
            if c:
                await c.close()
        except Exception:
            pass
    app.ws = app.icon_session = app.client = None


async def reconnect(app) -> int:
    """Verbindung mit (ge-aenderter) Config neu aufbauen. Gibt Control-Anzahl
    zurueck; wirft bei falschen Zugangsdaten. Alte Verbindung bleibt bei
    Fehler bestehen (neuer Client wird nur bei Erfolg uebernommen)."""
    ms = _config()
    missing = [k for k in ("host", "user", "pass") if not ms.get(k)]
    if missing:
        raise ValueError(
            "Miniserver-Konfiguration unvollstaendig (fehlt: "
            + ", ".join(missing) + "). Bitte unter Einstellungen -> "
            "Miniserver Host, Benutzer und Passwort eintragen.")
    newc = _make_client(ms["host"], ms["user"], ms["pass"],
                        ms.get("port", 443), ms.get("verify_tls", False), ms.get("https"))
    try:
        await newc.__aenter__()
        alg = (await newc.getkey2()).hashAlg
        jwt = await _getjwt(newc)
        st = await newc.load_structure()
    except Exception:
        try:
            await newc.close()
        except Exception:
            pass
        raise
    # Erfolg -> uebernehmen
    app.host, app.port = ms["host"], ms.get("port", 443)
    _irc_base_load(app.host)
    _proto_from_cfg(app, ms)
    app.user, app.password = ms["user"], ms["pass"]
    app.verify_tls = ms.get("verify_tls", False)
    old_client, app.client = app.client, newc
    old_jwt, old_user, old_alg = app.jwt, app._jwt_user, app.alg
    app.alg = alg
    _set_token(app, jwt)
    stale, app._stale_jwt = app._stale_jwt, []
    if old_client is not None:
        # Tokens der alten Verbindung freigeben (alter Client = alter Miniserver/Benutzer)
        for j, u, a in ([(old_jwt, old_user, old_alg)] if old_jwt and old_jwt != jwt else []) + stale:
            await _kill_token(app, old_client, j, u, a)
    # Anderer/geaenderter Miniserver -> Struktur evtl. anders, dann Panels neu laden.
    if _adopt_structure(app, st):
        app._pending_reload = True
    app.states = {}
    old_is, app.icon_session = app.icon_session, \
        aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=_ssl_ctx(app)))
    app.icon_cache = {}
    app.stat_cache, app.stat2_cache, app.stat_memo = {}, {}, {}   # anderer Miniserver -> andere Verlaeufe
    app.stat_gen += 1
    old_ws, app.ws = app.ws, None   # stream_task baut WS mit neuen Daten neu auf
    app.intercom_cfg = _intercom_config()
    app._dirty = True
    for closer in (old_client, old_is, old_ws):
        try:
            if closer:
                await closer.close()
        except Exception:
            pass
    app.ms_next_retry = 0.0
    app._retry_now.set()   # neue/korrigierte Zugangsdaten: nicht erst die Pause abwarten
    return len(app.controls)


async def _connect_ws(app) -> None:
    """WS aufbauen und mit dem VORHANDENEN Token anmelden (authwithtoken). Nur wenn
    der Miniserver es ablehnt (abgelaufen/entwertet), ein neues holen und einmal neu
    verbinden. So entsteht nicht bei jeder Trennung ein weiteres Token."""
    await _open_ws(app)
    try:
        await app.ws.connect()
        await _free_stale(app)
        return
    except TokenRejected as err:
        log.info("Miniserver-Token fuer WS abgelehnt (Code %s) -> neues Token", err.code)
        with contextlib.suppress(Exception):
            await app.ws.close()
    if not app.client:
        raise ConnectionError("keine Verbindung zum Miniserver")
    async with app._auth_lock:
        await _replace_token(app, app.client, kill_old=False)   # abgelehntes Token ist schon ungueltig
    await _open_ws(app)
    try:
        await app.ws.connect()
    except TokenRejected as err:
        # Auch das frische Token abgelehnt: kein Netzfehler, sondern Ablehnung -> langer
        # Abstand (MS_RETRY_AUTH) statt alle 5-60 s ein weiteres Token; frisches freigeben
        err.fresh = True
        await _kill_token(app, app.client, app.jwt, app._jwt_user, app.alg)
        raise
    await _free_stale(app)


async def _free_stale(app) -> None:
    """Ersetzte, evtl. noch gueltige Tokens freigeben, sobald der WS mit dem neuen
    Token laeuft (killtoken auf das Token des laufenden WS wuerde ihn trennen)."""
    while app._stale_jwt:
        jwt, user, alg = app._stale_jwt.pop()
        if app.client and jwt != app.jwt:
            await _kill_token(app, app.client, jwt, user, alg)


async def _open_ws(app) -> None:
    if app.ws is not None:
        with contextlib.suppress(Exception):
            await app.ws.close()
    app.ws = LoxoneWS(host=app.host, port=app.port, user=app.user, jwt=app.jwt,
                       hash_alg=app.alg, verify_tls=app.verify_tls,
                       secure=_ms_https(app.port, app.https))
    app.ws.on_token = app._on_token_refreshed     # Token vor Ablauf erneuern (refreshjwt)
    app.ws.ms_off = lambda: mszeit._MS_OFF


def _set_token(app, jwt: str) -> None:
    app.jwt = jwt
    app._jwt_user = app.user
    app._auth_gen += 1
    app._auth_at = time.monotonic()


async def _replace_token(app, client, kill_old: bool) -> None:
    """Neues Token holen; das bisherige (falls noch gueltig) freigeben (killtoken),
    damit sich am Miniserver keine Tokens ansammeln (Doku: token storage clean)."""
    old, old_user = app.jwt, app._jwt_user
    _set_token(app, await _getjwt(client))
    if kill_old and old and old != app.jwt:
        if app.ws is not None and not getattr(getattr(app.ws, "_ws", None), "closed", True):
            # Der laufende WS ist mit dem alten Token angemeldet: erst nach dem naechsten
            # WS-Aufbau (bzw. beim Stoppen) freigeben, sonst schliesst der Miniserver ihn
            app._stale_jwt.append((old, old_user, app.alg))
            del app._stale_jwt[:-3]
        else:
            await _kill_token(app, client, old, old_user, app.alg)


async def _kill_token(app, client, jwt: str, user: str | None, alg: str) -> None:
    """Token am Miniserver freigeben (best effort, hoechstens 5 s)."""
    try:
        await asyncio.wait_for(_ms_token_frei(client, jwt, user or app.user, alg), 5)
    except Exception as err:
        log.debug("Token nicht freigegeben: %s", type(err).__name__)


async def _renew_token(app, seen_gen: int) -> bool:
    """Nach einem 401 neu anmelden. Hat eine parallele Anfrage das schon
    getan (Zaehler weiter als seen_gen), genuegt es, erneut zu senden. Innerhalb
    von TOKEN_RENEW_MIN nach der letzten Anmeldung nicht noch einmal: dann liegt
    der 401 nicht am Token. -> True, wenn sich ein Neuversuch lohnt."""
    async with app._auth_lock:
        if app._auth_gen != seen_gen:
            return True
        if not app.client or time.monotonic() - app._auth_at < TOKEN_RENEW_MIN:
            return False
        app._auth_at = time.monotonic()     # auch ein Fehlversuch sperrt fuer TOKEN_RENEW_MIN
        try:
            # 401 kann auch fehlende Rechte heissen: dann ist das alte Token noch gueltig -> freigeben
            await _replace_token(app, app.client, kill_old=True)
        except Exception as err:            # z. B. Passwort geaendert, Miniserver startet neu
            log.warning("Neuanmeldung am Miniserver fehlgeschlagen: %s", err or type(err).__name__)
            return False
        log.info("Miniserver-Token abgelaufen -> neu angemeldet")
        return True


async def _ms_http(app, path: str, timeout: float, renew: bool = True) -> tuple[int, bytes, str]:
    """GET an den Miniserver mit dem aktuellen Token; bei 401 (und renew)
    einmal neu anmelden und wiederholen. -> (HTTP-Status, Inhalt, Content-Type). Wirft
    ConnectionError ohne Verbindung, sonst aiohttp.ClientError/TimeoutError."""
    async def once() -> tuple[int, bytes, str]:
        if app.icon_session is None:
            raise ConnectionError("keine Verbindung zum Miniserver")
        scheme = "https" if _ms_https(app.port, app.https) else "http"
        headers = {"Authorization": f"Bearer {app.jwt}"} if app.jwt else {}
        async with app.icon_session.get(f"{scheme}://{app.host}:{app.port}/{path.lstrip('/')}",
                                         headers=headers,
                                         timeout=aiohttp.ClientTimeout(total=timeout)) as r:
            return r.status, await r.read(), r.headers.get("Content-Type", "")
    gen = app._auth_gen
    res = await once()
    if res[0] == 401 and renew and await _renew_token(app, gen):
        res = await once()
    return res


async def _ms_jdev(app, path: str, timeout: float = MS_CMD_TIMEOUT,
                   renew: bool = True) -> tuple[str, object]:
    """jdev-Befehl ueber _ms_http. -> (Code, LL.value); Code ist der
    LL-Code der Antwort, ohne lesbares JSON der HTTP-Status."""
    status, body, _ = await _ms_http(app, "jdev/" + path.lstrip("/"), timeout, renew)
    try:
        payload = json.loads(body.decode("utf-8", "replace").lstrip("\ufeff").strip("\x00"))
    except ValueError:
        payload = None
    code = ll_code(payload)        # "Code": "200" oder "code": 200
    return (code or str(status)), ll_part(payload).get("value")


def sec_uuids(app) -> list[str]:
    """UUIDs (Baustein + uuidAction + Unterbausteine), die der Miniserver als gesichert
    (isSecured) fuehrt. Das Panel fragt dafuer auf JEDEM Bedienweg die PIN ab."""
    key = (id(app.controls), len(app.controls))
    if app._sec_memo[0] != key:
        out: set[str] = set()
        for k, c in app.controls.items():
            if not isinstance(c, dict):
                continue
            if c.get("isSecured"):
                out.add(str(k))
                if c.get("uuidAction"):
                    out.add(str(c["uuidAction"]))
            # Unterbausteine nach ihrem eigenen isSecured bzw. dem des Elternbausteins
            # (Lichtkreis einer gesicherten Lichtsteuerung: ebenfalls nur mit PIN)
            for sc in (c.get("subControls") or {}).values():
                if isinstance(sc, dict) and (sc.get("isSecured") or c.get("isSecured")) and sc.get("uuidAction"):
                    out.add(str(sc["uuidAction"]))
        # Zentralbausteine mit direkten Sammelbefehlen: gesichertes Mitglied -> der
        # Befehl an den Zentralbaustein braucht die PIN (Doku "Central Objects")
        for k, c in app.controls.items():
            if isinstance(c, dict) and c.get("type") in app._CENTRAL_DIRECT and any(
                    (app.controls.get(m.get("uuid")) or {}).get("isSecured")
                    for m in ((c.get("details") or {}).get("controls") or []) if isinstance(m, dict)):
                out.add(str(k))
                if c.get("uuidAction"):
                    out.add(str(c["uuidAction"]))
        app._sec_memo = (key, sorted(out))
    return app._sec_memo[1]


def needs_pin(app, uuid: str, cmd: str) -> bool:
    """Befehl ohne PIN an einen gesicherten Baustein: nicht ausfuehren, PIN verlangen."""
    if not uuid or (cmd.startswith(("__", "roomfav/get")) and not cmd.startswith(("__irrig/", "__ircov/", "__vol/"))):
        return False
    return uuid in sec_uuids(app)


def _spot_command_ok(app, uuid, cmd):
    c = seiten.ansicht._resolve_control_by_action(app, uuid) or {}
    if c.get("type") != "SpotPriceOptimizer" or not cmd.startswith("start/"):
        return True
    parts = cmd.split("/")
    if len(parts) != 3:
        return False
    demand, period = (app._num(v) for v in parts[1:])
    if demand is None or period is None or period < 1 or period % 1:
        return False
    det = c.get("details") or {}
    if det.get("demandByLogic"):
        if demand != 0:
            return False
    elif demand < 0.25 or (demand * 4) % 1 or demand > period:
        return False
    return not det.get("periodByLogic") or period == dienste.statistik._spot_num(app, c, "period")


def not_permitted(app, uuid: str, cmd: str) -> bool:
    """True, wenn ein Code 423 vom Miniserver 'gerade nicht berechtigt' heisst
    (NFC Code Touch output/<n>) und nicht die eigene PIN-Sperre ist."""
    c = seiten.ansicht._resolve_control_by_action(app, uuid) or app.controls.get(uuid) or {}
    if c.get("type") != "NfcCodeTouch" or not cmd.startswith("output/"):
        return False
    return time.monotonic() >= app._pin_fail.get(uuid, (0, 0.0))[1]


def pin_sperre(app, uuid: str, cmd: str = "") -> int:
    """Minuten (aufgerundet), die ein Baustein nach zu vielen falschen PINs noch gesperrt ist, sonst 0.
    Sammelbefehle (__central/) geben die PIN an ihre Mitglieder weiter: laengste Sperre der Mitglieder."""
    ids = [uuid]
    if cmd.startswith("__central/"):
        mitglieder = ((app.controls.get(uuid) or {}).get("details") or {}).get("controls") or []
        ids += [(app.controls.get(m.get("uuid")) or {}).get("uuidAction") for m in mitglieder]
    rest = max(app._pin_fail.get(i, (0, 0.0))[1] for i in ids) - time.monotonic()
    return max(0, math.ceil(rest / 60))


async def _secured_command(app, uuid: str, cmd: str, pin: str) -> str | None:
    """Loxone secured-command: getvisusalt -> Hash(visuPw:salt) -> HMAC(key) -> ios."""
    if app._sperre_text(uuid):
        return "423"
    # PIN-Raten bremsen: nach 5 Fehlversuchen je Baustein wachsende Sperre (1-16 min)
    fails, until = app._pin_fail.get(uuid, (0, 0.0))
    if time.monotonic() < until:
        log.warning("PIN fuer %s gesperrt (zu viele Fehlversuche)", uuid)
        return "423"
    # Ein abgelaufenes Token faellt hier auf (und wird erneuert), nicht erst
    # beim ios-Aufruf: dort hiesse ein Fehler "Visu-Passwort falsch".
    _, val = await _ms_jdev(app, f"sys/getvisusalt/{quote(app.user, safe='')}")
    val = ll_obj(val)              # Objekt, oder JSON-Text (Firmware-Eigenheit)
    val = val if isinstance(val, dict) else {}
    key, salt = val.get("key", ""), val.get("salt", "")
    if not key or not salt:
        # Ohne Schluessel waere jeder Hash falsch und wuerde als falsche PIN zaehlen
        log.warning("getvisusalt ohne Schluessel/Salt - gesicherter Befehl %s nicht gesendet", uuid)
        return None
    alg = (val.get("hashAlg") or "SHA1").upper()
    digest = hashlib.sha256 if alg == "SHA256" else hashlib.sha1
    pwhash = digest(f"{pin}:{salt}".encode()).hexdigest().upper()
    h = hmac.new(bytes.fromhex(key), pwhash.encode(), digest).hexdigest()
    # Der Hash gilt nur einmal, und ein Fehler hier heisst meist falsches
    # Visu-Passwort -> nicht neu anmelden (das Token war eben noch gueltig).
    code, _ = await _ms_jdev(app, f"sps/ios/{h}/{uuid}/{cmd}", renew=False)
    log.info("secured cmd %s/%s -> Code %s", uuid, cmd, code)
    if str(code) == "200":
        app._pin_fail.pop(uuid, None)
    elif str(code) == "423" and not_permitted(app, uuid, cmd):
        pass        # PIN stimmte, Benutzer gerade nicht berechtigt (NFC output/<n>): kein Fehlversuch
    elif code is None:
        pass        # keine Antwort: sagt nichts ueber die PIN, also kein Fehlversuch
    else:
        fails += 1
        app._pin_fail[uuid] = (fails, time.monotonic() + (60 * 2 ** min(fails - 5, 4) if fails >= 5 else 0))
    return code


# ---- Zeitbasis IRCv2 (Selbstkalibrierung) ----------------------------------
# Die Doku nennt fuer override/<modus>/<until> und overrideEntries.start/end nur
# "Seconds since 2009" ohne Zone. Nach einem eigenen Override setzt der Miniserver
# overrideEntries[0].start auf "jetzt" - daran laesst sich ablesen, ob er Ortszeit
# oder UTC meint. Die Basis wird gemerkt; passte sie beim ersten Mal nicht, wird
# der Override einmal mit korrigierter Endzeit wiederholt (nicht bei PIN-Bausteinen).
def _irc_cal_arm(app, uuid: str, mid: int, secs: int, sent_at: float, secured: bool) -> str | None:
    if mszeit._MS_OFF is None and _container_off() == 0:
        return None         # beide Basen gleich (UTC): nichts zu lernen
    c = seiten.ansicht._resolve_control_by_action(app, uuid) or {}
    su = (c.get("states") or {}).get("overrideEntries")
    if not isinstance(su, str):
        return None
    app._irc_cal[su] = (uuid, mid, secs, sent_at, secured)
    return su


def _irc_cal_check(app, su: str, value: object) -> None:
    uuid, mid, secs, sent_at, secured = app._irc_cal.get(su) or (None, 0, 0, 0.0, True)
    if uuid is None:
        return
    if time.time() - sent_at > 120:
        app._irc_cal.pop(su, None)
        return
    ents = ll_obj(value) if isinstance(value, str) else value
    try:
        start = int(float(ents[0]["start"]))
    except (TypeError, ValueError, KeyError, IndexError):
        return              # (noch) kein Eintrag: auf das naechste Update warten
    if start < _s2009_local(sent_at) - 900 and start < int(sent_at) - _EPOCH_2009 - 900:
        return              # alter Eintrag (Override von vorher): auf den neuen warten
    app._irc_cal.pop(su, None)
    loc, utc = _s2009_local(sent_at), int(sent_at) - _EPOCH_2009
    if loc == utc:
        return
    base = "local" if abs(start - loc) <= abs(start - utc) else "utc"
    if min(abs(start - loc), abs(start - utc)) > 600:
        log.info("IRCv2-Zeitbasis: overrideEntries.start=%s passt zu keiner Basis - unveraendert", start)
        return
    if base != mszeit._IRC_BASE:
        log.info("IRCv2-Zeitbasis: Miniserver rechnet in %s (bisher %s)", base, mszeit._IRC_BASE)
        mszeit._irc_base_set(base)
        _irc_base_store(app.host, base)
        if not secured:
            rest = int(sent_at + secs - time.time())
            if rest >= 60:
                app._spawn(app.command(uuid, f"__ircov/{mid}/{rest}"))
        else:
            log.warning("IRCv2-Zeitbasis korrigiert: Endzeit des eben gesetzten Overrides (PIN-Baustein) "
                        "um %d min verschoben, folgende stimmen", abs(utc - loc) // 60)


async def stream_task(app) -> None:
    # Dauer-Loop: Erstverbindung + Reconnect zum Miniserver. Bricht NIEMALS
    # den HTTP-Server ab — auch wenn der Miniserver (noch) nicht erreichbar
    # oder das Passwort falsch ist (dann bleibt /settings bedienbar).
    # Wartezeit zwischen Versuchen waechst (MS_RETRY). Von vorn beginnt sie
    # erst, wenn eine Verbindung mindestens so lange hielt wie die laengste
    # Wartezeit - sonst liefe ein Miniserver, der sofort wieder trennt, in
    # eine Anmeldung alle paar Sekunden. Lehnt der Miniserver die Anmeldung
    # ab, gelten die deutlich laengeren MS_RETRY_AUTH (Schutz vor Sperre).
    retry, auth_retry, connected_at = 0, 0, None
    while True:
        try:
            if not app.host:
                # Noch kein Miniserver konfiguriert -> auf /settings warten
                # (kein Verbindungsversuch, kein Log-Spam).
                await asyncio.sleep(5)
                continue
            if app.client is not None and await _proto_check(app):
                await _close_conn(app)    # Protokoll neu erkannt und anders: Client neu bauen
            if app.client is None:
                await app.start()          # Erstverbindung / nach hartem Reset
            elif app.ws is None:
                # Reiner WS-Neuaufbau (z.B. nach Miniserver-Reboot durch eine
                # Loxone-Config-Aenderung): Struktur mitziehen, damit neue/
                # umbenannte Controls ohne tilebert-Neustart erscheinen. Fehler
                # isoliert -> Reconnect scheitert nie an der Struktur.
                try:
                    if await _refresh_structure(app):
                        app._pending_reload = True   # Panels neu laden lassen
                        log.info("Loxone-Struktur geaendert -> uebernommen, Panels werden neu geladen")
                except LoxoneAuthError:
                    raise                     # Neuanmeldung abgelehnt: nicht gleich noch einmal per WS
                except Exception:
                    log.exception("Struktur-Refresh beim Reconnect uebersprungen")
                await _connect_ws(app)    # WS neu (Settings-Reconnect / nach Abriss)
            connected_at = time.monotonic()
            auth_retry = 0                  # Anmeldung hat funktioniert
            app._proto_redetect = True     # nach dem naechsten Fehler darf wieder einmal erkannt werden
            app._retry_now.clear()
            app.ms_reason, app.ms_next_retry = "", 0.0
            app.ms_up, app.ms_up_since = True, time.time()
            ws = app.ws
            await ws.stream(app._on_value, app._on_weather)
            code = getattr(ws, "close_code", None)
            why = describe_close(code)
            raise ConnectionError(
                "WS-Stream beendet"
                + (f" (Close-Code {code}" + (f": {why}" if why else "") + ")" if code and code != 1000 else "")
                + (" - Miniserver meldete Neustart/Update" if getattr(ws, "out_of_service", False) else ""))
        except asyncio.CancelledError:
            raise
        except Exception as err:
            if app.ms_up:
                app.ms_up, app.ms_down_since = False, time.time()
            if connected_at is not None and time.monotonic() - connected_at >= MS_RETRY[-1]:
                retry = 0
            connected_at = None
            close_code = getattr(app.ws, "close_code", None) if app.ws else None
            close_reason = str(getattr(app.ws, "close_reason", "") or "") if app.ws else ""
            oos = bool(getattr(app.ws, "out_of_service", False)) if app.ws else False
            try:
                if app.ws:
                    await app.ws.close()
            except Exception:
                pass
            app.ws = None
            if app.ws is None and (app._last_close[0] is not None or app._last_close[2]):
                close_code, close_reason, oos = app._last_close   # WS scheiterte schon in start()
            app._last_close = (None, "", False)
            rejected = _auth_rejected(err) or close_code in WS_CLOSE_NO_HAMMER or bool(getattr(err, "fresh", False))
            # Kein Neuanmelden auf Verdacht: der naechste WS-Aufbau versucht zuerst das
            # vorhandene Token (authwithtoken) und holt nur bei Ablehnung ein neues.
            # Fehler des HTTP-Clients (getkey2/getjwt/Struktur) -> harter Reset wie bisher.
            if type(err).__name__ in ("LoxoneAuthError", "LoxoneRequestError"):
                await _close_conn(app)
            lock = lock_seconds(close_reason) if close_code == 4003 else None
            if close_code == 4003 and lock is not None:
                # Restsperre aus dem Close-Grund (lxcommunicator): genau so lange warten
                wait = min(max(lock + 5, 30), 24 * 3600)
                auth_retry += 1
                log.warning("Miniserver-Anmeldung gesperrt (zu viele Fehlversuche) — noch %d s, "
                            "naechster Versuch in %d s", lock, wait)
            elif rejected:
                wait = MS_RETRY_AUTH[min(auth_retry, len(MS_RETRY_AUTH) - 1)]
                auth_retry += 1
                log.warning("Miniserver lehnt die Anmeldung ab (%s) — naechster Versuch in %d min "
                            "(Schutz vor Konto-Sperre; Zugangsdaten unter Einstellungen pruefen, "
                            "neue Eingaben wirken sofort)", err, wait // 60)
            elif oos or close_code == 4007:
                # Neustart/Update: der Miniserver liefert erst einmal 503 -> nicht sofort
                # anklopfen (lxcommunicator schliesst und wartet ebenfalls)
                wait = max(MS_RETRY_OOS, MS_RETRY[min(retry, len(MS_RETRY) - 1)])
                retry += 1
                log.warning("Miniserver startet neu/wird aktualisiert — neuer Versuch in %ss", wait)
            else:
                wait = MS_RETRY[min(retry, len(MS_RETRY) - 1)]
                retry += 1
                log.warning("Miniserver nicht verbunden (%s) — neuer Versuch in %ss", err, wait)
            if app.https_auto and app._proto_redetect and not rejected and close_code != 4003:
                # Automatische Protokollwahl: Fehler kann am Schema liegen (Port umgestellt) ->
                # beim naechsten Versuch (nach der Pause) EINMAL neu erkennen, bis wieder verbunden
                app._proto_ok, app._proto_redetect = False, False
            app.ms_reason = _ms_reason_code(rejected, close_code, oos)
            app.ms_next_retry = time.time() + wait
            # Pause, aber durch reconnect() (neue Zugangsdaten) jederzeit abbrechbar.
            try:
                await asyncio.wait_for(app._retry_now.wait(), timeout=wait)
            except asyncio.TimeoutError:
                pass
            # Signal verbrauchen: sonst bliebe es gesetzt und der naechste Fehlversuch
            # ginge ohne jede Pause im Kreis.
            app._retry_now.clear()


async def ms_sysinfo(app) -> dict:
    """Systemwerte des Miniservers fuer die Startseite, hoechstens alle 30 s
    abgefragt: Firmware, CPU-Last, Tasks und die Antwortzeit (ms) der
    CPU-Abfrage. Fehlende Werte (aeltere/neuere Firmware) bleiben weg."""
    now = time.monotonic()
    if not app.ms_up or now - app._msinfo_t < 30:
        return app._msinfo if app.ms_up else {}
    app._msinfo_t = now

    async def one(path: str):
        t0 = time.monotonic()
        try:
            code, val = await _ms_jdev(app, path, timeout=3, renew=False)
        except Exception:
            return None, None
        ms = round((time.monotonic() - t0) * 1000)
        return (str(val).strip() if code == "200" and val not in (None, "") else None), ms

    keys = (("cpu", "sys/cpu"), ("tasks", "sys/numtasks"), ("fw", "cfg/version"))
    res = await asyncio.gather(*(one(p) for _, p in keys))
    info = {k: v for (k, _), (v, _) in zip(keys, res) if v}
    if res[0][1] is not None and res[0][0]:
        info["rtt"] = res[0][1]
    app._msinfo = info
    return info


def ms_ok(app, now: float | None = None) -> bool:
    """Miniserver fuer die Panels erreichbar? Kurze Abbrueche (Reconnect,
    Token-Erneuerung) bis MS_OFFLINE_GRACE zaehlen noch als erreichbar."""
    return app.ms_up or (now or time.time()) - app.ms_down_since < MS_OFFLINE_GRACE
