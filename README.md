# Aare-Winterabzeichen (8°C–1°C)

Sticktechnische Spezifikation, Vorlagen, Zonierungen, Ink/Stitch-Dateien und automatische GitHub-Pages-CI/CD-Pipeline für die 8-teilige Serie der Aare-Winterschwimm-Abzeichen.

## Struktur pro Abzeichen

Jedes Abzeichen besitzt unter `badges/<nr-name>/` ein eigenes Verzeichnis mit drei Dateien:

| Datei | Beschreibung |
| :--- | :--- |
| `original.png` | KI-generiertes Originalbild als Vorlage (50×50 mm Raute, 2 Farben) |
| `zonierung.svg` | Abgeleitete Zonierungsgrafik mit Stichzonen, Winkeln und Legende |
| `abzeichen.svg` | Effektive Ink/Stitch-Datei mit Layern 01–06, `inkstitch:*`-Parametern & genau 1 Farbwechsel |
| `README.md` | Begründung, warum jede Zone des Abzeichens genau so gestickt wird |

## Die 8 Abzeichen

- `badges/08-biber/` — 8°C Biber (`#0F306C` / `#36A9D2`)
- `badges/07-aesche/` — 7°C Äsche (`#82B45A` / `#16643B`)
- `badges/06-bergmolch/` — 6°C Bergmolch (`#EC671F` / `#6F1826`)
- `badges/05-eisbaer/` — 5°C Eisbär (`#F5B417` / `#DD6311`)
- `badges/04-fischotter/` — 4°C Fischotter (`#1A9ACF` / `#0B3381`)
- `badges/03-eistaucher/` — 3°C Eistaucher (`#1B6840` / `#8FBD59`)
- `badges/02-teichmuschel/` — 2°C Teichmuschel (`#760E1E` / `#E5572B`)
- `badges/01-eisvogel/` — 1°C Eisvogel (`#ED560E` / `#F0BF2C`)

## CI/CD & GitHub Pages

Der Workflow `.github/workflows/build-and-deploy-pages.yml`:

1. Rendert bei jedem Push auf `main` (oder manuell per `workflow_dispatch`) alle 8 `badges/*/abzeichen.svg` nativ via Ink/Stitch CLI (`v3.3.0`) und Inkscape (inkl. `.dst`-Export).
2. Baut eine statische Vergleichs-Galerie (`_site/index.html`) mit **KI-Originalbild → Zonierung → Ink/Stitch-Resultat**, Download-Links und ausklappbaren Nähschritten aus `data/badges.json`.
3. Validiert alle XML-/Ink/Stitch-Namespaces und Artefakte (`scripts/validate_outputs.py`).
4. Veröffentlicht die Seite automatisch auf **GitHub Pages** (`Settings → Pages → Source: GitHub Actions`).

## Lokaler Build

```bash
# Optional: SVGs aus original.png neu ableiten
python3 scripts/generate_badge_svgs.py

# Rendern, Seite bauen und validieren
make all
```

Details zu allen globalen Qualitätsregeln und Nähschritten stehen in [Abzeichen.md](Abzeichen.md).

## Lizenz

Dieses Projekt steht unter der **Creative Commons Attribution-NonCommercial 4.0 International (CC BY-NC 4.0)** Lizenz — siehe [LICENSE](LICENSE) und [creativecommons.org/licenses/by-nc/4.0](https://creativecommons.org/licenses/by-nc/4.0/deed.de).

