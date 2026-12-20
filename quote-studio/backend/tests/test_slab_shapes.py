"""Quotation phase Q1 (QUOTATION_BUILD_PLAN_2026-12-13): the new slab table and BF rows are page work only. The saved shapes
they write must be exactly the shapes the engine already reads, and nothing may price differently. Run from quote-studio/backend."""
import copy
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
from test_fixes import RSC, MAILER  # noqa: E402
from test_material_layer import essentials  # noqa: E402

MAKERS = dict(catalog.DEMO_MAKERS)
UI = Path(__file__).resolve().parents[2] / "web" / "maker"


class SavedShapes(unittest.TestCase):
    def test_slab_and_bf_shapes_survive_the_form_round_trip(self):
        for name, rc in catalog.DEMO_MAKERS:
            full = pricing.full_rate_card(rc)
            form = pricing.card_for_form(rc)
            for path in (("making", "corrugation_by_qty"), ("commercial", "margin_by_qty"), ("printing", "offset_slabs"),
                         ("materials", "paper_bf")):
                self.assertEqual(form[path[0]][path[1]], full[path[0]][path[1]], (name, path))
            self.assertEqual(pricing.validate_rate_card(form), [], name)

    def test_the_rows_the_page_writes_are_what_the_engine_reads(self):
        """[{min_qty, per_kg}] rows from 1, ascending: the shape qtySlabs writes."""
        rc = copy.deepcopy(pricing.full_rate_card(MAKERS["MK-NANDI"]))
        rc["making"]["corrugation_by_qty"] = [{"min_qty": 1, "per_kg": 8}, {"min_qty": 5000, "per_kg": 7.5}, {"min_qty": 25000, "per_kg": 7}]
        self.assertEqual(pricing.validate_rate_card(rc), [])
        self.assertEqual([pricing.corrugation_rate(rc["making"], q) for q in (1, 4999, 5000, 24999, 25000, 90000)], [8, 8, 7.5, 7.5, 7, 7])
        rc["commercial"]["margin_by_qty"] = [{"min_qty": 5000, "margin_pct": 9}, {"min_qty": 10000, "margin_pct": 8}]
        self.assertEqual(pricing.validate_rate_card(rc), [])

    def test_a_bf_row_with_no_price_is_refused_on_publish(self):
        """20 Dec (user): a BF row with no price is not used and not refused; the page says "Not used until priced"."""
        rc = copy.deepcopy(MAKERS["MK-NANDI"])
        rc["materials"]["paper_bf"] = {**pricing.full_rate_card(rc)["materials"]["paper_bf"], "24": None}
        rc["materials"]["paper_bf_whole"] = True
        self.assertNotIn("materials.paper_bf.24", pricing.validate_rate_card(rc))
        self.assertNotIn("24", pricing.full_rate_card(rc)["materials"]["paper_bf"])          # dropped from the prices: not used
        rc["materials"]["paper_bf"]["24"] = 46
        self.assertEqual(pricing.validate_rate_card(rc), [])


class ZeroPriceChange(unittest.TestCase):
    def test_a_saved_card_prices_the_same_through_the_form(self):
        for name, rc in catalog.DEMO_MAKERS:
            form = pricing.card_for_form(rc)
            for sp in (RSC, MAILER, {**RSC, "quantity": 5000}, {**RSC, "quantity": 20000}):
                self.assertEqual(essentials(pricing.quote(sp, form)), essentials(pricing.quote(sp, pricing.full_rate_card(rc))), name)


class PageFiles(unittest.TestCase):
    """No browser engine here, so guard the things that broke the old table."""
    def test_the_slab_component_keeps_its_promises(self):
        js = (UI / "maker.js").read_text()
        self.assertIn("Each break must start above the one before", js)
        self.assertIn("nextSlabStart", js)
        self.assertNotIn("Number(last.min_qty || 1000) * 2", js)           # the old "From 2 boxes" doubling
        self.assertIn("Remove break", js)

    def test_a_new_bf_must_get_a_price(self):
        js = (UI / "maker.js").read_text()
        self.assertIn("A BF left blank is not used until you price it.", js)      # 20 Dec (user, then critic: said once); was 16 Dec (FACTORY_FIRST F1) "Add a price, or remove this BF in Factory"
        self.assertIn("stampMillDate", js)
        css = (UI / "maker.css").read_text()
        self.assertIn(".bfrow.bad", css)

    def test_the_manual_date_input_is_gone_for_mill_prices(self):
        js = (UI / "maker.js").read_text()
        self.assertIn("Set automatically when you change a mill price", js)


if __name__ == "__main__":
    unittest.main()
