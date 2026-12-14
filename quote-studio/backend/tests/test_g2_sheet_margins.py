"""G2 (14 Dec): the gripper edge is applied when we choose the corrugated sheet (it was only used to check a typed sheet), and the
sheet length can have its own end trim: his sheet is 30 mm each side of the width, 30 mm once on the length."""
import copy
import os
import sys
import unittest

os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dieline  # noqa: E402
import pricing  # noqa: E402

SPEC = {"design": "0885", "inner_dims": [210.82, 160.02, 55.88], "quantity": 1000, "print_method": "none", "ply": 3, "flute": "E"}


def sheet(**geo):
    rc = pricing.full_rate_card({"capability": {"plies": [3], "flutes": ["E"]}, "geometry": geo})
    return pricing.quote(copy.deepcopy(SPEC), rc, breaks=[1000])["layout"]["sheet_mm"]


class SheetMargins(unittest.TestCase):
    @staticmethod
    def two_up(**kw):          # a square blank: the sheet is the same whichever way it is turned
        return next(x for x in dieline.layouts(300, 300, 2000, 2000, gap=4, **kw) if x["ups"] == 1)

    def test_gripper_is_added_once_to_the_length(self):
        a, b = self.two_up(trim=10, gripper=0), self.two_up(trim=10, gripper=30)
        self.assertAlmostEqual(b["sheet_mm"][1] - a["sheet_mm"][1], 30, places=1)
        self.assertEqual(b["sheet_mm"][0], a["sheet_mm"][0])

    def test_end_trim_only_changes_the_length(self):
        a, b = self.two_up(trim=30), self.two_up(trim=30, end_trim=0)
        self.assertEqual(a["sheet_mm"][0], b["sheet_mm"][0])
        self.assertAlmostEqual(a["sheet_mm"][1] - b["sheet_mm"][1], 60, places=1)

    def test_the_card_gripper_changes_the_sheet_we_choose(self):
        self.assertGreater(sheet(sheet_gripper_mm=30)[1], sheet(sheet_gripper_mm=0)[1] - 1)
        self.assertNotEqual(sheet(sheet_gripper_mm=100), sheet(sheet_gripper_mm=0))

    def test_defaults_are_unchanged(self):
        self.assertEqual(sheet(), sheet(sheet_end_trim_mm=None, sheet_gripper_mm=0))

    def test_a_negative_margin_is_refused(self):
        rc = pricing.full_rate_card({"geometry": {"sheet_end_trim_mm": -5}})
        self.assertIn("geometry.sheet_end_trim_mm", pricing.validate_rate_card(rc))


if __name__ == "__main__":
    unittest.main()
