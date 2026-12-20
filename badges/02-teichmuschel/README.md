# 2°C Teichmuschel

Stickkonzept und Zonierungsbegründung für das Aare-Winterabzeichen **2°C Teichmuschel** (Temperaturstufe 2°C).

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
- **Basisgarn (Farbe 1):** Bordeaux (`#760E1E`)
- **Motiv- & Randgarn (Farbe 2):** Korallorange (`#E5572B`)
- **Temperatur-Position:** `2°C` — obere Rautenspitze
- **Stichlängen-Grenzen:** min. 0.40 mm (Mikrostich-Filter), max. 4.50 mm

## Warum jede Zone genau so gestickt wird

### Motiv-spezifisches Konzept
Die Teichmuschel ist das sticktechnisch stabilste Motiv der gesamten Serie. Anstelle einer einzigen grossen Füllfläche besteht sie aus konzentrischen Wachstumsringen, die bewusst **von innen nach aussen** gestickt werden. So wird die Fadenspannung schrittweise nach aussen abgebaut. Jede Ring-Säule erhält ein Double-Zigzag-Underlay für ein spürbares 3D-Relief, getrennt durch scharfe 0,5 mm Schattenrillen in Bordeauxrot.

### Begründung je Nähschritt & Zone

| Schritt | Garnfarbe | Zone / Element | Fläche / Linie | Stichart & Parameter | Warum genau so? |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **01** | Bordeaux (`#760E1E`) | Vlies-Fixierstich | Geschlossene Innenkante | Geradstich 2,5 mm | Sichert Planlage für exakt parallel laufende Muschelringe |
| **02** | Bordeaux (`#760E1E`) | Hintergrund-Raute | 25 cm² Raute | Underlay -45° (0,80 mm); Tatami +45° (0,25 mm) | Dunkle Basis bildet scharfe 0,5 mm Schattenrillen zwischen Ringen |
| **03** | Korallorange (`#E5572B`) | Ring-Unterlagen Muschel | Gebogene Pfade je Ring | Double-Zigzag-Underlay in jeder Ring-Satinsäule | Polstert Wachstumsringe für 3D-Relief-Effekt auf |
| **04** | Korallorange (`#E5572B`) | Konzentrische Schalenringe | Parallele Säulen (1,4–2,2 mm) + 0,5 mm Rillen | Gebogene Satinsäulen (Dichte 0,36 mm, Pull +0,15 mm) | Innen-nach-aussen schiebt Spannung ab; wanderndes Glanzlicht (3D) |
| **05** | Korallorange (`#E5572B`) | Temperatur «2°C» & Wintermütze | Obere Spitze; Mütze auf Umbo | Satinsäulen (Dichte 0,38 mm, Center-Run) | Maximale Lesbarkeit von Leuchtorange auf Bordeauxrot |
| **06** | Korallorange (`#E5572B`) | Kettelrand | Umlaufende Rand-Säule (2,5 mm Radius) | Contour- & Zigzag-Underlay; 2-Rail-Satin 2,3 mm (0,40 mm, Pull +0,30 mm) | Wärmende Einfassung; sticktechnisch stabilstes Motiv der Serie |

## Hinweise zur Umsetzung in `abzeichen.svg`

- **Layer-Reihenfolge = Nähreihenfolge:** `layer_01_vlies_fixierstich` → `layer_02_hintergrund_raute` → *(einziger Farbwechsel)* → `layer_04_motiv_flaeche` → `layer_05_temperatur` → `layer_06_kettelrand`.
- **90°-Winkelkontrast:** Die Hintergrund-Raute läuft auf **+45°** (Underlay -45°), das Hauptmotiv nutzt **0°** (Underlay 45°). So liegt das Motiv stabil auf der Basis, ohne einzusinken.
- **Scharfe Temperaturziffern (`2°C`):** In `abzeichen.svg` wird jedes Zeichen (Ziffer, `°`, `C`) als eigener `<path>` ohne Unterlage und ohne Pull-Aufdickung angelegt. Dadurch entstehen in Ink/Stitch keine Verbindungsstege und die kleinen Binnenräume bleiben offen.
- **Sauberer Kettelrand:** Der umlaufende Rand (`stroke-width: 2.3`, `stroke_method="zigzag"`, `zigzag_spacing_mm="0.40"`) fasst das Abzeichen stabil ein und verdeckt die Schnittkante.
- **Maschinenkompatibilität:** Durch `<inkstitch:inkstitch_svg_version>4</inkstitch:inkstitch_svg_version>` lässt sich `abzeichen.svg` direkt und ohne Rückfrage-Dialog in Ink/Stitch `v3.3.0` rendern und als `.dst` exportieren.

> Weitere Details und der Gesamtvergleich aller 8 Abzeichen finden sich in [../../Abzeichen.md](../../Abzeichen.md).
