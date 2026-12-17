"""Opt-in real browser tests. Set CHROME_BIN and install Playwright to run."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
CAROUSEL = ROOT / "xhs-image-text-generator" / "scripts" / "export_pages.py"


@unittest.skipUnless(os.getenv("CHROME_BIN"), "set CHROME_BIN for real Chromium layout checks")
class BrowserTests(unittest.TestCase):
    def test_export_stops_on_overflow_and_preserves_existing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "test copy.json"
            images = Path(tmp) / "images"
            example = ROOT / "examples/xhs-image-text-generator/ai-morning-workflow/carousel.json"
            data = json.loads(example.read_text(encoding="utf-8"))
            script = [sys.executable, str(CAROUSEL), str(source), str(images)]
            original = data["pages"][-1]["bullets"]
            data["pages"][-1]["bullets"] = ["字" * 48] * 6
            source.write_text(json.dumps(data), encoding="utf-8")
            failure = subprocess.run(script, cwd=tmp, capture_output=True, text=True, timeout=60)
            self.assertNotEqual(failure.returncode, 0)
            self.assertIn("page 8 overflows", failure.stderr)
            self.assertFalse(list(images.glob("*.png")))
            data["pages"][-1]["bullets"] = original
            source.write_text(json.dumps(data), encoding="utf-8")
            subprocess.run(script, cwd=tmp, check=True, timeout=60)
            files = sorted(images.glob("*.png"))
            self.assertEqual(len(files), 8)
            record = json.loads((images / "export.json").read_text(encoding="utf-8"))
            self.assertEqual(record["html_sha256"], hashlib.sha256(example.with_name("cards.html").read_bytes()).hexdigest())
            for path in files:
                self.assertEqual(record["pages"][path.name], hashlib.sha256(path.read_bytes()).hexdigest())
                with Image.open(path) as image:
                    self.assertEqual(image.size, (1080, 1350))
            files[0].write_bytes(b"previous work")
            failure = subprocess.run(script, cwd=tmp, capture_output=True, text=True, timeout=15)
            self.assertNotEqual(failure.returncode, 0)
            self.assertEqual(files[0].read_bytes(), b"previous work")

    def test_progress_backup_merges_across_browsers_without_transferring_personal_data(self):
        from playwright.sync_api import sync_playwright

        url = (ROOT / "examples/learning-path-designer/data-analyst-transition/growth-map.html").as_uri()
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ["CHROME_BIN"], headless=True)
            source = browser.new_page(offline=True)
            source.set_default_timeout(2500)
            source.goto(url)
            source.locator("#taskList input").first.check()
            with source.expect_download() as event:
                source.locator("#exportProgress").click()
            path = Path(tmp) / "progress.json"
            event.value.save_as(path)
            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(set(payload), {"version", "plan", "completed"})
            self.assertEqual(payload["completed"], ["0-0"])
            source.close()

            target = browser.new_page(offline=True, viewport={"width": 390, "height": 850})
            target.set_default_timeout(2500)
            target.add_init_script("Storage.prototype.setItem = () => { throw Error('disabled'); };")
            target.goto(url)
            target.locator("#taskList input").nth(1).check()

            def restore(data, expected):
                path.write_text(data, encoding="utf-8")
                target.locator("#importFile").set_input_files(path)
                target.wait_for_function("msg => document.querySelector('#backupStatus').textContent.includes(msg)",
                                         arg=expected)
                return target.locator("#globalProgress").inner_text()

            self.assertTrue(restore(json.dumps(payload), "新增 1 项").startswith("2 /"))
            self.assertTrue(restore(json.dumps(payload), "新增 0 项").startswith("2 /"))
            for invalid, message in [
                ("{", "读取失败"),
                (json.dumps(dict(payload, plan="other-plan")), "不属于"),
                (json.dumps(dict(payload, completed=["1-1", "unknown"])), "无效任务"),
            ]:
                self.assertTrue(restore(invalid, message).startswith("2 /"))
            self.assertTrue(target.locator("#taskList input").first.is_checked())
            self.assertTrue(target.locator("#taskList input").nth(1).is_checked())
            self.assertIn("仅本次", target.locator("#storageStatus").inner_text())
            self.assertEqual(target.locator("#nextTitle").inner_text().split(" · ")[0], "第 2 周")
            with target.expect_download() as event:
                target.locator("#exportProgress").click()
            event.value.save_as(path)
            self.assertEqual(set(json.loads(path.read_text())["completed"]), {"0-0", "0-1"})
            browser.close()

    def test_example_layout_and_persistence(self):
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ["CHROME_BIN"], headless=True)
            for width in (390, 1500):
                for html in ROOT.glob("examples/*/*/*.html"):
                    with self.subTest(example=html, width=width):
                        page = browser.new_page(viewport={"width": width, "height": 960}, offline=True)
                        page.goto(html.as_uri())
                        page.evaluate("document.fonts.ready")
                        if html.name == "growth-map.html":
                            page.locator("#taskList input").first.check(timeout=3000)
                            page.reload()
                            self.assertTrue(page.locator("#taskList input").first.is_checked())
                            page.locator(".stage-tab").last.click(timeout=3000)
                            self.assertEqual(page.locator(".phase-tab.active").count(), 1)
                        else:
                            self.assertEqual(page.locator(".card").count(), 8)
                            self.assertTrue(page.locator(".card").evaluate_all(
                                "cards => cards.every(c => c.scrollHeight <= c.clientHeight + 1)"))
                        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                        page.close()
            browser.close()
