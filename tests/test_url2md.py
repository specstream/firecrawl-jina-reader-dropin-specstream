"""Offline tests: a local fake answers /v1/extract, the Firecrawl scrape route and the Jina Reader route.

    python -m unittest discover -s tests -v
"""

import contextlib
import io
import json
import os
import pathlib
import sys
import tempfile
import threading
import unittest
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import url2md  # noqa: E402

SEEN = []


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, status, body):
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def keyed(self):
        return self.headers.get("Authorization") == "Bearer test_key_placeholder"

    def do_GET(self):
        SEEN.append(("GET", self.path, None))
        if not self.keyed():
            return self.send(401, {"data": None, "code": 401, "name": "AuthenticationFailedError", "message": "Missing API key."})
        target = urllib.parse.unquote(self.path[len("/jina/"):])
        if "empty" in target:
            return self.send(200, {"code": 200, "data": {"title": None, "url": target, "content": ""}})
        return self.send(200, {"code": 200, "status": 20000, "data": {"title": "Jina page", "url": target, "content": "# Jina page\n\nBody."}})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
        SEEN.append(("POST", self.path, body))
        if not self.keyed():
            return self.send(401, {"success": False, "error": "Missing API key."})
        if self.path in ("/firecrawl/v2/scrape", "/v2/scrape"):  # firecrawl-py calls /v2/scrape at the host root
            return self.send(200, {"success": True, "data": {"markdown": "# Fire page", "metadata": {"title": "Fire page", "sourceURL": body["url"], "statusCode": 200}}})
        if self.path == "/v1/extract":
            results = []
            for u in body["urls"]:
                if "blocked" in u:
                    results.append({"url": u, "status": "blocked", "title": None, "text": "", "published": None})
                else:
                    results.append({"url": u, "status": "ok", "title": "Page", "text": f"# Page\n\n{u}", "published": None if "old" not in u else "2019-04-01"})
            return self.send(200, {"data": {"request_id": "r", "results": results, "took_ms": 500, "price_usd": 0.0008}})
        return self.send(404, {"error": {"message": "no route"}})


class Url2MdTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        url2md.API = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        SEEN.clear()
        os.environ["SPECSTREAM_API_KEY"] = "test_key_placeholder"

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = url2md.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_extract_to_stdout(self):
        code, out, err = self.run_main("https://example.com/a")
        self.assertEqual(code, 0)
        self.assertIn("# Page", out)
        self.assertEqual(SEEN[0][2], {"urls": ["https://example.com/a"], "format": "markdown"})

    def test_firecrawl_route(self):
        code, out, _ = self.run_main("https://example.com/a", "--via", "firecrawl")
        self.assertEqual((code, out.strip()), (0, "# Fire page"))
        self.assertEqual(SEEN[0][:2], ("POST", "/firecrawl/v2/scrape"))
        self.assertEqual(SEEN[0][2]["formats"], ["markdown"])

    def test_jina_route_and_empty_page(self):
        code, out, _ = self.run_main("https://example.com/a?x=1", "--via", "jina")
        self.assertEqual(code, 0)
        self.assertEqual(SEEN[0][1], "/jina/https://example.com/a?x=1")
        self.assertIn("# Jina page", out)
        code, _, err = self.run_main("https://example.com/empty", "--via", "jina")
        self.assertEqual(code, 1)
        self.assertIn("empty", err)

    def test_batches_of_20_to_files_with_blocked_and_published(self):
        with tempfile.TemporaryDirectory() as folder:
            source = os.path.join(folder, "urls.txt")
            urls = [f"https://site.example/p{i}" for i in range(23)] + ["https://blocked.example/", "https://site.example/old"]
            pathlib.Path(source).write_text("# a comment\n\n" + "\n".join(urls) + "\n", encoding="utf-8")
            code, _, err = self.run_main("--from", source, "--out", os.path.join(folder, "pages"))
            self.assertEqual(code, 0)
            self.assertEqual([len(call[2]["urls"]) for call in SEEN], [20, 5])
            files = sorted(os.listdir(os.path.join(folder, "pages")))
            self.assertEqual(len(files), 25)
            old = pathlib.Path(folder, "pages", "site-example-old.md").read_text(encoding="utf-8")
            self.assertIn('published: "2019-04-01"', old)
            blocked = pathlib.Path(folder, "pages", "blocked-example.md").read_text(encoding="utf-8")
            self.assertIn('status: "blocked"', blocked)
            self.assertNotIn("title:", blocked)
            self.assertIn("24 of 25 pages read", err)

    def test_refused_key_prints_the_routes_own_message(self):
        os.environ["SPECSTREAM_API_KEY"] = "wrong"
        code, _, err = self.run_main("https://example.com/a", "--via", "firecrawl")
        self.assertEqual(code, 1)
        self.assertIn("HTTP 401: Missing API key.", err)

    def test_no_key_stops_before_a_call(self):
        os.environ.pop("SPECSTREAM_API_KEY")
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            url2md.main(["https://example.com/a"])
        self.assertEqual(SEEN, [])

    def test_no_key_in_the_repo(self):
        self.assertIn("SPECSTREAM_API_KEY=your_specstream_key", (ROOT / ".env.example").read_text())
        for path in ROOT.rglob("*"):
            if path.is_file() and ".git" not in path.parts and path.suffix in {".py", ".md", ".example", ".sh", ".ts"}:
                self.assertNotRegex(path.read_text(encoding="utf-8"), r"ss_(live|test)_[A-Za-z0-9]{16,}", path)


if __name__ == "__main__":
    unittest.main()
