"""Test and calibrate (factory workspace): the test brief is a brand brief, so a test price equals the brand's instant
price for the same brief; Rigid is testable at a factory that makes it; calibration reports before/after and is one
factor for every box type. Endpoints: POST /api/makers/<id>/test, …/test/options, …/calibrate (fields or spec)."""
import copy
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import catalog  # noqa: E402
import db  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402
import spec  # noqa: E402

MAKERS = dict(catalog.DEMO_MAKERS)

CASES = [   # (factory, fields as the workspace form sends them)
    ("MK-KAVERI", {"material": "corrugated", "design": "0427", "inner_dims": [250, 180, 80], "quantity": 1000,
                   "ply": 3, "flute": "E", "strength": "standard", "board_colour": "kraft", "print_method": "flexo",
                   "print_colours": 1, "print_sides": "outside", "coverage": "logo", "finish": "none", "extras": [],
                   "insert": "none", "items_per_box": 1, "features": [], "design_status": "new"}),
    ("MK-KAVERI", {"material": "carton", "backing": "card", "design": "TUCK", "inner_dims": [60, 60, 150],
                   "quantity": 2000, "carton_board": "fbb", "carton_gsm": 350, "print_method": "offset",
                   "print_colours": 4, "print_sides": "outside", "coverage": "full", "finish": "gloss_lam",
                   "extras": ["spot_uv"], "insert": "none", "items_per_box": 1, "features": [], "design_status": "new"}),
    ("MK-KAVERI", {"material": "carton", "backing": "flute", "design": "0427", "inner_dims": [300, 220, 50],
                   "quantity": 1000, "ply": 3, "flute": "E", "strength": "medium", "print_method": "offset",
                   "print_colours": 4, "print_sides": "outside", "coverage": "full", "finish": "gloss_lam",
                   "extras": [], "insert": "none", "items_per_box": 1, "features": [], "design_status": "new"}),
    ("MK-IVORY", {"material": "rigid", "design": "R-BOOK", "inner_dims": [200, 150, 60], "quantity": 500,
                  "greyboard_mm": 2.0, "wrap": "art", "closure": "magnet", "insert": "eva", "print_method": "offset",
                  "print_colours": 4, "print_sides": "outside", "coverage": "full", "finish": "matte_lam",
                  "extras": ["foil"], "design_status": "new"}),
    ("MK-IVORY", {"material": "rigid", "design": "R-DRAW", "inner_dims": [120, 90, 40], "quantity": 1000,
                  "greyboard_mm": 1.5, "wrap": "kraft", "closure": "ribbon", "insert": "none", "print_method": "none",
                  "print_colours": 0, "finish": "none", "extras": [], "design_status": "repeat"}),
    ("MK-NANDI", {"material": "corrugated", "design": "0201", "inner_dims": [400, 300, 250], "quantity": 500,
                  "ply": 5, "strength": "heavy", "board_colour": "kraft", "print_method": "flexo",
                  "print_colours": 2, "print_sides": "outside", "coverage": "partial", "finish": "none",
                  "extras": [], "insert": "none", "items_per_box": 1, "features": ["handle_holes"],
                  "design_status": "new", "quantity_breaks": [1000, 3000]}),
]


def fresh_db():
    d = tempfile.mkdtemp()
    db.UPLOADS = Path(d) / "uploads"
    db.init(Path(d) / "t.db")
    for mid, data in catalog.DEMO_MAKERS:
        db.maker_put(mid, data)


def brand_price(mid, fields):
    """The brand studio's instant price for this brief at this factory: a scoped brief, the fields set by the brand."""
    b = {"fields": {}, "assets": {}, "version": 0}
    server.set_scope(b, mid)
    spec.set_fields(b, fields, "user")
    eff, _ = spec.effective(b)
    est = server.estimate(eff, mid)
    return est["quotes"][0]


class TestBrief(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fresh_db()

    def test_brief_carries_every_field(self):
        sp, assumed = server.test_brief(CASES[1][1], MAKERS["MK-KAVERI"])
        for k in ("design", "material", "backing", "carton_board", "carton_gsm", "print_method", "print_colours",
                  "print_sides", "coverage", "finish", "extras", "quantity"):
            self.assertEqual(sp[k], spec.clean(k, CASES[1][1][k]), k)
        self.assertEqual(sp["style"], "tuck_end")              # the design decides the style
        self.assertEqual(assumed, [])                          # the form sends everything: nothing assumed

    def test_rigid_brief(self):
        sp, assumed = server.test_brief(CASES[3][1], MAKERS["MK-IVORY"])
        self.assertEqual((sp["material"], sp["design"], sp["greyboard_mm"], sp["wrap"], sp["closure"]),
                         ("rigid", "R-BOOK", 2.0, "art", "magnet"))
        self.assertFalse({a["key"] for a in assumed} & {"ply", "flute", "strength", "board_colour"})

    def test_gaps_filled_like_the_brand_studio(self):
        sp, assumed = server.test_brief({"design": "0427", "inner_dims": [250, 180, 80], "quantity": 1000,
                                         "material": "corrugated", "print_method": "flexo"}, MAKERS["MK-NANDI"])
        self.assertEqual((sp["ply"], sp["flute"]), (3, "E"))
        self.assertIn("flute", {a["key"] for a in assumed})

    def test_bad_field_is_refused(self):
        with self.assertRaises(server.ApiError) as cm:
            server.test_brief({"design": "NOPE", "inner_dims": [250, 180, 80]}, MAKERS["MK-KAVERI"])
        self.assertEqual(cm.exception.code, 400)
        with self.assertRaises(server.ApiError):
            server.test_brief("not a dict", MAKERS["MK-KAVERI"])


class TestPriceEqualsBrand(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fresh_db()

    def test_test_price_is_the_brand_price(self):
        for mid, fields in CASES:
            with self.subTest(maker=mid, design=fields["design"], material=fields["material"]):
                q = server.h_maker_test([mid], {"fields": fields})
                self.assertTrue(q["can_make"], q.get("cannot"))
                bq = brand_price(mid, fields)
                self.assertEqual(q["selected"]["per_box"], bq["per_box"])
                self.assertEqual(q["selected"]["one_time_total"], bq["one_time_total"])
                self.assertEqual(q["route"], bq["route"])
                if mid == "MK-IVORY" and fields["material"] == "rigid":
                    self.assertTrue(q["route"].startswith("rigid"))

    def test_draft_rates_are_used(self):
        mid, fields = CASES[0]
        draft = copy.deepcopy(db.maker_get(mid)["data"])
        draft.setdefault("commercial", {})["margin_pct"] = 40
        a = server.h_maker_test([mid], {"fields": fields})["selected"]["per_box"]
        b = server.h_maker_test([mid], {"fields": fields, "data": draft})["selected"]["per_box"]
        self.assertGreater(b, a)

    def test_design_code_matters(self):
        """The old test priced the bare style; a brand's 0427 is priced on its own dieline."""
        mid, fields = CASES[0]
        bare = {k: v for k, v in fields.items() if k != "design"} | {"style": "mailer"}
        a = server.h_maker_test([mid], {"fields": fields})["selected"]["per_box"]
        b = server.h_maker_test([mid], {"fields": bare})["selected"]["per_box"]
        self.assertNotEqual(a, b)


class TestOptions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fresh_db()

    def test_rigid_only_where_made(self):
        iv = server.h_maker_test_options(["MK-IVORY"], {})
        self.assertIn("rigid", iv["types"])
        self.assertEqual([d["code"] for d in iv["rigid"]["designs"]], ["R-LID", "R-LIDF", "R-BOOK", "R-DRAW", "R-NECK", "R-FOLD", "R-HINGE", "R-DOOR"])
        self.assertEqual(iv["rigid"]["greyboards"], [1.5, 2.0, 2.5])
        self.assertIn("none", iv["rigid"]["closures"])
        self.assertIn("rigid", server.h_maker_test_options(["MK-KAVERI"], {})["types"])     # demo 7
        for mid in ("MK-LAKEVIEW", "MK-NANDI"):
            self.assertNotIn("rigid", server.h_maker_test_options([mid], {})["types"])

    def test_lists_follow_capability(self):
        k = server.h_maker_test_options(["MK-KAVERI"], {})
        self.assertEqual(k["types"], ["corrugated", "carton", "rigid"])
        self.assertEqual(k["carton"]["backings"], ["card", "flute"])
        self.assertIn("offset", k["corrugated"]["prints"])         # 16 Dec (C1): Kaveri ticks Offset on board
        self.assertTrue(all("0427" != d["code"] or "litholam" in d["routes"] for d in k["carton"]["designs"]))
        n = server.h_maker_test_options(["MK-NANDI"], {})
        self.assertEqual(n["corrugated"]["prints"], ["none", "flexo"])
        self.assertEqual(n["finishes"], ["none"])


class TestCalibrate(unittest.TestCase):
    def setUp(self):
        fresh_db()
        pricing.CALIBRATION_ON = True                 # off in the product; the engine path is kept and tested
        self.addCleanup(setattr, pricing, "CALIBRATION_ON", False)

    def test_before_after(self):
        mid, fields = CASES[0]
        model = server.h_maker_test([mid], {"fields": fields})["selected"]["per_box"]
        r = server.h_maker_calibrate([mid], {"fields": fields, "actual_per_box": model * 1.1})
        self.assertTrue(r["ok"])
        self.assertAlmostEqual(r["factor"], 1.1, places=2)
        self.assertEqual((r["current_factor"], r["current_per_box"], r["model_per_box"]), (1.0, model, model))
        self.assertAlmostEqual(r["after_per_box"], model * 1.1, delta=0.03)
        self.assertEqual(round(sum(x["per_box"] for x in r["after_cost_split"]), 2), r["after_per_box"])

    def test_fields_and_spec_agree(self):
        mid, fields = CASES[1]
        sp, _ = server.test_brief(fields, MAKERS[mid])
        a = server.h_maker_calibrate([mid], {"fields": fields, "actual_per_box": 6})
        b = server.h_maker_calibrate([mid], {"spec": sp, "actual_per_box": 6})
        self.assertEqual(a["factor"], b["factor"])

    def test_current_factor_reported_and_scales_every_type(self):
        """One factor for every box type: a factor set from a carton job moves corrugated and rigid prices too."""
        draft = copy.deepcopy(db.maker_get("MK-IVORY")["data"])
        draft["calibration"] = {"factor": 1.2}
        for fields in (CASES[3][1], {**CASES[0][1], "print_method": "none", "print_colours": 0}):
            q1 = server.h_maker_test(["MK-IVORY"], {"fields": fields})
            q2 = server.h_maker_test(["MK-IVORY"], {"fields": fields, "data": draft})
            self.assertEqual(q2["test"]["factor"], 1.2)
            self.assertEqual(q2["test"]["uncalibrated_per_box"], q1["selected"]["per_box"])
            self.assertGreater(q2["selected"]["per_box"], q1["selected"]["per_box"] * 1.15)
        r = server.h_maker_calibrate(["MK-IVORY"], {"fields": CASES[3][1], "actual_per_box": 60, "data": draft})
        self.assertEqual(r["current_factor"], 1.2)
        self.assertGreater(r["current_per_box"], r["model_per_box"])

    def test_tooling_not_scaled(self):
        mid, fields = CASES[0]
        draft = copy.deepcopy(db.maker_get(mid)["data"])
        draft["calibration"] = {"factor": 1.5}
        a = server.h_maker_test([mid], {"fields": fields})["selected"]
        b = server.h_maker_test([mid], {"fields": fields, "data": draft})["selected"]
        self.assertEqual(a["one_time_total"], b["one_time_total"])

    def test_save_persists(self):
        mid, fields = CASES[0]
        r = server.h_maker_calibrate([mid], {"fields": fields, "actual_per_box": 15, "save": True})
        saved = db.maker_get(mid)["data"]["calibration"]
        self.assertEqual(saved["by_type"][r["box_type"]], r["factor"])      # 15 Dec (PANEL_MATRIX 8.4, O3): this box type's factor
        self.assertEqual(saved["references"][-1]["actual_per_box"], 15)

    def test_real_quotes_unchanged(self):
        """POST /api/price is untouched: same answer as pricing.quote for a saved factory."""
        sp = {"design": "0427", "inner_dims": [250, 180, 80], "quantity": 1000}
        self.assertEqual(server.h_price(None, {"maker_id": "MK-KAVERI", "spec": sp})["selected"]["per_box"],
                         pricing.quote(sp, MAKERS["MK-KAVERI"])["selected"]["per_box"])


if __name__ == "__main__":
    unittest.main()
