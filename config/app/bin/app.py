"""App: Zustand des Servers (Struktur, Werte, Panels, Geraete, Verbindungen) und die Methoden,
die direkt daran haengen (Werte lesen, Profile, Symbole, Alarme, Befehle). Die Themen liegen als Funktionen fn(app, ...)
in miniserver, verteilung, seiten/, dienste/."""
from __future__ import annotations

import asyncio
import contextlib
import json
import math
import re
import time
from datetime import datetime, timedelta
from urllib.parse import quote, unquote

import aiohttp
import dienste.audio
import dienste.geraete
import dienste.kamera
import miniserver
import seiten.ansicht
import seiten.tabs
import seiten.zentral
import theme_colors
import verteilung
from aiohttp import web
from audioserver import AudioBackend, make_backend
from audioserver_events import AudioEventClient
from gemeinsam import (
    _AUDIO_V2_EXTRA_RE,
    _BG_TYPES,
    _CMD_BAD_PCT_RE,
    _CMD_OK_RE,
    _COVER_MAX_BYTES,
    _EXC_SEEN,
    _NUMFMT,
    _PREFIX,
    _UUID_CMD_RE,
    _UUID_RE,
    AMBIENT_BG_MODES,
    AMBIENT_MODES,
    COVER_TIMEOUT,
    ICON_CACHE_MAX,
    LIGHT,
    SPERRE_DURCH,
    SPERRE_KURZ,
    THEME_UI_KEYS,
    VALID_TABS,
    _calendar_config,
    _clean,
    _clean_icon,
    _clean_lang,
    _cmd_plausible,
    _cmd_watch_config,
    _diag_config,
    _fc_size,
    _grid,
    _hex_rgb,
    _intercom_config,
    _is_layout_tab,
    _is_sentinel,
    _is_tab,
    _kurz_modus,
    _log_once_warn,
    _night_config,
    _pushlog_load,
    _sanitize_layout,
    _sanitize_saver,
    _sound_file_for,
    _sperre_lesen,
    log,
    seed_kiosk_last,
    lies_bis,
)
from konfig import (
    _CFGDIR,
    BG_DIR,
    DEFAULT_THEME,
    IRR_TIMER_FILE,
    PANELS_FILE,
    SCENE_LIGHT_FILE,
    SOUNDS_DIR,
    _atomic_write,
    load_devices,
    load_devinfo,
    load_kiosk_last,
    load_panels,
    load_theme,
    vorgabe_kategorien,
)
from loxone_api import LoxoneClient
from loxone_ws import LoxoneWS
from mszeit import _irc_base_load, _ms_dt, _ms_now_dt, _ms_set_time, _s2009_irc
from zugang import _DEV_UNLOCK


class App:
    def __init__(self, ms: dict, audio: dict | None = None,
                 audiometa: dict | None = None):
        # ms kann leer sein (noch kein Miniserver konfiguriert) -> Server startet
        # trotzdem, /settings bleibt bedienbar; verbunden wird erst mit host.
        self.host, self.port = ms.get("host", ""), ms.get("port", 443)
        _irc_base_load(self.host)
        miniserver._proto_from_cfg(self, ms)
        self.user, self.password = ms.get("user", ""), ms.get("pass", "")
        self.verify_tls = ms.get("verify_tls", False)

        self.audio_cfg = audio or {}
        self.audio: AudioBackend | None = make_backend(self.audio_cfg)
        # Ein Steuerungs-Backend je Audioserver-Host (WS 7091), aufgebaut on
        # demand aus dem in der Struktur hinterlegten mediaServer-Host.
        self.audio_backends: dict[str, AudioBackend] = {}
        # Gen-2-Audioserver-Metadaten (universeller audio_event-Kanal, Port 7091):
        # Adressen werden AUTOMATISCH aus der Loxone-Struktur (/mediaServer/<uuid>
        # /host) gelesen; pro Audioserver ein Event-Client. Zonen-Zuordnung ueber
        # control.details.server (-> host) + details.playerid. Funktioniert mit
        # Original-Audioserver, Sonn und jedem Nachbau, ohne IP-Eingabe.
        self.audiometa_cfg = audiometa or {}
        self.mediaservers: dict[str, str] = {}          # serverUUID -> "host:port" (wirksam, eigene Adresse vor Loxone)
        self.mediaserver_lox: dict[str, str] = {}       # serverUUID -> "host:port" laut Loxone-Struktur
        self.mediaserver_names: dict[str, str] = {}     # serverUUID -> Name aus der Struktur
        self.audio_clients: dict[str, AudioEventClient] = {}  # host -> Client
        # uuidAction -> Loxone-playerid (fuer Audioserver-Kommandos)
        self._vol_ziel: dict[str, tuple[int, float]] = {}   # Zone -> (zuletzt gesendete Lautstaerke, gilt bis)
        self.playerid_by_action: dict[str, int] = {}
        # uuidAction -> Audioserver-Host (aus mediaServer der Struktur). So
        # steht der Host auch fest, wenn nichts spielt (kein Cover zum Ableiten).
        self.audiohost_by_action: dict[str, str] = {}
        self.audioserver_by_action: dict[str, str] = {}  # uuidAction -> serverUUID

        self.client: LoxoneClient | None = None
        self.ws: LoxoneWS | None = None
        self.states: dict[str, object] = {}
        self.controls: dict = {}
        self.rooms: dict = {}
        self.cats: dict = {}
        self.rooms_with: list[str] = []
        self.cats_with: list[str] = []
        self.conn_route: dict[web.WebSocketResponse, dict] = {}
        self.conn_prof: dict[web.WebSocketResponse, dict] = {}
        self.conn_dev: dict[web.WebSocketResponse, str] = {}   # ws -> Geraete-Kennung (?device=)
        self.conn_info: dict[web.WebSocketResponse, dict] = {}  # ws -> {dev, kiosk, ip, ts} (Geraeteverwaltung)
        self._drv_session: aiohttp.ClientSession | None = None   # HTTP-Session fuer Display-Treiber (Kiosk-Apps)
        self._sec_memo: tuple = (None, [])                          # (Schluessel, gesicherte UUIDs) fuer sec_uuids()
        self.panels = load_panels()
        self.devices = load_devices()   # Agent-Name -> {auto, modes:{modus:profil}}
        self.kiosk_last = load_kiosk_last()   # Geraetename -> zuletzt gemeldeter Kiosk-Typ
        self.devinfo = load_devinfo()   # uid -> {name, info, ip, first, last} (Geraete-Erkennung)
        if seed_kiosk_last(self.kiosk_last, self.devinfo):
            dienste.geraete._save_kiosk_last(self)
        self._fx_pending = dienste.geraete._fx_mig_init(self)   # Effekte: Geraete, die noch uebernehmen (s. migrate_fx)
        self.last_mode = ""             # zuletzt gesetzter Betriebsmodus (fuer Nachziehen beim Verbinden)
        self._struct_sig: str | None = None   # Signatur der Loxone-Struktur (erkennt Config-Aenderungen)
        self._pending_reload = False          # -> Panels beim naechsten Tick neu laden ({t:"reload"})
        self._retry_now = asyncio.Event()     # weckt stream_task aus der Reconnect-Pause
        self.global_states: dict = {}   # globale States der Anlage (Name -> UUID), s. _apply_structure
        self.op_modes: dict = {}        # Betriebsarten der Anlage (Id -> Name), s. _apply_structure
        # Lichtszenen: gelernte Helligkeit/Farbe {lc-uuid: {mood-id: {"b":0-100,"c":"#rrggbb"}}}
        try:
            self.scene_light: dict = json.loads(SCENE_LIGHT_FILE.read_text(encoding="utf-8"))
        except Exception:
            self.scene_light = {}
        # Bewaesserung: {"<uuidAction>|<zone>": {"end": t, "start": t, "pin": bool}} - ueberlebt Neustarts
        try:
            self._irr_due: dict = json.loads(IRR_TIMER_FILE.read_text(encoding="utf-8"))
            if not isinstance(self._irr_due, dict):
                self._irr_due = {}
        except Exception:
            self._irr_due = {}
        self._irr_pin: dict = {}        # PIN je Eintrag nur im Speicher (nie auf die Platte)
        self._irr_try = 0.0
        self._sl_seen: dict = {}        # lc-uuid -> [mood-id, seit, gemessen]
        self._sl_next = 0.0             # naechste Pruefung (alle 3 s)
        self._sl_dirty = False
        self._sl_saved = 0.0
        self._night_on = False          # Nachtmodus aktiv? (-> {t:"night"} an die Panels)
        self.night_cfg = _night_config()  # {"control": uuid} -> dessen active-State = Nacht
        self._dirty = True
        # Zuletzt an JEDE Verbindung zugestellte Nutzlast, je Art getrennt
        # ({"view":…, "player":…, "energy":…}). Grundlage dafuer, unveraenderte
        # Ansichten gar nicht erst zu senden. Eingetragen wird ausschliesslich
        # NACH erfolgreichem Senden - ein abgebrochener Versuch darf nie als
        # zugestellt gelten.
        self._last_sent: dict = {}
        # Sendesperre je Panel-Verbindung: Navigation (ws_handler) und Live-Updates
        # (broadcaster) schreiben sonst gleichzeitig in dieselbe Verbindung.
        self._ws_locks: dict = {}
        self._nr_day = time.localtime().tm_yday   # naechtlicher Fully-Neustart: erst ab der naechsten Nacht
        self._dev_gone: dict[str, float] = {}     # Geraetename -> Zeitpunkt der letzten Trennung
        self._mstime_uuid = ""            # State-UUID von miniserverTime (globaler State)
        self._irc_cal: dict = {}          # overrideEntries-State -> laufende Kalibrierung
        self.jwt: str | None = None
        self._jwt_user: str | None = None   # Benutzer, fuer den self.jwt ausgestellt ist
        self._stale_jwt: list = []          # ersetzte Tokens, freizugeben nach dem naechsten WS-Aufbau
        self._last_close: tuple = (None, "", False)   # Close-Info eines WS, der in start() scheiterte
        self.alg: str = "SHA1"
        self._auth_gen = 0               # zaehlt jede Anmeldung (-> _renew_token)
        self._auth_at = 0.0              # monotonic der letzten Anmeldung
        self._auth_lock = asyncio.Lock()
        self.icon_session: aiohttp.ClientSession | None = None
        self.icon_cache: dict[str, tuple[bytes, str]] = {}
        # Verlaufsdaten: (uuidAction, "JJJJMM") -> (monotonic, JJJJMM beim Abruf,
        # [(sekunden, [werte])] oder None nach Abruffehler). Ein Monat, der beim
        # Abruf schon vorbei war, aendert sich nicht mehr.
        self.stat_cache: dict[tuple[str, str], tuple[float, str, list | None]] = {}
        self.prognose_cache = {}
        self.prognose_pending = set()
        self.stat_pending: set[tuple] = set()
        self._stat_doc_path = False    # True: dokumentierten Statistik-Pfad zuerst versuchen
        self._stat_doc_path_tried = False   # True: ein Pfad lieferte schon Daten -> 404 heisst "leerer Monat"
        # statisticV2 (Energie-Zaehler): (uuidAction, Gruppe, Ausgang, Zeitraum) ->
        # (monotonic, [(sekunden, [wert])] oder None nach Abruffehler). Hoechstens
        # zwei Abrufe gleichzeitig; die Loxone-App erlaubt 4 (Gen 2) bzw. 1 (Gen 1).
        self.stat2_cache: dict[tuple, tuple[float, list | None]] = {}
        self.stat2_sem = asyncio.Semaphore(2)
        self.stat_gen = 0              # zaehlt jeden Abruf, Schluessel fuer stat_memo
        self.stat_memo: dict[tuple, list] = {}
        self.theme = load_theme()
        self.intercom_cfg = _intercom_config()
        # Front (Screensaver): Kalender + Wetter. front_task() laedt periodisch,
        # _front ist die zuletzt gebaute Nachricht ({"t":"front",...}), _front_key
        # ihr Abbild zum Vergleich (nur bei Aenderung neu senden), _front_meta der
        # Status fuer die Config-Seite. _front_refresh weckt front_task (nach dem
        # Speichern und bei neuem Wetter vom Miniserver).
        self.calendar_cfg = _calendar_config()
        # Loxone-Wetterserver: Konfiguration aus der Struktur, Rohdaten je
        # State-UUID (kommen ueber den WS als eigene Tabelle) und die zuletzt
        # tatsaechlich verwendete Quelle fuer die Diagnose.
        self.weather_cfg: dict = {}
        self._lox_wx: dict[str, list] = {}
        # Aktive Wetterquelle: "miniserver", "open-meteo" oder "" (kein Wetter).
        # Open-Meteo nur als bewusst gewaehlte Option (calendar.weather_om) und nur
        # ohne Loxone-Wetterdienst; einen automatischen Rueckfall gibt es nicht.
        self._wx_source: str = ""
        # Struktur einmal geladen? Erst dann steht fest, ob es einen Wetterdienst gibt
        # (fuer die einmalige Umstellung bestehender Open-Meteo-Anlagen, _wx_migrate).
        self._struct_loaded: bool = False
        # Standort des Miniservers (aus msInfo): Sonnenzeiten und Open-Meteo ohne Eingabe.
        self.ms_lat: float | None = None
        self.ms_lon: float | None = None
        self.ms_location: str = ""
        self._front: dict | None = None
        self._front_key: str | None = None
        self._front_meta: dict = {}
        # Letzter erfolgreich geladener Stand je Teil (Feiertage, Wetter) plus
        # dessen Uhrzeit. Ueberbrueckt Aussetzer der Quellen, siehe _front_keep().
        self._front_good: dict = {}
        # Dasselbe fuer die Termine, aber JE KALENDER: {Quellenschluessel ->
        # {"events": [...], "zeit": "HH:MM"}}. Mit mehreren Abos reicht ein
        # gemeinsamer Stand nicht — faellt iCloud aus und Google liefert, waere
        # die Terminliste nicht leer und der alte Stand (mit den iCloud-
        # Terminen darin) wuerde ueberschrieben.
        self._front_good_cal: dict = {}
        self._front_dirty = False
        self._tick_memo: dict = {}
        self._cat_vorgabe = vorgabe_kategorien()
        self._cat_memo: tuple = (None, {})   # (Farbtabelle, {Kategoriename: Eintrag}), s. _cat_entry
        self._pin_fail: dict = {}                            # uuid -> (Fehlversuche, gesperrt bis)
        self._dt_val: dict = {}                              # analoge Schaltuhr: gewaehlter Timer-Wert je uuid
        self._diag_cpu: tuple | None = None                 # (process_time, monotonic) der letzten Diagnose-Zeile
        self._rt_sum, self._rt_n, self._rt_max = 0.0, 0, 0.0   # Renderzeit (Diagnose)
        self._front_sent: dict | None = None    # zuletzt an alle verteilter Stand (fuer Nur-Wetter-Nachrichten)
        self._front_refresh = asyncio.Event()
        # Letzter fertig gebauter Front-Stand (nach _front_keep) und ab wann der
        # Kalender wieder aus dem Netz geholt wird (time.monotonic(), 0 = sofort).
        # Ein Wetter-Push des Miniservers baut die Front aus diesem Stand neu und
        # ruft KEINEN Kalender ab, siehe front_task().
        self._front_last: dict | None = None
        self._front_cal_due = 0.0
        self._front_session: aiohttp.ClientSession | None = None
        self.bell_map: dict[str, str] = {}
        # Gesperrte Bausteine (jLocked): Befehlsempfaenger (Baustein, uuidAction,
        # Unterbaustein) -> State-UUID von jLocked, die fuer ihn gilt
        self.sperre_state: dict[str, str] = {}
        self.push_state: dict[str, str] = {}      # State-UUID "active" -> Taster-UUID
        self.push_hist: dict[str, list] = _pushlog_load()   # Taster-UUID -> letzte Ausloesungen
        self._bell_prev: dict[str, object] = {}
        # Klingel (Intercom): analog zum Wecker beide Flanken als Queue, damit
        # der Ton (falls fuer diese Intercom aktiviert) so lange laeuft, wie
        # der bell-Impuls am Miniserver ansteht, und nicht verloren geht, wenn
        # kurz hintereinander mehrere Ereignisse anfallen.
        self._pending_ring: list[dict] = []
        # Miniserver-Verbindung fuer die Panels: up = Stream laeuft, down_since =
        # Beginn des Ausfalls (Kulanz MS_OFFLINE_GRACE), ms_sent = zuletzt gemeldet.
        self.ms_up = False
        self.ms_down_since = time.time()
        self.ms_sent: bool | None = None
        self.ms_up_since = 0.0
        # Grund der Trennung fuer die Startseite (/api/msstatus): kurzer Code statt Roh-
        # Fehlertext (Fehlermeldungen enthalten Miniserver-Antworten; das UI soll nur
        # feste Texte zeigen). ms_next_retry = Zeitpunkt des naechsten Versuchs (epoch).
        self.ms_reason = ""
        self.ms_next_retry = 0.0
        self.cmd_watch = _cmd_watch_config()
        self.diag = _diag_config()               # Diagnose-Log (System -> Diagnose)
        self._diag_vals = 0                      # empfangene Werte seit der letzten Statistik
        self._diag_next = 0.0
        self._msinfo: dict = {}          # Systemwerte des Miniservers (Startseite), s. ms_sysinfo
        self._msinfo_t = 0.0
        # Wecker (AlarmClock): isAlarmActive-State-UUID -> Control-UUID. Flanke
        # 0->1/1->0 wird als {"t":"alarm",...} ans Panel gepusht (Weckton an/aus).
        self.alarm_map: dict[str, str] = {}
        self._alarm_prev: dict[str, object] = {}
        # Sicherheits-Alarme (Alarmanlage, Rauchmelder): State "level" -> Baustein
        self.sec_map: dict[str, str] = {}
        self._sec_prev: dict[str, object] = {}
        self._sec_seit: dict[str, float] = {}      # Baustein -> Beginn des laufenden Alarms
        self._pending_sec: list[dict] = []
        self._pending_alarm: list[dict] = []
        self.agents: dict[str, dict] = {}   # ip -> Panel-Agent (Fernstart)
        self.bg_tasks: set = set()          # laufende Hintergrund-Tasks (z.B. Favs anfordern)
        self._item_errors: set[str] = set()   # Bausteine, deren Kachel schon einmal fehlschlug (Log nur einmal)
        self._cam_hubs: dict[str, "dienste.kamera.CamHub"] = {}           # Kamera-UUID -> Verteiler (eine Verbindung je Kamera)
        # Dynamisches Song-Cover (iTunes) fuer Zonen, die nur ein Sender-Logo
        # liefern (z.B. Sonn/Audioserver): "artist\ntitle" -> (url|None, expiry).
        self._cover_cache: dict[str, tuple[str | None, float]] = {}
        # NFC Code Touch: Zutrittsverlauf je Baustein {uuid: (historyDate, Zeilen)}
        self._nfc_hist: dict[str, tuple[object, list]] = {}
        self._nfc_pending: set[str] = set()
        self._cover_pending: set[str] = set()

    def drop_conn(self, ws) -> None:
        """Alle Daten einer Panel-Verbindung vergessen (getrennt oder tot).
        EINE Stelle fuer alle conn_*-Tabellen und den Sende-Cache - vorher an
        fuenf Stellen einzeln und unterschiedlich vollstaendig gepflegt, der
        Sende-Cache (_last_sent) wurde beim normalen Trennen nie geleert."""
        dev = self.conn_dev.get(ws)
        _DEV_UNLOCK.pop((self.conn_info.get(ws) or {}).get("tok", ""), None)
        if dev:                                   # Zeitpunkt der Trennung -> Config zeigt kurz "verbindet …"
            self._dev_gone[dev] = time.time()
        for d in (self.conn_route, self.conn_prof, self.conn_dev, self.conn_info,
                  self._last_sent, self._ws_locks):
            d.pop(ws, None)

    def _spawn(self, coro) -> None:
        """Hintergrund-Task starten und sauber referenziert halten."""
        task = asyncio.ensure_future(coro)
        self.bg_tasks.add(task)
        task.add_done_callback(self._task_done)

    def _task_done(self, task) -> None:
        """Hintergrund-Task fertig: Fehler sofort melden (sonst erst beim Aufraeumen
        des Speichers als "Task exception was never retrieved")."""
        self.bg_tasks.discard(task)
        if not task.cancelled() and task.exception() is not None:
            err = task.exception()
            key = ("task", repr(err)[:80])
            if time.monotonic() - _EXC_SEEN.get(key, -1e9) >= 300:   # gleiche Meldung hoechstens alle 5 min
                _EXC_SEEN[key] = time.monotonic()
                log.error("Hintergrund-Task fehlgeschlagen: %s", err, exc_info=err)

    def housekeeping(self) -> None:
        """Datenmuell vermeiden: Reste geloeschter Bausteine und lange nicht
        gesehener Geraete entfernen. Nur mit geladener Struktur (sonst waere
        bei Miniserver-Ausfall alles "geloescht")."""
        if len(self.controls) < 5:
            return
        try:
            gone = [u for u in self.scene_light if u not in self.controls]
            for u in gone:
                del self.scene_light[u]
            if gone:
                _atomic_write(SCENE_LIGHT_FILE, json.dumps(self.scene_light, ensure_ascii=False))
            ics = {u for u, c in self.controls.items() if c.get("type") == "Intercom"}
            n = 0
            if SOUNDS_DIR.is_dir():
                for f in SOUNDS_DIR.iterdir():
                    if f.is_file() and _UUID_RE.match(f.stem) and f.stem not in ics:
                        f.unlink(missing_ok=True)
                        n += 1
            if BG_DIR.is_dir():                     # Hintergrundbilder geloeschter Panels
                for f in BG_DIR.iterdir():
                    if f.is_file() and f.suffix[1:] in _BG_TYPES and f.stem not in self.panels:
                        f.unlink(missing_ok=True)
            # Geraete: nach 90 Tagen ohne Verbindung Steckbrief vergessen; ein
            # automatisch angelegtes Geraet ohne eigene Einstellungen (Betriebsmodus,
            # Display-Treiber) gleich mit - eingerichtete Geraete bleiben.
            old = time.time() - 90 * 86400
            stale = [u for u, e in self.devinfo.items() if not isinstance(e, dict) or e.get("last", 0) < old]
            names = {(self.devinfo[u] or {}).get("name") for u in stale if isinstance(self.devinfo.get(u), dict)}
            for u in stale:
                del self.devinfo[u]
            still = {e.get("name") for e in self.devinfo.values() if isinstance(e, dict)}
            drop = [nm for nm in names if nm and nm not in still and isinstance(self.devices.get(nm), dict)
                    and not self.devices[nm].get("modes") and not self.devices[nm].get("display")]
            if drop:
                dienste.geraete._write_devices(self, {k: v for k, v in self.devices.items() if k not in drop})
            if stale:
                dienste.geraete._save_devinfo(self)
            if gone or n or stale or drop:
                log.info("Aufgeraeumt: %d Szenen-Licht, %d Klingeltoene, %d Steckbriefe, %d Geraete",
                         len(gone), n, len(stale), len(drop))
        except Exception:
            log.exception("Aufraeumen fehlgeschlagen")

    async def start(self) -> None:
        try:
            await miniserver._proto_check(self)
            self.client = miniserver._make_client(self.host, self.user, self.password,
                                       self.port, self.verify_tls, self.https)
            await self.client.__aenter__()
            self.alg = (await self.client.getkey2()).hashAlg
            st = None
            if self.jwt and self._jwt_user == self.user:
                # Neustart der Verbindung (harter Reset): vorhandenes Token weiterverwenden,
                # statt bei jedem Versuch ein neues anzulegen (Token-Leichen am Miniserver).
                self.client._jwt = self.jwt
                try:
                    st = await self.client.load_structure()
                except Exception as err:
                    if "401" not in str(err):
                        raise
                    log.info("Vorhandenes Miniserver-Token abgelehnt -> neues Token")
                    self.client._jwt = None
            if st is None:
                await miniserver._replace_token(self, self.client, kill_old=False)
                st = await self.client.load_structure()
            # Reconnect nach Miniserver-Reboot (z.B. Loxone-Config hochgeladen):
            # hat sich die Struktur geaendert, Panels neu laden lassen. Beim
            # allerersten Start ist _struct_sig None -> kein Reload.
            if miniserver._adopt_structure(self, st):
                self._pending_reload = True
            self.icon_session = aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=miniserver._ssl_ctx(self)))
            await miniserver._connect_ws(self)
            log.info("Mit Miniserver verbunden (%s).", self.host)
        except Exception:
            if self.ws is not None:
                self._last_close = (self.ws.close_code, self.ws.close_reason, self.ws.out_of_service)
            await miniserver._close_conn(self)   # sauber zuruecksetzen, damit Retry neu aufbaut
            raise

    def _on_token_refreshed(self, old: str, new: str, valid_until: int | None) -> None:
        """Der WS hat sein Token per refreshjwt erneuert: ab jetzt das neue fuer HTTP und
        den naechsten WS-Aufbau. Das alte (und ein inzwischen per HTTP-401 geholtes, das
        der WS nie benutzt hat) erst nach dem naechsten WS-Aufbau freigeben - killtoken
        auf das Token des laufenden WS koennte ihn trennen."""
        for j in {old, self.jwt}:
            if j and j != new and all(j != x[0] for x in self._stale_jwt):
                self._stale_jwt.append((j, self._jwt_user, self.alg))
        del self._stale_jwt[:-3]
        self.jwt = new
        self._auth_gen += 1                  # parallele 401-Wiederholungen nehmen das neue Token
        if self.client is not None:
            self.client._jwt = new           # Struktur-Abruf (loxone_api) ebenso

    # ---- Zustands-Helfer ----
    def _state(self, control: dict, name: str):
        su = (control.get("states") or {}).get(name)
        return self.states.get(su) if su else None

    def _text(self, control: dict, name: str) -> str:
        """Text-State, URL-dekodiert (Loxone liefert songName/artist prozentkodiert)."""
        v = self._state(control, name)
        return unquote(str(v)) if v not in (None, "") else ""

    def _sperre_text(self, uuid) -> str | None:
        """Sperre des Bausteins, an den ein Befehl an `uuid` geht (Baustein,
        uuidAction oder Unterbaustein, Zuordnung in sperre_state): Klartext wie
        "Gesperrt durch die Logik: Wartung", None = nicht gesperrt."""
        su = self.sperre_state.get(uuid) if isinstance(uuid, str) else None
        roh = self.states.get(su) if su else None
        sp = _sperre_lesen(unquote(roh).strip()) if isinstance(roh, str) else None
        if not sp:
            return None
        art, grund = sp
        wer = SPERRE_DURCH.get(art)
        if (grund or "").lower().startswith("gesperrt"):   # Text aus Loxone sagt es schon
            return grund.rstrip(".")
        return SPERRE_KURZ + (f" {wer}" if wer else "") + (f": {grund}" if grund else "")

    def _json_state(self, control: dict, name: str):
        """JSON-State (Loxone liefert Listen/Objekte als ggf. prozentkodierten
        Text). None, wenn leer oder nicht parsebar (dann einmal geloggt)."""
        raw = self._state(control, name)
        if raw in (None, ""):
            return None
        if not isinstance(raw, str):
            return raw
        txt = unquote(raw).strip()
        try:
            return json.loads(txt)
        except ValueError:
            _log_once_warn(("json", control.get("uuidAction"), name),
                           "%s.%s nicht als JSON parsebar: %r", control.get("type"), name, txt[:160])
            return None

    @staticmethod
    def _named_items(data) -> list[tuple[str, dict]]:
        """Liste/Objekt aus einem JSON-State in (Label, Eintrag)-Paare wandeln.
        Label aus name/title/label, sonst laufende Nummer."""
        if isinstance(data, dict):
            seq = list(data.items())
        elif isinstance(data, (list, tuple)):
            seq = list(enumerate(data))
        else:
            return []
        out = []
        for i, (key, e) in enumerate(seq):
            if isinstance(e, dict):
                label = _clean(e.get("name") or e.get("title") or e.get("label")) or str(key if isinstance(key, str) else i + 1)
                out.append((label, e))
            else:
                out.append((str(key if isinstance(key, str) else i + 1), {"value": e}))
        return out

    def _lc_scenes(self, c: dict) -> dict:
        """LightController-V1 sceneList (Loxone-Format id=\"name\") -> {id:name}."""
        raw = str(self._state(c, "sceneList") or "")
        return {int(m.group(1)): m.group(2) for m in re.finditer(r'(\d+)="([^"]*)"', raw)}

    # ---- Raumregelung nach Loxone-App-Vorlage (0.20.34) ----
    # Detailseite: Ist-Wert gross OHNE -/+ (Messwert), Chip Betriebsart, Sollwert-Karte
    # (gueltiger Sollwert "MIN"/"MAX" mit -/+ links/rechts, Tageszeitleiste, Zustand
    # "Eco bis 17:30", Fusszeile "Danach Komfort 24,0° · Feuchte 52 %"), unten
    # Komfort | Eco | Zeitplan. Ist-Wert gluehen nur bei echter Arbeit (_irc2: glow).
    # overrideEntries.reason laut Strukturdoku v16 -> Klartext hinter dem Zustand
    IRC_REASON = {1: "Präsenz", 2: "Fenster offen", 3: "von Hand", 4: "von Hand", 5: "von Hand"}
    IRC_MANUAL_REASONS = {0, 3, 4, 5}      # Override aus App/Panel (0 = ohne Angabe)
    _WD = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")

    @classmethod
    def _hm_rel(cls, dt) -> str:
        """HH:MM, an einem anderen Tag mit Wochentag ("Mo. 06:00")."""
        if dt is None:
            return ""
        if dt.date() == _ms_now_dt().date():
            return dt.strftime("%H:%M")
        return f"{cls._WD[dt.weekday()]}. {dt:%H:%M}"

    def _irc_schedule(self, c: dict, modes: dict, kindf=None) -> dict | None:
        """Tagesplan der Raumregelung aus dem Daytimer-Unterbaustein (State
        entriesAndDefaultValue) -> {"segs": [{"a","b","k","name"}], ...} mit
        Minuten ab Mitternacht; k = comfort | eco | other (Name des Modus aus
        details.timerModes). Format: Vorgabewert, Anzahl, dann je Eintrag
        [Modus,] von, bis, [Aktivierung,] Wert (Zeiten Minuten oder HH:MM).
        None, wenn der Baustein keinen Plan liefert oder das Format nicht passt
        (dann zeigt das Panel keine Zeitleiste - nichts erfunden)."""
        txt, src = None, c
        for sc in (c.get("subControls") or {}).values():
            if "entriesAndDefaultValue" in (sc.get("states") or {}):
                src = sc
                break
        txt = self._state(src, "entriesAndDefaultValue")
        if not txt or not isinstance(txt, str):
            return None
        toks = [t for t in re.split(r"[;,|\s]+", unquote(txt).strip()) if t != ""]

        def num(t):
            m = re.fullmatch(r"(\d{1,2}):(\d{2})", t)
            if m:
                return int(m.group(1)) * 60 + int(m.group(2))
            try:
                return float(t)
            except ValueError:
                return None
        vals = [num(t) for t in toks]
        if len(vals) < 2 or None in vals:
            _log_once_warn(("irc-sched", c.get("uuidAction")), "IRC-Plan nicht lesbar: %r", txt[:160])
            return None
        dflt, n, rest = vals[0], int(vals[1]), vals[2:]
        if n <= 0 or n > 64:
            return None
        sz = len(rest) // n if len(rest) % n == 0 else 0
        if sz not in (3, 4, 5):
            _log_once_warn(("irc-sched", c.get("uuidAction")), "IRC-Plan Format unbekannt: %r", txt[:160])
            return None

        def kind(v):
            if kindf:
                return kindf(v, dflt)
            nm = modes.get(int(v)) or ""
            low = nm.lower()
            # Kurzname wie auf den Modus-Knoepfen ("Komfort-Temperatur" -> "Komfort")
            return ("comfort" if "komfort" in low else ("eco" if "eco" in low else "other")), _kurz_modus(nm)
        # Daytimer-Event (Kennung 4, je Eintrag Modus,von,bis,Aktivierung,Wert): Eintraege
        # aller Betriebsmodi (Wochentage, Feiertag ...) - nur der laufende Modus (State
        # "mode" des Daytimers) ist der heutige Plan.
        cur = self._state(src, "mode") if sz == 5 else None
        cur = int(cur) if isinstance(cur, (int, float)) and not isinstance(cur, bool) else None
        segs = []
        for i in range(n):
            e = rest[i * sz:(i + 1) * sz]
            if cur is not None and int(e[0]) != cur:
                continue
            v = e[-1]
            a, b = (e[0], e[1]) if sz == 3 else (e[1], e[2])
            if not (0 <= a <= 1440 and 0 <= b <= 1440):
                return None
            k, nm = kind(v)
            if b == 0:
                b = 1440
            if b < a:                     # ueber Mitternacht: in [a, 24:00] und [0, b] teilen
                segs.append({"a": int(a), "b": 1440, "k": k, "name": nm})
                a = 0
            segs.append({"a": int(a), "b": int(b), "k": k, "name": nm})
        segs.sort(key=lambda x: x["a"])
        k, nm = kind(dflt)
        out = {"segs": segs, "dk": k, "dname": nm}
        # Aktiver Betriebsmodus des Zeitplans (wie die App unter der Zeitleiste, z. B.
        # "Heizbetrieb E-Heizung Bad OG"): State mode des Daytimer-Unterbausteins
        mname = self._daytimer_mode(src) if src is not c else ""
        if mname:
            out["mode"] = mname
        return out

    def _fmt_num(self, value, fmt: str) -> str:
        """Loxone-Formatstring anwenden, Einheiten skalieren (kWh→MWh), Komma-Dezimal."""
        try:
            value = float(value)
        except (TypeError, ValueError):
            return ""
        if _is_sentinel(value):   # Int-Ueberlauf/Sentinel aus Loxone (2147483,647) = kein Messwert
            return ""
        m = _NUMFMT.match(fmt or "%.1f")
        numfmt, unit = (m.group(1), m.group(2)) if m else ("%.1f", "")
        unit = unit.strip().replace("%%", "%")   # "%.2f kW"/"%.2fkW" -> "3,25 kW"; Loxone-Escape "%%" -> "%"
        if unit[:1] in _PREFIX:
            i = _PREFIX.index(unit[0]); rest = unit[1:]
            while abs(value) >= 1000 and i < len(_PREFIX) - 1:
                value /= 1000.0
                i += 1
            unit = _PREFIX[i] + rest
        try:
            s = numfmt % value
        except (TypeError, ValueError):
            s = str(value)
        s = s.replace(".", ",")
        return (s + " " + unit) if unit else s

    def _with_uuid(self, uuid: str) -> dict:
        c = dict(self.controls[uuid])
        c["uuid"] = uuid
        return c

    def _jal_status(self, c: dict) -> str:
        s = c.get("states") or {}
        ai = s.get("autoInfoText")
        if ai and self.states.get(ai):
            return str(self.states.get(ai))
        aa = s.get("autoActive")
        if aa:
            return "Automatik aktiv" if self.states.get(aa) else "Sonnenstandsautomatik inaktiv"
        return "Manuell"

    @staticmethod
    def _icon_url(image: str | None) -> str | None:
        if image and (image.endswith(".svg") or image.endswith(".png")):
            return f"/icon?p={quote(image)}"
        return None

    def _control_icon_url(self, c: dict) -> str | None:
        """Echtes Loxone-Icon eines Controls. Reihenfolge wie in der Loxone-App:
        control-eigenes Bild -> `defaultIcon` (hier legt Loxone das pro Control
        gewaehlte/GEAENDERTE Icon ab, auch eigene Uploads) -> Kategorie-Icon."""
        di = (c.get("details") or {}).get("image")
        if isinstance(di, str):
            img = di
        elif isinstance(di, dict):
            img = di.get("on") or di.get("off")
        else:
            img = None
        if not img:
            img = c.get("defaultIcon")      # pro-Control gewaehltes Icon (inkl. Aenderung/Upload)
        if not img:
            img = (self.cats.get(c.get("cat")) or {}).get("image")   # Kategorie als Fallback
        return self._icon_url(img)

    def _node_icon_url(self, nd: dict) -> str | None:
        """Echtes Loxone-Icon eines EFM-Knotens (Verbraucher/Quelle). Die Icons
        gibt der Miniserver pro Knoten vor; das Feld heisst je nach Firmware
        unterschiedlich, deshalb erst die von Controls bekannten Felder, dann
        notfalls irgendein Bildpfad (.svg/.png) im Knoten. `image` kann ein Pfad
        oder ein {on/off}-Objekt sein (wie bei Controls)."""
        if not isinstance(nd, dict):
            return None
        cands = [nd.get("image"), nd.get("defaultIcon"), nd.get("icon"),
                 nd.get("iconSrc")] + list(nd.values())
        for v in cands:
            if isinstance(v, dict):
                v = v.get("on") or v.get("off")
            u = self._icon_url(v) if isinstance(v, str) else None
            if u:
                return u
        return None

    def _cat_entry(self, cat_uuid: str | None):
        """Passender categories-Eintrag (Match: Schluessel als Teilstring des
        Kategorienamens). Rueckgabe: str (nur Icon-Farbe) | dict {on,off}
        (Zustandsfarben) | None."""
        name = (self.cats.get(cat_uuid) or {}).get("name") or ""
        if not name:
            return None
        # Je Name merken; Speichern der Farben ersetzt self.theme (load_theme) -> neuer Speicher
        cfg = self.theme.get("categories", {})
        if self._cat_memo[0] is not cfg:
            self._cat_memo = (cfg, {})
        memo = self._cat_memo[1]
        if name not in memo:
            nm = _clean(name).lower()
            memo[name] = next((v for k, v in cfg.items() if not k.startswith("_") and k.lower() in nm), None) if nm else None
        return memo[name]

    def _cat_color(self, cat_uuid: str | None) -> str | None:
        val = self._cat_entry(cat_uuid)
        if isinstance(val, dict):
            return val.get("on") or val.get("off")   # Icon-Farbe = Aktiv-Farbe
        return val if isinstance(val, str) else None

    def _cat_eigen(self, cat_uuid: str | None) -> bool:
        """Kategorie-Farbe selbst gewaehlt (weicht von der mitgelieferten Vorgabe ab)?"""
        nm = _clean((self.cats.get(cat_uuid) or {}).get("name") or "").lower()
        vor = next((v for k, v in self._cat_vorgabe.items() if not k.startswith("_") and k.lower() in nm), None)
        return self._cat_entry(cat_uuid) != vor

    def _cat_states(self, cat_uuid: str | None):
        """Zustandsfarben {on, off} einer Kategorie (Ampel) oder None."""
        val = self._cat_entry(cat_uuid)
        return val if isinstance(val, dict) else None

    # ---- Panel-Profile ----
    def _resolve_ids(self, entries, table: dict):
        """Whitelist-Einträge (UUID ODER Name) auf UUID-Menge abbilden.

        Leer/fehlend -> None (= keine Einschränkung, alles sichtbar). Namen
        matchen exakt oder als Teilstring (Loxone-Räume haben Präfixe wie
        „1.0.2 Terrasse" -> Eintrag „Terrasse" genügt).
        """
        if not entries:
            return None
        names = {k: _clean(v.get("name", "")).lower() for k, v in table.items()}
        out = set()
        for e in entries:
            e = str(e).strip()
            if not e:
                continue
            if e in table:                       # exakte UUID
                out.add(e)
                continue
            el = _clean(e).lower()
            exact = [k for k, n in names.items() if n == el]
            if exact:
                out.update(exact)
            elif el:                             # Teilstring-Treffer
                out.update(k for k, n in names.items() if el in n)
        return out

    @staticmethod
    def _theme_vars(states: dict, ui: dict) -> dict:
        # Grundfarbe zuerst: daraus faellt der ganze Satz ab - Flaechen, Schrift,
        # Zweitzeile, Icon- und Zustandsfarben. Ohne Grundfarbe bleibt v leer und
        # es aendert sich nichts gegenueber frueher.
        # Design (Tab-Leiste oben, Karte je Tab) hat Vorrang. Ohne Design und
        # ohne Grundfarbe gilt die Standard-Vorlage ("bunt").
        if isinstance(ui.get("design"), dict) or not ui.get("baseColor"):
            v = theme_colors.design_vars(ui.get("design"))
        else:
            v = dict(theme_colors.derive(ui["baseColor"]) or {})
        # Ausdruecklich eingestellte Zustandsfarben schlagen die Herleitung.
        # Aber: "nicht gesetzt" gibt es bei states gar nicht - load_theme()
        # fuellt sie immer aus DEFAULT_THEME, und theme.example.json liefert
        # dieselben Werte. Als ausdrueckliche Wahl zaehlt deshalb nur ein Wert,
        # der von der eingebauten Vorgabe abweicht. Sonst wuerden die alten
        # Festfarben jedes hergeleitete Theme ueberschreiben und die ganze
        # Nachrechnung in theme_colors.py waere fuer diese Rollen wirkungslos.
        _hergeleitet = bool(v)
        _vorgabe = DEFAULT_THEME["states"]

        def _gewaehlt(key: str):
            wert = states.get(key)
            if not wert:
                return None
            if _hergeleitet and str(wert).strip().lower() == str(_vorgabe.get(key, "")).lower():
                return None
            return wert

        for _var, _key in (("--glow", "active"), ("--good", "good"),
                           ("--crit", "crit"), ("--warn", "warn")):
            _wert = _gewaehlt(_key)
            if _wert:
                v[_var] = _wert
        if _gewaehlt("good"):
            # Der Akzent zieht mit der OK-Farbe mit, damit aktiver Tab,
            # Energiefluss-Ring und Kalender ("heute") die eingestellte Farbe
            # uebernehmen statt auf dem Default (#52b881) zu bleiben - AUCH ohne
            # Panel-Farbe (loest #16: --accent wurde vorher nie an die Panels
            # geschickt). Mit Panel-Farbe schlaegt eine ausdrueckliche OK-Farbe
            # den hergeleiteten Akzent, sonst bleibt der hergeleitete Wert.
            v["--accent"] = _gewaehlt("good")
            _rgb = _hex_rgb(_gewaehlt("good"))
            if _rgb:
                v["--accent-rgb"] = _rgb
        v.update({
             "--ico-size": f"{ui.get('iconSize', 38)}px",
             "--name-size": f"{ui.get('nameSize', 18)}px",
             "--sub-size": f"{ui.get('subSize', 15)}px",
             # Vorhersage-Kacheln im Screensaver (Symbol/Datum/Temperatur
             # skalieren proportional mit) - unitless fuer calc() im CSS.
             "--sv-fc-size": str(_fc_size(ui.get("saverFcSize", 12.5))),
             "--tile-shadow": str(ui.get("tileShadow") or "0 3px 10px rgba(0,0,0,.14)")[:200],
             "--name-weight": "700" if ui.get("bold") else "450"})
        # Zustands-Farben zusaetzlich als R,G,B-Tripel (Fuellung/Rahmen der
        # good/crit-Kacheln mit fester Deckkraft).
        for skey, rvar in (("active", "--on-rgb"), ("good", "--good-rgb"),
                           ("crit", "--crit-rgb"), ("warn", "--warn-rgb")):
            rgb = _hex_rgb(_gewaehlt(skey))
            if rgb:
                v[rvar] = rgb
        if ui.get("font"):
            v["--font"] = ui["font"]
        if ui.get("fontNum"):
            v["--font-num"] = ui["fontNum"]     # Zahlen & Titel (Standard Sora)
        if ui.get("textColor"):
            v["--name-color"] = ui["textColor"]
        if ui.get("cols") == 3:
            v["--cols"] = "3"          # 3 Spalten (3x2 / 3x3); Default 2
        if ui.get("rows") == 3:
            v["--rows"] = "3"          # 3 Zeilen (2x3 / 3x3); Default 2
        nudge = ui.get("nudgeX")
        if nudge not in (None, ""):
            # Horizontaler Feinversatz der ganzen Panel-Seite (px, negativ = nach links)
            # gegen Display-Overscan. Wird vom Frontend als --nudge-x angewandt.
            try:
                v["--nudge-x"] = f"{float(nudge):g}px"
            except (TypeError, ValueError):
                pass
        return {k: val for k, val in v.items() if val}

    def resolve_profile(self, pid: str | None, raw: dict | None = None) -> dict:
        """Aufgeloestes Panel-Profil: Theme-Vars, Tabs, Raum-/Kategorie-Filter.
        raw: ungespeichertes Profil aus dem Konfigurator (Vorschau im Tab-Editor)."""
        prof = raw if isinstance(raw, dict) else (self.panels.get(pid or "") or self.panels.get("default") or {})
        ui = {**self.theme.get("ui", {}), **(prof.get("ui") or {})}
        states = {**self.theme.get("states", {}), **(prof.get("states") or {})}
        tabs = [t for t in (prof.get("tabs") or ui.get("tabs") or []) if _is_tab(t)] or \
            ["favoriten", "zentral", "raeume", "kategorien"]
        return {
            "id": pid or "default",
            "title": (prof.get("title") if prof.get("title") != "LoxPanel" else "") or "tilebert",   # Altbestand "LoxPanel" = leer
            "tabs": list(tabs),
            "rooms": self._resolve_ids(prof.get("rooms"), self.rooms),
            "cats": self._resolve_ids(prof.get("cats"), self.cats),
            "vars": self._theme_vars(states, ui),
            "tiles": prof.get("tiles") or {},
            "layouts": prof.get("layouts") or {},   # Kachel-Raster je Tab (s. _tab_layout)
            "alarmPop": prof.get("alarmPop") or {},  # Alarm-Vollbild je Baustein an/aus
            "alarmTone": bool(prof.get("alarmTone")),  # Ton am Panel beim Alarm-Vollbild
            "tabIcons": prof.get("tabIcons") or {},  # eigenes Symbol je Tab (s. _tab_meta)
            "roomCats": [c for c in (prof.get("roomCats") or []) if isinstance(c, str)],
            "hide": {u for u in (prof.get("hide") or []) if isinstance(u, str)},
            # Eigene Favoriten durchreichen (siehe _panel_export): Liste = eigene
            # Auswahl (auch leer moeglich), None = nicht konfiguriert -> Fallback
            # auf Loxone-isFavorite in _view_tab.
            "favorites": ([u for u in prof.get("favorites") if isinstance(u, str) and u in self.controls]
                          if isinstance(prof.get("favorites"), list) else None),
            # Kachel-Anordnung je Scope (tab:zentral/tab:raeume/tab:kategorien/
            # room:<uuid>/cat:<uuid>) -> gewuenschte Reihenfolge. Angewendet in
            # _view_tab/_view_group per _apply_order().
            "tileOrder": {str(k): [u for u in v if isinstance(u, str)]
                          for k, v in (prof.get("tileOrder") or {}).items()
                          if isinstance(k, str) and isinstance(v, list)},
            # Sprache fuer Datum/Uhr: immer die der Konfiguration (Backend, rechts oben) -
            # keine eigene Einstellung mehr je Panel bzw. unter "Bedienung"
            "lang": (_clean_lang(self.theme.get("ui", {}).get("lang")) or "de"),
            "fill": bool(ui.get("fill")),       # Panel-Seite fuellt grosse Screens (quadratische Kacheln)
            # Split-Screen an/aus (aus = 4"-Panel: nur die Panel-Seite, keine Pane 2, keine
            # Verdopplung). Default an; nur bei explizitem False aus.
            "split": ui.get("split") is not False,
            # Handy-Profil: Flaechen untereinander, Tabs unten, volle Hoehe
            "phone": ui.get("phone") is True,
            "devBtn": ui.get("devBtn") is True,   # Zahnrad im Panelkopf (Einstellungen am Geraet)
            "bigValues": False,   # Werte gross: je Geraet (FX_KEYS), ws_handler setzt den wirksamen Wert
            # Effekte (Animation, Kontrast, Lichtszenen, Animierte Symbole) stehen je Geraet
            # (devices[name].prefs, FX_KEYS) und kommen ueber prefs_msg ans Panel.
            # Eigene Screensaver-Belegung (None = bisheriger Screensaver).
            "grid": _grid(ui.get("grid")),      # Standardraster des Panels (2x2 / 3x3)
            "saver": _sanitize_saver(prof.get("saver"), _grid(ui.get("grid"))),
            # Dashboard-Farbverlauf: Hintergrund / Uhrzeit-Schrift ("" = feste Design-Farben)
            "ambBg": ui.get("ambBg") if ui.get("ambBg") in AMBIENT_BG_MODES else "",
            "ambClock": ui.get("ambClock") if ui.get("ambClock") in AMBIENT_MODES else "",
        }

    # ---- Status-Ampel (Widget "status") ----
    # Die Logik kommt aus dem Miniserver: Fensterueberwachung, Alarm, Rauchmelder,
    # Briefkasten, Statusbausteine (deren Farbe aus Loxone Config) usw. Das Panel
    # zeigt nur an. Stufen: alarm (rot) > hint (gelb) > ok; "info" (blau) zaehlt
    # nicht zur Ampel (z.B. Alarmanlage scharf).
    _ST_RANK = {"alarm": 3, "hint": 2, "info": 1, "ok": 0}

    @staticmethod
    def _color_level(col) -> str | None:
        """Farbe eines Statusbausteins -> Stufe (rot -> alarm, gelb/orange -> hint,
        gruen -> ok, sonst info). None ohne verwertbare Farbe."""
        m = re.match(r"#?([0-9a-fA-F]{6})", str(col or "").strip())
        if not m:
            return None
        r, g, b = (int(m.group(1)[i:i + 2], 16) / 255 for i in (0, 2, 4))
        mx, mn = max(r, g, b), min(r, g, b)
        if mx - mn < 0.15:
            return "info"                         # grau/weiss: neutral
        if mx == r:
            h = (60 * ((g - b) / (mx - mn))) % 360
        elif mx == g:
            h = 60 * ((b - r) / (mx - mn)) + 120
        else:
            h = 60 * ((r - g) / (mx - mn)) + 240
        if h < 20 or h >= 330:
            return "alarm"
        if h < 65:
            return "hint"
        if h < 170:
            return "ok"
        return "info"

    def sec_alarm_wanted(self, prof: dict | None, uuid: str, dev: str = "") -> bool:
        """Soll dieses Geraet (mit diesem Panel) den Alarm-Vollbild bekommen? Siehe _wants."""
        return self._wants("alarm", dev, prof, uuid)

    # ---- Toene: Quelle (Baustein) -> Ziel (Geraet), zentral an einer Stelle ----
    # kind: ring (Tuerklingel), wake (Wecker), alarm (Alarmanlage/Rauchmelder), notify (Hinweis).
    # Reihenfolge: Geraete-Override prefs.sources[kind] (Liste von Baustein-UUIDs; None = zentrale Regel)
    # -> zentrale Regel je Art. Ohne Geraetekennung (Browser ohne ?device=): Alarm und Klingel immer,
    # Wecker wie bisher an alle.
    def alarm_off(self) -> set:
        return set(((self.theme or {}).get("ui") or {}).get("alarmOff") or [])

    def _ring_wants(self, dev: str, uuid: str) -> bool:
        if not dev:
            return True
        rt = (self.intercom_cfg.get(uuid) or {}).get("ringTargets") if isinstance(self.intercom_cfg.get(uuid), dict) else None
        if isinstance(rt, list):
            return dev in rt
        return dienste.geraete.is_wall_device(self, dev)

    def _wants(self, kind: str, dev: str, prof: dict | None, uuid: str, memo: dict | None = None) -> bool:
        ov = dienste.geraete._dev_source_override(self, dev, kind) if kind in ("ring", "wake", "alarm") else None
        if ov is not None:
            return uuid in ov
        if kind == "ring":
            return self._ring_wants(dev, uuid)
        if kind == "wake":
            return True if not dev else seiten.tabs._panel_has_tile(self, prof, uuid, memo)
        if kind == "alarm":
            if uuid in self.alarm_off():
                return False
            return ((prof or {}).get("alarmPop") or {}).get(uuid) is not False
        return True

    def event_targets(self, kind: str, uuid: str = "") -> list:
        """Verbundene Panels (ws), die dieses Ereignis bekommen."""
        memo: dict = {}
        return [ws for ws, prof in list(self.conn_prof.items())
                if self._wants(kind, self.conn_dev.get(ws, ""), prof, uuid, memo)]

    def _smoke_cause(self, c: dict) -> str:
        """Ausloeser eines Brand-/Wassermelders. alarmCause ist laut Structure File 16.0
        eine Bitmaske (1 Rauch, 2 Wasser, 4 Temperatur, 8 Lichtbogen); Text bleibt Text."""
        v = self._state(c, "alarmCause")
        if isinstance(v, str) and v.strip().isdigit():
            v = int(v.strip())
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            n = int(v)
            return " · ".join(txt for bit, txt in ((1, "Rauch"), (2, "Wasser"), (4, "Temperatur"), (8, "Lichtbogen")) if n & bit)
        return self._text(c, "alarmCause")

    def sec_alarm_msg(self, uuid: str, on: bool) -> dict:
        c = self.controls.get(uuid) or {}
        t = c.get("type") or ""
        ua = c.get("uuidAction") or uuid
        if t == "SmokeAlarm":
            kind, sub = "smoke", self._smoke_cause(c) or "Melder ausgelöst"
            acts = [{"label": "Stumm", "cmd": "mute"}, {"label": "Quittieren", "cmd": "confirm"}]
        else:
            kind, sub = "alarm", "Alarmanlage ausgelöst"
            acts = [{"label": "Quittieren", "cmd": "quit"}, {"label": "Unscharf", "cmd": "off"}]
        room = (self.rooms.get(c.get("room")) or {}).get("name") or ""
        return {"t": "secalarm", "id": uuid, "on": on, "kind": kind,
                "name": _clean(c.get("name")) or t, "room": _clean(room), "sub": sub,
                "uuid": ua, "secured": bool(c.get("isSecured")), "acts": acts,
                # gleicher Wert = derselbe Alarm (Panel behaelt "Ausblenden" beim Wiederverbinden)
                "seit": f"{self._sec_seit.get(uuid, 0):.0f}|{self._state(c, 'startTime') or ''}"}

    def ereignis_abgleich(self) -> dict:
        """Fuer ein (wieder) verbundenes Panel: welche Alarme und Wecker beendet sind. Nur
        nennen, was der Miniserver sicher meldet (verbunden, Zustand vorhanden und 0) - ein
        echter Alarm darf nie verschwinden, nur weil ein Wert (noch) fehlt."""
        def aus(m):
            return [u for su, u in m.items() if su in self.states and not self.states[su]] if self.ms_up else []
        return {"t": "evsync", "secOff": aus(self.sec_map), "wakeOff": aus(self.alarm_map)}

    def sec_alarms_active(self) -> list:
        return [u for su, u in self.sec_map.items() if self.states.get(su)]

    # ---- Config-Seite (Panel-Editor) ----
    def _panel_export(self, raw: dict) -> dict:
        """Rohes Profil aus der Datei -> UI-Form (rooms/cats als UUID-Listen,
        in Anzeige-Reihenfolge; leere Liste = alle)."""
        r = self._resolve_ids(raw.get("rooms"), self.rooms)
        c = self._resolve_ids(raw.get("cats"), self.cats)
        tabs = [t for t in (raw.get("tabs") or VALID_TABS) if _is_tab(t)]
        ui = {k: v for k, v in (raw.get("ui") or {}).items()
              if k in ("iconSize", "nameSize", "subSize", "font", "fontNum", "nudgeX",
                       "dpmsOff", "reloadHours", "nightDim", "nightWake",
                       "prox", "autoBright", "brightMin", "brightMax", "nightCam",
                       "cols", "rows", "fill", "baseColor", "design",
                       "textColor", "bold", "lang", "player", "split", "phone", "bigValues",
                       "saverFcSize", "devBtn",
                       "motion", "contrast", "sceneLight", "iconAnim", "grid", "ambBg", "ambClock")}
        return {
            "title": raw.get("title") or "",
            "tabs": tabs or list(VALID_TABS),
            "rooms": [u for u in self.rooms_with if r and u in r],
            "cats": [u for u in self.cats_with if c and u in c],
            "ui": ui,
            "states": {k: v for k, v in (raw.get("states") or {}).items()
                       if k in ("active", "good", "warn", "crit")},
            "tiles": raw.get("tiles") if isinstance(raw.get("tiles"), dict) else {},
            "hide": [u for u in (raw.get("hide") or [])
                     if isinstance(u, str) and u in self.controls],
            # Eigene Favoriten (Tab "Favoriten"): frei gewaehlte Bausteine,
            # unabhaengig von Raum/Kategorie. None = nicht konfiguriert (Fallback
            # auf die Loxone-eigenen isFavorite-Bausteine), [] = bewusst leer.
            "favorites": ([u for u in raw.get("favorites") if isinstance(u, str) and u in self.controls]
                          if isinstance(raw.get("favorites"), list) else None),
            "alarmPop": {k: v for k, v in (raw.get("alarmPop") or {}).items()
                         if isinstance(v, bool) and k in self.controls},
            "alarmTone": bool(raw.get("alarmTone")),
            "tileOrder": {str(k): [u for u in v if isinstance(u, str) and u in self.controls]
                          for k, v in (raw.get("tileOrder") or {}).items()
                          if isinstance(k, str) and isinstance(v, list)},
            "saver": _sanitize_saver(raw.get("saver"), _grid((raw.get("ui") or {}).get("grid"))),
            "tabIcons": {k: ic for k, ic in ((k, _clean_icon(v)) for k, v in (raw.get("tabIcons") or {}).items()
                                             if _is_tab(k)) if ic},
            "layouts": {k: lay for k, lay in ((k, _sanitize_layout(v, _grid((raw.get("ui") or {}).get("grid")))) for k, v in
                                              (raw.get("layouts") or {}).items()
                                              if _is_tab(k) and _is_layout_tab(k)) if lay},
        }

    def _loxone_icons(self) -> list:
        """Alle im Struktur-Baum referenzierten Loxone-Icon-Pfade (für den Picker)."""
        paths = set()
        def add(c):
            di = (c.get("details") or {}).get("image")
            for v in ([di] if isinstance(di, str) else
                      [di.get("on"), di.get("off")] if isinstance(di, dict) else []) + [c.get("defaultIcon")]:
                if isinstance(v, str):
                    paths.add(v)
        for c in self.controls.values():
            add(c)
            for sc in (c.get("subControls") or {}).values():
                if isinstance(sc, dict):
                    add(sc)
        for table in (self.cats, self.rooms):
            for v in table.values():
                im = v.get("image")
                if isinstance(im, str):
                    paths.add(im)
        return sorted(p for p in paths if p.endswith(".svg") or p.endswith(".png"))

    def _persist_panels_file(self, panels: dict, devices: dict) -> None:
        """Schreibt config/panels.json (Profile + Geraete-Automatik) in einem Rutsch."""
        doc = {"_comment": "Von der tilebert-Konfigurationsseite (/config bzw. "
                           "/settings) verwaltet. Jedes Panel oeffnet die Visu mit "
                           "?panel=<id>. rooms/cats leer = alle sichtbar. "
                           "`devices` bildet Betriebsmodus -> Profil je Panel ab.",
               "panels": panels}
        if devices:
            doc["devices"] = devices
        # Eine Generation Sicherung: die aktuelle (funktionierende) panels.json
        # vor dem Ueberschreiben nach panels.json.bak kopieren (best effort; ein
        # fehlgeschlagenes Backup darf das Speichern nicht blockieren).
        try:
            if PANELS_FILE.is_file():
                _atomic_write(PANELS_FILE.with_name(PANELS_FILE.name + ".bak"),
                              PANELS_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError) as err:   # ValueError = UnicodeDecodeError bei kaputtem UTF-8
            log.warning("panels.json.bak nicht geschrieben: %s", err)
        _atomic_write(PANELS_FILE,
                      json.dumps(doc, indent=2, ensure_ascii=False) + "\n")

    def _write_panels(self, panels: dict) -> None:
        self._persist_panels_file(panels, self.devices)
        self.panels = load_panels()

    def _write_theme(self, ui: dict, categories=None) -> None:
        """Globale Darstellung in theme.json schreiben (Darstellungs-Keys ersetzen,
        uebrige Theme-Inhalte wie states/tabs bleiben erhalten). categories wird,
        wenn uebergeben, komplett ersetzt (der _comment-Schluessel bleibt)."""
        base = _CFGDIR
        f = base / "theme.json"
        src = f if f.is_file() else (base / "theme.example.json")   # Vorlage als Basis
        try:
            doc = json.loads(src.read_text(encoding="utf-8")) if src.is_file() else {}
        except ValueError:
            doc = {}
        cur = doc.get("ui") if isinstance(doc.get("ui"), dict) else {}
        for k in THEME_UI_KEYS:
            if k in ui:
                cur[k] = ui[k]
            else:
                cur.pop(k, None)
        doc["ui"] = cur
        if categories is not None:
            keep = {k: v for k, v in (doc.get("categories") or {}).items()
                    if str(k).startswith("_")}   # _comment behalten
            doc["categories"] = {**keep, **categories}
        _atomic_write(f, json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
        self.theme = load_theme()
        self._dirty = True   # verbundene Panels neu rendern lassen

    async def fetch_icon(self, path: str) -> tuple[bytes, str] | None:
        if path in self.icon_cache:
            hit = self.icon_cache.pop(path)       # neu einsortieren = zuletzt benutzt
            self.icon_cache[path] = hit
            return hit
        try:
            status, body, ctype = await miniserver._ms_http(self, path, 6)
        except (aiohttp.ClientError, asyncio.TimeoutError, ConnectionError):
            return None
        if status != 200:
            return None
        ctype = ctype or "application/octet-stream"
        self.icon_cache[path] = (body, ctype)
        while len(self.icon_cache) > ICON_CACHE_MAX:
            self.icon_cache.pop(next(iter(self.icon_cache)))   # am laengsten unbenutzt
        return self.icon_cache[path]

    async def fetch_cover(self, url: str) -> tuple[bytes, str] | None:
        if not self.icon_session:
            return None
        # Nur Bilder, hoechstens 5 MB: /cover ist ein offener Proxy fuer
        # beliebige URLs (Senderlogos, iTunes, Audioserver). Ohne diese Grenze
        # liesse sich darueber jede Seite im Netz abrufen bzw. fremdes HTML
        # unter der Panel-Adresse ausliefern.
        try:
            # keine Weiterleitungen folgen: sonst liesse sich die Host-Pruefung (_cover_host_ok) umgehen
            async with self.icon_session.get(url, timeout=aiohttp.ClientTimeout(total=COVER_TIMEOUT),
                                             allow_redirects=False) as r:
                ctype = r.headers.get("Content-Type", "image/jpeg")
                if r.status != 200 or not ctype.lower().startswith("image/"):
                    return None
                if (r.content_length or 0) > _COVER_MAX_BYTES:
                    return None
                body = await lies_bis(r.content, _COVER_MAX_BYTES)
                return None if len(body) > _COVER_MAX_BYTES else (body, ctype)
        except (aiohttp.ClientError, asyncio.TimeoutError):
            return None

    def _alarm_entries(self, c: dict) -> list[dict]:
        """Weckzeit-Eintraege eines Weckers aus dem State `entryList`. Loxone
        liefert ein JSON-Objekt {entryID: {name, isActive, alarmTime (Sek seit
        Mitternacht), modes:[...], daily, nightLight}} — ggf. als (prozentkodierter)
        String. Gibt [{name, hm, active, repeat}] sortiert nach Uhrzeit zurueck;
        [] wenn nichts parsebar (dann wird der Rohwert einmal geloggt)."""
        raw = self._state(c, "entryList")
        if raw in (None, ""):
            return []
        data = raw
        if isinstance(raw, str):
            txt = unquote(raw).strip()
            try:
                data = json.loads(txt)
            except Exception:
                _log_once_warn(("alarm", txt[:60]), "Wecker entryList nicht als JSON parsebar: %r", txt[:200])
                return []
        seq = data.values() if isinstance(data, dict) else data
        if not isinstance(seq, (list, tuple)) and not hasattr(seq, "__iter__"):
            return []
        out = []
        ids = list(data.keys()) if isinstance(data, dict) else list(range(len(seq)))
        for eid, e in zip(ids, seq):
            if not isinstance(e, dict):
                continue
            try:
                secs = int(float(e.get("alarmTime") or 0))
            except (TypeError, ValueError):
                secs = 0
            hm = "%02d:%02d" % ((secs // 3600) % 24, (secs % 3600) // 60)
            repeat = self._alarm_repeat(e)
            # raw = Name wie in Loxone (fuer entryList/put, sonst wuerde der Eintrag umbenannt)
            out.append({"id": str(eid), "name": _clean(e.get("name")) or "Weckzeit", "raw": str(e.get("name") or ""), "hm": hm,
                        "secs": secs, "modes": [str(m) for m in (e.get("modes") or [])],
                        "daily": bool(e.get("daily")), "nightLight": bool(e.get("nightLight")),
                        "active": bool(e.get("isActive")), "repeat": repeat})
        out.sort(key=lambda x: x["hm"])   # nur nach Zeit: sonst springt die Zeile beim Ein- und Ausschalten
        return out

    _WD_ABBR = {"montag": "Mo", "dienstag": "Di", "mittwoch": "Mi", "donnerstag": "Do",
                "freitag": "Fr", "samstag": "Sa", "sonntag": "So"}

    def _alarm_repeat(self, e: dict) -> str:
        """Wiederholungs-Text eines Weckzeit-Eintrags. `daily` -> „Täglich"; sonst
        die `modes` (Betriebsart-IDs) ueber die globalen operatingModes zu Namen
        aufloesen — Wochentage werden auf Mo/Di/… gekuerzt. Fallback, wenn keine
        Namen ermittelbar: Anzahl der Betriebsarten."""
        if e.get("daily"):
            return "Täglich"
        modes = e.get("modes")
        if not isinstance(modes, list) or not modes:
            return ""
        op = self.op_modes
        names = []
        for m in modes:
            nm = _clean(op.get(str(m)))
            if not nm:
                continue
            names.append(self._WD_ABBR.get(nm.lower(), nm))
        if not names:
            return f"{len(modes)} Betriebsart" + ("" if len(modes) == 1 else "en")
        # Alle 7 Wochentage -> „Täglich" (kompakter)
        if len(names) == 7 and all(v in names for v in self._WD_ABBR.values()):
            return "Täglich"
        # Wochentage zuerst (schmale Zeilen kuerzen hinten), ab drei in Folge als Spanne,
        # danach die Sonder-Betriebsarten: "Mo–Fr, So · Feiertag, Urlaub"
        folge = list(self._WD_ABBR.values())
        teile, lauf = [], []
        for tag in [*folge, None]:
            if tag in names:
                lauf.append(tag)
                continue
            teile += [f"{lauf[0]}–{lauf[-1]}"] if len(lauf) > 2 else lauf
            lauf = []
        return " · ".join(x for x in (", ".join(teile), ", ".join(n for n in names if n not in folge)) if x)

    def _daytimer_mode(self, c: dict) -> str:
        """Aktiver Modus/Tag eines Daytimers als Name. `mode` (Zahl) wird ueber
        `modeList` aufgeloest, Format: '0:mode=0;name=\"Feiertag\",1:mode=3;
        name=\"Montag\",...' (Anfuehrungszeichen escaped). Eigene Betriebsmodi haben
        negative Ids (z. B. -968); fehlt der Name in modeList, gilt die Struktur
        `operatingModes`."""
        raw = str(self._state(c, "modeList") or "").replace('\\"', '"')
        modes = {int(m): n for m, n in re.findall(r'mode=(-?\d+);name="([^"]*)"', raw)}
        try:
            mid = int(float(self._state(c, "mode")))
        except (TypeError, ValueError):
            return ""
        return modes.get(mid) or _clean((self.op_modes or {}).get(str(mid)) or "")

    @staticmethod
    def _color_parse(raw) -> tuple:
        """Loxone color-State parsen. RGB: 'hsv(h,s,v)' (h 0-360, s/v 0-100) ->
        ('rgb', h, s, v). Tunable White: 'temp(brightness,kelvin)' ->
        ('temp', brightness, kelvin, None). Sonst ('none', 0, 0, 0)."""
        s = str(raw or "")
        n = r"\s*(\d+(?:\.\d+)?)\s*"   # auch Dezimalwerte (hsv(25.5,...))
        m = re.match(r"hsv\(" + n + "," + n + "," + n + r"\)", s, re.I)
        if m:
            return ("rgb", round(float(m.group(1))), round(float(m.group(2))), round(float(m.group(3))))
        m = re.match(r"temp\(" + n + "," + n + r"\)", s, re.I)
        if m:
            return ("temp", round(float(m.group(1))), round(float(m.group(2))), None)
        return ("none", 0, 0, 0)

    # ---- Runde 3: Lueftung, Klima US, Bewaesserung, Sauna, Touch & Grill, Postkasten,
    # Intercom-Klingelhistorie, Energiemanager-Lasten, Texteingabe, Auf/Ab, Betriebsstunden.
    # Grundsatz: schalten und informieren, nicht konfigurieren (keine Zeitplaene, Grenzwerte,
    # Prioritaeten, Standarddauern, kein Reset).
    @staticmethod
    def _num(v, d=None):
        try:
            f = float(v)
            return f if math.isfinite(f) else d
        except (TypeError, ValueError):
            return d

    @staticmethod
    def _ts_any(v) -> datetime | None:
        """Zeitstempel als Unix- oder Loxone-Zeit (Sekunden seit 1.1.2009) -> datetime."""
        try:
            f = float(v)
        except (TypeError, ValueError):
            return None
        if f <= 0:
            return None
        try:
            return _ms_dt(f) if f > 1.0e9 else datetime(2009, 1, 1) + timedelta(seconds=f)
        except (OverflowError, OSError, ValueError):
            return None

    @staticmethod
    def _when(dt: datetime | None) -> str:
        if not dt:
            return ""
        d = (dt.date() - _ms_now_dt().date()).days
        hm = dt.strftime("%H:%M")
        return ("Heute " + hm) if d == 0 else (("Gestern " + hm) if d == -1 else dt.strftime("%d.%m. ") + hm)

    @staticmethod
    def _dur(sec) -> str:
        try:
            sec = max(0, int(float(sec)))
        except (TypeError, ValueError):
            return ""
        h, m = divmod(round(sec / 60), 60)
        return f"{h}:{m:02d} h" if h else f"{m} min"

    # Lueftung (Ventilation): Loxone kennt keinen reinen Stufen-/Modusbefehl, alles laeuft
    # ueber einen Timer setTimer/<s>/<speed>/<modeId>/<profilIdx>, setTimer/0 = Automatik.
    VENT_REASON = {0: "Grundlüftung", 1: "Erhöhte Lüftung", 2: "Temperaturunterstützung", 3: "Luftqualität",
                   4: "Gestoppt", 5: "Fenster offen", 6: "Turbo", 7: "Manuell", 8: "Abluft",
                   9: "Einschlafmodus", 10: "Frostschutz"}
    VENT_MANUAL_S = 3600   # manuelle Stufe/Modus gilt 1 h (wie der Timer der App), dann wieder Automatik

    # Klimaregler US: Modus am Baustein (setMode/<0 Aus|1 Auto|2 Heizen|3 Kuehlen>), Sollwerte
    # liegen in den angeschlossenen Raumregelungen (setComfortTemperature[Cool]/<t>).
    CCUS_MODES = ((2, "Heizen"), (3, "Kühlen"), (1, "Auto"), (0, "Aus"))

    # Bewaesserung: Einzelzone per select/<id+1> (laeuft bis Stopp), tilebert stoppt nach der
    # gewaehlten Dauer selbst (__irrig/<id>/<s>). Standarddauer = Loxone-Dauer der Zone.
    IRR_DURS = (5, 10, 15, 30)

    def _irr_zone(self, c: dict) -> int:
        cz = self._num(self._state(c, "currentZone"), -1)
        return int(cz) if cz is not None else -1

    async def _irr_run(self, ua: str, zid: int, secs: int, pin: str | None = None) -> str | None:
        """Zone starten (select/<id+1>) und das Ende merken; _irr_check stoppt danach - auch nach
        einem Neustart (Datei) und mit Wiederholung, falls der Miniserver gerade fehlt."""
        code = await self.command(ua, f"select/{zid + 1}", pin)
        if code != "200":
            return code
        for k in [k for k in self._irr_due if k.startswith(ua + "|")]:   # andere Zone ersetzt (select ist exklusiv)
            self._irr_due.pop(k, None)
            self._irr_pin.pop(k, None)
        key = f"{ua}|{zid}"
        self._irr_due[key] = {"end": time.time() + secs, "start": time.time()}
        if pin is not None:
            self._irr_pin[key] = pin
        self._irr_save()
        return code

    def _irr_save(self) -> None:
        try:
            _atomic_write(IRR_TIMER_FILE, json.dumps(self._irr_due))
        except Exception:
            log.exception("Bewaesserungs-Timer nicht gespeichert")

    async def _irr_check(self, now: float) -> None:
        """Faellige Zonen stoppen (alle 5 s, nur solange Eintraege existieren). Eintrag faellt
        weg, sobald die Zone nicht mehr laeuft (Stopp per App/Panel/Loxone) - nach 20 s
        Anlaufzeit, damit der State nach dem Start nachziehen kann."""
        # Erst mit Verbindung und Struktur entscheiden - nach einem Neustart fehlen beide kurz,
        # dann darf kein Eintrag verfallen (genau dafuer steht er in der Datei).
        if not self.ms_up or not self.controls or getattr(self, "_irr_busy", False):
            return
        self._irr_busy = True
        try:
            await self._irr_check_run(now)
        finally:
            self._irr_busy = False

    async def _irr_check_run(self, now: float) -> None:
        changed = False
        for key, e in list(self._irr_due.items()):
            ua, _, z = key.rpartition("|")
            c = next((x for x in self.controls.values() if x.get("uuidAction") == ua), None)
            try:
                zid = int(z)
            except ValueError:
                c = None
            if not c or not isinstance(e, dict):
                self._irr_due.pop(key, None); changed = True
                continue
            if self._state(c, "currentZone") is None:   # State noch nicht da -> spaeter entscheiden
                continue
            running = self._irr_zone(c) == zid
            if not running and now - float(e.get("start") or 0) > 20:
                self._irr_due.pop(key, None); self._irr_pin.pop(key, None); changed = True
                continue
            if running and now >= float(e.get("end") or 0) and self.ms_up:
                code = await self.command(ua, "stop", self._irr_pin.get(key))
                e["tries"] = int(e.get("tries") or 0) + 1
                if e["tries"] == 1:
                    log.info("Bewaesserung %s Zone %d: Dauer abgelaufen, stop -> %s", ua, zid + 1, code)
                elif e["tries"] == 4:   # z. B. gesicherter Baustein nach Neustart (PIN nur im Speicher)
                    log.warning("Bewaesserung %s Zone %d laeuft weiter: stop nach 4 Versuchen ohne Erfolg (%s)", ua, zid + 1, code)
                    await verteilung._send_all(self, self.conn_route, {"t": "notify", "text": "Bewässerung: Zone %d läuft weiter – bitte stoppen" % (zid + 1),
                                                           "level": "warn"})
                # Erfolg zeigt der State (Zone aus) - bis dahin alle 5 s erneut versuchen
        if changed:
            self._irr_save()

    # Betriebsstunden: Loxone liefert Sekunden; stateUnit = gewuenschte Anzeigeeinheit. Kein Reset.
    HC_UNIT = {0: (1, "s"), 1: (60, "min"), 2: (3600, "h"), 3: (86400, "d")}

    def _dim_subs(self, c: dict) -> list:
        """Dimmbare Leuchten (Dimmer) einer Lichtsteuerung, ohne Master-Helligkeit
        (details.masterValue) - die wuerde sonst alle Kreise ein zweites Mal verstellen."""
        master = (c.get("details") or {}).get("masterValue")
        return [sc for su, sc in (c.get("subControls") or {}).items()
                if sc.get("type") in ("Dimmer", "EIBDimmer") and sc.get("uuidAction")
                and master not in (su, sc.get("uuidAction"))]

    # Bloecke, die eine Seite zum "Spezialbaustein" machen (Bedienung/Medien)
    _SPECIAL_KINDS = {"dim", "scenes", "shade", "title", "alarmlist", "video", "favs",
                      "cover", "eflow", "slider", "chart", "web", "state", "audiomid",
                      "log", "kpis", "alarmedit", "ist", "sline",
                      "mlist", "msld", "mseg", "mline", "mhero", "spotform"}

    # Symbole der Nebenaktionen (Knopf oeffnet eine Unterseite), von links nach rechts
    _SIDE_ORDER = ["list", "link", "chart"]
    _SIDE_LABEL = {"list": "Quellen", "link": "Verknüpft", "chart": "Verlauf"}

    # Kurze Beschriftungen fuer die Aktionsreihe (Platz auf 480 px).
    _ACT_SHORT = {"Einschalten": "Ein", "Ausschalten": "Aus", "Automatik": "Auto",
                  "Ganz Auf": "Ganz auf", "Ganz Ab": "Ganz ab"}

    # Zentral-Listen, deren Mitglieder "an" sein koennen (Licht mit aktiver
    # Stimmung, Zone spielt, Tor/Fenster offen, Alarmanlage scharf): ihre Seite
    # zeigt die aktiven zuerst, eingefroren beim Aufruf (aufruf_route), damit
    # beim Live-Tick keine Zeile springt. Jalousie kennt kein "an" und bleibt
    # bei ihrer Abweichler-Sortierung. Der State je Mitglied, der den Stand
    # sagt (_zentral_stand_da).
    _ZENTRAL_STATE = {"CentralLightController": "activeMoods", "CentralAudioZone": "playState",
                      "CentralGate": "position", "CentralWindow": "position", "CentralAlarm": "armed"}

    # Sammelaktionen der Zentralbausteine: je Mitglied ein bekannter Einzelbefehl
    _CENTRAL_ACT = {"lightoff": {"LightControllerV2": "changeTo/778"},
                    "up": {"Jalousie": "FullUp"}, "down": {"Jalousie": "FullDown"},
                    "shade": {"Jalousie": "shade"}, "auto": {"Jalousie": "auto"},
                    "arm": {"Alarm": "on"},
                    "pause": {"AudioZone": "pause", "AudioZoneV2": "pause"},
                    "off": {"AudioZone": "off", "AudioZoneV2": "pause"}}
    # Zentralbausteine, deren Sammelbefehle direkt an den Zentralbaustein gehen
    # (Doku "Central Objects": CentralAudio play/pause/volup/voldown, CentralAlarm
    # on/off, CentralGate open/close/stop, CentralWindow fullopen/fullclose/stop)
    _CENTRAL_DIRECT = ("CentralAudioZone", "CentralAlarm", "CentralGate", "CentralWindow")
    # Dokumentierter Weg fuer Sammelbefehle an Zentralbausteine (Structure File 16.0,
    # "Central Objects"): selectedcontrols/<ids>/<befehl>, ids aus details.controls[].id.
    # Erlaubte <befehl> je Typ laut Doku; Kurzformen ohne selectedcontrols kennt die Doku nicht.
    _CENTRAL_CMDS = {
        "CentralAlarm": re.compile(r"(on|off|quit|delayedon)"),
        "CentralAudioZone": re.compile(r"(play|pause|volup|voldown)"),
        "CentralGate": re.compile(r"(open|close|stop)"),
        "CentralJalousie": re.compile(r"(FullUp|FullDown|shade|auto|NoAuto|stop)"),
        "CentralLightController": re.compile(r"(on|reset)"),
        "CentralWindow": re.compile(r"(toggle|fullopen|fullclose|moveToPosition/\d+(\.\d+)?|open/(on|off)"
                                    r"|close/(on|off)|slightlyOpen|protection|stop)"),
    }

    # ---- Lichtszenen: Licht je Szene (lernend) --------------------------------
    # Loxone liefert nur die Live-Werte der Leuchten, nicht die gespeicherten
    # Werte jeder Szene. Deshalb: laeuft eine Szene 6 s unveraendert, wird ihr
    # Licht einmal gemessen und gemerkt. Bis dahin Schaetzung aus dem Namen.
    _SL_GUESS = ((("aus", "off"), 0, None),
                 (("nacht", "night", "schlaf", "orientier"), 10, "#ff9a5a"),
                 (("kino", "tv", "film", "fernseh"), 20, "#7a93ff"),
                 (("abend", "gemütlich", "gemuetlich", "relax", "essen", "dinner", "kerze", "lounge"), 40, "#ffb45e"),
                 (("morgen", "früh", "frueh", "aufsteh", "wach"), 60, "#ffd9a0"),
                 (("party", "disco", "farb", "bunt"), 80, "#c070ff"),
                 (("tag", "hell", "arbeit", "putz", "lesen", "voll", "kochen"), 100, "#fff4e0"))
    _SL_WARM = (255, 226, 176)          # Farbe fuer Leuchten ohne Farbinfo (warmweiss)

    @staticmethod
    def _kelvin_rgb(k: float) -> tuple:
        """Farbtemperatur (K) -> RGB (Naeherung nach Tanner Helland)."""
        t = max(1000.0, min(40000.0, float(k))) / 100.0
        r = 255.0 if t <= 66 else 329.698727446 * ((t - 60) ** -0.1332047592)
        g = (99.4708025861 * math.log(t) - 161.1195681661) if t <= 66 else 288.1221695283 * ((t - 60) ** -0.0755148492)
        b = 255.0 if t >= 66 else (0.0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
        return tuple(int(max(0, min(255, x))) for x in (r, g, b))

    def _lc_light_now(self, c: dict) -> dict | None:
        """Aktuelles Licht einer Lichtsteuerung aus ihren Leuchten:
        b = mittlere Helligkeit aller Leuchten (0-100), c = nach Helligkeit
        gewichtete Mischfarbe. None, wenn keine auswertbare Leuchte da ist."""
        import colorsys
        vals = []
        for sc in (c.get("subControls") or {}).values():
            t = sc.get("type")
            if t in ("Dimmer", "EIBDimmer"):
                try:
                    pos = float(self._state(sc, "position") or 0)
                    mx = float(self._state(sc, "max") or 100) or 100.0
                except (TypeError, ValueError):
                    continue
                vals.append((max(0.0, min(100.0, pos / mx * 100)), self._SL_WARM))
            elif t in ("Switch", "Pushbutton"):
                vals.append((100.0 if self._state(sc, "active") else 0.0, self._SL_WARM))
            elif t in ("Colorpicker", "ColorPickerV2"):
                mode, a, bb, v = self._color_parse(self._state(sc, "color"))
                if mode == "rgb":
                    r, g, b = colorsys.hsv_to_rgb((a % 360) / 360.0, bb / 100.0, 1.0)
                    vals.append((float(v), (int(r * 255), int(g * 255), int(b * 255))))
                elif mode == "temp":
                    vals.append((float(a), self._kelvin_rgb(bb)))
        if not vals:
            return None
        bright = sum(v for v, _ in vals) / len(vals)
        w = sum(v for v, _ in vals)
        if w <= 0:
            return {"b": 0, "c": None}
        rgb = [round(sum(v * col[i] for v, col in vals) / w) for i in range(3)]
        return {"b": round(bright), "c": "#%02x%02x%02x" % tuple(rgb)}

    def _scene_light_learn(self, now: float) -> None:
        for uuid, c in self.controls.items():
            if c.get("type") != "LightControllerV2" or not c.get("subControls"):
                continue
            cu = self._with_uuid(uuid)
            off = LIGHT._off_ids(cu, self.states)
            act = [m for m in LIGHT.active_moods(cu, self.states) if m not in off]
            if len(act) != 1:                    # aus oder mehrere Szenen gemischt
                self._sl_seen.pop(uuid, None)
                continue
            seen = self._sl_seen.get(uuid)
            if not seen or seen[0] != act[0]:
                self._sl_seen[uuid] = [act[0], now, False]
                continue
            if seen[2] or now - seen[1] < 6:     # einmal je Einschalten, nach 6 s
                continue
            seen[2] = True
            val = self._lc_light_now(c)
            if not val:
                continue
            store = self.scene_light.setdefault(uuid, {})
            if store.get(str(act[0])) != val:
                store[str(act[0])] = val
                self._sl_dirty = True
        if self._sl_dirty and now - self._sl_saved > 30:
            self._sl_dirty, self._sl_saved = False, now
            try:
                _atomic_write(SCENE_LIGHT_FILE, json.dumps(self.scene_light, ensure_ascii=False))
            except Exception:
                log.exception("Szenen-Licht nicht gespeichert")


    async def _dim_all(self, ua: str, delta: int) -> None:
        """Alle Dimmer einer Lichtsteuerung gemeinsam heller/dunkler (Aktionsreihe
        der Lichtszenen). Ausgeschaltete Leuchten bleiben beim Dunklerstellen aus;
        beim Hellerstellen starten sie bei delta %."""
        c = next((x for x in self.controls.values() if x.get("uuidAction") == ua), None)
        if not c:
            return
        for sc in self._dim_subs(c):
            try:
                pos = float(self._state(sc, "position") or 0)
            except (TypeError, ValueError):
                pos = 0.0
            if pos <= 0 and delta < 0:
                continue
            new = max(0, min(100, round((pos + delta) / 10) * 10))
            await self.command(sc["uuidAction"], str(new))

    def render(self, route: dict, prof: dict | None = None) -> dict:
        out = seiten.ansicht._render_route(self, route, prof)
        if isinstance(out.get("route"), dict) and "reihe" in out["route"]:
            out["route"] = {k: v for k, v in out["route"].items() if k != "reihe"}   # bleibt beim Server
        return out

    def _mark_dirty(self) -> None:
        self._dirty = True

    async def command(self, uuid: str, cmd: str, pin: str | None = None) -> str | None:
        """Fuehrt einen Befehl aus. Mit pin: gesicherter Befehl (Visu-Passwort)."""
        if not (self.client and uuid and cmd):
            return None
        # Nur echte Bausteinbefehle durchlassen: uuid im Loxone-Format, Befehl ohne
        # Pfad-Spruenge/Query - sonst liesse sich ueber die Panel-Verbindung jede
        # beliebige Miniserver-Adresse (z.B. dev/sys/reboot) mit unserem Token aufrufen.
        if not _UUID_CMD_RE.match(str(uuid)) or not _CMD_OK_RE.match(str(cmd)) or ".." in str(cmd) \
                or _CMD_BAD_PCT_RE.search(str(cmd)):
            log.warning("Befehl abgelehnt (ungueltig): %r %r", str(uuid)[:60], str(cmd)[:60])
            return None
        if self._sperre_text(uuid):
            return "423"
        if not miniserver._spot_command_ok(self, uuid, cmd):
            return None
        if cmd.startswith("__central/"):
            return await seiten.zentral._central_do(self, uuid, cmd.split("/", 1)[1], pin)
        if re.fullmatch(r"__vol/-?\d{1,3}", cmd):   # lauter/leiser einer Zone um n
            c = seiten.ansicht._resolve_control_by_action(self, uuid) or {}
            if c.get("type") not in ("AudioZone", "AudioZoneV2"):
                return None
            return await self.command(uuid, f"volume/{max(0, min(100, dienste.audio._audio_vol_ist(self, c) + int(cmd[6:])))}", pin)
        if cmd.startswith("volume/"):
            if dienste.audio._audio_vol_zu(self, seiten.ansicht._resolve_control_by_action(self, uuid) or {}):
                self._dirty = True   # stehende Zone: nicht senden (sie wuerde starten), echten Stand zeigen
                return "200"
            if cmd[7:].isdigit():
                self._vol_ziel[uuid] = (int(cmd[7:]), time.monotonic() + 1.5)
                code = await self._command_senden(uuid, cmd, pin)
                if code != "200":
                    self._vol_ziel.pop(uuid, None)
                return code
        return await self._command_senden(uuid, cmd, pin)

    async def _command_senden(self, uuid: str, cmd: str, pin: str | None = None) -> str | None:
        if cmd.startswith("__irrig/"):   # Bewaesserung: Zone fuer eine Dauer (tilebert stoppt danach)
            try:
                _, zid, secs = cmd.split("/")
                zid, secs = int(zid), int(secs)
            except ValueError:
                return None
            if not (0 <= zid <= 7 and 60 <= secs <= 4 * 3600):
                return None
            return await self._irr_run(uuid, zid, secs, pin)
        if cmd.startswith("__ircov/"):   # IRCv2-Modus fuer eine Dauer: Endzeit erst jetzt (frisch) rechnen
            try:
                _, mid, secs = cmd.split("/")
                mid, secs = int(mid), int(secs)
            except ValueError:
                return None
            if not (0 <= mid <= 9 and 60 <= secs <= 48 * 3600):
                return None
            now = time.time()
            real = f"override/{mid}/{_s2009_irc(now + secs)}"
            su = miniserver._irc_cal_arm(self, uuid, mid, secs, now, pin is not None)   # vor dem Senden: WS-Update kann vor der Antwort kommen
            res = await self.command(uuid, real, pin)
            if su and res != "200":
                self._irc_cal.pop(su, None)
            return res
        if cmd.startswith("__dtval/"):   # analoge Schaltuhr: Wert fuer den Timer waehlen (nur tilebert)
            try:
                v = float(cmd.split("/", 1)[1])
            except ValueError:
                return None
            if not math.isfinite(v):
                return None
            self._dt_val[uuid] = v
            self._dirty = True
            return "200"
        if cmd.startswith("__dimall/"):
            try:
                await self._dim_all(uuid, int(cmd.split("/", 1)[1]))
            except ValueError:
                pass
            return "200"
        if not _cmd_plausible(cmd):
            log.warning("Befehl abgelehnt (Wert unplausibel): %s/%s", uuid, str(cmd)[:60])
            return None
        cmd = seiten.zentral._central_cmd(self, uuid, cmd)
        try:
            if pin is not None:
                return await miniserver._secured_command(self, uuid, cmd, pin)
            # AudioZone-Steuerung: Ein mit dem Miniserver GEKOPPELTER Loxone-
            # Audioserver lehnt Befehle auf Port 7091 OHNE Anmeldung ab
            # ("command not allowed when paired") und schliesst die Verbindung.
            # Transportbefehle (play/pause/next/prev/volume/{n}) laufen bei ihm
            # deshalb ueber den Miniserver (sps/io/{uuid}/{cmd}), wie in
            # audioserver_events.py dokumentiert - seit 0.21.14 fuer alle
            # Audioserver. Direkt an Port 7091 gehen nur noch, was der
            # Miniserver nicht kennt: Zufall/Wiederholen bei AudioZoneV2
            # und Raumfavoriten eines Nachbaus (Sonn/MS4H, paired=False).
            # roomfav/get immer ueber den Miniserver, sie befuellt den
            # sourceList-State fuer die Anzeige.
            pid = self.playerid_by_action.get(uuid)
            host = self.audiohost_by_action.get(uuid)
            acl = self.audio_clients.get(host) if host else None
            # AudioZoneV2: Zufall/Wiederholen kennt der Miniserver nicht (Doku) -> ueber
            # den Audioserver-Kanal, wenn er Befehle annimmt (sonst bietet die Seite sie nicht an)
            if pid is not None and acl is not None and acl.can_send() and _AUDIO_V2_EXTRA_RE.match(cmd) \
                    and (seiten.ansicht._resolve_control_by_action(self, uuid) or {}).get("type") == "AudioZoneV2":
                ok = await acl.player_cmd(pid, cmd)
                return "200" if ok else None
            # Raumfavorit abspielen: bei einem gekoppelten Audioserver ueber die
            # angemeldete Ereignis-Verbindung (der Direktkanal ohne Anmeldung
            # wuerde die Verbindung schliessen), bei einem Nachbau (paired=False)
            # direkt an 7091, sonst unten ueber den Miniserver (roomfav-Fallback).
            if pid is not None and cmd.startswith("roomfav/play/"):
                if acl is not None and acl.authed:
                    ok = await acl.play_roomfav(pid, cmd.rsplit("/", 1)[-1])
                    return "200" if ok else None
                if acl is not None and acl.paired is False:
                    backend = dienste.audio._audio_backend_for(self, uuid)
                    if backend and await backend.command(pid, cmd):
                        return "200"
            # Transport (play/pause/prev/next/volume ...) IMMER ueber den Miniserver,
            # wie bei Zentral-Audio: ein Direktbefehl an 7091 ohne Anmeldung wird von
            # einem gekoppelten Audioserver stillschweigend verworfen, und die
            # Kopplungspruefung erkennt das nicht bei jedem Geraet (0.21.14).
            # Miniserver: Transport, roomfav-Fallback, roomfav/get und Nicht-Audio-Befehle.
            code, _ = await miniserver._ms_jdev(self, f"sps/io/{uuid}/{cmd}")
            if code == "200":
                log.info("cmd %s/%s", uuid, cmd)
            else:
                log.warning("cmd %s/%s -> Code %s", uuid, cmd, code)
            return code
        except Exception as err:  # Befehl darf den Server nicht killen
            log.warning("cmd %s/%s fehlgeschlagen: %s", uuid, cmd, err or type(err).__name__)
            return None

    def _on_value(self, uuid: str, value: object) -> None:
        self.states[uuid] = value
        self._diag_vals += 1
        self._dirty = True
        if uuid == self._mstime_uuid:
            _ms_set_time(value)
        if uuid in self._irc_cal:
            miniserver._irc_cal_check(self, uuid, value)
        if uuid in self.bell_map:
            now = bool(value)
            if now != bool(self._bell_prev.get(uuid)):
                # Beide Flanken pushen (wie beim Wecker): 0->1 zeigt das Popup
                # und startet - falls fuer diese Intercom aktiviert - den Ton;
                # 1->0 (bell-Impuls am Miniserver endet) stoppt ihn wieder. Der
                # "sound"-Schalter kommt aus den Intercom-Einstellungen und
                # reist im Event mit, damit das Panel selbst nicht nachfragen
                # muss, ob es klingeln darf.
                cid = self.bell_map[uuid]
                ent = self.intercom_cfg.get(cid)
                snd = bool(ent.get("sound")) if isinstance(ent, dict) else False
                # Eigener Klingelton (falls hochgeladen) reist als fertige URL
                # mit, damit das Panel nicht extra nachfragen muss - leer =
                # generischer Wecker-Ton.
                sf = _sound_file_for(cid) if snd else None
                self._pending_ring.append({"id": cid, "on": now, "sound": snd,
                                           "soundUrl": (f"/api/sound?id={cid}" if sf else None)})
            self._bell_prev[uuid] = value
        if uuid in self.alarm_map:
            now = bool(value)
            if now != bool(self._alarm_prev.get(uuid)) or uuid not in self._alarm_prev:
                # Beide Flanken pushen: 0->1 startet den Weckton, 1->0 (z.B. in
                # Loxone/App oder am Panel quittiert) stoppt ihn wieder. Global
                # abschaltbar (Settings -> Global -> Darstellung); dann wird gar
                # nichts erst eingereiht - kein Ton, kein Aufwecken, kein Sprung
                # zur Wecker-Ansicht. Die Wecker-Kacheln selbst bleiben davon
                # unberuehrt und ueberall normal bedienbar.
                if self.theme.get("ui", {}).get("alarmsEnabled", True):
                    self._pending_alarm.append({"id": self.alarm_map[uuid], "on": now})
            self._alarm_prev[uuid] = value
        if uuid in self.push_state and value and not self._bell_prev.get(("push", uuid)):
            # Taster meldet eine Ausloesung (0 -> 1). Kam sie gerade von einem Panel,
            # ist sie dort schon (mit Ergebnis) eingetragen -> nicht doppelt.
            cu = self.push_state[uuid]
            last = (self.push_hist.get(cu) or [{}])[0]
            if time.time() - float(last.get("ts") or 0) > 4:
                verteilung.push_record(self, cu, True, "")
        if uuid in self.push_state:
            self._bell_prev[("push", uuid)] = bool(value)
        if uuid in self.sec_map:
            now = bool(value)
            if now and not self._sec_prev.get(uuid):
                self._sec_seit[self.sec_map[uuid]] = time.time()
            if now != bool(self._sec_prev.get(uuid)) or uuid not in self._sec_prev:
                # Beide Flanken: an -> Vollbild auf den Panels, aus -> schliessen. Der erste Wert nach
                # dem Start zaehlt auch: ein Alarm kann waehrend des Neustarts geendet haben
                self._pending_sec.append({"id": self.sec_map[uuid], "on": now})
            self._sec_prev[uuid] = value

    def _on_weather(self, uuid: str, entries: list) -> None:
        """Wetter-Tabelle vom Miniserver uebernehmen (nur mit Wetterdienst).

        Die Front wird sofort neu gebaut, statt bis zum naechsten 15-Minuten-Takt
        zu warten: aus dem letzten Stand, mit neuem Wetter und OHNE neuen
        Kalenderabruf (siehe _front_nur_wetter()). Nur bei echter Aenderung,
        sonst baute jeder Wiederholungs-Push die Front umsonst neu."""
        if self._lox_wx.get(uuid) == entries:
            return
        self._lox_wx[uuid] = entries
        self._front_refresh.set()

    async def close(self) -> None:
        if self.client and self.jwt:
            # Beim Stoppen (Update/Neustart) das Token freigeben (zuerst: docker stop laesst
            # nur 10 s): der naechste Start holt ohnehin ein neues, sonst bliebe je Neustart
            # eines am Miniserver liegen. Der Miniserver schliesst den WS dann selbst.
            with contextlib.suppress(Exception):
                await asyncio.wait_for(asyncio.gather(*(
                    miniserver._kill_token(self, self.client, jwt, user, alg)
                    for jwt, user, alg in [(self.jwt, self._jwt_user, self.alg)] + self._stale_jwt)), 4)
            self.jwt, self._stale_jwt = None, []
        if self.ws:
            with contextlib.suppress(Exception):
                await asyncio.wait_for(self.ws.close(), 2)
        if self.icon_session:
            await self.icon_session.close()
        if self.client:
            await self.client.close()
        if self.audio:
            await self.audio.close()
        for be in list(self.audio_backends.values()):
            await be.close()
        self.audio_backends.clear()
        for cl in list(self.audio_clients.values()):
            await cl.close()
        self.audio_clients.clear()
