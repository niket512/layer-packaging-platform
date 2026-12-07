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


EVERY = {"top_gsm": 200, "top_bf": 25, "medium_gsm": 110, "medium_bf": 18, "middle_gsm": 100, "middle_bf": 16,
         "inner_gsm": 150, "inner_bf": 20}


def layers(rc, ply, flute, **kw):
    b = pricing.board_build(spec(ply, flute, **kw), rc)
    return [(l.get("flat_gsm", l["gsm"]), l.get("bf")) for l in b["layers"] if l["role"] != "Starch"]


class EveryLayerItsOwnPaper(unittest.TestCase):
    """Strong check (8 Dec): each paper of a board can differ, at 3-ply and separately at 5-ply and up."""
    def test_3_ply_top_flute_inner_all_different(self):
        rc = pricing.full_rate_card({"materials": {"grades": {"standard": {
            "top_gsm": 180, "top_bf": 22, "medium_gsm": 120, "medium_bf": 16, "inner_gsm": 140, "inner_bf": 18}}}})
        self.assertEqual(layers(rc, 3, "B"), [(180, 22), (120, 16), (140, 18)])

    def test_5_ply_five_different_papers(self):
        rc = card(**{k: v for k, v in EVERY.items() if not k.startswith("middle")}, medium2_gsm=90, medium2_bf=14)
        rc["materials"]["grades"]["standard"].update(middle_gsm=100, middle_bf=16)
        self.assertEqual(layers(rc, 5, "BC"), [(200, 25), (110, 18), (100, 16), (90, 14), (150, 20)])
        self.assertEqual(layers(rc, 3, "B"), [(150, 18), (120, 18), (150, 18)])           # 3-ply untouched
        g = rc["materials"]["grades"]["standard"]
        self.assertEqual(pricing.grade_layup(g, 5), [200, 110, 100, 90, 150])
        self.assertEqual(pricing.grade_layup(g, 5, "bf"), [25, 18, 16, 14, 20])
        self.assertTrue(pricing.grade_text(g, 5).startswith("200/110/100/90/150 GSM · BF 25/18/16/14/20"))

    def test_2nd_flute_blank_bf_or_gsm_falls_back(self):
        g = {**card()["materials"]["grades"]["standard"], "ply5": {"medium2_gsm": 100}}
        self.assertEqual(pricing.flute_paper(pricing.grade_at(g, 5), 1), (100, 18))
        g["ply5"] = {"medium2_bf": 14}
        self.assertEqual(pricing.flute_paper(pricing.grade_at(g, 5), 1), (120, 14))
        self.assertEqual(pricing.flute_paper(pricing.grade_at(g, 3), 1), (120, 18))       # 3-ply never reads it

    def test_7_ply_later_flutes_run_the_2nd_flute_paper(self):
        rc = pricing.full_rate_card({"capability": {"plies": [3, 5, 7]}, "materials": {"grades": {"standard": {
            "middle_gsm": 100, "middle_bf": 16, "middle2_gsm": 90, "middle2_bf": 16, "ply5": {"medium2_gsm": 105}}}}})
        self.assertEqual([x[0] for x in layers(rc, 7, "BC")], [150, 120, 100, 105, 90, 105, 150])

    def test_2nd_flute_priced_at_its_own_paper_rate(self):
        base = pricing.board_build(spec(5, "BC"), card())
        own = pricing.board_build(spec(5, "BC"), card(medium2_gsm=150, medium2_bf=25))
        self.assertGreater(own["inr_m2"], base["inr_m2"])
        fl = [l for l in own["layers"] if "flute" in l["role"]]
        self.assertEqual([(l["flat_gsm"], l["bf"]) for l in fl], [(120, 18), (150, 25)])
        self.assertGreater(fl[1]["per_kg"], fl[0]["per_kg"])                               # 25 BF costs more

    def test_stock_warning_and_check_name_the_2nd_flute(self):
        rc = card(medium2_gsm=95)
        rc["materials"]["papers_stocked"] = pricing.derived_papers(card())
        self.assertTrue(any(x["layer"] == "2nd flute paper" and x["gsm"] == 95 for x in pricing.stock_warnings(rc)))
        r = pricing.grade_check({"capability": {"plies": [3, 5]}, "materials": {"grades": {"standard": {"ply5": {"medium2_gsm": 95}}}}})
        self.assertEqual(r["grades"]["standard"]["5"]["layup"], "150/120/150/95/150")

    def test_validation_of_2nd_flute(self):
        self.assertIn("materials.grades.standard.ply5.medium2_bf",
                      pricing.validate_rate_card({"materials": {"grades": {"standard": {"ply5": {"medium2_bf": 99}}}}}))


class FivePlyOnly(unittest.TestCase):
    def test_no_3_ply_stock_warnings(self):
        rc = pricing.full_rate_card({"capability": {"plies": [5]}, "materials": {"grades": {"standard": {
            "ply5": {"top_gsm": 120, "medium_gsm": 100, "inner_gsm": 120}}}}})
        rc["materials"]["papers_stocked"] = {"kraft": {"18": [100, 120]}, "white_top": [], "duplex": []}
        w = [x for x in pricing.stock_warnings(rc) if x["grade"] == "standard"]
        self.assertEqual([x["layer"] for x in w], ["Top liner (white board)"])          # only the real gap
        self.assertTrue(w[0]["text"].startswith("5-ply · 120/100/120/100/120 GSM"), w[0]["text"])


class WholeQuote(unittest.TestCase):
    """5-ply papers reach every way a factory prices: reels, bought sheets and the weight method."""
    BOX = {"style": "rsc", "inner_dims": [300, 200, 200], "quantity": 1000, "print_method": "none", "strength": "standard"}

    def price(self, extra, ply, flute, **card_kw):
        rc = {"capability": {"plies": [3, 5]}, **card_kw}
        if extra:
            rc.setdefault("materials", {})["grades"] = {"standard": {"ply5": extra}}
        return pricing.quote({**self.BOX, "ply": ply, "flute": flute}, rc)["selected"]["per_box"]

    def test_reels(self):
        light = {"top_gsm": 120, "medium_gsm": 100, "inner_gsm": 120}
        self.assertLess(self.price(light, 5, "BC"), self.price(None, 5, "BC"))
        self.assertEqual(self.price(light, 3, "B"), self.price(None, 3, "B"))

    def test_bought_sheets(self):
        # the 5-ply sheet rate is what Standard 5-ply costs; other grades scale by their papers against Standard's
        kw = {"board_source": "sheets"}
        def heavy(p5):
            rc = {"capability": {"plies": [3, 5]}, "board_source": "sheets",
                  "materials": {"grades": {"heavy": {"ply5": p5} if p5 else {}}}}
            return {ply: pricing.quote({**self.BOX, "strength": "heavy", "ply": ply, "flute": fl}, rc)["selected"]["per_box"]
                    for ply, fl in ((3, "B"), (5, "BC"))}
        a, b = heavy(None), heavy({"top_gsm": 150, "medium_gsm": 120, "inner_gsm": 150})
        self.assertLess(b[5], a[5])
        self.assertEqual(b[3], a[3])
        self.assertEqual(self.price({"top_gsm": 120}, 5, "BC", **kw), self.price(None, 5, "BC", **kw))

    def test_weight_method(self):
        light = {"top_gsm": 120, "medium_gsm": 100, "inner_gsm": 120}
        kw = {"method": "weight"}
        self.assertLess(self.price(light, 5, "BC", **kw), self.price(None, 5, "BC", **kw))


class PublishOverHttp(HttpCase):
    def test_publish_keeps_ply5_and_prices_with_it(self):
        _, r = self.jreq("GET", "/api/makers/MK-KAVERI")
        data = r["data"]
        before = self.jreq("POST", "/api/makers/MK-KAVERI/test", {"data": data, "fields": {
            "material": "corrugated", "style": "rsc", "inner_dims": [300, 200, 200], "quantity": 1000, "ply": 5, "flute": "BC",
            "strength": "standard", "print_method": "none"}})[1]["selected"]["per_box"]
        data = copy.deepcopy(data)
        data["capability"]["plies"] = sorted(set(data["capability"].get("plies") or [3]) | {5})
        data["materials"]["grades"]["standard"]["ply5"] = {"top_gsm": 120, "medium_gsm": 100, "medium2_gsm": 100, "inner_gsm": 120}
        code, out = self.jreq("PUT", "/api/makers/MK-KAVERI", {"data": data})
        self.assertEqual(code, 200, out)
        self.assertEqual(out["data"]["materials"]["grades"]["standard"]["ply5"]["medium2_gsm"], 100)
        after = self.jreq("POST", "/api/makers/MK-KAVERI/test", {"fields": {
            "material": "corrugated", "style": "rsc", "inner_dims": [300, 200, 200], "quantity": 1000, "ply": 5, "flute": "BC",
            "strength": "standard", "print_method": "none"}})[1]
        self.assertLess(after["selected"]["per_box"], before)
        self.assertIn("120/100/", after["board"]["label"])

    def test_publish_refuses_a_bad_5_ply_paper(self):
        _, r = self.jreq("GET", "/api/makers/MK-KAVERI")
        data = copy.deepcopy(r["data"])
        data["materials"]["grades"]["standard"]["ply5"] = {"top_gsm": 5}
        code, out = self.jreq("PUT", "/api/makers/MK-KAVERI", {"data": data})
        self.assertEqual(code, 400)
        self.assertIn("materials.grades.standard.ply5.top_gsm", out["fields"])


if __name__ == "__main__":
    unittest.main()
