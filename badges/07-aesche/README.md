# 7°C Äsche

Stickkonzept und Zonierungsbegründung für das Aare-Winterabzeichen **7°C Äsche** (Temperaturstufe 7°C).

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
- **Basisgarn (Farbe 1):** Hellgrün (`#82B45A`)
- **Motiv- & Randgarn (Farbe 2):** Dunkelgrün (`#16643B`)
- **Temperatur-Position:** `7°C` — obere Rautenspitze
- **Stichlängen-Grenzen:** min. 0.40 mm (Mikrostich-Filter), max. 4.50 mm

## Warum jede Zone genau so gestickt wird

### Motiv-spezifisches Konzept
Das Erkennungsmerkmal der Äsche ist ihre hohe, gestreifte Rückenflosse (Äschenfahne). Während der Fischkörper mit mattem Tatami (-45°) ruhig wirkt, wird die Äschenfahne in schmalen Satinsäulen (0,8–1,1 mm) angelegt, damit der Satinglanz das Licht bricht und die Flosse lebendig hervortritt. Die schmalen Brust-, Bauch- und Schwanzflossen nutzen einen leichten Zugausgleich (+0,15 mm), damit spitze Enden sauber auslaufen, und der Kiemendeckel bleibt als 0,5 mm negative Aussparung in Hellgrün stehen.

### Begründung je Nähschritt & Zone

| Schritt | Garnfarbe | Zone / Element | Fläche / Linie | Stichart & Parameter | Warum genau so? |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **01** | Hellgrün (`#82B45A`) | Vlies-Fixierstich | Geschlossene Innenkante | Geradstich 2,5 mm | Fixiert Gewebe gegen diagonalen Verzug entlang horizontaler Fischachse |
| **02** | Hellgrün (`#82B45A`) | Hintergrund-Raute | 16 cm² Raute | Underlay -45° (0,80 mm); Tatami +45° (0,25 mm) | Helle Kontrastfläche für dunklen Fisch und feine Flossen-Fugen |
| **03** | Dunkelgrün (`#16643B`) | Unterlagen Fischkörper | Fläche & Randlinie (0,3 mm Rückzug) | Edge-Run + Tatami-Underlay +45° (0,80 mm) | Verhindert seitliches Hervorblitzen an schmalen Flossenübergängen |
| **04a** | Dunkelgrün (`#16643B`) | Fischkörper & Kiemendeckel | Fläche + negative Void-Linie (0,5 mm) | Tatami -45° (0,22 mm) | Matte Körpersilhouette mit scharf ausgesparter Kiemenlinie |
| **04b** | Dunkelgrün (`#16643B`) | Rückenflosse (Äschenfahne) | Parallele Säulen + Hellgrün-Fugen | Satinsäulen (0,8–1,1 mm, Dichte 0,38 mm) | Glänzender Satin kontrastiert zum matten Tatami-Körper |
| **04c** | Dunkelgrün (`#16643B`) | Brust-, Bauch- & Schwanzflosse | Schmale Flächen/Spitzen | Satinstiche (Dichte 0,38 mm, Pull +0,15 mm) | Leichter Zugausgleich hält spitze Flossenenden scharf |
| **05** | Dunkelgrün (`#16643B`) | Temperatur «7°C» & Wintermütze | Obere Spitze; Mütze vor Fahne | Satinsäulen mit Center-Run; Mützenrippen 3-fach Geradstich | Hohe Kantenschärfe der «7»; überdeckt keine Flossenstrahlen |
| **06** | Dunkelgrün (`#16643B`) | Kettelrand | Umlaufende Rand-Säule (2,5 mm Radius) | Contour- & Zigzag-Underlay; 2-Rail-Satin 2,3 mm (0,40 mm, Pull +0,30 mm) | Dunkler Rahmen stabilisiert das helle Motiv optisch |

## Hinweise zur Umsetzung in `abzeichen.svg`

- **Layer-Reihenfolge = Nähreihenfolge:** `layer_01_vlies_fixierstich` → `layer_02_hintergrund_raute` → *(einziger Farbwechsel)* → `layer_04_motiv_flaeche` → `layer_05_temperatur` → `layer_06_kettelrand`.
- **90°-Winkelkontrast:** Die Hintergrund-Raute läuft auf **+45°** (Underlay -45°), das Hauptmotiv nutzt **-45°** (Underlay 45°). So liegt das Motiv stabil auf der Basis, ohne einzusinken.
- **Scharfe Temperaturziffern (`7°C`):** In `abzeichen.svg` wird jedes Zeichen (Ziffer, `°`, `C`) als eigener `<path>` ohne Unterlage und ohne Pull-Aufdickung angelegt. Dadurch entstehen in Ink/Stitch keine Verbindungsstege und die kleinen Binnenräume bleiben offen.
- **Sauberer Kettelrand:** Der umlaufende Rand (`stroke-width: 2.3`, `stroke_method="zigzag"`, `zigzag_spacing_mm="0.40"`) fasst das Abzeichen stabil ein und verdeckt die Schnittkante.
- **Maschinenkompatibilität:** Durch `<inkstitch:inkstitch_svg_version>4</inkstitch:inkstitch_svg_version>` lässt sich `abzeichen.svg` direkt und ohne Rückfrage-Dialog in Ink/Stitch `v3.3.0` rendern und als `.dst` exportieren.

> Weitere Details und der Gesamtvergleich aller 8 Abzeichen finden sich in [../../Abzeichen.md](../../Abzeichen.md).
