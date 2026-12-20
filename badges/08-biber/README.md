# 8°C Biber

Stickkonzept und Zonierungsbegründung für das Aare-Winterabzeichen **8°C Biber** (Temperaturstufe 8°C).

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
- **Basisgarn (Farbe 1):** Dunkelblau (`#0F306C`)
- **Motiv- & Randgarn (Farbe 2):** Hellblau (`#36A9D2`)
- **Temperatur-Position:** `8°C` — obere Rautenspitze
- **Stichlängen-Grenzen:** min. 0.40 mm (Mikrostich-Filter), max. 4.50 mm

## Warum jede Zone genau so gestickt wird

### Motiv-spezifisches Konzept
Der Biber lebt vom Kontrast zwischen der grossen ruhigen Körperfläche und der markanten, karierten Kelle (Biberschwanz). Durch den um 25° gedrehten Tatami-Winkel auf der Kelle (-20° statt -45°) entsteht eine optische Trennung allein durch den Lichteinfall des Garns — ohne eine dritte Garnfarbe einzuführen. Auge, Ohr, Nagezähne und die Trennlinie zwischen Kopf und Vorderpfote werden als negative Voids (Aussparungen) direkt aus der hellblauen Fläche herausgelassen, sodass der dunkelblaue Hintergrund gestochen scharfe Konturen bildet.

### Begründung je Nähschritt & Zone

| Schritt | Garnfarbe | Zone / Element | Fläche / Linie | Stichart & Parameter | Warum genau so? |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **01** | Dunkelblau (`#0F306C`) | Vlies-Fixierstich | Geschlossene Raute, 1,2 mm innen | Geradstich 2,5 mm | Verankert Twill & 2×80 g/m² Cut-Away vor erstem Zug |
| **02** | Dunkelblau (`#0F306C`) | Hintergrund-Raute | 25 cm² Raute | Underlay -45° (0,80 mm); Tatami +45° (0,25 mm, max. 3,0 mm) | Ebene Basis (auf dunkelblauem Twill optional weglassbar) |
| **03** | Hellblau (`#36A9D2`) | Motiv-Unterlage Biber | Körper, Kopf, Kelle | Edge-Run + Tatami-Underlay +45° (0,75 mm) | Tragende Plattform verhindert Einsinken in Dunkelblau |
| **04a** | Hellblau (`#36A9D2`) | Biberkörper, Kopf & Pfoten | Fläche + negative Void-Linien (Auge, Ohr, Nagezähne) | Tatami -45° (0,22 mm, Pull +0,20 mm) | 90°-Kontrastwinkel; Voids erzeugen scharfe Dunkelblau-Konturen |
| **04b** | Hellblau (`#36A9D2`) | Biberschwanz (Kelle) | Fläche + Kontur-Abgrenzung | Tatami -20° (0,22 mm, Pull +0,20 mm) | Abweichender Stichwinkel trennt Kelle optisch ohne dritte Farbe |
| **05** | Hellblau (`#36A9D2`) | Temperatur «8°C» & Wintermütze | Obere Spitze; Mütze + Bommel | Satinsäulen (1,0–1,2 mm, Dichte 0,38 mm, Center-Run) | Klare Lesbarkeit der 4,5 mm Ziffern; Rippenmütze waagerecht |
| **06** | Hellblau (`#36A9D2`) | Kettelrand | Umlaufende Rand-Säule (2,5 mm Radius) | Contour- & Zigzag-Underlay; 2-Rail-Satin 2,3 mm (0,40 mm, Pull +0,30 mm) | Wulstiger Merrowed-Edge-Abschluss, kaschiert Schnittkante |

## Hinweise zur Umsetzung in `abzeichen.svg`

- **Layer-Reihenfolge = Nähreihenfolge:** `layer_01_vlies_fixierstich` → `layer_02_hintergrund_raute` → *(einziger Farbwechsel)* → `layer_04_motiv_flaeche` → `layer_05_temperatur` → `layer_06_kettelrand`.
- **90°-Winkelkontrast:** Die Hintergrund-Raute läuft auf **+45°** (Underlay -45°), das Hauptmotiv nutzt **-45°** (Underlay 45°). So liegt das Motiv stabil auf der Basis, ohne einzusinken.
- **Scharfe Temperaturziffern (`8°C`):** In `abzeichen.svg` wird jedes Zeichen (Ziffer, `°`, `C`) als eigener `<path>` ohne Unterlage und ohne Pull-Aufdickung angelegt. Dadurch entstehen in Ink/Stitch keine Verbindungsstege und die kleinen Binnenräume bleiben offen.
- **Sauberer Kettelrand:** Der umlaufende Rand (`stroke-width: 2.3`, `stroke_method="zigzag"`, `zigzag_spacing_mm="0.40"`) fasst das Abzeichen stabil ein und verdeckt die Schnittkante.
- **Maschinenkompatibilität:** Durch `<inkstitch:inkstitch_svg_version>4</inkstitch:inkstitch_svg_version>` lässt sich `abzeichen.svg` direkt und ohne Rückfrage-Dialog in Ink/Stitch `v3.3.0` rendern und als `.dst` exportieren.

> Weitere Details und der Gesamtvergleich aller 8 Abzeichen finden sich in [../../Abzeichen.md](../../Abzeichen.md).
