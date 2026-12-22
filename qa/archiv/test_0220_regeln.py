"""0.21.20: Regeln ohne Server. Aufruf im Repo: docker run --rm -v "$PWD/config/app/bin:/app/bin:ro" -v "$PWD/qa/archiv:/t:ro" lpdev:local python /t/test_0220_regeln.py"""
import sys, time
from types import SimpleNamespace as N
sys.path.insert(0, "/app/bin")
import webvisu  # noqa: F401  (Importreihenfolge wie im Betrieb)
import seiten.zentral as z
from app import App

def app(states, controls=None, **k):
    a = N(states=states, controls=controls or {}, rooms={}, **k)
    a._state = lambda c, n: states.get((c.get("states") or {}).get(n))
    a._num = lambda v, d=None: v if isinstance(v, (int, float)) else d
    a._ts_any = lambda v: App._ts_any(a, v)
    return a

# Abgleich: nur sicher Beendetes
f = lambda up, st: App.ereignis_abgleich(N(ms_up=up, states=st, sec_map={"s1": "A", "s2": "B"}, alarm_map={"w1": "W"}))
assert f(True, {"s1": 0, "s2": 1, "w1": 0}) == {"t": "evsync", "secOff": ["A"], "wakeOff": ["W"]}
assert f(True, {}) == {"t": "evsync", "secOff": [], "wakeOff": []}, "ohne Werte (Serverstart) nichts nennen"
assert f(False, {"s1": 0, "s2": 0, "w1": 0})["secOff"] == [], "Miniserver getrennt: nichts nennen"
# Fenster
W = {"states": {"windowStates": "w", "numOpen": "o", "numTilted": "t"}, "details": {"windows": [{"name": str(i)} for i in range(6)]}}
for roh, soll in (("1,1,1,1,1,1", (0, 0, 0)), ("1,4,1,2,1,1", (1, 1, 0)), ("32,32,32,32,32,32", (0, 0, 6)), ("0,0,0,0,0,0", (0, 0, 6)),
                  ("1,,1,4,1,1", (1, 0, 1)), ("1,-,1,4,x,1", (1, 0, 2)), ("1,4", (1, 0, 4)), ("9,8,16,1,1,1", (0, 0, 0)), ("1.0,4.0,1,1,1,1", (1, 0, 0))):
    a = app({"w": roh}); assert z._win_counts(a, W) == soll, (roh, z._win_counts(a, W))
assert z._fenster_bits(app({"w": "1,,1,4,1,1"}), W) == [1, None, 1, 4, 1, 1], "kein Wert rueckt vor"
assert z._win_counts(app({"o": 2, "t": 1}), W) == (2, 1, 0), "ohne windowStates zaehlen die Zaehler"
assert z._fenster_reihe(app({"w": "1,2,,4,1,1"}), W) == [3, 1, 2, 0, 4, 5]
# Sammelueberwachung: offene mit Etage, ohne Meldung mit
OG = {"type": "WindowMonitor", "name": "Fensterüberwachung OG", "states": {"windowStates": "og"}, "details": {"windows": [{"name": "Bad", "installPlace": "Bad"}, {"name": "Flur", "installPlace": "Flur"}, {"name": "Büro"}]}}
G = {"type": "WindowMonitor", "name": "Haus", "states": {"windowStates": "g"}, "details": {"windows": [{"name": "Fensterüberwachung OG"}, {"name": "Tür"}]}}
a = app({"og": "1,4,", "g": "4,1"}, {"og": OG, "g": G}); assert z._win_counts(a, G, "g") == (1, 0, 1), z._win_counts(a, G, "g")
# Beschattung
def jal(*pos):
    c = {str(i): {"states": {"position": f"p{i}"}} for i in range(len(pos))}
    return z._jal_summe(app({f"p{i}": p for i, p in enumerate(pos) if p is not None}, c), list(c))
for pos, soll in (((0, 0), "Alle offen"), ((1, 1), "Alle zu"), ((.99, 1), "Alle zu"), ((.1, .1), "Teilweise zu"), ((0, 1, 1), "1 von 3 offen"), ((1, .5, .5), "1 von 3 zu"), ((None, 1), "1 von 2 zu"), ((None, None), "Teilweise zu"), ((), "")):
    assert jal(*pos) == soll, (pos, jal(*pos))
print("PASS Regeln")
