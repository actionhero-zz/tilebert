"""0.21.31: Texte der Listen. Aufruf im Repo: docker run --rm -v "$PWD/config/app/bin:/app/bin:ro" -v "$PWD/qa/archiv:/t:ro" lpdev:local python /t/test_0231_listentexte.py"""
import sys
sys.path.insert(0, "/app/bin")
import webvisu  # noqa: F401  (Importreihenfolge wie im Betrieb)
import adapters  # noqa: F401
import seiten.zentral as z
from app import App

a = App.__new__(App)
a.op_modes = {str(i): n for i, n in enumerate(["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag", "Feiertag", "Urlaub"])}
tage = lambda *x: a._alarm_repeat({"modes": list(x)})
assert tage(0, 1, 2, 3, 4) == "Mo–Fr", tage(0, 1, 2, 3, 4)
assert tage(7, 8, 0, 1, 2, 3, 4, 5, 6) == "Mo–So · Feiertag, Urlaub"
assert tage(7, 1, 3, 5) == "Di, Do, Sa · Feiertag"
assert tage(0, 2, 4, 5, 6) == "Mo, Mi, Fr–So" and tage(0, 1) == "Mo, Di" and tage(7) == "Feiertag"
assert tage(*range(7)) == "Täglich" and a._alarm_repeat({"daily": True}) == "Täglich" and tage() == ""

for name, raum, soll in (("Schiebetür - EG Wohnzimmer", "EG Wohnzimmer", "Schiebetür"), ("EG Bad · Tür", "EG Bad", "Tür"), ("EG Bad", "EG Bad", "EG Bad"),
                         ("Badfenster", "Bad", "Badfenster"), ("Fenster Bad", "Bad", "Fenster Bad"), ("Fenster", "", "Fenster"), ("Fenster Wohn-Bad", "Bad", "Fenster Wohn-Bad")):
    assert z._ohne_raum(name, raum) == soll, (name, z._ohne_raum(name, raum))

a.sperre_state = {"u": "s"}
for roh, soll in (('{"locked":2,"reason":"Gesperrt durch \'auto\'."}', "Gesperrt durch 'auto'"), ('{"locked":2,"reason":"Wartung"}', "Gesperrt durch die Logik: Wartung"), ('{"locked":1,"reason":""}', "Gesperrt über die Visualisierung")):
    a.states = {"s": roh}
    assert a._sperre_text("u") == soll, a._sperre_text("u")
print("ok")
