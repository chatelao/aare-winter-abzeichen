#!/usr/bin/env python3
"""Generate a seamless endless-loop animated GIF of an embroidery badge with a slowly
orbiting light source using davidmedeel/embroidery-render's shading pipeline.

Caches the G-buffer, packed thread heights, relief gradients, ambient occlusion,
normals, fiber variation, and procedural woven fabric background once, then re-shades
only the light-dependent terms (self-shadow, drop-shadow, wrapped diffuse, Kajiya-Kay
specular) for each frame.

Output:
  build/photoreal/<slug>/orbit_light.gif
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "badges.json"
BUILD_DIR = ROOT / "build"
DST_DIR = BUILD_DIR / "dst"
OUT_DIR = BUILD_DIR / "photoreal"


def build_shared_palette(frames_rgb: list[Image.Image], colors: int = 128) -> Image.Image:
    """Build a single shared RGB palette across sample frames to avoid GIF flicker."""
    step = max(1, len(frames_rgb) // 4)
    samples = frames_rgb[::step][:4]
    w, h = samples[0].size
    strip = Image.new("RGB", (w * len(samples), h))
    for i, im in enumerate(samples):
        strip.paste(im, (i * w, 0))
    return strip.quantize(colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)


def render_orbit_gif(
    dst_path: Path,
    out_gif: Path,
    base_color: str,
    motif_color: str,
    *,
    width: int = 640,
    supersample: int = 2,
    padding: float = 3.5,
    frames: int = 36,
    duration_ms: int = 110,
    az_start: float = 135.0,
    el_mean: float = 36.0,
    el_amp: float = 18.0,
    palette_colors: int = 128,
    seed: int = 42,
) -> tuple[int, int, int, float]:
    import pyembroidery
    from embroidery_renderer import RenderOptions
    from embroidery_renderer.colorspace import linear_to_srgb
    from embroidery_renderer.geometry import compute_transform
    from embroidery_renderer.parser import extract_stitches
    from embroidery_renderer.renderer import (
        _downsample,
        _to_u8,
        background,
        close_pinholes,
        for_each_strip,
        lighting_fx,
        pack_threads,
        rasterize,
        shading,
    )

    t_start = time.monotonic()
    pattern = pyembroidery.read(str(dst_path))
    color_count = len(pattern.threadlist) if pattern.threadlist else 1
    colors = tuple([motif_color] * max(1, color_count))

    base_opts = RenderOptions(
        width=width,
        padding=padding,
        supersample=supersample,
        bg="fabric",
        fabric_color=base_color,
        colors=colors,
        light_angle=az_start,
        light_elevation=el_mean,
        seed=seed,
    )
    base_opts.validate()

    stitches = extract_stitches(
        pattern,
        colors=base_opts.colors,
        flip_y=base_opts.flip_y,
        auto_trim_mm=base_opts.auto_trim_mm,
        show_travel=base_opts.show_travel,
    )
    transform = compute_transform(stitches.bounds, base_opts)
    gb = rasterize(stitches, transform, base_opts)
    out_size = (transform.out_width, transform.out_height)

    # Precompute all light-independent buffers once.
    lengths = stitches.lengths
    pack_threads(gb, lengths, base_opts.packing, stitches.turn)
    grad = shading.relief_gradient(gb, base_opts)
    ao = lighting_fx.ambient_occlusion(gb, lengths, base_opts, stitches.turn)
    turn_dark = lighting_fx.turn_darkening(gb, lengths, stitches.turn, base_opts)
    variation = shading.thread_variation(gb, stitches.order, base_opts, stitches.turn)
    rng = np.random.default_rng(int(base_opts.seed))
    bg = background.make_background(gb.shape, gb.px_per_mm, base_opts, rng)

    normals = np.empty(gb.shape + (3,), np.float32)
    cavity_mod = np.empty(gb.shape, np.float32)

    def precompute_surface(sl: slice) -> None:
        part = gb.rows(sl)
        offset = shading.satin_phase_offset(part, stitches.order, stitches.turn, base_opts)
        normals[sl] = shading.normals_from(part, lengths, (grad[0][sl], grad[1][sl]), base_opts, offset)
        cav = shading.thread_cavity(part, base_opts, stitches.turn, lengths, offset)
        cav *= variation[sl]
        cavity_mod[sl] = cav

    for_each_strip(precompute_surface, gb.shape[0])

    alpha = gb.alpha
    inv_alpha = (1.0 - alpha).astype(np.float32, copy=False)
    premult = np.empty(gb.shape + (4,), np.float32)
    premult[..., 3] = 1.0
    rgb = np.empty(gb.shape + (3,), np.float32)

    t_cache = time.monotonic() - t_start
    print(f"  [cache] {gb.shape[1]}x{gb.shape[0]} internal G-buffer ready in {t_cache:.1f}s", flush=True)

    rendered_frames: list[Image.Image] = []
    for i in range(frames):
        phase = 2.0 * math.pi * i / frames
        az = (az_start + 360.0 * i / frames) % 360.0
        el = el_mean + el_amp * math.sin(phase)

        opts = base_opts.replace(light_angle=az, light_elevation=el)
        light, half = shading.light_vectors(opts)
        shadow = lighting_fx.self_shadow(gb, light, opts)
        shadow *= turn_dark
        cast = lighting_fx.drop_shadow(gb, light, opts)

        def shade_frame(sl: slice) -> None:
            part = gb.rows(sl)
            d = shading.wrapped_diffuse(normals[sl], light, opts.wrap)
            primary, secondary = shading.kajiya_kay(normals[sl], part.tangent, half, opts)
            lit, _ = shading.compose_lighting(
                part.color, ao[sl], d, primary, secondary, shadow[sl], opts
            )
            lit *= cavity_mod[sl][..., None]
            shading.highlight_shoulder(lit, opts.highlight_shoulder)
            rgb[sl] = lit

        for_each_strip(shade_frame, gb.shape[0])
        close_pinholes(rgb, alpha, gb.px_per_mm)
        np.multiply(rgb, alpha[..., None], out=premult[..., :3])
        if bg is not None:
            premult[..., :3] += bg * ((1.0 - cast) * inv_alpha)[..., None]

        small = _downsample(premult, out_size)
        out_rgb = _to_u8(linear_to_srgb(np.clip(small[..., :3], 0.0, 1.0)))
        rendered_frames.append(Image.fromarray(out_rgb, "RGB"))

        if (i + 1) % 6 == 0 or i + 1 == frames:
            print(
                f"  [frame {i + 1:2d}/{frames}] az={az:5.1f}° el={el:4.1f}° ({time.monotonic() - t_start:.1f}s elapsed)",
                flush=True,
            )

    palette_img = build_shared_palette(rendered_frames, colors=palette_colors)
    quantized = [
        im.quantize(palette=palette_img, dither=Image.Dither.FLOYDSTEINBERG)
        for im in rendered_frames
    ]

    out_gif.parent.mkdir(parents=True, exist_ok=True)
    quantized[0].save(
        out_gif,
        save_all=True,
        append_images=quantized[1:],
        duration=duration_ms,
        loop=0,
        optimize=True,
        disposal=1,
    )
    elapsed = time.monotonic() - t_start
    return out_size[0], out_size[1], out_gif.stat().st_size, elapsed


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Render a seamless orbiting-light animated GIF for badges."
    )
    parser.add_argument("--badges", default="", help="Comma-separated badge slugs (default: all)")
    parser.add_argument("--width", type=int, default=600, help="Output GIF width in px")
    parser.add_argument("--supersample", type=int, default=2, help="Internal supersample factor")
    parser.add_argument("--frames", type=int, default=36, help="Number of frames in full 360° loop")
    parser.add_argument("--duration-ms", type=int, default=110, help="Frame duration in ms")
    parser.add_argument("--colors", type=int, default=128, help="Shared GIF palette size")
    args = parser.parse_args()

    try:
        import pyembroidery  # noqa: F401
        import embroidery_renderer  # noqa: F401
    except ImportError as exc:
        print(f"[ERROR] embroidery-render is not installed: {exc}", file=sys.stderr)
        return 2

    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    selected = [s.strip() for s in args.badges.split(",") if s.strip()]
    badges = [b for b in data["badges"] if not selected or b["slug"] in selected]
    if not badges:
        print(f"[ERROR] No matching badges for --badges={args.badges!r}", file=sys.stderr)
        return 1

    for badge in badges:
        slug = badge["slug"]
        dst_path = DST_DIR / f"{slug}.dst"
        if not dst_path.is_file():
            print(f"[ERROR] Missing compiled DST file: {dst_path}", file=sys.stderr)
            return 3
        out_gif = OUT_DIR / slug / "orbit_light.gif"
        print(f"[gif] Rendering {slug} -> {out_gif.relative_to(ROOT)} ({args.frames} frames @ {args.width}px)")
        w, h, nbytes, elapsed = render_orbit_gif(
            dst_path,
            out_gif,
            badge["base_color"],
            badge["motif_color"],
            width=args.width,
            supersample=args.supersample,
            frames=args.frames,
            duration_ms=args.duration_ms,
            palette_colors=args.colors,
        )
        print(
            f"[gif] Done {out_gif.relative_to(ROOT)} "
            f"({w}x{h}, {nbytes / 1024:.0f} KiB, {elapsed:.1f}s)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
