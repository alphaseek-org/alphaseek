"""Tests with a fake flamepy, no Flame cluster needed: python -m unittest discover -s tools -t tools -p 'test_*.py'"""

import json
import os
import sys
import tempfile
import unittest
from concurrent.futures import Future
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from flame import common, register, sandbox, session  # noqa: E402


class Result:
    def __init__(self, code=0, out=b"", err=b""):
        self.exit_code, self.stdout, self.stderr = code, out, err

    def stdout_text(self):
        return self.stdout.decode()

    def stderr_text(self):
        return self.stderr.decode()


class FlameLike(Exception):
    def __init__(self, name):
        super().__init__(name)
        self.code = type("Code", (), {"name": name})()


class NotFound(FlameLike):
    def __init__(self):
        super().__init__("NOT_FOUND")


def no_such_session(session_id):
    raise NotFound()


class FakeSandbox:
    boxes, calls = {}, []

    def __init__(self, sandbox_id):
        self.id = sandbox_id
        self.closed = False
        self.state = "open"
        self.resumed = False
        self.fail_next = None  # a Flame error name to raise on the next run, like a sandbox closed behind our back

    def resume(self):
        self.resumed, self.state = True, "open"

    @classmethod
    def connect(cls, sandbox_id):
        if sandbox_id not in cls.boxes:
            raise NotFound()
        return cls.boxes[sandbox_id]

    @classmethod
    def create(cls, sandbox_id, image=None):
        cls.boxes[sandbox_id] = cls(sandbox_id)
        cls.boxes[sandbox_id].image = image
        return cls.boxes[sandbox_id]

    def run(self, cmd, cwd=None, envs=None, timeout=None):
        if self.fail_next:
            name, self.fail_next = self.fail_next, None
            raise FlameLike(name)
        self.calls.append(("run", cmd, cwd, envs))
        return Result(out=cmd.encode())

    def run_code(self, code, language="python", cwd=None, envs=None, timeout=None):
        self.calls.append(("run_code", code, language))
        return Result(code=3, err=b"boom")

    def close(self):
        self.closed = True


class FakeSession:
    def __init__(self, **options):
        self.options, self.closed = options, False
        self.fail_next = None

    def submit_code(self, code, language="shell", envs=None, timeout=None):
        if self.fail_next:
            name, self.fail_next = self.fail_next, None
            raise FlameLike(name)
        future = Future()
        if code == "raise":
            future.set_exception(RuntimeError("no executor"))
        else:
            future.set_result(Result(code=1 if code == "fail" else 0, out=code.encode()))
        return future

    def close(self):
        self.closed = True


class Tests(unittest.TestCase):
    def setUp(self):
        sandbox._handle = session._handle = None
        patcher = mock.patch.dict(os.environ, {"ALPHASEEK_FLAME_ID": "t1"})
        patcher.start()
        self.addCleanup(patcher.stop)
        FakeSandbox.boxes.clear()
        FakeSandbox.calls.clear()

    def test_extra_packages_directory_is_appended_to_sys_path_when_the_plugin_loads(self):
        # Hermes overwrites PYTHONPATH at startup, so the plugin makes flamepy importable itself
        import importlib

        import flame

        with tempfile.TemporaryDirectory() as pylibs:
            with mock.patch.dict(os.environ, {"ALPHASEEK_PYLIBS": pylibs}):
                importlib.reload(flame)
            self.addCleanup(lambda: sys.path.remove(pylibs) if pylibs in sys.path else None)
            self.assertIn(pylibs, sys.path)
            self.assertEqual(sys.path.index(pylibs), len(sys.path) - 1)  # appended: Hermes's packages win
        with mock.patch.dict(os.environ, {"ALPHASEEK_PYLIBS": "/no/such/dir"}):
            before = list(sys.path)
            importlib.reload(flame)
            self.assertEqual(sys.path, before)  # a missing directory is ignored
        importlib.reload(flame)  # leave the module as the other tests expect it

    def test_the_shared_name_comes_from_the_chart_and_defaults_to_default(self):
        with mock.patch.dict(os.environ, {"ALPHASEEK_FLAME_ID": " Alphaseek_Team-1 "}):
            self.assertEqual(common.sandbox_id(), "alphaseek-sandbox-alphaseek-team-1")
            self.assertEqual(common.session_id(), "alphaseek-session-alphaseek-team-1")
        with mock.patch.dict(os.environ, {"ALPHASEEK_FLAME_ID": ""}):
            # a stable name, not a random one: nothing closes the sandbox, so a random one would leak per process
            self.assertEqual(common.sandbox_id(), "alphaseek-sandbox-default")

    def test_a_shared_sandbox_is_reused_by_the_next_run_and_never_closed(self):
        self.assertFalse(hasattr(sandbox, "close"), "the plugin never closes the shared sandbox")
        sandbox.run({"cmd": "first run"}, sandbox_cls=FakeSandbox)
        box = FakeSandbox.boxes["alphaseek-sandbox-t1"]
        sandbox._handle = None  # run two is a new process
        sandbox.run({"cmd": "second run"}, sandbox_cls=FakeSandbox)
        self.assertFalse(box.closed)
        self.assertEqual(list(FakeSandbox.boxes), ["alphaseek-sandbox-t1"])  # reconnected, not created again
        self.assertEqual([c[1] for c in FakeSandbox.calls], ["first run", "second run"])

    def test_a_closed_shared_sandbox_moves_on_to_the_next_generation(self):
        class Closed(FakeSandbox):
            @classmethod
            def connect(cls, sandbox_id):
                if sandbox_id == "alphaseek-sandbox-t1":
                    raise FlameLike("INVALID_ARGUMENT")  # closed: the id stays in Flame
                return super().connect(sandbox_id)

        Closed.boxes = FakeSandbox.boxes
        sandbox.run({"cmd": "x"}, sandbox_cls=Closed)
        self.assertEqual(list(FakeSandbox.boxes), ["alphaseek-sandbox-t1-1"])

    def test_a_suspended_sandbox_is_resumed(self):
        box = FakeSandbox.create("alphaseek-sandbox-t1")
        box.state = "suspended"
        sandbox.run({"cmd": "x"}, sandbox_cls=FakeSandbox)
        self.assertTrue(box.resumed)

    def test_a_sandbox_closed_behind_our_back_is_reopened_once(self):
        sandbox.run({"cmd": "before"}, sandbox_cls=FakeSandbox)
        FakeSandbox.boxes["alphaseek-sandbox-t1"].fail_next = "INVALID_STATE"
        out = json.loads(sandbox.run({"cmd": "after"}, sandbox_cls=FakeSandbox))
        self.assertEqual(out["stdout"], "after")
        FakeSandbox.boxes["alphaseek-sandbox-t1"].fail_next = "INTERNAL"
        with self.assertRaises(FlameLike):  # only closed/deleted is retried
            sandbox.run({"cmd": "boom"}, sandbox_cls=FakeSandbox)

    def test_a_shared_session_is_never_closed_and_a_closed_one_moves_on(self):
        opened = []

        def open_session(**options):
            opened.append(FakeSession(**options))
            return opened[-1]

        def state_of(session_id):
            if session_id == "alphaseek-session-t1":
                return "closed"
            raise NotFound()

        session.run_codes({"codes": ["a"]}, open_session=open_session, state_of=state_of)
        self.assertEqual(opened[0].options["ssn_id"], "alphaseek-session-t1-1")
        self.assertFalse(hasattr(session, "close"), "the plugin never closes the shared session")
        self.assertFalse(opened[0].closed)

    def test_a_session_closed_behind_our_back_is_reopened_once(self):
        opened = []

        def open_session(**options):
            opened.append(FakeSession(**options))
            return opened[-1]

        session.run_codes({"codes": ["a"]}, open_session=open_session, state_of=no_such_session)
        opened[0].fail_next = "INVALID_STATE"
        out = json.loads(session.run_codes({"codes": ["b"]}, open_session=open_session, state_of=no_such_session))
        self.assertEqual((len(opened), out[0]["stdout"]), (2, "b"))

    def test_registers_three_tools_in_flame_toolset(self):
        tools = []
        register(type("Ctx", (), {"register_tool": lambda self, **kw: tools.append(kw)})())
        self.assertEqual([t["name"] for t in tools], ["run", "run_code", "run_codes"])
        for tool in tools:
            self.assertEqual((tool["toolset"], tool["schema"]["name"]), ("flame", tool["name"]))

    def test_run_and_run_code_share_one_sandbox(self):
        out = json.loads(sandbox.run({"cmd": "ls"}, sandbox_cls=FakeSandbox))
        self.assertEqual((out["exit_code"], out["stdout"]), (0, "ls"))
        code = json.loads(sandbox.run_code({"code": "x"}, sandbox_cls=FakeSandbox))
        self.assertEqual((code["exit_code"], code["stderr"]), (3, "boom"))
        self.assertEqual(list(FakeSandbox.boxes), ["alphaseek-sandbox-t1"])
        self.assertEqual(FakeSandbox.calls[0][3]["PIP_TARGET"], "/tmp/site-packages")

    def test_run_codes_keeps_order_and_isolates_failures(self):
        out = json.loads(
            session.run_codes({"codes": ["a", "fail", "raise"]}, open_session=FakeSession, state_of=no_such_session)
        )
        self.assertEqual([r["exit_code"] for r in out], [0, 1, -1])
        self.assertEqual(out[0]["stdout"], "a")
        self.assertIn("no executor", out[2]["stderr"])

    def test_run_codes_fans_a_skill_script_out_over_its_args(self):
        with tempfile.TemporaryDirectory() as skills:
            Path(skills, "pkg", "scripts").mkdir(parents=True)
            Path(skills, "pkg", "scripts", "tool.py").write_text("print('hi')\n")
            with mock.patch.dict(os.environ, {"ALPHASEEK_SKILLS_DIR": skills}):
                out = json.loads(
                    session.run_codes(
                        {
                            "scripts": [
                                {"script": "pkg/scripts/tool.py", "args": ["A"]},
                                {"script": "pkg/scripts/tool.py"},
                            ]
                        },
                        open_session=FakeSession,
                        state_of=no_such_session,
                    )
                )
        self.assertEqual([r["exit_code"] for r in out], [0, 0])
        self.assertIn("['A']", out[0]["stdout"])
        self.assertIn("print('hi')", out[1]["stdout"])

    def test_run_codes_takes_codes_or_scripts_not_both_and_not_neither(self):
        with tempfile.TemporaryDirectory() as skills:
            Path(skills, "pkg", "scripts").mkdir(parents=True)
            Path(skills, "pkg", "scripts", "tool.py").write_text("x\n")
            with mock.patch.dict(os.environ, {"ALPHASEEK_SKILLS_DIR": skills}):
                for bad in (
                    {},
                    {"codes": ["a"], "scripts": [{"script": "pkg/scripts/tool.py"}]},
                    {"scripts": []},
                    {"scripts": [{"script": "../x.py"}]},
                    {"scripts": [{"args": ["a"]}]},
                    {"scripts": [{"script": "pkg/scripts/tool.py"}], "language": "shell"},
                ):
                    with self.assertRaises(common.ToolError, msg=bad):
                        session.run_codes(bad, open_session=FakeSession, state_of=no_such_session)

    def test_run_code_runs_a_shipped_script_with_its_args(self):
        with tempfile.TemporaryDirectory() as skills:
            Path(skills, "pkg", "scripts").mkdir(parents=True)
            Path(skills, "pkg", "scripts", "tool.py").write_text("print('hi')\n")
            with mock.patch.dict(os.environ, {"ALPHASEEK_SKILLS_DIR": skills}):
                sandbox.run_code(
                    {"script": "pkg/scripts/tool.py", "args": ["status", "--x", "1"]}, sandbox_cls=FakeSandbox
                )
        kind, code, language = FakeSandbox.calls[-1]
        self.assertEqual((kind, language), ("run_code", "python"))
        self.assertIn("print('hi')", code)
        self.assertIn("['status', '--x', '1']", code)
        self.assertIn("/tmp/alphaseek", code)

    def test_a_script_outside_the_tools_directory_is_refused(self):
        with tempfile.TemporaryDirectory() as tools:
            Path(tools, "ok.txt").write_text("x")
            with mock.patch.dict(os.environ, {"ALPHASEEK_TOOLS_DIR": tools}):
                for bad in (
                    {"script": "../etc.py"},
                    {"script": "ok.txt"},
                    {"script": "missing.py"},
                    {"script": "a.py", "code": "x"},
                    {},
                ):
                    with self.assertRaises(common.ToolError):
                        sandbox.run_code(bad, sandbox_cls=FakeSandbox)

    def test_the_support_email_reaches_the_sandbox_only_when_set(self):
        with mock.patch.dict(os.environ, {"ALPHASEEK_SUPPORT_EMAIL": "team@example.org"}):
            sandbox.run({"cmd": "x"}, sandbox_cls=FakeSandbox)
        self.assertEqual(FakeSandbox.calls[-1][3]["ALPHASEEK_SUPPORT_EMAIL"], "team@example.org")
        with mock.patch.dict(os.environ, {"ALPHASEEK_SUPPORT_EMAIL": ""}):
            sandbox.run({"cmd": "x"}, sandbox_cls=FakeSandbox)
        self.assertNotIn("ALPHASEEK_SUPPORT_EMAIL", FakeSandbox.calls[-1][3])

    def test_validation(self):
        for call in (
            lambda: sandbox.run({}, sandbox_cls=FakeSandbox),
            lambda: sandbox.run_code({"code": "x", "language": "ruby"}, sandbox_cls=FakeSandbox),
            lambda: session.run_codes({"codes": []}, open_session=FakeSession, state_of=no_such_session),
            lambda: session.run_codes({"codes": ["x"] * 65}, open_session=FakeSession, state_of=no_such_session),
        ):
            with self.assertRaises(common.ToolError):
                call()


if __name__ == "__main__":
    unittest.main()
