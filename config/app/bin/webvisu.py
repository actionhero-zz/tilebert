#!/usr/bin/env python3
"""tilebert Server — Navigations-Shell und API fuer Panels und Konfiguration.

Baut die Loxone-App-Navigation nach, aber aufgeraeumt fuers 480x480-Panel:
kompakter Kopf (Titel + Uhr), 2x2-Kacheln, unten 4 Tabs
(Favoriten / Zentral / Raeume / Kategorien). Licht ist voll ausgebaut:
Kategorie/Raum/Zentral -> Raum-Lichtcontroller -> Stimmungen.

Client<->Server (WebSocket, JSON):
  Client: {t:'nav', route:{...}}     Server: {t:'view', ...}
  Client: {t:'cmd', uuid, cmd}

Start:  python webvisu.py   ->  http://localhost:8099
"""
from __future__ import annotations

import argparse
import asyncio
import calendar
import contextlib
import copy  # noqa: F401  # routen/ und dienste/ nutzen es ueber W
import gzip  # noqa: F401  # routen/ nutzt es ueber W
import hashlib  # noqa: F401  # routen/ nutzt es ueber W
import ipaddress  # noqa: F401  # routen/ und dienste/ nutzen es ueber W
import json  # noqa: F401  # routen/, dienste/, bausteine/ nutzen es ueber W
import logging
import math
import os
import re  # noqa: F401  # routen/, dienste/, bausteine/ nutzen es ueber W
import shlex  # noqa: F401  # routen/ nutzt es ueber W
import shutil  # noqa: F401  # routen/ und dienste/ nutzen es ueber W
import struct
import sys
import time
from datetime import date, datetime, timedelta  # noqa: F401  # date nutzen bausteine/, dienste/, seiten/ ueber W
from pathlib import Path

import ssl as _ssl  # noqa: F401  # routen/ nutzt es ueber W
from urllib.parse import quote, unquote, urlencode, urlparse, urlsplit  # noqa: F401  # urlencode nutzen die Bausteine ueber W

import aiohttp
from aiohttp import web

sys.path.insert(0, str(Path(__file__).resolve().parent))
from loxone_api import LoxoneClient  # noqa: E402,F401  # app.py (und dienste/, miniserver) nutzen es ueber W
from loxone_api.client import LoxoneAuthError  # noqa: E402,F401  # routen/ nutzt es ueber W
from loxone_ws import LoxoneWS  # noqa: E402,F401  # app.py (und dienste/, miniserver) nutzen es ueber W
from gemeinsam import (  # noqa: E402,F401  # Gemeinsame Konstanten und reine Helfer des Servers
    AAL_STATUS,
    AMBIENT_BG_MODES,
    AMBIENT_MODES,
    APP_VERSION,
    BAR_MAX,
    BASE_SOUND,
    BIG_TYPES,
    CAM_RECONNECT_HOURS,
    COVER_TIMEOUT,
    DEVICE_MODELS,
    DIAG_KEEP,
    DIAG_MAX,
    DISPLAY_DRIVERS,
    FOLDER_TYPES,
    FRONT_INTERVAL,
    FULLY_MAX_BYTES,
    FULLY_PAGE,
    FULLY_UPLOAD,
    FX_BASE,
    FX_KEYS,
    GRID_SIZES,
    ICON_CACHE_MAX,
    IRC1_BETRIEBSARTEN,
    IRC1_ECO,
    IRC1_KOMFORT_HEIZEN,
    IRC1_KOMFORT_KUEHLEN,
    IRC1_KUEHL_MODI,
    IRC1_MANUELL,
    IRC1_MANUELL_MODI,
    IRC1_NUR_HEIZEN,
    IRC1_NUR_KUEHLEN,
    IRC1_TEMPS,
    IRC1_TIMER_S,
    IRC2_BETRIEBSARTEN,
    IRC2_MANUELL,
    IRC_COMFORT_OFF_MAX,
    IRC_OVERRIDE_S,
    JAL,
    KIOSKLAST_MAX,
    LAUNCHER_PKG,
    LIGHT,
    NEULADEN_STUNDE,
    NFC_DENIED,
    NFC_HIST_MAX,
    NFC_MEDIUM,
    NIGHT_FROM,
    NIGHT_TO,
    PANEL_ID_RESERVED,
    PANEL_STANDARD,
    PARTIAL_TYPES,
    PREF_BASE,
    PREF_SOUNDS,
    PREF_SOURCES,
    PUSHLOG_KEEP,
    QUICK_KINDS,
    QUICK_MAX,
    RELEASE_CFG_URL,
    SAUNA_MODES,
    SAVER_EXITS,
    SAVER_SIZES,
    SAVER_UUID_TYPES,
    SAVER_WIDE_SIZES,
    SCALE_MAX,
    SCALE_MIN,
    SEC_ALARM_TYPES,
    SINGLE_WAIT_S,
    SPERRE_DURCH,
    SPERRE_KURZ,
    STATUS_BIG,
    STAT_CACHE_MAX,
    STAT_DEFAULT_RANGE,
    STAT_KIND,
    STAT_MAX_POINTS,
    STAT_RANGES,
    STAT_REFRESH,
    STAT_RETRY,
    STAT_ROWS_MAX,
    STAT_TILE_STYLES,
    STAT_WEEKDAYS,
    SUPPORTED_LANGS,
    SWITCHY,
    TAB_MAX_ROWS,
    THEME_UI_KEYS,
    TILE_NAME_MAX,
    TYPE_CANON,
    TYP_UNBEKANNT,
    URL_MASK,
    VALID_TABS,
    WIDGET_CAM_FPS,
    _ANALOG,
    _AUDIO_V2_EXTRA_RE,
    _BG_MAX_BYTES,
    _BG_TYPES,
    _BIGNUM_RE,
    _BUILD,
    _CAM_ID_RE,
    _CMD_BAD_PCT_RE,
    _CMD_OK_RE,
    _COLOR_RE,
    _COVER_MAX_BYTES,
    _D_SHELLY,
    _D_WALL,
    _D_WALL_WEAK,
    _EPOCH_2009,
    _EXC_SEEN,
    _FREE_TAB,
    _FULLY_APK_RE,
    _FX_WEAK,
    _HHMM_RE,
    _ICON_DENY,
    _ICON_PATH_RE,
    _IRC_BASE_DEFAULT,
    _LOXLIB_NAME,
    _MSTIME_RE,
    _MULTI_TAB,
    _NOCACHE,
    _NUMFMT,
    _PERSONAL_MODELS,
    _PREFIX,
    _SND_PERSONAL,
    _SND_WALL,
    _SOUND_EXT_BY_MIME,
    _SOUND_MAX_BYTES,
    _SOUND_MIME_BY_EXT,
    _SRV_TZ,
    _STAT_ATTR,
    _STAT_ROW,
    _TRK_BIN_RE,
    _TRK_TECH_RE,
    _TS_RE,
    _UID_RE,
    _UPD_CACHE,
    _URL_HOST_RE,
    _URL_PW_NAME_RE,
    _URL_Q_RE,
    _URL_SCHEME_RE,
    _UUID_CMD_RE,
    _UUID_RE,
    _WARN_SEEN,
    _WEB_CACHE,
    _WEB_HDR,
    _WIN_CLOSED,
    _WIN_OPEN,
    _apply_order,
    _audio_config,
    _audiometa_config,
    _audiometa_sekunden,
    _calendar_config,
    _canon_type,
    _canon_types,
    _clean,
    _clean_crop,
    _clean_devinfo,
    _clean_icon,
    _clean_lang,
    _clean_prefs,
    _clean_scale,
    _clock_night,
    _cmd_plausible,
    _cmd_watch_config,
    _code_build,
    _color_ok,
    _config,
    _connect_err,
    _diag_config,
    _dim_yellow,
    _fc_size,
    _grid,
    _hex_rgb,
    _hhmm_clean,
    _hhmm_min,
    _icon_path_ok,
    _intercom_config,
    _is_layout_tab,
    _is_sentinel,
    _is_tab,
    _json_or_empty,
    _json_sicher,
    _kurz_modus,
    _log_exc_limited,
    _log_once_warn,
    _loxlib_names,
    _nach_reihe,
    _night_config,
    _night_source,
    _parse_stat_xml,
    _parse_ts,
    _pos_pct,
    _presence_de,
    _prognose_lesen,
    _push_filter,
    _pushlog_load,
    _rows_total,
    _sanitize_layout,
    _sanitize_saver,
    _server_tz,
    _short_ts,
    _sound_file_for,
    _sperre_lesen,
    _spot_zeit,
    _stat_bars,
    _stat_buckets,
    _stat_day_range,
    _stat_fmt,
    _stat_thin,
    _tab_base,
    _tab_cells,
    _tile_number,
    _trk_text,
    _ua_parts,
    _ver_tuple,
    _widget_entry,
    _wx_override_coords,
    bg_file,
    bg_url,
    device_auto_name,
    guess_device_model,
    log,
    seed_kiosk_last,
    server_clock,
)
from miniserver import (  # noqa: E402,F401  # Miniserver
    MS_CMD_TIMEOUT,
    MS_OFFLINE_GRACE,
    PROTO_PROBE_TIMEOUT,
    TOKEN_INFO,
    TOKEN_PERM,
    TOKEN_RENEW_MIN,
    _AUTH_REJECT_RE,
    _Expected401,
    _LoxClient,
    _auth_rejected,
    _client_uuid,
    _container_off,
    _getjwt,
    _irc_base_store,
    _make_client,
    _ms_detect_https,
    _ms_https,
    _ms_proto_auto,
    _ms_proto_store,
    _ms_reason_code,
    _ms_state,
    _ms_token_frei,
)
from zugang import (  # noqa: E402,F401  # Zugang
    DEV_SELF_PATHS,
    DEV_UNLOCK_TTL,
    _ADMIN_API,
    _ADMIN_PAGES,
    _ADMIN_SESSIONS,
    _ADMIN_TTL,
    _DEV_FAILS,
    _DEV_UNLOCK,
    _LOGIN_HTML,
    _PW_LOCK,
    _admin_hash,
    _cgi_token,
    _dev_self,
    _ensure_cgi_token,
    _foreign_origin,
    _is_admin,
    _needs_admin,
    _pw_ok,
)
from dienste.geraete import (  # noqa: E402,F401  # Geraete-Dienst
    _DEVLOG_ID_KEY,
    _DEVLOG_KV,
    _DEVLOG_MAC,
    _DEVLOG_MASK,
    _LOGCAT_ALL,
    _LOGCAT_APP,
    _LOGCAT_LINES,
    _LOGCAT_NOISE,
    _adb,
    _adb_lock,
    _devlog_redact,
    _launcher_bundled_name,
    _launcher_bundled_ver,
    _launcher_name_of,
    _launcher_ver_of,
)
from pruefen import (  # noqa: E402,F401  # Pruefen der Konfiguration
    _panels_verworfen,
    _sanitize_categories,
    _sanitize_devices,
    _sanitize_display,
    _sanitize_panels,
    _sanitize_theme_ui,
)


_MS_OFF: int | None = None        # UTC-Abstand des Miniservers in s (None = unbekannt)
_IRC_BASE = _IRC_BASE_DEFAULT


def _ms_set_time(text) -> int | None:
    """miniserverTime auswerten -> UTC-Abstand in s (merkt ihn), None wenn unlesbar."""
    global _MS_OFF
    m = _MSTIME_RE.search(str(text or ""))
    if not m:
        return None
    off = (int(m.group(2)) * 3600 + int(m.group(3)) * 60 + int(m.group(4) or 0)) * (-1 if m.group(1) == "-" else 1)
    if not -14 * 3600 <= off <= 14 * 3600:
        return None
    if off != _MS_OFF:
        log.info("Miniserver-Zeitzone: UTC%+.2g h (Container: UTC%+.2g h)", off / 3600, _container_off() / 3600)
    _MS_OFF = off
    return off


def _ms_wall(ts: float | None = None) -> int:
    """Unix-Zeit -> Wanduhr-Sekunden des Miniservers (timegm-Form, wie die Statistik).
    Gleiche Zone wie der Container (Normalfall LoxBerry): Container-Umrechnung, die
    kennt die Sommerzeit auch fuer vergangene Zeitpunkte. Sonst fester Abstand."""
    t = time.time() if ts is None else ts
    if _MS_OFF is None or _container_off() == _MS_OFF:
        return calendar.timegm(time.localtime(t))
    return int(t) + _MS_OFF


def _ms_now_dt() -> datetime:
    """Jetzt als naive Wanduhr-Zeit des Miniservers."""
    return datetime(1970, 1, 1) + timedelta(seconds=_ms_wall())


def _ms_dt(ts: float) -> datetime:
    """Unix-Zeit -> naive Wanduhr-Zeit des Miniservers."""
    return datetime(1970, 1, 1) + timedelta(seconds=_ms_wall(ts))


def _s2009_local(ts: float | None = None) -> int:
    """Unix-Zeit -> Loxone-Zeit: Sekunden seit 1.1.2009 in Ortszeit des Miniservers
    (Wanduhr, wie nextEntryTime/oneTimePulseDate; Doku: binstatisticdata "local Miniserver-time")."""
    return _ms_wall(ts) - _EPOCH_2009


def _s2009_irc(ts: float) -> int:
    """Endzeit fuer IRCv2 override in der (kalibrierten) Basis."""
    return int(ts) - _EPOCH_2009 if _IRC_BASE == "utc" else _s2009_local(ts)


logging.getLogger("loxone_api.client").addFilter(_Expected401())


from audioserver import make_backend, AudioBackend  # noqa: E402,F401  # app.py (und dienste/, miniserver) nutzen es ueber W
from audioserver_events import AudioEventClient  # noqa: E402,F401  # app.py (und dienste/, miniserver) nutzen es ueber W
from konfig import (  # noqa: E402,F401  # Pfade und Konfigurationsdateien
    _APPDIR,
    _BINDIR,
    ADB_HOME,
    BG_DIR,
    CFG_EXAMPLE,
    CFG_FILE,
    CGI_TOKEN_FILE,
    CONFIG_HTML,
    DEFAULT_THEME,
    DEVINFO_FILE,
    DIAG_FILE,
    FULLY_DIR,
    HTML,
    I18N_JS,
    INSTALL_SH,
    IRR_TIMER_FILE,
    KIOSKLAST_FILE,
    LAUNCHER_APK,
    LAUNCHER_VERSION_FILE,
    LOXLIB_DIR,
    MS_STATE_FILE,
    PANELS_FILE,
    PUSHLOG_FILE,
    SCENE_LIGHT_FILE,
    SETTINGS_HTML,
    SOUNDS_DIR,
    _APPICON_DIR,
    _CFGDIR,
    _FONT_DIR,
    _MSICONS_FILE,
    _WEB,
    _atomic_write,
    _load_cfg,
    _write_cfg,
    load_devices,
    load_devinfo,
    load_kiosk_last,
    load_panels,
    load_theme,
)
from bausteine import einrichten as _bausteine_einrichten  # noqa: E402  # W fuellen (Kacheln und Detailseiten je Bausteinfamilie)
# HTTP-Handler je Thema (Registrierung in main())
from routen.seiten import (  # noqa: E402
    appicon_handler,
    bg_handler,
    config_index,
    cover_handler,
    favicon_handler,
    font_handler,
    i18n_js,
    icon_handler,
    index,
    install_script,
    loxicons_handler,
    loxlib_handler,
    manifest_handler,
    settings_index,
    update_handler,
    version_handler,
)
from routen.konfig import (  # noqa: E402
    api_meta,
    api_panel_bg,
    api_save_panels,
    api_save_theme,
    api_tab_layout,
    api_types,
)
from routen.einstellungen import (  # noqa: E402
    api_msio,
    api_msstatus,
    api_settings,
    api_settings_audiometa,
    api_settings_calendar,
    api_settings_cmdwatch,
    api_settings_diag,
    api_settings_diag_clear,
    api_settings_diag_download,
    api_settings_intercom,
    api_settings_intercom_sound,
    api_settings_intercom_sound_delete,
    api_settings_ms,
    api_settings_night,
    api_settings_weather,
    api_sound,
)
from routen.geraete import (  # noqa: E402
    api_agent_announce,
    api_agent_command,
    api_device_adblog,
    api_device_delete,
    api_device_ip,
    api_device_name,
    api_device_prefs,
    api_device_rename,
    api_device_switch,
    api_device_unlock,
    api_devices_get,
    api_display,
    api_kiosk_brightness,
    api_kiosk_fully,
    api_kiosk_fully_source,
    api_kiosk_fully_upload,
    api_kiosk_restart,
    api_kiosk_touchsound,
    api_panel_launcher,
    api_panel_launcher_version,
    api_save_devices,
)
from routen.steuerung import (  # noqa: E402
    api_goto,
    api_mode,
    api_notify,
    api_reload,
    api_testring,
    api_testtone,
)
from routen.admin import (  # noqa: E402
    api_admin_login,
    api_admin_logout,
    api_admin_password,
    api_admin_status,
)
import front_info  # noqa: E402,F401  # dienste/, routen/ und seiten/ nutzen es ueber W; Kalender (iCal-Abos) + Wetter (Open-Meteo) fuer die Front
import loxone_weather  # noqa: E402,F401  # dienste/ und seiten/ nutzen es ueber W; Wetter vom Loxone-Wetterserver (Standardquelle)
import theme_colors  # noqa: E402,F401  # app/, dienste/ u. a. nutzen es ueber W; Panel-Theme aus einer Grundfarbe herleiten
from dienste.statistik import (  # noqa: E402,F401  # Statistik-Dienst
    _prognose_load,
    _spot_num,
    _stat2_load,
    _stat2_rows,
    _stat_blocks,
    _stat_dur,
    _stat_edges,
    _stat_load,
    _stat_months,
    _stat_primary,
    _stat_raw,
    _stat_rows,
    _stat_series_defs,
    _stat_spark,
    chart_blocks,
    prognose_bloecke,
    strompreis_prognose,
)
from dienste.front import (  # noqa: E402,F401  # Front-Dienst
    _front_cached_events,
    _front_keep,
    _front_nur_wetter,
    _front_payload,
    _front_wetter,
    _loxone_weather,
    _weather_diag,
    _wx_migrate,
    _wx_om_active,
    front_task,
)
from dienste.geraete import (  # noqa: E402,F401  # Geraete-Dienst (frueher App-Methoden)
    _agent_start,
    _dev_source_override,
    _device_ip,
    _devices_export,
    _devinfo_index,
    _drive_display,
    _fully_apk,
    _fx_mig_done,
    _fx_mig_init,
    _has_agent,
    _ring_targets_rename,
    _save_devinfo,
    _save_kiosk_last,
    _tb_info,
    _type_defaults,
    _write_devices,
    device_adblog,
    device_brightness,
    device_caps,
    device_delete,
    device_detect,
    device_last_ip,
    device_list,
    device_reach,
    device_rename,
    device_summary,
    device_touch_sound,
    devinfo_name,
    display_drivers,
    drop_kiosk_last,
    effective_prefs,
    effective_scale,
    fully_install,
    fully_source,
    fx_of,
    is_wall_device,
    kiosk_restart,
    launcher_version,
    migrate_fx,
    migrate_panel_prefs,
    migrate_ring_targets,
    note_kiosk,
    prefs_msg,
    prefs_push,
    set_device_ip,
)
from dienste.audio import (  # noqa: E402,F401  # Audio-Dienst
    _audio_backend_for,
    _audio_client_for,
    _audio_favs,
    _audio_playing,
    _audio_server_info,
    _audiometa_migrate,
    _detect_audio_host,
    _run_audio_client,
    _song,
    _sonn_for,
    audio_events_task,
    prime_favs,
)
from verteilung import (  # noqa: E402,F401  # Verteilung
    _push,
    _broadcast_tick,
    _diag_stats,
    _memo_json,
    _nightly_restarts,
    _nrestart_on,
    _push_conn,
    _send_all,
    _send_or_drop,
    broadcaster,
    push_record,
    push_uuid,
)
from seiten.tabs import (  # noqa: E402,F401  # Seiten
    _cam_reconnect_h,
    _folder_item,
    _icon_ref,
    _panel_cells,
    _panel_has_tile,
    _screensaver_cam,
    _tab_layout,
    _tab_meta,
    _tab_meta_one,
    _tab_seed,
    _tab_title,
    _widgets_data,
    cam_crops,
    camera_list,
    energy_blocks,
    intercom_blocks,
    player_blocks,
    quick_row,
    saver_data,
    status_chip,
    status_data,
    types_overview,
)
from seiten.zentral import (  # noqa: E402,F401  # Seiten
    _central_cmd,
    _central_do,
    _central_list,
    _central_sum,
    _central_view,
    _fenster_bits,
    _fenster_reihe,
    _fenster_sammel,
    _win_counts,
    _zentral_mitglied_an,
    _zentral_mitglieder,
    _zentral_reihe,
    _zentral_stand_da,
)
from seiten.modus import (  # noqa: E402,F401  # Seiten
    _night_now,
    _opmode_active,
    _sun_block,
    _sun_info,
    _sun_minutes,
    night_control_options,
    panel_dpms,
    panel_night,
    panel_reload,
    panel_sensors,
    switch_mode,
)
from seiten.ansicht import (  # noqa: E402,F401  # Seiten
    _alarm_edit_view,
    _apply_big,
    _apply_tile_style,
    _apply_tile_warn,
    _audio_view,
    _big_view,
    _cat_ok,
    _circuit_name,
    _control_item,
    _control_item_build,
    _links_of,
    _parent_of,
    _render_route,
    _resolve_control,
    _resolve_control_by_action,
    _room_ok,
    _shown,
    _spans_rooms,
    _std_view,
    _view_control,
    _view_control_body,
    _view_control_inner,
    _view_group,
    _view_links,
    _view_sources,
    _view_tab,
    _with_head,
    aufruf_route,
)
from miniserver import (  # noqa: E402,F401  # Miniserver-Verbindung (frueher App-Methoden)
    _adopt_structure,
    _apply_structure,
    _close_conn,
    _connect_ws,
    _free_stale,
    _irc_cal_arm,
    _irc_cal_check,
    _kill_token,
    _ms_http,
    _ms_jdev,
    _open_ws,
    _proto_check,
    _proto_from_cfg,
    _refresh_structure,
    _renew_token,
    _replace_token,
    _secured_command,
    _set_token,
    _spot_command_ok,
    _ssl_ctx,
    _structure_sig,
    ms_ok,
    ms_sysinfo,
    needs_pin,
    not_permitted,
    reconnect,
    sec_uuids,
    stream_task,
)
from dienste.kamera import (  # noqa: E402,F401  # Kamera-Dienst
    CamHub,
    mjpeg_handler,
)
from routen.ws import (  # noqa: E402,F401  # WebSocket der Panels
    ws_handler,
)
from app import (  # noqa: E402,F401  # App
    App,
)

def _irc_base_load(host: str) -> None:
    """Gemerkte IRCv2-Zeitbasis fuer diesen Miniserver uebernehmen (sonst Startwert)."""
    global _IRC_BASE
    b = (_ms_state().get("irc_base") or {}).get(str(host or "")) if host else None
    _IRC_BASE = b if b in ("utc", "local") else _IRC_BASE_DEFAULT


MS_RETRY = (5, 10, 20, 40, 60)   # s: Wartezeiten zwischen Verbindungsversuchen zum Miniserver
MS_RETRY_OOS = 20                # s: erste Pause nach Out-of-Service/Close 4007 (Neustart, Update)
# Wartezeiten, wenn der Miniserver die ANMELDUNG ablehnt (401/403/423, WS-Close 4003/4006).
# Ein Minutentakt waere dauerhaftes Passwort-Raten: der Miniserver sperrt nach zu vielen
# Fehlversuchen (Close-Code 4003) - und das trifft dann auch die Loxone-App. Neue
# Zugangsdaten ueber /settings wecken die Schleife sofort (siehe _retry_now).
MS_RETRY_AUTH = (300, 900, 1800)   # s


for _g in GRID_SIZES.values():               # Raum-/Kategorie-Kacheln wie Baustein-Kacheln
    _g["room"] = _g["cat"] = _g["tile"]


_MSICONS: list | None = None


def _msicons_names() -> list:
    global _MSICONS
    if _MSICONS is None:
        try:
            _MSICONS = sorted({ln.strip() for ln in _MSICONS_FILE.read_text().splitlines()
                               if _LOXLIB_NAME.match(ln.strip())})
        except OSError:
            _MSICONS = []
    return _MSICONS


def _parse_stat2_bin(body: bytes, nvals: int = 1) -> list | None:
    """Antwort von jdev/sps/getStatistic/.../raw/... -> [(sekunden, [werte])].

    Binaer, je Eintrag 4 Byte Zeitstempel (uint32, Unix-UTC) und je Wert 8 Byte
    (float64), little-endian - an der Anlage so gemessen (PV 7,42 kW, Netz
    -6,26 kW, Eintraege im Abstand der Gruppe). Die Zeit wird wie bei den
    Monatsdateien in Wanduhr-Sekunden des Miniservers umgerechnet (_ms_wall).
    Passt die Laenge nicht zum Eintragsformat -> None (unbekannte Antwort)."""
    size = 4 + 8 * nvals
    if len(body) % size:
        return None
    out = []
    for off in range(0, len(body), size):
        ts, *vals = struct.unpack_from("<I" + "d" * nvals, body, off)
        vals = [v if math.isfinite(v) else None for v in vals]
        out.append((_ms_wall(ts), vals))
    out.sort(key=lambda r: r[0])
    return out


_diag_handler: logging.Handler | None = None


def _diag_apply(on: bool) -> None:
    """Datei-Protokoll an-/abschalten (wirkt sofort, ohne Neustart)."""
    global _diag_handler
    import logging.handlers
    lp = logging.getLogger("loxpanel")
    if on and _diag_handler is None:
        try:
            h = logging.handlers.RotatingFileHandler(DIAG_FILE, maxBytes=DIAG_MAX,
                                                     backupCount=DIAG_KEEP, encoding="utf-8")
        except OSError as err:
            log.warning("Diagnose-Log nicht moeglich: %s", err)
            return
        h.setLevel(logging.DEBUG)
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s"))
        root = logging.getLogger()
        for other in root.handlers:              # Konsole (LoxBerry-Log) bleibt bei INFO
            if other.level == logging.NOTSET:
                other.setLevel(logging.INFO)
        root.addHandler(h)
        lp.setLevel(logging.DEBUG)
        _diag_handler = h
        log.info("Diagnose-Log an (%s, Version %s)", DIAG_FILE.name, APP_VERSION)
    elif not on and _diag_handler is not None:
        log.info("Diagnose-Log aus")
        logging.getLogger().removeHandler(_diag_handler)
        _diag_handler.close()
        _diag_handler = None
        lp.setLevel(logging.NOTSET)


def _rss_mb() -> str:
    """Aktueller Speicher des Servers in MB (Linux /proc; sonst Hoechstwert)."""
    try:
        with open("/proc/self/status") as f:
            for ln in f:
                if ln.startswith("VmRSS:"):
                    return str(round(int(ln.split()[1]) / 1024))
    except OSError:
        pass
    try:
        import resource
        m = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return str(round(m / (1024 * 1024 if sys.platform == "darwin" else 1024)))
    except Exception:
        return "?"


async def on_startup(a: web.Application) -> None:
    # HTTP-Server startet SOFORT; die Miniserver-Verbindung baut stream_task im
    # Hintergrund auf (mit Retry) — so ist /settings auch ohne/mit falschen
    # Zugangsdaten erreichbar.
    app: App = a["app"]
    _diag_apply(app.diag)
    a["tasks"] = [asyncio.create_task(stream_task(app)),
                  asyncio.create_task(broadcaster(app)),
                  asyncio.create_task(audio_events_task(app)),
                  asyncio.create_task(front_task(app))]


@web.middleware
async def security_mw(request: web.Request, handler):
    path = request.path
    # Schreibende Anfragen und WebSocket nur von der eigenen Seite (Schutz vor CSRF)
    if (request.method not in ("GET", "HEAD", "OPTIONS") or path == "/ws") and _foreign_origin(request):
        return web.json_response({"ok": False, "error": "fremde Herkunft abgelehnt"}, status=403)
    # Schaltende GET-Routen (fuer Loxone-Aufrufe gedacht) nicht von fremden Webseiten
    # ausloesen lassen (<img src=...>): Browser melden das per Sec-Fetch-Site; der
    # Miniserver schickt diesen Kopf nicht und bleibt unberuehrt.
    if (request.headers.get("Sec-Fetch-Site") == "cross-site"
            and path.startswith(("/api/display", "/api/notify", "/api/mode", "/api/reload",
                                 "/api/goto", "/api/testtone", "/api/testring"))):
        return web.json_response({"ok": False, "error": "fremde Herkunft abgelehnt"}, status=403)
    if path in DEV_SELF_PATHS and "X-Device-Token" in request.headers:
        ds = _dev_self(request.app["app"], request)      # Geraet greift auf SEINE Einstellungen zu
        if not ds:
            return web.json_response({"ok": False, "error": "Geräte-Kennung ungültig"}, status=401)
        request["devauth"] = ds
    elif _needs_admin(path) and not _is_admin(request):
        if path in _ADMIN_PAGES:
            return web.Response(text=_LOGIN_HTML, content_type="text/html",
                                headers={"Cache-Control": "no-store", "X-Frame-Options": "DENY"})
        return web.json_response({"ok": False, "error": "Anmeldung nötig", "login": True}, status=401)
    resp = await handler(request)
    if path in _ADMIN_PAGES:
        resp.headers["X-Frame-Options"] = "SAMEORIGIN"       # Konfiguration nicht in fremde Rahmen
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    # Grosse JSON-Antworten (/api/devices alle 6 s, /api/meta) gzip-komprimieren, wenn der
    # Client es anbietet (aiohttp verhandelt Accept-Encoding; ohne Angebot unveraendert).
    if (type(resp) is web.Response and resp.content_type == "application/json"
            and isinstance(resp.body, bytes) and len(resp.body) > 4096):
        resp.enable_compression()
        resp.headers.setdefault("Vary", "Accept-Encoding")
    return resp


async def on_shutdown(a: web.Application) -> None:
    """Beim Stoppen (Update/Neustart) offene Dauerverbindungen sofort schliessen:
    Panel-WebSockets und Kamera-Streams. Sonst wartet der Server darauf, bis
    Docker ihn nach 10 s hart beendet. Die Panels verbinden sich danach selbst neu."""
    app: App = a["app"]
    for hub in list(app._cam_hubs.values()):
        hub.stop()
    for ws in list(app.conn_prof.keys()):
        with contextlib.suppress(Exception):
            await ws.close(code=aiohttp.WSCloseCode.GOING_AWAY, message=b"server restart")


async def on_cleanup(a: web.Application) -> None:
    for t in a.get("tasks", []):
        t.cancel()
    sess = a["app"]._drv_session
    if sess is not None and not sess.closed:
        await sess.close()
    await a["app"].close()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=int(os.environ.get("LOXPANEL_PORT", "8099")))
    args = p.parse_args()

    _ensure_cgi_token()
    a = web.Application(middlewares=[security_mw])
    a["app"] = App(_config(), _audio_config(), _audiometa_config())
    a.router.add_get("/", index)
    a.router.add_get("/api/version", version_handler)
    a.router.add_get("/api/update", update_handler)
    a.router.add_get("/config", config_index)
    a.router.add_get("/settings", settings_index)
    a.router.add_get("/i18n.js", i18n_js)
    a.router.add_get("/install-agent.sh", install_script)
    a.router.add_get("/api/meta", api_meta)
    a.router.add_post("/api/panels", api_save_panels)
    a.router.add_post("/api/theme", api_save_theme)
    a.router.add_get("/api/settings", api_settings)
    a.router.add_get("/api/msstatus", api_msstatus)
    a.router.add_get("/api/types", api_types)
    a.router.add_post("/api/settings/miniserver", api_settings_ms)
    a.router.add_post("/api/settings/cmdwatch", api_settings_cmdwatch)
    a.router.add_get("/api/settings/diag", api_settings_diag)
    a.router.add_post("/api/settings/diag", api_settings_diag)
    a.router.add_get("/api/settings/diag/download", api_settings_diag_download)
    a.router.add_post("/api/settings/diag/clear", api_settings_diag_clear)
    a.router.add_post("/api/settings/intercom", api_settings_intercom)
    a.router.add_post("/api/settings/intercom/sound", api_settings_intercom_sound)
    a.router.add_post("/api/settings/intercom/sound/delete", api_settings_intercom_sound_delete)
    a.router.add_get("/api/sound", api_sound)
    a.router.add_post("/api/settings/night", api_settings_night)
    a.router.add_post("/api/settings/audiometa", api_settings_audiometa)
    a.router.add_post("/api/settings/calendar", api_settings_calendar)
    a.router.add_post("/api/settings/weather", api_settings_weather)
    a.router.add_post("/api/agent/announce", api_agent_announce)
    a.router.add_post("/api/agent/command", api_agent_command)
    a.router.add_post("/api/devices", api_save_devices)
    a.router.add_get("/api/devices", api_devices_get)
    a.router.add_post("/api/device/switch", api_device_switch)
    a.router.add_get("/api/device/prefs", api_device_prefs)
    a.router.add_post("/api/device/prefs", api_device_prefs)
    a.router.add_post("/api/device/unlock", api_device_unlock)
    a.router.add_get("/api/device/adblog", api_device_adblog)
    a.router.add_post("/api/device/name", api_device_name)
    a.router.add_post("/api/device/ip", api_device_ip)
    a.router.add_post("/api/device/delete", api_device_delete)
    a.router.add_route("*", "/api/panel/bg", api_panel_bg)
    a.router.add_get("/bg/{pid}", bg_handler)
    a.router.add_post("/api/device/rename", api_device_rename)
    a.router.add_get("/api/msio", api_msio)
    a.router.add_get("/api/display", api_display)
    a.router.add_post("/api/display", api_display)
    a.router.add_post("/api/kiosk/restart", api_kiosk_restart)
    a.router.add_post("/api/kiosk/fully", api_kiosk_fully)
    a.router.add_route("*", "/api/kiosk/fully/source", api_kiosk_fully_source)
    a.router.add_post("/api/kiosk/fully/upload", api_kiosk_fully_upload)
    a.router.add_post("/api/kiosk/brightness", api_kiosk_brightness)
    a.router.add_post("/api/kiosk/touchsound", api_kiosk_touchsound)
    a.router.add_post("/api/tablayout", api_tab_layout)
    a.router.add_get("/api/mode", api_mode)
    a.router.add_post("/api/mode", api_mode)
    a.router.add_get("/api/mode/{mode}", api_mode)
    a.router.add_post("/api/mode/{mode}", api_mode)
    a.router.add_post("/api/testtone", api_testtone)
    a.router.add_post("/api/testring", api_testring)
    a.router.add_get("/api/reload", api_reload)
    a.router.add_post("/api/reload", api_reload)
    a.router.add_get("/api/goto", api_goto)
    a.router.add_post("/api/goto", api_goto)
    a.router.add_get("/api/notify", api_notify)
    a.router.add_post("/api/notify", api_notify)
    a.router.add_post("/api/panel/launcher", api_panel_launcher)
    a.router.add_post("/api/panel/launcher/version", api_panel_launcher_version)
    a.router.add_get("/icon", icon_handler)
    a.router.add_get("/fonts/{name}", font_handler)
    a.router.add_get("/appicon/{size}.png", appicon_handler)
    a.router.add_get("/favicon.ico", favicon_handler)
    a.router.add_get("/manifest.webmanifest", manifest_handler)
    a.router.add_get("/loxlib", loxlib_handler)
    a.router.add_get("/api/loxicons", loxicons_handler)
    a.router.add_get("/cover", cover_handler)
    a.router.add_get("/mjpeg", mjpeg_handler)
    a.router.add_get("/ws", ws_handler)
    a.router.add_get("/api/admin/status", api_admin_status)
    a.router.add_post("/api/admin/login", api_admin_login)
    a.router.add_post("/api/admin/logout", api_admin_logout)
    a.router.add_post("/api/admin/password", api_admin_password)
    a.on_startup.append(on_startup)
    a.on_shutdown.append(on_shutdown)
    a.on_cleanup.append(on_cleanup)
    # kurze Gnadenfrist fuer laufende Anfragen, dann beenden (Docker gibt 10 s)
    # Kein Zugriffsprotokoll: jede Anfrage (Symbole, Healthcheck, Geraete-Abfrage
    # alle 6 s) waere eine Logzeile - ueber 90 % des Logs, ohne Nutzen.
    web.run_app(a, host="0.0.0.0", port=args.port, shutdown_timeout=3, access_log=None)


# Bausteinfamilien (bausteine/) bekommen Konstanten und Helfer dieses Moduls
_bausteine_einrichten(globals())


if __name__ == "__main__":
    main()
