#!/usr/bin/env python3
"""Render all 8 Aare-Winterabzeichen from their Ink/Stitch SVG files.

Modes:
  - native:  Requires Ink/Stitch CLI + Inkscape to generate native realistic stitch
             previews and compile machine-ready .dst files.
  - preview: Rasterizes abzeichen.svg directly via rsvg-convert / Inkscape.
  - auto:    Attempts native Ink/Stitch rendering first, falling back cleanly to
             direct SVG rasterization with explicit per-badge provenance tracking.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "badges.json"
BADGES_DIR = ROOT / "badges"
BUILD_DIR = ROOT / "build"
RENDERED_DIR = BUILD_DIR / "rendered"
DST_DIR = BUILD_DIR / "dst"
PES_DIR = BUILD_DIR / "pes"
ZON_PNG_DIR = BUILD_DIR / "zonierung"

INKSTITCH_BIN_CANDIDATES = [
    os.environ.get("INKSTITCH_BIN", ""),
    "/usr/share/inkscape/extensions/inkstitch/bin/inkstitch",
    "/opt/inkstitch/bin/inkstitch",
    shutil.which("inkstitch") or "",
]


def find_inkstitch_bin() -> str | None:
    for cand in INKSTITCH_BIN_CANDIDATES:
        if cand and os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    return None


def rasterize_svg(svg_path: Path, png_out: Path, width: int = 900) -> bool:
    """Rasterize an SVG file using Inkscape or rsvg-convert."""
    rsvg_bin = shutil.which("rsvg-convert")
    inkscape_bin = shutil.which("inkscape")

    if inkscape_bin:
        cmd = [
            inkscape_bin,
            str(svg_path),
            "--export-type=png",
            f"--export-filename={png_out}",
            f"--export-width={width}",
            "--export-background=#ffffff",
            "--export-background-opacity=1",
        ]
        res = subprocess.run(cmd, capture_output=True, timeout=60)
        if res.returncode == 0 and png_out.is_file() and png_out.stat().st_size > 1000:
            return True

    if rsvg_bin:
        cmd = [
            rsvg_bin,
            "-w", str(width),
            "-b", "#ffffff",
            "-o", str(png_out),
            str(svg_path),
        ]
        res = subprocess.run(cmd, capture_output=True, timeout=60)
        if res.returncode == 0 and png_out.is_file() and png_out.stat().st_size > 1000:
            return True

    return False


def try_render_native_inkstitch(
    inkstitch_bin: str,
    svg_path: Path,
    png_out: Path,
    dst_out: Path,
    pes_out: Path | None = None,
) -> bool:
    """Invoke Ink/Stitch CLI to compile .dst/.pes + generate realistic stitch plan preview PNG."""
    inkscape_bin = shutil.which("inkscape")
    if not inkscape_bin:
        return False

    realistic_svg = BUILD_DIR / f"{svg_path.parent.name}.realistic.svg"
    try:
        # 1) Compile machine-ready DST file (Ink/Stitch v3.3.0 uses --extension=output --format=dst)
        dst_cmd = [inkstitch_bin, "--extension=output", "--format=dst", str(svg_path)]
        res_dst = subprocess.run(dst_cmd, capture_output=True, timeout=180)
        if res_dst.returncode == 0 and len(res_dst.stdout) > 512:
            dst_out.write_bytes(res_dst.stdout)
        else:
            print(
                f"[WARN] DST compile returned rc={res_dst.returncode}, bytes={len(res_dst.stdout)} "
                f"for {svg_path.name}: {res_dst.stderr.decode('utf-8', 'replace')[-600:]}",
                file=sys.stderr,
            )

        # 1b) Compile Brother PE100-compatible PES v1 file
        if pes_out is not None:
            pes_cmd = [inkstitch_bin, "--extension=output", "--format=pes", str(svg_path)]
            res_pes = subprocess.run(pes_cmd, capture_output=True, timeout=180)
            if res_pes.returncode == 0 and len(res_pes.stdout) > 512:
                pes_out.write_bytes(res_pes.stdout)
            else:
                print(
                    f"[WARN] PES compile returned rc={res_pes.returncode}, bytes={len(res_pes.stdout)} "
                    f"for {svg_path.name}: {res_pes.stderr.decode('utf-8', 'replace')[-600:]}",
                    file=sys.stderr,
                )

        # 2) Generate realistic 3D stitch plan SVG (centered, source layers hidden, no jumps)
        prev_cmd = [
            inkstitch_bin,
            "--extension=stitch_plan_preview",
            "--render-mode=realistic-vector",
            "--move-to-side=false",
            "--layer-visibility=hidden",
            "--render-jumps=false",
            "--visual-commands=false",
            "--overwrite=true",
            str(svg_path),
        ]
        res_prev = subprocess.run(prev_cmd, capture_output=True, timeout=180)
        if res_prev.returncode != 0 or b"<svg" not in res_prev.stdout:
            print(
                f"[ERROR] stitch_plan_preview failed rc={res_prev.returncode}, bytes={len(res_prev.stdout)} "
                f"for {svg_path.name}\n"
                f"  stderr: {res_prev.stderr.decode('utf-8', 'replace')[-1000:]}\n"
                f"  stdout_head: {res_prev.stdout[:300].decode('utf-8', 'replace')}",
                file=sys.stderr,
            )
            return False
        realistic_svg_text = res_prev.stdout.decode("utf-8", errors="replace")
        # Keep the un-embroidered twill reference fabric visible behind the 3D stitch plan
        if 'id="layer_00_twill_stoff"' in realistic_svg_text:
            import re
            realistic_svg_text = re.sub(
                r'(<g[^>]*id="layer_00_twill_stoff"[^>]*style=")[^"]*(")',
                r'\1display:inline\2',
                realistic_svg_text,
            )
            realistic_svg.write_text(realistic_svg_text, encoding="utf-8")
        else:
            realistic_svg.write_bytes(res_prev.stdout)
        print(
            f"  [inkstitch-svg] {svg_path.parent.name}: {len(res_prev.stdout) // 1024} KB realistic SVG",
            flush=True,
        )

        # 3) Rasterize realistic 3D SVG to PNG
        ok = rasterize_svg(realistic_svg, png_out, width=900)
        if not ok:
            print(f"[ERROR] Failed to rasterize {realistic_svg} ({realistic_svg.stat().st_size} bytes)", file=sys.stderr)
        return ok
    except Exception as exc:
        print(f"[WARN] Native Ink/Stitch render failed for {svg_path}: {exc}", file=sys.stderr)
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Render Aare winter badges from Ink/Stitch SVGs.")
    parser.add_argument("--mode", choices=["auto", "native", "preview"], default="auto")
    parser.add_argument(
        "--badges",
        default="",
        help="Comma-separated list of badge slugs to render (default: all badges in data/badges.json)",
    )
    args = parser.parse_args()

    RENDERED_DIR.mkdir(parents=True, exist_ok=True)
    DST_DIR.mkdir(parents=True, exist_ok=True)
    PES_DIR.mkdir(parents=True, exist_ok=True)
    ZON_PNG_DIR.mkdir(parents=True, exist_ok=True)

    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    selected = [s.strip() for s in args.badges.split(",") if s.strip()]
    badges = [b for b in data["badges"] if not selected or b["slug"] in selected]
    if not badges:
        print(f"[ERROR] No matching badges for --badges={args.badges!r}", file=sys.stderr)
        return 1

    inkstitch_bin = find_inkstitch_bin()
    print(f"[render] mode={args.mode}, badges={[b['slug'] for b in badges]}, inkstitch_bin={inkstitch_bin or 'NOT_FOUND'}")

    if args.mode == "native" and not inkstitch_bin:
        print("[ERROR] --mode native requested, but Ink/Stitch binary was not found.", file=sys.stderr)
        return 2

    provenance: dict[str, dict] = {}
    for badge in badges:
        slug = badge["slug"]
        bdir = BADGES_DIR / slug
        svg_path = bdir / "abzeichen.svg"
        zon_svg_path = bdir / "zonierung.svg"
        png_out = RENDERED_DIR / f"{slug}.png"
        dst_out = DST_DIR / f"{slug}.dst"
        pes_out = PES_DIR / f"{slug}.pes"
        zon_png_out = ZON_PNG_DIR / f"{slug}.png"

        if not svg_path.is_file():
            print(f"[ERROR] Missing Ink/Stitch SVG: {svg_path}", file=sys.stderr)
            return 1

        used_engine = None
        if args.mode in ("native", "auto") and inkstitch_bin:
            if try_render_native_inkstitch(inkstitch_bin, svg_path, png_out, dst_out, pes_out):
                used_engine = "native_inkstitch"
            elif args.mode == "native":
                print(f"[ERROR] Native Ink/Stitch render failed for {slug}.", file=sys.stderr)
                return 3

        if used_engine is None:
            if not rasterize_svg(svg_path, png_out, width=900):
                print(f"[ERROR] Failed to rasterize {svg_path}.", file=sys.stderr)
                return 4
            used_engine = "svg_raster_preview"

        if zon_svg_path.is_file():
            rasterize_svg(zon_svg_path, zon_png_out, width=920)

        provenance[slug] = {
            "engine": used_engine,
            "svg_file": str(svg_path.relative_to(ROOT)),
            "rendered_png": str(png_out.relative_to(ROOT)),
            "dst_file": str(dst_out.relative_to(ROOT)) if dst_out.is_file() else None,
            "dst_compiled": dst_out.is_file(),
            "pes_file": str(pes_out.relative_to(ROOT)) if pes_out.is_file() else None,
            "pes_compiled": pes_out.is_file(),
        }
        print(f"  [{used_engine:18s}] {slug:16s} -> {png_out.name} (dst={dst_out.is_file()}, pes={pes_out.is_file()})")

    manifest = {
        "mode_requested": args.mode,
        "inkstitch_binary_detected": bool(inkstitch_bin),
        "badges": provenance,
    }
    (BUILD_DIR / "render_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("[render] Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
