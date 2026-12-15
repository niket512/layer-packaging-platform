"""Quote a job (agent J): saved jobs, the WhatsApp quote text and the public share page /q/<token>.
Jobs are private to the factory: never in /api/asks, the console, the funnel or another factory's list. The share
page shows the price breaks and terms, never rates, the cost split or the lead's message. adjust_pct changes only the
job's outputs. Run from quote-studio/backend:  QS_QUIET=1 python3 -m unittest tests.test_maker_jobs -v"""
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

import analytics  # noqa: E402
import db  # noqa: E402
import maker_jobs as MJ  # noqa: E402
import server  # noqa: E402

FORM = {"material": "corrugated", "design": "0427", "inner_dims": [250, 180, 80], "quantity": 1000, "ply": 3,
        "flute": "E", "strength": "standard", "board_colour": "kraft", "print_method": "flexo", "print_colours": 1,
        "print_sides": "outside", "coverage": "logo", "finish": "none", "extras": [], "insert": "none",
        "items_per_box": 1, "features": [], "design_status": "new"}
LEAD = "Hi, need 1000 mailer 250x180x80 1 colour, call 9876543210 rahul@example.com"


def route(method, path, body=None):
    for meth, rx, fn in server.ROUTES:
        m = re.fullmatch(rx, path)
        if m and meth == method:
            return fn(m.groups(), body or {})
    raise LookupError(f"{method} {path}")


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = tempfile.mkdtemp()
        db.UPLOADS = Path(d) / "uploads"
        db.init(Path(d) / "t.db")
        server.seed()
        cls.result = server.h_maker_test(["MK-KAVERI"], {"fields": FORM})

    def make(self, mid="MK-KAVERI", **kw):
        return route("POST", f"/api/makers/{mid}/jobs", {"form": FORM, "result": self.result, "lead_text": LEAD, **kw})


class Crud(Base):
    def test_create_list_get_patch_delete(self):
        j = self.make(name="Rahul candles")
        self.assertTrue(j["id"].startswith("JOB-"))
        self.assertEqual(j["name"], "Rahul candles")
        self.assertEqual(j["form"], FORM)
        self.assertEqual(j["lead_text"], LEAD)
        self.assertEqual(j["qty"], 1000)
        self.assertAlmostEqual(j["price_per_box"], self.result["breaks"][0]["per_box"])
        lst = route("GET", "/api/makers/MK-KAVERI/jobs")["jobs"]
        self.assertEqual(lst[0]["id"], j["id"])                                 # latest first
        self.assertEqual(set(lst[0]) >= {"id", "name", "created", "summary", "price_per_box", "qty"}, True)
        self.assertNotIn("lead_text", lst[0])
        self.assertIn("Mailer", lst[0]["summary"])
        full = route("GET", f"/api/makers/MK-KAVERI/jobs/{j['id']}")
        self.assertEqual(full["result"]["breaks"][0]["qty"], 1000)
        p = route("PATCH", f"/api/makers/MK-KAVERI/jobs/{j['id']}", {"name": "Renamed", "adjust_pct": -5})
        self.assertEqual((p["name"], p["adjust_pct"]), ("Renamed", -5))
        route("DELETE", f"/api/makers/MK-KAVERI/jobs/{j['id']}")
        with self.assertRaises(server.ApiError) as e:
            route("GET", f"/api/makers/MK-KAVERI/jobs/{j['id']}")
        self.assertEqual(e.exception.code, 404)

    def test_default_name_and_limit(self):
        j = self.make()
        self.assertIn("250×180×80 mm", j["name"])
        self.assertLessEqual(len(route("GET", "/api/makers/MK-KAVERI/jobs")["jobs"]), MJ.MAX_JOBS)

    def test_snapshot_drops_rates(self):
        j = self.make()
        blob = json.dumps(route("GET", f"/api/makers/MK-KAVERI/jobs/{j['id']}")["result"])
        for k in ("per_kg", "routing", "inr_m2", "machine_hours", "setup_inr", "layers"):
            self.assertNotIn(k, blob)

    def test_bad_input(self):
        for body in ({"form": FORM}, {"form": FORM, "result": self.result, "adjust_pct": 80},
                     {"form": "x", "result": self.result}):
            with self.assertRaises(server.ApiError) as e:
                route("POST", "/api/makers/MK-KAVERI/jobs", body)
            self.assertEqual(e.exception.code, 400)
        with self.assertRaises(server.ApiError):
            route("POST", "/api/makers/MK-NOPE/jobs", {"form": FORM, "result": self.result})


class Privacy(Base):
    def test_jobs_stay_out_of_asks_console_funnel_and_other_factories(self):
        j = self.make(name="SECRETJOB")
        before = analytics.funnel({})
        self.assertEqual(db.asks(), [])
        self.assertEqual(route("GET", "/api/asks")["asks"], [])
        console = json.dumps(server.h_console(None, None))
        self.assertNotIn("SECRETJOB", console)
        self.assertNotIn(j["id"], console)
        self.assertNotIn("9876543210", console)
        self.assertEqual(db.briefs(), [])                                       # no brief until the factory taps
        self.assertEqual(route("GET", "/api/makers/MK-NANDI/jobs")["jobs"], [])
        with self.assertRaises(server.ApiError):
            route("GET", f"/api/makers/MK-NANDI/jobs/{j['id']}")
        with self.assertRaises(server.ApiError):
            route("DELETE", f"/api/makers/MK-NANDI/jobs/{j['id']}")
        after = analytics.funnel({"internal": "1"})
        self.assertNotIn(j["id"], json.dumps(after))
        self.assertEqual({k: v for k, v in analytics.funnel({}).items() if k != "window"},
                         {k: v for k, v in before.items() if k != "window"})

    def test_job_routes_need_the_admin_key(self):
        for meth, path in (("GET", "/api/makers/MK-KAVERI/jobs"), ("POST", "/api/makers/MK-KAVERI/jobs/JOB-1/share"),
                           ("POST", "/api/makers/MK-KAVERI/quote-text")):
            self.assertTrue(server.admin_route(meth, path))

    def test_to_snaplogo_only_on_tap(self):
        j = self.make(name="Hand over")
        r = route("POST", f"/api/makers/MK-KAVERI/jobs/{j['id']}/to-snaplogo")
        b = db.brief_get(r["brief_id"])
        self.assertEqual(b["data"]["source"], "factory_lead")
        self.assertEqual(b["status"], "submitted")
        self.assertEqual(b["internal"], 1)                                      # not a brand visit: out of the funnel
        self.assertEqual(b["data"]["fields"]["inner_dims"]["value"], [250, 180, 80])
        for br in self.result["breaks"]:                                         # the factory's price stays with it
            self.assertNotIn(f"{br['per_box']}", json.dumps(b["data"]))
        again = route("POST", f"/api/makers/MK-KAVERI/jobs/{j['id']}/to-snaplogo")
        self.assertEqual((again["brief_id"], again["already"]), (r["brief_id"], True))


class Outputs(Base):
    def test_quote_text(self):
        t = route("POST", "/api/makers/MK-KAVERI/quote-text", {"form": FORM, "result": self.result})["text"]
        self.assertTrue(t.startswith("*Quote – Kaveri"))
        self.assertIn("250×180×80 mm inside", t)
        self.assertIn("3-ply E-flute", t)
        self.assertIn("1-colour flexo", t)
        for b in self.result["breaks"]:
            self.assertIn(f"{b['qty']:,} pcs: ₹{b['per_box']:,.2f} a box", t)
        self.assertIn("Plates: ₹", t)                                    # 17 Dec (QUOTE_JOB_CHARGES J6): each one-time on its own line
        self.assertIn("Die: ₹", t)
        self.assertIn("one-time", t)
        self.assertIn("GST 5% extra", t)
        self.assertIn(f"{self.result['terms']['lead_days']} working days", t)
        self.assertIn("valid 15 days", t)
        self.assertLess(len(t), 600)
        for leak in ("per kg", "split", "margin", "factor"):
            self.assertNotIn(leak, t.lower())

    def test_adjust_pct_changes_outputs_not_rates(self):
        rc_before = json.dumps(db.maker_get("MK-KAVERI")["data"], sort_keys=True)
        t = route("POST", "/api/makers/MK-KAVERI/quote-text",
                  {"form": FORM, "result": self.result, "adjust_pct": 10})["text"]
        b0 = self.result["breaks"][0]
        self.assertIn(f"₹{round(b0['per_box'] * 1.1, 2):,.2f} a box", t)
        j = self.make(adjust_pct=-10)
        self.assertAlmostEqual(j["price_per_box"], round(b0["per_box"] * 0.9, 2))
        self.assertAlmostEqual(j["result"]["breaks"][0]["per_box"], b0["per_box"])   # snapshot keeps the real price
        self.assertEqual(json.dumps(db.maker_get("MK-KAVERI")["data"], sort_keys=True), rc_before)
        again = server.h_maker_test(["MK-KAVERI"], {"fields": FORM})
        self.assertEqual(again["selected"]["per_box"], self.result["selected"]["per_box"])
        url = route("POST", f"/api/makers/MK-KAVERI/jobs/{j['id']}/share")["url"]
        code, page = MJ.share_page(url.split("/")[-1])
        self.assertIn(f"₹{round(b0['per_box'] * 0.9, 2):,.2f}", page.decode())

    def test_quote_text_needs_a_price(self):
        with self.assertRaises(server.ApiError):
            route("POST", "/api/makers/MK-KAVERI/quote-text", {"form": FORM, "result": {"can_make": False}})


class SharePage(Base):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def get(self, path):
        try:
            with urllib.request.urlopen(self.base + path, timeout=20) as r:
                return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read().decode()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read().decode()

    def test_share_page_shows_quote_hides_rates(self):
        j = self.make(name="Share me")
        s = route("POST", f"/api/makers/MK-KAVERI/jobs/{j['id']}/share")
        token = s["url"].split("/")[-1]
        self.assertGreaterEqual(len(token), 20)
        self.assertEqual(route("POST", f"/api/makers/MK-KAVERI/jobs/{j['id']}/share")["url"], s["url"])  # stable
        code, h, page = self.get(s["url"])
        self.assertEqual(code, 200)
        self.assertIn("text/html", h["content-type"])
        self.assertEqual(h.get("x-robots-tag"), "noindex")
        self.assertIn("Kaveri", page)
        self.assertIn("250×180×80 mm", page)
        for b in self.result["breaks"]:
            self.assertIn(f"₹{b['per_box']:,.2f}", page)
        self.assertIn("GST", page)
        self.assertIn("Valid till", page)
        self.assertIn("<svg", page)                                             # box sketch and dieline
        self.assertIn("/q/q.css", page)
        for leak in ("per_kg", "Board (bought", "cost_split", "Cost split", "9876543210", "rahul@", "factor",
                     "routing", "margin", "Printing</"):
            self.assertNotIn(leak, page)
        for label in [c["label"] for c in self.result["selected"]["cost_split"] if len(c["label"]) > 8]:
            self.assertNotIn(label, page)
        self.assertEqual(self.get("/q/q.css")[0], 200)
        self.assertEqual(self.get("/q/q.js")[0], 200)

    def test_bad_token_expired_and_revoked(self):
        self.assertEqual(self.get("/q/" + "A" * 22)[0], 404)
        self.assertEqual(self.get("/q/short")[0], 404)
        j = self.make()
        url = route("POST", f"/api/makers/MK-KAVERI/jobs/{j['id']}/share")["url"]
        db.ex("update maker_jobs set share_expires=? where id=?", (db.now() - 1, j["id"]))
        code, _, page = self.get(url)
        self.assertEqual(code, 410)
        self.assertNotIn("₹", page)
        route("POST", f"/api/makers/MK-KAVERI/jobs/{j['id']}/share")             # re-share renews
        self.assertEqual(self.get(url)[0], 200)
        route("DELETE", f"/api/makers/MK-KAVERI/jobs/{j['id']}")                  # delete revokes
        self.assertEqual(self.get(url)[0], 404)


if __name__ == "__main__":
    unittest.main()
