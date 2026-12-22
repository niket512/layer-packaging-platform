"""The box marketplace at /find/ (find_market.py), against the demo factories."""
import base64
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from unittest import mock
from pathlib import Path

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import analytics  # noqa: E402
import db  # noqa: E402
import find_market  # noqa: E402
import llm  # noqa: E402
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

    def test_an_instant_estimate_is_a_range_with_no_breakdown(self):
        spec = {"design": "0427", "style": "mailer", "material": "corrugated", "ply": 3, "flute": "E",
                "inner_dims": [200, 150, 60], "print_method": "offset", "finish": "matte_lam"}
        out = json.loads(self.call("/api/find/estimate", {"spec": spec, "quantity": 1000})[1])["estimate"]
        self.assertEqual(set(out), {"per_box", "order", "one_time", "gst_pct"})   # no rates, no cost lines
        low, high = out["per_box"]
        self.assertTrue(0 < low < high)
        fewer = json.loads(self.call("/api/find/estimate", {"spec": spec, "quantity": 200})[1])["estimate"]
        self.assertGreaterEqual(fewer["per_box"][0], low)
        for spec_ in ({"design": "TUCK", "style": "tuck_end", "material": "carton", "backing": "card", "carton_board": "sbs",
                       "carton_gsm": 300, "inner_dims": [60, 60, 120], "print_method": "offset"},
                      {"design": "R-LID", "material": "rigid", "greyboard_mm": "2.0", "wrap": "art",
                       "inner_dims": [200, 150, 60], "print_method": "offset"}):
            self.assertIsNotNone(json.loads(self.call("/api/find/estimate", {"spec": spec_, "quantity": 500})[1])["estimate"])
        for bad in ({"spec": spec, "quantity": 0}, {"spec": {**spec, "inner_dims": [1, 1]}, "quantity": 500}, {"quantity": 500}):
            with self.assertRaises(urllib.error.HTTPError):
                self.call("/api/find/estimate", bad)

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


    def test_a_brands_own_files_are_read_once_and_only_plain_facts_come_back(self):
        pdf = "data:application/pdf;base64," + base64.b64encode(b"%PDF-1.4 test").decode()
        sent = []

        def fake(messages, **_kw):
            sent.append(messages[0]["content"])
            return ({"what": "Rigid box, call +91 98450 12345", "type": "rigid", "size_mm": [294.9, 210.8, 76.2],
                     "size_printed": True, "size_is": "outside", "paper": "170 gsm art paper", "finish": "not stated",
                     "print": "see www.example.com", "quantity": "lots", "price": 90}, "test-model")
        with mock.patch.object(llm, "available", return_value=True), mock.patch.object(llm, "chat_json", fake):
            r = json.loads(self.call("/api/find/read", {"files": [{"name": "die.pdf", "data_url": pdf}]})[1])["read"]
        self.assertEqual(sent[0][1]["type"], "file")
        self.assertEqual((r["type"], r["size_mm"], r["paper"]), ("rigid", [294.9, 210.8, 76.2], "170 gsm art paper"))
        self.assertEqual((r["what"], r["print"], r["finish"], r["quantity"]), ("Rigid box, call", "see", None, None))
        self.assertNotIn("price", r)

        guessed = find_market._clean_read({"type": "castle", "size_mm": [10, 10, 10], "size_printed": False}, True)
        self.assertEqual((guessed["type"], guessed["size_mm"]), (None, None))
        sketch = {"size_mm": [140, 115, 55], "size_printed": True}          # no PDF: the brand types the size
        self.assertIsNone(find_market._clean_read(sketch, False)["size_mm"])
        with mock.patch.object(llm, "available", return_value=False):
            off = self.call("/api/find/read", {"files": [{"data_url": pdf}]})[1]
            self.assertEqual(json.loads(off), {"read": None, "why": "off"})
        exe = "data:application/pdf;base64," + base64.b64encode(b"MZ not a pdf").decode()
        for bad in ([], [{"data_url": exe}], [{"data_url": "data:text/html;base64,PGI+"}], [{"data_url": pdf}] * 5):
            with self.assertRaises(urllib.error.HTTPError):
                self.call("/api/find/read", {"files": bad})


if __name__ == "__main__":
    unittest.main()
