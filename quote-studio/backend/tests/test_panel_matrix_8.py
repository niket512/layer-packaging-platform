"""PANEL_MATRIX.md §8 (approved 15 Dec 2026, the recommended answer on all four): G9 greyed rows never price, G1 rigid make-ready
sheets, G3 "Bill at least [ ] sheets a colour", G7 + G8 one rule for every overlay (and the minimum job value per type)."""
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
TUCK = {"design": "TUCK", "material": "carton", "backing": "card", "inner_dims": [60, 60, 150], "print_method": "offset", "print_colours": 4,
        "finish": "matte_lam", "quantity": 1000}
RSC = {"design": "0201", "material": "corrugated", "inner_dims": [300, 200, 150], "quantity": 1000, "print_method": "flexo", "print_colours": 2}
MAILER = {"design": "0427", "material": "corrugated", "inner_dims": [250, 180, 80], "quantity": 1000, "print_method": "none"}
BOOK = {"design": "R-BOOK", "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art", "closure": "magnet",
        "print_method": "offset", "print_colours": 4, "finish": "matte_lam", "quantity": 1000}
SAMPLES = {"corrugated": [RSC, MAILER], "carton": [TUCK], "rigid": [BOOK], "common": [RSC, MAILER, TUCK, BOOK]}


def kaveri():
    return copy.deepcopy(pricing.card_for_form(dict(catalog.DEMO_MAKERS)["MK-KAVERI"]))


def get(d, p):
    for k in p.split("."):
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d


def setp(d, p, v):
    ks = p.split(".")
    for k in ks[:-1]:
        d = d.setdefault(k, {})
    d[ks[-1]] = v


def landed(rc, spec, q=None):
    sp = {**spec, "quantity": q} if q else spec
    r = pricing.quote(sp, rc)
    return r["selected"]["landed_per_box"] if r["can_make"] else tuple(r["cannot"])


def per_box(rc, spec, q=None):
    sp = {**spec, "quantity": q} if q else spec
    r = pricing.quote(sp, rc)
    assert r["can_make"], r["cannot"]
    return r["selected"]["per_box"]


class GreyedNeverPrices(unittest.TestCase):                     # 8.1 and R7, for every tick card
    def test_no_greyed_row_moves_its_tabs_price(self):
        base = kaveri()
        base["rigid"]["make_per_box_by_design"] = {d: 20 for d in pricing.RIGID_DESIGNS}
        bad = []
        for n in [n for n in quote_tree.nodes(quote_tree.TREE) if n["kind"] == "tick"]:
            for side in ("simple", "detail"):
                rc = copy.deepcopy(base)
                if n.get("mode"):
                    setp(rc, n["mode"]["path"], n["mode"]["simple"] if side == "simple" else n["mode"]["detail"])
                else:
                    rc.setdefault("modes", {})[n["id"]] = side
                full = pricing.full_rate_card(rc)
                for l in [l for x in (n["summary"] if side == "simple" else n["detail"]) for l in quote_tree._leaves(x) if l.get("path")]:
                    v, unit = get(full, l["path"]), str(l.get("unit") or "")      # a factory on this side has typed its rows
                    if l.get("qty") and not v:
                        setp(rc, l["path"], [{"min_qty": 1, (l.get("key") or "value"): 3}])
                    elif v is None and unit and not unit.startswith(("table:", "multi", "groups", "cost_base")) and not l["path"].endswith("_unit"):
                        setp(rc, l["path"], 3)
                full = pricing.full_rate_card(rc)
                mine = {l["path"] for l in quote_tree._leaves(n) if l.get("path")}
                idle = [p for p in catalog.inactive_paths(full) if p in mine]
                specs = SAMPLES.get(n["tab"], SAMPLES["common"])
                p0 = [landed(rc, sp) for sp in specs]
                for p in idle:
                    v = get(full, p)
                    if isinstance(v, bool) or not (v is None or isinstance(v, (int, float))):
                        continue
                    rc2 = copy.deepcopy(rc)
                    setp(rc2, p, 7 if v is None else v * 2 + 7)
                    if [landed(rc2, sp) for sp in specs] != p0:
                        bad.append((n["id"], side, p))
        self.assertEqual(bad, [])

    def test_set_up_sheets_price_and_show_on_both_sides(self):
        leaf = next(l for l in quote_tree._leaves(NODES["wastage"]) if l.get("path") == "materials.wastage.job_sheets")
        self.assertTrue(leaf.get("always"))
        rc = kaveri()
        rc["materials"]["wastage"].update(mode="stage", job_sheets=300)
        self.assertNotIn("materials.wastage.job_sheets", catalog.inactive_paths(pricing.full_rate_card(rc)))
        a = copy.deepcopy(rc); a["materials"]["wastage"]["job_sheets"] = 0
        self.assertGreater(per_box(rc, TUCK), per_box(a, TUCK))       # it prices on In detail too, and is shown live there


class RigidMakeReadySheets(unittest.TestCase):                  # 8.2
    def test_the_rigid_card_reads_as_mono_cartons(self):
        r, c = NODES["rigid_wastage"], NODES["carton_wastage"]
        self.assertEqual((r["tab"], r["title"], r["mode"]), ("common", "Rigid boxes, if different",
                                                             {"path": "rigid.wastage.mode", "simple": None, "detail": "sheets"}))
        lab = lambda n: [l["label"] for l in n["detail"]]                       # noqa: E731
        self.assertEqual(lab(r), [x for x in lab(c) if x != "Gluing set-up sheets"])
        self.assertEqual([l["path"] for l in r["detail"]],
                         ["rigid.wastage.offset_per_colour", "rigid.wastage.lamination", "rigid.wastage.die_cut", "rigid.wastage.run_pct"])
        self.assertIn("rigid.wastage.cost_by_qty", [l["path"] for l in r["summary"]])

    def test_shown_only_for_a_rigid_factory(self):
        rc = kaveri()
        self.assertIn("rigid.wastage.cost_by_qty", visible_paths(rc))
        rc["capability"]["materials"] = ["corrugated", "carton"]
        self.assertNotIn("rigid.wastage.cost_by_qty", visible_paths(rc))

    def test_sheets_move_rigid_and_not_cartons(self):
        rc = kaveri()
        a_r, a_c = per_box(rc, BOOK), per_box(rc, TUCK)
        rc["rigid"]["wastage"] = {"mode": "sheets", "offset_per_colour": 200, "lamination": 50, "die_cut": 40, "run_pct": 3}
        self.assertGreater(per_box(rc, BOOK), a_r)
        self.assertEqual(per_box(rc, TUCK), a_c)
        r = pricing.quote(BOOK, rc)["selected"]
        self.assertEqual(r["wastage"]["setup_sheets"], 200 * 4 + 50 + 40)
        rc2 = kaveri()
        rc2["carton"]["wastage"] = {"mode": "sheets", "offset_per_colour": 200, "run_pct": 3}
        self.assertEqual(per_box(rc2, BOOK), a_r)                      # the reverse: Mono carton's sheets never reach a rigid box

    def test_die_cut_sheets_only_when_the_wraps_are_die_cut(self):
        rc = kaveri()
        rc["rigid"]["wastage"] = {"mode": "sheets", "die_cut": 40}
        self.assertEqual(pricing.quote(BOOK, rc)["selected"]["wastage"]["setup_sheets"], 40)
        rc["rigid"]["cut_methods"] = ["board", "guillotine"]
        rc["rigid"]["guillotine"] = {"per_cut": 1}
        self.assertEqual(pricing.quote(BOOK, rc)["selected"]["wastage"]["setup_sheets"], 0)

    def test_sheets_mode_never_prices_a_hidden_old_percent(self):
        rc = kaveri()
        rc["rigid"]["wastage"] = {"mode": "sheets", "run_pct": 3}
        a = per_box(rc, BOOK)
        for k in ("board_waste_pct", "wrap_waste_pct", "reject_pct"):
            r2 = copy.deepcopy(rc); r2["rigid"][k] = 40
            self.assertEqual(per_box(r2, BOOK), a, k)

    def test_own_quick_percent_with_ranges(self):
        rc = kaveri()
        rc["materials"]["wastage"].update(mode="cost", cost_pct=5, cost_by_qty=[])
        a = per_box(rc, BOOK)
        rc["rigid"]["wastage"] = {"cost_pct": 10}
        self.assertGreater(per_box(rc, BOOK), a)
        rc["rigid"]["wastage"]["cost_by_qty"] = [{"min_qty": 1, "pct": 10}, {"min_qty": 5000, "pct": 2}]
        self.assertLess(per_box(rc, BOOK, 5000), per_box({**rc, "rigid": {**rc["rigid"], "wastage": {"cost_pct": 10}}}, BOOK, 5000))

    def test_a_card_that_never_answered_is_unchanged(self):
        raw = dict(catalog.DEMO_MAKERS)["MK-KAVERI"]
        self.assertIsNone(((raw.get("rigid") or {}).get("wastage") or {}).get("mode"))
        self.assertEqual(per_box(raw, BOOK), per_box(pricing.card_for_form(raw), BOOK))


class BillAtLeast(unittest.TestCase):                           # 8.3
    PATHS = {"corrugated": ["printing.flexo_min_sheets", "printing.board_offset_min_sheets", "printing.screen_min_sheets"],
             "carton": ["printing.offset_min_sheets", "printing.screen_card_min_sheets"],
             "rigid": ["rigid.print.offset_min_sheets", "rigid.print.screen_card_min_sheets"]}

    def test_the_column_is_on_every_printing_table(self):
        self.assertIn("{ k: 'billmin', title: 'Bill at least, a colour' }", JS)      # 16 Dec: two lines at most
        for paths in self.PATHS.values():
            for p in paths:
                self.assertIn(p.split(".")[-1], JS, p)
        for nid, paths in (("printing", self.PATHS["corrugated"]), ("carton_print", self.PATHS["carton"]), ("rigid_print", self.PATHS["rigid"])):
            leaves = {l["path"] for l in quote_tree._leaves(NODES[nid])}
            for p in paths:
                self.assertIn(p, leaves, (nid, p))

    def test_short_runs_are_billed_up_to_the_minimum(self):
        rc = kaveri()
        a5, a50 = per_box(rc, TUCK, 500), per_box(rc, TUCK, 5000)
        rc["printing"]["offset_min_sheets"] = 1000
        self.assertGreater(per_box(rc, TUCK, 500), a5)
        self.assertEqual(per_box(rc, TUCK, 5000), a50)

    def test_flexo_and_screen(self):
        rc = kaveri()
        a = per_box(rc, RSC, 300)
        rc["printing"]["flexo_min_sheets"] = 2000
        self.assertGreater(per_box(rc, RSC, 300), a)
        sc = {**TUCK, "print_method": "screen", "print_colours": 2, "finish": "none"}
        rc = kaveri(); rc["capability"]["print_methods_by_type"]["carton"] = ["offset", "screen"]
        rc["capability"]["print_methods"] = sorted(set(rc["capability"]["print_methods"]) | {"screen"})
        a = per_box(rc, sc, 300)
        rc["printing"]["screen_card_min_sheets"] = 1000
        self.assertGreater(per_box(rc, sc, 300), a)

    def test_rigid_uses_its_own_else_mono_cartons(self):
        rc = kaveri()
        a = per_box(rc, BOOK, 200)
        rc["printing"]["offset_min_sheets"] = 1000
        b = per_box(rc, BOOK, 200)
        self.assertGreater(b, a)                                        # blank: Mono carton's, shown grey
        rc["rigid"].setdefault("print", {})["offset_min_sheets"] = 3000
        self.assertGreater(per_box(rc, BOOK, 200), b)

    def test_blank_changes_nothing(self):
        raw = dict(catalog.DEMO_MAKERS)["MK-KAVERI"]
        full = pricing.full_rate_card(raw)
        for paths in self.PATHS.values():
            for p in paths:
                self.assertIsNone(get(full, p), p)


class OneRuleForEveryOverlay(unittest.TestCase):                # 8.4
    def test_every_overlay_has_its_type_rows_with_ranges(self):
        leaves = {l["path"]: l for l in quote_tree.leaves(quote_tree.TREE) if l.get("path")}
        for p, base in (("commercial.margin_by_qty", "commercial.margin_pct"), ("carton.margin_by_qty", "carton.margin_pct"),
                        ("rigid.margin_by_qty", "rigid.margin_pct"), ("materials.wastage.cost_by_qty", "materials.wastage.cost_pct"),
                        ("carton.wastage.cost_by_qty", "carton.wastage.cost_pct"), ("rigid.wastage.cost_by_qty", "rigid.wastage.cost_pct")):
            self.assertTrue(leaves[p]["qty"], p)
            self.assertEqual(leaves[p]["base"], base, p)

    def test_a_blank_type_row_keeps_the_shared_ladder(self):
        rc = kaveri()
        rc["commercial"].update(margin_pct=30, margin_by_qty=[{"min_qty": 1, "margin_pct": 30}, {"min_qty": 1000, "margin_pct": 22},
                                                              {"min_qty": 5000, "margin_pct": 15}])
        rc["rigid"]["margin_pct"] = None
        rc["carton"]["margin_pct"] = None
        for spec in (BOOK, TUCK):
            m = [pricing.margin_for_type(rc, pricing.norm_spec({**spec, "quantity": q}, rc), q) for q in (300, 1000, 5000)]
            self.assertEqual(m, [30, 22, 15], spec["design"])

    def test_a_type_row_takes_its_own_ranges(self):
        rc = kaveri()
        rc["rigid"].update(margin_pct=30, margin_by_qty=[{"min_qty": 1, "margin_pct": 30}, {"min_qty": 5000, "margin_pct": 15}])
        rc["carton"].update(margin_pct=18)                                  # Kaveri's shared margin is 12
        s_r, s_c = pricing.norm_spec(BOOK, rc), pricing.norm_spec(TUCK, rc)
        self.assertEqual([pricing.margin_for_type(rc, s_r, q) for q in (300, 5000)], [30, 15])
        self.assertEqual([pricing.margin_for_type(rc, s_c, q) for q in (300, 5000)], [18, 18])     # one % alone: flat, as today
        a = per_box(kaveri(), TUCK)
        self.assertNotEqual(per_box(rc, TUCK), a)                      # Mono carton's own margin prices

    def test_carton_wastage_keeps_ranges(self):
        rc = kaveri()
        rc["materials"]["wastage"].update(mode="cost", cost_pct=5, cost_by_qty=[])
        rc["carton"]["wastage"] = {"cost_pct": 10, "cost_by_qty": [{"min_qty": 1, "pct": 10}, {"min_qty": 5000, "pct": 2}]}
        flat = copy.deepcopy(rc); flat["carton"]["wastage"] = {"cost_pct": 10}
        self.assertLess(per_box(rc, TUCK, 5000), per_box(flat, TUCK, 5000))
        self.assertEqual(per_box(rc, TUCK, 1000), per_box(flat, TUCK, 1000))

    def setUp(self):
        self._cal = pricing.CALIBRATION_ON
        pricing.CALIBRATION_ON = True                 # other test files switch it; each sets and restores it

    def tearDown(self):
        pricing.CALIBRATION_ON = self._cal

    def test_calibration_is_per_type(self):
        rc = kaveri()
        a = {k: per_box(rc, s) for k, s in (("rigid", BOOK), ("carton", TUCK), ("corrugated", RSC))}
        rc["calibration"]["by_type"] = {"rigid": 1.15}
        self.assertAlmostEqual(per_box(rc, BOOK) / a["rigid"], 1.15, delta=0.01)
        self.assertEqual(per_box(rc, TUCK), a["carton"])
        self.assertEqual(per_box(rc, RSC), a["corrugated"])
        rc["calibration"]["factor"] = 1.1                               # a saved single factor: every type not calibrated on its own
        self.assertAlmostEqual(per_box(rc, TUCK) / a["carton"], 1.1, delta=0.01)
        self.assertAlmostEqual(per_box(rc, BOOK) / a["rigid"], 1.15, delta=0.01)

    def test_calibrating_saves_the_spec_types_factor(self):
        import server
        self.assertIn('setdefault("by_type", {})[pricing.box_type', Path(server.__file__).read_text())

    def test_the_page_says_which_type_a_calibration_sets(self):
        self.assertIn("calibrates ${", JS)

    def test_minimum_job_value_per_type(self):
        where = {f[0]: s["id"] for s in catalog.RATE_SECTIONS for f in s["fields"]}
        self.assertEqual(where["carton.min_job_value"], where["making.min_job_value"])
        self.assertEqual(where["rigid.min_job_value"], where["making.min_job_value"])
        rc = kaveri()
        rc["making"]["min_job_value"] = 0
        a = per_box(rc, BOOK, 100)
        rc["rigid"]["min_job_value"] = 50000
        self.assertEqual(per_box(rc, BOOK, 100), a)                         # 17 Dec (user): a minimum job value is never added to the price
        self.assertEqual(per_box(rc, TUCK, 100), per_box({**rc, "rigid": {**rc["rigid"], "min_job_value": None}}, TUCK, 100))

    def test_blank_type_rows_show_what_they_use(self):
        bm = JS[JS.index("function blankMeans("):]
        bm = bm[:bm.index("\n}\n")]
        for p in ("carton.margin_pct", "rigid.margin_pct", "rigid.wastage.cost_pct", "carton.min_job_value", "rigid.min_job_value"):
            self.assertIn(p, bm, p)

    def test_saved_cards_are_unchanged(self):
        raw = dict(catalog.DEMO_MAKERS)["MK-KAVERI"]
        full = pricing.full_rate_card(raw)
        self.assertEqual(full["calibration"].get("by_type") or {}, {})
        self.assertIsNone(full["carton"].get("margin_pct"))


if __name__ == "__main__":
    unittest.main()
