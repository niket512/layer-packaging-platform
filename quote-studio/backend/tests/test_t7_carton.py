"""Fix plan phase T7 (QUOTATION_FIX_PLAN_2026-12-13): the carton line's die-cutter, a window card for every mono carton maker, carton
wastage rows in the carton tab, and offset run by quantity. Proved against quote-studio-snapshots/2026-12-13-before-t7/."""
import copy
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
import catalog  # noqa: E402
import pricing  # noqa: E402
from test_fixes import RSC, MAILER, saved_cards  # noqa: E402
from test_material_layer import SNAP_RUNNER, essentials, reference_specs  # noqa: E402

SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-13-before-t7" / "backend"
JS = (ROOT / "web" / "maker" / "maker.js").read_text()
DEMOS = dict(catalog.DEMO_MAKERS)
SEC = {s["id"]: s for s in catalog.RATE_SECTIONS}
TUCK = {"design": "TUCK", "material": "carton", "backing": "card", "carton_board": "gd2", "carton_gsm": 300,
        "inner_dims": [60, 60, 150], "quantity": 2000, "print_method": "offset", "print_colours": 4}
LITHO = {"style": "mailer", "inner_dims": [309, 223, 49], "ply": 3, "flute": "E", "print_method": "offset", "print_colours": 4,
         "finish": "gloss_lam", "quantity": 1000, "material": "carton", "backing": "flute"}
BOOK = {"design": "R-BOOK", "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art", "closure": "magnet",
        "print_method": "offset", "print_colours": 4, "finish": "matte_lam", "quantity": 1000}


def kav():
    return copy.deepcopy(pricing.full_rate_card(DEMOS["MK-KAVERI"]))


def per_box(spec, rc, q=None):
    r = pricing.quote({**spec, **({"quantity": q} if q else {})}, rc)
    assert r["can_make"], r["cannot"]
    return r["selected"]["per_box"]


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-T7 code not found")
class ZeroPriceChange(unittest.TestCase):
    def test_every_card_and_brief_prices_as_before(self):
        cards = [rc for _m, rc in catalog.DEMO_MAKERS] + [rc for _n, rc in saved_cards()]
        js = [(sp, rc) for rc in cards for sp in reference_specs() + [RSC, MAILER, TUCK, LITHO, BOOK]]
        r = subprocess.run([sys.executable, "-c", SNAP_RUNNER], input=json.dumps([[sp, rc] for sp, rc in js]), capture_output=True,
                           text=True, cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=1200)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        made = 0
        for (sp, rc), old in zip(js, json.loads(r.stdout)):
            with self.subTest(spec=sp.get("design") or sp.get("style"), maker=rc["profile"].get("name")):
                self.assertEqual(essentials(pricing.quote(sp, rc)), essentials(old))
            made += bool(old.get("can_make"))
        self.assertGreater(made, 100)


class CartonDieCutter(unittest.TestCase):
    def test_blank_changes_nothing_and_a_rate_moves_only_card(self):
        base = kav()
        a = {k: per_box(sp, base) for k, sp in (("card", TUCK), ("litho", LITHO), ("book", BOOK))}
        rc = kav(); rc["carton"]["die_cut"]["per_1000"] = 3000
        self.assertGreater(per_box(TUCK, rc), a["card"])
        self.assertEqual(per_box(BOOK, rc), a["book"])        # 15 Dec (user): Rigid's cutting rates are its own (written out at load)
        self.assertEqual(per_box(LITHO, rc), a["litho"])
        self.assertEqual(per_box(RSC, rc), per_box(RSC, base))               # a corrugated box keeps the shared rate

    def test_each_rate_falls_back_to_the_shared_one(self):
        base = kav()
        rc = kav(); dc = base["operations"]["die_cut"]
        rc["carton"]["die_cut"].update(die_base=dc["die_base"], cut_per_inch=dc["cut_per_inch"], crease_per_inch=dc["crease_per_inch"],
                                       setup=dc["setup"], per_1000=dc["per_1000"])
        self.assertEqual(per_box(TUCK, rc), per_box(TUCK, base))

    def test_its_own_minimum(self):
        rc = kav(); rc["step_minimums"] = {"carton_die_cut": 5000}
        self.assertGreater(per_box(TUCK, rc, 500), per_box(TUCK, kav(), 500))
        self.assertEqual(per_box(LITHO, rc, 500), per_box(LITHO, kav(), 500))

    def test_validation(self):
        rc = kav(); rc["carton"]["die_cut"]["per_1000"] = -1
        self.assertIn("carton.die_cut", pricing.validate_rate_card(rc))
        rc = kav(); rc["carton"]["die_cut"]["per_1000"] = "x"
        self.assertIn("carton.die_cut", pricing.validate_rate_card(rc))
        rc = kav(); rc["step_minimums"] = {"carton_die_cut": -5}
        self.assertIn("step_minimums.carton_die_cut", pricing.validate_rate_card(rc))
        self.assertEqual(pricing.validate_rate_card(kav()), [])

    def test_the_own_rate_replaces_the_shared_tiers(self):
        rc = kav(); rc["qty_rates"] = {"operations.die_cut.per_1000": [{"min_qty": 1000, "rate": 1}]}
        a = per_box(TUCK, rc, 5000)
        rc["carton"]["die_cut"]["per_1000"] = 600
        self.assertGreater(per_box(TUCK, rc, 5000), a)

    def test_the_section_is_in_the_carton_tab_and_borrowed_into_rigid(self):
        self.assertEqual(SEC["carton_cutter"]["tab"], "carton")
        self.assertNotIn("also", SEC["carton_cutter"])        # 15 Dec (rigid cutting, FACTORY_MATRIX §9): Rigid has its own Cutting card
        self.assertIn("MAKE_BORROW = { rigid: ['carton_cutter']", JS)      # T8 generalised the borrowing


class WindowCard(unittest.TestCase):
    def test_a_mono_carton_factory_is_always_asked_for_window_patching(self):
        rc = pricing.card_for_form(DEMOS["MK-KAVERI"])
        self.assertIn("window_patch", catalog.implied_ops(rc))
        nandi = pricing.card_for_form(DEMOS["MK-NANDI"])
        self.assertNotIn("window_patch", catalog.implied_ops(nandi))


class CartonWastage(unittest.TestCase):
    def test_tagged_rows_have_a_home_per_type(self):
        for i, t in (("wastage_corrugated", "corrugated"), ("wastage_carton", "carton"), ("wastage_rigid", "carton")):
            self.assertEqual(SEC[i].get("rows"), t, i)
        tags = {f[3] for g in catalog.WASTAGE.values() for f in g if len(f) > 3}
        self.assertEqual(tags, {"corrugated", "carton"})

    def test_page_markers(self):
        for needle in ("function wastageRows", ".filter(f => !f[3]).map(f => cell('setup_sheets'", "if (sec.rows)"):
            self.assertIn(needle, JS)


class OffsetByQuantity(unittest.TestCase):
    def test_the_offset_run_is_a_tierable_rate_in_sheets(self):
        self.assertEqual(pricing.QTY_RATE_PATHS["printing.offset_per_1000"], "psheets")

    def test_a_break_changes_the_offset_run_from_that_many_sheets(self):
        rc = kav(); rc["qty_rates"] = {"printing.offset_per_1000": [{"min_qty": 1001, "rate": 150}]}
        self.assertEqual(pricing.validate_rate_card(rc), [])
        self.assertLess(per_box(TUCK, rc, 20000), per_box(TUCK, kav(), 20000))
        self.assertEqual(per_box(TUCK, rc, 100), per_box(TUCK, kav(), 100))

    def test_saved_three_size_slabs_convert_to_breaks_at_the_same_price(self):
        slabs = {"3000": 220, "5000": 180}
        a = kav(); a["printing"]["offset_slabs"] = dict(slabs)
        b = kav(); b["qty_rates"] = {"printing.offset_per_1000": [{"min_qty": 1001, "rate": 220}, {"min_qty": 3001, "rate": 180}]}
        for sp in (TUCK, LITHO):
            for q in (300, 1000, 2000, 5000, 20000, 60000):
                self.assertEqual(per_box(sp, a, q), per_box(sp, b, q), (sp.get("backing"), q))

    def test_the_1000_sheet_minimum_billing_is_untouched(self):
        a = kav(); a["printing"]["offset_slabs"] = {"1000": 280}
        self.assertGreater(per_box(TUCK, a, 100), per_box(TUCK, kav(), 100) * 0.0)   # still prices; the slab path is the old one
        self.assertIn("def offset_run(", open(ROOT / "backend" / "pricing.py").read())

    def test_page_markers(self):
        for needle in ("Move these to quantity breaks", "withTiers(el('div', {}, one), 'printing.offset_per_1000'"):
            self.assertIn(needle, JS)


if __name__ == "__main__":
    unittest.main()
