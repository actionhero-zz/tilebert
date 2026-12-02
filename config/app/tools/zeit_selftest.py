#!/usr/bin/env python3
"""Selbsttest der Miniserver-Zeitbasis: der Zustand (mszeit._MS_OFF/_IRC_BASE) kommt bei
allen Lesern an, die Kalibrierung lernt die Basis. Regression aus dem Umbau 1.2/1.5j:
Lesen ueber W lieferte eine veraltete Kopie, global in miniserver einen NameError.

Start:  python tools/zeit_selftest.py        (aus config/app/, Exit-Code 0 = alles ok)
"""
from __future__ import annotations

import inspect
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))

import gemeinsam  # noqa: E402
import miniserver  # noqa: E402
import mszeit  # noqa: E402
import webvisu  # noqa: E402,F401  (laedt alle Module wie im Betrieb)
from bausteine import klima  # noqa: E402

ok = True


def check(name: str, cond, info="") -> None:
    global ok
    ok &= bool(cond)
    print(("  ok   " if cond else "  FEHL ") + name, info)


class _App:
    pass


def main() -> int:
    print("Miniserver-Zeitbasis: Selbsttest")
    check("1 Start: _MS_OFF unbekannt", mszeit._MS_OFF is None)
    mszeit._ms_set_time("2026-12-02 13:01:36 +02:00:00")
    check("2 _ms_set_time setzt mszeit._MS_OFF", mszeit._MS_OFF == 7200, mszeit._MS_OFF)
    check("3 Leser zur Laufzeit (wie ws.ms_off) sehen 7200", (lambda: mszeit._MS_OFF)() == 7200)
    fns = [n for n, f in vars(klima).items() if inspect.isfunction(f) and "mszeit._IRC_BASE" in inspect.getsource(f)]
    check("4 klima liest die Basis aus mszeit", fns == ["_irc_end_dt"], fns)

    app = _App()
    app.host, app._irc_cal = "test", {}
    sent = time.time() - 5
    loc, utc = mszeit._s2009_local(sent), int(sent) - gemeinsam._EPOCH_2009
    app._irc_cal["su"] = ("u", 1, 3600, sent, True)
    mszeit._irc_base_set("utc")
    saved = miniserver._irc_base_store
    miniserver._irc_base_store = lambda h, b: None      # keine Datei schreiben
    try:
        miniserver._irc_cal_check(app, "su", [{"start": loc}])
        check("5 Kalibrierung ohne NameError", True)
    except NameError as err:
        check("5 Kalibrierung ohne NameError", False, err)
    finally:
        miniserver._irc_base_store = saved
    want = "local" if loc != utc else "utc"
    check("6 Basis gelernt", mszeit._IRC_BASE == want, (mszeit._IRC_BASE, loc - utc))
    print("\nALLES OK" if ok else "\nFEHLER")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
