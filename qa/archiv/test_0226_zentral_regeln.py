"""0.21.26: Gemeinsame Lautstaerke ohne Musikstart. Aufruf im Repo: docker run --rm -v "$PWD/config/app/bin:/app/bin:ro" -v "$PWD/qa/archiv:/t:ro" lpdev:local python /t/test_0226_zentral_regeln.py"""
import asyncio
import sys
from types import SimpleNamespace as N
sys.path.insert(0, "/app/bin")
import webvisu  # noqa: F401  (Importreihenfolge wie im Betrieb)
import dienste.audio as d
import seiten.zentral as z
from app import App

def lauf(zonen, action):   # zonen: (typ, spielt, ms-lautstaerke, audioserver-lautstaerke|None, direkt)
    st, ct, cl, ms = {}, {}, {}, {}
    for i, (typ, sp, v, sv, dr) in enumerate(zonen):
        ct[f"z{i}"] = {"type": typ, "uuidAction": f"a{i}", "states": {"playState": f"p{i}", "volume": f"v{i}"}, "details": {"playerid": i, "server": f"s{i}"}}
        st[f"p{i}"], st[f"v{i}"], ms[f"s{i}"] = (2 if sp else 0), v, f"h{i}:1"; cl[f"h{i}"] = N(now={i: {"volume": sv, "playing": sp}} if sv is not None else {}, can_send=lambda dr=dr: dr)
    ct["g"] = {"type": "CentralAudioZone", "details": {"controls": [{"uuid": u} for u in list(ct)]}}
    raus = []
    async def command(u, c, pin=None): raus.append((u, c)); return "200"
    a = N(controls=ct, states=st, mediaservers=ms, audio_clients=cl, _vol_ziel={}, _CENTRAL_ACT=App._CENTRAL_ACT, command=command)
    a._state = lambda c, n: st.get((c.get("states") or {}).get(n))
    for x in action: asyncio.run(z._central_do(a, "g", x))
    return raus

V = "AudioZoneV2"
assert lauf([(V, 1, 20, 20, True), (V, 0, 40, 30, True)], ["vol/5"]) == [("a0", "volume/25"), ("a1", "volume/35")], "stehende Zone: Wert des Audioservers"
assert lauf([(V, 1, 20, 20, True), (V, 0, 40, None, False)], ["vol/5"]) == [("a0", "volume/25")], "stehende Zone ohne direkten Kanal bleibt aus"
assert lauf([(V, 1, 20, 20, True), ("AudioZone", 0, 40, None, False), ("MediaClient", 0, 5, None, False)], ["vol/-5"]) == [("a0", "volume/15")]
assert lauf([(V, 1, 98, 98, True), (V, 1, 3, 3, True)], ["vol/5", "vol/-10"]) == [("a0", "volume/100"), ("a1", "volume/8"), ("a0", "volume/90"), ("a1", "volume/0")], "Grenzen, letztes Ziel zaehlt"
for quatsch in ("vol/", "vol/x", "vol/1000", "vol/5/6"): assert lauf([(V, 1, 20, 20, True)], [quatsch]) == [], quatsch
print("PASS Zentral Audio")
