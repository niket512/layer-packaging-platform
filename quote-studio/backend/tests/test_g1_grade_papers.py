"""G1 (14 Dec): a grade carries its own top and inner paper (kraft, golden, white-top, duplex grey or white back).
The papers a factory offers are worked out from its grades; a brief that names a paper gets the closest grade that has it,
else the paper is swapped onto the asked-for grade (as before). A grade with no paper set prices as it always did."""
import os
import sys
import unittest

os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pricing  # noqa: E402


def spec(**kw):
    return {"route": "corrugated", "strength": "standard", "ply": 3, "flute": "B", "print_method": "none", "board_colour": "kraft", **kw}


def card(**grades):
    return pricing.full_rate_card({"capability": {"plies": [3], "board_colours": ["kraft"]}, "materials": {"white_top_per_kg": 70, "duplex_grey_per_kg": 60,
                                                                                "duplex_white_back_per_kg": 66, "grades": grades}})


def inr(rc, **kw):
    return pricing.board_build(pricing.norm_spec(spec(**kw), rc), rc)["inr_m2"]


class GradePapers(unittest.TestCase):
    def test_no_paper_set_is_kraft(self):
        rc = card()
        g = rc["materials"]["grades"]["standard"]
        self.assertEqual((g["top_paper"], g["inner_paper"]), ("kraft", "kraft"))
        self.assertEqual(pricing.outside_faces(card()), ["kraft"])
        self.assertEqual(pricing.inside_faces(card()), ["kraft"])

    def test_white_top_grade_prices_its_top_liner(self):
        plain, white = card(), card(standard={"top_paper": "white_top"})
        self.assertGreater(inr(white), inr(plain))
        roles = [l["role"] for l in pricing.board_build(pricing.norm_spec(spec(), white), white)["layers"]]
        self.assertIn("White-top liner", roles)

    def test_inner_paper_prices_the_inner_liner(self):
        plain, wi = card(), card(standard={"inner_paper": "duplex_white"})
        self.assertGreater(inr(wi), inr(plain))
        roles = [l["role"] for l in pricing.board_build(pricing.norm_spec(spec(), wi), wi)["layers"]]
        self.assertIn("Duplex inner liner", roles)

    def test_each_duplex_back_has_its_own_price(self):
        g, w = card(standard={"top_paper": "duplex_grey"}), card(standard={"top_paper": "duplex_white"})
        self.assertNotEqual(inr(g), inr(w))
        self.assertLess(inr(g), inr(w))                                   # 60 against 66 ₹/kg

    def test_golden_top_tints_the_top_liner_only(self):
        rc = pricing.full_rate_card({"capability": {"plies": [3], "board_colours": ["kraft"]}, "materials": {"kraft_shade_extra": {"golden": 10},
                                                                                  "grades": {"standard": {"top_paper": "golden"}}}})
        roles = [l["role"] for l in pricing.board_build(pricing.norm_spec(spec(), rc), rc)["layers"]]
        self.assertEqual(sum("golden" in r.lower() for r in roles), 1)

    def test_offered_papers_come_from_the_grades(self):
        rc = card(medium={"top_paper": "white_top"}, heavy={"top_paper": "duplex_grey", "inner_paper": "white_top"})
        self.assertEqual(pricing.outside_faces(rc), ["kraft", "white_top", "duplex_grey"])
        self.assertEqual(pricing.inside_faces(rc), ["kraft", "white_top"])

    def test_a_grade_not_offered_adds_no_paper(self):
        rc = card(medium={"top_paper": "white_top", "offered": False})
        self.assertEqual(pricing.outside_faces(rc), ["kraft"])

    def test_old_duplex_top_paper_is_the_cards_duplex_back(self):
        rc = pricing.full_rate_card({"capability": {"plies": [3], "board_colours": ["kraft"]}, "materials": {"duplex_back": "white", "grades": {"heavy": {"top_paper": "duplex"}}}})
        self.assertIn("duplex_white", pricing.outside_faces(rc))
        self.assertEqual(pricing.grade_faces(rc["materials"]["grades"]["heavy"], rc["materials"]), ("duplex_white", "kraft"))

    def test_brief_gets_the_closest_grade_that_has_the_paper(self):
        rc = card(medium={"top_paper": "white_top"})
        g = pricing.pick_grade(rc, "standard", 3, "white_top", None)
        self.assertEqual(g["top_gsm"], rc["materials"]["grades"]["medium"]["top_gsm"])          # medium is stronger than standard
        self.assertEqual(pricing.pick_grade(rc, "heavy", 3, "white_top", None), rc["materials"]["grades"]["heavy"])   # none above: swap

    def test_brief_paper_swaps_onto_the_grade_when_none_has_it(self):
        rc = card()
        self.assertEqual(pricing.pick_grade(rc, "heavy", 3, "white_top", None), rc["materials"]["grades"]["heavy"])
        plain = inr(rc, strength="heavy")
        offers_white = pricing.full_rate_card({"capability": {"plies": [3], "outside_faces": ["kraft", "white_top"]}, "materials": {"white_top_per_kg": 70}})
        self.assertGreater(inr(offers_white, strength="heavy", outside_face="white_top"), inr(offers_white, strength="heavy"))

    def test_brief_naming_the_grades_own_paper_keeps_the_grade(self):
        rc = card(standard={"top_paper": "white_top"})
        self.assertEqual(pricing.pick_grade(rc, "standard", 3, "white_top", None), rc["materials"]["grades"]["standard"])

    def test_unused_stored_paper_stays_offered(self):
        rc = pricing.full_rate_card({"capability": {"plies": [3], "outside_faces": ["kraft", "white_top"]}})
        self.assertEqual(pricing.outside_faces(rc), ["kraft", "white_top"])


class DuplexByBf(unittest.TestCase):
    def test_duplex_price_follows_the_liner_bf(self):
        base = {"top_paper": "duplex_grey", "top_bf": 18}
        rc = pricing.full_rate_card({"capability": {"plies": [3], "board_colours": ["kraft"]},
                                     "materials": {"duplex_grey_per_kg": 60, "duplex_grey_by_bf": {"18": 75}, "grades": {"standard": base}}})
        flat = pricing.full_rate_card({"capability": {"plies": [3], "board_colours": ["kraft"]},
                                       "materials": {"duplex_grey_per_kg": 60, "grades": {"standard": base}}})
        self.assertGreater(inr(rc), inr(flat))
        self.assertEqual(pricing.duplex_rate(rc["materials"], "grey", 18), 75)
        self.assertEqual(pricing.duplex_rate(rc["materials"], "grey", 22), 60)         # a BF left blank: the flat price

    def test_each_back_has_its_own_table(self):
        m = pricing.full_rate_card({"materials": {"duplex_white_back_per_kg": 66, "duplex_white_by_bf": {"20": 80}, "duplex_grey_by_bf": {"20": 70}}})["materials"]
        self.assertEqual((pricing.duplex_rate(m, "white", 20), pricing.duplex_rate(m, "grey", 20)), (80, 70))

    def test_an_old_card_without_the_tables_prices_as_before(self):
        m = pricing.full_rate_card({"materials": {"duplex_per_kg": 55}})["materials"]
        self.assertEqual(pricing.duplex_rate(m, None, 18), pricing.duplex_rate(m, None))

    def test_a_negative_price_is_refused(self):
        rc = pricing.full_rate_card({"materials": {"duplex_grey_by_bf": {"18": -5}}})
        self.assertIn("materials.duplex_grey_by_bf.18", pricing.validate_rate_card(rc))

    def test_summary_side_does_not_price_by_bf(self):
        full = pricing.full_rate_card({"materials": {"duplex_grey_by_bf": {"18": 75}, "white_top_by_bf": {"18": 60}}, "modes": {"paper_extras": "simple"}})
        eff = pricing.effective_card(full) if hasattr(pricing, "effective_card") else full
        self.assertEqual(eff["materials"]["duplex_grey_by_bf"], {})
        self.assertEqual(eff["materials"]["white_top_by_bf"], {})


if __name__ == "__main__":
    unittest.main()
