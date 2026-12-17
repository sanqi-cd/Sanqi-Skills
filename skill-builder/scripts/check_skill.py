#!/usr/bin/env python3
"""Check a standalone skill's identity, metadata and packaged resources."""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

try:
    import yaml
except ImportError:
    raise SystemExit("PyYAML is required. Install with python3 -m pip install PyYAML")


class UniqueLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        keys = set()
        for key, _ in node.value:
            if not isinstance(key, yaml.ScalarNode):
                raise ValueError("YAML keys must be scalars")
            if key.value in keys:
                raise ValueError(f"duplicate YAML key {key.value!r} at line {key.start_mark.line + 2}")
            keys.add(key.value)
        return super().construct_mapping(node, deep=deep)


def check(root: Path) -> list[str]:
    root = root.resolve()
    text = (root / "SKILL.md").read_text(encoding="utf-8-sig")
    match = re.match(r"^---[ \t]*\n(.*?)\n---[ \t]*\n", text, re.S)
    if not match:
        return ["missing YAML frontmatter or body"]
    meta = yaml.load(match[1], Loader=UniqueLoader)
    if not isinstance(meta, dict):
        return ["frontmatter must be a mapping"]
    errors = []
    supported = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
    extra = set(meta) - supported
    if extra:
        errors.append(f"unexpected frontmatter keys: {sorted(map(str, extra))}")
    if (meta.get("name") != root.name or len(root.name) > 64
            or root.name != root.name.lower() or "--" in root.name
            or root.name.startswith("-") or root.name.endswith("-")
            or not all(ch.isalnum() or ch == "-" for ch in root.name)):
        errors.append("invalid name or directory mismatch")
    for field, limit in (("description", 1024), ("compatibility", 500)):
        if field == "compatibility" and field not in meta:
            continue
        value = meta.get(field)
        if not isinstance(value, str) or not 1 <= len(value.strip()) <= limit:
            errors.append(f"{field} must contain 1-{limit} characters")
    custom = meta.get("metadata", {})
    if not isinstance(custom, dict) or any(not isinstance(v, str) for v in custom.values()):
        errors.append("metadata must map keys to strings")
    body = text[match.end():]
    if not body.strip():
        errors.append("empty instruction body")
    return errors + check_resources(root, body)


FENCE = re.compile(r"^([`~]{3,})([^\n]*)\n(.*?)^\1[ \t]*$", re.S | re.M)
ROOT_PATH = re.compile(
    r"""\$(?:SKILL_DIR|\{SKILL_DIR\}|BUILDER_DIR|\{BUILDER_DIR\})/([^\s'"\x60$<>;|]+)"""
)


def references(text: str, root: Path, current: Path):
    """Resolve explicit package variables from the skill root and Markdown links locally."""
    for block in FENCE.finditer(text):
        if block[2].strip().lower() in {"sh", "bash", "zsh", "shell"}:
            for ref in ROOT_PATH.findall(block[3]):
                yield root, ref
    prose = FENCE.sub("", text)
    for code in re.findall(r"`([^`\n]+)`", prose):
        if re.fullmatch(r"(?:scripts|references|assets|evals)/[^$\s<>]+", code):
            yield root, code
        for ref in ROOT_PATH.findall(code):
            yield root, ref
    # Inline Markdown examples describe the output, not a dependency.
    prose = re.sub(r"`[^`\n]+`", "", prose)
    for first, second in re.findall(r'\]\((?:<([^>]+)>|([^\s)]+))(?:\s+"[^"]*")?\)', prose):
        yield current.parent, first or second


def check_resources(root: Path, body: str) -> list[str]:
    entry = root / "SKILL.md"
    pending = [(entry, body)]
    visited = {entry}
    errors = []
    while pending:
        current, text = pending.pop()
        for base, ref in sorted(set(references(text, root, current))):
            url = urlsplit(ref)
            if url.scheme in {"http", "https", "mailto"} or not url.path:
                continue
            path = (base / unquote(url.path)).resolve()
            source = current.relative_to(root)
            if url.scheme or url.netloc or Path(url.path).is_absolute() or not path.is_relative_to(root):
                errors.append(f"{source}: non-portable resource: {ref}")
            elif not path.exists():
                errors.append(f"{source}: missing resource: {ref}")
            elif path.is_file() and path.suffix.lower() == ".md" and path not in visited:
                visited.add(path)
                pending.append((path, path.read_text(encoding="utf-8-sig")))
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill", type=Path)
    args = parser.parse_args()
    try:
        errors = check(args.skill)
    except (OSError, ValueError, yaml.YAMLError) as exc:
        parser.error(str(exc))
    if errors:
        print("\n".join(errors))
        return 1
    print(f"PASS: {args.skill} (metadata and local links)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
