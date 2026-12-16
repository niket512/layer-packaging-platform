"""17 Dec (AUDIT_FIX_MATRIX_1, rigid part): R9 hinge strip as plain paper, R10 inserts by depth / fabric area, R11 double door
on two spines, R12 collapsible base cut as five boards, R13 sheet limits clamped and named. Run from quote-studio/backend."""
import copy
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

import catalog  # noqa: E402
import pricing  # noqa: E402
from dielines import rigid  # noqa: E402

IVORY = dict(catalog.DEMO_MAKERS)["MK-IVORY"]


def card(**ins):
    c = copy.deepcopy(IVORY)
    c.setdefault("rigid", {}).setdefault("inserts", {}).update(ins)
    return pricing.full_rate_card(c)


def quote(rc, design="R-LID", dims=(200, 150, 60), **kw):
    s = {"design": design, "material": "rigid", "inner_dims": list(dims), "greyboard_mm": 2.0, "wrap": "art",
         "print_method": "offset", "print_colours": 4, "finish": "matte_lam", "quantity": 1000, **kw}
    q = pricing.quote(s, rc)
    assert q["can_make"], q["cannot"]
    return q["selected"]


class HingeStrip(unittest.TestCase):          # R9
    def test_strip_is_plain_paper_not_a_wrap(self):
        g = rigid.rigid_geometry("R-HINGE", [200, 150, 60], 2.0)
        strip = [p for p in g["parts"] if p["name"] == "Hinge strip"][0]
        self.assertIsNone(strip["wrap_mm"])
        self.assertEqual(strip["liner_mm"], [204.0, 30.0])
        f = rigid.rigid_geometry("R-LIDF", [200, 150, 60], 2.0)
        self.assertEqual(g["dielines"]["wrap"]["pieces"], f["dielines"]["wrap"]["pieces"])      # not on the wrap die drawing

    def test_two_wrap_dies_like_the_full_lid_box(self):
        rc = pricing.full_rate_card(IVORY)
        h, f = quote(rc, "R-HINGE"), quote(rc, "R-LIDF")
        wraps = lambda sel: [p for p in sel["calc"]["parts"] if p.get("wrap_mm")]       # noqa: E731
        self.assertEqual(len(wraps(h)), len(wraps(f)))
        self.assertGreater(h["calc"]["liner_m2"], f["calc"]["liner_m2"])
        self.assertTrue(any("hinge strip (plain paper)" in (o.get("note") or "") for o in h["routing"]))
        self.assertEqual(h["one_time_total"], f["one_time_total"])          # same dies and set-up as the full-lid box


class Inserts(unittest.TestCase):              # R10
    def ins(self, rc, kind, h):
        return quote(rc, dims=(200, 150, h), insert=kind)["landed_per_box"] - quote(rc, dims=(200, 150, h))["landed_per_box"]

    def test_blank_reference_prices_floor_only(self):
        rc = card()
        self.assertAlmostEqual(self.ins(rc, "eva", 30), self.ins(rc, "eva", 60), places=2)

    def test_eva_scales_with_depth(self):
        rc = card(eva_ref_mm=30)
        a, b = self.ins(rc, "eva", 30), self.ins(rc, "eva", 60)
        self.assertGreater(a, 0)
        self.assertAlmostEqual(b / a, 2.0, delta=0.05)
        self.assertAlmostEqual(self.ins(card(), "eva", 30), a, places=2)      # 30 mm at a 30 mm rate = today's price

    def test_foam_scales_with_depth(self):
        rc = card(foam_ref_mm=50)
        self.assertAlmostEqual(self.ins(rc, "foam", 100) / self.ins(rc, "foam", 50), 2.0, delta=0.05)

    def test_satin_per_m2_follows_size(self):
        rc = card(satin_per_m2=40)
        small, big = (quote(rc, dims=d, insert="satin")["landed_per_box"] - quote(rc, dims=d)["landed_per_box"]
                      for d in ((200, 150, 60), (400, 300, 60)))
        self.assertGreater(big, small * 1.8)
        flat = card()
        self.assertAlmostEqual(*(quote(flat, dims=d, insert="satin")["landed_per_box"] - quote(flat, dims=d)["landed_per_box"]
                                 for d in ((200, 150, 60), (400, 300, 60))), delta=0.6)

    def test_new_rates_are_optional_and_validated(self):
        for k in ("eva_ref_mm", "foam_ref_mm", "satin_per_m2", "velvet_per_m2"):
            self.assertIsNone(pricing.full_rate_card({})["rigid"]["inserts"][k])
            c = copy.deepcopy(IVORY)
            c.setdefault("rigid", {}).setdefault("inserts", {})[k] = -1
            self.assertIn(f"rigid.inserts.{k}", pricing.validate_rate_card(c))

    def test_velvet_offered_on_a_per_m2_rate_alone(self):
        c = copy.deepcopy(IVORY)
        c["capability"]["rigid"]["inserts"] = c["capability"]["rigid"]["inserts"] + ["velvet"]
        c.setdefault("rigid", {}).setdefault("inserts", {}).update(velvet_per_box=None, velvet_per_m2=60)
        self.assertGreater(quote(pricing.full_rate_card(c), insert="velvet")["landed_per_box"], 0)


class DoubleDoor(unittest.TestCase):           # R11
    def test_two_spines_doors_meet_in_the_middle(self):
        g = rigid.rigid_geometry("R-DOOR", [200, 150, 60], 2.0, closure="magnet")
        by = {p["name"]: p for p in g["parts"]}
        self.assertEqual(by["Cover back"]["board_mm"], [204.0, 160.0])
        self.assertEqual((by["Cover spine"]["count"], by["Cover spine"]["board_mm"]), (2, [66.0, 160.0]))
        self.assertEqual((by["Cover door"]["count"], by["Cover door"]["board_mm"]), (2, [101.5, 160.0]))
        self.assertEqual(by["Cover wrap"]["wrap_mm"], [589.0, 190.0])
        self.assertEqual(g["totals"]["magnet_pairs"], 2)
        self.assertEqual(g["dielines"]["board"]["pieces"], 2)

    def test_prices(self):
        self.assertGreater(quote(pricing.full_rate_card(IVORY), "R-DOOR", closure="magnet")["landed_per_box"], 0)


class FoldingBase(unittest.TestCase):          # R12
    def test_five_boards_one_wrap(self):
        g = rigid.rigid_geometry("R-FOLD", [200, 150, 60], 2.0, closure="magnet")
        by = {p["name"]: p for p in g["parts"]}
        self.assertIsNone(by["Folding base"]["board_mm"])
        self.assertEqual(by["Folding base"]["wrap_mm"], [358.0, 308.0])
        self.assertEqual(by["Folding base floor"]["board_mm"], [204.0, 154.0])
        self.assertEqual((by["Folding base wall, long"]["count"], by["Folding base wall, long"]["board_mm"]), (2, [204.0, 62.0]))
        self.assertEqual((by["Folding base wall, short"]["count"], by["Folding base wall, short"]["board_mm"]), (2, [154.0, 62.0]))
        self.assertEqual(g["totals"]["board_pieces"], 8)                        # 5 base boards + back, spine, front
        b = rigid.rigid_geometry("R-BOOK", [200, 150, 60], 2.0, closure="magnet")
        self.assertAlmostEqual(g["totals"]["greyboard_net_m2"], b["totals"]["greyboard_net_m2"], places=4)
        self.assertLess(g["totals"]["greyboard_m2"], b["totals"]["greyboard_m2"])       # the corner squares are no longer bought


class SheetLimits(unittest.TestCase):          # R13
    def bad_card(self):
        c = copy.deepcopy(IVORY)
        c["capability"]["press_max_mm"] = [720, 1020]
        c["capability"]["press_sheets_mode"] = "range"
        c.setdefault("carton", {})["sheet_min_mm"] = [1000, 1000]
        return c

    def test_validation_refuses_a_smallest_sheet_above_the_press(self):
        self.assertIn("carton.sheet_min_mm", pricing.validate_rate_card(self.bad_card()))
        ok = copy.deepcopy(IVORY)
        ok.setdefault("carton", {})["sheet_min_mm"] = [300, 400]
        self.assertNotIn("carton.sheet_min_mm", pricing.validate_rate_card(ok))

    def test_wrap_sheet_never_above_the_press(self):
        lays = pricing.layout_options({"print_method": "offset", "route": "rigid"}, pricing.full_rate_card(self.bad_card()), {"blank_mm": [358, 308]})
        self.assertTrue(lays)
        for l_ in lays:
            self.assertLessEqual(sorted(l_["sheet_mm"])[0], 720 + 0.5)
            self.assertLessEqual(sorted(l_["sheet_mm"])[1], 1020 + 0.5)

    def test_largest_sheet_names_the_limit_used(self):
        c = copy.deepcopy(IVORY)
        c["capability"]["press_sheets_mode"] = "range"
        c.setdefault("carton", {})["sheet_max_mm"] = [500, 600]
        lays = pricing.layout_options({"print_method": "offset", "route": "rigid"}, pricing.full_rate_card(c), {"blank_mm": [200, 150]})
        self.assertTrue(lays)
        self.assertTrue(all(l_.get("max_src") == "your largest sheet you can get" for l_ in lays))
        c["carton"]["sheet_max_mm"] = None
        lays = pricing.layout_options({"print_method": "offset", "route": "rigid"}, pricing.full_rate_card(c), {"blank_mm": [200, 150]})
        self.assertTrue(lays and all(l_.get("max_src") == "your offset press's largest sheet" for l_ in lays))


if __name__ == "__main__":
    unittest.main()
