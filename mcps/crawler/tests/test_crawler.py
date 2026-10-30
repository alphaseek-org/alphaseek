"""No Flame cluster needed (a local HTTP server and fakes). From this directory:

    python3 -m unittest discover -s tests -v

Fetching tests need `requests`, `beautifulsoup4`, and `markitdown`; the HTTP test needs `mcp<2`, `httpx`,
and `starlette`. Tests whose packages are missing are skipped.
"""

import asyncio
import http.server
import json
import os
import sys
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import common  # noqa: E402

common.use_src()

import fetch  # noqa: E402
import flame  # noqa: E402
import server  # noqa: E402

try:
    import bs4  # noqa: F401
    import markitdown  # noqa: F401
    import requests  # noqa: F401
    import trafilatura  # noqa: F401

    HAVE_FETCH_DEPS = True
except ImportError:
    HAVE_FETCH_DEPS = False

HTML = b"""<html><head><title>Sample page</title><style>p{color:red}</style></head><body>
<script>var secret = 1;</script><h1>Heading</h1><p>Body text with a <a href="/next#top">link</a>
and <a href="https://other.test/x">another</a> and <a href="mailto:a@b.c">mail</a>.</p></body></html>"""


SENTENCES = [
    "The Kestrel Orbiter program began in 1998 as a joint effort between three national space agencies.",
    "Engineers on the Kestrel Orbiter program redesigned the heat shield after the first prototype failed.",
    "Weather in the region rarely affects launches, and the launch window opens twice every year.",
    "The Kestrel Orbiter reached lunar orbit in 2004 and returned detailed images of the surface.",
    "Funding for the Kestrel Orbiter program was renewed by all three agencies in 2010.",
    "A small museum near the site sells postcards and coffee to visitors on weekends.",
    "Critics of the Kestrel Orbiter program argued that the costs exceeded the scientific returns.",
]
ARTICLE = (
    "<html><head><title>Kestrel Orbiter</title><meta name='description' content='History of the Kestrel Orbiter.'></head><body>"
    "<nav><ul><li><a href='/home'>Home</a></li><li><a href='/shop'>Shop and cart navigation</a></li></ul></nav>"
    "<header>Site banner and login</header><article><h1>Kestrel Orbiter</h1><h2>History</h2>"
    + "".join(f"<p>{s}</p>" for s in SENTENCES)
    + "<h2>Legacy</h2><p>"
    + SENTENCES[0]
    + " "
    + SENTENCES[3]
    + "</p></article>"
    "<footer>Copyright footer links and cookie notice</footer></body></html>"
).encode()


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        routes = {
            "/page": (200, "text/html; charset=utf-8", HTML, {}),
            "/article": (200, "text/html; charset=utf-8", ARTICLE, {}),
            "/text": (200, "text/plain", b"plain text body", {}),
            "/csv": (200, "text/csv", b"a,b\n1,2\n", {}),
            "/xml": (200, "application/xml", b"<root><item>hello xml</item></root>", {}),
            "/image": (200, "image/png", b"\x89PNG", {}),
            "/old": (302, "text/plain", b"", {"Location": "/page"}),
            "/loop": (302, "text/plain", b"", {"Location": "/loop"}),
            "/big": (200, "text/plain", b"x" * 5000, {}),
        }
        status, kind, body, headers = routes.get(self.path, (404, "text/plain", b"missing", {}))
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)


class SafetyTests(unittest.TestCase):
    @staticmethod
    def resolver(*addresses):
        return lambda host, port: [(0, 0, 0, "", (address, port)) for address in addresses]

    def test_public_addresses_pass(self):
        fetch.check_url("https://example.test/a", self.resolver("93.184.216.34", "2606:2800:220:1:248:1893:25c8:1946"))

    def test_non_public_addresses_are_blocked(self):
        for address in (
            "127.0.0.1",
            "10.0.0.5",
            "172.16.1.1",
            "192.168.0.1",
            "169.254.169.254",
            "0.0.0.0",
            "::1",
            "fc00::1",
            "fe80::1%eth0",
        ):
            with self.assertRaises(fetch.Blocked, msg=address):
                fetch.check_url("http://host.test/", self.resolver(address))
        with self.assertRaises(fetch.Blocked):  # one private address among public ones is enough
            fetch.check_url("http://host.test/", self.resolver("93.184.216.34", "10.0.0.1"))

    def test_scheme_credentials_and_resolution_failures(self):
        public = self.resolver("93.184.216.34")
        for url in (
            "ftp://host.test/",
            "file:///etc/passwd",
            "http:///nohost",
            "http://user:pw@host.test/",
            "javascript:alert(1)",
        ):
            with self.assertRaises(fetch.Blocked, msg=url):
                fetch.check_url(url, public)

        def failing(host, port):
            raise OSError("no such host")

        with self.assertRaises(fetch.Blocked):
            fetch.check_url("http://nowhere.test/", failing)

    def test_a_redirect_to_a_private_address_is_never_fetched(self):
        class Response:
            is_redirect = True
            headers = {"location": "http://internal.test/admin"}
            status_code = 302

            def close(self):
                pass

        class Session:
            def __init__(self):
                self.fetched = []

            def get(self, url, **kwargs):
                self.fetched.append(url)
                return Response()

        addresses = {"pub.test": "93.184.216.34", "internal.test": "10.0.0.1"}

        def resolver(host, port):
            return [(0, 0, 0, "", (addresses[host], port))]

        session = Session()
        with self.assertRaises(fetch.Blocked):
            fetch.fetch_page("http://pub.test/", session=session, resolver=resolver)
        self.assertEqual(session.fetched, ["http://pub.test/"])


class OutputTests(unittest.TestCase):
    def test_fit_trims_content_to_the_output_limit(self):
        result = fetch.fit(
            {
                "content": "é" * 200_000,
                "outline": [{"level": 2, "text": "heading " + str(i)} for i in range(500)],
                "truncated": False,
            },
            100_000,
        )
        self.assertLessEqual(len(json.dumps(result, ensure_ascii=False).encode()), 100_000)
        self.assertTrue(result["truncated"])
        self.assertEqual(result["chars"], len(result["content"]))
        small = fetch.fit({"content": "abc", "outline": [], "truncated": False})
        self.assertEqual((small["content"], small["truncated"]), ("abc", False))


@unittest.skipUnless(HAVE_FETCH_DEPS, "requests, beautifulsoup4, and markitdown are not installed")
class FetchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def get(self, path, **kwargs):
        return fetch.fetch_page(self.base + path, allow_private=True, **kwargs)

    def test_html_becomes_markdown_without_scripts_or_styles(self):
        result = self.get("/page")
        self.assertEqual((result["status"], result["title"], result["content_type"]), (200, "Sample page", "text/html"))
        self.assertIn("# Heading", result["content"])
        self.assertIn("Body text", result["content"])
        self.assertNotIn("secret", result["content"])
        self.assertNotIn("color:red", result["content"])
        self.assertNotIn("links", result)

    def test_html_main_content_comes_from_trafilatura_without_site_chrome(self):
        result = self.get("/article")
        self.assertEqual(
            (result["extraction"], result["title"], result["description"]),
            ("trafilatura", "Kestrel Orbiter", "History of the Kestrel Orbiter."),
        )
        self.assertEqual(
            [(h["level"], h["text"]) for h in result["outline"]],
            [(1, "Kestrel Orbiter"), (2, "History"), (2, "Legacy")],
        )
        self.assertIn("heat shield", result["content"])
        for chrome in ("Site banner", "cookie notice", "cart navigation"):
            self.assertNotIn(chrome, result["content"])

    def test_a_page_trafilatura_finds_too_little_in_goes_to_markitdown(self):
        result = self.get("/page")  # a tiny page
        self.assertEqual(result["extraction"], "markitdown")
        self.assertIn("Body text", result["content"])

    def test_xml_goes_to_trafilatura_then_markitdown_and_other_types_to_markitdown(self):
        xml = self.get("/xml")  # too small for trafilatura to find an article
        self.assertEqual(xml["extraction"], "markitdown")
        self.assertIn("hello xml", xml["content"])
        csv = self.get("/csv")
        self.assertEqual(csv["extraction"], "markitdown")
        self.assertIn("| a | b |", csv["content"])
        self.assertEqual(self.get("/text")["extraction"], "markitdown")

    def test_text_redirects_and_errors(self):
        self.assertEqual(self.get("/text")["content"], "plain text body")
        self.assertTrue(self.get("/old")["final_url"].endswith("/page"))
        with self.assertRaises(fetch.Blocked):
            self.get("/loop")
        with self.assertRaises(ValueError):
            self.get("/image")
        with self.assertRaises(Exception) as caught:
            self.get("/nope")
        self.assertIn("404", str(caught.exception))

    def test_content_and_download_caps(self):
        result = self.get("/big", max_chars=100)
        self.assertEqual((result["chars"], result["truncated"]), (100, True))
        capped = self.get("/big", max_bytes=1000)
        self.assertEqual((len(capped["content"]), capped["truncated"]), (1000, True))

    def test_local_addresses_are_refused_by_default(self):
        with self.assertRaises(fetch.Blocked):
            fetch.fetch_page(self.base + "/page")


class Result:
    """Stands in for flamepy's ObjectFuture, which resolves with .get()."""

    def __init__(self, value=None, error=None):
        self.value, self.error = value, error

    def get(self):
        if self.error:
            raise self.error
        return self.value


class FakeCrawler:
    def __init__(self, behaviour=None):
        self.calls = []
        self.behaviour = behaviour or (lambda url: {"url": url, "content": f"content of {url}", "status": 200})

    def fetch(self, url, max_chars):
        self.calls.append((url, max_chars))
        try:
            return Result(self.behaviour(url))
        except Exception as error:
            return Result(error=error)


class FakeCluster:
    def __init__(self, crawler):
        self._crawler = crawler

    def crawler(self):
        return self._crawler


class CrawlToolTests(unittest.TestCase):
    def run_crawl(self, crawler, *args, **kwargs):
        server._inflight = None
        with mock.patch.object(server.flame, "cluster", lambda: FakeCluster(crawler)):
            return asyncio.run(server.crawl(*args, **kwargs))

    def test_results_keep_the_input_order_and_repeated_urls_are_fetched_once(self):
        crawler = FakeCrawler()
        out = self.run_crawl(crawler, ["https://a.test", "https://b.test", "https://a.test"], 500)
        self.assertEqual(
            [r["content"] for r in out],
            ["content of https://a.test", "content of https://b.test", "content of https://a.test"],
        )
        self.assertEqual(sorted(c[0] for c in crawler.calls), ["https://a.test", "https://b.test"])
        self.assertEqual(crawler.calls[0][1:], (500,))  # max_chars
        self.run_crawl(crawler, ["https://c.test"])
        self.assertEqual(crawler.calls[-1][1:], (30000,))  # default

    def test_one_failing_page_does_not_hide_the_others(self):
        def behaviour(url):
            if "bad" in url:
                raise RuntimeError("HTTPError 500 with Bearer abcdefghijkl")
            return {"url": url, "content": "ok"}

        out = self.run_crawl(FakeCrawler(behaviour), ["https://good.test", "https://bad.test", "ftp://x.test", " "])
        self.assertEqual(out[0]["content"], "ok")
        self.assertIn("RuntimeError", out[1]["error"])
        self.assertNotIn("abcdefghijkl", out[1]["error"])
        self.assertIn("only http and https", out[2]["error"])
        self.assertIn("non-empty", out[3]["error"])

    def test_invalid_pages_never_reach_the_service(self):
        crawler = FakeCrawler()
        self.run_crawl(crawler, ["ftp://x.test", "file:///etc/passwd", 5, "http://" + "a" * 3000])
        self.assertEqual(crawler.calls, [])

    def test_input_validation(self):
        for urls, max_chars in (
            ([], 10),
            ("https://a.test", 10),
            (["https://a.test"] * 2, 0),
            (["https://a.test"], 10**9),
            (["https://a.test"], True),
        ):
            with self.assertRaises(common.ToolError, msg=repr((urls, max_chars))):
                self.run_crawl(FakeCrawler(), urls, max_chars)
        with mock.patch.dict(os.environ, {"ALPHASEEK_CRAWL_MAX_URLS": "2"}), self.assertRaises(common.ToolError):
            self.run_crawl(FakeCrawler(), ["https://a.test", "https://b.test", "https://c.test"])

    def test_a_slow_page_times_out(self):
        gate = threading.Event()

        class Slow(FakeCrawler):
            def fetch(self, url, max_chars):
                future = mock.Mock()
                future.get = lambda: gate.wait(5)
                return future

        with mock.patch.dict(os.environ, {"ALPHASEEK_CRAWL_TIMEOUT": "1"}):
            out = self.run_crawl(Slow(), ["https://slow.test"])
        gate.set()
        self.assertIn("timed out", out[0]["error"])


class ClusterTests(unittest.TestCase):
    MODULES = ("runtime", "crawler")

    def setUp(self):
        for name in self.MODULES:
            sys.modules.pop(name, None)
        self.addCleanup(lambda: [sys.modules.pop(name, None) for name in self.MODULES])

    def fake_app(self):
        calls = {}
        app = types.ModuleType("flamepy.app")

        class Definition:
            def __init__(self, options, cls):
                self.options, self.cls = options, cls

            def remote(self, *args, **kwargs):
                instance = types.SimpleNamespace(options=self.options, cls=self.cls.__name__, closed=False)
                instance.close = lambda: setattr(instance, "closed", True)
                return instance

        app.init = lambda name, python_version=None: calls.update(init=(name, python_version))
        app.service = lambda **options: lambda cls: Definition(options, cls)
        app.destroy = lambda: calls.update(destroyed=True)
        return app, calls

    def test_server_initializes_the_app_then_declares_and_shares_one_service(self):
        app, calls = self.fake_app()
        with (
            mock.patch.dict(sys.modules, {"flamepy": types.ModuleType("flamepy"), "flamepy.app": app}),
            mock.patch.dict(os.environ, {"ALPHASEEK_CRAWLER_WARMUP": "2"}),
            mock.patch.object(flame.os, "chdir") as chdir,
        ):
            cluster = flame.Cluster()
            first, second = cluster.crawler(), cluster.crawler()
            cluster.close()
        self.assertIs(first, second)
        self.assertEqual(calls["init"], (cluster.name, "3.12"))
        chdir.assert_called_once_with(common.ROOT)
        self.assertEqual((first.cls, first.options), ("Crawler", {"resreq": "cpu=1,mem=1g", "warmup": 2}))
        self.assertTrue(first.closed and calls["destroyed"])

    def test_an_executor_imports_plain_classes_and_never_initializes_an_app(self):
        with (
            mock.patch.dict(os.environ, {"FLAME_INSTANCE_ENDPOINT": "/tmp/x.sock"}),
            mock.patch.dict(sys.modules, {"flamepy": None, "flamepy.app": None}),
        ):
            import crawler
            import runtime
        self.assertIsNone(runtime.app)
        self.assertFalse(hasattr(crawler.Crawler, "remote"))

    def test_a_failed_fetch_returns_the_reason_instead_of_raising(self):
        # Flame hides the cause of a task that raised, so the service reports failures as results.
        with (
            mock.patch.dict(os.environ, {"FLAME_INSTANCE_ENDPOINT": "/tmp/x.sock"}),
            mock.patch.dict(sys.modules, {"flamepy": None, "flamepy.app": None}),
        ):
            import crawler

        def refuse(url, **kwargs):
            raise fetch.Blocked("localhost resolves to a non-public address")

        with mock.patch.object(fetch, "fetch_page", refuse), mock.patch("builtins.print"):
            out = crawler.Crawler().fetch("http://localhost/", 100)
        self.assertEqual(out["url"], "http://localhost/")
        self.assertEqual(out["error"], "Blocked: localhost resolves to a non-public address")

    def test_application_name_follows_the_executor_code(self):
        self.assertRegex(flame.Cluster().name, r"^alphaseek-crawler-[0-9a-f]{10}$")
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

    def test_bearer_token_required_except_healthz(self):
        self.assertEqual(self.call("/healthz"), 200)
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


class HttpTests(unittest.TestCase):
    def test_streamable_http_lists_the_tool_behind_auth(self):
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
            names = [tool["name"] for tool in response.json()["result"]["tools"]]
        self.assertEqual(names, ["crawl"])


if __name__ == "__main__":
    unittest.main()
