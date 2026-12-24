"""0.21.33: PIN-Sperre und fehlende Antwort. Aufruf im Repo: docker run --rm -v "$PWD/config/app/bin:/app/bin:ro" -v "$PWD/qa/archiv:/t:ro" lpdev:local python /t/test_0233_pin.py"""
import asyncio
import sys
import types
sys.path.insert(0, "/app/bin")
import webvisu  # noqa: F401  (Importreihenfolge wie im Betrieb)
import miniserver as m

app = types.SimpleNamespace(_pin_fail={}, user="u", controls={}, _sperre_text=lambda u: "")
antwort = {"ios": None}


async def jdev(app, path, renew=True):
    return ("200", {"key": "00", "salt": "s", "hashAlg": "SHA256"}) if "getvisusalt" in path else (antwort["ios"], None)
m._ms_jdev, m.not_permitted = jdev, lambda *a: False


async def lauf(n):
    return [await m._secured_command(app, "x", "on", "1") for _ in range(n)]
# keine Antwort zaehlt nicht als falsche PIN
assert asyncio.run(lauf(8)) == [None] * 8 and m.pin_sperre(app, "x") == 0 and not app._pin_fail
# falsche PIN zaehlt, ab fuenf Versuchen Sperre mit Restzeit
antwort["ios"] = "500"
assert asyncio.run(lauf(4)) == ["500"] * 4 and m.pin_sperre(app, "x") == 0
assert asyncio.run(lauf(1)) == ["500"] and m.pin_sperre(app, "x") == 1
assert asyncio.run(lauf(1)) == ["423"]
# richtige PIN nach Ablauf hebt den Zaehler auf
app._pin_fail["x"] = (5, 0.0); antwort["ios"] = "200"
assert asyncio.run(lauf(1)) == ["200"] and "x" not in app._pin_fail
# Sammelbefehl: Sperre eines Mitglieds zaehlt fuer die Zentrale
app.controls = {"z": {"details": {"controls": [{"uuid": "m1"}, {"uuid": "weg"}]}}, "m1": {"uuidAction": "a1"}}
app._pin_fail["a1"] = (6, m.time.monotonic() + 90)
assert m.pin_sperre(app, "z") == 0 and m.pin_sperre(app, "z", "__central/off") == 2
print("ok")
