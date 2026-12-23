"""0.21.24: Gekoppelter Lautsprecher, der die Kopplungsabfrage mit 200 beantwortet (Firmware 17.3). Nachgebauter Audioserver auf 127.0.0.1.
Aufruf im Repo: docker run --rm -v "$PWD/config/app/bin:/app/bin:ro" -v "$PWD/qa/archiv:/t:ro" lpdev:local python /t/test_0224_audioserver.py"""
import asyncio
import json
import logging
import sys
from types import SimpleNamespace as N
sys.path.insert(0, "/app/bin")
import webvisu  # noqa: F401  (Importreihenfolge wie im Betrieb)
from aiohttp import web
from app import App
from audioserver_events import AudioEventClient
from cryptography.hazmat.primitives.asymmetric import rsa
import bausteine.audio as b

KEY = rsa.generate_private_key(public_exponent=65537, key_size=1024).public_key().public_numbers()
bad = 0

def pruef(name, ok, info=""):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else info)

class Server:
    """gekoppelt: Befehl ohne Anmeldung -> Verbindung zu; Ereignis erst nach der Anmeldung."""
    def __init__(self, master, typ=2):
        self.master, self.typ, self.befehle, self.zu, self.auth, self.sh, self.stumm = master, typ, [], 0, 0, False, False
    def event(self):
        return json.dumps({"audio_event": [{"playerid": 1, "name": "Z", "title": "", "artist": "", "album": "", "station": "Sender", "coverurl": "", "mode": "stop", "audiotype": self.typ,
                                            "volume": 10, "plrepeat": 0, "plshuffle": self.sh, "power": "on"}]})
    async def alles(self, r):
        return web.json_response({"configall_result": [{"hostname": "x", **({"master": self.master} if self.master is not None else {})}]})
    async def ws(self, r):
        w = web.WebSocketResponse(protocols=("remotecontrol",)); await w.prepare(r); an = not self.master
        await w.send_str("LWSS V 17.3.11.23 | ~API:1.6~ | Session-Token: abc")
        if an: await w.send_str(self.event())
        async for m in w:
            c = m.data
            if c == "audio/cfg/getkey": await w.send_str(json.dumps({"getkey_result": [{"exp": 65537, "pubkey": f"{KEY.n:X}"}]})); continue
            if c.startswith("secure/authenticate/"): an = True; self.auth += 1; await w.send_str(json.dumps({"authenticate_result": "authentication successful"})); await w.send_str(self.event()); continue
            if not an: self.zu += 1; await w.close(); break
            self.befehle.append(c)
            if "getroomfavs" in c: await w.send_str(json.dumps({"getroomfavs_result": [{"id": 1, "items": [{"slot": 1, "id": 1, "name": "Favorit A"}]}], "command": c}))
            elif self.stumm: pass
            elif c in ("audio/1/shuffle/enable", "audio/1/shuffle/disable"): self.sh = c.endswith("enable"); await w.send_str(json.dumps({"shuffle_result": {"shuffle": self.sh}, "command": c})); await w.send_str(self.event())
            elif c.startswith("audio/1/repeat/"): await w.send_str(json.dumps({"repeat_result": {"repeat": int(c[-1])}, "command": c}))
            else: await w.send_str(json.dumps({"error": "unknown command", "command": c}))
        return w

async def warte(f, s=4):
    for _ in range(int(s * 20)):
        if f(): return True
        await asyncio.sleep(.05)
    return False

async def lauf(master, port, typ=2):
    s = Server(master, typ); a = web.Application(); a.router.add_get("/audio/cfg/all", s.alles); a.router.add_get("/", s.ws); r = web.AppRunner(a); await r.setup(); await web.TCPSite(r, "127.0.0.1", port).start()
    cl = AudioEventClient("127.0.0.1", port, user="u", token_provider=lambda: "jwt", neu_versuch_s=.3); t = asyncio.create_task(cl.run(lambda: None))
    await warte(lambda: cl._ws is not None and (cl.authed or cl.paired is False) and cl.now); await cl.request_favs(1); await asyncio.sleep(.4)
    return s, cl, t, r

async def main():
    s, cl, t, r = await lauf("504F94000000", 7191)
    pruef("Gekoppelt trotz Antwort 200: erkannt und angemeldet", cl.paired is True and cl.authed and s.auth == 1, (cl.paired, cl.authed, s.auth))
    pruef("Kein Befehl ohne Anmeldung, Verbindung bleibt", s.zu == 0, s.zu)
    pruef("Sender schon nach dem Verbinden bekannt", (cl.now.get(1) or {}).get("album") == "Sender", cl.now)
    pruef("Favoriten kommen an", [f["name"] for f in cl.favs.get(1, [])] == ["Favorit A"], cl.favs)
    ok = await cl.player_cmd(1, "shuffle/1"); await asyncio.sleep(.1); pruef("Zufall ein (shuffle/enable), bestaetigt", ok and s.sh and cl.now[1]["shuffle"] is True, s.befehle)
    ok = await cl.player_cmd(1, "shuffle/0"); await asyncio.sleep(.1); pruef("Zufall aus (shuffle/disable)", ok and not s.sh, s.befehle)
    pruef("Wiederholen", await cl.player_cmd(1, "repeat/3") and s.befehle[-1] == "audio/1/repeat/3", s.befehle)
    pruef("Ablehnung des Audioservers ist ein Fehler", await cl.player_cmd(1, "quatsch") is False)
    s.stumm = True; pruef("Keine Antwort: kein Fehlalarm, haengt nicht", await asyncio.wait_for(cl.player_cmd(1, "repeat/0"), 5) is True)
    await cl.close(); await asyncio.sleep(.1); pruef("Getrennt: Tasten werden nicht angeboten", not cl.can_send()); t.cancel(); await r.cleanup()
    for m, p in ((None, 7192), ("", 7193)):
        s, cl, t, r = await lauf(m, p); pruef(f"Nachbau ohne Miniserver ({m!r}): weiter ohne Anmeldung", cl.paired is False and s.auth == 0 and cl.can_send() and bool(cl.favs.get(1)), (cl.paired, s.auth)); await cl.close(); t.cancel(); await r.cleanup()
    # Oberflaeche: Radio hat keine Titelliste, Gen. 2 kennt kein Ein/Aus
    def modi(typ, art=None):
        c = {"type": typ, "uuidAction": "u", "states": {"power": "w", "shuffle": "s", "repeat": "r"}, "details": {"playerid": 1, "server": "s"}}
        st = {"w": 1, "s": 0, "r": 0}; x = N(states=st, mediaservers={"s": "h:1"}, audio_clients={"h": N(now={1: {"shuffle": False, "repeat": 0, "power": "on", "audiotype": art}}, can_send=lambda: True)})
        x._state = lambda c, n: st.get(c["states"].get(n)); return set(b._audio_modes(x, c))
    pruef("Radio: kein Zufall/Wiederholen, kein Ein/Aus", modi("AudioZoneV2", 1) == set(), modi("AudioZoneV2", 1))
    pruef("Playlist/unbekannt: Zufall und Wiederholen", modi("AudioZoneV2", 2) == modi("AudioZoneV2") == {"shuffle", "repeat"}, modi("AudioZoneV2", 2))
    pruef("Gen. 1 unveraendert", modi("AudioZone") == {"shuffle", "repeat", "power"}, modi("AudioZone"))
    pruef("Alle aus: Gen. 2 wird pausiert", App._CENTRAL_ACT["off"] == {"AudioZone": "off", "AudioZoneV2": "pause"}, App._CENTRAL_ACT["off"])

async def cover():
    import aiohttp, app as am
    async def bild(r):
        w = web.StreamResponse(headers={"Content-Type": "image/png"}); await w.prepare(r)
        for i in range(int(r.query["n"])): await w.write(b"x" * 1000); await asyncio.sleep(.02)
        return w
    a = web.Application(); a.router.add_get("/", bild); r = web.AppRunner(a); await r.setup(); await web.TCPSite(r, "127.0.0.1", 7194).start()
    async with aiohttp.ClientSession() as s:
        x = N(icon_session=s); hole = lambda n: App.fetch_cover(x, f"http://127.0.0.1:7194/?n={n}")
        res = await hole(8); pruef("Cover in Stuecken kommt vollstaendig an", res is not None and len(res[0]) == 8000, res and len(res[0]))
        alt, am._COVER_MAX_BYTES = am._COVER_MAX_BYTES, 3000; pruef("Zu grosses Bild wird weiter abgelehnt", await hole(8) is None); pruef("Genau an der Grenze geht", len((await hole(3) or [b""])[0]) == 3000); am._COVER_MAX_BYTES = alt
    await r.cleanup()

logging.disable(logging.CRITICAL); asyncio.run(main()); asyncio.run(cover()); sys.exit(1 if bad else 0)
