#!/usr/bin/env python3
"""Derive zonierung.svg and Ink/Stitch abzeichen.svg from each badge's original.png.

For every badge listed in data/badges.json:
  1. Loads badges/<slug>/original.png (AI-generated two-color patch on white).
  2. Segments the inner motif (animal, winter hat, temperature label) vs. base fabric
     using Lab color distance against the exact Hex thread colors from Abzeichen.md.
  3. Extracts smooth closed vector paths (preserving negative-space voids via evenodd).
  4. Classifies extracted paths into logical sewing zones (motif vs. temperature corner).
  5. Writes:
     - badges/<slug>/zonierung.svg  (annotated zoning diagram with stitch angles & legend)
     - badges/<slug>/abzeichen.svg  (effective Ink/Stitch SVG, layers 01–06, 1 color change)
"""

from __future__ import annotations

import html
import json
import math
from pathlib import Path
from typing import Iterable

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "badges.json"
BADGES_DIR = ROOT / "badges"

# Canvas dimensions in mm (72 x 72 mm holds a 50 x 50 mm rotated square diamond)
CANVAS_MM = 72.0
DIAMOND_SIDE_MM = 50.0
CORNER_RADIUS_MM = 2.5
VIEW_HALF = CANVAS_MM / 2.0


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_to_lab_pixel(rgb: tuple[int, int, int]) -> np.ndarray:
    arr = np.uint8([[list(rgb)]])
    return cv2.cvtColor(arr, cv2.COLOR_RGB2LAB)[0, 0].astype(np.float32)


def rounded_diamond_path(side_mm: float, radius_mm: float, cx: float = VIEW_HALF, cy: float = VIEW_HALF) -> str:
    """Return an SVG path for a square rotated 45° with rounded corners."""
    h = side_mm / 2.0
    r = min(radius_mm, h * 0.4)

    def rot(x: float, y: float) -> tuple[float, float]:
        # 45° clockwise rotation
        c = math.sqrt(0.5)
        return (cx + (x - y) * c, cy + (x + y) * c)

    corners = [
        ((-h, -h + r), (-h, -h), (-h + r, -h)),
        ((h - r, -h), (h, -h), (h, -h + r)),
        ((h, h - r), (h, h), (h - r, h)),
        ((-h + r, h), (-h, h), (-h, h - r)),
    ]
    cmds: list[str] = []
    for i, (p0, ctrl, p1) in enumerate(corners):
        x0, y0 = rot(*p0)
        xc, yc = rot(*ctrl)
        x1, y1 = rot(*p1)
        if i == 0:
            cmds.append(f"M {x0:.3f},{y0:.3f}")
        else:
            cmds.append(f"L {x0:.3f},{y0:.3f}")
        cmds.append(f"Q {xc:.3f},{yc:.3f} {x1:.3f},{y1:.3f}")
    cmds.append("Z")
    return " ".join(cmds)


def contour_to_svg_d(contour: np.ndarray, transform_fn, eps_ratio: float = 0.0011) -> str:
    peri = cv2.arcLength(contour, True)
    approx = cv2.approxPolyDP(contour, max(0.55, eps_ratio * peri), True)
    if len(approx) < 3:
        return ""
    pts = [transform_fn(float(p[0][0]), float(p[0][1])) for p in approx]
    coords = [f"{x:.2f},{y:.2f}" for x, y in pts]
    return "M " + " L ".join(coords) + " Z"


def detect_patch_mask(img_rgb: np.ndarray) -> np.ndarray:
    """Return binary mask of the diamond patch against the white background."""
    # Convert to grayscale & HSV saturation so light colors are still kept
    gray = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2GRAY)
    hsv = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2HSV)
    sat = hsv[:, :, 1]
    fg = ((gray < 238) | (sat > 28)).astype(np.uint8) * 255
    # Remove tiny specks and fill interior holes
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, kernel)
    fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, kernel)

    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(fg, connectivity=8)
    if num_labels <= 1:
        return fg
    largest = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    patch = np.where(labels == largest, 255, 0).astype(np.uint8)
    # Fill any internal white holes completely
    contours, _ = cv2.findContours(patch, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    filled = np.zeros_like(patch)
    cv2.drawContours(filled, contours, -1, 255, thickness=cv2.FILLED)
    return filled


def segment_motif_mask(img_rgb: np.ndarray, badge: dict) -> tuple[np.ndarray, np.ndarray, dict]:
    """Extract cleaned interior motif mask and mapping info from image to 56x56 mm SVG."""
    h, w = img_rgb.shape[:2]
    patch_mask = detect_patch_mask(img_rgb)

    # Erode patch mask to exclude the outer merrowed-edge border ring (we draw a crisp vector border)
    erode_px = max(32, int(min(h, w) * 0.072))
    k_erode = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (erode_px * 2 + 1, erode_px * 2 + 1))
    # Use distance transform on the patch mask for an isotropic border removal
    dist = cv2.distanceTransform(patch_mask, cv2.DIST_L2, 5)
    inner_mask = (dist > erode_px).astype(np.uint8)

    # Convert to Lab for perceptually accurate separation of the two thread colors
    img_blur = cv2.GaussianBlur(img_rgb, (3, 3), 0)
    lab = cv2.cvtColor(img_blur, cv2.COLOR_RGB2LAB).astype(np.float32)

    # Estimate actual base fabric Lab color from the median of interior pixels
    # (more robust to slight AI lighting tint than raw hex alone)
    inner_pixels_lab = lab[inner_mask > 0]
    base_lab_ref = rgb_to_lab_pixel(hex_to_rgb(badge["base_color"]))
    motif_lab_ref = rgb_to_lab_pixel(hex_to_rgb(badge["motif_color"]))

    # Blend expected hex Lab with dominant interior samples (base covers majority of patch)
    d_base_init = np.linalg.norm(inner_pixels_lab - base_lab_ref, axis=1)
    d_motif_init = np.linalg.norm(inner_pixels_lab - motif_lab_ref, axis=1)
    base_samples = inner_pixels_lab[d_base_init < d_motif_init]
    motif_samples = inner_pixels_lab[d_motif_init <= d_base_init]
    if len(base_samples) > 100:
        base_lab = 0.25 * base_lab_ref + 0.75 * np.median(base_samples, axis=0)
    else:
        base_lab = base_lab_ref
    if len(motif_samples) > 100:
        motif_lab = 0.25 * motif_lab_ref + 0.75 * np.median(motif_samples, axis=0)
    else:
        motif_lab = motif_lab_ref

    d_base = np.linalg.norm(lab - base_lab, axis=2)
    d_motif = np.linalg.norm(lab - motif_lab, axis=2)

    # Slightly favor base to keep thin negative-space voids crisp
    motif = ((d_motif < d_base * 0.96) & (inner_mask > 0)).astype(np.uint8) * 255

    # Clean tiny dust specks without swallowing thin voids
    k_small = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    motif = cv2.morphologyEx(motif, cv2.MORPH_OPEN, k_small)
    motif = cv2.morphologyEx(motif, cv2.MORPH_CLOSE, k_small)

    # Remove very tiny isolated noise blobs (< 30 px)
    num_l, lbls, stats, _ = cv2.connectedComponentsWithStats(motif, connectivity=8)
    cleaned = np.zeros_like(motif)
    for i in range(1, num_l):
        if stats[i, cv2.CC_STAT_AREA] >= 30:
            cleaned[lbls == i] = 255
    motif = cleaned

    # Compute patch bounding box to map nicely into the 40x40 mm rotated diamond (diag ~54.4 mm)
    ys, xs = np.where(patch_mask > 0)
    x0, x1 = int(xs.min()), int(xs.max())
    y0, y1 = int(ys.min()), int(ys.max())
    pcx = (x0 + x1) / 2.0
    pcy = (y0 + y1) / 2.0
    psize = max(x1 - x0, y1 - y0)
    target_diag_mm = 66.8  # fits cleanly inside the 68.6 mm outer diagonal
    scale = target_diag_mm / max(1.0, psize)

    meta = {
        "patch_bbox": (x0, y0, x1, y1),
        "pcx": pcx,
        "pcy": pcy,
        "scale": scale,
    }
    return motif, inner_mask, meta


def extract_zone_paths(motif_mask: np.ndarray, meta: dict, temp_position: str) -> tuple[list[str], list[str]]:
    """Return (motif_d_list, temp_d_list) preserving holes with evenodd winding."""
    pcx, pcy, scale = meta["pcx"], meta["pcy"], meta["scale"]

    def to_mm(px: float, py: float) -> tuple[float, float]:
        return VIEW_HALF + (px - pcx) * scale, VIEW_HALF + (py - pcy) * scale

    contours, hierarchy = cv2.findContours(motif_mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is None or len(contours) == 0:
        return [], []
    hier = hierarchy[0]

    motif_paths: list[str] = []
    temp_paths: list[str] = []

    for i, cnt in enumerate(contours):
        # Only process top-level outer contours; attach their direct holes together
        if hier[i][3] != -1:
            continue
        area = cv2.contourArea(cnt)
        if area < 35:
            continue
        outer_d = contour_to_svg_d(cnt, to_mm, eps_ratio=0.0011)
        if not outer_d:
            continue

        # Classify contour centroid in mm coordinates (0..56)
        M = cv2.moments(cnt)
        if M["m00"] > 0:
            cx_mm, cy_mm = to_mm(M["m10"] / M["m00"], M["m01"] / M["m00"])
        else:
            x, y, bw, bh = cv2.boundingRect(cnt)
            cx_mm, cy_mm = to_mm(x + bw / 2.0, y + bh / 2.0)

        nx = (cx_mm - VIEW_HALF) / DIAMOND_SIDE_MM
        ny = (cy_mm - VIEW_HALF) / DIAMOND_SIDE_MM
        is_temp = False
        if temp_position == "right":
            # 1°C Eisvogel has text in the right diamond corner
            if nx > 0.205 and -0.175 < ny < 0.2125:
                is_temp = True
        else:
            # All other badges have temperature text in the top diamond corner
            if ny < -0.305 and -0.2125 < nx < 0.2125:
                is_temp = True

        parts = [outer_d]
        # Append child hole contours
        child = hier[i][2]
        while child != -1:
            if cv2.contourArea(contours[child]) >= 18:
                hd = contour_to_svg_d(contours[child], to_mm, eps_ratio=0.0014)
                if hd:
                    parts.append(hd)
            child = hier[child][0]

        combined = " ".join(parts)
        if is_temp:
            temp_paths.append(combined)
        else:
            motif_paths.append(combined)

    return motif_paths, temp_paths


def hatch_pattern_def(pid: str, color: str, angle: float, spacing: float = 2.0, stroke_w: float = 0.28) -> str:
    return (
        f'<pattern id="{pid}" width="{spacing}" height="{spacing}" '
        f'patternUnits="userSpaceOnUse" patternTransform="rotate({angle})">'
        f'<line x1="0" y1="0" x2="0" y2="{spacing}" stroke="{color}" stroke-width="{stroke_w}" stroke-opacity="0.55" />'
        f"</pattern>"
    )


def build_inkstitch_svg(badge: dict, motif_paths: list[str], temp_paths: list[str]) -> str:
    """Build the standards-compliant Ink/Stitch SVG for one badge."""
    base_c = badge["base_color"]
    motif_c = badge["motif_color"]

    outer_d = rounded_diamond_path(DIAMOND_SIDE_MM, CORNER_RADIUS_MM)
    fix_d = rounded_diamond_path(DIAMOND_SIDE_MM - 2.4, max(0.8, CORNER_RADIUS_MM - 0.6))
    border_d = rounded_diamond_path(DIAMOND_SIDE_MM - 0.2, CORNER_RADIUS_MM)

    motif_d_joined = " ".join(motif_paths)
    temp_d_joined = " ".join(temp_paths)

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg"',
        '     xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"',
        '     xmlns:inkstitch="http://inkstitch.org/namespace"',
        f'     width="{CANVAS_MM:.1f}mm" height="{CANVAS_MM:.1f}mm"',
        f'     viewBox="0 0 {CANVAS_MM:.1f} {CANVAS_MM:.1f}">',
        f'  <title>{html.escape("Aare-Winterabzeichen " + badge["title"] + " (Ink/Stitch)")}</title>',
        f'  <desc>{html.escape(f"50,0 x 50,0 mm Raute, Eckenradius 2,5 mm, 1 Farbwechsel: {base_c} -> {motif_c}. " + badge["notes"])}</desc>',
        "  <metadata>",
        "    <inkstitch:inkstitch_svg_version>4</inkstitch:inkstitch_svg_version>",
        "  </metadata>",
        "",
        "  <defs>",
        f'    <clipPath id="clip_{badge["slug"]}">',
        f'      <path d="{outer_d}" />',
        "    </clipPath>",
        "  </defs>",
        "",
        '  <!-- Schritt 01: Vlies-Fixierstich (Farbe 1: Basis) -->',
        '  <g id="layer_01_vlies_fixierstich" inkscape:groupmode="layer" inkscape:label="01 Vlies-Fixierstich (Basis)">',
        f'    <path id="{badge["slug"]}_01_fixierstich"',
        f'          d="{fix_d}"',
        f'          style="fill:none;stroke:{base_c};stroke-width:0.25;stroke-dasharray:1.6,0.9"',
        '          inkstitch:running_stitch_length_mm="2.5"',
        '          inkstitch:bean_stitch_repeats="0"',
        '          inkstitch:min_stitch_length_mm="0.40" />',
        "  </g>",
        "",
        '  <!-- Schritt 02: Hintergrund-Raute (Farbe 1: Basis, Tatami +45°) -->',
        '  <g id="layer_02_hintergrund_raute" inkscape:groupmode="layer" inkscape:label="02 Hintergrund-Raute (Basis)">',
        f'    <path id="{badge["slug"]}_02_hintergrund"',
        f'          d="{outer_d}"',
        f'          style="fill:{base_c};stroke:none"',
        '          inkstitch:fill_method="auto_fill"',
        '          inkstitch:angle="45"',
        '          inkstitch:row_spacing_mm="0.25"',
        '          inkstitch:max_stitch_length_mm="3.0"',
        '          inkstitch:staggers="4"',
        '          inkstitch:fill_underlay="True"',
        '          inkstitch:fill_underlay_angle="-45"',
        '          inkstitch:fill_underlay_row_spacing_mm="0.80" />',
        "  </g>",
        "",
        '  <!-- === EINZIGER FARBWECHSEL: Basis -> Motiv & Rand === -->',
        "",
        '  <!-- Schritt 03 & 04: Tier-Motiv mit negativen Voids (Farbe 2: Motiv) -->',
        '  <g id="layer_04_motiv_flaeche" inkscape:groupmode="layer" inkscape:label="03-04 Motiv &amp; Unterlage (Motiv)">',
    ]

    if motif_d_joined:
        lines += [
            f'    <path id="{badge["slug"]}_04_motiv"',
            f'          clip-path="url(#clip_{badge["slug"]})"',
            f'          d="{motif_d_joined}"',
            f'          style="fill:{motif_c};fill-rule:evenodd;stroke:none"',
            '          inkstitch:fill_method="auto_fill"',
            f'          inkstitch:angle="{badge["body_angle"]}"',
            f'          inkstitch:row_spacing_mm="{badge["body_row_spacing_mm"]:.2f}"',
            '          inkstitch:pull_compensation_mm="0.05"',
            '          inkstitch:max_stitch_length_mm="4.50"',
            '          inkstitch:fill_underlay="True"',
            f'          inkstitch:fill_underlay_angle="{badge["underlay_angle"]}"',
            '          inkstitch:fill_underlay_row_spacing_mm="1.10"',
            '          inkstitch:running_stitch_length_mm="2.0"',
            '          inkstitch:staggers="4" />',
        ]
    lines.append("  </g>")
    lines.append("")

    # Step 05: Temperature label (one <path> per glyph so Ink/Stitch never draws bridges between glyphs)
    lines += [
        f'  <!-- Schritt 05: Temperatur {badge["label"]} (Farbe 2: Motiv) -->',
        f'  <g id="layer_05_temperatur" inkscape:groupmode="layer" inkscape:label="05 Temperatur {badge["label"]} (Motiv)">',
    ]
    for idx, glyph_d in enumerate(temp_paths, start=1):
        lines += [
            f'    <path id="{badge["slug"]}_05_temp_{idx}"',
            f'          clip-path="url(#clip_{badge["slug"]})"',
            f'          d="{glyph_d}"',
            f'          style="fill:{motif_c};fill-rule:evenodd;stroke:none"',
            '          inkstitch:fill_method="auto_fill"',
            '          inkstitch:angle="0"',
            '          inkstitch:row_spacing_mm="0.22"',
            '          inkstitch:pull_compensation_mm="0.0"',
            '          inkstitch:fill_underlay="False" />',
        ]
    lines.append("  </g>")
    lines.append("")

    # Step 06: Merrowed-edge satin border (2.3 mm)
    lines += [
        '  <!-- Schritt 06: Umlaufender Kettelrand (2,3 mm, Farbe 2: Motiv) -->',
        '  <g id="layer_06_kettelrand" inkscape:groupmode="layer" inkscape:label="06 Kettelrand 2.3mm (Motiv)">',
        f'    <path id="{badge["slug"]}_06_kettelrand"',
        f'          d="{border_d}"',
        f'          style="fill:none;stroke:{motif_c};stroke-width:2.3;stroke-linejoin:round;stroke-linecap:round"',
        '          inkstitch:stroke_method="zigzag"',
        f'          inkstitch:zigzag_spacing_mm="{badge["border_row_spacing_mm"]:.2f}"',
        f'          inkstitch:pull_compensation_mm="{badge["border_pull_comp_mm"]:.2f}"',
        '          inkstitch:stroke_underlay="True"',
        '          inkstitch:stroke_underlay_inset_percent="15" />',
        "  </g>",
        "</svg>",
        "",
    ]
    return "\n".join(lines)


def build_zonierung_svg(badge: dict, motif_paths: list[str], temp_paths: list[str]) -> str:
    """Build an annotated zoning diagram SVG with stitch angles and legend."""
    outer_d = rounded_diamond_path(DIAMOND_SIDE_MM, CORNER_RADIUS_MM)
    fix_d = rounded_diamond_path(DIAMOND_SIDE_MM - 2.4, max(0.8, CORNER_RADIUS_MM - 0.6))
    border_d = rounded_diamond_path(DIAMOND_SIDE_MM - 0.2, CORNER_RADIUS_MM)
    motif_d_joined = " ".join(motif_paths)
    temp_d_joined = " ".join(temp_paths)

    # Distinct zoning colors (high-contrast blueprint palette)
    z_base = badge["base_color"]
    z_motif = "#0ea5e9"   # cyan-blue overlay for Zone 03/04
    z_temp = "#eab308"    # amber for Zone 05
    z_border = "#ef4444"  # coral red for Zone 06
    z_fix = "#ffffff"     # white dashed for Zone 01

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg"',
        '     width="114mm" height="78mm" viewBox="0 0 114 78">',
        f'  <title>{html.escape("Zonierung: Aare-Winterabzeichen " + badge["title"])}</title>',
        "  <defs>",
        f'    <clipPath id="zclip_{badge["slug"]}"><path d="{outer_d}" /></clipPath>',
        hatch_pattern_def("hatch_base", "#ffffff", 45, 2.6, 0.20),
        hatch_pattern_def("hatch_motif", "#082f49", badge["body_angle"], 1.8, 0.24),
        "  </defs>",
        "",
        '  <!-- Background Card -->',
        '  <rect x="0" y="0" width="114" height="78" rx="3" fill="#f8fafc" stroke="#cbd5e1" stroke-width="0.4" />',
        "",
        '  <!-- Left: Badge Zoning Diagram -->',
        '  <g transform="translate(1, 1)">',
        f'    <path d="{outer_d}" fill="{z_base}" fill-opacity="0.88" stroke="none" />',
        f'    <path d="{outer_d}" fill="url(#hatch_base)" stroke="none" />',
        f'    <path d="{fix_d}" fill="none" stroke="{z_fix}" stroke-width="0.42" stroke-dasharray="1.4,0.9" />',
    ]

    if motif_d_joined:
        lines += [
            f'    <path clip-path="url(#zclip_{badge["slug"]})" d="{motif_d_joined}" '
            f'fill="{z_motif}" fill-opacity="0.86" fill-rule="evenodd" stroke="#082f49" stroke-width="0.22" />',
            f'    <path clip-path="url(#zclip_{badge["slug"]})" d="{motif_d_joined}" '
            f'fill="url(#hatch_motif)" fill-rule="evenodd" stroke="none" />',
        ]
    if temp_d_joined:
        lines += [
            f'    <path clip-path="url(#zclip_{badge["slug"]})" d="{temp_d_joined}" '
            f'fill="{z_temp}" fill-opacity="0.95" fill-rule="evenodd" stroke="#713f12" stroke-width="0.25" />',
        ]

    lines += [
        f'    <path d="{border_d}" fill="none" stroke="{z_border}" stroke-width="2.1" stroke-opacity="0.9" stroke-linejoin="round" />',
        f'    <text x="{VIEW_HALF:.1f}" y="74.2" font-family="DejaVu Sans, sans-serif" font-size="2.3" fill="#475569" text-anchor="middle">'
        '50,0 × 50,0 mm Raute · 1 Farbwechsel</text>',
        "  </g>",
        "",
        '  <!-- Right: Zoning Legend -->',
        '  <g transform="translate(75, 14)" font-family="DejaVu Sans, sans-serif">',
        f'    <text x="0" y="0" font-size="3.1" font-weight="bold" fill="#0f172a">{html.escape(badge["title"])}</text>',
        '    <text x="0" y="3.8" font-size="2.1" fill="#64748b">Stichzonen &amp; Winkel</text>',
        '    <line x1="0" y1="6" x2="34" y2="6" stroke="#cbd5e1" stroke-width="0.3" />',
        "",
        '    <rect x="0" y="9" width="3.6" height="2.6" rx="0.4" fill="#334155" stroke="#0f172a" stroke-width="0.2" />',
        '    <line x1="0.3" y1="10.3" x2="3.3" y2="10.3" stroke="#ffffff" stroke-width="0.4" stroke-dasharray="0.9,0.6" />',
        '    <text x="5" y="10.4" font-size="2.1" font-weight="bold" fill="#0f172a">01 Fixierstich</text>',
        '    <text x="5" y="12.8" font-size="1.8" fill="#64748b">Geradstich 2,5 mm (Basis)</text>',
        "",
        f'    <rect x="0" y="16" width="3.6" height="2.6" rx="0.4" fill="{z_base}" stroke="#0f172a" stroke-width="0.2" />',
        '    <text x="5" y="17.4" font-size="2.1" font-weight="bold" fill="#0f172a">02 Hintergrund</text>',
        f'    <text x="5" y="19.8" font-size="1.8" fill="#64748b">Tatami +45° · {badge["base_color"]}</text>',
        "",
        f'    <rect x="0" y="23" width="3.6" height="2.6" rx="0.4" fill="{z_motif}" stroke="#082f49" stroke-width="0.2" />',
        '    <text x="5" y="24.4" font-size="2.1" font-weight="bold" fill="#0f172a">03–04 Tier-Motiv</text>',
        f'    <text x="5" y="26.8" font-size="1.8" fill="#64748b">Winkel {badge["body_angle"]}° · {badge["body_row_spacing_mm"]:.2f} mm</text>',
        "",
        f'    <rect x="0" y="30" width="3.6" height="2.6" rx="0.4" fill="{z_temp}" stroke="#713f12" stroke-width="0.2" />',
        f'    <text x="5" y="31.4" font-size="2.1" font-weight="bold" fill="#0f172a">05 Text «{badge["label"]}»</text>',
        f'    <text x="5" y="33.8" font-size="1.8" fill="#64748b">Satin · {badge["text_row_spacing_mm"]:.2f} mm ({badge["temp_position"]})</text>',
        "",
        f'    <rect x="0" y="37" width="3.6" height="2.6" rx="0.4" fill="{z_border}" stroke="#7f1d1d" stroke-width="0.2" />',
        '    <text x="5" y="38.4" font-size="2.1" font-weight="bold" fill="#0f172a">06 Kettelrand</text>',
        f'    <text x="5" y="40.8" font-size="1.8" fill="#64748b">2,3 mm · {badge["border_row_spacing_mm"]:.2f} mm</text>',
        "",
        '    <line x1="0" y1="44" x2="29" y2="44" stroke="#cbd5e1" stroke-width="0.3" />',
        '    <text x="0" y="47.2" font-size="1.8" fill="#475569">Motiv-Garn:</text>',
        f'    <rect x="13" y="45.2" width="3.2" height="2.4" rx="0.4" fill="{badge["motif_color"]}" stroke="#0f172a" stroke-width="0.2" />',
        f'    <text x="17.2" y="47.2" font-size="1.8" font-family="DejaVu Sans Mono, monospace" fill="#0f172a">{badge["motif_color"]}</text>',
        "  </g>",
        "</svg>",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    for badge in data["badges"]:
        slug = badge["slug"]
        bdir = BADGES_DIR / slug
        orig_path = bdir / "original.png"
        if not orig_path.is_file():
            raise FileNotFoundError(f"Missing original image: {orig_path}")

        img_bgr = cv2.imread(str(orig_path), cv2.IMREAD_COLOR)
        img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
        motif_mask, _, meta = segment_motif_mask(img_rgb, badge)
        motif_paths, temp_paths = extract_zone_paths(motif_mask, meta, badge["temp_position"])

        zon_svg = build_zonierung_svg(badge, motif_paths, temp_paths)
        ink_svg = build_inkstitch_svg(badge, motif_paths, temp_paths)

        (bdir / "zonierung.svg").write_text(zon_svg, encoding="utf-8")
        (bdir / "abzeichen.svg").write_text(ink_svg, encoding="utf-8")

        print(
            f"[{slug:16s}] motif_paths={len(motif_paths):2d}, temp_paths={len(temp_paths):2d} "
            f"-> zonierung.svg, abzeichen.svg"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
