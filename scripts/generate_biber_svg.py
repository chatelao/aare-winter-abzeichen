#!/usr/bin/env python3
"""Generate refined multi-zone Ink/Stitch SVG and zoning SVG for the original 08-biber badge.

Improvements applied:
  - 50.0 x 50.0 mm diamond on dyed dark-navy twill fabric (#0F306C, ignore_object=True)
  - Genuine 2.3 mm 2-Rail Satin Column merrowed-edge diamond border
  - Crisp 2-Rail Satin Columns for "8°C" with center_walk_underlay + trim_after
  - Winter beanie split into:
      * Radial pom-pom (Bommel): closed circular 2-rail satin wheel radiating from center
      * Dome: horizontal (0°) fill with inset underlay
      * 7 individual vertical cuff ribs (82°, no underlay)
  - Paddle tail (Kelle) split into:
      * Smooth closed 2-rail satin rim (0.90 mm wide, stitches strictly perpendicular to border)
      * Crisp clipped diamond lattice bars at +58° and -18° (3-pass Bean-Stitch strictly parallel to bars)
  - Upper body / head / paws: fur-aligned fill angle (-18°, sweeping head -> rump/tail) with inset underlay
  - 2 front teeth: 90° no-underlay fill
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

# Pom-pom geometry measured from original.png
POM_CX, POM_CY = 27.08, 21.88
POM_RX, POM_RY = 1.62, 1.44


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


def contour_to_smooth_pts(contour: np.ndarray, to_mm, eps_px: float = 1.4, chaikin_iters: int = 2) -> list[tuple[float, float]]:
    peri = cv2.arcLength(contour, True)
    approx = cv2.approxPolyDP(contour, max(eps_px, 0.0016 * peri), True)
    if len(approx) < 3:
        return []
    pts = [to_mm(float(p[0][0]), float(p[0][1])) for p in approx]
    return chaikin_smooth(pts, iterations=chaikin_iters)


def pts_to_closed_d(pts: list[tuple[float, float]]) -> str:
    return "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in pts) + " Z"


def contour_to_smooth_d(contour: np.ndarray, to_mm, eps_px: float = 1.4, chaikin_iters: int = 2) -> str:
    pts = contour_to_smooth_pts(contour, to_mm, eps_px=eps_px, chaikin_iters=chaikin_iters)
    if not pts:
        return ""
    return pts_to_closed_d(pts)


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
    h_out = outer_side / 2.0
    h_in = inner_side / 2.0
    # Quadratic Bezier midpoint at t=0.5 for corner Q (h,h) between (h-r,h) and (h,h-r)
    out_corner = h_out - 0.25 * outer_r
    in_corner = h_in - 0.25 * inner_r
    diag_over = 1.5 * c
    rc_out = out_corner + diag_over
    rc_in = in_corner - diag_over

    def rot(x: float, y: float) -> tuple[float, float]:
        return (VIEW_HALF + (x - y) * c, VIEW_HALF + (x + y) * c)

    rung_pairs = [
        ((0, -(h_out + 1.2)), (0, -(h_in - 1.2))),
        ((h_out + 1.2, 0), (h_in - 1.2, 0)),
        ((0, h_out + 1.2), (0, h_in - 1.2)),
        ((-(h_out + 1.2), 0), (-(h_in - 1.2), 0)),
        ((-rc_out, -rc_out), (-rc_in, -rc_in)),
        ((rc_out, -rc_out), (rc_in, -rc_in)),
        ((rc_out, rc_out), (rc_in, rc_in)),
        ((-rc_out, rc_out), (-rc_in, rc_in)),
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


def build_radial_pompom_satin_d(
    cx: float = POM_CX,
    cy: float = POM_CY,
    rx: float = POM_RX,
    ry: float = POM_RY,
    r_inner: float = 0.45,
    steps: int = 28,
) -> str:
    """Build a closed circular 2-rail satin wheel so every stitch radiates from the center."""
    outer_pts = []
    inner_pts = []
    for i in range(steps):
        ang = 2.0 * math.pi * i / steps
        ca, sa = math.cos(ang), math.sin(ang)
        outer_pts.append((cx + rx * ca, cy + ry * sa))
        inner_pts.append((cx + r_inner * ca, cy + r_inner * sa))

    d_out = pts_to_closed_d(outer_pts)
    d_in = pts_to_closed_d(inner_pts)
    rungs = []
    for k in range(4):
        ang = 2.0 * math.pi * k / 4.0
        ca, sa = math.cos(ang), math.sin(ang)
        rungs.append(
            f"M {cx + (rx + 0.3) * ca:.2f},{cy + (ry + 0.3) * sa:.2f} "
            f"L {cx + max(0.02, r_inner * 0.4) * ca:.2f},{cy + max(0.02, r_inner * 0.4) * sa:.2f}"
        )
    return " ".join([d_out, d_in] + rungs)


def paired_open_arc_satin_d(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    half_w: float,
    start_deg: float,
    end_deg: float,
    steps: int = 32,
) -> str:
    """Build a 1-to-1 paired open 2-rail satin arc (0 rungs — prevents Ink/Stitch twisting)."""
    outer_pts: list[tuple[float, float]] = []
    inner_pts: list[tuple[float, float]] = []
    for i in range(steps + 1):
        ang = math.radians(start_deg + (end_deg - start_deg) * (i / steps))
        ca, sa = math.cos(ang), math.sin(ang)
        outer_pts.append((cx + (rx + half_w) * ca, cy + (ry + half_w) * sa))
        inner_pts.append((cx + max(0.18, rx - half_w) * ca, cy + max(0.18, ry - half_w) * sa))
    d_out = "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in outer_pts)
    d_in = "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in inner_pts)
    return f"{d_out} {d_in}"


def build_crossover_8_satin_d(
    cx: float = 31.90,
    cy_top: float = 14.28,
    rx_top: float = 1.24,
    ry_top: float = 1.18,
    cy_bot: float = 16.75,
    rx_bot: float = 1.40,
    ry_bot: float = 1.34,
    half_w: float = 0.44,
    steps_per_loop: int = 40,
) -> str:
    """Build a single continuous figure-8 satin ribbon (1-to-1 offset rails, 0 rungs)."""
    pts: list[tuple[float, float]] = []
    # Top loop CCW starting from shared waist (90° -> -270°)
    for i in range(steps_per_loop):
        ang = math.radians(90.0 - 360.0 * (i / steps_per_loop))
        pts.append((cx + rx_top * math.cos(ang), cy_top + ry_top * math.sin(ang)))
    # Bottom loop CW starting from shared waist (-90° -> 270°)
    for i in range(steps_per_loop + 1):
        ang = math.radians(-90.0 + 360.0 * (i / steps_per_loop))
        pts.append((cx + rx_bot * math.cos(ang), cy_bot + ry_bot * math.sin(ang)))

    n = len(pts)
    left: list[tuple[float, float]] = []
    right: list[tuple[float, float]] = []
    for i in range(n):
        p_prev = pts[max(0, i - 1)]
        p_next = pts[min(n - 1, i + 1)]
        tx, ty = p_next[0] - p_prev[0], p_next[1] - p_prev[1]
        L = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / L, tx / L
        left.append((pts[i][0] + half_w * nx, pts[i][1] + half_w * ny))
        right.append((pts[i][0] - half_w * nx, pts[i][1] - half_w * ny))

    d_left = "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in left)
    d_right = "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in right)
    return f"{d_left} {d_right}"


def build_temp_8c_satin_columns() -> list[tuple[str, str, str]]:
    """Mathematically crisp paired-rail satin columns for '8°C' matching original.png bbox."""
    eight = build_crossover_8_satin_d()
    degree = paired_open_arc_satin_d(cx=35.79, cy=13.97, rx=0.96, ry=0.94, half_w=0.34, start_deg=45, end_deg=405, steps=28)
    letter_c = paired_open_arc_satin_d(cx=40.15, cy=15.58, rx=2.08, ry=2.40, half_w=0.48, start_deg=48, end_deg=312, steps=32)

    return [
        ("08-biber_05_8", eight, "satin"),
        ("08-biber_05_deg", degree, "satin_deg"),
        ("08-biber_05_C", letter_c, "satin"),
    ]


def translate_svg_d(d: str, dx: float = 0.0, dy: float = 0.0) -> str:
    """Translate all absolute x,y coordinate pairs in an SVG path d-string."""
    if dx == 0.0 and dy == 0.0:
        return d
    out: list[str] = []
    for tok in d.split():
        if "," in tok and tok[0] not in "MLCQAZmlcqaz":
            xs, ys = tok.split(",", 1)
            out.append(f"{float(xs) + dx:.2f},{float(ys) + dy:.2f}")
        else:
            out.append(tok)
    return " ".join(out)


def circle_path_d(cx: float, cy: float, r: float, steps: int = 96) -> str:
    """Closed polygon approximation of a circle for twill base / zonierung."""
    pts = [
        (cx + r * math.cos(2.0 * math.pi * i / steps), cy + r * math.sin(2.0 * math.pi * i / steps))
        for i in range(steps)
    ]
    return "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in pts) + " Z"


def build_circular_satin_border_d(
    cx: float = VIEW_HALF,
    cy: float = VIEW_HALF,
    radius: float = 29.8,
    half_w: float = 1.20,
    steps: int = 96,
) -> str:
    """1-to-1 paired open circular 2-rail satin border (0 rungs, uniform radial stitching)."""
    return paired_open_arc_satin_d(
        cx=cx,
        cy=cy,
        rx=radius,
        ry=radius,
        half_w=half_w,
        start_deg=90.0,
        end_deg=450.0,
        steps=steps,
    )


def _sample_cubic_pts(
    p0: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float],
    p3: tuple[float, float],
    steps: int,
    include_start: bool = False,
) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    start_i = 0 if include_start else 1
    for i in range(start_i, steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def build_austrian_triple_wave_satin_d(
    cx: float = VIEW_HALF,
    cy: float = VIEW_HALF,
    border_r: float = 29.8,
    y_trough: float = 57.2,
    amp_y: float = 4.3,
    steps_per_half: int = 16,
) -> tuple[str, str]:
    """Single continuous 2-rail satin triple wave flowing rim-to-rim with softly breaking crests.

    Combines graceful, smooth curves with unmistakable left-curling breaking wave crests
    inspired by Austrian swimming badges, anchored directly into both sides of the Kettelrand.
    """
    dy_end = y_trough - cy
    half_span = math.sqrt(max(1.0, border_r**2 - dy_end**2))
    x_start = cx - half_span
    period = (2.0 * half_span) / 3.0

    upper_pts: list[tuple[float, float]] = []
    lower_pts: list[tuple[float, float]] = []
    trough_half_w = 0.68

    for k in range(3):
        xa = x_start + k * period
        xb = xa + period
        # Center crest slightly prouder (+0.35 mm) for circular harmony
        h_crest = amp_y + (0.35 if k == 1 else 0.0)
        y_top = y_trough - trough_half_w
        y_bot = y_trough + trough_half_w
        y_crest = y_trough - h_crest

        x_crest = xa + 0.42 * period
        x_lo = xa + 0.52 * period
        y_lo = y_crest + 2.30

        # Front half: smooth concave sweep curling left into softly breaking crest
        u1 = (
            (xa, y_top),
            (xa + 0.28 * period, y_top),
            (xa + 0.56 * period, y_trough - 2.45),
            (x_crest, y_crest),
        )
        l1 = (
            (xa, y_bot),
            (xa + 0.26 * period, y_bot + 0.10),
            (xa + 0.45 * period, y_trough - 0.15),
            (x_lo, y_lo),
        )
        # Back half: smooth convex shoulder gliding down into the next trough
        u2 = (
            (x_crest, y_crest),
            (xa + 0.65 * period, y_crest + 0.30),
            (xa + 0.75 * period, y_top),
            (xb, y_top),
        )
        l2 = (
            (x_lo, y_lo),
            (xa + 0.65 * period, y_lo + 0.55),
            (xa + 0.77 * period, y_bot + 0.10),
            (xb, y_bot),
        )

        upper_pts.extend(_sample_cubic_pts(*u1, steps=steps_per_half, include_start=(k == 0)))
        lower_pts.extend(_sample_cubic_pts(*l1, steps=steps_per_half, include_start=(k == 0)))
        upper_pts.extend(_sample_cubic_pts(*u2, steps=steps_per_half, include_start=False))
        lower_pts.extend(_sample_cubic_pts(*l2, steps=steps_per_half, include_start=False))

    d_up = "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in upper_pts)
    d_lo = "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in lower_pts)
    outline_pts = upper_pts + list(reversed(lower_pts))
    outline_d = "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in outline_pts) + " Z"
    return f"{d_up} {d_lo}", outline_d


def build_tail_satin_rim_and_lattice(tail_mask: np.ndarray, to_mm, to_px) -> tuple[str, list[str], list[tuple[float, float]]]:
    """Build a smooth 2-rail satin outer rim for the paddle tail and crisp clipped diagonal lattice bars.

    Outer rim: stitches run strictly perpendicular (satin) to the curved tail border.
    Lattice bars: 3-pass Bean-Stitch running strictly parallel to each diamond bar (+58° and -18°).
    """
    # Fill all interior diamond holes to get the pure outer silhouette of the paddle tail
    cnts, _ = cv2.findContours(tail_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    outer_cnt = max(cnts, key=cv2.contourArea)
    filled = np.zeros_like(tail_mask)
    cv2.drawContours(filled, [outer_cnt], -1, 255, thickness=cv2.FILLED)

    # Smooth silhouette gently before extracting outer & inner rails via distance transform
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    filled = cv2.morphologyEx(filled, cv2.MORPH_CLOSE, k)
    filled = cv2.morphologyEx(filled, cv2.MORPH_OPEN, k)

    # Compute exact inward distance (in px) for a ~0.98 mm satin rim width
    scale_px_per_mm = abs(to_px(10.0, 0.0)[0] - to_px(0.0, 0.0)[0]) / 10.0
    rim_width_mm = 0.98
    inset_px = max(6, int(round(rim_width_mm * scale_px_per_mm)))
    dist = cv2.distanceTransform(filled, cv2.DIST_L2, 5)
    inner_filled = (dist > inset_px).astype(np.uint8) * 255

    # Extract smooth outer & inner contours
    c_out, _ = cv2.findContours(filled, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    c_in, _ = cv2.findContours(inner_filled, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    outer_pts = contour_to_smooth_pts(max(c_out, key=cv2.contourArea), to_mm, eps_px=2.2, chaikin_iters=2)
    inner_pts = contour_to_smooth_pts(max(c_in, key=cv2.contourArea), to_mm, eps_px=2.0, chaikin_iters=2)

    # Rotate outer_pts to start at the bottom-left tail root (buried under the beaver's rump)
    start_idx = min(range(len(outer_pts)), key=lambda i: outer_pts[i][0] - outer_pts[i][1])
    outer_rot = outer_pts[start_idx:] + outer_pts[:start_idx]

    # Build 1-to-1 paired open rails (NO rungs needed — avoids Ink/Stitch v3.3.0 rung-pairing twist bug).
    # For each outer point, map strictly to the closest point on the inner contour, then gently smooth.
    inner_paired = [min(inner_pts, key=lambda q: (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2) for p in outer_rot]

    def pts_to_open_d(pts: list[tuple[float, float]]) -> str:
        return "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in pts)

    # Close geometrically back to the start point without SVG 'Z' so Ink/Stitch treats it as a clean open 2-rail column
    rim_satin_d = " ".join([
        pts_to_open_d(outer_rot + [outer_rot[0]]),
        pts_to_open_d(inner_paired + [inner_paired[0]]),
    ])

    # Compute closed rim midline for hidden travel routing beneath the later-stitched tail_rim satin
    rim_mid_pts: list[tuple[float, float]] = []
    for op in outer_pts:
        ip = min(inner_pts, key=lambda q: (q[0] - op[0]) ** 2 + (q[1] - op[1]) ** 2)
        rim_mid_pts.append((0.5 * (op[0] + ip[0]), 0.5 * (op[1] + ip[1])))

    # Generate two crisp families of parallel diagonal lattice lines embedded ~0.48 mm inside tail_rim
    # Measured from original.png via HoughLinesP: +58° and -18°
    lattice_clip = (dist > max(4, int(round(inset_px * 0.48)))).astype(np.uint8)
    ys, xs = np.where(filled > 0)
    cx_mm, cy_mm = to_mm(float(xs.mean()), float(ys.mean()))
    half_span = 16.0

    lattice_segs: list[tuple[tuple[float, float], tuple[float, float]]] = []
    for angle_deg, spacing_mm in [(58.0, 2.35), (-18.0, 2.35)]:
        ang = math.radians(angle_deg)
        tx, ty = math.cos(ang), math.sin(ang)    # along line
        nx, ny = -ty, tx                          # perpendicular offset
        for k_off in range(-9, 10):
            off = k_off * spacing_mm
            ox, oy = cx_mm + off * nx, cy_mm + off * ny
            in_seg: list[tuple[float, float]] = []
            ts = np.linspace(-half_span, half_span, 240)
            for t in ts:
                xm, ym = ox + t * tx, oy + t * ty
                px, py = to_px(xm, ym)
                inside = 0 <= px < lattice_clip.shape[1] and 0 <= py < lattice_clip.shape[0] and lattice_clip[py, px] > 0
                if inside:
                    in_seg.append((xm, ym))
                else:
                    if len(in_seg) >= 6:
                        p0, p1 = in_seg[0], in_seg[-1]
                        if math.hypot(p1[0] - p0[0], p1[1] - p0[1]) >= 1.2:
                            lattice_segs.append((p0, p1))
                    in_seg = []
            if len(in_seg) >= 6:
                p0, p1 = in_seg[0], in_seg[-1]
                if math.hypot(p1[0] - p0[0], p1[1] - p0[1]) >= 1.2:
                    lattice_segs.append((p0, p1))

    # Chain all lattice bars into ONE continuous serpentine path with travel stitches hidden on rim_mid_pts
    def nearest_mid_idx(pt: tuple[float, float]) -> int:
        return min(range(len(rim_mid_pts)), key=lambda i: (rim_mid_pts[i][0] - pt[0]) ** 2 + (rim_mid_pts[i][1] - pt[1]) ** 2)

    def rim_arc_pts(i0: int, i1: int) -> list[tuple[float, float]]:
        n = len(rim_mid_pts)
        fwd = (i1 - i0) % n
        bwd = (i0 - i1) % n
        if fwd <= bwd:
            return [rim_mid_pts[(i0 + k) % n] for k in range(fwd + 1)]
        return [rim_mid_pts[(i0 - k) % n] for k in range(bwd + 1)]

    def rim_arc_len(i0: int, i1: int) -> float:
        pts_arc = rim_arc_pts(i0, i1)
        return sum(math.hypot(pts_arc[k + 1][0] - pts_arc[k][0], pts_arc[k + 1][1] - pts_arc[k][1]) for k in range(len(pts_arc) - 1))

    lattice_paths: list[str] = []
    if lattice_segs and rim_mid_pts:
        remaining = list(lattice_segs)
        cur_p0, cur_p1 = remaining.pop(0)
        chain_pts: list[tuple[float, float]] = [cur_p0, cur_p1]
        cur_end = cur_p1

        while remaining:
            i_cur = nearest_mid_idx(cur_end)
            best_idx = 0
            best_rev = False
            best_cost = float("inf")
            for idx_s, (s0, s1) in enumerate(remaining):
                c0 = rim_arc_len(i_cur, nearest_mid_idx(s0))
                c1 = rim_arc_len(i_cur, nearest_mid_idx(s1))
                if c0 < best_cost:
                    best_cost = c0
                    best_idx = idx_s
                    best_rev = False
                if c1 < best_cost:
                    best_cost = c1
                    best_idx = idx_s
                    best_rev = True
            s0, s1 = remaining.pop(best_idx)
            nxt_start, nxt_end = (s1, s0) if best_rev else (s0, s1)
            i_nxt = nearest_mid_idx(nxt_start)
            # Route strictly along the rim midline so every transition hides under tail_rim satin
            chain_pts.extend(rim_arc_pts(i_cur, i_nxt))
            chain_pts.append(nxt_start)
            chain_pts.append(nxt_end)
            cur_end = nxt_end

        lattice_paths.append("M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in chain_pts))

    return rim_satin_d, lattice_paths, outer_pts


def mask_to_svg_paths(
    mask: np.ndarray,
    to_mm,
    min_area: float = 35.0,
    eps_px: float = 1.4,
    min_hole_area: float = 200.0,
) -> list[str]:
    """Convert a binary mask into a list of smooth evenodd SVG paths (preserving intentional holes only)."""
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
            if cv2.contourArea(contours[child]) >= min_hole_area:
                hd = contour_to_smooth_d(contours[child], to_mm, eps_px=1.0, chaikin_iters=2)
                if hd:
                    parts.append(hd)
            child = hier[child][0]
        paths.append(" ".join(parts))
    return paths


def extract_biber_zones(badge: dict) -> dict:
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

    # Slightly overlap the lower-left edge of the tail under the rump so zero dark-blue wedge gap appears
    # without thickening/twisting the satin rim rail
    tail_poly_mm = [
        (42.6, 51.5),
        (44.4, 46.8),
        (45.6, 41.8),
        (46.5, 35.0),
        (48.9, 28.0),
        (61.0, 28.0),
        (61.0, 52.0),
    ]
    tail_region = np.zeros((h, w), dtype=np.uint8)
    pts_px = np.array([to_px(x, y) for x, y in tail_poly_mm], dtype=np.int32)
    cv2.fillPoly(tail_region, [pts_px], 255)

    # Slightly narrower cut for the body so the furry rump overlaps cleanly on top of the tail rim
    body_cut_poly_mm = [
        (44.2, 51.5),
        (45.6, 46.8),
        (46.4, 41.5),
        (47.0, 35.0),
        (49.2, 28.0),
        (61.0, 28.0),
        (61.0, 52.0),
    ]
    body_cut_region = np.zeros((h, w), dtype=np.uint8)
    cv2.fillPoly(body_cut_region, [np.array([to_px(x, y) for x, y in body_cut_poly_mm], dtype=np.int32)], 255)

    contours, hierarchy = cv2.findContours(full_mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    hier = hierarchy[0]

    body_mask = np.zeros((h, w), dtype=np.uint8)
    dome_mask = np.zeros((h, w), dtype=np.uint8)
    beanie_cuff: list[str] = []
    teeth: list[str] = []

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

        # Skip raster-traced '8°C'
        if cy < 19.5 and 28.0 < cx < 44.5:
            continue

        comp = np.zeros((h, w), dtype=np.uint8)
        cv2.drawContours(comp, [cnt], -1, 255, thickness=cv2.FILLED)
        child = hier[i][2]
        while child != -1:
            cv2.drawContours(comp, [contours[child]], -1, 0, thickness=cv2.FILLED)
            child = hier[child][0]

        if 20.0 <= cy < 26.2 and cx < 31.0 and area > 1200:
            dome_mask = cv2.bitwise_or(dome_mask, comp)
        elif 25.5 <= cy < 30.2 and cx < 31.5 and area < 900:
            beanie_cuff.extend(mask_to_svg_paths(comp, to_mm, min_area=30, eps_px=0.9))
        elif 34.0 <= cy < 37.5 and cx < 19.5 and area < 600:
            teeth.extend(mask_to_svg_paths(comp, to_mm, min_area=20, eps_px=0.9))
        else:
            body_mask = cv2.bitwise_or(body_mask, comp)

    # Cut pom-pom cleanly off the top of the beanie dome (above y=22.90 mm)
    _, cut_py = to_px(POM_CX, 22.90)
    dome_only_mask = dome_mask.copy()
    dome_only_mask[:cut_py, :] = 0
    beanie_dome = mask_to_svg_paths(dome_only_mask, to_mm, min_area=30, eps_px=1.1)

    # Split body and paddle tail with clean overlap so no gap shows at the rump-tail seam
    tail_mask = cv2.bitwise_and(body_mask, tail_region)
    rump_body_mask = cv2.bitwise_and(body_mask, cv2.bitwise_not(body_cut_region))

    # Anatomically segment the beaver body along the built-in dark-navy fur creases:
    #   1. hinterschenkel (-55°): whole rounded thigh; back cut runs perpendicular to back curvature
    #                             from (41.8, 36.2) to inner hip crease (38.6, 39.0)
    #   2. pfote (8°):            front paws, belly & flat hind foot following arm/hip/ankle creases
    #   3. kopf (15°):            whole head & ear following the dark-navy cheek/chin contour
    #   4. ruecken (-25°):        clean remaining torso/shoulder/back
    # Stitch order: hinterschenkel -> ruecken -> kopf -> pfote
    def poly_mask(pts_mm: list[tuple[float, float]]) -> np.ndarray:
        m = np.zeros((h, w), dtype=np.uint8)
        cv2.fillPoly(m, [np.array([to_px(x, y) for x, y in pts_mm], dtype=np.int32)], 255)
        return m

    p_schenkel = poly_mask([
        (41.8, 36.2), (38.6, 39.0), (36.0, 39.6), (34.0, 41.0), (32.8, 43.2),
        (32.4, 45.6), (33.4, 48.0), (35.8, 48.6), (35.8, 52.5), (48.0, 52.5),
        (48.0, 35.0),
    ])
    p_kopf = poly_mask([
        (13.0, 26.5), (27.4, 26.5), (28.0, 30.2), (27.7, 33.0), (27.0, 35.0),
        (25.4, 36.6), (22.6, 38.0), (19.0, 38.4), (13.0, 38.4),
    ])
    p_pfote = poly_mask([
        (13.0, 38.4), (19.0, 38.4), (22.6, 38.0), (25.6, 39.4), (29.2, 40.6),
        (32.8, 41.2), (32.4, 45.6), (33.4, 48.0), (35.8, 48.6), (35.8, 52.5),
        (13.0, 52.5),
    ])

    # Mutually exclusive base partition + tiny ~0.2 mm seam dilation inside rump_body_mask
    # Combine Rücken + Hinterschenkel into ONE seamless guided_fill zone (zero hard cut on back!),
    # while Kopf (15°) and Pfote & Bauch (8°) stay separated along built-in dark-navy creases.
    m_schenkel_core = cv2.bitwise_and(rump_body_mask, p_schenkel)
    m_kopf_core = cv2.bitwise_and(cv2.bitwise_and(rump_body_mask, p_kopf), cv2.bitwise_not(m_schenkel_core))
    m_pfote_core = cv2.bitwise_and(
        cv2.bitwise_and(rump_body_mask, p_pfote),
        cv2.bitwise_not(cv2.bitwise_or(m_schenkel_core, m_kopf_core)),
    )
    m_ruecken_core = cv2.bitwise_and(
        rump_body_mask,
        cv2.bitwise_not(cv2.bitwise_or(cv2.bitwise_or(m_schenkel_core, m_kopf_core), m_pfote_core)),
    )
    m_back_thigh_core = cv2.bitwise_or(m_schenkel_core, m_ruecken_core)

    seam_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))

    def with_seam_overlap(core: np.ndarray) -> np.ndarray:
        return cv2.bitwise_and(cv2.dilate(core, seam_k, iterations=2), rump_body_mask)

    segment_defs = [
        ("ruecken_schenkel", "Rücken & Hinterschenkel", -35, 55, "#0284c7", with_seam_overlap(m_back_thigh_core), True),
        ("kopf", "Kopf", 15, 105, "#7dd3fc", with_seam_overlap(m_kopf_core), False),
        ("pfote", "Pfote & Bauch", 8, 98, "#0ea5e9", with_seam_overlap(m_pfote_core), False),
    ]

    # Measure component areas in mm^2 so tiny subpaths (< 5 mm^2) skip underlay
    def mask_component_paths_with_area(seg_mask: np.ndarray, min_area_px: float = 120.0, eps_px: float = 1.6, min_hole_area: float = 200.0) -> tuple[list[str], list[float]]:
        contours, hierarchy = cv2.findContours(seg_mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        if hierarchy is None or len(contours) == 0:
            return [], []
        hier = hierarchy[0]
        paths: list[str] = []
        areas_mm2: list[float] = []
        for i, cnt in enumerate(contours):
            if hier[i][3] != -1:
                continue
            area_px = cv2.contourArea(cnt)
            if area_px < min_area_px:
                continue
            outer_d = contour_to_smooth_d(cnt, to_mm, eps_px=eps_px, chaikin_iters=2)
            if not outer_d:
                continue
            parts = [outer_d]
            child = hier[i][2]
            while child != -1:
                if cv2.contourArea(contours[child]) >= min_hole_area:
                    hd = contour_to_smooth_d(contours[child], to_mm, eps_px=1.2, chaikin_iters=2)
                    if hd:
                        parts.append(hd)
                child = hier[child][0]
            paths.append(" ".join(parts))
            areas_mm2.append(area_px * (scale ** 2))
        return paths, areas_mm2

    body_segments: list[dict] = []
    for seg_id, seg_label, angle_deg, underlay_deg, z_color, seg_mask, is_guided in segment_defs:
        seg_paths, seg_areas = mask_component_paths_with_area(seg_mask, min_area_px=120.0, eps_px=1.6)
        if seg_paths:
            body_segments.append(
                {
                    "id": seg_id,
                    "label": seg_label,
                    "angle": angle_deg,
                    "underlay_angle": underlay_deg,
                    "z_color": z_color,
                    "is_guided": is_guided,
                    "paths": seg_paths,
                    "areas_mm2": seg_areas,
                }
            )

    tail_rim_d, tail_lattice_d, tail_outer_pts = build_tail_satin_rim_and_lattice(tail_mask, to_mm, to_px)

    return {
        "body_segments": body_segments,
        "body": [p for s in body_segments for p in s["paths"]],
        "teeth": teeth,
        "beanie_cuff": beanie_cuff,
        "beanie_dome": beanie_dome,
        "pompom_d": build_radial_pompom_satin_d(),
        "tail_rim_d": tail_rim_d,
        "tail_lattice_d": tail_lattice_d,
        "tail_outer_pts": tail_outer_pts,
    }


def build_abzeichen_svg(badge: dict, zones: dict, variant: str = "diamond") -> str:
    is_round = variant == "round"
    slug = badge["slug"]
    dx = -0.4 if is_round else 0.0
    dy = -2.0 if is_round else 0.0
    tr = (lambda d: translate_svg_d(d, dx, dy)) if is_round else (lambda d: d)

    base_c = badge["base_color"]
    motif_c = badge["motif_color"]
    if is_round:
        outer_d = circle_path_d(VIEW_HALF, VIEW_HALF, 30.0)
        border_satin_d = build_circular_satin_border_d(VIEW_HALF, VIEW_HALF, radius=29.8, half_w=1.20, steps=96)
        wave_satin_d, _ = build_austrian_triple_wave_satin_d(border_r=29.8, y_trough=57.2, amp_y=4.3)
        desc_text = (
            f"Kreisrundes Abzeichen (Ø 62,0 mm) auf dunkelblauem Twill ({base_c}), 0 Farbwechsel, "
            f"1 Garnfarbe ({motif_c}). Gleicher Biber + 8°C Emblem sowie eine weiche, von Rand zu Rand "
            f"durchgehende Dreifachwelle als einzelne 2-Rail-Satinsäule."
        )
    else:
        outer_d = rounded_diamond_path(DIAMOND_SIDE_MM, CORNER_RADIUS_MM)
        border_satin_d = build_diamond_satin_border_d(DIAMOND_SIDE_MM, CORNER_RADIUS_MM, width_mm=2.3)
        wave_satin_d = ""
        desc_text = (
            f"50,0 x 50,0 mm Raute auf dunkelblauem Twill ({base_c}), 0 Farbwechsel, 1 Garnfarbe ({motif_c}). "
            f"Rücken & Hinterschenkel nahtlos als Guided Fill (Parallel Offset, Underlay +55°, Stagger 3.7); "
            f"Kopf (15°) & Pfote (8°) als Tatami entlang der Fellfalten."
        )
    temp_cols = build_temp_8c_satin_columns()

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg"',
        '     xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"',
        '     xmlns:inkstitch="http://inkstitch.org/namespace"',
        f'     width="{CANVAS_MM:.1f}mm" height="{CANVAS_MM:.1f}mm"',
        f'     viewBox="0 0 {CANVAS_MM:.1f} {CANVAS_MM:.1f}">',
        f'  <title>{html.escape("Aare-Winterabzeichen " + badge["title"] + " (Ink/Stitch)")}</title>',
        f'  <desc>{html.escape(desc_text)}</desc>',
        "  <metadata>",
        "    <inkstitch:inkstitch_svg_version>4</inkstitch:inkstitch_svg_version>",
        "  </metadata>",
        "",
        "  <defs>",
        '    <marker id="inkstitch-guide-line-marker" orient="auto-start-reverse" refX="0" refY="0" overflow="visible">',
        '      <circle cx="0" cy="0" r="0.95" fill="#ff6b00" stroke="#0f172a" stroke-width="0.25" />',
        "    </marker>",
        "  </defs>",
        "",
        '  <!-- Referenz-Trägerstoff: Dunkelblauer Twill (nicht gestickt) -->',
        '  <g id="layer_00_twill_stoff" inkscape:groupmode="layer" inkscape:label="00 Twill-Trägerstoff (nicht gestickt)">',
        f'    <path id="{slug}_00_twill"',
        f'          d="{outer_d}"',
        f'          style="fill:{base_c};stroke:none"',
        '          inkstitch:ignore_object="True" />',
        "  </g>",
        "",
        '  <!-- Zone 01a: Kellen-Rautengitter (+58° / -18°, Trim nur am letzten Steg; Übergänge verschwinden unter tail_rim) -->',
        '  <g id="layer_03_biberschwanz_gitter" inkscape:groupmode="layer" inkscape:label="01a Kelle Rautengitter (Bean-Stitch)">',
    ]
    n_lat = len(zones["tail_lattice_d"])
    for idx, ld in enumerate(zones["tail_lattice_d"], start=1):
        trim_attr = '          inkstitch:trim_after="True" />' if idx == n_lat else '          />'
        lines += [
            f'    <path id="{slug}_03_lat_{idx}"',
            f'          d="{tr(ld)}"',
            f'          style="fill:none;stroke:{motif_c};stroke-width:0.45;stroke-linecap:round"',
            '          inkstitch:stroke_method="running_stitch"',
            '          inkstitch:running_stitch_length_mm="1.4"',
            '          inkstitch:bean_stitch_repeats="1"',
            trim_attr,
        ]
    lines += [
        "  </g>",
        "",
        '  <!-- Zone 01b: Kellen-Rand (geschlossene 2-Rail-Satinsäule, 0,98 mm breit, Stiche senkrecht zum Rand) -->',
        '  <g id="layer_03_biberschwanz_rand" inkscape:groupmode="layer" inkscape:label="01b Kelle Rand (Satin)">',
        f'    <path id="{slug}_03_tail_rim"',
        f'          d="{tr(zones["tail_rim_d"])}"',
        f'          style="fill:none;stroke:{motif_c};stroke-width:0.25"',
        '          inkstitch:satin_column="True"',
        '          inkstitch:zigzag_spacing_mm="0.38"',
        '          inkstitch:pull_compensation_mm="0.04"',
        '          inkstitch:center_walk_underlay="False"',
        '          inkstitch:trim_after="True" />',
        "  </g>",
        "",
        '  <!-- Zone 02: Biberkörper (Rücken+Schenkel als Guided Fill mit Underlay, Kopf & Pfote als Tatami; Stagger 3.7, 0.26 mm) -->',
        '  <g id="layer_01_biber_koerper" inkscape:groupmode="layer" inkscape:label="02 Biberkörper (Guided Fill + Tatami, Stagger 3.7)">',
    ]

    for seg_i, seg in enumerate(zones["body_segments"]):
        seg_id = seg["id"]
        seg_angle = seg["angle"]
        seg_underlay = seg["underlay_angle"]
        is_guided = seg.get("is_guided", False)
        areas_mm2 = seg.get("areas_mm2", [100.0] * len(seg["paths"]))
        n_paths = len(seg["paths"])
        is_last_seg = seg_i == len(zones["body_segments"]) - 1
        lines.append(f'    <!-- Segment: {html.escape(seg["label"])} ({seg_angle}°{" · Guided Fill" if is_guided else ""}) -->')
        main_idx = max(range(n_paths), key=lambda k: len(seg["paths"][k])) + 1
        for idx, d in enumerate(seg["paths"], start=1):
            area_mm2 = areas_mm2[idx - 1]
            use_underlay = area_mm2 >= 5.0
            is_last_in_zone = (is_last_seg or seg_id == "kopf") and (idx == n_paths)
            trim_suffix_flat = '          inkstitch:trim_after="True" />' if is_last_in_zone else '          />'

            if is_guided and idx == main_idx:
                lines += [
                    f'    <path id="{slug}_01_{seg_id}_{idx}"',
                    f'          d="{tr(d)}"',
                    f'          style="fill:{motif_c};fill-rule:evenodd;stroke:none"',
                    '          inkstitch:fill_method="auto_fill"',
                    f'          inkstitch:angle="{seg_angle}"',
                    '          inkstitch:row_spacing_mm="0.26"',
                    '          inkstitch:expand_mm="0.15"',
                    '          inkstitch:max_stitch_length_mm="3.20"',
                    '          inkstitch:staggers="3.7"',
                    '          inkstitch:random_split_phase="True"',
                    '          inkstitch:random_split_jitter_percent="35"',
                    '          inkstitch:min_random_split_length_mm="1.4"',
                    '          inkstitch:random_seed="8"',
                    '          inkstitch:fill_underlay="True"',
                    f'          inkstitch:fill_underlay_angle="{seg_underlay}"',
                    '          inkstitch:fill_underlay_row_spacing_mm="1.15"',
                    '          inkstitch:fill_underlay_inset_mm="0.45"',
                    trim_suffix_flat,
                ]
            else:
                lines += [
                    f'    <path id="{slug}_01_{seg_id}_{idx}"',
                    f'          d="{tr(d)}"',
                    f'          style="fill:{motif_c};fill-rule:evenodd;stroke:none"',
                    '          inkstitch:fill_method="auto_fill"',
                    f'          inkstitch:angle="{seg_angle}"',
                    '          inkstitch:row_spacing_mm="0.26"',
                    '          inkstitch:expand_mm="0.15"',
                    '          inkstitch:max_stitch_length_mm="4.50"',
                    '          inkstitch:staggers="3.7"',
                    '          inkstitch:random_split_phase="True"',
                    '          inkstitch:random_split_jitter_percent="35"',
                    '          inkstitch:min_random_split_length_mm="1.4"',
                    '          inkstitch:random_seed="8"',
                ]
                if use_underlay:
                    lines += [
                        '          inkstitch:fill_underlay="True"',
                        f'          inkstitch:fill_underlay_angle="{seg_underlay}"',
                        '          inkstitch:fill_underlay_row_spacing_mm="1.15"',
                        '          inkstitch:fill_underlay_inset_mm="0.45"',
                    ]
                else:
                    lines.append('          inkstitch:fill_underlay="False"')
                lines.append(trim_suffix_flat)
    lines.append("  </g>")
    lines.append("")

    # Zone 03: 2 crisp front incisors as paired-rail satin columns (horizontal satin stitches, clean gap & trims)
    # Left tooth:  x ~ 16.18..17.31, y ~ 35.15..36.95 (shortened 12% from bottom)
    # Right tooth: x ~ 17.64..18.63, y ~ 35.40..37.03 (clean 0.50 mm gap between teeth, clear of chin)
    tooth_satins = [
        (
            f"{slug}_02_tooth_1",
            "M 16.18,35.15 L 16.43,36.95 M 17.08,35.10 L 17.31,36.90",
        ),
        (
            f"{slug}_02_tooth_2",
            "M 17.64,35.40 L 17.76,37.03 M 18.52,35.38 L 18.63,37.00",
        ),
    ]
    lines += [
        '  <!-- Zone 03: Nagezähne als zwei klare 2-Rail-Satinsäulen (waagerechte Satinstiche, sauberer Mittelspalt) -->',
        '  <g id="layer_02_nagezaehne" inkscape:groupmode="layer" inkscape:label="03 Nagezähne (2-Rail Satin)">',
    ]
    for tid, td in tooth_satins:
        lines += [
            f'    <path id="{tid}"',
            f'          d="{tr(td)}"',
            f'          style="fill:none;stroke:{motif_c};stroke-width:0.25"',
            '          inkstitch:satin_column="True"',
            '          inkstitch:zigzag_spacing_mm="0.34"',
            '          inkstitch:pull_compensation_mm="0.0"',
            '          inkstitch:center_walk_underlay="False"',
            '          inkstitch:trim_after="True" />',
        ]
    lines.append("  </g>")
    lines.append("")

    # Zone 04: Winter beanie cuff (7 vertical ribs, 0.28 mm) + dome (0° horizontal) + safe radial pom-pom (r_inner=0.45 mm)
    lines += [
        '  <!-- Zone 04: Wintermütze (7 Rippen 82° / 0,28 mm, Kuppel 0°, Bommel radial mit Ø 0,90 mm Innenloch) -->',
        '  <g id="layer_04_wintermuetze" inkscape:groupmode="layer" inkscape:label="04 Wintermütze &amp; radialer Bommel">',
    ]
    n_cuff = len(zones["beanie_cuff"])
    for idx, d in enumerate(zones["beanie_cuff"], start=1):
        trim_attr = '          inkstitch:trim_after="True" />' if idx == n_cuff else '          />'
        lines += [
            f'    <path id="{slug}_04_cuff_{idx}"',
            f'          d="{tr(d)}"',
            f'          style="fill:{motif_c};fill-rule:evenodd;stroke:none"',
            '          inkstitch:fill_method="auto_fill"',
            '          inkstitch:angle="82"',
            '          inkstitch:row_spacing_mm="0.28"',
            '          inkstitch:fill_underlay="False"',
            trim_attr,
        ]
    for idx, d in enumerate(zones["beanie_dome"], start=1):
        lines += [
            f'    <path id="{slug}_04_dome_{idx}"',
            f'          d="{tr(d)}"',
            f'          style="fill:{motif_c};fill-rule:evenodd;stroke:none"',
            '          inkstitch:fill_method="auto_fill"',
            '          inkstitch:angle="0"',
            '          inkstitch:row_spacing_mm="0.26"',
            '          inkstitch:expand_mm="0.08"',
            '          inkstitch:fill_underlay="True"',
            '          inkstitch:fill_underlay_inset_mm="0.35"',
            '          inkstitch:trim_after="True" />',
        ]
    lines += [
        f'    <path id="{slug}_04_pompom_radial"',
        f'          d="{tr(zones["pompom_d"])}"',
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

    # Zone 05: Crisp paired-rail satin columns for "8", round "°", and "C" (no center-walk on <1mm)
    lines += [
        '  <!-- Zone 05: Temperatur «8°C» als gepaarte 2-Rail-Satinsäulen (durchgehende 8, rundes °, C) -->',
        '  <g id="layer_05_temperatur" inkscape:groupmode="layer" inkscape:label="05 Temperatur 8°C (Satin)">',
    ]
    for tid, td, kind in temp_cols:
        out_tid = tid.replace("08-biber_", f"{slug}_")
        pull_c = "0.0" if kind == "satin_deg" else "0.04"
        spacing = "0.40" if kind == "satin_deg" else "0.38"
        lines += [
            f'    <path id="{out_tid}"',
            f'          d="{tr(td)}"',
            f'          style="fill:none;stroke:{motif_c};stroke-width:0.25"',
            '          inkstitch:satin_column="True"',
            f'          inkstitch:zigzag_spacing_mm="{spacing}"',
            f'          inkstitch:pull_compensation_mm="{pull_c}"',
            '          inkstitch:center_walk_underlay="False"',
            '          inkstitch:trim_after="True" />',
        ]
    lines.append("  </g>")
    lines.append("")

    if is_round:
        lines += [
            '  <!-- Zone 05b: Dreifachwelle unter dem Biber (einzelne 2-Rail-Satinsäule, inspiriert von österr. Schwimmabzeichen) -->',
            '  <g id="layer_05b_dreifachwelle" inkscape:groupmode="layer" inkscape:label="05b Dreifachwelle (1 Satinstich)">',
            f'    <path id="{slug}_05b_dreifachwelle"',
            f'          d="{wave_satin_d}"',
            f'          style="fill:none;stroke:{motif_c};stroke-width:0.25"',
            '          inkstitch:satin_column="True"',
            '          inkstitch:zigzag_spacing_mm="0.36"',
            '          inkstitch:pull_compensation_mm="0.12"',
            '          inkstitch:contour_underlay="True"',
            '          inkstitch:center_walk_underlay="False"',
            '          inkstitch:trim_after="True" />',
            "  </g>",
            "",
        ]

    # Zone 06: Genuine 2-Rail Satin Merrowed-Edge Border (Diamond or Circular)
    border_label = "06 Kettelrand Kreis 2.4mm (2-Rail Satin)" if is_round else "06 Kettelrand 2.3mm (2-Rail Satin)"
    border_comment = (
        "  <!-- Zone 06: Kreisrunder Kettelrand als echte 2,4 mm 2-Rail-Satinsäule (gepaarte Rails, 0 Rungs) -->"
        if is_round
        else "  <!-- Zone 06: Kettelrand als echte 2,3 mm 2-Rail-Satinsäule (alle 8 Rungs kreuzen exakt) -->"
    )
    lines += [
        border_comment,
        f'  <g id="layer_06_kettelrand" inkscape:groupmode="layer" inkscape:label="{border_label}">',
        f'    <path id="{slug}_06_kettelrand"',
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


def build_zonierung_svg(badge: dict, zones: dict, variant: str = "diamond") -> str:
    is_round = variant == "round"
    dx = -0.4 if is_round else 0.0
    dy = -2.0 if is_round else 0.0
    tr = (lambda d: translate_svg_d(d, dx, dy)) if is_round else (lambda d: d)

    if is_round:
        outer_d = circle_path_d(VIEW_HALF, VIEW_HALF, 30.0)
        border_d = circle_path_d(VIEW_HALF, VIEW_HALF, 29.8)
        _, wave_outline_d = build_austrian_triple_wave_satin_d(border_r=29.8, y_trough=57.2, amp_y=4.3)
    else:
        outer_d = rounded_diamond_path(DIAMOND_SIDE_MM, CORNER_RADIUS_MM)
        border_d = rounded_diamond_path(DIAMOND_SIDE_MM - 0.5, CORNER_RADIUS_MM)
        wave_outline_d = ""
    base_c = badge["base_color"]

    c_body = "#38bdf8"
    c_tail = "#22d3ee"
    c_hat = "#a78bfa"
    c_pom = "#e879f9"
    c_temp = "#facc15"
    c_wave = "#06b6d4"
    c_border = "#f43f5e"

    seg_hatches = []
    seg_paths_svg = []
    for seg in zones["body_segments"]:
        hid = f"h_{seg['id']}"
        seg_hatches.append(hatch_pattern_def(hid, "#082f49", seg["angle"], 1.7, 0.22))
        sd = " ".join(tr(p) for p in seg["paths"])
        seg_paths_svg.append(
            f'    <path d="{sd}" fill="{seg["z_color"]}" fill-opacity="0.92" fill-rule="evenodd" stroke="#082f49" stroke-width="0.22" />'
        )
        seg_paths_svg.append(
            f'    <path d="{sd}" fill="url(#{hid})" fill-rule="evenodd" stroke="none" />'
        )
    teeth_d = " ".join(tr(p) for p in zones["teeth"])
    hat_d = " ".join(tr(p) for p in zones["beanie_cuff"] + zones["beanie_dome"])
    tail_rim_outline = tr(pts_to_closed_d(zones["tail_outer_pts"]))
    lat_d = " ".join(tr(p) for p in zones["tail_lattice_d"])

    extra_wave_svg = (
        [f'    <path d="{wave_outline_d}" fill="{c_wave}" fill-opacity="0.95" stroke="#082f49" stroke-width="0.24" />']
        if is_round
        else []
    )
    footer_text = (
        "Ø 62,0 mm Kreis · 0 Farbwechsel (Twill + 1 Garn)"
        if is_round
        else "50,0 × 50,0 mm Raute · 0 Farbwechsel (Twill + 1 Garn)"
    )
    header_sub = "Rund · Dreifachwelle (Satin) · Stagger 3.7" if is_round else "Guided + Tatami · Stagger 3.7"
    wave_legend_text = "2-Rail-Satin · 8°C + Dreifachwelle" if is_round else "2-Rail-Satin · Trim nach Zeichen"

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg"',
        '     width="118mm" height="78mm" viewBox="0 0 118 78">',
        f'  <title>{html.escape("Zonierung: Aare-Winterabzeichen " + badge["title"])}</title>',
        "  <defs>",
        hatch_pattern_def("h_twill", "#ffffff", 45, 2.2, 0.14),
        *seg_hatches,
        hatch_pattern_def("h_hat", "#3b0764", 0, 1.8, 0.22),
        "  </defs>",
        "",
        '  <rect x="0" y="0" width="118" height="78" rx="3" fill="#f8fafc" stroke="#cbd5e1" stroke-width="0.4" />',
        "",
        '  <g transform="translate(1, 1)">',
        f'    <path d="{outer_d}" fill="{base_c}" stroke="none" />',
        f'    <path d="{outer_d}" fill="url(#h_twill)" stroke="none" />',
        *seg_paths_svg,
        f'    <path d="{teeth_d}" fill="{c_body}" fill-opacity="0.95" fill-rule="evenodd" stroke="#082f49" stroke-width="0.22" />',
        f'    <path d="{lat_d}" fill="none" stroke="{c_tail}" stroke-width="0.48" stroke-linecap="round" />',
        f'    <path d="{tail_rim_outline}" fill="none" stroke="{c_tail}" stroke-width="0.92" stroke-linejoin="round" />',
        f'    <path d="{hat_d}" fill="{c_hat}" fill-opacity="0.92" fill-rule="evenodd" stroke="#3b0764" stroke-width="0.22" />',
        f'    <path d="{hat_d}" fill="url(#h_hat)" fill-rule="evenodd" stroke="none" />',
        f'    <ellipse cx="{POM_CX + dx:.2f}" cy="{POM_CY + dy:.2f}" rx="{POM_RX:.2f}" ry="{POM_RY:.2f}" fill="{c_pom}" stroke="#701a75" stroke-width="0.25" />',
        f'    <text x="{36.0 + dx:.1f}" y="{18.0 + dy:.1f}" font-family="DejaVu Sans, sans-serif" font-size="6.8" font-weight="bold" fill="{c_temp}" stroke="#713f12" stroke-width="0.2" text-anchor="middle">8°C</text>',
        *extra_wave_svg,
        f'    <path d="{border_d}" fill="none" stroke="{c_border}" stroke-width="2.3" stroke-opacity="0.92" stroke-linejoin="round" />',
        f'    <text x="{VIEW_HALF:.1f}" y="74.2" font-family="DejaVu Sans, sans-serif" font-size="2.3" fill="#475569" text-anchor="middle">{footer_text}</text>',
        "  </g>",
        "",
        '  <g transform="translate(75, 11)" font-family="DejaVu Sans, sans-serif">',
        f'    <text x="0" y="0" font-size="3.2" font-weight="bold" fill="#0f172a">{html.escape(badge["title"])}</text>',
        f'    <text x="0" y="3.7" font-size="2.0" fill="#64748b">{header_sub}</text>',
        '    <line x1="0" y1="5.8" x2="38" y2="5.8" stroke="#cbd5e1" stroke-width="0.3" />',
        "",
        f'    <rect x="0" y="8.5" width="3.6" height="2.6" rx="0.4" fill="{base_c}" stroke="#0f172a" stroke-width="0.2" />',
        '    <text x="5" y="9.9" font-size="2.0" font-weight="bold" fill="#0f172a">00 Twill-Stoff</text>',
        f'    <text x="5" y="12.2" font-size="1.75" fill="#64748b">Unbestickte Basis · {base_c}</text>',
        "",
        f'    <rect x="0" y="15.5" width="3.6" height="2.6" rx="0.4" fill="{c_body}" stroke="#082f49" stroke-width="0.2" />',
        '    <text x="5" y="16.9" font-size="2.0" font-weight="bold" fill="#0f172a">02 Körper (Random-Tatami)</text>',
        '    <text x="5" y="19.2" font-size="1.65" fill="#64748b">Rücken -35° · Kopf 15° · Pfote 8°</text>',
        "",
        f'    <rect x="0" y="22.5" width="3.6" height="2.6" rx="0.4" fill="{c_tail}" stroke="#164e63" stroke-width="0.2" />',
        '    <text x="5" y="23.9" font-size="2.0" font-weight="bold" fill="#0f172a">03 Kelle (Rand + Gitter)</text>',
        '    <text x="5" y="26.2" font-size="1.75" fill="#64748b">Satin-Rand · Bean +58°/-18°</text>',
        "",
        f'    <rect x="0" y="29.5" width="3.6" height="2.6" rx="0.4" fill="{c_hat}" stroke="#3b0764" stroke-width="0.2" />',
        '    <text x="5" y="30.9" font-size="2.0" font-weight="bold" fill="#0f172a">04 Mütze &amp; Bommel</text>',
        '    <text x="5" y="33.2" font-size="1.75" fill="#64748b">Rippen 82° · Kuppel 0° · Radial</text>',
        "",
        f'    <rect x="0" y="36.5" width="3.6" height="2.6" rx="0.4" fill="{c_temp}" stroke="#713f12" stroke-width="0.2" />',
        f'    <text x="5" y="37.9" font-size="2.0" font-weight="bold" fill="#0f172a">{"05 «8°C» &amp; Dreifachwelle" if is_round else "05 Text «8°C»"}</text>',
        f'    <text x="5" y="40.2" font-size="1.75" fill="#64748b">{wave_legend_text}</text>',
        "",
        f'    <rect x="0" y="43.5" width="3.6" height="2.6" rx="0.4" fill="{c_border}" stroke="#7f1d1d" stroke-width="0.2" />',
        '    <text x="5" y="44.9" font-size="2.0" font-weight="bold" fill="#0f172a">06 Kettelrand</text>',
        f'    <text x="5" y="47.2" font-size="1.75" fill="#64748b">{"2-Rail-Satin Kreis 2,4 mm · 0,36 mm" if is_round else "2-Rail-Satin 2,3 mm · 0,36 mm"}</text>',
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
    print(
        "Extracted 08-biber zones:",
        {
            "body": len(zones["body"]),
            "teeth": len(zones["teeth"]),
            "beanie_cuff": len(zones["beanie_cuff"]),
            "beanie_dome": len(zones["beanie_dome"]),
            "tail_lattice_bars": len(zones["tail_lattice_d"]),
        },
    )

    (BIBER_DIR / "abzeichen.svg").write_text(build_abzeichen_svg(badge, zones, variant="diamond"), encoding="utf-8")
    (BIBER_DIR / "zonierung.svg").write_text(build_zonierung_svg(badge, zones, variant="diamond"), encoding="utf-8")
    print("Wrote badges/08-biber/abzeichen.svg and badges/08-biber/zonierung.svg")

    rund_matches = [b for b in data["badges"] if b["slug"] == "08-biber-rund"]
    if rund_matches:
        rund_badge = rund_matches[0]
        rund_dir = ROOT / "badges" / "08-biber-rund"
        rund_dir.mkdir(parents=True, exist_ok=True)
        (rund_dir / "abzeichen.svg").write_text(
            build_abzeichen_svg(rund_badge, zones, variant="round"), encoding="utf-8"
        )
        (rund_dir / "zonierung.svg").write_text(
            build_zonierung_svg(rund_badge, zones, variant="round"), encoding="utf-8"
        )
        print("Wrote badges/08-biber-rund/abzeichen.svg and badges/08-biber-rund/zonierung.svg")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
