"""24 Dec (user, after the SVT check): 1. the brand side suggests the cheapest print method that can make the box, not a fixed order
(SVT has no flexo: every logo box was priced digital, ₹27 a box of print where screen was ₹3); 2. a mailer's tab-lock slots are cut by
the die: no "strip cut-outs (windows, handles, vents)" tick needed (a factory that ticked stripping keeps its charge on them)."""
import copy
import os
import sys
import unittest

os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog  # noqa: E402
import dieline  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402

DM = dict(catalog.DEMO_MAKERS)
MAILER = {"material": "corrugated", "design": "0427", "inner_dims": [250, 180, 80], "ply": 3, "quantity": 1000, "print_method": "none"}


def priced(fields, rc):
    sp, _ = server.test_brief(fields, rc)
    q = pricing.quote(sp, rc, breaks=[sp["quantity"]])
    return sp, q


class Slots(unittest.TestCase):
    def test_mailer_slots_are_not_cut_outs(self):
        sp, _ = server.test_brief(MAILER, DM["MK-KAVERI"])
        rc = pricing.full_rate_card(DM["MK-KAVERI"])
        g = pricing.geometry_for(pricing.norm_spec(sp, rc), rc)
        self.assertEqual(g["cutouts"], 0)
        self.assertGreater(g["slots"], 0)

    def test_mailer_made_without_the_stripping_tick(self):
        rc = copy.deepcopy(DM["MK-KAVERI"])
        _, on = priced(MAILER, rc)
        rc["operations"]["strip"]["offered"] = False
        _, off = priced(MAILER, rc)
        self.assertTrue(off["can_make"], off.get("cannot"))
        self.assertGreaterEqual(on["selected"]["per_box"], off["selected"]["per_box"])   # a factory that strips keeps its charge (saved prices hold)
        self.assertFalse(any("Strip" in (o.get("label") or "") for o in off["selected"].get("routing") or []))

    def test_a_hand_hole_still_needs_stripping(self):
        rc = copy.deepcopy(DM["MK-KAVERI"])
        rc["operations"]["strip"]["offered"] = False
        msgs = [p["message"] for p in catalog.design_problems(rc)]
        self.assertTrue(any("(0217)" in m and "strip cut-outs" in m for m in msgs), msgs)


class CheapestPrint(unittest.TestCase):
    def no_flexo(self):
        rc = copy.deepcopy(DM["MK-KAVERI"])            # SVT's case: offset, digital and screen, no flexo
        rc["capability"]["print_methods"] = ["none", "offset", "digital", "screen"]
        rc["capability"].pop("print_methods_by_type", None)
        return rc

    def test_logo_without_flexo_takes_the_cheapest_route(self):
        rc = self.no_flexo()
        base = {k: v for k, v in MAILER.items() if k != "print_method"}
        sp, _ = server.test_brief({**base, "print_look": "logo"}, rc)
        price = {}
        for m in pricing.print_methods_for(pricing.full_rate_card(rc), "corrugated"):
            if m == "none":
                continue
            _, q = priced({**base, "print_method": m, "print_colours": 1}, rc)
            if q["can_make"]:
                price[m] = q["selected"]["landed_per_box"]
        self.assertGreater(len(price), 1, price)
        self.assertEqual(sp["print_method"], min(price, key=price.get), price)

    def test_no_size_keeps_the_usual_order(self):
        rc = self.no_flexo()
        self.assertIsNone(server.print_rank(rc, {"material": "corrugated", "design": "0427", "style": "mailer"}, ["digital", "screen"], "logo"))


if __name__ == "__main__":
    unittest.main()
