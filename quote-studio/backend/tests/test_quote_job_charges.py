"""QUOTE_JOB_CHARGES_MATRIX (17 Dec): Quote a job prices every quantity on one layout (J1), the die and insert editable for one job
(J3 / J4), and the quote text lists the box price, the insert and each one-time charge apart (J6)."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog  # noqa: E402
import maker_jobs  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402

F = {"material": "corrugated", "style": "mailer", "inner_dims": [250, 180, 80], "ply": 3, "quantity": 1000,
     "quantity_breaks": [1000, 20000, 60000], "print_method": "none", "insert": "diecut_tray"}


def job(extra=None):
    k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
    f = {**F, **(extra or {})}
    rc = server.job_card(k, f)
    sp, _ = server.test_brief(f, rc)
    q = server.one_layout(pricing.quote(sp, rc), sp, rc, None)
    server.job_charges(q, f)
    return q, pricing.quote(sp, rc)


def die(b):
    return next(o["inr"] for o in b["one_time"] if o["key"] == "die")


class Charges(unittest.TestCase):
    def test_one_die_for_every_quantity(self):                          # J1
        q, brand = job()
        self.assertEqual(len({die(b) for b in q["breaks"]}), 1)
        self.assertGreater(len({die(b) for b in brand["breaks"]}), 1)       # the brand route is untouched
        self.assertEqual(q["breaks"][0]["per_box"], brand["breaks"][0]["per_box"])      # the main quantity: the same price

    def test_die_and_insert_for_this_job(self):                         # J3 / J4
        q0, _ = job()
        q, _ = job({"die_inr": 3000, "insert_per_box": 2})
        self.assertTrue(all(die(b) == 3000 for b in q["breaks"]))
        for b0, b in zip(q0["breaks"], q["breaks"]):
            self.assertAlmostEqual(b["per_box"] - b0["per_box"], 2 - b0["insert_engine"], places=2)

    def test_quote_text_lists_charges_apart(self):                      # J6
        q, _ = job({"die_inr": 3000})
        t = maker_jobs.quote_text(q)
        self.assertIn("Insert: ₹", t)
        self.assertIn("Die: ₹3,000 one-time", t)


if __name__ == "__main__":
    unittest.main()
