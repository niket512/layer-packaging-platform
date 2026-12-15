"""SHEETS_MATRIX.md (approved 16 Dec 2026, the recommended answer on all six), phase (a): the "Sheet sizes" choice on every box type
(fixed sizes or any size between limits), no hidden limits, each machine bounding what goes through it, the working naming the limit."""
import copy
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import catalog  # noqa: E402
import pricing  # noqa: E402

CORR = {"design": "0427", "material": "corrugated", "inner_dims": [100, 80, 40], "quantity": 1000, "print_method": "flexo", "print_colours": 1}
CARTON = {"design": "TUCK", "material": "carton", "backing": "card", "inner_dims": [40, 40, 120], "quantity": 2000, "print_method": "offset",
          "print_colours": 4, "carton_board": "gd2", "carton_gsm": 300}
RIGID = {"design": "R-LID", "material": "rigid", "inner_dims": [200, 150, 60], "greyboard_mm": 2.0, "wrap": "art", "print_method": "offset",
         "print_colours": 4, "finish": "matte_lam", "quantity": 1000}


def kav():
    return copy.deepcopy(pricing.card_for_form(dict(catalog.DEMO_MAKERS)["MK-KAVERI"]))


def lay(spec, rc):
    q = pricing.quote(spec, rc)
    assert q["can_make"], q["cannot"]
    return q["layout"], q


class S3NoHiddenLimits(unittest.TestCase):
    def test_a_blank_press_minimum_is_no_limit(self):
        self.assertIsNone(pricing.DEFAULT_RATE_CARD["capability"]["press_min_mm"])
        rc = kav()
        rc["capability"]["press_sheets_in"] = []
        rc["capability"]["press_sheets_mode"] = "range"
        L, _ = lay(CARTON, rc)
        self.assertLess(min(L["sheet_mm"]), 381)                        # was raised to a hidden 508 x 381
        rc["capability"]["press_min_mm"] = [508, 381]
        L, _ = lay(CARTON, rc)
        self.assertGreaterEqual(L["sheet_mm"][0], 508 - 0.05)
        self.assertEqual(L["min_src"], "your offset press's smallest sheet")

    def test_corrugated_offset_has_no_hidden_press_minimum(self):
        rc = kav()
        L, _ = lay({**CORR, "print_method": "offset", "print_colours": 4}, rc)
        self.assertNotIn("min_src", L)

    def test_the_largest_sheet_is_needed_before_publishing(self):
        raw = {"capability": {"materials": ["corrugated", "rigid"], "print_methods": ["none", "offset"]}}
        need = catalog.sheets_needed(raw, pricing.materials_offered(raw))
        self.assertEqual(set(need), {"capability.max_sheet_mm", "capability.press_max_mm", "rigid.board_sheets"})
        raw["capability"].update(max_sheet_mm=[1600, 1200], press_max_mm=[1016, 711])
        raw["rigid"] = {"board_sheets": [[1016, 762]]}
        self.assertEqual(catalog.sheets_needed(raw, pricing.materials_offered(raw)), [])


class S6Choice(unittest.TestCase):
    def test_carton_fixed_sizes_or_any_size(self):
        rc = kav()
        rc["capability"]["press_sheets_in"] = [[18, 23], [20, 30]]
        rc["capability"]["press_sheets_mode"] = "fixed"
        L, _ = lay(CARTON, rc)
        self.assertIn(L["standard_sheet_in"], ([18, 23], [20, 30]))
        rc["capability"]["press_sheets_mode"] = "range"                  # the sizes are kept but not used
        L, _ = lay(CARTON, rc)
        self.assertIsNone(L.get("standard_sheet_in"))
        rc["carton"]["sheet_min_mm"] = [600, 400]                        # your own smallest sheet you can get
        L, _ = lay(CARTON, rc)
        self.assertGreaterEqual(min(L["sheet_mm"]), 400 - 0.05)
        self.assertGreaterEqual(max(L["sheet_mm"]), 600 - 0.05)

    def test_a_card_saved_before_keeps_its_prices(self):
        rc = pricing.full_rate_card(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        self.assertEqual(pricing.sheets_mode(rc, "carton"), "fixed")      # it has sizes saved
        self.assertEqual(pricing.sheets_mode(rc, "corrugated"), "range")
        self.assertEqual(pricing.sheets_mode(rc, "greyboard"), "fixed")
        form = pricing.card_for_form(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        self.assertEqual(form["rigid"]["board_sheets"], [[1016, 762]])

    def test_corrugated_fixed_sizes(self):
        rc = kav()
        rc["capability"].update(corr_sheets_mode="fixed", corr_sheets_in=[[20, 30], [30, 40]])
        L, _ = lay(CORR, rc)
        self.assertIn(L["standard_sheet_in"], ([20, 30], [30, 40]))
        self.assertAlmostEqual(L["sheet_m2"], L["standard_sheet_in"][0] * L["standard_sheet_in"][1] * 25.4 ** 2 / 1e6, delta=0.001)

    def test_greyboard_several_sizes(self):
        rc = kav()
        a = pricing.quote(RIGID, rc)["selected"]["per_box"]
        rc["rigid"]["board_sheets"] = [[1016, 762], [700, 500]]
        q = pricing.quote(RIGID, rc)
        self.assertLessEqual(q["selected"]["per_box"], a)                 # a choice more can only help
        bought = {tuple(p["board"]["bought_mm"]) for p in q["selected"]["calc"]["parts"] if p.get("board")}
        self.assertTrue(bought <= {(1016, 762), (700, 500)})
        rc["rigid"].update(board_sheets_mode="range", board_range_max_mm=[1200, 900])
        self.assertEqual(pricing.greyboard_sheets(rc), [[1200, 900]])


class M5DieCutter(unittest.TestCase):
    def test_an_unprinted_carton_is_bounded_by_the_die_cutter_not_the_press(self):
        rc = kav()
        rc["capability"].update(press_sheets_in=[], press_sheets_mode="range", press_min_mm=[508, 381])
        L, _ = lay({**CARTON, "print_method": "none", "print_colours": 0}, rc)
        self.assertLess(min(L["sheet_mm"]), 381)                          # the press minimum doesn't apply
        self.assertEqual(L["margins"]["gripper"], 0)
        rc["carton"]["diecut_min_mm"] = [450, 350]
        L, _ = lay({**CARTON, "print_method": "none", "print_colours": 0}, rc)
        self.assertEqual(L["min_src"], "your die-cutter's smallest sheet")


class S5Working(unittest.TestCase):
    def test_the_arrow_names_the_limit_and_its_place(self):
        rc = kav()
        rc["capability"].update(press_sheets_in=[], press_sheets_mode="range", press_min_mm=[508, 381])
        L, q = lay(CARTON, rc)
        drc = pricing.with_carton_die(pricing.effective_card(rc), q["spec"])
        rows = [r for r in {s["title"]: s for s in pricing.debug_trace(q, q["spec"], drc)}["2 · Sheet and ups"]["rows"] if r and r[0].startswith("Sheet")]
        self.assertTrue(any("your offset press's smallest sheet, Factory → Mono carton → Sheets and settings" in r[2] for r in rows), rows)


if __name__ == "__main__":
    unittest.main()
