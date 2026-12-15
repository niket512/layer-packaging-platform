"""Rigid cutting: machines in Factory, its own Cutting card in Quotation (FACTORY_MATRIX.md §9, approved 15 Dec 2026).

Decisions: without a V-groover the grooves are scored by hand inside board cutting; guillotine notching is priced per 1,000 blanks;
the Quick side is ₹ a wrap blank. Decision 4 changed by the user (15 Dec): Rigid's flat die and digital cutter are its own ticks, separate
from Mono carton's."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalog  # noqa: E402
import pricing  # noqa: E402
import quote_tree  # noqa: E402
from test_panel_matrix import visible_paths  # noqa: E402

JS = (Path(__file__).resolve().parents[2] / "web" / "maker" / "maker.js").read_text()
NODES = {n["id"]: n for n in quote_tree.nodes(quote_tree.TREE)}
LID = {"design": "R-LID", "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art", "print_method": "none",
       "quantity": 1000}
DRAW = {**LID, "design": "R-DRAW"}


def kaveri():
    return copy.deepcopy(pricing.card_for_form(dict(catalog.DEMO_MAKERS)["MK-KAVERI"]))


def rigid_only():
    rc = kaveri()
    rc["capability"]["materials"] = ["rigid"]
    return rc


def price(rc, spec=LID):
    q = pricing.quote(spec, rc)
    return q["selected"]["per_box"] if q["can_make"] else tuple(q["cannot"])


def routing(rc, spec=LID):
    q = pricing.quote(spec, rc)
    assert q["can_make"], q["cannot"]
    return {r["op"]: r for r in q["selected"]["routing"]}


class Factory(unittest.TestCase):
    def test_rigid_machines_card_lists_the_cutting_machines(self):
        keys = [m["key"] for m in catalog.MACHINES["rigid"]]
        self.assertEqual(keys, ["rigid_hand", "rigid_machine", "board_cutter", "vgroove", "die_cut", "digital_cut", "guillotine"])
        tick = {m["key"]: m["tick"] for m in catalog.MACHINES["rigid"]}
        for k, member in (("board_cutter", "board"), ("vgroove", "vgroove"), ("die_cut", "flat"), ("digital_cut", "digital"),
                          ("guillotine", "guillotine")):
            self.assertEqual(tick[k], {"path": "rigid.cut_methods", "member": member})

    def test_each_machine_has_its_size_limit_on_its_card(self):
        lim = {m["key"]: m["limits"] for m in catalog.MACHINES["rigid"]}
        self.assertEqual(lim["board_cutter"], ["rigid.board_cutter_max_mm"])
        self.assertEqual(lim["vgroove"], ["rigid.vgroove.max_mm"])
        self.assertEqual(lim["guillotine"], ["rigid.guillotine.max_mm", "rigid.guillotine.lift_sheets"])
        self.assertEqual(lim["die_cut"], ["rigid.die_cut.max_mm"])
        self.assertEqual(lim["digital_cut"], ["rigid.digital_cut.max_mm"])

    def test_rigid_cutters_are_its_own_ticks_on_every_factory(self):
        mc = JS[JS.index("function machineCards("):]
        mc = mc[:mc.index("\n}\n")]
        self.assertNotIn("SHARED_CUTTERS", mc)
        self.assertNotIn("ticked under Mono carton", mc)

    def test_setting_a_member_tick_keeps_the_machine_list_order_of_its_path(self):
        sm = JS[JS.index("function setMachine("):]
        sm = sm[:sm.index("\n}\n")]
        self.assertNotIn("S.cat.machines.carton.filter", sm)          # rigid.cut_methods members are ordered from the rigid list


class EveryTickChangesAPriceOrARefusal(unittest.TestCase):       # F5
    def test_board_cutter(self):
        rc = kaveri()
        rc["rigid"]["cut_methods"] = ["vgroove", "flat"]
        self.assertIn("No way to cut greyboard", price(rc))

    def test_board_cutter_limit(self):
        rc = kaveri()
        rc["rigid"]["board_cutter_max_mm"] = 300                       # the base board is 358 mm long
        self.assertIn("A board piece is longer than your board cutter takes", price(rc))
        rc["rigid"]["board_cutter_max_mm"] = 400
        self.assertIsInstance(price(rc), float)

    def test_vgroove_prices_the_grooves_the_drawing_has(self):
        rc = kaveri()
        rc["rigid"]["vgroove"] = {"setup": 200, "per_groove": 0.5}
        before = price(rc)
        rc["rigid"]["cut_methods"] = ["board", "vgroove", "flat"]
        r = routing(rc)
        self.assertEqual(r["V-groove board"]["units"], 8000)          # lid and base, 4 grooves each, 1,000 boxes
        self.assertGreater(price(rc), before)
        rc["rigid"]["vgroove"]["max_mm"] = 150                         # longer grooves are scored by hand (decision 1)
        self.assertNotIn("V-groove board", routing(rc))

    def test_vgroove_counts_a_sleeves_folds(self):
        rc = kaveri()
        rc["rigid"]["vgroove"] = {"setup": 0, "per_groove": 1}
        rc["rigid"]["cut_methods"] = ["board", "vgroove", "flat"]
        self.assertEqual(routing(rc, DRAW)["V-groove board"]["units"], 7000)     # tray shell 4 + sleeve 3

    def test_no_wrap_cutter_refuses(self):
        rc = kaveri()
        rc["rigid"]["cut_methods"] = ["board"]
        self.assertIn("No way to cut rigid wraps", price(rc))

    def test_flat_die_unticked_moves_to_the_digital_cutter(self):
        rc = kaveri()
        rc["rigid"]["cut_methods"] = ["board", "flat", "digital"]
        rc["rigid"]["digital_cut"] = {"setup": 100, "per_sheet": 50}   # dear: the flat die stays cheaper
        self.assertIn("Die-cut wraps", routing(rc))
        rc["rigid"]["cut_methods"] = ["board", "digital"]
        r = routing(rc)
        self.assertNotIn("Die-cut wraps", r)
        self.assertIn("Digital-cut wraps", r)
        self.assertFalse(any(t["key"] == "die" for t in pricing.quote(LID, rc)["selected"]["one_time"]))

    def test_the_cheapest_ticked_method_cuts_the_wraps(self):
        rc = kaveri()
        rc["rigid"]["cut_methods"] = ["board", "flat", "guillotine"]
        rc["rigid"]["guillotine"] = {"setup": 0, "per_cut": 0.01, "notch_per_1000": 1}
        r = routing(rc)
        self.assertIn("Guillotine-cut wraps", r)
        self.assertNotIn("Die-cut wraps", r)

    def test_guillotine_cuts_and_notching(self):
        rc = kaveri()
        rc["rigid"]["cut_methods"] = ["board", "guillotine"]
        rc["rigid"]["guillotine"] = {"setup": 100, "per_cut": 2, "notch_per_1000": 300, "lift_sheets": 250}
        r = routing(rc)["Guillotine-cut wraps"]
        self.assertEqual(r["setup_inr"], 100)
        self.assertIn("cuts", r["note"])
        self.assertGreater(r["run_inr"], 0.3 * 2000 - 1)               # notching alone: ₹300 a 1,000 blanks, 2,000+ blanks

    def test_guillotine_limit_skips_it(self):
        rc = kaveri()
        rc["rigid"]["cut_methods"] = ["board", "guillotine"]
        rc["rigid"]["guillotine"] = {"setup": 100, "per_cut": 2, "notch_per_1000": 300, "max_mm": 200}
        self.assertIn("Wrap too large for your cutters", price(rc))

    def test_a_ticked_cutter_with_no_rate_is_not_used(self):
        rc = kaveri()
        rc["rigid"]["cut_methods"] = ["board", "guillotine"]
        self.assertIn("No cutting rate for rigid wraps", price(rc))

    def test_flat_and_digital_limits(self):
        rc = kaveri()
        rc["rigid"]["cut_methods"] = ["board", "flat", "digital"]
        rc["rigid"]["die_cut"] = {"max_mm": 300}                       # the base wrap blank is 388 mm: only the digital cutter takes it
        r = routing(rc)
        self.assertNotIn("Die-cut wraps", r)
        self.assertIn("Digital-cut wraps", r)
        rc["rigid"]["digital_cut"] = {"max_mm": 300}
        self.assertIn("Wrap too large for your cutters", price(rc))

    def test_every_rigid_machine_is_covered(self):
        covered = {"rigid_hand", "rigid_machine", "board_cutter", "vgroove", "die_cut", "digital_cut", "guillotine"}
        self.assertEqual({m["key"] for m in catalog.MACHINES["rigid"]}, covered)


class SeparateFromMonoCarton(unittest.TestCase):        # 15 Dec: the user asked for Rigid's cutters to work on their own
    TUCK = {"design": "TUCK", "material": "carton", "backing": "card", "inner_dims": [60, 60, 150], "quantity": 5000, "print_method": "none"}

    def test_mono_carton_ticks_do_not_reach_rigid(self):
        rc = kaveri()
        a = routing(rc)
        rc["carton"]["cut_methods"] = ["rotary"]                       # flat die unticked on Mono carton
        self.assertEqual(routing(rc), a)
        rc["carton"]["cut_methods"] = []
        self.assertEqual(routing(rc), a)

    def test_rigid_ticks_do_not_reach_mono_carton(self):
        rc = kaveri()
        a = price(rc, self.TUCK)
        rc["rigid"]["cut_methods"] = ["board", "guillotine"]
        rc["rigid"]["guillotine"] = {"per_cut": 1}
        self.assertEqual(price(rc, self.TUCK), a)

    def test_quotation_groups_follow_the_rigid_ticks_not_the_carton_ones(self):
        rc = kaveri()
        rc["carton"]["cut_methods"] = ["digital"]
        rc["rigid"]["cut_methods"] = ["board", "flat"]
        v = visible_paths(rc)
        self.assertIn("rigid.die_cut.die_base", v)
        self.assertNotIn("rigid.digital_cut.per_sheet", v)


class SeparateRates(unittest.TestCase):           # user, 15 Dec: Rigid's cutting rates are its own
    def test_a_saved_card_is_written_out_with_the_rates_it_priced_on(self):
        raw = dict(catalog.DEMO_MAKERS)["MK-KAVERI"]
        full = pricing.full_rate_card(raw)
        legacy = pricing.with_carton_die(full, {"route": "rigid"})["operations"]["die_cut"]
        for k in ("die_base", "cut_per_inch", "crease_per_inch", "setup", "per_1000"):
            self.assertEqual(full["rigid"]["die_cut"][k], legacy[k], k)

    def test_after_a_save_mono_carton_rates_no_longer_move_a_rigid_price(self):
        rc = kaveri()                                                  # what the page saves
        a = price(rc)
        rc["carton"]["die_cut"] = {**rc["carton"]["die_cut"], "per_1000": 9999, "die_base": 9999, "setup": 9999}
        rc["operations"]["die_cut"] = {**rc["operations"]["die_cut"], "per_1000": 9999, "die_base": 9999, "setup": 9999}
        rc["carton"]["digital_cut"] = {"setup": 9999, "per_sheet": 9999}
        self.assertEqual(price(rc), a)

    def test_a_carton_quick_is_written_out_as_rigid_quick(self):
        raw = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        raw.setdefault("modes", {})["carton_die"] = "simple"
        raw.setdefault("carton", {}).setdefault("die_cut", {}).update(simple_per_sheet_by_qty=[{"min_qty": 1, "value": 0.4}], simple_die=800)
        full = pricing.card_for_form(raw)
        self.assertEqual(full["modes"]["rigid_cut"], "simple")
        self.assertEqual((full["rigid"]["cut_per_blank_by_qty"], full["rigid"]["cut_die"]), ([{"min_qty": 1, "value": 0.4}], 800))
        self.assertEqual(price(full), price(raw))


class Quotation(unittest.TestCase):
    def test_rigid_has_its_own_cutting_card(self):
        n = NODES["rigid_cut"]
        self.assertEqual((n["tab"], n["kind"], n["title"]), ("rigid", "tick", "Cutting"))
        self.assertNotIn("rigid", NODES["carton_die"].get("also") or [])
        self.assertEqual([l["path"] for l in n["summary"]], ["rigid.cut_per_blank_by_qty", "rigid.cut_die"])
        self.assertEqual([g["title"] for g in n["detail"]], ["Greyboard", "V-grooving", "Flat die", "Digital cutting", "Guillotine"])

    def test_board_cutting_rows_moved_from_making(self):
        making = {l["path"] for l in quote_tree._leaves(NODES["rigid_making"])}
        cut = {l["path"] for l in quote_tree._leaves(NODES["rigid_cut"])}
        for p in ("rigid.hand.board_cut_setup", "rigid.hand.board_cut_per_piece"):
            self.assertNotIn(p, making)
            self.assertIn(p, cut)

    def test_each_group_shows_only_while_its_machine_is_ticked(self):
        rc = kaveri()
        rc["rigid"]["cut_methods"] = ["board", "flat"]
        v = visible_paths(rc)
        self.assertIn("rigid.die_cut.die_base", v)
        self.assertIn("rigid.hand.board_cut_per_piece", v)
        for p in ("rigid.digital_cut.per_sheet", "rigid.guillotine.per_cut", "rigid.vgroove.per_groove"):
            self.assertNotIn(p, v)
        rc["rigid"]["cut_methods"] = ["board", "vgroove", "digital", "guillotine"]
        v = visible_paths(rc)
        for p in ("rigid.digital_cut.per_sheet", "rigid.guillotine.per_cut", "rigid.guillotine.notch_per_1000", "rigid.vgroove.per_groove"):
            self.assertIn(p, v)
        self.assertNotIn("rigid.die_cut.die_base", v)

    def test_the_die_row_needs_the_flat_die(self):
        rc = kaveri()
        rc["rigid"]["cut_methods"] = ["board", "digital"]
        self.assertNotIn("rigid.cut_die", visible_paths({**rc, "modes": {**(rc.get("modes") or {}), "rigid_cut": "simple"}}))

    def test_rigid_rates_never_show_a_carton_rate(self):           # separate rates (user, 15 Dec): no grey "uses" from Mono carton
        bm = JS[JS.index("function blankMeans("):]
        bm = bm[:bm.index("\n}\n")]
        self.assertNotIn("rigid\\.die_cut", bm)
        self.assertNotIn("rigid\\.digital_cut", bm)
        self.assertNotIn("rigid.cut_die", bm)

    def test_own_rate_prices(self):
        rc = kaveri()
        before = price(rc)
        rc["rigid"]["die_cut"] = {"per_1000": 5000}
        self.assertGreater(price(rc), before)

    def test_quick_side(self):
        rc = kaveri()
        rc.setdefault("modes", {})["rigid_cut"] = "simple"
        rc["rigid"]["cut_per_blank_by_qty"] = [{"min_qty": 1, "value": 2.0}]
        rc["rigid"]["cut_die"] = 1000
        q = pricing.quote(LID, rc)
        r = {x["op"]: x for x in q["selected"]["routing"]}["Die-cut wraps"]
        self.assertEqual((r["setup_inr"], r["run_inr"]), (0, round(2.0 * r["units"])))
        die = next(t for t in q["selected"]["one_time"] if t["key"] == "die")
        self.assertEqual(die["inr"], 2000)                            # one wrap die a wrapped part, lid and base

    def test_quick_default_follows_the_carton_quick(self):
        raw = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        raw.setdefault("modes", {})["carton_die"] = "simple"
        raw.setdefault("carton", {}).setdefault("die_cut", {})["simple_per_sheet_by_qty"] = [{"min_qty": 1, "value": 0.4}]
        self.assertEqual(pricing.full_rate_card(raw)["modes"]["rigid_cut"], "simple")
        self.assertEqual(pricing.full_rate_card(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])["modes"]["rigid_cut"], "detail")


class SavedCards(unittest.TestCase):
    def test_a_card_that_never_answered_prices_as_today(self):
        raw = dict(catalog.DEMO_MAKERS)["MK-KAVERI"]
        self.assertIsNone((raw.get("rigid") or {}).get("cut_methods"))
        self.assertEqual(pricing.full_rate_card(raw)["rigid"]["cut_methods"], ["board", "flat"])     # wraps were always on a flat die
        self.assertEqual(pricing.card_for_form(raw)["rigid"]["cut_methods"], ["board", "flat"])

    def test_a_rigid_only_factory_must_give_its_own_cutting_rates(self):
        rc = rigid_only()
        rc["rigid"]["die_cut"], rc["rigid"]["digital_cut"] = {}, {}          # a new factory: nothing typed yet
        need = catalog.own_rates_needed(rc)
        for p in ("rigid.die_cut.die_base", "rigid.die_cut.cut_per_inch", "rigid.die_cut.crease_per_inch", "rigid.die_cut.setup", "rigid.die_cut.per_1000"):
            self.assertIn(p, need)
        rc["rigid"]["cut_methods"] = ["board", "guillotine", "vgroove"]
        need = catalog.own_rates_needed(rc)
        for p in ("rigid.guillotine.per_cut", "rigid.guillotine.notch_per_1000", "rigid.vgroove.per_groove"):
            self.assertIn(p, need)

    def test_a_rigid_only_factory_is_not_written_out_from_hidden_rates(self):
        raw = {"capability": {"materials": ["rigid"]}}
        self.assertIsNone(pricing.full_rate_card(raw)["rigid"]["die_cut"]["per_1000"])

    def test_a_factory_with_no_cartons_never_prices_wraps_on_carton_rates(self):     # R4: they are on no tab it has
        rc = rigid_only()
        rc["capability"]["materials"] = ["corrugated", "rigid"]
        a = price(rc)
        rc["carton"]["die_cut"] = {**rc["carton"]["die_cut"], "per_1000": 9999, "die_base": 9999}
        rc.setdefault("step_minimums", {})["carton_die_cut"] = 99999
        self.assertEqual(price(rc), a)
        rc["rigid"]["die_cut"] = {"per_1000": 9999}                  # its own rate does
        self.assertNotEqual(price(rc), a)

    def test_a_factory_with_cartons_needs_only_the_rates_no_one_else_has(self):
        rc = kaveri()
        rc["rigid"]["cut_methods"] = ["board", "guillotine"]
        need = catalog.own_rates_needed(rc)
        self.assertIn("rigid.guillotine.per_cut", need)
        self.assertNotIn("rigid.die_cut.per_1000", need)


if __name__ == "__main__":
    unittest.main()
