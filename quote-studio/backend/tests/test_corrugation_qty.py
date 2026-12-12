"""Corrugation rate by quantity (12 Dec 2026, research/corrugation-by-qty/RESEARCH.md): making.corrugation_by_qty =
[{min_qty (boxes), per_kg}], the slab with the largest "from" at or below each quantity break replaces
making.corrugation_per_kg on all the order's board (start-up board and inserts too). Empty = the single rate, so every
saved card prices as before (checked against quote-studio-snapshots/2026-12-12-before-kraft-shade/).
Run from quote-studio/backend:  QS_QUIET=1 python3 -m unittest discover -s tests -q"""
import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["OPENAI_API_KEY"] = ""

import catalog  # noqa: E402
import pricing  # noqa: E402
from test_fixes import RSC, MAILER, saved_cards, with_  # noqa: E402
from test_kraft_shade import SNAPSHOT, run_snapshot  # noqa: E402
from test_material_layer import essentials, reference_specs  # noqa: E402

MAKERS = dict(catalog.DEMO_MAKERS)
ROOT = Path(__file__).resolve().parents[2]
INFO = {e["key"]: e for e in json.loads((ROOT / "web" / "maker" / "field_info.json").read_text())}
SLABS = [{"min_qty": 1, "per_kg": 14}, {"min_qty": 1000, "per_kg": 10}, {"min_qty": 5000, "per_kg": 7}]
BREAKS = {**RSC, "quantity": 500, "quantity_breaks": [500, 1000, 2000, 5000]}


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-change code not found")
class ZeroPriceChange(unittest.TestCase):
    def test_empty_slabs_price_as_before(self):
        cards = [rc for _m, rc in catalog.DEMO_MAKERS] + [rc for _n, rc in saved_cards()]
        js = [(sp, rc) for rc in cards for sp in reference_specs()[::2] + [RSC, MAILER, BREAKS]]
        before = run_snapshot([[sp, rc] for sp, rc in js])
        for (sp, rc), old in zip(js, before):
            with self.subTest(spec=sp, maker=rc["profile"].get("name")):
                self.assertEqual(essentials(pricing.quote(sp, with_(rc, **{"making.corrugation_by_qty": []}))),
                                 essentials(old))


class Engine(unittest.TestCase):
    def setUp(self):
        self.rc = with_(MAKERS["MK-NANDI"], **{"board_source": "reels"})

    def corr(self, rc, sp=BREAKS):
        return {b["qty"]: next(r["per_box"] for r in b["cost_split"] if r["key"] == "corrugation")
                for b in pricing.quote(sp, rc)["breaks"]}

    def test_slab_per_break(self):
        mk = pricing.full_rate_card(with_(self.rc, **{"making.corrugation_by_qty": SLABS}))["making"]
        self.assertEqual([pricing.corrugation_rate(mk, q) for q in (1, 999, 1000, 4999, 5000, 9999)], [14, 14, 10, 10, 7, 7])
        one = self.corr(self.rc)                                 # one rate: ₹8/kg at Nandi
        slab = self.corr(with_(self.rc, **{"making.corrugation_by_qty": SLABS}))
        for q, rate in ((500, 14), (1000, 10), (2000, 10), (5000, 7)):
            self.assertAlmostEqual(slab[q] / one[q], rate / 8, delta=0.02, msg=q)

    def test_slab_equal_to_rate_is_no_change(self):
        same = with_(self.rc, **{"making.corrugation_by_qty": [{"min_qty": 1, "per_kg": 8}]})
        self.assertEqual(essentials(pricing.quote(BREAKS, same)), essentials(pricing.quote(BREAKS, self.rc)))

    def test_below_first_slab_uses_the_single_rate(self):
        rc = with_(self.rc, **{"making.corrugation_by_qty": [{"min_qty": 5000, "per_kg": 6}]})
        self.assertEqual(self.corr(rc)[500], self.corr(self.rc)[500])
        self.assertLess(self.corr(rc)[5000], self.corr(self.rc)[5000])

    def test_sheet_buyers_and_weight_method_unaffected(self):
        for rc in (MAKERS["MK-FOLDWELL"], with_(self.rc, **{"method": "weight"})):
            self.assertEqual(essentials(pricing.quote(BREAKS, with_(rc, **{"making.corrugation_by_qty": SLABS}))),
                             essentials(pricing.quote(BREAKS, rc)))

    def test_validation(self):
        self.assertEqual(pricing.validate_rate_card(with_(self.rc, **{"making.corrugation_by_qty": SLABS})), [])
        bad = pricing.validate_rate_card({"making": {"corrugation_by_qty": [{"min_qty": 0, "per_kg": 5}, {"min_qty": 10}]}})
        # the rows are the ones the editor shows: row 0 is the seeded from-1-box rate, so the bad rows are 1 and 2
        self.assertEqual([b for b in bad if b.startswith("making.corrugation_by_qty")],
                         ["making.corrugation_by_qty.1", "making.corrugation_by_qty.2"])
        self.assertIn("making.corrugation_by_qty", pricing.validate_rate_card({"making": {"corrugation_by_qty": {"a": 1}}}))


class Form(unittest.TestCase):
    def test_one_corrugation_input(self):
        fields = [f[0] for s in catalog.RATE_SECTIONS for f in s["fields"]]
        self.assertNotIn("making.corrugation_per_kg", fields)
        self.assertNotIn("making.corrugation_per_kg", catalog.ESSENTIALS)
        self.assertNotIn("making.corrugation_per_kg", INFO)

    def test_single_rate_becomes_first_row(self):
        mk = pricing.full_rate_card(with_(MAKERS["MK-NANDI"], **{"making.corrugation_by_qty": []}))["making"]
        self.assertEqual(mk["corrugation_by_qty"], [{"min_qty": 1, "per_kg": mk["corrugation_per_kg"]}])
        ladder = pricing.full_rate_card(with_(MAKERS["MK-NANDI"], **{"making.corrugation_by_qty": [{"min_qty": 5000, "per_kg": 6}]}))["making"]
        self.assertEqual(ladder["corrugation_by_qty"][0], {"min_qty": 1, "per_kg": ladder["corrugation_per_kg"]})

    def test_row_essentials_not_monthly_and_info(self):
        rows = {f[0]: f for s in catalog.RATE_SECTIONS for f in s["fields"]}
        self.assertEqual(rows["making.corrugation_by_qty"][2], "table:corr_slabs")
        self.assertIn("making.corrugation_by_qty", catalog.ESSENTIALS)
        self.assertNotIn("making.corrugation_by_qty", catalog.MONTHLY)
        self.assertNotIn("making.corrugation_by_qty", catalog.visible_fields(MAKERS["MK-FOLDWELL"], "quote"))   # sheets
        for k in ("making.corrugation_by_qty", "making.corrugation_by_qty[].min_qty", "making.corrugation_by_qty[].per_kg"):
            self.assertLessEqual(len(INFO[k]["text"].split()), 35, k)


if __name__ == "__main__":
    unittest.main()
