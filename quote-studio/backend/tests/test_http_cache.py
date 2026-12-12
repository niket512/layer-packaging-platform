"""Static caching and compression (research/mobile DECISION fix 10): gzip when accepted, versioned brand assets and
an import map (immutable for a year), ETag revalidation for the rest, no-store on /api.
Run from quote-studio/backend:  QS_QUIET=1 python3 -m unittest tests.test_http_cache -v"""
import gzip
import json
import os
import re
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

os.environ["OPENAI_API_KEY"] = ""
os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import db  # noqa: E402
import server  # noqa: E402

UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148"


class HttpCache(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = tempfile.mkdtemp()
        db.UPLOADS = Path(d) / "uploads"
        db.init(Path(d) / "t.db")
        server.seed()
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def get(self, path, headers=None):
        r = urllib.request.Request(self.base + path, headers={"User-Agent": UA, **(headers or {})})
        try:
            with urllib.request.urlopen(r, timeout=20) as resp:
                return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read()

    def test_gzip_when_accepted(self):
        code, h, body = self.get("/brand/brand.js", {"Accept-Encoding": "gzip, deflate, br"})
        self.assertEqual(code, 200)
        self.assertEqual(h.get("content-encoding"), "gzip")
        self.assertEqual(h.get("vary"), "Accept-Encoding")
        raw = gzip.decompress(body)
        self.assertEqual(raw, (server.WEB / "brand" / "brand.js").read_bytes())
        self.assertLess(len(body), len(raw) * 0.5)
        self.assertEqual(int(h["content-length"]), len(body))

    def test_no_gzip_without_accept(self):
        code, h, body = self.get("/brand/brand.js")
        self.assertEqual(code, 200)
        self.assertNotIn("content-encoding", h)
        self.assertEqual(body, (server.WEB / "brand" / "brand.js").read_bytes())

    def test_api_gzip_and_no_store(self):
        code, h, body = self.get("/api/catalog", {"Accept-Encoding": "gzip"})
        self.assertEqual(code, 200)
        self.assertEqual(h.get("cache-control"), "no-store")
        self.assertEqual(h.get("content-encoding"), "gzip")
        self.assertIn("enums", json.loads(gzip.decompress(body)))
        code, h, _ = self.get("/api/health")
        self.assertEqual(h.get("cache-control"), "no-store")

    def test_small_responses_are_not_compressed(self):
        code, h, body = self.get("/api/health", {"Accept-Encoding": "gzip"})
        if len(body) <= 1024:
            self.assertNotIn("content-encoding", h)

    def test_unversioned_static_revalidates_with_etag(self):
        code, h, _ = self.get("/shared/util.js")
        self.assertEqual(h.get("cache-control"), "no-cache")
        etag = h.get("etag")
        self.assertTrue(etag)
        code, h2, body = self.get("/shared/util.js", {"If-None-Match": etag})
        self.assertEqual(code, 304)
        self.assertEqual(body, b"")
        # the gzip variant has its own validator
        _, hg, _ = self.get("/shared/util.js", {"Accept-Encoding": "gzip"})
        self.assertNotEqual(hg.get("etag"), etag)

    def test_versioned_assets_are_immutable(self):
        code, h, _ = self.get("/shared/util.js?v=abc123")
        self.assertEqual(code, 200)
        self.assertIn("immutable", h.get("cache-control"))
        self.assertIn("max-age=31536000", h.get("cache-control"))

    def test_brand_page_versions_assets_and_maps_modules(self):
        code, h, body = self.get("/brand/")
        self.assertEqual(code, 200)
        self.assertEqual(h.get("cache-control"), "no-cache")
        page = body.decode()
        v = server.file_version(server.WEB / "brand" / "brand.js")
        self.assertIn(f'src="/brand/brand.js?v={v}"', page)
        self.assertRegex(page, r'href="/brand/brand\.css\?v=[0-9a-f]{10}"')
        m = re.search(r'<script type="importmap">(.*?)</script>', page)
        self.assertTrue(m)
        imports = json.loads(m.group(1))["imports"]
        for name in ("/shared/util.js", "/shared/boxart.js", "/brand/look.js", "/brand/ask.js"):
            self.assertRegex(imports[name], re.escape(name) + r"\?v=[0-9a-f]{10}$")
        self.assertLess(page.index("importmap"), page.index('type="module"'))
        self.assertLess(page.index("<meta charset"), page.index("importmap"))
        self.assertNotIn("Date.now() % 1e6", (server.WEB / "brand" / "brand.js").read_text())

    def test_version_follows_content(self):
        d = Path(tempfile.mkdtemp())
        f = d / "a.js"
        f.write_text("one")
        a = server.file_version(f)
        f.write_text("two!")
        self.assertNotEqual(a, server.file_version(f))

    def test_brand_link_page_is_versioned(self):
        code, h, body = self.get("/b/kaveri", {"Accept-Encoding": "gzip"})
        self.assertEqual(code, 200)
        page = gzip.decompress(body).decode() if h.get("content-encoding") == "gzip" else body.decode()
        self.assertIn('<script type="importmap">', page)
        self.assertIn("window.QS_LINK", page)
        self.assertEqual(h.get("cache-control"), "no-cache")

    def test_html_keeps_frame_headers(self):
        _, h, _ = self.get("/brand/")
        self.assertIn("frame-ancestors", h.get("content-security-policy", ""))


if __name__ == "__main__":
    unittest.main()
