import importlib.util
import json
import argparse
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
SCRIPT_DIR = ROOT / "youtube-podcast-to-md" / "scripts"


sys.path.insert(0, str(SCRIPT_DIR))


def load_module(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPT_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


fetch_transcript = load_module("fetch_transcript")
clean_transcript = load_module("clean_transcript")
validate_output = load_module("validate_output")
fetch_with_whisper = load_module("fetch_with_whisper")


VALID_SUMMARY = """# 中文标题

> 原标题：English title
> 频道：Demo
> 时长：60 分钟
> 链接：https://www.youtube.com/watch?v=dQw4w9WgXcQ
> 整理模式：精简版
> 字幕来源：手动英文字幕
> 字幕语言：en

## 核心摘要
准确性说明：无不确定项。

## 内容目录
- 主题

## 关键要点
- 观点 [→04:32]

## 主题
### 小节
> 00:00 - 05:30
正文。

## 精彩金句
> 金句
"""


class YoutubeToolsTest(unittest.TestCase):
    def test_extracts_common_video_ids(self):
        expected = "dQw4w9WgXcQ"
        self.assertEqual(fetch_transcript.extract_video_id(f"https://youtu.be/{expected}"), expected)
        self.assertEqual(fetch_transcript.extract_video_id(f"https://www.youtube.com/watch?v={expected}"), expected)
        self.assertEqual(fetch_transcript.extract_video_id(expected), expected)

    def test_url_boundaries_and_canonicalization(self):
        video_id = "dQw4w9WgXcQ"
        for url in (f"https://example.com/?v={video_id}", f"https://youtu.be/{video_id}a",
                    f"https://youtube.com.example.org/watch?v={video_id}", "invalid"):
            self.assertEqual(fetch_transcript.extract_video_id(url), "")
        for kind in ("embed", "live", "shorts"):
            url = f"https://www.youtube.com/{kind}/{video_id}?list=xyz"
            self.assertEqual(fetch_transcript.canonical_url(url), f"https://www.youtube.com/watch?v={video_id}")

    def test_cues_keep_speakers_brackets_math_and_unknown_speech(self):
        raw = ("WEBVTT\n\n01:02:03.500 --> 01:02:04.000\n<v A>x < y > z [0,1] [inaudible]</v>\n\n"
               "2\n01:07:04,500 --> 01:07:06,000\n[Music] [B] &lt;15%")
        text = clean_transcript.remove_noise(clean_transcript.read_cues(raw))
        chunks = clean_transcript.split_into_chunks(text)
        self.assertEqual(len(chunks), 2)
        self.assertIn("A: x < y > z [0,1] [inaudible]", chunks[0]["text"])
        self.assertIn("[B] <15%", chunks[1]["text"])
        self.assertEqual(chunks[1]["start_time"], "01:07:04")
        self.assertNotIn("Music", text)

    def test_actual_cue_end_is_valid_only_as_range_end(self):
        ends = {}
        raw = "00:00:00.000 --> 00:05:30.500\nHello"
        text = clean_transcript.read_cues(raw, ends)
        chunks = clean_transcript.split_into_chunks(text, cue_ends=ends)
        self.assertEqual(chunks[0]["end_time"], "00:05:30")
        note = VALID_SUMMARY.replace("04:32", "00:00")
        self.assertEqual(validate_output.validate_output(note, "summary", chunks=chunks), [])
        bad = note.replace("→00:00", "→05:30")
        self.assertTrue(validate_output.validate_output(bad, "summary", chunks=chunks))
        with self.assertRaises(ValueError):
            clean_transcript.read_cues("00:05.800 --> 00:05.100\nBad")

    def test_no_synthetic_timestamps_or_empty_notes(self):
        self.assertIsNone(clean_transcript.split_into_chunks("Untimed")[0]["start_time"])
        self.assertEqual(clean_transcript.split_into_chunks("[TS:00:00]\n"), [])
        for text in ("[TS:04:00]\nTest\n[TS:02:00]", "[TS:01:78]\nBad"):
            with self.assertRaises(ValueError):
                clean_transcript.split_into_chunks(text)
        with self.assertRaises(ValueError):
            clean_transcript.read_cues("00:00:06,000 --> 00:00:03,000\nBackwards")

    def test_checks_mode_source_range_and_anchor_membership(self):
        meta = {"transcript_language": "en", "duration": 330, "video_id": "dQw4w9WgXcQ"}
        chunks = [{"text": "[TS:00:00]\nA\n[TS:04:32]\nB\n[TS:05:30]\nC"}]
        self.assertEqual(validate_output.validate_output(VALID_SUMMARY, "summary", meta, chunks), [])
        for bad in ("04:31", "04:72", "07:10"):
            note = VALID_SUMMARY.replace("04:32", bad)
            self.assertTrue(validate_output.validate_output(note, "summary", meta, chunks))
        for before, after in [("00:00 - 05:30", "05:30 - 00:00"), ("精简版", "完整版"),
                              ("语言：en", "语言：fr"), ("dQw4w9WgXcQ", "dQw4w9WgXcZ")]:
            note = VALID_SUMMARY.replace(before, after)
            self.assertTrue(validate_output.validate_output(note, "summary", meta, chunks))
        full = VALID_SUMMARY.replace("精简版", "完整版").replace("正文。", "**讲述者：** 正文。")
        full = full.replace("链接：https://www.youtube.com/watch?v=dQw4w9WgXcQ", "来源文件：demo.srt")
        self.assertEqual(validate_output.validate_output(full, "full", chunks=chunks, local=True), [])
        self.assertTrue(validate_output.validate_output(full + "\n### 无时间戳\n正文", "full", local=True))

    def test_clickable_points_link_to_the_cited_video_and_second(self):
        note = VALID_SUMMARY.replace("04:32", "05:03")

        def linked(url):
            return validate_output.validate_output(note.replace("[→05:03]", f"[→05:03]({url})"), "summary")

        base = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        for url in (base + "&t=303s", base + "&t=303", "https://youtu.be/dQw4w9WgXcQ?t=5m3s",
                    "https://www.youtube.com/embed/dQw4w9WgXcQ?start=303"):
            self.assertEqual(linked(url), [], url)
        for url in (base, base + "&t=30", base + "&t=303&t=17", base + "&t=bad",
                    "https://youtu.be/abcdefghijk?t=303", "https://example.org/watch?v=dQw4w9WgXcQ&t=303"):
            self.assertTrue(any("05:03" in error for error in linked(url)), url)

    def test_linked_hour_point_and_unlinked_local_subtitles(self):
        note = VALID_SUMMARY.replace("04:32", "01:04:32")
        link = "[→01:04:32](https://youtu.be/dQw4w9WgXcQ?t=1h4m32s)"
        self.assertEqual(validate_output.validate_output(note.replace("[→01:04:32]", link), "summary"), [])
        local = note.replace("链接：https://www.youtube.com/watch?v=dQw4w9WgXcQ", "来源文件：local.vtt")
        self.assertEqual(validate_output.validate_output(local, "summary", local=True), [])

    def test_manual_english_variant_precedes_generated_english(self):
        def track(lang, generated):
            return types.SimpleNamespace(language_code=lang, is_generated=generated,
                                         fetch=lambda: [{"start": 0, "text": lang}])
        tracks = [track("ja", False), track("en", True), track("en-GB", False)]
        api = types.SimpleNamespace(YouTubeTranscriptApi=lambda: types.SimpleNamespace(list=lambda _: tracks))
        with patch.dict("sys.modules", {"youtube_transcript_api": api}):
            _, source, language = fetch_transcript.fetch_with_transcript_api("dQw4w9WgXcQ")
        self.assertEqual(language, "en-GB")
        self.assertIn("手动", source)

    def test_skips_failed_transcript_candidate(self):
        class TranscriptList:
            def find_manually_created_transcript(self, _):
                raise LookupError("none")

            def find_generated_transcript(self, _):
                raise LookupError("none")

            def __iter__(self):
                broken = types.SimpleNamespace(language_code="en-US", fetch=lambda: (_ for _ in ()).throw(OSError("failed")))
                working = types.SimpleNamespace(language_code="ja", fetch=lambda: [{"start": 0, "text": "Hello"}])
                return iter((broken, working))

        fake_api = types.SimpleNamespace(YouTubeTranscriptApi=lambda: types.SimpleNamespace(list=lambda _: TranscriptList()))
        with patch.dict("sys.modules", {"youtube_transcript_api": fake_api}):
            segments, source, language = fetch_transcript.fetch_with_transcript_api("dQw4w9WgXcQ")
        self.assertEqual(language, "ja")
        self.assertIn("ja", source)
        self.assertEqual(segments[0]["text"], "Hello")

    def test_ytdlp_uses_current_interpreter_in_both_fetchers(self):
        for module in (fetch_transcript, fetch_with_whisper):
            with self.subTest(module=module.__name__), patch.object(importlib.util, "find_spec", return_value=object()):
                self.assertEqual(module._get_ytdlp_cmd(), [module.sys.executable, "-m", "yt_dlp"])

    def test_cleans_and_chunks_transcript(self):
        raw = "[TS:00:00]\nHello <i>world</i>.\n[Music]\n[TS:05:10]\nNext point."
        clean = clean_transcript.remove_noise(raw)
        chunks = clean_transcript.split_into_chunks(clean, 300)
        self.assertNotIn("Music", clean)
        self.assertEqual(len(chunks), 2)

    def test_fetch_pipeline_writes_transcript_and_metadata(self):
        url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        metadata = {"title": "Demo", "channel": "Channel", "duration": 120, "url": url}
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(fetch_transcript, "ensure_dependencies"), patch.object(
                fetch_transcript, "fetch_meta_with_ytdlp", return_value=metadata.copy()
            ), patch.object(fetch_transcript, "fetch_with_transcript_api", return_value=(
                [{"start": 0, "text": "Hello"}, {"start": 35, "text": "Next point"}],
                "手动英文字幕", "en"
            )), patch.object(fetch_transcript.sys, "argv", ["fetch_transcript.py", url, tmp]):
                fetch_transcript.main()
            raw = (Path(tmp) / "transcript_raw.txt").read_text(encoding="utf-8")
            saved = json.loads((Path(tmp) / "transcript_meta.json").read_text(encoding="utf-8"))
        self.assertIn("[TS:00:35]", raw)
        self.assertTrue(saved["transcript_available"])
        self.assertEqual(saved["segment_count"], 2)

    def test_fetch_pipeline_marks_empty_transcript_for_fallback(self):
        url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        metadata = {"title": "Demo", "channel": "Channel", "duration": 120, "url": url}
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(fetch_transcript, "ensure_dependencies"), patch.object(
                fetch_transcript, "fetch_meta_with_ytdlp", return_value=metadata.copy()
            ), patch.object(fetch_transcript, "fetch_with_transcript_api", return_value=(
                [], "无可用字幕", None
            )), patch.object(fetch_transcript.sys, "argv", ["fetch_transcript.py", url, tmp]):
                fetch_transcript.main()
            saved = json.loads((Path(tmp) / "transcript_meta.json").read_text(encoding="utf-8"))
            self.assertFalse((Path(tmp) / "transcript_raw.txt").exists())
        self.assertFalse(saved["transcript_available"])

    def test_whisper_pipeline_uses_selected_model(self):
        url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        metadata = {"title": "Demo", "channel": "Channel", "duration": 120, "url": url}
        with tempfile.TemporaryDirectory() as tmp:
            audio_path = Path(tmp) / "audio.wav"
            audio_path.write_bytes(b"user audio")
            downloads = []

            def download(url, out):
                path = Path(out) / "audio.wav"
                downloads.append(str(path))
                path.write_bytes(b"audio fixture")
                return str(path)
            args = argparse.Namespace(url=url, output_dir=tmp, language="en", model="tiny")
            with patch.object(fetch_with_whisper, "parse_args", return_value=args), patch.object(
                fetch_with_whisper, "ensure_ytdlp"
            ), patch.object(fetch_with_whisper, "init_whisper", return_value="faster-whisper"), patch.object(
                fetch_with_whisper, "fetch_meta_with_ytdlp", return_value=metadata.copy()
            ), patch.object(fetch_with_whisper, "download_audio", side_effect=download), patch.object(
                fetch_with_whisper, "transcribe_with_faster_whisper", return_value=(
                    [{"start": 0, "text": "Hello", "duration": 1}], "en"
                )
            ) as transcribe:
                fetch_with_whisper.main()
            saved = json.loads((Path(tmp) / "transcript_meta.json").read_text(encoding="utf-8"))
            raw = (Path(tmp) / "transcript_raw.txt").read_text(encoding="utf-8")
            self.assertEqual(audio_path.read_bytes(), b"user audio")
            self.assertFalse(Path(downloads[0]).exists())
        transcribe.assert_called_once_with(downloads[0], "en", "tiny")
        self.assertEqual(saved["transcript_source"], "Whisper 离线转录（faster-whisper）")
        self.assertIn("Hello", raw)

    def test_validates_summary_provenance(self):
        self.assertEqual(validate_output.validate_output(VALID_SUMMARY, "summary"), [])
        errors = validate_output.validate_output(VALID_SUMMARY.replace("字幕来源：手动英文字幕\n", ""), "summary")
        self.assertIn("missing metadata: 字幕来源", errors)


if __name__ == "__main__":
    unittest.main()
