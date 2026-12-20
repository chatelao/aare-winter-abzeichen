# 4°C Fischotter

Stickkonzept und Zonierungsbegründung für das Aare-Winterabzeichen **4°C Fischotter** (Temperaturstufe 4°C).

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
- **Basisgarn (Farbe 1):** Hellblau (`#1A9ACF`)
- **Motiv- & Randgarn (Farbe 2):** Dunkelblau (`#0B3381`)
- **Temperatur-Position:** `4°C` — obere Rautenspitze
- **Stichlängen-Grenzen:** min. 0.40 mm (Mikrostich-Filter), max. 4.50 mm

## Warum jede Zone genau so gestickt wird

### Motiv-spezifisches Konzept
Der Fischotter bildet das invertierte Farbpaar zum 8°C-Biber (Hellblau als Basis, Dunkelblau als Motiv). Sein langer, geschwungener Schwanz verjüngt sich stark entlang des unteren Rautenrands: Eine reine Tatami-Füllung würde hier stufige Kanten erzeugen. Deshalb geht die Schwanzbasis fliessend von Tatami (2,5 mm) in eine Satinsäule (1,2 → 0,7 mm) über, gehalten von einem Center-Run-Underlay gegen Ausfransen.

### Begründung je Nähschritt & Zone

| Schritt | Garnfarbe | Zone / Element | Fläche / Linie | Stichart & Parameter | Warum genau so? |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **01** | Hellblau (`#1A9ACF`) | Vlies-Fixierstich | Geschlossene Innenkante | Geradstich 2,5 mm | Verhindert Verschieben bei dichter dunkelblauer Füllung |
| **02** | Hellblau (`#1A9ACF`) | Hintergrund-Raute | 25 cm² Raute | Underlay -45° (0,80 mm); Tatami +45° (0,25 mm) | Invertiertes Farbpaar zu 8°C als glatte Wasserfläche |
| **03** | Dunkelblau (`#0B3381`) | Motiv-Unterlage Otter | Rumpf + Schwanz-Mittellinie | Edge-Run + Tatami +45° (0,80 mm); Center-Run im Schwanz | Stabilisiert die schmale Schwanzspitze gegen Ausfransen |
| **04a** | Dunkelblau (`#0B3381`) | Rumpf, Beine & Kopf | Fläche + negative Hellblau-Voids | Tatami -45° (0,22 mm) | Folgt gekrümmtem Rücken; hohe Konturschärfe für Otter-Ausdruck |
| **04b** | Dunkelblau (`#0B3381`) | Langer geschwungener Schwanz | Verjüngende Fläche → Säule | Tatami-Basis (2,5 mm) → Satinsäule (1,2 → 0,7 mm, 0,38 mm) | Verhindert stufige Kanten entlang der Rundung |
| **05** | Dunkelblau (`#0B3381`) | Temperatur «4°C» & Wintermütze | Obere Spitze; Mütze leicht geneigt | Satinsäulen (Dichte 0,38 mm, Pull +0,15 mm) | Hoher Dunkelblau-auf-Hellblau-Kontrast |
| **06** | Dunkelblau (`#0B3381`) | Kettelrand | Umlaufende Rand-Säule (2,5 mm Radius) | Contour- & Zigzag-Underlay; 2-Rail-Satin 2,3 mm (0,40 mm, Pull +0,30 mm) | Sauberer, schmutzunempfindlicher Randabschluss |

## Hinweise zur Umsetzung in `abzeichen.svg`

- **Layer-Reihenfolge = Nähreihenfolge:** `layer_01_vlies_fixierstich` → `layer_02_hintergrund_raute` → *(einziger Farbwechsel)* → `layer_04_motiv_flaeche` → `layer_05_temperatur` → `layer_06_kettelrand`.
- **90°-Winkelkontrast:** Die Hintergrund-Raute läuft auf **+45°** (Underlay -45°), das Hauptmotiv nutzt **-45°** (Underlay 45°). So liegt das Motiv stabil auf der Basis, ohne einzusinken.
- **Scharfe Temperaturziffern (`4°C`):** In `abzeichen.svg` wird jedes Zeichen (Ziffer, `°`, `C`) als eigener `<path>` ohne Unterlage und ohne Pull-Aufdickung angelegt. Dadurch entstehen in Ink/Stitch keine Verbindungsstege und die kleinen Binnenräume bleiben offen.
- **Sauberer Kettelrand:** Der umlaufende Rand (`stroke-width: 2.3`, `stroke_method="zigzag"`, `zigzag_spacing_mm="0.40"`) fasst das Abzeichen stabil ein und verdeckt die Schnittkante.
- **Maschinenkompatibilität:** Durch `<inkstitch:inkstitch_svg_version>4</inkstitch:inkstitch_svg_version>` lässt sich `abzeichen.svg` direkt und ohne Rückfrage-Dialog in Ink/Stitch `v3.3.0` rendern und als `.dst` exportieren.

> Weitere Details und der Gesamtvergleich aller 8 Abzeichen finden sich in [../../Abzeichen.md](../../Abzeichen.md).
