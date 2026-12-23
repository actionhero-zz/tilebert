"""0.21.28: Cover nur von eigenen Adressen, Host-Namen, fremde Webseiten, Energiefluss, Wallbox. Kein echtes Geraet.
Aufruf im Repo: docker run --rm -v "$PWD/config/app:/app:ro" -v "$PWD/qa/archiv:/t:ro" lpdev:local python /t/test_0228_sicherheit.py"""
import asyncio
import logging
import sys
from types import SimpleNamespace as N
sys.path.insert(0, "/app/bin")
import aiohttp
import webvisu
from aiohttp import web
from app import App
import gemeinsam as g
import zugang as z
from routen.admin import api_admin_status, api_settings_hosts
from routen.seiten import cover_handler
import bausteine.energie as e
import seiten.tabs as tabs

bad = 0
def pruef(name, ok, info=""):
    global bad
    bad += not ok; print("PASS" if ok else "FAIL", name, "" if ok else info)

async def netz():
    treffer = []
    async def bild(r): treffer.append(r.path_qs); return web.Response(body=b"<svg xmlns='http://www.w3.org/2000/svg'><script>1</script></svg>", content_type="image/svg+xml")
    async def ok(r): return web.json_response({"ok": True})
    ziel = web.Application(); ziel.router.add_get("/{p:.*}", bild); r1 = web.AppRunner(ziel); await r1.setup(); await web.TCPSite(r1, "0.0.0.0", 7401).start()
    import socket
    ip = socket.gethostbyname(socket.gethostname())
    a = web.Application(middlewares=[webvisu.security_mw]); x = App.__new__(App); a["app"] = x
    for p in ("/", "/api/panels", "/api/mode/night", "/ws", "/api/meta"): a.router.add_route("*", p, ok)
    a.router.add_get("/cover", cover_handler); a.router.add_post("/api/settings/hosts", api_settings_hosts); a.router.add_get("/api/admin/status", api_admin_status)
    r2 = web.AppRunner(a); await r2.setup(); await web.TCPSite(r2, "127.0.0.1", 7402).start()
    cfg = {}
    z._load_cfg = lambda: dict(cfg)
    import routen.admin as ra
    ra._load_cfg = lambda: dict(cfg)
    def schreib(c): cfg.clear(); cfg.update(c)
    ra._write_cfg = schreib
    async with aiohttp.ClientSession() as s:
        x.icon_session = s
        async def st(pfad, host="192.168.0.5:8098", m="GET", **h):
            kw = {"json": h.pop("body")} if "body" in h else {}
            async with s.request(m, "http://127.0.0.1:7402" + pfad, headers={"Host": host, **{k.replace("_", "-"): v for k, v in h.items()}}, **kw) as r:
                return r.status, r.headers, await r.text()
        u = f"http://{ip}:7401/schalten?an=1"
        pruef("Cover: fremde Adresse wird nicht abgerufen", (await st("/cover?u=" + u.replace("?", "%3F")))[0] == 400 and not treffer, treffer)
        link = g.cover_link(u); c = await st(link)
        pruef("Cover: selbst ausgegebene Adresse geht", c[0] == 200 and treffer == ["/schalten?an=1"], (c[0], treffer))
        pruef("SVG direkt geoeffnet fuehrt nichts aus", "sandbox" in c[1].get("Content-Security-Policy", ""), c[1])
        pruef("Cover: nicht von fremden Webseiten", (await st(link, Sec_Fetch_Site="cross-site"))[0] == 403)
        for h in ("192.168.0.5:8098", "[fd00::1]:8098", "loxberry", "loxberry:8098", "loxberry.fritz.box", "LoxBerry.Local", "localhost:8098", "panel.home.arpa"):
            pruef(f"Heimnetz-Name geht: {h}", [(await st(p, h))[0] for p in ("/", "/ws", "/api/meta")] == [200, 200, 200])
        for h in ("boese.example", "boese.example:8098", "192.168.0.5.boese.example", "fritz.box", "loxberry.box", "x.fritz.box.boese.example"):
            r = [(await st(p, h))[0] for p in ("/", "/ws", "/api/meta", "/api/mode/night")]
            pruef(f"Fremder Name abgewiesen: {h}", r == [403] * 4, r)
        t = (await st("/", "a.b<script>"))
        pruef("Hinweisseite nennt den Namen ungefaehrlich", t[0] == 403 and "<script>" not in t[2] and "Eigene Namen" in t[2], t[2][:200])
        pruef("Proxy: Name aus dem Browser zaehlt", (await st("/", X_Forwarded_Host="boese.example"))[0] == 403)
        r = await st("/api/settings/hosts", m="POST", body={"hosts": "https://Panel.Example.org/config, visu.example.org:443"})
        pruef("Eigene Namen speichern", r[0] == 200 and cfg.get("hosts") == ["panel.example.org", "visu.example.org"], (r[2], cfg))
        pruef("Freigegebener Name geht, auch hinter Proxy", (await st("/ws", "panel.example.org"))[0] == 200 and (await st("/", X_Forwarded_Host="visu.example.org"))[0] == 200)
        pruef("Ungueltiger Name abgelehnt", (await st("/api/settings/hosts", m="POST", body={"hosts": "nur ein$ding"}))[0] == 400 and len(cfg["hosts"]) == 2)
        pruef("Namen entfernen", (await st("/api/settings/hosts", m="POST", body={"hosts": ""}))[0] == 200 and "hosts" not in cfg and (await st("/", "panel.example.org"))[0] == 403)
        pruef("Miniserver-Aufruf ohne Browser-Koepfe geht", (await st("/api/mode/night"))[0] == 200)
        pruef("Fremde Webseite kann nicht schalten", (await st("/api/mode/night", Sec_Fetch_Site="cross-site"))[0] == 403 and (await st("/api/panels", m="POST", Origin="http://boese.example"))[0] == 403)
        pruef("Eigene Seite geht", (await st("/api/panels", m="POST", Origin="http://192.168.0.5:8098", Sec_Fetch_Site="same-origin"))[0] == 200)
        pruef("Von aussen verlinkt geht (Lesezeichen, Webpage-Baustein)", (await st("/", Sec_Fetch_Site="cross-site"))[0] == 200)
    for r in (r1, r2): await r.cleanup()
    for i in range(g._COVER_LINKS_MAX + 50): g.cover_link(f"http://x/{i}")
    pruef("Cover-Liste begrenzt, neueste gelten", len(g._COVER_LINKS) == g._COVER_LINKS_MAX and g.cover_bekannt(f"http://x/{g._COVER_LINKS_MAX + 49}") and not g.cover_bekannt(u))

def anlage(controls, states):
    a = App.__new__(App); a.controls, a.states, a.rooms, a.mediaservers = controls, states, {}, {}
    a._state = lambda c, n: states.get((c.get("states") or {}).get(n)); a._node_icon_url = lambda n: None
    return a

def energie():
    met = lambda st=None, **d: {"type": "Meter", "states": {"actual": d.pop("a", "x"), "storage": st}, "details": {"actualFormat": "%.3fkW", **d}}
    nodes = [{"uuid": "b", "title": "Batterie", "nodeType": "Storage", "ctrlUuid": "mb"}, {"uuid": "g", "title": "Gruppe", "nodeType": "Group", "nodes": [
        {"uuid": "w", "title": "WM", "nodeType": "Load", "ctrlUuid": "mw"}, {"uuid": "l", "title": "Licht", "nodeType": "Group", "nodes": [{"uuid": "l1", "title": "L1", "nodeType": "Load", "ctrlUuid": "ml"}]}, {"uuid": "t", "title": "TV", "nodeType": "Load", "ctrlUuid": "weg"}]}]
    ct = {"efm": {"type": "EFM", "name": "E", "states": {"actual0": "a0", "actual1": "a1", "Ssoc": "so"}, "details": {"actualFormat": "%.2f kW", "nodes": nodes}},
          "mb": met("bs", type="storage", storageFormat="%.0f%%"), "mw": met(a="wa"), "ml": met(a="la", actualFormat="%.0fW")}
    st = {"a0": -.8, "a1": 2.0, "bs": 19.4, "wa": .5, "la": 60}
    k = lambda: {n["name"]: n for n in tabs.energy_blocks(anlage(ct, st), "efm")["nodes"]}
    pruef("Speicher zeigt Ladestand", round(k()["Batterie"]["soc"]) == 19 and "soc" not in k()["Gruppe"], k())
    grp = lambda *p: tabs.energy_gruppe(anlage(ct, st), "efm", list(p))
    kv = lambda g: [(n["name"], n["w"], n["flow"]) for n in g["nodes"]]
    pruef("Gruppe oeffnet eigene Seite", k()["Gruppe"]["nav"] == {"view": "control", "id": "efm", "gruppe": ["g"]} and "nav" not in k()["Batterie"])
    pruef("Kinder: Config-Reihenfolge, ohne Wert als unbekannt", kv(grp("g")) == [("WM", 500, "out"), ("Licht", 60, "out"), ("TV", None, None)] and grp("g")["w"] == 2000, grp("g"))
    pruef("Untergruppe mit Pfad", grp("g")["nodes"][1]["nav"]["gruppe"] == ["g", "l"] and grp("g", "l")["namen"] == ["Gruppe", "Licht"] and kv(grp("g", "l")) == [("L1", 60, "out")])
    pruef("Unbekannte Gruppe: None", grp("weg") is None and grp("b") is None and grp("g", "weg") is None and grp() is None)
    g2 = nodes[1]["nodes"]; g2.append({"uuid": "x", "title": "Mix", "nodeType": "Group", "nodes": [{"uuid": "p", "title": "PV", "nodeType": "Production", "ctrlUuid": "mp"}, {"uuid": "v", "title": "Last", "nodeType": "Load", "ctrlUuid": "mv"}]})
    ct["mp"], ct["mv"] = met(a="pa"), met(a="va"); st.update(pa=3, va=1)
    pruef("Erzeuger in Gruppe zaehlt gegen Last", kv(grp("g"))[3] == ("Mix", 2000, "in") and grp("g", "x")["flow"] == "in", grp("g"))
    st.pop("va"); pruef("Fehlt ein Kind, ist die Summe unbekannt", kv(grp("g"))[3] == ("Mix", None, None)); g2.pop()
    nodes[1]["rest"] = True; pruef("Rest ohne alle Kinder unbekannt", kv(grp("g"))[-1] == ("Rest", None, None), kv(grp("g"))); tv = g2.pop()
    pruef("Rest = Gruppe minus Kinder", kv(grp("g"))[-1] == ("Rest", 1440, "out"), kv(grp("g"))); g2.append(tv)
    nodes[1]["actualEfmState"] = "actual0"; pruef("Wert laut actualEfmState", k()["Gruppe"]["w"] == 800); del nodes[1]["actualEfmState"], nodes[1]["rest"]
    v = lambda *p: e.gruppe_efm(anlage(ct, st), "efm", list(p)); arten = lambda x: [b["k"] for b in x["blocks"]]
    pruef("Seite: Titel, Pfad, Kreis bzw. Liste", arten(v("g")) == ["dhead", "eflow", "kpis"] and arten(v("g", "l")) == ["dhead", "kpis", "mlist"] and v("g", "l")["blocks"][0] == {"k": "dhead", "room": "E · Gruppe", "name": "Licht"}, v("g", "l"))
    alt, nodes[1]["nodes"] = g2, [{"uuid": f"k{i}", "title": f"K{i}", "nodeType": "Load", "ctrlUuid": "mw"} for i in range(12)]
    pruef("Zwoelf Kinder: alle in der Liste", len(v("g")["blocks"][2]["rows"]) == 12); nodes[1]["nodes"] = alt
    ct["mb"]["details"].update(storageFormat="%.1f kWh", storageMax=10); st["bs"] = 5; pruef("Ladestand aus Inhalt", k()["Batterie"]["soc"] == 50)
    st.pop("bs"); pruef("Ohne Ladestand keine erfundene Zahl", "soc" not in k()["Batterie"]); st["so"] = 77; pruef("Rueckfall Ssoc", k()["Batterie"]["soc"] == 77)
    nodes.append({"uuid": "b2", "title": "Akku 2", "nodeType": "Storage"}); ct["efm"]["states"]["actual2"] = "a2"; st["a2"] = 1
    pruef("Zwei Speicher: kein gemeinsamer Ladestand", "soc" not in k()["Batterie"] and "soc" not in k()["Akku 2"])

def wallbox():
    c = {"type": "Wallbox2", "name": "WB", "uuidAction": "u", "states": {n: n for n in ("active", "actual", "connected", "enabled", "mode", "limit", "session", "loadshed", "phaseSwitching", "totalDay")},
         "details": {"min": 1.4, "max": 11, "modes": [{"id": 1, "name": "Sonne", "value": 3.7}, {"id": 2, "name": ""}]}}
    for st, soll, an in (({"active": 1, "actual": 7.4, "enabled": 1}, "Lädt · 7,4 kW", True), ({"connected": 1, "enabled": 1}, "Angesteckt", False), ({"connected": 1, "enabled": 0}, "Angesteckt · Laden gesperrt", False),
                         ({"enabled": 1}, "Kein Auto", False), ({"connected": 1, "enabled": 1, "phaseSwitching": 1}, "Pausiert · Phasenumschaltung", False), ({}, "Kein Auto · Laden gesperrt", False)):
        it = {}; e.kachel_wallbox2(anlage({}, st), "w", c, it, "Wallbox2"); pruef("Kachel: " + soll, it["sublabel"] == soll and it["on"] is an, it)
    d = lambda st: e.detail_wallbox2(anlage({}, st), "w", c, "Wallbox2", {}, None, None)["blocks"]; b = d({"mode": 1, "enabled": 1, "limit": 3.7, "session": '{"energy":8.3}'})
    s = next(x for x in b if x["k"] == "scenes")["items"]
    pruef("Lademodi: nur benannte und Manuell, aktiver markiert", [(x["label"], x["on"], x["cmd"]["cmd"]) for x in s] == [("Sonne", True, "setmode/1"), ("Manuell", False, "setmode/99")], s)
    pruef("Limit-Regler nur bei Manuell", not any(x["k"] == "msld" for x in b) and any(x["k"] == "msld" for x in d({"mode": 99, "limit": 6})))
    pruef("Kaputte Sitzungsdaten stoeren nicht", bool(d({"session": "{kaputt"})) and bool(d({"session": None})))

logging.disable(logging.CRITICAL); asyncio.run(netz()); energie(); wallbox(); sys.exit(1 if bad else 0)
