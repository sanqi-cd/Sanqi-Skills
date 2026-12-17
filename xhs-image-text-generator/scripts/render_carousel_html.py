#!/usr/bin/env python3
"""Render carousel.json into printable 1080 x 1350 HTML cards."""

from __future__ import annotations

import argparse
import html
import json
import re
from math import ceil
from pathlib import Path


HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


def validate_carousel(data: dict) -> list[str]:
    errors: list[str] = []
    for key in ("topic", "audience", "angle"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            errors.append(f"{key} must be a non-empty string")
    visual = data.get("visual_system")
    if not isinstance(visual, dict):
        errors.append("visual_system must be an object")
    else:
        for key in ("background", "foreground", "accent"):
            if not isinstance(visual.get(key), str) or not HEX.fullmatch(visual[key]):
                errors.append(f"visual_system.{key} must be a six-digit hex color")
        if not isinstance(visual.get("style"), str) or not visual["style"].strip():
            errors.append("visual_system.style must be a non-empty string")
        if not errors:
            dark, light = sorted(luminance(visual[key]) for key in ("background", "foreground"))
            if (light + .05) / (dark + .05) < 4.5:
                errors.append("increase foreground/background contrast to at least 4.5:1")
    pages = data.get("pages")
    if not isinstance(pages, list) or not 6 <= len(pages) <= 10:
        errors.append("pages must contain 6-10 items")
        pages = []
    roles: list[str] = []
    for index, page in enumerate(pages, 1):
        if not isinstance(page, dict):
            errors.append(f"page {index} must be an object")
            continue
        if type(page.get("number")) is not int or page["number"] != index:
            errors.append(f"page {index}.number must be {index}")
        role = page.get("role")
        if not isinstance(role, str) or not role.strip():
            errors.append(f"page {index}.role must be a non-empty string")
        else:
            roles.append(role)
        if index == 1 and role != "cover":
            errors.append("page 1 must be the cover")
        if not isinstance(page.get("source_note", ""), str):
            errors.append(f"page {index}.source_note must be a string")
        for key, limit in (("title", 28), ("subtitle", 44), ("visual_note", 120)):
            value = page.get(key, "")
            if not isinstance(value, str):
                errors.append(f"page {index}.{key} must be a string")
            elif key in {"title", "visual_note"} and not value.strip():
                errors.append(f"page {index}.{key} must not be empty")
            elif len(value) > limit:
                errors.append(f"page {index}.{key} exceeds {limit} characters")
        bullets = page.get("bullets", [])
        if not isinstance(bullets, list) or len(bullets) > 6:
            errors.append(f"page {index}.bullets must contain at most 6 items")
        elif any(not isinstance(item, str) or not item.strip() or len(item) > 48 for item in bullets):
            errors.append(f"page {index}.bullets contain an invalid item")
    if roles and roles.count("cover") != 1:
        errors.append("pages must contain exactly one cover role")
    if any(role in {"cta", "summary"} for role in roles[:-1]):
        errors.append("reserve cta or summary for the final page")
    if roles and roles[-1] not in {"cta", "summary"}:
        errors.append("last page role must be cta or summary")
    if "TODO" in json.dumps(data, ensure_ascii=False):
        errors.append("unresolved TODO placeholder found")
    return errors


def luminance(color: str) -> float:
    channels = [int(color[i:i+2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels]
    return sum(weight * value for weight, value in zip((.2126, .7152, .0722), linear))


ROLE_NAMES = {
    "cover": "封面", "pain": "常见困扰", "overview": "方法总览",
    "step": "动手练习", "example": "举个例子", "content": "正文",
    "warning": "注意事项", "summary": "重点回顾", "cta": "现在试试",
}


def render(data: dict) -> str:
    esc = html.escape
    visual = data["visual_system"]
    total = len(data["pages"])
    cards = []
    for page in data["pages"]:
        number, role = page["number"], page["role"]
        name = ROLE_NAMES.get(role, role)
        bullets = page.get("bullets", [])
        lines = sum(ceil(len(item) / 17) for item in bullets)
        size = " compact" if lines > 4 or len(page["title"]) > 19 else ""
        style = role if role in ROLE_NAMES else "content"
        title = "<br>".join(esc(part) for part in page["title"].splitlines())
        items = "".join(f"<li>{esc(item)}</li>" for item in bullets)
        source = f'<div class="source">来源 · {esc(page["source_note"])}</div>' if page.get("source_note") else ""
        pattern = ('<div class="motif" aria-hidden="true"><i></i><i></i><i></i></div>'
                   if role == "cover" and not bullets and not size else "")
        cards.append(
            f'<article class="card role-{style}{size}">'
            f'<div class="top"><span>{esc(data["topic"])}</span><span>{number:02d} / {total:02d}</span></div>'
            f'<div class="content"><div class="role">{esc(name)}</div><h1>{title}</h1>'
            f'<p class="subtitle">{esc(page.get("subtitle", ""))}</p><ol>{items}</ol>{pattern}</div>'
            f'{source}<div class="foot"><span>{esc(data["audience"])}</span>'
            f'<div class="track"><i style="width:{number/total:.2%}"></i></div></div></article>'
        )
    variables = f"--bg:{visual['background']};--fg:{visual['foreground']};--accent:{visual['accent']}"
    css = (Path(__file__).resolve().parents[1] / "assets/cards.css").read_text(encoding="utf-8")
    return ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{esc(data["topic"])}</title>\n<style>:root{{{variables}}}\n{css}</style></head>'
            f'<body><main>{"".join(cards)}</main></body></html>\n')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("carousel", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.carousel.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    if not isinstance(data, dict):
        parser.error("carousel JSON root must be an object")
    errors = validate_carousel(data)
    if errors:
        parser.error("invalid carousel: " + "; ".join(errors))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(render(data), encoding="utf-8")
    print(args.output.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
