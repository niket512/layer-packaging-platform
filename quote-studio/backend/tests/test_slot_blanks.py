"""8 Dec 2026: a slotted box (RSC) goes through the slotter and printer-slotter one blank at a time; the corrugator
sheet is cut into blanks first. Passes are blanks, not corrugator sheets (10 blanks a sheet was charged as 1 pass)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pricing  # noqa: E402

SP = {"style": "rsc", "inner_dims": [200, 150, 100], "quantity": 1000, "ply": 3, "flute": "E"}


def ops(q):
    return {r["op"]: r for r in q["selected"]["routing"]}


class SlotPerBlank(unittest.TestCase):
    def test_slotter_counts_blanks(self):
        q = pricing.quote(SP, {})
        ups, sheets = q["layout"]["ups"], q["selected"]["sheets"]
        self.assertGreater(ups, 1)                                      # several blanks on a corrugator sheet
        slot = ops(q)["Slot and crease"]
        self.assertEqual(slot["units"], sheets * ups)
        rc = pricing.full_rate_card({})
        self.assertAlmostEqual(slot["run_inr"], sheets * ups * rc["operations"]["slot_crease"]["per_1000"] / 1000, delta=1)

    def test_printer_slotter_prints_one_blank(self):
        q = pricing.quote({**SP, "print_method": "flexo", "print_colours": 1}, {})
        self.assertEqual(ops(q)["Flexo print"]["units"], q["selected"]["sheets"] * q["layout"]["ups"])

    def test_die_cut_box_still_counts_sheets(self):
        q = pricing.quote({"style": "mailer", "inner_dims": [150, 100, 50], "quantity": 3000, "ply": 3, "flute": "E",
                           "print_method": "flexo", "print_colours": 1}, {})
        self.assertEqual(ops(q)["Flexo print"]["units"], q["selected"].get("print_sheets") or q["selected"]["sheets"])


if __name__ == "__main__":
    unittest.main()
