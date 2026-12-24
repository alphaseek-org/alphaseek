"""Tests for a7k/scripts/run.sh with a fake `hermes`, so no Hermes, LLM, or cluster is needed. From the repo root:

python3 -m unittest discover -s a7k/scripts -p 'test_*.py' -v
"""

import json
import os
import re
import shutil
import subprocess
import tempfile
import types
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
        """Write goal.md, and practice.md with the `skills:` line of the front matter (the practice names the skills)."""
        folder = self.root / "intents" / name
        folder.mkdir(parents=True, exist_ok=True)
        practice_folder = folder
        lines = text.split("\n")
        skills = [line for line in lines[1:] if line.startswith("skills:")] if lines[0] == "---" else []
        (folder / "goal.md").write_text("\n".join(line for line in lines if line not in skills))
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
            "ALPHASEEK_LLM_MODEL": "main",
            "ALPHASEEK_LLM_BASE_URL": "https://llm.test/v1",
            "ALPHASEEK_ROOT": str(root or self.root),
            "ALPHASEEK_CONFIG": str(self.tmp / "config.yaml"),
            "HERMES_HOME": str(self.tmp / "home"),
            "FAKE_HERMES_ARGS": str(self.tmp / "args.txt"),
        }
        (self.tmp / "home").mkdir(exist_ok=True)
        base = root or self.root
        own = base / "a7k" / name  # the system's own intents are in a7k/, the others in intents/
        where = own if (own / "goal.md").exists() else base / "intents" / name
        done = subprocess.run(["sh", str(SCRIPT), str(where)], env=env, capture_output=True, text=True)
        args_file = self.tmp / "args.txt"
        args = args_file.read_text().splitlines() if args_file.exists() else []
        return done, args


class RunIntentTests(Harness):
    def test_kubernetes_home_is_private_before_hermes_starts(self):
        self.intent("demo", "---\nskills: []\n---\n")
        home = self.tmp / "home"
        home.mkdir()
        home.chmod(0o2777)
        fake = self.tmp / "bin" / "hermes"
        guard = "python3 -c 'import os, stat; assert stat.S_IMODE(os.stat(os.environ[\"HERMES_HOME\"]).st_mode) == 0o700' || exit 91\n"
        fake.write_text("#!/bin/sh\n" + guard + FAKE_HERMES.removeprefix("#!/bin/sh\n"))
        done, _ = self.run_intent("demo")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(home.stat().st_mode & 0o7777, 0o700)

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

    def test_existing_gateway_is_stopped_before_new_config_is_staged(self):
        self.intent("demo", "---\nskills: []\n---\n")
        home = self.tmp / "home"
        home.mkdir()
        (home / "config.yaml").write_text("old configuration")
        (home / "gateway.sock.path").write_text("fake gateway pointer")
        fake = self.tmp / "bin" / "hermes"
        fake.write_text(
            "#!/bin/sh\n"
            'if [ "$1 $2 $3 $4" = "--profile default gateway stop" ]; then\n'
            '  cat "$HERMES_HOME/config.yaml" > "$HERMES_HOME/stopped-with-config"\n'
            "  exit 0\nfi\n" + FAKE_HERMES.removeprefix("#!/bin/sh\n")
        )
        done, _ = self.run_intent("demo")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual((home / "stopped-with-config").read_text(), "old configuration")
        self.assertIn("model: {}", (home / "config.yaml").read_text())

    def test_failed_or_pending_workspace_exports_fail_the_run(self):
        self.intent("demo", "---\nskills: []\n---\n")
        fake = self.tmp / "bin" / "hermes"
        for state in ("pending", "failed: download interrupted"):
            with self.subTest(state=state):
                fake.write_text(
                    FAKE_HERMES.replace(
                        "echo report\n",
                        f'echo report\nprintf "%s" "{state}" > "$HERMES_HOME/workspace-sync-state/test"\n',
                    )
                )
                done, _ = self.run_intent("demo")
                self.assertEqual(done.returncode, 1, done.stderr)
                self.assertIn("workspace export did not complete", done.stderr)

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
        files = [*(REPO / "intents").rglob("*.md"), (REPO / "tools" / "flame.md")]
        files += [
            *(REPO / "a7k").glob("*/goal.md"),
            *(REPO / "a7k").glob("*/practice.md"),
            *(REPO / "a7k").glob("*/references/*.md"),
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
            *(REPO / "a7k").glob("*/references/*.md"),
            *(REPO / "a7k").glob("*/goal.md"),
        ]
        files += [*(REPO / "a7k").glob("*/practice.md"), *(REPO / "a7k").glob("*/scripts/*.py")]
        self.assertTrue(files)
        for path in files:
            if "__pycache__" in path.parts or path.name.startswith("test_") or path.name == "README.md":
                continue
            self.assertEqual(names.findall(path.read_text()), [], f"{path} refers to the runner")

    def test_the_real_intents_state_how_their_report_reads(self):
        text = (REPO / "intents" / "a-share" / "goal.md").read_text()
        for phrase in (
            "published research report",
            "Simplified Chinese",
            "never a bare URL",
            "Asia/Shanghai",
            "not personalized advice",
        ):
            self.assertIn(phrase, text)
        for path in (
            REPO / "intents" / "a-share" / "goal.md",
            REPO / "a7k" / "eval" / "goal.md",
            REPO / "a7k" / "oppo" / "goal.md",
            REPO / "a7k" / "epsilon" / "goal.md",
            REPO / "a7k" / "improve" / "goal.md",
        ):
            self.assertNotIn(
                "\nstyle:", path.read_text().split("\n---\n")[0], f"{path} has a style, the runner has none"
            )

    def skill_dirs(self):
        text = (self.tmp / "home" / "config.yaml").read_text()
        return [line.strip()[2:] for line in text.splitlines() if line.startswith("    - ")]

    def test_only_the_intents_own_skills_are_added_to_the_config(self):
        self.intent("demo", "---\nskills: [a7k]\n---\n\n# Intent: demo\n")
        (self.root / "intents" / "demo" / "skills" / "a7k").mkdir(parents=True)
        (self.root / "skills").mkdir()
        (self.tmp / "config.yaml").write_text("model: {}\nskills:\n  write_approval: true\nplugins: {}\n")
        done, _ = self.run_intent("demo")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.skill_dirs(), [str(self.root / "intents" / "demo" / "skills")])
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

    def test_the_real_a_share_run_has_no_external_skills_without_an_own_skills_directory(self):
        done, _ = self.run_intent("a-share", root=REPO, extra_env={"ALPHASEEK_MAX_RESUMES": "0"})
        self.assertEqual(self.skill_dirs(), [], done.stderr)

    def test_the_evaluation_command_and_step_references_are_readable_from_the_workspace(self):
        fake = self.tmp / "bin" / "hermes"
        fake.write_text(
            FAKE_HERMES.replace(
                "echo report\n",
                "python3 a7k/eval/scripts/eval_run.py --help || exit $?\n"
                "cat a7k/eval/references/evaluation.md || exit $?\n"
                "cat a7k/improve/references/improvement.md || exit $?\n",
            )
        )
        done, _ = self.run_intent(
            "eval", root=REPO, extra_env={"ALPHASEEK_INTENT": "a-share", "ALPHASEEK_MAX_RESUMES": "0"}
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        (report,) = (self.tmp / "home" / "log").glob("eval-*.md")
        output = report.read_text()
        self.assertIn("usage: eval_run", output)
        self.assertIn("# Evaluating a run", output)
        self.assertIn("# Improving from a run", output)

    def test_each_step_runs_its_intent_through_the_common_script_from_anywhere(self):
        for step, args, intent, skill in (
            ("exec", ["a-share"], "a-share", None),  # a-share has no practice: no skills are preloaded
            ("eval", ["a-share"], "eval", None),
            ("oppo", ["memo"], "oppo", None),
            ("epsilon", ["memo"], "epsilon", None),
            ("improve", ["memo"], "improve", "code-review"),  # the step reviews its proposals with it
        ):
            script = REPO / "a7k" / step / "run.sh"
            self.assertTrue(os.access(script, os.X_OK), f"{script} is not executable")
            env = {
                **os.environ,
                "PATH": f"{self.tmp / 'bin'}:{os.environ['PATH']}",
                "ALPHASEEK_LLM_API_KEY": "test",
                "ALPHASEEK_LLM_MODEL": "main",
                "ALPHASEEK_LLM_BASE_URL": "https://llm.test/v1",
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
            # the assessment steps work on the intent they are given, whichever it is
            subject = (self.tmp / "args.txt.intent").read_text()
            self.assertEqual(subject, args[0] if step != "exec" else "", done.stderr)
            if step == "improve":
                self.assertEqual(done.returncode, 1, done.stderr)
                self.assertIn("[improve.md]", done.stderr)
            else:
                self.assertEqual(done.returncode, 0, done.stderr)
            if skill is None:
                self.assertNotIn("--skills", hermes_args)
            else:
                self.assertEqual(hermes_args[hermes_args.index("--skills") + 1], skill)
        usage = subprocess.run(
            [str(REPO / "a7k" / "exec" / "run.sh")], cwd=self.tmp, env=env, capture_output=True, text=True
        )
        self.assertNotEqual(usage.returncode, 0)
        self.assertIn("usage: a7k/exec/run.sh INTENT", usage.stderr)

    def local_runner(self, runtime):
        """A runner for step.sh that runs the step's script in place of its container."""
        runner = self.tmp / "runner.sh"
        runner.write_text(
            "#!/bin/sh\n"
            'if [ -n "$A7K_STEP_REPORTS" ]; then h="$(mktemp -d)"; mkdir -p "$h/workspace"; '
            'ln -s "$A7K_STEP_REPORTS" "$h/workspace/report"; export HERMES_HOME="$h"; fi\n'
            'case "$1" in\n'
            f'  apply) exec "{runtime}/scripts/apply.sh" --partial "$HERMES_HOME/workspace/report/$2/$ALPHASEEK_RUN" ;;\n'
            f'  *) exec "{runtime}/$1/run.sh" "$2" ;;\nesac\n'
        )
        runner.chmod(0o755)
        return {
            "RUNNER": str(runner),
            "A7K_REPORTS": str(self.tmp / "home" / "workspace" / "report"),
            "A7K_TMP": str(self.tmp / "scratch"),
        }

    def engine(self, runtime, env, rounds=1, config="none", runner=None):
        """What Dagu does with a7k/workflow.yaml, one step after another: the stages of each round, then the verdict.

        Returns an object with the exit status and the output of every step."""
        steps = (["exec", "epsilon"], ["eval", "oppo"], ["improve"], ["apply"])
        scripts = runtime / "scripts"
        runner = runner or env["RUNNER"]
        out = []
        env = {**env, "INTENT": "a-share", "ROOT": "test", "CONFIG": config, "RUNNER": runner}

        def run(*args, extra=None):
            done = subprocess.run(
                [str(arg) for arg in args], cwd=self.tmp, env={**env, **(extra or {})}, capture_output=True, text=True
            )
            out.append(done.stdout + done.stderr)
            return done

        for n in range(1, rounds + 1):
            name = run(scripts / "init.sh", "a-share", n, runner).stdout.strip()
            for stage in steps:
                for step in stage:
                    names = json.loads(run(scripts / "plan.py", "names", step, config).stdout)
                    for model in names:
                        run(scripts / "step.sh", step, model, extra={"RUN": name})
        verdict = run(scripts / "verdict.sh", "test")
        return types.SimpleNamespace(returncode=verdict.returncode, stderr="".join(out), stdout="")

    def workflow(self, extra_env=None, rounds=None, proposals=None, once=False, checked=False):
        """Exercise orchestration in a copied runtime; checked=True retains the real improvement gate."""
        runtime = self.tmp / "runtime" / "a7k"
        shutil.copytree(REPO / "a7k", runtime, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(REPO / "intents", runtime.parent / "intents", ignore=shutil.ignore_patterns("__pycache__"))
        if not checked:
            practice = runtime / "improve" / "practice.md"
            practice.write_text(re.sub(r"^completion_check:.*\n", "", practice.read_text(), flags=re.MULTILINE))
        log = self.tmp / "steps.log"
        fake = self.tmp / "bin" / "hermes"
        fake.write_text(
            '#!/bin/sh\nprintf "%s\\n" "$HERMES_EPHEMERAL_SYSTEM_PROMPT" | awk "NF { print; exit }" >> "$FAKE_STEPS"\n'
            'echo "$ALPHASEEK_INTENT" >> "$FAKE_STEPS"\n'
            # the improve step leaves its proposals in the newest run of the intent (once, when FAKE_PROPOSALS_ONCE is set)
            'if [ -d "$FAKE_PROPOSALS" ] && [ "$(tail -n 2 "$FAKE_STEPS" | head -n 1)" = "# Intent: improve" ]; then\n'
            '  run="$(ls -dt "$HERMES_HOME/workspace/report/$ALPHASEEK_INTENT"/*/ | head -n 1)"\n'
            '  mkdir -p "$run/proposals" && cp -R "$FAKE_PROPOSALS"/. "$run/proposals/"\n'
            '  if [ -n "$FAKE_IMPROVE_BODY" ]; then\n'
            '    cat "$FAKE_IMPROVE_BODY" > "$run/improve.md"\n'
            '    echo "status: complete" > "$run/improve_handoff.md"\n'
            "  fi\n"
            '  [ -z "$FAKE_PROPOSALS_ONCE" ] || rm -rf "$FAKE_PROPOSALS"\n'
            "fi\n"
            "for step in $FAKE_FAIL_STEPS; do\n"
            '  if [ "$(tail -n 2 "$FAKE_STEPS" | head -n 1)" = "# Intent: $step" ]; then\n'
            '    case "$step" in eval) exit 5 ;; oppo) exit 7 ;; epsilon) exit 9 ;; improve) exit 11 ;; esac\n'
            "  fi\n"
            'done\nexit "${FAKE_HERMES_EXIT:-0}"\n'
        )
        env = {
            **os.environ,
            **(extra_env or {}),
            "PATH": f"{self.tmp / 'bin'}:{os.environ['PATH']}",
            "ALPHASEEK_LLM_API_KEY": "test",
            "ALPHASEEK_LLM_MODEL": "main",
            "ALPHASEEK_LLM_BASE_URL": "https://llm.test/v1",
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
        if checked:
            improve_intent = (runtime / "improve" / "goal.md").read_text()
            headings = re.search(r"^sections: \[(.*)\]", improve_intent, re.MULTILINE).group(1).split(",")
            body = self.tmp / "improve-body.md"
            body.write_text("\n".join(h.strip() for h in headings) + "\n")
            env["FAKE_IMPROVE_BODY"] = str(body)
        if once:
            env["FAKE_PROPOSALS_ONCE"] = "1"
        env.update(self.local_runner(runtime))
        done = self.engine(runtime, env, rounds=rounds or 1)
        return done, log.read_text().splitlines()

    def workflow_lines(self, done):
        return [line for line in done.stderr.splitlines() if line.startswith("workflow ")]

    def test_the_workflow_runs_exec_epsilon_eval_oppo_improve_then_apply_on_the_intent(self):
        done, seen = self.workflow()
        self.assertEqual(done.returncode, 0, done.stderr)
        # the first line of each system prompt, and the intent the step was given (none for exec, which runs it)
        self.assertEqual(
            seen,
            [
                "# Intent: a-share",
                "",
                "# Intent: epsilon",
                "a-share",
                "# Intent: eval",
                "a-share",
                "# Intent: oppo",
                "a-share",
                "# Intent: improve",
                "a-share",
            ],
        )
        self.assertEqual(
            self.workflow_lines(done),
            [
                "workflow a-share: exec",
                "workflow a-share: epsilon",
                "workflow a-share: eval",
                "workflow a-share: oppo",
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
        self.assertEqual(len(seen), 20)  # all five steps twice
        lines = self.workflow_lines(done)
        self.assertEqual(lines.count("workflow a-share: exec"), 2)
        self.assertEqual(sum(line.startswith("workflow a-share: apply") for line in lines), 2)

    def test_a_round_whose_improve_step_left_nothing_applies_nothing(self):
        # round 1 leaves proposals, round 2 none: round 2 does not apply round 1's again
        done, _ = self.workflow(rounds=2, proposals={"intents/a-share/practice.md": "# Practice\n"}, once=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        lines = self.workflow_lines(done)
        self.assertEqual(sum(line == "workflow a-share: apply" for line in lines), 1, lines)
        self.assertIn("workflow a-share: apply skipped (the improve step left no proposals)", lines)

    def test_each_step_has_a_home_and_a_sandbox_of_its_own_and_all_share_the_reports_and_the_intents(self):
        text = (REPO / "a7k" / "scripts" / "step.sh").read_text()
        self.assertIn('A7K_HOME_VOLUME="a7k_home_$cname"', text)
        # The upstream backend namespaces sessions by the Hermes profile's
        # plugin-data directory, which lives in each step's distinct home.
        config = (REPO / "compose/hermes/config.yaml").read_text()
        self.assertIn("backend: flamepy", config)
        self.assertIn("alphaseek-flame:", config)
        self.assertIn('-v "$intents:/opt/alphaseek/intents"', text)
        compose = (REPO / "compose.yaml").read_text()
        self.assertIn("name: ${A7K_HOME_VOLUME:-a7k_data}", compose)
        self.assertIn(
            "${A7K_REPORTS:-./work/data}:/opt/data/workspace/report", compose
        )  # the reports every step shares
        self.assertIn('STEP" = apply', compose)

    def models_workflow(self, config, fail=None):
        """The workflow with a runner that notes each step's model settings and writes <step>.md where it is given reports."""
        runtime = self.tmp / "runtime" / "a7k"
        runtime.mkdir(parents=True)
        shutil.copytree(REPO / "a7k" / "scripts", runtime / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        (runtime / "config.json").write_text("{}")
        events = self.tmp / "events.log"
        reports = self.tmp / "reports"
        runner = self.tmp / "runner.sh"
        runner.write_text(
            "#!/bin/sh\n"
            f'echo "$1 model=$ALPHASEEK_LLM_MODEL mode=$ALPHASEEK_LLM_API_MODE url=$ALPHASEEK_LLM_BASE_URL variant=$A7K_VARIANT" >> "{events}"\n'
            f'dir="${{A7K_STEP_REPORTS:-{reports}}}/$2/$ALPHASEEK_RUN"\n'
            'mkdir -p "$dir"\n'
            '[ -n "$A7K_STEP_REPORTS" ] && ls "$A7K_STEP_REPORTS/$2/$ALPHASEEK_RUN" > "$dir/saw-$1.txt"\n'
            'echo "$1 by $ALPHASEEK_LLM_MODEL" > "$dir/$1.md"\n'
            f'[ "$1 $A7K_VARIANT" = "{fail}" ] && exit 3\n'
            f'[ "$1" != improve ] || mkdir -p "{reports}/$2/$ALPHASEEK_RUN/proposals"\n'
            "exit 0\n"
        )
        runner.chmod(0o755)
        path = self.tmp / "models.json"
        path.write_text(json.dumps(config))
        env = {
            **os.environ,
            "A7K_REPORTS": str(reports),
            "A7K_TMP": str(self.tmp / "scratch"),
            "ALPHASEEK_LLM_MODEL": "main",
        }
        if self.check_config(path).returncode:
            return types.SimpleNamespace(returncode=2, stderr="", stdout=""), [], None
        done = self.engine(runtime, env, config=str(path), runner=str(runner))
        runs = sorted((reports / "a-share").glob("*"))
        return done, events.read_text().splitlines() if events.exists() else [], runs[0] if runs else None

    def check_config(self, path):
        return subprocess.run(
            [str(REPO / "a7k" / "scripts" / "plan.py"), "check", str(path)], capture_output=True, text=True
        )

    CONFIG = {
        "models": [
            {"name": "alpha", "model": "p/alpha-1", "api_mode": "chat_completions"},
            {"name": "beta", "model": "q/beta.2", "api_mode": "codex_responses", "base_url": "https://beta.example/v1"},
            {"name": "off", "model": "x/off", "enabled": False},
        ],
        "workflow": {
            "exec": ["alpha"],
            "eval": ["alpha", "beta"],
            "oppo": ["alpha", "beta"],
            "epsilon": ["alpha", "beta"],
            "improve": ["beta"],
        },
    }

    def test_each_model_runs_eval_oppo_and_epsilon_once_with_its_own_settings_and_reports(self):
        done, events, run = self.models_workflow(self.CONFIG)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(
            sorted(events),
            sorted(
                [
                    "exec model=p/alpha-1 mode=chat_completions url= variant=",
                    "improve model=q/beta.2 mode=codex_responses url=https://beta.example/v1 variant=",
                    "apply model=main mode= url= variant=",
                ]
                + [
                    f"{step} model={model} mode={mode} url={url} variant={name}"
                    for step in ("eval", "oppo", "epsilon")
                    for name, model, mode, url in (
                        ("alpha", "p/alpha-1", "chat_completions", ""),
                        ("beta", "q/beta.2", "codex_responses", "https://beta.example/v1"),
                    )
                ]
            ),
        )
        # what a variant wrote is in the run under its own name; it saw a private copy, never another variant's files
        for step in ("eval", "oppo", "epsilon"):
            for name, model in (("alpha", "p/alpha-1"), ("beta", "q/beta.2")):
                self.assertEqual((run / f"{step}-{name}" / f"{step}.md").read_text(), f"{step} by {model}\n")
        self.assertNotIn("eval.md", [path.name for path in run.iterdir()])  # the shared run holds no variant's own name
        self.assertEqual((run / "exec.md").read_text(), "exec by p/alpha-1\n")
        self.assertFalse((run / "eval-alpha" / "eval-beta").exists())
        self.assertNotIn("eval.md", (run / "eval-alpha" / "saw-eval.txt").read_text())
        self.assertFalse((self.tmp / "scratch" / run.name).exists())  # the private copies are removed

    def test_a_variant_that_fails_does_not_stop_the_others_or_the_next_stage(self):
        done, events, run = self.models_workflow(self.CONFIG, fail="eval alpha")
        self.assertEqual(done.returncode, 3, done.stderr)
        self.assertIn("workflow a-share: eval-alpha failed with status 3", done.stderr)
        self.assertTrue((run / "eval-alpha" / "eval.md").exists())  # what it wrote is kept
        self.assertTrue((run / "eval-beta" / "eval.md").exists())
        self.assertTrue(any(line.startswith("improve") for line in events))
        self.assertIn("workflow a-share: apply\n", done.stderr + "\n")  # one evaluation completed

    def test_a_models_file_that_is_not_valid_stops_before_any_step(self):
        bad = [
            {"models": [{"name": "Bad Name", "model": "m"}], "workflow": {}},
            {"models": [{"name": "a", "model": "m"}], "workflow": {"eval": ["nobody"]}},
            {"models": [{"name": "a", "model": "m", "enabled": False}], "workflow": {"eval": ["a"]}},
            {"models": [{"name": "a", "model": "m"}], "workflow": {"exec": ["a", "a"]}},
            {"models": [{"name": "a", "model": "m"}], "workflow": {"improve": ["a", "b"]}},
            {"models": [{"name": "a", "model": "m"}], "workflow": {"apply": ["a"]}},
        ]
        for config in bad:
            with self.subTest(config=config):
                shutil.rmtree(self.tmp / "runtime", ignore_errors=True)
                done, events, _ = self.models_workflow(config)
                self.assertEqual(done.returncode, 2, done.stderr)
                self.assertEqual(events, [])

    def test_a_step_the_workflow_does_not_list_runs_once_on_the_main_model(self):
        config = {**self.CONFIG, "workflow": {"eval": ["beta"]}}
        done, events, run = self.models_workflow(config)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(
            sorted(line.split()[0] for line in events), ["apply", "epsilon", "eval", "exec", "improve", "oppo"]
        )
        self.assertIn("eval model=q/beta.2 mode=codex_responses url=https://beta.example/v1 variant=beta", events)
        self.assertIn("oppo model=main mode= url= variant=", events)
        self.assertTrue((run / "eval-beta" / "eval.md").exists())
        self.assertFalse((run / "eval-alpha").exists())

    def test_the_config_of_the_repository_is_valid_and_its_workflow_uses_its_models(self):
        config = json.loads((REPO / "a7k" / "config.json").read_text())
        names = [row["name"] for row in config["models"]]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual({row["api_mode"] for row in config["models"]}, {"chat_completions", "codex_responses"})
        self.assertEqual(set(config["workflow"]), {"exec", "epsilon", "eval", "oppo", "improve"})
        self.assertEqual([len(config["workflow"][step]) for step in ("exec", "improve")], [1, 1])
        done, events, _ = self.models_workflow(config)
        self.assertEqual(done.returncode, 0, done.stderr)
        for step, used in config["workflow"].items():
            self.assertEqual(sum(line.startswith(f"{step} ") for line in events), len(used))

    @unittest.skipUnless(shutil.which("dagu"), "dagu is not installed")
    def test_dagu_runs_the_stages_side_by_side_and_fails_at_the_end_when_a_step_did(self):
        runtime = self.tmp / "rt"
        shutil.copytree(REPO / "a7k", runtime / "a7k", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(REPO / "intents", runtime / "intents", ignore=shutil.ignore_patterns("__pycache__"))
        events = self.tmp / "events.log"
        runner = self.tmp / "runner.sh"
        # each step notes its start, takes a moment and notes its end: side by side, the starts come before the ends
        runner.write_text(
            f'#!/bin/sh\necho "start $1 $A7K_VARIANT" >> "{events}"\nsleep 1\necho "end $1 $A7K_VARIANT" >> "{events}"\n'
            f'mkdir -p "{runtime}/work/data/$2/$ALPHASEEK_RUN/proposals"\n'
            '[ "$1 $A7K_VARIANT" != "eval kimi-k3" ] || exit 3\n'
        )
        runner.chmod(0o755)
        env = {**os.environ, "DAGU_HOME": str(self.tmp / "dagu")}
        done = subprocess.run(
            ["dagu", "start", "a7k/workflow.yaml", "--", "INTENT=a-share", f"RUNNER={runner}"],
            cwd=runtime,
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(done.returncode, 0)  # a step failed, though the rest still ran
        self.assertIn("eval-kimi-k3 failed with status 3", done.stdout + done.stderr)
        words = [line.split() for line in events.read_text().splitlines()]
        order = [(w[0], w[1]) for w in words]
        last = lambda kind, step: max(i for i, (k, s) in enumerate(order) if (k, s) == (kind, step))  # noqa: E731
        first = lambda kind, step: min(i for i, (k, s) in enumerate(order) if (k, s) == (kind, step))  # noqa: E731
        self.assertLess(first("start", "epsilon"), last("end", "exec"))  # exec and epsilon side by side
        self.assertLess(first("start", "oppo"), last("end", "eval"))
        self.assertLess(
            max(last("end", "exec"), last("end", "epsilon")), min(first("start", "eval"), first("start", "oppo"))
        )
        self.assertLess(max(last("end", "eval"), last("end", "oppo")), first("start", "improve"))
        self.assertLess(last("end", "improve"), first("start", "apply"))  # apply: one evaluation did complete
        runs = list((runtime / "work" / "data" / "a-share").iterdir())
        self.assertEqual(len(runs), 1)

    def test_a_bad_patch_does_not_cost_the_good_files_of_the_proposal(self):
        bad = "--- a/intents/a-share/practice.md\n+++ b/intents/a-share/practice.md\n@@ -1 +1 @@\n-nothing\n+x\n"
        done, seen = self.workflow(proposals={"bad.patch": bad, "intents/a-share/plan.md": "# Plan\n"})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual((self.repo / "intents/a-share/plan.md").read_text(), "# Plan\n")
        self.assertEqual(len(seen), 10)

    def test_a_failed_apply_sets_the_exit_status_and_the_workflow_goes_on(self):
        done, seen = self.workflow(
            proposals={"intents/a-share/plan.md": "# Plan\n"}, extra_env={"ALPHASEEK_REPO": "/nonexistent/repo"}
        )
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertIn("workflow a-share: apply failed with status", done.stderr)
        self.assertEqual(len(seen), 10)

    def test_a_failed_step_does_not_stop_the_next_and_its_status_is_the_exit_status(self):
        done, seen = self.workflow({"FAKE_HERMES_EXIT": "3"})
        self.assertEqual(done.returncode, 3, done.stderr)
        self.assertEqual(len(seen), 10)  # all assessment and improvement steps still ran
        self.assertIn("workflow a-share: exec failed with status 3", done.stderr)

    def test_a_failed_oppo_still_explores_improves_and_applies(self):
        done, seen = self.workflow({"FAKE_FAIL_STEPS": "oppo"}, proposals={"intents/a-share/plan.md": "# Plan\n"})
        self.assertEqual(done.returncode, 7, done.stderr)
        self.assertEqual(len(seen), 10)
        self.assertIn("workflow a-share: oppo failed with status 7", done.stderr)
        self.assertIn("workflow a-share: epsilon", done.stderr)
        self.assertIn("workflow a-share: improve", done.stderr)
        self.assertEqual((self.repo / "intents/a-share/plan.md").read_text(), "# Plan\n")

    def test_a_failed_epsilon_still_improves_and_applies(self):
        done, seen = self.workflow({"FAKE_FAIL_STEPS": "epsilon"}, proposals={"intents/a-share/plan.md": "# Plan\n"})
        self.assertEqual(done.returncode, 9, done.stderr)
        self.assertEqual(len(seen), 10)
        self.assertIn("workflow a-share: epsilon failed with status 9", done.stderr)
        self.assertIn("workflow a-share: improve", done.stderr)
        self.assertEqual((self.repo / "intents/a-share/plan.md").read_text(), "# Plan\n")

    def test_the_first_failure_remains_the_status_when_a_later_step_also_fails(self):
        done, seen = self.workflow({"FAKE_FAIL_STEPS": "oppo epsilon"})
        self.assertEqual(done.returncode, 9, done.stderr)  # epsilon runs before oppo
        self.assertEqual(len(seen), 10)
        self.assertIn("workflow a-share: oppo failed with status 7", done.stderr)
        self.assertIn("workflow a-share: epsilon failed with status 9", done.stderr)
        self.assertIn("workflow a-share: improve", done.stderr)

    def test_a_failed_improve_leaves_its_proposals_unapplied(self):
        done, seen = self.workflow({"FAKE_FAIL_STEPS": "improve"}, proposals={"intents/a-share/plan.md": "# Plan\n"})
        self.assertEqual(done.returncode, 11, done.stderr)
        self.assertEqual(len(seen), 10)
        self.assertIn("workflow a-share: improve failed with status 11", done.stderr)
        self.assertTrue(any("apply skipped" in line for line in self.workflow_lines(done)), done.stderr)
        self.assertFalse((self.repo / "intents/a-share/plan.md").exists())
        self.assertTrue(list((self.tmp / "home/workspace/report/a-share").glob("*/proposals/intents/a-share/plan.md")))

    def test_every_step_of_a_round_works_on_the_run_the_round_named_and_a_round_names_a_new_one(self):
        done, _ = self.workflow(rounds=2, proposals={"intents/a-share/practice.md": "# Practice\n"})
        self.assertEqual(done.returncode, 0, done.stderr)
        runs = sorted(p.name for p in (self.tmp / "home/workspace/report/a-share").iterdir())
        self.assertEqual(len(runs), 2, runs)  # nothing made a directory of its own
        self.assertTrue(all(run.endswith(("-1", "-2")) for run in runs), runs)
        self.assertTrue(all((self.tmp / "home/workspace/report/a-share" / run / "proposals").is_dir() for run in runs))

    def test_a_failed_eval_leaves_the_proposals_unapplied(self):
        done, _ = self.workflow({"FAKE_FAIL_STEPS": "eval"}, proposals={"intents/a-share/plan.md": "# Plan\n"})
        self.assertEqual(done.returncode, 5, done.stderr)
        self.assertIn("apply skipped (the evaluation did not complete)", done.stderr)
        self.assertFalse((self.repo / "intents/a-share/plan.md").exists())

    def test_a_completion_check_that_is_not_a_file_is_refused_before_the_run(self):
        folder = self.root / "intents/demo"
        self.intent("demo", "---\nskills: [a7k]\n---\n\n# Intent: demo\n")
        (folder / "practice.md").write_text("---\ncompletion_check: scripts/missing.py\n---\n# Practice\n")
        done, _ = self.run_intent("demo")
        self.assertEqual(done.returncode, 2, done.stderr)
        self.assertIn("completion_check", done.stderr)

    def test_an_earlier_failure_is_preserved_when_improve_also_fails(self):
        done, _ = self.workflow({"FAKE_FAIL_STEPS": "oppo improve"}, proposals={"intents/a-share/plan.md": "# Plan\n"})
        self.assertEqual(done.returncode, 7, done.stderr)
        self.assertIn("workflow a-share: improve failed with status 11", done.stderr)
        self.assertFalse((self.repo / "intents/a-share/plan.md").exists())

    def test_the_real_improvement_checker_blocks_unvalidated_proposals_before_apply(self):
        done, seen = self.workflow(proposals={"intents/a-share/practice.md": "# Practice\n"}, checked=True)
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertEqual(len(seen), 10)
        self.assertIn("[completion check failed]", done.stderr)
        self.assertIn("workflow a-share: apply skipped (improvement did not complete)", done.stderr)
        self.assertFalse((self.repo / "intents/a-share/practice.md").exists())
        (validation,) = (self.tmp / "home/workspace/report/a-share").glob("*/improve_validation.json")
        self.assertTrue(json.loads(validation.read_text())["issues"])
        self.assertTrue((validation.parent / "proposals/intents/a-share/practice.md").is_file())

    def test_the_steps_do_not_refer_to_each_other(self):
        for step in ("exec", "eval", "oppo", "epsilon", "improve"):
            text = (REPO / "a7k" / step / "run.sh").read_text()
            for other in {"exec", "eval", "oppo", "epsilon", "improve"} - {step}:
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

    def test_an_intent_without_a_goal_file_is_unknown(self):
        done = subprocess.run(
            ["sh", str(SCRIPT), str(self.root / "intents" / "nothing")],
            env={
                **os.environ,
                "ALPHASEEK_LLM_API_KEY": "x",
                "ALPHASEEK_LLM_MODEL": "m",
                "ALPHASEEK_LLM_BASE_URL": "https://m/v1",
                "ALPHASEEK_ROOT": str(self.root),
            },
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
        self.assertIn(
            "client_env_passthrough: [ALPHASEEK_RUN, ALPHASEEK_INTENT, ALPHASEEK_WORKSPACE_INTENT, A7K_VARIANT]", config
        )
        # a terminal block of the config gets the line, and keeps its own settings
        (self.tmp / "config.yaml").write_text("model: {}\nterminal:\n  backend: local\n  cwd: /x\nagent: {}\n")
        self.run_intent("demo")
        config = (self.tmp / "home" / "config.yaml").read_text()
        self.assertIn(
            "terminal:\n  client_env_passthrough: [ALPHASEEK_RUN, ALPHASEEK_INTENT, ALPHASEEK_WORKSPACE_INTENT, A7K_VARIANT]\n  backend: local\n  cwd: /x\nagent: {}",
            config,
        )
        # a config that names its own client_env_passthrough is left as it is
        (self.tmp / "config.yaml").write_text("terminal:\n  client_env_passthrough: [MINE]\n")
        self.run_intent("demo")
        self.assertEqual((self.tmp / "home" / "config.yaml").read_text().count("client_env_passthrough"), 1)

    def test_quoted_skill_names_are_loaded_without_quotes(self):
        for names in ("'source-check'", '"source-check"', '"\\u0073ource-check"'):
            with self.subTest(names=names):
                self.intent("demo", f"---\nskills: [{names}, 'second-method']\n---\n")
                done, args = self.run_intent("demo")
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertEqual(args[args.index("--skills") + 1], "source-check,second-method")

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

    def test_the_workspace_holds_intents_steps_and_reports_without_global_skills(self):
        self.intent("demo", "---\nskills: [a7k]\n---\n")
        (self.root / "a7k").mkdir()
        done, _ = self.run_intent("demo")
        self.assertEqual(done.returncode, 0, done.stderr)
        ws = self.tmp / "home" / "workspace"
        self.assertEqual((ws / "intents").resolve(), (self.root / "intents").resolve())
        self.assertEqual((ws / "a7k").resolve(), (self.root / "a7k").resolve())
        self.assertFalse((ws / "skills").is_symlink())
        self.assertFalse((ws / "skills").exists())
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
        """(goal.md, practice.md) of every real intent: a directory in intents/ or, for the system's own, in a7k/."""
        folders = [
            p
            for p in sorted((REPO / "a7k").iterdir())
            if (p / "run.sh").is_file() and p.name not in ("exec", "scripts")
        ]
        folders += [p for p in sorted((REPO / "intents").iterdir()) if p.is_dir() and not p.name.startswith("_")]
        return [(folder / "goal.md", folder / "practice.md") for folder in folders]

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
                where = path.parent / "skills" / skill / "SKILL.md"
                self.assertTrue(where.is_file(), f"{path}: no skill {skill} beside it")

    def test_system_steps_are_self_contained_and_a_share_has_only_its_target(self):
        self.assertFalse((REPO / "skills").exists())
        self.assertTrue((REPO / "intents" / "a-share" / "goal.md").is_file())
        for step, reference in (("eval", "evaluation.md"), ("improve", "improvement.md")):
            practice = REPO / "a7k" / step / "practice.md"
            self.assertEqual(self.declared(practice), ["code-review"] if step == "improve" else [])
            self.assertTrue((practice.parent / "references" / reference).is_file())
        self.assertTrue((REPO / "a7k" / "eval" / "scripts" / "eval_run.py").is_file())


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

    def test_new_step_reports_resume_until_their_evidence_and_handoff_exist(self):
        for step in ("oppo", "epsilon"):
            with self.subTest(step=step):
                source = REPO / "a7k" / step
                target = self.root / "a7k" / step
                target.mkdir(parents=True)
                for name in ("goal.md", "practice.md"):
                    shutil.copyfile(source / name, target / name)
                intent = (source / "goal.md").read_text()
                headings = re.search(r"^sections: \[(.*)\]", intent, re.MULTILINE).group(1).split(",")
                body = self.tmp / "report-body.md"
                body.write_text("\n".join(h.strip() for h in headings) + "\n")
                self.calls.write_text("")
                directory = self.tmp / "home" / "workspace" / "report" / "subject" / step
                directory.mkdir(parents=True)
                fake = self.tmp / "bin" / "hermes"
                fake.write_text(
                    "#!/bin/sh\n"
                    'echo "$*" | tr "\\n" " " >> "$FAKE_HERMES_CALLS"; echo >> "$FAKE_HERMES_CALLS"\n'
                    'cat "$FAKE_REPORT_BODY" > "$FAKE_REPORT_DIR/$FAKE_STAGE.md"\n'
                    'case "$*" in *--continue*)\n'
                    '  echo evidence > "$FAKE_REPORT_DIR/${FAKE_STAGE}_evidence.md"\n'
                    '  echo "status: complete" > "$FAKE_REPORT_DIR/${FAKE_STAGE}_handoff.md" ;;\n'
                    "esac\n"
                )
                done, _ = self.run_intent(
                    step,
                    extra_env={
                        **self.env,
                        "ALPHASEEK_INTENT": "subject",
                        "ALPHASEEK_MAX_RESUMES": "1",
                        "FAKE_STAGE": step,
                        "FAKE_REPORT_BODY": str(body),
                        "FAKE_REPORT_DIR": str(directory),
                    },
                )
                self.assertEqual(done.returncode, 0, done.stderr)
                calls = self.call_lines()
                self.assertEqual(len(calls), 2, done.stderr)
                self.assertIn(f"[{step}_evidence.md]", calls[1])
                self.assertIn(f"[{step}_handoff.md]", calls[1])
                self.assertNotIn("incomplete after", done.stderr)
                self.assertFalse((self.tmp / "home" / "workspace" / "report" / step).exists())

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

    def checked_run(self, *, repair):
        self.intent("demo", "---\nreports: [final.md]\nsections: [## Done]\n---\n# Intent: demo\n")
        folder = self.root / "intents" / "demo"
        (folder / "practice.md").write_text("---\ncompletion_check: scripts/check_result.py\n---\n# Practice\n")
        script = folder / "scripts" / "check_result.py"
        script.parent.mkdir()
        script.write_text(
            "import argparse, json\n"
            "from pathlib import Path\n"
            "p = argparse.ArgumentParser()\n"
            "p.add_argument('--run', type=Path, required=True)\n"
            "p.add_argument('--intent-dir', type=Path, required=True)\n"
            "args = p.parse_args()\n"
            "errors = [] if 'repaired' in (args.run / 'final.md').read_text() else ['result needs repair']\n"
            "(args.run / 'check.json').write_text(json.dumps({'errors': errors, 'intent_dir': str(args.intent_dir)}))\n"
            "raise SystemExit(bool(errors))\n"
        )
        fake = self.tmp / "bin" / "hermes"
        fake.write_text(
            "#!/bin/sh\n"
            'echo "$*" | tr "\\n" " " >> "$FAKE_HERMES_CALLS"; echo >> "$FAKE_HERMES_CALLS"\n'
            'd="$HERMES_HOME/workspace/report/demo/checked"\n'
            'mkdir -p "$d"\n'
            'printf "## Done\\ninvalid result\\n" > "$d/final.md"\n'
            'case "$*" in *--continue*)\n'
            '  if [ "$FAKE_REPAIR" = yes ]; then printf "## Done\\nrepaired\\n" > "$d/final.md"; fi ;;\n'
            "esac\n"
        )
        done, _ = self.run_intent(
            "demo", extra_env={**self.env, "FAKE_REPAIR": "yes" if repair else "no", "ALPHASEEK_MAX_RESUMES": "1"}
        )
        result = self.tmp / "home/workspace/report/demo/checked"
        return done, result

    def test_a_completion_check_failure_resumes_until_the_result_is_repaired(self):
        done, result = self.checked_run(repair=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        calls = self.call_lines()
        self.assertEqual(len(calls), 2, done.stderr)
        self.assertIn("[completion check failed]", calls[1])
        checked = json.loads((result / "check.json").read_text())
        self.assertEqual(checked["errors"], [])
        self.assertEqual(checked["intent_dir"], str(self.root / "intents/demo"))
        self.assertNotIn("incomplete after", done.stderr)

    def test_an_unrepaired_completion_check_fails_after_the_resume_limit(self):
        done, result = self.checked_run(repair=False)
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertEqual(len(self.call_lines()), 2)
        self.assertIn("incomplete after", done.stderr)
        self.assertIn("[completion check failed]", done.stderr)
        self.assertEqual(json.loads((result / "check.json").read_text())["errors"], ["result needs repair"])

    def test_an_intent_without_completion_rules_runs_once(self):
        self.intent("demo", "---\nskills: [a7k]\n---\n\n# Intent: demo\n")
        done, _ = self.run_intent("demo", extra_env=self.env)
        self.assertEqual(len(self.call_lines()), 1)


if __name__ == "__main__":
    unittest.main()
