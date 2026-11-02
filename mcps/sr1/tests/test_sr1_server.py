"""No Flame, GPU, or Hugging Face needed. From this directory:

    python3 -m unittest discover -s tests -v

The HTTP test also needs `mcp<2`, `httpx`, and `starlette`, and is skipped without them.
"""

import asyncio
import json
import os
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import calls  # noqa: E402
import common  # noqa: E402
import metrics  # noqa: E402

common.use_src()

import data  # noqa: E402
import deep  # noqa: E402
import flame  # noqa: E402
import jobs as jobs_module  # noqa: E402
import server  # noqa: E402
import training  # noqa: E402


class Future:
    def __init__(self, value=None, error=None):
        self.value, self.error = value, error

    def get(self):
        if self.error:
            raise self.error
        return self.value


def trajectory(prompt_id, reward):
    return {
        "prompt_id": prompt_id,
        "reward": reward,
        "turns": 1,
        "searches": 1,
        "mask": [1, 1],
        "answer": "x",
        "ids": [1, 2, 3],
        "prompt_len": 1,
        "text": "reasoning",
    }


class FakeRollout:
    def __init__(self, model, passages):
        self.model, self.passages, self.closed, self.calls = model, passages, False, []

    def generate(self, items, weights, version, n, max_turns, temperature):
        self.calls.append((weights, version, n))
        return Future([trajectory(item["id"], float(i % 2)) for item in items for i in range(n)])


class FakeTrainer:
    def __init__(self, replicas, fail_export=False, on_update=None):
        self.replicas, self.fail_export, self.on_update = replicas, fail_export, on_update
        self.closed, self.joined, self.exports = False, 0, []

    def join(self, members, count, port):
        self.joined += 1
        return Future({"rank": 0})

    def update(self, batch_ref, total_tokens):
        if self.on_update:
            self.on_update()
        return Future({"loss": 0.1, "kl": 0.0})

    def export(self, version):
        if self.fail_export:
            return Future(error=RuntimeError("export failed with hf_abcdefgh1234"))
        self.exports.append(version)
        return Future({"parts": version, "shards": [], "prefix": "p"})

    def publish(self, repo, token, private):
        self.token_seen = token
        return Future({"repo": repo, "private": private, "base_model": "b"})


class FakeCluster:
    def __init__(self, **trainer_options):
        self.trainer_options, self.rollouts, self.trainers, self.registered = trainer_options, [], [], 0

    def rollout(self, model, passages, web=None):
        instance = FakeRollout(model, passages)
        instance.web = web
        self.rollouts.append(instance)
        return instance

    def trainer(self, model, lr, kl, run):
        instance = FakeTrainer(2, **self.trainer_options)
        self.trainers.append(instance)
        return instance

    def get(self, futures):
        return [f.get() for f in futures]

    def put(self, value):
        return "ref"

    def shared_ref(self):
        return {"endpoint": "e", "key": "k", "version": 0}

    def register_checkpoint_app(self):
        self.registered += 1

    def close_instance(self, instance):
        instance.closed = True


class StateDirCase(unittest.TestCase):
    def setUp(self):
        self.state = tempfile.TemporaryDirectory()
        env = {"ALPHASEEK_STATE_DIR": self.state.name, "ALPHASEEK_HF_NAMESPACE": "acme", "HF_TOKEN": "hf_secretsecret"}
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.state.cleanup)


def fake_questions(*_):
    rows = [{"id": f"q{i}", "question": "?", "answers": ["a"]} for i in range(8)]
    return rows, rows[:4], ["passage"]


def make_job(cluster, folder, **overrides):
    options = dict(
        job_id="sr1-x",
        repo="acme/m",
        base_model="a/b",
        steps=2,
        prompts_per_step=4,
        group_size=2,
        trainers=2,
        hf_token="hf_secretsecret",
    )
    options.update(overrides)
    return training.TrainingJob(cluster, folder, **options)


class TrainingTests(StateDirCase):
    def setUp(self):
        super().setUp()
        self.folder = Path(self.state.name) / "job"
        self.folder.mkdir()
        patcher = mock.patch.object(data, "load_hotpotqa", fake_questions)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_full_run_trains_publishes_and_closes_its_sessions(self):
        cluster = FakeCluster()
        job = make_job(cluster, self.folder)
        job._run()
        self.assertEqual((job.state, job.error), ("published", None))
        trainer, rollout = cluster.trainers[0], cluster.rollouts[0]
        self.assertEqual((trainer.joined, sorted(set(trainer.exports))), (2, [1, 2]))
        self.assertTrue(trainer.closed and rollout.closed)
        self.assertEqual(trainer.token_seen, "hf_secretsecret")
        out = self.folder / "out"
        self.assertEqual(json.loads((out / "published.json").read_text())["repo"], "acme/m")
        self.assertEqual(json.loads((out / "checkpoint.json").read_text())["version"], 2)
        self.assertEqual(len((out / "metrics.jsonl").read_text().splitlines()), 4)  # base, 2 steps, final
        self.assertEqual(json.loads((self.folder / "result.json").read_text())["state"], "published")
        self.assertEqual(rollout.calls[-1][1], 2)  # the last rollouts used the newest weights version

    def test_cancel_stops_the_run_and_closes_its_sessions(self):
        cluster = FakeCluster()
        job = make_job(cluster, self.folder, steps=50)
        cluster.trainer_options["on_update"] = job.cancel
        job._run()
        self.assertEqual(job.state, "stopped")
        self.assertTrue(cluster.trainers[0].closed and cluster.rollouts[0].closed)
        self.assertFalse((self.folder / "out" / "published.json").exists())

    def test_failures_are_reported_without_leaking_the_token(self):
        cluster = FakeCluster(fail_export=True)
        job = make_job(cluster, self.folder)
        with mock.patch("builtins.print"):
            job._run()
        self.assertEqual(job.state, "failed")
        self.assertNotIn("hf_abcdefgh1234", job.error)
        self.assertTrue(cluster.trainers[0].closed)


class JobsTests(StateDirCase):
    def jobs(self, **kwargs):
        self.cluster = FakeCluster()
        return jobs_module.Jobs(lambda: self.cluster, **kwargs)

    def test_start_validation(self):
        registry = self.jobs(factory=mock.Mock())
        for args in ({}, {"name": "a/b"}, {"name": "x", "steps": 0}, {"name": "x", "base_model": "../m"}):
            with self.assertRaises(common.ToolError):
                registry.start(args)
        for key in ("HF_TOKEN", "ALPHASEEK_HF_NAMESPACE"):
            with mock.patch.dict(os.environ, {key: ""}), self.assertRaises(common.ToolError):
                registry.start({"name": "x"})

    def test_name_defaults_to_the_configured_model(self):
        registry = self.jobs(factory=lambda *args, **options: mock.Mock(running=False))
        with mock.patch.dict(os.environ, {"ALPHASEEK_HF_MODEL": "a7k-sr1"}):
            self.assertEqual(registry.start({})["repo"], "acme/a7k-sr1")
            self.assertEqual(registry.start({"name": "other"})["repo"], "acme/other")

    def test_start_status_stop_and_the_running_limit(self):
        started = threading.Event()
        release = threading.Event()

        class Held:
            def __init__(self, cluster, folder, **options):
                self.state, self.latest, self.published, self.error = "running", None, None, None
                self.thread = threading.Thread(target=lambda: (started.set(), release.wait(5)))
                self.cancelled = False

            @property
            def running(self):
                return self.thread.is_alive()

            def start(self):
                self.thread.start()

            def cancel(self):
                self.cancelled = True
                release.set()

        registry = self.jobs(factory=Held)
        out = registry.start({"name": "my-model"})
        self.assertEqual((out["repo"], out["state"]), ("acme/my-model", "running"))
        started.wait(5)
        self.assertEqual(registry.status(out["job_id"])["state"], "running")
        self.assertEqual(registry.status()["jobs"], [out["job_id"]])
        with self.assertRaises(common.ToolError):  # one job at a time by default
            registry.start({"name": "other"})
        self.assertEqual(registry.stop(out["job_id"])["state"], "stopping")
        release.wait(5)
        registry._jobs[out["job_id"]].thread.join(5)
        with self.assertRaises(common.ToolError):
            registry.stop(out["job_id"])

    def test_jobs_found_on_disk_after_a_restart(self):
        registry = self.jobs(factory=mock.Mock(return_value=mock.Mock(running=False)))
        job_id = registry.start({"name": "m"})["job_id"]
        fresh = self.jobs()
        died = fresh.status(job_id)
        self.assertEqual(died["state"], "failed")
        self.assertIn("restarted", died["error"])
        folder = fresh.folder(job_id)
        (folder / "result.json").write_text(json.dumps({"state": "published", "published": {"repo": "acme/m"}}))
        self.assertEqual(fresh.status(job_id)["published"]["repo"], "acme/m")
        with self.assertRaises(common.ToolError):
            fresh.checkpoint(job_id)
        (folder / "out").mkdir(exist_ok=True)
        (folder / "out" / "checkpoint.json").write_text(json.dumps({"model": "a/b", "version": 3, "ref": {}}))
        self.assertEqual(fresh.checkpoint(job_id)["version"], 3)
        for bad in ("../x", "nope"):
            with self.assertRaises(common.ToolError):
                fresh.status(bad)


CORPUS = {"dataset": "org/corpus", "config": None, "split": "train", "column": "text", "limit": 10}


class DeepSearchTests(unittest.TestCase):
    def pool(self, **kwargs):
        self.cluster = FakeCluster()
        return deep.DeepSearch(lambda: self.cluster, load=lambda corpus: ["p1", "p2"], **kwargs)

    def test_a_loaded_model_is_reused_and_a_search_never_carries_weights(self):
        async def scenario():
            pool = self.pool(limit=2)
            await pool.ask("a/model", CORPUS, "who", 4)
            await pool.ask("a/model", CORPUS, "why", 4)
            return pool.status()

        status = asyncio.run(scenario())
        self.assertEqual(len(self.cluster.rollouts), 1)
        # no weights and version 0 on every call: an executor keeps the model it loaded when it started
        self.assertEqual([call[:2] for call in self.cluster.rollouts[0].calls], [(None, 0), (None, 0)])
        self.assertEqual((status[0]["model"], status[0]["passages"]), ("a/model", 2))

    def test_every_question_goes_to_flame_at_once_with_no_queue_here(self):
        import threading

        gate, state, lock = threading.Event(), {"running": 0, "peak": 0}, threading.Lock()

        class Slow(Future):
            def get(self):
                with lock:
                    state["running"] += 1
                    state["peak"] = max(state["peak"], state["running"])
                gate.wait(5)
                with lock:
                    state["running"] -= 1
                return super().get()

        async def scenario():
            pool = self.pool()
            await pool.ask("a/model", CORPUS, "warm", 4)  # creates the instance
            self.cluster.rollouts[0].generate = lambda items, *a: Slow([trajectory(items[0]["id"], 1.0)])
            tasks = [asyncio.ensure_future(pool.ask("a/model", CORPUS, f"q{i}", 4)) for i in range(5)]
            await asyncio.sleep(0.3)
            in_flight = pool.status()[0]["in_flight"]
            gate.set()
            await asyncio.gather(*tasks)
            return in_flight, pool.status()[0]

        in_flight, status = asyncio.run(scenario())
        self.assertEqual(in_flight, 5)  # all five were handed to the session; scheduling them is Flame's job
        self.assertEqual(state["peak"], 5)
        self.assertEqual((status["in_flight"], status["busy"]), (0, False))

    def test_at_the_limit_a_new_model_is_refused_and_no_session_is_closed(self):
        async def scenario():
            pool = self.pool(limit=1)
            await pool.ask("a/model", CORPUS, "q", 4)
            with self.assertRaises(common.ToolError):
                await pool.ask("b/model", CORPUS, "q", 4)
            await pool.ask("a/model", CORPUS, "again", 4)
            return pool.status()

        status = asyncio.run(scenario())
        self.assertEqual([w["model"] for w in status], ["a/model"])
        self.assertEqual(len(self.cluster.rollouts), 1)
        self.assertFalse(self.cluster.rollouts[0].closed)

    def test_a_session_stays_open_until_shutdown(self):
        async def scenario():
            pool = self.pool()
            await pool.ask("a/model", CORPUS, "q", 4)
            await asyncio.sleep(0.3)
            before = pool.status()
            pool.close_all_sync()
            return before

        self.assertEqual(len(asyncio.run(scenario())), 1)
        self.assertTrue(all(r.closed for r in self.cluster.rollouts))

    def test_errors_become_tool_errors(self):
        async def scenario():
            pool = self.pool()
            await pool.ask("a/model", CORPUS, "q", 4)
            self.cluster.rollouts[0].generate = lambda *a: Future(error=RuntimeError("gpu lost hf_abcdefgh1234"))
            await pool.ask("a/model", CORPUS, "q", 4)

        with self.assertRaises(common.ToolError) as caught:
            asyncio.run(scenario())
        self.assertNotIn("hf_abcdefgh1234", str(caught.exception))


class WebSearchTests(unittest.TestCase):
    def fake_ddgs(self, behaviour):
        module = types.ModuleType("ddgs")
        calls = []

        class DDGS:
            def text(self, query, max_results=5):
                calls.append((query, max_results))
                return behaviour(len(calls))

        module.DDGS = DDGS
        return mock.patch.dict(sys.modules, {"ddgs": module}), calls

    def test_results_become_title_snippet_url_passages(self):
        import web

        rows = [
            {"title": "Paris", "href": "https://en.wikipedia.org/wiki/Paris", "body": "Capital of France"},
            {"title": "More", "href": "https://x.test", "body": "b"},
            {"title": "Extra", "href": "u", "body": "c"},
        ]
        patch, calls = self.fake_ddgs(lambda n: rows)
        with patch:
            out = web.WebIndex("ddg").search(["capital of France", "other"], top_k=2)
        self.assertEqual(
            out[0], ["Paris (https://en.wikipedia.org/wiki/Paris): Capital of France", "More (https://x.test): b"]
        )
        self.assertEqual([c[1] for c in calls], [2, 2])
        self.assertEqual(len(out), 2)

    def test_failures_retry_then_yield_no_passages_without_raising(self):
        import web

        def flaky(n):
            if n < 3:
                raise RuntimeError("rate limited")
            return [{"title": "T", "href": "h", "body": "b"}]

        slept = []
        patch, calls = self.fake_ddgs(flaky)
        with patch, mock.patch("builtins.print"):
            self.assertEqual(web.WebIndex("ddg", sleep=slept.append).search(["q"]), [["T (h): b"]])
            self.assertEqual(len(slept), 2)
            always_failing, _ = self.fake_ddgs(lambda n: (_ for _ in ()).throw(RuntimeError("down")))
        with always_failing, mock.patch("builtins.print"):
            self.assertEqual(web.WebIndex("ddg", sleep=lambda s: None).search(["q"]), [[]])
        with self.assertRaises(ValueError):
            web.WebIndex("nope")

    def test_search_tool_searches_the_web_with_the_published_model(self):
        pool = deep.DeepSearch(lambda: cluster, load=lambda c: self.fail("no corpus should load for web"))
        cluster = FakeCluster()
        text = (
            "<think>x</think><information>Doc 1: Paris (https://a.test/Paris_(city)): a\nDoc 2: B (https://b.test): b</information>"
            " and <information>Doc 1: Paris (https://a.test/Paris_(city)): a</information>"
        )
        original = FakeRollout.generate
        FakeRollout.generate = lambda self, *a: Future([{**trajectory("question", 1.0), "text": text}])
        self.addCleanup(lambda: setattr(FakeRollout, "generate", original))
        with (
            mock.patch.object(server, "deep", pool),
            mock.patch.dict(os.environ, {"ALPHASEEK_HF_NAMESPACE": "acme", "ALPHASEEK_HF_MODEL": "a7k-sr1"}),
        ):
            out = asyncio.run(server.search("who?"))
            models = pool.status()
        self.assertEqual(
            (out["retriever"], out["sources"]), ("web:ddg", ["https://a.test/Paris_(city)", "https://b.test"])
        )
        self.assertEqual((out["model"], cluster.rollouts[0].web), ("acme/a7k-sr1", "ddg"))
        self.assertEqual((models[0]["retriever"], models[0]["corpus"]), ("web:ddg", None))


class MetricsTests(unittest.TestCase):
    def test_a_call_is_counted_with_its_outcome_and_the_exposition_names_the_metrics(self):
        item = calls.entry("q", "m/x", 0.0, {"searches": 2, "answer": None})
        metrics.observe(item)
        text = metrics.exposition()[0].decode()
        self.assertIn('sr1_search_calls_total{complete="false",model="m/x",reason="no_answer"}', text)
        for name in ("sr1_search_queries_bucket", "sr1_search_duration_seconds_bucket", "sr1_loaded_models"):
            self.assertIn(name, text)


class CallLogTests(StateDirCase):
    def test_assess(self):
        self.assertEqual(calls.assess({"searches": 2, "answer": "x"}), (True, None))
        self.assertEqual(calls.assess({"searches": 0, "answer": None}), (False, "no_search"))
        self.assertEqual(calls.assess({"searches": 0, "answer": "from memory"}), (False, "no_search"))
        self.assertEqual(calls.assess({"searches": 1, "answer": None}), (False, "no_answer"))

    def test_entries_are_bounded_and_secrets_are_redacted(self):
        item = calls.entry(
            "q" * 900, "a/m", 0.0, {"searches": 1, "answer": "a" * 900, "sources": [f"u{i}" for i in range(30)]}
        )
        self.assertEqual((len(item["question"]), len(item["answer"]), len(item["sources"])), (500, 400, 10))
        failed = calls.entry("q", "a/m", 0.0, None, "boom hf_secretsecret")
        self.assertEqual((failed["complete"], failed["reason"]), (False, "error"))
        self.assertNotIn("hf_secretsecret", failed["error"])

    def test_calls_are_appended_one_json_line_each(self):
        calls.record(calls.entry("ok", "m", 0.0, {"searches": 1, "answer": "x"}))
        calls.record(calls.entry("lazy", "m", 0.0, {"searches": 0, "answer": None}))
        lines = [json.loads(line) for line in calls.log_path().read_text().splitlines()]
        self.assertEqual(
            [(i["question"], i["complete"], i["reason"]) for i in lines],
            [("ok", True, None), ("lazy", False, "no_search")],
        )

    def test_a_log_that_cannot_be_written_does_not_fail_the_search(self):
        with mock.patch.dict(os.environ, {"ALPHASEEK_STATE_DIR": "/proc/nope/x"}):
            calls.record(calls.entry("q", "m", 0.0, None, "e"))  # no exception

    def test_search_records_each_call_and_marks_it_complete_or_not(self):
        class Lazy:
            async def ask(self, *args):
                return {"answer": None, "searches": 0, "turns": 1, "reasoning": "from memory", "sources": []}

        with (
            mock.patch.object(server, "deep", Lazy()),
            mock.patch.dict(os.environ, {"ALPHASEEK_HF_NAMESPACE": "acme", "ALPHASEEK_HF_MODEL": "a7k-sr1"}),
        ):
            out = asyncio.run(server.search("what?"))
        self.assertEqual((out["complete"], out["reason"]), (False, "no_search"))
        self.assertEqual(len(calls.log_path().read_text().splitlines()), 1)
        text = metrics.exposition()[0].decode()
        self.assertIn('sr1_search_calls_total{complete="false",model="acme/a7k-sr1",reason="no_search"} 1.0', text)


class PublishedModelTests(unittest.TestCase):
    def test_it_needs_both_the_namespace_and_the_name(self):
        for env, expected in (
            ({"ALPHASEEK_HF_NAMESPACE": "acme", "ALPHASEEK_HF_MODEL": "a7k-sr1"}, "acme/a7k-sr1"),
            ({"ALPHASEEK_HF_NAMESPACE": "acme", "ALPHASEEK_HF_MODEL": ""}, None),
            ({"ALPHASEEK_HF_NAMESPACE": "", "ALPHASEEK_HF_MODEL": "a7k-sr1"}, None),
        ):
            with self.subTest(env=env), mock.patch.dict(os.environ, env):
                self.assertEqual(server.published_model(), expected)


class ClusterTests(unittest.TestCase):
    """The services are declared with the @service decorator from src/runtime.py."""

    MODULES = ("runtime", "rollout", "trainer")

    def setUp(self):
        for name in self.MODULES:  # re-import under each test's environment
            sys.modules.pop(name, None)
        self.addCleanup(lambda: [sys.modules.pop(name, None) for name in self.MODULES])

    def fake_app(self):
        calls = {}
        app = types.ModuleType("flamepy.app")

        class Definition:
            def __init__(self, options, cls):
                self.options, self.cls = options, cls

            def remote(self, *args, **kwargs):
                return {"options": self.options, "cls": self.cls.__name__, "args": args, "kwargs": kwargs}

        app.init = lambda name, python_version=None: calls.update(init=(name, python_version))
        app.service = lambda **options: lambda cls: Definition(options, cls)
        app.destroy = lambda: calls.update(destroyed=True)
        return app, calls

    def test_server_initializes_the_app_then_declares_the_services(self):
        app, calls = self.fake_app()
        env = {"ALPHASEEK_ROLLOUTS": "3", "ALPHASEEK_TRAINERS": "2", "HF_TOKEN": "hf_test"}
        with (
            mock.patch.dict(sys.modules, {"flamepy": types.ModuleType("flamepy"), "flamepy.app": app}),
            mock.patch.dict(os.environ, env),
            mock.patch.object(flame.os, "chdir") as chdir,
        ):
            cluster = flame.Cluster()
            rollout = cluster.rollout("a/b", ["p"])
            trainer = cluster.trainer("a/b", 1e-6, 0.001, "run1")
        self.assertEqual(calls["init"], (cluster.name, "3.12"))
        chdir.assert_called_once_with(common.ROOT)
        self.assertEqual(
            (rollout["cls"], rollout["options"]["warmup"], rollout["args"], rollout["kwargs"]),
            ("Rollout", 3, ("a/b", ["p"], cluster.name), {"web": None, "token": "hf_test"}),
        )
        self.assertEqual(
            (rollout["options"]["resreq"], trainer["options"]["resreq"]),
            ("cpu=8,mem=64g,gpu=1", "cpu=16,mem=128g,gpu=1"),
        )
        self.assertEqual(
            (trainer["cls"], trainer["options"]["batch_size"], trainer["kwargs"]),
            ("Trainer", 2, {"run": "run1", "token": "hf_test"}),
        )

    def test_an_executor_imports_plain_classes_and_never_initializes_an_app(self):
        with (
            mock.patch.dict(os.environ, {"FLAME_INSTANCE_ENDPOINT": "/tmp/x.sock"}),
            mock.patch.dict(sys.modules, {"flamepy": None, "flamepy.app": None}),
        ):  # importing flamepy would fail
            import rollout
            import runtime
            import trainer
        self.assertIsNone(runtime.app)
        self.assertFalse(hasattr(rollout.Rollout, "remote"))
        self.assertFalse(hasattr(trainer.Trainer, "remote"))

    def test_a_rollout_exports_its_token_before_the_model_loads(self):
        seen = {}

        class Engine:
            def __init__(self, model, search, gpu_memory_utilization=0.4):
                seen["token"] = os.environ.get("HF_TOKEN")

        engine = types.ModuleType("engine")
        engine.SearchEngine = Engine
        index = types.ModuleType("index")
        index.Bm25Index = lambda corpus: types.SimpleNamespace(search=None)
        with (
            mock.patch.dict(os.environ, {"FLAME_INSTANCE_ENDPOINT": "/tmp/x.sock"}),
            mock.patch.dict(sys.modules, {"flamepy": None, "flamepy.app": None, "engine": engine, "index": index}),
        ):
            import rollout

            os.environ.pop("HF_TOKEN", None)
            self.addCleanup(os.environ.pop, "HF_TOKEN", None)
            rollout.Rollout("a/private", ["p"], "app", token="hf_secret")
        self.assertEqual(seen["token"], "hf_secret")

    def test_application_name_follows_the_executor_code(self):
        self.assertRegex(flame.Cluster().name, r"^alphaseek-sr1-[0-9a-f]{10}$")
        self.assertEqual(flame.code_hash(), flame.code_hash())


class AuthTests(unittest.TestCase):
    def call(self, path, authorization=None, token="s3cret"):
        sent = []

        async def inner(scope, receive, send):
            await send({"type": "http.response.start", "status": 204, "headers": []})
            await send({"type": "http.response.body", "body": b""})

        async def send(message):
            sent.append(message)

        headers = [(b"authorization", authorization.encode())] if authorization else []
        asyncio.run(server.BearerAuth(inner, token)({"type": "http", "path": path, "headers": headers}, None, send))
        return sent[0]["status"]

    def test_bearer_token_required_except_healthz_and_metrics(self):
        self.assertEqual(self.call("/healthz"), 200)
        self.assertEqual(self.call("/metrics"), 200)
        self.assertEqual(self.call("/mcp"), 401)
        self.assertEqual(self.call("/mcp", "Bearer wrong"), 401)
        self.assertEqual(self.call("/mcp", "Basic s3cret"), 401)
        self.assertEqual(self.call("/mcp", "Bearer s3cret"), 204)

    def test_a_token_with_a_trailing_newline_still_matches(self):
        # a Secret created from a file usually ends in a newline
        self.assertEqual(self.call("/mcp", "Bearer s3cret", token="s3cret\n"), 204)

    def test_server_requires_a_token(self):
        with mock.patch.dict(os.environ, {}, clear=True), self.assertRaises(SystemExit):
            server.build_app()


class ToolTests(unittest.TestCase):
    def test_search_validation(self):
        for kwargs in (
            {"question": " "},
            {"question": "q", "max_turns": 99},
            {"question": "q", "model": "../x"},
        ):
            with self.assertRaises(common.ToolError):
                asyncio.run(server.search(**kwargs))
        with (
            mock.patch.dict(os.environ, {"ALPHASEEK_HF_NAMESPACE": "acme"}, clear=True),
            self.assertRaises(common.ToolError),
        ):
            asyncio.run(server.search("q"))  # no model configured

    def test_status_lists_jobs_and_search_models(self):
        with tempfile.TemporaryDirectory() as state, mock.patch.dict(os.environ, {"ALPHASEEK_STATE_DIR": state}):
            self.assertEqual(server.status(), {"jobs": [], "search_models": []})


class HttpTests(unittest.TestCase):
    def test_streamable_http_lists_the_tools_behind_auth(self):
        try:
            from starlette.testclient import TestClient
            import mcp  # noqa: F401
        except ImportError:
            self.skipTest("mcp, httpx, and starlette are not installed")
        with TestClient(server.build_app("tok")) as client:
            self.assertEqual(client.get("/healthz").status_code, 200)
            body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
            headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
            self.assertEqual(client.post("/mcp", json=body, headers=headers).status_code, 401)
            response = client.post("/mcp", json=body, headers={**headers, "Authorization": "Bearer tok"})
            names = sorted(tool["name"] for tool in response.json()["result"]["tools"])
        self.assertEqual(names, ["search", "status", "stop", "train"])


if __name__ == "__main__":
    unittest.main()
