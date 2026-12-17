#!/usr/bin/env python3
"""Export the current carousel JSON to local 1080×1350 PNGs with Chromium."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path

from render_carousel_html import render, validate_carousel


def export(source: Path, output: Path, chrome: str | None = None) -> int:
    data = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("expected a carousel JSON object")
    errors = validate_carousel(data)
    if errors:
        raise ValueError("\n".join(errors))
    if output.exists() and any(output.iterdir()):
        raise ValueError(f"destination must be empty, choose a new directory: {output}")

    try:
        from playwright.sync_api import sync_playwright, Error
    except ImportError as exc:
        raise ValueError("Install playwright and Chromium or use --chrome with installed Chrome") from exc

    output.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".cards-") as tmp:
        stage = Path(tmp)
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=chrome, headless=True)
                page = browser.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=1,
                                        offline=True)
                html = render(data)
                page.set_content(html)
                page.add_style_tag(content="main{display:block;padding:0;width:1080px}.card{height:1350px}")
                page.evaluate("document.fonts.ready")
                cards = page.locator("article.card")
                if cards.count() != len(data["pages"]):
                    raise ValueError("card count differs from JSON")
                for i, card in enumerate(cards.all(), 1):
                    overflow = card.evaluate("""el => {
                        const rect = el.getBoundingClientRect();
                        const pad = parseFloat(getComputedStyle(el).paddingBottom);
                        const last = el.lastElementChild.getBoundingClientRect();
                        return el.scrollWidth > el.clientWidth || last.bottom > rect.bottom - pad + 1;
                    }""")
                    if overflow:
                        raise ValueError(f"page {i} overflows the safe area, shorten or split its copy")
                    card.screenshot(path=stage / f"page-{i:02d}.png", animations="disabled")
                browser.close()
        except Error as exc:
            raise ValueError(f"browser export failed: {exc}") from exc

        # Render every page successfully before exposing any files. Never overwrite an existing page.
        output.mkdir(exist_ok=True)
        record = {"version": 1, "html_sha256": hashlib.sha256(html.encode()).hexdigest(), "pages": {}}
        for image in sorted(stage.glob("*.png")):
            with (output / image.name).open("xb") as target:
                payload = image.read_bytes()
                target.write(payload)
            record["pages"][image.name] = hashlib.sha256(payload).hexdigest()
        with (output / "export.json").open("x", encoding="utf-8") as file:
            json.dump(record, file, indent=2)
            file.write("\n")
    return len(data["pages"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("carousel", type=Path)
    parser.add_argument("images", type=Path)
    parser.add_argument("--chrome", default=os.getenv("CHROME_BIN"), help="Installed Chrome executable")
    args = parser.parse_args()
    try:
        count = export(args.carousel, args.images, args.chrome)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"Exported {count} pages to {args.images}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
