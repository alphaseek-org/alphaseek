"""Tests for a7k/scripts/apply.sh on a throwaway git repository: python3 -m unittest discover -s a7k/scripts -p 'test_*.py'"""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "apply.sh"


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout


class Apply(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo = self.tmp / "repo"
        (self.repo / "intents" / "demo").mkdir(parents=True)
        (self.repo / "skills" / "tool").mkdir(parents=True)
        (self.repo / "intents" / "demo" / "intent.md").write_text("the target\n")
        (self.repo / "intents" / "demo" / "practice.md").write_text("one\ntwo\nthree\n")
        (self.repo / "skills" / "tool" / "SKILL.md").write_text("one\ntwo\nthree\n")  # a system skill
        git(self.repo, "init", "-q")
        git(self.repo, "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A")
        git(self.repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "start")
        self.run_dir = self.tmp / "report" / "demo" / "run"
        self.proposals = self.run_dir / "proposals"
        self.proposals.mkdir(parents=True)

    def propose(self, path, text):
        target = self.proposals / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)

    def apply(self, *args):
        env = {**os.environ, "ALPHASEEK_REPO": str(self.repo)}
        return subprocess.run(["sh", str(SCRIPT), str(self.run_dir), *args], env=env, capture_output=True, text=True)

    def test_new_and_changed_files_are_copied_to_the_same_path_and_nothing_is_committed(self):
        self.propose("intents/demo/plan.md", "# Plan\n")
        self.propose("intents/demo/references/rules.md", "# Rules\n")
        self.propose("intents/demo/practice.md", "one\nTWO\nthree\n")
        done = self.apply()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual((self.repo / "intents/demo/plan.md").read_text(), "# Plan\n")
        self.assertEqual((self.repo / "intents/demo/references/rules.md").read_text(), "# Rules\n")
        self.assertEqual((self.repo / "intents/demo/practice.md").read_text(), "one\nTWO\nthree\n")
        self.assertIn("new       intents/demo/plan.md", done.stdout)
        self.assertIn("update    intents/demo/practice.md", done.stdout)
        self.assertEqual(git(self.repo, "log", "--oneline").count("\n"), 1)  # no commit made
        self.assertIn("plan.md", git(self.repo, "status", "--short"))

    def test_a_new_skill_of_the_intent_is_an_intent_file_like_any_other(self):
        self.propose("intents/demo/skills/fetch/SKILL.md", "# Fetch\n")
        self.propose("intents/demo/skills/fetch/scripts/fetch.py", "print(1)\n")
        done = self.apply()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue((self.repo / "intents/demo/skills/fetch/scripts/fetch.py").is_file())

    def test_a_dry_run_changes_nothing(self):
        self.propose("intents/demo/plan.md", "# Plan\n")
        done = self.apply("--dry-run")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("new       intents/demo/plan.md", done.stdout)
        self.assertIn("dry run", done.stdout)
        self.assertFalse((self.repo / "intents/demo/plan.md").exists())

    def test_only_intents_are_touched(self):
        self.propose("intents/demo/plan.md", "# Plan\n")
        self.propose(
            "skills/tool/SKILL.md", "changed\n"
        )  # a system skill: the development of AlphaSeek, not an intent's
        self.propose("README.md", "overwritten\n")
        self.propose("a7k/scripts/run.sh", "echo no\n")
        self.propose("eval_run_output.json", "{}\n")
        done = self.apply()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue((self.repo / "intents/demo/plan.md").is_file())
        self.assertEqual((self.repo / "skills/tool/SKILL.md").read_text(), "one\ntwo\nthree\n")
        self.assertFalse((self.repo / "README.md").exists())
        self.assertFalse((self.repo / "a7k").exists())
        self.assertFalse((self.repo / "eval_run_output.json").exists())

    def test_an_identical_file_is_unchanged(self):
        self.propose("intents/demo/intent.md", "the target\n")
        done = self.apply()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("unchanged intents/demo/intent.md", done.stdout)

    def test_a_file_with_uncommitted_changes_is_not_overwritten_unless_forced(self):
        (self.repo / "intents/demo/practice.md").write_text("mine\n")
        self.propose("intents/demo/practice.md", "theirs\n")
        self.propose("intents/demo/plan.md", "# Plan\n")
        done = self.apply()
        self.assertEqual(done.returncode, 1)
        self.assertIn("uncommitted changes", done.stderr)
        self.assertIn("intents/demo/practice.md", done.stderr)
        self.assertEqual((self.repo / "intents/demo/practice.md").read_text(), "mine\n")
        self.assertFalse((self.repo / "intents/demo/plan.md").exists())  # nothing was applied
        forced = self.apply("--force")
        self.assertEqual(forced.returncode, 0, forced.stderr)
        self.assertEqual((self.repo / "intents/demo/practice.md").read_text(), "theirs\n")

    PATCH = (
        "--- a/intents/demo/practice.md\n+++ b/intents/demo/practice.md\n@@ -1,3 +1,3 @@\n one\n-two\n+TWO\n three\n"
    )

    def test_a_patch_is_applied_when_no_file_covers_it_and_skipped_when_one_does(self):
        self.propose("practice.patch", self.PATCH)
        done = self.apply()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("patch     practice.patch", done.stdout)
        self.assertEqual((self.repo / "intents/demo/practice.md").read_text(), "one\nTWO\nthree\n")
        git(self.repo, "checkout", "--", ".")
        self.propose("intents/demo/practice.md", "one\nTWO\nthree\n")  # the full file covers the same patch
        again = self.apply()
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertIn("covered   practice.patch", again.stdout)

    def test_a_patch_without_a_and_b_prefixes_is_read_the_same_way(self):
        plain = self.PATCH.replace("a/intents", "intents").replace("b/intents", "intents")
        self.propose("plain.patch", plain)
        done = self.apply()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("patch     plain.patch", done.stdout)
        self.assertEqual((self.repo / "intents/demo/practice.md").read_text(), "one\nTWO\nthree\n")
        git(self.repo, "checkout", "--", ".")
        self.propose("intents/demo/practice.md", "one\nTWO\nthree\n")
        self.assertIn("covered   plain.patch", self.apply().stdout)

    def test_a_patch_that_changes_the_system_is_skipped(self):
        system = self.PATCH.replace("intents/demo/practice.md", "skills/tool/SKILL.md")
        self.propose("system.patch", system)
        done = self.apply()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("skipped   system.patch", done.stdout)
        self.assertEqual((self.repo / "skills/tool/SKILL.md").read_text(), "one\ntwo\nthree\n")

    def test_a_patch_that_deletes_renames_or_climbs_out_of_the_intent_is_skipped(self):
        delete = "--- a/skills/tool/SKILL.md\n+++ /dev/null\n@@ -1,3 +0,0 @@\n-one\n-two\n-three\n"
        rename = (
            "diff --git a/skills/tool/SKILL.md b/intents/demo/SKILL.md\nsimilarity index 100%\n"
            "rename from skills/tool/SKILL.md\nrename to intents/demo/SKILL.md\n"
        )
        climb = self.PATCH.replace("intents/demo/practice.md", "intents/demo/../../skills/tool/SKILL.md")
        for name, text in (("delete.patch", delete), ("rename.patch", rename), ("climb.patch", climb)):
            self.propose(name, text)
        done = self.apply()
        self.assertEqual(done.returncode, 0, done.stderr)
        for name in ("delete.patch", "rename.patch", "climb.patch"):
            self.assertIn(f"skipped   {name}", done.stdout)
        self.assertEqual((self.repo / "skills/tool/SKILL.md").read_text(), "one\ntwo\nthree\n")
        self.assertFalse((self.repo / "intents/demo/SKILL.md").exists())

    def test_only_the_intent_of_the_run_is_changed(self):
        (self.repo / "intents" / "other").mkdir()
        self.propose("intents/demo/plan.md", "# Plan\n")
        self.propose("intents/other/plan.md", "# Not mine\n")
        done = self.apply()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("skipped   intents/other/plan.md", done.stdout)
        self.assertTrue((self.repo / "intents/demo/plan.md").is_file())
        self.assertFalse((self.repo / "intents/other/plan.md").exists())

    def test_partial_leaves_a_file_with_changes_of_its_own_and_applies_the_rest(self):
        (self.repo / "intents/demo/practice.md").write_text("mine\n")
        self.propose("intents/demo/practice.md", "theirs\n")
        self.propose("intents/demo/plan.md", "# Plan\n")
        done = self.apply("--partial")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("left      intents/demo/practice.md", done.stdout)
        self.assertEqual((self.repo / "intents/demo/practice.md").read_text(), "mine\n")
        self.assertEqual((self.repo / "intents/demo/plan.md").read_text(), "# Plan\n")

    def test_a_patch_that_does_not_apply_stops_everything(self):
        self.propose("intents/demo/plan.md", "# Plan\n")
        self.propose("bad.patch", self.PATCH.replace("-two", "-nothing"))
        done = self.apply()
        self.assertEqual(done.returncode, 1)
        self.assertIn("does not apply", done.stderr)
        self.assertFalse((self.repo / "intents/demo/plan.md").exists())

    def test_partial_applies_what_can_be_applied_and_leaves_a_bad_patch(self):
        self.propose("intents/demo/plan.md", "# Plan\n")
        self.propose("bad.patch", self.PATCH.replace("-two", "-nothing"))
        done = self.apply("--partial")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("left      bad.patch", done.stdout)
        self.assertEqual((self.repo / "intents/demo/plan.md").read_text(), "# Plan\n")  # the good file was applied
        self.assertEqual((self.repo / "intents/demo/practice.md").read_text(), "one\ntwo\nthree\n")

    def test_usage_and_missing_proposals(self):
        env = {**os.environ, "ALPHASEEK_REPO": str(self.repo)}
        none = subprocess.run(["sh", str(SCRIPT)], env=env, capture_output=True, text=True)
        self.assertEqual(none.returncode, 2)
        self.assertIn("usage: a7k/scripts/apply.sh", none.stderr)
        shutil.rmtree(self.proposals)
        gone = self.apply()
        self.assertEqual(gone.returncode, 2)
        self.assertIn("no proposals", gone.stderr)


if __name__ == "__main__":
    unittest.main()
