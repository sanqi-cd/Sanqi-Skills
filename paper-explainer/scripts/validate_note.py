#!/usr/bin/env python3
"""Check a paper explanation Markdown file for structure and evidence markers."""

from __future__ import annotations

import argparse
import re
from pathlib import Path


HEADING_GROUPS = {
    "快速结论": ("一句话速读", "快速结论"),
    "问题与背景": ("引言", "问题与背景"),
    "方法": ("方法", "核心方法"),
    "实验": ("实验", "实验与结果", "证明与推论", "综述证据"),
    "结论": ("结论", "总结与结论"),
    "局限": ("局限", "局限与边界", "未解决的问题"),
    "证据边界": ("证据边界", "来源与证据边界"),
}
LOCATOR = re.compile(
    r"\[(?:p\.\s*[1-9]\d*|§\s*\d+(?:\.\d+)*|(?:Figure|Fig\.|Table|Eq\.|Appendix)\s*[A-Za-z0-9][A-Za-z0-9.-]*)\]",
    re.I,
)


def section_name(heading: str) -> str:
    heading = re.sub(r"^\d+[.)、．]?\s*", "", heading.strip(" *"))
    for name, alternatives in HEADING_GROUPS.items():
        if any(re.match(re.escape(option) + r"(?:$|[\s：:（(与及])", heading) for option in alternatives):
            return name
    return ""


ATTRIBUTION = re.compile(r"(作者陈述|论文证据|解读|未知)(?:\*\*)?[ \t]*[：:]")
BLOCK_BREAK = re.compile(r"\n(?:[ \t]*\n|(?=[ \t]*(?:[-+*] |\d+[.)] |#{1,6} |\|)))")


def check_claims(section: str, body: str) -> list[str]:
    """A citation may wrap with its claim, but cannot come from an adjacent list item."""
    errors = []
    for block in BLOCK_BREAK.split(body):
        markers = list(ATTRIBUTION.finditer(block))
        for index, marker in enumerate(markers):
            label = marker[1]
            if label not in {"作者陈述", "论文证据"}:
                continue
            end = markers[index + 1].start() if index + 1 < len(markers) else len(block)
            claim = block[marker.end():end].strip(" \t\n*")
            if not LOCATOR.search(claim):
                errors.append(f"{section} · {label} needs its own locator: {claim[:50]}")
            elif not LOCATOR.sub("", claim).strip(" \t\n*|。；，>"):
                errors.append(f"{section} · {label} needs a claim alongside the locator")
    return errors


def validate_note(content: str, page_count: int | None = None) -> list[str]:
    errors: list[str] = []
    content = re.sub(r"^(`{3,}|~{3,})[^\n]*\n.*?^\1[ \t]*$", "", content, flags=re.M | re.S)
    if len(re.findall(r"^# [^\s]", content, re.M)) != 1:
        errors.append("include one paper title")
    parts = re.split(r"^##[ \t]+([^\n]+)$", content, flags=re.M)
    metadata = parts[0]
    sections = {}
    for heading, body in zip(parts[1::2], parts[2::2]):
        key = section_name(heading)
        if key:
            sections[key] = sections.get(key, "") + body
    for label in HEADING_GROUPS:
        if label not in sections:
            errors.append(f"missing section: {label}")
        elif not LOCATOR.sub("", sections[label]).strip(" \n\t*-|"):
            errors.append(f"empty section: {label}")

    for name, body in sections.items():
        if name != "证据边界":
            errors.extend(check_claims(name, body))
    discussion = "\n".join(body for key, body in sections.items() if key != "证据边界")
    locators = {re.sub(r"\s+", "", item.lower()).replace("fig.", "figure")
                for item in LOCATOR.findall(discussion)}
    if len(locators) < 3:
        errors.append("include at least three distinct page, section, figure, table, equation, or appendix locators")
    for label in ("方法", "实验"):
        if not LOCATOR.search(sections.get(label, "")):
            errors.append(f"{label} section needs a source locator")
    for match in re.finditer(r"\[p\.\s*(\d+)\]", content, re.I):
        page = int(match.group(1))
        if page < 1 or (page_count is not None and page > page_count):
            errors.append(f"page locator {match.group(0)} exceeds source page count {page_count}")
    for label in ("作者陈述", "论文证据", "解读"):
        if not any(match[1] == label for match in ATTRIBUTION.finditer(discussion)):
            errors.append(f"missing attribution label: {label}")
    if not re.search(r"作者\**[ \t]*[：:][ \t]*[^\s|*]", metadata):
        errors.append("missing paper author metadata")
    if not re.search(r"https?://[^\s)]+|\b10\.\d{4,9}/\S+|来源文件\**[：:][ \t]*[^\s|*]", metadata, re.I):
        errors.append("missing source URL or DOI or source filename")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("note", type=Path)
    parser.add_argument("--page-count", type=int, help="Optional PDF page count for page-locator range checks")
    args = parser.parse_args()
    try:
        content = args.note.read_text(encoding="utf-8")
    except OSError as exc:
        parser.error(str(exc))
    if args.page_count is not None and args.page_count < 1:
        parser.error("--page-count must be positive")
    errors = validate_note(content, args.page_count)
    if errors:
        print("FAIL")
        for error in errors:
            print(f"  - {error}")
        return 1
    print(f"PASS: {args.note}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
