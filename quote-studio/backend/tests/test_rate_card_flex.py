"""Rate card flexibility (docs/publishing/RATE_CARD_FLEXIBILITY_SPEC.md, Tab 2).

The tester priced 15 shipping boxes through POST /api/price on a copy of a maker-portal card: margin 12%,
corrugation ₹9/kg, flat 5% wastage, no corrugator trim, slotting ₹400 + ₹450/1,000, side-glue ₹0.40, packing
₹0.15, digital ₹55/m² + ₹1,200, gloss ₹8/m², minimum job ₹3,000, the default heavy and extra-heavy grades and a
standard grade of 200/120/230 GSM (BF 20/16/16). That card reproduces the spec's Today column; with the fields
the spec lists set to 0 (glue flap 35 mm) the engine returns the formula's Target column.
"""
import copy
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pricing  # noqa: E402

TESTER = {
    "capability": {"styles": ["rsc", "hsc", "mailer", "tuck_end"], "plies": [3, 5], "flutes": ["E", "B", "C"],
                   "print_methods": ["none", "flexo", "digital"], "finishes": ["none", "gloss_lam"]},
    "board_source": "reels",
    "materials": {"wastage": {"mode": "flat"}, "wastage_pct": 5, "trim_pct": 0,
                  "grades": {"standard": {"label": "Standard", "top_gsm": 200, "top_bf": 20, "medium_gsm": 120,
                                          "medium_bf": 16, "inner_gsm": 230, "inner_bf": 16, "top_paper": "kraft"}}},
    "finishing": {"gloss_lam_per_m2": 8},
    "commercial": {"margin_pct": 12},
}

# (inside mm, qty, ply, flute, grade, print, colours, finish, Today, Target)
CASES = [
    ((300, 200, 150), 1000, 3, None, "standard", "none", 0, "none", 14.26, 12.22),
    ((300, 200, 150), 5000, 3, None, "standard", "none", 0, "none", 13.90, 12.22),
    ((300, 200, 150), 1000, 3, "E", "standard", "none", 0, "none", 13.72, 11.98),
    ((300, 200, 150), 1000, 3, "C", "standard", "none", 0, "none", 14.72, 12.46),
    ((300, 200, 150), 1000, 3, None, "heavy", "none", 0, "none", 15.97, 13.79),
    ((300, 200, 150), 1000, 3, None, "extra_heavy", "none", 0, "none", 20.63, 18.08),
    ((300, 200, 150), 1000, 3, None, "standard", "none", 0, "gloss_lam", 17.97, 15.47),
    ((300, 200, 150), 1000, 3, None, "standard", "digital", 1, "none", 41.08, 34.54),
    ((300, 200, 150), 1000, 3, None, "standard", "digital", 4, "gloss_lam", 44.79, 37.78),
    ((150, 100, 80), 1000, 3, None, "standard", "none", 0, "none", 4.76, 3.58),
    ((150, 100, 80), 500, 3, None, "standard", "none", 0, "none", 6.00, 3.58),
    ((200, 150, 100), 1000, 3, None, "standard", "none", 0, "none", 7.91, 6.42),
    ((250, 250, 250), 1000, 3, None, "standard", "none", 0, "none", 19.73, 17.27),
    ((500, 350, 250), 500, 3, None, "standard", "none", 0, "none", 39.55, 34.97),
    ((400, 300, 250), 2000, 5, None, "standard", "none", 0, "none", 49.54, 42.98),
]


def spec_of(c):
    dims, q, ply, fl, grade, pm, cols, fin = c[:8]
    return {"style": "rsc", "inner_dims": list(dims), "quantity": q, "ply": ply, "flute": fl, "strength": grade,
            "print_method": pm, "print_colours": cols, "finish": fin, "design_status": "new"}


def zeroed(rc):
    """The 'Done when' settings: starch GSM, packing, slotter set-up and rate, digital set-up, minimum job and the
    new allowance, trim, gap and print-wastage fields at 0; glue flap 35 mm."""
    rc = copy.deepcopy(rc)
    rc["materials"].update(starch_gsm=0, print_wastage_pct=0)
    rc["making"] = {"packing_per_box": 0, "min_job_value": 0}
    rc["operations"] = {"slot_crease": {"setup": 0, "per_1000": 0}}
    rc["printing"] = {"digital_setup": 0}
    rc["geometry"] = {"blank_allowance_mm": 0, "sheet_trim_mm": 0, "sheet_gap_mm": 0, "glue_flap_mm": 35}
    return rc


def price(sp, rc):
    q = pricing.quote(sp, rc, breaks=[sp["quantity"]])
    assert q["can_make"], q["cannot"]
    return q


class TodayAndTarget(unittest.TestCase):
    def test_today_reproduced_with_defaults(self):
        mj = pricing.full_rate_card(TESTER)["making"].get("min_job_value") or 0
        # 19 Dec (BOARD_FROM_STOCK B9): the tester's typed Standard grade (200/120/230 GSM) is no longer read, so its Standard rows
        # (the Today and Target columns) cannot be reproduced: only the rows on the untouched heavy / extra heavy defaults are checked
        # (Standard now: 14.26 -> 11.52 first row; heavy 15.97 and extra heavy 20.63 unchanged)
        for c in [c for c in CASES if c[4] != "standard"]:
            got = price(spec_of(c), TESTER)["selected"]["per_box"]
            if got * c[1] < mj:                     # 17 Dec (user): no minimum-job top-up; "Today" topped these up, so they now sit below it
                self.assertLess(got, c[8], c[:8])
                continue
            self.assertLessEqual(abs(got / c[8] - 1), 0.005, f"{c[:8]}: {got} vs Today {c[8]}")

    def test_target_with_fields_at_zero(self):
        rc = zeroed(TESTER)
        self.assertEqual(pricing.validate_rate_card(rc), [])
        for c in [c for c in CASES if c[4] != "standard"]:        # 19 Dec (BOARD_FROM_STOCK B9): see test_today_reproduced_with_defaults
            got = price(spec_of(c), rc)["selected"]["per_box"]
            self.assertLessEqual(abs(got / c[9] - 1), 0.002, f"{c[:8]}: {got} vs Target {c[9]}")

    def test_new_defaults_do_not_move_old_cards(self):
        """A card saved before the new fields prices exactly as one that spells out every new default."""
        explicit = pricing.deep_merge(TESTER, {
            "materials": {"starch_per_kg": 30},
            "geometry": {"glue_flap_mm": 35, "sheet_trim_mm": 10, "sheet_gap_mm": 4},
            "operations": {"slot_crease": {"per_kg": 0}}, "other_charges": [],
            "commercial": {"tooling_spread": "order", "tooling_margin": False}})
        for c in CASES[:3] + CASES[7:9]:
            self.assertEqual(price(spec_of(c), TESTER)["selected"]["per_box"],
                             price(spec_of(c), explicit)["selected"]["per_box"])


class Geometry(unittest.TestCase):
    def blank(self, rc, flute="B", style="rsc"):
        return price({"style": style, "inner_dims": [300, 200, 150], "quantity": 1000, "flute": flute}, rc)["geometry"]

    def test_default_allowance_is_four_calipers(self):
        for fl, t in (("E", 1.5), ("B", 3.0), ("C", 4.0)):
            g = self.blank({}, fl)
            self.assertEqual(g["blank_mm"], [2 * 500 + 4 * t + 35, 350 + 4 * t])

    def test_allowance_override_and_zero(self):
        self.assertEqual(self.blank({"geometry": {"blank_allowance_mm": 0}})["blank_mm"], [1035, 350])
        self.assertEqual(self.blank({"geometry": {"blank_allowance_mm": 8}})["blank_mm"], [1043, 358])
        g = self.blank({"geometry": {"blank_allowance_mm": 0}})
        self.assertEqual(g["outer_mm"], [306, 206, 156])            # thickness still sets the outside size

    def test_glue_flap_field(self):
        self.assertEqual(self.blank({"geometry": {"glue_flap_mm": 50}})["blank_mm"][0], 1062)
        g = self.blank({"geometry": {"glue_flap_mm": 0}})
        self.assertEqual(g["blank_mm"][0], 1012)

    def test_caliper_field_sets_outside_size(self):
        g = self.blank({"geometry": {"caliper_mm": {"B": 2.5}}})
        self.assertEqual(g["outer_mm"], [305, 205, 155])
        self.assertEqual(g["blank_mm"], [1045, 360])

    def test_trim_and_gap_fields(self):
        q = price({"style": "rsc", "inner_dims": [300, 200, 150], "quantity": 1000, "flute": "B"},
                  {"geometry": {"sheet_trim_mm": 0, "sheet_gap_mm": 0}})
        lay, (bw, bh) = q["layout"], q["geometry"]["blank_mm"]
        self.assertAlmostEqual(lay["sheet_m2"], lay["ups"] * bw * bh / 1e6, places=3)

    def test_dieline_is_unchanged_by_default(self):
        import dieline
        a = dieline.generate("rsc", [300, 200, 150], "B")
        b = dieline.generate("rsc", [300, 200, 150], "B", 3.0, allowance=12, glue_flap=35)
        self.assertEqual(a["segments"], b["segments"])


class Fields(unittest.TestCase):
    sp = {"style": "rsc", "inner_dims": [300, 200, 150], "quantity": 1000, "flute": "B"}

    def per_box(self, rc, **kw):
        return price({**self.sp, **kw}, rc)["selected"]["per_box"]

    def test_every_new_field_accepts_zero(self):
        rc = {"materials": {"starch_per_kg": 0, "print_wastage_pct": 0},
              "geometry": {"blank_allowance_mm": 0, "glue_flap_mm": 0, "sheet_trim_mm": 0, "sheet_gap_mm": 0,
                           "press_trim_mm": 0, "press_gap_mm": 0, "press_gripper_mm": 0},
              "operations": {"slot_crease": {"per_kg": 0}, "die_cut": {"per_kg": 0}},
              "other_charges": [{"name": "Misc", "basis": "job", "inr": 0}]}
        self.assertEqual(pricing.validate_rate_card(rc), [])
        full = pricing.full_rate_card(rc)
        self.assertEqual(full["geometry"]["blank_allowance_mm"], 0)
        self.assertEqual(full["materials"]["print_wastage_pct"], 0)
        self.assertEqual(full["materials"]["starch_per_kg"], 0)
        self.assertGreater(self.per_box(rc), 0)

    def test_validation(self):
        bad = pricing.validate_rate_card({"geometry": {"blank_allowance_mm": -1, "glue_flap_mm": -5},
                                          "materials": {"print_wastage_pct": "x"},
                                          "other_charges": [{"name": "a", "basis": "litre", "inr": 1}],
                                          "commercial": {"tooling_spread": "boxes", "tooling_spread_boxes": 0}})
        for p in ("geometry.blank_allowance_mm", "geometry.glue_flap_mm", "materials.print_wastage_pct",
                  "other_charges.0", "commercial.tooling_spread_boxes"):
            self.assertIn(p, bad)

    def test_starch_price(self):
        free = price(self.sp, {"materials": {"starch_per_kg": 0}})          # starch weight still runs the corrugator
        q = price(self.sp, {})
        starch = next(r["per_box"] for r in q["selected"]["cost_split"] if r["key"] == "starch")
        self.assertNotIn("starch", [r["key"] for r in free["selected"]["cost_split"]])
        self.assertAlmostEqual(q["selected"]["per_box"] - free["selected"]["per_box"], starch * 1.15, delta=0.02)

    def test_print_wastage_separate(self):
        rc = {"capability": {"print_methods": ["none", "digital"]}, "making": {"min_job_value": 0},
              "materials": {"wastage": {"mode": "flat"}, "wastage_pct": 5}}
        same = price({**self.sp, "print_method": "digital", "print_colours": 1}, rc)
        own = price({**self.sp, "print_method": "digital", "print_colours": 1},
                    pricing.deep_merge(rc, {"materials": {"print_wastage_pct": 0}}))
        sel_a, sel_b = same["selected"], own["selected"]
        ups, m2 = same["layout"]["ups"], same["layout"]["sheet_m2"]
        self.assertEqual(sel_b["print_sheets"], math.ceil(1000 / ups))
        saved = (sel_a["sheets"] - sel_b["print_sheets"]) * m2 * 55 * 1.15 / 1000
        self.assertAlmostEqual(sel_a["per_box"] - sel_b["per_box"], saved, delta=0.02)
        self.assertNotIn("print_sheets", sel_a)

    def test_cutting_per_kg(self):
        q0 = price(self.sp, {})
        q1 = price(self.sp, {"operations": {"slot_crease": {"per_kg": 2}}})
        kg = q0["selected"]["sheets"] * q0["layout"]["sheet_m2"] * q0["board"]["kg_m2"]
        self.assertAlmostEqual(q1["selected"]["per_box"] - q0["selected"]["per_box"], kg * 2 * 1.15 / 1000, delta=0.02)

    def test_other_charges_each_basis(self):
        q0 = price(self.sp, {"making": {"min_job_value": 0}})
        s0 = q0["selected"]
        units = {"box": 1000, "sheet": s0["sheets"], "kg": s0["sheets"] * q0["layout"]["sheet_m2"] * q0["board"]["kg_m2"],
                 "m2": s0["sheets"] * q0["layout"]["sheet_m2"], "job": 1}
        for basis, n in units.items():
            q1 = price(self.sp, {"making": {"min_job_value": 0}, "other_charges": [{"name": "Misc", "basis": basis, "inr": 3}]})
            self.assertAlmostEqual(q1["selected"]["per_box"] - s0["per_box"], 3 * n * 1.15 / 1000, delta=0.015, msg=basis)
            self.assertIn("Misc", [r["label"] for r in q1["selected"]["cost_split"]])

    def test_tooling_spread_choices(self):
        sp = {**self.sp, "style": "mailer", "inner_dims": [250, 180, 80], "flute": "E"}
        base = {"commercial": {"tooling": "spread"}, "making": {"min_job_value": 0}}
        sep = price(sp, {"making": {"min_job_value": 0}})["selected"]
        die = sep["one_time_total"]
        self.assertGreater(die, 0)
        order = price(sp, base)["selected"]
        tool = lambda s_: next(l["per_box"] for l in s_["lines"] if l["key"] == "tooling")
        self.assertAlmostEqual(tool(order), die / 1000, delta=0.01)
        fixed = price(sp, pricing.deep_merge(base, {"commercial": {"tooling_spread": "boxes", "tooling_spread_boxes": 5000}}))["selected"]
        self.assertAlmostEqual(tool(fixed), die / 5000, delta=0.01)
        marg = price(sp, pricing.deep_merge(base, {"commercial": {"tooling_margin": True}}))["selected"]
        self.assertAlmostEqual(tool(marg), die * 1.15 / 1000, delta=0.01)
        self.assertEqual(order["one_time_total"], 0)

    def test_a_and_f_take_up(self):
        rc = {"capability": {"flutes": ["E", "B", "C", "A", "F"]}}
        for fl in ("A", "F"):
            b0 = price({**self.sp, "flute": fl}, rc)["board"]
            b1 = price({**self.sp, "flute": fl}, pricing.deep_merge(rc, {"materials": {"takeup": {fl: 1.6}}}))["board"]
            self.assertGreater(b1["gsm"], b0["gsm"])

    def test_cost_split_sums_to_price(self):
        for c in CASES:
            for rc in (TESTER, zeroed(TESTER)):
                sel = price(spec_of(c), rc)["selected"]
                keys = [r["key"] for r in sel["cost_split"]]
                self.assertAlmostEqual(sum(r["per_box"] for r in sel["cost_split"]), sel["per_box"], places=2)
                for k in ("paper", "corrugation", "cutting", "joining", "margin"):
                    if k == "cutting" and rc is not TESTER:
                        continue
                    self.assertIn(k, keys)
        sel = price(spec_of(CASES[8]), TESTER)["selected"]
        self.assertTrue({"print", "finishing", "packing"} <= {r["key"] for r in sel["cost_split"]})


if __name__ == "__main__":
    unittest.main()
