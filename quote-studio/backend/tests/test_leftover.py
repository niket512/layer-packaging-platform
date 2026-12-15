"""16 Dec (user): Quote a job's "Charge the leftover sheet" tick. Ticked (default) = today's price; unticked = the board is paid
only on what the blanks need (blanks, gaps, trims, gripper), never the rest of a bought sheet, a reel's strip or a machine minimum."""
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import catalog  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402

JS = (Path(__file__).resolve().parents[2] / "web" / "maker" / "maker.js").read_text()
RAW = dict(catalog.DEMO_MAKERS)["MK-KAVERI"]
CARTON = {"design": "TUCK", "material": "carton", "backing": "card", "inner_dims": [60, 60, 150], "print_method": "offset", "print_colours": 4, "quantity": 2000}
CORR = {"design": "0427", "material": "corrugated", "inner_dims": [250, 180, 80], "quantity": 1000, "print_method": "flexo", "print_colours": 1}


def priced(f, raw=RAW):
    sp, _ = server.test_brief(f, raw)
    q = pricing.quote(sp, raw)
    assert q["can_make"], q["cannot"]
    return q


class Leftover(unittest.TestCase):
    def test_ticked_is_todays_price(self):
        self.assertEqual(priced({**CARTON, "leftover_charged": True})["selected"]["per_box"], priced(CARTON)["selected"]["per_box"])

    def test_unticked_pays_only_what_the_blanks_need(self):
        a, b = priced(CARTON), priced({**CARTON, "leftover_charged": False})
        self.assertLess(b["selected"]["per_box"], a["selected"]["per_box"])
        self.assertEqual(b["selected"]["sheets"], a["selected"]["sheets"])          # the sheets run don't change
        c = b["selected"]["calc"]["board"]
        self.assertAlmostEqual(c["area"], b["selected"]["sheets"] * pricing.need_m2(b["layout"], b["geometry"]), delta=0.5)

    def test_a_cut_to_size_sheet_has_no_leftover(self):
        self.assertEqual(priced({**CORR, "leftover_charged": False})["selected"]["per_box"], priced(CORR)["selected"]["per_box"])

    def test_a_reel_strip_is_not_paid_when_unticked(self):
        import copy
        raw = copy.deepcopy(RAW)
        raw.setdefault("capability", {}).update(corr_sheets_mode="reels", reel_choice="rule", reel_plus_in=1, reel_min_in=24)
        a, b = priced(CORR, raw), priced({**CORR, "leftover_charged": False}, raw)
        self.assertLess(b["selected"]["per_box"], a["selected"]["per_box"])

    def test_the_page(self):
        self.assertIn("' Charge the leftover sheet'", JS)
        self.assertIn("if (t.leftover_charged === false && type !== 'rigid') f.leftover_charged = false;", JS)


if __name__ == "__main__":
    unittest.main()
