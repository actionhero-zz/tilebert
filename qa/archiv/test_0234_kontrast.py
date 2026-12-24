"""0.21.34: Signalfarben als Schrift auf allen Karten und Kacheln der drei Vorlagen.
Aufruf im Repo: PYTHONDONTWRITEBYTECODE=1 python3 qa/archiv/test_0234_kontrast.py"""
import pathlib
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "config/app/bin"))
from theme_colors import DESIGN_PRESETS, design_vars, kontrast, ueber

schlecht = []
for name, c in DESIGN_PRESETS.items():
    v = design_vars({"preset": name})
    karten = [c[f"face{i}"] for i in "12345N"]
    for tok, ton, p in (("--good-txt", "#52b881", .16), ("--crit-txt", "#e26b5f", .16), ("--warn-txt", "#d6a24a", .18)):
        for grund in [*karten, c["tile"], *(ueber(ton, k, p) for k in karten)]:   # getoente Kachel: Ton liegt auf der Karte
            k = kontrast(v[tok], grund)
            if k < 4.5:
                schlecht.append((name, tok, grund, round(k, 2)))
    # Dashboard: Grund ist der Rahmen, auch mit getoenter Kachel darauf
    for tok, ton, p in (("--sv-good-txt", "#52b881", .16), ("--sv-crit-txt", "#e26b5f", .16), ("--sv-warn-txt", "#d6a24a", .18)):
        k = min(kontrast(v[tok], c["bezel"]), kontrast(v[tok], ueber(ton, c["bezel"], p)))
        if k < 4.5:
            schlecht.append((name, tok, round(k, 2)))
    k = min(kontrast(v["--glow"], c["tile"]), kontrast(v["--glow"], v["--on-glow"]))
    if k < 3:
        schlecht.append((name, "Taste an", round(k, 2)))
assert not schlecht, schlecht
print("ok")
