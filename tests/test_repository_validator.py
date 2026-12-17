import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location(
    "validate_repository", ROOT / "scripts" / "validate_repository.py"
)
validate_repository = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(validate_repository)


class RepositoryValidatorTest(unittest.TestCase):
    def test_top_level_keys_ignore_nested_metadata(self):
        content = """---
name: demo
description: Demo
metadata:
  author: "demo"
---
"""
        self.assertEqual(
            validate_repository.top_level_keys(content),
            {"name", "description", "metadata"},
        )

    def test_all_repository_skills_are_discoverable(self):
        names = {skill["name"] for skill in validate_repository.scan_skills(ROOT)}
        self.assertEqual(
            names,
            {
                "learning-path-designer",
                "paper-explainer",
                "skill-builder",
                "xhs-image-text-generator",
                "youtube-podcast-to-md",
            },
        )

    def test_eval_fixture_requirements(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            skill_dir = root / "demo"
            eval_dir = skill_dir / "evals"
            eval_dir.mkdir(parents=True)
            cases = [
                {
                    "id": index + 1,
                    "prompt": f"Test prompt {index}",
                    "expected_output": "Test output",
                    "assertions": ["Test assertion"],
                    "input_status": "self_contained",
                }
                for index in range(3)
            ]
            cases[1]["input_status"] = "needs_fixture"
            (eval_dir / "evals.json").write_text(
                json.dumps({"skill_name": "demo", "evals": cases}), encoding="utf-8"
            )
            (eval_dir / "trigger-evals.json").write_text(
                json.dumps({"skill_name": "demo", "cases": [
                    {"prompt": f"Test {index}", "reason": "Test", "should_trigger": index % 2 == 0}
                    for index in range(12)
                ]}),
                encoding="utf-8",
            )

            with patch.object(validate_repository, "ROOT", root):
                errors = []
                validate_repository.validate_eval_files(skill_dir, "demo", errors)
                self.assertTrue(any("case 2 must describe its missing fixture" in error for error in errors))

                cases[1]["fixture_requirements"] = "Attach a readable source document."
                (eval_dir / "evals.json").write_text(
                    json.dumps({"skill_name": "demo", "evals": cases}), encoding="utf-8"
                )
                errors = []
                validate_repository.validate_eval_files(skill_dir, "demo", errors)
                self.assertEqual(errors, [])

                cases[1]["id"] = cases[0]["id"]
                cases[2]["assertions"] = [" "]
                (eval_dir / "evals.json").write_text(json.dumps({"skill_name": "demo", "evals": cases}))
                path = eval_dir / "trigger-evals.json"
                triggers = json.loads(path.read_text())
                triggers["cases"][0]["should_trigger"] = 1
                triggers["cases"][1]["prompt"] = " TEST   0 "
                path.write_text(json.dumps(triggers))
                validate_repository.validate_eval_files(skill_dir, "demo", errors)
                for phrase in ("unique positive", "non-blank", "boolean", "six cases", "repeats"):
                    self.assertTrue(any(phrase in error for error in errors))

    def test_rejects_nonportable_links(self):
        errors = []
        validate_repository.validate_local_references(ROOT / "skill-builder", "[tool](../README.md)", errors)
        self.assertTrue(any("outside the package" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
