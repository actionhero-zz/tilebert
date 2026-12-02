"""Zeitbasis des Miniservers: UTC-Abstand (_MS_OFF, aus dem State miniserverTime) und die
gelernte IRCv2-Basis (_IRC_BASE, je Miniserver in ms_state.json). Zustand NUR hier; andere
Module lesen ihn zur Laufzeit als mszeit._MS_OFF / mszeit._IRC_BASE (nie per from-Import,
sonst bleibt eine veraltete Kopie)."""
from __future__ import annotations

import calendar
import json
import time
from datetime import datetime, timedelta

from gemeinsam import _EPOCH_2009, _IRC_BASE_DEFAULT, _MSTIME_RE, log
from konfig import MS_STATE_FILE

_MS_OFF: int | None = None        # UTC-Abstand des Miniservers in s (None = unbekannt)
_IRC_BASE = _IRC_BASE_DEFAULT


def _container_off(ts: float | None = None) -> int:
    t = time.time() if ts is None else ts
    return calendar.timegm(time.localtime(t)) - int(t)


def _ms_state() -> dict:
    try:
        d = json.loads(MS_STATE_FILE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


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


def _irc_base_load(host: str) -> None:
    """Gemerkte IRCv2-Zeitbasis fuer diesen Miniserver uebernehmen (sonst Startwert)."""
    global _IRC_BASE
    b = (_ms_state().get("irc_base") or {}).get(str(host or "")) if host else None
    _IRC_BASE = b if b in ("utc", "local") else _IRC_BASE_DEFAULT


def _irc_base_set(base: str) -> None:
    """Gelernte IRCv2-Basis setzen (aus der Kalibrierung in miniserver)."""
    global _IRC_BASE
    _IRC_BASE = base
