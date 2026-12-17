import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from PIL import Image


ROOT = Path(__file__).resolve().parent.parent
SCRIPT_DIR = ROOT / "xhs-image-text-generator" / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))


def load_module(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPT_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


render_carousel = load_module("render_carousel_html")
validate_delivery = load_module("validate_delivery")
normalize_input = load_module("normalize_input")


def sample_carousel():
    return {
        "topic": "高效学习",
        "audience": "职场新人",
        "angle": "四步建立复盘系统",
        "visual_system": {
            "style": "editorial utility",
            "background": "#F6F4EE",
            "foreground": "#1D2420",
            "accent": "#E5484D",
        },
        "pages": [
            {
                "number": index,
                "role": "cover" if index == 1 else "cta" if index == 6 else "content",
                "title": f"第 {index} 页",
                "subtitle": "一个清晰的信息点",
                "bullets": ["可执行步骤"],
                "visual_note": "文字层级清晰",
                "source_note": "",
            }
            for index in range(1, 7)
        ],
    }


class XhsToolsTest(unittest.TestCase):
    def test_carousel_renders_without_external_assets(self):
        data = sample_carousel()
        self.assertEqual(render_carousel.validate_carousel(data), [])
        output = render_carousel.render(data)
        self.assertEqual(output.count('<article class="card'), 6)
        self.assertNotIn("http://", output)
        self.assertIn("container-type:inline-size", output)
        self.assertIn("cqw", output)

    def test_manual_title_breaks_escape_source_markup(self):
        data = sample_carousel()
        data["pages"][0]["title"] = "周会前\n检查 <表格>"
        html = render_carousel.render(data)
        self.assertIn("周会前<br>检查 &lt;表格&gt;", html)
        self.assertNotIn("<表格>", html)

    def test_delivery_allows_explicit_html_preview(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for filename in validate_delivery.REQUIRED_FILES:
                if filename == "carousel.json":
                    content = json.dumps(sample_carousel(), ensure_ascii=False)
                else:
                    content = "complete"
                (root / filename).write_text(content, encoding="utf-8")
            (root / "cards.html").write_text(render_carousel.render(sample_carousel()), encoding="utf-8")
            self.assertEqual(validate_delivery.validate_package(root, allow_html=True), [])
            edited = sample_carousel()
            edited["pages"][2]["title"] = "改过的文案"
            (root / "carousel.json").write_text(json.dumps(edited), encoding="utf-8")
            (root / "quality-check.md").write_text("# 发布前检查", encoding="utf-8")
            issues = validate_delivery.validate_package(root, allow_html=True)
            self.assertIn("empty quality-check.md", issues)
            self.assertTrue(any("differs" in issue for issue in issues))
            (root / "cards.html").write_text("", encoding="utf-8")
            self.assertTrue(any("rendered pages" in error for error in validate_delivery.validate_package(root, allow_html=True)))

    def test_delivery_rejects_stale_or_swapped_pages_even_if_the_preview_is_current(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = sample_carousel()
            for filename in validate_delivery.REQUIRED_FILES:
                (root / filename).write_text("complete", encoding="utf-8")

            def update_preview():
                (root / "carousel.json").write_text(json.dumps(data), encoding="utf-8")
                preview = render_carousel.render(data)
                (root / "cards.html").write_text(preview, encoding="utf-8")
                return hashlib.sha256(preview.encode()).hexdigest()

            images = root / "images"
            images.mkdir()
            exported = {}
            for number in range(1, 7):
                path = images / f"page-{number:02d}.png"
                page = Image.new("RGB", (720, 900), "white")
                page.paste("black", (20, 40, 350, 50 * number))
                page.save(path)
                exported[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
            metadata = {"version": 1, "html_sha256": update_preview(), "pages": exported}
            record = images / "export.json"
            record.write_text(json.dumps(metadata))
            self.assertEqual(validate_delivery.validate_package(root), [])
            data["pages"][2]["title"] = "确认 80 人有效报名"
            update_preview()
            self.assertTrue(any("re-export" in e for e in validate_delivery.validate_package(root)))
            metadata["html_sha256"] = update_preview()
            record.write_text(json.dumps(metadata))
            one, two = images / "page-01.png", images / "page-02.png"
            first, second = one.read_bytes(), two.read_bytes()
            one.write_bytes(second)
            two.write_bytes(first)
            errors = validate_delivery.validate_package(root)
            for image in (one, two):
                self.assertTrue(any(image.name in error for error in errors))
            record.write_text("invalid json")
            self.assertTrue(any("export.json" in e for e in validate_delivery.validate_package(root)))
            record.unlink()
            self.assertEqual(validate_delivery.validate_package(root), [])
            self.assertTrue(validate_delivery.validate_package(root, require_export=True))

    def test_delivery_rejects_wrong_dimensions_and_missing_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for filename in validate_delivery.REQUIRED_FILES:
                content = json.dumps(sample_carousel(), ensure_ascii=False) if filename == "carousel.json" else "complete"
                (root / filename).write_text(content, encoding="utf-8")
            image_dir = root / "images"
            image_dir.mkdir()
            for number in (1, 2, 3, 4, 5, 7):
                Image.new("RGB", (1080, 1350 if number != 3 else 1080)).save(image_dir / f"page-{number:02d}.png")
            errors = validate_delivery.validate_package(root)
            self.assertTrue(any("page-03.png" in error for error in errors))
            self.assertTrue(any("consecutive" in error for error in errors))

    def test_delivery_accepts_valid_images_and_rejects_corrupt_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for filename in validate_delivery.REQUIRED_FILES:
                content = json.dumps(sample_carousel(), ensure_ascii=False) if filename == "carousel.json" else "complete"
                (root / filename).write_text(content, encoding="utf-8")
            image_dir = root / "images"
            image_dir.mkdir()
            for number in range(1, 7):
                page = Image.new("RGB", (1080, 1440), "white")
                page.paste("black", (20, 40, 350, 50 * number))
                page.save(image_dir / f"page-{number:02d}.png")
            self.assertEqual(validate_delivery.validate_package(root), [])
            (image_dir / "page-03.png").write_bytes((image_dir / "page-01.png").read_bytes())
            Image.new("RGB", (1080, 1440), "white").save(image_dir / "page-02.png")
            issues = validate_delivery.validate_package(root)
            self.assertTrue(any("identical" in error for error in issues))
            self.assertTrue(any("blank image" in error for error in issues))
            (image_dir / "page-04.png").write_bytes(b"not an image")
            self.assertTrue(any("unreadable image" in error for error in validate_delivery.validate_package(root)))

    def test_rejects_misplaced_cover_invalid_number_and_poor_contrast(self):
        data = sample_carousel()
        data["pages"][0].update(number=True, role="content")
        data["pages"][1]["role"] = "cover"
        data["visual_system"]["foreground"] = "#FFFFFF"
        errors = render_carousel.validate_carousel(data)
        for word in ("cover", "number", "contrast"):
            self.assertTrue(any(word in err for err in errors))

    def test_source_links_and_inline_facts_survive_extraction(self):
        _, text = normalize_input.normalize_html('<p>节省<b>15</b>% <a href="/study">原文</a></p>')
        self.assertIn("节省15%", text)
        self.assertIn("/study", text)
        _, row = normalize_input.normalize_html("<table><tr><td>12</td><td>34</td></tr></table>")
        self.assertNotIn("1234", row)
        self.assertIn("https://example.org", normalize_input.normalize_markdown("[研究](https://example.org)"))

    def test_normalizes_html_and_removes_scripts(self):
        title, body = normalize_input.normalize_html(
            "<html><title>Demo</title><script>bad()</script><p>Hello</p></html>"
        )
        self.assertEqual(title, "Demo")
        self.assertEqual(body, "Hello")


if __name__ == "__main__":
    unittest.main()
