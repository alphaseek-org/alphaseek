import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import methods


def bundle(script="print('first')"):
    return {
        "skills": [
            {
                "name": "check-evidence",
                "description": "Check source evidence",
                "instructions": "## Inputs\nSources\n## Outputs\nSummary\n## Procedure\nRun scripts/check.py",
                "scripts": {"check.py": script},
            }
        ]
    }


class TestMethods(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.shared = Path(tmp.name)
        self.goal = self.shared / "report/sample/r1/snapshot/goal.md"
        self.goal.parent.mkdir(parents=True)
        self.goal.write_text("Find original sources")
        self.persistent = self.shared / "intents/sample"
        self.root = self.persistent / "skills"
        self.script = self.root / "check-evidence/scripts/check.py"
        self.generate = Mock(return_value=json.dumps(bundle()))

    def test_first_use_and_reuse(self):
        self.assertEqual(methods.prepare(self.goal, self.persistent, self.generate), self.root)
        self.assertIn("Find original sources", self.generate.call_args.args[0])
        self.assertEqual(subprocess.check_output([self.script], text=True), "first\n")
        self.assertEqual(methods.prepare(self.goal, self.persistent, self.generate), self.root)
        self.generate.assert_called_once()

    def test_empty_directory_can_be_initialized(self):
        self.root.mkdir(parents=True)
        methods.prepare(self.goal, self.persistent, self.generate)
        self.assertTrue(self.script.exists())

    def test_improvement_applies_only_to_future_snapshots(self):
        methods.prepare(self.goal, self.persistent, self.generate)
        frozen = self.goal.parent / "skills"
        shutil.copytree(self.root, frozen)
        ask = Mock(return_value=json.dumps(bundle("print('revised')")))
        self.assertTrue(methods.improve(self.goal, self.persistent, "missing corroboration", ask))
        self.assertIn("missing corroboration", ask.call_args.args[0])
        self.assertIn("print('first')", ask.call_args.args[0])
        self.assertIn("first", (frozen / self.script.relative_to(self.root)).read_text())
        methods.prepare(self.goal, self.persistent, self.generate)
        self.assertIn("revised", self.script.read_text())
        self.generate.assert_called_once()

    def test_no_change_or_failed_proposal_preserves_good_package(self):
        methods.prepare(self.goal, self.persistent, self.generate)
        original = self.script.stat().st_ino
        self.assertFalse(methods.improve(self.goal, self.persistent, "ok", lambda _: '{"unchanged":true}'))
        for response in ("bad JSON", '{"unchanged":1}', json.dumps(bundle("return 1"))):
            with self.subTest(response=response), self.assertRaises(ValueError):
                methods.improve(self.goal, self.persistent, "bad", Mock(return_value=response))
        with self.assertRaises(TimeoutError):
            methods.improve(self.goal, self.persistent, "missing", Mock(side_effect=TimeoutError))
        self.assertEqual(original, self.script.stat().st_ino)
        methods.prepare(self.goal, self.persistent, self.generate)
        self.generate.assert_called_once()

    def test_changed_goal_regenerates_only_after_validation(self):
        methods.prepare(self.goal, self.persistent, self.generate)
        self.goal.write_text("A different goal")
        with self.assertRaises(ValueError):
            methods.prepare(self.goal, self.persistent, lambda _: '{"skills":[]}')
        self.assertIn("first", self.script.read_text())
        with self.assertRaisesRegex(ValueError, "different goal"):
            methods.improve(self.goal, self.persistent, "feedback", self.generate)
        methods.prepare(self.goal, self.persistent, lambda _: json.dumps(bundle("print('different')")))
        self.assertIn("different", self.script.read_text())

    def test_bad_generation_never_publishes(self):
        for invalid in (
            {"name": "../escape"},
            {"name": "research-round"},
            {"instructions": "missing sections"},
            {"description": ""},
            {"instructions": bundle()["skills"][0]["instructions"] + " and scripts/missing.py"},
            {"scripts": {"check.py": "#!/bin/sh\nprint('bad')"}},
            {"scripts": {}},
            {"scripts": {"../escape.py": "print(1)"}},
            {"scripts": {"check.py": "print("}},
            {"scripts": {"check.py": "# empty"}},
        ):
            with self.subTest(invalid=invalid):
                response = bundle()
                response["skills"][0].update(invalid)
                with self.assertRaises(ValueError):
                    methods.prepare(self.goal, self.persistent, Mock(return_value=json.dumps(response)))
                self.assertFalse(self.root.exists())

    def test_reject_symlink_and_corruption_on_reuse(self):
        methods.prepare(self.goal, self.persistent, self.generate)
        self.script.write_text("print(")
        with self.assertRaisesRegex(ValueError, "invalid Python"):
            methods.prepare(self.goal, self.persistent, self.generate)
        self.script.unlink()
        self.script.symlink_to(self.goal)
        with self.assertRaisesRegex(ValueError, "symlinks"):
            methods.prepare(self.goal, self.persistent, self.generate)

    def test_interrupted_publish_restores_previous_skills(self):
        methods.prepare(self.goal, self.persistent, self.generate)
        rename = Path.rename

        def fail_staged(source, target):
            if source.name == "skills" and target == self.root:
                raise OSError("disk full")
            return rename(source, target)

        with patch.object(Path, "rename", fail_staged), self.assertRaisesRegex(OSError, "disk full"):
            methods.improve(self.goal, self.persistent, "feedback", lambda _: json.dumps(bundle("print(1)")))
        self.assertIn("first", self.script.read_text())
        self.root.rename(self.persistent / ".previous-skills")
        methods.prepare(self.goal, self.persistent, self.generate)
        self.generate.assert_called_once()
        self.assertIn("first", self.script.read_text())
