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
    """The card a new factory starts with (server.h_maker_create seeds its modes, carton margins and units), with the typical values the
    page shows blank until answered (catalog.blank_paths of the saved data) blanked, as the page sends it."""
    fresh_db()
    made = server.h_maker_create(None, {"name": "t", "data": data})
    raw = made["data"]
    for path, repl in catalog.blank_paths(server.db.maker_get(made["id"])["data"]):
        cur = raw
        for k in path[:-1]:
            cur = cur.setdefault(k, {})
        cur[path[-1]] = repl
    return raw


class NewCartonFactory(unittest.TestCase):
    def test_a_carton_only_factory_has_no_corrugation_rate_to_blank(self):
        paths = [tuple(p) for p, _ in catalog.blank_paths(CARTON_ONLY)]
        self.assertNotIn(("making", "corrugation_by_qty"), paths)
        corr = [tuple(p) for p, _ in catalog.blank_paths({"capability": {"materials": ["corrugated"]}})]
        self.assertIn(("making", "corrugation_by_qty"), corr)

    def test_it_answers_carton_things_only(self):
        need = {p for p, _ in catalog.onboarding_needed(new_card(dict(CARTON_ONLY)))}
        for want in ("commercial.charges_tools", "printing.offset_per_1000", "carton.glue_per_box_by_qty", "carton.die_cut.simple_per_sheet_by_qty"):
            self.assertIn(want, need)
        for no in ("making.corrugation_by_qty", "materials.paper_bf", "board_rates.ply_3"):
            self.assertNotIn(no, need)

    def test_a_corrugated_only_factory_is_never_asked_a_carton_summary(self):
        need = {p for p, _ in catalog.onboarding_needed(new_card({"capability": {"materials": ["corrugated"]}}))}
        for no in ("carton.charges_tools", "printing.offset_per_1000", "carton.glue_per_box_by_qty"):
            self.assertNotIn(no, need)

    def test_punching_is_not_asked_when_pasting_includes_it(self):
        raw = new_card(dict(CARTON_ONLY))
        raw["carton"]["glue_includes_cutting"] = True
        self.assertNotIn("carton.die_cut.simple_per_sheet_by_qty", {p for p, _ in catalog.onboarding_needed(raw)})


class PrintingPerBoxType(unittest.TestCase):
    def need(self, methods, **cap):
        raw = new_card({"capability": {**CARTON_ONLY["capability"], "print_methods": ["none", *methods], **cap}})
        raw["capability"]["print_methods_by_type"] = {"carton": ["none", *methods]}
        return {p for p, _ in catalog.onboarding_needed(raw)}

    def test_a_method_the_carton_runs_needs_its_own_rates(self):
        need = self.need(["offset", "digital", "screen"])
        for want in ("printing.digital_card_per_m2", "printing.screen_card_setup", "printing.offset_per_1000", "printing.offset_makeready"):     # 15 Dec (v5): one table, no Quick
            self.assertIn(want, need)

    def test_a_method_it_does_not_run_asks_nothing(self):
        need = self.need(["offset"])
        for no in ("printing.digital_card_per_m2", "printing.screen_card_setup", "printing.screen_card_per_1000", "printing.digital_card_quick_per_sheet", "printing.screen_card_quick_per_sheet"):
            self.assertNotIn(no, need)

    def test_each_type_has_its_own_screen_and_digital_rows(self):
        paths = [l["path"] for l in quote_tree.leaves(catalog.QUOTE_TREE)]
        for p in ("printing.screen_card_setup", "printing.digital_card_per_m2", "rigid.print.screen_card_setup", "rigid.print.digital_card_per_m2",
                  "rigid.print.offset_per_1000", "printing.screen_setup", "printing.digital_per_m2"):
            self.assertEqual(paths.count(p), 1, p)

    def test_a_methods_rows_follow_that_types_tick_not_the_other_types(self):
        card = lambda by: pricing.full_rate_card({"capability": {"materials": ["carton", "corrugated"], "carton_backings": ["card"],
                                                                  "print_methods": ["none", "flexo", "offset", "screen"], "print_methods_by_type": by}})
        rc = card({"corrugated": ["flexo", "screen"], "carton": ["offset"]})
        self.assertFalse(catalog.shown("capability.print_methods_by_type.carton~screen", rc))
        self.assertTrue(catalog.shown("capability.print_methods_by_type.corrugated~screen", rc))
        self.assertTrue(catalog.shown("capability.print_methods_by_type.carton~offset", rc))

    def test_a_saved_card_with_one_list_shows_it_on_every_type(self):
        rc = pricing.full_rate_card({"capability": {"materials": ["carton", "corrugated"], "print_methods": ["none", "flexo", "screen"]}})
        for k in ("corrugated", "carton", "rigid"):
            self.assertTrue(catalog.shown(f"capability.print_methods_by_type.{k}~screen", rc), k)

    def test_the_factory_ticks_methods_per_type_not_one_list(self):
        where = {f[0]: (s["view"], s.get("tab")) for s in catalog.RATE_SECTIONS for f in s["fields"]}
        self.assertNotIn("capability.print_methods", where)
        for typ in ("corrugated", "carton", "rigid"):
            self.assertEqual(where[f"capability.print_methods_by_type.{typ}"], ("factory", typ))
        self.assertEqual(where["carton.cut_methods"], ("factory", "carton"))


class Placement(unittest.TestCase):
    def test_the_carton_tab_reads_in_shop_floor_order(self):
        ids = [n["id"] for n in quote_tree.TREE if n["tab"] == "carton"]
        self.assertEqual(ids, ["carton_board", "carton_print", "carton_finish", "carton_effects", "carton_flute_paste", "carton_die", "carton_window", "carton_glue",
                               "carton_inserts", "carton_packing"])          # 15 Dec (panel matrix): Wastage and Other charges are overlays

    def test_set_once_settings_are_in_factory_not_quotation(self):
        where = {f[0]: s["view"] for s in catalog.RATE_SECTIONS for f in s["fields"]}
        for p in ("capability.press_sheets_in", "carton.layout.trim_mm", "carton.layout.gap_mm", "geometry.press_gripper_mm", "carton.glue_flap_mm",
                  "carton.folder_gluer.min_mm", "carton.folder_gluer.max_mm"):            # 15 Dec (Factory matrix D3): plates-and-die moved to Profit and terms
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
        self.assertEqual({k: v for k, v in out["data"]["carton"]["layout"].items() if v is not None}, {"trim_mm": 3, "gap_mm": 0})
        self.assertEqual(out["data"]["geometry"]["press_gripper_mm"], 10)              # 16 Dec (M4): the offset press's own gripper


if __name__ == "__main__":
    unittest.main()
