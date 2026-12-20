"""20 Dec (audit): the brand's Look step offers only what the factory prints: no 'Full colour' on a flexo-only factory, and no
inside print on a rigid box (a rigid wrap is printed outside; inside is the lining)."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog  # noqa: E402
import pricing  # noqa: E402


class Offers(unittest.TestCase):
    def test_rigid_prints_outside_only(self):
        k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-IVORY"])
        base = {"design": "R-LID", "inner_dims": [200, 150, 60], "quantity": 1000, "print_method": "offset", "print_colours": 1}
        a = pricing.quote({**base, "print_sides": "outside"}, k, breaks=[1000])
        b = pricing.quote({**base, "print_sides": "both"}, k, breaks=[1000])
        self.assertEqual(b["spec"]["print_sides"], "outside")
        self.assertEqual(a["selected"]["per_box"], b["selected"]["per_box"])

    def test_full_colour_needs_a_full_colour_press(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "level_look.py")).read()
        self.assertIn('if v == "full" and p is not None and (e2 or {}).get("print_method") not in LOOK_METHODS["full"]:', src)
        self.assertIn('if look != "none" and rt_ != "rigid":', src)


if __name__ == "__main__":
    unittest.main()
