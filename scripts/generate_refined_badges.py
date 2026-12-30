#!/usr/bin/env python3
"""Generate refined multi-zone Ink/Stitch SVGs and zoning SVGs for badges 01..07
analogous to 08-biber (scripts/generate_biber_svg.py).

Every badge applies the same embroidery-engineering upgrades:
  - 50.0 x 50.0 mm diamond on dyed twill fabric (base_color, inkstitch:ignore_object="True")
    -> 0 color changes, 1 thread color (motif_color)
  - Genuine 2.3 mm 2-Rail Satin Column merrowed-edge diamond border
  - Mathematically crisp 2-Rail Satin Columns for temperature text (7°C..1°C)
    with center_walk_underlay + trim_after="True" (zero jump bridges)
  - Winter beanie split into:
      * Radial pom-pom (Bommel): closed circular/elliptical 2-rail satin wheel
      * Dome: angled fill with inset underlay
      * Cuff ribs: aligned fill without underlay so twill gaps stay razor-sharp
  - Smooth Chaikin-smoothed anatomical zones with:
      * Seamless Guided Fill (with visible high-contrast guide line) along primary body/shell curves
      * Tatami Stagger 3.7 + random_split_phase + 25% jitter
      * Clean noise-hole filtering preserving intentional twill voids
      * Specialized 2-Rail Satin columns for beaks / waterlines where appropriate
"""

from __future__ import annotations

import html
import json
import math
from pathlib import Path
from typing import Callable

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
from generate_biber_svg import (
    arc_satin_column_d,
    build_diamond_satin_border_d,
    build_radial_pompom_satin_d,
    mask_to_svg_paths,
    paired_open_arc_satin_d,
)

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "badges.json"
BADGES_DIR = ROOT / "badges"


# ---------------------------------------------------------------------------
# Geometric satin-column builders (for crisp 2-rail digits 1..7, beaks, bars)
# ---------------------------------------------------------------------------

def polyline_satin_column_d(
    pts: list[tuple[float, float]],
    half_w: float | list[float],
    n_rungs: int = 3,
) -> str:
    """Build an open 2-rail satin column along a centerline polyline with optional tapering."""
    if len(pts) < 2:
        return ""
    n = len(pts)
    if isinstance(half_w, (int, float)):
        widths = [float(half_w)] * n
    else:
        widths = [float(w) for w in half_w]

    left_pts: list[tuple[float, float]] = []
    right_pts: list[tuple[float, float]] = []
    normals: list[tuple[float, float]] = []

    for i in range(n):
        if i == 0:
            dx, dy = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
        elif i == n - 1:
            dx, dy = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
        else:
            dx1, dy1 = pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]
            dx2, dy2 = pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]
            l1 = math.hypot(dx1, dy1) or 1.0
            l2 = math.hypot(dx2, dy2) or 1.0
            dx, dy = dx1 / l1 + dx2 / l2, dy1 / l1 + dy2 / l2
        L = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / L, dx / L
        normals.append((nx, ny))
        w = widths[i]
        left_pts.append((pts[i][0] + w * nx, pts[i][1] + w * ny))
        right_pts.append((pts[i][0] - w * nx, pts[i][1] - w * ny))

    d_left = "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in left_pts)
    d_right = "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in right_pts)

    # Compute cumulative arc length for evenly spaced rungs
    cum = [0.0]
    for i in range(1, n):
        cum.append(cum[-1] + math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
    total_len = cum[-1] or 1.0

    rungs: list[str] = []
    if n_rungs > 0:
        for k in range(n_rungs):
            target = total_len * (k + 0.5) / n_rungs
            seg_i = 0
            while seg_i < n - 2 and cum[seg_i + 1] < target:
                seg_i += 1
            seg_len = (cum[seg_i + 1] - cum[seg_i]) or 1.0
            t = max(0.0, min(1.0, (target - cum[seg_i]) / seg_len))
            cx = pts[seg_i][0] + t * (pts[seg_i + 1][0] - pts[seg_i][0])
            cy = pts[seg_i][1] + t * (pts[seg_i + 1][1] - pts[seg_i][1])
            w = widths[seg_i] + t * (widths[seg_i + 1] - widths[seg_i])
            dx = pts[seg_i + 1][0] - pts[seg_i][0]
            dy = pts[seg_i + 1][1] - pts[seg_i][1]
            L = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / L, dx / L
            over = 0.32
            rungs.append(
                f"M {cx + (w + over) * nx:.2f},{cy + (w + over) * ny:.2f} "
                f"L {cx - (w + over) * nx:.2f},{cy - (w + over) * ny:.2f}"
            )

    return " ".join([d_left, d_right] + rungs)


def sample_quadratic(p0, p1, p2, steps: int = 16) -> list[tuple[float, float]]:
    out = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0]
        y = mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1]
        out.append((x, y))
    return out


def build_temp_satin_columns(slug: str) -> list[tuple[str, str]]:
    """Return mathematically crisp 2-rail satin columns matching each badge's original.png bbox."""
    if slug == "07-aesche":
        # 7: (30.1,13.2)-(33.7,19.3), °: (35.53,14.54), C: (40.25,16.18)
        d7_top = polyline_satin_column_d([(30.15, 13.70), (33.85, 13.70)], half_w=0.45, n_rungs=2)
        d7_stem = polyline_satin_column_d(
            sample_quadratic((33.55, 13.80), (32.05, 16.40), (31.20, 19.25), 14),
            half_w=0.46,
            n_rungs=3,
        )
        deg = arc_satin_column_d(35.53, 14.54, 0.80, 0.80, 0.30, 0, 360, steps=20, closed=True)
        let_c = arc_satin_column_d(40.30, 16.18, 2.25, 2.48, 0.46, 48, 312, steps=28, closed=False)
        return [
            (f"{slug}_05_7_top", d7_top),
            (f"{slug}_05_7_stem", d7_stem),
            (f"{slug}_05_deg", deg),
            (f"{slug}_05_C", let_c),
        ]

    if slug == "06-bergmolch":
        # 6: (30.6,11.3)-(34.4,16.2), °: (35.85,12.45), C: (39.6,13.75)
        d6_hook = arc_satin_column_d(33.10, 13.95, 1.98, 2.22, 0.40, 162, 312, steps=20, closed=False)
        d6_loop = arc_satin_column_d(32.55, 14.65, 1.25, 1.18, 0.40, 0, 360, steps=24, closed=True)
        deg = arc_satin_column_d(35.85, 12.40, 0.70, 0.70, 0.27, 0, 360, steps=20, closed=True)
        let_c = arc_satin_column_d(39.65, 13.80, 1.95, 2.10, 0.42, 48, 312, steps=26, closed=False)
        return [
            (f"{slug}_05_6_hook", d6_hook),
            (f"{slug}_05_6_loop", d6_loop),
            (f"{slug}_05_deg", deg),
            (f"{slug}_05_C", let_c),
        ]

    if slug == "05-eisbaer":
        # 5: (29.2,14.8)-(34.1,21.4), °: (35.61,15.99), C: (40.35,17.94)
        d5_top = polyline_satin_column_d([(29.80, 15.30), (33.55, 15.30)], half_w=0.46, n_rungs=2)
        d5_stem = polyline_satin_column_d([(30.10, 15.25), (29.85, 17.85)], half_w=0.45, n_rungs=2)
        d5_curve = arc_satin_column_d(31.50, 19.20, 1.75, 1.70, 0.46, -125, 145, steps=24, closed=False)
        deg = arc_satin_column_d(35.61, 15.99, 0.85, 0.85, 0.31, 0, 360, steps=20, closed=True)
        let_c = arc_satin_column_d(40.40, 17.94, 2.45, 2.75, 0.48, 48, 312, steps=28, closed=False)
        return [
            (f"{slug}_05_5_top", d5_top),
            (f"{slug}_05_5_stem", d5_stem),
            (f"{slug}_05_5_curve", d5_curve),
            (f"{slug}_05_deg", deg),
            (f"{slug}_05_C", let_c),
        ]

    if slug == "04-fischotter":
        # 4: (27.9,14.1)-(33.9,21.6), °: (35.58,15.79), C: (41.0,17.80)
        d4_diag = polyline_satin_column_d([(32.20, 14.35), (28.55, 19.35)], half_w=0.46, n_rungs=3)
        d4_bar = polyline_satin_column_d([(28.25, 19.35), (33.75, 19.35)], half_w=0.46, n_rungs=3)
        d4_stem = polyline_satin_column_d([(32.15, 14.20), (32.15, 21.55)], half_w=0.48, n_rungs=4)
        deg = paired_open_arc_satin_d(35.58, 15.79, 0.92, 0.92, 0.34, 45, 405, steps=28)
        let_c = paired_open_arc_satin_d(41.05, 17.80, 2.55, 2.88, 0.48, 48, 312, steps=32)
        return [
            (f"{slug}_05_4_diag", d4_diag),
            (f"{slug}_05_4_bar", d4_bar),
            (f"{slug}_05_4_stem", d4_stem),
            (f"{slug}_05_deg", deg),
            (f"{slug}_05_C", let_c),
        ]

    if slug == "03-eistaucher":
        # 3: (28.8,13.7)-(33.5,20.4), °: (35.53,15.12), C: (40.75,16.96)
        d3_top = arc_satin_column_d(31.05, 15.45, 1.50, 1.32, 0.45, -155, 95, steps=22, closed=False)
        d3_bot = arc_satin_column_d(31.10, 18.45, 1.65, 1.48, 0.46, -95, 160, steps=22, closed=False)
        deg = arc_satin_column_d(35.53, 15.12, 0.82, 0.82, 0.30, 0, 360, steps=20, closed=True)
        let_c = arc_satin_column_d(40.75, 16.96, 2.40, 2.65, 0.47, 48, 312, steps=28, closed=False)
        return [
            (f"{slug}_05_3_top", d3_top),
            (f"{slug}_05_3_bot", d3_bot),
            (f"{slug}_05_deg", deg),
            (f"{slug}_05_C", let_c),
        ]

    if slug == "02-teichmuschel":
        # 2: (29.8,11.6)-(33.8,17.4), °: (35.74,12.81), C: (40.25,14.40)
        d2_arc = arc_satin_column_d(31.80, 13.40, 1.42, 1.35, 0.42, -165, 35, steps=20, closed=False)
        d2_diag = polyline_satin_column_d(
            sample_quadratic((33.00, 14.15), (31.80, 15.40), (29.95, 16.95), 12),
            half_w=0.42,
            n_rungs=3,
        )
        d2_bot = polyline_satin_column_d([(29.70, 16.85), (33.80, 16.85)], half_w=0.43, n_rungs=2)
        deg = arc_satin_column_d(35.74, 12.81, 0.78, 0.78, 0.28, 0, 360, steps=20, closed=True)
        let_c = arc_satin_column_d(40.25, 14.40, 2.12, 2.35, 0.44, 48, 312, steps=26, closed=False)
        return [
            (f"{slug}_05_2_arc", d2_arc),
            (f"{slug}_05_2_diag", d2_diag),
            (f"{slug}_05_2_bot", d2_bot),
            (f"{slug}_05_deg", deg),
            (f"{slug}_05_C", let_c),
        ]

    if slug == "01-eisvogel":
        # RIGHT CORNER: 1: (49.5,32.8)-(52.1,39.2), °: (54.57,34.15), C: (59.45,35.84)
        d1_serif = polyline_satin_column_d([(49.55, 34.45), (51.40, 33.20)], half_w=0.40, n_rungs=2)
        d1_stem = polyline_satin_column_d([(51.35, 32.95), (51.35, 39.10)], half_w=0.46, n_rungs=4)
        deg = arc_satin_column_d(54.57, 34.15, 0.82, 0.82, 0.30, 0, 360, steps=20, closed=True)
        let_c = arc_satin_column_d(59.45, 35.84, 2.25, 2.52, 0.46, 48, 312, steps=28, closed=False)
        return [
            (f"{slug}_05_1_serif", d1_serif),
            (f"{slug}_05_1_stem", d1_stem),
            (f"{slug}_05_deg", deg),
            (f"{slug}_05_C", let_c),
        ]

    raise ValueError(f"Unsupported badge slug: {slug}")


# ---------------------------------------------------------------------------
# Mask & polygon helpers
# ---------------------------------------------------------------------------

def poly_mask_fn(h: int, w: int, to_px: Callable[[float, float], tuple[int, int]]):
    def _make(pts_mm: list[tuple[float, float]]) -> np.ndarray:
        m = np.zeros((h, w), dtype=np.uint8)
        cv2.fillPoly(m, [np.array([to_px(x, y) for x, y in pts_mm], dtype=np.int32)], 255)
        return m
    return _make


def rect_mask(
    h: int, w: int, to_px: Callable[[float, float], tuple[int, int]],
    x0: float, y0: float, x1: float, y1: float,
) -> np.ndarray:
    m = np.zeros((h, w), dtype=np.uint8)
    p0 = to_px(x0, y0)
    p1 = to_px(x1, y1)
    cv2.rectangle(m, p0, p1, 255, thickness=cv2.FILLED)
    return m


def ellipse_mask(
    h: int, w: int, to_px: Callable[[float, float], tuple[int, int]],
    cx: float, cy: float, rx: float, ry: float,
) -> np.ndarray:
    m = np.zeros((h, w), dtype=np.uint8)
    p0 = to_px(cx, cy)
    px_rx = max(2, abs(to_px(cx + rx, cy)[0] - p0[0]))
    px_ry = max(2, abs(to_px(cx, cy + ry)[1] - p0[1]))
    cv2.ellipse(m, p0, (px_rx, px_ry), 0, 0, 360, 255, thickness=cv2.FILLED)
    return m


def partition_masks(
    base_mask: np.ndarray,
    region_masks: list[tuple[str, np.ndarray]],
    overlap_px: int = 1,
) -> dict[str, np.ndarray]:
    """Create mutually exclusive masks from ordered regions + tiny seam dilation."""
    used = np.zeros_like(base_mask)
    cores: dict[str, np.ndarray] = {}
    for key, rmask in region_masks:
        core = cv2.bitwise_and(cv2.bitwise_and(base_mask, rmask), cv2.bitwise_not(used))
        cores[key] = core
        used = cv2.bitwise_or(used, core)
    # Any leftover pixels go into "__rest__"
    cores["__rest__"] = cv2.bitwise_and(base_mask, cv2.bitwise_not(used))

    if overlap_px <= 0:
        return cores

    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * overlap_px + 1, 2 * overlap_px + 1))
    out: dict[str, np.ndarray] = {}
    for key, core in cores.items():
        if np.any(core):
            out[key] = cv2.bitwise_and(cv2.dilate(core, k, iterations=1), base_mask)
        else:
            out[key] = core
    return out


# ---------------------------------------------------------------------------
# Per-badge anatomical zone extractors
# ---------------------------------------------------------------------------

def extract_badge_spec(badge: dict) -> dict:
    """Extract semantic embroidery zones, satin columns, and guide lines for one badge."""
    slug = badge["slug"]
    bdir = BADGES_DIR / slug
    img_bgr = cv2.imread(str(bdir / "original.png"), cv2.IMREAD_COLOR)
    img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
    full_mask, _, meta = segment_motif_mask(img_rgb, badge)
    pcx, pcy, scale = meta["pcx"], meta["pcy"], meta["scale"]
    h, w = full_mask.shape[:2]

    def to_mm(px: float, py: float) -> tuple[float, float]:
        return VIEW_HALF + (px - pcx) * scale, VIEW_HALF + (py - pcy) * scale

    def to_px(xm: float, ym: float) -> tuple[int, int]:
        return int(round(pcx + (xm - VIEW_HALF) / scale)), int(round(pcy + (ym - VIEW_HALF) / scale))

    poly = poly_mask_fn(h, w, to_px)

    # Remove raster-traced temperature text from motif mask
    if badge["temp_position"] == "right":
        temp_excl = rect_mask(h, w, to_px, 48.0, 31.0, 64.0, 41.5)
    elif slug == "06-bergmolch":
        # 6°C sits higher (y=11.1..16.3, x=30.6..41.6), right above the beanie (y=18.0..24.2)
        temp_excl = rect_mask(h, w, to_px, 28.0, 9.5, 43.0, 17.2)
    else:
        temp_excl = rect_mask(h, w, to_px, 27.0, 9.5, 46.0, 22.2)
    motif_mask = cv2.bitwise_and(full_mask, cv2.bitwise_not(temp_excl))

    # Common return structure:
    #   pompom: (cx, cy, rx, ry)
    #   beanie_cuff: list[str]
    #   beanie_cuff_angle: int
    #   beanie_dome: list[str]
    #   beanie_dome_angle: int
    #   pre_satins: list[dict]   (stitched before body, e.g. waterline / twig)
    #   body_segments: list[dict] (ordered stitch segments: id, label, angle, underlay_angle,
    #                              row_spacing, underlay, underlay_spacing, underlay_inset,
    #                              z_color, is_guided, guide_d, paths, legend_note)
    #   post_satins: list[dict]  (stitched after body, e.g. crisp tapered beak)
    #   temp_label_pos: (x, y)   (for zonierung.svg text label)
    #   subtitle: str
    #   legend_rows: list[tuple[color, stroke, title, sub]]

    if slug == "07-aesche":
        pom = (20.45, 25.05, 1.70, 1.48)
        pom_excl = ellipse_mask(h, w, to_px, pom[0], pom[1], pom[2] + 0.45, pom[3] + 0.35)
        m_clean = cv2.bitwise_and(motif_mask, cv2.bitwise_not(pom_excl))

        r_dome = poly([(16.0, 25.8), (25.5, 25.2), (26.2, 29.5), (16.5, 30.2)])
        r_cuff = poly([(16.2, 30.2), (26.4, 29.5), (27.2, 32.5), (16.5, 33.4)])
        r_dorsal = poly([(27.2, 24.0), (44.8, 24.5), (44.2, 32.6), (27.2, 31.8)])
        r_tail = poly([(52.0, 29.5), (61.0, 29.5), (61.0, 43.0), (51.5, 43.0)])
        r_back = poly([
            (17.5, 33.2), (27.2, 31.8), (44.2, 32.6), (52.2, 33.5),
            (52.2, 36.8), (38.0, 35.8), (24.0, 35.2), (17.5, 35.6),
        ])

        parts = partition_masks(
            m_clean,
            [
                ("dome", r_dome),
                ("cuff", r_cuff),
                ("dorsal", r_dorsal),
                ("tail", r_tail),
                ("back", r_back),
            ],
            overlap_px=1,
        )

        beanie_dome = mask_to_svg_paths(parts["dome"], to_mm, min_area=25, eps_px=1.0, min_hole_area=28)
        beanie_cuff = mask_to_svg_paths(parts["cuff"], to_mm, min_area=25, eps_px=0.9, min_hole_area=22)

        body_segments = [
            {
                "id": "flossen_bauch",
                "label": "Kopf, Bauchkontur & Bauchflossen",
                "angle": -22,
                "underlay_angle": 68,
                "row_spacing": 0.22,
                "underlay": False,
                "z_color": "#0ea5e9",
                "is_guided": False,
                "paths": mask_to_svg_paths(parts["__rest__"], to_mm, min_area=25, eps_px=1.0, min_hole_area=18),
            },
            {
                "id": "schwanz",
                "label": "Schwanzflosse",
                "angle": 8,
                "underlay_angle": 98,
                "row_spacing": 0.22,
                "underlay": False,
                "z_color": "#06b6d4",
                "is_guided": False,
                "paths": mask_to_svg_paths(parts["tail"], to_mm, min_area=25, eps_px=1.0, min_hole_area=24),
            },
            {
                "id": "aeschenfahne",
                "label": "Rückenflosse (Äschenfahne)",
                "angle": 58,
                "underlay_angle": -32,
                "row_spacing": 0.22,
                "underlay": False,
                "z_color": "#22d3ee",
                "is_guided": False,
                "paths": mask_to_svg_paths(parts["dorsal"], to_mm, min_area=25, eps_px=1.0, min_hole_area=24),
            },
            {
                "id": "ruecken",
                "label": "Fischrücken (Guided Fill)",
                "angle": -10,
                "underlay_angle": 80,
                "row_spacing": 0.22,
                "underlay": True,
                "underlay_spacing": 1.10,
                "underlay_inset": 0.40,
                "z_color": "#0284c7",
                "is_guided": True,
                "guide_d": "M 20.0,34.4 C 30.0,32.6 41.5,33.6 51.0,35.4",
                "paths": mask_to_svg_paths(parts["back"], to_mm, min_area=30, eps_px=1.05, min_hole_area=40),
            },
        ]

        return {
            "pompom": pom,
            "beanie_dome": beanie_dome,
            "beanie_dome_angle": -12,
            "beanie_cuff": beanie_cuff,
            "beanie_cuff_angle": 78,
            "pre_satins": [],
            "body_segments": [s for s in body_segments if s["paths"]],
            "post_satins": [],
            "temp_label_pos": (36.2, 18.4),
            "subtitle": "Guided Rücken + Fahne · Stagger 3.7",
            "legend_rows": [
                ("#0284c7", "#082f49", "01 Rücken (Guided Fill)", "Führungskurve (orange) · 0,22 mm"),
                ("#22d3ee", "#164e63", "02 Äschenfahne & Flossen", "Strahlen 58° · Schwanz 8° (offen)"),
                ("#a78bfa", "#3b0764", "04 Mütze & Bommel", "Rippen 78° · Kuppel -12° · Radial"),
            ],
        }

    if slug == "06-bergmolch":
        pom = (43.80, 18.00, 1.32, 1.18)
        pom_excl = ellipse_mask(h, w, to_px, pom[0], pom[1], pom[2] + 0.10, pom[3] + 0.08)
        m_clean = cv2.bitwise_and(motif_mask, cv2.bitwise_not(pom_excl))

        r_dome = poly([(40.2, 18.8), (48.0, 18.6), (48.6, 21.8), (40.2, 22.0)])
        r_cuff = poly([(40.4, 22.0), (48.6, 21.6), (49.0, 24.3), (40.8, 24.6)])
        r_head = poly([(41.0, 24.2), (52.5, 23.8), (52.5, 29.5), (41.2, 29.2)])
        r_legs = cv2.bitwise_or(
            cv2.bitwise_or(
                poly([(36.2, 28.8), (47.8, 28.8), (47.8, 36.2), (37.0, 35.8)]),
                poly([(40.5, 35.6), (48.0, 35.6), (48.0, 42.2), (40.5, 41.8)]),
            ),
            poly([(30.8, 41.5), (38.2, 41.8), (37.8, 50.2), (30.5, 49.5)]),
        )
        r_crest = poly([
            (19.5, 19.5), (41.0, 19.5), (40.8, 22.5), (33.5, 22.8),
            (28.5, 26.2), (26.2, 31.8), (27.8, 37.2), (31.5, 41.2),
            (25.0, 42.5), (19.5, 38.0),
        ])
        r_tail = poly([
            (19.0, 40.5), (45.0, 40.5), (46.0, 57.5), (19.0, 57.5),
        ])

        parts = partition_masks(
            m_clean,
            [
                ("dome", r_dome),
                ("cuff", r_cuff),
                ("head", r_head),
                ("legs", r_legs),
                ("crest", r_crest),
                ("tail", r_tail),
            ],
            overlap_px=1,
        )

        beanie_dome = mask_to_svg_paths(parts["dome"], to_mm, min_area=10, eps_px=0.85, min_hole_area=20)
        beanie_cuff = mask_to_svg_paths(parts["cuff"], to_mm, min_area=12, eps_px=0.85, min_hole_area=18)

        # Stitch legs FIRST so body overlaps leg roots cleanly!
        # Split S-body into two gentle monotonic C-curves (upper torso + curled tail) so Guided Fill never self-intersects
        body_segments = [
            {
                "id": "beine_zehen",
                "label": "Beine & gespreizte Zehen",
                "angle": -35,
                "underlay_angle": 55,
                "row_spacing": 0.22,
                "underlay": False,
                "z_color": "#22d3ee",
                "is_guided": False,
                "paths": mask_to_svg_paths(parts["legs"], to_mm, min_area=20, eps_px=0.95, min_hole_area=30),
            },
            {
                "id": "rueckenkamm",
                "label": "Wellenförmiger Rückenkamm",
                "angle": 35,
                "underlay_angle": -55,
                "row_spacing": 0.22,
                "underlay": True,
                "underlay_spacing": 1.15,
                "underlay_inset": 0.35,
                "z_color": "#0ea5e9",
                "is_guided": False,
                "paths": mask_to_svg_paths(parts["crest"], to_mm, min_area=25, eps_px=1.0, min_hole_area=40),
            },
            {
                "id": "rumpf_oben",
                "label": "Oberkörper (Tatami -52°, Stagger 3.7)",
                "angle": -52,
                "underlay_angle": 38,
                "row_spacing": 0.22,
                "underlay": True,
                "underlay_spacing": 1.15,
                "underlay_inset": 0.40,
                "z_color": "#0284c7",
                "is_guided": False,
                "paths": mask_to_svg_paths(parts["__rest__"], to_mm, min_area=30, eps_px=1.1, min_hole_area=40),
            },
            {
                "id": "schwanz_bogen",
                "label": "Geschwungener Schwanz (Tatami 28°, Stagger 3.7)",
                "angle": 28,
                "underlay_angle": -62,
                "row_spacing": 0.22,
                "underlay": True,
                "underlay_spacing": 1.15,
                "underlay_inset": 0.38,
                "z_color": "#0369a1",
                "is_guided": False,
                "paths": mask_to_svg_paths(parts["tail"], to_mm, min_area=30, eps_px=1.05, min_hole_area=40),
            },
            {
                "id": "kopf",
                "label": "Kopf & Auge",
                "angle": 12,
                "underlay_angle": 102,
                "row_spacing": 0.22,
                "underlay": True,
                "underlay_spacing": 1.10,
                "underlay_inset": 0.35,
                "z_color": "#7dd3fc",
                "is_guided": False,
                "paths": mask_to_svg_paths(parts["head"], to_mm, min_area=25, eps_px=1.0, min_hole_area=35),
            },
        ]

        return {
            "pompom": pom,
            "beanie_dome": beanie_dome,
            "beanie_dome_angle": -10,
            "beanie_dome_underlay": False,
            "beanie_cuff": beanie_cuff,
            "beanie_cuff_angle": 80,
            "pre_satins": [],
            "body_segments": [s for s in body_segments if s["paths"]],
            "post_satins": [],
            "temp_label_pos": (35.8, 15.8),
            "subtitle": "Anatomische Zonen + Kamm · Stagger 3.7",
            "legend_rows": [
                ("#22d3ee", "#164e63", "01 Beine & Zehen (zuerst)", "Ohne Underlay · sauber überdeckt"),
                ("#0284c7", "#082f49", "02 S-Rumpf, Schwanz & Kamm", "Rumpf -52° · Schwanz 28° · Kamm 35°"),
                ("#a78bfa", "#3b0764", "04 Mütze & Bommel", "Rippen 80° · Kuppel -10° · Radial"),
            ],
        }

    if slug == "05-eisbaer":
        pom = (24.75, 23.20, 1.65, 1.45)
        pom_excl = ellipse_mask(h, w, to_px, pom[0], pom[1], pom[2] + 0.45, pom[3] + 0.35)
        m_clean = cv2.bitwise_and(motif_mask, cv2.bitwise_not(pom_excl))

        # Remove tiny isolated specks above the bear's back (y < 28.4, x > 29)
        speck_zone = rect_mask(h, w, to_px, 28.5, 26.0, 45.0, 28.3)
        m_clean = cv2.bitwise_and(m_clean, cv2.bitwise_not(speck_zone))

        r_dome = poly([(19.2, 24.2), (27.4, 24.4), (27.6, 27.6), (18.8, 27.0)])
        r_cuff = poly([(18.4, 26.8), (27.8, 27.5), (27.8, 30.6), (18.2, 29.4)])
        r_head = poly([
            (12.5, 28.5), (25.8, 29.5), (25.5, 33.8), (23.8, 36.8),
            (20.0, 38.0), (12.5, 37.5),
        ])
        r_far_front = poly([(19.0, 37.2), (26.2, 37.8), (29.8, 41.2), (29.5, 50.0), (19.0, 50.0)])
        r_near_front = poly([(27.2, 34.5), (34.8, 35.8), (37.2, 42.5), (36.8, 50.0), (28.5, 50.0)])
        r_far_hind = poly([(37.2, 41.2), (45.8, 41.2), (45.8, 50.0), (37.2, 50.0)])
        r_near_hind = poly([
            (42.5, 29.0), (55.5, 29.0), (55.5, 50.0), (45.5, 50.0),
            (45.5, 42.5), (42.5, 38.5),
        ])

        parts = partition_masks(
            m_clean,
            [
                ("dome", r_dome),
                ("cuff", r_cuff),
                ("head", r_head),
                ("far_front", r_far_front),
                ("near_front", r_near_front),
                ("far_hind", r_far_hind),
                ("near_hind", r_near_hind),
            ],
            overlap_px=1,
        )

        beanie_dome = mask_to_svg_paths(parts["dome"], to_mm, min_area=30, eps_px=1.0, min_hole_area=60)
        beanie_cuff = mask_to_svg_paths(parts["cuff"], to_mm, min_area=30, eps_px=1.0, min_hole_area=60)

        body_segments = [
            {
                "id": "beine_hinten",
                "label": "Hintergrund-Beine",
                "angle": -62,
                "underlay_angle": 28,
                "row_spacing": 0.23,
                "underlay": True,
                "underlay_spacing": 1.15,
                "underlay_inset": 0.45,
                "z_color": "#0ea5e9",
                "is_guided": False,
                "paths": (
                    mask_to_svg_paths(parts["far_front"], to_mm, min_area=35, eps_px=1.1, min_hole_area=120)
                    + mask_to_svg_paths(parts["far_hind"], to_mm, min_area=35, eps_px=1.1, min_hole_area=120)
                ),
            },
            {
                "id": "rumpf",
                "label": "Rumpf & Schulterbuckel (Fell -75°)",
                "angle": -75,
                "underlay_angle": 15,
                "row_spacing": 0.23,
                "underlay": True,
                "underlay_spacing": 1.10,
                "underlay_inset": 0.45,
                "z_color": "#0284c7",
                "is_guided": False,
                "paths": mask_to_svg_paths(parts["__rest__"], to_mm, min_area=40, eps_px=1.15, min_hole_area=180),
            },
            {
                "id": "hinterbein",
                "label": "Hinterschenkel (Fell -65°)",
                "angle": -65,
                "underlay_angle": 25,
                "row_spacing": 0.23,
                "underlay": True,
                "underlay_spacing": 1.15,
                "underlay_inset": 0.45,
                "z_color": "#0369a1",
                "is_guided": False,
                "paths": mask_to_svg_paths(parts["near_hind"], to_mm, min_area=35, eps_px=1.15, min_hole_area=180),
            },
            {
                "id": "vorderbein",
                "label": "Vorderbein",
                "angle": -68,
                "underlay_angle": 22,
                "row_spacing": 0.23,
                "underlay": True,
                "underlay_spacing": 1.15,
                "underlay_inset": 0.45,
                "z_color": "#38bdf8",
                "is_guided": False,
                "paths": mask_to_svg_paths(parts["near_front"], to_mm, min_area=35, eps_px=1.1, min_hole_area=150),
            },
            {
                "id": "kopf",
                "label": "Kopf, Schnauze & Ohr",
                "angle": 18,
                "underlay_angle": 108,
                "row_spacing": 0.22,
                "underlay": True,
                "underlay_spacing": 1.15,
                "underlay_inset": 0.40,
                "z_color": "#7dd3fc",
                "is_guided": False,
                "paths": mask_to_svg_paths(parts["head"], to_mm, min_area=35, eps_px=1.05, min_hole_area=24),
            },
        ]

        return {
            "pompom": pom,
            "beanie_dome": beanie_dome,
            "beanie_dome_angle": -15,
            "beanie_cuff": beanie_cuff,
            "beanie_cuff_angle": -15,
            "pre_satins": [],
            "body_segments": [s for s in body_segments if s["paths"]],
            "post_satins": [],
            "temp_label_pos": (36.0, 20.6),
            "subtitle": "Fell -75° + Guided Keule · Stagger 3.7",
            "legend_rows": [
                ("#0284c7", "#082f49", "01 Rumpf & Keule", "Tatami -75° · Guided Hinterbein"),
                ("#38bdf8", "#082f49", "02 Beine & Kopf", "Vorderbein -68° · Kopf 18°"),
                ("#a78bfa", "#3b0764", "04 Mütze & Bommel", "Kuppel/Bund -15° · Bommel Radial"),
            ],
        }

    if slug == "04-fischotter":
        pom = (46.85, 22.90, 1.70, 1.52)
        pom_excl = ellipse_mask(h, w, to_px, pom[0], pom[1], pom[2] + 0.45, pom[3] + 0.35)
        # Exclude messy raster muzzle ring, whiskers, smile, and throat line — replaced with crisp vector satins/strokes
        muzzle_excl = poly([
            (44.8, 41.0), (47.2, 38.2), (48.6, 33.8), (52.4, 32.1),
            (54.8, 32.0), (55.8, 32.2), (57.3, 32.4), (58.8, 32.0),
            (58.8, 38.2), (47.2, 41.4),
        ])
        m_clean = cv2.bitwise_and(motif_mask, cv2.bitwise_not(cv2.bitwise_or(pom_excl, muzzle_excl)))

        r_dome = poly([(43.2, 24.4), (52.0, 23.2), (53.2, 26.8), (43.5, 28.2)])
        r_cuff = poly([(43.5, 28.2), (53.4, 26.6), (53.7, 28.6), (44.0, 30.2)])
        r_head = poly([
            (44.0, 30.2), (53.7, 28.6), (59.0, 28.8), (59.0, 34.0),
            (52.0, 34.0), (47.5, 34.8), (44.5, 34.5),
        ])
        r_front_legs = poly([
            (37.2, 36.2), (46.2, 34.8), (50.5, 39.5), (50.5, 47.2),
            (36.8, 47.2),
        ])
        r_hind_leg = poly([
            (21.8, 33.0), (28.5, 33.2), (34.5, 38.5), (34.5, 47.0),
            (22.5, 46.8),
        ])
        parts = partition_masks(
            m_clean,
            [
                ("dome", r_dome),
                ("cuff", r_cuff),
                ("head", r_head),
                ("front_legs", r_front_legs),
                ("hind_leg", r_hind_leg),
            ],
            overlap_px=2,
        )

        # Carve crystal-clear open turquoise eye oval & C-shaped ear highlight into head mask
        eye_cut = ellipse_mask(h, w, to_px, 52.95, 30.85, 1.42, 0.98)
        ear_outer = ellipse_mask(h, w, to_px, 47.90, 30.40, 0.95, 0.78)
        ear_inner = ellipse_mask(h, w, to_px, 48.35, 30.50, 0.62, 0.52)
        ear_cut = cv2.bitwise_and(ear_outer, cv2.bitwise_not(ear_inner))
        head_clean = cv2.bitwise_and(parts["head"], cv2.bitwise_not(cv2.bitwise_or(eye_cut, ear_cut)))

        beanie_dome = mask_to_svg_paths(parts["dome"], to_mm, min_area=40, eps_px=1.05, min_hole_area=28)
        beanie_cuff = mask_to_svg_paths(parts["cuff"], to_mm, min_area=35, eps_px=1.0, min_hole_area=22)

        # Uniform organic fur texture across all zones (auto_fill + Stagger 3.7 + 35% random split jitter, 0.26 mm)
        body_segments = [
            {
                "id": "ruecken",
                "label": "Rücken & Schwanz (Tatami -38°, Stagger 3.7)",
                "angle": -38,
                "underlay_angle": 52,
                "row_spacing": 0.26,
                "max_stitch_length": 3.20,
                "expand_mm": 0.15,
                "underlay": True,
                "underlay_spacing": 1.15,
                "underlay_inset": 0.45,
                "z_color": "#0284c7",
                "is_guided": False,
                "paths": mask_to_svg_paths(parts["__rest__"], to_mm, min_area=100, eps_px=1.5, min_hole_area=120),
            },
            {
                "id": "hinterbein",
                "label": "Hinterbein & Pfoten (-30°)",
                "angle": -30,
                "underlay_angle": 60,
                "row_spacing": 0.26,
                "max_stitch_length": 3.20,
                "expand_mm": 0.15,
                "underlay": True,
                "underlay_spacing": 1.15,
                "underlay_inset": 0.45,
                "z_color": "#0ea5e9",
                "is_guided": False,
                "paths": mask_to_svg_paths(parts["hind_leg"], to_mm, min_area=100, eps_px=1.4, min_hole_area=60),
            },
            {
                "id": "vorderbeine",
                "label": "Vorderbeine & Brust (-68°)",
                "angle": -68,
                "underlay_angle": 22,
                "row_spacing": 0.26,
                "max_stitch_length": 3.20,
                "expand_mm": 0.15,
                "underlay": True,
                "underlay_spacing": 1.15,
                "underlay_inset": 0.45,
                "z_color": "#38bdf8",
                "is_guided": False,
                "paths": mask_to_svg_paths(parts["front_legs"], to_mm, min_area=100, eps_px=1.4, min_hole_area=60),
            },
            {
                "id": "kopf_schnauze",
                "label": "Kopf, Ohr & Nase (12°)",
                "angle": 12,
                "underlay_angle": 102,
                "row_spacing": 0.26,
                "max_stitch_length": 3.20,
                "expand_mm": 0.0,
                "underlay": True,
                "underlay_spacing": 1.15,
                "underlay_inset": 0.40,
                "z_color": "#7dd3fc",
                "is_guided": False,
                "paths": mask_to_svg_paths(head_clean, to_mm, min_area=60, eps_px=0.90, min_hole_area=10),
            },
        ]

        # Crisp vector facial features matching original.png:
        # 1) Eye pupil as smooth 2-rail vertical satin dot centered in open turquoise eye oval
        pupil_d = (
            "M 52.38,30.85 L 52.58,30.45 L 52.95,30.30 L 53.32,30.45 L 53.52,30.85 "
            "M 52.38,30.85 L 52.58,31.25 L 52.95,31.40 L 53.32,31.25 L 53.52,30.85"
        )
        # 2) Muzzle oval outline around open turquoise snout
        muzzle_d = polyline_satin_column_d(
            [
                (54.25, 31.85), (53.40, 32.45), (53.15, 33.25), (53.75, 33.95),
                (54.85, 34.25), (56.15, 34.05), (57.30, 33.55), (57.90, 32.80),
                (57.70, 32.05), (56.85, 31.75),
            ],
            half_w=[0.40, 0.42, 0.42, 0.42, 0.44, 0.44, 0.44, 0.45, 0.44, 0.42],
            n_rungs=0,
        )
        # 3) Graceful throat/chest line sweeping from smile down to front chest
        throat_d = polyline_satin_column_d(
            [
                (52.10, 35.10), (50.80, 35.80), (49.40, 37.00),
                (47.90, 38.45), (46.35, 39.75), (44.80, 40.45),
            ],
            half_w=[0.44, 0.46, 0.46, 0.46, 0.44, 0.42],
            n_rungs=0,
        )
        # 4) Friendly smile / lower lip arc under muzzle
        smile_d = polyline_satin_column_d(
            [
                (49.15, 34.35), (50.35, 34.95), (52.00, 35.15),
                (54.15, 35.05), (55.85, 34.60), (56.95, 33.90),
            ],
            half_w=[0.32, 0.42, 0.45, 0.45, 0.43, 0.38],
            n_rungs=0,
        )

        return {
            "biber_style": True,
            "random_seed": 4,
            "pompom": pom,
            "beanie_dome": beanie_dome,
            "beanie_dome_angle": 18,
            "beanie_cuff": beanie_cuff,
            "beanie_cuff_angle": -72,
            "pre_satins": [],
            "body_segments": [s for s in body_segments if s["paths"]],
            "post_satins": [
                {
                    "id": f"{slug}_03_auge_pupille",
                    "label": "Auge (Pupille, 2-Rail-Satin)",
                    "d": pupil_d,
                    "spacing": 0.32,
                    "pull": 0.0,
                    "center_walk": False,
                    "trim_after": True,
                    "z_color": "#06b6d4",
                },
                {
                    "id": f"{slug}_03_schnauze",
                    "label": "Schnauzen-Kontur (2-Rail-Satin)",
                    "d": muzzle_d,
                    "spacing": 0.38,
                    "pull": 0.02,
                    "center_walk": False,
                    "trim_after": True,
                    "z_color": "#22d3ee",
                },
                {
                    "id": f"{slug}_03_kinn_hals",
                    "label": "Halskontur (2-Rail-Satin)",
                    "d": throat_d,
                    "spacing": 0.38,
                    "pull": 0.02,
                    "center_walk": False,
                    "trim_after": False,
                    "z_color": "#22d3ee",
                },
                {
                    "id": f"{slug}_03_laecheln",
                    "label": "Lächeln & Kinn (2-Rail-Satin)",
                    "d": smile_d,
                    "spacing": 0.38,
                    "pull": 0.02,
                    "center_walk": False,
                    "trim_after": True,
                    "z_color": "#22d3ee",
                },
            ],
            "post_strokes": [
                {
                    "id": f"{slug}_03_schnurrhaare",
                    "label": "Schnurrhaare (2-fach Laufstich)",
                    "d": "M 54.2,32.7 L 51.1,34.4 L 54.2,32.7 L 54.5,33.1 L 51.7,36.6 L 54.5,33.1 L 54.9,33.5 L 53.6,36.6",
                    "running_stitch_length": 1.1,
                    "bean_repeats": 0,
                    "z_color": "#67e8f9",
                }
            ],
            "temp_label_pos": (35.8, 20.6),
            "subtitle": "Organisches Fell (Stagger 3.7 + Jitter) · 0,26 mm",
            "legend_rows": [
                ("#0284c7", "#082f49", "01 Körper & Schwanz", "Durchgehend Tatami -38° · Random-Split"),
                ("#0ea5e9", "#082f49", "02 Beine, Kopf & Gesicht", "Auge, Schnauze & Lächeln als Satin"),
                ("#a78bfa", "#3b0764", "04 Mütze & Bommel", "Rippen 0,28 mm · Bommel Ø 0,9 mm"),
            ],
        }

    if slug == "03-eistaucher":
        pom = (29.75, 24.35, 1.42, 1.32)
        pom_excl = ellipse_mask(h, w, to_px, pom[0], pom[1], pom[2] + 0.40, pom[3] + 0.32)
        m_clean = cv2.bitwise_and(motif_mask, cv2.bitwise_not(pom_excl))

        # Exclude raster waterline and raster beak tip — we replace both with crisp 2-rail satins!
        water_excl = rect_mask(h, w, to_px, 16.0, 46.5, 56.0, 48.8)
        beak_excl = poly([(12.0, 29.8), (20.8, 29.8), (20.8, 34.0), (12.0, 34.0)])
        m_clean = cv2.bitwise_and(m_clean, cv2.bitwise_not(cv2.bitwise_or(water_excl, beak_excl)))

        r_dome = poly([(23.2, 24.5), (32.2, 26.8), (31.5, 29.6), (22.6, 26.8)])
        r_cuff = poly([(21.8, 26.2), (32.0, 29.4), (31.4, 32.4), (21.2, 28.8)])
        r_head = poly([(20.2, 28.5), (31.5, 31.8), (31.2, 36.2), (20.2, 35.8)])
        r_neck = poly([(20.2, 35.8), (31.2, 36.2), (30.5, 46.6), (19.5, 46.6)])

        parts = partition_masks(
            m_clean,
            [
                ("dome", r_dome),
                ("cuff", r_cuff),
                ("head", r_head),
                ("neck", r_neck),
            ],
            overlap_px=1,
        )

        beanie_dome = mask_to_svg_paths(parts["dome"], to_mm, min_area=20, eps_px=0.95, min_hole_area=30)
        beanie_cuff = mask_to_svg_paths(parts["cuff"], to_mm, min_area=20, eps_px=0.85, min_hole_area=25)

        waterline_d = polyline_satin_column_d([(18.2, 47.15), (53.2, 47.15)], half_w=0.62, n_rungs=5)
        beak_d = polyline_satin_column_d(
            [(21.4, 31.95), (17.0, 32.02), (13.0, 32.10)],
            half_w=[0.96, 0.58, 0.20],
            n_rungs=3,
        )

        body_segments = [
            {
                "id": "schwimmkoerper",
                "label": "Schwimmkörper & Schachbrett-Flügel (Guided)",
                "angle": -10,
                "underlay_angle": 80,
                "row_spacing": 0.22,
                "underlay": False,
                "z_color": "#0284c7",
                "is_guided": True,
                "guide_d": "M 29.5,43.8 C 36.5,40.2 45.0,40.2 53.5,43.8",
                "paths": mask_to_svg_paths(parts["__rest__"], to_mm, min_area=30, eps_px=1.0, min_hole_area=35),
            },
            {
                "id": "hals_kragen",
                "label": "Hals & Streifenkragen",
                "angle": 10,
                "underlay_angle": 100,
                "row_spacing": 0.22,
                "underlay": True,
                "underlay_spacing": 1.15,
                "underlay_inset": 0.35,
                "z_color": "#0ea5e9",
                "is_guided": False,
                "paths": mask_to_svg_paths(parts["neck"], to_mm, min_area=25, eps_px=1.0, min_hole_area=30),
            },
            {
                "id": "kopf",
                "label": "Kopf",
                "angle": 0,
                "underlay_angle": 90,
                "row_spacing": 0.22,
                "underlay": True,
                "underlay_spacing": 1.10,
                "underlay_inset": 0.35,
                "z_color": "#7dd3fc",
                "is_guided": False,
                "paths": mask_to_svg_paths(parts["head"], to_mm, min_area=25, eps_px=1.0, min_hole_area=30),
            },
        ]

        return {
            "pompom": pom,
            "beanie_dome": beanie_dome,
            "beanie_dome_angle": 26,
            "beanie_cuff": beanie_cuff,
            "beanie_cuff_angle": -64,
            "pre_satins": [
                {
                    "id": f"{slug}_01_wasserlinie",
                    "label": "Wasserlinie (2-Rail-Satin)",
                    "d": waterline_d,
                    "spacing": 0.36,
                    "pull": 0.08,
                    "z_color": "#22d3ee",
                }
            ],
            "body_segments": [s for s in body_segments if s["paths"]],
            "post_satins": [
                {
                    "id": f"{slug}_03_schnabel",
                    "label": "Spitzer Schnabel (konischer 2-Rail-Satin)",
                    "d": beak_d,
                    "spacing": 0.34,
                    "pull": 0.06,
                    "z_color": "#22d3ee",
                }
            ],
            "temp_label_pos": (35.8, 19.6),
            "subtitle": "Guided Gefieder + Satin-Schnabel · Stagger 3.7",
            "legend_rows": [
                ("#0284c7", "#082f49", "01 Körper & Hals", "Guided Flügel · Hals 10° · Kopf 0°"),
                ("#22d3ee", "#164e63", "02 Schnabel & Wasser", "Konischer 2-Rail-Satin · 0,34 mm"),
                ("#a78bfa", "#3b0764", "04 Mütze & Bommel", "Rippen -64° · Kuppel 26° · Radial"),
            ],
        }

    if slug == "02-teichmuschel":
        pom = (46.70, 19.96, 1.72, 1.52)
        pom_excl = ellipse_mask(h, w, to_px, pom[0], pom[1], pom[2] + 0.40, pom[3] + 0.35)
        m_clean = cv2.bitwise_and(motif_mask, cv2.bitwise_not(pom_excl))

        r_dome = poly([(39.8, 20.5), (48.2, 21.8), (47.5, 25.8), (39.0, 23.5)])
        r_cuff = poly([(38.2, 23.4), (48.2, 25.8), (47.8, 29.8), (37.8, 26.8)])

        parts = partition_masks(
            m_clean,
            [
                ("dome", r_dome),
                ("cuff", r_cuff),
            ],
            overlap_px=0,
        )

        beanie_dome = mask_to_svg_paths(parts["dome"], to_mm, min_area=25, eps_px=0.95, min_hole_area=30)
        beanie_cuff = mask_to_svg_paths(parts["cuff"], to_mm, min_area=25, eps_px=0.9, min_hole_area=25)

        # Extract individual concentric shell rings and order them INSIDE -> OUTSIDE!
        shell_mask = parts["__rest__"]
        cnts, hier = cv2.findContours(shell_mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        ring_items: list[tuple[float, str]] = []
        if hier is not None:
            h0 = hier[0]
            for i, c in enumerate(cnts):
                if h0[i][3] != -1:
                    continue
                area = cv2.contourArea(c)
                if area < 40:
                    continue
                x, y, bw, bh = cv2.boundingRect(c)
                _, y1_mm = to_mm(x, y + bh)
                # Build single component mask to convert cleanly with Chaikin smoothing
                cm = np.zeros((h, w), dtype=np.uint8)
                cv2.drawContours(cm, [c], -1, 255, thickness=cv2.FILLED)
                ch = h0[i][2]
                while ch != -1:
                    if cv2.contourArea(cnts[ch]) >= 40:
                        cv2.drawContours(cm, [cnts[ch]], -1, 0, thickness=cv2.FILLED)
                    ch = h0[ch][0]
                ps = mask_to_svg_paths(cm, to_mm, min_area=40, eps_px=1.05, min_hole_area=45)
                for p in ps:
                    ring_items.append((y1_mm, p))

        # Sort ascending by bottom-most y (umbo inner rings first -> outer rings last!)
        ring_items.sort(key=lambda t: t[0])
        inner_rings = [p for y1, p in ring_items if y1 < 39.5]
        outer_rings = [p for y1, p in ring_items if y1 >= 39.5]

        body_segments = [
            {
                "id": "ringe_innen",
                "label": "Innere Wachstumsringe (Umbo, innen → aussen)",
                "angle": 12,
                "underlay_angle": 102,
                "row_spacing": 0.23,
                "underlay": True,
                "underlay_spacing": 1.05,
                "underlay_inset": 0.35,
                "z_color": "#38bdf8",
                "is_guided": False,
                "paths": inner_rings,
            },
            {
                "id": "ringe_aussen",
                "label": "Äussere Schalenringe (Guided Bogen, innen → aussen)",
                "angle": 5,
                "underlay_angle": 95,
                "row_spacing": 0.23,
                "underlay": False,
                "z_color": "#0284c7",
                "is_guided": True,
                "guide_all": True,
                "guide_d": "M 20.5,35.5 C 28.0,47.5 47.5,47.5 52.8,37.0",
                "paths": outer_rings,
            },
        ]

        return {
            "pompom": pom,
            "beanie_dome": beanie_dome,
            "beanie_dome_angle": -66,
            "beanie_cuff": beanie_cuff,
            "beanie_cuff_angle": -66,
            "pre_satins": [],
            "body_segments": [s for s in body_segments if s["paths"]],
            "post_satins": [],
            "temp_label_pos": (35.8, 16.8),
            "subtitle": "Konzentrische Ringe (innen → aussen) · Guided",
            "legend_rows": [
                ("#38bdf8", "#082f49", "01 Innere Ringe (Umbo)", "Innen → aussen · 12° · 0,23 mm"),
                ("#0284c7", "#082f49", "02 Äussere Schalenringe", "Guided Bogen (orange) · 3D-Glanz"),
                ("#a78bfa", "#3b0764", "04 Mütze & Bommel", "Rippen -66° · Bommel Radial"),
            ],
        }

    if slug == "01-eisvogel":
        pom = (32.53, 15.26, 2.20, 1.88)
        pom_excl = ellipse_mask(h, w, to_px, pom[0], pom[1], pom[2] + 0.45, pom[3] + 0.35)
        m_clean = cv2.bitwise_and(motif_mask, cv2.bitwise_not(pom_excl))

        # Exclude raster beak (we build a razor-sharp tapered 2-rail satin dagger beak!)
        beak_excl = poly([(41.4, 23.2), (54.2, 23.2), (54.2, 27.4), (41.4, 27.4)])
        m_clean = cv2.bitwise_and(m_clean, cv2.bitwise_not(beak_excl))

        r_dome = poly([(28.5, 15.5), (41.2, 15.5), (41.2, 20.6), (28.5, 22.8)])
        r_cuff = poly([(28.5, 22.8), (41.2, 18.0), (43.5, 21.8), (30.0, 26.2)])
        r_head = poly([(35.0, 21.5), (44.0, 21.5), (44.0, 26.8), (35.0, 26.8)])
        r_twig = poly([(28.5, 45.8), (47.5, 41.8), (47.5, 49.0), (28.5, 53.5)])
        r_tail = poly([(21.5, 44.5), (28.8, 46.5), (28.8, 53.5), (21.5, 53.5)])
        r_wing = poly([
            (20.5, 25.0), (35.5, 24.5), (38.8, 28.5), (36.8, 36.5),
            (31.5, 43.5), (20.5, 46.5),
        ])

        parts = partition_masks(
            m_clean,
            [
                ("dome", r_dome),
                ("cuff", r_cuff),
                ("head", r_head),
                ("twig", r_twig),
                ("tail", r_tail),
                ("wing", r_wing),
            ],
            overlap_px=1,
        )

        beanie_dome = mask_to_svg_paths(parts["dome"], to_mm, min_area=25, eps_px=1.0, min_hole_area=40)
        beanie_cuff = mask_to_svg_paths(parts["cuff"], to_mm, min_area=25, eps_px=0.95, min_hole_area=30)

        beak_d = polyline_satin_column_d(
            [(40.5, 25.25), (47.0, 25.32), (53.2, 25.42)],
            half_w=[1.25, 0.72, 0.22],
            n_rungs=3,
        )

        # Elevated coverage density (0.21 mm) & tighter underlay (0.85 mm) for gold-yellow on orange twill!
        body_segments = [
            {
                "id": "ast_krallen",
                "label": "Ast & Krallen",
                "angle": 25,
                "underlay_angle": -65,
                "row_spacing": 0.21,
                "underlay": False,
                "z_color": "#22d3ee",
                "is_guided": False,
                "paths": mask_to_svg_paths(parts["twig"], to_mm, min_area=25, eps_px=0.95, min_hole_area=35),
            },
            {
                "id": "schwanzfedern",
                "label": "Schwanzfedern",
                "angle": -65,
                "underlay_angle": 25,
                "row_spacing": 0.21,
                "underlay": False,
                "z_color": "#06b6d4",
                "is_guided": False,
                "paths": mask_to_svg_paths(parts["tail"], to_mm, min_area=25, eps_px=0.95, min_hole_area=35),
            },
            {
                "id": "brust",
                "label": "Gewölbte Brust (Tatami -30° · Deckdichte 0,21 mm)",
                "angle": -30,
                "underlay_angle": 60,
                "row_spacing": 0.21,
                "underlay": True,
                "underlay_spacing": 0.85,
                "underlay_inset": 0.40,
                "z_color": "#0284c7",
                "is_guided": False,
                "paths": mask_to_svg_paths(parts["__rest__"], to_mm, min_area=35, eps_px=1.1, min_hole_area=120),
            },
            {
                "id": "fluegel",
                "label": "Angelegter Flügel (-62° · Deckdichte 0,21 mm)",
                "angle": -62,
                "underlay_angle": 28,
                "row_spacing": 0.21,
                "underlay": True,
                "underlay_spacing": 0.85,
                "underlay_inset": 0.40,
                "z_color": "#0ea5e9",
                "is_guided": False,
                "paths": mask_to_svg_paths(parts["wing"], to_mm, min_area=30, eps_px=1.05, min_hole_area=90),
            },
            {
                "id": "kopf",
                "label": "Kopf & Auge",
                "angle": 10,
                "underlay_angle": 100,
                "row_spacing": 0.21,
                "underlay": True,
                "underlay_spacing": 0.85,
                "underlay_inset": 0.35,
                "z_color": "#7dd3fc",
                "is_guided": False,
                "paths": mask_to_svg_paths(parts["head"], to_mm, min_area=25, eps_px=0.95, min_hole_area=30),
            },
        ]

        return {
            "pompom": pom,
            "beanie_dome": beanie_dome,
            "beanie_dome_angle": -18,
            "beanie_cuff": beanie_cuff,
            "beanie_cuff_angle": 72,
            "pre_satins": [],
            "body_segments": [s for s in body_segments if s["paths"]],
            "post_satins": [
                {
                    "id": f"{slug}_03_schnabel",
                    "label": "Dolchartiger Schnabel (konischer 2-Rail-Satin)",
                    "d": beak_d,
                    "spacing": 0.34,
                    "pull": 0.08,
                    "z_color": "#22d3ee",
                }
            ],
            "temp_label_pos": (55.4, 38.4),
            "subtitle": "Guided Brust + Flügel -62° · 0,21 mm",
            "legend_rows": [
                ("#0284c7", "#082f49", "01 Brust & Flügel", "Guided Brust · Flügel -62° · 0,21 mm"),
                ("#22d3ee", "#164e63", "02 Schnabel & Ast", "Dolch-Satin 0,34 mm · Ast 25°"),
                ("#a78bfa", "#3b0764", "04 Mütze & Bommel", "Rippen 72° · Kuppel -18° · Radial"),
            ],
        }

    raise ValueError(f"Unsupported badge slug: {slug}")


# ---------------------------------------------------------------------------
# SVG writers (abzeichen.svg + zonierung.svg)
# ---------------------------------------------------------------------------

def build_refined_abzeichen_svg(badge: dict, spec: dict) -> str:
    slug = badge["slug"]
    base_c = badge["base_color"]
    motif_c = badge["motif_color"]
    outer_d = rounded_diamond_path(DIAMOND_SIDE_MM, CORNER_RADIUS_MM)
    border_satin_d = build_diamond_satin_border_d(DIAMOND_SIDE_MM, CORNER_RADIUS_MM, width_mm=2.3)
    temp_cols = build_temp_satin_columns(slug)
    pom_cx, pom_cy, pom_rx, pom_ry = spec["pompom"]
    pompom_d = build_radial_pompom_satin_d(pom_cx, pom_cy, pom_rx, pom_ry)

    has_guided = any(seg.get("is_guided") for seg in spec["body_segments"])
    border_spacing = f"{badge['border_row_spacing_mm'] - 0.04:.2f}" if badge["border_row_spacing_mm"] >= 0.40 else f"{badge['border_row_spacing_mm']:.2f}"

    base_c_name = badge["base_color_name"]
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg"',
        '     xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"',
        '     xmlns:inkstitch="http://inkstitch.org/namespace"',
        f'     width="{CANVAS_MM:.1f}mm" height="{CANVAS_MM:.1f}mm"',
        f'     viewBox="0 0 {CANVAS_MM:.1f} {CANVAS_MM:.1f}">',
        f'  <title>{html.escape("Aare-Winterabzeichen " + badge["title"] + " (Ink/Stitch)")}</title>',
        f'  <desc>{html.escape(f"50,0 x 50,0 mm Raute auf {base_c_name}-Twill ({base_c}), 0 Farbwechsel, 1 Garnfarbe ({motif_c}). " + badge["notes"])}</desc>',
        "  <metadata>",
        "    <inkstitch:inkstitch_svg_version>4</inkstitch:inkstitch_svg_version>",
        "  </metadata>",
        "",
    ]

    if has_guided:
        lines += [
            "  <defs>",
            '    <marker id="inkstitch-guide-line-marker" orient="auto-start-reverse" refX="0" refY="0" overflow="visible">',
            '      <circle cx="0" cy="0" r="0.95" fill="#ff6b00" stroke="#0f172a" stroke-width="0.25" />',
            "    </marker>",
            "  </defs>",
            "",
        ]

    # Layer 00: Un-embroidered Twill Fabric Reference
    lines += [
        f'  <!-- Referenz-Trägerstoff: {html.escape(badge["base_color_name"])}-Twill (nicht gestickt) -->',
        '  <g id="layer_00_twill_stoff" inkscape:groupmode="layer" inkscape:label="00 Twill-Trägerstoff (nicht gestickt)">',
        f'    <path id="{slug}_00_twill"',
        f'          d="{outer_d}"',
        f'          style="fill:{base_c};stroke:none"',
        '          inkstitch:ignore_object="True" />',
        "  </g>",
        "",
    ]

    # Optional pre-body satin accents (e.g. waterline)
    if spec["pre_satins"]:
        lines += [
            '  <!-- Zone 01: Basis-Satin-Elemente -->',
            '  <g id="layer_01_basis_satin" inkscape:groupmode="layer" inkscape:label="01 Basis-Satin">',
        ]
        for ps in spec["pre_satins"]:
            lines += [
                f'    <path id="{ps["id"]}"',
                f'          d="{ps["d"]}"',
                f'          style="fill:none;stroke:{motif_c};stroke-width:0.25"',
                '          inkstitch:satin_column="True"',
                f'          inkstitch:zigzag_spacing_mm="{ps["spacing"]:.2f}"',
                f'          inkstitch:pull_compensation_mm="{ps["pull"]:.2f}"',
                '          inkstitch:center_walk_underlay="True"',
                '          inkstitch:trim_after="True" />',
            ]
        lines += ["  </g>", ""]

    # Layer 02: Anatomical Body Segments (Guided Fill + Tatami Stagger 3.7 + Jitter 25%)
    lines += [
        '  <!-- Zone 02: Anatomisch segmentiertes Hauptmotiv (Guided Fill + Tatami, Stagger 3.7) -->',
        '  <g id="layer_02_motiv_zonen" inkscape:groupmode="layer" inkscape:label="02 Motiv-Zonen (Guided Fill + Tatami, Stagger 3.7)">',
    ]
    for seg in spec["body_segments"]:
        seg_id = seg["id"]
        seg_angle = seg["angle"]
        seg_underlay = seg["underlay_angle"]
        row_sp = seg.get("row_spacing", 0.22)
        use_underlay = seg.get("underlay", True)
        ul_sp = seg.get("underlay_spacing", 1.15)
        ul_inset = seg.get("underlay_inset", 0.45)
        is_guided = seg.get("is_guided", False)
        guide_all = seg.get("guide_all", False)
        guide_d = seg.get("guide_d", "")

        lines.append(f'    <!-- Segment: {html.escape(seg["label"])} ({seg_angle}°{" · Guided Fill" if is_guided else ""}) -->')
        main_idx = max(range(len(seg["paths"])), key=lambda k: len(seg["paths"][k])) + 1
        for idx, d in enumerate(seg["paths"], start=1):
            if is_guided and guide_d and (guide_all or idx == main_idx):
                lines += [
                    f'    <g id="{slug}_02_{seg_id}_guided_{idx}">',
                    f'      <path id="{slug}_02_{seg_id}_{idx}"',
                    f'            d="{d}"',
                    f'            style="fill:{motif_c};fill-rule:evenodd;stroke:none"',
                    '            inkstitch:fill_method="guided_fill"',
                    '            inkstitch:guided_fill_strategy="0"',
                    f'            inkstitch:angle="{seg_angle}"',
                    f'            inkstitch:row_spacing_mm="{row_sp:.2f}"',
                    '            inkstitch:pull_compensation_mm="0.08"',
                    '            inkstitch:max_stitch_length_mm="4.50"',
                    '            inkstitch:staggers="3.7"',
                    '            inkstitch:random_split_phase="True"',
                    '            inkstitch:random_split_jitter_percent="25"',
                    '            inkstitch:min_random_split_length_mm="1.4"',
                    '            inkstitch:fill_underlay="False"',
                    '            inkstitch:trim_after="True" />',
                    f'      <path id="{slug}_02_{seg_id}_guide_{idx}"',
                    f'            d="{guide_d}"',
                    '            style="fill:none;stroke:#ff6b00;stroke-width:0.65;stroke-dasharray:1.6,0.9;stroke-linecap:round;marker-start:url(#inkstitch-guide-line-marker)" />',
                    "    </g>",
                ]
            else:
                biber_style = spec.get("biber_style", False)
                max_sl = seg.get("max_stitch_length", 4.50)
                exp_mm = seg.get("expand_mm")
                jitter_pct = 35 if biber_style else 25
                seed_val = spec.get("random_seed")
                is_last_seg_path = idx == len(seg["paths"])
                lines += [
                    f'    <path id="{slug}_02_{seg_id}_{idx}"',
                    f'          d="{d}"',
                    f'          style="fill:{motif_c};fill-rule:evenodd;stroke:none"',
                    '          inkstitch:fill_method="auto_fill"',
                    f'          inkstitch:angle="{seg_angle}"',
                    f'          inkstitch:row_spacing_mm="{row_sp:.2f}"',
                ]
                if exp_mm is not None:
                    lines.append(f'          inkstitch:expand_mm="{exp_mm:.2f}"')
                else:
                    lines.append('          inkstitch:pull_compensation_mm="0.06"')
                lines += [
                    f'          inkstitch:max_stitch_length_mm="{max_sl:.2f}"',
                    '          inkstitch:staggers="3.7"',
                    '          inkstitch:random_split_phase="True"',
                    f'          inkstitch:random_split_jitter_percent="{jitter_pct}"',
                    '          inkstitch:min_random_split_length_mm="1.4"',
                ]
                if seed_val is not None:
                    lines.append(f'          inkstitch:random_seed="{seed_val}"')
                if use_underlay:
                    lines += [
                        '          inkstitch:fill_underlay="True"',
                        f'          inkstitch:fill_underlay_angle="{seg_underlay}"',
                        f'          inkstitch:fill_underlay_row_spacing_mm="{ul_sp:.2f}"',
                        f'          inkstitch:fill_underlay_inset_mm="{ul_inset:.2f}"',
                    ]
                else:
                    lines.append('          inkstitch:fill_underlay="False"')
                if biber_style and not is_last_seg_path:
                    lines.append('          />')
                else:
                    lines.append('          inkstitch:trim_after="True" />')
    lines += ["  </g>", ""]

    # Optional post-body satin accents (e.g. tapered beaks) or Bean-Stitch detail strokes (e.g. whiskers)
    if spec["post_satins"] or spec.get("post_strokes"):
        lines += [
            '  <!-- Zone 03: Detail-Elemente -->',
            '  <g id="layer_03_detail_satin" inkscape:groupmode="layer" inkscape:label="03 Detail-Elemente">',
        ]
        for ps in spec["post_satins"]:
            cw = "True" if ps.get("center_walk", True) else "False"
            ta = '          inkstitch:trim_after="True" />' if ps.get("trim_after", True) else '          />'
            lines += [
                f'    <path id="{ps["id"]}"',
                f'          d="{ps["d"]}"',
                f'          style="fill:none;stroke:{motif_c};stroke-width:0.25"',
                '          inkstitch:satin_column="True"',
                f'          inkstitch:zigzag_spacing_mm="{ps["spacing"]:.2f}"',
                f'          inkstitch:pull_compensation_mm="{ps["pull"]:.2f}"',
                f'          inkstitch:center_walk_underlay="{cw}"',
                ta,
            ]
        for st in spec.get("post_strokes", []):
            rlen = st.get("running_stitch_length", 1.0)
            brep = st.get("bean_repeats", 1)
            lines += [
                f'    <path id="{st["id"]}"',
                f'          d="{st["d"]}"',
                f'          style="fill:none;stroke:{motif_c};stroke-width:0.42;stroke-linecap:round"',
                '          inkstitch:stroke_method="running_stitch"',
                f'          inkstitch:running_stitch_length_mm="{rlen:.1f}"',
                f'          inkstitch:bean_stitch_repeats="{brep}"',
                '          inkstitch:trim_after="True" />',
            ]
        lines += ["  </g>", ""]

    # Layer 04: Winter Beanie (cuff ribs without underlay + dome + radial pom-pom)
    biber_style = spec.get("biber_style", False)
    lines += [
        f'  <!-- Zone 04: Wintermütze (Bündchen {spec["beanie_cuff_angle"]}°, Kuppel {spec["beanie_dome_angle"]}°, Bommel radial) -->',
        '  <g id="layer_04_wintermuetze" inkscape:groupmode="layer" inkscape:label="04 Wintermütze &amp; radialer Bommel">',
    ]
    n_cuff = len(spec["beanie_cuff"])
    for idx, d in enumerate(spec["beanie_cuff"], start=1):
        cuff_trim = '          inkstitch:trim_after="True" />' if (not biber_style or idx == n_cuff) else '          />'
        lines += [
            f'    <path id="{slug}_04_cuff_{idx}"',
            f'          d="{d}"',
            f'          style="fill:{motif_c};fill-rule:evenodd;stroke:none"',
            '          inkstitch:fill_method="auto_fill"',
            f'          inkstitch:angle="{spec["beanie_cuff_angle"]}"',
            f'          inkstitch:row_spacing_mm="{"0.28" if biber_style else "0.22"}"',
        ]
        if not biber_style:
            lines.append('          inkstitch:pull_compensation_mm="0.0"')
        lines += [
            '          inkstitch:fill_underlay="False"',
            cuff_trim,
        ]
    dome_underlay = spec.get("beanie_dome_underlay", True)
    for idx, d in enumerate(spec["beanie_dome"], start=1):
        lines += [
            f'    <path id="{slug}_04_dome_{idx}"',
            f'          d="{d}"',
            f'          style="fill:{motif_c};fill-rule:evenodd;stroke:none"',
            '          inkstitch:fill_method="auto_fill"',
            f'          inkstitch:angle="{spec["beanie_dome_angle"]}"',
            f'          inkstitch:row_spacing_mm="{"0.26" if biber_style else "0.22"}"',
            '          inkstitch:expand_mm="0.08"' if biber_style else '          inkstitch:pull_compensation_mm="0.05"',
            f'          inkstitch:fill_underlay="{"True" if dome_underlay else "False"}"',
            f'          inkstitch:fill_underlay_inset_mm="{"0.35" if biber_style else "0.30"}"',
            '          inkstitch:trim_after="True" />',
        ]
    if biber_style:
        lines += [
            f'    <path id="{slug}_04_pompom_radial"',
            f'          d="{pompom_d}"',
            f'          style="fill:none;stroke:{motif_c};stroke-width:0.25"',
            '          inkstitch:satin_column="True"',
            '          inkstitch:zigzag_spacing_mm="0.38"',
            '          inkstitch:pull_compensation_mm="0.04"',
            '          inkstitch:short_stitch_distance_mm="0.45"',
            '          inkstitch:short_stitch_inset="20"',
            '          inkstitch:center_walk_underlay="False"',
            '          inkstitch:trim_after="True" />',
            "  </g>",
            "",
        ]
    else:
        lines += [
            f'    <path id="{slug}_04_pompom_radial"',
            f'          d="{pompom_d}"',
            f'          style="fill:none;stroke:{motif_c};stroke-width:0.25"',
            '          inkstitch:satin_column="True"',
            '          inkstitch:zigzag_spacing_mm="0.32"',
            '          inkstitch:pull_compensation_mm="0.05"',
            '          inkstitch:center_walk_underlay="False"',
            '          inkstitch:trim_after="True" />',
            "  </g>",
            "",
        ]

    # Layer 05: Crisp 2-Rail Satin Columns for Temperature Label
    lines += [
        f'  <!-- Zone 05: Temperatur «{badge["label"]}» als echte 2-Rail-Satinsäulen mit Fadenschnitt -->',
        f'  <g id="layer_05_temperatur" inkscape:groupmode="layer" inkscape:label="05 Temperatur {badge["label"]} (Satin)">',
    ]
    for tid, td in temp_cols:
        if biber_style:
            is_deg = tid.endswith("_deg")
            skip_trim = tid.endswith("_4_diag") or tid.endswith("_4_bar")
            lines += [
                f'    <path id="{tid}"',
                f'          d="{td}"',
                f'          style="fill:none;stroke:{motif_c};stroke-width:0.25"',
                '          inkstitch:satin_column="True"',
                f'          inkstitch:zigzag_spacing_mm="{"0.40" if is_deg else "0.38"}"',
                f'          inkstitch:pull_compensation_mm="{"0.0" if is_deg else "0.04"}"',
                '          inkstitch:center_walk_underlay="False"',
                '          />' if skip_trim else '          inkstitch:trim_after="True" />',
            ]
        else:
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
    lines += ["  </g>", ""]

    # Layer 06: Genuine 2-Rail Satin Merrowed-Edge Diamond Border (2.3 mm)
    lines += [
        '  <!-- Zone 06: Kettelrand als echte 2,3 mm 2-Rail-Satinsäule -->',
        '  <g id="layer_06_kettelrand" inkscape:groupmode="layer" inkscape:label="06 Kettelrand 2.3mm (2-Rail Satin)">',
        f'    <path id="{slug}_06_kettelrand"',
        f'          d="{border_satin_d}"',
        f'          style="fill:none;stroke:{motif_c};stroke-width:0.3"',
        '          inkstitch:satin_column="True"',
        f'          inkstitch:zigzag_spacing_mm="{border_spacing}"',
        '          inkstitch:pull_compensation_mm="0.20"',
        '          inkstitch:contour_underlay="True"',
        '          inkstitch:zigzag_underlay="True"',
        '          inkstitch:zigzag_underlay_spacing_mm="2.5" />',
        "  </g>",
        "</svg>",
        "",
    ]
    return "\n".join(lines)


def build_refined_zonierung_svg(badge: dict, spec: dict) -> str:
    outer_d = rounded_diamond_path(DIAMOND_SIDE_MM, CORNER_RADIUS_MM)
    border_d = rounded_diamond_path(DIAMOND_SIDE_MM - 0.5, CORNER_RADIUS_MM)
    base_c = badge["base_color"]
    pom_cx, pom_cy, pom_rx, pom_ry = spec["pompom"]

    c_hat = "#a78bfa"
    c_pom = "#e879f9"
    c_temp = "#facc15"
    c_border = "#f43f5e"

    seg_hatches: list[str] = []
    seg_paths_svg: list[str] = []
    guide_paths_svg: list[str] = []

    for seg in spec["body_segments"]:
        hid = f"h_{seg['id']}"
        seg_hatches.append(hatch_pattern_def(hid, "#082f49", seg["angle"], 1.7, 0.22))
        sd = " ".join(seg["paths"])
        seg_paths_svg.append(
            f'    <path d="{sd}" fill="{seg["z_color"]}" fill-opacity="0.92" fill-rule="evenodd" stroke="#082f49" stroke-width="0.22" />'
        )
        seg_paths_svg.append(
            f'    <path d="{sd}" fill="url(#{hid})" fill-rule="evenodd" stroke="none" />'
        )
        if seg.get("is_guided") and seg.get("guide_d"):
            gd = seg["guide_d"]
            guide_paths_svg.append(
                f'    <path d="{gd}" fill="none" stroke="#ff6b00" stroke-width="0.65" stroke-dasharray="1.6,0.9" stroke-linecap="round" />'
            )
            # Extract start point for orange marker dot
            first_pt = gd.split()[1]
            gx, gy = first_pt.split(",")
            guide_paths_svg.append(
                f'    <circle cx="{gx}" cy="{gy}" r="0.85" fill="#ff6b00" stroke="#0f172a" stroke-width="0.22" />'
            )

    satin_svg: list[str] = []
    for ps in spec["pre_satins"] + spec["post_satins"] + spec.get("post_strokes", []):
        satin_svg.append(
            f'    <path d="{ps["d"]}" fill="none" stroke="{ps["z_color"]}" stroke-width="0.55" stroke-linejoin="round" />'
        )

    hat_d = " ".join(spec["beanie_cuff"] + spec["beanie_dome"])
    tx, ty = spec["temp_label_pos"]

    legend_svg: list[str] = []
    y_cur = 8.5
    # Row 00: Twill
    legend_svg += [
        f'    <rect x="0" y="{y_cur:.1f}" width="3.6" height="2.6" rx="0.4" fill="{base_c}" stroke="#0f172a" stroke-width="0.2" />',
        f'    <text x="5" y="{y_cur + 1.4:.1f}" font-size="2.0" font-weight="bold" fill="#0f172a">00 Twill-Stoff</text>',
        f'    <text x="5" y="{y_cur + 3.7:.1f}" font-size="1.75" fill="#64748b">Unbestickte Basis · {base_c}</text>',
    ]
    y_cur += 7.0

    for col, stk, title, sub in spec["legend_rows"]:
        legend_svg += [
            f'    <rect x="0" y="{y_cur:.1f}" width="3.6" height="2.6" rx="0.4" fill="{col}" stroke="{stk}" stroke-width="0.2" />',
            f'    <text x="5" y="{y_cur + 1.4:.1f}" font-size="2.0" font-weight="bold" fill="#0f172a">{html.escape(title)}</text>',
            f'    <text x="5" y="{y_cur + 3.7:.1f}" font-size="1.65" fill="#64748b">{html.escape(sub)}</text>',
        ]
        y_cur += 7.0

    # Row 05: Temperature
    legend_svg += [
        f'    <rect x="0" y="{y_cur:.1f}" width="3.6" height="2.6" rx="0.4" fill="{c_temp}" stroke="#713f12" stroke-width="0.2" />',
        f'    <text x="5" y="{y_cur + 1.4:.1f}" font-size="2.0" font-weight="bold" fill="#0f172a">05 Text «{html.escape(badge["label"])}»</text>',
        f'    <text x="5" y="{y_cur + 3.7:.1f}" font-size="1.75" fill="#64748b">2-Rail-Satin · Trim nach Zeichen</text>',
    ]
    y_cur += 7.0

    # Row 06: Border
    legend_svg += [
        f'    <rect x="0" y="{y_cur:.1f}" width="3.6" height="2.6" rx="0.4" fill="{c_border}" stroke="#7f1d1d" stroke-width="0.2" />',
        f'    <text x="5" y="{y_cur + 1.4:.1f}" font-size="2.0" font-weight="bold" fill="#0f172a">06 Kettelrand</text>',
        f'    <text x="5" y="{y_cur + 3.7:.1f}" font-size="1.75" fill="#64748b">2-Rail-Satin 2,3 mm · 0,36 mm</text>',
    ]
    y_cur += 7.0

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg"',
        '     width="118mm" height="78mm" viewBox="0 0 118 78">',
        f'  <title>{html.escape("Zonierung: Aare-Winterabzeichen " + badge["title"])}</title>',
        "  <defs>",
        hatch_pattern_def("h_twill", "#ffffff", 45, 2.2, 0.14),
        *seg_hatches,
        hatch_pattern_def("h_hat", "#3b0764", spec["beanie_dome_angle"], 1.8, 0.22),
        "  </defs>",
        "",
        '  <rect x="0" y="0" width="118" height="78" rx="3" fill="#f8fafc" stroke="#cbd5e1" stroke-width="0.4" />',
        "",
        '  <g transform="translate(1, 1)">',
        f'    <path d="{outer_d}" fill="{base_c}" stroke="none" />',
        f'    <path d="{outer_d}" fill="url(#h_twill)" stroke="none" />',
        *seg_paths_svg,
        *guide_paths_svg,
        *satin_svg,
        f'    <path d="{hat_d}" fill="{c_hat}" fill-opacity="0.92" fill-rule="evenodd" stroke="#3b0764" stroke-width="0.22" />',
        f'    <path d="{hat_d}" fill="url(#h_hat)" fill-rule="evenodd" stroke="none" />',
        f'    <ellipse cx="{pom_cx:.2f}" cy="{pom_cy:.2f}" rx="{pom_rx:.2f}" ry="{pom_ry:.2f}" fill="{c_pom}" stroke="#701a75" stroke-width="0.25" />',
        f'    <text x="{tx:.1f}" y="{ty:.1f}" font-family="DejaVu Sans, sans-serif" font-size="6.4" font-weight="bold" fill="{c_temp}" stroke="#713f12" stroke-width="0.2" text-anchor="middle">{html.escape(badge["label"])}</text>',
        f'    <path d="{border_d}" fill="none" stroke="{c_border}" stroke-width="2.3" stroke-opacity="0.92" stroke-linejoin="round" />',
        f'    <text x="{VIEW_HALF:.1f}" y="74.2" font-family="DejaVu Sans, sans-serif" font-size="2.3" fill="#475569" text-anchor="middle">50,0 × 50,0 mm Raute · 0 Farbwechsel (Twill + 1 Garn)</text>',
        "  </g>",
        "",
        '  <g transform="translate(75, 11)" font-family="DejaVu Sans, sans-serif">',
        f'    <text x="0" y="0" font-size="3.2" font-weight="bold" fill="#0f172a">{html.escape(badge["title"])}</text>',
        f'    <text x="0" y="3.7" font-size="1.95" fill="#64748b">{html.escape(spec["subtitle"])}</text>',
        '    <line x1="0" y1="5.8" x2="38" y2="5.8" stroke="#cbd5e1" stroke-width="0.3" />',
        *legend_svg,
        f'    <line x1="0" y1="{y_cur:.1f}" x2="38" y2="{y_cur:.1f}" stroke="#cbd5e1" stroke-width="0.3" />',
        f'    <text x="0" y="{y_cur + 3.1:.1f}" font-size="1.8" fill="#475569">Einziges Garn:</text>',
        f'    <rect x="15.5" y="{y_cur + 1.1:.1f}" width="3.2" height="2.4" rx="0.4" fill="{badge["motif_color"]}" stroke="#0f172a" stroke-width="0.2" />',
        f'    <text x="19.6" y="{y_cur + 3.1:.1f}" font-size="1.8" font-family="DejaVu Sans Mono, monospace" fill="#0f172a">{badge["motif_color"]}</text>',
        "  </g>",
        "</svg>",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    for badge in data["badges"]:
        slug = badge["slug"]
        if slug in ("08-biber", "08-biber-rund"):
            continue
        spec = extract_badge_spec(badge)
        bdir = BADGES_DIR / slug
        (bdir / "abzeichen.svg").write_text(build_refined_abzeichen_svg(badge, spec), encoding="utf-8")
        (bdir / "zonierung.svg").write_text(build_refined_zonierung_svg(badge, spec), encoding="utf-8")
        seg_summary = {s["id"]: len(s["paths"]) for s in spec["body_segments"]}
        print(
            f"[{slug:16s}] segments={seg_summary} cuff={len(spec['beanie_cuff'])} dome={len(spec['beanie_dome'])} "
            f"pre_satin={len(spec['pre_satins'])} post_satin={len(spec['post_satins'])}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
