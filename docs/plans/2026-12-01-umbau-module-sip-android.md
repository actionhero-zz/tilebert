# tilebert: Neustrukturierung, SIP und Android-Server (Plan, Stand 2026-12-01)

Ziel: `webvisu.py`, `panel.html` und `config.html` schrittweise in thematische
Dateien teilen, ohne Verhalten zu aendern. Die Grenzen so ziehen, dass SIP-Gegensprechen
und ein Server in einer Android-App spaeter ohne zweiten Umbau passen.

Abgestimmt mit drei Fachrollen (Backend-Architekt, Frontend/WebView, Release/QA);
deren Einwaende sind unten eingearbeitet und, wo moeglich, nachgemessen.

## 1. Ausgangslage (gemessen)

| Datei | Umfang | Aufbau |
|---|---|---|
| `bin/webvisu.py` | 15.100 Zeilen | Klasse `App` 9.700 Zeilen, 346 Methoden; groesste `_view_control_body` (771, if/elif je Typ, 54 Typen), `__init__` (220), `_sanitize_panels` (205); dazu 218 Modulfunktionen, davon 66 HTTP-Handler (2.000 Zeilen) |
| `bin/bausteine/` | 13 Familien | Kachel-Funktionen, Registry `kachel_fuer(t)` (Schritt 1 erledigt) |
| `panel.html` | 198 KB CSS, 344 KB JS | 349 Funktionen, globaler Scope, 33 Abschnitte |
| `config.html` | 162 KB CSS, 399 KB JS | 385 Funktionen, 25 Abschnitte; `i18n.js` separat |

- Auslieferung: aiohttp, gzip, ETag, `no-cache`. Kein Build-Schritt.
- Betrieb: LoxBerry baut das Docker-Image beim Update lokal aus `config/app` (`COPY . .`). Kein Rueckfall-Image.
- Tests: Quickcheck (statisch, Server, Browser gegen Simulator); Golden-Master `qa/golden` (122 Ansichten). Alle 54 Typen mit eigener Detailseite sind im Simulator vorhanden (geprueft).
- Toter Code: Split-Pane je Tab (Server liefert `panes` immer leer; im Panel rund 49 Stellen, im Server Pruefen/Speichern von `ui.panes`).
- Feste Bezuege auf die grossen Dateien: 8 Stellen im Quickcheck (z. B. QC-S09 liest `config.html`).

## 2. Entscheidungen

| Frage | Entscheidung | Grund |
|---|---|---|
| Typ-Helfer | Funktionen mit `app`-Parameter in der Familie, keine Mixins | einstimmig: testbar, keine versteckten Abhaengigkeiten, passt zu `bausteine/` |
| Reihenfolge | Server zuerst, dann Panel, dann Konfiguration | einstimmig: Server ist per Golden/HTTP pruefbar; Frontend-Split ist das groessere Geraeterisiko |
| Frontend-Format | klassische Skripte, gemeinsamer globaler Scope, keine ES-Module | Shelly-WebView (Android < 10); kein Build-Schritt |
| Anzahl Dateien je Seite | Quelle in thematischen Dateien; ausgeliefert hoechstens 5 Teile (Server fuegt zusammen) | weniger Anfragen auf dem Shelly; Quellcode bleibt klein |
| Cache | jede Teil-URL mit `?v=<Version>-<Hash>`, HTML `no-cache` | kein Mischstand alter/neuer Teile nach Update |
| `W`-Namensraum | bleibt bis Phase 1.6, dann durch Importe aus `gemeinsam.py` ersetzt | kein Zirkelimport, Familien unabhaengig von webvisu |

## 3. Regeln fuer jeden Schritt
- Ein Schritt = ein Commit = eine Familie, ein Dienst oder ein Abschnitt. Verschieben mechanisch per Skript, nie gleichzeitig umschreiben.
- Vorher `qa/golden/run.sh save`, nachher `check`: 0 Abweichungen ausser bekannter Simulator-Drift. Dazu Quickcheck pre.
- Keine Funktionsaenderung waehrend einer Phase ohne eigenen Commit.
- Release als Vorabversion erst am Phasenende.
- Abbruch: Wenn ein Schritt nicht in einer Sitzung golden-gleich wird, zuruecknehmen und kleiner schneiden.

## 4. Phase 0: Sicherheitsnetz und Aufraeumen (1 Sitzung)
- 0.1 Golden erweitern: zweites Profil mit Kachel-Optionen und Dashboard-Daten (`saver`), Detailseiten mit `range`/`entry`/`tab`, und ein API-Abbild: alle GET-Routen ohne Seiteneffekt mit Status-Code und JSON-Schluesseln (Vertragstest fuer Panel, Agent, TbViewer).
- 0.2 Quickcheck entkoppeln: die 8 festen Bezuege auf `panel.html`/`config.html` ueber eine Hilfsfunktion fuehren, die spaeter alle Teildateien liest.
- 0.3 Toten Split-Pane-Code entfernen (Panel + Server), Golden + Browser-Check.
- 0.4 Rueckfall beim Update: `loxpanel-ctl.sh` taggt vor dem Neubau das laufende Image als `loxpanelfav:previous` und startet es, wenn der neue Container nicht gesund wird.
- 0.5 `docs/ARCHITEKTUR.md`: Zielbild, Modulgrenzen, Importregeln.

## 5. Phase 1: Server (3 bis 4 Sitzungen)
Zielstruktur `bin/`:
```
webvisu.py     Start: Logging, App bauen, Routen eintragen
app.py         App: Zustand, haelt die Dienste
gemeinsam.py   Konstanten und reine Helfer (ersetzt W)
konfig.py      Pfade an EINER Stelle, Laden/Pruefen/Speichern (_sanitize_*); unbekannte Schluessel bleiben erhalten
miniserver.py  Verbindung, Struktur, Befehle (command, gesichert, Zentral)
verteilung.py  Tick, Senden, Drosseln
bausteine/     je Familie: Kachel, Detail, Typ-Helfer
seiten/        Tabs, Gruppen, Raster, Widget-Daten, Dashboard
dienste/       audio, intercom (spaeter SIP), front, statistik, geraete (adb/Agent/Kiosk)
routen/        HTTP-Handler je Thema, duenn
```
- 1.1 Detail-Kette nach `bausteine/` (`@detail`, gleiche Registry-Logik). Skript wie bei den Kacheln.
- 1.2 Typ-Helfer als Funktionen mit `app` in die Familien.
- 1.3 HTTP-Handler nach `routen/` (Vertragstest aus 0.1 muss gleich bleiben, keine URL-Aenderung).
- 1.4 `konfig.py` (Voraussetzung Android: keine LoxBerry-/Docker-Pfade im Kern).
- 1.5 Dienste aus `App` loesen; Dienst bekommt `app` im Konstruktor.
- 1.6 `W` durch `gemeinsam.py` ersetzen.
- Reihenfolge geaendert (2026-12-02): 1.6a vor 1.4b. 1.6a verschiebt die reinen Konstanten/Helfer
  (ohne `global`-Zustand, ohne App) nach `gemeinsam.py`, `miniserver.py`, `zugang.py` und
  `dienste/geraete.py`; erst danach haengen die `_sanitize_*` (1.4b) nicht mehr an webvisu.
  Konstanten fuer die Pruefung liegen in `gemeinsam`, das `konfig` importiert; die Pruefung
  selbst darf deshalb nicht in `konfig.py` (Zirkel), sondern kommt in ein eigenes Modul darueber.
  Bleibt fuer 1.5: Miniserver-Zeit (`_MS_OFF`, `_IRC_BASE` mit `global`), `CamHub`, Handler.
- 1.5 erledigt (2026-12-02) in Teilschritten a-l: statistik, front, geraete, audio, verteilung,
  seiten/tabs, seiten/zentral, seiten/modus, seiten/ansicht, miniserver, ws/kamera, App -> app.py. Je Schritt
  Golden 0 Abweichungen; POST-Rundlaeufe alt/neu gleich; ws_selftest Teil 5 repariert. Nicht im Simulator
  pruefbar (Echttest vor Release): Audioserver-Verbindung, Kamera/MJPEG. Miniserver-Zeit mit `global` bleibt
  in webvisu (kommt mit 1.6 in einen Zustand an app).
- 1.6 erledigt (2026-12-02): Miniserver-Zeit nach `mszeit.py` (behob veraltete W-Kopien von
  `_MS_OFF`/`_IRC_BASE` und einen NameError in der IRC-Kalibrierung, beide aus dem Umbau, nie
  released), W -> direkte Importe (Blattmodule) bzw. `import paket.modul` (Themenmodule), letzte
  Definitionen aus webvisu verteilt, `W`/`einrichten` entfernt. webvisu.py: 15100 -> 329 Zeilen.
  Neu: tools/zeit_selftest.py.
Fertig, wenn: keine Datei ueber 2.000 Zeilen, Golden + Vertragstest + Quickcheck gruen, Docker-Image baut aus dem Plugin-ZIP.

## 6. Phase 2: Panel (2 bis 3 Sitzungen)
- Quelle `webfrontend/html/panel/*.css|*.js`, Auslieferung `/panel/teil/<n>?v=…` (hoechstens 5 Teile, Server fuegt zusammen).
  - Geaendert (2026-12-03): statt Teil-URLs setzt der Server die Teile wieder zu EINER Datei zusammen
    (`<!--#teil panel/x.css-->`, `konfig.seite_bauen`). Ausgeliefert byte-gleich wie vorher: ein Request auf
    dem Shelly, kein Cache-Mischstand, kein `?v=` noetig; Pruefung je Schritt per Byte-Vergleich.
  - 2.1 erledigt (2026-12-03): Mechanismus + CSS in 6 Teile (`panel/01-grund.css` … `06-bedienelemente.css`),
    Schnitte nur auf oberster Ebene. Auslieferung, gzip und ETag byte-gleich, Golden 308/0, Quickcheck gruen.
  - 2.2 erledigt (2026-12-03): JavaScript in 7 Teile (`panel/10-kern.js` … `16-geraet.js`), jeder Teil einzeln
    parsebar (keine zerschnittene Funktion), Auslieferung byte-gleich (gleicher ETag wie vor Phase 2).
    QC-S12 ueberspringt ausgelagerte .js/.css beim Suchen sichtbaren HTML-Texts (wie vorher <script>/<style>).
    Shelly-Boot-Test entfaellt: ausgelieferte Bytes unveraendert.
- Reihenfolge: CSS, dann JS: kern (Zustand, WebSocket, Navigation), oberflaeche (Popups, Brotkrumen, Alarm), kacheln + detail, dashboard + widgets, geraet (Kamera, Nacht, Kiosk-Bruecke).
- Je Schritt: Quickcheck-Browser, Screenshot-Vergleich 480×480, 960×480, 1024×768, Handy; Konsole fehlerfrei; Boot-Test auf dem echten Shelly X2i mit Ladezeit vorher/nachher.

## 7. Phase 3: Konfiguration (2 Sitzungen)
Gleiches Verfahren; `i18n.js` bleibt; QC-S09 liest alle Teile.
- Erledigt (2026-12-03): CSS in 5, JavaScript in 6 Teile unter `config/`, `config.html` 404 Zeilen. Auslieferung
  byte-gleich (auch gzip), QC-S09 unveraendert 896 Texte, Quickcheck gruen.

### 7.1 Nachtrag UI-Pruefung (2026-12-03)
Bibliotheken aus der kuratierten Liste (base-ui, cmdk, Sonner, recharts, dnd kit, Virtuoso) passen nicht: alle React/npm, das Projekt hat keinen Build und laeuft offline. Uebernommen werden nur ihre Muster, nativ:
- Erledigt: Befehlspalette als Combobox (ARIA, modal, Fokus-Ruecksprung); Snackbar mit Live-Region nur fuer Text, Pause bei Maus/Fokus, 10 s bei Rueckgaengig. Neue Meldung ersetzt die alte samt Rueckgaengig (bewusst, Aenderungen gelten erst nach dem Speichern).
- Offen, eigene Phase: die 5 Overlays der Konfiguration auf `<dialog>` mit `showModal()` umstellen (Fokus-Falle, Escape, Hintergrund sperren, Fokus-Ruecksprung vom Browser). Dabei beachten: `cancel`-Ereignis bei ungespeicherten Aenderungen abfangen (`tryClose`), Hintergrundklick ueber Klickposition erkennen, z-index-Staffel entfaellt durch Top-Layer. Neue Dialoge gleich so bauen.

## 8. Danach: SIP-Gegensprechen (eigener Plan)
Original: Server spricht SIP mit der Loxone Intercom Gen 1 (`sip_call.py`, `intercom_talk.py`), die App bringt Mikrofon/Lautsprecher per RTP/G.711.
- Server: Dienst `dienste/intercom/sip.py`, getrennt von der Familie `intercom` (die zeigt nur Knoepfe).
- Panel: nur in TbViewer (Browser ohne HTTPS bekommen kein Mikrofon); Java-Klasse fuer RTP/G.711, JS-Bruecke `lpHost.talk(start|stop)`.
- Freigabe je Geraet, Standard aus.
- Vorab klaeren: Intercom Gen 2 (kein SIP) bleibt aussen vor; RTP durch das Docker-Netz (Portbereich oder Host-Netz nur fuer RTP); Zusammenspiel mit Klingel-Vollbild und Nachtmodus.

## 9. Danach: Android-App mit eigenem Server (eigener Plan)
Original: Chaquopy bettet Python 3.11 ein, `ServerService` startet den Server, WebView zeigt `127.0.0.1:8099`.
- Voraussetzung: Phase 1.4/1.5 (Pfade aus `konfig.py`, adb/Docker nur im Dienst `geraete`, der fehlen darf).
- Abhaengigkeiten: aiohttp und cryptography gibt es als Chaquopy-Wheels; alles andere reines Python.
- Eigene App-Variante mit Gradle-Build; TbViewer bleibt schlank (heute ohne Gradle auf dem Pi gebaut).
- Ein Geraet ist Server und Panel; weitere Panels verbinden sich zu ihm. Sicherung ueber Download in der Konfiguration statt LoxBerry-Cron.

## 10. Einwaende der Fachrollen und wie sie behandelt sind

| Einwand | Behandlung |
|---|---|
| Golden deckt die Detail-Kette nicht ab | nachgemessen: alle 54 Detail-Typen sind im Simulator; ergaenzt um zweites Profil und Routen-Parameter (0.1) |
| API-Aenderungen bleiben unbemerkt | Vertragstest der GET-Routen (0.1), Pflicht vor 1.3 |
| QC mit festen Dateibezuegen bricht | 0.2 vor jedem Split |
| Shelly: viele Anfragen, Cache-Mischstand | hoechstens 5 Teile, versionierte URLs, Messung auf echtem Geraet |
| Kein Rollback beim Update | 0.4 Rueckfall-Image |
| Zirkelimporte durch `W`/`app` | `gemeinsam.py` in 1.6; Familien importieren nie webvisu |
| Unbekannte JSON-Schluessel gehen verloren | Regel fuer `konfig.py` (bleiben erhalten), Roundtrip-Test |

## 11. Aufwand
Phase 0: 1 Sitzung · Phase 1: 3 bis 4 · Phase 2: 2 bis 3 · Phase 3: 2. Zusammen etwa 8 bis 10 Sitzungen, je Phase eine Vorabversion.
