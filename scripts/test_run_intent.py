"""Tests for run-intent.sh with a fake `hermes`, so no Hermes, LLM, or cluster is needed. From the repo root:

python3 -m unittest discover -s scripts -p 'test_*.py' -v
"""

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "run-intent.sh"

# Records its arguments (one per line) and prints a report.
FAKE_HERMES = '#!/bin/sh\nprintf "%s\\n" "$@" > "$FAKE_HERMES_ARGS"\necho report\nexit "${FAKE_HERMES_EXIT:-0}"\n'


class RunIntentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        (self.tmp / "bin").mkdir()
        fake = self.tmp / "bin" / "hermes"
        fake.write_text(FAKE_HERMES)
        fake.chmod(0o755)
        (self.tmp / "config.yaml").write_text("model: {}\n")
        # a minimal install root: the tools plugin the runner copies, and the intents under test
        self.root = self.tmp / "root"
        shutil.copytree(REPO / "tools" / "flame", self.root / "tools" / "flame")

    def intent(self, name, text):
        folder = self.root / "intents" / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "intent.md").write_text(text)

    def run_intent(self, name, root=None, extra_env=None):
        env = {
            **os.environ,
            **(extra_env or {}),
            "PATH": f"{self.tmp / 'bin'}:{os.environ['PATH']}",
            "ALPHASEEK_LLM_API_KEY": "test",
            "ALPHASEEK_ROOT": str(root or self.root),
            "ALPHASEEK_CONFIG": str(self.tmp / "config.yaml"),
            "HERMES_HOME": str(self.tmp / "home"),
            "FAKE_HERMES_ARGS": str(self.tmp / "args.txt"),
        }
        (self.tmp / "home").mkdir(exist_ok=True)
        done = subprocess.run(["sh", str(SCRIPT), name], env=env, capture_output=True, text=True)
        args_file = self.tmp / "args.txt"
        args = args_file.read_text().splitlines() if args_file.exists() else []
        return done, args

    def test_preloads_the_skill_the_intent_declares(self):
        self.intent("demo", "---\nskills: [a7k]\n---\n\n# Intent: demo\n")
        done, args = self.run_intent("demo")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(args[args.index("--skills") + 1], "a7k")
        prompt = args[args.index("-z") + 1]
        self.assertIn("the skills it names (a7k)", prompt)
        self.assertIn("intents/demo/intent.md", prompt)
        reports = list((self.tmp / "home" / "reports" / "demo").glob("*/report-*.md"))
        self.assertEqual([r.read_text() for r in reports], ["report\n"])

    def test_several_skills_are_passed_comma_separated(self):
        self.intent("demo", "---\nskills: [a7k, macro-radar]  # comment\n---\n\n# Intent: demo\n")
        done, args = self.run_intent("demo")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(args[args.index("--skills") + 1], "a7k,macro-radar")

    def test_an_intent_without_skills_is_refused(self):
        for text in ("# Intent: demo\n", "---\ntitle: x\n---\n# Intent\n", "---\nskills: []\n---\n", "skills: [a7k]\n"):
            self.intent("demo", text)
            done, args = self.run_intent("demo")
            self.assertEqual(done.returncode, 2, text)
            self.assertIn("must declare skills", done.stderr)
            self.assertEqual(args, [], "Hermes must not run")

    def test_bad_skill_names_are_refused(self):
        for names in ("A7K", "a7k;rm -rf", "a7k,,b", ",a7k", "a7k,", "a b"):
            self.intent("demo", f"---\nskills: [{names}]\n---\n")
            done, _ = self.run_intent("demo")
            self.assertEqual(done.returncode, 2, names)

    def reports(self, intent="demo"):
        return sorted((self.tmp / "home" / "reports" / intent).glob("*/report-*.md"))

    def test_the_report_is_named_with_the_date_the_time_and_the_pod(self):
        self.intent("demo", "---\nskills: [a7k]\n---\n")
        done, _ = self.run_intent("demo", extra_env={"HOSTNAME": "alphaseek-demo-29433120-x7k2p"})
        self.assertEqual(done.returncode, 0, done.stderr)
        (report,) = self.reports()
        self.assertRegex(report.name, r"^report-\d{8}-\d{6}Z-alphaseek-demo-29433120-x7k2p\.md$")
        self.assertEqual(
            report.parent.name, re.search(r"report-(\d{4})(\d{2})(\d{2})", report.name).expand(r"\1-\2-\3")
        )
        self.assertIn(str(report), done.stdout)

    def test_runs_in_the_same_second_never_overwrite_each_other(self):
        self.intent("demo", "---\nskills: [a7k]\n---\n")
        for _ in range(4):  # same intent, same pod name, same second (likely): each still gets its own file
            done, _ = self.run_intent("demo", extra_env={"HOSTNAME": "pod-1"})
            self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(len({r.name for r in self.reports()}), 4)

    def test_hermes_failing_fails_the_run_with_its_status(self):
        self.intent("demo", "---\nskills: [a7k]\n---\n")
        done, _ = self.run_intent("demo", extra_env={"FAKE_HERMES_EXIT": "3"})
        self.assertEqual(done.returncode, 3)

    def test_unknown_intent(self):
        done, _ = self.run_intent("nope")
        self.assertEqual(done.returncode, 2)
        self.assertIn("unknown intent", done.stderr)


class RepositoryTests(unittest.TestCase):
    """Every intent in the repo names skills that exist."""

    def declared(self, path):
        lines = path.read_text().splitlines()
        self.assertEqual(lines[0], "---", f"{path} needs front matter")
        for line in lines[1:]:
            if line == "---":
                break
            if line.startswith("skills:"):
                return [s.strip() for s in line.split("[", 1)[1].split("]", 1)[0].split(",") if s.strip()]
        return []

    def test_every_intent_declares_existing_skills(self):
        intents = sorted((REPO / "intents").glob("*/intent.md"))
        self.assertTrue(intents)
        for path in intents:
            skills = self.declared(path)
            self.assertTrue(skills, f"{path} declares no skills")
            for skill in skills:
                self.assertTrue((REPO / "skills" / skill / "SKILL.md").is_file(), f"{path}: no skills/{skill}/SKILL.md")

    def test_the_real_a_share_intent_runs_on_all_six_skills(self):
        self.assertEqual(
            self.declared(REPO / "intents" / "a-share" / "intent.md"),
            [
                "china-macro",
                "usa-macro",
                "industry-trend",
                "usa-top-company",
                "china-top-company",
                "enterprise-analysis",
            ],
        )


if __name__ == "__main__":
    unittest.main()
