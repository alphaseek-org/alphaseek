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


class Harness(unittest.TestCase):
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

    def intent(self, name, text, practice=True):
        """Write intent.md, and practice.md with the `skills:` line of the front matter (the practice names the skills)."""
        folder = self.root / "intents" / name
        folder.mkdir(parents=True, exist_ok=True)
        lines = text.split("\n")
        skills = [line for line in lines[1:] if line.startswith("skills:")] if lines[0] == "---" else []
        (folder / "intent.md").write_text("\n".join(line for line in lines if line not in skills))
        if practice:
            front = "---\n" + "\n".join(skills) + "\n---\n" if skills else ""
            (folder / "practice.md").write_text(front + "\n# Practice\n")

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


class RunIntentTests(Harness):
    def test_preloads_the_skill_the_intent_declares(self):
        self.intent("demo", "---\nskills: [a7k]\n---\n\n# Intent: demo\n")
        done, args = self.run_intent("demo")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(args[args.index("--skills") + 1], "a7k")
        prompt = args[args.index("-z") + 1]
        self.assertIn("the skills (a7k)", prompt)
        self.assertIn("intents/demo/intent.md", prompt)
        self.assertIn("intents/demo/practice.md", prompt)
        for rule in (
            "published research report",
            "do not recommend buying, selling or holding",
            "never as a bare URL",
            "Asia/Shanghai",
        ):
            self.assertIn(rule, prompt)
        self.assertNotIn("say in the report what you did differently", prompt)
        reports = list((self.tmp / "home" / "reports" / "demo").glob("*/report-*.md"))
        self.assertEqual([r.read_text() for r in reports], ["report\n"])

    def test_an_internal_intent_does_not_get_the_voice_of_a_published_report(self):
        self.intent("demo", "---\nskills: [a7k]\nstyle: internal\n---\n\n# Intent: demo\n")
        done, args = self.run_intent("demo")
        self.assertEqual(done.returncode, 0, done.stderr)
        prompt = args[args.index("-z") + 1]
        self.assertIn("intents/demo/intent.md", prompt)
        self.assertNotIn("published research report", prompt)
        self.assertNotIn("bare URL", prompt)

    def test_the_eval_and_improve_intents_are_internal_and_the_a_share_intent_is_not(self):
        for name, internal in (("eval", True), ("improve", True), ("a-share", False)):
            text = (REPO / "intents" / name / "intent.md").read_text().split("\n---\n")[0]
            self.assertEqual("\nstyle: internal" in text, internal, name)

    def test_an_intent_without_a_practice_is_refused(self):
        self.intent("demo", "---\nskills: [a7k]\n---\n\n# Intent: demo\n", practice=False)
        done, _ = self.run_intent("demo")
        self.assertEqual(done.returncode, 2)
        self.assertIn("no practice.md", done.stderr)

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

    def test_every_intent_has_a_practice_and_names_no_tool_or_skill(self):
        names = re.compile(
            r"mcp__|\bcrawl\b|web_search|web_extract|run_codes?\b|`(?:china|usa)-[a-z-]+`|industry-trend|enterprise-analysis|eval_run\.py"
        )
        for folder in sorted(p for p in (REPO / "intents").iterdir() if p.is_dir() and not p.name.startswith("_")):
            self.assertTrue((folder / "practice.md").is_file(), f"{folder} has no practice.md")
            intent = (folder / "intent.md").read_text()
            self.assertNotIn("\n## Procedure", intent, f"{folder}: steps belong in practice.md")
            self.assertEqual(names.findall(intent), [], f"{folder}: the intent names a tool or a skill")

    def test_every_intent_declares_existing_skills(self):
        intents = sorted((REPO / "intents").glob("*/practice.md"))
        self.assertTrue(intents)
        for path in intents:
            skills = self.declared(path)
            self.assertTrue(skills, f"{path} declares no skills")
            for skill in skills:
                self.assertTrue((REPO / "skills" / skill / "SKILL.md").is_file(), f"{path}: no skills/{skill}/SKILL.md")

    def test_the_real_a_share_intent_runs_on_all_six_skills(self):
        self.assertEqual(
            self.declared(REPO / "intents" / "a-share" / "practice.md"),
            [
                "china-macro",
                "usa-macro",
                "industry-trend",
                "usa-top-company",
                "china-top-company",
                "enterprise-analysis",
            ],
        )

    def test_the_improve_intent_runs_on_the_improvement_skill(self):
        self.assertEqual(self.declared(REPO / "intents" / "improve" / "practice.md"), ["improvement"])

    def test_the_eval_intent_runs_on_the_evaluation_skill_and_its_script_exists(self):
        self.assertEqual(self.declared(REPO / "intents" / "eval" / "practice.md"), ["evaluation"])
        for script in ("eval_run.py", "sr1_train.py"):
            self.assertTrue((REPO / "skills" / "evaluation" / "scripts" / script).is_file())


# Writes the report files named in FAKE_HERMES_WRITE_ON_RESUME only when resumed (--continue), and logs every call.
RESUMABLE_HERMES = """#!/bin/sh
echo "$*" >> "$FAKE_HERMES_CALLS"
echo report
case "$*" in
  *--continue*)
    d="$HERMES_HOME/reports/a7k/2026-01-01/run-000000"
    mkdir -p "$d"
    for f in $FAKE_HERMES_WRITE_ON_RESUME; do printf '## Done\\n### Gaps\\n' > "$d/$f"; done
    ;;
esac
"""

COMPLETE_INTENT = (
    "---\nskills: [a7k]\nreports: [final.md, part.md]\nsections: [## Done, ### Gaps]\n%s---\n\n# Intent: demo\n"
)


class CompletionTests(Harness):
    def setUp(self):
        super().setUp()
        fake = self.tmp / "bin" / "hermes"
        fake.write_text(RESUMABLE_HERMES)
        self.calls = self.tmp / "calls.txt"
        self.env = {"FAKE_HERMES_CALLS": str(self.calls), "FAKE_HERMES_WRITE_ON_RESUME": "final.md part.md"}

    def call_lines(self):
        return self.calls.read_text().splitlines() if self.calls.exists() else []

    def test_a_run_that_stopped_early_is_resumed_with_what_is_missing(self):
        self.intent("demo", COMPLETE_INTENT % "")
        done, _ = self.run_intent("demo", extra_env=self.env)
        self.assertEqual(done.returncode, 0, done.stderr)
        calls = self.call_lines()
        self.assertEqual(len(calls), 2)
        self.assertIn("--continue", calls[1])
        self.assertIn("[final.md] [part.md]", calls[1])
        self.assertIn("resuming (1)", done.stderr)
        self.assertNotIn("incomplete", done.stderr)

    def test_a_complete_run_is_not_resumed(self):
        self.intent("demo", COMPLETE_INTENT % "")
        d = self.tmp / "home" / "reports" / "a7k" / "2026-01-01" / "run-000000"
        fake = self.tmp / "bin" / "hermes"
        fake.write_text(
            RESUMABLE_HERMES.replace(
                "echo report\n",
                f'echo report\nmkdir -p {d}\nfor f in final.md part.md; do printf "## Done\\n### Gaps\\n" > {d}/$f; done\n',
            ).replace("echo report\ncase", "echo report\ncase")
        )
        done, _ = self.run_intent("demo", extra_env=self.env)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(len(self.call_lines()), 1)

    def test_a_missing_heading_counts_as_missing(self):
        self.intent("demo", COMPLETE_INTENT.replace("### Gaps", "### Other") % "")
        done, _ = self.run_intent("demo", extra_env=self.env)
        self.assertIn("incomplete after", done.stderr)
        self.assertIn("missing [### Other]", done.stderr)

    def test_resuming_stops_after_the_limit_and_says_what_is_missing(self):
        self.intent("demo", COMPLETE_INTENT % "")
        done, _ = self.run_intent(
            "demo", extra_env={**self.env, "FAKE_HERMES_WRITE_ON_RESUME": "", "ALPHASEEK_MAX_RESUMES": "2"}
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(len(self.call_lines()), 3)
        self.assertIn("incomplete after", done.stderr)
        self.assertIn("[final.md] [part.md]", done.stderr)

    def test_no_resume_when_the_budget_is_nearly_spent(self):
        self.intent("demo", COMPLETE_INTENT % "budget_minutes: 20\n")
        done, _ = self.run_intent("demo", extra_env=self.env)
        self.assertEqual(len(self.call_lines()), 1)
        self.assertIn("incomplete after", done.stderr)

    def test_a_handoff_that_says_incomplete_counts_as_missing(self):
        self.intent("demo", COMPLETE_INTENT % "")
        d = self.tmp / "home" / "reports" / "a7k" / "2026-01-01" / "run-000000"
        fake = self.tmp / "bin" / "hermes"
        # the first call writes both reports and a handoff for final.md that says it is incomplete; a resume fixes it
        fake.write_text(
            "#!/bin/sh\n"
            'echo "$*" >> "$FAKE_HERMES_CALLS"\n'
            f"mkdir -p {d}\n"
            f'for f in final.md part.md; do printf "## Done\\n### Gaps\\n" > {d}/$f; done\n'
            'case "$*" in *--continue*) printf -- "- status: complete\\n" > ' + str(d) + "/final_handoff.md;; "
            '*) printf -- "- status: incomplete\\n" > ' + str(d) + "/final_handoff.md;; esac\n"
        )
        done, _ = self.run_intent("demo", extra_env=self.env)
        calls = self.call_lines()
        self.assertEqual(len(calls), 2)
        self.assertIn("[final.md is not complete]", calls[1])
        self.assertNotIn("incomplete after", done.stderr)

    def test_an_intent_without_completion_rules_runs_once(self):
        self.intent("demo", "---\nskills: [a7k]\n---\n\n# Intent: demo\n")
        done, _ = self.run_intent("demo", extra_env=self.env)
        self.assertEqual(len(self.call_lines()), 1)


if __name__ == "__main__":
    unittest.main()
