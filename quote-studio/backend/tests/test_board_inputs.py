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
        # 19 Dec (BOARD_FROM_STOCK B9): typed grades (ply5 papers included) are not validated: nothing reads them
        for bad in ({"top_gsm": 20}, {"colour": 1}, "x"):
            rc = {"materials": {"grades": {"standard": {"ply5": bad}}}}
            self.assertEqual([p for p in pricing.validate_rate_card(rc) if "grades" in p], [], bad)

    def test_custom_grade_does_not_inherit_standard_ply5(self):
        # 19 Dec (BOARD_FROM_STOCK B9): a typed custom grade key is dropped; only the four strengths (and a job's custom_job) stay
        rc = pricing.full_rate_card({"materials": {"grades": {"standard": {"ply5": {"top_gsm": 120}},
                                                              "custom_1": {"top_gsm": 200}}}})
        self.assertNotIn("custom_1", rc["materials"]["grades"])
        self.assertNotIn("ply5", rc["materials"]["grades"]["standard"])          # a typed ply5 is not read; the default papers have none

    # 19 Dec (BOARD_FROM_STOCK B9): test_stock_warning_names_5_ply_papers is removed: a typed ply5 paper is not read, so it cannot be out of stock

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
        # 19 Dec (BOARD_FROM_STOCK B9): typed grade papers are not read, so a typed "weaker than standard" grade cannot happen: no order flags
        rc = {"capability": {"plies": [3]}, "materials": {"grades": {"medium": {"top_gsm": 120, "medium_gsm": 100,
                                                                                "inner_gsm": 120, "top_bf": 16, "inner_bf": 16}}}}
        self.assertEqual(pricing.grade_check(rc)["order"], {})

    def test_unoffered_grade_still_checked(self):
        rc = {"materials": {"grades": {"heavy": {"offered": False}}}}
        r = pricing.grade_check(rc)
        self.assertGreater(r["grades"]["heavy"]["3"]["burst"], r["grades"]["standard"]["3"]["burst"])


class GradeCheckOverHttp(HttpCase):
    def test_endpoint_uses_the_draft(self):
        code, r = self.jreq("POST", "/api/makers/MK-KAVERI/grades/check",
                            {"data": {"capability": {"plies": [3, 5]}, "materials": {"papers_stocked": {"kraft": {"18": [100, 120]}}}}})
        self.assertEqual(code, 200, r)
        # 19 Dec (BOARD_FROM_STOCK B3): the draft's stock builds the 5-ply grades (the typed ply5 papers are no longer read)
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


EVERY = {"top_gsm": 200, "top_bf": 25, "medium_gsm": 110, "medium_bf": 18, "middle_gsm": 100, "middle_bf": 16,
         "inner_gsm": 150, "inner_bf": 20}


def layers(rc, ply, flute, **kw):
    b = pricing.board_build(spec(ply, flute, **kw), rc)
    return [(l.get("flat_gsm", l["gsm"]), l.get("bf")) for l in b["layers"] if l["role"] != "Starch"]


class EveryLayerItsOwnPaper(unittest.TestCase):
    """Strong check (8 Dec): each paper of a board can differ, at 3-ply and separately at 5-ply and up."""
    def test_3_ply_top_flute_inner_all_different(self):
        # 19 Dec (BOARD_FROM_STOCK B9): a typed grade is gone; one job's custom grade (Quote a job) still runs a paper per layer
        f = spec(3, "B", strength=pricing.JOB_GRADE,
                 custom_grade={"top": [180, 22], "medium": [120, 16], "inner": [140, 18]})
        rc = pricing.full_rate_card(pricing.with_job_grade({}, f))
        self.assertEqual(layers(rc, 3, "B", strength=pricing.JOB_GRADE), [(180, 22), (120, 16), (140, 18)])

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
        # 19 Dec (BOARD_FROM_STOCK B9): typed grade papers are not read; the same layup typed for one job (custom grade) still holds
        f = spec(7, "BC", strength=pricing.JOB_GRADE, custom_grade={
            "top": [150, 18], "medium": [120, 18], "middle": [100, 16], "medium2": [105, 18], "middle2": [90, 16], "inner": [150, 18]})
        rc = pricing.full_rate_card(pricing.with_job_grade({"capability": {"plies": [3, 5, 7]}}, f))
        self.assertEqual([x[0] for x in layers(rc, 7, "BC", strength=pricing.JOB_GRADE)], [150, 120, 100, 105, 90, 105, 150])

    def test_2nd_flute_priced_at_its_own_paper_rate(self):
        base = pricing.board_build(spec(5, "BC"), card())
        own = pricing.board_build(spec(5, "BC"), card(medium2_gsm=150, medium2_bf=25))
        self.assertGreater(own["inr_m2"], base["inr_m2"])
        fl = [l for l in own["layers"] if "flute" in l["role"]]
        self.assertEqual([(l["flat_gsm"], l["bf"]) for l in fl], [(120, 18), (150, 25)])
        self.assertGreater(fl[1]["per_kg"], fl[0]["per_kg"])                               # 25 BF costs more

    # 19 Dec (BOARD_FROM_STOCK B9): the stock-warning and validation tests of a typed 2nd flute paper are removed: typed grades are not read

class FivePlyOnly(unittest.TestCase):
    def test_no_3_ply_stock_warnings(self):
        rc = pricing.full_rate_card({"capability": {"plies": [5]}})
        rc["materials"]["papers_stocked"] = {"kraft": {"18": [100, 120]}, "white_top": [], "duplex": []}
        w = [x for x in pricing.stock_warnings(rc) if x["grade"] == "standard"]
        self.assertEqual([x["layer"] for x in w], ["Top liner (white board)"])          # only the real gap
        # 19 Dec (BOARD_FROM_STOCK B3): the stock builds the 5-ply grade (120/120/120/120/120, the strongest it can); the label names its BS
        self.assertTrue(w[0]["text"].startswith("5-ply · BS 8.6 kg/cm² · 120/120/120/120/120 GSM"), w[0]["text"])


class WholeQuote(unittest.TestCase):
    """5-ply papers reach every way a factory prices: reels, bought sheets and the weight method."""
    BOX = {"style": "rsc", "inner_dims": [300, 200, 200], "quantity": 1000, "print_method": "none", "strength": "standard"}

    LIGHT = {"18": [100, 120]}                              # 19 Dec (BOARD_FROM_STOCK B3): the light stock replaces the typed light 5-ply papers

    def price(self, stock, ply, flute, **card_kw):
        rc = {"capability": {"plies": [3, 5]}, **card_kw}
        if stock:
            rc.setdefault("materials", {})["papers_stocked"] = {"kraft": stock}
        return pricing.quote({**self.BOX, "ply": ply, "flute": flute}, rc)["selected"]["per_box"]

    def test_reels(self):
        self.assertLess(self.price(self.LIGHT, 5, "BC"), self.price(None, 5, "BC"))

    def test_bought_sheets(self):
        # 19 Dec (BOARD_FROM_STOCK B4/B9): a sheet buyer's strength is the default papers: typed 5-ply papers and stock change nothing
        kw = {"board_source": "sheets"}
        def heavy(p5):
            rc = {"capability": {"plies": [3, 5]}, "board_source": "sheets",
                  "materials": {"grades": {"heavy": {"ply5": p5} if p5 else {}}}}
            return {ply: pricing.quote({**self.BOX, "strength": "heavy", "ply": ply, "flute": fl}, rc)["selected"]["per_box"]
                    for ply, fl in ((3, "B"), (5, "BC"))}
        self.assertEqual(heavy({"top_gsm": 150, "medium_gsm": 120, "inner_gsm": 150}), heavy(None))
        self.assertEqual(self.price(self.LIGHT, 5, "BC", **kw), self.price(None, 5, "BC", **kw))

    def test_weight_method(self):
        kw = {"method": "weight"}
        self.assertLess(self.price(self.LIGHT, 5, "BC", **kw), self.price(None, 5, "BC", **kw))


class PublishOverHttp(HttpCase):
    def test_publish_keeps_ply5_and_prices_with_it(self):
        # 19 Dec (BOARD_FROM_STOCK B9): a typed ply5 grade is published but never read: it prices the same as without it
        _, r = self.jreq("GET", "/api/makers/MK-KAVERI")
        data = r["data"]
        fields = {"material": "corrugated", "style": "rsc", "inner_dims": [300, 200, 200], "quantity": 1000, "ply": 5, "flute": "BC",
                  "strength": "standard", "print_method": "none"}
        before = self.jreq("POST", "/api/makers/MK-KAVERI/test", {"data": data, "fields": fields})[1]["selected"]["per_box"]
        data = copy.deepcopy(data)
        data["capability"]["plies"] = sorted(set(data["capability"].get("plies") or [3]) | {5})
        data["materials"]["grades"]["standard"]["ply5"] = {"top_gsm": 120, "medium_gsm": 100, "medium2_gsm": 100, "inner_gsm": 120}
        code, out = self.jreq("PUT", "/api/makers/MK-KAVERI", {"data": data})
        self.assertEqual(code, 200, out)
        after = self.jreq("POST", "/api/makers/MK-KAVERI/test", {"fields": fields})[1]
        self.assertEqual(after["selected"]["per_box"], before)
        self.assertNotIn("120/100/", after["board"]["label"])

    # 19 Dec (BOARD_FROM_STOCK B9): test_publish_refuses_a_bad_5_ply_paper is removed: a typed grade paper is not validated or read


if __name__ == "__main__":
    unittest.main()
