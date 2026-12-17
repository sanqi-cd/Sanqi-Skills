#!/usr/bin/env python3
"""Check Chinese podcast notes against timestamp markers and optional fetch metadata."""

from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from clean_transcript import TIME, parse_time
from fetch_transcript import extract_video_id


METADATA_LABELS = ("原标题", "频道", "时长", "链接", "整理模式", "字幕来源", "字幕语言")
SECTION_NAMES = ("核心摘要", "内容目录", "关键要点")
TIMESPAN = re.compile(rf"^>[ \t]*(?:🕐[ \t]*)?({TIME})[ \t]*[-–—][ \t]*({TIME})[ \t]*$", re.M)
POINT = re.compile(r"\[→([^\]\n]*)\]")


def playback_start(url: str) -> int | None:
    """Interpret explicit, unambiguous YouTube start offsets without fetching the link."""
    parts = urlsplit(url)
    params = [parse_qs(query, keep_blank_values=True) for query in (parts.query, parts.fragment)]
    values = [value for group in params for key in ("t", "start") for value in group.get(key, [])]
    if len(values) != 1:
        return None
    value = values[0]
    if re.fullmatch(r"[0-9]{1,9}", value):
        return int(value)
    match = re.fullmatch(r"(?:([0-9]{1,6})h)?(?:([0-9]{1,6})m)?(?:([0-9]{1,9})s)?", value)
    if not value or not match:
        return None
    hours, minutes, seconds = (int(x or 0) for x in match.groups())
    return hours * 3600 + minutes * 60 + seconds


def validate_output(content: str, mode: str, meta: dict | None = None,
                    chunks: list[dict] | None = None, local: bool = False) -> list[str]:
    errors = []
    if len(re.findall(r"^#[ \t]+\S", content, re.M)) != 1:
        errors.append("document must contain exactly one level-one title")
    header = re.split(r"^## ", content, maxsplit=1, flags=re.M)[0]
    fields = {}
    for label in METADATA_LABELS:
        if local and label == "链接":
            label = "来源文件"
        values = re.findall(rf"^>[^\n：:]*?{label}[：:][ \t]*(\S[^\n]*)$", header, re.M)
        if len(values) != 1:
            errors.append(f"missing metadata: {label}" if not values else f"duplicate metadata: {label}")
        else:
            fields[label] = values[0].strip()
    if fields.get("整理模式") not in (mode, {"summary": "精简版", "full": "完整版"}[mode]):
        errors.append(f"mode label does not match {mode}")
    source = re.search(r"https?://[^\s)>]+", fields.get("链接", ""))
    video_id = extract_video_id(source[0]) if source else ""
    if not local and not video_id:
        errors.append("missing YouTube source URL")

    duration = None
    if meta is not None:
        expected_id = meta.get("video_id") or extract_video_id(str(meta.get("url", "")))
        if expected_id and video_id != expected_id:
            errors.append("video id differs from metadata")
        if meta.get("transcript_available") is False:
            errors.append("metadata indicates no transcript")
        for label, key in (("字幕来源", "transcript_source"), ("字幕语言", "transcript_language")):
            if meta.get(key) and fields.get(label) != meta[key]:
                errors.append(f"{label} differs from metadata")
        if isinstance(meta.get("duration"), (int, float)) and meta["duration"] > 0:
            duration = meta["duration"]

    sections = re.split(r"^##[ \t]+([^\n]+)$", content, flags=re.M)
    for section in SECTION_NAMES:
        if not any(section in h and body.strip() for h, body in zip(sections[1::2], sections[2::2])):
            errors.append(f"missing section: {section}")
    if "准确性说明" not in content:
        errors.append("missing accuracy statement")
    anchors = None
    cue_ends = set()
    if chunks is not None:
        anchors = {parse_time(value) for chunk in chunks
                   for value in re.findall(r"^\[TS:([\d:]+)\]", chunk["text"], re.M)}
        for chunk in chunks:
            ends = chunk.get("cue_ends", {})
            if not isinstance(ends, dict) or not all(isinstance(v, str) for v in ends.values()):
                raise ValueError("cue_ends must map start timestamps to end timestamps")
            cue_ends.update(parse_time(v) for v in ends.values())
        if not anchors:
            errors.append("no timestamped source cues")

    def check_stamp(value, *, end=False):
        try:
            stamp = parse_time(value)
        except ValueError as exc:
            errors.append(str(exc))
            return None
        if duration is not None and stamp > duration:
            errors.append(f"timestamp exceeds video duration: {value}")
        if anchors is not None and stamp not in anchors and not (end and stamp in cue_ends):
            errors.append(f"timestamp missing from transcript: {value}")
        return stamp

    points = []
    for point in POINT.finditer(content):
        stamp = check_stamp(point[1])
        points.append(stamp)
        if stamp is None or not content.startswith("(", point.end()):
            continue
        link = re.compile(r"\(([^)\n]+)\)").match(content, point.end())
        url = html.unescape(link[1].strip().strip("<>")) if link else ""
        if not video_id or not url.startswith(("https://", "http://")) or extract_video_id(url) != video_id:
            errors.append(f"{point[0]}: link must point to the source video")
        elif playback_start(url) != stamp:
            errors.append(f"{point[0]}: link needs one matching start time (t={stamp}s)")
    if mode == "summary" and not points:
        errors.append("summary mode requires at least one point-level timestamp")
    parts = re.split(r"^(###?)[ \t]+", content, flags=re.M)
    bodies = [body for head, body in zip(parts[1::2], parts[2::2]) if head == "###"]
    if not bodies:
        errors.append("missing subsection timestamp range")
    last_start = -1
    for i, body in enumerate(bodies, 1):
        ranges = TIMESPAN.findall(body)
        if len(ranges) != 1:
            errors.append(f"subsection {i} needs one timestamp range")
            continue
        start = check_stamp(ranges[0][0])
        end = check_stamp(ranges[0][1], end=True)
        if start is None or end is None:
            continue
        if start > end or (mode == "full" and start < last_start):
            errors.append(f"subsection {i} has reversed timestamps")
        last_start = start
        if mode == "full" and not re.search(r"^\*\*[^*\n：:]{1,30}[：:]\*\*[ \t]*\S", body, re.M):
            errors.append(f"subsection {i} requires speaker-labelled dialogue")
        if mode == "summary":
            for value in POINT.findall(body):
                try:
                    stamp = parse_time(value)
                except ValueError:
                    continue
                if not start <= stamp <= end:
                    errors.append(f"point outside subsection {i}: {value}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("markdown", type=Path)
    parser.add_argument("--mode", choices=("summary", "full"), required=True)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--meta", type=Path)
    source.add_argument("--local", action="store_true", help="Require source filename instead of video URL")
    parser.add_argument("--chunks", type=Path)
    args = parser.parse_args()
    try:
        content = args.markdown.read_text(encoding="utf-8")
        meta = json.loads(args.meta.read_text(encoding="utf-8")) if args.meta else None
        chunks = json.loads(args.chunks.read_text(encoding="utf-8")) if args.chunks else None
        if args.meta and not isinstance(meta, dict):
            raise ValueError("metadata must be an object")
        if args.chunks and (not isinstance(chunks, list) or not all(
                isinstance(c, dict) and isinstance(c.get("text"), str) for c in chunks)):
            raise ValueError("expected a list of chunks with text")
        errors = validate_output(content, args.mode, meta, chunks, args.local)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if errors:
        print("FAIL\n  - " + "\n  - ".join(errors))
        return 1
    print(f"PASS: {args.markdown}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
