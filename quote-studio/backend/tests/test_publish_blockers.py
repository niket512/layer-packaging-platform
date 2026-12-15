"""PUBLISH_BLOCKERS_MATRIX (16 Dec): B4 duplex on bought sheets, B5 greyed rates, D1 / D2 machines needed per box type made;
B1 / B2 / B3 / D1 page rules checked in maker.js."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog  # noqa: E402

JS = open(os.path.join(os.path.dirname(__file__), "..", "..", "web", "maker", "maker.js")).read()
OFF = {k: {"offered": False} for k in catalog.CORR_CUTTERS + catalog.CORR_JOINERS}


def paths(lst):
    return [p for p, _ in lst]


class Machines(unittest.TestCase):          # 17 Dec (FACTORY_SCREEN_MATRIX F4, F8): machines are never needed; unticked = assumed
    def test_machines_are_never_needed(self):
        raw = {"capability": {"materials": ["corrugated", "rigid"]}, "operations": dict(OFF), "rigid": {"cut_methods": None}}
        need = paths(catalog.onboarding_needed(raw))
        self.assertFalse([p for p in need if p.startswith("operations.") or p == "rigid.cut_methods"], need)

    def test_no_machines_prices_inside_the_conversion_rate(self):
        import copy, pricing
        k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        k.setdefault("making", {}).update(conversion_mode="constant", conversion_per_kg=12)
        for o in catalog.CORR_CUTTERS + catalog.CORR_JOINERS:
            k.setdefault("operations", {}).setdefault(o, {})["offered"] = False
        self.assertEqual(pricing.machines_assumed(pricing.full_rate_card(k)), ["corrugated"])
        for st in ("rsc", "mailer"):
            q = pricing.quote({"style": st, "inner_dims": [250, 180, 80], "ply": 3, "quantity": 1000, "print_method": "none"}, k)
            self.assertTrue(q["can_make"], (st, q.get("cannot")))


class Duplex(unittest.TestCase):
    def test_no_duplex_price_asked_on_bought_sheets(self):
        raw = {"capability": {"materials": ["corrugated"], "outside_faces": ["kraft", "duplex_grey"], "inside_faces": ["kraft"]}, "board_source": "sheets"}
        self.assertEqual(catalog.paper_prices_needed(raw), [])
        raw["board_source"] = "both"
        self.assertEqual(paths(catalog.paper_prices_needed(raw)), ["materials.duplex_grey_per_kg"])


class Greyed(unittest.TestCase):
    def test_packing_on_in_detail_is_not_needed(self):
        raw = {"capability": {"materials": ["carton"], "carton_backings": ["card"]}, "modes": {"carton_packing": "simple"}}
        self.assertIn("carton.packing_per_box", catalog.own_rates_needed(raw))
        raw["modes"] = {"carton_packing": "detail"}
        self.assertNotIn("carton.packing_per_box", catalog.own_rates_needed(raw))


class Page(unittest.TestCase):
    def test_tables_judged_on_stocked_rows(self):                     # B1 / B2
        self.assertIn("const stockedRows = (p, v) =>", JS)
        self.assertIn("v = stockedRows(p, v);", JS)

    def test_rigid_counts_as_a_box_type(self):                         # B3
        self.assertIn("m === 'corrugated' || m === 'carton' || m === 'rigid'", JS)
        self.assertIn("x === 'corrugated' || x === 'carton' || x === 'rigid'", JS)

    def test_flute_cartons_show_their_corrugated_machines(self):        # D1
        self.assertIn("for (const key of ['die_cut', 'side_glue'])", JS)
        self.assertIn("'data-machine': m.key, 'data-path': m.tick.path", JS)


if __name__ == "__main__":
    unittest.main()
