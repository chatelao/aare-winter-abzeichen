#!/usr/bin/env python3
"""Generate a stitch-density heatmap from compiled DST files using
pyembroidery + SciPy cKDTree.

Color mapping for nearest-neighbor needle-drop distance d (in mm):
  - d >= 0.50 mm : green  (#16a34a)  — safe spacing
  - d == 0.32 mm : yellow (#eab308)  — getting tight
  - d == 0.16 mm : red    (#dc2626)  — tight / risk of build-up
  - d == 0.00 mm : deep red (#7f1d1d) — duplicate / needle-break hotspot

Points are sorted descending by distance so the tightest (deep red) hotspots
are always drawn on top and never hidden beneath safe green points.

Outputs:
  - build/photoreal/<slug>/density_heatmap.png
  - build/density_manifest.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "badges.json"
BUILD_DIR = ROOT / "build"
DST_DIR = BUILD_DIR / "dst"
OUT_DIR = BUILD_DIR / "photoreal"

MAX_MM = 0.50

# Color stops: (distance_mm, (R, G, B))
COLOR_STOPS: list[tuple[float, tuple[int, int, int]]] = [
    (0.00, (127, 17, 17)),   # deep red
    (0.14, (220, 38, 38)),   # red
    (0.28, (249, 115, 22)),  # orange
    (0.39, (250, 204, 21)),  # yellow
    (0.50, (22, 163, 74)),   # green
]


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def distance_to_rgb(d_mm: np.ndarray) -> np.ndarray:
    """Vectorized piecewise-linear color ramp from 0.0 mm (deep red) to >=0.5 mm (green)."""
    stops_x = np.array([s[0] for s in COLOR_STOPS], dtype=np.float32)
    stops_rgb = np.array([s[1] for s in COLOR_STOPS], dtype=np.float32)
    clamped = np.clip(d_mm, 0.0, MAX_MM)
    out = np.empty((len(clamped), 3), dtype=np.uint8)
    for ch in range(3):
        out[:, ch] = np.clip(np.interp(clamped, stops_x, stops_rgb[:, ch]), 0, 255).astype(np.uint8)
    return out


def extract_stitch_points_and_segments(pattern) -> tuple[np.ndarray, list[tuple[tuple[float, float], tuple[float, float]]]]:
    """Return needle-drop points in mm (N, 2) and continuous stitch segments."""
    import pyembroidery

    pts: list[tuple[float, float]] = []
    segs: list[tuple[tuple[float, float], tuple[float, float]]] = []
    prev: tuple[float, float] | None = None

    for x, y, cmd in pattern.stitches:
        cmd_masked = cmd & pyembroidery.COMMAND_MASK
        px, py = x * 0.1, y * 0.1  # DST units are 0.1 mm
        if cmd_masked == pyembroidery.STITCH:
            cur = (px, py)
            pts.append(cur)
            if prev is not None:
                segs.append((prev, cur))
            prev = cur
        elif cmd_masked in (
            pyembroidery.JUMP,
            pyembroidery.TRIM,
            pyembroidery.COLOR_CHANGE,
            pyembroidery.STOP,
            pyembroidery.END,
        ):
            prev = None

    if not pts:
        return np.zeros((0, 2), dtype=np.float64), segs
    return np.asarray(pts, dtype=np.float64), segs


def render_badge_heatmap(
    dst_path: Path,
    out_png: Path,
    title: str,
    width: int = 1100,
    padding_mm: float = 3.5,
) -> dict:
    import pyembroidery
    from scipy.spatial import cKDTree

    pattern = pyembroidery.read(str(dst_path))
    pts, segs = extract_stitch_points_and_segments(pattern)
    if len(pts) < 2:
        raise ValueError(f"Not enough STITCH points in {dst_path}: {len(pts)}")

    tree = cKDTree(pts)
    dists, _ = tree.query(pts, k=2)
    nn_mm = dists[:, 1]  # nearest *other* stitch point in mm

    # Summary statistics
    n_total = len(pts)
    n_lt_05 = int(np.sum(nn_mm < 0.50))
    n_lt_025 = int(np.sum(nn_mm < 0.25))
    n_lt_010 = int(np.sum(nn_mm < 0.10))
    n_dup = int(np.sum(nn_mm < 0.01))
    stats = {
        "stitch_count": n_total,
        "min_mm": round(float(nn_mm.min()), 4),
        "p05_mm": round(float(np.percentile(nn_mm, 5)), 3),
        "median_mm": round(float(np.median(nn_mm)), 3),
        "max_mm": round(float(nn_mm.max()), 3),
        "lt_0_50_mm": n_lt_05,
        "lt_0_50_pct": round(100.0 * n_lt_05 / n_total, 1),
        "lt_0_25_mm": n_lt_025,
        "lt_0_25_pct": round(100.0 * n_lt_025 / n_total, 1),
        "lt_0_10_mm": n_lt_010,
        "duplicates_lt_0_01_mm": n_dup,
    }

    # Layout geometry
    min_x, min_y = pts.min(axis=0)
    max_x, max_y = pts.max(axis=0)
    span_x = max(1.0, (max_x - min_x) + 2 * padding_mm)
    span_y = max(1.0, (max_y - min_y) + 2 * padding_mm)

    header_h = 74
    footer_h = 112
    plot_w = width
    scale = plot_w / span_x
    plot_h = int(round(span_y * scale))
    img_h = header_h + plot_h + footer_h

    def to_px(x_mm: float, y_mm: float) -> tuple[float, float]:
        return (
            (x_mm - min_x + padding_mm) * scale,
            header_h + (y_mm - min_y + padding_mm) * scale,
        )

    bg_color = (11, 21, 38)  # dark navy background for strong red/green contrast
    img = Image.new("RGB", (width, img_h), bg_color)
    draw = ImageDraw.Draw(img, "RGBA")

    # Subtle stitch thread lines for spatial context
    for p0, p1 in segs:
        draw.line([to_px(*p0), to_px(*p1)], fill=(148, 163, 184, 48), width=1)

    # Sort descending so tighter/redder hotspots draw on top of green points
    colors = distance_to_rgb(nn_mm)
    order = np.argsort(-nn_mm)

    for idx in order:
        d = float(nn_mm[idx])
        px, py = to_px(float(pts[idx, 0]), float(pts[idx, 1]))
        r_rgb, g_rgb, b_rgb = int(colors[idx, 0]), int(colors[idx, 1]), int(colors[idx, 2])
        if d < 0.12:
            rad = 4.6
            alpha = 245
        elif d < 0.25:
            rad = 3.8
            alpha = 230
        elif d < 0.50:
            rad = 3.0
            alpha = 210
        else:
            rad = 2.4
            alpha = 185
        draw.ellipse((px - rad, py - rad, px + rad, py + rad), fill=(r_rgb, g_rgb, b_rgb, alpha))

    # Header
    font_title = load_font(26, bold=True)
    font_sub = load_font(16, bold=False)
    font_small = load_font(15, bold=False)
    font_small_bold = load_font(15, bold=True)

    draw.rectangle((0, 0, width, header_h), fill=(15, 29, 52, 255))
    draw.line((0, header_h, width, header_h), fill=(51, 65, 85, 255), width=1)
    draw.text((28, 14), f"Stichdichte-Heatmap · {title}", fill=(241, 245, 249), font=font_title)
    draw.text(
        (28, 46),
        f"pyembroidery + SciPy cKDTree · Nächster-Nachbar-Abstand (n = {n_total:,} Einstiche)".replace(",", "'"),
        fill=(148, 163, 184),
        font=font_sub,
    )

    # Footer with continuous colorbar legend & stats
    fy0 = header_h + plot_h
    draw.rectangle((0, fy0, width, img_h), fill=(15, 29, 52, 255))
    draw.line((0, fy0, width, fy0), fill=(51, 65, 85, 255), width=1)

    bar_x0, bar_w, bar_y0, bar_h = 28, width - 56, fy0 + 22, 22
    bar_vals = np.linspace(0.0, MAX_MM, bar_w, dtype=np.float32)
    bar_cols = distance_to_rgb(bar_vals)
    for i in range(bar_w):
        c = (int(bar_cols[i, 0]), int(bar_cols[i, 1]), int(bar_cols[i, 2]), 255)
        draw.line((bar_x0 + i, bar_y0, bar_x0 + i, bar_y0 + bar_h), fill=c)
    draw.rectangle((bar_x0, bar_y0, bar_x0 + bar_w, bar_y0 + bar_h), outline=(148, 163, 184, 180), width=1)

    # Colorbar ticks
    ticks = [
        (0.00, "0.00 mm (tiefrot)"),
        (0.125, "0.13 mm"),
        (0.25, "0.25 mm (kritisch)"),
        (0.375, "0.38 mm"),
        (0.50, "≥ 0.50 mm (grün)"),
    ]
    for val, label in ticks:
        tx = bar_x0 + int(round((val / MAX_MM) * bar_w))
        draw.line((tx, bar_y0 + bar_h, tx, bar_y0 + bar_h + 6), fill=(203, 213, 225, 255), width=1)
        bbox = draw.textbbox((0, 0), label, font=font_small)
        tw = bbox[2] - bbox[0]
        if val == 0.0:
            lx = tx
        elif val >= MAX_MM:
            lx = tx - tw
        else:
            lx = tx - tw // 2
        draw.text((lx, bar_y0 + bar_h + 8), label, fill=(226, 232, 240), font=font_small)

    # Stats line (centered, sized to stay comfortably within margins)
    font_stats = load_font(13, bold=True)
    stats_text = (
        f"Min: {stats['min_mm']:.2f} mm  |  "
        f"Median: {stats['median_mm']:.2f} mm  |  "
        f"< 0.50 mm: {stats['lt_0_50_mm']} ({stats['lt_0_50_pct']:.1f}%)  |  "
        f"< 0.25 mm: {stats['lt_0_25_mm']} ({stats['lt_0_25_pct']:.1f}%)  |  "
        f"Duplikate (< 0.01 mm): {stats['duplicates_lt_0_01_mm']}"
    )
    sb = draw.textbbox((0, 0), stats_text, font=font_stats)
    sw = sb[2] - sb[0]
    sx = max(20, (width - sw) // 2)
    draw.text((sx, fy0 + 79), stats_text, fill=(203, 213, 225), font=font_stats)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png, "PNG", optimize=True)
    return {
        **stats,
        "file": str(out_png.relative_to(BUILD_DIR)),
        "size_px": [img.size[0], img.size[1]],
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Render stitch-density heatmaps via pyembroidery + SciPy cKDTree."
    )
    parser.add_argument("--badges", default="", help="Comma-separated badge slugs (default: all)")
    parser.add_argument("--width", type=int, default=1100, help="Output PNG width in px")
    args = parser.parse_args()

    try:
        import pyembroidery  # noqa: F401
        from scipy.spatial import cKDTree  # noqa: F401
    except ImportError as exc:
        print(f"[ERROR] Missing dependency (pyembroidery/scipy): {exc}", file=sys.stderr)
        return 2

    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    selected = [s.strip() for s in args.badges.split(",") if s.strip()]
    badges = [b for b in data["badges"] if not selected or b["slug"] in selected]
    if not badges:
        print(f"[ERROR] No matching badges for --badges={args.badges!r}", file=sys.stderr)
        return 1

    manifest: dict = {
        "engine": "pyembroidery + scipy.spatial.cKDTree",
        "threshold_mm": MAX_MM,
        "badges": {},
    }

    for badge in badges:
        slug = badge["slug"]
        dst_path = DST_DIR / f"{slug}.dst"
        if not dst_path.is_file():
            print(f"[ERROR] Missing compiled DST file: {dst_path}", file=sys.stderr)
            return 3
        out_png = OUT_DIR / slug / "density_heatmap.png"
        info = render_badge_heatmap(dst_path, out_png, badge["title"], width=args.width)
        manifest["badges"][slug] = info
        print(
            f"[heatmap] {slug}: {info['stitch_count']} stitches, "
            f"min={info['min_mm']:.2f}mm, median={info['median_mm']:.2f}mm, "
            f"<0.50mm={info['lt_0_50_mm']} ({info['lt_0_50_pct']}%), "
            f"<0.25mm={info['lt_0_25_mm']} ({info['lt_0_25_pct']}%), "
            f"dups={info['duplicates_lt_0_01_mm']} -> {out_png.relative_to(ROOT)}"
        )

    manifest_path = BUILD_DIR / "density_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"[heatmap] Done -> {manifest_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
