# 1°C Eisvogel

Stickkonzept und Zonierungsbegründung für das Aare-Winterabzeichen **1°C Eisvogel** (Temperaturstufe 1°C).

## Dateien in diesem Verzeichnis

| Datei | Zweck |
| :--- | :--- |
| `original.png` | KI-generiertes Originalbild als visuelle Vorlage (1024 × 1024 px, 2-Farben-Raute) |
| `zonierung.svg` | Aus der Vorlage abgeleitete Zonierungsgrafik mit Stichzonen, Winkeln und Legende |
| `abzeichen.svg` | Effektive Ink/Stitch-Datei (`inkstitch_svg_version = 4`, Layer 01–06) für Rendering & `.dst`-Export |
| `README.md` | Diese Dokumentation: Begründung, warum jede Zone genau so gestickt wird |

## Eckdaten & Farben

- **Format:** 50.0 × 50.0 mm Raute (Diagonale 68.6 mm, Eckenradius 2.5 mm)
- **Stabilisierung:** 2× Cut-Away 80 g/m² gekreuzt
- **Farbwechsel:** exakt **1** pro Patch (Basis → Motiv & Kettelrand)
- **Basisgarn (Farbe 1):** Orange (`#ED560E`)
- **Motiv- & Randgarn (Farbe 2):** Goldgelb (`#F0BF2C`)
- **Temperatur-Position:** `1°C` — rechte Rautenspitze (einzige Ausnahme in der Serie)
- **Stichlängen-Grenzen:** min. 0.40 mm (Mikrostich-Filter), max. 4.50 mm

## Warum jede Zone genau so gestickt wird

### Motiv-spezifisches Konzept
Der Eisvogel trägt zwei Sonderregeln: Er ist das **einzige Abzeichen**, bei dem die Temperaturangabe `1°C` in der **rechten Rautenspitze** steht, und die Kombination Goldgelb auf intensivem Orange verlangt maximale Deckkraft. Deshalb wird das Tatami-Underlay enger (0,65 mm) und die Deckdichte höher (0,21 mm) gesetzt. Ein 20°-Winkelwechsel trennt den angelegten Flügel (-65°) plastisch von der gewölbten Brust (-45°), und der dolchartige Schnabel wird als gerade Satinsäule mit Center-Run ausgeführt.

### Begründung je Nähschritt & Zone

| Schritt | Garnfarbe | Zone / Element | Fläche / Linie | Stichart & Parameter | Warum genau so? |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **01** | Orange (`#ED560E`) | Vlies-Fixierstich | Geschlossene Innenkante | Geradstich 2,5 mm | Verhindert Verrutschen der feinen, langen Schnabelspitze |
| **02** | Orange (`#ED560E`) | Hintergrund-Raute | 25 cm² Raute | Underlay -45° (0,80 mm); Tatami +45° (0,25 mm) | Intensive orange Hintergrundfläche für 1°C-Stufe |
| **03** | Goldgelb (`#F0BF2C`) | Motiv-Unterlage Eisvogel | Körper, Flügel, Kopf | Edge-Run + dichtes Tatami-Underlay +45° (0,65 mm) | Engeres Underlay (0,65 mm) zwingend für volle Gelb-Deckung auf Orange |
| **04a** | Goldgelb (`#F0BF2C`) | Gewölbte Brust & Kopf | Vorderkörper | Tatami -45° (Deckdichte 0,21 mm) | Verhindert Durchschimmern von Orange |
| **04b** | Goldgelb (`#F0BF2C`) | Angelegter Flügel | Fläche + orange Konturlinie | Tatami -65° (Deckdichte 0,21 mm) | 20°-Winkelwechsel trennt Flügel plastisch von Brust |
| **04c** | Goldgelb (`#F0BF2C`) | Dolchartiger Schnabel | Konische Linie/Säule | Reine Satinsäule (1,3 → 0,4 mm Spitze) + Center-Run | Messerscharfe Geradlinigkeit |
| **04d** | Goldgelb (`#F0BF2C`) | Füsse/Krallen & Schwanzfedern | Feine Linien + schmale Säulen | Krallen: 3-fach Bean-Stitch (1,2 mm); Schwanz: Satinsäulen | Saubere Ausführung ohne Mikrostich-Knäuel |
| **05** | Goldgelb (`#F0BF2C`) | Temperatur «1°C» & Wintermütze | Rechte Rautenspitze!; Mütze auf Scheitel | Satinsäulen (Dichte 0,36 mm, Double-Run-Underlay) | Einziges Patch mit Text rechts; doppelte Unterlage für Gelb-Leuchtkraft |
| **06** | Goldgelb (`#F0BF2C`) | Kettelrand | Umlaufende Rand-Säule (2,5 mm Radius) | Contour- & Zigzag-Underlay; 2-Rail-Satin 2,3 mm (0,38 mm, Pull +0,30 mm) | Goldgelber Abschluss mit erhöhter Randdichte (0,38 mm) |

## Hinweise zur Umsetzung in `abzeichen.svg`

- **Layer-Reihenfolge = Nähreihenfolge:** `layer_01_vlies_fixierstich` → `layer_02_hintergrund_raute` → *(einziger Farbwechsel)* → `layer_04_motiv_flaeche` → `layer_05_temperatur` → `layer_06_kettelrand`.
- **90°-Winkelkontrast:** Die Hintergrund-Raute läuft auf **+45°** (Underlay -45°), das Hauptmotiv nutzt **-45°** (Underlay 45°). So liegt das Motiv stabil auf der Basis, ohne einzusinken.
- **Scharfe Temperaturziffern (`1°C`):** In `abzeichen.svg` wird jedes Zeichen (Ziffer, `°`, `C`) als eigener `<path>` ohne Unterlage und ohne Pull-Aufdickung angelegt. Dadurch entstehen in Ink/Stitch keine Verbindungsstege und die kleinen Binnenräume bleiben offen.
- **Sauberer Kettelrand:** Der umlaufende Rand (`stroke-width: 2.3`, `stroke_method="zigzag"`, `zigzag_spacing_mm="0.38"`) fasst das Abzeichen stabil ein und verdeckt die Schnittkante.
- **Maschinenkompatibilität:** Durch `<inkstitch:inkstitch_svg_version>4</inkstitch:inkstitch_svg_version>` lässt sich `abzeichen.svg` direkt und ohne Rückfrage-Dialog in Ink/Stitch `v3.3.0` rendern und als `.dst` exportieren.

> Weitere Details und der Gesamtvergleich aller 8 Abzeichen finden sich in [../../Abzeichen.md](../../Abzeichen.md).
