# 5°C Eisbär

Stickkonzept und Zonierungsbegründung für das Aare-Winterabzeichen **5°C Eisbär** (Temperaturstufe 5°C).

## Dateien in diesem Verzeichnis

| Datei | Zweck |
| :--- | :--- |
| `original.png` | KI-generiertes Originalbild als visuelle Vorlage (1024 × 1024 px, 2-Farben-Raute) |
| `zonierung.svg` | Aus der Vorlage abgeleitete Zonierungsgrafik mit Stichzonen, Winkeln und Legende |
| `abzeichen.svg` | Effektive Ink/Stitch-Datei (`inkstitch_svg_version = 4`, Layer 01–06) für Rendering & `.dst`-Export |
| `README.md` | Diese Dokumentation: Begründung, warum jede Zone genau so gestickt wird |

## Eckdaten & Farben

- **Format:** 40.0 × 40.0 mm Raute (Diagonale 54.4 mm, Eckenradius 2.5 mm)
- **Stabilisierung:** 2× Cut-Away 80 g/m² gekreuzt
- **Farbwechsel:** exakt **1** pro Patch (Basis → Motiv & Kettelrand)
- **Basisgarn (Farbe 1):** Gelb (`#F5B417`)
- **Motiv- & Randgarn (Farbe 2):** Orange (`#DD6311`)
- **Temperatur-Position:** `5°C` — obere Rautenspitze
- **Stichlängen-Grenzen:** min. 0.40 mm (Mikrostich-Filter), max. 4.50 mm

## Warum jede Zone genau so gestickt wird

### Motiv-spezifisches Konzept
Beim Eisbären muss eine grosse orange Motivfläche auf hellem Gelb gleichmässig tragen, ohne dass das Gewebe verzieht oder die Beine ineinanderlaufen. Der steile Tatami-Winkel (-75°) imitiert die Wuchsrichtung des Winterfells, während eine schmale gelbe Schattenfuge (0,6 mm) zwischen vorderen und hinteren Beinen die Schrittbewegung klar gliedert. Ein Kreuz-Tatami-Underlay (+15°) stabilisiert die grosse Fläche gegen Zug.

### Begründung je Nähschritt & Zone

| Schritt | Garnfarbe | Zone / Element | Fläche / Linie | Stichart & Parameter | Warum genau so? |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **01** | Gelb (`#F5B417`) | Vlies-Fixierstich | Geschlossene Innenkante | Geradstich 2,5 mm | Stabilisiert gegen Zug der grossen Bären-Füllfläche |
| **02** | Gelb (`#F5B417`) | Hintergrund-Raute | 16 cm² Raute | Underlay -45° (0,80 mm); Tatami +45° (0,25 mm) | Hohe Gelb-Deckkraft ohne graues Durchschimmern (weisser Unterfaden) |
| **03** | Orange (`#DD6311`) | Motiv-Unterlage Eisbär | Körper, Beine | Edge-Run + Kreuz-Tatami-Underlay (+15°, 0,75 mm) | Trägt grosse Fellfläche gleichmässig ohne Einsinken an Beinansätzen |
| **04a** | Orange (`#DD6311`) | Körper, Schulterbuckel & Beine | Fläche + 0,6 mm Schattenfuge | Tatami -75° (0,22 mm, Pull +0,20 mm) + Kontur | Steiler Winkel imitiert Winterfell; Schattenfuge zeigt Schrittbewegung |
| **04b** | Orange (`#DD6311`) | Kopf, Schnauze & Ohr | Seitenprofil nach links | Tatami + kleines rundes Satin-Ohr | Klare Gesichtszeichnung im Seitenprofil nach links |
| **05** | Orange (`#DD6311`) | Temperatur «5°C» & Wintermütze | Über Rücken; Mütze schräg | Satinsäulen (Dichte 0,38 mm, Center-Run) | Maximaler Satinglanz für Lesbarkeit bei Gelb-Orange-Kontrast |
| **06** | Orange (`#DD6311`) | Kettelrand | Umlaufende Rand-Säule (2,5 mm Radius) | Contour- & Zigzag-Underlay; 2-Rail-Satin 2,3 mm (0,40 mm, Pull +0,30 mm) | Leuchtende Aussenkontur für die helle gelbe Raute |

## Hinweise zur Umsetzung in `abzeichen.svg`

- **Layer-Reihenfolge = Nähreihenfolge:** `layer_01_vlies_fixierstich` → `layer_02_hintergrund_raute` → *(einziger Farbwechsel)* → `layer_04_motiv_flaeche` → `layer_05_temperatur` → `layer_06_kettelrand`.
- **90°-Winkelkontrast:** Die Hintergrund-Raute läuft auf **+45°** (Underlay -45°), das Hauptmotiv nutzt **-75°** (Underlay 15°). So liegt das Motiv stabil auf der Basis, ohne einzusinken.
- **Scharfe Temperaturziffern (`5°C`):** In `abzeichen.svg` wird jedes Zeichen (Ziffer, `°`, `C`) als eigener `<path>` ohne Unterlage und ohne Pull-Aufdickung angelegt. Dadurch entstehen in Ink/Stitch keine Verbindungsstege und die kleinen Binnenräume bleiben offen.
- **Sauberer Kettelrand:** Der umlaufende Rand (`stroke-width: 2.3`, `stroke_method="zigzag"`, `zigzag_spacing_mm="0.40"`) fasst das Abzeichen stabil ein und verdeckt die Schnittkante.
- **Maschinenkompatibilität:** Durch `<inkstitch:inkstitch_svg_version>4</inkstitch:inkstitch_svg_version>` lässt sich `abzeichen.svg` direkt und ohne Rückfrage-Dialog in Ink/Stitch `v3.3.0` rendern und als `.dst` exportieren.

> Weitere Details und der Gesamtvergleich aller 8 Abzeichen finden sich in [../../Abzeichen.md](../../Abzeichen.md).
