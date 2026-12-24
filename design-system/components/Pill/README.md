# Pill

Pillen sind die Tippflächen mit Text: Aktionen, Einstellwerte, Auswahl und Verweise – in genau drei Größen.

## Größen
| Größe | Höhe | Text | Einsatz |
|---|---|---|---|
| **L** | `pill-l` 56 px | 15 px/600 | Hauptaktion der Detailansicht (An/Aus, Modus, Auf/Ab), Alarmanlage, PIN-Tasten |
| **M** | `pill-m` 44 px | 15 px/600 | Einstellen: Wecker/Timer ±, Wochentage, Lautstärke, Intercom-Tasten |
| **S** | `pill-s` 30 px | 13 px/600 | Auswählen und Verweisen: Zeitraum-Chips, Kamerawahl, Verlinkung, Hinweise |

- Radius immer `r-pill` (= halbe Höhe). Keine 10-px-Ecken mehr.
- Nur Symbol: quadratisch-rund mit `min-width` = Höhe (wird damit zum Kreis – passt zur Regel „Bedienelemente sind Kreise“).
- Innerhalb einer Zeile nur eine Größe.

## Zustände
- **normal**: Fläche `tile`, Text `ink`.
- **aktiv** (aktueller Zustand, gewählter Tag/Kamera): Fläche `ink`, Text `tile`.
- **Chip** (Auswahl aus mehreren, z. B. Zeitraum): Rahmen 1 px `ink-2`, gewählt wie aktiv.
- **Alarm**: Fläche `crit`, weiße Schrift – nur mit Wort.
- **gesperrt**: 40 % Deckkraft.
- Tippen: Deckkraft 85 %, in Stufe Viel dazu `scale(.97)`.

## Anordnung
- Fuge zwischen Pillen immer `space-gap` (10 px), waagrecht wie senkrecht; die Gruppe steht mittig.
- Hauptaktionen (L): eine = 61,8 % der Reihe (goldener Schnitt), zwei teilen die Reihe, ab drei Reihen zu höchstens drei, letzte Reihe mittig. Vier Worttasten nebeneinander, am Handy hochkant 2 × 2. Der Text hat links und rechts mindestens 6 px Rand.
- Übereinander gestapelte Mini-Buttons (± / ‹ ›) stehen rechtsbündig in der Kachel, Kreise mit 30 px; die Tippfläche ist unsichtbar auf 44 px erweitert.
- **Nebenaktionen** (Verlauf, Verknüpft, Quellen) sind keine Pillen, sondern Kreise 44 px rechts oben im Kartenkopf: Fläche `tile` 55 % ohne Umriss, Symbol 22 px, Beschriftung als Tooltip/Screenreader-Text. Siehe „Nebenaktionen“.
