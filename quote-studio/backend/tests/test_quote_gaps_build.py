"""QUOTE_GAPS_BUILD_MATRIX (20 Dec): rigid making % by order size (R1) and own size factors (R2); rigid printing ₹ a box (R3);
mono carton lamination both sides (C1). Blank prices as before."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog  # noqa: E402
import pricing  # noqa: E402

RIGID = {"design": "R-LID", "inner_dims": [200, 150, 60], "quantity": 1000, "print_method": "offset", "print_colours": 1}


def ivory(**rigid):
    k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-IVORY"])
    k.setdefault("modes", {})["rigid_making"] = "simple"
    k.setdefault("rigid", {}).update(make_per_box_by_design={"R-LID": 20}, **rigid)
    return k


def pb(spec, k):
    q = pricing.quote(spec, k, breaks=[spec["quantity"]])
    assert q["can_make"], q.get("cannot")
    return q["selected"]


class Build(unittest.TestCase):
    def test_r1_making_by_order_size(self):
        a, b = pb(RIGID, ivory()), pb(RIGID, ivory(make_pct_by_qty=[{"min_qty": 1, "value": 100}, {"min_qty": 1000, "value": 80}]))
        self.assertLess(b["per_box"], a["per_box"])
        c = pb({**RIGID, "quantity": 500}, ivory(make_pct_by_qty=[{"min_qty": 1, "value": 100}, {"min_qty": 1000, "value": 80}]))
        self.assertEqual(c["per_box"], pb({**RIGID, "quantity": 500}, ivory())["per_box"])

    def test_r2_own_large_factor(self):
        big = {**RIGID, "inner_dims": [400, 300, 100]}
        self.assertGreater(pb(big, ivory(make_large_x=1.6))["per_box"], pb(big, ivory())["per_box"])

    def test_r3_printing_a_box(self):
        s = pb(RIGID, ivory(print_box_by_qty={"1": [{"min_qty": 1, "value": 5}]}))
        self.assertTrue(any(r["op"] == "Print wraps" for r in s["routing"]))
        self.assertEqual(pb(RIGID, ivory())["per_box"], pb(RIGID, ivory(print_box_by_qty=None))["per_box"])

    def test_c1_both_sides_on_one_layout(self):
        k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        cs = {"design": "TUCK", "material": "carton", "inner_dims": [60, 40, 120], "quantity": 1000, "print_method": "offset",
              "print_colours": 4, "finish": "gloss_lam"}
        lay = pricing.quote(cs, k, breaks=[1000])["layout"]
        ov = {"sheet_mm": lay["sheet_mm"], "ups": lay["ups"]}
        fin = lambda ls: {r["key"]: r["per_box"] for r in pb({**cs, "lam_sides": ls, "sheet_override": ov}, k)["cost_split"]}["finishing"]   # noqa: E731
        self.assertAlmostEqual(fin("both"), 2 * fin("outside"), delta=0.02)

    def test_bad_values_refused(self):
        bad = pricing.validate_rate_card({"rigid": {"make_pct_by_qty": [{"min_qty": 0, "value": 80}], "make_large_x": 9, "print_box_by_qty": {"3": []}}})
        for p in ("rigid.make_pct_by_qty", "rigid.make_large_x", "rigid.print_box_by_qty"):
            self.assertIn(p, bad)


if __name__ == "__main__":
    unittest.main()
