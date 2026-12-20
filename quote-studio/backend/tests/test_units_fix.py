"""UNITS_FIX_MATRIX (19 Dec): stitching in ₹ a joint / a pin / an inch of height (U1) with an optional pin count (U2); ₹ per sq ft for
lamination and coatings (U3); spot UV run's own unit (U4); defaults price as before (U5)."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog  # noqa: E402
import pricing  # noqa: E402

GEO = {"inner_mm": [300, 200, 200]}


def card(**stitch):
    k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
    k.setdefault("operations", {})["stitch"] = {"offered": True, "per_box": 0.6, **stitch}
    return pricing.full_rate_card(k)


class Stitching(unittest.TestCase):
    def test_a_joint_prices_as_before(self):                                                    # U1 / U5
        self.assertEqual(pricing.stitch_labour(card(), GEO), 0.6)
        self.assertEqual(pricing.stitch_labour(card(unit="joint"), GEO), 0.6)

    def test_a_pin_times_the_pins_on_the_joint(self):                                           # U1
        rc = card(unit="pin", per_box=0.1)
        self.assertEqual(pricing.stitch_pins(rc, GEO), 5)                                       # 200 mm ÷ 50 + 1
        self.assertAlmostEqual(pricing.stitch_labour(rc, GEO), 0.5)

    def test_an_inch_of_height(self):                                                           # U1
        self.assertAlmostEqual(pricing.stitch_labour(card(unit="inch", per_box=0.5), GEO), 0.5 * 200 / 25.4, places=6)

    def test_a_typed_pin_count_drives_labour_and_wire(self):                                    # U2
        rc = card(unit="pin", per_box=0.1, pins_per_joint=8, gi_per_kg=80, g_per_pin=0.34)
        self.assertAlmostEqual(pricing.stitch_labour(rc, GEO), 0.8)
        w = pricing.stitch_wire({}, rc, GEO)
        self.assertEqual(w["pins"], 8)
        self.assertAlmostEqual(w["inr"], 8 * 0.34 / 1000 * 80)

    def test_the_box_price_follows(self):
        k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        for op in ("side_glue", "tape_joint", "lock_bottom"):
            k.setdefault("operations", {}).setdefault(op, {})["offered"] = False
        spec = {"style": "rsc", "inner_dims": [300, 200, 200], "quantity": 1000, "print_method": "none", "ply": 3, "flute": "B"}
        def joining(st):
            kk = copy.deepcopy(k); kk["operations"]["stitch"] = {"offered": True, **st}
            q = pricing.quote(spec, kk, breaks=[1000]); assert q["can_make"], q.get("cannot")
            return next(r["per_box"] for r in q["selected"]["cost_split"] if r["key"] == "joining")
        self.assertAlmostEqual(joining({"per_box": 0.1, "unit": "pin"}), 0.5, places=2)
        self.assertAlmostEqual(joining({"per_box": 0.5}), 0.5, places=2)

    def test_bad_values_are_refused(self):
        bad = pricing.validate_rate_card({"operations": {"stitch": {"unit": "kg", "pins_per_joint": 0}}})
        self.assertIn("operations.stitch.unit", bad)
        self.assertIn("operations.stitch.pins_per_joint", bad)


class AreaUnits(unittest.TestCase):
    def test_sq_ft(self):                                                                       # U3
        self.assertAlmostEqual(pricing._unit_to_m2(1, "sqft"), 10.7639, places=4)
        self.assertIn("sqft", pricing.LAM_UNITS)

    def test_spot_uv_in_its_own_unit(self):                                                     # U4
        base = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        spec = {"design": "0443", "material": "carton", "inner_dims": [60, 40, 120], "quantity": 1000, "print_method": "offset",
                "print_colours": 4, "extras": ["spot_uv"]}
        def run(unit, rate, where="finishing"):
            k = copy.deepcopy(base)
            k.setdefault("capability", {}).setdefault("extras_by_type", {})["carton"] = ["spot_uv"]
            blk = k.setdefault(where, {}) if where == "finishing" else k.setdefault("carton", {}).setdefault("finish", {})
            blk.update(spot_uv_per_m2=rate, spot_uv_unit=unit)
            q = pricing.quote(spec, k, breaks=[1000]); assert q["can_make"], q.get("cannot")
            return next(r for r in q["selected"]["routing"] if r["op"] == "Spot UV")["run_inr"]
        m2 = run("m2", 3 * 10.7639104)
        self.assertAlmostEqual(run("sqft", 3), m2, delta=1)
        self.assertAlmostEqual(run("sqft", 3, "carton"), m2, delta=1)                         # the carton's own unit on its own rate
        self.assertIn("finishing.spot_uv_unit", pricing.validate_rate_card({"finishing": {"spot_uv_unit": "inch"}}))


if __name__ == "__main__":
    unittest.main()


class PinsByCount(unittest.TestCase):                 # 20 Dec (PINS_AND_PAPERS S1-S3)
    def test_per_1000_pins(self):
        rc = card(gi_per_1000=30)
        self.assertEqual(pricing.pin_unit(rc["operations"]["stitch"]), "1000")
        self.assertAlmostEqual(pricing.stitch_wire({}, rc, GEO)["inr"], 5 * 30 / 1000)          # 5 pins a joint

    def test_a_saved_per_kg_card_stays_per_kg(self):
        rc = card(gi_per_kg=80, g_per_pin=0.34)
        self.assertEqual(pricing.pin_unit(rc["operations"]["stitch"]), "kg")
        self.assertAlmostEqual(pricing.stitch_wire({}, rc, GEO)["inr"], 5 * 0.34 / 1000 * 80)
        self.assertEqual(pricing.card_for_form(rc)["operations"]["stitch"]["pin_unit"], "kg")

    def test_brass_is_its_own_pin(self):
        rc = card(gi_per_1000=30, brass_per_1000=300)
        self.assertEqual(pricing.stitch_wire({"stitch_wire": "brass"}, rc, GEO)["wire"], "brass")
        self.assertAlmostEqual(pricing.stitch_wire({"stitch_wire": "brass"}, rc, GEO)["inr"], 5 * 0.3)
        self.assertEqual(pricing.stitch_wire({}, rc, GEO)["wire"], "gi")                       # no pin picked: the cheapest

    def test_pins_a_box(self):
        self.assertEqual(pricing.stitch_pins(card(pins_per_box=32), {**GEO, "joints": 1}), 32)
        self.assertEqual(pricing.stitch_pins(card(pins_per_box=32), {**GEO, "joints": 2}), 16)
        self.assertEqual(pricing.stitch_pins(card(pins_per_box=32, pins_per_joint=7), GEO), 7)  # a joint's count wins

    def test_bad_values_are_refused(self):
        bad = pricing.validate_rate_card({"operations": {"stitch": {"pin_unit": "box", "pins_per_box": 0, "brass_per_1000": -1}}})
        for p in ("operations.stitch.pin_unit", "operations.stitch.pins_per_box", "operations.stitch.brass_per_1000"):
            self.assertIn(p, bad)


class JoiningQuick(unittest.TestCase):                # 20 Dec (audit): Joining Quick is ₹ a joint, all in, whatever the stitching unit
    def test_quick_any_joint_is_not_multiplied_by_pins(self):
        k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        for op in ("side_glue", "tape_joint", "lock_bottom"):
            k.setdefault("operations", {}).setdefault(op, {})["offered"] = False
        k["operations"]["stitch"] = {"offered": True, "per_box": 0.1, "unit": "pin", "gi_per_1000": 30}
        k.setdefault("making", {})["joint_per_box"] = [{"min_qty": 1, "value": 0.5}]
        k.setdefault("modes", {})["joining"] = "simple"
        spec_ = {"style": "rsc", "inner_dims": [300, 200, 200], "quantity": 1000, "print_method": "none", "ply": 3, "flute": "B"}
        q = pricing.quote(spec_, k, breaks=[1000])
        self.assertTrue(q["can_make"], q.get("cannot"))
        self.assertAlmostEqual(next(r["per_box"] for r in q["selected"]["cost_split"] if r["key"] == "joining"), 0.5, places=2)


class PinWeight(unittest.TestCase):                   # 20 Dec (decision 3): a pin weighs 0.34 g unless the factory says
    def test_default_weight(self):
        self.assertEqual(pricing.PIN_G, 0.34)
        rc = card(gi_per_kg=80)
        self.assertAlmostEqual(pricing.stitch_wire({}, rc, GEO)["inr"], 5 * 0.34 / 1000 * 80)
