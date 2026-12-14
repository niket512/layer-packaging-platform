"""Mono carton v3: what a new carton-only factory is asked, and where the new inputs sit. Run from quote-studio/backend."""
import os
import sys
import unittest

os.environ.setdefault("QS_QUIET", "1")
os.environ["OPENAI_API_KEY"] = ""
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import catalog  # noqa: E402
import pricing  # noqa: E402
import quote_tree  # noqa: E402
import server  # noqa: E402
from test_engine import fresh_db  # noqa: E402

CARTON_ONLY = {"capability": {"materials": ["carton"], "carton_backings": ["card"], "print_methods": ["none", "offset"], "max_colours": 4}}


def new_card(data):
    """The card a new factory starts with (server.h_maker_create seeds its modes, carton margins and units)."""
    fresh_db()
    return server.h_maker_create(None, {"name": "t", "data": data})["data"]


class NewCartonFactory(unittest.TestCase):
    def test_a_carton_only_factory_has_no_corrugation_rate_to_blank(self):
        paths = [tuple(p) for p, _ in catalog.blank_paths(CARTON_ONLY)]
        self.assertNotIn(("making", "corrugation_by_qty"), paths)
        corr = [tuple(p) for p, _ in catalog.blank_paths({"capability": {"materials": ["corrugated"]}})]
        self.assertIn(("making", "corrugation_by_qty"), corr)

    def test_it_answers_carton_things_only(self):
        need = {p for p, _ in catalog.onboarding_needed(new_card(dict(CARTON_ONLY)))}
        for want in ("carton.charges_tools", "printing.offset_quick_per_sheet", "carton.glue_per_box_by_qty", "carton.die_cut.simple_per_sheet_by_qty"):
            self.assertIn(want, need)
        for no in ("making.corrugation_by_qty", "materials.paper_bf", "board_rates.ply_3"):
            self.assertNotIn(no, need)

    def test_a_corrugated_only_factory_is_never_asked_a_carton_summary(self):
        need = {p for p, _ in catalog.onboarding_needed(new_card({"capability": {"materials": ["corrugated"]}}))}
        for no in ("carton.charges_tools", "printing.offset_quick_per_sheet", "carton.glue_per_box_by_qty"):
            self.assertNotIn(no, need)

    def test_punching_is_not_asked_when_pasting_includes_it(self):
        raw = new_card(dict(CARTON_ONLY))
        raw["carton"]["glue_includes_cutting"] = True
        self.assertNotIn("carton.die_cut.simple_per_sheet_by_qty", {p for p, _ in catalog.onboarding_needed(raw)})


class Placement(unittest.TestCase):
    def test_the_carton_tab_reads_in_shop_floor_order(self):
        ids = [n["id"] for n in quote_tree.TREE if n["tab"] == "carton"]
        self.assertEqual(ids, ["carton_board", "carton_print", "carton_die", "carton_window", "carton_glue"])

    def test_set_once_settings_are_in_factory_not_quotation(self):
        where = {f[0]: s["view"] for s in catalog.RATE_SECTIONS for f in s["fields"]}
        for p in ("capability.press_sheets_in", "carton.layout.trim_mm", "carton.layout.gap_mm", "carton.layout.gripper_mm", "carton.glue_flap_mm",
                  "carton.folder_gluer.min_mm", "carton.folder_gluer.max_mm", "carton.charges_tools"):
            self.assertEqual(where[p], "factory", p)
        quote_paths = {l["path"] for l in quote_tree.leaves(catalog.QUOTE_TREE)}
        for p in ("capability.press_sheets_in", "carton.layout.trim_mm", "carton.glue_flap_mm", "carton.folder_gluer.min_mm"):
            self.assertNotIn(p, quote_paths, p)

    def test_a_rate_the_carton_tab_shares_is_placed_once(self):
        paths = [l["path"] for l in quote_tree.leaves(catalog.QUOTE_TREE)]
        for p in ("printing.screen_setup", "operations.window_patch.per_box"):
            self.assertEqual(paths.count(p), 1, p)

    def test_the_window_has_a_set_up_row(self):
        self.assertIn("operations.window_patch.setup", {l["path"] for l in quote_tree.leaves(catalog.QUOTE_TREE)})

    def test_new_factories_start_on_per_100_sq_in(self):
        out = {"data": new_card(dict(CARTON_ONLY))}
        fin = out["data"]["finishing"]
        self.assertEqual((fin["lam_unit"], fin["coat_unit"]), ("sqin100", "sqin100"))
        # the same price as our typical per-m² rate
        self.assertAlmostEqual(pricing.lam_rate_m2(fin, "gloss_lam"), pricing.DEFAULT_RATE_CARD["finishing"]["gloss_lam_per_m2"], delta=0.05)
        self.assertEqual(out["data"]["carton"]["layout"], {"trim_mm": 3, "gap_mm": 0, "gripper_mm": 10})


if __name__ == "__main__":
    unittest.main()
