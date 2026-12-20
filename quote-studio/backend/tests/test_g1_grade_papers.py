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
        # 19 Dec (BOARD_FROM_STOCK B9): the four strengths are ours; a grade carries no inner_paper key, kraft is the default
        self.assertEqual((g.get("top_paper", "kraft"), g.get("inner_paper", "kraft")), ("kraft", "kraft"))
        self.assertEqual(pricing.outside_faces(card()), ["kraft"])
        self.assertEqual(pricing.inside_faces(card()), ["kraft"])

    def test_white_top_grade_prices_its_top_liner(self):
        # 19 Dec (BOARD_FROM_STOCK B9): a grade's typed top_paper is not read; the white-top outside comes from the brief's outside_face
        plain = card()
        white = pricing.full_rate_card({"capability": {"plies": [3], "board_colours": ["kraft"], "outside_faces": ["kraft", "white_top"]},
                                        "materials": {"white_top_per_kg": 70}})
        self.assertGreater(inr(white, outside_face="white_top"), inr(white))
        roles = [l["role"] for l in pricing.board_build(pricing.norm_spec(spec(outside_face="white_top"), white), white)["layers"]]
        self.assertIn("White-top liner", roles)

    def test_inner_paper_prices_the_inner_liner(self):
        # 19 Dec (BOARD_FROM_STOCK B9): a grade's typed inner_paper is not read; a duplex inside comes from the brief's inside_face
        wi = pricing.full_rate_card({"capability": {"plies": [3], "board_colours": ["kraft"], "inside_faces": ["kraft", "duplex_white"]},
                                     "materials": {"duplex_white_back_per_kg": 66}})
        self.assertGreater(inr(wi, inside_face="duplex_white"), inr(wi))
        roles = [l["role"] for l in pricing.board_build(pricing.norm_spec(spec(inside_face="duplex_white"), wi), wi)["layers"]]
        self.assertIn("Duplex inner liner", roles)

    def test_each_duplex_back_has_its_own_price(self):
        # 19 Dec (BOARD_FROM_STOCK B9): the duplex outside comes from outside_face in the spec, not a grade's top_paper
        rc = pricing.full_rate_card({"capability": {"plies": [3], "board_colours": ["kraft"], "outside_faces": ["kraft", "duplex_grey", "duplex_white"]},
                                     "materials": {"duplex_grey_per_kg": 60, "duplex_white_back_per_kg": 66}})
        g, w = inr(rc, outside_face="duplex_grey"), inr(rc, outside_face="duplex_white")
        self.assertNotEqual(g, w)
        self.assertLess(g, w)                                             # 60 against 66 ₹/kg

    def test_golden_top_tints_the_top_liner_only(self):
        # 19 Dec (BOARD_FROM_STOCK B9): golden comes from outside_face in the spec, not a grade's top_paper
        rc = pricing.full_rate_card({"capability": {"plies": [3], "board_colours": ["kraft"], "outside_faces": ["kraft", "golden"]},
                                     "materials": {"kraft_shade_extra": {"golden": 10}}})
        roles = [l["role"] for l in pricing.board_build(pricing.norm_spec(spec(outside_face="golden"), rc), rc)["layers"]]
        # (outside_face golden tints both visible kraft liners, never the flute paper)
        self.assertEqual(sum("golden" in r.lower() for r in roles), 2)
        self.assertFalse(any("golden" in r.lower() for r in roles if "medium" in r.lower()))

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
        # 19 Dec (BOARD_FROM_STOCK B9): the grade's own top_paper is no longer read, so grade_faces is kraft (the offered face above stays)
        self.assertEqual(pricing.grade_faces(rc["materials"]["grades"]["heavy"], rc["materials"]), ("kraft", "kraft"))

    def test_brief_gets_the_closest_grade_that_has_the_paper(self):
        rc = card(medium={"top_paper": "white_top"})
        g = pricing.pick_grade(rc, "standard", 3, "white_top", None)
        # 19 Dec (BOARD_FROM_STOCK B9): no grade carries a typed top_paper now, so the paper swaps onto the asked-for grade
        self.assertEqual(g["top_gsm"], rc["materials"]["grades"]["standard"]["top_gsm"])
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


class DuplexByGsm(unittest.TestCase):        # 17 Dec (TOP_PAPERS_MATRIX D2, D4, D5): duplex has no BF
    def test_duplex_price_follows_the_gsm_band(self):
        # 19 Dec (BOARD_FROM_STOCK B9): the duplex outside comes from outside_face (the strength's own top GSM, 150); the band that holds it is lt250
        cap = {"plies": [3], "board_colours": ["kraft"], "outside_faces": ["kraft", "duplex_grey"]}
        rc = pricing.full_rate_card({"capability": cap, "materials": {"duplex_grey_per_kg": 60, "duplex_grey_by_gsm": {"lt250": 75}}})
        flat = pricing.full_rate_card({"capability": cap, "materials": {"duplex_grey_per_kg": 60}})
        self.assertGreater(inr(rc, outside_face="duplex_grey"), inr(flat, outside_face="duplex_grey"))
        self.assertEqual(pricing.duplex_rate(rc["materials"], "grey", gsm=230), 75)
        self.assertEqual(pricing.duplex_rate(rc["materials"], "grey", gsm=300), 60)     # a band left blank: the flat price

    def test_each_back_has_its_own_bands(self):
        m = pricing.full_rate_card({"materials": {"duplex_white_back_per_kg": 66, "duplex_white_by_gsm": {"lt250": 80}, "duplex_grey_by_gsm": {"lt250": 70}}})["materials"]
        self.assertEqual((pricing.duplex_rate(m, "white", gsm=230), pricing.duplex_rate(m, "grey", gsm=230)), (80, 70))

    def test_old_by_bf_rows_price_at_their_average(self):                    # D5
        m = pricing.full_rate_card({"materials": {"duplex_grey_per_kg": 60, "duplex_grey_by_bf": {"18": 70, "22": 80}}})["materials"]
        self.assertEqual(pricing.duplex_rate(m, "grey", gsm=300), 75)

    def test_an_old_card_without_the_tables_prices_as_before(self):
        m = pricing.full_rate_card({"materials": {"duplex_per_kg": 55}})["materials"]
        self.assertEqual(pricing.duplex_rate(m, None, gsm=300), pricing.duplex_rate(m, None))

    def test_a_negative_or_unknown_band_is_refused(self):
        rc = pricing.full_rate_card({"materials": {"duplex_grey_by_gsm": {"lt250": -5, "x": 3}}})
        bad = pricing.validate_rate_card(rc)
        self.assertIn("materials.duplex_grey_by_gsm.lt250", bad)
        self.assertIn("materials.duplex_grey_by_gsm.x", bad)

    def test_duplex_strength_never_borrows_kraft_bf(self):                   # D4
        import copy, catalog
        k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        k["capability"]["outside_faces"] = ["kraft", "duplex_grey"]
        k["materials"]["duplex_grey_per_kg"] = 50
        q = pricing.quote({"style": "rsc", "inner_dims": [250, 180, 80], "ply": 3, "quantity": 1000, "print_method": "none", "outside_face": "duplex_grey"}, k)
        self.assertTrue(q["can_make"], q.get("cannot"))
        top = next(l for l in q["board"]["layers"] if l.get("paper") == "duplex")
        self.assertEqual(top["bf"], pricing.DUPLEX_STRENGTH_BF)


class WhiteTopOwnBf(unittest.TestCase):      # W3 / W4 / W5
    def card(self, wt_bf=None, top="kraft", colour="white"):
        m = {"white_top_per_kg": 55, "white_top_by_bf": {"16": 52, "22": 60},
             "grades": {"standard": {"top_paper": top, "top_bf": 18, "top_gsm": 150, "medium_gsm": 120, "medium_bf": 18, "inner_gsm": 150, "inner_bf": 18}}}
        if wt_bf is not None:
            m["papers_stocked"] = {"kraft": {"18": [120, 150]}, "white_top_bf": wt_bf}
        return {"capability": {"plies": [3], "board_colours": ["kraft", "white"], "outside_faces": ["kraft", "white_top"]}, "materials": m}

    def test_nearest_white_top_bf_tie_goes_up(self):
        self.assertEqual(pricing.white_top_bf_for({"papers_stocked": {"white_top_bf": {"16": [150], "20": [150]}}}, 18), 20)
        self.assertEqual(pricing.white_top_bf_for({"papers_stocked": {"white_top_bf": {"16": [150], "22": [150]}}}, 18), 16)
        self.assertEqual(pricing.white_top_bf_for({}, 18), 18)                                   # an old card: the grade's BF

    def wt_layer(self, card):
        import copy, catalog
        k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        for kk in ("capability", "materials"):
            for x, v in card[kk].items():
                k[kk][x] = v
        q = pricing.quote({"style": "rsc", "inner_dims": [250, 180, 80], "ply": 3, "quantity": 1000, "print_method": "none", "outside_face": "white_top"}, k)
        self.assertTrue(q["can_make"], q.get("cannot"))
        return next(l for l in q["board"]["layers"] if l.get("paper") == "white_top")

    def test_white_board_on_a_kraft_grade_uses_the_nearest_white_top_bf(self):     # W4
        l = self.wt_layer(self.card({"16": [150], "22": [150]}))
        # 20 Dec (decision 1): kraft is stocked, so the board is built from stock and keeps its strength: 150 x 22 BF, not the weaker 16 BF
        self.assertEqual((l["gsm"], l["bf"]), (150, 22))
        self.assertEqual(pricing.white_top_bf_for({"papers_stocked": {"white_top_bf": {"16": [150], "22": [150]}}}, 18), 16)   # W4 rule, unchanged

    def test_an_old_card_keeps_the_grade_bf(self):                                   # W5: as today
        l = self.wt_layer(self.card(None))
        self.assertEqual(l["bf"], 18)

    def test_validation_takes_the_bf_rows(self):
        self.assertNotIn("materials.papers_stocked", pricing.validate_rate_card(self.card({"16": [150], "22": [200]})))
        self.assertIn("materials.papers_stocked", pricing.validate_rate_card(self.card({"x": [150]})))


if __name__ == "__main__":
    unittest.main()
