#!/usr/bin/env python3
"""Generate improved multi-zone Ink/Stitch SVG and zoning SVG for the original 08-biber badge.

Applies all Ink/Stitch v3.3.0 embroidery learnings to the original cross-hatched beaver:
  - 50.0 x 50.0 mm diamond on dyed dark-navy twill fabric (#0F306C, ignore_object=True)
  - Single thread color (#36A9D2) -> 0 color changes per patch
  - Genuine 2.3 mm 2-Rail Satin Column merrowed-edge diamond border (fixes invalid stroke_method="zigzag")
  - Mathematically crisp 2-Rail Satin Columns for "8°C" with center_walk_underlay + trim_after (no bridge!)
  - Multi-zone Chaikin-smoothed separation of:
      * Body, head, paws & hind leg (-45° Tatami, inset underlay)
      * Cross-hatched paddle tail / Kelle (-20°, NO underlay so lattice holes stay razor-sharp & open)
      * 7 individual winter beanie cuff ribs (82°, NO underlay)
      * Winter beanie dome & pom-pom (0° horizontal fill, inset underlay)
      * 2 front teeth (90°, NO underlay)
"""

from __future__ import annotations

import html
import json
import math
from pathlib import Path

import cv2
import numpy as np

from generate_badge_svgs import (
    CANVAS_MM,
    CORNER_RADIUS_MM,
    DIAMOND_SIDE_MM,
    VIEW_HALF,
    hatch_pattern_def,
    rounded_diamond_path,
    segment_motif_mask,
)

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "badges.json"
BIBER_DIR = ROOT / "badges" / "08-biber"


def chaikin_smooth(pts: list[tuple[float, float]], iterations: int = 2) -> list[tuple[float, float]]:
    """Apply closed-loop Chaikin corner cutting to eliminate raster staircasing."""
    cur = list(pts)
    for _ in range(iterations):
        if len(cur) < 3:
            break
        nxt: list[tuple[float, float]] = []
        n = len(cur)
        for i in range(n):
            p0 = cur[i]
            p1 = cur[(i + 1) % n]
            nxt.append((0.75 * p0[0] + 0.25 * p1[0], 0.75 * p0[1] + 0.25 * p1[1]))
            nxt.append((0.25 * p0[0] + 0.75 * p1[0], 0.25 * p0[1] + 0.75 * p1[1]))
        cur = nxt
    return cur


def contour_to_smooth_d(contour: np.ndarray, to_mm, eps_px: float = 1.4, chaikin_iters: int = 2) -> str:
    peri = cv2.arcLength(contour, True)
    approx = cv2.approxPolyDP(contour, max(eps_px, 0.0016 * peri), True)
    if len(approx) < 3:
        return ""
    pts = [to_mm(float(p[0][0]), float(p[0][1])) for p in approx]
    pts = chaikin_smooth(pts, iterations=chaikin_iters)
    return "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in pts) + " Z"


def build_diamond_satin_border_d(
    side_mm: float = DIAMOND_SIDE_MM,
    radius_mm: float = CORNER_RADIUS_MM,
    width_mm: float = 2.3,
) -> str:
    """Build a closed 2-rail satin column (outer rail, inner rail, and 8 crossing rungs)."""
    outer_side = side_mm + width_mm * 0.45
    inner_side = side_mm - width_mm * 1.55
    outer_r = radius_mm + 0.4
    inner_r = max(0.8, radius_mm - 0.8)

    outer_d = rounded_diamond_path(outer_side, outer_r)
    inner_d = rounded_diamond_path(inner_side, inner_r)

    c = math.sqrt(0.5)
    h_out = outer_side / 2.0 + 0.6
    h_in = inner_side / 2.0 - 0.6

    def rot(x: float, y: float) -> tuple[float, float]:
        return (VIEW_HALF + (x - y) * c, VIEW_HALF + (x + y) * c)

    rung_pairs = [
        ((0, -h_out), (0, -h_in)),
        ((h_out, 0), (h_in, 0)),
        ((0, h_out), (0, h_in)),
        ((-h_out, 0), (-h_in, 0)),
        ((-h_out * 0.92, -h_out * 0.92), (-h_in * 0.85, -h_in * 0.85)),
        ((h_out * 0.92, -h_out * 0.92), (h_in * 0.85, -h_in * 0.85)),
        ((h_out * 0.92, h_out * 0.92), (h_in * 0.85, h_in * 0.85)),
        ((-h_out * 0.92, h_out * 0.92), (-h_in * 0.85, h_in * 0.85)),
    ]
    rungs = []
    for p0, p1 in rung_pairs:
        x0, y0 = rot(*p0)
        x1, y1 = rot(*p1)
        rungs.append(f"M {x0:.2f},{y0:.2f} L {x1:.2f},{y1:.2f}")

    return " ".join([outer_d, inner_d] + rungs)


def arc_satin_column_d(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    half_w: float,
    start_deg: float,
    end_deg: float,
    steps: int = 24,
    closed: bool = False,
) -> str:
    """Construct a clean 2-rail satin column along an elliptical arc (open or closed)."""
    outer_pts: list[tuple[float, float]] = []
    inner_pts: list[tuple[float, float]] = []
    count = steps if closed else steps + 1
    for i in range(count):
        t = i / steps
        ang = math.radians(start_deg + (end_deg - start_deg) * t)
        ca, sa = math.cos(ang), math.sin(ang)
        outer_pts.append((cx + (rx + half_w) * ca, cy + (ry + half_w) * sa))
        inner_pts.append((cx + max(0.25, rx - half_w) * ca, cy + max(0.25, ry - half_w) * sa))

    tail = " Z" if closed else ""
    d_out = "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in outer_pts) + tail
    d_in = "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in inner_pts) + tail

    rungs = []
    n_rungs = 4 if closed else 3
    for k in range(n_rungs):
        frac = (k + 0.5) / n_rungs if not closed else k / n_rungs
        ang = math.radians(start_deg + (end_deg - start_deg) * frac)
        ca, sa = math.cos(ang), math.sin(ang)
        x0, y0 = cx + (rx + half_w + 0.35) * ca, cy + (ry + half_w + 0.35) * sa
        x1, y1 = cx + max(0.05, rx - half_w - 0.35) * ca, cy + max(0.05, ry - half_w - 0.35) * sa
        rungs.append(f"M {x0:.2f},{y0:.2f} L {x1:.2f},{y1:.2f}")

    return " ".join([d_out, d_in] + rungs)


def build_temp_8c_satin_columns() -> list[tuple[str, str]]:
    """Mathematically crisp 2-rail satin columns for '8°C' matching original.png bbox."""
    # Aligned to original.png bbox: x in [29.8, 42.6], y in [12.7, 18.6]
    eight_top = arc_satin_column_d(cx=31.9, cy=14.3, rx=1.22, ry=1.10, half_w=0.56, start_deg=0, end_deg=360, steps=24, closed=True)
    eight_bot = arc_satin_column_d(cx=31.9, cy=16.9, rx=1.40, ry=1.28, half_w=0.58, start_deg=0, end_deg=360, steps=24, closed=True)
    degree = arc_satin_column_d(cx=35.8, cy=13.95, rx=0.78, ry=0.78, half_w=0.38, start_deg=0, end_deg=360, steps=20, closed=True)
    letter_c = arc_satin_column_d(cx=40.1, cy=15.6, rx=2.15, ry=2.35, half_w=0.58, start_deg=48, end_deg=312, steps=28, closed=False)

    return [
        ("08-biber_05_8_top", eight_top),
        ("08-biber_05_8_bot", eight_bot),
        ("08-biber_05_deg", degree),
        ("08-biber_05_C", letter_c),
    ]


def mask_to_svg_paths(mask: np.ndarray, to_mm, min_area: float = 35.0, eps_px: float = 1.4) -> list[str]:
    """Convert a binary mask into a list of smooth evenodd SVG paths (preserving holes)."""
    contours, hierarchy = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is None or len(contours) == 0:
        return []
    hier = hierarchy[0]
    paths: list[str] = []
    for i, cnt in enumerate(contours):
        if hier[i][3] != -1:
            continue
        if cv2.contourArea(cnt) < min_area:
            continue
        outer_d = contour_to_smooth_d(cnt, to_mm, eps_px=eps_px, chaikin_iters=2)
        if not outer_d:
            continue
        parts = [outer_d]
        child = hier[i][2]
        while child != -1:
            if cv2.contourArea(contours[child]) >= 18:
                hd = contour_to_smooth_d(contours[child], to_mm, eps_px=1.0, chaikin_iters=2)
                if hd:
                    parts.append(hd)
            child = hier[child][0]
        paths.append(" ".join(parts))
    return paths


def extract_biber_zones(badge: dict) -> dict[str, list[str]]:
    """Segment the original cross-hatched beaver into clean semantic embroidery zones."""
    img_bgr = cv2.imread(str(BIBER_DIR / "original.png"), cv2.IMREAD_COLOR)
    img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
    full_mask, _, meta = segment_motif_mask(img_rgb, badge)
    pcx, pcy, scale = meta["pcx"], meta["pcy"], meta["scale"]
    h, w = full_mask.shape[:2]

    def to_mm(px: float, py: float) -> tuple[float, float]:
        return VIEW_HALF + (px - pcx) * scale, VIEW_HALF + (py - pcy) * scale

    def to_px(x_mm: float, y_mm: float) -> tuple[int, int]:
        return int(round(pcx + (x_mm - VIEW_HALF) / scale)), int(round(pcy + (y_mm - VIEW_HALF) / scale))

    # Build a clean diagonal split line between the beaver's rump and the cross-hatched paddle tail
    # (in mm: separates tail right of x≈44.2..47.5 along the rump curve)
    tail_poly_mm = [
        (43.2, 51.5),
        (45.2, 46.8),
        (46.2, 41.5),
        (46.8, 35.0),
        (49.0, 28.0),
        (61.0, 28.0),
        (61.0, 52.0),
    ]
    tail_region = np.zeros((h, w), dtype=np.uint8)
    pts_px = np.array([to_px(x, y) for x, y in tail_poly_mm], dtype=np.int32)
    cv2.fillPoly(tail_region, [pts_px], 255)

    contours, hierarchy = cv2.findContours(full_mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    hier = hierarchy[0]

    body_mask = np.zeros((h, w), dtype=np.uint8)
    zones: dict[str, list[str]] = {
        "body": [],
        "tail": [],
        "beanie_dome": [],
        "beanie_cuff": [],
        "teeth": [],
    }

    for i, cnt in enumerate(contours):
        if hier[i][3] != -1:
            continue
        area = cv2.contourArea(cnt)
        if area < 35:
            continue

        x, y, bw, bh = cv2.boundingRect(cnt)
        x0, y0 = to_mm(x, y)
        x1, y1 = to_mm(x + bw, y + bh)
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0

        # Skip raster-traced '8°C' (replaced with exact 2-rail satin columns)
        if cy < 19.5 and 28.0 < cx < 44.5:
            continue

        # Build isolated mask for this component with its holes
        comp = np.zeros((h, w), dtype=np.uint8)
        cv2.drawContours(comp, [cnt], -1, 255, thickness=cv2.FILLED)
        child = hier[i][2]
        while child != -1:
            cv2.drawContours(comp, [contours[child]], -1, 0, thickness=cv2.FILLED)
            child = hier[child][0]

        if 20.0 <= cy < 26.2 and cx < 31.0 and area > 1200:
            zones["beanie_dome"].extend(mask_to_svg_paths(comp, to_mm, min_area=30, eps_px=1.2))
        elif 25.5 <= cy < 30.2 and cx < 31.5 and area < 900:
            zones["beanie_cuff"].extend(mask_to_svg_paths(comp, to_mm, min_area=30, eps_px=0.9))
        elif 34.0 <= cy < 37.5 and cx < 19.5 and area < 600:
            zones["teeth"].extend(mask_to_svg_paths(comp, to_mm, min_area=20, eps_px=0.9))
        else:
            # Accumulate body + tail components, then split cleanly by tail_region
            body_mask = cv2.bitwise_or(body_mask, comp)

    # Split body and cross-hatched paddle tail cleanly
    tail_mask = cv2.bitwise_and(body_mask, tail_region)
    rump_body_mask = cv2.bitwise_and(body_mask, cv2.bitwise_not(tail_region))

    zones["body"] = mask_to_svg_paths(rump_body_mask, to_mm, min_area=40, eps_px=1.3)
    zones["tail"] = mask_to_svg_paths(tail_mask, to_mm, min_area=40, eps_px=1.0)
    return zones


def build_abzeichen_svg(badge: dict, zones: dict[str, list[str]]) -> str:
    base_c = badge["base_color"]
    motif_c = badge["motif_color"]
    outer_d = rounded_diamond_path(DIAMOND_SIDE_MM, CORNER_RADIUS_MM)
    border_satin_d = build_diamond_satin_border_d(DIAMOND_SIDE_MM, CORNER_RADIUS_MM, width_mm=2.3)
    temp_cols = build_temp_8c_satin_columns()

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg"',
        '     xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"',
        '     xmlns:inkstitch="http://inkstitch.org/namespace"',
        f'     width="{CANVAS_MM:.1f}mm" height="{CANVAS_MM:.1f}mm"',
        f'     viewBox="0 0 {CANVAS_MM:.1f} {CANVAS_MM:.1f}">',
        f'  <title>{html.escape("Aare-Winterabzeichen " + badge["title"] + " (Ink/Stitch)")}</title>',
        f'  <desc>{html.escape(f"50,0 x 50,0 mm Raute auf dunkelblauem Twill ({base_c}), 0 Farbwechsel, 1 Garnfarbe ({motif_c}).")}</desc>',
        "  <metadata>",
        "    <inkstitch:inkstitch_svg_version>4</inkstitch:inkstitch_svg_version>",
        "  </metadata>",
        "",
        '  <!-- Referenz-Trägerstoff: Dunkelblauer Twill (nicht gestickt, maximale Kontrastbasis) -->',
        '  <g id="layer_00_twill_stoff" inkscape:groupmode="layer" inkscape:label="00 Twill-Trägerstoff (nicht gestickt)">',
        '    <path id="08-biber_00_twill"',
        f'          d="{outer_d}"',
        f'          style="fill:{base_c};stroke:none"',
        '          inkstitch:ignore_object="True" />',
        "  </g>",
        "",
        '  <!-- Zone 01: Biberkörper, Kopf & Pfoten (Tatami -45°, Underlay Inset für scharfe Voids) -->',
        '  <g id="layer_01_biber_koerper" inkscape:groupmode="layer" inkscape:label="01 Biberkörper &amp; Kopf">',
    ]

    for idx, d in enumerate(zones["body"], start=1):
        lines += [
            f'    <path id="08-biber_01_body_{idx}"',
            f'          d="{d}"',
            f'          style="fill:{motif_c};fill-rule:evenodd;stroke:none"',
            '          inkstitch:fill_method="auto_fill"',
            '          inkstitch:angle="-45"',
            '          inkstitch:row_spacing_mm="0.22"',
            '          inkstitch:pull_compensation_mm="0.06"',
            '          inkstitch:max_stitch_length_mm="4.50"',
            '          inkstitch:fill_underlay="True"',
            '          inkstitch:fill_underlay_angle="45"',
            '          inkstitch:fill_underlay_row_spacing_mm="1.10"',
            '          inkstitch:fill_underlay_inset_mm="0.45"',
            '          inkstitch:staggers="4"',
            '          inkstitch:trim_after="True" />',
        ]
    lines.append("  </g>")
    lines.append("")

    # Zone 02: 2 front teeth (no underlay so teeth stay separated & crisp)
    lines += [
        '  <!-- Zone 02: Nagezähne (ohne Underlay für scharfe Trennung) -->',
        '  <g id="layer_02_nagezaehne" inkscape:groupmode="layer" inkscape:label="02 Nagezähne">',
    ]
    for idx, d in enumerate(zones["teeth"], start=1):
        lines += [
            f'    <path id="08-biber_02_tooth_{idx}"',
            f'          d="{d}"',
            f'          style="fill:{motif_c};fill-rule:evenodd;stroke:none"',
            '          inkstitch:fill_method="auto_fill"',
            '          inkstitch:angle="90"',
            '          inkstitch:row_spacing_mm="0.22"',
            '          inkstitch:pull_compensation_mm="0.0"',
            '          inkstitch:fill_underlay="False"',
            '          inkstitch:trim_after="True" />',
        ]
    lines.append("  </g>")
    lines.append("")

    # Zone 03: Cross-hatched paddle tail (NO underlay, NO pull bloat -> open sharp diamond lattice!)
    lines += [
        '  <!-- Zone 03: Biberschwanz / Kelle (-20°, ohne Underlay für offenes Rautengitter) -->',
        '  <g id="layer_03_biberschwanz" inkscape:groupmode="layer" inkscape:label="03 Biberschwanz (Kelle)">',
    ]
    for idx, d in enumerate(zones["tail"], start=1):
        lines += [
            f'    <path id="08-biber_03_tail_{idx}"',
            f'          d="{d}"',
            f'          style="fill:{motif_c};fill-rule:evenodd;stroke:none"',
            '          inkstitch:fill_method="auto_fill"',
            '          inkstitch:angle="-20"',
            '          inkstitch:row_spacing_mm="0.22"',
            '          inkstitch:pull_compensation_mm="0.0"',
            '          inkstitch:max_stitch_length_mm="4.50"',
            '          inkstitch:fill_underlay="False"',
            '          inkstitch:staggers="4"',
            '          inkstitch:trim_after="True" />',
        ]
    lines.append("  </g>")
    lines.append("")

    # Zone 04: Winter beanie cuff (7 vertical ribs, no underlay) + dome & pom-pom (0° horizontal)
    lines += [
        '  <!-- Zone 04: Wintermütze (7 Rippen 82° ohne Underlay + Kuppel/Bommel 0°) -->',
        '  <g id="layer_04_wintermuetze" inkscape:groupmode="layer" inkscape:label="04 Wintermütze &amp; Bommel">',
    ]
    for idx, d in enumerate(zones["beanie_cuff"], start=1):
        lines += [
            f'    <path id="08-biber_04_cuff_{idx}"',
            f'          d="{d}"',
            f'          style="fill:{motif_c};fill-rule:evenodd;stroke:none"',
            '          inkstitch:fill_method="auto_fill"',
            '          inkstitch:angle="82"',
            '          inkstitch:row_spacing_mm="0.22"',
            '          inkstitch:pull_compensation_mm="0.0"',
            '          inkstitch:fill_underlay="False"',
            '          inkstitch:trim_after="True" />',
        ]
    for idx, d in enumerate(zones["beanie_dome"], start=1):
        lines += [
            f'    <path id="08-biber_04_dome_{idx}"',
            f'          d="{d}"',
            f'          style="fill:{motif_c};fill-rule:evenodd;stroke:none"',
            '          inkstitch:fill_method="auto_fill"',
            '          inkstitch:angle="0"',
            '          inkstitch:row_spacing_mm="0.22"',
            '          inkstitch:pull_compensation_mm="0.05"',
            '          inkstitch:fill_underlay="True"',
            '          inkstitch:fill_underlay_inset_mm="0.35"',
            '          inkstitch:trim_after="True" />',
        ]
    lines.append("  </g>")
    lines.append("")

    # Zone 05: Crisp 2-Rail Satin Columns for "8°C" with trim_after
    lines += [
        '  <!-- Zone 05: Temperatur «8°C» als echte 2-Rail-Satinsäulen mit Fadenschnitt -->',
        '  <g id="layer_05_temperatur" inkscape:groupmode="layer" inkscape:label="05 Temperatur 8°C (Satin)">',
    ]
    for tid, td in temp_cols:
        lines += [
            f'    <path id="{tid}"',
            f'          d="{td}"',
            f'          style="fill:none;stroke:{motif_c};stroke-width:0.25"',
            '          inkstitch:satin_column="True"',
            '          inkstitch:zigzag_spacing_mm="0.36"',
            '          inkstitch:pull_compensation_mm="0.10"',
            '          inkstitch:center_walk_underlay="True"',
            '          inkstitch:trim_after="True" />',
        ]
    lines.append("  </g>")
    lines.append("")

    # Zone 06: Genuine 2-Rail Satin Merrowed-Edge Diamond Border (2.3 mm)
    lines += [
        '  <!-- Zone 06: Kettelrand als echte 2,3 mm 2-Rail-Satinsäule -->',
        '  <g id="layer_06_kettelrand" inkscape:groupmode="layer" inkscape:label="06 Kettelrand 2.3mm (2-Rail Satin)">',
        '    <path id="08-biber_06_kettelrand"',
        f'          d="{border_satin_d}"',
        f'          style="fill:none;stroke:{motif_c};stroke-width:0.3"',
        '          inkstitch:satin_column="True"',
        '          inkstitch:zigzag_spacing_mm="0.36"',
        '          inkstitch:pull_compensation_mm="0.20"',
        '          inkstitch:contour_underlay="True"',
        '          inkstitch:zigzag_underlay="True"',
        '          inkstitch:zigzag_underlay_spacing_mm="2.5" />',
        "  </g>",
        "</svg>",
        "",
    ]
    return "\n".join(lines)


def build_zonierung_svg(badge: dict, zones: dict[str, list[str]]) -> str:
    outer_d = rounded_diamond_path(DIAMOND_SIDE_MM, CORNER_RADIUS_MM)
    border_d = rounded_diamond_path(DIAMOND_SIDE_MM - 0.5, CORNER_RADIUS_MM)
    base_c = badge["base_color"]

    c_body = "#38bdf8"
    c_tail = "#22d3ee"
    c_hat = "#a78bfa"
    c_temp = "#facc15"
    c_border = "#f43f5e"

    body_d = " ".join(zones["body"] + zones["teeth"])
    tail_d = " ".join(zones["tail"])
    hat_d = " ".join(zones["beanie_cuff"] + zones["beanie_dome"])

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg"',
        '     width="118mm" height="78mm" viewBox="0 0 118 78">',
        f'  <title>{html.escape("Zonierung: Aare-Winterabzeichen " + badge["title"])}</title>',
        "  <defs>",
        hatch_pattern_def("h_twill", "#ffffff", 45, 2.2, 0.14),
        hatch_pattern_def("h_body", "#082f49", -45, 1.8, 0.22),
        hatch_pattern_def("h_tail", "#164e63", -20, 1.8, 0.24),
        hatch_pattern_def("h_hat", "#3b0764", 0, 1.8, 0.22),
        "  </defs>",
        "",
        '  <rect x="0" y="0" width="118" height="78" rx="3" fill="#f8fafc" stroke="#cbd5e1" stroke-width="0.4" />',
        "",
        '  <g transform="translate(1, 1)">',
        f'    <path d="{outer_d}" fill="{base_c}" stroke="none" />',
        f'    <path d="{outer_d}" fill="url(#h_twill)" stroke="none" />',
        f'    <path d="{body_d}" fill="{c_body}" fill-opacity="0.90" fill-rule="evenodd" stroke="#082f49" stroke-width="0.22" />',
        f'    <path d="{body_d}" fill="url(#h_body)" fill-rule="evenodd" stroke="none" />',
        f'    <path d="{tail_d}" fill="{c_tail}" fill-opacity="0.92" fill-rule="evenodd" stroke="#164e63" stroke-width="0.22" />',
        f'    <path d="{tail_d}" fill="url(#h_tail)" fill-rule="evenodd" stroke="none" />',
        f'    <path d="{hat_d}" fill="{c_hat}" fill-opacity="0.92" fill-rule="evenodd" stroke="#3b0764" stroke-width="0.22" />',
        f'    <path d="{hat_d}" fill="url(#h_hat)" fill-rule="evenodd" stroke="none" />',
        f'    <text x="36.0" y="18.0" font-family="DejaVu Sans, sans-serif" font-size="6.8" font-weight="bold" fill="{c_temp}" stroke="#713f12" stroke-width="0.2" text-anchor="middle">8°C</text>',
        f'    <path d="{border_d}" fill="none" stroke="{c_border}" stroke-width="2.3" stroke-opacity="0.92" stroke-linejoin="round" />',
        f'    <text x="{VIEW_HALF:.1f}" y="74.2" font-family="DejaVu Sans, sans-serif" font-size="2.3" fill="#475569" text-anchor="middle">50,0 × 50,0 mm Raute · 0 Farbwechsel (Twill + 1 Garn)</text>',
        "  </g>",
        "",
        '  <g transform="translate(75, 11)" font-family="DejaVu Sans, sans-serif">',
        '    <text x="0" y="0" font-size="3.2" font-weight="bold" fill="#0f172a">8°C Biber</text>',
        '    <text x="0" y="3.7" font-size="2.0" fill="#64748b">Optimierte Multi-Zonen-Stickung</text>',
        '    <line x1="0" y1="5.8" x2="38" y2="5.8" stroke="#cbd5e1" stroke-width="0.3" />',
        "",
        f'    <rect x="0" y="8.5" width="3.6" height="2.6" rx="0.4" fill="{base_c}" stroke="#0f172a" stroke-width="0.2" />',
        '    <text x="5" y="9.9" font-size="2.0" font-weight="bold" fill="#0f172a">00 Twill-Stoff</text>',
        f'    <text x="5" y="12.2" font-size="1.75" fill="#64748b">Unbestickte Basis · {base_c}</text>',
        "",
        f'    <rect x="0" y="15.5" width="3.6" height="2.6" rx="0.4" fill="{c_body}" stroke="#082f49" stroke-width="0.2" />',
        '    <text x="5" y="16.9" font-size="2.0" font-weight="bold" fill="#0f172a">01–02 Körper &amp; Zähne</text>',
        '    <text x="5" y="19.2" font-size="1.75" fill="#64748b">-45° · 0,22 mm · Underlay Inset</text>',
        "",
        f'    <rect x="0" y="22.5" width="3.6" height="2.6" rx="0.4" fill="{c_tail}" stroke="#164e63" stroke-width="0.2" />',
        '    <text x="5" y="23.9" font-size="2.0" font-weight="bold" fill="#0f172a">03 Biberschwanz</text>',
        '    <text x="5" y="26.2" font-size="1.75" fill="#64748b">-20° · Ohne Underlay (Gitter)</text>',
        "",
        f'    <rect x="0" y="29.5" width="3.6" height="2.6" rx="0.4" fill="{c_hat}" stroke="#3b0764" stroke-width="0.2" />',
        '    <text x="5" y="30.9" font-size="2.0" font-weight="bold" fill="#0f172a">04 Wintermütze</text>',
        '    <text x="5" y="33.2" font-size="1.75" fill="#64748b">7 Rippen 82° · Kuppel 0°</text>',
        "",
        f'    <rect x="0" y="36.5" width="3.6" height="2.6" rx="0.4" fill="{c_temp}" stroke="#713f12" stroke-width="0.2" />',
        '    <text x="5" y="37.9" font-size="2.0" font-weight="bold" fill="#0f172a">05 Text «8°C»</text>',
        '    <text x="5" y="40.2" font-size="1.75" fill="#64748b">2-Rail-Satin · Trim nach Zeichen</text>',
        "",
        f'    <rect x="0" y="43.5" width="3.6" height="2.6" rx="0.4" fill="{c_border}" stroke="#7f1d1d" stroke-width="0.2" />',
        '    <text x="5" y="44.9" font-size="2.0" font-weight="bold" fill="#0f172a">06 Kettelrand</text>',
        '    <text x="5" y="47.2" font-size="1.75" fill="#64748b">2-Rail-Satin 2,3 mm · 0,36 mm</text>',
        "",
        '    <line x1="0" y1="50.5" x2="38" y2="50.5" stroke="#cbd5e1" stroke-width="0.3" />',
        '    <text x="0" y="53.6" font-size="1.8" fill="#475569">Einziges Garn:</text>',
        f'    <rect x="15.5" y="51.6" width="3.2" height="2.4" rx="0.4" fill="{badge["motif_color"]}" stroke="#0f172a" stroke-width="0.2" />',
        f'    <text x="19.6" y="53.6" font-size="1.8" font-family="DejaVu Sans Mono, monospace" fill="#0f172a">{badge["motif_color"]}</text>',
        "  </g>",
        "</svg>",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    badge = [b for b in data["badges"] if b["slug"] == "08-biber"][0]
    zones = extract_biber_zones(badge)
    print("Extracted 08-biber zones:", {k: len(v) for k, v in zones.items()})

    (BIBER_DIR / "abzeichen.svg").write_text(build_abzeichen_svg(badge, zones), encoding="utf-8")
    (BIBER_DIR / "zonierung.svg").write_text(build_zonierung_svg(badge, zones), encoding="utf-8")
    print("Wrote badges/08-biber/abzeichen.svg and badges/08-biber/zonierung.svg")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
