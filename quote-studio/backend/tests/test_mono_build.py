"""Mono carton build (research/factory-feedback/MONO_BUILD.md): carton families on the factory tab and the brand's
Design step, hidden codes still price, offset slabs, foil by area, PE board. Every new rate is blank by default, so
saved cards price as before. Run from quote-studio/."""
import copy
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

import catalog  # noqa: E402
import db  # noqa: E402
import designs  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402
import spec  # noqa: E402
from test_engine import fresh_db  # noqa: E402

TUCK = {"design": "TUCK", "material": "carton", "backing": "card", "carton_board": "gd2", "carton_gsm": 300,
        "inner_dims": [60, 60, 150], "quantity": 3000, "print_method": "offset", "print_colours": 4}


def price(data, **kw):
    sp = {**TUCK, **kw}
    return pricing.quote(sp, pricing.full_rate_card(data), breaks=[sp["quantity"]])["selected"]


class Families(unittest.TestCase):
    def test_every_card_design_has_a_carton_family_or_is_hidden(self):
        for d in designs.DESIGNS.values():
            if "card" in designs.materials_of(d):
                self.assertTrue(designs.carton_family(d) or d.get("carton_hidden"), d["code"])

    def test_not_mono_is_hidden_but_still_priced(self):
        for code in ("WINDOW", "0509"):
            self.assertIsNone(designs.carton_family(designs.get(code)))
        kav = db.maker_get("MK-KAVERI")["data"] if db.maker_get("MK-KAVERI") else None
        if kav:
            q = pricing.quote({**TUCK, "design": "0509"}, pricing.full_rate_card(kav), breaks=[3000])
            self.assertTrue(q["can_make"])

    def test_catalog_exports_carton_families(self):
        c = catalog.payload()
        if c is None:
            self.skipTest("no catalog() helper")
        self.assertEqual([f["key"] for f in c["carton_families"]], list(designs.CARTON_FAMILIES))
        tuck = next(d for d in c["designs"] if d["code"] == "TUCK")
        self.assertEqual(tuck["carton_family"], "c_tuck")

    def test_family_keys_never_clash(self):
        self.assertFalse(set(designs.CARTON_FAMILIES) & set(designs.FAMILIES))


class Rates(unittest.TestCase):
    def setUp(self):
        fresh_db()
        self.kav = db.maker_get("MK-KAVERI")["data"]

    def test_blank_new_rates_change_nothing(self):
        d = copy.deepcopy(self.kav)
        d.setdefault("printing", {})["offset_slabs"] = {"1000": None, "3000": None, "5000": None}
        for kw in ({}, {"extras": ["foil"]}, {"quantity": 500}):
            self.assertEqual(price(self.kav, **kw)["landed_per_box"], price(d, **kw)["landed_per_box"])

    def test_offset_slabs_bill_at_least_1000_sheets(self):
        d = copy.deepcopy(self.kav)
        d.setdefault("printing", {})["offset_slabs"] = {"1000": 400}
        pr = pricing.full_rate_card(d)["printing"]
        self.assertEqual(pricing.offset_run(pr, 600), 1000 * 400)
        self.assertEqual(pricing.offset_run(pr, 2000), 2000 * pr["offset_per_1000"])    # blank 3,000 slab: flat rate
        self.assertEqual(pricing.validate_rate_card(d), [])
        d["printing"]["offset_slabs"] = {"2000": 5}
        self.assertIn("printing.offset_slabs", pricing.validate_rate_card(d))

    def test_foil_by_area_pays_for_the_pull(self):
        d = copy.deepcopy(self.kav)
        d.setdefault("finishing", {}).update({"foil_per_sq_in": 0.1, "foil_block_per_sq_in": 50, "foil_min_block": 1000})
        s4 = price(d, extras=["foil"])
        s9 = price(d, extras=["foil"], foil_sq_in=9)
        run = lambda s: next(x["run_inr"] for x in s["routing"] if x["machine"] == "foil")
        imp = s4["routing"][0]["units"] * 2            # 2 up at this size
        self.assertAlmostEqual(run(s4), imp * 2 * 3 * 0.1, delta=1)      # 2 × (2 + 1 in step) sq in a box
        self.assertGreater(run(s9), run(s4))
        blk = next(o for o in s9["tooling_est"] if o["key"] == "foil_block")   # weighed, not charged (founder, 8 Dec)
        self.assertEqual(blk["inr"], 1000)              # 9 sq in × ₹50 = 450, minimum 1,000

    def test_press_sheets_validated(self):
        d = copy.deepcopy(self.kav)
        d.setdefault("capability", {})["press_sheets_in"] = [[20, 30], [23, 0]]
        self.assertIn("capability.press_sheets_in", pricing.validate_rate_card(d))

    def test_pe_board_off_by_default_and_priced_when_offered(self):
        self.assertFalse(pricing.DEFAULT_RATE_CARD["carton"]["boards"]["pe"]["offered"])
        d = copy.deepcopy(self.kav)
        d.setdefault("carton", {}).setdefault("boards", {})["pe"] = {"offered": True}
        self.assertGreater(price(d, carton_board="pe", carton_gsm=320)["landed_per_box"],
                           price(d, carton_board="gd2", carton_gsm=320)["landed_per_box"])

    def test_varnish_below_lamination_at_kaveri(self):
        v, g, m = (price(self.kav, finish=f, quantity=1000)["landed_per_box"] for f in ("varnish", "gloss_lam", "matte_lam"))
        self.assertLess(v, g)
        self.assertLess(v, m)


if __name__ == "__main__":
    unittest.main()
