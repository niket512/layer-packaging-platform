"""The rigid quote's explanation names the margin the price used: the rigid margin when the factory set one."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import catalog  # noqa: E402
import pricing  # noqa: E402

BOOK = {"design": "R-BOOK", "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art", "closure": "magnet",
        "print_method": "offset", "print_colours": 4, "finish": "matte_lam", "quantity": 1000}


class RigidMarginText(unittest.TestCase):
    def quote(self, rigid_margin):
        rc = copy.deepcopy(pricing.full_rate_card(dict(catalog.DEMO_MAKERS)["MK-KAVERI"]))
        rc["commercial"]["margin_pct"] = 12
        rc["rigid"]["margin_pct"] = rigid_margin
        return pricing.quote(BOOK, rc)

    def test_the_text_names_the_rigid_margin_the_price_used(self):
        q = self.quote(20)
        self.assertTrue(any(e.startswith("Margin 20% (rigid)") for e in q["explain"]), q["explain"])
        margin = next(r for r in q["breaks"][0]["cost_split"] if r["key"] == "margin")["per_box"]
        cost = sum(r["per_box"] for r in q["breaks"][0]["cost_split"] if r["key"] != "margin")
        self.assertAlmostEqual(margin / cost, 0.20, places=2)

    def test_blank_rigid_margin_uses_the_factory_margin(self):
        q = self.quote(None)
        self.assertTrue(any(e.startswith("Margin 12%") for e in q["explain"]), q["explain"])


if __name__ == "__main__":
    unittest.main()
