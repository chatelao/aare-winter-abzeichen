# 3°C Eistaucher

Stickkonzept und Zonierungsbegründung für das Aare-Winterabzeichen **3°C Eistaucher** (Temperaturstufe 3°C).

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
- **Basisgarn (Farbe 1):** Dunkelgrün (`#1B6840`)
- **Motiv- & Randgarn (Farbe 2):** Hellgrün (`#8FBD59`)
- **Temperatur-Position:** `3°C` — obere Rautenspitze
- **Stichlängen-Grenzen:** min. 0.40 mm (Mikrostich-Filter), max. 4.50 mm

## Warum jede Zone genau so gestickt wird

### Motiv-spezifisches Konzept
Der Eistaucher ist das farbliche Gegenstück zur 7°C-Äsche. Um die ruhige, stromlinienförmige Wasserlage zu betonen, liegt der Tatami-Winkel bewusst flach (-15° bzw. 0°). Das charakteristische Halsband und die Schachbrett-Flügelzeichnung entstehen über negative Dunkelgrün-Aussparungen, während der spitze Schnabel als reine, konisch zulaufende Satinsäule (1,2 → 0,4 mm) ohne Stufenbildung gestickt wird.

### Begründung je Nähschritt & Zone

| Schritt | Garnfarbe | Zone / Element | Fläche / Linie | Stichart & Parameter | Warum genau so? |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **01** | Dunkelgrün (`#1B6840`) | Vlies-Fixierstich | Geschlossene Innenkante | Geradstich 2,5 mm | Hält Basisspannung konstant für gerade Wasserlinie |
| **02** | Dunkelgrün (`#1B6840`) | Hintergrund-Raute | 25 cm² Raute | Underlay -45° (0,80 mm); Tatami +45° (0,25 mm) | Tiefe dunkle Fläche für scharfe Gefieder-Aussparungen |
| **03** | Hellgrün (`#8FBD59`) | Motiv-Unterlage Eistaucher | Körper & Hals | Edge-Run + Tatami-Underlay +45° (0,75 mm) | Verhindert Einsinken des hellen Garns in Dunkelgrün |
| **04a** | Hellgrün (`#8FBD59`) | Schwimmkörper & Flügelgefieder | Fläche + negative Halsband-/Flügellinien | Tatami -15°/0° (0,22 mm) + Satin-Akzente (0,38 mm) | Flacher Winkel betont ruhige, stromlinienförmige Schwimmhaltung |
| **04b** | Hellgrün (`#8FBD59`) | Kopf & spitzer Schnabel | Konische Säule | Reine Satinsäule (1,2 → 0,4 mm Spitze, Dichte 0,38 mm) | Exakte Schnabelspitze ohne Stufenbildung |
| **05** | Hellgrün (`#8FBD59`) | Temperatur «3°C» & Wintermütze | Obere Spitze; Mütze schräg | Satinsäulen (Dichte 0,38 mm, Center-Run) | Klare Trennung der beiden Bögen der Ziffer «3» |
| **06** | Hellgrün (`#8FBD59`) | Kettelrand | Umlaufende Rand-Säule (2,5 mm Radius) | Contour- & Zigzag-Underlay; 2-Rail-Satin 2,3 mm (0,40 mm, Pull +0,30 mm) | Heller Rahmen als direktes Gegenstück zur 7°C-Äsche |

## Hinweise zur Umsetzung in `abzeichen.svg`

- **Layer-Reihenfolge = Nähreihenfolge:** `layer_01_vlies_fixierstich` → `layer_02_hintergrund_raute` → *(einziger Farbwechsel)* → `layer_04_motiv_flaeche` → `layer_05_temperatur` → `layer_06_kettelrand`.
- **90°-Winkelkontrast:** Die Hintergrund-Raute läuft auf **+45°** (Underlay -45°), das Hauptmotiv nutzt **-15°** (Underlay 45°). So liegt das Motiv stabil auf der Basis, ohne einzusinken.
- **Scharfe Temperaturziffern (`3°C`):** In `abzeichen.svg` wird jedes Zeichen (Ziffer, `°`, `C`) als eigener `<path>` ohne Unterlage und ohne Pull-Aufdickung angelegt. Dadurch entstehen in Ink/Stitch keine Verbindungsstege und die kleinen Binnenräume bleiben offen.
- **Sauberer Kettelrand:** Der umlaufende Rand (`stroke-width: 2.3`, `stroke_method="zigzag"`, `zigzag_spacing_mm="0.40"`) fasst das Abzeichen stabil ein und verdeckt die Schnittkante.
- **Maschinenkompatibilität:** Durch `<inkstitch:inkstitch_svg_version>4</inkstitch:inkstitch_svg_version>` lässt sich `abzeichen.svg` direkt und ohne Rückfrage-Dialog in Ink/Stitch `v3.3.0` rendern und als `.dst` exportieren.

> Weitere Details und der Gesamtvergleich aller 8 Abzeichen finden sich in [../../Abzeichen.md](../../Abzeichen.md).
