"""Golden-Master: Sicherheitsnetz fuer Umbauten (gleiche Ausgabe = gleiches Verhalten).

Erfasst gegen den Simulator
  - je Profil die Startnachrichten des Panel-WebSockets (theme, saver, scale ...),
  - alle Tabs, Raeume, Kategorien und Bausteine als Ansicht (Profil "" und warn-test),
  - Detailseiten mit Parametern (tab, chart, range, entry), die die Ansichten selbst anbieten,
  - einen Vertragstest der GET-Schnittstellen: Status, Inhaltstyp und JSON-Aufbau
    (Schluessel und Typen, keine Werte). Davon haengen Panel, Config, Agent und TbViewer ab.

  python3 golden.py save  <url> <datei>   # Stand speichern (4 Laeufe, merkt fluechtige Felder)
  python3 golden.py check <url> <datei>   # mit gespeichertem Stand vergleichen

url z.B. http://127.0.0.1:8100 (lpsim). Laeuft mit aiohttp (z.B. im lpsim-Container)."""
import asyncio
import json
import sys

import aiohttp

# Profil -> volle Ansichten (True) oder nur Start + Favoriten (False)
PROFILE = {"": True, "warn-test": True, "energiev": False, "widget-test": False}

# GET-Routen ohne Seiteneffekt und ohne Netz nach aussen (/api/update fragt GitHub)
API = ["/api/version", "/api/meta", "/api/settings", "/api/msstatus", "/api/types",
       "/api/settings/diag", "/api/devices", "/api/device/prefs?device=golden",
       "/api/device/adblog", "/api/sound?id=golden", "/api/admin/status", "/api/loxicons",
       "/manifest.webmanifest", "/", "/config", "/settings", "/i18n.js", "/favicon.ico",
       "/appicon/192.png", "/api/mode"]

PARAM = ("tab", "chart", "range", "entry")


async def routes(s, url):
    async with s.get(url + "/api/meta") as r:
        m = await r.json()
    out = [{"view": "tab", "tab": t} for t in ("favoriten", "zentral", "raeume", "kategorien")]
    out += [{"view": "group", "kind": "room", "id": x["uuid"]} for x in m["rooms"]]
    out += [{"view": "group", "kind": "cat", "id": x["uuid"]} for x in m["cats"]]
    out += [{"view": "control", "id": x["uuid"]} for x in sorted(m["controls"], key=lambda c: c["uuid"])]
    return out


def key(r):
    k = r["view"] + ":" + (r.get("kind") or "") + ":" + (r.get("tab") if r["view"] == "tab" else r.get("id") or "")
    extra = [f"{p}={r[p]}" for p in PARAM if p in r and r["view"] == "control"]
    return k + ("?" + "&".join(extra) if extra else "")


def param_routes(views):
    """Detail-Routen mit Parametern, die in den Ansichten als Ziel vorkommen."""
    seen = {}

    def walk(o):
        if isinstance(o, dict):
            for k in ("route", "nav"):
                r = o.get(k)
                if isinstance(r, dict) and r.get("view") == "control" and any(p in r for p in PARAM):
                    r = {k2: r[k2] for k2 in ("view", "id") + PARAM if k2 in r}
                    seen.setdefault(key(r), r)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(views)
    return [seen[k] for k in sorted(seen) if k not in views]


def same(rr, r):
    if rr.get("view") != r["view"] or (rr.get("tab") or rr.get("id")) != (r.get("tab") or r.get("id")):
        if not (r["view"] == "control" and rr.get("id") == r.get("id")):
            return False
    # Parameter, die die Antwort zurueckgibt, muessen passen
    return all(str(rr[p]) == str(r[p]) for p in PARAM if p in r and p in rr and r["view"] == "control")


async def nav(ws, r):
    await ws.send_str(json.dumps({"t": "nav", "route": r}))
    try:
        while True:
            msg = await asyncio.wait_for(ws.receive(), 4)
            if msg.type != aiohttp.WSMsgType.TEXT:
                continue
            d = json.loads(msg.data)
            if d.get("t") == "view" and same(d.get("route") or {}, r):
                return d
    except asyncio.TimeoutError:
        print("Zeitlimit:", key(r), file=sys.stderr)
        return {"_timeout": True}


async def panel(s, url, prof, full, base):
    res = {}
    async with s.ws_connect(url.replace("http", "ws", 1) + "/ws?panel=" + prof, heartbeat=20) as ws:
        # Startnachrichten: je Typ die letzte (view kommt ueber nav)
        try:
            while True:
                msg = await asyncio.wait_for(ws.receive(), 1.5)
                if msg.type == aiohttp.WSMsgType.TEXT:
                    d = json.loads(msg.data)
                    if d.get("t") and d["t"] != "view":
                        res["start:" + d["t"]] = d
        except asyncio.TimeoutError:
            pass
        rs = base if full else base[:1]
        for r in rs:
            res[key(r)] = await nav(ws, r)
        if full and prof == "":
            for r in param_routes(res):
                res[key(r)] = await nav(ws, r)
    return res


def shape(o):
    if isinstance(o, dict):
        return {k: shape(v) for k, v in o.items()}
    if isinstance(o, list):
        return [shape(o[0])] if o else []
    return type(o).__name__


async def api(s, url):
    out = {}
    for p in API:
        async with s.get(url + p, allow_redirects=False) as r:
            e = {"status": r.status, "type": r.content_type}
            if r.content_type == "application/json":
                e["json"] = shape(await r.json())
            out[p] = e
    return out


async def run(url):
    res = {}
    async with aiohttp.ClientSession() as s:
        base = await routes(s, url)
        for prof, full in PROFILE.items():
            for k, v in (await panel(s, url, prof, full, base)).items():
                res[f"{prof or '-'}|{k}"] = v
        for k, v in (await api(s, url)).items():
            res["api|" + k] = v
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


# Immer fluechtig, auch wenn es sich zwischen den save-Laeufen nicht aendert (Code-Stand):
# Startzeit der Verbindung (= Neustart des Containers) und Diagrammpunkte
# (Zeitachse wandert mit der Uhr; Reihen, Achsen und Einheiten bleiben geprueft)
FEST = ("|start:ms/since", "|start:clock/build")   # build = Version + Dateizeit


def fest(k):
    # Wetter kommt live aus dem Netz (Vorhersage aendert sich stuendlich)
    return k.endswith(FEST) or "/pts/" in k or "|start:front/weather" in k


def diff(a, b, skip):
    fa, fb = flat(a), flat(b)
    return sorted(k for k in set(fa) | set(fb) if k not in skip and not fest(k)
                  and fa.get(k, "<fehlt>") != fb.get(k, "<fehlt>"))


async def main():
    mode, url, fn = sys.argv[1:4]
    if mode == "save":
        # mehrere Laeufe mit Abstand: was sich dabei aendert (Simulator-Werte
        # wie Leistung, Laufzeit, Uhrzeit), ist fluechtig und wird beim Vergleich ignoriert
        a = await run(url)
        vol = set()
        for _ in range(3):
            await asyncio.sleep(15)
            vol |= set(diff(a, await run(url), set()))
        vol = sorted(vol)
        json.dump({"views": a, "volatile": vol}, open(fn, "w"), ensure_ascii=False, indent=0, sort_keys=True)
        tout = sum(1 for v in a.values() if isinstance(v, dict) and v.get("_timeout"))
        api_n = sum(1 for k in a if k.startswith("api|"))
        print(f"gespeichert: {len(a) - api_n} Ansichten/Startnachrichten, {api_n} Schnittstellen, "
              f"{len(vol)} fluechtige Felder, {tout} Zeitlimits")
        return
    ref = json.load(open(fn))
    cur = await run(url)
    d = diff(ref["views"], cur, set(ref["volatile"]))
    fa, fb = flat(ref["views"]), flat(cur)
    for k in d[:int(sys.argv[4]) if len(sys.argv) > 4 else 80]:
        print(f"{k}: {str(fa.get(k, '<fehlt>'))[:70]!r} -> {str(fb.get(k, '<fehlt>'))[:70]!r}")
    print(f"{len(cur)} Eintraege, {len(d)} Abweichungen")
    sys.exit(1 if d else 0)

asyncio.run(main())
