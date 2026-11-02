"""python3 -m unittest discover -s skills/evaluation/scripts -p 'test_*.py'"""

import json
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import eval_run  # noqa: E402

TABLE = "| 公司 | 输入 | 值 |\n|---|---|---|\n" + "".join(f"| c{i} | revenue | {i} |\n" for i in range(15))


def make_run(root: Path, status="complete", table=TABLE, sections=eval_run.SECTIONS, day="2026-11-02") -> Path:
    run = root / day / "run-010000"
    run.mkdir(parents=True)
    body = "\n".join(f"{h}\n" + (table if h == "### 核验表" else "x\n") for h in sections)
    for name in eval_run.REPORTS:
        (run / name).write_text(body if name == "a_share_pick.md" else "x")
        (run / name.replace(".md", "_handoff.md")).write_text(f"- status: {status}\n")
    return run


class Report(unittest.TestCase):
    def test_a_complete_run_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(Path(tmp))
            self.assertEqual(eval_run.newest_run(Path(tmp)), run)
            result = eval_run.report_checks(run)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["verification_rows"], 15)

    def test_incomplete_handoffs_missing_files_and_headings_are_listed(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(Path(tmp), status="incomplete", sections=eval_run.SECTIONS[:3])
            (run / "usa_macro.md").unlink()
            issues = eval_run.report_checks(run)["issues"]
        self.assertIn("missing usa_macro.md", issues)
        self.assertIn("china_macro_handoff.md: status incomplete", issues)
        self.assertIn("a_share_pick.md: no ### 决策表", issues)

    def test_too_few_verification_rows_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(Path(tmp), table="| a | b |\n|---|---|\n| 1 | 2 |\n")
            self.assertEqual(eval_run.report_checks(run)["verification_rows"], 1)
            self.assertFalse(eval_run.report_checks(run)["ok"])

    def test_no_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(eval_run.newest_run(Path(tmp)))


class RunTime(unittest.TestCase):
    HEADER = "**研究起止：** 2026-11-02T06:46:03Z 至 2026-11-02T07:05:20Z（19分17秒） ｜ **持有期：** 12个月"

    def test_the_minutes_and_the_share_of_the_runs_budget(self):
        got = eval_run.run_time(self.HEADER, 80)
        self.assertEqual(
            (got["start"], got["end"], got["minutes"], got["budget_minutes"]),
            ("2026-11-02T06:46:03Z", "2026-11-02T07:05:20Z", 19.3, 80),
        )
        self.assertEqual(got["budget_used"], 0.24)

    def test_a_report_without_a_stated_span_has_no_time(self):
        got = eval_run.run_time("nothing here", 80)
        self.assertEqual((got["minutes"], got["budget_used"]), (None, None))

    def test_the_budget_is_the_front_matter_of_the_run_intent_not_the_body(self):
        with tempfile.TemporaryDirectory() as tmp:
            intent = Path(tmp) / "intent.md"
            intent.write_text("---\nskills: [a]\nbudget_minutes: 80\n---\n\nbudget_minutes: 5\n")
            self.assertEqual(eval_run.budget_minutes(intent), 80)
            intent.write_text("---\nskills: [a]\n---\n")
            self.assertIsNone(eval_run.budget_minutes(intent))
            self.assertIsNone(eval_run.budget_minutes(Path(tmp) / "missing.md"))
            self.assertIsNone(eval_run.budget_minutes(None))

    def test_the_report_checks_carry_the_time_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(Path(tmp) / "a7k")
            (run / "a_share_pick.md").write_text(self.HEADER + "\n" + (run / "a_share_pick.md").read_text())
            intent = Path(tmp) / "intent.md"
            intent.write_text("---\nbudget_minutes: 80\n---\n")
            self.assertEqual(eval_run.report_checks(run, intent)["time"]["budget_minutes"], 80)


class Depth(unittest.TestCase):
    def test_the_counts_the_handoff_states(self):
        text = "status: incomplete\n- verified: 4\ntried: 9\nsearches: 31\npages_read: 12\n"
        self.assertEqual(
            eval_run.depth(text), {"verified": 4, "tried": 9, "searches": 31, "pages_read": 12, "evidence_rows": None}
        )

    def test_a_handoff_without_them_has_none(self):
        self.assertEqual(set(eval_run.depth("status: complete\n").values()), {None})


class Rates(unittest.TestCase):
    def test_shares_of_the_calls(self):
        self.assertEqual(
            eval_run.rates({"calls": 20, "no_search": 5, "no_answer": 1}),
            {"no_search_rate": 0.25, "no_answer_rate": 0.05},
        )

    def test_no_calls_is_zero_not_an_error(self):
        self.assertEqual(eval_run.rates({"calls": 0}), {"no_search_rate": 0.0, "no_answer_rate": 0.0})


EXPOSITION = """# HELP sr1_search_calls_total x
# TYPE sr1_search_calls_total counter
sr1_search_calls_total{complete="true",model="a/m",reason="none"} 7.0
sr1_search_calls_total{complete="false",model="a/m",reason="no_search"} 3.0
sr1_search_calls_total{complete="false",model="b/m",reason="no_search"} 2.0
sr1_search_calls_total{complete="false",model="a/m",reason="no_answer"} 1.0
sr1_search_calls_created{complete="true",model="a/m",reason="none"} 1.7e9
"""


class Metrics(unittest.TestCase):
    def test_counts_are_summed_over_models_and_created_series_are_ignored(self):
        self.assertEqual(
            eval_run.parse_calls(EXPOSITION), {"calls": 13, "complete": 7, "no_search": 5, "no_answer": 1, "error": 0}
        )

    def test_an_empty_exposition_is_zero(self):
        self.assertEqual(eval_run.parse_calls("# nothing\n")["calls"], 0)

    def test_the_window_is_the_difference_from_the_last_evaluation(self):
        before = {"calls": 10, "complete": 6, "no_search": 3, "no_answer": 1, "error": 0}
        now = {"calls": 25, "complete": 14, "no_search": 8, "no_answer": 3, "error": 0}
        self.assertEqual(
            eval_run.window(now, before), {"calls": 15, "complete": 8, "no_search": 5, "no_answer": 2, "error": 0}
        )

    def test_a_restart_or_a_first_evaluation_uses_the_current_counts(self):
        now = {"calls": 4, "complete": 2, "no_search": 2, "no_answer": 0, "error": 0}
        self.assertEqual(
            eval_run.window(now, {"calls": 10, "complete": 6, "no_search": 3, "no_answer": 1, "error": 0}), now
        )
        self.assertEqual(eval_run.window(now, None), now)


class Main(unittest.TestCase):
    def test_it_reads_metrics_keeps_the_state_and_writes_the_result(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                data = EXPOSITION.encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(Path(tmp) / "a7k")
            args = [
                "--reports",
                str(Path(tmp) / "a7k"),
                "--sr1-metrics-url",
                f"http://127.0.0.1:{server.server_port}/metrics",
                "--state",
                str(Path(tmp) / "state.json"),
                "--out",
                str(Path(tmp) / "eval.json"),
            ]
            self.assertEqual(eval_run.main(args), 0)
            first = json.loads((Path(tmp) / "eval.json").read_text())
            self.assertEqual(first["search"]["calls"], 13)
            self.assertEqual(first["rates"]["no_search_rate"], round(5 / 13, 4))  # 5 of 13 calls never searched
            self.assertEqual(first["report"]["run"], str(run))
            eval_run.main(args)  # the same run again: the same window, nothing consumed twice
            again = json.loads((Path(tmp) / "eval.json").read_text())
            self.assertEqual(again["search"], first["search"])
            newer = make_run(Path(tmp) / "a7k", day="2026-11-03")  # a new run: only the calls since the last one
            self.assertEqual(eval_run.newest_run(Path(tmp) / "a7k"), newer)
            eval_run.main(args)
            second = json.loads((Path(tmp) / "eval.json").read_text())
        self.assertEqual(second["search"]["calls"], 0)
        self.assertEqual(second["rates"]["no_search_rate"], 0.0)


if __name__ == "__main__":
    unittest.main()
