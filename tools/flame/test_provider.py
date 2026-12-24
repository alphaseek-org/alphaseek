"""Check mounted workspace identity without Hermes or a Flame connection."""

import sys
import types
import unittest
from pathlib import PurePosixPath
from types import SimpleNamespace
from unittest import mock

from . import register
from . import workspace


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.created = []
        created = self.created

        class FakeProvider:
            def __init__(self, ctx):
                self.ctx = ctx

            def create_environment(self, **kwargs):
                environment = SimpleNamespace(cwd=kwargs["cwd"], cleanup=mock.Mock())
                created.append((kwargs, environment))
                return environment

        upstream = types.ModuleType("hermes_flamepy.provider")
        upstream.FlameProvider = FakeProvider
        self.modules = mock.patch.dict(sys.modules, {"hermes_flamepy.provider": upstream})
        self.modules.start()
        self.addCleanup(self.modules.stop)
        self.metadata = {
            "ALPHASEEK_RUN": "run-1",
            "ALPHASEEK_INTENT": "a-share",
            "ALPHASEEK_WORKSPACE_INTENT": "eval",
        }
        self.settings = mock.patch.object(workspace, "_setting", side_effect=lambda name: self.metadata.get(name, ""))
        self.settings.start()
        self.addCleanup(self.settings.stop)
        self.sync = mock.patch.object(workspace, "synchronize")
        self.synchronize = self.sync.start()
        self.addCleanup(self.sync.stop)

    def provider(self, profile="/profiles/eval", volumes=None):
        config = {"volumes": {"a7k-data": "/mnt/alphaseek"} if volumes is None else volumes}
        ctx = SimpleNamespace(
            state=SimpleNamespace(data_dir=profile),
            get_config=lambda name, default=None: config.get(name, default),
            register_terminal_environment_provider=mock.Mock(),
        )
        register(ctx)
        return ctx.register_terminal_environment_provider.call_args.args[0]

    def test_workspace_lives_below_mount_and_sync_uses_fixed_root(self):
        provider = self.provider()
        environment = provider.create_environment(cwd="/controller/workspace", timeout=60, task_id="task-1")
        cwd = PurePosixPath(environment.cwd)
        self.assertEqual(cwd.parent, PurePosixPath("/mnt/alphaseek/workspaces"))
        self.assertEqual(len(cwd.name), 64)
        self.assertTrue(all(character in "0123456789abcdef" for character in cwd.name))
        self.synchronize.assert_called_once_with(environment, remote_workspace=str(cwd))

    def test_same_profile_task_and_run_reconnect_to_same_workspace(self):
        first = self.provider().create_environment(cwd="/first", timeout=60, task_id="task-1")
        second = self.provider().create_environment(cwd="/different/controller/cwd", timeout=60, task_id="task-1")
        self.assertEqual(first.cwd, second.cwd)
        self.assertEqual(self.created[0][0]["task_id"], self.created[1][0]["task_id"])

    def test_tasks_runs_profiles_and_workflow_stages_have_isolated_workspaces(self):
        cases = [
            ("/profiles/eval", "task-1", "run-1", "a-share", "eval"),
            ("/profiles/eval", "task-2", "run-1", "a-share", "eval"),
            ("/profiles/eval", "task-1", "run-2", "a-share", "eval"),
            ("/profiles/oppo", "task-1", "run-1", "a-share", "eval"),
            ("/profiles/eval", "task-1", "run-1", "another-intent", "eval"),
            ("/profiles/eval", "task-1", "run-1", "a-share", "oppo"),
        ]
        paths = []
        for profile, task, run, intent, stage in cases:
            with self.subTest(profile=profile, task=task, run=run, intent=intent, stage=stage):
                self.metadata.update(ALPHASEEK_RUN=run, ALPHASEEK_INTENT=intent, ALPHASEEK_WORKSPACE_INTENT=stage)
                paths.append(self.provider(profile).create_environment(cwd="/controller", timeout=60, task_id=task).cwd)
        self.assertEqual(len(set(paths)), len(cases))
        upstream_tasks = [arguments["task_id"] for arguments, _environment in self.created]
        self.assertEqual(len(set(upstream_tasks)), len(cases))
        self.assertTrue(all(task.startswith("alphaseek-") for task in upstream_tasks))

    def test_model_variants_get_distinct_sandboxes_even_with_the_same_profile_and_task(self):
        self.metadata["A7K_VARIANT"] = "first-model"
        first = self.provider().create_environment(cwd="/controller", timeout=60, task_id="same-task")
        self.metadata["A7K_VARIANT"] = "second-model"
        second = self.provider().create_environment(cwd="/controller", timeout=60, task_id="same-task")
        self.assertNotEqual(first.cwd, second.cwd)
        self.assertNotEqual(self.created[0][0]["task_id"], self.created[1][0]["task_id"])

    def test_missing_mount_fails_before_opening_a_sandbox(self):
        for volumes in ({}, {"a7k-data": "/elsewhere"}, ["/mnt/alphaseek"]):
            with self.subTest(volumes=volumes):
                with self.assertRaisesRegex(ValueError, "/mnt/alphaseek"):
                    self.provider(volumes=volumes).create_environment(cwd="/controller", timeout=60)
        self.assertEqual(self.created, [])
        self.synchronize.assert_not_called()

    def test_synchronization_failure_cleans_up_opened_environment(self):
        self.synchronize.side_effect = RuntimeError("volume download failed")
        with self.assertRaisesRegex(RuntimeError, "volume download failed"):
            self.provider().create_environment(cwd="/controller", timeout=60)
        self.assertEqual(len(self.created), 1)
        self.created[0][1].cleanup.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
