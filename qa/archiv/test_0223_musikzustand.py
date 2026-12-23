"""0.21.23: "Aus" nur bei ausgeschalteter Zone. Aufruf im Repo: docker run --rm -v "$PWD/config/app/bin:/app/bin:ro" -v "$PWD/qa/archiv:/t:ro" lpdev:local python /t/test_0223_musikzustand.py"""
import sys
from types import SimpleNamespace as N
sys.path.insert(0, "/app/bin")
import webvisu  # noqa: F401  (Importreihenfolge wie im Betrieb)
import bausteine.audio as b
import dienste.audio as d
import seiten.tabs, seiten.zentral as z

def zone(play=None, power=None, sm=None, senden=True, typ="AudioZoneV2", sec=False):
    st = {k: v for k, v in (("p", play), ("w", power)) if v is not None}
    c = {"type": typ, "name": "Zentral", "uuidAction": "u", "isSecured": sec, "states": {"playState": "p", "power": "w"}, "details": {"playerid": 1, "server": "s"}}
    cl = N(now={1: sm} if sm else {}, can_send=lambda: senden)
    a = N(states=st, controls={"u": c}, rooms={}, mediaservers={"s": "h:7091"}, audio_clients={"h": cl}, _cover_cache={}, _cover_pending=set())
    a._state = lambda c, n: st.get((c.get("states") or {}).get(n)); a._text = lambda c, n: str(a._state(c, n) or "")
    return a, c

AN, AUS = {"power": "on", "playing": False}, {"power": "off", "playing": False}
for play, power, sm, soll in ((2, 1, None, "Spielt"), (0, 1, None, "Gestoppt"), (0, 0, None, "Aus"), (1, 1, None, "Pause"), (1, 0, None, "Aus"), (1, None, None, "Pause"),
                              (0, None, None, "Aus"), (None, None, None, "Aus"), (0, None, AN, "Gestoppt"), (0, None, AUS, "Aus"), (0, 0, AN, "Aus"), (0, 1, AUS, "Gestoppt"),
                              (0, 1.0, None, "Gestoppt"), (0, 0.0, None, "Aus"), (0, 1, {"power": "on", "playing": True}, "Spielt")):
    a, c = zone(play, power, sm); assert d._audio_wort(a, c) == soll, (play, power, sm, d._audio_wort(a, c))
    it = {}; b.kachel_audiozonev2(a, "u", c, it, "AudioZoneV2"); assert it["sublabel"] == soll
    v = b.detail_audiozonev2(a, "u", c, "AudioZoneV2", {}, None, None); assert [x for x in v["blocks"] if x["k"] == "title"][0]["text"] == soll
    assert it["on"] is (soll == "Spielt")
# Ein/Aus-Taste direkt nach dem Neustart (Audioserver hat noch nichts gemeldet), passend zum Wort
P = lambda *x, **k: b._audio_modes(*zone(*x, **k)).get("power")
assert P(0, 1)["cmd"]["cmd"] == "off" and P(0, 0)["cmd"]["cmd"] == "on"
assert P(0, 0, AN)["on"] is False and P(0) is None
assert b._audio_modes(*zone(0, 1, senden=False)) == {} and b._audio_modes(*zone(0, 1, sec=True)) == {}
assert set(b._audio_modes(*zone(0, 1))) == {"power"}
# Gen. 1
for play, power, soll in ((0, 1, "Gestoppt"), (0, 0, "Aus"), (2, 1, "Spielt")):
    assert d._audio_wort(*zone(play, power, typ="AudioZone")) == soll
assert z._central_sum("CentralAudioZone", 0, 2) == "Nichts spielt" and z._central_sum("CentralAudioZone", 1, 2) == "1 spielt"
print("PASS Musikzustand")
