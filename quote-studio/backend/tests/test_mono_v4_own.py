"""Mono carton v4 (AUDIT_MONO_CARTON_PANEL.md): every component is the carton's own, with Quick and Full; a blank carton rate keeps the shared
one, so a saved card prices as before. Run from quote-studio/backend."""
import os
import sys
import unittest

os.environ.setdefault("QS_QUIET", "1")
os.environ["OPENAI_API_KEY"] = ""
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pricing  # noqa: E402
from test_mono_v3_engine import his_card, quote  # noqa: E402

CAP = {"print_methods": ["none", "offset", "digital", "screen"], "finishes": ["none", "varnish", "gloss_lam"], "extras": ["spot_uv", "foil"]}


def pb(card, **spec):
    r = quote(card, **spec)
    assert r["can_make"], r.get("cannot")
    return r["selected"]["per_box"]


class OwnRatesFallBack(unittest.TestCase):
    def test_a_blank_carton_rate_keeps_the_shared_one(self):
        a = pb(his_card(capability=CAP), finish="gloss_lam")
        self.assertEqual(a, pb(his_card(capability=CAP, carton={"finish": {}, "minimums": {}, "packing_per_box": None}), finish="gloss_lam"))

    def test_the_cartons_own_lamination_prices_the_carton(self):
        a = pb(his_card(capability=CAP), finish="gloss_lam")
        self.assertGreater(pb(his_card(capability=CAP, carton={"finish": {"gloss_lam_per_m2": 60}}), finish="gloss_lam"), a)

    def test_a_unit_alone_moves_nothing(self):
        base = his_card(capability=CAP, finishing={"varnish_per_m2": 4.0, "coat_unit": "m2"})
        same = his_card(capability=CAP, finishing={"varnish_per_m2": 4.0, "coat_unit": "m2"}, carton={"finish": {"coat_unit": "sqin100"}})
        self.assertEqual(pb(base), pb(same))

    def test_packing_strip_perforation_blanking_and_fitting(self):
        a = pb(his_card(capability=CAP), design="TUCK")
        for over in ({"packing_per_box": 2.0}, {"die_cut": {"segregation_per_1000": 900, "simple_per_sheet_by_qty": None}},
                     {"insert_fit_per_box": 5.0}):
            card = his_card(capability=CAP, carton=over, modes={"carton_die": "detail"})
            spec = {"design": "TUCK", **({"insert": "insert"} if "insert_fit_per_box" in over else {})}
            base = pb(his_card(capability=CAP, modes={"carton_die": "detail"}), **spec)
            self.assertGreater(pb(card, **spec), base, over)


class QuickForms(unittest.TestCase):
    def test_digital_a_sheet(self):
        c = lambda r, mode="simple": his_card(capability=CAP, modes={"carton_digital": mode}, printing={"digital_card_quick_per_sheet": r, "digital_card_per_m2": 50})
        self.assertGreater(pb(c(9.0), print_method="digital"), pb(c(3.0), print_method="digital"))
        self.assertEqual(pb(c(3.0, "detail"), print_method="digital"), pb(c(99.0, "detail"), print_method="digital"))      # the greyed Quick never prices

    def test_screen_a_sheet_a_colour(self):
        c = lambda r: his_card(capability=CAP, modes={"carton_screen": "simple"}, printing={"screen_card_quick_per_sheet": r, "screen_card_setup": 99999})
        self.assertGreater(pb(c(2.0), print_method="screen"), pb(c(1.0), print_method="screen"))
        self.assertLess(pb(c(1.0), print_method="screen"), 50)                                # the greyed set-up never prices

    def test_window_one_rate_a_carton(self):
        c = lambda r, film=15: his_card(capability=CAP, modes={"carton_window": "simple"}, carton={"window_per_box_by_qty": [{"min_qty": 1, "value": r}]},
                                        operations={"window_patch": {"offered": True, "per_box": 1.0, "film_per_m2": film, "setup": 500}})
        self.assertGreater(pb(c(3.0), design="WINDOW"), pb(c(1.0), design="WINDOW"))
        self.assertEqual(pb(c(1.0, film=15), design="WINDOW"), pb(c(1.0, film=999), design="WINDOW"))


class TicksOnOwnCards(unittest.TestCase):
    def test_foil_run_or_area_only_one_prices(self):
        fin = {"foil_per_1000": 1500, "foil_block": 2500, "foil_per_sq_in": 5.0, "foil_block_per_sq_in": 300}
        quick = lambda f: his_card(capability=CAP, modes={"carton_effects": "simple"}, carton={"finish": {**fin, **f}})
        self.assertEqual(pb(quick({}), extras=["foil"]), pb(quick({"foil_per_sq_in": 50.0}), extras=["foil"]))
        full = lambda f: his_card(capability=CAP, modes={"carton_effects": "detail"}, carton={"finish": {**fin, **f}})
        self.assertEqual(pb(full({}), extras=["foil"]), pb(full({"foil_per_1000": 99999}), extras=["foil"]))

    def test_minimums_on_no_minimum_are_off(self):
        c = lambda mode: his_card(capability=CAP, modes={"carton_finish": mode}, carton={"finish": {"varnish_per_m2": 0.25}, "minimums": {"varnish": 99999}})
        self.assertLess(pb(c("simple")), pb(c("detail")))


class WastageInSheets(unittest.TestCase):
    def card(self, mode, **w):
        return his_card(capability=CAP, materials={"wastage": {"mode": "cost", "cost_pct": 4}},
                        carton={"wastage": {"mode": mode, "offset_per_colour": 100, "lamination": 20, "die_cut": 15, "gluing": 10, "run_pct": 2, **w}})

    def test_sheets_weigh_on_small_orders(self):
        small = pb(self.card("sheets"), q=500) / pb(self.card(None), q=500)
        big = pb(self.card("sheets"), q=20000) / pb(self.card(None), q=20000)
        self.assertGreater(small, big)

    def test_off_means_the_shared_pct(self):
        self.assertEqual(pb(self.card(None)), pb(his_card(capability=CAP, materials={"wastage": {"mode": "cost", "cost_pct": 4}})))

    def test_validation(self):
        for over in ({"finish": {"gloss_lam_per_m2": -1}}, {"minimums": {"foil": "x"}}, {"packing_per_box": -2}, {"wastage": {"mode": "boxes"}},
                     {"window_per_box_by_qty": [{"min_qty": 1, "value": -1}]}, {"finish": {"lam_unit": "yards"}}):
            self.assertTrue(pricing.validate_rate_card(pricing.full_rate_card(his_card(carton=over))), over)


if __name__ == "__main__":
    unittest.main()
