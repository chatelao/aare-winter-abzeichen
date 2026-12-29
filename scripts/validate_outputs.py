#!/usr/bin/env python3
"""Validate all 8 badge directories, Ink/Stitch SVG namespaces, and generated site outputs."""

from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "badges.json"
INKSTITCH_NS = "http://inkstitch.org/namespace"


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate badge SVGs and built GitHub Pages site.")
    parser.add_argument("--site", default="_site", help="Path to built site directory")
    parser.add_argument("--badges", default="", help="Comma-separated list of badge slugs to validate")
    args = parser.parse_args()

    site_dir = Path(args.site)
    if not site_dir.is_absolute():
        site_dir = ROOT / site_dir

    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    selected = [s.strip() for s in args.badges.split(",") if s.strip()]
    badges = [b for b in data["badges"] if not selected or b["slug"] in selected]
    errors: list[str] = []

    for badge in badges:
        slug = badge["slug"]
        bdir = ROOT / "badges" / slug
        for fname in ("original.png", "zonierung.svg", "abzeichen.svg"):
            p = bdir / fname
            if not p.is_file() or p.stat().st_size == 0:
                errors.append(f"Missing or empty source file: {p}")

        # XML + Ink/Stitch namespace check
        ink_svg = bdir / "abzeichen.svg"
        if ink_svg.is_file():
            try:
                tree = ET.parse(ink_svg)
                root_el = tree.getroot()
                ink_attrs = [
                    k for el in root_el.iter() for k in el.attrib if k.startswith(f"{{{INKSTITCH_NS}}}")
                ]
                if len(ink_attrs) < 5:
                    errors.append(f"{ink_svg}: expected >=5 inkstitch:* attributes, found {len(ink_attrs)}")
                ver_el = root_el.find(f".//{{{INKSTITCH_NS}}}inkstitch_svg_version")
                if ver_el is None or (ver_el.text or "").strip() != "4":
                    errors.append(f"{ink_svg}: missing or invalid inkstitch:inkstitch_svg_version (expected 4)")
            except ET.ParseError as exc:
                errors.append(f"{ink_svg}: XML parse error: {exc}")

        zon_svg = bdir / "zonierung.svg"
        if zon_svg.is_file():
            try:
                ET.parse(zon_svg)
            except ET.ParseError as exc:
                errors.append(f"{zon_svg}: XML parse error: {exc}")

        # Site outputs
        for rel in (
            f"badges/{slug}/original.png",
            f"badges/{slug}/zonierung.svg",
            f"badges/{slug}/abzeichen.svg",
            f"rendered/{slug}.png",
        ):
            p = site_dir / rel
            if not p.is_file() or p.stat().st_size < 200:
                errors.append(f"Missing or tiny site asset: {p}")

    photoreal_manifest_path = ROOT / "build" / "photoreal_manifest.json"
    photoreal_count = 0
    if photoreal_manifest_path.is_file():
        photoreal_manifest = json.loads(photoreal_manifest_path.read_text(encoding="utf-8"))
        site_manifest = site_dir / "photoreal_manifest.json"
        if not site_manifest.is_file() or site_manifest.stat().st_size < 50:
            errors.append(f"Missing or tiny photoreal manifest in site: {site_manifest}")
        for badge in badges:
            slug = badge["slug"]
            views = photoreal_manifest.get("badges", {}).get(slug, {}).get("views", [])
            for view in views:
                rel = view.get("file", "")
                p = site_dir / rel
                if not rel or not p.is_file() or p.stat().st_size < 10_000:
                    errors.append(f"Missing or tiny photoreal render: {p}")
                else:
                    photoreal_count += 1

    density_manifest_path = ROOT / "build" / "density_manifest.json"
    density_count = 0
    if density_manifest_path.is_file():
        density_manifest = json.loads(density_manifest_path.read_text(encoding="utf-8"))
        site_density_manifest = site_dir / "density_manifest.json"
        if not site_density_manifest.is_file() or site_density_manifest.stat().st_size < 50:
            errors.append(f"Missing or tiny density manifest in site: {site_density_manifest}")
        for badge in badges:
            slug = badge["slug"]
            info = density_manifest.get("badges", {}).get(slug)
            if info:
                rel = info.get("file", "")
                p = site_dir / rel
                if not rel or not p.is_file() or p.stat().st_size < 10_000:
                    errors.append(f"Missing or tiny density heatmap: {p}")
                else:
                    density_count += 1

    overlap_manifest_path = ROOT / "build" / "overlap_manifest.json"
    overlap_count = 0
    if overlap_manifest_path.is_file():
        overlap_manifest = json.loads(overlap_manifest_path.read_text(encoding="utf-8"))
        site_overlap_manifest = site_dir / "overlap_manifest.json"
        if not site_overlap_manifest.is_file() or site_overlap_manifest.stat().st_size < 50:
            errors.append(f"Missing or tiny overlap manifest in site: {site_overlap_manifest}")
        for badge in badges:
            slug = badge["slug"]
            info = overlap_manifest.get("badges", {}).get(slug)
            if info:
                rel = info.get("file", "")
                p = site_dir / rel
                if not rel or not p.is_file() or p.stat().st_size < 10_000:
                    errors.append(f"Missing or tiny overlap map: {p}")
                else:
                    overlap_count += 1

    pes_count = 0
    for badge in badges:
        slug = badge["slug"]
        src_pes = ROOT / "build" / "pes" / f"{slug}.pes"
        if src_pes.is_file():
            site_pes = site_dir / "pes" / f"{slug}.pes"
            if not site_pes.is_file() or site_pes.stat().st_size < 200:
                errors.append(f"Missing or tiny PES file in site: {site_pes}")
            else:
                pes_count += 1

    index_html = site_dir / "index.html"
    if not index_html.is_file() or index_html.stat().st_size < 1000:
        errors.append(f"Missing or tiny site index: {index_html}")

    if errors:
        print("[validate] FAILED:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1

    print(
        f"[validate] OK — all {len(badges)} badge(s), SVGs, site outputs, "
        f"{pes_count} PES file(s), {photoreal_count} photoreal view(s), "
        f"{density_count} density heatmap(s), and {overlap_count} overlap map(s) verified."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
