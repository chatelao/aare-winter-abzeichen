#!/usr/bin/env python3
"""Render photorealistic 3D embroidery previews with 4 meaningful lighting directions
using davidmedeel/embroidery-render (CPU-only, Kajiya-Kay anisotropic thread shading).

Reads compiled DST files from build/dst/<slug>.dst and writes:
  - build/photoreal/<slug>/key_top_left.png       (135° az, 45° el — Studio Keylight)
  - build/photoreal/<slug>/rake_right.png         ( 15° az, 18° el — Low Raking Light)
  - build/photoreal/<slug>/overhead_zenith.png    ( 90° az, 78° el — Overhead Flat/Color Check)
  - build/photoreal/<slug>/cross_bottom_left.png  (225° az, 28° el — Opposite Cross/Sheen Light)
  - build/photoreal_manifest.json
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "badges.json"
BUILD_DIR = ROOT / "build"
DST_DIR = BUILD_DIR / "dst"
OUT_DIR = BUILD_DIR / "photoreal"

LIGHTING_VIEWS = [
    {
        "id": "key_top_left",
        "title": "Schräglicht oben-links",
        "subtitle": "Studio-Keylight · 135° / 45°",
        "description": "Ausgewogene Plastizität und natürlicher Satinglanz (Standard-Produktansicht).",
        "light_angle": 135.0,
        "light_elevation": 45.0,
    },
    {
        "id": "rake_right",
        "title": "Streiflicht rechts",
        "subtitle": "Raking Light · 15° / 18°",
        "description": "Flacher Einfallswinkel betont Relief, Fadenstapelung, Überlappungen und Dichtelücken.",
        "light_angle": 15.0,
        "light_elevation": 18.0,
    },
    {
        "id": "overhead_zenith",
        "title": "Auflicht / Zenital",
        "subtitle": "Top-Down · 90° / 78°",
        "description": "Minimale Schatten zur objektiven Prüfung von Deckkraft, Symmetrie und Voids.",
        "light_angle": 90.0,
        "light_elevation": 78.0,
    },
    {
        "id": "cross_bottom_left",
        "title": "Gegenlicht unten-links",
        "subtitle": "Cross-Light · 225° / 28°",
        "description": "Entgegengesetzter Winkel prüft den anisotropen Kajiya-Kay-Glanzwechsel (Fell, Bommel, Rand).",
        "light_angle": 225.0,
        "light_elevation": 28.0,
    },
]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Render 4-direction photorealistic embroidery views via embroidery-render."
    )
    parser.add_argument("--badges", default="", help="Comma-separated badge slugs (default: all)")
    parser.add_argument("--width", type=int, default=1100, help="Output PNG width in px")
    parser.add_argument("--supersample", type=int, default=2, help="Internal supersample factor (1-4)")
    parser.add_argument("--padding", type=float, default=3.5, help="Fabric margin around badge in mm")
    args = parser.parse_args()

    try:
        import pyembroidery
        from embroidery_renderer import RenderOptions, render_pattern
    except ImportError as exc:
        print(
            f"[ERROR] embroidery-render is not installed: {exc}\n"
            'Install with: pip install "embroidery-render @ git+https://github.com/davidmedeel/embroidery-render.git@v1.6.0"',
            file=sys.stderr,
        )
        return 2

    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    selected = [s.strip() for s in args.badges.split(",") if s.strip()]
    badges = [b for b in data["badges"] if not selected or b["slug"] in selected]
    if not badges:
        print(f"[ERROR] No matching badges for --badges={args.badges!r}", file=sys.stderr)
        return 1

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, dict] = {
        "engine": "davidmedeel/embroidery-render",
        "version": "1.6.0",
        "width": args.width,
        "supersample": args.supersample,
        "views": LIGHTING_VIEWS,
        "badges": {},
    }

    for badge in badges:
        slug = badge["slug"]
        dst_path = DST_DIR / f"{slug}.dst"
        if not dst_path.is_file():
            print(f"[ERROR] Missing compiled DST file: {dst_path}", file=sys.stderr)
            return 3

        pattern = pyembroidery.read(str(dst_path))
        badge_out = OUT_DIR / slug
        badge_out.mkdir(parents=True, exist_ok=True)

        # Single thread color on dyed woven twill fabric (0 color changes)
        # Note: if a future multi-color DST exists, pass both motif & base or expand palette.
        color_count = len(pattern.threadlist) if pattern.threadlist else 1
        colors = tuple([badge["motif_color"]] * max(1, color_count))

        rendered_views: list[dict] = []
        print(f"[photoreal] {slug} ({len(pattern.stitches)} stitches, dst={dst_path.name})")

        for view in LIGHTING_VIEWS:
            out_png = badge_out / f"{view['id']}.png"
            t0 = time.monotonic()
            opts = RenderOptions(
                width=args.width,
                padding=args.padding,
                supersample=args.supersample,
                bg="fabric",
                fabric_color=badge["base_color"],
                colors=colors,
                light_angle=view["light_angle"],
                light_elevation=view["light_elevation"],
                seed=42,
            )
            img = render_pattern(pattern, opts)
            img.save(out_png, "PNG", optimize=True)
            dt = time.monotonic() - t0
            print(
                f"  [{view['id']:18s}] az={view['light_angle']:5.1f}° el={view['light_elevation']:4.1f}° "
                f"-> {out_png.name} ({img.size[0]}x{img.size[1]}, {dt:.1f}s)",
                flush=True,
            )
            rendered_views.append(
                {
                    **view,
                    "file": f"photoreal/{slug}/{view['id']}.png",
                    "size_px": [img.size[0], img.size[1]],
                }
            )

        manifest["badges"][slug] = {
            "dst_file": str(dst_path.relative_to(ROOT)),
            "views": rendered_views,
        }

    manifest_path = BUILD_DIR / "photoreal_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"[photoreal] Done -> {manifest_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
