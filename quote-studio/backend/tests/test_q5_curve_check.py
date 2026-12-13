"""Quotation phase Q5 (QUOTATION_BUILD_PLAN_2026-12-13): a price curve per box-type tab, and a two-point check in Quote a job.
The check compares the factory's real price at two quantities with ours and suggests ONE change, never applying it. No price
moves: proved against quote-studio-snapshots/2026-12-13-before-q5/. Run from quote-studio/backend."""
import copy
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["OPENAI_API_KEY"] = ""

import catalog  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402
from test_fixes import RSC, MAILER, saved_cards  # noqa: E402
from test_engine import fresh_db  # noqa: E402
from test_material_layer import SNAP_RUNNER, essentials, reference_specs  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-13-before-q5" / "backend"
INFO = {e["key"]: e for e in json.loads((ROOT / "web" / "maker" / "field_info.json").read_text())}
MAKERS = dict(catalog.DEMO_MAKERS)
TUCK = {"design": "TUCK", "material": "carton", "backing": "card", "carton_board": "gd2", "carton_gsm": 300,
        "inner_dims": [60, 60, 150], "print_method": "offset", "print_colours": 4, "finish": "matte_lam"}


def kaveri():
    return copy.deepcopy(pricing.full_rate_card(MAKERS["MK-KAVERI"]))


def ours(spec, rc, *qtys):
    q = pricing.quote({**spec, "quantity": qtys[0]}, rc, breaks=list(qtys))
    return [b["per_box"] for b in q["breaks"]]


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-Q5 code not found")
class ZeroPriceChange(unittest.TestCase):
    def test_every_card_and_brief_prices_as_before(self):
        cards = [rc for _m, rc in catalog.DEMO_MAKERS] + [rc for _n, rc in saved_cards()]
        js = [(sp, rc) for rc in cards for sp in reference_specs() + [RSC, MAILER, TUCK]]
        r = subprocess.run([sys.executable, "-c", SNAP_RUNNER], input=json.dumps([[sp, rc] for sp, rc in js]), capture_output=True,
                           text=True, cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=1200)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        for (sp, rc), old in zip(js, json.loads(r.stdout)):
            with self.subTest(spec=sp.get("design"), maker=rc["profile"].get("name")):
                self.assertEqual(essentials(pricing.quote(sp, rc)), essentials(old))


class TwoPointHint(unittest.TestCase):
    def setUp(self):
        old = pricing.CALIBRATION_ON                     # on in the product; test_engine and test_test_calibrate leave it off, so set it here
        pricing.CALIBRATION_ON = True
        self.addCleanup(setattr, pricing, "CALIBRATION_ON", old)
        self.rc = kaveri()
        self.o1, self.o5 = ours(TUCK, self.rc, 1000, 5000)

    def hint(self, y1, y5, rc=None):
        return pricing.two_point_hint(TUCK, rc or self.rc, (1000, round(y1, 2)), (5000, round(y5, 2)))

    def test_matching_prices_need_nothing(self):
        h = self.hint(self.o1, self.o5)
        self.assertEqual((h["ok"], h["kind"]), (True, "ok"))
        self.assertEqual([p["gap_pct"] for p in h["points"]], [0.0, 0.0])

    def test_one_factor_when_the_gap_is_the_same_at_both(self):
        h = self.hint(self.o1 * 1.1, self.o5 * 1.1)
        self.assertEqual(h["kind"], "calibration")
        # applying the factor makes ours match theirs at both quantities (within the 3% the rule allows)
        rc = copy.deepcopy(self.rc)
        rc["calibration"]["factor"] = h["factor"]
        new1, new5 = ours(TUCK, rc, 1000, 5000)
        self.assertAlmostEqual(new1 / (self.o1 * 1.1), 1, delta=0.03)
        self.assertAlmostEqual(new5 / (self.o5 * 1.1), 1, delta=0.03)

    def test_a_margin_break_when_the_gaps_differ_and_it_can_close_them(self):
        h = self.hint(self.o1, self.o5 * 1.2)
        self.assertEqual((h["kind"], h["at"]), ("margin_break", 5000))
        self.assertGreater(h["margin_pct"], h["from_margin_pct"])
        rc = copy.deepcopy(self.rc)
        rc["commercial"]["margin_by_qty"] = [{"min_qty": h["at"], "margin_pct": h["margin_pct"]}]
        self.assertAlmostEqual(ours(TUCK, rc, 1000, 5000)[1] / round(self.o5 * 1.2, 2), 1, delta=0.01)       # matches theirs at 5,000
        self.assertEqual(ours(TUCK, rc, 1000, 5000)[0], self.o1)                                          # and leaves 1,000 alone

    def test_a_step_when_a_margin_break_would_have_to_go_below_zero(self):
        h = self.hint(self.o1, self.o5 * 0.55)
        self.assertEqual(h["kind"], "step")
        self.assertIn(h["step_key"], ("corrugation", "cutting", "joining", "print", "finishing"))
        self.assertIn("By quantity", h["message"])

    def test_the_order_of_the_two_points_does_not_matter(self):
        a = pricing.two_point_hint(TUCK, self.rc, (1000, round(self.o1, 2)), (5000, round(self.o5 * 1.2, 2)))
        b = pricing.two_point_hint(TUCK, self.rc, (5000, round(self.o5 * 1.2, 2)), (1000, round(self.o1, 2)))
        self.assertEqual(a, b)

    def test_it_never_changes_the_card(self):
        before = json.dumps(self.rc, sort_keys=True)
        self.hint(self.o1, self.o5 * 1.2)
        self.hint(self.o1 * 1.1, self.o5 * 1.1)
        self.assertEqual(json.dumps(self.rc, sort_keys=True), before)

    def test_bad_input_is_refused(self):
        for p1, p2 in (((1000, 5), (1000, 6)), ((1000, 0), (5000, 5)), ((1000, 5), (5000, -1)), ((0, 5), (5000, 5))):
            h = pricing.two_point_hint(TUCK, self.rc, p1, p2)
            self.assertFalse(h["ok"], (p1, p2))
        nothing = copy.deepcopy(self.rc)
        nothing["capability"]["materials"] = ["rigid"]
        self.assertFalse(pricing.two_point_hint(TUCK, nothing, (1000, 5), (5000, 4))["ok"])

    def test_it_reads_the_card_as_it_is_now_calibration_included(self):
        rc = copy.deepcopy(self.rc)
        rc["calibration"]["factor"] = 1.2
        c1, c5 = ours(TUCK, rc, 1000, 5000)
        h = pricing.two_point_hint(TUCK, rc, (1000, c1), (5000, c5))
        self.assertEqual(h["kind"], "ok")


class Endpoint(unittest.TestCase):
    def setUp(self):
        fresh_db()                                   # never the real local database

    def call(self, body):
        return server.h_maker_two_point(("MK-KAVERI",), body)

    def test_a_spec_and_two_points_give_the_hint(self):
        o1, o5 = ours(TUCK, kaveri(), 1000, 5000)
        r = self.call({"spec": TUCK, "points": [[1000, o1], [5000, o5 * 1.2]]})
        self.assertEqual((r["ok"], r["kind"]), (True, "margin_break"))

    def test_a_draft_card_is_used_when_sent(self):
        rc = kaveri()
        rc["commercial"]["margin_pct"] = 40
        o1, o5 = ours(TUCK, kaveri(), 1000, 5000)
        r = self.call({"spec": TUCK, "data": rc, "points": [[1000, o1], [5000, o5]]})
        self.assertNotEqual(r["kind"], "ok")                      # ours moved with the draft margin, so it differs from the published one

    def test_bad_bodies_are_400s(self):
        for body in ({"points": [[1000, 5], [5000, 4]]}, {"spec": TUCK}, {"spec": TUCK, "points": [[1000, 5]]},
                     {"spec": TUCK, "points": [["a", 5], [5000, 4]]}):
            with self.assertRaises(server.ApiError) as cm:
                self.call(body)
            self.assertEqual(cm.exception.code, 400, body)

    def test_the_route_is_registered(self):
        self.assertTrue(any(r[1].endswith("/two-point") and r[2] is server.h_maker_two_point for r in server.ROUTES))


class CurveSections(unittest.TestCase):
    def test_each_box_type_tab_has_one_price_curve(self):
        for tab in ("corrugated", "carton", "rigid"):
            secs = [s for s in catalog.RATE_SECTIONS if s.get("special") == "curve" and s.get("tab") == tab]
            self.assertEqual([s["id"] for s in secs], ["curve_" + tab])
            self.assertEqual(secs[0]["fields"], [])
            self.assertEqual(secs[0]["view"], "quote")

    def test_the_explanations_exist(self):
        self.assertLessEqual(len(INFO["qty_rates"]["text"].split()), 35)

    def test_the_page_has_both_pieces(self):
        js = (ROOT / "web" / "maker" / "maker.js").read_text()
        for needle in ("function curveBlock", "const CURVE_QTYS = [500, 1000, 2000, 5000, 10000]", "function twoPointBlock", "api.twoPoint",
                       "Check against two of your prices", "refreshCurves()"):
            self.assertIn(needle, js)
        self.assertIn("twoPoint:", (ROOT / "web" / "shared" / "api.js").read_text())


if __name__ == "__main__":
    unittest.main()
