"""python3 -m unittest discover -s scripts -p 'test_*.py'"""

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


def make_run(root: Path, status="complete", table=TABLE, sections=eval_run.SECTIONS) -> Path:
    run = root / "2026-11-02" / "run-010000"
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


class Gate(unittest.TestCase):
    def test_too_few_calls_is_not_judged(self):
        result = eval_run.gate({"calls": 4, "no_search": 4}, 10, 0.1, 0.2)
        self.assertEqual((result["needs_training"], result["judged"]), (False, False))

    def test_a_high_no_search_rate_needs_training(self):
        result = eval_run.gate({"calls": 20, "no_search": 6, "no_answer": 1}, 10, 0.1, 0.2)
        self.assertTrue(result["needs_training"])
        self.assertEqual(len(result["reasons"]), 1)
        self.assertIn("no_search", result["reasons"][0])

    def test_a_healthy_model_does_not(self):
        self.assertFalse(eval_run.gate({"calls": 20, "no_search": 1, "no_answer": 2}, 10, 0.1, 0.2)["needs_training"])


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.seen.append((self.headers["Authorization"], body["params"]))
        reply = {"jsonrpc": "2.0", "id": 1, "result": {"content": [{"type": "text", "text": json.dumps({"calls": 3})}]}}
        data = json.dumps(reply).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class CallTool(unittest.TestCase):
    def test_it_posts_a_jsonrpc_tool_call_with_the_bearer_token(self):
        server = HTTPServer(("127.0.0.1", 0), Handler)
        server.seen = []
        threading.Thread(target=server.handle_request, daemon=True).start()
        out = eval_run.call_tool(f"http://127.0.0.1:{server.server_port}/mcp", "tok", "search_stats", {"hours": 2})
        server.server_close()
        self.assertEqual(out, {"calls": 3})
        self.assertEqual(server.seen, [("Bearer tok", {"name": "search_stats", "arguments": {"hours": 2}})])


if __name__ == "__main__":
    unittest.main()
