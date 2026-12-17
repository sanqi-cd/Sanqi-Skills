#!/usr/bin/env python3
"""Validate the completeness and consistency of a Xiaohongshu delivery package."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

from render_carousel_html import render, validate_carousel


REQUIRED_FILES = (
    "manifest.md",
    "caption.txt",
    "hashtags.txt",
    "comments.txt",
    "image-prompts.md",
    "quality-check.md",
    "carousel.json",
)


def check_export(path: Path, data: dict, images: list[Path]) -> list[str]:
    """Compare local export inputs and actual files, never opening paths supplied by the record."""
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"cannot read images/export.json: {exc}"]
    if (not isinstance(record, dict) or record.get("version") != 1
            or not isinstance(record.get("pages"), dict)):
        return ["invalid images/export.json, re-export the carousel"]
    errors = []
    if hashlib.sha256(render(data).encode()).hexdigest() != record.get("html_sha256"):
        errors.append("layout or page copy changed since PNG export, re-export the carousel")
    if set(record["pages"]) != {p.name for p in images}:
        errors.append("image list differs from images/export.json, re-export the carousel")
    for image in images:
        try:
            digest = hashlib.sha256(image.read_bytes()).hexdigest()
        except OSError as exc:
            errors.append(f"{image.name}: cannot read exported page: {exc}")
            continue
        if digest != record["pages"].get(image.name):
            errors.append(f"{image.name}: file changed since export, restore or re-export the page")
    return errors


def validate_package(root: Path, allow_html: bool = False, require_export: bool = False) -> list[str]:
    errors: list[str] = []
    texts = {}
    for filename in REQUIRED_FILES:
        path = root / filename
        if not path.is_file():
            errors.append(f"missing {filename}")
            continue
        try:
            texts[filename] = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            errors.append(f"cannot read {filename}: {exc}")
            continue
        body = texts[filename]
        if filename.endswith(".md"):
            body = re.sub(r"^#+[ \t].*$", "", body, flags=re.M)
        if not body.strip():
            errors.append(f"empty {filename}")
    valid_data = None
    page_count = 0
    if "carousel.json" in texts:
        try:
            data = json.loads(texts["carousel.json"])
        except json.JSONDecodeError as exc:
            errors.append(f"invalid carousel.json: {exc}")
        else:
            if not isinstance(data, dict):
                errors.append("carousel.json root must be an object")
            else:
                issues = validate_carousel(data)
                errors.extend(issues)
                if not issues:
                    valid_data = data
                page_count = len(data.get("pages", [])) if isinstance(data.get("pages"), list) else 0
    image_dir = root / "images"
    images = sorted(path for path in image_dir.glob("page-*.*") if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}) if image_dir.is_dir() else []
    record = image_dir / "export.json"
    if require_export and not record.is_file():
        errors.append("missing images/export.json, re-export the carousel")
    if valid_data and record.exists():
        errors.extend(check_export(record, valid_data, images))
    html_path = root / "cards.html"
    html_fallback = allow_html and html_path.is_file() and not images
    if html_path.is_file():
        try:
            html_content = html_path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            errors.append(f"cannot read cards.html: {exc}")
            html_content = ""
        if html_content.count('<article class="card') != page_count:
            errors.append(f"cards.html must contain {page_count} rendered pages")
        elif valid_data and html_content.strip() != render(valid_data).strip():
            errors.append("cards.html differs from carousel.json, render it again")
    if len(images) != page_count and not html_fallback:
        errors.append(f"expected {page_count} final image pages, found {len(images)}")
    if images:
        try:
            from PIL import Image, UnidentifiedImageError
        except ImportError:
            errors.append("Pillow is required to validate final images; install xhs-image-text-generator/requirements.txt")
        else:
            actual = set()
            digests = {}
            sizes = set()
            for path in images:
                match = re.fullmatch(r"page-(\d{2})\.(?:png|jpg|jpeg|webp)", path.name, re.I)
                if not match:
                    errors.append(f"invalid image filename: {path.name}")
                    continue
                number = int(match.group(1))
                if number in actual:
                    errors.append(f"duplicate image page: {number:02d}")
                actual.add(number)
                try:
                    with Image.open(path) as image:
                        width, height = image.size
                        image.verify()
                    with Image.open(path) as image:
                        image.load()
                        rgba = image.convert("RGBA")
                        sizes.add(image.size)
                        if not rgba.getbbox() or all(a == b for a, b in rgba.getextrema()):
                            errors.append(f"{path.name}: blank image")
                        digest = hashlib.sha256(rgba.tobytes()).digest()
                        if digest in digests:
                            errors.append(f"{path.name}: identical to {digests[digest]}")
                        digests[digest] = path.name
                    ratio_ok = min(abs(width / height - 0.75), abs(width / height - 0.8)) <= 0.01
                    if width < 720 or not ratio_ok:
                        errors.append(f"{path.name}: expected a portrait 3:4 or 4:5 image at least 720px wide, got {width}x{height}")
                except (OSError, ValueError, Image.DecompressionBombError, UnidentifiedImageError) as exc:
                    errors.append(f"{path.name}: unreadable image: {exc}")
            if len(sizes) > 1:
                errors.append("image dimensions must match across pages")
            if actual != set(range(1, page_count + 1)):
                errors.append("image page numbers must be consecutive from 01 to the carousel page count")
    joined = "\n".join(texts.values())
    if "TODO" in joined or "待填充" in joined:
        errors.append("unresolved placeholder found")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--require-export", action="store_true", help="Require a matching local PNG export record")
    modes.add_argument("--allow-html", action="store_true", help="Accept cards.html instead of final image files")
    args = parser.parse_args()
    errors = validate_package(args.package, args.allow_html, args.require_export)
    if errors:
        print("FAIL")
        for error in errors:
            print(f"  - {error}")
        return 1
    print(f"PASS: {args.package}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
