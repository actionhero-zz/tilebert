"""Miniserver: Konstanten und reine Helfer der Verbindung (Protokoll, Token, Client,
Fehlertexte). Die Verbindung selbst haelt noch App (Phase 1.5)."""
from __future__ import annotations

import asyncio
import calendar
import contextlib
import hashlib
import json
import logging
import re
import ssl as _ssl
import time

from loxone_api import LoxoneClient

from gemeinsam import log
from konfig import CFG_FILE, MS_STATE_FILE, _atomic_write, _load_cfg, _write_cfg
from loxone_ws import ll_obj, ll_part


def _container_off(ts: float | None = None) -> int:
    t = time.time() if ts is None else ts
    return calendar.timegm(time.localtime(t)) - int(t)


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


def _ms_state() -> dict:
    try:
        d = json.loads(MS_STATE_FILE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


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
