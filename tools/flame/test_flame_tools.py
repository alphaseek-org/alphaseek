"""Tests with a fake flamepy, no Flame cluster needed: python -m unittest discover -s tools -t tools -p 'test_*.py'"""

import json
import os
import shutil
import subprocess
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
    calls = []

    def __init__(self, **options):
        self.options, self.closed = options, False
        self.fail_next = None

    def submit_code(self, code, language="shell", envs=None, timeout=None):
        self.calls.append((code, language, envs, timeout))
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
        patcher = mock.patch.dict(
            os.environ, {"ALPHASEEK_FLAME_ID": "t1", "ALPHASEEK_SCRIPT_ROOTS": tempfile.gettempdir()}
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        FakeSandbox.boxes.clear()
        FakeSandbox.calls.clear()
        FakeSession.calls.clear()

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

    def test_schemas_allow_inline_source_or_absolute_host_script_paths(self):
        for schema, inline_key, script_key, options in (
            (sandbox.RUN_CODE_SCHEMA, "code", "script", {"code", "script", "args", "language", "cwd", "timeout"}),
            (session.RUN_CODES_SCHEMA, "codes", "scripts", {"codes", "scripts", "language", "timeout"}),
        ):
            with self.subTest(tool=schema["name"]):
                parameters = schema["parameters"]
                self.assertEqual(set(parameters["properties"]), options)
                self.assertNotIn(inline_key, parameters.get("required", []))
                self.assertNotIn(script_key, parameters.get("required", []))
                self.assertEqual(parameters["oneOf"], [{"required": [inline_key]}, {"required": [script_key]}])
                self.assertFalse(parameters["additionalProperties"])
        single = sandbox.RUN_CODE_SCHEMA["parameters"]["properties"]
        self.assertIn("absolute", single["script"]["description"].lower())
        self.assertEqual((single["args"]["type"], single["args"]["items"]["type"]), ("array", "string"))
        batch = session.RUN_CODES_SCHEMA["parameters"]["properties"]
        for key in ("codes", "scripts"):
            self.assertEqual((batch[key]["type"], batch[key]["minItems"], batch[key]["maxItems"]), ("array", 1, 64))
        self.assertEqual(batch["codes"]["items"]["type"], "string")
        entry = batch["scripts"]["items"]
        self.assertEqual(entry["required"], ["script"])
        self.assertIn("absolute", entry["properties"]["script"]["description"].lower())
        self.assertFalse(entry["additionalProperties"])

    def test_run_code_passes_supplied_python_and_shell_source_unchanged(self):
        for language, source in (
            ("python", "# caller source\nprint('  keep whitespace  ')\n"),
            ("shell", "#!/bin/sh\nprintf '%s\\n' '  keep whitespace  '\n"),
        ):
            with self.subTest(language=language):
                sandbox.run_code({"code": source, "language": language}, sandbox_cls=FakeSandbox)
                self.assertEqual(FakeSandbox.calls[-1], ("run_code", source, language))

    def test_run_codes_passes_supplied_python_and_shell_sources_unchanged(self):
        for language, sources in (
            ("python", ["print('first')\n", "# another task\nprint('second')\n"]),
            ("shell", ["printf first\n", "printf '%s\\n' 'second'\n"]),
        ):
            with self.subTest(language=language):
                FakeSession.calls.clear()
                out = json.loads(
                    session.run_codes(
                        {"codes": sources, "language": language, "timeout": 17},
                        open_session=FakeSession,
                        state_of=no_such_session,
                    )
                )
                self.assertEqual([call[0] for call in FakeSession.calls], sources)
                self.assertEqual([call[1] for call in FakeSession.calls], [language, language])
                self.assertEqual([call[3] for call in FakeSession.calls], [17, 17])
                self.assertEqual([result["stdout"] for result in out], sources)

    def test_an_absolute_host_script_receives_args_and_can_restart_its_uploaded_file(self):
        source = (
            "import json, subprocess, sys\n"
            "from pathlib import Path\n"
            "child = len(sys.argv) > 1 and sys.argv[1] == '--child'\n"
            "print(json.dumps({'child': child, 'args': sys.argv[2:] if child else sys.argv[1:], "
            "'file': __file__, 'exists': Path(__file__).is_file()}), flush=True)\n"
            "if not child:\n"
            "    subprocess.run([sys.executable, __file__, '--child', *sys.argv[1:]], check=True)\n"
        )
        with tempfile.TemporaryDirectory() as host:
            script = Path(host, "arbitrary directory", "worker source.txt")
            script.parent.mkdir()
            script.write_text(source)
            remote_paths = []
            for _ in range(2):
                sandbox.run_code(
                    {"script": str(script), "args": ["a value", "引号'\"", "--flag"]}, sandbox_cls=FakeSandbox
                )
                kind, uploaded_source, language = FakeSandbox.calls[-1]
                self.assertEqual((kind, language), ("run_code", "python"))
                result = subprocess.run([sys.executable, "-c", uploaded_source], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                parent, child = [json.loads(line) for line in result.stdout.splitlines()]
                remote = Path(parent["file"])
                self.assertNotEqual(remote, script)
                self.assertEqual(remote.name, script.name)
                self.addCleanup(shutil.rmtree, remote.parent)
                self.assertEqual(remote.read_text(), source)
                self.assertEqual(parent["args"], ["a value", "引号'\"", "--flag"])
                self.assertFalse(parent["child"])
                self.assertTrue(parent["exists"])
                self.assertEqual(child, {**parent, "child": True})
                remote_paths.append(remote)
            self.assertNotEqual(*remote_paths)

    def test_run_codes_loads_absolute_files_from_different_directories(self):
        with tempfile.TemporaryDirectory() as host:
            files = [Path(host, name, "worker.py") for name in ("one", "two")]
            for index, file in enumerate(files):
                file.parent.mkdir()
                file.write_text(f"import json, sys\nprint(json.dumps([{index}, sys.argv[1:], __file__]))\n")
            result = json.loads(
                session.run_codes(
                    {"scripts": [{"script": str(files[0]), "args": ["first"]}, {"script": str(files[1])}]},
                    open_session=FakeSession,
                    state_of=no_such_session,
                )
            )
            self.assertEqual([item["exit_code"] for item in result], [0, 0])
            for index, (source, language, _, _) in enumerate(FakeSession.calls):
                self.assertEqual(language, "python")
                # Execute the uploaded source as Python, not through a repository-aware loader.
                executed = subprocess.run([sys.executable, "-c", source], capture_output=True, text=True)
                self.assertEqual(executed.returncode, 0, executed.stderr)
                payload = json.loads(executed.stdout)
                self.addCleanup(shutil.rmtree, Path(payload[2]).parent)
                self.assertEqual(payload[:2], [index, ["first"] if index == 0 else []])

    def test_script_inputs_require_absolute_readable_files_and_string_arguments(self):
        with tempfile.TemporaryDirectory() as host:
            script = Path(host, "valid.py")
            script.write_text("print('valid')\n")
            for bad in (
                *({"script": path} for path in ("relative.py", "../relative.py", "", " ", None, 42)),
                {"script": str(Path(host, "missing.py"))},
                {"script": host},
                *({"script": str(script), "args": args} for args in ("argument", [1], [None], {"x": "y"})),
                {"script": str(script), "code": "print('both')"},
                {"script": str(script), "language": "shell"},
                {"script": "", "code": ""},
            ):
                with self.subTest(arguments=bad):
                    with self.assertRaises(common.ToolError):
                        sandbox.run_code(bad, sandbox_cls=FakeSandbox)
            with mock.patch.object(common.os, "open", side_effect=PermissionError("access denied")):
                with self.assertRaises(common.ToolError):
                    sandbox.run_code({"script": str(script)}, sandbox_cls=FakeSandbox)
        self.assertEqual(FakeSandbox.calls, [])

    def test_scripts_outside_the_script_roots_are_refused_without_naming_the_path(self):
        with tempfile.TemporaryDirectory() as host, tempfile.TemporaryDirectory() as root:
            script = Path(host, "secret.py")
            script.write_text("print('secret')\n")
            with mock.patch.dict(os.environ, {"ALPHASEEK_SCRIPT_ROOTS": root}):
                with self.assertRaises(common.ToolError) as caught:
                    common.script_source(str(script), [])
            self.assertNotIn(host, str(caught.exception))

    def test_by_default_the_repository_and_the_agent_workspace_are_script_roots(self):
        with (
            tempfile.TemporaryDirectory() as repo,
            tempfile.TemporaryDirectory() as home,
            tempfile.TemporaryDirectory() as other,
        ):
            proposed = Path(home, "workspace", "report", "x", "run", "proposals", "check.py")
            proposed.parent.mkdir(parents=True)
            proposed.write_text("print('ok')\n")
            outside = Path(other, "secret.py")
            outside.write_text("print('secret')\n")
            env = {"ALPHASEEK_ROOT": repo, "HERMES_HOME": home}
            with mock.patch.dict(os.environ, env):
                os.environ.pop("ALPHASEEK_SCRIPT_ROOTS", None)
                self.assertIn("print('ok')", common.script_source(str(proposed), []))
                with self.assertRaises(common.ToolError):
                    common.script_source(str(outside), [])
                # the keys and config of the home itself are not under the workspace
                with self.assertRaises(common.ToolError):
                    common.script_source(str(Path(home, "config.yaml")), [])

    def test_null_args_and_an_empty_code_beside_a_script_are_accepted(self):
        with tempfile.TemporaryDirectory() as host:
            script = Path(host, "valid.py")
            script.write_text("print('valid')\n")
            sandbox.run_code({"script": str(script), "args": None, "code": ""}, sandbox_cls=FakeSandbox)
            self.assertEqual(len(FakeSandbox.calls), 1)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "requires POSIX FIFO support")
    def test_script_loader_rejects_fifos_without_waiting_for_a_writer(self):
        with tempfile.TemporaryDirectory() as host:
            script = Path(host, "blocked.py")
            os.mkfifo(script)
            probe = (
                "import sys; sys.path.insert(0, sys.argv[1]); from flame import common\n"
                "try: common.script_source(sys.argv[2], [])\n"
                "except common.ToolError as exc: print(exc)\n"
                "else: raise AssertionError('accepted FIFO')\n"
            )
            result = subprocess.run(
                [sys.executable, "-c", probe, str(Path(__file__).resolve().parents[1]), str(script)],
                capture_output=True,
                text=True,
                timeout=5,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("regular file", result.stdout)

    def test_script_loader_rejects_directories_and_devices_and_closes_their_descriptors(self):
        with tempfile.TemporaryDirectory() as host:
            paths = [host]
            if os.name == "posix":
                paths.append(os.devnull)
            for path in paths:
                with (
                    self.subTest(path=path),
                    mock.patch.dict(os.environ, {"ALPHASEEK_SCRIPT_ROOTS": os.pathsep.join([host, "/dev"])}),
                ):
                    with mock.patch.object(common.os, "close", wraps=os.close) as close:
                        with self.assertRaisesRegex(common.ToolError, "regular file"):
                            common.script_source(path, [])
                    close.assert_called_once()

    def test_script_loader_allows_symlinks_to_regular_files(self):
        with tempfile.TemporaryDirectory() as host:
            script = Path(host, "source.py")
            script.write_text("print('symlink source')\n")
            link = Path(host, "link.py")
            link.symlink_to(script)
            with mock.patch.object(common.os, "close", wraps=os.close) as close:
                source = common.script_source(str(link), [])
            close.assert_called_once()
            self.assertIn("symlink source", source)

    def test_script_source_size_limit_checks_metadata_and_actual_read_and_preserves_boundary(self):
        with tempfile.TemporaryDirectory() as host:
            script = Path(host, "source.py")
            script.write_bytes(b"#1234567")
            with mock.patch.object(common, "MAX_SCRIPT_BYTES", 8):
                self.assertIn("#1234567", common.script_source(str(script), []))
                script.write_bytes(b"#12345678")
                with mock.patch.object(common.os, "close", wraps=os.close) as close:
                    with self.assertRaisesRegex(common.ToolError, "exceeds 8 bytes"):
                        common.script_source(str(script), [])
                close.assert_called_once()
                # A file may grow after fstat; simulate an earlier small metadata snapshot.
                fstat = os.fstat

                def old_size(descriptor):
                    fields = list(fstat(descriptor))
                    fields[6] = 0
                    return os.stat_result(fields)

                with mock.patch.object(common.os, "fstat", side_effect=old_size):
                    with mock.patch.object(common.os, "close", wraps=os.close) as close:
                        with self.assertRaisesRegex(common.ToolError, "exceeds 8 bytes"):
                            common.script_source(str(script), [])
                    close.assert_called_once()

    def test_script_loader_reports_invalid_utf8_and_closes_the_descriptor(self):
        with tempfile.TemporaryDirectory() as host:
            script = Path(host, "source.py")
            script.write_bytes(b"\xff")
            with mock.patch.object(common.os, "close", wraps=os.close) as close:
                with self.assertRaisesRegex(common.ToolError, "cannot read script"):
                    common.script_source(str(script), [])
            close.assert_called_once()

    def test_script_batches_require_one_to_64_valid_script_entries_and_exclude_inline_codes(self):
        with tempfile.TemporaryDirectory() as host:
            script = Path(host, "valid.py")
            script.write_text("print('valid')\n")
            entry = {"script": str(script)}
            for bad in (
                {"codes": ["a"], "scripts": [entry]},
                {"scripts": [entry], "language": "shell"},
                *(
                    {"scripts": entries}
                    for entries in (
                        [],
                        [entry] * 65,
                        "file.py",
                        [None],
                        ["file.py"],
                        [{}],
                        [{"script": "relative.py"}],
                        [{"script": str(script), "args": [1]}],
                    )
                ),
            ):
                with self.subTest(arguments=bad):
                    with self.assertRaises(common.ToolError):
                        session.run_codes(bad, open_session=FakeSession, state_of=no_such_session)
        self.assertEqual(FakeSession.calls, [])

    def test_run_code_rejects_missing_blank_and_non_string_source_before_opening_a_sandbox(self):
        for bad in (
            {},
            {"script": "some/file.py", "args": []},
            *({"code": value} for value in (None, "", " \n\t", 3, [])),
        ):
            with self.subTest(arguments=bad):
                with self.assertRaises(common.ToolError):
                    sandbox.run_code(bad, sandbox_cls=FakeSandbox)
        self.assertEqual(FakeSandbox.calls, [])
        self.assertEqual(FakeSandbox.boxes, {})

    def test_run_codes_requires_a_nonempty_list_of_at_most_64_nonblank_sources(self):
        for bad in (
            {},
            {"scripts": [{"script": "some/file.py"}]},
            *(
                {"codes": value}
                for value in (
                    None,
                    "print('x')",
                    ("x",),
                    {"x": "source"},
                    [],
                    ["x"] * 65,
                    [""],
                    [" \n"],
                    [None],
                    [1],
                    ["x", None],
                )
            ),
        ):
            with self.subTest(arguments=bad):
                with self.assertRaises(common.ToolError):
                    session.run_codes(bad, open_session=FakeSession, state_of=no_such_session)
        self.assertEqual(FakeSession.calls, [])
        self.assertIsNone(session._handle)

    def test_run_codes_accepts_the_maximum_number_of_sources(self):
        sources = [f"print({index})\n" for index in range(64)]
        out = json.loads(session.run_codes({"codes": sources}, open_session=FakeSession, state_of=no_such_session))
        self.assertEqual([result["stdout"] for result in out], sources)
        self.assertEqual(len(FakeSession.calls), 64)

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
            lambda: session.run_codes(
                {"codes": ["x"], "language": "ruby"}, open_session=FakeSession, state_of=no_such_session
            ),
            lambda: session.run_codes({"codes": []}, open_session=FakeSession, state_of=no_such_session),
            lambda: session.run_codes({"codes": ["x"] * 65}, open_session=FakeSession, state_of=no_such_session),
        ):
            with self.assertRaises(common.ToolError):
                call()


if __name__ == "__main__":
    unittest.main()
