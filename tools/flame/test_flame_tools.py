"""Tests with a fake flamepy, no Flame cluster needed: python -m unittest discover -s tools -t tools -p 'test_*.py'"""

import json
import sys
import unittest
from concurrent.futures import Future
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from flame import common, register, sandbox, session  # noqa: E402


class Result:
    def __init__(self, code=0, out=b"", err=b""):
        self.exit_code, self.stdout, self.stderr = code, out, err

    def stdout_text(self):
        return self.stdout.decode()

    def stderr_text(self):
        return self.stderr.decode()


class NotFound(Exception):
    code = type("Code", (), {"name": "NOT_FOUND"})()


class FakeSandbox:
    boxes, calls = {}, []

    def __init__(self, sandbox_id):
        self.id = sandbox_id
        self.closed = False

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

    def submit_code(self, code, language="shell", envs=None, timeout=None):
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
        common._suffix = "t1"
        FakeSandbox.boxes.clear()
        FakeSandbox.calls.clear()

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
        out = json.loads(session.run_codes({"codes": ["a", "fail", "raise"]}, open_session=FakeSession))
        self.assertEqual([r["exit_code"] for r in out], [0, 1, -1])
        self.assertEqual(out[0]["stdout"], "a")
        self.assertIn("no executor", out[2]["stderr"])

    def test_validation(self):
        for call in (
            lambda: sandbox.run({}, sandbox_cls=FakeSandbox),
            lambda: sandbox.run_code({"code": "x", "language": "ruby"}, sandbox_cls=FakeSandbox),
            lambda: session.run_codes({"codes": []}, open_session=FakeSession),
            lambda: session.run_codes({"codes": ["x"] * 65}, open_session=FakeSession),
        ):
            with self.assertRaises(common.ToolError):
                call()

    def test_close_all(self):
        sandbox.run({"cmd": "a"}, sandbox_cls=FakeSandbox)
        session.run_codes({"codes": ["a"]}, open_session=FakeSession)
        opened = session._handle
        sandbox.close()
        session.close()
        self.assertTrue(FakeSandbox.boxes["alphaseek-sandbox-t1"].closed and opened.closed)


if __name__ == "__main__":
    unittest.main()
