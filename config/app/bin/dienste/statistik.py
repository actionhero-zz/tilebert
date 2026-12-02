"""Statistik-Dienst: Loxone-Statistik laden (stat/stat2), Zeilen, Reihen, Diagramme und
Sparklines; Strompreis-Prognose. Aus App verschoben; app = App, W = Modulnamen von webvisu."""
from __future__ import annotations

import asyncio
import math
import struct
import time
from datetime import datetime, timedelta
from urllib.parse import quote

import aiohttp
import miniserver
import seiten.ansicht
from gemeinsam import (
    STAT_CACHE_MAX,
    STAT_DEFAULT_RANGE,
    STAT_KIND,
    STAT_MAX_POINTS,
    STAT_RANGES,
    STAT_REFRESH,
    STAT_RETRY,
    STAT_ROWS_MAX,
    STAT_WEEKDAYS,
    _clean,
    _parse_stat_xml,
    _prognose_lesen,
    _rows_total,
    _stat_bars,
    _stat_buckets,
    _stat_day_range,
    _stat_fmt,
    _stat_thin,
    log,
)
from mszeit import _ms_now_dt, _ms_wall


async def _stat_load(app, ua: str, ym: str) -> None:
    """Eine Statistik-Monatsdatei holen (/stats/<uuidAction>.<JJJJMM>.xml,
    Bearer-Token wie bei den Icons) und in stat_cache legen. 404 heisst:
    fuer diesen Monat gibt es keine Aufzeichnung (leere Liste). Andere
    Fehler legen None ab, dann wird erst nach STAT_RETRY erneut versucht.
    Danach neu rendern lassen, damit offene Detailseiten das Diagramm zeigen."""
    key = (ua, ym)
    rows: list | None = None
    try:
        # Dateiname <uuid>.<JJJJMM>.xml ist beobachtet, dokumentiert ist
        # stats/statisticdata.xml/<uuid>/<JJJJMM> (Structure File 16.0). Klappt der eine
        # Weg nicht, den anderen versuchen; was funktioniert, kommt kuenftig zuerst.
        paths = [f"stats/{ua}.{ym}.xml", f"stats/statisticdata.xml/{ua}/{ym}"]
        if app._stat_doc_path:
            paths.reverse()
        status, body, seen404 = 0, b"", False
        for i, path in enumerate(paths):
            status, body, _ = await miniserver._ms_http(app, path, 20)
            if status == 200:
                app._stat_doc_path_tried = True   # ein funktionierender Weg ist bekannt
                if i:
                    app._stat_doc_path = not app._stat_doc_path
                    log.info("Statistik: Abruf ueber %s", path.split("/")[1])
                break
            if status == 404:
                seen404 = True
                if not app._stat_doc_path_tried:
                    continue            # einmal je Lauf pruefen, ob der andere Weg Daten hat
                break                   # Monat ohne Aufzeichnung
        if status != 200 and seen404:
            status = 404
            rows = []
        elif status == 200:
            # Monatsdatei kann MB gross sein: im Hilfsthread zerlegen, Live-Updates laufen weiter
            rows = await asyncio.get_running_loop().run_in_executor(
                None, _parse_stat_xml, body.decode("utf-8", "replace"))
        else:
            log.info("Statistik %s.%s: HTTP %s", ua, ym, status)
    except (aiohttp.ClientError, asyncio.TimeoutError, ConnectionError) as err:
        log.info("Statistik %s.%s nicht abrufbar: %s", ua, ym, err)
    finally:
        app.stat_pending.discard(key)
    app.stat_cache.pop(key, None)          # neu einsortieren = zuletzt benutzt
    app.stat_cache[key] = (time.monotonic(), _ms_now_dt().strftime("%Y%m"), rows)
    while len(app.stat_cache) > STAT_CACHE_MAX or (
            len(app.stat_cache) > 1 and _rows_total(app.stat_cache.values(), 2) > STAT_ROWS_MAX):
        app.stat_cache.pop(next(iter(app.stat_cache)))
    app.stat_gen += 1
    app.stat_memo = {}
    app._dirty = True


async def _stat2_load(app, key: tuple, ua: str, gid: str, out: str, span: int) -> None:
    """Verlauf eines statisticV2-Ausgangs holen: jdev/sps/getStatistic/<uuid>/raw/
    <vonUnixUtc>/<bisUnixUtc>/all/<gruppe>/<ausgang> (so baut ihn die Loxone-App,
    StatisticV2Ext.getStatisticRaw). Eine Stunde Vorlauf liefert den Stand vor
    dem ersten Balken. Leere Antwort oder JSON statt Binaerdaten heisst: keine
    Aufzeichnung (leere Liste); andere Fehler legen None ab."""
    rows: list | None = None
    now = int(time.time())
    path = f"jdev/sps/getStatistic/{ua}/raw/{now - span - 3600}/{now}/all/{quote(gid)}/{quote(out)}"
    try:
        async with app.stat2_sem:
            status, body, _ = await miniserver._ms_http(app, path, 30)
        if status != 200:
            log.info("Statistik V2 %s: HTTP %s", path, status)
        elif not body:
            rows = []
        elif body[:1] == b"{":
            rows = []
            log.info("Statistik V2 %s: keine Daten (%s)", path, body[:160].decode("utf-8", "replace"))
        else:
            rows = await asyncio.get_running_loop().run_in_executor(None, _parse_stat2_bin, body)
            if rows is None:
                log.info("Statistik V2 %s: unerwartete Antwort, %d Bytes", path, len(body))
    except (aiohttp.ClientError, asyncio.TimeoutError, ConnectionError) as err:
        log.info("Statistik V2 %s nicht abrufbar: %s", path, err)
    finally:
        app.stat_pending.discard(key)
    app.stat2_cache.pop(key, None)
    app.stat2_cache[key] = (time.monotonic(), rows)
    while len(app.stat2_cache) > STAT_CACHE_MAX or (
            len(app.stat2_cache) > 1 and _rows_total(app.stat2_cache.values(), 1) > STAT_ROWS_MAX):
        app.stat2_cache.pop(next(iter(app.stat2_cache)))
    app.stat_gen += 1
    app.stat_memo = {}
    app._dirty = True


def _stat_months(t0: int, t1: int) -> list[str]:
    """Monatsschluessel JJJJMM, die das Fenster [t0, t1] (Wanduhr-Sekunden) beruehrt."""
    a = datetime(1970, 1, 1) + timedelta(seconds=t0)
    b = datetime(1970, 1, 1) + timedelta(seconds=t1)
    y, m, out = a.year, a.month, []
    while (y, m) <= (b.year, b.month):
        out.append(f"{y:04d}{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def _stat_edges(rng: str, t1: int) -> list[int]:
    """Abschnittsgrenzen der Verbrauchsbalken: bei 24 h je volle Stunde, sonst
    je Tag ab Mitternacht. Der letzte Abschnitt laeuft bis jetzt."""
    if rng == "24h":
        step, n = 3600, 24
    else:
        step, n = 86400, STAT_RANGES[rng][1] // 86400
    start = t1 - t1 % step - (n - 1) * step
    return [start + k * step for k in range(n)] + [t1 + 1]


def _stat_rows(app, ua: str, t0: int, t1: int) -> tuple[list, bool, bool]:
    """Zeilen im Fenster aus stat_cache, vorneweg der letzte Stand davor (falls
    bekannt). Fehlende oder noch wachsende Monate werden im Hintergrund
    nachgeladen. -> (zeilen, laedt_noch, abruffehler)"""
    allrows, loading, error = [], False, False
    now = time.monotonic()
    for ym in _stat_months(t0, t1):
        key = (ua, ym)
        ent = app.stat_cache.get(key)
        if ent is None:
            want = True
        elif ent[2] is None:
            want = now - ent[0] >= STAT_RETRY
        else:
            want = ent[1] <= ym and now - ent[0] >= STAT_REFRESH
        if want and key not in app.stat_pending:
            app.stat_pending.add(key)
            app._spawn(_stat_load(app, ua, ym))
        if ent is None:
            loading = True
        elif ent[2] is None:
            error = True
        else:
            allrows.extend(ent[2])
    allrows.sort(key=lambda r: r[0])
    before = [r for r in allrows if r[0] < t0]
    return ([before[-1]] if before else []) + [r for r in allrows if t0 <= r[0] <= t1], loading, error


def _stat2_rows(app, ua: str, gid: str, out: str, rng: str, t0: int, t1: int) -> tuple[list, bool, bool]:
    """Wie _stat_rows, fuer einen statisticV2-Ausgang: Zeilen im Fenster, vorneweg
    der letzte Stand davor; fehlend oder aelter als STAT_REFRESH -> im
    Hintergrund neu holen. -> (zeilen, laedt_noch, abruffehler)"""
    key = (ua, gid, out, rng)
    ent = app.stat2_cache.get(key)
    age = time.monotonic() - ent[0] if ent else 0.0
    if ent is None or age >= (STAT_RETRY if ent[1] is None else STAT_REFRESH):
        if key not in app.stat_pending:
            app.stat_pending.add(key)
            app._spawn(_stat2_load(app, key, ua, gid, out, STAT_RANGES[rng][1]))
    if ent is None:
        return [], True, False
    if ent[1] is None:
        return [], False, True
    before = [r for r in ent[1] if r[0] < t0]
    return ([before[-1]] if before else []) + [r for r in ent[1] if t0 <= r[0] <= t1], False, False


def _stat_series_defs(c: dict) -> list:
    """Alle aufgezeichneten Reihen eines Bausteins als (name, art, stellen,
    einheit, quelle). `statistic`: je Ausgang, Art aus visuType, Quelle
    ("v1", index in der Monatsdatei). `statisticV2`: je Datenpunkt einer
    Gruppe, `accumulated` = Zaehlerstand, Quelle ("v2", gruppe, ausgang).
    Gleiche Titel in einer Gruppe (Netz: zweimal "Zaehlerstand") bekommen
    den Ausgangsnamen dazu."""
    defs = []
    for i, o in enumerate((c.get("statistic") or {}).get("outputs") or []):
        if isinstance(o, dict):
            dec, unit = _stat_fmt(o.get("format"))
            defs.append((_clean(o.get("name")) or f"Wert {i + 1}",
                         STAT_KIND.get(o.get("visuType"), "line"), dec, unit, ("v1", i)))
    for g in (c.get("statisticV2") or {}).get("groups") or []:
        if not isinstance(g, dict):
            continue
        dps = [d for d in (g.get("dataPoints") or []) if isinstance(d, dict) and d.get("output")]
        titles = [d.get("title") for d in dps]
        for d in dps:
            dec, unit = _stat_fmt(d.get("format"))
            name = _clean(d.get("title")) or d["output"]
            if titles.count(d.get("title")) > 1:
                name = f"{name} · {d['output']}"
            defs.append((name, "counter" if g.get("accumulated") else "line", dec, unit,
                         ("v2", str(g.get("id")), str(d["output"]))))
    return defs


def _stat_blocks(app, c: dict, rng: str) -> list:
    """Diagramm-Bloecke fuer einen Baustein mit `statistic` oder `statisticV2`.
    Reihen gleicher Art und Einheit teilen sich ein Diagramm (zwei Grillfuehler,
    Netz-Bezug und -Einspeisung), sonst je eines (Zaehler: Leistung als Linie,
    Verbrauch als Balken)."""
    defs = _stat_series_defs(c)
    ua = c.get("uuidAction")
    if not (ua and defs):
        return []
    now = _ms_wall()                       # Wanduhr des Miniservers (wie die Statistik)
    t1 = now - now % 60                    # Fenster rueckt je Minute vor
    mkey = (ua, rng, t1, app.stat_gen)
    if mkey in app.stat_memo:
        return app.stat_memo[mkey]
    t0 = t1 - STAT_RANGES[rng][1]
    v1 = None                              # Monatsdateien: eine Abfrage fuer alle Ausgaenge
    groups: dict[tuple[str, str], list] = {}
    for d in defs:
        groups.setdefault((d[1], d[3]), []).append(d)
    blocks = []
    for kind, unit in groups:
        edges = _stat_edges(rng, t1) if kind == "counter" else None
        series, any_rows, loading, error = [], False, False, False
        for name, _kind, dec, _unit, src in groups[(kind, unit)]:
            if src[0] == "v1":
                if v1 is None:
                    v1 = _stat_rows(app, ua, t0, t1)
                rows, ld, er = v1
                i = src[1]
                pts = [(r[0], r[1][i]) for r in rows if i < len(r[1]) and r[1][i] is not None]
            else:
                rows, ld, er = _stat2_rows(app, ua, src[1], src[2], rng, t0, t1)
                pts = [(r[0], r[1][0]) for r in rows if r[1] and r[1][0] is not None]
            any_rows, loading, error = any_rows or bool(rows), loading or ld, error or er
            if kind == "counter":
                pts = _stat_bars(pts, edges)
            else:
                if pts and pts[0][0] < t0:
                    pts[0] = (t0, pts[0][1])   # letzter Stand vor dem Fenster = Startwert
                pts = _stat_thin(pts, t0, t1, STAT_MAX_POINTS, kind == "digital")
            series.append({"name": name, "dec": dec,
                           "pts": [[int(t), round(v, dec + 2)] for t, v in pts]})
        has = any_rows if kind == "counter" else any(s["pts"] for s in series)
        blk = {"k": "chart", "kind": kind, "unit": unit, "series": series,
               "t0": edges[0] if edges else t0, "t1": t1,
               "state": "ok" if has else ("loading" if loading else ("error" if error else "empty"))}
        if not blocks:                     # Zeitraum-Wahl nur am ersten Diagramm der Seite
            blk.update(range=rng, ranges=[[k, v[0]] for k, v in STAT_RANGES.items()])
        blocks.append(blk)
    if len(app.stat_memo) > 64:
        app.stat_memo = {}
    app.stat_memo[mkey] = blocks
    return blocks


def chart_blocks(app, uuid: str, rng: str | None = None) -> dict | None:
    """Verlauf fuer Widget und Verlaufs-Seite: Name,
    aktueller Wert wie auf der Detailseite und die Diagramme aus
    _stat_blocks (dieselben Abrufe, Caches und Zustaende). None, wenn der
    Baustein fehlt oder nichts aufzeichnet."""
    c = app.controls.get(uuid)
    if not c or not (c.get("statistic") or c.get("statisticV2")):
        return None
    rng = rng if rng in STAT_RANGES else STAT_DEFAULT_RANGE
    v = seiten.ansicht._view_control_inner(app, uuid)
    big = next((b.get("text") or "" for b in v.get("blocks") or [] if b.get("k") in ("big", "ist")), "")
    return {"control": uuid, "name": _clean(c.get("name")), "value": big,
            "range": rng, "blocks": _stat_blocks(app, c, rng)}


def _stat_primary(app, c: dict) -> tuple | None:
    """Die Reihe, die eine Kachel zeigt: die erste Linie, sonst die erste Reihe."""
    defs = _stat_series_defs(c)
    return next((d for d in defs if d[1] == "line"), defs[0] if defs else None)


def _stat_raw(app, c: dict, d: tuple, rng: str, t0: int, t1: int) -> tuple[list, bool, bool]:
    """Rohpunkte einer Reihe im Fenster, vorneweg der letzte Stand davor, aus
    denselben Caches wie die Diagramme. -> (punkte, laedt_noch, abruffehler)"""
    ua, src = c.get("uuidAction"), d[4]
    if src[0] == "v1":
        rows, ld, er = _stat_rows(app, ua, t0, t1)
        i = src[1]
        return [(r[0], r[1][i]) for r in rows if i < len(r[1]) and r[1][i] is not None], ld, er
    rows, ld, er = _stat2_rows(app, ua, src[1], src[2], rng, t0, t1)
    return [(r[0], r[1][0]) for r in rows if r[1] and r[1][0] is not None], ld, er


def _stat_dur(sec: float) -> str:
    """Dauer als "3 h 20 min" bzw. "40 min"."""
    h, m = int(sec // 3600), int(round(sec % 3600 / 60))
    if m == 60:
        h, m = h + 1, 0
    return f"{h} h" + (f" {m} min" if m else "") if h else f"{m} min"


def _stat_spark(app, c: dict, rng: str, style: str = "trend") -> dict | None:
    """Mini-Verlauf fuer eine Kachel (tiles.<uuid>.chart/.chartStyle).

    trend    Verlauf im gewaehlten Zeitraum: Linie mit Tiefst-/Hoechstwert,
             Digitalwert als Stufen, Zaehlerstand als Verbrauchsbalken.
    pattern  Tagesmuster: 7 Tage x 24 Stunden, je Stunde der zeitgewichtete
             Mittelwert (Digital: Ein-Anteil, Zaehler: Verbrauch der Stunde).
    span     Tagesspanne (nur Linien): je Tag Tiefst-, Hoechst- und Mittelwert.

    `badge` ist die kurze Angabe im Kopf der Kachel; die Visu zeigt sie nur an."""
    d = _stat_primary(app, c)
    ua = c.get("uuidAction")
    if not (d and ua):
        return None
    name, kind, dec, unit, src = d
    if style == "span" and kind != "line":
        style = "trend"
    now = _ms_wall()
    t1 = now - now % 60
    mkey = ("spark", ua, rng, style, t1, app.stat_gen)
    if mkey in app.stat_memo:
        return app.stat_memo[mkey]
    fmt = f"%.{dec}f{unit}"
    out: dict | None = None
    if style == "trend":
        blocks = _stat_blocks(app, c, rng)
        b = next((x for x in blocks if x.get("kind") == kind and x.get("unit") == unit), None)
        if b is None:
            return None
        se = next((x for x in b.get("series") or [] if x.get("name") == name), (b.get("series") or [{}])[0])
        full = [tuple(p) for p in se.get("pts") or []]
        out = {"style": "trend", "kind": kind, "state": b.get("state"), "t0": b.get("t0"),
               "t1": b.get("t1"), "dec": dec}
        if kind == "counter":
            out["pts"] = [list(p) for p in full]
            if full:
                out["badge"] = "Σ " + app._fmt_num(sum(v for _, v in full), fmt)
        else:
            out["pts"] = [[int(t), round(v, dec + 2)]
                          for t, v in _stat_thin(full, b["t0"], b["t1"], 48, kind == "digital")]
            if full and kind == "line":
                lo, hi = min(full, key=lambda p: p[1]), max(full, key=lambda p: p[1])
                out["lo"], out["hi"] = [int(lo[0]), lo[1]], [int(hi[0]), hi[1]]
                ago = [v for t, v in full if t <= t1 - 86400]
                if ago:
                    delta = full[-1][1] - ago[-1]
                    step = 10 ** -dec / 2
                    arrow = "▲" if delta >= step else ("▼" if delta <= -step else "=")
                    out["badge"] = f"{arrow} {app._fmt_num(abs(delta), fmt)} in 24 h"
            elif full:
                t0 = b["t0"]
                raw, _ld, _er = _stat_raw(app, c, d, rng, t0, t1)
                share = _stat_buckets(raw, [t0, t1], t1)[0]
                if share is not None:
                    out["badge"] = "Ein " + _stat_dur(share * (t1 - t0))
    else:
        start = t1 - t1 % 86400 - 6 * 86400        # Mitternacht vor 6 Tagen
        raw, loading, error = _stat_raw(app, c, d, "7d", start, t1)
        days = [STAT_WEEKDAYS[((start // 86400) + i + 3) % 7] for i in range(7)]   # 1.1.1970 = Do
        state = "ok" if raw else ("loading" if loading else ("error" if error else "empty"))
        out = {"style": style, "kind": kind, "state": state, "dec": dec, "days": days}
        if style == "pattern":
            edges = [start + h * 3600 for h in range(7 * 24 + 1)]
            if kind == "counter":
                cells = [None if a >= t1 else v for (a, v) in _stat_bars(raw, edges)]
            else:
                cells = _stat_buckets(raw, edges, t1)
            out["cells"] = [None if v is None else round(v, dec + 2) for v in cells]
            vals = [v for v in cells if v is not None]
            if vals and kind == "counter":
                out["badge"] = "7 Tage · Σ " + app._fmt_num(sum(vals), fmt)
            elif vals and kind == "line":
                out["badge"] = "7 Tage · max " + app._fmt_num(max(vals), fmt)
            elif vals:
                out["badge"] = "7 Tage"
        else:
            edges = [start + i * 86400 for i in range(8)]
            rngs = _stat_day_range(raw, edges, t1)
            avgs = _stat_buckets(raw, edges, t1)
            out["spans"] = [None if r is None else [round(r[0], dec + 2), round(r[1], dec + 2),
                                                    None if a is None else round(a, dec + 2)]
                            for r, a in zip(rngs, avgs)]
            if rngs[-1] is not None:
                lo, hi = rngs[-1]
                out["badge"] = "heute " + app._fmt_num(lo, f"%.{dec}f") + "–" + app._fmt_num(hi, fmt)
    if len(app.stat_memo) > 64:
        app.stat_memo = {}
    app.stat_memo[mkey] = out
    return out


async def _prognose_load(app, uuid: str, ua: str, stand) -> None:
    """Prognose eines Strompreis-Optimierers holen (sps/io/{uuidAction}/
    getForecasts) und mit dem Stand von forecastsTimestamp ablegen, zu dem
    sie gehoert; danach neu rendern lassen. Ein Abruffehler legt None ab."""
    eintraege = None
    try:
        code, wert = await miniserver._ms_jdev(app, f"sps/io/{ua}/getForecasts")
        if code == "200":
            eintraege = _prognose_lesen(wert)
            if eintraege is None:
                log.info("Strompreis-Prognose %s: unbekannte Antwort %.200r", uuid, wert)
        else:
            log.info("Strompreis-Prognose %s: Code %s", uuid, code)
    except (aiohttp.ClientError, asyncio.TimeoutError, ConnectionError) as err:
        log.info("Strompreis-Prognose %s nicht abrufbar: %s", uuid, err)
    finally:
        app.prognose_pending.discard(uuid)
    app.prognose_cache[uuid] = (stand, time.monotonic(), eintraege)
    app._dirty = True


def strompreis_prognose(app, uuid: str, c: dict) -> tuple[list | None, bool]:
    """Prognose eines Strompreis-Optimierers aus dem Cache -> (eintraege wie
    _prognose_lesen oder None nach Abruffehler, laedt_noch). Laut Strukturdoku
    neu holen, sobald sich forecastsTimestamp aendert; ebenso, wenn sich
    Zyklus, Bedarf oder Zeitraum aendern, denn danach plant der Baustein
    neu (planned), auch wenn die Preise bleiben. Die States werden hier
    gelesen, eine Aenderung rendert die Seite also neu (Lesespur), und die
    holt dann im Hintergrund nach. Bis dahin bleibt die alte Prognose; nach
    einem Fehler fruehestens nach STAT_RETRY ein neuer Versuch. Gelesen ueber
    _num: NaN waere sich selbst ungleich und holte bei jedem Takt neu."""
    stand = tuple(app._num(app._state(c, s)) for s in ("forecastsTimestamp", "cycleFrom", "cycleUntil", "demand", "period"))
    ent = app.prognose_cache.get(uuid)
    want = (ent is None or ent[0] != stand
            or (ent[2] is None and time.monotonic() - ent[1] >= STAT_RETRY))
    if want and uuid not in app.prognose_pending and c.get("uuidAction"):
        app.prognose_pending.add(uuid)
        app._spawn(_prognose_load(app, uuid, c["uuidAction"], stand))
    return (ent[2] if ent else None), ent is None


def prognose_bloecke(app, uuid: str, c: dict) -> list:
    """Diagramme der Prognose eines Strompreis-Optimierers fuer die
    Detailseite: der Preis je Intervall als Linie in Stufen (Anfang und Ende
    jedes Intervalls) und, wenn der Baustein Zeiten eingeplant hat, wann er
    den Ausgang einschaltet (digital). Zeiten als Wanduhr-Sekunden wie die
    Verlaeufe. Ohne Prognose ein Hinweis statt leerer Diagramme."""
    eintraege, laedt = strompreis_prognose(app, uuid, c)
    if not eintraege:
        return [{"k": "status", "text": "Prognose wird geladen …" if laedt else
                 "Prognose nicht abrufbar" if eintraege is None else "Keine Prognose"}]
    dec, unit = _stat_fmt((c.get("details") or {}).get("format"))

    def uhr(t: int) -> int:
        return _ms_wall(t)
    t0, t1 = uhr(eintraege[0][0]), uhr(eintraege[-1][1])
    preis = [p for s, e, v, _ in eintraege for p in ([uhr(s), round(v, dec + 2)], [uhr(e), round(v, dec + 2)])]
    bloecke = [{"k": "chart", "kind": "analog", "unit": unit, "t0": t0, "t1": t1, "state": "ok",
                "series": [{"name": "Preis", "dec": dec, "pts": preis}]}]
    if any(g for *_, g in eintraege):
        bloecke.append({"k": "chart", "kind": "digital", "unit": "", "t0": t0, "t1": t1, "state": "ok",
                        "series": [{"name": "Eingeplant", "dec": 0,
                                    "pts": [[uhr(s), 1 if g else 0] for s, _, _, g in eintraege]}]})
    return bloecke


def _spot_num(app, c, name):
    return app._num(app._state(c, name))


def _parse_stat2_bin(body: bytes, nvals: int = 1) -> list | None:
    """Antwort von jdev/sps/getStatistic/.../raw/... -> [(sekunden, [werte])].

    Binaer, je Eintrag 4 Byte Zeitstempel (uint32, Unix-UTC) und je Wert 8 Byte
    (float64), little-endian - an der Anlage so gemessen (PV 7,42 kW, Netz
    -6,26 kW, Eintraege im Abstand der Gruppe). Die Zeit wird wie bei den
    Monatsdateien in Wanduhr-Sekunden des Miniservers umgerechnet (_ms_wall).
    Passt die Laenge nicht zum Eintragsformat -> None (unbekannte Antwort)."""
    size = 4 + 8 * nvals
    if len(body) % size:
        return None
    out = []
    for off in range(0, len(body), size):
        ts, *vals = struct.unpack_from("<I" + "d" * nvals, body, off)
        vals = [v if math.isfinite(v) else None for v in vals]
        out.append((_ms_wall(ts), vals))
    out.sort(key=lambda r: r[0])
    return out
