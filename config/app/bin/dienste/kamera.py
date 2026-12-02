"""Kamera-Dienst: ein Abruf je Kamera fuer alle Panels (CamHub), MJPEG-Weitergabe an die
Panels (mjpeg_handler). Aus webvisu verschoben; W = Modulnamen von webvisu."""
from __future__ import annotations

import asyncio
import contextlib
import re
import time
from typing import TYPE_CHECKING

import aiohttp
from aiohttp import web
from gemeinsam import SINGLE_WAIT_S, log

if TYPE_CHECKING:
    from app import App


class CamHub:
    """EINE Verbindung zur Kamera je Tuerstation, verteilt an beliebig viele
    Betrachter (Panels, Laptop, Klingel-Popup).

    Frueher beendete jede neue Anfrage den laufenden Stream derselben Kamera
    (viele Tuerstationen, u.a. DoorBird, erlauben nur wenige Betrachter). Schaute
    ein zweites Geraet das Dashboard an - z.B. morgens der Laptop -, riss das dem
    Wandpanel den Stream ab; dessen <img> zeigte dann das letzte Bild "haengend"
    weiter, ohne Fehler und damit ohne Neuaufbau.

    Jetzt: der Verteiler liest die Kamera einmal, zerlegt den MJPEG-Strom in
    Einzelbilder und schickt sie mit eigener Trennmarke an alle Betrachter.
    Bricht die Kamera ab (Neustart, WLAN, Timeout), baut er die Verbindung im
    Hintergrund neu auf - die Verbindung zum Browser bleibt dabei offen und das
    Bild laeuft danach einfach weiter. Ohne Betrachter wird die Kamera getrennt."""

    BOUNDARY = "loxpanelframe"
    RETRY_S = 3.0

    def __init__(self, uuid: str, url: str, auth):
        self.uuid, self.url, self.auth = uuid, url, auth
        self.subs: set[asyncio.Queue] = set()
        self.last: bytes | None = None          # letztes Bild -> neuer Betrachter sieht sofort etwas
        self.seq = 0                             # Nummer von `last` (?single=1&after=: nur neue Bilder)
        self.task: asyncio.Task | None = None
        self.ok = False                          # Kamera liefert gerade
        self._idle = None                         # Nachlauf-Timer ohne Betrachter

    def same(self, url: str, auth) -> bool:
        return self.url == url and self.auth == auth

    IDLE_KEEP_S = 60.0                           # nach dem letzten Betrachter noch so lange verbunden bleiben

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=3)
        if self.last:
            q.put_nowait(self.last)
        self.subs.add(q)
        if self._idle:            # schnell zurueckgeschaltet -> Verbindung bleibt
            self._idle.cancel()
            self._idle = None
        if not self.task or self.task.done():
            self.task = asyncio.create_task(self._run())
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self.subs.discard(q)
        if not self.subs and self.task and not self.task.done() and not self._idle:
            # Erst nach einer Weile ohne Betrachter trennen: beim Umschalten zwischen
            # Kameras (Pillen) ist die Verbindung dann sofort wieder da.
            self._idle = asyncio.get_running_loop().call_later(self.IDLE_KEEP_S, self._idle_stop)

    def _idle_stop(self) -> None:
        self._idle = None
        if not self.subs and self.task and not self.task.done():
            self.task.cancel()                   # keiner schaut mehr -> Kamera freigeben

    def stop(self) -> None:
        if self._idle:
            self._idle.cancel()
            self._idle = None
        if self.task and not self.task.done():
            self.task.cancel()

    def _push(self, frame: bytes) -> None:
        if not frame:
            return
        self.last = frame
        self.seq += 1
        for q in list(self.subs):
            if q.full():                         # langsamer Betrachter: aeltestes Bild verwerfen
                with contextlib.suppress(asyncio.QueueEmpty):
                    q.get_nowait()
            with contextlib.suppress(asyncio.QueueFull):
                q.put_nowait(frame)

    async def _run(self) -> None:
        fails = 0                                # Fehlversuche in Folge -> wachsende Pause
        while self.subs or self._idle:
            sess = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=30))
            try:
                async with sess.get(self.url, auth=self.auth) as up:
                    if up.status != 200:
                        raise aiohttp.ClientError(f"camera status {up.status}")
                    ct = up.headers.get("Content-Type", "")
                    m = re.search(r'boundary="?([^";]+)"?', ct)
                    mark = (b"--" + m.group(1).lstrip("-").encode()) if m else None
                    buf = b""
                    async for chunk in up.content.iter_any():
                        if not self.ok and fails:
                            log.info("Kamera %s liefert wieder", self.uuid[:8])
                        self.ok = True
                        fails = 0
                        buf += chunk
                        buf = self._frames(buf, mark)
                        if len(buf) > 8 * 1024 * 1024:   # Unsinn vom Geraet nicht unbegrenzt puffern
                            buf = b""
                    if buf and not mark:                  # Einzelbild statt Stream
                        self._push(buf)
            except asyncio.CancelledError:
                await sess.close()
                raise
            except Exception as e:                       # jeder Fehler -> neuer Versuch, nie still enden
                fails += 1
                # Einmal sichtbar, danach leise (Kamera offline -> sonst alle 3 s eine Zeile)
                (log.info if fails == 1 else log.debug)("Kamera %s: %s - neuer Versuch in %.0f s",
                                                        self.uuid[:8], e, self._wait(fails))
            finally:
                self.ok = False
                if not sess.closed:
                    await sess.close()
            if self.subs or self._idle:
                await asyncio.sleep(self._wait(fails))

    def _wait(self, fails: int) -> float:
        """Pause vor dem naechsten Versuch: 3 s, dann wachsend bis 30 s bei Dauerausfall."""
        return min(30.0, self.RETRY_S * 2 ** max(0, fails - 1))

    def _frames(self, buf: bytes, mark: bytes | None) -> bytes:
        """Vollstaendige JPEG-Bilder aus dem Puffer an die Betrachter, Rest zurueck."""
        if mark:
            while True:
                a = buf.find(mark)
                if a < 0:
                    return buf[-len(mark):] if len(buf) > len(mark) else buf
                b = buf.find(mark, a + len(mark))
                if b < 0:
                    return buf[a:]
                part = buf[a + len(mark):b]
                h = part.find(b"\r\n\r\n")
                body = part[h + 4:] if h >= 0 else part
                s0 = body.find(b"\xff\xd8")
                e0 = body.rfind(b"\xff\xd9")
                if s0 >= 0 and e0 > s0:
                    self._push(body[s0:e0 + 2])
                buf = buf[b:]
        # ohne Trennmarke: JPEG-Start/-Ende suchen
        while True:
            s0 = buf.find(b"\xff\xd8")
            if s0 < 0:
                return b""
            e0 = buf.find(b"\xff\xd9", s0 + 2)
            if e0 < 0:
                return buf[s0:]
            self._push(buf[s0:e0 + 2])
            buf = buf[e0 + 2:]


async def mjpeg_handler(request: web.Request) -> web.StreamResponse:
    """MJPEG der Tuerstation (mit Auth) an den Browser - ueber den CamHub, damit
    alle Betrachter dieselbe EINE Kamera-Verbindung teilen (siehe CamHub).

    Eigene ClientSession je Verteiler (nicht icon_session): mit dem SSL-Connector
    der icon_session liefert die Mobotix nur ein Einzelbild statt des Streams."""
    app: App = request.app["app"]
    uuid = request.query.get("id", "")
    ent = app.intercom_cfg.get(uuid)
    url = ent.get("url") if isinstance(ent, dict) else ent
    if not url:
        return web.Response(status=404)
    auth = None
    if isinstance(ent, dict) and ent.get("user"):
        auth = aiohttp.BasicAuth(ent.get("user", ""), ent.get("pass", ""))

    # Bildrate je Betrachter begrenzen (?fps=): das Dashboard-Widget braucht keine
    # 15 Bilder/s - schwache Panels (Shelly) muessten jedes Bild dekodieren.
    try:
        fps = max(0.0, min(30.0, float(request.query.get("fps", "0"))))
    except ValueError:
        fps = 0.0
    gap = 1.0 / fps if fps else 0.0

    hub = app._cam_hubs.get(uuid)
    if hub and not hub.same(url, auth):          # URL/Zugang geaendert -> neu
        hub.stop()
        hub = None
    if not hub:
        hub = app._cam_hubs[uuid] = CamHub(uuid, url, auth)
    q = hub.subscribe()

    # Erstes Bild abwarten: kommt binnen 12 s keins, Fehler melden (das Panel
    # versucht es dann nach 8 s erneut und zeigt "Kamera nicht erreichbar")
    try:
        first = await asyncio.wait_for(q.get(), timeout=12)
    except asyncio.TimeoutError:
        hub.unsubscribe(q)
        return web.Response(status=502, text="camera unreachable")
    except BaseException:
        hub.unsubscribe(q)                       # Anfrage abgebrochen: Betrachter abmelden (sonst bleibt die Kamera verbunden)
        raise

    # ?single=1: nur das aktuelle Einzelbild (schwache Panels holen so 1-2 Bilder/s,
    # statt einen Dauerstrom zu dekodieren - der Speicher des Browsers bleibt begrenzt).
    # Der Verteiler bleibt danach noch IDLE_KEEP_S verbunden, das naechste Bild ist frisch.
    # &after=<Nummer>: das Panel hat dieses Bild schon -> kurz auf ein neues warten statt dasselbe
    # noch einmal zu schicken (liefert die Kamera langsamer als abgefragt, sparen Netz, Dekodieren
    # und Zeichnen am Panel; Antwort 204 = weiter das bisherige Bild zeigen). X-Seq = Nummer des Bildes.
    if request.query.get("single"):
        try:
            while not q.empty():
                first = q.get_nowait()
            if hub.last is not None and request.query.get("after") == str(hub.seq):
                try:
                    await asyncio.wait_for(q.get(), timeout=SINGLE_WAIT_S)
                except asyncio.TimeoutError:
                    return web.Response(status=204, headers={"Cache-Control": "no-cache, no-store", "X-Seq": str(hub.seq)})
        finally:
            hub.unsubscribe(q)                   # auch bei abgebrochener Anfrage (Panel bricht beim Umschalten ab)
        if hub.last is not None:
            first = hub.last                     # neuestes Bild, passend zu hub.seq
        return web.Response(body=first, content_type="image/jpeg",
                            headers={"Cache-Control": "no-cache, no-store", "X-Seq": str(hub.seq)})

    bnd = CamHub.BOUNDARY
    resp = web.StreamResponse(status=200, headers={
        "Content-Type": f"multipart/x-mixed-replace; boundary={bnd}",
        "Cache-Control": "no-cache, no-store"})
    try:
        await resp.prepare(request)
        frame = first
        while True:
            head = (f"--{bnd}\r\nContent-Type: image/jpeg\r\nContent-Length: {len(frame)}\r\n\r\n").encode()
            # Timeout auf das Schreiben: liest ein eingefrorener Browser nicht mehr
            # mit, wird er abgehaengt statt die Verteilung aufzuhalten.
            await asyncio.wait_for(resp.write(head + frame + b"\r\n"), timeout=15)
            sent = time.monotonic()
            # Kommt lange kein Bild (Kamera still), regelmaessig pruefen, ob der
            # Browser noch da ist - sonst haelt ein verwaister Betrachter die Kamera ewig.
            while True:
                try:
                    frame = await asyncio.wait_for(q.get(), timeout=20)
                    break
                except asyncio.TimeoutError:
                    if request.transport is None or request.transport.is_closing():
                        raise ConnectionError("Betrachter weg")
            if gap:
                # Bis zum naechsten erlaubten Zeitpunkt warten, dann das NEUESTE Bild nehmen
                wait = gap - (time.monotonic() - sent)
                if wait > 0:
                    await asyncio.sleep(wait)
                while not q.empty():
                    frame = q.get_nowait()
    except (aiohttp.ClientError, ConnectionError, asyncio.CancelledError, asyncio.TimeoutError):
        pass                                     # Betrachter weg (Seite zu, WLAN) - kein Fehler
    finally:
        hub.unsubscribe(q)
    return resp
