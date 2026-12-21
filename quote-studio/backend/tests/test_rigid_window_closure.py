"""20 Dec (research): a rigid box's window is priced (it was ₹0) and refused where the factory doesn't patch windows; a flap box can
have a magnet and a ribbon pull together, both priced."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog  # noqa: E402
import pricing  # noqa: E402


def ivory():
    return copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-IVORY"])


def pb(spec, k):
    q = pricing.quote(spec, k, breaks=[spec["quantity"]])
    return q["selected"]["per_box"] if q["can_make"] else q["cannot"]


class Rigid(unittest.TestCase):
    def test_window_is_priced_or_refused(self):
        k = ivory()
        base = {"design": "R-LID", "inner_dims": [200, 150, 60], "quantity": 1000, "print_method": "none"}
        k["operations"].setdefault("window_patch", {})["offered"] = False
        self.assertIn("No window patching", pb({**base, "features": ["window"]}, k))
        k["operations"]["window_patch"]["offered"] = True
        self.assertGreater(pb({**base, "features": ["window"]}, k), pb(base, k))

    def test_window_with_wastage_card_percent(self):
        # live check 21 Dec: with the Wastage card in % mode the window's rates overwrote the wastage plan (KeyError 'cost_pct')
        k = ivory()
        k["materials"].setdefault("wastage", {}).update({"mode": "cost", "cost_pct": 3})
        k["operations"].setdefault("window_patch", {}).update({"offered": True, "setup": 300, "per_box": 1, "film_per_m2": 40})
        base = {"design": "R-LID", "inner_dims": [200, 150, 60], "quantity": 1000, "print_method": "none"}
        self.assertGreater(pb({**base, "features": ["window"]}, k), pb(base, k))

    def test_magnet_and_ribbon_together(self):
        k = ivory()
        self.assertIn("magnet_ribbon", pricing.rigid_closures(pricing.full_rate_card(k)))
        base = {"design": "R-BOOK", "inner_dims": [200, 150, 60], "quantity": 1000, "print_method": "none"}
        both, mag = pb({**base, "closure": "magnet_ribbon"}, k), pb({**base, "closure": "magnet"}, k)
        self.assertGreater(both, mag)


if __name__ == "__main__":
    unittest.main()
