<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="design-system/logo/wortmarke-dunkel.svg">
    <img src="design-system/logo/wortmarke-hell.svg" alt="tilebert" width="240">
  </picture>
</p>

# tilebert

*ein LoxPanel Fork von Lenardo1* – LoxBerry-Plugin (Docker, eigenstaendiger Fork). Das Plugin hieß früher „LoxPanel Favoriten“.

> **Fork von [LoxPanel](https://github.com/Lenardo1/Loxpanel) von Lenardo1.**
> Copyright © 2025–2026 Lenardo1 and LoxPanel contributors (https://github.com/Lenardo1/Loxpanel).
> Lizenz: PolyForm Noncommercial 1.0.0 – nicht-kommerzielle Nutzung, Änderung und Weitergabe
> erlaubt; Details in [LICENSE.md](LICENSE.md). Dieser Fork enthält eigene Änderungen
> (Raster-Editor, Kameras, Dashboard u. a., siehe unten).

Betreibt **tilebert** (den Favoriten-Fork von LoxPanel) als eigenen Docker-Container auf
einem LoxBerry – bewusst als **eigenstaendiges Plugin neben einer evtl.
installierten Original-LoxPanel-Version**, ohne Kollision:

- eigene Plugin-Identitaet (`FOLDER=loxpanelfav`, eigener Autor-Schluessel)
- eigener Container-/Hostname (`loxpanelfav` statt `loxpanel`)
- eigener Host-Port (Standard **8098** statt 8099, auf der Plugin-Seite einstellbar)
- eigenes Image, **lokal aus dem mitgelieferten Quellcode gebaut**
  (`config/app/`) statt aus der GitHub Container Registry gezogen – dadurch
  laufen die Aenderungen dieses Forks auch wirklich im Container, nicht der
  Original-Code.

## Eigene Funktionen dieses Forks

- **Lichtkreise als Taste, alles nachgemessen (0.21.34)** — Licht: Die Lichtkreise sind jetzt eine Taste unten neben der Präsenzerkennung, der Umschalter darüber entfällt; so passen mehr Szenen ohne Scrollen. **Dunkel heißt „Ansicht offen“, die Schalterfarbe „Funktion an“.** Alle Seiten wurden vermessen und angeglichen: eine Schriftskala ohne Zwischengrößen, Symbole und Tasten in gleichen Größen, Haupt- zu Nebentaste im goldenen Schnitt, Pfeile, Zahlen und Titel mittig, gleiche Kanten am Tablet. Rot, Grün und Warnfarbe sind als Schrift auf jeder Karte und auf dem Dashboard gut lesbar, helle Kategoriefarben auf weißen Kacheln ebenso. Zurück steht auch in den Geräteeinstellungen links. Vorabversion; stabiler Kanal bleibt 0.21.0.
- **Feinschliff nach Prüfung im Team (0.21.33)** — PIN: Der Dialog nennt den Baustein, eine leere PIN wird nicht mehr gesendet, und nach zu vielen falschen PINs steht da, wie lange gesperrt ist. **Antwortet der Miniserver nicht, zählt das nicht mehr als falsche PIN.** Ohne Verbindung meldet sich jetzt auch ein Befehl mit PIN, und eine neue Weckzeit bleibt stehen. Wecker und Jalousie nennen ihren Zustand ohne Widerspruch. Handy: Seitenpunkte liegen nicht mehr auf den Kacheln. iPad: Tasten und Liste haben gleiche Kanten. Konfiguration: Verwerfen fragt nach, eine abgelaufene Anmeldung löscht keine Änderungen mehr, Fehler bleiben stehen, bis du etwas änderst, der aktive Reiter ist am Handy immer im Bild. Symboltasten und Felder haben Namen für Vorlesehilfen. Vorabversion; stabiler Kanal bleibt 0.21.0.
- **Präsenz als Taste, Energiefluss mit Richtung (0.21.32)** — Licht: Die Präsenzerkennung ist jetzt eine Taste unten neben Aus, − und +, auf beiden Reitern; damit bleibt mehr Platz für die Szenen. Die Energie-Kachel zeigt in großen Formaten (ab 3×2) den Kreis, jetzt mit „Bezug“, „Einspeisung“, „Lädt“ und „Entlädt“ als Wort, in kleineren eine Auflistung mit dem Verbrauch als Summe. Auflistung und Verbraucherlisten zeigen mit Winkeln, was liefert (») und was Strom aufnimmt («). **Ein Tipp auf einen Eintrag öffnet den zugehörigen Baustein**, sonst öffnet die Kachel den Energiefluss; im Kreis sind die Knoten ebenso verlinkt. Behoben: Ein einzeln eingeschalteter Lichtkreis wurde als „Aus“ angezeigt, auch auf der Kachel und in Licht Zentral. Vorabversion; stabiler Kanal bleibt 0.21.0.
- **Listen aus einem Guss, Energie-Kachel, kürzere Hilfen, Doppeltipp (0.21.31)** — Jede Liste ist jetzt eine einzige weiße Karte mit feinen Trennlinien, nur Auswahllisten wie Szenen bleiben einzelne Felder. Der Zustand steht immer rechts, darunter nur Raum oder Zusatz. Dimmer stehen in schmalen Zeilen unter dem Namen. Wecker nennen zuerst die Wochentage („Mo–Fr · Feiertag“) und tauschen beim Schalten nicht mehr den Platz. Taster- und Klingelverlauf sehen aus wie jeder andere Verlauf. Gesperrte Bausteine wiederholen den Sperrgrund nicht mehr. Energie-Kachel im Dashboard: kleine Größen zeigen statt des unlesbaren Kreises eine Auflistung (Netz, PV, Speicher mit Ladestand, Verbrauch), der animierte Fluss kommt ab 2×2 im 2×2-Raster. **Zurück-Pfeil: Doppeltipp führt direkt zum Dashboard.** Konfiguration: Hilfetexte etwa halbiert, falsche Hinweise berichtigt. Vorabversion; stabiler Kanal bleibt 0.21.0.
- **Listen und Tasten nachgebessert, ein Designsystem (0.21.30)** — Die unterste sichtbare Listenzeile wird nicht mehr hart angeschnitten, sondern weich ausgeblendet. „Rolläden zentral“: Die vier Tasten passen auch am Handy hochkant (2 × 2) und auf 480 px. Kleinste Schrift im Status-Widget und Kalender jetzt 11 px, krumme Schriftgrößen entfernt. Tippen dunkelt überall gleich ab; verkleinert wird nur noch in der Animationsstufe „Viel“. Sichtbarer Fokusrahmen für Tastaturen. Türstation ohne Glas-Unschärfe über dem Livebild (weniger Last). Das Designsystem in `design-system/` ist wieder auf dem Stand des Codes und ab jetzt die Hauptfassung. Vorabversion; stabiler Kanal bleibt 0.21.0.
- **Ein Listenstandard für alle Bausteine (0.21.29)** — Listen sehen jetzt überall gleich aus und richten sich nach dem Platz statt nach dem Gerät (Panel, Tablet, Handy hoch und quer). Die Zeile zeigt, was ein Tipp tut: wählen (weiße Fläche, gewählt dunkel), öffnen (weiße Fläche mit Pfeil), bedienen (nur die Tasten haben Fläche), anzeigen (Haarlinie). Dunkel heißt nur noch „gewählt“; in den Zentral-Listen für Licht und Rollläden zeigen Symbol und Wort, was an bzw. offen ist, und der Zustand steht einzeilig, dadurch passen mehr Zeilen auf die Seite. Namen und Zustände sind größer und werden seltener gekürzt. Blende oben und unten nur, wo etwas folgt, sonst zeigt ein Winkel, dass es weitergeht. Offene Seiten sortieren sich nicht mehr unter dem Finger um (Rollläden, Klima), und die Liste springt beim Lesen nicht zurück. Gesperrte Bausteine: auch Schalter und Regler in Listen sind gesperrt. Fenster mit eigenem Baustein öffnen ihn per Tipp. Behoben: leere Kennzahl im Energiemanager zeigt „–“, „0 W“ ist einheitlich grau. Vorabversion; stabiler Kanal bleibt 0.21.0.
- **Sicherheit, Energiefluss mit Gruppen, Wallbox (0.21.28)** — Zwei Lücken geschlossen, die LoxPanel 1.0.4 gemeldet hat (GHSA-hjfv-w8h2-hx3p): `/cover` lädt nur noch Bilder, die tilebert selbst in eine Ansicht gesetzt hat, und tilebert antwortet nur noch auf IP-Adressen und Heimnetz-Namen. **Wer tilebert über einen eigenen Namen aufruft (z. B. Reverse Proxy), trägt ihn unter System → Passwortschutz → „Eigene Namen“ ein**; der Aufruf über die IP geht immer. Energiefluss: Der Speicher zeigt seinen Ladestand, Gruppen öffnen per Tipp eine eigene Seite mit ihren Verbrauchern und ihrer Summe (bis 6 als Kreis, sonst als Liste), Erzeuger in einer Gruppe werden richtig gegengerechnet. Namen und Werte sind größer, Ringe und Linien kräftiger, im Handy-Querformat stehen die Namen wieder dabei, die kleine Dashboard-Kachel schneidet keine Werte mehr ab. Punkte laufen wieder genau auf den Linien. In allen Listen mit Ausblendung ist die letzte Zeile am Ende ganz sichtbar. Neu: Loxone-Wallbox als Kachel und Seite (Zustand, Leistung, Laden erlauben, Lademodus, manuelles Limit); mangels Gerät nur gegen eine nachgebaute Wallbox geprüft. Vorabversion; stabiler Kanal bleibt 0.21.0.
- **Audio-Widget 1 × 1, sichere Lautstärke (0.21.27)** — Das Audio-Widget gibt es jetzt auch als 1 × 1, im Tab und im Dashboard: Cover, Titel und Raum, dazu Play/Pause (3 × 3) oder Zurück, Play/Pause, Weiter (2 × 2); ein Tipp auf die Karte öffnet die Musikseite. Das 2 × 1 zeigt den Titel einzeilig und die Lautstärke als −, Zahl, + in der Tastenreihe. Steht eine Zone am Audioserver, ist ihre Lautstärke ausgegraut: Jeder Lautstärkebefehl schaltet sie ein (Loxone-Verhalten), 0.21.26 verhinderte das nicht. Der Balken in Zentral Audio ändert nur spielende Zonen und startet nie eine stehende. Der Balken zählt beim Ziehen ab dem aktuellen Wert statt auf die Fingerposition zu springen, eine abgebrochene Geste sendet nichts. Tipps an zwei Panels zählen zusammen. Zentral Audio: ab vier Zonen scrollt die Liste, die Taste liegt nicht mehr darüber. Musikauswahl mit größeren Bildern und Namen, ohne leere Rubrik „Playlisten“. Kontraste und Tippflächen im Dashboard verbessert, 3 × 3 auf dem Handy richtig verkleinert. Vorabversion; stabiler Kanal bleibt 0.21.0.
- **Zentral Audio mit Steuerung je Zone, Ziffern bleiben sichtbar (0.21.26)** — Nach dem Tippen auf + oder − verschwanden bei Lautstärke, Dimmer und Schiebereglern die geänderten Ziffern (aus „15“ wurde „1“, aus „20“ nichts), bis die Seite neu geöffnet wurde. Wer die Lautstärke einer gestoppten Zone am Audioserver ändert, startet damit nicht mehr die Musik: Der Miniserver schaltet die Zone dabei ein, deshalb geht der Wert jetzt wie in der Loxone-App direkt an den Audioserver. **Zentral Audio** ist aufgebaut wie die Musikseite: eine Taste unten zeigt je nach Zustand Play oder Pause für alle Zonen (Loxone: Eingang Tg), rechts steht der senkrechte Lautstärkebalken. Er hebt oder senkt alle Zonen um denselben Betrag (Loxone: V+/V−), ihr Verhältnis bleibt; angezeigt wird der Mittelwert der spielenden Zonen. Jede Zone hat zusätzlich eigenes Play/Pause und −/+. Nicht bedienbare Zonen (Typ MediaClient) stehen nicht mehr in der Liste. „Alle aus“ gibt es nur noch mit Music-Server-Zonen, am Audioserver schaltet Pause ab. Vorabversion; stabiler Kanal bleibt 0.21.0.
- **Musikseite: Cover folgt dem Sender, Lautstärke springt nicht (0.21.25)** — Wechselt bei geöffneter Musikseite der Titel oder Sender, wechselt jetzt auch der Cover-Hintergrund (bisher blieb das alte Bild stehen). Bei schnellem Tippen auf + und − springt die Lautstärke nicht mehr kurz zurück und es geht kein Schritt verloren; beim Ziehen am Balken stören Meldungen vom Miniserver nicht mehr. Gilt auch für das Musik-Widget im Dashboard. Vorabversion; stabiler Kanal bleibt 0.21.0.
- **Audio: Anmeldung am Lautsprecher, „Alle aus“ wirkt (0.21.24)** — Manche gekoppelten Loxone-Lautsprecher hielt tilebert für nicht gekoppelt und meldete sich dort nicht an. Der erste Befehl trennte dann die Verbindung: Favoriten blieben leer, Zufall und Wiederholen wirkten nicht, Sender und Titel fehlten nach einem Neustart. Das ist behoben. Zentral Audio „Alle aus“ hält jetzt auch Zonen am Audioserver an (bisher spielten sie weiter). Zufall sendet den Befehl der Loxone-App. Beide Tasten erscheinen nur, wenn es eine Titelliste gibt, also nicht bei Radio, und eine Ablehnung des Lautsprechers wird gemeldet. Die Ein/Aus-Taste entfällt bei Zonen am Audioserver, weil es dort keinen solchen Befehl gibt; Pause schaltet die Zone ab. Cover und Senderlogos kommen immer ganz an (gelegentlich fehlte der untere Teil); auch der Fully-Kiosk-Download wird vollständig geladen. Vorabversion; stabiler Kanal bleibt 0.21.0.
- **Musik: „Aus“ heißt wirklich aus (0.21.23)** — Eine angehaltene, aber noch eingeschaltete Audio-Zone heißt jetzt „Gestoppt“; „Aus“ steht nur noch da, wenn sie ausgeschaltet ist. Gilt für Kachel, Musikseite, Schnellbedienung im Dashboard und Zentral Audio (dort „Nichts spielt“ statt „Alle aus“). Ob die Zone eingeschaltet ist, kommt vom Miniserver: Anzeige und Ein/Aus-Taste stimmen damit auch direkt nach einem Neustart und widersprechen sich nicht mehr. Vorabversion; stabiler Kanal bleibt 0.21.0.
- **Nichts abgeschnitten, nichts wandert (0.21.22)** — Musik-Kachel: Zurück, Play/Pause und Weiter sitzen oben rechts wie bei den anderen Kacheln (bisher waren sie bei 2 × 2 unten abgeschnitten); nur die große Kachel über 2 × 2 Felder behält sie unten, dafür größer. Dashboard mit 3 × 3: Kacheln zeigen auch den Zustand, im Status-Widget liegt kein Text mehr übereinander. Auswahlmenüs (z. B. Betriebsart der Heizung) bleiben ganz im Bild; ist eine Liste zu lang, lässt sie sich wischen, gewählt wird beim Loslassen. Jalousie: Die Pfeile stehen fest, egal ob 5 % oder 100 %, und heißen während der Fahrt beide „Stopp“ (den Befehl sandten sie schon). NFC-Codeschloss am Handy: zwei Tasten je Reihe, lange Namen passen. Handy quer mit 3 × 3: Zustand nicht mehr abgeschnitten. Konfiguration: Wer die Rückfrage „Trotzdem speichern?“ abbricht, liest „Nicht gespeichert. Deine Änderungen sind noch da.“ statt einer Fehlermeldung. Vorabversion; stabiler Kanal bleibt 0.21.0.
- **Einrichten ohne Stolpern, kein stilles Überschreiben (0.21.21)** — Konfiguration: Nach dem ersten Verbinden mit dem Miniserver sind die Bausteine sofort im Editor, ohne die Seite neu zu laden. Der Panel-Assistent verändert kein anderes Panel mehr (bisher stellte er ein nie gespeichertes Standard-Panel von 3 × 3 auf 2 × 2 um), und ein neues Panel ist am Gerät sofort wählbar. Hat inzwischen ein anderes Fenster gespeichert, kommt die Rückfrage „Trotzdem speichern?“, statt dessen Änderungen still zu überschreiben. Der Speichern-Knopf steht auch auf der Startseite, sobald etwas offen ist, und Hinweise verdecken ihn nicht mehr. Dazu: Verweis auf den Assistenten in der Checkliste, Suche findet „Sicherungen“ (Pluginseite), Geräteadressen mit Umlauten sind lesbar, die Kacheleinstellungen nennen Baustein und Raum. Vorabversion; stabiler Kanal bleibt 0.21.0.
- **Anzeigen stimmen, auch nach einer Verbindungslücke (0.21.20)** — Fensterüberwachung: Schließt jemand ein Fenster, folgt auch die Zeile in der offenen Liste. Kontakte ohne Wert heißen „ohne Meldung“ statt „geschlossen“, neutral und nie grün; die Status-Ampel sagt dann „Nicht alles gemeldet“. Ein fehlender Einzelwert verschiebt die folgenden Fenster nicht mehr. Ein Kontakt, der dauerhaft 0 liefert, steht damit künftig als „ohne Meldung“ da. Zentral Beschattung sagt „Alle zu“ erst, wenn alle zu sind (ab 98 %), sonst „n von m offen/zu“ oder „Teilweise zu“. Alarmanlage: „Wird scharf“ jetzt auch auf Kachel, Zentrale und Statusleiste. Nach dem Wiederverbinden verschwindet ein inzwischen beendeter Alarm, ein laufender Wecker klingelt nach, „Ausblenden“ bleibt gültig. Solange ein Wecker klingelt, kommt kein Ruhebild darüber; ein Alarmbild wird nachts nicht abgedunkelt. Vorabversion; stabiler Kanal bleibt 0.21.0.
- **Nichts schaltet aus Versehen, Alarmbild im Klartext (0.21.19)** — Tasten auf Kacheln und Detailseiten schalten erst beim Loslassen; ein Wisch, der auf einem Schalter oder Taster beginnt, schaltet nichts mehr. An der Alarmanlage hebt ein Doppeltipp den eigenen Befehl nicht mehr auf (Scharf/Unscharf), und wer gerade tippt, wenn ein Alarm erscheint, trifft keine Alarmtaste. Das Alarmbild nennt groß, was und wo; ein gescheiterter Befehl steht jetzt sichtbar im Bild (bisher lag die Meldung darunter), ebenso „Alarm noch aktiv“ nach angenommenem Quittieren. Nach „Ausblenden“ erinnert unten eine Zeile an den laufenden Alarm. Dazu: weißes Farblicht ist auf hellen Kacheln wieder sichtbar, Wecker zeigen keinen vergangenen Tag als nächste Weckzeit, Präsenzmelder sagen auf Kachel und Detailseite dasselbe, lange Tastennamen am NFC Code Touch passen. Vorabversion; stabiler Kanal bleibt 0.21.0.
- **Korrekturen, neutrale Lampe, weniger Last (0.21.18)** — Scheitert ein Befehl, springen Regler auf den echten Wert zurück. Kann der Server eine Seite nicht darstellen, erscheint beim Start ein Hinweis statt einer Verbindungsschleife. Lange Texte stehen vollständig auf der Detailseite. „Gesendet“ ist auch bei Animation „Mittel“ und „Keine“ zu sehen. Ausgeschaltetes Licht hat ein neutrales Symbol statt der Vorgabefarbe der Kategorie; eine selbst gewählte Farbe bleibt. Konfiguration: „Rückgängig“ trifft nach einem Tabwechsel den richtigen Tab, gespeicherter Miniserver ohne Verbindung gilt als gespeichert, ein zu großer Klingelton lässt den alten stehen, Speicherleiste am Handy unten, ein neues Passwort beendet alte Freigaben am Gerät. Weniger Rechenarbeit im Server und im Panel (verdeckte Kacheln unter dem Dashboard werden nicht gezeichnet), Aussehen und Animationen unverändert. Vorabversion; stabiler Kanal bleibt 0.21.0.
- **Kamerawechsel ohne Fehlersymbol (0.21.17)** — Beim Umschalten zwischen Kameras blitzte kurz das Browser-Symbol „Bild nicht vorhanden“ mit hellem Rand auf (das alte Bild wurde angehalten, blendete aber noch aus). Kamerabilder ohne Bild oder mit Ladefehler sind jetzt unsichtbar; bis das neue Bild da ist, steht nur der Ladeplatzhalter, bei Fehler nur „Kamera nicht erreichbar …“. Gilt auch für Türstation und Klingel. Vorabversion; stabiler Kanal bleibt 0.21.0.
- **Audio-Widget: ruhiger Cover-Hintergrund (0.21.16)** — Cover und Senderlogos liegen stark weichgezeichnet als Farbfläche hinter dem Widget; Schrift im Logo ist nicht mehr lesbar, kein heller Rand. Darüber eine durchscheinende Schicht in der Farbe des Ortes (Tab: Kartenfarbe, Dashboard: dunkle Rahmenfarbe), damit Raum, Titel und Interpret in allen Designs lesbar bleiben; ohne Cover keine Schicht. Auf schwachen Panels (Shelly) statt des Bildes ein gleichmäßiger Ton in der kräftigsten Coverfarbe, weiße/graue Logos ohne Ton. Aktive Taste und Lautstärke-Zahl im Dashboard besser lesbar. Vorabversion; stabiler Kanal bleibt 0.21.0.
- **Große Kamera wie ein Blatt (0.21.15)** — Die vergrößerte Kamera im Dashboard hat einen eigenen Schließen-Kreis oben rechts; das ✕ des Dashboards ist solange ausgeblendet, Wischen verkleinert die Kamera statt das Dashboard zu schließen. Beim Kamerawechsel scheinen die Kacheln dahinter nur noch verwischt durch (Eis-Effekt); auf schwachen Panels (Shelly) ist die Fläche deckend. Vorabversion; stabiler Kanal bleibt 0.21.0.
- **Audio-Zonen wie Zentral-Audio (0.21.14)** — Play/Pause, Titel vor/zurück und Lautstärke einer Audio-Zone (Widget und Baustein) gehen jetzt immer über den Miniserver, genau wie beim Zentralbaustein Audio. Bisher gingen sie direkt an den Audioserver, sobald er als „nicht gekoppelt“ galt; ein gekoppelter Audioserver verwarf sie dort stillschweigend, nur Zentral-Audio funktionierte. Direkt zum Audioserver gehen nur noch Zufall/Wiederholen/Ein-Aus (kennt der Miniserver bei Audioserver Gen 2 nicht) und Raumfavoriten eines Nachbaus. Vorabversion; stabiler Kanal bleibt 0.21.0.
- **Audio-Bedienung, große Kamera (0.21.13)** — Audio-Widget und Audio-Baustein: Play/Pause, Titelwahl und Lautstärke gehen bei einem mit dem Miniserver gekoppelten Audioserver wieder über den Miniserver. Bisher wurden sie bei manchen Antworten des Audioservers (z. B. 404) ohne Anmeldung direkt an Port 7091 geschickt und dort stillschweigend verworfen. Kommt ein Direktbefehl nicht durch, geht er jetzt über den Miniserver statt verloren. Kamera-Widget: Ist es kleiner als das ganze Dashboard, zieht ein Tipp das Bild auf die volle Fläche (4 × 2), ein weiterer Tipp zurück; die Kamerapillen schalten weiter nur um. Vorabversion; stabiler Kanal bleibt 0.21.0.
- **iPad-Raster, Audioserver-Adresse, Heizung (0.21.12)** — Auf dem iPad sind die Kacheln quadratisch und so groß wie zwei 480er-Module auf dem Bildschirm; Tabs mit mehreren Seiten zeigen zwei Seiten nebeneinander, Raumseiten nutzen die ganze Breite. In der Konfiguration lässt sich je Audioserver eine eigene Adresse eintragen, wenn der Name aus Loxone nicht auflösbar ist (mit Hinweis). Raumregler: Zeitleisten-Beschriftungen überlappen nicht mehr, Schriften angeglichen.
- **Sollwert-Ziffern und kein Mini-Scrollen (0.21.11)** — Beim Rollen behält die Einerstelle am Raumregler die volle Größe. Detailseiten auf Panel und Tablet, die nur wenige Pixel zu hoch sind, scrollen nicht mehr; die Bedienreihe rückt etwas näher.
- **Restzeit-Balken, rollende Zahlen, weiche Übergänge (0.21.10)** — Treppenlicht und am Panel gestartete Bewässerung zeigen unten auf der Kachel einen Restzeit-Balken. Nach −/+ rollen beim Dimmer, bei der Lautstärke und bei Stellwerten nur die geänderten Ziffern. Status-, Wetter- und PIN-Blatt sowie Auswahlmenüs schließen weich; bei „Viel“ gleitet die Karte beim Tabwechsel aus der Richtung des Tabs herein. Jede Animationsstufe dosiert das eigene Maß, „Bewegung reduzieren“ des Geräts gilt als „Keine“. Dazu: Palette und Meldungen barrierefrei (Tastatur, Screenreader), Sollwert rollt nach −/+.

- **Panel und Konfiguration in Teildateien (0.21.9)** — Interner Umbau ohne neue Funktionen: CSS und JavaScript von `panel.html` und `config.html` liegen in thematischen Dateien unter `webfrontend/html/panel/` und `.../config/`. Der Server setzt sie beim Ausliefern wieder zu einer Seite zusammen; Geräte bekommen dieselben Bytes wie vorher (eine Anfrage, kein Cache-Mischstand).

- **Server in Module aufgeteilt (0.21.8)** — Interner Umbau ohne neue Funktionen: `webvisu.py` (vorher rund 15.000 Zeilen) ist nur noch der Startpunkt; Konfiguration, Prüfungen, Zugang, Miniserver-Zeit, Verteilung, Seiten, Dienste (Geräte, Statistik, Audio, Kamera, Wetter) und Routen liegen in eigenen Modulen unter `bin/`. URLs und Antworten bleiben gleich (Golden-Master-Vergleich). Neu: Selbsttest `tools/zeit_selftest.py` für die Miniserver-Zeitbasis.

- **Kachel-Optionen, Fenster-Sammelansicht, tägliche Sicherung (0.21.7)** — Kacheln bekommen im Kachel-Editor einen Kurznamen, „Warnen wenn an/aus“ (rot mit „!“) und Grenzwerte unten/oben (gelb mit „!“). Eine Fensterüberwachung, die andere Überwachungen enthält, zeigt deren offene und gekippte Fenster einzeln mit Etage; Kachel und Statusleiste zählen dieselben Fenster. LoxBerry legt täglich eine Sicherung der Konfiguration an, nur wenn sich etwas geändert hat (eigene Rotation, 14 Stück). Intern: Kacheln je Bausteinfamilie in `bin/bausteine/`, Golden-Master-Vergleich `qa/golden/`, alte Einzeltests nach `qa/archiv/`, Umbauplan in `docs/plans/`.

- **Audioserver-Kopplung sicherer, lange Gerätenamen (0.21.6)** — Antwortet der Audioserver bei der Kopplungsprüfung mit 401/403 oder einer Weiterleitung, gehen keine Befehle ohne Anmeldung mehr an Port 7091 (sonst schließt ein gekoppelter Server den Kanal, Cover und Titel fehlen). Nachbauten mit 404 oder leerer Antwort bleiben steuerbar. Lange Gerätenamen in der Config-Übersicht werden gekürzt statt die Seite zu verbreitern. Quickcheck: Nachtkamera-Test ohne Wettlauf mit Server-Nachrichten.

- **Audio-Widget wie der Audio-Baustein (0.21.5)** — Das Audio-Widget übernimmt den Aufbau der Audio-Detailansicht: Cover weichgezeichnet im Hintergrund, Raum und Zone, Titel mittig, Lautstärke-Balken rechts, Bedienpillen unten; Antippen von Titel oder Kopf öffnet die Detailansicht. Helle Cover bleiben lesbar. Loxone-Symbole werden nach dem Laden sofort neu gezeichnet. Uhr-Widget passt in jede Zellgröße, Verlauf-Widget zeigt das Hauptdiagramm ohne Abschneiden und dünnt Achsen in flachen Karten aus. Spielende Audio-Kacheln nehmen die Akzentfarbe des Themes.

- **Adaptives iPad-Layout (0.21.4)** — iPads nutzen automatisch die verfügbare Browserfläche ohne pauschalen Zoom. Vorhandene Raster, Widgets und Themes bleiben erhalten; keine zusätzlichen Profile oder Einstellungen im Grid-Editor. Detailansichten und ungesendete Eingaben bleiben bei Größenänderungen erhalten. Wandpanels behalten ihre bisherige Darstellung. Stabiler Kanal bleibt 0.21.0.

- **Kamera-Ladeplatzhalter (0.21.3)** — Beim Kamerawechsel überbrückt ein statischer Skeleton in Theme-Farben die Ladezeit bis zum ersten Bild. Ohne zusätzliche Timer, Animationen oder Streams; Kameratasten bleiben bedienbar. Die Installationsmeldung zeigt den IP-Platzhalter wieder vollständig. Stabiler Kanal bleibt 0.21.0.

- **Strompreis-Seite auf kleinen Panels (0.21.2)** — Die Prognose öffnet über den Diagrammknopf im Kartenkopf; Preis und Zyklusbedienung passen ohne Scrollen auf 480 × 480 und 960 × 480. Lesbare Eingabefelder, Aktionspillen und Abbruchdialog folgen dem Designsystem. Behebt die Darstellungsfehler der Vorabversion 0.21.1; stabiler Kanal bleibt 0.21.0.

- **Upstream-Verbesserungen (0.21.1)** — Wecker zeigen die nächste Weckzeit in Ortszeit. Gesperrte Bausteine zeigen den Grund und senden keine Befehle. Veraltete Icon-Quellen entfallen; unbekannte Bausteine werden gekennzeichnet. Zentralen und Fensterlisten behalten ihre Reihenfolge während Live-Updates. Klimaregler zeigen Anforderungen und die Anzahl betroffener Räume/Anlagen, bei unveränderter Sollwert- und Modusbedienung. Der Strompreis-Optimierer zeigt Preisprognosen und geplante Einsatzzeiten; Zyklen lassen sich mit Bedarf und Zeitraum starten sowie nach Rückfrage abbrechen. Logikvorgaben bleiben fest. Stabile Updatequelle bleibt 0.21.0.


- **Stabiles Release (0.21.0)** — Erster stabiler Release seit 0.20.30; entspricht inhaltlich 0.20.48 (Gerät löschen ohne Neuladen) – alle Änderungen seit 0.20.31 siehe unten.
- **Gerät löschen ohne Neuladen (0.20.48)** — Ein gelöschtes Gerät verschwindet sofort aus der Geräteliste (bisher erst nach manuellem Neuladen der Seite).
- **Energiefluss harmonischer (0.20.47)** — Knoten, Symbole, Linien, Punkte und Schrift folgen jetzt einem Proportionssystem nach dem goldenen Schnitt; kleinere Knoten mit mehr Luft, lesbare Namen auch in der Dashboard-Kachel, Kennzahl „PV-Eigenverbrauch“ einzeilig.
- **Verständlichere Texte bei „Verbindung“ (0.20.46)** — Gerätedetail: Adressfeld, Umzugs-Hinweis, adb-Freigabe und Fehlermeldungen erklären jetzt die Situation statt der Technik (DE/EN).
- **Umzug auf anderen LoxBerry, Energiefluss-Punkte (0.20.45)** — Nach Umzug/Portwechsel: Gerätedetail zeigt die zuletzt bekannte IP (änderbar), „TbViewer installieren“ setzt die neue Server-Adresse per adb, verständlicher Hinweis zur adb-Freigabe; am Gerät öffnen Fehlerseite („Adresse ändern“) und „Einstellungen“ die Adresseingabe statt zurückzuspringen (TbViewer 5.18). Energiefluss: Netz-Punkte wieder gleich groß und mittig auf der Linie.
- **Nachts weckt nur „Licht an“ (0.20.44)** — Im Nachtmodus löst nur noch steigende Helligkeit (Licht an) eine Präsenz aus; Licht aus, Abdunkeln und Abschatten nicht mehr (TbViewer 5.17).
- **Präsenz per Licht empfindlicher, weniger Hänger (0.20.43)** — Lichtsensor erkennt nachts Licht an/aus und Vorbeigehen zuverlässig, ohne sich durch die eigene Displayhelligkeit selbst auszulösen (TbViewer 5.16; Shelly nutzt jetzt Helligkeitsstufen). Die Uhr rechnet nur noch zum Minutenwechsel (deutlich weniger Rechenlast am Shelly), Diagnose-Log nennt die Quellen von Hängern. Datum in der Wettervorschau wird bei 480×480 nicht mehr abgeschnitten.
- **Energiefluss wieder sichtbar am Shelly (0.20.42)** — Bei Animation „Mittel“ (Standard am Shelly) laufen die Flusspunkte wieder, jetzt sparsamer über die Grafikkarte animiert; bei „Keine“ zeigen stehende Pfeile die Flussrichtung, kurz hervorgehoben nur bei Änderung.
- **Flüssigere Anzeige am Wandpanel (0.20.41)** — Die Verschiebung gegen Einbrennen kostet pro Schritt nur noch ~25 statt ~640 ms Rechenzeit; die kurzen Ruckler alle 2 Minuten am Shelly entfallen.
- **Annäherung am Shelly korrigiert, TbViewer 5.15 (0.20.40)** — Shelly-Näherungssensor: nur der kurze Puls gilt als Annäherung (vorher galt Ruhe als „nah“, die Kamera pausierte nachts nie); Display wacht sofort mit dem Puls. Panel: Annäherung wirkt höchstens 2 min, Tippen/Licht/Wecken halten die Nacht-Kamera 30 s offen – auch mit älterem TbViewer. Protokoll: Annäherung mit Rohwert und Grund der Kamera-Entscheidung, Zähler für Hänger nach Bildschirmschoner-Drift. Dashboard-Einstellungen: verständliche Kurzinfo im Kopf („2 × 2 · Schließen: ✕ + Wischen ↑↓←→ · Statusleiste 2/6“).
- **Bausteinliste wie Auswahldialog, Dashboard-Einstellungen, Verbindung stabiler (0.20.39)** — Bausteinliste im Raster-Editor mit derselben Suche wie „+ Baustein hinzufügen“ (Name/Raum/Kategorie/Typ, Hervorhebung, Kategorie-Chips, Antippen/Enter legt auf freien Platz). Dashboard-Einstellungen aufgeräumt: „Farbstimmung“ mit ?-Hilfe, Standard-Dashboard als Schalter unter Raster, „Dashboard schließen“ kompakt (✕-Knopf + Wischen 2×2), Statusleiste einklappbar. Seitenkopf einzeilig (Name + Menü), Seitenleiste luftiger, Version einzeilig, Blitz an Sofort-Aktionen. Fehlende englische Texte ergänzt. Server: Miniserver-Zugang wird vor Ablauf erneuert (kein Abbruch mehr nach 12,5 h), Komfort-Verschiebung auch serverseitig auf ±5 K begrenzt, Zeitbasis der Raumregelung wird gespeichert, Wetter-Stundenversatz robuster, Geräteprotokoll gefiltert und Gerätekennungen geschwärzt. Doku: Sicherheitshinweis ADB über WLAN.
- **Statusleiste als Chip-Reihe, einheitliche Bedienmuster (0.20.38)** — Statusleiste und Status-Ampel als Chip-Reihe wie die Tabs: echtes Loxone-Symbol, Name, Anzeige (Symbol / Text / Symbol + Text); gewählter Chip mit ‹ › zum Verschieben und ✕ mit Rückgängig; Detailkarte mit Symbol ändern; „+ Baustein hinzufügen n/6“; am Handy einspaltig mit ↑ ↓. Ausschalten der Statusleiste mit Rückgängig. Standards für Bedienmuster im Design-Guide und umgesetzt: Entfernen vs. Löschen, Rückfrage nur bei sofortiger Wirkung am Server sonst Rückgängig, einheitliches Zurücksetzen, Schalter vs. Häkchen-Liste mit Alle/Keine, einheitliche Leerzustände, Rückfragen als Frage mit passendem Verb, 44-px-Tippflächen.
- **Config aus einem Guss (0.20.37)** — Auswahldialog „+ Baustein hinzufügen“ optimiert: Suche über Name/Raum/Kategorie/Typ mit Hervorhebung, „Zuletzt“, Tastaturbedienung, schneller bei großen Anlagen; Rückfrage bei Browser-Zurück mit ungespeicherten Eingaben (auch Panel- und Betriebsmodus-Assistent). Silbentrennung an Wortfugen für lange Namen am Handy. Einheitliches Sortieren: das Pfeilpaar ↑↓ ist zugleich Griff (tippen, ziehen mit Maus/Finger, Tastatur) für Statusleiste, Ampel, Schnellstart, Kameras und Tabs. Einheitliche Rückfragen statt Browser-Fenster, einheitliches ✕-Entfernen, „+ … hinzufügen“ mit Zähler und „Alle“; Kachel „Baustein“ und Verlauf-Widget wählen über den Auswahldialog.
- **Protokoll-Automatik, Statusleiste neu, Kamera-Fix (0.20.36)** — Miniserver-Protokoll wird automatisch erkannt (HTTPS oder HTTP auf beliebigem Port, z. B. 8006), Auswahl Automatisch/HTTPS/HTTP in Config und Plugin-Seite. Statusleiste im Dashboard neu: eine Liste über die volle Breite mit Symbol/Text je Baustein, Sortieren per ↑↓, „+ Baustein hinzufügen“. Einheitlicher Auswahldialog mit Suche, Typfilter und Raumgruppen (Statusleiste, Status-Ampel, Schnellstart; Handy im Vollbild). Kamera-/Türstationsansicht im Querformat zeigt wieder das ganze Bild, „ganzes Bild“/„Füllen“ wirken. Raumregelung zeigt den aktiven Zeitplan-Modus; Schaltuhr erkennt eigene Betriebsmodi.
- **Fix Raumregelung −/+ (0.20.35)** — −/+ an der Sollwert-Karte sendet jetzt die Komfort-Verschiebung (Offset ± 0,5 K), wie es der Miniserver erwartet; vorher wurde die Zieltemperatur als Verschiebung übernommen (z. B. 24,5 → 48,5°). Verschiebung auf ±5 K begrenzt. Am echten Miniserver 17.1 geprüft.
- **Schnellstart-Kachel, Raumregelung wie in der Loxone-App (0.20.34)** — Neue Widget-Kachel „Schnellstart“ für Dashboard und Tabs: mehrere Bausteine mit Schnellknöpfen in Zeilen (Rollladen, Fenster, Lichtszenen, Radio, Schalter, Dimmer, Taster, Audio Play/Pause, Tor nur mit 1 s Halten), Auswahl im Raster-Editor. Raumregelung nach Loxone-App: Sollwert-Karte − [22,0° MIN] +, Zeitleiste, „Eco bis 17:30“, Feuchte, Knöpfe Komfort/Eco/Zeitplan, dezentes rotes bzw. blaues Glühen nur bei aktivem Heizen/Kühlen. −/+ einheitlich direkt am veränderten Wert. Abgleich mit der Loxone-App: Tor „Teilweise öffnen“, Zähler Heute/Monat/Jahr, Präsenz „Aktiv seit“, Schaltuhr mit Zeitleiste, Alarm mit passenden Aktionen und „Präsenz berücksichtigen“, Briefkasten/Brandmelder mit Wortlauten und Hinweis-/Alarmunterdrückung, Zentral „Alle an“/Automatik/„Verzögert“, Lichtsteuerung Präsenzerkennung. Ruhezustände neutral (Panikalarm „Bereit“, Brandmelder „Alles ok“). Ereignisprotokoll zeigt Ein/Aus statt Rohwerten, neueste zuerst.
- **Loxone-Verbindung gehärtet (0.20.33)** — Nach dem Vorbild der offiziellen Loxone-Bibliothek: vorhandener Zugang wird beim Wiederverbinden weiterverwendet, ersetzte Zugänge werden freigegeben (keine Token-Leichen mehr am Miniserver, Name „tilebert“); bei dauerhafter Ablehnung längere Pausen. PIN funktioniert in allen Antwortformaten des Miniservers. Zentral Tor/Fenster/Alarm/Audio nutzen den dokumentierten Weg über die ausgewählten Bausteine. Zeiten (Endzeiten, Statistik, Wecker, Lüftung, NFC) nach der Uhr des Miniservers. „Miniserver startet neu“ wird erkannt, Wartezeit nach Sperre beachtet, Statistik-Ausweichpfad, NFC „Gerade nicht berechtigt“.
- **Bausteine nachgeschärft (0.20.32)** — Mit einem Miniserver-Simulator alle Loxone-Bausteintypen durchgetestet. Fixes: PIN-Feld im Alarm-Vollbild war verdeckt (Quittieren/Unscharf gesicherter Alarme ging nicht); Zeitleiste der Raumregelung erschien nie (Zeitplan-Daten wurden verworfen); Rauchmelder-Ursache als Text statt Zahl; Sauna-Modus 0 = Aus; pausierte Audio-Zone zeigt „Pause“. Analoge Schaltuhr: Wert für den Timer wählbar statt fest 1. Raumregelung Eco/Komfort übersteuert jetzt 1 h statt dauerhaft. Jalousie-Befehle wie in der Loxone-Doku.
- **Bausteine ausgebaut (0.20.31)** — Jalousie mit Automatik und Lamellen (ohne Positionsregler), Lichtsteuerung mit einzelnen Lichtkreisen, Wecker mit Ein/Aus je Wecker und Weckzeit stellen; Audio mit Zufall/Wiederholen/Ein-Aus, Zentral Audio/Alarm/Tor/Fenster mit Sammelbefehlen, Farbwahl mit Farbton/Sättigung/Weiß; Lüftung, Klimaregler (Modus und Sollwerte), Bewässerung je Zone mit Dauer, Sauna, Touch & Grill, Postkasten quittieren, Intercom-Klingelhistorie, Energiemanager-Lasten freigeben/sperren, Texteingabe, Auf/Ab und Links/Rechts. Neu bedienbar: NFC Code Touch, Panikalarm, PulseAt; ACControl wird unabhängig von der Schreibweise erkannt. Fixes: Weckernamen mit Umlauten, „Alle scharf“ bei PIN-geschützten Anlagen, Bewässerung zeigte nie „läuft“, Betriebsstunden in Sekunden statt Stunden; Tippflächen auf 44 px. Grundsatz: tilebert schaltet und informiert, konfiguriert aber nicht.
- **Port einstellbar, HTTPS-Übernahme, Stopp-Hinweis (0.20.30)** — Port der Weboberfläche auf der Plugin-Seite einstellbar (Standard 8098, bleibt bei Updates erhalten); vor jedem Start Prüfung, ob der Port belegt ist, mit Anzeige wer ihn belegt. „Aus LoxBerry übernehmen“ nutzt bei „HTTPS bevorzugen“ den HTTPS-Port; Protokoll HTTP/HTTPS wird gespeichert statt aus dem Port geraten (Auswahl auch im Formular). Plugin-Seite zeigt klar, ob tilebert bewusst gestoppt, durch einen belegten Port blockiert oder unerwartet nicht gestartet ist.
- **Töne am Gerät aufgeräumt (0.20.29)** — Töne in den Gerätedetails als Zeilen wie die Effekte (Name, Standard/geändert, Schalter rechts); alle Quellen ausgeschrieben, auch die Alarm-Melder; ab vier Namen „+n weitere“ mit Hover bzw. Tippen zum Aufklappen. Dazu Housekeeping: Doku, verwaiste Übersetzungen, toter Code.
- **Weniger Last auf Wandpanels, TbViewer 5.14 (0.20.28)** — Anti-Einbrenn-Drift ohne Dauer-Neuzeichnen (Kachelseite und Nacht am Shelly ~1 % statt ~15 % CPU); Kamera-Einzelbilder nur noch bei neuem Bild (keine Duplikate), ein Decode je Bild; Türstations-Widget höchstens 2 Bilder/s (Klingel-Vollansicht ungebremst); TbViewer 5.14: schlankere WebView-Ebenen, Shelly-Schoner wirklich dunkel (Backlight 11 statt 169). Optik unverändert.
- **Schneller und schlanker (0.20.27)** — Config und Panel werden komprimiert und mit Zwischenspeicher ausgeliefert (Config ~70 % weniger Daten, Panel beim erneuten Laden fast nichts); weniger Rechenaufwand bei Live-Updates im Panel; Config im Leerlauf mit halber CPU-Last, Speicherleck bei Reiterwechseln behoben; Geräteliste vom Server ~5× schneller; Live-Nachrichten einmal für alle Panels erzeugt; toter Code entfernt. Fix: Wecker – schneller Doppeldruck konnte ein endloses Intervall hinterlassen. Optik unverändert.
- **Raster-Editor optimiert (0.20.26)** — Am Handy wieder scrollbar, Ziehen nach kurzem Halten; größere Tippflächen für ✕ und Größen-Ecke; Kacheln per Tastatur bedienbar; neue Rückmeldungen (Rückgängig, kein Platz, Suche zurücksetzen); ruhigeres Layout (Suchfeld, Symbole, Leerzustand); schneller bei vielen Bausteinen. Fixes: Antippen einer kleinen Kachel konnte sie löschen; Tauschen konnte überlappen; Rückgängig nach Rasterwechsel/Tab-Entfernen/Panelwechsel; breite Widgets fielen beim Rasterwechsel weg; Größen-Ecke rechts falsch; Ladefehler ergab leeren Tab; EN-Texte.
- **Geräte-Effekte, Wetter aus Loxone, aufgeräumte Config (0.20.25)** — Effekte (Animation, Kontrast, Lichtszenen, Werte groß, animierte Symbole) jetzt je Gerät statt je Panel (Wandpanels Standard: Animation Mittel, Kontrast aus; bisherige Werte werden übernommen, Browser ohne Gerätekennung nutzen Standardwerte). Wetter kommt standardmäßig vom Loxone-Wetterdienst; Open-Meteo nur noch als Option ohne Loxone-Wetterdienst, kein automatischer Rückfall; Sonnenzeiten lokal berechnet. Audioserver mit Schalter je Server. Befehlskontrolle immer an. System: Kalender und Kameras getrennt. Panel-Untermenü schmaler, „Öffnen“ bei der Start-Adresse. Raster-Editor: Bausteinlisten mit Raum unter dem Namen. Fix: doppelte Audioserver-Verbindungen nach dem Speichern.
- **Startseite aufgeräumt (0.20.24)** — Prerelease. Gerätekachel: online zuerst, offline unten, jeweils alphabetisch; Hinweis „Geräte seit über 1 h offline“ entfernt.
- **Fixes aus LoxPanel (0.20.23)** — Prerelease. PIN-Abfrage auf jedem Bedienweg gesicherter Bausteine (aus LoxPanel #99), sichere Wiederherstellung von Sicherungen, kein Hängen bei ungültigen Energiewerten (#95), Miniserver-Zugang wird vor dem Speichern geprüft (#87, #100), Änderungen während des Speicherns gehen nicht mehr verloren (#98).
- **Assistent visueller, Hauptmenü neu (0.20.22)** — Prerelease. Panel-Assistent mit Piktogrammen, Geräteform Eine Hälfte / Zwei Hälften / Hochkant, volle Start-Adresse, „Wie ein vorhandenes Panel“; Hauptmenü im Stil der Panel-Liste; Panelname als Titel im Inhalt; Config schreibt beim Öffnen nichts mehr.
- **Panel-Assistent neu (0.20.21)** — Prerelease. „+ Panel hinzufügen“ in 3 Schritten (Name und Gerät, Inhalt, Zusammenfassung), speichert nur das neue Panel, ordnet auf Wunsch ein bekanntes Gerät zu; TbViewer 5.12.
- **Config aus einem Guss, klarere Texte (0.20.20)** — Prerelease. Einheitliche Schalter, Höhen, Fokus und Zeilen; Gerätedetail in Karten; Raster-Editor, Speicherleiste und Dunkel-Theme angeglichen; Kontraste und Tippflächen nach WCAG; Panel löschen nur noch bewusst; alle Texte sprachlich überarbeitet; TbViewer 5.11.
- **Einstellungen am Gerät: Feinschliff (0.20.19)** — Prerelease. Zahnrad-Wasserzeichen links unten, Hinweis „Mehr in der Config“ entfernt.
- **Einstellungen am Gerät mit Branding (0.20.18)** — Prerelease. tilebert-Marke im Kopf, Zahnrad als Wasserzeichen in der Ecke, Kopfzeile dezent abgesetzt.
- **Einstellungen am Gerät aus einem Guss (0.20.17)** — Prerelease. Die Einstellungsseite am Gerät sieht aus wie eine Tab-Seite (Schalter wie auf den Kacheln, Pillen statt Auswahllisten, Panel-Titel); Offline-Geräte in der Config eingeklappt; 5×-Tippen mit Durchtippsperre; TbViewer 5.10 behält den Startbildschirm über Updates.
- **Geräte-Einstellungen (0.20.16)** — Prerelease. Geräteseite neu (Liste + Detail), Einstellungen pro Gerät mit sinnvollen Standards je Gerätetyp (Töne einzeln, Abdunkeln, Präsenzerkennung, Helligkeit), Klingel je Türstation, Alarmbausteine-Karte, Wecker nur mit Kachel im Panel, Einstellungen am Gerät (5× tippen / ⚙), TbViewer 5.10 auch als reine App für Android-Tablets.
- **Dashboard bleibt Startpunkt (0.20.15)** — Präsenz schließt das Dashboard nie mehr; nur Wischen oder Tippen führt zu den Tabs. Präsenzerkennung nur noch An/Aus, „Nachts Kamerabild nur bei Präsenz zeigen“.
- **Präsenzerkennung (0.20.14)** — TbViewer: Annäherung und Helligkeitsänderung sind jetzt eine „Präsenzerkennung“. Nachts weckt jede der beiden das Display (hell, Kamera live, danach wieder gedimmt); eingeschaltetes Licht hält nicht mehr dauerhaft wach. In der Config nur noch eine Option.
- **Handy dunkelt nachts nie ab (0.20.13)** — Panels auf Handys werden nachts nicht mehr abgedunkelt und schalten bei Leerlauf nicht ab; das Handy regelt seine Helligkeit selbst. Erkannt über den Gerätetyp, sonst über den Browser.
- **Pluginseite geglättet (0.20.12)** — Panel-Auswahl als Pille, Zertifikat-Zeile in normaler Schriftgröße, Kopf ohne Zierfläche.
- **Pluginseite im tilebert-Design, Prerelease-Kanal (0.20.11)** — Die LoxBerry-Pluginseite nutzt jetzt Logo, Farben und Formen von tilebert. Updates: Releases laden das geprüfte Release-ZIP; neu gibt es einen Prerelease-Kanal (in der LoxBerry-Plugin-Verwaltung wählbar).
- **Repo heißt tilebert (0.20.10)** — Das GitHub-Repo heißt jetzt actionhero-zz/tilebert; Update-Quelle und Links umgestellt (alte Adressen leiten weiter). Screenshots unter docs/img.
- **TbViewer-Infoseite (0.20.9)** — TbViewer 5.6: 5× schnell aufs Display tippen öffnet eine Infoseite mit TbViewer- und tilebert-Version, Server und Launcher-Status; Neustart (zweimal tippen) und Launcher wählen. Sprache folgt tilebert.
- **Logo und Feinschliff (0.20.8)** — tilebert-Logo in Config, Panel-Start und TbViewer 5.5 (Fehlerseiten, App-Icon, Startbild); sicherere Links und Passwortmaske, Speichern mit Doppelklick-Schutz und Zeitlimit, Nachtmodus behält Loxone-Auswahl, englische Texte vervollständigt.
- **Aufgeräumt (0.20.7)** — Altlasten und ungenutzte Texte entfernt, Doku aktualisiert, Plugin-Paket schlanker (ohne Entwicklermaterial). Keine Funktionsänderung.
- **Config neu geordnet (0.20.6)** — System mit 5 Reitern (Loxone, Kalender & Kameras, Alle Panels, Passwortschutz, Diagnose), Geräte mit 2 Reitern, Kamera-Karten, Startseite nur mit offenen Schritten, einzeiliger Kopf, Suche findet jede Karte, alte Links leiten weiter. Behoben: Kalender-Änderungen gingen beim gemeinsamen Speichern verloren.
- **Config neu sortiert (0.20.5)** — Begriffe Panel/Gerät/Hälfte, Reiter „Display & Nacht“, Nachtquelle Loxone/Sonne/Uhrzeit, Kamera-Passwörter maskiert, Geräte hinzufügen/umbenennen/aufräumen mit Rückgängig, TbViewer-Status, bessere Kontraste und Tippflächen.
- **Konfiguration vollständig auf Englisch (0.20.4)** — Die Konfigurationsseite ist jetzt komplett ins Englische übersetzt (rund 600 Texte), einschließlich der Seite „Unterstützte Geräte“, Tooltips, Platzhalter, Widget-, Schrift- und Untertab-Namen. Die Sprache wählst du oben rechts. Die Web-App auf den Panels bleibt vorerst deutsch.
- **TbViewer schaltet nie aus, Licht und Annäherung wecken, TbViewer-Status in der Gerätekarte (0.20.3)** — TbViewer schaltet bei Leerlauf nie mehr ab: Es erscheint das Dashboard, nachts gedimmt nach „Abdunkeln um“ (ausschalten nur auf Befehl von Server/Loxone). Nachts holen Annäherung oder Licht im Raum (Lichtsensor, leichte Schwelle) die normale Helligkeit und das Kamera-Livebild zurück, danach Nachlauf und wieder gedimmt. Gerätekarte: TbViewer erscheint nur bei Android-Geräten, mit klarem Status und einer Aktion – installieren, Update installieren, „installiert und aktiv“ (erneut installieren) oder „Als Anzeige einrichten“; Ergebnis direkt in der Karte. Texte zu Display und Sensoren angepasst.
- **TbViewer zeigt tagsüber das Dashboard, nur noch TbViewer in der Config, Quickcheck (0.20.2)** — Mit TbViewer wird das Display bei Leerlauf tagsüber nicht mehr schwarz: nach der Leerlaufzeit erscheint das Dashboard, ausgeschaltet wird nur nachts (Betriebsmodus) oder auf Befehl; beginnt die Nacht im Leerlauf, geht es dann aus. Die Config enthält keine Fully-Kiosk-Funktionen mehr (Fully neu starten/installieren, Remote Admin, Fully-Quelle, Display-Treiber „Fully“); gespeicherte Fully-Angaben bleiben unangetastet. Fix: Die Geräteseite der Config warf beim Laden gelegentlich einen Fehler (Gerätetypen vor den Metadaten). Neu für Entwickler: Prüfroutine `qa/quickcheck/qc.sh` (pre/post/pm, siehe docs/QUICKCHECK.md; nicht im Plugin-ZIP).
- **Korrekturen nach Prüfung, TbViewer 5.4 (0.20.1)** — Annäherung weckt das Display jetzt auch im Panel (Leerlauf startet neu, nächster Tipp wird nicht verschluckt). Auto-Helligkeit nur auf Shelly mit TbViewer; ohne bisherigen Lichtwert dunkelt das Panel nachts wieder nach dem Betriebsmodus ab. Nachts öffnet auch ein Tipp die Kamera, bei „Nichts tun“ nicht die Annäherung. Keine Fully-Fehlalarme mehr in Assistent und LoxBerry-Seite, Fully-Texte entfernt, überall „TbViewer“, englische Texte ergänzt. Server merkt sich die zuletzt genutzte Anzeige je Gerät (auch offline richtig angezeigt), Fully-Neustarts nur bei Fully-Geräten, alte Profiltitel „LoxPanel“ werden zu „tilebert“, `/favicon.ico`. TbViewer 5.4: Schutz-Token für die Gerätebrücke (fremde Webseiten in Kacheln können das Display nicht steuern), lädt nur die Panel-Adresse, Debugging aus. **Beim Update erst das Plugin, dann „TbViewer installieren“.** Display-Treiber (WallPanel/Fully-REST) lassen sich nur noch ändern, wenn bereits einer gesetzt ist. Der nächtliche Fully-Neustart greift erst nach der ersten Verbindung des Geräts.
- **tilebert: neuer Name und neues Logo, App TbViewer, Sensoren nachts (0.20.0)** — LoxPanel Favoriten heißt jetzt **tilebert** (ein LoxPanel Fork von Lenardo1) mit neuem Logo (Plugin-Icon, App-Icon, Favicons: gelbe Kachel für die Web-App, blaue für die Konfiguration). Die Android-App heißt **TbViewer** (5.2) und zeigt tilebert an; in der Config unter Geräte „TbViewer installieren“ (Shelly bekommt einen Hinweis), Fully Kiosk ist aus der Oberfläche entfernt. Nachts zeigt die Kamera nur bei Annäherung live (sonst abgedunkeltes Standbild „Live-Bild bei Annäherung“; Berührung und Klingel öffnen ebenfalls, 30 s Nachlauf; abschaltbar unter Display & Nacht → Sensoren). Annäherung hellt nachts kurz auf. Shelly mit TbViewer regelt die Helligkeit nach dem Lichtsensor statt nach „Abdunkeln um“. Fix: Die Konfiguration speicherte beim Öffnen die Browsersprache als Panelsprache. Technische Kennungen (Plugin-Ordner loxpanelfav, Konfigdateien) bleiben, Updates laufen weiter.
- **Updates von main (0.19.114)** — Das Plugin holt Updates jetzt vom Branch `main` des Repos (vorher `claude/festive-sagan-avv9if`). Keine Funktionsänderung; nötig, damit der alte Branch später entfallen kann.
- **TbView: eigene Kiosk-App statt Fully, Sensor-Optionen, Wetter immer Max/Min (0.19.113)** — Launcher 5.0 mit TbView: eigene Vollbild-Anzeige für das Panel (Fully bleibt als Fallback, Umschalten im Einrichtungsassistent „Anzeige: TbView / Fully Kiosk“). Display aus/an, Wecken per Annäherung, echte Helligkeit nachts statt Abdunkel-Fläche. Neu unter Aussehen → Display & Nacht → Sensoren: „Bei Annäherung“ (Display einschalten / zusätzlich Dashboard schließen / nichts) und Helligkeit automatisch per Lichtsensor mit Mindest- und Höchstwert (nur TbView). Geräteliste zeigt TbView, Shelly wird unter TbView erkannt; Geräte-ID unter TbView beginnt mit „tb-“ (Gerät erscheint beim Wechsel einmal neu). Wetter-Widget: immer Max und Min, passt es nicht in die Breite nur Max; Auswahl „Je Tag anzeigen“ und „Schmale Kachel“ entfernt; Verlauf in 3×2/2×2 lässt den Tagen Vorrang (große Vorschau-Schrift wurde abgeschnitten).
- **Wetter-Widget: Max/Min wieder sichtbar, Anzeige je Tag wählbar (0.19.112)** — Dashboard-Wetter: Max/Min je Tag fehlte seit 0.19.102 in schmalen und flachen Kacheln (1×2, 1×3, 2×1, 3×1). Flache 3×1-Karte zeigt das aktuelle Wetter links und die Tage rechts in voller Höhe (Symbol mittig), 2×1 setzt das Symbol links neben Tag und Max/Min, schmale Spalten zeigen Max über Min. Neu im Kachel-Editor: „Je Tag anzeigen“ (Symbol, Max/Min, Regen % – nur mit Open-Meteo) und „Schmale Kachel: 2 Tage statt Max über Min“. Vorschau höchstens 3 Tage (gespeicherte 4 werden zu 3). Config: Sortieren per Ziehen (Statusleiste, Status-Ampel, Kameras) wird jetzt gespeichert. README-Changelog ohne angepinnten Eintrag. (Forum #74.1)
- **Geräte-Log mit Sensoren (0.19.111)** — System → Diagnose → Geräte-Log enthält jetzt „Sensoren“: Sensorliste mit letzten Werten und einen 10-s-Mitschnitt des Näherungssensors (beim Holen Hand annähern) – prüft, ob das Shelly Wall Display bei Annäherung Werte liefert. README: doppelte Einträge 0.19.105/0.19.91 entfernt.
- **Hinweis auf neue Launcher-Version (0.19.110)** — Geräte → „Einrichten per adb“: Bringt das Update eine neuere LoxPanel-Launcher-Version mit als am Panel installiert, erscheint dort ein kleiner Hinweis (z. B. 3 → 4); „Launcher einrichten“ aktualisiert. Die Version wird beim Öffnen der Gerätekarte einmal je Sitzung per adb gelesen (nur lesend, zusammen mit Helligkeit/Tipp-Tönen).
- **Android-Launcher 4.0: Autostart, Fully nach vorn, Bunt-Design (0.19.109)** — Shelly-/Android-Launcher startet Fully nach 10 s von selbst (nach Boot, Fully-Absturz oder Verlassen von Fully), dezenter Countdown, jeder Tipp bricht ab – Shelly-Oberfläche bleibt erreichbar. Läuft Fully schon, holt das LoxPanel-Symbol es nur nach vorn statt die Seite neu zu laden. Design wie Theme „Bunt“, targetSdk 24 (Android 15 installiert ältere Apps nicht). Einrichtung überspringt die Installation, wenn das Panel dieselbe oder eine neuere Launcher-Version hat.
- **Zustand einzeilig auf allen Seiten mit Liste (0.19.108)** — Detailseiten mit Eintragsliste (Fenster/Türen, Bewässerung, Zentralbausteine, Licht) zeigen den Zustand einheitlich als eine Zeile (2 offen · 16 Fenster) statt als große Zahl – die Liste rückt nach oben. Fenster-Zeilen mit Zustandswort auf 480×480 einspaltig, damit die Namen lesbar bleiben.
- **Zentralbausteine einheitlich, Taster-Knopf, Intercom-Nebenaktionen (0.19.107)** — Zentral-/Sammelbausteine: Kachel und Detail nennen denselben Zustand (Fenster „2 offen · 1 gekippt", Licht „3 Räume an", Rollläden „3 von 16 offen", Alarm „0 von 2 scharf", Audio „1 von 2 spielen"). Fenster-/Türüberwachung ohne Indikator-Punkt, Zustandswort rechts (offen/gekippt/verriegelt/geschlossen), Unterzeile nur Raum. Taster-Knopf auf Kacheln wie die Pfeil-Knöpfe (Theme-Farben, 30 px, Aktiv-Farbe beim Impuls). Intercom: Nebenaktionen (Verknüpft) rechts oben statt in der Namens-Pille.
- **Wert-Kacheln: Wasserzeichen größer (0.19.106)** — Werte groß auf Kacheln: Piktogramm-Wasserzeichen auf das Dreifache der Wertgröße vergrößert (ca. 148 px, zwei Drittel sichtbar) wie im abgenommenen Mockup.
- **Werte groß als globale Option, Licht-Zustand kleiner (0.19.105)** — „Werte groß auf Kacheln" ist jetzt eine globale Darstellungs-Option (System → Darstellung → Effekte) mit Panel-Auswahl „Wie Standard / An / Aus" und Kachel-Override; bisherige Panel-Einstellung bleibt erhalten. Licht-Detail: einzeilige Zustandszeile „An · Szene" auf max. 24 px begrenzt (griff vorher live nicht und war 62 px groß).
- **Werte groß auf Kacheln, Licht-Zustand einzeilig, Scroll-Fixes (0.19.104)** — Neu: Option „Werte groß auf Kacheln" (je Panel unter Aussehen, je Kachel überschreibbar): reine Wert-Kacheln zeigen Zahl kachelfüllend in einheitlicher Größe, Einheit hochgestellt, Piktogramm als Wasserzeichen. Licht-Detail: Zustand einzeilig „An · Szene" statt großer Zahl, mehr Szenen sichtbar, Liste scrollt zur aktiven Szene; Aus-Stimmung nur im Aus-Knopf. Fixes: Protokoll-Bausteine (z. B. Handtuchheizung) scrollbar, Zurück aus einem Baustein landet an der vorherigen Scrollposition, Kacheltext in Favoriten und Raumansicht gleich ausgerichtet, keine alten Seitenpunkte in Detailansichten.
- **Nebenaktionen im Kartenkopf, Heizung wie Rollladen (0.19.103)** — Panel: Verlauf, Verknüpft und Quellen stehen in allen Detailansichten als runde 44-px-Knöpfe rechts oben im Kartenkopf (max. 2 sichtbar, sonst ⋯-Menü, nie weggelassen); Erzwingen der Bewässerung als normale Pille. Heizung neu aufgebaut wie der Rollladen: −/+ direkt am Ist-Wert, eine ruhige Textzeile (Soll, Modus, Zustand) plus nur der tippbare Betriebsart-Chip, Raum im Kopf, Betriebsarten-Pillen unten. Fixes: Handy-Wetter ohne abgeschnittene Tage, Offline-Gerät zeigt Hinweis statt leerer Steuerung, Klingeln testen als sofort wirkend markiert, Miniserver-Hilfe korrigiert.
- **Design-Kritik umgesetzt: Config aufgeräumt, Energiefluss, Jalousie, Szenensymbole (0.19.102)** — Config: ein Speichermodell (nur Speichern primär, sofort wirkende Aktionen mit Blitz, Gefährliches rot abgesetzt mit Rückfrage), ein Auswahl-Stil (Ring + Häkchen), Karten vereinheitlicht, Gerätekarte in einklappbaren Gruppen (offline ohne Steuerung), Raster-Editor mit Bausteinliste daneben und einheitlichen Begriffen, Hilfe als Popover, ruhiges Such-Popup, Dunkel-Theme-Kontraste. Panel: Energiefluss-Diagramm größer ohne Überlappung, Loxone-Fehlwert als –, Jalousie-Detail nach Schema (runde Auf/Ab neben dem Wert), einheitliche Szenensymbole, Zustandsfarben nach Standard, Schrift min. 11 px, Wecker zweispaltig, Handy-Wetter ohne Überlauf, Hinweis bei unbekanntem Profil.
- **Config: Kopfmenü schrumpft beim Scrollen, Theme-Umschalter beim Einklappen (0.19.101)** — Config: Beim Scrollen schrumpft das ganze Kopfmenü mit (Menüpunkte niedriger ohne Punkt, Suche nur Symbol, kleinere Sprach-/Theme-Umschalter). Theme-Umschalter im Kopf stellt sich beim Einklappen der Seitenleiste nicht mehr senkrecht.
- **Config-Menü wie Panel-Tabs, Statusleisten-Einstellungen kompakt, Szenen zweispaltig (0.19.100)** — Config: Hauptmenü im Stil der Panel-Tab-Leiste (Kachelradius, aktive Fläche, Punkt in Akzentfarbe), Statusleiste – Anzeige je Baustein kompakt (Segmentschalter, Schalter Loxone-Symbol in einer Zeile). Panel: Einträge in Detailansichten (z. B. Lichtszenen) höchstens zwei Spalten, keine Stauchung mehr – bei vielen Einträgen wird gescrollt.
- **Statusleiste mit Statustext, Nachtmodus nur Betriebsmodi (0.19.99)** — Statusleiste: je Status-Baustein wählbar Symbol / Text / Symbol + Text, optional Loxone-Statussymbol in Zeilenfarbe (Anwesenheit, Müll usw.); zweizeilige Leiste schiebt das Raster nach. Nachtmodus: Auswahl nur Loxone-Betriebsmodi (bisheriger Baustein bleibt gültig), Karte links unter Aussehen, Hilfetext neu; mehrere aktive Betriebsmodi werden erkannt.
- **Design-Kritik umgesetzt: Detailseiten, Popups, Heizung, Konfig (0.19.98)** — Detailseiten nach einheitlichem Schema (Kopf Raum+Name, großer Ist-Zustand, Chips, Einträge, Aktionen); Heizung nach Loxone-Vorbild (Ist groß in Zustandsfarbe, Sollwert −/+, Zeitleiste aus Loxone-Zeitplan); Taster ‚Zuletzt ausgelöst'; Hintergrund-Piktogramm-Regel; Kachel-Grundlinie; Seitenpunkte statt Scrollbalken, Raumseiten exakt geschnitten; Popup-Standard (Blatt/Menü/Hinweis/Alarm, Ebenen-Tokens); Energiefluss-Anordnung wie Loxone-App; eigene Farben je Vorlage; Nachtmodus mit Loxone-Betriebsmodi; Wecker-Überschrift/Markierung; Verlauf ‚Noch zu wenig Messwerte'; Handy quer/hoch, Bewässerung 480, eine Aktivfarbe; Konfig: Gerät hinzufügen mit Gerätewahl und ADB-Einrichtung, Gerätekarte gegliedert und offline ausgegraut, einheitliche Muster, Nachtmodus unter Darstellung, Handy-Optimierung; Sicherheit (Befehlsprüfung, PIN-Sperre, Cross-Site-Schutz, Cover ohne Weiterleitung); iPad-iOS-15-Rückfälle; Theme-Kontrast hell; Server-RAM/CPU in der Diagnose.
- **Kopf ohne Seitennamen, Schalter wieder klein (0.19.97)** — Raum-/Tabbezeichnung oben in der Leiste wieder entfernt; Kachel-Schalter wieder 38×22 (Pfeile bleiben 44 px).
- **Querformat für niedrige Fenster (0.19.96)** — Jedes Querformat-Fenster bis 430 px Höhe bekommt die Handy-Querformat-Darstellung (auch Desktop-Browser), keine abgeschnittenen Kacheln mehr. Wandpanels unverändert.
- **Kachel-Bedienelemente auf Handy (0.19.95)** — Handy hochkart: Auf/Ab-Knöpfe nebeneinander (passen in die Kachel); niedrige Fenster unter 430 px Höhe (Handy quer, kleines Browserfenster) nutzen die kleinen Pfeile/Schalter. Wandpanels unverändert.
- **Prüfrunde: Seiten, Kopf, Szenen, Handy quer, Upstream-Fixes (0.19.94)** — Kachelseiten exakt geschnitten mit Seitenpunkten; Seitenname im Kopf neben den Brotkrumen; Licht mit vielen Szenen ohne internes Scrollen; Kachel-Pfeile 44 px und Schalter 52×32 (3×3 unverändert); eigene Darstellung für Handy quer (Wetter, Rollladen, Heizung, Wecker, Wetter-Blatt, Kachelnamen); Protokoll-Baustein (Tracker) sauber getrennt; Präsenz-Kachel deutsch; Verlauf mit Abstand oben, keine Min/Max bei wenigen Punkten; Wetter-Blatt heute wie Dashboard plus Tagesvorhersage, schließt beim Navigieren; größere Tippflächen. Upstream-Fixes: Kalender (verschobener Einzeltermin, Zeitumstellung), Audioserver-Kopplung, Display-Kennwort nicht mehr über /api/meta, Geräte speichern, Betriebsart-Singular, Verlauf auf der Uhr-Seite.
- **Verlauf passt auf jedes Panel, Config schmaler (0.19.93)** — Verlauf (Detailseite und Pane) füllt den verfügbaren Platz ohne Scrollen, gezeichnet in echter Pixelgröße; weiß hinterlegt wie die Wetter-Diagramme, Linie in der Aktiv-Farbe des Themes, gestrichelte Hilfslinien, Höchst-/Tiefstwert an der Kurve. Wetter-Detail: Regenbalken bleiben im Diagramm. Config: Seitenleiste schmaler (lange Panelnamen umbrechen), Theme-Auswahl rechts oben.
- **Kamera im Browser läuft weiter (0.19.92)** — Fix: Kamera wurde nach der Leerlaufzeit auch in normalen Browsern (Laptop, Tablet ohne Fully) angehalten, obwohl das Display an bleibt. Jetzt nur noch, wenn das Display wirklich ausgeht (Kiosk-App) oder der Tab verborgen ist.
- **Performance und Stabilität (0.19.91)** — Server: WebSocket-Heartbeat, verwaiste Kamera-Betrachter und adb-Prozesse beendet, front_task und CamHub robust, gedrosseltes Fehler-Log, Hintergrund-Task-Fehler gemeldet, zuletzt-gesehen täglich gespeichert (kein versehentliches Löschen aktiver Geräte), gleiche Ansichten einmal je Takt gerendert, Statistik im Hilfsthread und Speicher begrenzt, iCal nacheinander und mit Cache, Audioserver-Backoff und sauberes Schließen, Keepalive robust. Panel: Tab-Leiste/Skalierung/Panes/Spark/Diagramme nur bei Änderung, Fehler-Schutz je Nachricht, Reconnect mit Backoff, Absturz bei leerem Statustext behoben, Uhr-Formatierer gepuffert, Alarm-Puls ohne Neuzeichnen. Diagnose: Renderzeit je Minute.
- **Shelly-Entlastung 2, Geräte-Log, Reiter (0.19.90)** — Dashboard: ändert sich nur das Wetter, sendet der Server nur das Wetter statt aller Termine; das Panel zeichnet Wetter/Termine nur bei geändertem Inhalt neu. Kamera wird bei ausgeschaltetem Display angehalten (Leerlauf, Server, Fully) und beim Aufwecken sofort fortgesetzt. Diagnose-Zeile mit Hänger-Messung (lange Rechenschritte). Geräte-Log mit Audio-Verlauf, Tipp-Ton-Einstellung, allen Android-Einstellungen und Systemeigenschaften. System: Darstellung zwischen Bedienung und Sicherheit.
- **Diagnose-Bereich, Shelly-Entlastung, nächtlicher Fully-Neustart (0.19.89)** — System → Diagnose bündelt Diagnose-Log (Speichern über die Seitenleiste, Speicherstand in der Kachel), Geräte-Logs per adb und Test-Ton. Shelly: Kamera als Einzelbilder statt MJPEG-Dauerstrom, keine Glas-Unschärfe, verwaiste Kamera-Streams werden beendet, kein verstecktes Vorladen. Option je Gerät „Fully nachts neu starten“ (3:05, Vorgabe Shelly an). Geräte-Log mit Fully-Speicheraufteilung, Diagnose-Log mit Speicherverlauf des Panels. Geräte zeigen „verbindet …“ beim Wiederverbinden.
- **Entlastung für schwache Panels, Taster-Historie, Geräte-Log (0.19.88)** — Shelly/schwache Panels: Einbrennschutz springt alle 2 min statt dauernd zu animieren, Kamera-Widgets mit 5 Bildern/s (Klingel-Vollansicht ungebremst), Kamera-Pillen ohne Glas-Unschärfe. Taster: Detailansicht zeigt die letzten 3 Auslösungen mit Uhrzeit, Ergebnis (erfolgreich/nicht erfolgreich) und Quelle (Panel oder Loxone), bleibt über Neustarts erhalten. Geräte: neuer Knopf „Geräte-Log holen“ liest Android-Protokoll, Hänger, Speicher und CPU per adb (nur lesend) als Textdatei.
- **Petrol als Aktiv-Farbe, Raum-Kacheln auf dem Handy (0.19.87)** — Design bunt: eingeschaltete Kacheln (Symbol, Zustand) in Petrol #136976 statt Bernstein – besser lesbar (6,3:1) und abgestimmt auf Mint und Blau der Palette. Rücknahme: in theme_colors.py "on" wieder auf #b37400. Handy: auch Raum- und Kategorie-Ansichten mit quadratischen Kacheln und zweizeiligen Namen.
- **Agileres Verhalten bei Ausfällen (0.19.86)** — Kamera offline: wachsende Pausen statt Dauerversuch (Server 3–30 s, Panel 8–60 s), Panel pausiert bei ausgeblendeter Seite, Log meldet einmal und „liefert wieder“. Befehle laufen je Panel in einer eigenen Warteschlange – in Reihenfolge, ohne Ping und Navigation zu blockieren. Config fragt Geräte nur bei sichtbarem Tab ab.
- **Diagnose-Erkenntnisse umgesetzt (0.19.85)** — Kein Fehlalarm mehr bei ausgeblendeter Seite (Hintergrund-Tab, dunkles Display): geprüft wird beim Sichtbarwerden per Ping, erst ohne Antwort neu verbunden. Audioserver: wachsende Pause bei Ausfall (5–60 s), 10 min wenn der Name nicht auflösbar ist, Fehler nur einmal im Log. Config → Audio: Live-Daten je erkanntem Audioserver abschaltbar, mit Status (verbunden / nicht erreichbar).
- **Zuverlässigere Live-Werte, Diagnose-Log, Kamera-Rücksprung (0.19.84)** — Server beliefert alle Panels gleichzeitig – ein hängendes Panel bremst die anderen nicht mehr aus; Sendesperre je Panel, alle Sendungen mit Zeitlimit; keine veraltete Ansicht nach Navigation. Neu unter System: Diagnose-Log (an/aus, Größe, Herunterladen, Löschen) mit Server- und Panel-Ereignissen und Minuten-Statistik. Kamera-Widget springt nach einstellbarer Zeit ohne Bedienung zurück zu Kamera 1 (Standard 3 min).
- **Farben, Wetter-Info, Verbindung, Handy quer (0.19.83)** — Farbprüfung: Designs dunkel/hell mit klar abgestuften Ebenen, lesbare Badge-Zahlen, Config baut auf dem Panel-Design auf. Wetter-Info: eine Kurve je Ansicht, Titel stets frei, Zeitachse auch abends, klarere Chips (Temperatur jetzt, Regen gesamt, Gefühlte Temperatur, Sonnenschein), Tag wechseln per ‹ › oder Wischen. Verbindung: hängende Verbindungen und aufwachendes Display werden erkannt und neu aufgebaut (Shelly X2i). 3×3: Auf/Ab in kleinen Kacheln nebeneinander; Online-Punkt entfernt (Hinweisbalken bleibt). Handy quer: Widgets füllen leere Zellen, Uhr-Reihe flacher.
- **Detailansichten einheitlich (0.19.82)** — Alle 39 Bausteintypen geprüft. Einträge jeder Detailansicht (auch Lichtstimmungen) als Listenzeilen: eine Spalte bis 4, ab 5 oder breit zwei gleich breite Spalten, Handy immer eine; Aktionsreihe breit max. 640 px mittig; Wecker: großer Wert vor der Erklärzeile; Fensterüberwachung im Detail-Schema (offen/gekippt/alle zu, Fenster als Anzeige-Zeilen); ruhigere Statuswörter; Listen-Symbol wieder eigenes. Neue Panels und frische Installationen starten mit 2×2. Designsystem als Ordner design-system/.
- **Quadratische Kacheln auf dem Handy (0.19.81)** — Regel: Kacheln der Ebene 1 sitzen immer in quadratischen Rasterzellen (2×1 = 2:1, 2×2 = 1:1). Auf dem Handy kommt die Zeilenhöhe jetzt aus der Spaltenbreite statt aus der Bildschirmhöhe – kein Strecken oder Stauchen mehr je nach Gerät.
- **Anzeige und Bedienung klar getrennt (0.19.80)** — Keine eigene Logik: Bewässerungszonen sind wieder reine Anzeige (Name, Dauer, laufende Zone aus Loxone), gesteuert wird über Start/Erzwingen/Stopp. Neue Regel „Fläche heißt tippbar“: Bedienelemente haben immer eine Fläche (Haupt deckend, Nebenaktionen und Chips halbtransparent), reine Anzeigen nur eine Haarlinie, laufend mit Indikator statt dunkler Füllung; Einträge, die eine Ansicht öffnen, zeigen einen Pfeil.
- **Bewässerungszonen bedienbar (0.19.79)** — Tippen auf eine Zone (z. B. Beete, Hecke) startet genau diese Zone (Loxone select/<Zone>), Tippen auf die laufende stoppt; laufende Zone zusätzlich über currentZone erkannt, Unterzeile zeigt die Dauer.
- **Kamera-Ränder, Listen-Schema, Nebenaktionen als Symbol (0.19.78)** — Kamera „ganzes Bild“: freie Ränder wahlweise in Kartenfarbe oder als verwischtes Kamerabild (Config → Kameras → Bildausschnitt, mit Vorschau und Leistungshinweis). Detailansichten: Einträge wie Bewässerungszonen und Wecker stehen als Listenzeilen – schmal eine Spalte, breit (2 Panels/Tablet) zwei gleich breite Spalten, nie mehr seitlich aus dem Bild. Nebenaktionen (Verlauf, Verknüpft, Erzwingen, Quellen) nur noch als Symbol im Kreis, Beschriftung als Tooltip.
- **Prüfung aller Ansichten (0.19.77)** — 1 Panel, breit, Tablet und Handy geprüft. Korrigiert: Mini-Buttons, Schalter und Kamerawahl haben jetzt eine Tippfläche von mindestens 44 px (Optik unverändert); Zahl in Badges mindestens 11 px; auf dem Handy und im 2×2-Raster stehen Kachelnamen zweizeilig statt nach einer Zeile abgeschnitten.
- **Saubere Anordnung der Pillen (0.19.76)** — Feste Regeln: Fuge 10 px, Gruppe mittig; eine Hauptaktion 61,8 % breit, zwei teilen die Reihe, ab drei Reihen zu max. 3 mit mittiger letzter Reihe. Verlauf, Verknüpft und Quellen sind immer zweitrangig: rechts am Ende, 44 px statt 56 px, nur Umriss; die Hauptaktion behält mindestens die halbe Reihe.
- **Loxone-Symbole statt eigener (0.19.75)** — 36 eingebaute Symbole (Licht, Jalousie, Fenster, Tor, Klima, Kamera, Alarm, Tür, Schloss, Player-Tasten …) kommen jetzt als Loxone-IconsFilled vom eigenen Miniserver – zur Laufzeit geladen, bereinigt, im Browser gespeichert, nicht mitgeliefert. Eigene Symbole bleiben nur, wo Loxone keins hat (Pfeile auf/ab, Plus/Minus, Ein/Aus, Verlauf, Verknüpft, Liste, Ordner) oder der Miniserver fehlt.
- **Farben aus dem Theme (0.19.74)** — Rot, Grün und Gelb, die noch fest im Code standen (Statuspunkte, Löschen-Knöpfe, Fortschritt, Markierungen), kommen jetzt aus den Theme-Farben; Text auf Grün ist weiß.
- **Config-Bausteine vereinheitlicht (0.19.73)** — Popover und Dialoge mit einem Schatten ohne Rahmen, Segmentschalter als Spur mit Pillen, ein Badge-Stil (11 px statt 8 px Versalien), Schalter statt Checkboxen wie im Panel.
- **Einheitliches Design-Raster (0.19.72)** — Rundungen nach goldenem Schnitt und konzentrisch (Karte 36,
  Kachel 22, Innenbox 14, Detail 8), Pillen in drei Höhen (56/44/30) mit halbrunden Enden, Mini-Buttons als
  Kreise, Schrift- und Symbolgrößen auf eine feste Skala ohne Zwischenwerte gebracht – in Panel und Config.
- **Kontraste (0.19.71)** — Icon „an“ (Vorlage bunt), Grün und Hinweis-Gelb der Config erreichen jetzt
  WCAG-Kontrast (3:1 Grafik bzw. 4,5:1 Text). Speichern-Knopf: „Gespeichert“ ohne Haken, schnellere Animation.
- **Alle Loxone-Icons + Miniserver-Härtung (0.19.70)** — Icon-Auswahl „Loxone“ bietet jetzt den
  kompletten Standard-Katalog (550 Icons direkt vom Miniserver, ohne Zusatz-Plugin), lädt beim Scrollen
  nach und findet auch deutsche Begriffe (Licht, Jalousie, Tür …); eigene Icons je Baustein werden mit
  gelistet. Miniserver-Verbindung: Timeout beim Aufbau, lange Pause bei abgelehnter Anmeldung (Schutz
  vor Konto-Sperre), robustes Parsen, Trennungsgrund auf der Startseite. Speichern-Knopf wird grün
  bei Erfolg; Zoom-Effekt auf Tablets korrigiert.
- **Update-Hinweis aktuell (0.19.69)** — Die Config fragt den Update-Stand bei jedem Seitenwechsel neu ab
  (Server puffert 5 min statt 6 h); nach dem Update verschwindet die Pille und die Versionsnummer springt mit.
- **Symbol „Verknüpft“ (0.19.68)** — Neues Symbol (verbundene Punkte), als Linie gezeichnet wie der Verlauf
  statt gefüllt.
- **Tester-Feedback, Tablet-Rundgang, Spenden-Link (0.19.67)** — Sicherungen bleiben bei Plugin-Updates erhalten;
  auf der LoxBerry-Seite herunterladen (⤓) und wieder hochladen. 24 weitere eingebaute Symbole (u. a. Briefkasten,
  Anwesenheit, Haus, Tür, Schloss, Müll, Sonne/Mond). Kamera-Detailseite passt ohne Scrollen; Szenen-/Radiotasten
  füllen die Fläche automatisch (alle sichtbar, min. 64 px). Tablet: Energiefluss passt in die Seite, Status-Wörter
  kleiner als Zahlen, Listen zweispaltig; neues Symbol „Verknüpft“. Config: „Buy me Claude Code Tokens“ unten rechts.
- **Feinschliff Tablet & Knöpfe (0.19.66)** — „Verknüpft“-Pille so klein wie die Verlaufs-Pille. Bedienknöpfe
  (Schalter, Mini-Knöpfe, Regler-Griffe, Player, Zurück, Schließen) wieder rund; Anzeigen bleiben viereckig.
  Breite Detailseiten (Tablet, X2): Lichtszenen im 4er-Raster, 8 Szenen auf einen Blick.
- **Verknüpfte Objekte, eigenes Hintergrundbild, iPad-App-Fix (0.19.65)** — Detailseiten zeigen neben dem
  Verlauf eine kleine Pille „Verknüpft“ (in Loxone Config verlinkte Objekte) → Seite mit den Objekten als Kacheln,
  antippbar auch wenn sie in keinem Tab liegen. Dashboard-Hintergrund wahlweise eigenes Bild (JPG/PNG/WebP,
  Upload in den Dashboard-Einstellungen, leicht abgedunkelt). Home-Bildschirm-App: Ausrichtung frei (Tablets quer),
  Gerätename bleibt erhalten.
- **Tablet: Statusleiste in allen Tabs, harmonische Abstände (0.19.64)** — Auf Tablets/iPad stehen die
  Status-Symbole in jedem Tab unten. Platz verteilt nach festen Regeln: gleiche Ränder oben/unten, Abstände
  zwischen Tab-Leiste, Kacheln und Status-Zeile im goldenen Schnitt (1,618 × Rand), Status-Symbole bündig mit
  der Kachelkante; Dashboard-Leiste und -Raster auf denselben Linien wie in den Tabs.
- **Update-Hinweis, Launcher am Gerät (0.19.63)** — Die Config zeigt unten links eine Pille „Update x.y.z“, sobald
  im Repo eine neuere Version liegt (gleiche release.cfg wie LoxBerrys Auto-Update, 6 h gepuffert); Klick öffnet
  die LoxBerry-Pluginverwaltung. „Launcher einrichten“ (ADB) jetzt direkt in der Steuerung jedes Android-Geräts
  (IP, Name, Ansicht automatisch), statt als Formular unter „Gerät hinzufügen“.
- **Fix Uhrzeit, Tablet-Statussymbole unten (0.19.62)** — Panels zeigten 2 h zu wenig: die Zeitzone „Etc/UTC“
  aus dem Container-Image wird ignoriert, maßgeblich ist der echte UTC-Abstand des LoxBerry. Tablet-Dashboard:
  Leiste mit ✕ bleibt oben, nur die Status-Symbole stehen unten.
- **Tablet: Tab-Namen, Infoleiste unten (0.19.61)** — Auf Tablets/iPad steht unter jedem Tab-Symbol der Name
  (Tab-Leiste 72 px, aktiver Tab als Fläche) und die Statusleiste des Dashboards sitzt unten. Größere Zahlen-Bubble
  in der Statusleiste (82 % des Symbols) auf allen Geräten.
- **Fix Bubble in der Statusleiste (0.19.60)** — Statussymbole nutzen die volle Leistenhöhe; die Zahlen-Bubble
  wird auf dem iPad (größere Symbole) nicht mehr oben abgeschnitten.
- **Geräte umbenennen, größere Tablet-Symbole (0.19.59)** — Gerätename in der Gerätekarte änderbar (Einstellungen
  und Erkennung ziehen mit, verbundenes Gerät übernimmt den Namen sofort). Im Tablet-Zoom Tab-Symbole 36 px,
  Statusleisten-Symbole 29 px.
- **Fix offene Fenster (0.19.58)** — Fensterüberwachung zählt offene/gekippte Fenster aus dem Zustand je Fenster
  (windowStates) statt aus den Zählern numOpen/numTilted, die bei manchen Miniservern auf 0 hängen bleiben.
  Statusleiste und Kachel zeigen wieder „n offen“ mit Bubble.
- **Tablet: Abstand oben, größere Leisten (0.19.57)** — Im Zoom-Modus (iPad/Tablet) rücken Tab- und Statusleiste
  etwas nach unten (Abstand zur iPad-Statuszeile, als Home-Bildschirm-App plus Safe-Area); Leisten 60 px hoch,
  Tab-Symbole 30 px, Statusleisten-Symbole 24 px. Kacheln bleiben quadratisch.
- **Miniserver-Ein-/Ausgänge lesen (0.19.56)** — Neue, rein lesende Admin-Schnittstelle `/api/msio`
  (Zustand eines Ein-/Ausgangs über seinen Namen, Liste der Ein-/Ausgänge) als Grundlage für „Aufwachen bei
  Bewegung“ direkt über Melder-Ausgänge ohne Visualisierungs-Haken.
- **Größere, quadratische Zahlen-Bubbles (0.19.55)** — Bubble 70 % der Symbolhöhe, immer quadratisch (ein- und
  zweistellig gleich groß, zweistellig mit kleinerer Schrift; nur „99+“ etwas breiter); Aussparung im Symbol angepasst.
- **Tablet ohne Balken, inaktive Geräte (0.19.54)** — Gezoomt auf Tablets/iPad füllt die Ebene 0 (Hintergrund,
  Tab-Leiste, Statusleiste) den ganzen Schirm; Kachelfläche, Panes und Dashboard-Raster bleiben quadratisch und
  stehen mittig. Geräte, die sich 30 Tage nicht gemeldet haben, erscheinen blass mit „seit … Tagen nicht gesehen“
  am Ende der Liste.
- **Zahlen-Bubbles „ausgebissen“ (0.19.53)** — Anzahl als viereckige Pille oben rechts am Symbol; das Piktogramm
  darunter bekommt eine Aussparung (Maske), wirkt auf jedem Hintergrund wie ausgebissen. In der Statusleiste und
  auf Kacheln, wo es Sinn ergibt: Fensterüberwachung (offen), Zentral Licht/Audio (aktive Räume), Zentral
  Tore/Fenster (offen). Farben aus dem Design (Glow bzw. Hinweis-Gelb), kurzes Einploppen bei „Animierte Symbole“.
- **Sauberkeit, Geräte löschen, quadratischer Zoom (0.19.52)** — Offene Panels laden nach einem Update selbst neu
  (Code-Kennung), Manifest ungecacht. Kein Zugriffsprotokoll mehr im Log; Backups ohne Fully-APK; Docker-Build-Cache
  wird aufgeräumt; Reste gelöschter Bausteine/Türstationen und lange nicht gesehene Geräte verschwinden automatisch.
  Geräte lassen sich löschen; Kennung aus ?device= wird gemerkt; alte Einträge werden bei Erkennung übernommen.
  Zoom hält Kacheln quadratisch (Rest = Hintergrund). LoxBerry-Seite: Panel-Auswahl für „Web-App öffnen“,
  Updates nur über die LoxBerry-Pluginverwaltung, Umlaute/Schrift korrigiert.
- **Geräte-Erkennung, Serverzeit, LoxBerry-Seite neu (0.19.51)** — Jedes Gerät bekommt eine dauerhafte ID
  (Fully: Geräte-ID, sonst Zufalls-ID in localStorage + Cookie; IP-Wechsel egal) und meldet seinen Steckbrief
  (Bildschirm, Browser, OS, Hardware, bei Fully Modell/MAC). Beim ersten Erkennen legt der Server das Gerät mit
  Namensvorschlag und passendem Gerätetyp an (Shelly, NSPanel, YC-SM41/55, Tablet, iPad, Smartphone, PC);
  Anzeige „Automatisch erkannt“ in der Gerätekarte, neuer Typ „Smartphone“. Panels zeigen die Uhrzeit des
  Servers statt der Geräteuhr. LoxBerry-Seite neu gestaltet (Statuskacheln, Schnellzugriffe, Sicherungen),
  Versionsnummer in der Konfiguration verlinkt GitHub.
- **Kacheln & Pillen, Intercom-Boxen (0.19.50)** — Erkennungszeichen konsequent: alle Kreise (Punkte, Knöpfe,
  Regler, Plaketten, Großsymbol) sind jetzt viereckige Pillen; lange Pillen bleiben. Tab-Einstellungen als
  einklappbare Box wie beim Dashboard. Intercoms je Türstation als eigene Box (Status, Video, Klingelton),
  Klingelton-Bereich aufgeräumt (Status + Knöpfe in einer Zeile, Dateiwahl per Knopf); weitere Kameras darunter.
  Geräte: Fully-Kiosk-Quelle und Hinweise wieder über die volle Breite.
- **Geräte-Optimierung, Standard-Dashboard, aufgeräumte Konfiguration (0.19.49)** — Zoom füllt den ganzen
  Schirm (iPad/Tablet ohne Rand); je Gerätetyp Zoom-Vorgabe und Tipps unter „Einrichtung“ (inkl. Hinweis bei
  falscher Panel-Größe); iPad/Android-Tablet ohne Fully halten den Schirm bis zur Leerlaufzeit wach.
  Dashboard: Vorlagen ersetzt durch „als globale Standardansicht verwenden“ (Vorlage für neue Panels und den
  Assistenten); Einstellungen kompakt in einer Reihe, als Block einklappbar, Statusleisten-Bausteine einklappbar.
  Konfiguration: eine Speicherleiste für alles (Panels, System, Geräte), Karten als Mauerwerk ohne Lücken,
  Kameras/Kalender/„Schrift & Größen“ einklappbar, Miniserver-Felder kompakter.
- **Bausteine ausblenden, Tablet-Zoom, Lichtszenen-Fix (0.19.48)** — Raster-Editor: Seitenleiste in
  einklappbare Bereiche (Größe · Inhalt · Bausteine · Aussehen); bei Raum-, Kategorie- und Zentral-Kacheln
  lassen sich einzelne Bausteine abwählen (in der Web-App ausgeblendet). Zoom je Gerät (Aus/Automatisch/
  Faktor) – 7–8″-Tablets und iPad mini zeigen die 2-Panel-Ansicht formatfüllend; neuer Gerätetyp
  „iPad / iPad mini“. Android-Einrichtung per ADB von der LoxBerry-Seite nach Geräte → Gerät hinzufügen
  verschoben. Lichtsteuerung: Szenenraster passt wieder auf den Schirm. Statusleisten-Plakette mit
  feinem grauem Rand.
- **Handy-Modus, Klingel-Fix (0.19.47)** — Panel-Größe „Handy“ (Profil/Assistent): volle Höhe,
  Tabs unten, Flächen untereinander; Panels passen sich hochkant am Handy automatisch an; als
  Web-App installierbar (Manifest + Symbol). Klingeln: Ende öffnet die Türstation nicht erneut,
  verpasstes Ende (z. B. Laptop im Ruhezustand) wird beim Wiederverbinden aufgeräumt.
  Statusleiste: Anzahl als Plakette am Symbol, Zustände nur über die Symbolfarbe. Raster-Editor:
  Kachel-Einstellungen bleiben rechts. Befehls-Monitoring unter System → Miniserver; Heap-Wert raus.
- **Raster-Editor robust (0.19.46)** — Umbruch nach der tatsächlich verfügbaren Breite (Seitenleiste
  berücksichtigt), bei Größenänderung nur noch Kachelgröße nachziehen statt Neuaufbau; 2 Panels bei
  ~1000 px nicht mehr abgeschnitten; Ziehen flüssiger (Vorschau je Frame/Zellwechsel), sauberer Abbruch
  per Esc/Fensterwechsel, Mitscrollen am Rand; Dashboard-Eigenschaften ragen nicht mehr heraus.
- **Code-Check & Feinschliff (0.19.45)** — Fehler in /api/msstatus behoben (Miniserver-Kennzahlen und
  Live-Zeile der Startseite blieben leer); Helligkeit mit „Automatisch“ (Gerät regelt selbst), Zustand
  wird beim Aufklappen vom Gerät gelesen; Tipp-Töne je Android-Gerät abschaltbar; Befehlsbestätigung
  unter System → Bedienung; Geräte-Aktionen und Fully-Quelle nur, wenn nötig; Bausteinfilter lesbar.
- **Geräte, Statusleiste & Original-Updates (0.19.44)** — Geräte-Seite neu geordnet (Einrichtung →
  Anzeige → Steuerung → Betriebsmodus → Erweitert, nur Benötigtes, mit Symbolen); Fully Kiosk per adb
  installieren (Quelle sichtbar, eigene Adresse oder eigene APK), Display-Helligkeit per adb, Link zum
  Fully Remote Admin; Statusleiste bis 6 Einträge mit eigenen Symbolen (auf 480 px kompakt);
  Widgets in Minimalgröße einfügen; Wetter 3×1 nebeneinander; Bausteinauswahl mit Raum-/Kategorie-
  Filter und Türstationen; Türstation-Widget mit Türöffner/Licht; Versionsstempel (Version · Commit ·
  Installiert) unten in der Konfiguration. Aus LoxPanel 0.7.0: nächtliches Neuladen gegen Einfrieren
  (#82), Detailseiten-Fixes inkl. 0,5er-Schritte (#81), Radiotasten-Ruhetext (#80). Ruhigeres Build-Log.
- **Betrieb & Wartung (0.19.43)** — Container übernimmt die Zeitzone des LoxBerry; Sonnenzeiten für
  Folgetage berechnet (am Miniserver ausgerichtet); Docker-Logs begrenzt (3 × 5 MB); Healthcheck mit
  automatischem Neustart über den 5-Minuten-Cronjob; Build ohne Compiler, wo fertige Pakete
  existieren (x86_64/ARM64), sonst automatisch mit (ARMv7); alte Images werden nach Updates entfernt.
- **Info-Popups einheitlich (0.19.42)** — Status- und Wetter-Popup im gleichen Rahmen (Breite, Kopf,
  ✕ rechts oben) und mit Zoom aus dem angetippten Element; Wetter: Sonnenbogen mit Tageslicht-
  dauer, Einstrahlung je Stunde und aktueller Sonnenposition, Luftdruck-Chip entfernt;
  Dashboard-Symbol mit dünnerem Rahmen.
- **Wetter-Details interaktiv (0.19.41)** — Chips schalten den Graphen um: Temperatur (Start),
  Regen je Stunde, Wind, gefühlte Temperatur, Luftfeuchte, Luftdruck (Stundenwerte des Miniservers);
  Legende und „Einstrahlung max.“ entfernt.
- **Auto-Update aus dem Fork (0.19.40)** — LoxBerry holt neue Versionen selbst aus diesem Repository
  (Plugin-Verwaltung → Update-Modus). Versionen ab jetzt rein numerisch (0.19.40, 0.19.41 …).
- **Wetter-Details im Design (0.19.0-fav39)** — Tagesdetails in den Farben des gewählten Designs,
  Temperaturkurve pastellig nach Temperatur gefärbt (kalt blau, warm apricot/rot); nur Werte des
  Miniservers (zusätzlich Gefühlt, Luftfeuchte Ø, Luftdruck Ø, Einstrahlung max.); Kamera-Umschalter
  transparenter; Dashboard-Symbol größer und feiner.
- **Wetter-Tagesdetails (0.19.0-fav38)** — Wetter-Widget mit optionaler Detailansicht (Haken im
  Widget-Editor): Tipp auf einen Tag öffnet ein Popup mit animierter Temperaturkurve, Regen je Stunde,
  Regenmenge/-risiko, Wind, UV und Sonnenzeiten (Open-Meteo und Loxone-Wetterdienst). Kamera-Umschalter
  als abgerundete Vierecke wie die Minibuttons; Dashboard-Symbol mit dünnerem Rahmen.
- **Dashboard-Symbol mit Panel-Rahmen (0.19.0-fav35, Abstand fav36, größer fav37)** — das Symbol oben links zeigt einen Rahmen im
  Panel-Format (1 Panel quadratisch, 2 Panels 2:1) mit den Kacheln gefüllt darin.
- **Feinschliff (0.19.0-fav34)** — Dashboard-Symbol oben links zeichnet die Kachel-Anordnung des
  eigenen Dashboards nach; Info-Fenster der Statusleiste: Raum fett vorangestellt („**Küche:** Fenster“),
  kein doppeltes „offen“ mehr, nur „gekippt“ als Zusatz.
- **Symbole & Bedienung (0.19.0-fav33)** — eigene Symbole in Pastellgelb (Plugin + Web-App: Kacheln
  mit Favoriten-Stern, Backend: Kacheln mit Reglern) als Favicon und Plugin-Icon; Klick auf „LoxPanel“
  im Backend führt zur Startseite; Player-Tasten und Favoriten lösen erst beim Tippen aus, Wischen
  scrollt (aus LoxPanel #66).
- **Startseite & Geräte (0.19.0-fav32)** — Miniserver-Kachel mit Kennzahlen (CPU, Heap, Tasks,
  Antwortzeit, Firmware); Geräte als Chips wie die Panels, Panels-Kachel mit Anzahl; unter Geräte jede
  Kachel einzeln und einklappbar, neu erkannte Geräte oben und aufgeklappt; Info-Fenster der
  Statusleiste listet Einträge untereinander.
- **Farbverlauf im Dashboard (0.19.0-fav31)** — Hintergrund und/oder Uhrzeit-Schrift wahlweise nach
  Tageslicht (nachts dunkel, Dämmerung warm, mittags hell) oder Außentemperatur (blau → grün → gelb →
  orange/rot); Einstellung je Panel unter Dashboard → Farbverlauf, Standard: feste Design-Farben.
- **Verbindungsüberwachung (0.19.0-fav30)** — Hinweisbalken am Panel, wenn Miniserver oder
  LoxPanel-Server nicht erreichbar sind (Werte werden blass, Bedienung bleibt frei); keepalive alle
  30 s mit Neuaufbau toter Verbindungen; Ping Panel↔Server; Miniserver-Kachel der Startseite mit
  Live-Status; optionale Befehlsbestätigung (System → Miniserver). Verlauf-Diagramme teilen sich
  die Pane-Höhe (aus LoxPanel #60). Einleitungstext der Startseite entfernt.
- **Detailansichten aus einem Guss (0.19.0-fav29)** — kein Scrollen mehr durch das
  Hintergrund-Symbol und keine stehengebliebene Scroll-Anzeige; Kopf ohne doppelten/leeren Raum;
  Energiemanager/-monitor mit Kennzahl-Kacheln, Eigenverbrauch plausibel; klare Texte (Ein/Aus,
  Kein Alarm, Taster „Bereit“, Präsenz auf Deutsch, Wecker-Tage mit Trennzeichen); Zentral-Listen
  aktive zuerst mit weicher Blende; Betriebsart-Pfeil in einer Zeile.
- **Backend aufgeräumt (0.19.0-fav28)** — System mit 7 Reitern (Kategorie-Farben unter
  Darstellung, „Kameras“), Profil neu gegliedert (Allgemein · Bildschirm · Display & Nacht ·
  Alarm), Bedienung in einer Karte, Audio-Einstellungen vor dem Test-Ton; Auswahlfelder nicht
  mehr abgeschnitten, alle Eingabefelder im Design, kompakte Handy-Ansicht; Speicherleiste
  nach „Rückgängig“ korrekt; Statusseite zeigt Meldungen zuerst.
- **Fixes (0.19.0-fav27)** — Szenennamen im Lichtbaustein wieder lesbar (CSS-Kollision),
  ohne %-Anzeige; Bildausschnitt auch für weitere Kameras, Editor nur bei Bedarf (schont
  Browser-Verbindungen) mit Widget-Rahmen; Öffnen-Pfeil direkt an jedem Panel in der Liste.
- **Statusleiste-Feinschliff (0.19.0-fav26)** — Statusleiste per Haken an/aus mit kompakter
  Bausteinauswahl; schematisch im Grid-Editor angedeutet; Einbrennschutz (Drift) gilt jetzt
  auch für die Menüleiste und läuft unabhängig von der Animations-Einstellung.
- **Dashboard mit Statusleiste (0.19.0-fav25)** — Dashboard im Tab-Rahmen mit Menüleiste:
  Statusleiste (bis 4 Bausteine, neutral bis etwas passiert; im Grid-Editor unter
  Dashboard-Eigenschaften, unabhängig vom Ampel-Widget) und ✕; Wetter-Widget passt in
  alle Größen; Fensterliste mit Raum; vom Dashboard geöffnete Bausteine markieren keinen Tab.
- **Animierte Symbole (0.19.0-fav24)** — neuer Haken „Animierte Symbole“ (global, je Panel
  überschreibbar): Klingel/Wecker/Alarm wackeln, Jalousie-Pfeil wippt beim Fahren, Heizung
  pulsiert beim Heizen, Symbol ploppt beim Einschalten, neue Werte ticken ein, Ampel-Wechsel
  wird kurz hervorgehoben.
- **Feinschliff (0.19.0-fav23)** — Alarm-Vollbild neu (ganzer Bildschirm, Detail-Kopf, alle
  Tasten als gleich große Pillen in einer Reihe, leichte Animation); Status-Ampel mit Schrift und
  Form im Kachel-Standard; Fensterdetails zeigen offene Fenster zuerst.
- **Alarm-Ton (0.19.0-fav22)** — optionaler Piepton zum Alarm-Vollbild je Panel; Ton wird beim
  ersten Antippen freigeschaltet und fällt bei Sperre auf eine erzeugte WAV zurück (Tablets,
  NSPanel, Shelly, Fully); gilt auch für Klingel- und Weckton.
- **Alarm-Vollbild & Türstation (0.19.0-fav21)** — Alarmanlage/Rauchmelder lösen ein rotes
  Vollbild mit Stumm/Quittieren/Unscharf aus (je Panel unter Profil wählbar); Türstation mit
  Bildausschnitt (Fokus/Zoom, System → Intercom) und Tasten als Pillen auf dem Livebild;
  Status-Ampel passt sich standardmäßig dem Design an; „Zurück“ führt wieder zum Dashboard.
- **Status-Ampel (0.19.0-fav20)** — neues Widget „Status“: bis zu 4 Bausteine aus Loxone
  (Fenster, Alarm, Rauch, Briefkasten, Statusbausteine) als Ampel mit Chips; Tipp öffnet die
  Status-Seite bzw. den Baustein; Wetter-Widget standardmäßig 3 Tage Vorhersage.
- **Wetter-Fix (0.19.0-fav19)** — Wettervorschau im Widget passt immer in ihre Kachel,
  Schriftgröße der Vorschau auf 8–32 begrenzt; Panel-Assistent mit passenden Vorlagen-Namen
  bei 1 Panel.
- **Assistenten (0.19.0-fav18)** — Panel-Assistent beim Anlegen (Größe, Tabs, Dashboard,
  Design, Name, Gerät) oder leer anlegen; Betriebsmodus-Assistent (aus dem Original
  übernommen); Panel löschen per ✕ in der Liste; Speicherleiste zeigt die einzelnen Änderungen.
- **Schnelle Kameras (0.19.0-fav17)** — Umschalten im Kamera-Widget ohne Wartezeit (bis 3
  Kameras laufen parallel, Server hält Kameras 60 s verbunden); neues Panel startet auf der
  Profilseite mit Standardraster 2×2.
- **System aufgeräumt (0.19.0-fav16)** — Hauptmenü Start · System · Geräte; unter System:
  Sicherheit (Passwortschutz), Darstellung global, Nachtmodus in „Bedienung“, Wetterquelle bei
  „Miniserver“; Datum/Uhr folgen der Sprache der Konfiguration; Vorschau-Tage am Wetter-Widget;
  „Display & Nacht“ klarer gegliedert; Icon-Auswahl im Raster-Editor nicht mehr abgeschnitten.
- **Sicherheit & breite Kamera (0.19.0-fav15)** — Icon-Abruf nur noch für echte Icons,
  Schutz vor Befehlen fremder Webseiten, optionaler Passwortschutz der Konfiguration
  (Startseite → Zugriffsschutz; Zurücksetzen auf der LoxBerry-Plugin-Seite); Kamera-/
  Intercom-Widget bei zwei Panels auch in Tabs über beide Panels (4×2 bzw. 6×3).
- **Schneller & schlanker (0.19.0-fav14)** — Neustart/Update ca. 10 s schneller (Server
  schließt Verbindungen sofort), kleineres Plugin-Paket, schlankeres Docker-Image; Größen im
  Raster-Editor immer wählbar (sucht freien Platz oder sagt, warum nicht); Intercom-Widget
  ebenfalls über beide Panels.
- **Kamera-Auswahl (0.19.0-fav13)** — im Kamera-Widget Kameras per Haken wählen und per
  Ziehen sortieren; im Dashboard mit zwei Panels auch über beide Flächen (bis 6×3);
  Kamera-Zeilen in den Einstellungen schneiden Benutzer/Passwort nicht mehr ab.
- **Kameras (0.19.0-fav12)** — eigene Überwachungskameras neben den Intercoms
  (System → Intercom / Kameras), neues Widget „Kamera“ mit Pillen zum Durchschalten;
  eine Kamera-Verbindung für alle Betrachter mit automatischem Neuaufbau (behebt das
  „hängende“ Kamerabild, wenn ein zweites Gerät zuschaut).
- **Moderne Bedienung (0.19.0-fav11)** — Startseite mit Status und Einrichtungs-Checkliste,
  Suche/Befehlspalette (Strg/⌘+K), Rückgängig statt Rückfragen, Speicherleiste mit
  Änderungszähler und Strg/⌘+S, ?-Hilfe statt langer Texte, schrumpfende Kopfzeile;
  Kachel-Einstellungen im Raster-Editor bleiben rechts und scrollen mit.
- **Upstream-Fixes & responsive (0.19.0-fav10)** — aus Lenardo1/Loxpanel: Energiefluss
  (Speicher-Richtung, Hausverbrauch), alte Raumregelung (IRC v1) mit Kachel/Detailseite,
  Betriebsart-Auswahl, Speichern meldet nicht Übernommenes; Config für alle Fenstergrößen
  (Handy bis 4K), Raster-Editor passt die Kachelgröße an.
- **Editor-Feinschliff (0.19.0-fav9)** — Tab löschen per ✕ am Tab; Kachel-Aussehen auch
  für Raum- und Kategorie-Kacheln der Übersichten; schlankere Seitenleiste im Raster-Editor.
- **Aufgeräumt & fließendes Layout (0.19.0-fav8)** — Config-Inhalt passt sich der
  Fensterbreite an; Dashboard-Widgets über beide Displays (z. B. Uhr mittig); verwendete
  Widgets in der Bibliothek markiert; alter Code und tote Styles entfernt.
- **Dashboard im Tab-Editor (0.19.0-fav7)** — Dashboard und Tabs in einem Bereich mit
  demselben Raster-Editor; Tab-Leiste wie am Panel (Dashboard links, Tab 1 rechts, per Ziehen
  umsortieren); einklappbare Seitenleiste; Meine Geräte: Status, Knöpfe und Einstellungen je
  Gerät in einem Block; Übersicht Räume/Kategorien direkt im Raster ein-/ausblenden.
- **Neuer Raster-Editor & Look (0.19.0-fav6)** — Tab-Raster mit Bibliothek (Suche,
  Bausteine direkt hineinziehen), Live-Vorschau wie am Panel, Tauschen beim Ablegen,
  ✕/Entf, Strg+Z; Config im Look der Web-App mit Theme Bunt/Hell/Dunkel; Gerätetyp je
  Gerät (steuert die Neustart-Knöpfe); Hauptmenü Start · System · Geräte · Darstellung.
- **Aufgeräumt & adb-Neustart (0.19.0-fav5)** — Config aufgeräumt (doppelte Optionen
  entfernt, klarere Namen, Sprache/Test-Ton an sinnvollem Ort); Fully neu starten und
  Gerät neu starten per adb (ohne Fully-PLUS-Lizenz).
- **Mehrfach-Tabs & Designer (0.19.0-fav4)** — Übersicht Räume/Kategorien und Zentral
  mehrfach anlegbar (eigener Name, eigene Auswahl); Standardraster im Profil; Display &
  Nacht und Feinjustierung im Profil; Zusatzfläche je Tab entfällt (Widgets im Raster);
  Kachel-Designer direkt im Raster-/Dashboard-Editor.
- **Übersichten & Menü (0.19.0-fav3)** — Übersichten Räume/Kategorien als Raster-Tabs
  (Auswahl in den Tab-Eigenschaften, Reiter „Räume & Kategorien“ entfällt); Raster-Editor
  wächst nach unten wie am Panel; Hauptmenü nur global (Start · Darstellung · Geräte ·
  System), einzelne Panels über die Seitenleiste.
- **Raster & Profil (0.19.0-fav2)** — Tabs und Dashboard wahlweise im 2×2- oder
  3×3-Raster; Reiter „Profil“ mit Panel-Größe (1 Panel 480×480 / 2 Panels 960×480);
  eigene Symbole je Tab; Tab-Editor mit Tab-Leiste und Seiten nebeneinander;
  „Screensaver“ heißt jetzt „Dashboard“; Detailseiten wieder im 2×2-Raster.
- **Freie Tabs & neue Config (0.19.0-fav1)** — Bis zu 4 Tabs auf dem 3×3-Raster
  wie der Screensaver: Frei, Raum, Kategorie oder Zentral (vorbefüllt aus Loxone,
  per Ziehen & Ablegen anpassbar, neue Bausteine kommen automatisch dazu) sowie
  Übersichten Räume/Kategorien. Kacheln 1×1/2×1/2×2, Widgets, mehrere Seiten.
  Config neu gegliedert (Start · Panels gestalten · Geräte · System), doppelte
  und veraltete Optionen entfernt. Fully Kiosk per Knopf neu starten.
- **Lichtszenen & Kontrast (0.18.0-fav2)** — Option „Lichtfarbe & Helligkeit
  anzeigen (lernend)“: Szenen-Symbol mit Kern in Lichtfarbe und 0–3 Ringen für die
  Helligkeit, lernt jede Szene beim ersten Einschalten. Option „Mehr Kontrast“
  (weicher Schatten an Kacheln/Knöpfen). Grün/Rot-Text auf hellen Designs besser lesbar.
- **Spezialbausteine (0.18.0-fav1)** — Alarmanlage/Rauchmelder mit farbiger
  Zustandsfläche, Türstation mit Livebild über die ganze Karte, Tor wie die
  Beschattung, Wecker mit Bearbeiten-Seite, Audio mit Cover im Hintergrund und
  Lautstärke-Balken, Lüftung, Bewässerung, Energie, Protokoll, Zentral-Seiten;
  PIN-Eingabe im Kartenstil.
- **Detailkopf & Pillen (0.17.0-fav5)** — Raum und Bausteinname oben auf jeder
  Detailseite; reine Anzeigen mit übergroßem, blassem Piktogramm im Hintergrund;
  alle Knöpfe der Aktionsreihe als gleich hohe Pille.
- **Leiste & Verlauf (0.17.0-fav4)** — Animation in drei Stufen (Keine/Mittel/
  Viel, global und je Panel); links Dashboard-Symbol bzw. Zurück-Pfeil; kompakte
  Leiste mit bis zu 3 antippbaren Pfad-Symbolen; Verlauf immer als eigene Seite
  über 📈 in der Aktionsreihe; Anzeigeseiten mit kleinem Piktogramm über dem
  großen Wert.
- **Flüssiger auf dem Shelly (0.17.0-fav3)** — Zoom über eine einzige Fläche
  (nur transform/opacity statt Seitenkopie + clip-path), Kacheln blenden nur
  ein, kein Helligkeitsfilter beim Antippen, Szenen scrollen ohne Ruckeln,
  Bildlaufanzeige und Uhren ohne unnötiges Neuzeichnen.
- **Einheitliche Detailseiten (0.17.0-fav2)** — alle Bausteine nach demselben
  Standard: Zustand groß, Wert+Regler als Fläche, Knöpfe in der Aktionsreihe,
  Verlauf auf eigener Seite (📈). Heizung: Soll als Fläche, Modi Eco/Komfort/
  Auto. Schalter/Taster neu, Auswahlschalter als Kacheln. Pfad-Symbole
  antippbar, Lichtszenen scrollbar ohne Auslösen.
- **Detailseiten & Leiste nach Mockup (0.17.0-fav1)**
  - Leiste: Zurück links im Tab-Look, Tabs rechtsbündig (Tab 1 ganz rechts),
    daneben Pfad-Piktogramme (antippbar, springen auf die Ebene).
  - Lichtszenen als 2×2-Kacheln; Aktionsreihe je nach Baustein (Aus, alle
    Leuchten gemeinsam dunkler/heller in 10-%-Schritten).
  - Klima ohne Ring-Regler: große Ist-Temperatur, Ziel, − / +.
  - Beschattung: hoch · Stellung (Füllstand) · runter; Dimmen: Fläche = Regler.
  - Große Zahlen auf allen Detailseiten (Nachkommastelle kleiner/heller).
  - Sofortige Rückmeldung beim Antippen, Puls bis zur Bestätigung.
- **Shelly-Fixes (0.16.0-fav2)** — helle Designs werden von Androids WebView
  nicht mehr automatisch abgedunkelt (`color-scheme`); Zoom ohne Aufblitzen
  des Rahmens und ohne doppelte Einblendung der Kacheln.
- **Neuer Look nach UI-Mockup (0.16.0-fav1)** — Tab-Leiste oben, darunter eine
  abgerundete Karte je Tab in eigener Farbe mit weißen Kacheln (480×480 und
  960×480). Design-Vorlagen Bunt (Standard) / Dunkel / Hell, jede Farbe per
  Farbwähler änderbar (Aussehen → Design). Zoom-Übergang Kachel ↔ Detailseite.
  Schrift für Zahlen & Titel frei wählbar, Standard Sora (self-hosted, OFL).
- **Screensaver-Widgets aus dem Original 0.6 (0.15.0-fav3)** — Wetter-Details,
  Energiefluss, Verlauf (Baustein + Zeitraum) und Audio (Cover, Steuerung,
  Lautstärke) frei im Screensaver-Raster.
- **Aktiv-Overlay entfernt (0.15.0-fav3)** — den Zustand zeigen Piktogramme,
  Icon-Farben und Mini-Buttons; Alarm/Störung bleiben fest rot bzw. grün.
- **Screensaver-Raster in der Visu-Fläche (0.15.0-fav2)** — das eigene Raster
  liegt wie der klassische Screensaver genau über der Visu statt über dem
  ganzen Browserfenster; die Zellen bleiben dadurch quadratisch.
- **Übernahmen aus dem Original LoxPanel 0.6.0 (0.15.0-fav1)**
  - Miniserver-Anmeldung wird automatisch erneuert (vorher kamen nach 1–2
    Tagen keine Befehle mehr an); gescheiterte Befehle zeigt das Panel an.
  - Bis zu 8 Kalender (iCal-Abos) mit Name und Farbe; mehrtägige Termine an
    allen Tagen; gestrichene, abgesagte und verschobene Serientermine
    korrekt (verschobene zusätzlich im Fork); Google-Serien mit UNTIL gehen
    nicht mehr verloren; weniger Abrufe (iCloud-Sperre, Retry-After).
  - Verlaufs-Diagramme: Detailseite, Split-Hälfte und Mini-Verlauf in der
    Kachel (Config → Kacheln gestalten → Verlauf).
  - Kleinere Fehler: Monatskalender-Wochentage, Energiefluss-Icons in
    WebViews, Kontrast der Raumzeile, leere Port-Variable.
- **Screensaver-Kacheln wie im Raster (0.14.0-fav4)** — mit Raumname und in
  denselben Schrift-/Piktogrammgrößen wie die übrigen Kacheln; lange Namen
  brechen mit Silbentrennung auf zwei Zeilen um.
- **Farbige Lichter gut erkennbar (0.14.0-fav3)** — das Piktogramm einer
  RGB-Lichtsteuerung übernimmt die Live-Farbe mit Mindesthelligkeit: tief
  gedimmte Szenen (z. B. „Nacht“) bleiben dunkler, verschwinden aber nicht mehr.
- **Screensaver-Feinschliff (0.14.0-fav2)** — keine doppelte Uhr mehr in der
  Mitte (Split-Panels), Türstation als ruhiges Livebild ohne Buttons (neu auch
  3×2), größere Vorschau-Kacheln und Piktogramme im Wetter-Widget.
- **Screensaver frei gestalten (0.14.0)** — Config → Panel-Profil →
  „Screensaver“: Uhr & Datum, Wetter, Kalender, Türstation und Loxone-Kacheln
  per Ziehen & Ablegen im Raster anordnen (3×3 je 480er-Display, 6×3 auf
  breiten Displays wie dem Shelly X2i), Größe an der Ecke ändern. Kacheln
  bleiben im Screensaver bedienbar; die Türstation zeigt nur das Livebild
  (wie das „Fenster zur Außenwelt“, auch als 3×2). Schließen per ✕ und/oder Wischen ↑ ↓ ← → (frei kombinierbar). Ohne
  Belegung bleibt der klassische Screensaver.
- **Kamera stabiler (0.14.0)** — Kamerabilder werden bei Rückkehr ans Panel
  neu aufgebaut (friert nach langer Ruhe nicht mehr ein), bei Fehlern nach 8 s
  erneut versucht; optional je Türstation automatischer Neuaufbau alle
  6/12/24 h (Einstellungen → Kamera / Türstation).
- **LoxBerry-Seite:** Panel-Profil als Freitext, darunter die übergebene URL.

- **Android-Panel per Klick einrichten (optional, 0.13.11)** — LoxBerry-Pluginseite →
  „Android-Panel einrichten“: Gerät (Shelly Wall Display / anderes Android-Tablet
  als Testing) und Panel-IP wählen, der Container installiert per ADB den
  App TbViewer (`android/panel-launcher`) und trägt die LoxBerry-Adresse
  ein. Beim Shelly wird er Startbildschirm (Symbole „tilebert“ und „Shelly“),
  auf anderen Tablets erscheint er im App-Menü. Fully Kiosk ist kommerziell und
  wird nicht mitgeliefert – die Einrichtung prüft, ob es installiert ist.
  Voraussetzung: ADB über WLAN am Panel aktiv; beim ersten Mal „USB-Debugging
  zulassen“ am Panel bestätigen.

- **Code-Check & Härtung (0.13.9)** — Miniserver-/Kamera-Passwort wird bei
  geändertem Host/Benutzer bzw. URL nicht mehr weiterverwendet; Cover-Proxy
  liefert nur noch Bilder (max. 5 MB); Agent-Anmeldung prüft IP/Port; Agent
  startet Chromium nie doppelt und kodiert die Profil-ID; eine fehlerhafte
  Kachel reißt nicht mehr die ganze Seite mit; Loxone-`keepalive` auf dem
  Miniserver-WebSocket; Verbindungs-Aufräumen an einer Stelle.

- **Licht per Doppeltipp aus** — Doppeltipp auf eine eingeschaltete
  Lichtsteuerungs-Kachel sendet den Loxone-Aus-Befehl (`changeTo/778`).
  Eigene Tipp-Erkennung (350 ms), funktioniert auf Touch (Shelly Wall Display,
  Tablets) und mit Maus. Abschaltbar unter Einstellungen → Global → Bedienung.

- **Fenster-Piktogramm auch für generische Fensterkontakte** (InfoOnlyDigital
  mit Fenster-Icon) — wie in der Loxone-App am zugewiesenen Icon
  (`window-*.svg`) erkannt. Offen/zu kommt aus den in Loxone Config
  hinterlegten Texten (ganze Wörter, „gekippt" zählt als offen); ist das nicht
  eindeutig, bleibt das normale Icon. Geschlossen mit Sprossen, offen ohne.

- **Rollladen-Piktogramm wie im Loxone-Webinterface** — Geometrie 1:1 aus
  dem Loxone-SVG übernommen (gefüllter Hochformat-Rahmen, Behang als voller
  Block, der je nach Stellung von oben hereinfährt), Farbe aus dem Theme.

- **Fix: Lichtsteuerung zeigte „an", obwohl über eine eigene „Aus"-Szene
  ausgeschaltet.** Ursache: Loxone reserviert intern ID 778 für „aus" — manche
  Anlagen legen aber zusätzlich eine eigene Szene an, die zwar „Aus" heißt,
  aber eine andere ID hat (778 kann parallel existieren, z. B. als
  „Bereich verlassen"). Ein reiner ID-Vergleich erkannte das nicht. Jetzt wird
  zusätzlich der Szenenname „Aus" (Groß-/Kleinschreibung egal) als
  Aus-Kennung erkannt — konsistent auch beim Szenen-Durchschalten (`</>`) und
  beim Einschalten per Kachel-Tap.

- **Neu: `/api/version`** — zeigt den tatsächlich im Container laufenden
  Code-Stand, unabhängig von der Plugin-Version, die LoxBerry anzeigt (die
  kennt nur `plugin.cfg`, nicht den Docker-Build). Auch in der Settings-Seite
  sichtbar (unter dem Verbindungsstatus). Einziger zuverlässiger Weg, ein
  hängendes Docker-Build-Cache-Problem direkt zu erkennen, statt bei jedem
  „das Update wirkt nicht" von vorn zu suchen.

- **Fix: Lichtsteuerung zeigte „an" (gelb), obwohl aus.** Ursache: Loxone
  liefert `activeMoods` manchmal als `[778, 778]` (Aus-Stimmung doppelt) statt
  `[778]` — ein struktureller Listenvergleich wertete das als „an". Jetzt
  inhaltlich geprüft.
- **Fenster bekommen ein eigenes Piktogramm** (Rahmen mit Kreuz, verschwindet
  proportional beim Öffnen) statt des Jalousie-Lamellenstils — gilt für
  Window und WindowMonitor (Sammelmelder, zeigte vorher gar kein
  dynamisches Piktogramm).

- **Tor bekommt ein eigenes Piktogramm** (breiter, auf einer Bodenlinie
  stehend, Segmente statt Lamellen) statt der bisherigen Fenster-Optik.
- **Dimmer**: Lampe wird stufenlos gelb je nach Helligkeit statt Positionsring.
- **Positionsring komplett entfernt** (Client, Server, Config-UI) — Zustand
  zeigt sich jetzt über Piktogramm/Icon-Farbe.

- **Lichtsteuerung: Szenen direkt auf der Kachel durchschalten** — horizontale
  `<` `>`-Mini-Buttons oben rechts (gleiches Design/Farbfeedback wie die
  Jalousie-Tasten), die „Aus"-Stimmung wird dabei übersprungen. Die Glühbirne
  leuchtet gelb, sobald das Licht an ist (egal welche Szene); hat der Baustein
  eine Colorpicker-Subcontrol (RGBW), wird stattdessen deren echte Live-Farbe
  übernommen.
- **Rolladen-Tasten quadratisch** (26×26 px), im Design der Taster-Buttons,
  mit gleichem Farbfeedback (Akzent beim Tippen, 0,8 s grünes Nachleuchten).

- **Fix: Aus-Schalter auf dem Wanddisplay unsichtbar (auf dem Desktop-Browser
  aber sichtbar).** Verdacht: das Muster `rgba(var(--x),alpha)` wird vom
  Kiosk-WebView nicht zuverlässig gerendert (der Ein-Zustand nutzt `var()`
  direkt und war nicht betroffen). Schalter und Taster-Button laufen jetzt
  auf festen Farben statt dieser Kombination — bestätigt nach Cache-Leerung
  weiterhin nötig, kein reines Cache-Problem.
- **Rolladen (Jalousie) bekommen jetzt auch Auf/Ab-Mini-Buttons** oben
  rechts, wie in der Loxone-App — vorher bewusst weggelassen (Touch-Down
  hätte einen Scroll-Wisch kapern können). Jetzt per `click` statt
  `pointerdown` gebunden: löst nur aus, wenn kein Wisch dazwischenkam.
  Während der Fahrt wird die jeweilige Taste automatisch zu „Stop".
- **Taster (Pushbutton):** Kreis größer und kräftiger (Radius, Strichstärke,
  Button selbst), plus 0,8s grünes Nachleuchten nach dem Antippen als
  Bestätigung, dass der Impuls raus ist.

- **Fix: Schnellschalter wieder unzuverlässig (Regression aus 0.12.0).**
  Ursache: eine zu aggressive Absicherung erzwang bei *jeder* Ansicht mit
  Schaltern einen kompletten Neuaufbau, sobald sich irgendein Live-Wert im
  Haus änderte (kommt laufend) — spürbar träge bis hin zu blockierenden
  Ladezeiten. Zurückgebaut auf den effizienten, geprüften Struktur-Abgleich
  (nur neu aufbauen, wenn sich eine Kachel-Struktur tatsächlich ändert).
- **Taster (Pushbutton) bekommen jetzt auch einen Mini-Button.** Bisher hat
  Antippen der ganzen Kachel direkt ausgelöst (keine Detailansicht, kein
  Schnellzugriff wie bei Schaltern). Jetzt wie bei Switch/TimedSwitch: Tap
  auf die Kachel öffnet die Detailansicht mit explizitem „Auslösen"-Button,
  der eigentliche Taster ist ein runder Mini-Button oben rechts — bewusst
  rund statt als Schieber, da ein Taster keinen dauerhaften Ein/Aus-Zustand
  hat.
- **Zurückgenommen:** Bewegungsmelder-Aufwecken (Standby/BWM/Nachlaufzeit)
  und das Pillen-Highlight für den aktiven Tab — beide wieder komplett
  entfernt.

- **Loxone-Touch-Pure-Display-Optik (mit einfachen Mitteln, ohne Komplettumbau):**
  Ring-Regler (Kreisbogen statt Balken, ziehen oder antippen) für die
  Solltemperatur; weichere Kachel-Schatten; Kategoriefarbe jetzt auch im
  Icon-Kreis der Detailansicht (Rand + Icon). Ring-Größe/-Dicke und
  Kachel-Schatten frei im Backend einstellbar (Aussehen, global + pro Panel).
  Neue Standardschrift **Manrope** (Loxones eigene „Objektiv" ist
  kostenpflichtig lizenziert, hätte die Systemoffenheit verletzt) —
  self-hosted im Container, kein CDN/Internet nötig, Docker-Build unverändert
  (kopiert `webfrontend/` ohnehin komplett).
- **Eigene Scroll-Anzeige im Kachel-Raster:** schmaler, dezenter Balken statt
  der von vielen Android-Kiosk-Browsern gar nicht dargestellten
  `::-webkit-scrollbar`. Blendet sich nur ein, wenn tatsächlich mehr Kacheln
  da sind als auf den Screen passen — unabhängig von Geräte-/Layoutgröße.

- **Fix: Intercom-/Kamerabild im Screensaver manchmal nicht angezeigt.**
  Ursache: Viele Türstationen (u. a. DoorBird laut eigener API-Doku) erlauben
  nur wenige gleichzeitige Video-Betrachter. Schließt ein Kiosk-Browser eine
  abgebrochene MJPEG-Verbindung nicht sofort sauber (kommt bei einem
  Dauer-Stream öfter vor als bei einem normalen Bild), blieben serverseitig
  alte Proxy-Verbindungen zur Kamera offen — über mehrere Screensaver-Zyklen
  hinweg konnte sich das ansammeln, bis die Kamera keine neue Verbindung mehr
  annahm. Jetzt: pro Kamera nur noch eine aktive Verbindung gleichzeitig
  (eine neue beendet die alte zuerst), plus Schreib-Timeout, falls der Client
  nicht mehr mitliest.

- **Etwas schnellerer Image-Build:** `--provenance=false --sbom=false` beim
  `docker compose build` spart die standardmäßigen BuildKit-Attestationen
  (Lieferketten-Metadaten) — bei einem rein lokal gebauten und gestarteten
  Image, das nie in eine Registry gepusht wird, ungenutzt, kostete aber
  bislang bei jedem Build 1–2 Sekunden beim Export.

- **Fix: Schnellschalter verschwanden gelegentlich** nach einem Wechsel vom
  Screensaver zur ersten Bedienebene (auf schwächerer Hardware wie dem Shelly
  Wall Display reproduzierbar, auf schnellerem Desktop-Chrome nicht). Ursache:
  `{t:'view'}`-Nachrichten kommen nicht nur bei echter Navigation, sondern
  auch laufend bei jeder Live-Wertänderung im Haus — auf langsamerer Hardware
  können dabei mehrere Nachrichten kurz hintereinander eintreffen, während
  der Screensaver noch überblendet, und die In-Place-Update-Funktion (schnelles
  Patchen ohne Neuaufbau) konnte einen fehlenden Schalter dabei nicht
  nachträglich einfügen. Behoben, indem Ansichten mit Schnellschaltern jetzt
  grundsätzlich immer komplett neu aufgebaut werden statt gepatcht.

- **Screensaver-Vorhersage vergrößerbar:** neues Feld „Screensaver-Vorhersage"
  unter Aussehen (global + pro Panel) — Symbol, Wochentag und Temperatur der
  kleinen Vorhersage-Kacheln skalieren proportional mit. Wirkt jetzt auch bei
  größeren Bildschirmen (ab 640×560px) — dort überschrieb eine zweite, fest
  verdrahtete Regel den eingestellten Wert.
- **Loxone-App-Bedienmuster für Schalter/Zeitschalter:** Tap auf die Kachel
  öffnet jetzt (wie in der offiziellen Loxone-App) die Detailansicht mit
  expliziten Ein-/Ausschalten-Buttons, statt direkt zu schalten. Die
  Schnellschaltung sitzt jetzt oben rechts als echter Schieber (springt
  links/rechts, Farbe zeigt Ein/Aus) statt als Button unten in der Kachel —
  eigene Touch-Zone, löst keine Navigation aus.
- **Screensaver-Antippen löst keine Kachel mehr aus:** zusätzlich zur
  Event-Reihenfolge (click statt pointerdown) jetzt eine 500ms-Sperre nach
  dem Ausblenden für jede Kachel-/Schalter-/Tab-Interaktion — robust
  unabhängig vom genauen Touch-Verhalten des jeweiligen Kiosk-Browsers
  (Event-Reihenfolge allein reichte auf manchen Geräten nicht).
- **Zurück-Pfeil auf jeder Ebene:** erscheint jetzt auch auf der obersten
  Ebene (z. B. Favoriten) und führt von dort zurück zum Screensaver.
- **Favoriten-Kachel** (Config → Panel → Reiter „Favoriten"): frei wählbare
  Bausteine, unabhängig von Raum/Kategorie.
- **Klingelton je Türstation** (Settings → Kamera / Türstation): Panel piept
  mit dem generischen Wecker-Ton, solange der `bell`-Impuls am Miniserver
  ansteht. Default **aus** je Intercom, einzeln aktivierbar.
- **Wecker global abschaltbar** (Config → Global → Darstellung): unterdrückt
  Ton, Aufwecken und automatischen Sprung zur Wecker-Ansicht auf allen
  Panels. Die Wecker-Kacheln selbst bleiben überall normal bedienbar.
- **„Fenster zur Außenwelt"** (Settings → Kalender & Wetter): wird kein iCal
  genutzt, zeigt der Screensaver statt des (leeren) Kalenderbereichs
  wahlweise das Live-Bild einer Türstation/Kamera.
- **Sanfte Animationen** (Settings → Global → Darstellung, an/aus; pro Panel
  unter „Aussehen & Verhalten" überschreibbar — z. B. aus für schwächere
  Panels wie das Shelly Wall Display X1i): Kacheln blenden ein, Screensaver
  faded weich, Zurück-Button poppt sanft ein. Rein GPU-günstige
  Transform/Opacity-Animationen über CSS-Variablen (`--anim-scale` u. a.),
  respektiert zusätzlich `prefers-reduced-motion`.
- **Zurück-Button nur wenn sinnvoll:** erscheint im normalen Tab-Modus nur
  noch, wenn es wirklich ein „Zurück" gibt. Verlässt man den Screensaver zum
  ersten Tab, führt „Zurück" wieder zur Uhr.
- **Eigener Klingelton (MP3-Upload):** je Intercom eine eigene Audiodatei
  (mp3/ogg/wav/m4a/aac, max. 5 MB) hinterlegbar — läuft, solange der
  `bell`-Impuls ansteht. Ohne eigene Datei bleibt es beim generischen
  Wecker-Ton. Läuft über ein **statisches** `<audio>`-Element im Markup (nicht
  dynamisch per JS erzeugt), mit automatischem Fallback auf den Wecker-Ton,
  falls die Wiedergabe blockiert wird — wichtig für Kiosk-Apps wie **Fully
  Kiosk Browser** (z. B. auf einem Shelly Wall Display): deren „Autoplay
  Audio“-Einstellung greift laut eigener Doku nur bei statischen `<audio>`-Tags.
  Diese Einstellung muss dort aktiviert sein, sonst bleibt es stumm.
  „Klingeln testen“-Button je Intercom (Settings → Kamera/Türstation) schickt
  ein echtes Test-Klingel-Event ans gewählte Panel, ohne den Taster zu drücken
  — nutzt jetzt genau den `sound`-Status dieser Intercom (nicht mehr fest
  „an“), meldet also ehrlich, wenn „Ton bei Klingeln“ dort (noch) nicht
  aktiviert/gespeichert ist, statt einen funktionierenden Ton vorzutäuschen.
- **Kachel-Reihenfolge überall frei sortierbar** (Config → Panel): Favoriten,
  Zentral, Räume- und Kategorien-Übersicht nutzen jetzt denselben Mechanismus
  — Ziehgriff, wie App-Icons am Smartphone. Räume/Kategorien zeigen dabei
  gleich Auswahl (welche sichtbar sind) und Reihenfolge in einer Liste, im
  selben Look wie Favoriten (Suche, Icon+Name, Stern/Ziehgriff) — vorher zwei
  unterschiedliche Optiken (Checkbox-Raster vs. Favoriten-Liste) für
  denselben Zweck. **0.10.1:** Bugfix — das Sortieren bei Räumen/Kategorien/
  Zentral hat die neue Reihenfolge bisher nicht gespeichert, sobald die
  interne Ablage dafür noch leer war (u. a. bei jedem allerersten Sortieren).
  Live per Browser-Automatisierung nachgestellt und behoben.

## Aufbau des Repos

| Pfad | Inhalt |
|---|---|
| `plugin.cfg`, `release.cfg`, `*.sh`, `daemon/`, `cron/`, `sudoers/`, `uninstall/` | LoxBerry-Plugin-Rahmen (Installation, Start, Update) |
| `bin/loxpanel-ctl.sh` | Docker-Steuerung (start/stop/check/backup/restore) |
| `webfrontend/htmlauth/index.cgi` | Plugin-Seite in der LoxBerry-Oberfläche |
| `config/docker-compose.yml` | Container-Definition (Host-Port `${LOXPANEL_PORT:-8098}`) |
| `config/app/bin/` | Server (`webvisu.py`) und seine Module – das läuft im Container |
| `config/app/webfrontend/` | Panel, Config-Editor, Settings (HTML/JS) |
| `config/app/android/` | Fertig gebaute App TbViewer (APK), wird per ADB installiert |
| `android/panel-launcher/` | Quellcode + Build-Skript der App TbViewer (nicht im Plugin-ZIP) |
| `config/app/agent/`, `config/app/deploy/` | Panel-Agent und Installer für Linux-Anzeigegeräte |
| `config/app/tools/` | Entwickler-Diagnoseskripte (nicht im Image, nicht im Plugin-ZIP) |
| `icons/` | Plugin-Symbole für LoxBerry (64–512 px) |
| `docs/` | Entwickler-Doku: Architektur, TbView, Loxone-Notizen, Quickcheck (nicht im Plugin-ZIP) |
| `qa/` | Quickcheck-Routine für Releases (`qa/quickcheck/qc.sh`, nicht im Plugin-ZIP) |
| `design-system/` | Design-System: Farben, Schrift, Logo, Komponenten-Vorlagen (nicht im Plugin-ZIP) |

## Was das Plugin macht

- installiert **Docker** (offizielles Docker-Repo) **nur einmalig**, beim
  allererst fehlenden Docker auf dem System — direkt in `preroot.sh`, nicht
  über LoxBerrys eigenen paketbasierten Install-Mechanismus (der würde die
  ~90 MB Docker-Pakete sonst bei *jeder* Installation/jedem Update erneut
  herunterladen und reinstallieren, siehe „Installationsdauer" unten)
- **baut** das Image lokal aus `config/app/` und startet es per `docker compose`
  (Port **8098**, auf der Plugin-Seite änderbar; belegter Port wird erkannt, der Start unterbleibt dann)
- startet das Panel beim **Boot** (`daemon`) und prüft alle **5 Minuten**, ob der
  Container läuft (`cron.05min` → `loxpanel-ctl.sh check`)
- sichert die Nutzerdaten bei Updates (`pre-/postroot.sh`)
- entfernt Container + lokal gebautes Image beim Deinstallieren

## Bedienung

Nach der Installation (der **erste** Start dauert wegen des lokalen
Image-Builds ein paar Minuten, kein Reboot nötig):

- **Konfiguration:** `http://<LoxBerry-IP>:8098/config` (Panels, Räume, Kacheln,
  Reiter **„Favoriten"**)
- **Einstellungen:** `http://<LoxBerry-IP>:8098/settings` (Miniserver-Zugang, Intercom, Displays)
- Anderer Port: Plugin-Seite → „Container“ → „Port“. Danach brauchen Panels und Geräte die neue Adresse.
- Das LoxBerry-Plugin-Widget leitet direkt auf `/config` weiter.

Der Miniserver-Zugang wird **nicht** im Plugin gesetzt, sondern über die
Einstellungen-Seite und in `data/plugins/loxpanelfav/config/loxpanel.cfg`
(Docker-Volume) gespeichert.

## Installationsdauer

- **Erstinstallation** (Docker fehlt noch): am längsten, weil Docker selbst
  installiert werden muss (~90 MB, einmalig) und das Image ohne Layer-Cache
  komplett neu gebaut wird (Python-Basis + Build-Tools für `cryptography`/`cffi`
  + pip-Abhängigkeiten) — mehrere Minuten sind normal.
- **Updates** (Docker bereits vorhanden, nur Code geändert): deutlich
  schneller, meist unter zwei Minuten — Docker wird **nicht** erneut angefasst,
  und der Image-Build nutzt den Layer-Cache (nur die geänderten Quell-Layer
  werden neu kopiert, die pip-Installation bleibt gecacht).
- Kein Reboot in keinem der beiden Fälle nötig.

## Voraussetzungen

- LoxBerry **3.0+** (Debian Bullseye oder neuer)
- Genug freier Speicher/RAM für einen lokalen Docker-Image-Build (Python-Base-Image
  + pip-Abhängigkeiten); auf einem Raspberry Pi dauert der erste Build ca. 2–5 Minuten.

## Sicherheit: Android-Panels (ADB über WLAN)

Einrichtung, Updates und Geräte-Log der Android-Panels laufen über ADB im WLAN
(Port 5555). Das Shelly Wall Display verlangt dafür **keine Anmeldung**, hat die
Entwickleroptionen an und SELinux nur *permissive*: jeder Rechner im selben Netz
bekommt eine Shell auf dem Gerät. Daher Panels in ein **eigenes Netz/VLAN** legen
(Port 5555 nur vom LoxBerry erreichbar) und Port 5555 **nie ins Internet**
freigeben. Auf Tablets ADB nach der Einrichtung wieder ausschalten, wenn es nicht
gebraucht wird. Details: `docs/TBVIEW.md`, Abschnitt „Sicherheit“.

## Steuerung von Hand (SSH auf dem LoxBerry)

```bash
BIN=/opt/loxberry/bin/plugins/loxpanelfav
$BIN/loxpanel-ctl.sh start      # bauen (falls nötig) + starten
$BIN/loxpanel-ctl.sh stop       # stoppen (bleibt gestoppt)
$BIN/loxpanel-ctl.sh restart    # neu bauen + neu starten
$BIN/loxpanel-ctl.sh check      # starten, falls nicht läuft (Cron/Boot)
```

## Update

Auto-Update ist **aktiv** (`AUTOMATIC_UPDATES=true` in `plugin.cfg`) und zeigt
auf das eigene Fork-Repository (`actionhero-zz/tilebert`, Branch `main`):
LoxBerry liest `release.cfg` (`RELEASECFG`), vergleicht dessen `VERSION` mit der
installierten und lädt bei neuerer Version das Archiv von `ARCHIVEURL`. Ob
LoxBerry nur meldet oder selbst installiert, stellt man in LoxBerry unter
**Plugin-Verwaltung** ein. Von Hand geht ein Update jederzeit über die
Plugin-Installation mit dem ZIP aus den GitHub-Releases; `loxpanel-ctl.sh restart`
baut nur das Image aus dem installierten Code neu.

**Release und Prerelease:** `release.cfg` (`RELEASECFG`) ist der stabile Kanal,
`prerelease.cfg` (`PRERELEASECFG`) der Kanal für Vorabversionen zum Testen. Beide zeigen
mit `ARCHIVEURL` auf das ZIP des jeweiligen GitHub-Releases. Welchen Kanal LoxBerry nutzt
(Release oder Prerelease), stellt man unter **Plugin-Verwaltung** ein; die Versionen werden
numerisch (SemVer) verglichen. Die Update-Anzeige in der Config bezieht sich auf den stabilen Kanal.
