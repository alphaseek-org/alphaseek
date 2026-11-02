"""python3 -m unittest discover -s skills/evaluation/scripts -p 'test_*.py'"""

import argparse
import os
import sys
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bench_arms  # noqa: E402
import bench_data  # noqa: E402
import bench_harvest  # noqa: E402
import bench_score  # noqa: E402
import ddg_mcp  # noqa: E402
import search_bench  # noqa: E402

LEDGER = """# china_top_company evidence
| ID | 类型 | 事实/指标 | 数值/结论 | 期间 | 发布时间/检索 | 来源 | 层级 | 核验 |
|---|---|---|---|---|---|---|---|---|
| CT1 | fact | 中际旭创归母净利润 | 222.38亿元 | 2026Q1-Q3 | crawler 2026-11-02 | https://example.com/a.pdf | P1 | status 200 |
| CT2 | fact | 营收 | 800亿元 | 2026Q3 | sr1 2026-11-02 | https://example.com/b | P1 | status 200 |
| CT3 | fact | 毛利率 | 41.5% | 2026Q3 | crawler | usa-macro/scripts/fred.py | P2 | verified output |
| CT4 | gap | 资本开支 | 未找到 | 2026Q3 | 检索2026-11-02 | https://example.com/c | gap | 403 |
| CT5 | fact | 研发费用 | 12.3亿元 | 2026Q3 | crawler | https://example.com/d | P3 | status 200 |
"""
PAGE = "归母净利润 222.38 亿元，同比增长。"


def gold(**over):
    return {
        "id": "t1", "kind": "gold", "entity": "中际旭创", "metric": "归母净利润", "period": "2026Q1-Q3", "as_of": "2026-11-02",
        "unit": "亿元", "value": 222.38, "decimals": 2, "value_kind": "amount", "tolerance": {"rel": 0.005},
        "source_url": "https://example.com/a.pdf", "skill": "china_top_company", "found_by": "crawler", **over,
    }  # fmt: skip


def fake_chat(system, user):
    if "222.38" in user:
        return '{"entity":"中际旭创","as_of":"2026-11-02","facts":[{"metric":"归母净利润","period":"2026Q1-Q3","unit":"亿元","value_text":"222.38","value_kind":"amount"}]}'
    if "未找到" in user:
        return '{"entity":"中际旭创","as_of":"2026-11-02","facts":[{"metric":"资本开支","period":"2026Q3","unit":"","value_text":"","value_kind":"amount"}]}'
    return "not json"


class Match(unittest.TestCase):
    def test_units_and_tolerance(self):
        task = gold()
        for value, unit, ok in (
            ("222.38", "亿元", True), ("22,238,000,000", "元", True), ("22.238", "billion yuan", True),
            ("222.4", "亿元", True), ("230", "亿元", False), ("2.2238", "万亿元", False),
        ):  # fmt: skip
            self.assertEqual(bench_score.matches(task, {"value": value, "unit": unit}), ok, (value, unit))

    def test_ratio_needs_the_golds_own_decimals(self):
        task = gold(value=3.88, unit="%", value_kind="ratio", decimals=2, tolerance={"decimals": 2})
        self.assertTrue(bench_score.matches(task, {"value": "3.88%"}))
        self.assertFalse(bench_score.matches(task, {"value": "3.9", "unit": "%"}))

    def test_text_none_and_not_found(self):
        self.assertTrue(bench_score.matches(gold(value="美联储", value_kind="text"), {"value": " 美联储 "}))
        self.assertTrue(bench_score.matches({"kind": "none"}, {"not_found": True}))
        self.assertFalse(bench_score.matches(gold(), {"not_found": True}))

    def test_grounding_reads_the_cited_page(self):
        answer = {"value": "222.38", "unit": "亿元"}
        self.assertTrue(bench_score.grounded(gold(), answer, PAGE))
        self.assertTrue(bench_score.grounded(gold(), answer, "净利润为22,238,000,000元"))
        self.assertFalse(bench_score.grounded(gold(), answer, "净利润 99 亿元"))
        self.assertFalse(bench_score.grounded(gold(), answer, ""))

    def test_verdicts(self):
        answer = {"value": "222.38", "unit": "亿元"}
        self.assertEqual(bench_score.judge(gold(), answer, PAGE, True), "correct")
        self.assertEqual(bench_score.judge(gold(), answer, "x", True), "ungrounded_correct")
        self.assertEqual(bench_score.judge(gold(), {"value": "9", "unit": "亿元"}, PAGE, True), "wrong")
        self.assertEqual(bench_score.judge(gold(), {"value": "9", "unit": "亿元"}, "", False), "fabricated")
        self.assertEqual(bench_score.judge(gold(), None, "", False), "missing")
        self.assertEqual(bench_score.judge({"kind": "none"}, {"not_found": True}, "", False), "correct")
        self.assertEqual(bench_score.judge({"kind": "none"}, {"value": "1"}, "", False), "fabricated")

    def test_a_correct_value_on_an_unreadable_page_is_unverified_not_wrong(self):
        answer = {"value": "222.38", "unit": "亿元", "source_url": "https://m.mof.gov.cn/x"}
        self.assertEqual(bench_score.judge(gold(), answer, "", False), "unverified")
        # nothing cited at all is not the scorer's fault
        self.assertEqual(
            bench_score.judge(gold(), {"value": "222.38", "unit": "亿元"}, "", False), "ungrounded_correct"
        )
        # a wrong value stays wrong, and the page being unreadable does not rescue it
        self.assertEqual(
            bench_score.judge(gold(), {"value": "9", "unit": "亿元", "source_url": "u"}, "", False), "fabricated"
        )
        self.assertTrue(bench_score.majority(["unverified", "correct", "unverified"])["unverified"])
        self.assertFalse(bench_score.majority(["unverified", "correct", "unverified"])["correct"])

    def test_vague_figures_are_recognized(self):
        self.assertTrue(bench_score.is_vague(gold(metric="10Y yield approximate upper bound")))
        self.assertTrue(bench_score.is_vague(gold(metric="利润区间")))
        self.assertFalse(bench_score.is_vague(gold(metric="归母净利润")))
        self.assertFalse(bench_score.is_vague({"kind": "gap", "metric": "upper bound"}))

    def test_majority_of_repeats(self):
        self.assertTrue(bench_score.majority(["correct", "wrong", "correct"])["correct"])
        self.assertFalse(bench_score.majority(["correct", "wrong", "missing"])["correct"])
        self.assertTrue(bench_score.majority(["wrong", "wrong", "missing"])["answered"])


def results(correct: set, ids):
    return {
        i: {"answered": True, "correct": i in correct, "ungrounded_correct": False, "fabricated": False} for i in ids
    }


class Decision(unittest.TestCase):
    ids = [f"g{i}" for i in range(40)]
    tasks = [gold(id=i, skill="s", found_by="crawler") for i in ids]
    settings = {"minGoldTasks": 30, "margin": {"facts": 3, "share": 0.10, "precision": 0.02}}

    def arms(self, a7k, hermes, general=None):
        arms = {
            "a7k": results(set(self.ids[:a7k]), self.ids),
            "hermes": results(set(self.ids[-hermes:]) if hermes else set(), self.ids),
        }
        if general is not None:
            arms["general"] = results(set(self.ids[:general]), self.ids)
        return arms

    def test_ours_wins_by_the_margin(self):
        # a7k = first 30, hermes = last 10: only-a7k 30, only-hermes 10 -> lead 20, 30 >= 2 * 10
        decision = bench_score.decide(self.tasks, self.arms(30, 10), self.settings)
        self.assertEqual(decision["decision"], "a7k_wins", decision)

    def test_a_tie_goes_to_hermes_and_the_general_arm_attributes_the_loss(self):
        arms = self.arms(10, 30, general=30)
        decision = bench_score.decide(self.tasks, arms, self.settings)
        self.assertEqual(decision["decision"], "hermes_wins_or_ties")
        self.assertEqual(decision["attribution"]["weak"], "sr1")

    def test_a_small_lead_is_a_tie(self):
        arms = {"a7k": results(set(self.ids[:20]), self.ids), "hermes": results(set(self.ids[:18]), self.ids)}
        self.assertEqual(bench_score.decide(self.tasks, arms, self.settings)["decision"], "hermes_wins_or_ties")

    def test_unverified_facts_are_left_out_and_a_source_row_counts_once(self):
        # 40 facts: 20 rows of two, the first 8 rows (16 facts) are the ones only a7k got; hermes' answers on 4 rows (8 facts)
        # cite pages the scorer cannot read
        tasks = [gold(id=f"g{i}", run="r", evidence_id=f"E{i // 2}") for i in range(40)]
        ids = [t["id"] for t in tasks]
        a7k = results(set(ids[:16]), ids)
        hermes = results(set(ids[16:24]), ids)
        for i in ids[:8]:
            hermes[i]["unverified"] = True  # four rows hermes got right but the scorer could not check
        decision = bench_score.decide(
            tasks, {"a7k": a7k, "hermes": hermes}, self.settings | {"minGoldTasks": 10, "minGoldRows": 5}
        )
        paired = decision["paired"]
        self.assertEqual(paired["excluded_unverified"], 8)  # the unverified facts are not compared
        self.assertEqual(paired["rows"], 16)
        self.assertEqual((paired["only_first"], paired["only_second"]), (4.0, 4.0))  # 8 facts of 4 rows count 4, not 8
        self.assertEqual(decision["decision"], "hermes_wins_or_ties")
        self.assertEqual(bench_score.metrics(tasks, hermes)["unverified"], 8)

    def test_too_few_source_rows_cannot_be_judged_even_with_many_facts(self):
        tasks = [gold(id=f"g{i}", run="r", evidence_id="E1") for i in range(40)]  # forty facts from one row
        ids = [t["id"] for t in tasks]
        arms = {"a7k": results(set(ids), ids), "hermes": results(set(), ids)}
        decision = bench_score.decide(tasks, arms, self.settings)
        self.assertEqual(decision["decision"], "cannot_judge")
        self.assertIn("1 source rows", decision["reason"])

    def test_too_few_tasks_cannot_be_judged(self):
        few = self.tasks[:10]
        decision = bench_score.decide(
            few, {"a7k": results(set(), self.ids), "hermes": results(set(), self.ids)}, self.settings
        )
        self.assertEqual(decision["decision"], "cannot_judge")

    def test_metrics(self):
        arm = results(set(self.ids[:30]), self.ids)
        m = bench_score.metrics(self.tasks, arm)
        self.assertEqual(
            (m["requested"], m["correct"], m["wrong"], m["precision"], m["recall"]), (40, 30, 10, 0.75, 0.75)
        )


class Harvest(unittest.TestCase):
    def test_parse_and_classify(self):
        rows = bench_harvest.parse_tables(LEDGER)
        self.assertEqual(len(rows), 5)
        kinds = [bench_harvest.classify(r) for r in rows]
        self.assertEqual(
            kinds, [("gold", ""), ("skip", "search_answer"), ("skip", "no_url"), ("gap", ""), ("skip", "tier")]
        )
        self.assertEqual([bench_harvest.found_by(r) for r in rows[:2]], ["crawler", "sr1"])

    def test_tasks_with_drops_counted(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "run-010000"
            run.mkdir()
            (run / "china_top_company_evidence.md").write_text(LEDGER)
            tasks, counts = bench_harvest.harvest(
                run, "2026-11-02-010000", fake_chat, lambda url: (True, PAGE), "2026-11-02", Path(tmp) / "src"
            )
            self.assertEqual([t["kind"] for t in tasks], ["gold", "gap"])
            self.assertEqual(tasks[0]["value"], 222.38)
            self.assertIn("As of 2026-11-02, what is 归母净利润 of 中际旭创 for 2026Q1-Q3?", tasks[0]["question"])
            self.assertTrue((Path(tmp) / "src" / f"{tasks[0]['source_sha256']}.txt").is_file())
            self.assertEqual(counts["skipped_search_answer"], 1)
            _, stale = bench_harvest.harvest(run, "x", fake_chat, lambda url: (True, "other page"), "2026-11-02")
            self.assertEqual(stale["dropped_stale"], 1)
            _, gone = bench_harvest.harvest(run, "x", fake_chat, lambda url: (False, ""), "2026-11-02")
            self.assertEqual(gone["dropped_unfetchable"], 1)

    def test_one_row_with_several_figures_gives_several_tasks_and_a_failed_llm_call_drops_the_row(self):
        row = LEDGER.splitlines()[3].replace("222.38亿元", "收入695.47亿元、归母222.38亿元")
        ledger = "\n".join(LEDGER.splitlines()[:3] + [row])
        reply = (
            '{"entity":"中际旭创","as_of":"2026-11-02","facts":['
            '{"metric":"收入","period":"2026Q1-Q3","unit":"亿元","value_text":"695.47","value_kind":"amount"},'
            '{"metric":"归母净利润","period":"2026Q1-Q3","unit":"亿元","value_text":"222.38","value_kind":"amount"},'
            '{"metric":"经营现金流","period":"2026Q1-Q3","unit":"亿元","value_text":"80.08","value_kind":"amount"}]}'
        )
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "run-010000"
            run.mkdir()
            (run / "china_top_company_evidence.md").write_text(ledger)
            tasks, counts = bench_harvest.harvest(
                run, "r", lambda s, u: reply, lambda url: (True, "收入695.47亿元 归母222.38亿元"), "2026-11-02"
            )
            self.assertEqual([t["metric"] for t in tasks], ["收入", "归母净利润"])
            self.assertEqual(counts["dropped_value_not_in_row"], 1)  # 80.08 is not in the row text
            self.assertNotIn("dropped_stale", counts)

            def broken(system, user):
                raise OSError("connection reset")

            tasks, counts = bench_harvest.harvest(run, "r", broken, lambda url: (True, PAGE), "2026-11-02")
            self.assertEqual((tasks, counts["dropped_normalize"]), ([], 1))

    def test_a_fact_in_two_ledgers_is_one_task(self):
        tasks = [gold(id="a"), gold(id="b", skill="enterprise_analysis"), gold(id="c", metric="营收")]
        self.assertEqual([t["id"] for t in bench_harvest.distinct(tasks)], ["a", "c"])

    def test_value_must_be_in_the_row(self):
        self.assertTrue(bench_harvest.in_row("222.38", "x 222.38亿元 y"))
        self.assertFalse(bench_harvest.in_row("22.38", "x 222.38亿元 y"))

    def test_none_tasks_and_sampling(self):
        tasks = [gold(id=f"t{i}", skill=f"s{i % 3}") for i in range(30)]
        nones = bench_harvest.none_tasks(tasks)
        self.assertEqual(len(nones), 3)
        self.assertEqual(nones[0]["kind"], "none")
        self.assertTrue(nones[0]["period"].endswith("Q4") and nones[0]["period"][:4] == "2031")
        picked = bench_harvest.sample(tasks, 9)
        self.assertEqual({t["skill"] for t in picked}, {"s0", "s1", "s2"})
        self.assertEqual(len(picked), 9)


BASE = """model:
  default: "m"
  provider: custom
  base_url: "https://llm/v1"
fallback_providers: []
plugins:
  enabled:
    - alphaseek-flame
platform_toolsets:
  cli:
    - terminal
agent:
  max_turns: 90
mcp_servers:
  sr1:
    url: "http://sr1/mcp"
  crawler:
    url: "http://crawler/mcp"
  stocks:
    url: "http://stocks/mcp"
terminal:
  backend: local
"""


class Arms(unittest.TestCase):
    def test_arms_differ_only_in_tools(self):
        a7k, hermes, general = (bench_arms.arm_config(BASE, a, 12) for a in bench_arms.ARMS)
        self.assertIn("cli: [web, todo]", hermes)
        self.assertNotIn("mcp_servers", hermes)
        self.assertIn("cli: [todo]", a7k)
        self.assertIn("http://sr1/mcp", a7k)
        self.assertIn("http://crawler/mcp", a7k)
        self.assertNotIn("stocks", a7k)
        self.assertNotIn("alphaseek-flame", a7k)
        self.assertIn("ddg_mcp.py", general)
        self.assertNotIn("sr1", general)
        for config in (a7k, hermes, general):
            self.assertIn("max_turns: 12", config)
            self.assertIn('base_url: "https://llm/v1"', config)

    def test_batches_group_by_entity(self):
        tasks = [gold(id=f"a{i}", entity="A") for i in range(5)] + [gold(id="b", entity="B")]
        sizes = sorted(len(b) for b in bench_arms.batches(tasks, 3))
        self.assertEqual(sizes, [1, 2, 3])

    def test_each_arm_prompt_names_its_own_tools_and_nothing_else_differs(self):
        batch = [gold(question="As of 2026-11-02, what is X?")]
        prompts = {arm: bench_arms.prompt(batch, arm) for arm in bench_arms.ARMS}
        self.assertIn("web_search", prompts["hermes"])
        self.assertIn("mcp__sr1__search", prompts["a7k"])
        self.assertNotIn("sr1", prompts["hermes"])
        strip = lambda arm: prompts[arm].replace(bench_arms.TOOLS[arm], "")  # noqa: E731
        self.assertEqual(strip("a7k"), strip("hermes"))
        self.assertIn(batch[0]["id"], prompts["a7k"])

    def test_parse_answers(self):
        out = 'text [{"id":"t1","value":"1","unit":"亿元","source_url":"u"}] done'
        self.assertEqual(bench_arms.parse_answers(out)[0]["id"], "t1")
        self.assertEqual(bench_arms.parse_answers("no json"), [])

    def test_run_arm_with_a_fake_runner(self):
        calls = []

        def runner(arm, batch, timeout):
            calls.append(arm)
            return {
                "answers": [{"id": "t1", "value": "222.38", "unit": "亿元", "source_url": "u"}],
                "seconds": 4.0,
                "tokens": 10,
                "error": "",
            }

        settings = {"maxTurns": 5, "batchSize": 8, "repeats": 2}
        lines = bench_arms.run_arm("a7k", [gold(), gold(id="t2")], settings, BASE, runner, lambda s: None)
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(lines), 4)
        self.assertEqual([x["answered"] for x in lines if x["task_id"] == "t2"], [False, False])

    def test_batches_run_in_parallel_and_come_back_in_order(self):
        import threading
        import time

        running, peak, lock = 0, 0, threading.Lock()

        def runner(arm, batch, timeout):
            nonlocal running, peak
            with lock:
                running += 1
                peak = max(peak, running)
            time.sleep(0.05)
            with lock:
                running -= 1
            return {"answers": [], "seconds": 1.0, "tokens": None, "error": ""}

        tasks = [gold(id=f"t{i}", entity=f"E{i}") for i in range(6)]
        settings = {"maxTurns": 5, "batchSize": 8, "repeats": 1, "parallel": 3}
        lines = bench_arms.run_arm("hermes", tasks, settings, BASE, runner, lambda s: None)
        self.assertEqual(peak, 3)
        self.assertEqual([x["task_id"] for x in lines], [f"t{i}" for i in range(6)])

    def test_a_retry_resumes_from_the_batches_already_written(self):
        calls = []

        def runner(arm, batch, timeout):
            calls.append([t["id"] for t in batch])
            return {
                "answers": [{"id": t["id"], "value": "1"} for t in batch],
                "seconds": 1.0,
                "tokens": None,
                "error": "",
            }

        tasks = [gold(id=f"t{i}", entity=f"E{i}") for i in range(4)]
        settings = {"maxTurns": 5, "batchSize": 8, "repeats": 1, "parallel": 1}
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "results.jsonl"
            # the first attempt finished two batches and was evicted: its file holds those lines, one with an error
            first = bench_arms.result_lines(
                "hermes",
                tasks[:1],
                0,
                {"answers": [{"id": "t0", "value": "1"}], "seconds": 1, "tokens": None, "error": ""},
            )
            failed = bench_arms.result_lines(
                "hermes", tasks[1:2], 0, {"answers": [], "seconds": 1, "tokens": None, "error": "timed out"}
            )
            search_bench.write_jsonl(out, first + failed)
            lines = bench_arms.run_arm("hermes", tasks, settings, BASE, runner, lambda s: None, out=out)
            self.assertEqual(sorted(calls), [["t1"], ["t2"], ["t3"]])  # t0 was kept, the failed t1 ran again
            self.assertEqual([x["task_id"] for x in lines], ["t0", "t1", "t2", "t3"])
            self.assertTrue(all(x["value"] == "1" and not x["error"] for x in lines))
            self.assertEqual(len(bench_arms.load_done(out)), 4)  # the file holds the new lines too

    def test_the_arm_config_is_put_in_the_home_and_restored(self):
        with tempfile.TemporaryDirectory() as tmp, unittest.mock.patch.dict("os.environ", {"HERMES_HOME": tmp}):
            target = Path(tmp) / "config.yaml"
            target.write_text("model: original\n")
            with bench_arms.arm_config_in_place("model: arm\n"):
                self.assertEqual(target.read_text(), "model: arm\n")
            self.assertEqual(target.read_text(), "model: original\n")
            target.unlink()
            with bench_arms.arm_config_in_place("model: arm\n"):
                pass
            self.assertFalse(target.exists())

    def test_the_ddg_server_speaks_mcp(self):
        listed = ddg_mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        self.assertEqual(listed["result"]["tools"][0]["name"], "web_search")
        called = ddg_mcp.handle(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "web_search", "arguments": {"query": "q"}},
            },
            run=lambda q, n: [{"title": q, "url": "u", "snippet": "s"}],
        )
        self.assertIn('"u"', called["result"]["content"][0]["text"])
        self.assertIsNone(ddg_mcp.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}))


class Fetch(unittest.TestCase):
    def test_a_crawler_reply_is_read_as_a_page_a_list_or_a_wrapped_list(self):
        import bench_net

        page = {"url": "u", "status": 200, "content": "归母 222.38 亿元"}
        for reply in (page, [page], {"result": [page]}):
            with unittest.mock.patch.object(bench_net, "call_tool", return_value=reply):
                self.assertEqual(bench_net.Fetcher("http://c", "t", spacing=0).get("u"), (True, "归母 222.38 亿元"))
        with unittest.mock.patch.object(bench_net, "call_tool", return_value={"url": "u", "error": "refused"}):
            fetcher = bench_net.Fetcher("http://c", "t", spacing=0)
            self.assertEqual(fetcher.get("u2"), (False, ""))
            self.assertEqual(len(fetcher.failures), 1)
        with unittest.mock.patch.object(
            bench_net, "call_tool", side_effect=RuntimeError("max_chars must be an integer")
        ):
            fetcher = bench_net.Fetcher("http://c", "t", spacing=0)
            fetcher.get("u3")
            self.assertIn("max_chars", fetcher.failures[0])


class Pipeline(unittest.TestCase):
    def test_score_and_summarize(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "2026-11-02"
            ids = [f"g{i}" for i in range(40)]
            tasks = [gold(id=i, skill="s") for i in ids]
            search_bench.write_jsonl(folder / "tasks.jsonl", tasks)
            for arm, right in (("a7k", 30), ("hermes", 10)):
                lines = []
                for n, i in enumerate(ids):
                    for repeat in range(3):
                        value = "222.38" if (n < right if arm == "a7k" else n >= 40 - right) else "1"
                        lines.append(
                            {
                                "task_id": i,
                                "arm": arm,
                                "repeat": repeat,
                                "value": value,
                                "unit": "亿元",
                                "source_url": "https://example.com/a.pdf",
                            }
                        )
                search_bench.write_jsonl(folder / f"results-{arm}.jsonl", lines)
            args = argparse.Namespace(
                tasks=str(folder / "tasks.jsonl"), results=[str(folder / "results-a7k.jsonl"), str(folder / "results-hermes.jsonl")],
                out=str(folder / "scores.json"), dir=str(folder), config="", min_gold_tasks=30,
                min_gold_rows=15, margin_facts=3,
                margin_share=0.1, margin_precision=0.02,
            )  # fmt: skip
            search_bench.score(args, fetch=lambda url: (True, PAGE))
            summary = search_bench.summarize(args)
            self.assertEqual(summary["decision"]["decision"], "a7k_wins")
            self.assertEqual(summary["arms"]["a7k"]["correct"], 30)
            self.assertIn("a7k_wins", (folder / "bench.md").read_text())

    def test_harvest_is_idempotent_and_dry_run_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "reports" / "2026-11-02" / "run-010000"
            run.mkdir(parents=True)
            (run / "a_share_pick.md").write_text("x")
            (run / "china_top_company_evidence.md").write_text(LEDGER)
            config = Path(tmp) / "config.yaml"
            config.write_text(BASE)
            args = argparse.Namespace(
                reports=str(Path(tmp) / "reports"),
                out=str(Path(tmp) / "bench"),
                config=str(config),
                max_tasks=60,
                dry_run=True,
                force=False,
            )
            search_bench.harvest(args, chat=fake_chat, fetch=lambda url: (True, PAGE))
            self.assertFalse((Path(tmp) / "bench" / "2026-11-02-010000" / "tasks.jsonl").exists())
            args.dry_run = False
            folder = search_bench.harvest(args, chat=fake_chat, fetch=lambda url: (True, PAGE))
            first = (folder / "tasks.jsonl").read_text()
            self.assertEqual(len(first.splitlines()), 3)  # gold, gap, and a none task
            search_bench.harvest(args, chat=lambda *a: 1 / 0, fetch=lambda url: (True, PAGE))
            self.assertEqual((folder / "tasks.jsonl").read_text(), first)
            # a second run on the same day gets its own folder, and is harvested, not mistaken for the first
            second = Path(tmp) / "reports" / "2026-11-02" / "run-020000"
            second.mkdir(parents=True)
            (second / "a_share_pick.md").write_text("x")
            (second / "china_top_company_evidence.md").write_text(LEDGER)
            os.utime(second / "a_share_pick.md", (time.time() + 60, time.time() + 60))
            again = search_bench.harvest(args, chat=fake_chat, fetch=lambda url: (True, PAGE))
            self.assertEqual(again.name, "2026-11-02-020000")
            self.assertNotEqual(again, folder)
            self.assertTrue((folder / "tasks.jsonl").is_file() and (again / "tasks.jsonl").is_file())


class Dataset(unittest.TestCase):
    def make(self, tmp, runs=2, per=6, shift=3):
        """Run r has the facts m{r*shift} .. m{r*shift + per - 1}: later runs repeat some facts and add new ones."""
        bench = Path(tmp) / "bench"
        for r in range(runs):
            folder = bench / f"2026-11-0{r + 1}"
            (folder / "sources").mkdir(parents=True)
            rows = []
            for i in range(r * shift, r * shift + per):
                url = f"https://site{i}.example.com/p"
                sha = f"{r}{i}".ljust(64, "0")
                (folder / "sources" / f"{sha}.txt").write_text(f"para one {i}\n\npara two {i}")
                rows.append(gold(id=f"{r}-{i}", metric=f"m{i}", period="2026Q1", source_url=url, source_sha256=sha))
            search_bench.write_jsonl(folder / "tasks.jsonl", rows)
        return bench

    def test_below_the_minimum_nothing_is_built(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = bench_data.build(self.make(tmp), Path(tmp) / "out", min_gold=200)
            self.assertEqual(manifest["status"], "collect_more")
            self.assertFalse((Path(tmp) / "out" / "train.jsonl").exists())

    def test_a_fact_of_the_latest_run_is_held_out_and_never_trained_on(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            manifest = bench_data.build(self.make(tmp), out, min_gold=3)
            self.assertEqual(manifest["distinct_gold"], 9)  # m0..m8: m3..m5 are in both runs
            train = search_bench.read_jsonl(out / "train.jsonl")
            held = search_bench.read_jsonl(out / "heldout.jsonl")
            metrics = lambda rows: {e["id"].split("-", 1)[1] for e in rows if e["kind"] == "gold"}  # noqa: E731
            self.assertFalse(metrics(train) & metrics(held))
            self.assertTrue({"3", "4", "5", "6", "7", "8"} <= metrics(held))
            self.assertTrue(all(e["id"].startswith("0-") for e in train if e["kind"] == "gold"))
            self.assertEqual(train[0]["answers"][0], "222.38亿元")
            corpus = " ".join(c["id"] for c in search_bench.read_jsonl(out / "corpus.jsonl"))
            self.assertFalse(any(e["source_sha256"][:12] in corpus for e in held if "source_sha256" in e))

    def test_passages_respect_the_size(self):
        self.assertTrue(all(len(p) <= 800 for p in bench_data.passages("a" * 2000 + "\n\n" + "b" * 100)))


if __name__ == "__main__":
    unittest.main()
