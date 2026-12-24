# Tile

Die Kachel ist das Grundelement: ein Baustein (Licht, Fenster, Wert) auf einer Tab-Karte.

## Aufbau
- Fläche `tile`, Radius `r-l`, Innenabstand `space-tile`; liegt immer auf einer `face-*`-Karte.
- Oben links das Symbol (`ink-2`, eingeschaltet `on`); oben rechts nur die Schnellbedienung (Schalter, ‹ ›, ˄ ˅) oder der Pfeil › – keine Zustandsangaben.
- Unten Raum (`room-label`), Name (`tile-name`, max. 2 Zeilen), optional Zweitzeile (`sub`).

## Zustände
- **aus**: Symbol `ink-2`. **an**: Symbol `on`, Zweitzeile nennt den Zustand („an · 80 %“).
- **Störung**: Kachel kippt in die gefüllte Form `crit` mit weißer Schrift – nie nur Farbe am Symbol.
- Tippen öffnet die Detailansicht (Stufe Viel: Zoom `anim-zoom`), Druck-Feedback Deckkraft 85 %, in Stufe Viel dazu `scale(.97)`. Bausteine ohne Detailansicht lösen beim Tippen ihren Befehl aus.

## Größen
1×1, 2×1, 2×2 Zellen. Im 3×3-Raster (Zelle am 480er-Panel 136 × 117 px) werden 1×1 und 2×1 kompakt: Symbol 28 px, Name × 0,8 (≈ 14 px), Raum × 0,85 (mind. 11 px), Zweitzeile × 0,82. Die Vorschau zeigt diese Größe.
