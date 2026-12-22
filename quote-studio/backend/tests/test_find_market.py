"""The box marketplace at /find/ (find_market.py), against the demo factories."""
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import analytics  # noqa: E402
import db  # noqa: E402
import server  # noqa: E402


class FindMarket(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.configure()
        db.init()
        server.seed()
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def call(self, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data, {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.headers, r.read()

    def test_page_is_served_unlisted_and_can_be_framed_by_the_site(self):
        headers, page = self.call("/find/")
        self.assertIn(b"app.js", page)
        self.assertIn("https://snaplogo.in", headers["Content-Security-Policy"])
        self.assertEqual(headers["X-Robots-Tag"], "noindex")

    def test_options(self):
        materials = json.loads(self.call("/api/find/options")[1])["materials"]
        self.assertIn("corrugated", materials)
        self.assertIn("rigid", materials)

    def test_recommends_a_box_and_the_factories_that_can_make_it_with_no_money(self):
        raw = self.call("/api/find/recommend",
                        {"text": "1,000 boxes for soy candles sent by courier, delivered to Pune"})[1]
        out = json.loads(raw)
        self.assertEqual(out["spec"]["material"], "corrugated")
        self.assertTrue(all(p.get("why") for p in out["parts"]))
        self.assertTrue(any(m["can"] for m in out["makers"]))
        self.assertTrue(all(m["why"] for m in out["makers"] if not m["can"]))
        for word in (b'"per_box"', b'price', b'_inr', "₹".encode()):
            self.assertNotIn(word, raw)

    def test_real_makers_can_be_asked_for_anything_the_studio_knows(self):
        cat = json.loads(self.call("/api/find/catalogue")[1])
        self.assertIn("soft_touch", cat["finishes"])
        self.assertIn("magnet_ribbon", cat["materials"]["rigid"]["closure"])
        raw = self.call("/api/find/recommend",
                        {"text": "300 rigid gift hamper boxes", "any_maker": True,
                         "fields": {"material": "rigid", "closure": "magnet_ribbon", "finish": "soft_touch"}})[1]
        out = json.loads(raw)
        self.assertEqual((out["spec"]["closure"], out["spec"]["finish"]), ("magnet_ribbon", "soft_touch"))
        self.assertEqual((out["makers"], out["limits"], out["scarce"]), ([], [], {}))     # the page matches them
        self.assertIn(out["spec"]["print_method"], cat["materials"]["rigid"]["prints"])
        for word in (b'"per_box"', b'price', b'_inr', "₹".encode()):
            self.assertNotIn(word, raw)
    def test_a_tap_on_a_maker_is_counted_and_our_own_is_not(self):
        def tap(n, how, internal=False):
            self.call("/api/events", {"anon_id": f"a-brand000{n}", "internal": internal, "events": [
                {"event_id": f"find-{n}-{how}", "name": "maker_contact", "path": "find",
                 "props": {"maker": "Test Boxes", "maker_id": 1, "how": how}}]})
        tap(1, "whatsapp")
        tap(2, "whatsapp")
        tap(2, "website")
        tap(3, "call", internal=True)
        rows = analytics.funnel({})["q11_find_contacts"]
        self.assertEqual([(r["maker"], r["whatsapp"], r["calls"], r["website"], r["brands"]) for r in rows],
                         [("Test Boxes", 2, 0, 1, 2)])


if __name__ == "__main__":
    unittest.main()
