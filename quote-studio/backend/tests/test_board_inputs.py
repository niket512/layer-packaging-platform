"""Board inputs (8 Dec 2026): a grade may run its own papers on 5-ply (`ply5`, blank = the 3-ply paper), saved cards
price as before, the grade table's live check, named grades in strength order, art card as a carton board, and the
light-paper extra moved to the end of Board and paper."""
import copy
import os
import unittest

os.environ.setdefault("QS_QUIET", "1")
import sys  # noqa: E402
from pathlib import Path  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_publish import HttpCase  # noqa: E402
import catalog  # noqa: E402
import lead_parse  # noqa: E402
import pricing  # noqa: E402


def spec(ply, flute, **kw):
    return {"route": "corrugated", "strength": "standard", "ply": ply, "flute": flute, "print_method": "none",
            "board_colour": "kraft", **kw}


def card(**ply5):
    rc = pricing.full_rate_card({"capability": {"plies": [3, 5]}})
    if ply5:
        rc["materials"]["grades"]["standard"]["ply5"] = ply5
    return rc


class PerPlyGrades(unittest.TestCase):
    def test_no_ply5_prices_as_before(self):
        rc = card()
        for ply, fl in ((3, "B"), (5, "BC")):
            a = pricing.board_build(spec(ply, fl), rc)
            b = pricing.board_build(spec(ply, fl), card(**{}))
            self.assertEqual(a["inr_m2"], b["inr_m2"])
        self.assertIs(pricing.grade_at(rc["materials"]["grades"]["standard"], 5), rc["materials"]["grades"]["standard"])

    def test_ply5_papers_change_only_5_ply(self):
        base, own = card(), card(medium_gsm=100, top_gsm=120, top_bf=16)
        self.assertEqual(pricing.board_build(spec(3, "B"), base)["inr_m2"], pricing.board_build(spec(3, "B"), own)["inr_m2"])
        b5 = pricing.board_build(spec(5, "BC"), own)
        self.assertLess(b5["inr_m2"], pricing.board_build(spec(5, "BC"), base)["inr_m2"])
        flat = [l.get("flat_gsm", l["gsm"]) for l in b5["layers"] if l["role"] != "Starch"]
        self.assertEqual(flat, [120, 100, 150, 100, 150])                  # middle liner still the inner liner
        g = own["materials"]["grades"]["standard"]
        self.assertEqual(pricing.grade_layup(g, 5), [120, 100, 150, 100, 150])
        self.assertEqual(pricing.grade_layup(g, 3), [150, 120, 150])
        self.assertIn("120/100/150/100/150", pricing.grade_label(own, "standard", 5))
        self.assertTrue(pricing.grade_text(g, 5).startswith("120/100/150/100/150 GSM"))
        self.assertEqual(pricing.grade_at(pricing.grade_at(g, 5), 5), pricing.grade_at(g, 5))   # twice = once

    def test_blank_ply5_field_is_the_3_ply_paper(self):
        g = {**card()["materials"]["grades"]["standard"], "ply5": {"top_gsm": None, "inner_gsm": 170}}
        self.assertEqual(pricing.grade_layup(g, 5)[0], 150)
        self.assertEqual(pricing.grade_layup(g, 5)[-1], 170)

    def test_validation(self):
        for bad, path in (({"top_gsm": 20}, "materials.grades.standard.ply5.top_gsm"),
                          ({"colour": 1}, "materials.grades.standard.ply5.colour"),
                          ("x", "materials.grades.standard.ply5")):
            rc = {"materials": {"grades": {"standard": {"ply5": bad}}}}
            self.assertIn(path, pricing.validate_rate_card(rc), bad)
        self.assertEqual([p for p in pricing.validate_rate_card({"materials": {"grades": {"standard": {"ply5": {"top_gsm": 120}}}}})
                          if "grades" in p], [])

    def test_custom_grade_does_not_inherit_standard_ply5(self):
        rc = pricing.full_rate_card({"materials": {"grades": {"standard": {"ply5": {"top_gsm": 120}},
                                                              "custom_1": {"top_gsm": 200}}}})
        self.assertNotIn("ply5", rc["materials"]["grades"]["custom_1"])

    def test_stock_warning_names_5_ply_papers(self):
        rc = card(medium_gsm=105)
        rc["materials"]["papers_stocked"] = pricing.derived_papers(card())
        w = [x for x in pricing.stock_warnings(rc) if x["grade"] == "standard"]
        self.assertTrue(any(x["layer"] == "Flute paper (5-ply)" and x["gsm"] == 105 for x in w), w)

    def test_lead_matches_5_ply_papers(self):
        rc = card(top_gsm=120, medium_gsm=100, inner_gsm=120)
        key, _ = lead_parse.nearest_grade(rc, {"top_gsm": 120, "medium_gsm": 100, "inner_gsm": 120}, 5)
        self.assertEqual(key, "standard")


class GradeCheck(unittest.TestCase):
    def test_each_grade_at_each_ply(self):
        r = pricing.grade_check({"capability": {"plies": [3, 5]}})
        self.assertEqual(r["plies"], [3, 5])
        s3, s5 = r["grades"]["standard"]["3"], r["grades"]["standard"]["5"]
        self.assertEqual(s3["layup"], "150/120/150")
        self.assertGreater(s5["burst"], s3["burst"])
        self.assertGreater(r["grades"]["heavy"]["3"]["burst"], s3["burst"])
        for k in ("gsm", "kg_m2", "inr_m2", "burst", "holds_kg", "bct_kg"):
            self.assertIn(k, s3)
        self.assertEqual(r["order"], {})                       # defaults rise in strength

    def test_out_of_order_names_flagged(self):
        rc = {"capability": {"plies": [3]}, "materials": {"grades": {"medium": {"top_gsm": 120, "medium_gsm": 100,
                                                                                "inner_gsm": 120, "top_bf": 16, "inner_bf": 16}}}}
        r = pricing.grade_check(rc)
        self.assertEqual(r["order"]["3"][0], {"grade": "medium", "weaker_than": "standard"})

    def test_unoffered_grade_still_checked(self):
        rc = {"materials": {"grades": {"heavy": {"offered": False}}}}
        r = pricing.grade_check(rc)
        self.assertGreater(r["grades"]["heavy"]["3"]["burst"], r["grades"]["standard"]["3"]["burst"])


class GradeCheckOverHttp(HttpCase):
    def test_endpoint_uses_the_draft(self):
        code, r = self.jreq("POST", "/api/makers/MK-KAVERI/grades/check",
                            {"data": {"capability": {"plies": [3, 5]}, "materials": {"grades": {"standard": {"ply5": {"top_gsm": 120}}}}}})
        self.assertEqual(code, 200, r)
        self.assertTrue(r["grades"]["standard"]["5"]["layup"].startswith("120/"))
        code, r = self.jreq("POST", "/api/makers/MK-KAVERI/grades/check", {})
        self.assertEqual(code, 200, r)
        self.assertIn("standard", r["grades"])


class CartonBoards(unittest.TestCase):
    def test_art_card_offered_off_on_saved_cards(self):
        rc = pricing.full_rate_card({"carton": {"boards": {"gd2": {"per_kg": 41}}}})
        art = rc["carton"]["boards"]["art"]
        self.assertFalse(art["offered"])
        self.assertNotIn("art", pricing.carton_boards(rc))
        self.assertEqual(rc["carton"]["boards"]["gd2"]["per_kg"], 41)

    def test_art_card_prices_when_offered(self):
        rc = pricing.full_rate_card({"carton": {"boards": {"art": {"offered": True}}}})
        self.assertIn("art", pricing.carton_boards(rc))
        b = pricing.carton_board({"carton_board": "art", "carton_gsm": 300}, rc)
        self.assertGreater(b["inr_m2"], 0)

    def test_lead_reads_art_card(self):
        self.assertEqual(lead_parse.read("2000 mono cartons on 300 gsm art card, 4 colour")[0].get("carton_board"), "art")


class LightPaperUnderAdvanced(unittest.TestCase):
    def test_after_the_running_rates(self):
        sec = next(s for s in catalog.RATE_SECTIONS if s["id"] == "board")
        keys = [f[0] for f in sec["fields"]]
        self.assertGreater(keys.index("materials.paper_gsm_extra"), keys.index("making.corrugation_per_kg"))
        self.assertGreater(keys.index("materials.paper_gsm_extra"), keys.index("materials.grades"))


if __name__ == "__main__":
    unittest.main()
