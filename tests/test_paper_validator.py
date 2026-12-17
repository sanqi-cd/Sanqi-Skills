import importlib.util
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location(
    "paper_validate_note", ROOT / "paper-explainer" / "scripts" / "validate_note.py"
)
validate_note = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(validate_note)


VALID_NOTE = """# Demo Paper

**作者**: A. Researcher | **链接**: https://example.org/paper

## 来源与证据边界
使用论文全文。

## 一句话速读
论文提出一个方法。

## 引言
作者陈述：现有方法存在问题。[p. 1]

## 方法
解读：该模块可以理解为过滤器。[§3.2]

## 实验
论文证据：表格显示基线差异。[Table 2]

## 结论
作者声称方法有改进。数据仍有局限。

## 局限与边界
样本范围有限。
"""


class PaperValidatorTest(unittest.TestCase):
    def test_accepts_evidence_bounded_note(self):
        self.assertEqual(validate_note.validate_note(VALID_NOTE), [])

    def test_rejects_abstract_only_shape(self):
        errors = validate_note.validate_note("# Paper\n\n## 一句话速读\n只有摘要。")
        self.assertIn("missing section: 证据边界", errors)
        self.assertTrue(any("locators" in error for error in errors))

    def test_rejects_locator_outside_pdf_and_repeated_only(self):
        errors = validate_note.validate_note(VALID_NOTE.replace("[§3.2]", "[p. 99]"), page_count=12)
        self.assertTrue(any("exceeds source page count" in error for error in errors))
        repeated = VALID_NOTE.replace("[§3.2]", "[p. 1]").replace("[Table 2]", "[p. 1]")
        self.assertTrue(any("distinct" in error for error in validate_note.validate_note(repeated)))

    def test_rejects_empty_method_section(self):
        errors = validate_note.validate_note(VALID_NOTE.replace("解读：该模块可以理解为过滤器。[§3.2]", ""))
        self.assertIn("方法 section needs a source locator", errors)

    def test_quick_conclusion_cannot_also_supply_conclusion(self):
        note = VALID_NOTE.replace("一句话速读", "快速结论").replace("## 结论", "## 待核实")
        self.assertIn("missing section: 结论", validate_note.validate_note(note))

    def test_empty_sections_and_fenced_evidence_do_not_count(self):
        note = VALID_NOTE.replace("使用论文全文。", "").replace("[Table 2]", "\n```\n[Table 2]\n```")
        errors = validate_note.validate_note(note)
        self.assertIn("empty section: 证据边界", errors)
        self.assertIn("实验 section needs a source locator", errors)

    def test_normalizes_locator_spacing_and_supports_local_theory_notes(self):
        note = VALID_NOTE.replace("## 实验", "## 证明与推论").replace(
            "**链接**: https://example.org/paper", "**来源文件**: demo.pdf")
        self.assertEqual(validate_note.validate_note(note), [])
        errors = validate_note.validate_note(note.replace("[§3.2]", "[P.1]"))
        self.assertTrue(any("distinct" in error for error in errors))

    def test_each_attributed_claim_needs_nearby_evidence(self):
        for placement in ("\n\n其他结果 [Table 2]", "\n- 解读：还需要复测。[Table 2]",
                          "\n- **论文证据**：附加结果。[Table 2]"):
            note = VALID_NOTE.replace("论文证据：表格显示基线差异。[Table 2]",
                                      "- **论文证据**：准确率提高三个点。" + placement)
            self.assertTrue(any("论文证据" in error and "locator" in error
                                for error in validate_note.validate_note(note)))

    def test_wrapped_claim_and_markdown_quote_keep_their_locator(self):
        note = VALID_NOTE.replace("作者陈述：", "> **作者陈述：** ").replace(
            "论文证据：表格显示基线差异。[Table 2]", "- **论文证据**：表格显示基线差异。\n  [Table 2]")
        self.assertEqual(validate_note.validate_note(note), [])


if __name__ == "__main__":
    unittest.main()
