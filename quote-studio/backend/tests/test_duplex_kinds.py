"""DUPLEX_KINDS_MATRIX (16 Dec): grey back and white back, each switched on (Outside / Inside papers) and priced on its own; an old
card's one duplex price is written out to both (no price moves); each back offered needs its own price, on every publish."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog  # noqa: E402
import pricing  # noqa: E402


def card(faces, **m):
    return {"capability": {"materials": ["corrugated"], "outside_faces": faces, "inside_faces": ["kraft"]}, "board_source": "reels",
            "materials": {"paper_bf": {"18": 30, "20": 32}, **m}}


class OwnPrice(unittest.TestCase):
    def test_each_back_its_own_price(self):
        m = pricing.full_rate_card(card(["kraft", "duplex_grey", "duplex_white"], duplex_grey_per_kg=52, duplex_white_back_per_kg=61))["materials"]
        self.assertEqual((pricing.duplex_rate(m, "grey"), pricing.duplex_rate(m, "white")), (52, 61))
        m["duplex_white_by_gsm"] = {"250_350": 64}                       # 17 Dec (TOP_PAPERS D2): by GSM band, never by BF
        self.assertEqual((pricing.duplex_rate(m, "white", gsm=300), pricing.duplex_rate(m, "white", gsm=230)), (64, 61))

    def test_a_back_with_no_price_never_takes_the_other(self):
        m = pricing.full_rate_card(card(["kraft", "duplex_grey", "duplex_white"], duplex_grey_per_kg=52))["materials"]
        self.assertIsNone(pricing.duplex_rate(m, "white"))

    def test_an_old_one_price_is_written_out_to_both(self):          # K6: no price moves
        m = pricing.card_for_form(card(["kraft", "duplex_grey", "duplex_white"], duplex_per_kg=50))["materials"]      # on load
        self.assertEqual((m["duplex_grey_per_kg"], m["duplex_white_back_per_kg"]), (50, 50))
        raw = pricing.full_rate_card(card(["kraft", "duplex_grey", "duplex_white"], duplex_per_kg=50))["materials"]      # not yet loaded: the same price
        self.assertEqual((pricing.duplex_rate(raw, "grey"), pricing.duplex_rate(raw, "white")), (50, 50))
        m2 = pricing.full_rate_card(card(["kraft", "duplex_white"], duplex_per_kg=50, duplex_white_back_per_kg=58))["materials"]
        self.assertEqual(pricing.duplex_rate(m2, "white"), 58)


class Needed(unittest.TestCase):
    def test_each_back_offered_needs_its_price(self):
        raw = card(["kraft", "duplex_grey", "duplex_white"], duplex_grey_per_kg=52)
        self.assertEqual([p for p, _ in catalog.paper_prices_needed(raw)], ["materials.duplex_white_back_per_kg"])
        raw["materials"]["duplex_white_back_per_kg"] = 61
        self.assertEqual(catalog.paper_prices_needed(raw), [])

    def test_every_bf_priced_answers_it(self):
        raw = card(["kraft", "duplex_white"], duplex_white_by_bf={"18": 60, "20": 62})
        self.assertEqual(catalog.paper_prices_needed(raw), [])

    def test_a_back_not_offered_is_not_needed(self):
        self.assertEqual(catalog.paper_prices_needed(card(["kraft"])), [])

    def test_a_new_factory_starts_on_brown_kraft(self):
        b = {".".join(p): v for p, v in catalog.blank_paths({"profile": {"name": "x"}})}
        self.assertEqual((b["capability.outside_faces"], b["capability.inside_faces"]), (["kraft"], ["kraft"]))


class Stock(unittest.TestCase):
    def test_a_list_for_each_back_is_valid(self):
        self.assertTrue(pricing._papers_ok({"kraft": {}, "duplex_grey": [250], "duplex_white": [300], "prices": {}}))


if __name__ == "__main__":
    unittest.main()
