"""python3 -m unittest discover -s a7k/eval/scripts -p 'test_*.py'"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import eval_run  # noqa: E402

TABLE = "| 公司 | 输入 | 值 |\n|---|---|---|\n" + "".join(f"| c{i} | revenue | {i} |\n" for i in range(15))


PLAN = (
    "| 代码 | 名称 | 收盘价（元） | 数量（股） | 金额（元） | 综合评分 |\n|---|---|---|---|---|---|\n"
    "| 000001.SZ | 甲 | 8.50 | 100 | 850 | 80 |\n"
    "| 688001.SH | 乙 | 4.00 | 200 | 800 | 70 |\n"
)
BUY_ONE = "| 代码 | 收盘价 | 数量 | 金额 |\n|---|---|---|---|\n| 000001.SZ | 8.50 | 100 | 850 |\n"

LEDGER = (
    "| ID | Value and unit | Source | Excerpt | Says |\n|---|---|---|---|---|\n"
    "| A1 | 4.5% | https://stats.gov.cn/x | GDP grew 4.5% year on year in Q3 | Q3 growth |\n"
    "| A2 | 1,200 | https://sec.gov/y | capex was 1,200 million | capex |\n"
)


FIXTURE_REPORTS = (
    "a_share_pick.md",
    "china_macro.md",
    "usa_macro.md",
    "industry_trend.md",
    "usa_top_company.md",
    "china_top_company.md",
    "enterprise_analysis.md",
)
FIXTURE_SECTIONS = (
    "### 今日买入计划",
    "### 综合评分排名",
    "### 核验表",
    "### 未入榜",
    "### 评分表",
    "### 方法与数据缺口",
)


def make_intent(folder: Path, reports=FIXTURE_REPORTS, sections=FIXTURE_SECTIONS, budget=80) -> Path:
    """An intent directory: the final report and the sections in goal.md, the other reports in practice.md."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "goal.md").write_text(
        f"---\nreports: [{reports[0]}]\nsections: [{', '.join(sections)}]\nbudget_minutes: {budget}\n---\n\n# Intent\n"
    )
    (folder / "practice.md").write_text(f"---\nskills: [x]\nreports: [{', '.join(reports[1:])}]  # more\n---\n")
    return folder


def intent_of(run: Path) -> Path:
    """The intent make_run wrote beside the runs (a directory the run glob does not match)."""
    return run.parent / "_intent"


def make_run(
    root: Path,
    status="complete",
    table=TABLE,
    sections=FIXTURE_SECTIONS,
    day="2026-11-02",
    ledger=LEDGER,
    plan=BUY_ONE,
) -> Path:
    make_intent(root / "_intent")
    run = root / f"{day}-010000"
    run.mkdir(parents=True)
    body = "\n".join(
        f"{h}\n" + (table if h == "### 核验表" else plan if h == "### 今日买入计划" else "x\n") for h in sections
    )
    if ledger is not None:
        (run / "a_share_pick_evidence.md").write_text(ledger)
    for name in FIXTURE_REPORTS:
        (run / name).write_text(body if name == "a_share_pick.md" else "x")
        (run / name.replace(".md", "_handoff.md")).write_text(f"- status: {status}\n")
    return run


class Report(unittest.TestCase):
    def test_a_share_total_return_ranking_needs_no_purchase_plan(self):
        intent = Path(__file__).resolve().parents[3] / "intents" / "a-share"
        spec = eval_run.intent_spec(intent)
        self.assertIn("### 预期总回报排名", spec["sections"])
        self.assertNotIn("### 今日买入计划", spec["sections"])
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "a_share_pick.md").write_text(
                "### 预期总回报排名\n"
                "| 排名 | 公司 | 一年期总回报情景 |\n|---|---|---|\n| 1 | 示例 | 10%–20% |\n"
                "### 方法与数据缺口\n情景为假设，不保证收益。\n"
            )
            (run / "a_share_pick_evidence.md").write_text(LEDGER)
            (run / "a_share_pick_handoff.md").write_text("status: complete\n")
            result = eval_run.report_checks(run, intent)
        self.assertTrue(result["ok"], result["issues"])
        self.assertEqual(result["plan"], {"rows": 0, "total": 0.0, "budget": None, "issues": []})

    def test_a_complete_run_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(Path(tmp))
            self.assertEqual(eval_run.newest_run(Path(tmp), "a_share_pick.md"), run)
            result = eval_run.report_checks(run, intent_of(run))
        self.assertTrue(result["ok"], result)

    def test_incomplete_handoffs_missing_files_and_headings_are_listed(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(Path(tmp), status="incomplete", sections=FIXTURE_SECTIONS[:3])
            (run / "usa_macro.md").unlink()
            issues = eval_run.report_checks(run, intent_of(run))["issues"]
        self.assertIn("missing usa_macro.md", issues)
        self.assertIn("china_macro_handoff.md: status incomplete", issues)
        self.assertIn("a_share_pick.md: no ### 评分表", issues)

    def test_the_intent_names_the_reports_and_headings_so_any_intent_works(self):
        with tempfile.TemporaryDirectory() as tmp:
            intent = make_intent(
                Path(tmp) / "memo-intent", reports=("memo.md", "facts.md"), sections=("### Summary",), budget=45
            )
            self.assertEqual(
                eval_run.intent_spec(intent),
                {
                    "reports": ["memo.md", "facts.md"],
                    "files": ["memo.md", "facts.md"],
                    "sections": ["### Summary"],
                    "budget_minutes": 45,
                },
            )
            run = Path(tmp) / "a7k" / "20261102-010000"
            run.mkdir(parents=True)
            (run / "memo.md").write_text("# Memo\n")
            (run / "memo_handoff.md").write_text("status: complete\n")
            (run / "memo_evidence.md").write_text(LEDGER)
            (run / "facts.md").write_text("x")
            (run / "facts_handoff.md").write_text("status: incomplete\n")
            self.assertEqual(eval_run.newest_run(Path(tmp) / "a7k", "memo.md"), run)
            self.assertIsNone(eval_run.newest_run(Path(tmp) / "a7k", "a_share_pick.md"))
            issues = eval_run.report_checks(run, intent)["issues"]
        self.assertEqual(issues, ["facts_handoff.md: status incomplete", "memo.md: no ### Summary"])

    def test_a_practice_may_list_the_evidence_and_handoff_files_beside_a_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "goal.md").write_text("---\nreports: [final.md]\n---\n")
            (folder / "practice.md").write_text(
                "---\nreports: [final.md, final_evidence.md, final_handoff.md, notes.md]\n---\n"
            )
            # each file once; the evidence and handoff files listed beside a report are files the run must write ...
            spec = eval_run.intent_spec(folder)
            self.assertEqual(spec["files"], ["final.md", "final_evidence.md", "final_handoff.md", "notes.md"])
            self.assertEqual(spec["reports"], ["final.md", "notes.md"])
            # ... and are not taken for reports that need a handoff of their own
            run = folder / "run"
            run.mkdir()
            for name, text in (
                ("final.md", "# Final\n"),
                ("final_evidence.md", LEDGER),
                ("final_handoff.md", "status: complete\n"),
                ("notes.md", "notes\n"),
                ("notes_handoff.md", "status: complete\n"),
            ):
                (run / name).write_text(text)
            issues = eval_run.report_checks(run, folder)["issues"]
            (run / "final_evidence.md").unlink()
            missing = eval_run.report_checks(run, folder)["issues"]
        self.assertFalse([i for i in issues if "final_evidence_handoff" in i or "final_handoff_handoff" in i], issues)
        # a listed file the run did not write is still named
        self.assertIn("missing final_evidence.md", missing)

    def test_the_plan_table_may_name_the_quantity_shares(self):
        plan = "### 今日买入计划\n| 代码 | 收盘价（元） | 股数 | 金额（元） |\n|---|---|---|---|\n| 601138 | 45.25 | 200 | 9050.00 |\n"
        got = eval_run.plan_checks(plan, 10000.0)
        self.assertEqual((got["rows"], got["total"], got["issues"]), (1, 9050.0, []))

    def test_front_lists_read_inline_lists_with_comments_and_ignore_the_body(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.md"
            path.write_text("---\nreports: [a.md, b.md]  # the rest\nsections: []\n---\n\nreports: [c.md]\n")
            self.assertEqual(eval_run.front_list(path, "reports"), ["a.md", "b.md"])
            self.assertEqual(eval_run.front_list(path, "sections"), [])
            self.assertEqual(eval_run.front_list(path, "nothing"), [])
            self.assertEqual(eval_run.front_list(Path(tmp) / "missing.md", "reports"), [])
            self.assertEqual(
                eval_run.intent_spec(None), {"reports": [], "files": [], "sections": [], "budget_minutes": None}
            )

    def test_the_run_the_workflow_named_wins_over_the_newest_run_and_may_not_have_a_final_report_yet(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(Path(tmp))
            named = Path(tmp) / "named-run"
            named.mkdir()
            self.assertEqual(eval_run.newest_run(Path(tmp), "a_share_pick.md", "named-run"), named)
            self.assertEqual(
                eval_run.newest_run(Path(tmp), "a_share_pick.md", "absent"), run
            )  # not made yet: the newest
            self.assertEqual(eval_run.newest_run(Path(tmp), "a_share_pick.md"), run)

    def test_no_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(eval_run.newest_run(Path(tmp), "a_share_pick.md"))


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
            content = eval_run.run_ledgers_content(run, "a_share_pick.md")
        self.assertEqual((content["public_rows"], content["with_excerpt"]), (4, 3))
        self.assertEqual(content["no_excerpt_ids"], ["china_macro:M2"])
        self.assertEqual(content["ledgers"], ["a_share_pick_evidence.md", "china_macro_evidence.md"])

    def test_postprocessing_artifacts_do_not_change_original_research_metrics(self):
        ledger = "| ID | Value | Source | Excerpt | Says |\n|---|---|---|---|---|\n" + "".join(
            f"| R{i} | {i} | https://source.example/{i} | reported {i} | fact |\n" for i in range(43)
        )
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(Path(tmp), ledger=ledger)
            (run / "a_share_pick_handoff.md").write_text("status: complete\nchecked_rows: 50\n")
            original = eval_run.report_checks(run, intent_of(run))
            for step, count in (("oppo", 29), ("epsilon", 13), ("eval", 2), ("improve", 2)):
                (run / f"{step}_evidence.md").write_text(
                    "| ID | Claim | Local reference |\n|---|---|---|\n"
                    + "".join(f"| P{i} | challenge | notes.md |\n" for i in range(count))
                )
                (run / f"{step}_handoff.md").write_text("status: complete\nchecked_rows: 999\n")
            after = eval_run.report_checks(run, intent_of(run))
        self.assertEqual(after, original)
        self.assertEqual((after["content"]["rows"], after["content"]["checked_rows"]), (43, 43))
        self.assertTrue(after["content"]["has_columns"])
        self.assertTrue(any("a_share_pick_handoff.md: states checked_rows 50" in issue for issue in after["issues"]))

    def test_undeclared_research_worker_evidence_and_handoffs_still_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(Path(tmp))
            (run / "independent_worker_evidence.md").write_text(LEDGER)
            (run / "independent_worker_handoff.md").write_text("status: complete\nchecked_rows: 10\n")
            result = eval_run.report_checks(run, intent_of(run))
        self.assertEqual(result["content"]["checked_rows"], 4)
        self.assertIn("independent_worker_evidence.md", result["content"]["ledgers"])
        self.assertTrue(
            any("independent_worker_handoff.md: states checked_rows 10" in issue for issue in result["issues"])
        )

    def test_an_assessment_as_the_subject_keeps_only_its_own_evidence_and_handoff(self):
        for subject in ("eval", "oppo", "epsilon", "improve"):
            with self.subTest(subject=subject), tempfile.TemporaryDirectory() as tmp:
                run = make_run(Path(tmp))
                (run / "a_share_pick_handoff.md").write_text("status: complete\nchecked_rows: 999\n")
                for step in ("eval", "oppo", "epsilon", "improve"):
                    (run / f"{step}_evidence.md").write_text(LEDGER)
                    (run / f"{step}_handoff.md").write_text("status: complete\nchecked_rows: 10\n")
                content = eval_run.run_ledgers_content(run, f"{subject}.md")
                issues = eval_run.overstated_counts(run, f"{subject}.md")
            self.assertEqual(content["ledgers"], [f"{subject}_evidence.md"])
            self.assertEqual(content["checked_rows"], 2)
            self.assertEqual(len(issues), 1)
            self.assertIn(f"{subject}_handoff.md: states checked_rows 10", issues[0])

    def test_the_run_checks_carry_the_content_and_flag_a_missing_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(Path(tmp), ledger=None)
            result = eval_run.report_checks(run, intent_of(run))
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
            issues = eval_run.report_checks(run, intent_of(run))["issues"]
        self.assertIn("china_macro_handoff.md: no status line", issues)
        self.assertNotIn("usa_top_company_handoff.md: no status line", issues)

    def test_a_local_time_span_with_a_dash_gives_the_minutes(self):
        for text, start, end, minutes in (
            (
                "**研究时段：** 2026-11-04 10:08:18—10:33:08（北京时间）",
                "2026-11-04 10:08:18",
                "2026-11-04 10:33:08",
                24.8,
            ),
            ("研究时段：2026年11月4日 15:48—15:51（北京时间）", "2026-11-04 15:48", "2026-11-04 15:51", 3.0),
            ("2026年11月04日 23:50:00 至 2026年11月05日 00:10:30", "2026-11-04 23:50:00", "2026-11-05 00:10:30", 20.5),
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


class PassStatus(unittest.TestCase):
    LEDGER = (
        "| ID | Fact | Source | Value | Excerpt | Says | Verification |\n|---|---|---|---|---|---|---|\n"
        "| E1 | a | https://a.example/1 | 12 | revenue was 12 | revenue | pass |\n"
        "| E2 | b | https://a.example/2 | 3 | | | gap |\n"
        "| E3 | c | https://a.example/3 | 4 | profit was 4 | profit | verified |\n"
    )

    def test_a_ledger_that_says_pass_is_checked_like_one_that_says_verified(self):
        got = eval_run.ledger_content(self.LEDGER)
        self.assertEqual((got["public_rows"], got["unverified_public_rows"], got["checked_rows"]), (2, 1, 2))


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
        return eval_run.report_checks(run, intent_of(run))["issues"]

    def test_candidate_rows_do_not_count_as_checked(self):
        self.assertEqual(eval_run.ledger_content(self.LEDGER)["checked_rows"], 6)

    def test_a_handoff_that_counts_candidates_as_checked_is_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            issues = self.run_with(tmp, 12)
        self.assertTrue(
            any("industry_trend_handoff.md: states checked_rows 12" in i and "holds 6" in i for i in issues), issues
        )

    def test_a_handoff_overstating_the_content_checked_alias_is_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(Path(tmp))
            (run / "industry_trend_evidence.md").write_text(self.LEDGER)
            (run / "industry_trend_handoff.md").write_text("status: complete\nevidence_rows_passed_content_check: 12\n")
            issues = eval_run.report_checks(run, intent_of(run))["issues"]
        self.assertTrue(
            any(
                "industry_trend_handoff.md: states checked_rows 12" in issue and "holds 6" in issue for issue in issues
            ),
            issues,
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
            issues = eval_run.report_checks(run, intent_of(run))["issues"]
        self.assertFalse([i for i in issues if "checked_rows" in i], issues)  # 2 own + 6 industry_trend


class RunTime(unittest.TestCase):
    INTRODUCTION = (
        "研究口径：截至2026年11月4日收盘，使用当时可获得的信息。"
        "研究开始于2026年11月5日10:42:36（Asia/Shanghai），"
        "结束于2026年11月5日10:56:07（Asia/Shanghai），用时13分31秒。"
    )
    HEADER = "**研究起止：** 2026-11-02T06:46:03Z 至 2026-11-02T07:05:20Z（19分17秒） ｜ **持有期：** 12个月"

    def test_the_minutes_and_the_share_of_the_runs_budget(self):
        got = eval_run.run_time(self.HEADER, 80)
        self.assertEqual(
            (got["start"], got["end"], got["minutes"], got["budget_minutes"]),
            ("2026-11-02T06:46:03Z", "2026-11-02T07:05:20Z", 19.3, 80),
        )
        self.assertEqual(got["budget_used"], 0.24)

    def test_the_current_introductory_research_times_are_measured(self):
        self.assertEqual(
            eval_run.run_time(self.INTRODUCTION, 80),
            {
                "start": "2026-11-05 10:42:36",
                "end": "2026-11-05 10:56:07",
                "minutes": 13.5,
                "budget_minutes": 80,
                "budget_used": 0.17,
            },
        )

    def test_separate_labeled_research_timestamps_are_measured(self):
        text = (
            "研究开始：2026-11-05 02:58:31 CST（Asia/Shanghai）\n研究结束：2026-11-05 03:00:35 CST（Asia/Shanghai）\n"
        )
        got = eval_run.run_time(text, 80)
        self.assertEqual(
            (got["start"], got["end"], got["minutes"]), ("2026-11-05 02:58:31", "2026-11-05 03:00:35", 2.1)
        )

    def test_labeled_times_preserve_explicit_dates_across_midnight(self):
        for text in (
            "研究开始：2026-11-04 23:50:00（Asia/Shanghai）\n研究结束：2026-11-05 00:10:30（Asia/Shanghai）",
            "研究开始于2026年11月4日23:50:00（Asia/Shanghai），结束于2026年11月5日00:10:30（Asia/Shanghai）。",
        ):
            with self.subTest(text=text):
                got = eval_run.run_time(text, 80)
                self.assertEqual(
                    (got["start"], got["end"], got["minutes"]), ("2026-11-04 23:50:00", "2026-11-05 00:10:30", 20.5)
                )

    def test_introductory_research_times_take_precedence_over_historical_ranges(self):
        text = (
            self.INTRODUCTION + "\n### 历史比较\n"
            "2025-01-01T00:00:00Z 至 2025-01-02T00:00:00Z\n"
            "2024-01-01 09:00 至 2024-01-02 09:00\n"
        )
        self.assertEqual(eval_run.run_time(text, 80), eval_run.run_time(self.INTRODUCTION, 80))

    def test_dates_and_duration_are_not_fabricated_from_incomplete_time_labels(self):
        for text in (
            "研究开始：10:42:36\n研究结束：10:56:07\n用时13分31秒。",
            "研究口径：截至2026年11月4日收盘。研究开始：10:42:36，研究结束：10:56:07。",
            "研究开始于2026年11月5日10:42:36（Asia/Shanghai），用时13分31秒。",
            "研究结束：2026-11-05 10:56:07（Asia/Shanghai）",
            "本次研究用时13分31秒。",
        ):
            with self.subTest(text=text):
                self.assertEqual(
                    eval_run.run_time(text, 80),
                    {"start": None, "end": None, "minutes": None, "budget_minutes": 80, "budget_used": None},
                )

    def test_research_times_override_earlier_market_ranges_or_trading_labels(self):
        research = "研究起止：2026-11-05T01:00:00Z 至 2026-11-05T01:20:00Z"
        for earlier in (
            "市场窗口：2026-11-04 09:30 至 15:00",
            "交易开始：2026-11-04 09:30，交易结束：2026-11-04 15:00。",
            "历史比较：2025-01-01T00:00:00Z 至 2025-01-02T00:00:00Z",
        ):
            with self.subTest(earlier=earlier):
                measured = eval_run.run_time(earlier + "\n" + research, 80)
                self.assertEqual((measured["minutes"], measured["budget_used"]), (20.0, 0.25))
                self.assertEqual(
                    eval_run.run_time(earlier + "\n" + self.INTRODUCTION, 80),
                    eval_run.run_time(self.INTRODUCTION, 80),
                )
        self.assertIsNone(eval_run.run_time("交易开始：2026-11-04 09:30，交易结束：2026-11-04 15:00。", 80)["minutes"])

    def test_explicit_research_range_labels_take_precedence_over_history(self):
        historical = "2026-11-04 09:30 至 15:00\n"
        for label in ("研究起止", "研究起止时间", "研究时段", "研究区间", "分析时间", "分析起止"):
            with self.subTest(label=label):
                text = historical + label + "：2026-11-05 01:00 至 01:20"
                self.assertEqual(eval_run.run_time(text, 80)["minutes"], 20.0)

    def test_numeric_offsets_are_preserved_for_labeled_and_compact_times(self):
        for text in (
            "研究开始：2026-11-05 09:00:00+08:00\n研究结束：2026-11-05 02:00:00+00:00",
            "分析开始：2026-11-05 09:00:00+0800\n分析结束：2026-11-05 02:00:00Z",
            "研究时段：2026-11-05T09:00:00+08:00 至 2026-11-05T02:00:00+00:00",
            "2026-11-05T09:00:00+0800 至 2026-11-05T02:00:00Z",
            "2026年11月5日 9:00+0800 至 2:00Z",
            "研究开始：2026-11-05 01:00Z，结束：2026-11-05 02:00+0000",
        ):
            with self.subTest(text=text):
                got = eval_run.run_time(text, 80)
                self.assertEqual((got["minutes"], got["budget_used"]), (60.0, 0.75))
                self.assertRegex(got["start"], r"(?:Z|[+-]\d{2}:\d{2})$")
                self.assertRegex(got["end"], r"(?:Z|[+-]\d{2}:\d{2})$")

    def test_aware_and_naive_endpoints_are_not_silently_combined(self):
        for text in (
            "研究开始：2026-11-05 09:00+08:00\n研究结束：2026-11-05 10:00",
            "研究开始：2026-11-05 09:00\n研究结束：2026-11-05 10:00Z",
            "研究时段：2026-11-05 09:00+0800 至 10:00",
            "2026-11-05 09:00 至 10:00Z",
        ):
            with self.subTest(text=text):
                self.assertIsNone(eval_run.run_time(text, 80)["minutes"])

    def test_invalid_dates_offsets_or_reversed_explicit_dates_remain_unknown(self):
        for text in (
            "研究开始：2026-11-31 09:00\n研究结束：2026-11-31 10:00",
            "研究时段：2026-11-31 09:00 至 10:00",
            "2026年11月31日 9:00 至 10:00",
            "研究开始：2026-11-05 09:00+25:00\n研究结束：2026-11-05 10:00+25:00",
            "研究开始：2026-11-05 09:00+08:0\n研究结束：2026-11-05 10:00+08:0",
            "研究时段：2026-11-05 09:00+08:00 至 10:00+08:0",
            "研究开始：2026-11-05 09:00\n研究结束：2026-11-04 10:00",
            "2026-11-05T09:00:00Z 至 2026-11-04T10:00:00Z",
        ):
            with self.subTest(text=text):
                self.assertIsNone(eval_run.run_time(text, 80)["minutes"])
        historical = "市场窗口：2026-11-04 09:30 至 15:00\n"
        self.assertIsNone(eval_run.run_time(historical + "研究开始：2026-11-05 09:00", 80)["minutes"])

    def test_current_report_header_and_handoff_aliases_populate_measurements_together(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(Path(tmp))
            final = run / "a_share_pick.md"
            final.write_text(self.INTRODUCTION + "\n" + final.read_text())
            (run / "a_share_pick_handoff.md").write_text(
                "status: complete\n"
                "names_verified: 4\nnames_tried: 9\nsearches: 31\npages_read: 12\n"
                "evidence_rows: 2\nevidence_rows_passed_content_check: 2\n"
            )
            result = eval_run.report_checks(run, intent_of(run))
        self.assertTrue(result["ok"], result["issues"])
        self.assertEqual(
            result["depth"],
            {"verified": 4, "tried": 9, "searches": 31, "pages_read": 12, "evidence_rows": 2, "checked_rows": 2},
        )
        self.assertEqual(
            result["time"],
            {
                "start": "2026-11-05 10:42:36",
                "end": "2026-11-05 10:56:07",
                "minutes": 13.5,
                "budget_minutes": 80,
                "budget_used": 0.17,
            },
        )

    def test_seconds_on_only_one_end_of_a_span_are_read(self):
        for text in (
            "2026-05-01 09:00:00 至 10:30",
            "2026-05-01 09:00 至 10:30:15",
            "2026年5月1日 9:00 至 10:30:15",
            "2026年5月1日 9:00:00 至 10:30",
        ):
            with self.subTest(text=text):
                self.assertEqual(round(eval_run.run_time(text, 80)["minutes"]), 90)

    def test_a_report_without_a_stated_span_has_no_time(self):
        got = eval_run.run_time("nothing here", 80)
        self.assertEqual((got["minutes"], got["budget_used"]), (None, None))

    def test_the_budget_is_the_front_matter_of_the_run_intent_not_the_body(self):
        with tempfile.TemporaryDirectory() as tmp:
            intent = Path(tmp) / "goal.md"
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
            self.assertEqual(eval_run.report_checks(run, intent_of(run))["time"]["budget_minutes"], 80)


class Depth(unittest.TestCase):
    def test_the_counts_the_handoff_states(self):
        text = "status: incomplete\n- verified: 4\ntried: 9\nsearches: 31\npages_read: 12\nchecked_rows: 7\n"
        self.assertEqual(
            eval_run.depth(text),
            {"verified": 4, "tried": 9, "searches": 31, "pages_read": 12, "evidence_rows": None, "checked_rows": 7},
        )

    def test_current_handoff_aliases_map_to_canonical_measurement_names(self):
        text = (
            "status: complete\n- names_verified: 12\n- names_tried: 20\n"
            "searches: 31\npages_read: 12\nevidence_rows: 24\n"
            "evidence_rows_passed_content_check: 9\n"
        )
        self.assertEqual(
            eval_run.depth(text),
            {"verified": 12, "tried": 20, "searches": 31, "pages_read": 12, "evidence_rows": 24, "checked_rows": 9},
        )

    def test_canonical_counts_take_precedence_even_when_zero_and_aliases_appear_first(self):
        text = (
            "names_verified: 12\nnames_tried: 20\nevidence_rows_passed_content_check: 9\n"
            "verified: 0\ntried: 0\nchecked_rows: 0\n"
        )
        self.assertEqual(
            eval_run.depth(text),
            {"verified": 0, "tried": 0, "searches": None, "pages_read": None, "evidence_rows": None, "checked_rows": 0},
        )

    def test_zero_alias_counts_are_observations_and_missing_counts_stay_unknown(self):
        text = "names_verified: 0\nnames_tried: 0\nevidence_rows_passed_content_check: 0\n"
        self.assertEqual(
            eval_run.depth(text),
            {"verified": 0, "tried": 0, "searches": None, "pages_read": None, "evidence_rows": None, "checked_rows": 0},
        )
        self.assertEqual(
            eval_run.depth("names_verified: 2\n"),
            {
                "verified": 2,
                "tried": None,
                "searches": None,
                "pages_read": None,
                "evidence_rows": None,
                "checked_rows": None,
            },
        )

    def test_a_handoff_without_them_has_none(self):
        self.assertEqual(set(eval_run.depth("status: complete\n").values()), {None})


class Plan(unittest.TestCase):
    def head(self, rows):
        return "| 代码 | 名称 | 收盘价（元） | 数量（股） | 金额（元） |\n|---|---|---|---|---|\n" + rows

    def check(self, rows, budget=1000.0):
        return eval_run.plan_checks("### 今日买入计划\n" + self.head(rows) + "\n### 结论与理由\n", budget)

    def test_a_plan_of_whole_lots_within_the_budget_passes(self):
        got = self.check("| 000001.SZ | 甲 | 8.50 | 100 | 850 |\n")
        self.assertEqual((got["rows"], got["total"], got["issues"]), (1, 850.0, []))

    def test_the_star_market_needs_200_shares(self):
        got = self.check("| 688001.SH | 乙 | 4.00 | 100 | 400 |\n")
        self.assertEqual(len(got["issues"]), 1)
        self.assertIn("688001.SH buys 100 shares", got["issues"][0])
        self.assertEqual(self.check("| 688001.SH | 乙 | 4.00 | 200 | 800 |\n")["issues"], [])

    def test_odd_lots_and_a_wrong_amount_are_flagged(self):
        got = self.check("| 000001.SZ | 甲 | 8.50 | 150 | 1275 |\n| 000002.SZ | 乙 | 5.00 | 100 | 400 |\n")
        self.assertTrue(any("000001.SZ buys 150 shares" in i for i in got["issues"]), got)
        self.assertTrue(any("000002.SZ amount 400 is not its close 5 times 100" in i for i in got["issues"]), got)

    def test_a_total_over_the_budget_is_flagged(self):
        got = self.check("| 000001.SZ | 甲 | 8.50 | 100 | 850 |\n| 000002.SZ | 乙 | 5.00 | 100 | 500 |\n")
        self.assertEqual(got["total"], 1350.0)
        self.assertIn("over the budget of 1000", got["issues"][-1])

    def test_a_total_row_does_not_count_as_a_purchase(self):
        got = self.check("| 000001.SZ | 甲 | 8.50 | 100 | 850 |\n| 合计 | | | | 850 |\n")
        self.assertEqual((got["rows"], got["total"], got["issues"]), (1, 850.0, []))

    def test_no_table_needs_a_statement_that_nothing_is_bought(self):
        self.assertEqual(
            eval_run.plan_checks("### 今日买入计划\n今日不买入：没有可负担且证据充分的标的。\n")["issues"], []
        )
        got = eval_run.plan_checks("### 今日买入计划\n待定。\n")
        self.assertIn("plan: no purchase table", got["issues"][0])
        self.assertEqual(
            eval_run.plan_checks("no plan section")["issues"], []
        )  # the missing heading is reported elsewhere

    def test_the_run_checks_carry_the_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(Path(tmp), plan=PLAN)
            self.assertEqual(eval_run.report_checks(run, intent_of(run))["plan"]["issues"], [])  # no budget given
            result = eval_run.report_checks(run, intent_of(run), budget=1000.0)
            self.assertEqual((result["plan"]["rows"], result["plan"]["total"]), (2, 1650.0))
            self.assertTrue(any("over the budget" in i for i in result["issues"]))
            self.assertEqual(eval_run.report_checks(run, intent_of(run), budget=2000.0)["plan"]["issues"], [])


class Main(unittest.TestCase):
    def test_it_measures_the_newest_run_and_writes_the_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(Path(tmp) / "a7k")
            out = Path(tmp) / "eval" / "eval.json"
            args = ["--reports", str(Path(tmp) / "a7k"), "--intent-dir", str(Path(tmp) / "a7k" / "_intent")]
            self.assertEqual(eval_run.main([*args, "--out", str(out)]), 0)
            result = json.loads(out.read_text())
            self.assertEqual(set(result), {"report"})  # nothing about a search model
            self.assertEqual(result["report"]["run"], str(run))
            self.assertTrue(result["report"]["ok"], result["report"]["issues"])
            newer = make_run(Path(tmp) / "a7k", day="2026-11-03")
            self.assertEqual(eval_run.newest_run(Path(tmp) / "a7k", "a_share_pick.md"), newer)

    def test_no_run_is_a_finding(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "eval.json"
            eval_run.main(["--reports", tmp, "--intent-dir", str(Path(tmp) / "none"), "--out", str(out)])
            self.assertEqual(json.loads(out.read_text())["report"]["issues"], ["no run found"])


if __name__ == "__main__":
    unittest.main()
