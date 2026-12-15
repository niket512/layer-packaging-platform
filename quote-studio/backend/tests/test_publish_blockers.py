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


class Machines(unittest.TestCase):
    def test_corrugated_needs_a_cutter_and_a_joiner(self):
        raw = {"capability": {"materials": ["corrugated"]}, "operations": dict(OFF)}
        self.assertEqual(paths(catalog.machines_needed(raw)), ["operations.die_cut.offered", "operations.side_glue.offered"])
        raw["operations"]["slot_crease"] = {"offered": True}
        raw["operations"]["stitch"] = {"offered": True}
        self.assertEqual(catalog.machines_needed(raw), [])

    def test_a_mailer_only_factory_needs_no_joiner(self):
        raw = {"capability": {"materials": ["corrugated"], "styles": ["mailer"]}, "operations": {**OFF, "die_cut": {"offered": True}}}
        self.assertEqual(catalog.machines_needed(raw), [])

    def test_rigid_needs_board_and_wrap_cutting(self):
        raw = {"capability": {"materials": ["rigid"]}, "rigid": {"cut_methods": ["board"]}}
        self.assertEqual(paths(catalog.machines_needed(raw)), ["rigid.cut_methods"])
        raw["rigid"]["cut_methods"] = ["board", "guillotine"]
        self.assertEqual(catalog.machines_needed(raw), [])

    def test_flute_only_cartons_need_die_punching_and_side_gluing(self):
        raw = {"capability": {"materials": ["carton"], "carton_backings": ["flute"], "styles": ["tuck_end"]}, "operations": dict(OFF)}
        self.assertEqual(paths(catalog.machines_needed(raw)), ["operations.die_cut.offered", "operations.side_glue.offered"])

    def test_machines_count_in_the_progress_line_and_the_publish_check(self):
        raw = {"capability": {"materials": ["corrugated"]}, "operations": dict(OFF)}
        self.assertIn("operations.die_cut.offered", paths(catalog.onboarding_needed(raw)))
        self.assertIn("operations.die_cut.offered", [x["path"] for x in catalog.onboarding_status(raw)["needed"]])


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
