"""Lamination priced per sq inch (new cards) or per m² (cards saved before): finishing.lam_unit."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pricing  # noqa: E402

SPEC = {"style": "rsc", "inner_dims": [300, 200, 150], "ply": 3, "flute": "B", "quantity": 1000,
        "print_method": "flexo", "print_colours": 1, "finish": "gloss_lam"}


def lam_inr(rc, finish="gloss_lam"):
    q = pricing.quote({**SPEC, "finish": finish}, rc)
    return next(r["run_inr"] for r in q["selected"]["routing"] if "lamination" in r["op"]), q


class LamUnit(unittest.TestCase):
    def test_new_card_is_per_m2(self):
        self.assertEqual(pricing.full_rate_card({})["finishing"]["lam_unit"], "m2")     # 12 Dec: per m², as Kasif's form asks
        self.assertEqual(pricing.validate_rate_card({}), [])

    def test_sq_inch_and_m2_price_alike(self):
        per_in, q = lam_inr({"finishing": {"lam_unit": "sqin", "gloss_lam_per_m2": 0.01}})
        per_m2, _ = lam_inr({"finishing": {"lam_unit": "m2", "gloss_lam_per_m2": 0.01 * pricing.SQIN_PER_M2}})
        self.assertAlmostEqual(per_in, per_m2, delta=1)
        area_sqin = q["selected"]["sheets"] * q["layout"]["sheet_m2"] * pricing.SQIN_PER_M2
        self.assertAlmostEqual(per_in, area_sqin * 0.01, delta=1)

    def test_old_card_keeps_its_per_m2_rates(self):
        old = {"finishing": {"gloss_lam_per_m2": 8}}                  # saved before lam_unit existed
        fin = pricing.full_rate_card(old)["finishing"]
        self.assertEqual((fin["lam_unit"], fin["gloss_lam_per_m2"], fin["matte_lam_per_m2"]), ("m2", 8, 11))
        same, _ = lam_inr({"finishing": {"lam_unit": "m2", "gloss_lam_per_m2": 8}})
        self.assertEqual(lam_inr(old)[0], same)

    def test_bad_unit_is_rejected(self):
        self.assertIn("finishing.lam_unit", pricing.validate_rate_card({"finishing": {"lam_unit": "cm2"}}))


if __name__ == "__main__":
    unittest.main()
