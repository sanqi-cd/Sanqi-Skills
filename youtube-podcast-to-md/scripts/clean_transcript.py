#!/usr/bin/env python3
"""Normalize timestamped transcript text, SRT or WebVTT into traceable chunks."""

from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path


TIME = r"(?:\d{2,}:)?\d{2}:[0-5]\d"
MARKER = re.compile(rf"^\[TS:({TIME})\]")
CUE = re.compile(rf"^({TIME})[,.](\d{{3}})\s+-->\s+({TIME})[,.](\d{{3}})(?:\s+.*)?$")
NOISE = re.compile(r"\[(?:music(?: playing)?|applause|laughter|音乐|掌声|笑声)\]", re.I)


def parse_time(value: str) -> int:
    if not re.fullmatch(TIME, value):
        raise ValueError(f"invalid timestamp: {value}")
    parts = list(map(int, value.split(":")))
    if len(parts) == 3 and parts[-2] >= 60:
        raise ValueError(f"invalid timestamp: {value}")
    return sum(n * 60 ** i for i, n in enumerate(reversed(parts)))


def read_cues(raw: str, ends: dict[str, str] | None = None) -> str:
    lines = []
    last_start = -1
    for block in re.split(r"\n[ \t]*\n+", raw.strip()):
        rows = block.strip().splitlines()
        if not rows or re.match(r"^(?:NOTE|STYLE|REGION)(?:\s|$)", rows[0]):
            continue
        if rows[0].startswith("WEBVTT") and "-->" not in block:
            continue
        index = next((i for i, row in enumerate(rows) if "-->" in row), -1)
        match = CUE.fullmatch(rows[index].strip())
        if index < 0 or not match or any("-->" in row for row in rows[index + 1:]):
            raise ValueError(f"invalid SRT/VTT cue near {rows[0][:60]}")
        start = 1000 * parse_time(match[1]) + int(match[2])
        end = 1000 * parse_time(match[3]) + int(match[4])
        if ends is not None:
            ends[match[1]] = match[3]
        if start < last_start or end <= start:
            raise ValueError(f"out-of-order cue: {rows[index]}")
        last_start = start
        lines.extend([f"[TS:{match[1]}]", *rows[index + 1:]])
    return "\n".join(lines)


def remove_noise(text: str) -> str:
    # Keep evidence like [inaudible], [speaker A], [0,1] and x < y > z.
    text = re.sub(r"<v(?:\.[^ >]+)?\s+([^>]+)>", r"\1: ", text)
    text = re.sub(r"</?(?:b|i|u|c|v|font|ruby|rt|lang)(?:[. ][^>\n]*)?>", "", text, flags=re.I)
    text = re.sub(rf"<{TIME}\.\d{{3}}>", "", text)
    text = NOISE.sub(" ", html.unescape(text))
    return re.sub(r"[ \t]+", " ", text).strip()


def merge_broken_sentences(text: str) -> str:
    # Preserve cue boundaries and speaker changes even without punctuation.
    output = []
    for line in map(str.strip, text.splitlines()):
        if not line:
            continue
        if (output and not MARKER.match(output[-1]) and re.match(r"[a-z]", line)
                and not re.match(r"[^:]{1,30}:", line)
                and not re.search(r'[.!?。！？…"]$', output[-1])):
            output[-1] += " " + line
        else:
            output.append(line)
    return "\n".join(output)


def split_into_chunks(text: str, chunk_duration_seconds: int = 300,
                      cue_ends: dict[str, str] | None = None) -> list[dict]:
    if chunk_duration_seconds <= 0:
        raise ValueError("chunk duration must be positive")
    chunks = []
    lines = []
    start = last = None
    previous = -1

    def flush():
        body = "\n".join(lines)
        plain = re.sub(r"(?m)^\[TS:[\d:]+\]", "", body).strip()
        if plain:
            chunk = {"chunk_index": len(chunks) + 1, "start_time": start,
                     "end_time": last, "text": body, "word_count": len(plain.split())}
            if cue_ends:
                stamps = re.findall(r"^\[TS:([\d:]+)\]", body, re.M)
                chunk["cue_ends"] = {t: cue_ends[t] for t in stamps if t in cue_ends}
                chunk["end_time"] = cue_ends.get(last, last)
            chunks.append(chunk)

    for line in map(str.strip, text.splitlines()):
        match = MARKER.match(line)
        if match:
            stamp = match[1]
            seconds = parse_time(stamp)
            if seconds < previous:
                raise ValueError(f"timestamps go backwards at {stamp}")
            previous = seconds
            if start is None or seconds - parse_time(start) >= chunk_duration_seconds:
                flush()
                lines.clear()
                start = stamp
            last = stamp
        elif line.startswith("[TS:"):
            raise ValueError(f"invalid timestamp: {line[:50]}")
        if line:
            lines.append(line)
    flush()
    return chunks


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("out", nargs="?", type=Path)
    args = parser.parse_args()
    out = args.out or args.source.parent
    try:
        raw = args.source.read_text(encoding="utf-8-sig")
        ends = {}
        if args.source.suffix.lower() in {".srt", ".vtt"} or raw.startswith("WEBVTT"):
            raw = read_cues(raw, ends)
        text = merge_broken_sentences(remove_noise(raw))
        chunks = split_into_chunks(text, cue_ends=ends)
        if not chunks:
            raise ValueError("no usable transcript after cleaning")
        out.mkdir(parents=True, exist_ok=True)
        (out / "transcript_clean.txt").write_text(text + "\n", encoding="utf-8")
        (out / "chunks.json").write_text(json.dumps(chunks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"{len(chunks)} chunks: {out / 'chunks.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
