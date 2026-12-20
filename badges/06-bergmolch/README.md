# 6°C Bergmolch

Stickkonzept und Zonierungsbegründung für das Aare-Winterabzeichen **6°C Bergmolch** (Temperaturstufe 6°C).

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
- **Basisgarn (Farbe 1):** Orange (`#EC671F`)
- **Motiv- & Randgarn (Farbe 2):** Bordeaux (`#6F1826`)
- **Temperatur-Position:** `6°C` — obere Rautenspitze
- **Stichlängen-Grenzen:** min. 0.40 mm (Mikrostich-Filter), max. 4.50 mm

## Warum jede Zone genau so gestickt wird

### Motiv-spezifisches Konzept
Die grösste sticktechnische Herausforderung beim Bergmolch sind die vier dünnen Beine mit weit gespreizten Zehen. Deshalb gilt hier eine strikte Nähreihenfolge: **Beine und Zehen werden vor dem Rumpf gestickt** (Bean-Stitch 1,2 mm gegen Mikrostiche < 0,40 mm und unnötige Sprungstiche). Erst danach überdeckt der S-förmige Rumpf die Beinansätze sauber und hält die gesamte Silhouette stabil.

### Begründung je Nähschritt & Zone

| Schritt | Garnfarbe | Zone / Element | Fläche / Linie | Stichart & Parameter | Warum genau so? |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **01** | Orange (`#EC671F`) | Vlies-Fixierstich | Geschlossene Innenkante | Geradstich 2,5 mm | Sichert Planlage für filigrane, weit gespreizte Molchzehen |
| **02** | Orange (`#EC671F`) | Hintergrund-Raute | 16 cm² Raute | Underlay -45° (0,80 mm); Tatami +45° (0,25 mm) | Leuchtende Basis hält schmale Zehen-Aussparungen sichtbar |
| **03** | Bordeaux (`#6F1826`) | Beine & gespreizte Zehen | 4 Gliedmassen-Säulen + Zehen | Beine: Satin 0,9 mm; Zehen: 3-fach Bean-Stitch (1,2 mm) | Vermeidet Mikrostiche (<0,4 mm) & Sprungstiche; Ansätze später verdeckt |
| **04a** | Bordeaux (`#6F1826`) | S-förmiger Rumpf, Kopf & Schwanz | Geschwungene Fläche + Seitenlinie | Edge-Run + Tatami -45° (0,22 mm, Pull +0,20 mm) | Überdeckt Beinansätze sauber; dynamische Silhouette |
| **04b** | Bordeaux (`#6F1826`) | Wellenförmiger Rückenkamm | Konturlinie Rücken & Schwanz | Satin-Kante auf Edge-Run-Unterlage | Plastische Wellenkontur ohne Fadenknäuel |
| **05** | Bordeaux (`#6F1826`) | Temperatur «6°C» & Wintermütze | Obere Spitze; Mütze auf Kopf | Satinsäulen (Dichte 0,38 mm, Pull innen +0,10 mm) | Verhindert Zulaufen des orangen Innenlochs der «6» |
| **06** | Bordeaux (`#6F1826`) | Kettelrand | Umlaufende Rand-Säule (2,5 mm Radius) | Contour- & Zigzag-Underlay; 2-Rail-Satin 2,3 mm (0,40 mm, Pull +0,30 mm) | Kräftiger dunkler Abschluss der Orange-Bordeaux-Kombination |

## Hinweise zur Umsetzung in `abzeichen.svg`

- **Layer-Reihenfolge = Nähreihenfolge:** `layer_01_vlies_fixierstich` → `layer_02_hintergrund_raute` → *(einziger Farbwechsel)* → `layer_04_motiv_flaeche` → `layer_05_temperatur` → `layer_06_kettelrand`.
- **90°-Winkelkontrast:** Die Hintergrund-Raute läuft auf **+45°** (Underlay -45°), das Hauptmotiv nutzt **-45°** (Underlay 45°). So liegt das Motiv stabil auf der Basis, ohne einzusinken.
- **Scharfe Temperaturziffern (`6°C`):** In `abzeichen.svg` wird jedes Zeichen (Ziffer, `°`, `C`) als eigener `<path>` ohne Unterlage und ohne Pull-Aufdickung angelegt. Dadurch entstehen in Ink/Stitch keine Verbindungsstege und die kleinen Binnenräume bleiben offen.
- **Sauberer Kettelrand:** Der umlaufende Rand (`stroke-width: 2.3`, `stroke_method="zigzag"`, `zigzag_spacing_mm="0.40"`) fasst das Abzeichen stabil ein und verdeckt die Schnittkante.
- **Maschinenkompatibilität:** Durch `<inkstitch:inkstitch_svg_version>4</inkstitch:inkstitch_svg_version>` lässt sich `abzeichen.svg` direkt und ohne Rückfrage-Dialog in Ink/Stitch `v3.3.0` rendern und als `.dst` exportieren.

> Weitere Details und der Gesamtvergleich aller 8 Abzeichen finden sich in [../../Abzeichen.md](../../Abzeichen.md).
