"""python3 -m unittest discover -s skills/evaluation/scripts -p 'test_*.py'"""

import json
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import sr1_train  # noqa: E402


class Wait(unittest.TestCase):
    def test_it_polls_until_the_job_leaves_running(self):
        states = iter([{"state": "running"}, {"state": "running"}, {"state": "published"}])
        sleeps = []
        job = sr1_train.wait(lambda: next(states), 5, sleep=sleeps.append)
        self.assertEqual((job["state"], sleeps), ("published", [5, 5]))


class Server(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        name, arguments = body["params"]["name"], body["params"]["arguments"]
        self.server.seen.append((self.headers["Authorization"], name, arguments))
        payload = {"job_id": "sr1-1", "repo": "acme/m"} if name == "train" else {"state": self.server.final}
        reply = {"jsonrpc": "2.0", "id": 1, "result": {"content": [{"type": "text", "text": json.dumps(payload)}]}}
        data = json.dumps(reply).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class Main(unittest.TestCase):
    def run_against(self, final):
        server = HTTPServer(("127.0.0.1", 0), Server)
        server.seen, server.final = [], final
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        import os
        from unittest import mock

        with mock.patch.dict(os.environ, {"ALPHASEEK_MCP_TOKEN": "tok"}):
            code = sr1_train.main(
                ["--url", f"http://127.0.0.1:{server.server_port}/mcp", "--steps", "7", "--interval", "0"]
            )
        return code, server.seen

    def test_a_published_job_succeeds(self):
        code, seen = self.run_against("published")
        self.assertEqual(code, 0)
        self.assertEqual(seen[0], ("Bearer tok", "train", {"steps": 7}))
        self.assertEqual(seen[1], ("Bearer tok", "status", {"job_id": "sr1-1"}))

    def test_a_failed_job_fails_the_step(self):
        self.assertEqual(self.run_against("failed")[0], 1)


if __name__ == "__main__":
    unittest.main()
