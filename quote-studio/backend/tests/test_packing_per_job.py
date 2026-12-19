"""PACKING_PER_JOB_MATRIX (19 Dec): Quote a job's packing for one job: ₹ a box (P1) and a shipper (P2), over the factory's own;
blank = the factory's (P3); added on top when packing is inside the conversion rate (P4)."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402

CORR = {"style": "rsc", "inner_dims": [250, 180, 120], "quantity": 1000, "print_method": "none", "ply": 3, "flute": "B"}
CARTON = {"design": "0443", "inner_dims": [60, 40, 120], "quantity": 1000, "print_method": "offset", "print_colours": 4}
RIGID = {"design": "R-LID", "inner_dims": [200, 150, 60], "quantity": 1000}


def kaveri():
    return copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])


def sel(spec, rc, fields=None):
    q = pricing.quote(spec, server.job_card(rc, fields or {}), breaks=[spec["quantity"]])
    assert q["can_make"], q.get("cannot")
    return q["selected"]


def packing(s):
    return next((r["per_box"] for r in s["cost_split"] if r["key"] == "packing"), 0.0)


class PackingPerJob(unittest.TestCase):
    def test_blank_is_the_factorys(self):                                                   # P3
        k = kaveri()
        self.assertIs(server.job_card(k, {}), k)
        self.assertIs(pricing.with_job_packing(k, {"packing_per_box": None, "shipper": {"inr": 40}}), k)    # a shipper needs both
        for spec in (CORR, CARTON, RIGID):
            with self.subTest(spec=spec.get("design", "rsc")):
                a, b = sel(spec, k), pricing.quote(spec, k, breaks=[spec["quantity"]])["selected"]
                self.assertEqual(a["per_box"], b["per_box"])
                self.assertAlmostEqual(a["calc"]["packing_factory"], packing(a), places=2)

    def test_a_box_rate_replaces_the_factorys_on_every_type(self):                           # P1
        k = kaveri()
        for spec in (CORR, CARTON, RIGID):
            with self.subTest(spec=spec.get("design", "rsc")):
                s0, s1 = sel(spec, k), sel(spec, k, {"packing_per_box": 2})
                self.assertAlmostEqual(packing(s1), 2.0, places=2)
                self.assertGreater(s1["per_box"], s0["per_box"])
                self.assertEqual(s1["calc"]["packing_factory"], s0["calc"]["packing_factory"])    # the grey value stays the factory's
        self.assertNotIn("job_packing", k.get("making") or {})                                    # the card is untouched

    def test_a_shipper_is_added_on_top(self):                                                # P2
        k = kaveri()
        s0, s1 = sel(CORR, k), sel(CORR, k, {"shipper": {"inr": 40, "per": 25}})
        self.assertAlmostEqual(packing(s1) - packing(s0), 40 * 40 / 1000, places=2)          # 40 shippers at ₹40 over 1,000 boxes

    def test_a_job_shipper_replaces_the_factorys(self):                                      # P2
        k = kaveri()
        k.setdefault("making", {})["packing"] = {"labour_per_box": 0.2, "shipper_inr": 50, "per_shipper": 10}
        k.setdefault("modes", {})["corr_packing"] = "detail"
        s0, s1 = sel(CORR, k), sel(CORR, k, {"shipper": {"inr": 40, "per": 25}})
        self.assertAlmostEqual(packing(s0), 0.2 + 50 * 100 / 1000, places=2)
        self.assertAlmostEqual(packing(s1), 0.2 + 40 * 40 / 1000, places=2)

    def test_inside_conversion_adds_the_jobs(self):                                          # P4
        k = kaveri()
        k.setdefault("making", {}).update(conversion_mode="constant", conversion_per_kg=12, conversion_includes_packing=True)
        s0, s1 = sel(CORR, k), sel(CORR, k, {"packing_per_box": 1})
        self.assertEqual(packing(s0), 0.0)
        self.assertAlmostEqual(packing(s1), 1.0, places=2)

    def test_bad_values_are_ignored(self):
        k = kaveri()
        for f in ({"packing_per_box": -1}, {"packing_per_box": "2"}, {"shipper": {"inr": 40, "per": 0}}, {"shipper": "x"}):
            self.assertIs(pricing.with_job_packing(k, f), k, f)


if __name__ == "__main__":
    unittest.main()
