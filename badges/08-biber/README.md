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
- **Farbwechsel:** **0** auf dunkelblauem Twill (`#0F306C` Trägerstoff, `ignore_object="True"`) — nur **1 Garnfarbe** (`#36A9D2`)
- **Basis-Trägerstoff:** Dunkelblau Twill (`#0F306C`, nicht gestickt für maximale Kontrastwirkung)
- **Motiv- & Randgarn:** Hellblau (`#36A9D2`)
- **Temperatur-Position:** `8°C` — obere Rautenspitze
- **Stichlängen-Grenzen:** min. 0.40 mm (Mikrostich-Filter), max. 4.50 mm

## Warum jede Zone genau so gestickt wird

### Motiv-spezifisches Konzept
Der Biber lebt vom Kontrast zwischen der ruhigen, **entlang der Fellrichtung (`-18°`)** gestickten Körperfläche, dem **radialen Bommel** und der markanten, offenen **Kelle (Biberschwanz)**. Der Kellen-Rand ist eine geschlossene **2-Rail-Satinsäule**, sodass jeder Stich streng senkrecht (Satin) zur geschwungenen Aussenkontur liegt. Das innere Rautengitter besteht aus zwei sauberen Linienfamilien (`+58°` / `-18°`) im **3-fach Bean-Stitch** streng parallel zu jedem Gittersteg — so bleiben alle dunkelblauen Rauten gestochen scharf offen. Auge, Ohr, Nagezähne und die Trennlinie zwischen Kopf, Vorderpfote und Hinterkeule bleiben als negative Twill-Aussparungen (Voids) stehen.

### Begründung je Nähschritt & Zone

| Schritt | Garnfarbe | Zone / Element | Fläche / Linie | Stichart & Parameter | Warum genau so? |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **00** | Twill (`#0F306C`) | Trägerstoff | 25 cm² Raute (`ignore_object="True"`) | Unbestickt | Ruhige, matte Kontrastbasis ohne unnötiges Hintergrund-Tatami |
| **01** | Hellblau (`#36A9D2`) | Biberkörper, Kopf & Pfoten | Fläche + negative Twill-Voids (Auge, Ohr, Trennlinien) | Tatami `-18°` (`0,22 mm`, Pull `+0,06 mm`, Underlay `+72°`, Inset `0,45 mm`) | Läuft parallel zur Fellrichtung (Kopf → Rücken → Schwanz); Inset schützt feine Voids |
| **02** | Hellblau (`#36A9D2`) | Nagezähne | 2 kleine Einzel-Flächen | Tatami `90°` (`0,22 mm`, **ohne Underlay**, Pull `0,0 mm`) | Klare Trennung beider Zähne ohne Aufdickung |
| **03a** | Hellblau (`#36A9D2`) | Kelle — Rautengitter | 14 geklippte Gitterstege (`+58°` / `-18°`) | 3-fach Bean-Stitch (`1,4 mm`, `bean_stitch_repeats="1"`, `trim_after`) | Stiche laufen exakt parallel zu den Gitterstegen; offene, scharfe Rauten |
| **03b** | Hellblau (`#36A9D2`) | Kelle — Rand | Geschlossene Aussenkontur (`0,90 mm`) | 2-Rail-Satinsäule (`0,34 mm`, `center_walk_underlay`, Pull `+0,06 mm`) | Stiche liegen streng senkrecht (Satin) zum gekrümmten Schwanzrand |
| **04** | Hellblau (`#36A9D2`) | Wintermütze & Bommel | 7 Bündchen-Rippen + Kuppel + Bommel | Rippen `82°` (ohne Underlay); Kuppel `0°`; Bommel **radial** (`2-Rail-Satin-Rad`, `0,32 mm`) | Klare Strukturierung; jeder Stich des Bommels strahlt radial vom Zentrum nach aussen |
| **05** | Hellblau (`#36A9D2`) | Temperatur «8°C» | 4 einzelne 2-Rail-Satinsäulen (`8`, `°`, `C`) | `satin_column="True"`, `0,36 mm`, `center_walk_underlay`, `trim_after="True"` | Glänzend und scharf lesbar ohne Verbindungsfäden zwischen den Zeichen |
| **06** | Hellblau (`#36A9D2`) | Kettelrand | Umlaufende Rand-Säule (2,5 mm Eckenradius) | 2-Rail-Satin `2,3 mm` (`0,36 mm`, `contour_underlay` + `zigzag_underlay`, Pull `+0,20 mm`) | Wulstiger Merrowed-Edge-Abschluss, fasst die 50×50 mm Raute stabil ein |

## Hinweise zur Umsetzung in `abzeichen.svg`

- **Layer-Reihenfolge = Nähreihenfolge:** `layer_00_twill_stoff` *(nicht gestickt)* → `layer_01_biber_koerper` → `layer_02_nagezaehne` → `layer_03_biberschwanz_gitter` → `layer_03_biberschwanz_rand` → `layer_04_wintermuetze` → `layer_05_temperatur` → `layer_06_kettelrand`.
- **Fellrichtung im Oberkörper:** `-18°` Deckstichwinkel mit `+72°` Kreuz-Underlay (`fill_underlay_inset_mm="0.45"`).
- **Radialer Bommel:** Geschlossenes kreisrundes 2-Rail-Satin-Rad (`r_inner = 0.14 mm → rx = 1.62 / ry = 1.44 mm`) getrennt oberhalb der Mützenkuppel.
- **Scharfe Temperaturziffern (`8°C`):** Echte 2-Rail-Satinsäulen mit `inkstitch:trim_after="True"` — null Verbindungsstege.
- **Maschinenkompatibilität:** Durch `<inkstitch:inkstitch_svg_version>4</inkstitch:inkstitch_svg_version>` lässt sich `abzeichen.svg` direkt und ohne Rückfrage-Dialog in Ink/Stitch `v3.3.0` rendern und als `.dst` exportieren.

> Weitere Details und der Gesamtvergleich aller 8 Abzeichen finden sich in [../../Abzeichen.md](../../Abzeichen.md).
