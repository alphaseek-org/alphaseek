"""Exercise the real CLI adapter and role worker with fake Hermes and Flame boundaries."""

import base64
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, Mock

import dispatch
import run
import worker
from test_methods import bundle


class Session:
    def __init__(self, shared, name, events):
        self.shared, self.id, self.events = shared, name, events
        self.closed = False

    def submit_code(self, command, *, input, envs, timeout):
        task = json.loads(input)
        self.events.append(("submit", self.id, task["task_id"]))

        def result(timeout):
            self.events.append(("wait", self.id, task["task_id"]))
            with patch.dict(os.environ, envs):
                data = worker.execute(self.shared, task)
            return SimpleNamespace(ok=True, stdout_text=lambda: json.dumps(data))

        return SimpleNamespace(result=result)

    def close(self):
        self.closed = True


class RoundTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.shared = self.root / "shared"
        goal = self.root / "intents/example/goal.md"
        goal.parent.mkdir(parents=True)
        goal.write_text("---\nreports: [answer.md]\nsections: [## Findings]\n---\nCheck the launch date.")
        config = self.root / "config.yaml"
        config.write_text("model: {default: test}\n")
        cli = self.root / "hermes"
        cli.write_text("""#!/usr/bin/env python3
import sys,os,json
from pathlib import Path
home=Path(os.environ["HERMES_HOME"])
assert (home/'config.yaml').exists()
root=Path(os.environ["TEST_ROOT"])
system=os.environ["HERMES_EPHEMERAL_SYSTEM_PROMPT"]
if "-z" in sys.argv:
    assert sys.argv[-1]=="check-evidence"
    assert Path.cwd() != home
    with (root/"homes").open("a") as f: print(home,file=f)
    if "Evaluate the supplied" in system:
        assert "exec/a/findings.md" in sys.argv[2]
        print("Review: postponement contradicts June launch")
    else:
        print("Source B postponed" if "source B" in sys.argv[2] else "Source A announced June")
    sys.exit(0)
prompt=sys.stdin.read()
if prompt.startswith("Generate"):
    assert "launch date" in prompt
    print((root/"generate").read_text())
elif prompt.startswith(("Improve", "Revise one")):
    (root/"feedback").write_text(prompt)
    print((root/"improve").read_text())
else:
    assert "Follow research-round" in system and "independent assignments" in system
    if 'Review: postponement' in prompt:
        print(json.dumps({"finish":"complete","files":{"answer.md":"## Findings\\nA and B: unconfirmed"}}))
    elif "Source B postponed" in prompt:
        print(json.dumps({"assign_tasks":[{"role":"eval","task_id":"check","description":"verify",
            "inputs":["exec/a/findings.md","exec/b/findings.md"]}]}))
    else:
        print(json.dumps({"assign_tasks":[{"role":"exec","task_id":k,"description":"source "+k.upper(),
            "inputs":["snapshot/goal.md"]} for k in ["a","b"]]}))
""")
        cli.chmod(0o755)
        self.events = []
        self.sessions = []

        def open_role():
            session = Session(self.shared, str(len(self.sessions)), self.events)
            self.sessions.append(session)
            return session

        self.enterContext(patch.object(dispatch, "open_role", open_role))
        self.enterContext(
            patch.dict(
                os.environ,
                TEST_ROOT=str(self.root),
                PATH=str(self.root) + ":" + os.environ["PATH"],
                ALPHASEEK_ROOT=str(self.root),
                ALPHASEEK_SHARED=str(self.shared),
                ALPHASEEK_CONFIG=str(config),
                ALPHASEEK_RUN="r1",
                ALPHASEEK_VOLUME="example",
            )
        )
        (self.root / "generate").write_text(json.dumps(bundle()))
        (self.root / "improve").write_text(json.dumps(bundle("print('updated')")))
        self.directory = self.shared / "report/example/r1"

    def test_two_rounds(self):
        self.assertEqual(run.run("example"), 0)
        self.assertEqual(len(self.sessions), 2)
        self.assertTrue(all(s.closed for s in self.sessions))
        self.assertLess(self.events.index(("submit", "0", "b")), self.events.index(("wait", "0", "a")))
        self.assertEqual(len(set((self.root / "homes").read_text().splitlines())), 3)
        self.assertIn("postponement", (self.root / "feedback").read_text())
        self.assertIn("unconfirmed", (self.directory / "coordinator/final/answer.md").read_text())
        script = "skills/check-evidence/scripts/check.py"
        first = self.directory / "snapshot" / script
        self.assertIn("first", first.read_text())
        self.assertIn("updated", (self.shared / "intents/example" / script).read_text())
        (self.root / "generate").unlink()
        (self.root / "improve").write_text('{"unchanged":true}')
        os.environ["ALPHASEEK_RUN"] = "r2"
        self.assertEqual(run.run("example"), 0)
        second = self.directory.parent / "r2"
        self.assertIn("updated", (second / "snapshot" / script).read_text())
        self.assertIn("first", first.read_text())
        self.assertEqual(json.loads((second / "status.json").read_text())["improvement"], "unchanged")

    def test_invalid_update_retains_last_good(self):
        (self.root / "improve").write_text("{}")
        self.assertEqual(run.run("example"), 1)
        self.assertIn("first", (self.shared / "intents/example/skills/check-evidence/scripts/check.py").read_text())
        self.assertTrue((self.directory / "answer.md").exists())

    def test_probe_watch_reset_gets_one_new_session(self):
        team = dispatch.Team(self.directory, "{}")
        real = dispatch.response

        def reset_once(future, deadline):
            if len(self.sessions) == 1:
                raise RuntimeError("RST_STREAM")
            return real(future, deadline)

        with patch.object(dispatch, "response", side_effect=reset_once):
            team.start(["exec"])
        self.assertTrue(self.sessions[0].closed)
        self.assertIs(team.sessions["exec"], self.sessions[1])
        self.assertEqual(len(list((self.directory / ".probe").iterdir())), 2)
        team.close()

    def test_probe_blocks_assignments(self):
        self.shared = self.root / "different"
        with self.assertRaisesRegex(RuntimeError, "NFS probe failed"):
            run.run("example")
        self.assertTrue(self.sessions[0].closed)
        self.assertTrue(all(e[2] == "probe" for e in self.events))
        self.assertFalse((self.directory / "coordinator").exists())
        self.assertTrue((self.root / "feedback").exists())
        self.assertIn(
            "first", (self.root / "shared/intents/example/skills/check-evidence/scripts/check.py").read_text()
        )

    def test_unaccepted_input_blocked(self):
        team = dispatch.Team(self.directory, "{}")
        with self.assertRaisesRegex(ValueError, "unaccepted input"):
            team.assign([dict(task_id="x", role="exec", description="inspect", inputs=["../file"])])
        self.assertFalse(self.sessions)

    def test_partial_output_and_invalid_batch(self):
        team = dispatch.Team(self.directory, "{}")
        a = dict(task_id="a", role="exec", description="first", inputs=[])
        b = dict(a, task_id="b")
        with self.assertRaisesRegex(ValueError, "reused task ID"):
            team.assign([a, a])
        self.assertFalse(team.used)
        real = worker.execute

        def partial(shared, task):
            if "probe" in task:
                return real(shared, task)
            ref = "exec/" + task["task_id"] + "/findings.md"
            dest = self.directory / ref
            dest.parent.mkdir(parents=True)
            dest.write_text("evidence")
            if task["task_id"] == "b":
                raise TimeoutError()
            return dict(task_id="a", status="complete", artifacts=[ref])

        with patch.object(worker, "execute", partial):
            team.assign([a, b])
        self.assertEqual(team.reports, {"exec/a/findings.md": "evidence"})
        self.assertEqual(team.history[-1]["error"], "TimeoutError")
        with self.assertRaisesRegex(ValueError, "unaccepted input"):
            team.assign([dict(b, role="eval", task_id="check", inputs=["exec/b/findings.md"])])
        with self.assertRaisesRegex(ValueError, "missing evaluation"):
            run.publish(team, "goal", dict(finish="complete", files={"report.md": "too soon"}))
        team.close()

    def test_generation_failure_does_not_start_research(self):
        (self.root / "generate").write_text('{"skills":[]}')
        with self.assertRaisesRegex(ValueError, "expected name, description and python"):
            run.run("example")
        self.assertFalse(self.events)
        self.assertFalse((self.shared / "intents/example/skills").exists())

    def test_prompt_fragment_cannot_complete_a_report(self):
        team = dispatch.Team(self.directory, "{}")
        team.reports["eval/a/evaluation.md"] = "reviewed"
        with self.assertRaisesRegex(ValueError, "repeats goal"):
            run.publish(
                team,
                "Use only the following notices",
                dict(finish="complete", files={"report.md": "Use only the following"}),
            )
        self.assertFalse((self.directory / "report.md").exists())

    def test_no_round_budget_even_with_legacy_goal(self):
        goal = self.root / "intents/example/goal.md"
        goal.write_text(goal.read_text().replace("reports:", "budget_minutes: 0\nreports:"))
        with patch.object(dispatch.Team, "submit", autospec=True, side_effect=dispatch.Team.submit) as submit:
            self.assertEqual(run.run("example"), 0)
            self.assertEqual({c.args[2] for c in submit.call_args_list}, {60, 900})

    def test_cancellation_closes_sessions_without_model_review(self):
        def cancel(team, *args):
            team.start(["exec"])
            raise KeyboardInterrupt

        with patch.object(run, "coordinate", side_effect=cancel), self.assertRaises(KeyboardInterrupt):
            run.run("example")
        self.assertTrue(self.sessions[0].closed)
        self.assertFalse((self.root / "feedback").exists())
        self.assertEqual(json.loads((self.directory / "status.json").read_text())["research"], "cancelled")

    def test_no_progress_ignores_task_ids_and_allows_new_inputs(self):
        task = dict(role="exec", description="check facts", inputs=[], task_id="one")
        history = [dict(task, artifacts=["exec/one/findings.md"])]
        with self.assertRaisesRegex(ValueError, "already answered"):
            run.check_progress(history, [dict(task, task_id="two", description=" CHECK  facts ")])
        run.check_progress(history, [dict(task, inputs=["exec/one/findings.md"])])
        with self.assertRaisesRegex(RuntimeError, "no progress"):
            run.check_progress([dict(task, error="timeout")] * 3, [task])

    def test_structured_handoff_requires_substantive_fields(self):
        valid = {"evidence": "Notice 1", "limitations": "None", "verdict": "Unsupported"}
        text = worker.render_handoff(json.dumps(valid))
        self.assertIn("## Verdict\n\nUnsupported", text)
        for field in valid:
            for missing in (" ", ", ", None):
                with self.assertRaises(ValueError):
                    worker.render_handoff(json.dumps({**valid, field: missing}))
        schema = run.object_schema(**{k: {"type": "string"} for k in valid})
        cfg = "model: {default: test, provider: custom, api_mode: chat_completions, base_url: https://example.org}"
        with patch.dict(os.environ, ALPHASEEK_STRUCTURED_OUTPUT="true"):
            configured = run.structured(cfg, schema)
            self.assertTrue(worker.structured_handoff(configured))
            self.assertFalse(worker.structured_handoff(configured.replace("default: test", "default: different")))
            with self.assertRaisesRegex(ValueError, "custom chat_completions"):
                run.structured(cfg.replace("chat_completions", "codex_responses"), schema)
        self.assertFalse(worker.structured_handoff(cfg))

    def test_no_reply_is_not_evidence(self):
        task = dict(intent="example", run_id="r1", role="exec", task_id="empty", description="check", inputs=[])
        snapshot = self.directory / "snapshot"
        (snapshot / "roles/exec").mkdir(parents=True)
        (snapshot / "skills").mkdir()
        (snapshot / "goal.md").write_text("goal")
        (snapshot / "roles/exec/SPEC.md").write_text("investigate")
        with (
            patch.dict(os.environ, A7K_CONFIG_B64="e30=", A7K_TIMEOUT="60"),
            patch.object(worker, "hermes", return_value="⚠️ No reply: model timed out"),
            self.assertRaisesRegex(ValueError, "missing Hermes handoff"),
        ):
            worker.execute(self.shared, task)
        self.assertFalse((self.directory / "exec/empty/findings.md").exists())

    def test_worker_identity_is_from_run_directory(self):
        task = dict(intent="example", run_id="r1")
        self.directory.mkdir(parents=True)
        for uid, gid in [(501, 20), (0, 0)]:
            calls = Mock(environ={})
            with (
                patch.object(worker, "os", calls),
                patch.object(worker, "execute"),
                patch.object(Path, "stat", return_value=SimpleNamespace(st_uid=uid, st_gid=gid)),
            ):
                calls.getuid.return_value = 0
                worker.run_worker(self.shared, task)
            calls.setgroups.assert_called_once_with([])
            calls.setgid.assert_called_once_with(gid or 10000)
            calls.setuid.assert_called_once_with(uid or 10000)

    def test_flame_environment_preserves_multiline_config(self):
        config = "model: {}\n# timeout, overload\nnotes: |\n  one\n  two\n"
        team = dispatch.Team(self.directory, config)
        raw = team.env["A7K_CONFIG_B64"]
        self.assertNotIn(",", raw)
        self.assertNotIn("\n", raw)
        self.assertEqual(base64.b64decode(raw).decode(), config)
