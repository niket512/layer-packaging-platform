"""PINS_AND_PAPERS_MATRIX K1 (20 Dec): kraft shades made general: golden, black and coloured, each an outside paper with its own extra ₹/kg
on the visible kraft liners; golden prices as before."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog  # noqa: E402
import pricing  # noqa: E402

SPEC = {"style": "rsc", "inner_dims": [300, 200, 150], "quantity": 1000, "print_method": "none", "ply": 3, "flute": "B"}


def card(faces=("kraft", "golden", "black", "coloured"), extra=None):
    k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
    k["capability"]["outside_faces"] = list(faces)
    k["materials"]["kraft_shade_extra"] = extra or {"golden": 3, "black": 55, "coloured": 6}
    return k


def quote(k, face):
    q = pricing.quote({**SPEC, "outside_face": face}, k, breaks=[1000])
    assert q["can_make"], q.get("cannot")
    return q


class Shades(unittest.TestCase):
    def test_each_shade_is_offered_and_priced_with_its_own_extra(self):
        k = card()
        self.assertEqual(pricing.kraft_shades(pricing.full_rate_card(k)), ["natural", "golden", "black", "coloured"])
        base = quote(k, "kraft")
        for face, extra in (("golden", 3), ("black", 55), ("coloured", 6)):
            with self.subTest(face=face):
                q = quote(k, face)
                top = q["board"]["layers"][0]
                self.assertEqual(top.get("shade"), face)
                self.assertAlmostEqual(top["per_kg"] - base["board"]["layers"][0]["per_kg"], extra)
                self.assertGreater(q["selected"]["per_box"], base["selected"]["per_box"])
        self.assertGreater(quote(k, "black")["selected"]["per_box"], quote(k, "coloured")["selected"]["per_box"])

    def test_a_shade_not_offered_falls_back_to_brown(self):
        k = card(faces=("kraft", "golden"))
        q = quote(k, "black")
        self.assertIsNone(q["board"]["layers"][0].get("shade"))

    def test_golden_prices_as_before(self):
        k = card(faces=("kraft", "golden"), extra={"golden": 3})
        self.assertEqual(quote(k, "golden")["board"]["layers"][0]["shade"], "golden")

    def test_brand_board_colours_list_each_shade(self):
        import level_board
        self.assertEqual({level_board.SHADE_LABEL[s] for s in pricing.SHADE_FACES}, {"Kraft · golden", "Kraft · black", "Kraft · coloured"})


if __name__ == "__main__":
    unittest.main()
