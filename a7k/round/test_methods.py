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

    def test_source_id_package_counts_identifiers_and_rejects_bad_rows(self):
        response = {"name": "audit-sources", "description": "Audit sources", "python": "@source-ids"}
        methods.prepare(self.goal, self.persistent, Mock(side_effect=["invalid", json.dumps(response)]))
        folder = self.root / "audit-sources"
        script = folder / "scripts/check.py"
        self.assertIn("coverage only", (folder / "SKILL.md").read_text())
        for rows, expected in [
            ("A\nB\nA", 2),
            ("Source A: launch scheduled for June\nSource A: location announced\nSource B: launch postponed", 2),
            ("Source A: same claim\nSource B: same claim", 2),
            (" source-12  \nSource source-12: first: second\n\nsource-12\nSOURCE-12", 2),
            ("Source 来源一: 事实\n来源一", 1),
            (" \n", 0),
        ]:
            with self.subTest(rows=rows):
                self.assertEqual(subprocess.check_output([script], input=rows, text=True), f"{expected}\n")
        for rows in ["A\nSource : no identifier", "Source A:", "two words", "--"]:
            with self.subTest(rows=rows):
                result = subprocess.run([script], input=rows, text=True, capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")

    def test_reject_work_orders_and_counts_as_proof(self):
        methods.prepare(self.goal, self.persistent, self.generate)
        original = (self.script.parent.parent / "SKILL.md").read_bytes()
        for bad in [
            "Revise the 'check-evidence' skill to cover dates.",
            "Count distinct source labels to determine the current status.",
        ]:
            with self.subTest(bad=bad):
                ask = Mock(side_effect=["{}", json.dumps({"skill": "check-evidence", "guidance": bad})])
                with self.assertRaises(ValueError):
                    methods.improve(self.goal, self.persistent, "feedback", ask)
                self.assertEqual(original, (self.script.parent.parent / "SKILL.md").read_bytes())

    def test_first_use_and_reuse(self):
        self.assertEqual(methods.prepare(self.goal, self.persistent, self.generate), self.root)
        self.assertIn("Find original sources", self.generate.call_args.args[0])
        self.assertEqual(subprocess.check_output([self.script], text=True), "first\n")
        self.assertEqual(methods.prepare(self.goal, self.persistent, self.generate), self.root)
        self.generate.assert_called_once()

    def test_malformed_json_retries_once_with_simple_check_and_reuses(self):
        response = {"name": "count_labels", "description": "Count source labels", "python": "print(2)"}
        malformed = '{"skills":[{"instructions":"## Inputs\nraw newline"}]}'
        ask = Mock(side_effect=[malformed, json.dumps(response)])
        methods.prepare(self.goal, self.persistent, ask)
        self.assertIn(methods.SIMPLE_CONTRACT, ask.call_args.args[0])
        self.assertIn("Find original sources", ask.call_args.args[0])
        self.assertIn("print(2)", (self.root / "count-labels/scripts/check.py").read_text())
        self.assertEqual(methods.prepare(self.goal, self.persistent, ask), self.root)
        self.assertEqual(ask.call_count, 2)

    def test_incomplete_skill_is_retried_before_publication(self):
        response = {"name": "check", "description": "Count items", "python": "print(2)"}
        ask = Mock(side_effect=['{"skills":[{"name":"missing-fields"}]}', json.dumps(response)])
        methods.prepare(self.goal, self.persistent, ask)
        self.assertEqual(ask.call_count, 2)
        self.assertEqual(list(self.root.iterdir()), [self.root / "check"])

    def test_malformed_retry_never_replaces_previous_package(self):
        methods.prepare(self.goal, self.persistent, self.generate)
        self.goal.write_text("New goal")
        check = {"name": "count", "description": "Count labels", "python": "print(1)"}
        for bad in ("{", "{}", json.dumps(dict(check, name="../bad")), json.dumps(dict(check, python="print("))):
            with self.subTest(bad=bad):
                ask = Mock(side_effect=['{"skills":[', bad])
                with self.assertRaises(ValueError):
                    methods.prepare(self.goal, self.persistent, ask)
                self.assertEqual(ask.call_count, 2)
                self.assertIn("first", self.script.read_text())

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

    def test_invalid_bundle_can_receive_valid_procedure_edit(self):
        methods.prepare(self.goal, self.persistent, self.generate)
        script = self.script.read_bytes()
        ask = Mock(side_effect=['{"skills":[]}', '{"skill":"check-evidence","guidance":"Check each date."}'])
        self.assertTrue(methods.improve(self.goal, self.persistent, "evaluation", ask))
        self.assertIn("Check each date.", (self.script.parent.parent / "SKILL.md").read_text())
        self.assertEqual(self.script.read_bytes(), script)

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
