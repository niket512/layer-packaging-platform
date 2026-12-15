"""Rigid v1 engine (15 Dec): shared wastage, Quick sides, minimums, credit, making by design, lining, closures tick,
wrap press margins, pulled foil, machine limits, paperboard making and rigid's own finishing, minimums and packing."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import catalog  # noqa: E402
import pricing  # noqa: E402

BOOK = {"design": "R-BOOK", "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art", "closure": "magnet",
        "print_method": "offset", "print_colours": 4, "finish": "matte_lam", "quantity": 1000}
LID = {**BOOK, "design": "R-LID", "closure": "none"}


def kaveri():
    return copy.deepcopy(pricing.full_rate_card(dict(catalog.DEMO_MAKERS)["MK-KAVERI"]))


def price(spec, rc, q=1000):
    out = pricing.quote({**spec, "quantity": q}, rc)
    assert out["can_make"], out["cannot"]
    return out["selected"]


def split(sel, key):
    return next((r["per_box"] for r in sel["cost_split"] if r["key"] == key), 0.0)


def ops(sel):
    return {r["op"]: r for r in sel["routing"]}


class SharedWastage(unittest.TestCase):                         # RE1
    def test_cost_mode_moves_and_rigid_rows_do_not(self):
        rc = kaveri()
        rc["materials"]["wastage"].update(mode="cost", cost_pct=5)
        a = price(BOOK, rc)["per_box"]
        rc["materials"]["wastage"]["cost_pct"] = 40
        self.assertGreater(price(BOOK, rc)["per_box"], a + 5)
        rc["materials"]["wastage"]["cost_pct"] = 5
        rc["rigid"].update(board_waste_pct=50, wrap_waste_pct=50, reject_pct=30)
        self.assertEqual(price(BOOK, rc)["per_box"], a)

    def test_cost_mode_shows_one_wastage_line(self):
        rc = kaveri()
        rc["materials"]["wastage"].update(mode="cost", cost_pct=5)
        sel = price(BOOK, rc)
        self.assertTrue(any(o.startswith("Wastage (5% of cost") for o in ops(sel)))
        self.assertEqual(split(sel, "rejection"), 0.0)
        self.assertEqual(sel["wastage"]["mode"], "cost")

    def test_board_base_is_greyboard_and_papers(self):
        rc = kaveri()
        rc["materials"]["wastage"].update(mode="cost", cost_pct=10, cost_base="board")
        sel = price(BOOK, rc)
        papers = split(sel, "greyboard") + split(sel, "wrap_paper") + split(sel, "lining") - (split(sel, "lining") and 0)
        self.assertGreater(split(sel, "wastage"), 0)
        self.assertLess(split(sel, "wastage"), papers * 0.1 + 0.6)   # not 10% of the whole cost

    def test_stage_mode_has_a_making_stage(self):
        rc = kaveri()
        rc["materials"]["wastage"].update(mode="stage")
        a = price(BOOK, rc)["per_box"]
        rc["materials"]["wastage"]["stage_making_pct"] = 10
        self.assertGreater(price(BOOK, rc)["per_box"], a)
        st = pricing.stage_wastage(pricing.norm_spec(BOOK, rc), rc, None, "rigid", 1000)
        labels = [x[0] for x in st]
        self.assertNotIn("board", labels)
        self.assertIn("making and QC", labels)

    def test_job_sheets_are_wrap_set_up_sheets(self):
        rc = kaveri()
        rc["materials"]["wastage"].update(mode="cost", cost_pct=5)
        a = price(BOOK, rc)
        rc["materials"]["wastage"]["job_sheets"] = 200
        b = price(BOOK, rc)
        self.assertEqual(b["sheets"] - a["sheets"], 200)


class QuickSides(unittest.TestCase):                            # RE2
    def test_carton_cutting_quick_prices_wraps(self):
        rc = kaveri()
        rc["modes"]["carton_die"] = "simple"
        rc["modes"]["rigid_cut"] = "simple"          # 15 Dec (rigid cutting): Rigid's own Cutting tick; its blank Quick rows use the carton Quick
        rc["carton"]["die_cut"] = {**(rc["carton"].get("die_cut") or {}), "simple_per_sheet_by_qty": [{"min_qty": 1, "value": 0.5}], "simple_die": 1000}
        sel = price(BOOK, rc)
        dies = [t for t in sel["one_time"] if t["key"] == "die"]
        self.assertEqual(dies[0]["inr"], 1000 * 2)                    # a die each wrapped part (lid, base)
        cut = ops(sel)["Die-cut wraps"]
        self.assertEqual(cut["setup_inr"], 0)
        self.assertAlmostEqual(cut["run_inr"], round(0.5 * cut["units"]), delta=1)

    def test_carton_print_tick_does_not_reach_rigid(self):
        rc = kaveri()
        a = price(BOOK, rc)["per_box"]
        rc["modes"]["carton_offset"] = "simple"
        rc["printing"]["offset_quick_per_sheet"] = 9
        self.assertEqual(price(BOOK, rc)["per_box"], a)
        rc["rigid"]["print"] = {"offset_per_1000": 2000}                    # 15 Dec: the wrap's own rate table
        self.assertNotEqual(price(BOOK, rc)["per_box"], a)


class Minimums(unittest.TestCase):                              # RE3
    def test_offset_finish_and_die_minimums(self):
        for key in ("offset", "laminate", "die_cut"):
            rc = kaveri()
            a = price(BOOK, rc, 300)["per_box"]
            rc["step_minimums"] = {key: 200000}
            self.assertGreater(price(BOOK, rc, 300)["per_box"], a, key)

    def test_rigid_own_minimum(self):
        rc = kaveri()
        a = price(BOOK, rc, 300)["per_box"]
        rc["rigid"]["minimums"] = {"laminate": 200000}
        self.assertGreater(price(BOOK, rc, 300)["per_box"], a)


class Credit(unittest.TestCase):                                # RE5
    def test_interest_on_credit(self):
        rc = kaveri()
        a = price(BOOK, rc)["per_box"]
        rc["commercial"].update(credit_days=60, interest_pct_year=10)
        sel = price(BOOK, rc)
        self.assertGreater(sel["per_box"], a)


class MakingByDesign(unittest.TestCase):                        # RE6, B6
    def quick(self):
        rc = kaveri()
        rc["modes"]["rigid_making"] = "simple"
        rc["rigid"]["make_per_box_by_design"] = {"R-LID": 15, "R-BOOK": 28}
        return rc

    def test_designs_price_on_their_own_rates(self):
        rc = self.quick()
        self.assertAlmostEqual(split(price(BOOK, rc), "hand_work"), 28, places=1)
        self.assertAlmostEqual(split(price(LID, rc), "hand_work"), 15, places=1)

    def test_size_band_and_glue(self):
        rc = self.quick()
        big = price({**LID, "inner_dims": [400, 300, 100]}, rc)
        self.assertAlmostEqual(split(big, "hand_work"), 15 * 1.25, places=1)
        self.assertEqual(split(big, "glue"), 0.0)

    def test_saved_by_qty_still_prices_and_missing_rate_is_reviewed(self):
        rc = self.quick()
        rc["rigid"]["make_per_box_by_qty"] = [{"min_qty": 1, "value": 20}]
        self.assertAlmostEqual(split(price({**LID, "design": "R-DRAW"}, rc), "hand_work"), 20, places=1)
        rc["rigid"]["make_per_box_by_qty"] = None
        out = pricing.quote({**LID, "design": "R-DRAW"}, rc)
        self.assertTrue(any(r.startswith("No making rate") for r in out["review"]))


class Lining(unittest.TestCase):                                # RE7
    def test_fitting_prices_on_every_route(self):
        spec = {**BOOK, "inside_wrap": "paper"}
        for setup in ("hand", "quick", "machine"):
            rc = kaveri()
            if setup == "quick":
                rc["modes"]["rigid_making"] = "simple"
                rc["rigid"]["make_per_box_by_design"] = {"R-BOOK": 28}
            if setup == "machine":
                rc["capability"]["rigid"]["make"] = "machine"
            rc["rigid"]["inside"]["fit_per_shell"] = 0
            a = price(spec, rc)
            rc["rigid"]["inside"]["fit_per_shell"] = 5
            b = price(spec, rc)
            self.assertGreater(split(b, "lining"), split(a, "lining"), setup)


class Closures(unittest.TestCase):                              # RE8
    def test_quick_uses_the_fitted_pair(self):
        rc = kaveri()
        rc["rigid"]["extras"].update(magnet_pair=6, magnet_each=10, magnet_fit=4)
        full = price(BOOK, rc)
        rc["modes"]["rigid_closures"] = "simple"
        quick = price(BOOK, rc)
        self.assertLess(split(quick, "closures"), split(full, "closures"))

    def test_handles_quick_is_the_pair_only(self):
        rc = kaveri()
        rc["rigid"]["extras"].update(rope_handle_pair=10, handle_fit=5)
        spec = {**BOOK, "closure": "handles"}
        full = split(price(spec, rc), "closures")
        rc["modes"]["rigid_closures"] = "simple"
        self.assertAlmostEqual(full - split(price(spec, rc), "closures"), 5, places=1)


class WrapPress(unittest.TestCase):                             # RE9
    def test_carton_layout_and_wrap_gap_reach_wraps(self):
        rc = kaveri()
        s = pricing.norm_spec(BOOK, rc)
        rg = pricing.rigid_geometry_for(s, rc)
        base = pricing._rigid_layouts(s, rc, rg)
        rc["carton"]["layout"] = {"trim_mm": 60, "gap_mm": 0, "gripper_mm": 60}
        rc["rigid"]["wrap_gap_mm"] = 40
        moved = pricing._rigid_layouts(s, rc, rg)
        self.assertNotEqual([l["wrap"]["sheet_m2"] for l in base if l["wrap"]], [l["wrap"]["sheet_m2"] for l in moved if l["wrap"]])


class PulledFoil(unittest.TestCase):                            # RE10
    def test_rigid_foil_is_the_pulled_foil(self):
        rc = kaveri()
        rc["finishing"].update(foil_per_sq_in=0.05, foil_block_per_sq_in=None)
        spec = {**BOOK, "extras": ["foil"], "foil_sq_in": 4}
        self.assertIn("Foil stamping", ops(price(spec, rc)))
        jobs = pricing._rigid_foil_area(pricing.norm_spec(spec, rc), rc["finishing"], 1000, [{"label": "Foil stamping", "run": 0, "tool": None}])
        self.assertAlmostEqual(jobs[0]["run"], 1000 * 2 * 3 * 0.05)    # a 2 × 2 in patch pulls 2 × (2 + 1) sq in


class MachineLimits(unittest.TestCase):                         # RE11
    def test_outside_goes_by_hand(self):
        rc = kaveri()
        rc["capability"]["rigid"]["make"] = "both"
        rc["rigid"]["machine"].update(setup=0, per_shell=0.01)
        self.assertEqual(price(BOOK, rc)["rigid"]["make"], "machine")
        rc["rigid"]["machine"]["max_mm"] = [100, 150]
        out = pricing.quote(BOOK, rc)
        self.assertEqual(out["selected"]["rigid"]["make"], "hand")
        self.assertEqual(len(out["route_options"]), 1)
        rc["capability"]["rigid"]["make"] = "machine"
        self.assertIn("Box is outside your machine line's sizes", pricing.quote(BOOK, rc)["review"])


class PaperboardInsert(unittest.TestCase):                      # RE12
    def test_making_rate(self):
        rc = kaveri()
        spec = {**LID, "insert": "paperboard"}
        a = split(price(spec, rc), "closures")
        rc["rigid"]["inserts"]["paperboard_make"] = 3
        self.assertAlmostEqual(split(price(spec, rc), "closures") - a, 3, places=1)


class OwnRates(unittest.TestCase):                              # rigid's own Surface finish, Effects and Packing
    def test_own_finish_and_packing(self):
        rc = kaveri()
        a = price(BOOK, rc)
        rc["rigid"]["finish"] = {"matte_lam_per_m2": 60}
        self.assertGreater(split(price(BOOK, rc), "finishing"), split(a, "finishing"))
        rc["rigid"]["packing_per_box"] = 3
        self.assertAlmostEqual(split(price(BOOK, rc), "packing"), 3, places=2)

    def test_own_rates_do_not_reach_cartons(self):
        rc = kaveri()
        carton = {"design": "TE", "material": "card", "inner_dims": [100, 60, 150], "print_method": "offset", "print_colours": 4,
                  "finish": "matte_lam", "quantity": 5000}
        if not pricing.quote(carton, rc)["can_make"]:
            self.skipTest("demo card does not make this carton")
        a = pricing.quote(carton, rc)["selected"]["per_box"]
        rc["rigid"].update(finish={"matte_lam_per_m2": 60}, packing_per_box=3)
        self.assertEqual(pricing.quote(carton, rc)["selected"]["per_box"], a)


if __name__ == "__main__":
    unittest.main()
