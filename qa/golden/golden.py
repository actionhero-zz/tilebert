"""Golden-Master der Ansichten: rendert alle Tabs, Raeume, Kategorien und
Bausteine des Simulators ueber den Panel-WebSocket und vergleicht mit einem
gespeicherten Stand. Sicherheitsnetz fuer Umbauten (gleiche Ausgabe = gleiches
Verhalten).

  python3 golden.py save  <url> <datei>   # Stand speichern (laeuft 2x, merkt fluechtige Felder)
  python3 golden.py check <url> <datei>   # mit gespeichertem Stand vergleichen

url z.B. http://127.0.0.1:8100 (lpsim). Laeuft mit aiohttp (z.B. im lpsim-Container)."""
import asyncio
import json
import sys

import aiohttp

PANEL = ""          # Standardprofil


async def routes(s, url):
    async with s.get(url + "/api/meta") as r:
        m = await r.json()
    out = [{"view": "tab", "tab": t} for t in ("favoriten", "zentral", "raeume", "kategorien")]
    out += [{"view": "group", "kind": "room", "id": x["uuid"]} for x in m["rooms"]]
    out += [{"view": "group", "kind": "cat", "id": x["uuid"]} for x in m["cats"]]
    out += [{"view": "control", "id": x["uuid"]} for x in sorted(m["controls"], key=lambda c: c["uuid"])]
    return out


def key(r):
    return r["view"] + ":" + (r.get("kind") or "") + ":" + (r.get("tab") or r.get("id") or "")


async def run(url):
    res = {}
    async with aiohttp.ClientSession() as s:
        rs = await routes(s, url)
        async with s.ws_connect(url.replace("http", "ws", 1) + "/ws?panel=" + PANEL, heartbeat=20) as ws:
            # Startnachrichten abwarten
            try:
                while True:
                    await asyncio.wait_for(ws.receive(), 1.5)
            except asyncio.TimeoutError:
                pass
            for r in rs:
                await ws.send_str(json.dumps({"t": "nav", "route": r}))
                got = None
                try:
                    while got is None:
                        msg = await asyncio.wait_for(ws.receive(), 4)
                        if msg.type != aiohttp.WSMsgType.TEXT:
                            continue
                        d = json.loads(msg.data)
                        rr = d.get("route") or {}
                        if d.get("t") == "view" and rr.get("view") == r["view"] and \
                                (rr.get("tab") or rr.get("id")) == (r.get("tab") or r.get("id")):
                            got = d
                except asyncio.TimeoutError:
                    got = {"_timeout": True}
                    print("Zeitlimit:", key(r), file=sys.stderr)
                res[key(r)] = got
    return res


def flat(o, p="", out=None):
    out = {} if out is None else out
    if isinstance(o, dict):
        for k, v in o.items():
            flat(v, p + "/" + str(k), out)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            flat(v, p + "/" + str(i), out)
    else:
        out[p] = o
    return out


def diff(a, b, skip):
    fa, fb = flat(a), flat(b)
    return sorted(k for k in set(fa) | set(fb) if k not in skip and fa.get(k, "<fehlt>") != fb.get(k, "<fehlt>"))


async def main():
    mode, url, fn = sys.argv[1:4]
    if mode == "save":
        # mehrere Laeufe mit Abstand: was sich dabei aendert (Simulator-Werte
        # wie Leistung, Laufzeit), ist fluechtig und wird beim Vergleich ignoriert
        a = await run(url)
        vol = set()
        for _ in range(3):
            await asyncio.sleep(15)
            vol |= set(diff(a, await run(url), set()))
        vol = sorted(vol)
        json.dump({"views": a, "volatile": vol}, open(fn, "w"), ensure_ascii=False, indent=0, sort_keys=True)
        print(f"gespeichert: {len(a)} Ansichten, {len(vol)} fluechtige Felder")
        return
    ref = json.load(open(fn))
    cur = await run(url)
    d = diff(ref["views"], cur, set(ref["volatile"]))
    for k in d[:80]:
        fa, fb = flat(ref["views"]), flat(cur)
        print(f"{k}: {str(fa.get(k, '<fehlt>'))[:70]!r} -> {str(fb.get(k, '<fehlt>'))[:70]!r}")
    print(f"{len(cur)} Ansichten, {len(d)} Abweichungen")
    sys.exit(1 if d else 0)

asyncio.run(main())
