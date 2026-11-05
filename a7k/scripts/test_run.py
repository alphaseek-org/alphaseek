"""Tests for a7k/scripts/run.sh with a fake `hermes`, so no Hermes, LLM, or cluster is needed. From the repo root:

python3 -m unittest discover -s a7k/scripts -p 'test_*.py' -v
"""

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "a7k" / "scripts" / "run.sh"

# Records its arguments (one per line) and prints a report.
FAKE_HERMES = (
    '#!/bin/sh\nprintf "%s\\n" "$@" > "$FAKE_HERMES_ARGS"\nprintf "%s" "$HERMES_EPHEMERAL_SYSTEM_PROMPT" > "$FAKE_HERMES_ARGS.system"\nprintf "%s" "$ALPHASEEK_INTENT" > "$FAKE_HERMES_ARGS.intent"\n'
    'printf "%s" "$ALPHASEEK_RUN" > "$FAKE_HERMES_ARGS.run"\npwd > "$FAKE_HERMES_ARGS.cwd"\n'
    'echo report\nexit "${FAKE_HERMES_EXIT:-0}"\n'
)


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
        practice_folder = folder
        lines = text.split("\n")
        skills = [line for line in lines[1:] if line.startswith("skills:")] if lines[0] == "---" else []
        (folder / "intent.md").write_text("\n".join(line for line in lines if line not in skills))
        if practice:
            practice_folder.mkdir(parents=True, exist_ok=True)
            front = "---\n" + "\n".join(skills) + "\n---\n" if skills else ""
            (practice_folder / "practice.md").write_text(front + "\n# Practice\n")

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
        base = root or self.root
        own = base / "a7k" / name  # the system's own intents are in a7k/, the others in intents/
        where = own if (own / "intent.md").exists() else base / "intents" / name
        done = subprocess.run(["sh", str(SCRIPT), str(where)], env=env, capture_output=True, text=True)
        args_file = self.tmp / "args.txt"
        args = args_file.read_text().splitlines() if args_file.exists() else []
        return done, args


class RunIntentTests(Harness):
    def system_prompt(self):
        return (self.tmp / "args.txt.system").read_text()

    def test_the_intent_is_the_system_prompt_and_the_practice_is_the_prompt(self):
        self.intent("demo", "---\nskills: [a7k]\nbudget_minutes: 80\n---\n\n# Intent: demo\n\nThe target.\n")
        done, args = self.run_intent("demo")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(args[args.index("--skills") + 1], "a7k")
        # each file without its front matter, and nothing the runner wrote
        self.assertEqual(self.system_prompt().strip(), "# Intent: demo\n\nThe target.")
        self.assertEqual("\n".join(args[args.index("-z") + 1 : args.index("--skills")]).strip(), "# Practice")
        reports = list((self.tmp / "home" / "workspace" / "report" / "demo").glob("*/hermes.md"))
        self.assertEqual([r.read_text() for r in reports], ["report\n"])

    def test_the_runner_writes_no_prompt_of_its_own(self):
        text = SCRIPT.read_text()
        for phrase in ("published research report", "Run the '", "Write in Simplified Chinese", "bare URL", "buy plan"):
            self.assertNotIn(phrase, text)

    def test_the_tool_list_of_the_deployment_follows_the_intent_in_the_system_prompt(self):
        self.intent("demo", "---\nskills: [a7k]\n---\n\n# Intent: demo\n")
        (self.tmp / "tools.md").write_text("# Tools of this deployment\n\n| search | a tool |\n")
        done, _ = self.run_intent("demo")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(
            self.system_prompt().strip(), "# Intent: demo\n\n# Tools of this deployment\n\n| search | a tool |"
        )
        self.assertFalse((self.tmp / "home" / "tools.md").exists())

    def test_what_the_agent_reads_gives_no_absolute_path_to_the_reports_or_the_repository(self):
        absolute = re.compile(r"/opt/|reports/a7k|/home/|/Users/")
        files = [*(REPO / "intents").rglob("*.md"), *(REPO / "skills").rglob("*.md"), (REPO / "tools" / "flame.md")]
        files += [
            *(REPO / "a7k").glob("*/intent.md"),
            *(REPO / "a7k").glob("*/practice.md"),
            *(REPO / "tools").glob("*.md"),
        ]
        self.assertTrue(files)
        for path in files:
            if "__pycache__" in path.parts or path.name == "README.md":
                continue
            self.assertEqual(absolute.findall(path.read_text()), [], f"{path} gives an absolute path")

    def test_nothing_outside_the_runners_directories_names_the_runner_or_its_files(self):
        names = re.compile(r"run\.sh|resume\.md|tools\.md|a7k/exec")
        files = [
            *(REPO / "intents").rglob("*.md"),
            *(REPO / "skills").rglob("*.md"),
            *(REPO / "a7k").glob("*/intent.md"),
        ]
        files += [*(REPO / "a7k").glob("*/practice.md"), *(REPO / "skills").rglob("*.py")]
        self.assertTrue(files)
        for path in files:
            if "__pycache__" in path.parts or path.name.startswith("test_") or path.name == "README.md":
                continue
            self.assertEqual(names.findall(path.read_text()), [], f"{path} refers to the runner")

    def test_the_real_intents_state_how_their_report_reads(self):
        text = (REPO / "intents" / "a-share" / "intent.md").read_text()
        for phrase in (
            "published research report",
            "Simplified Chinese",
            "never a bare URL",
            "Asia/Shanghai",
            "not personalized advice",
        ):
            self.assertIn(phrase, text)
        for path in (
            REPO / "intents" / "a-share" / "intent.md",
            REPO / "a7k" / "eval" / "intent.md",
            REPO / "a7k" / "improve" / "intent.md",
        ):
            self.assertNotIn(
                "\nstyle:", path.read_text().split("\n---\n")[0], f"{path} has a style, the runner has none"
            )

    def skill_dirs(self):
        text = (self.tmp / "home" / "config.yaml").read_text()
        return [line.strip()[2:] for line in text.splitlines() if line.startswith("    - ")]

    def test_the_intents_own_skills_and_the_systems_are_added_to_the_config(self):
        self.intent("demo", "---\nskills: [a7k]\n---\n\n# Intent: demo\n")
        (self.root / "intents" / "demo" / "skills" / "a7k").mkdir(parents=True)
        (self.root / "skills").mkdir()
        (self.tmp / "config.yaml").write_text("model: {}\nskills:\n  write_approval: true\nplugins: {}\n")
        done, _ = self.run_intent("demo")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.skill_dirs(), [str(self.root / "intents" / "demo" / "skills"), str(self.root / "skills")])
        self.assertIn("write_approval: true", (self.tmp / "home" / "config.yaml").read_text())

    def test_a_config_without_a_skills_block_gets_one(self):
        self.intent("demo", "---\nskills: [a7k]\n---\n\n# Intent: demo\n")
        (self.root / "intents" / "demo" / "skills").mkdir(parents=True)
        done, _ = self.run_intent("demo")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.skill_dirs(), [str(self.root / "intents" / "demo" / "skills")])

    def test_a_config_with_its_own_skill_directories_is_left_alone(self):
        self.intent("demo", "---\nskills: [a7k]\n---\n\n# Intent: demo\n")
        (self.root / "intents" / "demo" / "skills").mkdir(parents=True)
        (self.tmp / "config.yaml").write_text("skills:\n  external_dirs:\n    - /mine\n")
        done, _ = self.run_intent("demo")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.skill_dirs(), ["/mine"])

    def test_the_real_a_share_run_gets_the_systems_skills_and_none_of_its_own(self):
        done, _ = self.run_intent("a-share", root=REPO, extra_env={"ALPHASEEK_MAX_RESUMES": "0"})
        self.assertEqual(self.skill_dirs(), [str(REPO / "skills")], done.stderr)

    def test_each_step_runs_its_intent_through_the_common_script_from_anywhere(self):
        for step, args, intent, skill in (
            ("exec", ["a-share"], "a-share", None),  # a-share has no practice: no skills are preloaded
            ("eval", ["a-share"], "eval", "evaluation"),
            ("improve", ["memo"], "improve", "improvement"),
        ):
            script = REPO / "a7k" / step / "run.sh"
            self.assertTrue(os.access(script, os.X_OK), f"{script} is not executable")
            env = {
                **os.environ,
                "PATH": f"{self.tmp / 'bin'}:{os.environ['PATH']}",
                "ALPHASEEK_LLM_API_KEY": "test",
                "ALPHASEEK_ROOT": str(REPO),
                "ALPHASEEK_CONFIG": str(self.tmp / "config.yaml"),
                "HERMES_HOME": str(self.tmp / "home"),
                "FAKE_HERMES_ARGS": str(self.tmp / "args.txt"),
                "ALPHASEEK_MAX_RESUMES": "0",
            }
            (self.tmp / "home").mkdir(exist_ok=True)
            done = subprocess.run([str(script), *args], cwd=self.tmp, env=env, capture_output=True, text=True)
            hermes_args = (self.tmp / "args.txt").read_text().splitlines()
            self.assertIn(f"# Intent: {intent}", self.system_prompt(), done.stderr)
            # the steps eval and improve work on the intent they are given, whichever it is
            subject = (self.tmp / "args.txt.intent").read_text()
            self.assertEqual(subject, args[0] if step != "exec" else "", done.stderr)
            if skill is None:
                self.assertNotIn("--skills", hermes_args)
            else:
                self.assertEqual(hermes_args[hermes_args.index("--skills") + 1], skill)
        usage = subprocess.run(
            [str(REPO / "a7k" / "exec" / "run.sh")], cwd=self.tmp, env=env, capture_output=True, text=True
        )
        self.assertNotEqual(usage.returncode, 0)
        self.assertIn("usage: a7k/exec/run.sh INTENT", usage.stderr)

    def workflow(self, extra_env=None, rounds=None, proposals=None, once=False):
        """Run a7k/workflow.sh on the real a-share intent with a fake hermes that logs the first non-empty line of its system prompt."""
        log = self.tmp / "steps.log"
        fake = self.tmp / "bin" / "hermes"
        fake.write_text(
            '#!/bin/sh\nprintf "%s\\n" "$HERMES_EPHEMERAL_SYSTEM_PROMPT" | awk "NF { print; exit }" >> "$FAKE_STEPS"\n'
            'echo "$ALPHASEEK_INTENT" >> "$FAKE_STEPS"\n'
            # the improve step leaves its proposals in the newest run of the intent (once, when FAKE_PROPOSALS_ONCE is set)
            'if [ -d "$FAKE_PROPOSALS" ] && [ "$(tail -n 2 "$FAKE_STEPS" | head -n 1)" = "# Intent: improve" ]; then\n'
            '  run="$(ls -dt "$HERMES_HOME/workspace/report/$ALPHASEEK_INTENT"/*/ | head -n 1)"\n'
            '  mkdir -p "$run/proposals" && cp -R "$FAKE_PROPOSALS"/. "$run/proposals/"\n'
            '  [ -z "$FAKE_PROPOSALS_ONCE" ] || rm -rf "$FAKE_PROPOSALS"\n'
            'fi\nexit "${FAKE_HERMES_EXIT:-0}"\n'
        )
        env = {
            **os.environ,
            **(extra_env or {}),
            "PATH": f"{self.tmp / 'bin'}:{os.environ['PATH']}",
            "ALPHASEEK_LLM_API_KEY": "test",
            "ALPHASEEK_ROOT": str(REPO),
            "ALPHASEEK_CONFIG": str(self.tmp / "config.yaml"),
            "HERMES_HOME": str(self.tmp / "home"),
            "FAKE_STEPS": str(log),
            "ALPHASEEK_MAX_RESUMES": "0",
        }
        (self.tmp / "home").mkdir(exist_ok=True)
        # the apply step works in a repository of its own here, never the real one
        self.repo = self.tmp / "repo"
        (self.repo / "intents" / "a-share").mkdir(parents=True, exist_ok=True)
        env.setdefault("ALPHASEEK_REPO", str(self.repo))
        left = self.tmp / "left"  # what the improve step leaves in the run
        for path, text in (proposals or {}).items():
            target = left / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
        if proposals:
            env["FAKE_PROPOSALS"] = str(left)
        if once:
            env["FAKE_PROPOSALS_ONCE"] = "1"
        done = subprocess.run(
            [str(REPO / "a7k" / "workflow.sh"), "a-share", *([str(rounds)] if rounds else [])],
            cwd=self.tmp,
            env=env,
            capture_output=True,
            text=True,
        )
        return done, log.read_text().splitlines()

    def workflow_lines(self, done):
        return [line for line in done.stderr.splitlines() if line.startswith("workflow ")]

    def test_the_workflow_runs_exec_then_eval_then_improve_then_apply_on_the_intent(self):
        done, seen = self.workflow()
        self.assertEqual(done.returncode, 0, done.stderr)
        # the first line of each system prompt, and the intent the step was given (none for exec, which runs it)
        self.assertEqual(seen, ["# Intent: a-share", "", "# Intent: eval", "a-share", "# Intent: improve", "a-share"])
        self.assertEqual(
            self.workflow_lines(done),
            [
                "workflow a-share: exec",
                "workflow a-share: eval",
                "workflow a-share: improve",
                "workflow a-share: apply skipped (the improve step left no proposals)",
            ],
        )

    def test_the_apply_step_puts_the_proposals_into_the_intent_and_commits_nothing(self):
        done, _ = self.workflow(proposals={"intents/a-share/practice.md": "# Practice\n", "skills/x/SKILL.md": "no\n"})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("workflow a-share: apply\n", done.stderr + "\n")
        self.assertEqual((self.repo / "intents/a-share/practice.md").read_text(), "# Practice\n")
        self.assertFalse((self.repo / "skills").exists())  # only an intent's own files

    def test_a_workflow_of_several_rounds_applies_after_each_improve(self):
        done, seen = self.workflow(rounds=2, proposals={"intents/a-share/practice.md": "# Practice\n"})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(len(seen), 12)  # exec, eval and improve twice
        lines = self.workflow_lines(done)
        self.assertEqual(lines.count("workflow a-share: exec"), 2)
        self.assertIn("workflow a-share: round 2 of 2", lines)
        self.assertEqual(sum(line.startswith("workflow a-share: apply") for line in lines), 2)

    def test_a_round_whose_improve_step_left_nothing_applies_nothing(self):
        # round 1 leaves proposals, round 2 none: round 2 does not apply round 1's again
        done, _ = self.workflow(rounds=2, proposals={"intents/a-share/practice.md": "# Practice\n"}, once=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        lines = self.workflow_lines(done)
        self.assertEqual(sum(line == "workflow a-share: apply" for line in lines), 1, lines)
        self.assertIn("workflow a-share: apply skipped (the improve step left no proposals)", lines)

    def test_the_steps_and_the_apply_step_read_and_write_the_same_tree(self):
        text = (REPO / "a7k" / "workflow.sh").read_text()
        self.assertIn('ALPHASEEK_REPO="${ALPHASEEK_REPO:-$ALPHASEEK_ROOT}"', text)
        self.assertIn('export ALPHASEEK_ROOT="${ALPHASEEK_ROOT:-', text)

    def test_a_bad_patch_does_not_cost_the_good_files_of_the_proposal(self):
        bad = "--- a/intents/a-share/practice.md\n+++ b/intents/a-share/practice.md\n@@ -1 +1 @@\n-nothing\n+x\n"
        done, seen = self.workflow(proposals={"bad.patch": bad, "intents/a-share/plan.md": "# Plan\n"})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual((self.repo / "intents/a-share/plan.md").read_text(), "# Plan\n")
        self.assertEqual(len(seen), 6)

    def test_a_failed_apply_sets_the_exit_status_and_the_workflow_goes_on(self):
        done, seen = self.workflow(
            proposals={"intents/a-share/plan.md": "# Plan\n"}, extra_env={"ALPHASEEK_REPO": "/nonexistent/repo"}
        )
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertIn("workflow a-share: apply failed with status", done.stderr)
        self.assertEqual(len(seen), 6)

    def test_a_failed_step_does_not_stop_the_next_and_its_status_is_the_exit_status(self):
        done, seen = self.workflow({"FAKE_HERMES_EXIT": "3"})
        self.assertEqual(done.returncode, 3, done.stderr)
        self.assertEqual(len(seen), 6)  # eval and improve still ran
        self.assertIn("workflow a-share: exec failed with status 3", done.stderr)

    def test_the_rounds_must_be_a_number(self):
        for rounds in ("0", "two", "-1"):
            done = subprocess.run(
                [str(REPO / "a7k" / "workflow.sh"), "a-share", rounds], cwd=self.tmp, capture_output=True, text=True
            )
            self.assertEqual(done.returncode, 2, rounds)
            self.assertIn("ROUNDS is a number", done.stderr)

    def test_the_workflow_needs_an_intent(self):
        done = subprocess.run([str(REPO / "a7k" / "workflow.sh")], cwd=self.tmp, capture_output=True, text=True)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("usage: a7k/workflow.sh INTENT", done.stderr)

    def test_the_steps_do_not_refer_to_each_other(self):
        for step in ("exec", "eval", "improve"):
            text = (REPO / "a7k" / step / "run.sh").read_text()
            for other in {"exec", "eval", "improve"} - {step}:
                self.assertNotIn(f"/{other}/", text, f"a7k/{step}/run.sh refers to the {other} step")
            self.assertIn("scripts/run.sh", text)

    def test_an_intent_without_a_practice_runs_on_its_target_alone(self):
        self.intent("demo", "# Intent: demo\n\nThe target.\n", practice=False)
        done, args = self.run_intent("demo")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn("--skills", args)  # no practice, no skills
        self.assertEqual(self.system_prompt().strip(), "# Intent: demo\n\nThe target.")
        prompt = "\n".join(args[args.index("-z") + 1 :])
        self.assertIn("Carry out the 'demo' intent", prompt)  # the start text is a file of the runner
        self.assertIn("report/demo/", prompt)
        self.assertIn("notes.md", prompt)  # the notes a practice is generated from

    def test_an_intent_without_an_intent_file_is_unknown(self):
        done = subprocess.run(
            ["sh", str(SCRIPT), str(self.root / "intents" / "nothing")],
            env={**os.environ, "ALPHASEEK_LLM_API_KEY": "x", "ALPHASEEK_ROOT": str(self.root)},
            capture_output=True,
            text=True,
        )
        self.assertEqual(done.returncode, 2)
        self.assertIn("unknown intent", done.stderr)

    def test_several_skills_are_passed_comma_separated(self):
        self.intent("demo", "---\nskills: [a7k, macro-radar]  # comment\n---\n\n# Intent: demo\n")
        done, args = self.run_intent("demo")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(args[args.index("--skills") + 1], "a7k,macro-radar")

    def test_a_practice_without_skills_runs_without_preloading_any(self):
        for text in ("# Intent: demo\n", "---\ntitle: x\n---\n# Intent\n", "---\nskills: []\n---\n", "skills: [a7k]\n"):
            self.intent("demo", text)
            done, args = self.run_intent("demo")
            self.assertEqual(done.returncode, 0, (text, done.stderr))
            self.assertNotIn("--skills", args, text)

    def test_the_run_and_the_intent_reach_the_agents_terminal(self):
        self.intent("demo", "---\nskills: [a7k]\n---\n")
        (self.tmp / "config.yaml").write_text("model: {}\n")
        done, _ = self.run_intent("demo")
        self.assertEqual(done.returncode, 0, done.stderr)
        config = (self.tmp / "home" / "config.yaml").read_text()
        self.assertIn("client_env_passthrough: [ALPHASEEK_RUN, ALPHASEEK_INTENT]", config)
        # a terminal block of the config gets the line, and keeps its own settings
        (self.tmp / "config.yaml").write_text("model: {}\nterminal:\n  backend: local\n  cwd: /x\nagent: {}\n")
        self.run_intent("demo")
        config = (self.tmp / "home" / "config.yaml").read_text()
        self.assertIn(
            "terminal:\n  client_env_passthrough: [ALPHASEEK_RUN, ALPHASEEK_INTENT]\n  backend: local\n  cwd: /x\nagent: {}",
            config,
        )
        # a config that names its own client_env_passthrough is left as it is
        (self.tmp / "config.yaml").write_text("terminal:\n  client_env_passthrough: [MINE]\n")
        self.run_intent("demo")
        self.assertEqual((self.tmp / "home" / "config.yaml").read_text().count("client_env_passthrough"), 1)

    def test_bad_skill_names_are_refused(self):
        for names in ("A7K", "a7k;rm -rf", "a7k,,b", ",a7k", "a7k,", "a b"):
            self.intent("demo", f"---\nskills: [{names}]\n---\n")
            done, _ = self.run_intent("demo")
            self.assertEqual(done.returncode, 2, names)

    def runs(self, intent="demo"):
        return sorted(p for p in (self.tmp / "home" / "workspace" / "report" / intent).iterdir() if p.is_dir())

    def test_a_run_gets_its_own_directory_named_with_the_date_the_time_and_the_pod(self):
        self.intent("demo", "---\nskills: [a7k]\n---\n")
        done, _ = self.run_intent("demo", extra_env={"HOSTNAME": "alphaseek-demo-29433120-x7k2p"})
        self.assertEqual(done.returncode, 0, done.stderr)
        (run,) = self.runs()
        self.assertRegex(run.name, r"^\d{8}-\d{6}-alphaseek-demo-29433120-x7k2p$")
        self.assertEqual((self.tmp / "args.txt.run").read_text(), run.name)  # the agent is told which one is its own
        self.assertEqual(
            Path((self.tmp / "args.txt.cwd").read_text().strip()).resolve(), (self.tmp / "home" / "workspace").resolve()
        )
        self.assertTrue((run / "hermes.md").is_file())

    def test_the_workspace_holds_the_repositorys_intents_and_skills_and_the_reports(self):
        self.intent("demo", "---\nskills: [a7k]\n---\n")
        (self.root / "skills").mkdir()
        done, _ = self.run_intent("demo")
        self.assertEqual(done.returncode, 0, done.stderr)
        ws = self.tmp / "home" / "workspace"
        self.assertEqual((ws / "intents").resolve(), (self.root / "intents").resolve())
        self.assertEqual((ws / "skills").resolve(), (self.root / "skills").resolve())
        self.assertTrue((ws / "report" / "demo").is_dir())

    def test_a_step_given_an_intent_works_in_that_intents_runs_and_makes_no_run_of_its_own(self):
        self.intent("demo", "---\nskills: [a7k]\nreports: [eval.md]\n---\n")
        (self.root / "intents" / "demo" / "practice.md").write_text("---\nskills: [a7k]\n---\n")
        d = self.tmp / "home" / "workspace" / "report" / "subject" / "20260101-000000-x"
        d.mkdir(parents=True)
        fake = self.tmp / "bin" / "hermes"
        fake.write_text(FAKE_HERMES.replace("echo report\n", f'echo report\nprintf "## Done\\n" > {d}/eval.md\n'))
        done, _ = self.run_intent("demo", extra_env={"ALPHASEEK_INTENT": "subject", "ALPHASEEK_MAX_RESUMES": "0"})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn("incomplete", done.stderr)  # eval.md was found under report/subject/
        self.assertEqual((self.tmp / "args.txt.run").read_text(), "")
        self.assertFalse((self.tmp / "home" / "workspace" / "report" / "demo").exists())
        self.assertEqual(len(list((self.tmp / "home" / "log").glob("demo-*.md"))), 1)

    def test_runs_in_the_same_second_never_share_a_directory(self):
        self.intent("demo", "---\nskills: [a7k]\n---\n")
        for _ in range(4):  # same intent, same pod name, same second (likely): each still gets its own directory
            done, _ = self.run_intent("demo", extra_env={"HOSTNAME": "pod-1"})
            self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(len({r.name for r in self.runs()}), 4)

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

    def pairs(self):
        """(intent.md, practice.md) of every real intent: a directory in intents/ or, for the system's own, in a7k/."""
        folders = [
            p
            for p in sorted((REPO / "a7k").iterdir())
            if p.is_dir() and p.name not in ("exec", "scripts", "__pycache__")
        ]
        folders += [p for p in sorted((REPO / "intents").iterdir()) if p.is_dir() and not p.name.startswith("_")]
        return [(folder / "intent.md", folder / "practice.md") for folder in folders]

    def test_every_intent_has_a_practice_and_names_no_tool_or_skill(self):
        names = re.compile(
            r"(?i)mcp__|\bcrawl\b|web_search|web_extract|run_codes?\b|`(?:china|usa)-[a-z-]+`|industry-trend|enterprise-analysis|eval_run\.py"
            r"|\bskills?\b|\btools?\b|sandbox|hermes|runbook"
        )
        for intent_file, practice_file in self.pairs():
            self.assertTrue(intent_file.is_file(), f"{intent_file} is missing")
            if intent_file.parent.parent.name == "a7k":  # the system's own intents have a practice; the others may not
                self.assertTrue(practice_file.is_file(), f"{intent_file} has no practice at {practice_file}")
            intent = intent_file.read_text()
            self.assertNotIn("\n## Procedure", intent, f"{intent_file}: steps belong in practice.md")
            self.assertEqual(names.findall(intent), [], f"{intent_file}: the intent names a tool or a skill")

    def test_every_intent_declares_existing_skills(self):
        practices = [practice for _, practice in self.pairs() if practice.is_file()]
        self.assertTrue(practices)
        for path in practices:
            skills = self.declared(path)  # a practice may run on none
            for skill in skills:
                where = [path.parent / "skills" / skill / "SKILL.md", REPO / "skills" / skill / "SKILL.md"]
                self.assertTrue(any(w.is_file() for w in where), f"{path}: no skill {skill} beside it or in skills/")

    def test_the_system_skills_are_the_only_skills_in_skills_and_a_share_has_only_its_target(self):
        self.assertEqual(
            sorted(p.name for p in (REPO / "skills").iterdir() if p.is_dir()), ["evaluation", "improvement"]
        )
        self.assertTrue((REPO / "intents" / "a-share" / "intent.md").is_file())

    def test_the_improve_intent_runs_on_the_improvement_skill(self):
        self.assertEqual(self.declared(REPO / "a7k" / "improve" / "practice.md"), ["improvement"])

    def test_the_eval_intent_runs_on_the_evaluation_skill_and_its_script_exists(self):
        self.assertEqual(self.declared(REPO / "a7k" / "eval" / "practice.md"), ["evaluation"])
        for script in ("eval_run.py",):
            self.assertTrue((REPO / "skills" / "evaluation" / "scripts" / script).is_file())


# Writes the report files named in FAKE_HERMES_WRITE_ON_RESUME only when resumed (--continue), and logs every call.
RESUMABLE_HERMES = """#!/bin/sh
echo "$*" | tr '\n' ' ' >> "$FAKE_HERMES_CALLS"; echo >> "$FAKE_HERMES_CALLS"
echo report
case "$*" in
  *--continue*)
    d="$HERMES_HOME/workspace/report/demo/written-by-the-fake"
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
        d = self.tmp / "home" / "workspace" / "report" / "demo" / "written-by-the-fake"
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

    def test_the_reports_the_practice_lists_are_required_too(self):
        self.intent("demo", "---\nskills: [a7k]\nreports: [final.md]\n---\n\n# Intent: demo\n")
        practice = self.root / "intents" / "demo" / "practice.md"
        practice.write_text("---\nskills: [a7k]\nreports: [final.md, step_one.md, step_two.md]\n---\n\n# Practice\n")
        done, _ = self.run_intent(
            "demo", extra_env={**self.env, "FAKE_HERMES_WRITE_ON_RESUME": "", "ALPHASEEK_MAX_RESUMES": "1"}
        )
        self.assertIn("[final.md] [step_one.md] [step_two.md]", done.stderr)

    def test_no_resume_when_the_budget_is_nearly_spent(self):
        self.intent("demo", COMPLETE_INTENT % "budget_minutes: 20\n")
        done, _ = self.run_intent("demo", extra_env=self.env)
        self.assertEqual(len(self.call_lines()), 1)
        self.assertIn("incomplete after", done.stderr)

    def test_a_handoff_that_says_incomplete_counts_as_missing(self):
        self.intent("demo", COMPLETE_INTENT % "")
        d = self.tmp / "home" / "workspace" / "report" / "demo" / "written-by-the-fake"
        fake = self.tmp / "bin" / "hermes"
        # the first call writes both reports and a handoff for final.md that says it is incomplete; a resume fixes it
        fake.write_text(
            "#!/bin/sh\n"
            'echo "$*" | tr "\\n" " " >> "$FAKE_HERMES_CALLS"; echo >> "$FAKE_HERMES_CALLS"\n'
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
