"""Bausteine der Visu: je Familie ein Modul, das seine Kachel-Funktionen eintraegt.

- @kachel("Typ", ..., rang=n)        Kachel fuer genau diese Typen
- @kachel_wenn(bedingung, rang=n)    Kachel fuer alle Typen, auf die bedingung(t) zutrifft
                                     (z. B. SWITCHY, Praefix "Central")

Eine Kachel-Funktion fn(app, uuid, c, it, t) ergaenzt das Kachel-Dict it (on,
sublabel, icon, nav, cmd ...). Kopf (Name, Raum, Farbe) vorher und Fuss (Status-
Seite, Sperre, Kategorie-Ampel, Kachel-Optionen) nachher baut weiter
App._control_item_build in webvisu.py.

rang = Position in der frueheren if/elif-Kette: Trifft mehr als ein Eintrag zu,
gewinnt der kleinste Rang (erster Treffer wie vorher).

W: die Modulnamen von webvisu (Konstanten wie SWITCHY, Helfer wie _clean). webvisu
ruft einrichten(globals()) einmal nach dem Laden auf; so brauchen die Familien
keinen Import von webvisu (das als __main__ laeuft).

Neue Typen bekommen ihre Funktion in der passenden Familie, nicht in webvisu.py.
Familien: licht, beschattung, klima, schalten, intercom, audio, werte, sicherheit,
wecker, energie, garten, wellness, zentral."""
from __future__ import annotations

import types
from collections.abc import Callable

W = types.SimpleNamespace()
_EINTRAEGE: list[tuple[int, Callable[[str], bool], Callable]] = []
_CACHE: dict = {}


def einrichten(namen: dict) -> None:
    """Modulnamen von webvisu bereitstellen (einmal beim Start)."""
    W.__dict__.update(namen)
    _CACHE.clear()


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


# Familien laden (tragen sich beim Import ein)
from . import (audio, beschattung, energie, garten, intercom, klima, licht,  # noqa: E402,F401
               schalten, sicherheit, wecker, wellness, werte, zentral)
