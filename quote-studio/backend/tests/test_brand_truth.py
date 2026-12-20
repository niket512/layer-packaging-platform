"""20 Dec (audit): the brand sees what the factory will quote: the exact order total, an order under the smallest job said,
sizes in the unit typed, a design by its name, and a custom strength named BS x."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402
import spec  # noqa: E402


class Truth(unittest.TestCase):
    def test_below_min_job(self):
        k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-PRINTLOOP"])
        row = {"data": k}
        sp = {"design": "0427", "inner_dims": [100, 80, 40], "quantity": 60, "print_method": "none"}
        q = pricing.quote(sp, k, breaks=[60])
        mj = pricing.min_job_for_type(pricing.full_rate_card(k), q["spec"])
        r = server._below_min_job(row, sp, q)
        if mj and q["selected"]["order_value"] + q["selected"]["one_time_total"] < mj:
            self.assertEqual(r["min"], round(mj))
        else:
            self.assertIsNone(r)

    def test_sizes_and_names_for_brands(self):
        b = {"size_unit": "in", "typed": {"product_dims": {"values": [8, 6, 4], "unit": "in"}}}
        self.assertEqual(spec.brand_describe("product_dims", [203.2, 152.4, 101.6], b), "8 × 6 × 4 in")
        self.assertEqual(spec.brand_describe("design", "0427"), "Mailer box")
        self.assertEqual(spec.describe("strength", "bs_12"), "BS 12")
        self.assertEqual(spec.describe("strength", "medium"), "Medium")


if __name__ == "__main__":
    unittest.main()
