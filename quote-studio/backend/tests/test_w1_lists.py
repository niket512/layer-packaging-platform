"""13 Dec list changes: flutes (3-ply G; 5-ply AA with BB, CC; 7-ply AAA, ABA, ACA, BBB, BCB, CCC), up to 9 print colours, no "How you make board",
no litho-lam in the factory tabs. Additive: every existing flute, combination and price is unchanged."""
import unittest

import catalog
import pricing
import spec
import dieline


class Flutes(unittest.TestCase):
    def test_new_ticks_are_offered(self):
        t = pricing.COMBO_TICKS
        self.assertIn("G", t["single"])
        for c in ("AA", "BB", "CC"):
            self.assertIn(c, t["double"])
        for c in ("ABC", "BBC", "AAA", "ABA", "ACA", "BBB", "BCB", "CCC"):
            self.assertIn(c, t["triple"])

    def test_each_has_a_ply_a_thickness_and_a_label(self):
        for c in ("G", "AA", "AAA", "ABA", "ACA", "BBB", "BCB", "CCC"):
            self.assertIn(c, pricing.COMBO_SPEC, c)
            self.assertIn(c, dieline.CALIPER, c)
            self.assertIn(c, pricing.DEFAULT_RATE_CARD["geometry"]["caliper_mm"], c)
            self.assertIn(c, spec.ENUMS["flute"], c)
        self.assertEqual([pricing.COMBO_SPEC[c][0] for c in ("G", "AA", "AAA")], [3, 5, 7])
        self.assertIn("G", pricing.DEFAULT_RATE_CARD["materials"]["takeup"])

    def test_triple_walls_keep_their_three_flutes(self):
        self.assertEqual(pricing._flutes(7, "ABA"), ["A", "B", "A"])
        self.assertEqual(pricing._flutes(7, "AAA"), ["A", "A", "A"])
        self.assertEqual(pricing._flutes(5, "AA"), ["A", "A"])

    def test_a_card_that_ticks_them_can_price_a_box(self):
        rc = pricing.card_for_form(dict(catalog.DEMO_MAKERS)["MK-NANDI"])
        rc["capability"]["flute_combos"] = ["B", "G", "AA", "AAA", "ABA"]
        sp = {"design": "0201", "inner_dims": [300, 200, 150], "quantity": 1000, "ply": 7, "flute": "ABA", "print_method": "none"}
        q = pricing.quote(sp, rc)
        self.assertTrue(q["can_make"], q.get("cannot"))

    def test_existing_combinations_are_unchanged(self):
        for c in ("E", "B", "C", "A", "F", "BC", "EB", "BE", "AC", "AB", "BB", "ABC", "BBC"):
            self.assertIn(c, pricing.COMBO_SPEC, c)
        self.assertEqual(dieline.CALIPER["ABC"], 12.0)


class Rest(unittest.TestCase):
    def test_nine_colours(self):
        self.assertEqual(spec.clean("print_colours", 9), 9)
        with self.assertRaises(ValueError):
            spec.clean("print_colours", 10)

    def test_board_make_and_litholam_are_not_asked(self):
        rows = {f[0] for s in catalog.RATE_SECTIONS for f in s["fields"]}
        self.assertNotIn("capability.board_make", rows)
        self.assertNotIn("capability.board_make", catalog.START_NEEDED)
        self.assertEqual(set(catalog.CHOICES["backing"]), {"card", "flute"})          # 16 Dec (M1): On flute is ticked again, for mono cartons
        corr = next(s for s in catalog.RATE_SECTIONS if s["id"] == "corr_stock")
        self.assertNotIn("capability.carton_backings", [f[0] for f in corr["fields"]])


if __name__ == "__main__":
    unittest.main()
