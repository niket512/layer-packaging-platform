"""Mono carton v5 (15 Dec): every component card is a Quick/Full tick, and the Full rows the model agreed price as stated."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import catalog  # noqa: E402
import pricing  # noqa: E402
import quote_tree  # noqa: E402

TUCK = {"design": "TUCK", "material": "carton", "backing": "card", "inner_dims": [60, 60, 150], "print_method": "offset", "print_colours": 4,
        "finish": "varnish", "quantity": 5000}


def kaveri():
    return copy.deepcopy(pricing.full_rate_card(dict(catalog.DEMO_MAKERS)["MK-KAVERI"]))


def sel(spec, rc):
    q = pricing.quote(spec, rc)
    assert q["can_make"], q["cannot"]
    return q["selected"]


def ops(s):
    return {r["op"]: r for r in s["routing"]}


class BoardFull(unittest.TestCase):
    def test_freight_and_sheeting(self):                   # rows of the Board price list
        rc = kaveri()
        a = sel(TUCK, rc)["per_box"]
        rc["carton"].update(board_freight_pct=10, sheeting_per_kg=5)
        self.assertGreater(sel(TUCK, rc)["per_box"], a)


class PrintingFull(unittest.TestCase):
    def test_coverage_uv_inline_and_proof(self):
        rc = kaveri()
        base = ops(sel({**TUCK, "coverage": "full"}, rc))
        rc["printing"].update(heavy_coverage_pct=20)
        self.assertGreater(ops(sel({**TUCK, "coverage": "full"}, rc))["Offset print"]["run_inr"], base["Offset print"]["run_inr"])
        rc["printing"].update(inline_coat_per_1000=100)
        o = ops(sel(TUCK, rc))
        self.assertTrue(any("on the press (inline)" in k for k in o))
        rc["printing"].update(proof_inr=750)
        self.assertIn(750, [t["inr"] for t in sel(TUCK, rc)["one_time"] if t["key"] == "proof"])


class FinishAndWindow(unittest.TestCase):
    def test_setup(self):                                  # a row under the Surface finish table, on every type
        rc = kaveri()
        rc["carton"]["finish"] = {"coat_setup": 900}
        varnish = next(r for r in sel(TUCK, rc)["routing"] if r["machine"] == "varnish")
        self.assertEqual(varnish["setup_inr"], 900)


class GluingFull(unittest.TestCase):
    def test_hang_tab_and_hexagon(self):
        rc = kaveri()
        rc["carton"]["hang_tab_per_1000"] = 200
        self.assertIn("Hang-tab hole punching", ops(sel({**TUCK, "design": "0240"}, rc)))      # 15 Dec: in Cutting, a separate pass
        rc["carton"]["folder_gluer"]["corner6_per_1000"] = 300
        hexa = sel({**TUCK, "design": "0730", "inner_dims": [80, 80, 80]}, rc)
        self.assertIn("6-corner gluing", ops(hexa))


class InsertsPackingOther(unittest.TestCase):
    def test_packing_detail(self):
        rc = kaveri()
        rc["carton"]["packing"] = {"labour_per_box": 0.05, "shipper_inr": 40, "per_shipper": 200}
        pk = ops(sel(TUCK, rc))["Pack"]
        self.assertAlmostEqual(pk["run_inr"], round(5000 * 0.05 + 25 * 40), delta=1)

    def test_carton_other_charges(self):
        rc = kaveri()
        a = sel(TUCK, rc)["per_box"]
        rc["other_charges"] = [{"name": "Testing", "basis": "job", "inr": 2000, "applies": "carton"}]     # M4: one list, "applies to"
        self.assertGreater(sel(TUCK, rc)["per_box"], a)
        rc["other_charges"][0]["applies"] = "rigid"
        self.assertEqual(sel(TUCK, rc)["per_box"], a)


class InsertsByKind(unittest.TestCase):                # 15 Dec: a carton's insert price follows the kind, at its own rate
    def test_kind_own_rate_and_fallback(self):
        rc = kaveri()
        rc["bought_inserts"].update(foam=10, eva=30)
        price = lambda kind: sel({**TUCK, "insert": kind}, rc)["per_box"]      # noqa: E731
        self.assertNotEqual(price("foam"), price("eva"))                       # Corrugated's rates, by kind
        a = price("foam")
        rc["carton"]["bought_inserts"] = {"foam": 25}
        self.assertGreater(price("foam"), a)                                    # the carton's own foam price
        self.assertNotEqual(price("insert"), price("partition"))               # made kinds: by their size, from the carton board and die


class WastageAndLimits(unittest.TestCase):
    def test_carton_if_different_pct(self):
        rc = kaveri()
        rc["carton"]["wastage"].update(cost_pct=12, cost_base="board")
        w = sel(TUCK, rc)["wastage"]
        self.assertEqual((w["mode"], w["cost_pct"], w["cost_base"]), ("cost", 12, "board"))

    def test_carton_colours(self):
        rc = kaveri()
        rc["carton"]["max_colours"] = 2
        self.assertIn("Prints up to 2 colours", pricing.quote(TUCK, rc)["cannot"])

    def test_validation(self):
        for path, bad in (("carton.packing.labour_per_box", -1), ("making.packing.shipper_inr", "abc"), ("printing.proof_inr", -5),
                          ("carton.folder_gluer.corner6_per_1000", -2), ("carton.wastage.cost_base", "x")):
            rc = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
            c = rc
            ks = path.split(".")
            for k in ks[:-1]:
                c = c.setdefault(k, {})
            c[ks[-1]] = bad
            self.assertTrue(pricing.validate_rate_card(rc), path)
        rc = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        rc.setdefault("step_minimums", {}).update(screen_card=500, window_patch=300)        # both minimums save now
        self.assertEqual(pricing.validate_rate_card(rc), [])


if __name__ == "__main__":
    unittest.main()
