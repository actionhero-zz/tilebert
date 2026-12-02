"""Bausteine der Visu: je Familie ein Modul, das seine Kachel-Funktionen eintraegt.

- @kachel("Typ", ..., rang=n)        Kachel fuer genau diese Typen
- @kachel_wenn(bedingung, rang=n)    Kachel fuer alle Typen, auf die bedingung(t) zutrifft
                                     (z. B. SWITCHY, Praefix "Central")
- @detail("Typ", ..., rang=n)        Detailseite fuer genau diese Typen
- @detail_wenn(bedingung, rang=n)    Detailseite fuer alle Typen, auf die bedingung(t) zutrifft

Eine Kachel-Funktion fn(app, uuid, c, it, t) ergaenzt das Kachel-Dict it (on,
sublabel, icon, nav, cmd ...). Kopf (Name, Raum, Farbe) vorher und Fuss (Status-
Seite, Sperre, Kategorie-Ampel, Kachel-Optionen) nachher baut weiter
_control_item_build in seiten/ansicht.py.

Eine Detail-Funktion fn(app, uuid, c, t, route, tab, reihe) liefert die ganze
Ansicht ({"t": "view", ...}); route ist die Route der Seite, tab der gewaehlte
Reiter, reihe die gemerkte Reihenfolge. Was davor und danach passiert (Verlauf,
Sperre, verknuepfte Objekte), macht weiter _view_control in seiten/ansicht.py.

rang = Position in der frueheren if/elif-Kette (Kacheln und Details getrennt gezaehlt): Trifft mehr als ein Eintrag zu,
gewinnt der kleinste Rang (erster Treffer wie vorher).

Familien importieren Konstanten und Helfer direkt (gemeinsam, konfig, mszeit ...) und
andere Themen als Modul (z. B. seiten.ansicht, dienste.geraete), nie webvisu (laeuft
als __main__).

Neue Typen bekommen ihre Funktion in der passenden Familie.
Familien: licht, beschattung, klima, schalten, intercom, audio, werte, sicherheit,
wecker, energie, garten, wellness, zentral."""
from __future__ import annotations

from collections.abc import Callable

_EINTRAEGE: list[tuple[int, Callable[[str], bool], Callable]] = []
_CACHE: dict = {}
_DETAILS: list[tuple[int, Callable[[str], bool], Callable]] = []
_DCACHE: dict = {}


def kachel(*typen: str, rang: int) -> Callable:
    """Kachel-Funktion fuer genau diese Typen eintragen."""
    ts = frozenset(typen)
    return kachel_wenn(lambda t: t in ts, rang=rang)


def kachel_wenn(bedingung: Callable[[str], bool], *, rang: int) -> Callable:
    """Kachel-Funktion fuer alle Typen eintragen, auf die bedingung(t) zutrifft."""
    def deko(fn: Callable) -> Callable:
        if any(r == rang for r, _, _ in _EINTRAEGE):
            raise RuntimeError(f"Kachel-Rang {rang} doppelt ({fn.__module__}.{fn.__name__})")
        _EINTRAEGE.append((rang, bedingung, fn))
        _EINTRAEGE.sort(key=lambda e: e[0])
        _CACHE.clear()
        return fn
    return deko


def kachel_fuer(t: str | None) -> Callable | None:
    """Kachel-Funktion fuer den Typ t (None = keine eigene Kachel)."""
    if t not in _CACHE:
        _CACHE[t] = next((fn for _, bed, fn in _EINTRAEGE if bed(t)), None)
    return _CACHE[t]


def detail(*typen: str, rang: int) -> Callable:
    """Detail-Funktion fuer genau diese Typen eintragen."""
    ts = frozenset(typen)
    return detail_wenn(lambda t: t in ts, rang=rang)


def detail_wenn(bedingung: Callable[[str], bool], *, rang: int) -> Callable:
    """Detail-Funktion fuer alle Typen eintragen, auf die bedingung(t) zutrifft."""
    def deko(fn: Callable) -> Callable:
        if any(r == rang for r, _, _ in _DETAILS):
            raise RuntimeError(f"Detail-Rang {rang} doppelt ({fn.__module__}.{fn.__name__})")
        _DETAILS.append((rang, bedingung, fn))
        _DETAILS.sort(key=lambda e: e[0])
        _DCACHE.clear()
        return fn
    return deko


def detail_fuer(t: str | None) -> Callable | None:
    """Detail-Funktion fuer den Typ t (None = Standardseite)."""
    if t not in _DCACHE:
        _DCACHE[t] = next((fn for _, bed, fn in _DETAILS if bed(t)), None)
    return _DCACHE[t]


# Familien laden (tragen sich beim Import ein)
from . import (audio, beschattung, energie, garten, intercom, klima, licht,  # noqa: E402,F401
               schalten, sicherheit, wecker, wellness, werte, zentral)
