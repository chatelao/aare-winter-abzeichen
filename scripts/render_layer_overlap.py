#!/usr/bin/env python3
"""Render a discrete stitch-layer overlap map from compiled DST files using
pyembroidery + OpenCV pass-flushing rasterization.

Counts how many thread layers are stacked on top of each other at every (x, y)
position of a badge by accumulating continuous stitch runs into a per-pass mask
and flushing the pass whenever consecutive segments re-cover already-stitched
area (e.g. underlay -> top fill, zigzag underlay -> satin top, lockstitch passes).

Outputs:
  - build/photoreal/<slug>/layer_overlap.png
  - build/overlap_manifest.json
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "badges.json"
BUILD_DIR = ROOT / "build"
DST_DIR = BUILD_DIR / "dst"
OUT_DIR = BUILD_DIR / "photoreal"

# Discrete color table: (bucket_index, hex_label, (R, G, B), DE legend label)
LAYER_PALETTE: list[tuple[int, str, tuple[int, int, int], str]] = [
    (0, "#0b1526", (11, 21, 38), "0 (Twill)"),
    (1, "#0ea5e9", (14, 165, 233), "1 Lage"),
    (2, "#22c55e", (34, 197, 94), "2 Lagen (Soll)"),
    (3, "#facc15", (250, 204, 21), "3 Lagen"),
    (4, "#f97316", (249, 115, 22), "4 Lagen"),
    (5, "#dc2626", (220, 38, 38), "≥ 5 Lagen (kritisch)"),
]

PALETTE_RGB = np.array([entry[2] for entry in LAYER_PALETTE], dtype=np.uint8)


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def extract_stitch_runs(
    pattern,
    max_seg_mm: float = 6.0,
) -> tuple[np.ndarray, list[list[tuple[tuple[float, float], tuple[float, float]]]]]:
    """Return all STITCH points (N, 2) in mm and continuous stitch runs."""
    import pyembroidery

    pts: list[tuple[float, float]] = []
    runs: list[list[tuple[tuple[float, float], tuple[float, float]]]] = []
    cur_run: list[tuple[tuple[float, float], tuple[float, float]]] = []
    prev: tuple[float, float] | None = None

    def flush_run() -> None:
        nonlocal cur_run
        if cur_run:
            runs.append(cur_run)
            cur_run = []

    for x, y, cmd in pattern.stitches:
        cmd_masked = cmd & pyembroidery.COMMAND_MASK
        px, py = x * 0.1, y * 0.1  # DST units are 0.1 mm
        if cmd_masked == pyembroidery.STITCH:
            cur = (px, py)
            pts.append(cur)
            if prev is not None:
                seg_len = math.hypot(cur[0] - prev[0], cur[1] - prev[1])
                if seg_len > max_seg_mm:
                    flush_run()
                elif seg_len > 1e-4:
                    cur_run.append((prev, cur))
            prev = cur
        elif cmd_masked in (
            pyembroidery.JUMP,
            pyembroidery.TRIM,
            pyembroidery.COLOR_CHANGE,
            pyembroidery.STOP,
            pyembroidery.END,
        ):
            flush_run()
            prev = None

    flush_run()
    if not pts:
        return np.zeros((0, 2), dtype=np.float64), runs
    return np.asarray(pts, dtype=np.float64), runs


def trim_segment_mm(
    p0: tuple[float, float],
    p1: tuple[float, float],
    trim_mm: float = 0.12,
    min_len_for_trim: float = 0.35,
) -> tuple[tuple[float, float], tuple[float, float]]:
    """Trim both ends slightly so shared needle-drop vertices do not double-count."""
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    seg_len = math.hypot(dx, dy)
    if seg_len <= min_len_for_trim:
        return p0, p1
    ux, uy = dx / seg_len, dy / seg_len
    return (p0[0] + ux * trim_mm, p0[1] + uy * trim_mm), (p1[0] - ux * trim_mm, p1[1] - uy * trim_mm)


def downsample_max_pool(layer_map: np.ndarray, out_w: int, out_h: int) -> np.ndarray:
    """Area-preserving max-pooling resize so high-stack hotspots (>=4) never blur away."""
    src_h, src_w = layer_map.shape
    if src_w == out_w and src_h == out_h:
        return layer_map.copy()

    # Fast exact-bin max pooling via numpy reduction on index boundaries
    x_edges = np.linspace(0, src_w, out_w + 1).astype(np.int32)
    y_edges = np.linspace(0, src_h, out_h + 1).astype(np.int32)
    x_edges[-1] = src_w
    y_edges[-1] = src_h

    # Ensure strictly increasing edges when upscaling
    x_starts = np.minimum(x_edges[:-1], src_w - 1)
    x_ends = np.maximum(x_edges[1:], x_starts + 1)
    y_starts = np.minimum(y_edges[:-1], src_h - 1)
    y_ends = np.maximum(y_edges[1:], y_starts + 1)

    # First pool along X using reduceat where contiguous, fallback for tiny diffs
    pooled_x = np.zeros((src_h, out_w), dtype=layer_map.dtype)
    if np.all(x_ends[:-1] == x_starts[1:]):
        pooled_x = np.maximum.reduceat(layer_map, x_starts, axis=1)
    else:
        for i in range(out_w):
            pooled_x[:, i] = layer_map[:, x_starts[i] : x_ends[i]].max(axis=1)

    if np.all(y_ends[:-1] == y_starts[1:]):
        pooled = np.maximum.reduceat(pooled_x, y_starts, axis=0)
    else:
        pooled = np.zeros((out_h, out_w), dtype=layer_map.dtype)
        for j in range(out_h):
            pooled[j, :] = pooled_x[y_starts[j] : y_ends[j], :].max(axis=0)

    return pooled


def compute_layer_map(
    pts: np.ndarray,
    runs: list[list[tuple[tuple[float, float], tuple[float, float]]]],
    *,
    padding_mm: float = 3.5,
    px_per_mm: float = 20.0,
    thread_width_mm: float = 0.26,
    overlap_ratio_thresh: float = 0.45,
    consecutive_overlap_thresh: int = 3,
    prev_excl_radius_mm: float = 0.35,
) -> tuple[np.ndarray, tuple[float, float, float, float]]:
    """Build physical-scale uint16 layer count grid using pass-flushing accumulation."""
    min_x, min_y = pts.min(axis=0)
    max_x, max_y = pts.max(axis=0)
    span_x = max(1.0, (max_x - min_x) + 2.0 * padding_mm)
    span_y = max(1.0, (max_y - min_y) + 2.0 * padding_mm)

    grid_w = max(16, int(round(span_x * px_per_mm)))
    grid_h = max(16, int(round(span_y * px_per_mm)))

    layer_map = np.zeros((grid_h, grid_w), dtype=np.uint16)
    pass_mask = np.zeros((grid_h, grid_w), dtype=np.uint8)
    close_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))

    thickness = max(1, int(round(thread_width_mm * px_per_mm)))
    excl_rad_px = max(1, int(round(prev_excl_radius_mm * px_per_mm)))

    def to_grid(p: tuple[float, float]) -> tuple[int, int]:
        return (
            int(round((p[0] - min_x + padding_mm) * px_per_mm)),
            int(round((p[1] - min_y + padding_mm) * px_per_mm)),
        )

    def flush_pass() -> None:
        if not np.any(pass_mask):
            return
        # Bridge microscopic 0.05–0.10 mm gaps inside a single Tatami fill pass
        closed = cv2.morphologyEx(pass_mask, cv2.MORPH_CLOSE, close_kernel)
        layer_map[closed > 0] += 1
        pass_mask.fill(0)

    for run in runs:
        consec_overlaps = 0
        for p0, p1 in run:
            tp0, tp1 = trim_segment_mm(p0, p1)
            gp0 = to_grid(tp0)
            gp1 = to_grid(tp1)
            raw_prev = to_grid(p0)

            # Local ROI around segment to check overlap fast without allocating full-frame buffers
            pad = thickness + excl_rad_px + 2
            x0 = max(0, min(gp0[0], gp1[0]) - pad)
            x1 = min(grid_w, max(gp0[0], gp1[0]) + pad + 1)
            y0 = max(0, min(gp0[1], gp1[1]) - pad)
            y1 = min(grid_h, max(gp0[1], gp1[1]) + pad + 1)

            if x1 <= x0 or y1 <= y0:
                continue

            roi_w = x1 - x0
            roi_h = y1 - y0
            seg_roi = np.zeros((roi_h, roi_w), dtype=np.uint8)
            lp0 = (gp0[0] - x0, gp0[1] - y0)
            lp1 = (gp1[0] - x0, gp1[1] - y0)
            cv2.line(seg_roi, lp0, lp1, 1, thickness=thickness, lineType=cv2.LINE_AA)

            # Exclude small neighborhood around previous stitch endpoint for overlap check
            check_mask = seg_roi.copy()
            cv2.circle(
                check_mask,
                (raw_prev[0] - x0, raw_prev[1] - y0),
                excl_rad_px,
                0,
                thickness=cv2.FILLED,
            )

            check_pixels = int(np.count_nonzero(check_mask))
            is_overlapping = False
            if check_pixels > 0:
                pass_roi = pass_mask[y0:y1, x0:x1]
                overlap_pixels = int(np.count_nonzero((check_mask > 0) & (pass_roi > 0)))
                if (overlap_pixels / check_pixels) > overlap_ratio_thresh:
                    is_overlapping = True

            if is_overlapping:
                consec_overlaps += 1
            else:
                consec_overlaps = 0

            if consec_overlaps >= consecutive_overlap_thresh:
                flush_pass()
                consec_overlaps = 0

            # Draw trimmed segment into current pass mask
            pass_roi = pass_mask[y0:y1, x0:x1]
            pass_roi[seg_roi > 0] = 1

        flush_pass()

    return layer_map, (float(min_x), float(min_y), float(span_x), float(span_y))


def render_badge_overlap(
    dst_path: Path,
    out_png: Path,
    title: str,
    width: int = 1100,
    padding_mm: float = 3.5,
    thread_width_mm: float = 0.26,
    px_per_mm: float = 20.0,
) -> dict:
    import pyembroidery

    pattern = pyembroidery.read(str(dst_path))
    pts, runs = extract_stitch_runs(pattern)
    if len(pts) < 2:
        raise ValueError(f"Not enough STITCH points in {dst_path}: {len(pts)}")

    layer_map, (min_x, min_y, span_x, span_y) = compute_layer_map(
        pts,
        runs,
        padding_mm=padding_mm,
        px_per_mm=px_per_mm,
        thread_width_mm=thread_width_mm,
    )

    # Compute statistics over full physical-scale grid
    stitched_vals = layer_map[layer_map > 0]
    n_stitched = int(stitched_vals.size)
    max_layers = int(stitched_vals.max()) if n_stitched else 0
    mean_layers = float(stitched_vals.mean()) if n_stitched else 0.0

    if n_stitched > 0:
        pct_1 = 100.0 * float(np.sum(stitched_vals == 1)) / n_stitched
        pct_2 = 100.0 * float(np.sum(stitched_vals == 2)) / n_stitched
        pct_3 = 100.0 * float(np.sum(stitched_vals == 3)) / n_stitched
        pct_4 = 100.0 * float(np.sum(stitched_vals == 4)) / n_stitched
        pct_5p = 100.0 * float(np.sum(stitched_vals >= 5)) / n_stitched
    else:
        pct_1 = pct_2 = pct_3 = pct_4 = pct_5p = 0.0

    stats = {
        "stitch_count": int(len(pts)),
        "max_layers": max_layers,
        "mean_layers": round(mean_layers, 2),
        "pct_by_layer": {
            "1": round(pct_1, 1),
            "2": round(pct_2, 1),
            "3": round(pct_3, 1),
            "4": round(pct_4, 1),
            "5+": round(pct_5p, 1),
        },
        "ge_4_pct": round(pct_4 + pct_5p, 1),
    }

    # Layout geometry (matching render_density_heatmap.py)
    header_h = 74
    footer_h = 112
    plot_w = width
    scale = plot_w / span_x
    plot_h = int(round(span_y * scale))
    img_h = header_h + plot_h + footer_h

    # Downsample with max-pooling so high-stack hotspots remain visible
    pooled = downsample_max_pool(layer_map, plot_w, plot_h)
    buckets = np.clip(pooled, 0, len(LAYER_PALETTE) - 1)
    plot_rgb = PALETTE_RGB[buckets]

    bg_color = LAYER_PALETTE[0][2]
    img = Image.new("RGB", (width, img_h), bg_color)
    img.paste(Image.fromarray(plot_rgb, mode="RGB"), (0, header_h))
    draw = ImageDraw.Draw(img, "RGBA")

    # Faint stitch-path overlay for spatial orientation
    def to_px(x_mm: float, y_mm: float) -> tuple[float, float]:
        return (
            (x_mm - min_x + padding_mm) * scale,
            header_h + (y_mm - min_y + padding_mm) * scale,
        )

    for run in runs:
        for p0, p1 in run:
            draw.line([to_px(*p0), to_px(*p1)], fill=(255, 255, 255, 22), width=1)

    # Header
    font_title = load_font(26, bold=True)
    font_sub = load_font(16, bold=False)
    font_legend = load_font(14, bold=True)
    font_stats = load_font(13, bold=True)

    draw.rectangle((0, 0, width, header_h), fill=(15, 29, 52, 255))
    draw.line((0, header_h, width, header_h), fill=(51, 65, 85, 255), width=1)
    draw.text((28, 14), f"Stichlagen-Überlappung · {title}", fill=(241, 245, 249), font=font_title)
    tw_str = f"{thread_width_mm:.2f}".replace(".", ",")
    draw.text(
        (28, 46),
        f"pyembroidery · Überlagerte Fadenlagen pro Position (Fadenbreite {tw_str} mm)",
        fill=(148, 163, 184),
        font=font_sub,
    )

    # Footer with discrete 6-swatch segmented legend bar
    fy0 = header_h + plot_h
    draw.rectangle((0, fy0, width, img_h), fill=(15, 29, 52, 255))
    draw.line((0, fy0, width, fy0), fill=(51, 65, 85, 255), width=1)

    bar_x0 = 28
    bar_w = width - 56
    bar_y0 = fy0 + 20
    bar_h = 26
    n_swatches = len(LAYER_PALETTE)
    seg_w = bar_w / n_swatches

    pct_labels = {
        0: "Twill",
        1: f"{pct_1:.1f}%",
        2: f"{pct_2:.1f}%",
        3: f"{pct_3:.1f}%",
        4: f"{pct_4:.1f}%",
        5: f"{pct_5p:.1f}%",
    }

    for i, (bidx, _hex, rgb, lbl) in enumerate(LAYER_PALETTE):
        sx0 = bar_x0 + int(round(i * seg_w))
        sx1 = bar_x0 + int(round((i + 1) * seg_w))
        draw.rectangle((sx0, bar_y0, sx1, bar_y0 + bar_h), fill=(*rgb, 255), outline=(148, 163, 184, 170), width=1)

        # Put bucket percentage centered inside swatch (dark text on bright yellow/green)
        pct_txt = pct_labels[bidx]
        pb = draw.textbbox((0, 0), pct_txt, font=font_legend)
        pw = pb[2] - pb[0]
        ph = pb[3] - pb[1]
        txt_col = (15, 23, 42, 255) if bidx in (2, 3) else (248, 250, 252, 255)
        draw.text(
            (sx0 + (sx1 - sx0 - pw) // 2, bar_y0 + (bar_h - ph) // 2 - 1),
            pct_txt,
            fill=txt_col,
            font=font_legend,
        )

        # Bucket name centered below swatch
        lb = draw.textbbox((0, 0), lbl, font=load_font(13, bold=False))
        lw = lb[2] - lb[0]
        draw.text(
            (sx0 + (sx1 - sx0 - lw) // 2, bar_y0 + bar_h + 7),
            lbl,
            fill=(226, 232, 240, 255),
            font=load_font(13, bold=False),
        )

    # Centered stats line
    stats_text = (
        f"Max: {max_layers} Lagen  |  "
        f"Ø (bestickt): {mean_layers:.2f}  |  "
        f"1 Lage: {pct_1:.1f}%  |  "
        f"2 Lagen: {pct_2:.1f}%  |  "
        f"3 Lagen: {pct_3:.1f}%  |  "
        f"≥4 Lagen: {stats['ge_4_pct']:.1f}%"
    )
    sb = draw.textbbox((0, 0), stats_text, font=font_stats)
    sw = sb[2] - sb[0]
    sx = max(20, (width - sw) // 2)
    draw.text((sx, fy0 + 81), stats_text, fill=(203, 213, 225), font=font_stats)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png, "PNG", optimize=True)
    return {
        **stats,
        "file": str(out_png.relative_to(BUILD_DIR)),
        "size_px": [img.size[0], img.size[1]],
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Render stitch-layer overlap maps via pyembroidery + pass-flushing rasterizer."
    )
    parser.add_argument("--badges", default="", help="Comma-separated badge slugs (default: all)")
    parser.add_argument("--width", type=int, default=1100, help="Output PNG width in px")
    parser.add_argument("--thread-width-mm", type=float, default=0.26, help="Assumed thread width in mm")
    args = parser.parse_args()

    try:
        import pyembroidery  # noqa: F401
    except ImportError as exc:
        print(f"[ERROR] Missing dependency (pyembroidery): {exc}", file=sys.stderr)
        return 2

    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    selected = [s.strip() for s in args.badges.split(",") if s.strip()]
    badges = [b for b in data["badges"] if not selected or b["slug"] in selected]
    if not badges:
        print(f"[ERROR] No matching badges for --badges={args.badges!r}", file=sys.stderr)
        return 1

    manifest: dict = {
        "engine": "pyembroidery + pass-flushing rasterizer",
        "thread_width_mm": args.thread_width_mm,
        "badges": {},
    }

    for badge in badges:
        slug = badge["slug"]
        dst_path = DST_DIR / f"{slug}.dst"
        if not dst_path.is_file():
            print(f"[ERROR] Missing compiled DST file: {dst_path}", file=sys.stderr)
            return 3
        out_png = OUT_DIR / slug / "layer_overlap.png"
        info = render_badge_overlap(
            dst_path,
            out_png,
            badge["title"],
            width=args.width,
            thread_width_mm=args.thread_width_mm,
        )
        manifest["badges"][slug] = info
        p = info["pct_by_layer"]
        print(
            f"[overlap] {slug}: max={info['max_layers']}, mean={info['mean_layers']:.2f}, "
            f"1L={p['1']:.1f}%, 2L={p['2']:.1f}%, 3L={p['3']:.1f}%, "
            f"≥4L={info['ge_4_pct']:.1f}% -> {out_png.relative_to(ROOT)}"
        )

    manifest_path = BUILD_DIR / "overlap_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"[overlap] Done -> {manifest_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
