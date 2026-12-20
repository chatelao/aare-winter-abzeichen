#!/usr/bin/env python3
"""Generate a detailed README.md inside each badge directory explaining
why every embroidery zone is digitized and stitched the way it is.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "badges.json"
BADGES_DIR = ROOT / "badges"

# Badge-specific design & digitization rationale in German
SPECIFIC_RATIONALE: dict[str, str] = {
    "08-biber": (
        "Der Biber lebt vom Kontrast zwischen der grossen ruhigen Körperfläche und der markanten, "
        "karierten Kelle (Biberschwanz). Durch den um 25° gedrehten Tatami-Winkel auf der Kelle "
        "(-20° statt -45°) entsteht eine optische Trennung allein durch den Lichteinfall des Garns — "
        "ohne eine dritte Garnfarbe einzuführen. Auge, Ohr, Nagezähne und die Trennlinie zwischen Kopf "
        "und Vorderpfote werden als negative Voids (Aussparungen) direkt aus der hellblauen Fläche "
        "herausgelassen, sodass der dunkelblaue Hintergrund gestochen scharfe Konturen bildet."
    ),
    "07-aesche": (
        "Das Erkennungsmerkmal der Äsche ist ihre hohe, gestreifte Rückenflosse (Äschenfahne). "
        "Während der Fischkörper mit mattem Tatami (-45°) ruhig wirkt, wird die Äschenfahne in "
        "schmalen Satinsäulen (0,8–1,1 mm) angelegt, damit der Satinglanz das Licht bricht und die "
        "Flosse lebendig hervortritt. Die schmalen Brust-, Bauch- und Schwanzflossen nutzen einen "
        "leichten Zugausgleich (+0,15 mm), damit spitze Enden sauber auslaufen, und der Kiemendeckel "
        "bleibt als 0,5 mm negative Aussparung in Hellgrün stehen."
    ),
    "06-bergmolch": (
        "Die grösste sticktechnische Herausforderung beim Bergmolch sind die vier dünnen Beine "
        "mit weit gespreizten Zehen. Deshalb gilt hier eine strikte Nähreihenfolge: **Beine und Zehen "
        "werden vor dem Rumpf gestickt** (Bean-Stitch 1,2 mm gegen Mikrostiche < 0,40 mm und unnötige "
        "Sprungstiche). Erst danach überdeckt der S-förmige Rumpf die Beinansätze sauber und hält "
        "die gesamte Silhouette stabil."
    ),
    "05-eisbaer": (
        "Beim Eisbären muss eine grosse orange Motivfläche auf hellem Gelb gleichmässig tragen, "
        "ohne dass das Gewebe verzieht oder die Beine ineinanderlaufen. Der steile Tatami-Winkel "
        "(-75°) imitiert die Wuchsrichtung des Winterfells, während eine schmale gelbe Schattenfuge "
        "(0,6 mm) zwischen vorderen und hinteren Beinen die Schrittbewegung klar gliedert. "
        "Ein Kreuz-Tatami-Underlay (+15°) stabilisiert die grosse Fläche gegen Zug."
    ),
    "04-fischotter": (
        "Der Fischotter bildet das invertierte Farbpaar zum 8°C-Biber (Hellblau als Basis, Dunkelblau "
        "als Motiv). Sein langer, geschwungener Schwanz verjüngt sich stark entlang des unteren "
        "Rautenrands: Eine reine Tatami-Füllung würde hier stufige Kanten erzeugen. Deshalb geht "
        "die Schwanzbasis fliessend von Tatami (2,5 mm) in eine Satinsäule (1,2 → 0,7 mm) über, "
        "gehalten von einem Center-Run-Underlay gegen Ausfransen."
    ),
    "03-eistaucher": (
        "Der Eistaucher ist das farbliche Gegenstück zur 7°C-Äsche. Um die ruhige, stromlinienförmige "
        "Wasserlage zu betonen, liegt der Tatami-Winkel bewusst flach (-15° bzw. 0°). Das charakteristische "
        "Halsband und die Schachbrett-Flügelzeichnung entstehen über negative Dunkelgrün-Aussparungen, "
        "während der spitze Schnabel als reine, konisch zulaufende Satinsäule (1,2 → 0,4 mm) ohne "
        "Stufenbildung gestickt wird."
    ),
    "02-teichmuschel": (
        "Die Teichmuschel ist das sticktechnisch stabilste Motiv der gesamten Serie. Anstelle einer "
        "einzigen grossen Füllfläche besteht sie aus konzentrischen Wachstumsringen, die bewusst "
        "**von innen nach aussen** gestickt werden. So wird die Fadenspannung schrittweise nach "
        "aussen abgebaut. Jede Ring-Säule erhält ein Double-Zigzag-Underlay für ein spürbares "
        "3D-Relief, getrennt durch scharfe 0,5 mm Schattenrillen in Bordeauxrot."
    ),
    "01-eisvogel": (
        "Der Eisvogel trägt zwei Sonderregeln: Er ist das **einzige Abzeichen**, bei dem die "
        "Temperaturangabe `1°C` in der **rechten Rautenspitze** steht, und die Kombination Goldgelb "
        "auf intensivem Orange verlangt maximale Deckkraft. Deshalb wird das Tatami-Underlay enger "
        "(0,65 mm) und die Deckdichte höher (0,21 mm) gesetzt. Ein 20°-Winkelwechsel trennt den "
        "angelegten Flügel (-65°) plastisch von der gewölbten Brust (-45°), und der dolchartige "
        "Schnabel wird als gerade Satinsäule mit Center-Run ausgeführt."
    ),
}


def build_readme(badge: dict, dims: dict, rules: dict) -> str:
    slug = badge["slug"]
    pos_text = (
        "rechte Rautenspitze (einzige Ausnahme in der Serie)"
        if badge["temp_position"] == "right"
        else "obere Rautenspitze"
    )
    rationale = SPECIFIC_RATIONALE[slug]

    step_rows = []
    for s in badge["steps"]:
        hex_c = badge["base_color"] if s["color"] == "basis" else badge["motif_color"]
        c_name = badge["base_color_name"] if s["color"] == "basis" else badge["motif_color_name"]
        step_rows.append(
            f"| **{s['step']}** | {c_name} (`{hex_c}`) | {s['element']} | {s['area']} | {s['stitch']} | {s['reason']} |"
        )

    return f"""# {badge['title']}

Stickkonzept und Zonierungsbegründung für das Aare-Winterabzeichen **{badge['title']}** (Temperaturstufe {badge['label']}).

## Dateien in diesem Verzeichnis

| Datei | Zweck |
| :--- | :--- |
| `original.png` | KI-generiertes Originalbild als visuelle Vorlage (1024 × 1024 px, 2-Farben-Raute) |
| `zonierung.svg` | Aus der Vorlage abgeleitete Zonierungsgrafik mit Stichzonen, Winkeln und Legende |
| `abzeichen.svg` | Effektive Ink/Stitch-Datei (`inkstitch_svg_version = 4`, Layer 01–06) für Rendering & `.dst`-Export |
| `README.md` | Diese Dokumentation: Begründung, warum jede Zone genau so gestickt wird |

## Eckdaten & Farben

- **Format:** {dims['diamond_side']:.1f} × {dims['diamond_side']:.1f} mm Raute (Diagonale {dims['diamond_diagonal']:.1f} mm, Eckenradius {dims['corner_radius']:.1f} mm)
- **Stabilisierung:** {rules['stabilizer']}
- **Farbwechsel:** exakt **{rules['color_changes_per_patch']}** pro Patch (Basis → Motiv & Kettelrand)
- **Basisgarn (Farbe 1):** {badge['base_color_name']} (`{badge['base_color']}`)
- **Motiv- & Randgarn (Farbe 2):** {badge['motif_color_name']} (`{badge['motif_color']}`)
- **Temperatur-Position:** `{badge['label']}` — {pos_text}
- **Stichlängen-Grenzen:** min. {rules['min_stitch_length_mm']:.2f} mm (Mikrostich-Filter), max. {rules['max_stitch_length_mm']:.2f} mm

## Warum jede Zone genau so gestickt wird

### Motiv-spezifisches Konzept
{rationale}

### Begründung je Nähschritt & Zone

| Schritt | Garnfarbe | Zone / Element | Fläche / Linie | Stichart & Parameter | Warum genau so? |
| :---: | :--- | :--- | :--- | :--- | :--- |
{chr(10).join(step_rows)}

## Hinweise zur Umsetzung in `abzeichen.svg`

- **Layer-Reihenfolge = Nähreihenfolge:** `layer_01_vlies_fixierstich` → `layer_02_hintergrund_raute` → *(einziger Farbwechsel)* → `layer_04_motiv_flaeche` → `layer_05_temperatur` → `layer_06_kettelrand`.
- **90°-Winkelkontrast:** Die Hintergrund-Raute läuft auf **+45°** (Underlay -45°), das Hauptmotiv nutzt **{badge['body_angle']}°** (Underlay {badge['underlay_angle']}°). So liegt das Motiv stabil auf der Basis, ohne einzusinken.
- **Scharfe Temperaturziffern (`{badge['label']}`):** In `abzeichen.svg` wird jedes Zeichen (Ziffer, `°`, `C`) als eigener `<path>` ohne Unterlage und ohne Pull-Aufdickung angelegt. Dadurch entstehen in Ink/Stitch keine Verbindungsstege und die kleinen Binnenräume bleiben offen.
- **Sauberer Kettelrand:** Der umlaufende Rand (`stroke-width: 2.3`, `stroke_method="zigzag"`, `zigzag_spacing_mm="{badge['border_row_spacing_mm']:.2f}"`) fasst das Abzeichen stabil ein und verdeckt die Schnittkante.
- **Maschinenkompatibilität:** Durch `<inkstitch:inkstitch_svg_version>4</inkstitch:inkstitch_svg_version>` lässt sich `abzeichen.svg` direkt und ohne Rückfrage-Dialog in Ink/Stitch `v3.3.0` rendern und als `.dst` exportieren.

> Weitere Details und der Gesamtvergleich aller 8 Abzeichen finden sich in [../../Abzeichen.md](../../Abzeichen.md).
"""


def main() -> int:
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    dims = data["dimensions_mm"]
    rules = data["global_rules"]

    for badge in data["badges"]:
        bdir = BADGES_DIR / badge["slug"]
        out_path = bdir / "README.md"
        out_path.write_text(build_readme(badge, dims, rules), encoding="utf-8")
        print(f"Wrote {out_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
