"""0.21.26: Gemeinsame Lautstaerke ohne Musikstart. Aufruf im Repo: docker run --rm -v "$PWD/config/app/bin:/app/bin:ro" -v "$PWD/qa/archiv:/t:ro" lpdev:local python /t/test_0226_zentral_regeln.py"""
import asyncio
import sys
from types import SimpleNamespace as N
sys.path.insert(0, "/app/bin")
import webvisu  # noqa: F401  (Importreihenfolge wie im Betrieb)
import dienste.audio as d
import seiten.zentral as z
from app import App

def lauf(zonen, action, fehler=(), sperre=()):   # zonen: (typ, spielt, lautstaerke)
    st, ct = {}, {}
    for i, (typ, sp, v) in enumerate(zonen):
        ct[f"z{i}"] = {"type": typ, "uuidAction": f"a{i}", "states": {"playState": f"p{i}", "volume": f"v{i}"}, "details": {}}
        st[f"p{i}"], st[f"v{i}"] = (2 if sp else 0), v
    ct["g"] = {"type": "CentralAudioZone", "details": {"controls": [{"uuid": u} for u in list(ct)]}}
    raus = []
    a = App.__new__(App); a.controls, a.states, a.mediaservers, a.audio_clients, a._vol_ziel = ct, st, {}, {}, {}
    a._state = lambda c, n: st.get((c.get("states") or {}).get(n)); a._sperre_text = lambda u: "zu" if u in sperre else None; a.client = object()
    async def senden(u, c, pin=None): raus.append((u, c)); return None if len(raus) in fehler else "200"
    a._command_senden = senden
    import app as am
    am.miniserver._spot_command_ok = lambda *x: True
    am.seiten.ansicht._resolve_control_by_action = lambda s, u: next((c for c in ct.values() if c.get("uuidAction") == u), {})
    am._UUID_CMD_RE = N(match=lambda x: True)
    for u, x in action: asyncio.run(z._central_do(a, "g", x) if u == "g" else a.command(u, x))
    return raus

V = "AudioZoneV2"
G = lambda *x: [("g", y) for y in x]
assert lauf([(V, 1, 20), (V, 0, 40)], G("vol/5")) == [("a0", "volume/25")], "stehende Zone wird nie angesprochen"
assert lauf([(V, 0, 20), (V, 0, 40)], G("vol/5")) == [], "spielt nichts, startet auch nichts"
assert lauf([(V, 1, 20), ("AudioZone", 1, 40), ("MediaClient", 1, 5)], G("vol/-5")) == [("a0", "volume/15"), ("a1", "volume/35")]
assert lauf([(V, 1, 5), (V, 1, 40)], G("vol/-40", "vol/20")) == [("a0", "volume/0"), ("a1", "volume/35"), ("a0", "volume/20"), ("a1", "volume/55")], "Verhaeltnis bleibt an der Grenze"
assert lauf([(V, 1, 98), (V, 1, 3)], G("vol/5")) == [("a0", "volume/100"), ("a1", "volume/5")]
assert lauf([(V, 1, 100), (V, 1, 3)], G("vol/5")) == [("a1", "volume/8")], "Zone am Anschlag haelt die anderen nicht auf"
assert lauf([(V, 1, 28)], [("g", "vol/5"), ("a0", "__vol/-5"), ("a0", "__vol/-5"), ("a0", "__vol/-5"), ("g", "vol/5")])[-1] == ("a0", "volume/23"), "Zone und Zentral rechnen gemeinsam"
assert lauf([(V, 1, 28)], [("a0", "volume/60"), ("a0", "__vol/5")]) == [("a0", "volume/60"), ("a0", "volume/65")], "zweites Panel wird nicht ueberschrieben"
assert lauf([(V, 1, 28)], G("vol/5", "vol/5"), fehler=(1,)) == [("a0", "volume/33"), ("a0", "volume/33")], "gescheitertes Ziel zaehlt nicht"
assert lauf([(V, 1, 20), (V, 1, 40)], G("vol/5"), sperre=("a0",)) == [("a1", "volume/45")], "gesperrte Zone bleibt aussen vor"
assert lauf([(V, 0, 20)], [("a0", "volume/50"), ("a0", "__vol/5")]) == []
for quatsch in ("vol/", "vol/x", "vol/1000", "vol/5/6"): assert lauf([(V, 1, 20)], G(quatsch)) == [], quatsch
import miniserver
s = N(controls={"z": {"isSecured": True, "uuidAction": "a0"}}, _sec_memo=(None, []), _CENTRAL_DIRECT=App._CENTRAL_DIRECT)
assert miniserver.needs_pin(s, "a0", "__vol/5") is True, "gesicherte Zone verlangt die PIN"
print("PASS Zentral Audio")
