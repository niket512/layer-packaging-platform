"""PRICE_BASIS_MATRIX (17 Dec): each paper / carton board priced by one rate or by its table, chosen by a switch (S1-S6)."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog  # noqa: E402
import pricing  # noqa: E402


class Engine(unittest.TestCase):
    def test_one_rate_never_reads_the_table(self):                                   # S2 / S6
        m = pricing.full_rate_card({"materials": {"white_top_per_kg": 50, "white_top_by_bf": {"18": 60},
                                                  "duplex_grey_per_kg": 45, "duplex_grey_by_gsm": {"250_350": 55}}})["materials"]
        self.assertEqual((pricing.white_top_rate(m, 18), pricing.duplex_rate(m, "grey", gsm=300)), (60, 55))      # a card from before: as today
        m["price_by"] = {"white_top": "one", "duplex_grey": "one"}
        self.assertEqual((pricing.white_top_rate(m, 18), pricing.duplex_rate(m, "grey", gsm=300)), (50, 45))

    def test_carton_board_one_rate(self):
        b = {"label": "Grey-back duplex", "per_kg": 40, "gsm": [250, 300], "gsm_prices": {"300": 46}, "offered": True}
        rc = {"carton": {"boards": {"gd2": b}}}
        s = {"carton_board": "gd2", "carton_gsm": 300}
        self.assertEqual(pricing.carton_board(s, pricing.full_rate_card(rc))["layers"][0]["per_kg"], 46)
        b["price_by"] = "one"
        self.assertEqual(pricing.carton_board(s, pricing.full_rate_card(rc))["layers"][0]["per_kg"], 40)

    def test_a_saved_card_opens_as_it_prices(self):                                  # S5
        rc = {"materials": {"white_top_per_kg": 50, "white_top_by_bf": {"18": 60}, "paper_bf": {"18": 30, "20": 32}, "paper_bf_whole": True},
              "carton": {"boards": {"gd2": {"per_kg": 40, "gsm": [250, 300], "gsm_prices": {"300": 46}, "offered": True}}}}
        f = pricing.card_for_form(rc)
        self.assertEqual(f["materials"]["price_by"]["white_top"], "bf")
        self.assertEqual(f["materials"]["white_top_by_bf"], {"18": 60, "20": 50})      # the blank BF written out at the one rate
        self.assertEqual(f["materials"]["price_by"]["duplex_grey"], "one")
        gd = f["carton"]["boards"]["gd2"]
        self.assertEqual((gd["price_by"], gd["gsm_prices"]), ("gsm", {"300": 46, "250": 40}))
        self.assertEqual(pricing.card_for_form({"materials": {"white_top_per_kg": 50}})["materials"]["price_by"]["white_top"], "one")

    def test_bad_switch_refused(self):
        self.assertIn("materials.price_by", pricing.validate_rate_card({"materials": {"price_by": {"white_top": "gsm"}}}))


class Needed(unittest.TestCase):
    def test_table_rows_are_needed_one_by_one(self):                                # S3 / S6
        raw = {"capability": {"materials": ["corrugated"], "outside_faces": ["kraft", "white_top"]}, "board_source": "reels",
               "materials": {"price_by": {"white_top": "bf"}, "paper_bf": {"18": 30, "22": 34}, "paper_bf_whole": True, "white_top_by_bf": {"18": 55}}}
        self.assertEqual([p for p, _ in catalog.basis_rows_needed(raw)], ["materials.white_top_by_bf.22"])
        self.assertTrue(catalog._met("materials.white_top_per_kg", raw))              # the one rate isn't asked on By BF

    def test_carton_board_gsm_rows(self):
        raw = {"capability": {"materials": ["carton"], "carton_backings": ["card"]},
               "carton": {"boards": {"gd2": {"label": "Grey-back duplex", "price_by": "gsm", "gsm": [250, 300], "gsm_prices": {"250": 40}, "offered": True}}}}
        self.assertEqual([p for p, _ in catalog.basis_rows_needed(raw)], ["carton.boards.gd2.gsm_prices.300"])
        self.assertTrue(catalog._met("carton.boards", raw))


if __name__ == "__main__":
    unittest.main()
