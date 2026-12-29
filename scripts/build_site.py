#!/usr/bin/env python3
"""Build a self-contained static GitHub Pages gallery comparing:
Original (KI-Vorlage) -> Zonierung (SVG) -> Ink/Stitch-Resultat (gerendert).
"""

from __future__ import annotations

import argparse
import html
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "badges.json"
BADGES_DIR = ROOT / "badges"
BUILD_DIR = ROOT / "build"


def copy_asset(src: Path, dst: Path) -> bool:
    if src.is_file():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        return True
    return False


def render_photoreal_section(
    badge: dict,
    photoreal_views: list[dict],
    engine: str = "davidmedeel/embroidery-render",
    version: str = "",
    orbit_gif: str = "",
    density_info: dict | None = None,
    overlap_info: dict | None = None,
) -> str:
    if not photoreal_views and not orbit_gif and not density_info and not overlap_info:
        return ""

    version_tag = f" v{version}" if version else ""
    analysis_items: list[str] = []

    if orbit_gif:
        gif_rel = html.escape(orbit_gif)
        analysis_items.append(
            f"""
          <figure class="analysis-card">
            <a class="analysis-img-link" href="{gif_rel}" target="_blank" rel="noopener" title="360°-Lichtanimation als GIF öffnen">
              <img src="{gif_rel}" alt="{html.escape(badge['title'])} – 360°-Lichtorbit Animation" loading="lazy">
            </a>
            <figcaption class="analysis-caption">
              <div class="analysis-caption-head">
                <strong>360°-Lichtorbit (Endlosschleife)</strong>
                <a class="btn btn-sm" href="{gif_rel}" download>GIF (.gif)</a>
              </div>
              <span class="muted">Kreisende Lichtquelle (36 Frames, 18°–54° Elevation) zeigt Fadenglanz &amp; Relief aus allen Richtungen.</span>
            </figcaption>
          </figure>"""
        )

    if density_info and density_info.get("file"):
        hm_rel = html.escape(density_info["file"])
        lt05 = density_info.get("lt_0_50_pct", 0)
        lt025 = density_info.get("lt_0_25_pct", 0)
        dups = density_info.get("duplicates_lt_0_01_mm", 0)
        med = density_info.get("median_mm", 0)
        analysis_items.append(
            f"""
          <figure class="analysis-card">
            <a class="analysis-img-link" href="{hm_rel}" target="_blank" rel="noopener" title="Stichdichte-Heatmap in voller Auflösung öffnen">
              <img src="{hm_rel}" alt="{html.escape(badge['title'])} – Stichdichte-Heatmap (pyembroidery + SciPy cKDTree)" loading="lazy">
            </a>
            <figcaption class="analysis-caption">
              <div class="analysis-caption-head">
                <strong>Stichdichte-Heatmap (cKDTree)</strong>
                <a class="btn btn-sm" href="{hm_rel}" download>Heatmap (.png)</a>
              </div>
              <span class="muted">≥ 0.50 mm grün bis 0.00 mm tiefrot · Median <strong>{med:.2f} mm</strong> · &lt;0.5 mm: <strong>{lt05}%</strong> · &lt;0.25 mm: <strong>{lt025}%</strong> · Duplikate: <strong>{dups}</strong></span>
            </figcaption>
          </figure>"""
        )

    if overlap_info and overlap_info.get("file"):
        ov_rel = html.escape(overlap_info["file"])
        max_l = overlap_info.get("max_layers", 0)
        mean_l = overlap_info.get("mean_layers", 0.0)
        pct_map = overlap_info.get("pct_by_layer", {})
        p12 = round(float(pct_map.get("1", 0.0)) + float(pct_map.get("2", 0.0)), 1)
        p3 = pct_map.get("3", 0.0)
        ge4 = overlap_info.get("ge_4_pct", 0.0)
        analysis_items.append(
            f"""
          <figure class="analysis-card">
            <a class="analysis-img-link" href="{ov_rel}" target="_blank" rel="noopener" title="Stichlagen-Überlappung in voller Auflösung öffnen">
              <img src="{ov_rel}" alt="{html.escape(badge['title'])} – Stichlagen-Überlappung" loading="lazy">
            </a>
            <figcaption class="analysis-caption">
              <div class="analysis-caption-head">
                <strong>Stichlagen-Überlappung</strong>
                <a class="btn btn-sm" href="{ov_rel}" download>Lagen (.png)</a>
              </div>
              <span class="muted">Max <strong>{max_l} Lagen</strong> · Ø <strong>{mean_l:.2f}</strong> · 1–2 Lagen: <strong>{p12}%</strong> · 3 Lagen: <strong>{p3}%</strong> · ≥4 Lagen: <strong>{ge4}%</strong></span>
            </figcaption>
          </figure>"""
        )

    analysis_html = (
        f'<div class="analysis-grid">{"".join(analysis_items)}</div>'
        if analysis_items
        else ""
    )

    cards = []
    for view in photoreal_views:
        file_rel = html.escape(view["file"])
        title = html.escape(view["title"])
        subtitle = html.escape(view.get("subtitle", ""))
        description = html.escape(view.get("description", ""))
        cards.append(
            f"""
          <figure class="photoreal-card">
            <a class="photoreal-img-link" href="{file_rel}" target="_blank" rel="noopener" title="{title} in voller Auflösung öffnen">
              <img src="{file_rel}" alt="{html.escape(badge['title'])} – {title} ({subtitle})" loading="lazy">
            </a>
            <figcaption class="photoreal-caption">
              <div class="photoreal-caption-head">
                <strong>{title}</strong>
                <span class="light-pill">{subtitle}</span>
              </div>
              <span class="muted photoreal-desc">{description}</span>
            </figcaption>
          </figure>"""
        )

    return f"""
      <section class="photoreal-section" aria-label="Fotorealistisches 3D-Rendering aus {len(photoreal_views)} Lichtrichtungen">
        <div class="photoreal-head">
          <div>
            <h3>Fotorealistisches 3D-Rendering &amp; Qualitätsprüfung</h3>
            <p class="muted photoreal-sub">Direkt aus der <code>.dst</code>-Stickdatei berechnet: 360°-Lichtorbit, Stichdichte-Heatmap (<code>pyembroidery + SciPy cKDTree</code>), Stichlagen-Überlappung und 4 statische Lichtrichtungen.</p>
          </div>
          <a class="engine-pill badge-photoreal" href="https://github.com/{html.escape(engine)}" target="_blank" rel="noopener">{html.escape(engine)}{html.escape(version_tag)}</a>
        </div>
        {analysis_html}
        <div class="photoreal-grid">
          {''.join(cards)}
        </div>
      </section>"""


def render_badge_card(
    badge: dict,
    prov: dict,
    has_dst: bool,
    has_pes: bool = False,
    photoreal_views: list[dict] | None = None,
    photoreal_engine: str = "davidmedeel/embroidery-render",
    photoreal_version: str = "",
    orbit_gif: str = "",
    density_info: dict | None = None,
    overlap_info: dict | None = None,
) -> str:
    slug = badge["slug"]
    engine = prov.get("engine", "svg_raster_preview")
    engine_label = (
        "Ink/Stitch 3D-Render" if engine == "native_inkstitch" else "SVG-Vorschau (Fallback)"
    )
    engine_cls = "badge-native" if engine == "native_inkstitch" else "badge-fallback"

    steps_rows = []
    for s in badge["steps"]:
        swatch_hex = badge["base_color"] if s["color"] == "basis" else badge["motif_color"]
        color_lbl = badge["base_color_name"] if s["color"] == "basis" else badge["motif_color_name"]
        steps_rows.append(
            f"<tr>"
            f"<td class='mono center'>{html.escape(s['step'])}</td>"
            f"<td><span class='swatch' style='background:{swatch_hex}'></span>{html.escape(color_lbl)}</td>"
            f"<td><strong>{html.escape(s['element'])}</strong></td>"
            f"<td>{html.escape(s['stitch'])}</td>"
            f"<td class='muted'>{html.escape(s['reason'])}</td>"
            f"</tr>"
        )

    dst_link = (
        f"<a class='btn btn-primary' href='dst/{slug}.dst' download>DST-Stickdatei (.dst)</a>"
        if has_dst
        else ""
    )
    pes_link = (
        f"<a class='btn btn-primary' href='pes/{slug}.pes' download>PES-Stickdatei (.pes · Brother PE100)</a>"
        if has_pes
        else ""
    )

    photoreal_html = render_photoreal_section(
        badge,
        photoreal_views or [],
        engine=photoreal_engine,
        version=photoreal_version,
        orbit_gif=orbit_gif,
        density_info=density_info,
        overlap_info=overlap_info,
    )

    return f"""
    <article class="badge-card" id="{slug}">
      <header class="card-head">
        <div class="card-title-group">
          <span class="temp-pill" style="background:{badge['base_color']};color:{badge['motif_color']};border-color:{badge['motif_color']}">
            {html.escape(badge['label'])}
          </span>
          <div>
            <h2>{html.escape(badge['title'])}</h2>
            <p class="card-sub">{html.escape(badge['notes'])}</p>
          </div>
        </div>
        <div class="meta-pills">
          <span class="color-chip"><span class="swatch" style="background:{badge['base_color']}"></span>Basis {html.escape(badge['base_color'])}</span>
          <span class="color-chip"><span class="swatch" style="background:{badge['motif_color']}"></span>Motiv {html.escape(badge['motif_color'])}</span>
          <span class="engine-pill {engine_cls}">{html.escape(engine_label)}</span>
        </div>
      </header>

      <div class="compare-grid">
        <figure class="compare-item">
          <div class="img-wrap">
            <img src="badges/{slug}/original.png" alt="Originalvorlage {html.escape(badge['title'])}" loading="lazy">
          </div>
          <figcaption>
            <span class="step-num">1</span>
            <strong>KI-Originalbild</strong>
            <span class="muted">Vorlage</span>
          </figcaption>
        </figure>

        <div class="middle-stack">
          <figure class="compare-item">
            <div class="img-wrap img-wrap-compact">
              <img src="badges/{slug}/zonierung.svg" alt="Zonierung {html.escape(badge['title'])}" loading="lazy">
            </div>
            <figcaption>
              <span class="step-num">2a</span>
              <strong>Zonierung</strong>
              <span class="muted">Stichzonen &amp; Winkel</span>
            </figcaption>
          </figure>

          <figure class="compare-item">
            <div class="img-wrap img-wrap-compact">
              <img src="badges/{slug}/abzeichen.svg" alt="Rohes Ink/Stitch SVG {html.escape(badge['title'])}" loading="lazy">
            </div>
            <figcaption>
              <span class="step-num">2b</span>
              <strong>abzeichen.svg</strong>
              <span class="muted">Rohe Ink/Stitch-Datei</span>
            </figcaption>
          </figure>
        </div>

        <figure class="compare-item">
          <div class="img-wrap">
            <img src="rendered/{slug}.png" alt="Gerendertes Ergebnis {html.escape(badge['title'])}" loading="lazy">
          </div>
          <figcaption>
            <span class="step-num">3</span>
            <strong>Ink/Stitch-Resultat</strong>
            <span class="muted">{html.escape(engine_label)}</span>
          </figcaption>
        </figure>
      </div>
      {photoreal_html}

      <div class="card-actions">
        <a class="btn" href="badges/{slug}/original.png" download>Original (.png)</a>
        <a class="btn" href="badges/{slug}/zonierung.svg" download>Zonierung (.svg)</a>
        <a class="btn" href="badges/{slug}/abzeichen.svg" download>Ink/Stitch (.svg)</a>
        {dst_link}
        {pes_link}
      </div>

      <details class="steps-details">
        <summary>Nähschritte &amp; technische Parameter ({len(badge['steps'])} Schritte · 1 Farbwechsel)</summary>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th class="center">Schritt</th>
                <th>Garn</th>
                <th>Element</th>
                <th>Stichart &amp; Parameter</th>
                <th>Begründung</th>
              </tr>
            </thead>
            <tbody>
              {''.join(steps_rows)}
            </tbody>
          </table>
        </div>
      </details>
    </article>
    """


def main() -> int:
    parser = argparse.ArgumentParser(description="Build GitHub Pages site for Aare winter badges.")
    parser.add_argument("--output", default="_site", help="Output directory for static site")
    parser.add_argument("--version", default="local-dev", help="Build version or commit SHA")
    parser.add_argument("--badges", default="", help="Comma-separated list of badge slugs to include")
    args = parser.parse_args()

    out_dir = Path(args.output)
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    selected = [s.strip() for s in args.badges.split(",") if s.strip()]
    badges = [b for b in data["badges"] if not selected or b["slug"] in selected]
    manifest_path = BUILD_DIR / "render_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {"badges": {}}
    photoreal_manifest_path = BUILD_DIR / "photoreal_manifest.json"
    photoreal_manifest = (
        json.loads(photoreal_manifest_path.read_text(encoding="utf-8"))
        if photoreal_manifest_path.is_file()
        else {"badges": {}}
    )
    photoreal_engine = photoreal_manifest.get("engine", "davidmedeel/embroidery-render")
    photoreal_version = photoreal_manifest.get("version", "")
    density_manifest_path = BUILD_DIR / "density_manifest.json"
    density_manifest = (
        json.loads(density_manifest_path.read_text(encoding="utf-8"))
        if density_manifest_path.is_file()
        else {"badges": {}}
    )
    overlap_manifest_path = BUILD_DIR / "overlap_manifest.json"
    overlap_manifest = (
        json.loads(overlap_manifest_path.read_text(encoding="utf-8"))
        if overlap_manifest_path.is_file()
        else {"badges": {}}
    )

    cards_html = []
    nav_links = []
    native_count = 0
    dst_count = 0
    pes_count = 0
    photoreal_view_count = 0

    for badge in badges:
        slug = badge["slug"]
        bsrc = BADGES_DIR / slug
        bdst = out_dir / "badges" / slug

        copy_asset(bsrc / "original.png", bdst / "original.png")
        copy_asset(bsrc / "zonierung.svg", bdst / "zonierung.svg")
        copy_asset(bsrc / "abzeichen.svg", bdst / "abzeichen.svg")
        copy_asset(BUILD_DIR / "rendered" / f"{slug}.png", out_dir / "rendered" / f"{slug}.png")

        has_dst = copy_asset(BUILD_DIR / "dst" / f"{slug}.dst", out_dir / "dst" / f"{slug}.dst")
        if has_dst:
            dst_count += 1

        has_pes = copy_asset(BUILD_DIR / "pes" / f"{slug}.pes", out_dir / "pes" / f"{slug}.pes")
        if has_pes:
            pes_count += 1

        copied_photoreal: list[dict] = []
        for view in photoreal_manifest.get("badges", {}).get(slug, {}).get("views", []):
            rel = view.get("file", "")
            if rel and copy_asset(BUILD_DIR / rel, out_dir / rel):
                copied_photoreal.append(view)
                photoreal_view_count += 1

        orbit_rel = f"photoreal/{slug}/orbit_light.gif"
        has_orbit_gif = copy_asset(BUILD_DIR / orbit_rel, out_dir / orbit_rel)

        density_info = density_manifest.get("badges", {}).get(slug)
        if density_info and density_info.get("file"):
            if not copy_asset(BUILD_DIR / density_info["file"], out_dir / density_info["file"]):
                density_info = None

        overlap_info = overlap_manifest.get("badges", {}).get(slug)
        if overlap_info and overlap_info.get("file"):
            if not copy_asset(BUILD_DIR / overlap_info["file"], out_dir / overlap_info["file"]):
                overlap_info = None

        prov = manifest.get("badges", {}).get(slug, {})
        if prov.get("engine") == "native_inkstitch":
            native_count += 1

        nav_links.append(
            f"<a class='nav-chip' href='#{slug}'>"
            f"<span class='dot' style='background:{badge['base_color']};border-color:{badge['motif_color']}'></span>"
            f"{html.escape(badge['label'])} {html.escape(badge['name'])}</a>"
        )
        cards_html.append(
            render_badge_card(
                badge,
                prov,
                has_dst,
                has_pes=has_pes,
                photoreal_views=copied_photoreal,
                photoreal_engine=photoreal_engine,
                photoreal_version=photoreal_version,
                orbit_gif=orbit_rel if has_orbit_gif else "",
                density_info=density_info,
                overlap_info=overlap_info,
            )
        )

    copy_asset(manifest_path, out_dir / "render_manifest.json")
    has_photoreal_manifest = copy_asset(photoreal_manifest_path, out_dir / "photoreal_manifest.json")
    has_density_manifest = copy_asset(density_manifest_path, out_dir / "density_manifest.json")
    has_overlap_manifest = copy_asset(overlap_manifest_path, out_dir / "overlap_manifest.json")
    copy_asset(ROOT / "Abzeichen.md", out_dir / "Abzeichen.md")
    (out_dir / ".nojekyll").write_text("", encoding="utf-8")

    photoreal_stat = (
        f"<div class=\"stat\"><strong>{photoreal_view_count}</strong> Fotorealistische Lichtansichten</div>"
        if photoreal_view_count
        else ""
    )
    photoreal_footer = (
        (' · <a href="photoreal_manifest.json">photoreal_manifest.json</a>' if has_photoreal_manifest else "")
        + (' · <a href="density_manifest.json">density_manifest.json</a>' if has_density_manifest else "")
        + (' · <a href="overlap_manifest.json">overlap_manifest.json</a>' if has_overlap_manifest else "")
    )

    built_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    rules = data["global_rules"]
    dims = data["dimensions_mm"]

    page = f"""<!DOCTYPE html>
<html lang="de">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Aare-Winterabzeichen (8°C–1°C) · Ink/Stitch Pipeline</title>
  <style>
    :root {{
      --bg: #f1f5f9;
      --surface: #ffffff;
      --text: #0f172a;
      --muted: #64748b;
      --border: #e2e8f0;
      --accent: #0f306c;
    }}
    * {{ box-sizing: border-box; }}
    html {{ scroll-behavior: smooth; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }}
    .hero {{
      background: linear-gradient(135deg, #0f306c 0%, #1a9acf 100%);
      color: #fff;
      padding: 2.5rem 1.5rem 2rem;
    }}
    .container {{
      max-width: 1240px;
      margin: 0 auto;
    }}
    .hero h1 {{
      margin: 0 0 0.4rem;
      font-size: clamp(1.6rem, 3vw, 2.3rem);
      letter-spacing: -0.02em;
    }}
    .hero p {{
      margin: 0 0 1.2rem;
      color: rgba(255,255,255,0.9);
      max-width: 72ch;
    }}
    .stats {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem;
    }}
    .stat {{
      background: rgba(255,255,255,0.14);
      border: 1px solid rgba(255,255,255,0.22);
      border-radius: 8px;
      padding: 0.45rem 0.85rem;
      font-size: 0.88rem;
    }}
    .quick-nav {{
      position: sticky;
      top: 0;
      z-index: 20;
      background: rgba(255,255,255,0.94);
      backdrop-filter: blur(8px);
      border-bottom: 1px solid var(--border);
      padding: 0.65rem 1.5rem;
    }}
    .quick-nav .inner {{
      max-width: 1240px;
      margin: 0 auto;
      display: flex;
      flex-wrap: wrap;
      gap: 0.45rem;
    }}
    .nav-chip {{
      display: inline-flex;
      align-items: center;
      gap: 0.4rem;
      padding: 0.3rem 0.7rem;
      border-radius: 999px;
      background: #f8fafc;
      border: 1px solid var(--border);
      color: var(--text);
      text-decoration: none;
      font-size: 0.83rem;
      font-weight: 500;
      transition: background 0.15s, border-color 0.15s;
    }}
    .nav-chip:hover {{
      background: #e0f2fe;
      border-color: #7dd3fc;
    }}
    .dot {{
      width: 10px;
      height: 10px;
      border-radius: 50%;
      border: 2px solid;
      display: inline-block;
    }}
    main {{
      max-width: 1240px;
      margin: 1.5rem auto 3rem;
      padding: 0 1.5rem;
      display: grid;
      gap: 1.5rem;
    }}
    .badge-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 1.25rem;
      box-shadow: 0 1px 3px rgba(15,23,42,0.05);
      scroll-margin-top: 4rem;
    }}
    .card-head {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: flex-start;
      gap: 0.85rem;
      margin-bottom: 1rem;
    }}
    .card-title-group {{
      display: flex;
      align-items: center;
      gap: 0.85rem;
    }}
    .temp-pill {{
      font-weight: 800;
      font-size: 1.05rem;
      padding: 0.45rem 0.75rem;
      border-radius: 10px;
      border: 3px solid;
      white-space: nowrap;
    }}
    .card-head h2 {{
      margin: 0;
      font-size: 1.25rem;
    }}
    .card-sub {{
      margin: 0.15rem 0 0;
      color: var(--muted);
      font-size: 0.9rem;
    }}
    .meta-pills {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.45rem;
      align-items: center;
    }}
    .color-chip, .engine-pill {{
      display: inline-flex;
      align-items: center;
      gap: 0.35rem;
      font-size: 0.78rem;
      padding: 0.25rem 0.6rem;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: #f8fafc;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }}
    .badge-native {{
      background: #dcfce7;
      border-color: #86efac;
      color: #166534;
    }}
    .badge-fallback {{
      background: #fef9c3;
      border-color: #fde047;
      color: #854d0e;
    }}
    .swatch {{
      width: 11px;
      height: 11px;
      border-radius: 3px;
      display: inline-block;
      border: 1px solid rgba(0,0,0,0.2);
      vertical-align: middle;
      margin-right: 0.25rem;
    }}
    .compare-grid {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 1rem;
    }}
    .compare-item {{
      margin: 0;
      border: 1px solid var(--border);
      border-radius: 10px;
      overflow: hidden;
      background: #fff;
      display: flex;
      flex-direction: column;
    }}
    .middle-stack {{
      display: flex;
      flex-direction: column;
      gap: 0.75rem;
      min-height: 0;
    }}
    .middle-stack .compare-item {{
      flex: 1 1 0;
      min-height: 0;
    }}
    .img-wrap {{
      flex: 1;
      aspect-ratio: 4 / 3;
      background: #fff;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 0.5rem;
      min-height: 0;
    }}
    .img-wrap-compact {{
      aspect-ratio: auto;
      padding: 0.35rem;
      min-height: 140px;
    }}
    .img-wrap img {{
      width: 100%;
      height: 100%;
      max-width: 100%;
      max-height: 100%;
      object-fit: contain;
      display: block;
    }}
    @media (max-width: 900px) {{
      .compare-grid {{
        grid-template-columns: 1fr;
      }}
      .middle-stack .compare-item {{
        flex: 0 0 auto;
      }}
      .img-wrap,
      .img-wrap-compact {{
        aspect-ratio: 4 / 3;
        min-height: 220px;
        width: 100%;
      }}
      .img-wrap img {{
        height: auto;
        max-height: 360px;
      }}
      main {{
        padding: 0 0.75rem;
      }}
      .badge-card {{
        padding: 0.9rem;
      }}
    }}
    figcaption {{
      padding: 0.55rem 0.75rem;
      border-top: 1px solid var(--border);
      background: #f8fafc;
      font-size: 0.85rem;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.45rem;
    }}
    .step-num {{
      min-width: 22px;
      height: 20px;
      padding: 0 5px;
      border-radius: 999px;
      background: var(--accent);
      color: #fff;
      font-size: 0.72rem;
      font-weight: 700;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
    }}
    .muted {{ color: var(--muted); }}
    .photoreal-section {{
      margin-top: 1.15rem;
      padding-top: 1rem;
      border-top: 1px solid var(--border);
    }}
    .photoreal-head {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: flex-start;
      gap: 0.65rem;
      margin-bottom: 0.85rem;
    }}
    .photoreal-head h3 {{
      margin: 0;
      font-size: 1.02rem;
      color: var(--text);
    }}
    .photoreal-sub {{
      margin: 0.15rem 0 0;
      font-size: 0.84rem;
    }}
    .badge-photoreal {{
      background: #e0f2fe;
      border-color: #7dd3fc;
      color: #0369a1;
      text-decoration: none;
    }}
    .badge-photoreal:hover {{
      background: #bae6fd;
    }}
    .analysis-grid {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 0.95rem;
      margin-bottom: 1rem;
    }}
    .analysis-card {{
      margin: 0;
      border: 1px solid var(--border);
      border-radius: 12px;
      overflow: hidden;
      background: #fff;
      display: flex;
      flex-direction: column;
    }}
    .analysis-img-link {{
      display: flex;
      align-items: center;
      justify-content: center;
      background: #0b1526;
      aspect-ratio: 1 / 1;
      overflow: hidden;
    }}
    .analysis-img-link img {{
      width: 100%;
      height: 100%;
      object-fit: contain;
      display: block;
    }}
    .analysis-caption {{
      flex: 1;
      display: flex;
      flex-direction: column;
      align-items: flex-start;
      gap: 0.35rem;
      padding: 0.7rem 0.85rem;
      border-top: 1px solid var(--border);
      background: #f8fafc;
      font-size: 0.83rem;
    }}
    .analysis-caption-head {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.5rem;
      width: 100%;
    }}
    .btn-sm {{
      padding: 0.22rem 0.58rem;
      font-size: 0.76rem;
    }}
    @media (max-width: 780px) {{
      .analysis-grid {{
        grid-template-columns: 1fr;
      }}
    }}
    .photoreal-grid {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 0.85rem;
    }}
    .photoreal-card {{
      margin: 0;
      border: 1px solid var(--border);
      border-radius: 10px;
      overflow: hidden;
      background: #fff;
      display: flex;
      flex-direction: column;
      transition: transform 0.15s ease, box-shadow 0.15s ease;
    }}
    .photoreal-card:hover {{
      transform: translateY(-2px);
      box-shadow: 0 6px 18px rgba(15,23,42,0.08);
    }}
    .photoreal-img-link {{
      display: block;
      background: #0b1930;
      aspect-ratio: 1 / 1;
      overflow: hidden;
    }}
    .photoreal-img-link img {{
      width: 100%;
      height: 100%;
      object-fit: cover;
      display: block;
    }}
    .photoreal-caption {{
      flex: 1;
      display: flex;
      flex-direction: column;
      align-items: flex-start;
      gap: 0.3rem;
      padding: 0.65rem 0.75rem;
      border-top: 1px solid var(--border);
      background: #f8fafc;
      font-size: 0.82rem;
    }}
    .photoreal-caption-head {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.35rem;
      width: 100%;
    }}
    .light-pill {{
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.7rem;
      padding: 0.15rem 0.45rem;
      border-radius: 999px;
      background: #e2e8f0;
      color: #1e293b;
      white-space: nowrap;
    }}
    .photoreal-desc {{
      font-size: 0.78rem;
      line-height: 1.4;
    }}
    @media (max-width: 1000px) {{
      .photoreal-grid {{
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }}
    }}
    @media (max-width: 600px) {{
      .photoreal-grid {{
        grid-template-columns: 1fr;
      }}
    }}
    .card-actions {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
      margin-top: 0.9rem;
    }}
    .btn {{
      display: inline-block;
      padding: 0.4rem 0.8rem;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: #f8fafc;
      color: var(--text);
      text-decoration: none;
      font-size: 0.84rem;
      font-weight: 500;
    }}
    .btn:hover {{ background: #e2e8f0; }}
    .btn-primary {{
      background: #0f306c;
      color: #fff;
      border-color: #0f306c;
    }}
    .btn-primary:hover {{ background: #1e40af; }}
    .steps-details {{
      margin-top: 0.9rem;
      border-top: 1px solid var(--border);
      padding-top: 0.75rem;
    }}
    .steps-details summary {{
      cursor: pointer;
      font-weight: 600;
      font-size: 0.9rem;
      color: var(--accent);
    }}
    .table-wrap {{
      overflow-x: auto;
      margin-top: 0.65rem;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 0.84rem;
    }}
    th, td {{
      text-align: left;
      padding: 0.45rem 0.6rem;
      border-bottom: 1px solid var(--border);
      vertical-align: top;
    }}
    th {{
      background: #f8fafc;
      font-weight: 600;
      color: #334155;
    }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
    .center {{ text-align: center; }}
    footer {{
      text-align: center;
      color: var(--muted);
      font-size: 0.82rem;
      padding: 1.5rem;
      border-top: 1px solid var(--border);
      background: #fff;
    }}
  </style>
</head>
<body>
  <header class="hero">
    <div class="container">
      <h1>Aare-Winterabzeichen (8°C–1°C)</h1>
      <p>Automatisch aus Ink/Stitch-SVG-Dateien gerenderte Übersicht aller 8 Abzeichen: vom KI-Originalbild über die abgeleitete Zonierung bis zum fertigen Stickresultat.</p>
      <div class="stats">
        <div class="stat"><strong>{len(badges)}</strong> Abzeichen</div>
        <div class="stat"><strong>{dims['diamond_side']:.0f} × {dims['diamond_side']:.0f} mm</strong> Raute (R {dims['corner_radius']:.1f} mm)</div>
        <div class="stat"><strong>{rules['color_changes_per_patch']}</strong> Farbwechsel / Patch</div>
        <div class="stat"><strong>{native_count}/{len(badges)}</strong> Ink/Stitch-Render</div>
        <div class="stat"><strong>{dst_count}</strong> DST-Dateien</div>
        <div class="stat"><strong>{pes_count}</strong> PES-Dateien (PE100)</div>
        {photoreal_stat}
      </div>
    </div>
  </header>

  <nav class="quick-nav" aria-label="Abzeichen-Navigation">
    <div class="inner">
      {''.join(nav_links)}
    </div>
  </nav>

  <main>
    {''.join(cards_html)}
  </main>

  <footer>
    Generiert am {built_at} · Build: <code>{html.escape(args.version)}</code> · Quelle: <a href="Abzeichen.md">Abzeichen.md</a> · <a href="render_manifest.json">render_manifest.json</a>{photoreal_footer}
  </footer>
</body>
</html>
"""
    (out_dir / "index.html").write_text(page, encoding="utf-8")
    print(
        f"[site] Built {out_dir / 'index.html'} "
        f"({len(badges)} badges, native={native_count}, dst={dst_count}, pes={pes_count}, photoreal_views={photoreal_view_count})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
