# Umsetzungsplan nach der Teamprüfung (Stand 2026-12-22, Fassung 3)

**Ziel:** Das Panel sagt die Wahrheit und schaltet nur, was gemeint war; ein Fremder kommt nach der Installation ohne Neuladen zum ersten Panel.
**Status:** Freigegeben am 2026-12-22, Reihenfolge wie unten. Kein Halten für Tore; stabile Version nach ausführlichen Tests.
**Grundlage:** 0.21.17 (`d5eba21`) plus uncommittete Korrekturen im Arbeitsbaum (geplant als 0.21.18). Nachstellskripte und Start der Demo: Notiz `LIESMICH.md` im Archivordner der Teamprüfung, Unterordner `umsetzung/`. Pfade unten ab `config/app/`; `P/` = `webfrontend/html/panel/`, `C/` = `webfrontend/html/config/`. Zeilen vom 2026-12-22, vor dem Ändern nachsehen.

## Regeln für jedes Paket
- `git fetch origin`, Arbeitsbaum ansehen. Vor jedem Commit den Nutzer fragen. Dateien einzeln hinzufügen, kein `git add -A`.
- Ablauf: Test schreiben, rot sehen → ändern → grün → alle früheren Pakettests → `tilebert-qc pre` → fragen → Commit `0.21.x: Titel` → Push `main`, Spiegel, Tag → ZIP mit `--prefix=loxpanelfav/` → `gh release create … -R actionhero-zz/tilebert --prerelease --verify-tag` → `tilebert-qc pm`. Push, Tag und Release in einem Zug.
- Version in `plugin.cfg`, `prerelease.cfg`, `APP_VERSION` (`bin/gemeinsam.py`); Changelog oben in `README.md`; neue Texte in `i18n.js` (QC-S09).
- Tests nach `qa/archiv/test_02xx_*.mjs`, gegen eine eigene Demo (`TB_URL`), nie gegen eine echte Anlage, kein adb. Mit echten Tipps (`touchscreen.tap`, `locator.tap`), nicht `el.click()`. „Rot“ = schlägt heute fehl, „Gegenprobe“ = ist heute schon richtig und muss es bleiben.
- `qa/golden` braucht den Simulator `lpsim`, den es auf dem HP nicht gibt. Ersatz für geänderte Serverausgaben: `werkzeuge/demo/last-server.py` mit `fest` vor und nach der Änderung; dafür in einen Ordner mit `demo.py` aus `umsetzung/` legen (die in `werkzeuge/demo` hat keine Fensterüberwachung); Unterschiede nur an den genannten Stellen.
- Kommentare deutsch ohne Umlaute. 480 × 480 und 960 × 480 prüfen. Keine Abstriche an Optik, Animation, Funktion.
- Rückweg immer: vorige Vorabversion installieren. Kein Paket ändert das Format von `panels.json` oder `theme.json`.
- Nach jeder Version bekommt der Nutzer die genannten Handgriffe fürs Gerät. Die nächste beginnt erst nach seiner Rückmeldung.
- Zeiten: geschätzte Arbeitszeit des Agenten samt Testläufen, ohne Warten auf Freigabe und Geräteprüfung.

## Reihenfolge
| Version | Pakete | Für wen spürbar | Zeit |
|---|---|---|---|
| 0.21.18 | 0 vorhandene Korrekturen | alle | 20 Min |
| 0.21.19 | 1 Nichts schaltet aus Versehen, 2 Alarmbild | alle | 60 Min |
| 0.21.20 | 3 Fenster und Rollläden stimmen, 4 nach einer Verbindungslücke | alle; Wecker nur, wo eingeschaltet | 75 Min |
| 0.21.21 | 5 Erste Einrichtung, 7 kein stilles Überschreiben | vor allem neue Nutzer; Überschreiben selten | 75 Min |
| 0.21.22 | 6 Nichts abgeschnitten, nichts wandert | alle | 35 Min |
| dieselbe Nummer | S als stabil freigeben | alle im stabilen Kanal | 10 Min |
| ohne | V Versuch Lesbarkeit, jederzeit | Wandpanels | Nutzer 5 Min |

Abhängig: 2 nach 1, 4 nach 2 (gemeinsames Alarmobjekt), 7 nach 5 (gleiche Speicherfunktionen). Abbruchpunkt nach jeder Version. S immer zuletzt: `release.cfg` darf nie höher stehen als eine spätere Vorabversion.

---

## Paket 0: 0.21.18
- **Nutzen:** Die Korrekturen vom 21.12., das neutrale Lampensymbol und die geringere Last kommen aufs Gerät.
- **Umfang:** die 21 geänderten Dateien des Arbeitsbaums plus eine Nachbesserung. Nicht dazu: Pakete 1–7.
- **Änderung:** `bin/seiten/ansicht.py` 108–111: Bei Licht aus wird `color` immer verworfen, auch eine selbst gesetzte Kategoriefarbe (`theme.categories`). Nur die mitgelieferte Vorgabefarbe (`theme.example.json`) verwerfen, eine abweichende bleibt (`App._cat_eigen`).
- **Abnahme:** `werkzeuge/demo/pruef-0218.mjs` grün. Rot: Licht aus mit eigener Kategoriefarbe → Farbe bleibt.
- **Risiko:** Größter Eingriff ist das Verbergen der Kacheln unter dem Ruhebild (`svdeck`, `P/16-geraet.js`).
- **Am Gerät:** Ruhebild öffnen und schließen; Klingel, während es offen ist; Audio: Play, Lautstärke, Titel vor an Widget und Baustein.

## Nachtrag aus dem Livetest von 0.21.18 (2026-12-22)
Alle vier Punkte gab es schon vor 0.21.18. **Erledigt mit 0.21.19**, zusammen mit den Paketen 1 und 2.
- Eingeschaltete Lampe mit weißem Farblicht ist auf weißer Kachel unsichtbar (`bin/bausteine/licht.py` 24/81: `colorFixed` = Live-Farbe, gesehen `#ffffff`, `#d5d5d5`). Reicht der Kontrast zur Kachelfläche nicht (unter 1,5 : 1, auch im Design „dunkel“ prüfen), das Lampengelb `#f2c14e` nehmen; echte Farben bleiben.
- `_alarm_next_text` (`bin/bausteine/wecker.py`) zeigt einen vergangenen Zeitpunkt („Heute 09:00“ um 18:15), wenn der Miniserver `nextEntryTime` nicht weiterstellt. Liegt er zurück und klingelt nichts: bei täglichem Eintrag den nächsten Tag nennen, sonst nur die Uhrzeit ohne „Heute“.
- Präsenzmelder: Kachel zeigt nur den Loxone-Text („Aus / Gesperrt“), die Detailseite „Präsenz aktiv“. Kachel: „Anwesend“/„Abwesend“ zuerst, Loxone-Text dahinter.
- NFC Code Touch: Fünf Ausgänge in einer Reihe, lange Namen laufen aus der Taste (960 × 480 und Handy). Umbrechen auf zwei Reihen oder Schrift anpassen.

- **Erledigt mit 0.21.22:** NFC-Tasten am Handy (411 px): „Postbotenfunktion“ läuft noch 7 px über den Rand. Bis 440 px Breite zwei statt drei Tasten je Reihe.

## Paket 1: Nichts schaltet aus Versehen
- **Nutzen:** Wischen über eine Taste schaltet nichts. Ein Doppeltipp an der Alarmanlage kehrt den eigenen Befehl nicht um. Ein Tipp in dem Moment, in dem ein Alarm erscheint, trifft keine Alarmtaste.
- **Umfang:** S1, S2 (beide Richtungen), M32, E8. Nicht dazu: 1 s Halten; Halten-Tasten; Regler, −/+ und Lautstärke (reagieren weiter beim Aufsetzen).
- **Änderung:**
  - `P/13-kacheln.js` 371, 377: `.tswitch`, `.tapbtn` von `pointerdown` auf `click` mit `ev.stopPropagation()`, wie `.updown .ub`. Der Kachel-Klick (415) nimmt beide schon aus.
  - `P/12-detail.js` 975: Tasten der Aktionsreihe mit `cmd` und ohne `hold` auf `click`; Halten, Menü und Navigation bleiben auf `pointerdown`. Ebenso `.shade .sbar[data-dir]` (13).
  - **Jeder neue `click`-Handler prüft zuerst `if(_pressEl!==taste) return;`** (`_pressEl` = Element unter dem aufsetzenden Finger, `P/11-oberflaeche.js` 474). Menüs, Navigation und der Tipp neben ein Menü reagieren schon beim Aufsetzen; der `click` träfe sonst die Taste, die danach unter dem Finger liegt (gleiches Problem wie `qsEatClick`, `P/15-dashboard.js` 444). Zusätzlich den Befehl beim Aufsetzen merken und nur senden, wenn er beim Loslassen noch derselbe ist: Hält der Rollladen genau dazwischen an, würde aus „Stopp“ sonst eine neue Fahrt.
  - Tausch-Sperre: `detail_alarm` (`bin/bausteine/sicherheit.py`) gibt Zellen `"swap": True`, außer wenn ein Alarm ansteht. `bindCell` legt `btn._swap` ab, der Handler liest `btn._swap` (nicht `c`, das veraltet beim Nachziehen). Am Anfang von `updatePanel`, vor einem Neuaufbau: Haben sich die Befehle der Aktionsreihe derselben Ansicht geändert und wurde innerhalb der letzten 15 s ein eigener Befehl **gesendet**, `_swapBis = Date.now()+1000`. Dafür Befehle an `g` merken.
  - Alarmbild (`P/11-oberflaeche.js`): Erscheint ein neuer Alarm, sperren alle Tasten des Bilds 1000 ms, auch die eines schon sichtbaren zweiten Alarms. Erneute Meldung desselben Alarms zählt nicht. Prüfung vor `toneOff`.
  - `design-system/README.md`: „Tasten schalten beim Loslassen. Ausnahmen: Halten-Tasten, Regler, −/+.“
- **Abnahme** (`test_0219_versehen.mjs`):
  - Rot: Wisch ab Schalter, Taster, Aktionstaste der Detailseite → kein Befehl. Doppeltipp „Unscharf“ und „Scharf“ bei 300, 600 ms und mit `delay=2` → kein **Gegenbefehl** (derselbe Befehl zweimal ist harmlos). Tipp bis 800 ms nach Erscheinen des Alarms → kein Befehl.
  - Gegenprobe: ein Tipp → ein Befehl, Detailseite öffnet nicht; erneuter Tipp nach 2 s wirkt; „Quittieren“ und „Unscharf“ bei anstehendem Alarm auf der Detailseite ohne Sperre; Halten-Tasten unverändert. Menü über einer Aktionstaste durch Tipp daneben schließen → kein Befehl; Menüeintrag über einer Taste → genau einer; Navigationstaste → kein Befehl auf der neuen Seite.
- **Risiko:** Schalten kommt um die Dauer des Fingertipps später. Ändert ein Live-Wert den Aufbau genau zwischen Drücken und Loslassen, geht der Tipp verloren. Wirkt es am Wandpanel träge oder unzuverlässig, nur die Umstellung der betroffenen Taste zurücknehmen.

## Paket 2: Alarmbild
- **Nutzen:** Scheitert „Quittieren“, steht es sichtbar da; läuft der Alarm trotzdem weiter, ebenso. Man liest zuerst, was und wo.
- **Umfang:** D1, M1, M33. Nicht dazu: Töne, neue Alarmarten, Änderung der Befehle `quit`/`confirm`/`mute`/`off`.
- **Ursache:** Hinweise (`--z-toast:80`, `P/01-grund.css` 24 und 607) liegen unter dem Alarmbild (`--z-alarm:90`). Der Fehler ist unsichtbar.
- **Änderung:**
  - Rückmeldung **im** Alarmbild statt über der Ebene: Ebenen bleiben unverändert (sonst lägen Hinweise über der PIN-Eingabe). `cmdAck` (`P/10-kern.js` 274) gibt `ok:false` mit Befehlsnummer weiter. Am Alarmobjekt speichern: `gesendet`, `fehler`, `noch`. `secRender` zeigt unter dem Zustand „Befehl nicht ausgeführt.“ bzw. 4 s nach angenommenem Befehl „Befehl angenommen. Alarm noch aktiv.“ Ohne Befehls-Monitoring (`cmdwatch` aus) nur den zweiten Text ohne „angenommen“.
  - Weitere Wege, die heute ebenfalls unter dem Alarmbild landen, genauso ins Alarmobjekt schreiben: „Keine Verbindung“ und „Keine Antwort“ (`P/10-kern.js` 266, 270). Mit PIN gibt es keine Befehlsnummer, die Antwort kommt als `cmdresult` (`P/14-verbindung.js` 518): 4 s ab dessen `ok:true`. Fordert der Server erst die PIN an, kommt vorher ein `ok:true` (`bin/routen/ws.py` 191); das gilt nicht als angenommen.
  - Groß der Bausteinname, bei Meldern die Ursache aus `a.sub` (Rauch, Wasser …), falls bekannt; darunter der Raum; „Alarm“ klein im Kopf. Nie „Einbruch“: Bausteine vom Typ „Alarm“ überwachen auch anderes. `P/04-widgets.css` `.secbig` 30–56 px nach Textlänge, höchstens zwei Zeilen.
  - Nach „Ausblenden“ bleibt „Alarm läuft: <Name>“ stehen, bis er endet. Platz unten mittig, nicht über Brotkrumen oder erster Kachelreihe.
- **Abnahme** (`test_0220_alarmbild.mjs`):
  - Rot: `fail=1`, „Quittieren“ → Fehlertext sichtbar im Alarmbild. Alarm bleibt nach angenommenem `quit` an → Text nach 4 s, übersteht erneutes Zeichnen. Verbindung getrennt, „Quittieren“ → Text sichtbar. Dasselbe mit PIN-gesicherter Anlage. Name groß; 24 Zeichen bei 480 × 480 vollständig. Ausblenden → Hinweis bis Alarmende.
  - Gegenprobe: PIN-Eingabe liegt über allem; zwei Alarme gleichzeitig bedienbar.
- **Risiko:** Das Alarmbild sieht anders aus; Bild vorher/nachher zeigen.
- **Am Gerät (0.21.19):** über einen kleinen Schalter wischen, dann antippen; bei passender Gelegenheit ein Probealarm mit eingeschaltetem Diagnose-Log. Den startet nur der Nutzer, Sirene und Benachrichtigungen können mitlaufen.

## Paket 3: Fenster und Rollläden stimmen
- **Nutzen:** Überschrift, Zeilen, Kachel und Statusleiste sagen dasselbe. „Alle zu“ heißt alle zu.
- **Umfang:** S3, S4, S5, M15, M25. Nicht dazu: „schließt …“ in der Zentrale; `numOffline` als Quelle (Zähler hängen teils auf 0).
- **Änderung:**
  - `patchLive` (`P/12-detail.js` 150): `.sv` (Text `it.val`, Klasse `b` aus `it.vb`) mitziehen. Reihenfolge der Zeilen bleibt.
  - Ein Leser für `windowStates`: `_fenster_bits(app, c) -> list[int|None]` (`bin/seiten/zentral.py` 115). Position bleibt erhalten; leer, keine Zahl, 0, Bit 32 → `None` = ohne Meldung. Fehlt der ganze Zustand, gilt wie heute `numOpen`/`numTilted`.
  - Alle Aufrufer anpassen: `_win_counts` (Z. 21, liefert künftig offen, gekippt, ohne Meldung), Z. 148, `_fenster_reihe` (163), `_fenster_sammel` (zeigt „ohne Meldung“ mit), `kachel_windowmonitor` (Text und `winpos`), `detail_windowmonitor`, `bin/seiten/tabs.py` 98–116.
  - Texte: „1 offen · 2 ohne Meldung“; „Alle geschlossen“ nur, wenn alle bekannt und zu. Status-Ampel (`tabs.py` 216–221): Ist etwas ohne Meldung und sonst nichts, „Nicht alles gemeldet“ statt „Alles ok“, neutral, keine Warnfarbe.
  - Zentral Beschattung: gemeinsame Funktion für Kachel (`bausteine/zentral.py` 29) und Seite (`seiten/zentral.py` 214): alle < 2 % „Alle offen“, alle ≥ 98 % „Alle zu“, einige < 2 % „n von m offen“, sonst „Teilweise zu“. Fehlende Position zählt nicht als offen.
  - „Wird scharf“ in `kachel_alarm` und `tabs.py` über dieselbe Prüfung wie `detail_alarm`.
  - `P/05-detail.css` 113: Symbol offener Fenster in `--ink`, nur `.scene.wv` (die Regel gilt sonst auch für laufende Bewässerung).
- **Abnahme** (`test_0221_zustaende.mjs`):
  - Rot: offene Liste, Fenster schließen → Zeile „geschlossen“. `32,32,…` und `0,0,…` → nicht „Alle geschlossen“, Ampel nicht „Alles ok“. `1,,1,4,1,1` → viertes Fenster offen. Jalousien 10 % → „Teilweise zu“. `armedDelay=20` → Kachel „Wird scharf“.
  - Gegenprobe: Jalousien 0 → „Alle offen“, 100 % → „Alle zu“; kein `windowStates` → Zähler; Sammelüberwachung zeigt offene Fenster mit Etage; Bewässerung unverändert.
- **Offen:** Was ein echter Miniserver bei Ausfall liefert. 0, leer und Bit 32 sind abgedeckt.
- **Risiko:** Ein Kontakt, der dauerhaft 0 liefert, steht künftig als „ohne Meldung“ da. Ins Changelog.

## Paket 4: Nach einer Verbindungslücke stimmt alles
- **Nutzen:** Kein roter Alarm, der längst vorbei ist; kein stummer Wecker; kein Ruhebild über einem klingelnden Wecker.
- **Umfang:** S6, S7, M12. Nicht dazu: schnellere Erkennung stiller Abbrüche.
- **Änderung:**
  - `bin/routen/ws.py` nach den Alarmnachrichten beim Verbinden: `{"t":"evsync","secOff":[…],"wakeOff":[…],"wake":[…]}`. `secOff`/`wakeOff` nennen nur Bausteine, deren Zustand **vorhanden und 0** ist, und nur bei `app.ms_up` (nicht `ms_ok`: das gilt auch 10 s nach dem Start mit leeren Zuständen). `wake` nur bei `alarmsEnabled` und `_wants("wake", …)`, sonst weckten Bewässerungs- oder Rollladenwecker.
  - `evsync` einmal nachsenden, sobald nach einem Serverstart die Zustände da sind: Der erste Wert 0 gilt nicht als Wechsel (`bin/app.py` 1682), das Bild bliebe sonst rot.
  - Panel (`P/14-verbindung.js`): entfernt nur Genanntes, startet einen fehlenden laufenden Wecker. Eigener Merker `_weckt` (nicht am Ton erkennen, der kann aus sein).
  - `secAlarm`: Meldet der Server denselben laufenden Alarm erneut, bleiben `hidden` und die Rückmeldungen aus Paket 2 erhalten, kein neuer Ton.
  - `P/16-geraet.js`: `resetIdle` setzt den Timer neu, solange `_weckt`. `applyNight` dunkelt bei sichtbarem Alarmbild nicht ab; bei Alarmende erneut aufrufen, sonst bliebe das Panel die Nacht über hell.
- **Abnahme** (`test_0222_luecke.mjs`):
  - Rot: Alarm endet in der Lücke → Bild weg, auch wenn er während eines Serverneustarts endet. Ausgeblendeter Alarm bleibt nach Wiederverbinden ausgeblendet. Wecker beginnt in der Lücke → klingelt. Wecker 70 s → „Aus“ sichtbar. Nacht und Rauchalarm 25 s → hell, nach Alarmende wieder dunkel.
  - Gegenprobe: Alarm läuft weiter → Bild bleibt, auch bei getrenntem Miniserver und **nach einem Neustart des Servers während des Alarms**. `alarmsEnabled=false` → kein Wecker.
- **Risiko:** Ein echter Alarm darf nie verschwinden. Bei einem roten Gegentest Paket 4 weglassen, Paket 3 allein veröffentlichen.
- **Am Gerät (0.21.20):** Fensterliste öffnen, ein Fenster schließen; Zentral-Rollladen mit Teilstellung ansehen.

## Paket 5: Erste Einrichtung
- **Nutzen:** Nach „Verbunden. 36 Bausteine gefunden“ sind sie im Editor. Ein neues Panel ändert kein anderes und ist sofort wählbar. Offene Änderungen lassen sich überall speichern.
- **Umfang, Pflicht:** S9, M2, M34, M23. **Kann entfallen:** M18, M19, M20, M21. Nicht dazu: Hilfeseite, Sicherungsverwaltung, neue Einstellungen.
- **Änderung, Pflicht:**
  - `msSave` (`C/14-assistent.js`): lädt nur `loadSettings()`. Aus `load()` (`C/10-kern.js` 199) `metaLaden()` herausziehen und nach Verbindung aufrufen, auch wenn sie erst später zustande kommt (Statusabfrage). Danach `PANELS.default` neu aufbauen, `snapSaved()`, `tbReset()`, aber nur wenn das Standard-Panel erfunden und nichts offen ist. „Aus Loxone neu gefüllt.“ nur, wenn Bausteine da sind.
  - Merker `DEFAULT_ERFUNDEN`: in `10-kern.js` 204 setzen, wenn der Server kein `default` kennt; nur nach erfolgreichem `saveRun` löschen, **nie nach `pwPost`** (sonst schickt der zweite Assistentenlauf es doch mit). `pwPost` lässt `default` nur bei gesetztem Merker weg. Nicht `META.panels` prüfen: das veraltet, und das Speichern ersetzt alle Panels, ein gespeichertes Standard-Panel wäre gelöscht. Die Server-Vorgabe 3 × 3 bleibt, sonst änderten sich bestehende Wände.
  - `C/15-geraete.js` 343, 607, 861: `PANEL_IDS` mit `Object.keys(PANELS)` vereinen, wie in 891; ohne `__global__`.
  - `C/11-rubriken.js` 34: Leiste auch auf der Startseite, solange `dirty||SECT_DIRTY.size`. Meldung über die Leiste setzen.
- **Änderung, Feinschliff:** Checkliste mit zweitem Verweis „Neues Panel mit Assistent“; Suchtreffer „Sicherung“ mit Verweis auf die Pluginseite; Geräteadresse lesbar anzeigen, kodiert kopieren; Name und Raum in der Überschrift der Kacheleinstellungen.
- **Abnahme** (`test_0223_einrichtung.mjs`, leere Demo):
  - Rot: Verbinden in derselben Seite → Bausteine im Browser = Server, Raster gefüllt. Assistent „Bad“ auf frischer Anlage → nur „bad“ gespeichert, Raster des Standard-Panels unverändert. Neues Panel ohne Neuladen in der Geräteauswahl. Panel auf der Startseite entfernen → Speichern-Knopf sichtbar, bei 390 px nicht verdeckt.
  - Gegenprobe: **Standard-Panel speichern, dann Assistent → beide vorhanden.** Zwei Panels nacheinander per Assistent auf frischer Anlage → Standard-Panel weiterhin nicht gespeichert. Offene Änderung beim Verbinden bleibt erhalten.
- **Risiko:** Verlust ungespeicherter oder gespeicherter Panels; dafür die beiden Gegenproben.

## Paket 7: Kein stilles Überschreiben
- **Nutzen:** Wer in einem alten Fenster speichert, wird gefragt, statt Neueres zu löschen.
- **Umfang:** S8. Nicht dazu: Zusammenführen, Mehrbenutzerbetrieb.
- **Änderung:** `bin/routen/konfig.py`: `api_meta` liefert `rev` = Prüfsumme über Panels und gemeinsames Design, ohne Geräte (die schreibt der Server laufend). `api_save_panels` und `api_save_theme` nehmen `rev`, antworten bei Abweichung 409, sonst mit dem neuen `rev`. Ohne `rev` (alter Tab) wie heute. Schreiber im Browser: `saveRun` (`C/13-editor.js` 762, der zweite POST nimmt den `rev` der ersten Antwort), `pwPost`, `syncPanelLang` (`C/10-kern.js` 470). `loadPanelIds` darf `rev` nicht übernehmen. Bei 409 `dlgAsk` „Trotzdem speichern?“, Text „Die Konfiguration wurde inzwischen an anderer Stelle geändert. Seite neu laden zeigt den neuen Stand.“, Gegenknopf „Abbrechen“ (Escape ist dasselbe und verwirft nichts).
- **Abnahme** (`test_0224_konflikt.mjs`):
  - Rot: zwei Fenster, A speichert, B speichert → Rückfrage, A's Stand bleibt bis zur Antwort. Ebenso, wenn B den Assistenten nutzt.
  - Gegenprobe: zweimal speichern, Sprache umschalten und speichern, Gerät meldet sich dazwischen an → keine Rückfrage. Abbrechen → Entwurf bleibt.
- **Risiko:** falsche Rückfragen. Rückweg: `rev` im Browser nicht mitschicken.
- **Am Gerät (0.21.21):** etwas in der Konfiguration ändern und speichern.

## Paket 6: Nichts abgeschnitten, nichts wandert
- **Nutzen:** Musiktasten ganz sichtbar, Menüs im Bild, Auf/Ab immer an derselben Stelle.
- **Umfang:** M3, M4, M5, M6, M16. Nicht dazu: andere Schriftgrößen, neue Kachelanordnung.
- **Änderung:** `P/01-grund.css` ab 381: Tasten oben rechts auch bei 2 × 2 (alle drei). `openMenu` (`P/12-detail.js` 429): Oberkante mindestens 8 px, bei zu wenig Höhe scrollt die Liste. `.shade .sbar.pos`: feste Mindestbreite für „100 %“. `bin/bausteine/beschattung.py` 104: während der Fahrt heißen **beide** Richtungstasten „Stopp“ (beide senden schon `stop`; ersetzt die Codeentscheidung „kein Stop-Button“, das Tor hat „Stopp“ bereits); `patchLive` (155) zieht dafür Beschriftung und `aria-label` mit. M16 (Ruhebild 3 × 3) erst nachstellen, sonst weglassen.
- **Abnahme** (`test_0225_schnitt.mjs`):
  - Rot: Unterkante Musiktasten ≤ Kachelrand bei 480, 960, 1024 × 748, Handy. Menü-Oberkante ≥ 8 px. Pfeile bei 0, 50, 100 % an derselben Stelle. Fahrt → „Stopp“, danach wieder „Auf“/„Ab“.
- **Risiko:** Musiktasten sitzen woanders als gewohnt; Bild vorher/nachher zeigen.
- **Stand (0.21.22):** umgesetzt, Test `qa/archiv/test_0222_schnitt.mjs`. M16 war nachstellbar und ist behoben: Das Dashboard nutzt bei 3 × 3 jetzt dieselben Kachelmaße wie die Tabs. Zusätzlich aus dem Livetest von 0.21.21: Text nach abgebrochener Rückfrage.
- **Am Gerät (0.21.22):** Musik-Kachel und eine Jalousie ansehen.

## Versuch V: Lesbarkeit (kein Code)
1. Am Wandpanel aus einem Meter die Zustandszeile vorlesen, Bildbreite messen.
2. System → Alle Panels → Schrift & Größen: „Statuszeile“ auf 20 px. Wirkt auf alle Panels. In der Demo passt alles, nur lange Titel werden gekürzt.
3. Nach ein paar Tagen: **besser** → eigenes Paket „Zustand vor Name“ mit rund 27 px planen; **egal oder unruhig** → zurückstellen, Thema beendet.

## S: Stabile Version
Nach 0.21.22 und bestätigter Geräteprüfung Freigabe nach `CLAUDE.md` (gleiches ZIP, gleiche Nummer). Grund: Der stabile Kanal steht seit 23.11. auf 0.21.0. Will der Nutzer früher freigeben, geht das nach jeder Version.

## Bewusst nicht in diesem Plan
1 s Halten für Tore; Seite „Noch an“/„Gute Nacht“; Raum-Startseite; Satz unter der Uhr; Nacht als Lichtschalter; Einstellungen hinter „Erweitert“; ein Heizungs-Sollwert statt zwei; An-Knopf beim Licht; Tastatur/Screenreader am Panel; Zusammenfassen wartender Befehle. SIP-Gegensprechen und Android-Server bleiben im Plan vom 2026-12-01.
