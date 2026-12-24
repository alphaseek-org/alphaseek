"""Run the workspace transport scripts locally, without Hermes or Flame."""

import io
import os
import shlex
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from . import workspace as transfer


class LocalEnvironment:
    def __init__(self, directory):
        self.cwd = str(directory)
        self.cleaned = False
        self.snapshot = directory.parent / "shell-snapshot.sh"
        self.transfers = []

    def execute(self, command, *, timeout, stdin_data=None, cwd=None):
        if stdin_data is not None:
            raise AssertionError("workspace bytes must use the volume API")
        snapshot = shlex.quote(str(self.snapshot))
        wrapped = f"if [ -f {snapshot} ]; then . {snapshot}; fi\n"
        wrapped += "trap " + shlex.quote(f"export -p > {snapshot}") + " EXIT\n" + command
        result = subprocess.run(
            ["/bin/bash", "-c", wrapped], capture_output=True, text=True, input=stdin_data, timeout=timeout
        )
        return {"returncode": result.returncode, "output": result.stdout + result.stderr}

    def put_file(self, local_path, remote_path, *, overwrite=False):
        self.transfers.append(("put", remote_path))
        if not overwrite and Path(remote_path).exists():
            raise FileExistsError(remote_path)
        shutil.copyfile(local_path, remote_path)

    def get_file(self, remote_path, local_path, *, overwrite=False):
        self.transfers.append(("get", remote_path))
        if not overwrite and Path(local_path).exists():
            raise FileExistsError(local_path)
        shutil.copyfile(remote_path, local_path)

    def cleanup(self):
        self.cleaned = True
        shutil.rmtree(self._alphaseek_workspace)


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.home = self.tmp / "controller"
        self.workspace = self.home / "workspace"
        self.workspace.mkdir(parents=True)
        self.source = self.tmp / "source"
        self.source.mkdir()
        for name in ("a7k", "intents", "tools"):
            (self.source / name).mkdir()
            (self.workspace / name).symlink_to(self.source / name, target_is_directory=True)
        (self.source / "intents" / "goal.md").write_text("research")
        (self.source / "tools" / "flame.md").write_text("backend docs")
        (self.source / "tools" / "secret.py").write_text("not an input")
        self.reports = self.workspace / "report"
        self.reports.mkdir()
        self.remote = self.tmp / "remote"
        self.environment = LocalEnvironment(self.remote)
        patch = mock.patch.dict(
            os.environ,
            {
                "HERMES_HOME": str(self.home),
                "ALPHASEEK_ROOT": str(self.tmp / "remote-repository"),
                "ALPHASEEK_RUN": "",
                "ALPHASEEK_INTENT": "",
            },
        )
        patch.start()
        self.addCleanup(patch.stop)

    def states(self):
        return [p.read_text().strip() for p in (self.home / "workspace-sync-state").iterdir()]

    def test_roundtrip_exports_changed_reports_before_upstream_destroys_workspace(self):
        (self.reports / "existing.md").write_text("original")
        (self.reports / "hermes.md").write_text("controller stdout")
        transfer.synchronize(self.environment)
        self.assertEqual((self.remote / "intents" / "goal.md").read_text(), "research")
        self.assertTrue((self.remote / "tools" / "flame.md").is_file())
        self.assertFalse((self.remote / "tools" / "secret.py").exists())
        self.assertEqual((self.remote / "report" / "hermes.md").read_text(), "controller stdout")
        self.assertEqual((self.tmp / "remote-repository" / "intents").resolve(), self.remote / "intents")
        # Another stage changed an input since this environment opened; an
        # unchanged old copy from the sandbox must not overwrite its result.
        (self.reports / "existing.md").write_text("new from another stage")
        (self.remote / "report" / "hermes.md").write_text("do not overwrite stdout")
        output = self.remote / "report" / "demo" / "run" / "proposals" / "intents" / "new.md"
        output.parent.mkdir(parents=True)
        output.write_text("proposal")
        self.environment.cwd = "/changed/by/terminal"
        self.environment.cleanup()
        self.assertTrue(self.environment.cleaned)
        self.assertFalse(self.remote.exists())
        self.assertEqual((self.reports / "demo/run/proposals/intents/new.md").read_text(), "proposal")
        self.assertEqual((self.reports / "existing.md").read_text(), "new from another stage")
        self.assertEqual((self.reports / "hermes.md").read_text(), "controller stdout")
        self.assertEqual(self.states(), ["ok"])
        self.environment.cleanup()  # cleanup remains idempotent

    def test_only_run_metadata_is_seeded_into_the_persistent_remote_shell(self):
        metadata = {
            "ALPHASEEK_RUN": "round-1'quoted",
            "ALPHASEEK_INTENT": "demo",
            "ALPHASEEK_WORKSPACE_INTENT": "eval",
        }
        with mock.patch.dict(os.environ, metadata):
            transfer.synchronize(self.environment)
        result = self.environment.execute(
            'printf "%s\\n%s\\n%s" "$ALPHASEEK_RUN" "$ALPHASEEK_INTENT" "$ALPHASEEK_WORKSPACE_INTENT"',
            timeout=5,
        )
        self.assertEqual(result["returncode"], 0)
        self.assertEqual(result["output"], "round-1'quoted\ndemo\neval")
        self.environment.cleanup()

    def test_native_volume_roundtrip_preserves_binary_data_and_discards_archives(self):
        contents = bytes(range(256)) * 400
        (self.source / "intents" / "input.bin").write_bytes(contents)
        transfer.synchronize(self.environment)
        self.assertEqual((self.remote / "intents" / "input.bin").read_bytes(), contents)
        (self.remote / "report").mkdir()
        (self.remote / "report" / "output.bin").write_bytes(contents[::-1])
        self.environment.execute("true", timeout=5)
        self.assertEqual((self.reports / "output.bin").read_bytes(), contents[::-1])
        self.assertEqual([kind for kind, _ in self.environment.transfers], ["put", "get"])
        self.assertEqual(list(self.remote.glob(".alphaseek-*.tar.gz")), [])
        self.environment.cleanup()

    def test_native_cache_never_reuses_a_transfer_path_with_stale_file_contents(self):
        cached = {}
        downloaded = []
        original_put = self.environment.put_file
        original_get = self.environment.get_file

        def put(local, remote, **kwargs):
            original_put(local, remote, **kwargs)
            cached[remote] = Path(local).read_bytes()

        def get(remote, local, **kwargs):
            downloaded.append(remote)
            if remote in cached:
                Path(local).write_bytes(cached[remote])
            else:
                original_get(remote, local, **kwargs)
                cached[remote] = Path(local).read_bytes()

        with mock.patch.object(self.environment, "put_file", side_effect=put):
            with mock.patch.object(self.environment, "get_file", side_effect=get):
                transfer.synchronize(self.environment)
                report = self.remote / "report" / "result.md"
                report.parent.mkdir(parents=True, exist_ok=True)
                report.write_text("first version")
                self.environment.execute("true", timeout=5)
                self.assertEqual((self.reports / "result.md").read_text(), "first version")
                report.write_text("second version")
                self.environment.execute("true", timeout=5)
                self.assertEqual((self.reports / "result.md").read_text(), "second version")
                self.environment.cleanup()
        self.assertEqual(len(downloaded), len(set(downloaded)))
        self.assertTrue(all(".alphaseek-reports-" in path for path in downloaded))

    def test_argo_report_root_symlink_exports_to_the_persistent_target(self):
        persistent = self.tmp / "persistent-reports"
        self.reports.rename(persistent)
        self.reports.symlink_to(persistent, target_is_directory=True)
        (persistent / "existing.md").write_text("prior stage")
        transfer.synchronize(self.environment)
        self.assertEqual((self.remote / "report/existing.md").read_text(), "prior stage")
        output = self.remote / "report" / "result.md"
        output.write_text("new stage")
        self.environment.execute("true", timeout=5)
        self.assertEqual((persistent / "result.md").read_text(), "new stage")
        self.environment.cleanup()

    def test_upload_failure_is_recorded(self):
        with mock.patch.object(self.environment, "put_file", side_effect=OSError("volume unavailable")):
            with self.assertRaisesRegex(OSError, "volume unavailable"):
                transfer.synchronize(self.environment)
        self.assertEqual(self.states(), ["failed: volume unavailable"])

    def test_download_failure_is_recorded_and_upstream_cleanup_still_runs(self):
        transfer.synchronize(self.environment)
        with mock.patch.object(self.environment, "get_file", side_effect=OSError("volume unavailable")):
            with self.assertRaisesRegex(OSError, "volume unavailable"):
                self.environment.cleanup()
        self.assertTrue(self.environment.cleaned)
        self.assertEqual(self.states(), ["failed: volume unavailable"])

    def test_incorrect_download_size_is_rejected_before_any_report_is_restored(self):
        transfer.synchronize(self.environment)
        (self.remote / "report").mkdir()
        (self.remote / "report" / "new.md").write_text("new")
        download = self.environment.get_file

        def incomplete(remote_path, local_path, **kwargs):
            download(remote_path, local_path, **kwargs)
            with Path(local_path).open("ab") as stream:
                stream.write(b"unexpected")

        with mock.patch.object(self.environment, "get_file", side_effect=incomplete):
            with self.assertRaisesRegex(ValueError, "incomplete report transfer"):
                self.environment.execute("true", timeout=5)
        self.assertFalse((self.reports / "new.md").exists())
        self.assertEqual(self.states(), ["failed: incomplete report transfer"])

    def test_export_larger_than_limit_is_rejected_before_download(self):
        transfer.synchronize(self.environment)
        call = transfer._call

        def oversized(environment, action, *args):
            return str(transfer.MAX_BYTES + 1) if action == "export" else call(environment, action, *args)

        with mock.patch.object(transfer, "_call", side_effect=oversized):
            with mock.patch.object(self.environment, "get_file") as download:
                with self.assertRaisesRegex(ValueError, "exceeds transfer limit"):
                    self.environment.execute("true", timeout=5)
                download.assert_not_called()
        self.assertEqual(self.states(), ["failed: report archive exceeds transfer limit"])

    def test_gateway_owned_execute_flushes_reports_before_returning(self):
        transfer.synchronize(self.environment)
        result = self.environment.execute(
            'mkdir -p "'
            + str(self.remote / "report")
            + '"; printf done > "'
            + str(self.remote / "report/result.md")
            + '"',
            timeout=5,
        )
        self.assertEqual(result["returncode"], 0)
        self.assertEqual((self.reports / "result.md").read_text(), "done")
        self.assertFalse(self.environment.cleaned)
        self.assertEqual(self.states(), ["ok"])
        # Subsequent read-only operations do not overwrite a newer host update.
        (self.reports / "result.md").write_text("other stage")
        self.environment.execute("true", timeout=5)
        self.assertEqual((self.reports / "result.md").read_text(), "other stage")
        self.environment.cleanup()

    def test_nonzero_command_still_exports_its_partial_outputs(self):
        transfer.synchronize(self.environment)
        result = self.environment.execute(
            'mkdir -p "'
            + str(self.remote / "report")
            + '"; printf partial > "'
            + str(self.remote / "report/partial.md")
            + '"; exit 3',
            timeout=5,
        )
        self.assertEqual(result["returncode"], 3)
        self.assertEqual((self.reports / "partial.md").read_text(), "partial")
        self.environment.cleanup()

    def test_cleanup_failure_is_recorded_and_upstream_cleanup_still_runs(self):
        transfer.synchronize(self.environment)
        (self.remote / "report").mkdir()
        (self.remote / "report" / "link").symlink_to("/etc/passwd")
        with self.assertRaisesRegex(RuntimeError, "non-regular"):
            self.environment.cleanup()
        self.assertTrue(self.environment.cleaned)
        self.assertTrue(self.states()[0].startswith("failed:"))

    def test_current_run_is_uploaded_without_unrelated_history(self):
        for run in ("old", "current"):
            folder = self.reports / "demo" / run
            folder.mkdir(parents=True)
            (folder / "report.md").write_text(run)
        with mock.patch.dict(os.environ, {"ALPHASEEK_RUN": "current", "ALPHASEEK_INTENT": "demo"}):
            transfer.synchronize(self.environment)
        self.assertTrue((self.remote / "report/demo/current/report.md").exists())
        self.assertFalse((self.remote / "report/demo/old").exists())
        self.environment.cleanup()

    def test_nested_input_symlinks_are_rejected(self):
        (self.source / "intents" / "link").symlink_to("/etc/passwd")
        with self.assertRaisesRegex(ValueError, "symlink"):
            transfer._inputs(self.workspace)

    def test_archive_escape_and_links_are_rejected_before_any_output_is_written(self):
        for name, kind in (("../escape", tarfile.REGTYPE), ("/absolute", tarfile.REGTYPE), ("link", tarfile.SYMTYPE)):
            with self.subTest(name=name):
                data = io.BytesIO()
                with tarfile.open(fileobj=data, mode="w:gz") as archive:
                    okay = tarfile.TarInfo("okay")
                    okay.size = 3
                    archive.addfile(okay, io.BytesIO(b"yes"))
                    bad = tarfile.TarInfo(name)
                    bad.type = kind
                    bad.linkname = "/etc/passwd"
                    archive.addfile(bad)
                with self.assertRaisesRegex(ValueError, "unsafe"):
                    transfer._restore(data.getvalue(), self.reports)
                self.assertFalse((self.reports / "okay").exists())

    def test_local_output_symlink_is_rejected(self):
        (self.reports / "unsafe").symlink_to(self.tmp / "outside", target_is_directory=True)
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode="w:gz") as archive:
            member = tarfile.TarInfo("unsafe/file")
            archive.addfile(member)
        with self.assertRaisesRegex(ValueError, "symlink"):
            transfer._restore(data.getvalue(), self.reports)
