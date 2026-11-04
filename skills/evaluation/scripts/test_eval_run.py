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


LEDGER = (
    "| ID | Value and unit | Source | Excerpt | Says |\n|---|---|---|---|---|\n"
    "| A1 | 4.5% | https://stats.gov.cn/x | GDP grew 4.5% year on year in Q3 | Q3 growth |\n"
    "| A2 | 1,200 | https://sec.gov/y | capex was 1,200 million | capex |\n"
)


def make_run(
    root: Path, status="complete", table=TABLE, sections=eval_run.SECTIONS, day="2026-11-02", ledger=LEDGER
) -> Path:
    run = root / day / "run-010000"
    run.mkdir(parents=True)
    body = "\n".join(f"{h}\n" + (table if h == "### 核验表" else "x\n") for h in sections)
    if ledger is not None:
        (run / "a_share_pick_evidence.md").write_text(ledger)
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
        self.assertIn("a_share_pick.md: no ### 评分表", issues)

    def test_too_few_verification_rows_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(Path(tmp), table="| a | b |\n|---|---|\n| 1 | 2 |\n")
            self.assertEqual(eval_run.report_checks(run)["verification_rows"], 1)
            self.assertFalse(eval_run.report_checks(run)["ok"])

    def test_no_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(eval_run.newest_run(Path(tmp)))


class Content(unittest.TestCase):
    def test_a_ledger_with_excerpts_that_hold_the_values_passes(self):
        content = eval_run.ledger_content(LEDGER)
        self.assertEqual((content["public_rows"], content["with_excerpt"], content["with_says"]), (2, 2, 2))
        self.assertEqual((content["numeric_rows"], content["value_in_excerpt"]), (2, 2))
        self.assertEqual(eval_run.content_issues(content), [])

    def test_a_row_without_an_excerpt_is_listed(self):
        ledger = LEDGER + "| A3 | 7 | https://z.example/p | | a page |\n| A4 | 8 | https://z.example/q | - | a page |\n"
        content = eval_run.ledger_content(ledger)
        self.assertEqual(content["no_excerpt_ids"], ["A3", "A4"])
        issues = eval_run.content_issues(content)
        self.assertTrue(any("2 of 4 public rows have no excerpt (for example A3, A4)" in i for i in issues), issues)

    def test_an_excerpt_that_lacks_the_value_is_listed(self):
        ledger = LEDGER.replace("GDP grew 4.5% year on year in Q3", "GDP rose in the third quarter")
        content = eval_run.ledger_content(ledger)
        self.assertEqual(content["value_not_in_excerpt_ids"], ["A1"])
        self.assertTrue(any("value is not in the excerpt" in i for i in eval_run.content_issues(content)))

    def test_a_ledger_without_the_columns_cannot_be_checked(self):
        ledger = "| ID | Value and unit | Source |\n|---|---|---|\n| A1 | 4.5% | https://stats.gov.cn/x |\n"
        issues = eval_run.content_issues(eval_run.ledger_content(ledger))
        self.assertTrue(any("no Excerpt and Says columns" in i for i in issues), issues)

    def test_a_pipe_inside_the_excerpt_does_not_shift_the_columns(self):
        ledger = (
            "| ID | Value and unit | Source | Verification | Excerpt | Says |\n|---|---|---|---|---|---|\n"
            "| A1 | GDP 1071071, growth 4.6% | https://s.example/a | verified | GDP | 375367 | 1071071 | 4.5 | 4.6 | total |\n"
        )
        content = eval_run.ledger_content(ledger)
        self.assertEqual((content["with_excerpt"], content["value_in_excerpt"], content["with_says"]), (1, 1, 1))
        self.assertEqual(eval_run.ledger_rows(ledger)[1][0][4], "GDP | 375367 | 1071071 | 4.5 | 4.6")

    def test_an_escaped_pipe_stays_in_its_cell(self):
        ledger = (
            "| ID | Value and unit | Source | Excerpt | Says |\n|---|---|---|---|---|\n"
            "| A1 | 4.6% | https://s.example/a | a \\| 4.6 \\| b | growth |\n"
        )
        self.assertEqual(eval_run.ledger_rows(ledger)[1][0][3], "a | 4.6 | b")
        self.assertEqual(eval_run.ledger_content(ledger)["value_in_excerpt"], 1)

    def test_rows_the_run_marks_unverified_are_not_tested(self):
        ledger = (
            "| ID | Value and unit | Source | Verification | Excerpt | Says |\n|---|---|---|---|---|---|\n"
            "| A1 | 4.6% | https://s.example/a | verified | grew 4.6% | growth |\n"
            "| A2 | 7 | https://s.example/b | candidate | | a page |\n"
            "| A3 | 9 | https://s.example/c | unavailable | HTTPError: 403 | blocked |\n"
        )
        content = eval_run.ledger_content(ledger)
        self.assertEqual((content["public_rows"], content["unverified_public_rows"]), (1, 2))
        self.assertEqual(eval_run.content_issues(content), [])

    def test_a_figure_with_a_unit_matches_the_raw_number_in_the_excerpt(self):
        f = eval_run.figure_in_excerpt
        self.assertTrue(
            f("营收695.47亿元，归母净利222.38亿元", "营业收入（元）...69,547,057,722.09...22,237,939,006.75")
        )
        self.assertTrue(f("1.2 billion", "revenue was 1,200,000,000 in the quarter"))
        self.assertTrue(f("9,800万", "98000000"))
        self.assertFalse(f("695.47亿元", "营业收入...69,900,000,000"))  # not within the rounding of the last digit
        self.assertTrue(f("revenue 9.526bn CNY", "营业收入为95.26亿元"))  # one figure in two units
        self.assertTrue(f("Purchases of PPE $4.434bn", "Purchases ... ( 4,434 )"))  # a table in millions
        self.assertFalse(f("Purchases $4.434bn", "Purchases ... ( 4,543 )"))
        self.assertFalse(f("4.6%", "growth was 4.9%"))

    def test_a_mixed_fraction_matches_its_decimal(self):
        f = eval_run.figure_in_excerpt
        self.assertTrue(f("目标利率区间3.75%-4.00%", "maintain the target range at 3-3/4 to 4 percent"))
        self.assertTrue(f("3.75", "3 3/4"))
        self.assertFalse(f("3.75", "3-1/2"))

    def test_the_old_textual_match_still_holds(self):
        self.assertTrue(eval_run.figure_in_excerpt("4.5%", "GDP grew 4.5% in Q3"))
        self.assertTrue(eval_run.figure_in_excerpt("1,200", "capex was 1200 million"))

    def test_cache_rows_are_not_public_rows(self):
        ledger = LEDGER + "| A3 | 500 | mcp__stocks__status | | cache |\n"
        self.assertEqual(eval_run.ledger_content(ledger)["public_rows"], 2)

    def test_every_ledger_of_the_run_counts_and_ids_name_their_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(Path(tmp))
            (run / "china_macro_evidence.md").write_text(
                "| ID | Value and unit | Source | Excerpt | Says |\n|---|---|---|---|---|\n"
                "| M1 | 4.6% | https://s.example/a | grew 4.6% | growth |\n"
                "| M2 | 7 | https://s.example/b | | page |\n"
            )
            (run / "usa_macro_evidence.md").write_text("See a_share_pick_evidence.md. No separate rows.\n")
            content = eval_run.run_ledgers_content(run)
        self.assertEqual((content["public_rows"], content["with_excerpt"]), (4, 3))
        self.assertEqual(content["no_excerpt_ids"], ["china_macro:M2"])
        self.assertEqual(content["ledgers"], ["a_share_pick_evidence.md", "china_macro_evidence.md"])

    def test_the_run_checks_carry_the_content_and_flag_a_missing_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(Path(tmp), ledger=None)
            result = eval_run.report_checks(run)
        self.assertIn("missing a_share_pick_evidence.md", result["issues"])
        self.assertIsNone(result["content"])


class HandoffFormats(unittest.TestCase):
    def test_the_status_is_a_status_line_or_the_first_word_of_the_handoff(self):
        for text, want in (
            ("status: complete\nverified: 5\n", "complete"),
            ("- status: incomplete; counts verified=4\n", "incomplete"),
            ("complete evidence_rows=20 checked_rows=20\n", "complete"),
            ("\nFailed: the screen could not run\n", "failed"),
            ("OK — the report was written\n", None),
            ("", None),
        ):
            self.assertEqual(eval_run.handoff_status(text), want, text)

    def test_a_handoff_that_starts_with_the_status_word_has_a_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(Path(tmp))
            (run / "usa_top_company_handoff.md").write_text("complete evidence_rows=20\n")
            (run / "china_macro_handoff.md").write_text("OK — written\n")
            issues = eval_run.report_checks(run)["issues"]
        self.assertIn("china_macro_handoff.md: no status line", issues)
        self.assertNotIn("usa_top_company_handoff.md: no status line", issues)

    def test_a_local_time_span_with_a_dash_gives_the_minutes(self):
        for text, start, end, minutes in (
            ("**研究时段：** 2026-11-04 10:08:18—10:33:08（北京时间）", "2026-11-04 10:08", "2026-11-04 10:33", 25.0),
            ("研究时段 2026-11-03 19:27—19:41（Asia/Shanghai）", "2026-11-03 19:27", "2026-11-03 19:41", 14.0),
            ("2026-11-03 23:50 至 2026-11-04 00:10", "2026-11-03 23:50", "2026-11-04 00:10", 20.0),
            ("2026-11-03 23:50-00:10", "2026-11-03 23:50", "2026-11-04 00:10", 20.0),
        ):
            got = eval_run.run_time(text, 80)
            self.assertEqual((got["start"], got["end"], got["minutes"]), (start, end, minutes), text)


class ChineseLedger(unittest.TestCase):
    LEDGER = (
        "| ID | 公司 | 数值或结论 | 来源 | 验证 | 摘录 | 说明 |\n|---|---|---|---|---|---|---|\n"
        "| E1 | 甲 | 12.5亿 | https://a.example/1 | verified | 营业收入12.5亿元 | 收入 |\n"
        "| E2 | 乙 | 8 | https://a.example/2 | candidate | | |\n"
        "| E3 | 丙 | 3 | https://a.example/3 | verified | | |\n"
    )

    def test_the_columns_are_found_by_their_chinese_names(self):
        got = eval_run.ledger_content(self.LEDGER)
        self.assertTrue(got["has_columns"])
        self.assertEqual((got["public_rows"], got["unverified_public_rows"], got["with_excerpt"]), (2, 1, 1))
        self.assertEqual(got["no_excerpt_ids"], ["E3"])


class Overstated(unittest.TestCase):
    ROWS = "".join(
        f"| X{i} | {i} | https://x.example/{i} | {v} | passage {i} | says {i} |\n"
        for i, v in enumerate(["verified"] * 6 + ["candidate"] * 6)
    )
    LEDGER = "| ID | Value | Source | Verification | Excerpt | Says |\n|---|---|---|---|---|---|\n" + ROWS

    def run_with(self, tmp, claimed):
        run = make_run(Path(tmp))
        (run / "industry_trend_evidence.md").write_text(self.LEDGER)
        (run / "industry_trend_handoff.md").write_text(f"status: complete; checked_rows = a; checked_rows {claimed}\n")
        return eval_run.report_checks(run)["issues"]

    def test_candidate_rows_do_not_count_as_checked(self):
        self.assertEqual(eval_run.ledger_content(self.LEDGER)["checked_rows"], 6)

    def test_a_handoff_that_counts_candidates_as_checked_is_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            issues = self.run_with(tmp, 12)
        self.assertTrue(
            any("industry_trend_handoff.md: states checked_rows 12" in i and "holds 6" in i for i in issues), issues
        )

    def test_a_count_the_ledger_supports_is_not_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertFalse([i for i in self.run_with(tmp, 6) if "checked_rows" in i])
            self.assertFalse([i for i in self.run_with(tmp + "/b", 8) if "checked_rows" in i])  # within the allowance

    def test_the_final_handoff_counts_the_rows_of_every_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(Path(tmp))
            (run / "industry_trend_evidence.md").write_text(self.LEDGER)
            (run / "a_share_pick_handoff.md").write_text("status: complete\nchecked_rows: 8\n")
            issues = eval_run.report_checks(run)["issues"]
        self.assertFalse([i for i in issues if "checked_rows" in i], issues)  # 2 own + 6 industry_trend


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
        text = "status: incomplete\n- verified: 4\ntried: 9\nsearches: 31\npages_read: 12\nchecked_rows: 7\n"
        self.assertEqual(
            eval_run.depth(text),
            {"verified": 4, "tried": 9, "searches": 31, "pages_read": 12, "evidence_rows": None, "checked_rows": 7},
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
