import importlib.util
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(importlib.util.find_spec("yaml"), "standalone checker requires PyYAML")
class PortableSkillTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "clean workspace"
        self.folder.mkdir()
        self.script = ROOT / "skill-builder" / "scripts" / "check_skill.py"

    def run_check(self, directory):
        return subprocess.run([sys.executable, str(self.script), str(directory)], cwd=self.folder,
                              capture_output=True, text=True, timeout=10)

    def test_all_five_packages_survive_standalone_installation(self):
        for entry in ROOT.glob("*/SKILL.md"):
            with self.subTest(skill=entry.parent.name):
                target = self.folder / entry.parent.name
                shutil.copytree(entry.parent, target, ignore=shutil.ignore_patterns("__pycache__"))
                result = self.run_check(target)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_detects_duplicate_metadata_and_broken_or_external_resources(self):
        skill = self.folder / "local-demo"
        skill.mkdir()
        valid = "---\nname: local-demo\ndescription: Record decisions\n---\nMake a table."
        for change, evidence in [
            (valid.replace("description:", "description: Other\ndescription:"), "duplicate YAML key"),
            (valid + "\n[ref](references/guide.md)", "missing resource"),
            (valid + "\n[ref](../local.md)", "non-portable"),
            (valid + "\nUse `scripts/absent.py`", "missing resource"),
        ]:
            (skill / "SKILL.md").write_text(change, encoding="utf-8")
            result = self.run_check(skill)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(evidence, result.stdout + result.stderr)

    def test_traces_nested_links_and_shell_commands_without_running_them(self):
        skill = self.folder / "local-demo"
        docs = skill / "references"
        docs.mkdir(parents=True)
        (skill / "SKILL.md").write_text(
            "---\nname: local-demo\ndescription: Record decisions\n---\n[Guide](references/guide.md)",
            encoding="utf-8")
        guide = docs / "guide.md"
        guide.write_text(
            "[entry](../SKILL.md#example) [detail](more.md) [web](https://example.org/)\n"
            "`[sample](fiction.md)`\n"
            "```bash\npython3 \"$SKILL_DIR/scripts/record.py\" \"$OUT\"\n```\n"
            "```markdown\n[example](placeholder.md)\n```\n", encoding="utf-8")
        result = self.run_check(skill)
        self.assertNotEqual(result.returncode, 0)
        for value in ("references/guide.md", "more.md", "scripts/record.py"):
            self.assertIn(value, result.stdout)
        (skill / "scripts").mkdir()
        (skill / "scripts/record.py").write_text("raise RuntimeError('do not execute')\n")
        (docs / "more.md").write_text("[guide](guide.md) [parent](../../private.md)\n")
        self.assertIn("non-portable", self.run_check(skill).stdout)
        (docs / "more.md").write_text("[guide](guide.md)\n")
        result = self.run_check(skill)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
