"""The Quotation panels follow research/factory-feedback/PANEL_MATRIX.md (approved 15 Dec 2026). Any difference fails here.

Patterns (R2): list and table = a group (table: drawn as one rate table, maker.js SHEET_NODES); qf = a Quick/Full tick; pointer = a node
another tab owns. Order (R1) is shop-floor order; a node another tab owns sits where maker.js ALSO_AFTER puts it."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import quote_tree  # noqa: E402

JS = (Path(__file__).resolve().parents[2] / "web" / "maker" / "maker.js").read_text()

MATRIX = {
    "corrugated": [("board", "list"), ("conversion", "qf"), ("printing", "table"), ("corr_finish", "table"), ("corr_effects", "table"),
                   ("punching", "qf"), ("carton_window", "pointer"), ("corr_inserts", "table"), ("corr_packing", "qf")],
    "carton": [("carton_board", "list"), ("carton_print", "table"), ("carton_finish", "table"), ("carton_effects", "table"), ("carton_flute_paste", "qf"), ("carton_die", "qf"),
               ("carton_window", "qf"), ("carton_glue", "qf"), ("carton_inserts", "table"), ("carton_packing", "qf")],
    "rigid": [("rigid_board", "list"), ("rigid_wrap", "list"), ("rigid_print", "table"), ("rigid_finish", "table"), ("rigid_effects", "table"),
              ("rigid_cut", "qf"), ("rigid_making", "qf"), ("rigid_lining", "list"), ("rigid_closures", "qf"), ("rigid_inserts", "table"),
              ("rigid_packing", "qf")],
    "common": [("wastage_all", "overlay"), ("profit_terms", "overlay"), ("delivery", "overlay")],
}
COMPONENT = {   # the same component on every tab has the same pattern (R6)
    "Printing": ["printing", "carton_print", "rigid_print"], "Surface finish": ["corr_finish", "carton_finish", "rigid_finish"],
    "Effects": ["corr_effects", "carton_effects", "rigid_effects"], "Inserts": ["corr_inserts", "carton_inserts", "rigid_inserts"],
    "Packing": ["corr_packing", "carton_packing", "rigid_packing"], "Board": ["board", "carton_board", "rigid_board"],
    "Cutting": ["punching", "carton_die", "rigid_cut"],
}
SET_ONCE = ["geometry.sheet_trim_mm", "geometry.sheet_gap_mm", "geometry.glue_flap_mm", "geometry.max_ups", "geometry.blank_allowance_by_ply",
            "capability.split_big_boxes", "rigid.board_sheet_mm", "rigid.turn_in_mm", "rigid.lid_clear_mm", "rigid.wrap_printed",
            "carton.layout.trim_mm", "carton.folder_gluer.min_mm", "rigid.machine.min_mm"]
HOT_FOIL = {"corr_effects": "hot_foil", "carton_effects": "carton_foil", "rigid_effects": "rigid_foil"}


def js_dict_keys(name):
    m = re.search(r"const " + name + r" = \{(.*?)\n\};", JS, re.S)
    return set(re.findall(r"^\s+(\w+):", m.group(1), re.M)) if m else set()


def also_after():
    m = re.search(r"const ALSO_AFTER = (\{.*?\});", JS)
    out = {}
    for tab, body in re.findall(r"(\w+): \{([^}]*)\}", m.group(1)):
        out[tab] = dict(re.findall(r"(\w+): '(\w+)'", body))
    return out


def pattern(n, tab):
    if n["tab"] != tab:
        return "pointer"
    if n["tab"] == "common":
        return "overlay"
    if n["kind"] == "tick":
        return "qf"
    return "table" if n["id"] in SHEETS else "list"


SHEETS = js_dict_keys("SHEET_NODES")
NODES = {n["id"]: n for n in quote_tree.TREE}


class Matrix(unittest.TestCase):
    def tab_order(self, tab):
        own = [n["id"] for n in quote_tree.TREE if n["tab"] == tab and not n.get("hidden")]
        after = also_after().get(tab, {})
        for n in quote_tree.TREE:
            if tab in (n.get("also") or []) and n["id"] in after:
                own.insert(own.index(after[n["id"]]) + 1, n["id"])
        return own

    def test_each_tab_reads_as_the_matrix(self):
        for tab, rows in MATRIX.items():
            want = [r[0] for r in rows if not (tab == "common" and NODES[r[0]].get("hidden"))]
            self.assertEqual(self.tab_order(tab), want, tab)

    def test_each_card_has_its_pattern(self):
        for tab, rows in MATRIX.items():
            for nid, pat in rows:
                self.assertEqual(pattern(NODES[nid], tab), pat, f"{tab}: {nid}")

    def test_the_same_component_has_the_same_pattern_everywhere(self):
        for comp, ids in COMPONENT.items():
            pats = {pattern(NODES[i], NODES[i]["tab"]) for i in ids}
            self.assertEqual(len(pats), 1, f"{comp}: {pats}")

    def test_hot_foil_is_the_one_row_tick_on_effects(self):
        for eff, foil in HOT_FOIL.items():
            ticks = [c["id"] for c in NODES[eff]["children"] if c.get("kind") == "tick"]
            self.assertEqual(ticks, [foil], eff)

    def test_tables_have_no_quick_full(self):
        for tab, rows in MATRIX.items():
            for nid, pat in rows:
                if pat == "table":
                    inner = [c["id"] for c in quote_tree.nodes([NODES[nid]]) if c["kind"] == "tick"]
                    self.assertTrue(set(inner) <= set(HOT_FOIL.values()), f"{nid}: {inner}")

    def test_every_input_is_asked_once(self):
        paths = [l["path"] for l in quote_tree.leaves(quote_tree.TREE) if l.get("path")]
        self.assertEqual(sorted({p for p in paths if paths.count(p) > 1}), [])

    def test_the_shared_band_holds_overlays_only(self):
        self.assertEqual([n["id"] for n in quote_tree.TREE if n["tab"] == "common"], [r[0] for r in MATRIX["common"]])

    def test_cutting_has_the_same_groups_on_every_tab(self):        # R6 inside a card: the same groups, in the same order
        titles = lambda nid: [c["title"] for c in NODES[nid]["detail"] if c.get("kind") == "group"]      # noqa: E731
        self.assertEqual(titles("punching"), ["Flat die", "Rotary die", "Digital cutting"])
        self.assertEqual(titles("carton_die"), titles("punching"))

    def test_cutting_methods_are_drawn_the_same_way(self):       # R6 inside a group: a machine table, one row a method, on both tabs
        def drawn(g):
            if g["id"] in SHEETS:
                return "machine table"
            kids = g["children"]
            if kids and all(c.get("ops") for c in kids):
                return "machine table"                  # operations rows draw as maker.js opSheet
            return "rows" if not any(c.get("kind") == "tick" for c in kids) else "rows + tick"
        corr = {c["title"]: c for c in NODES["punching"]["detail"] if c.get("kind") == "group"}
        cart = {c["title"]: c for c in NODES["carton_die"]["detail"] if c.get("kind") == "group"}
        for title in corr:
            self.assertEqual((drawn(corr[title]), drawn(cart[title])), ("machine table", "machine table"), title)

    def test_cutting_rows_are_named_from_the_one_machine_list(self):     # both tabs name a method the same way
        self.assertIn("label: opName(CUT_OP[n.id])", JS)
        self.assertEqual(set(re.search(r"const CUT_OP = \{([^}]*)\}", JS).group(1).replace("'", "").replace(" ", "").split(",")),
                         {"carton_flat:die_cut", "carton_rotary:rotary_die", "carton_digital_cut:digital_cut"})

    def test_each_cutting_method_shows_only_when_ticked(self):     # the Factory ticks are what the page shows and the engine prices
        import catalog
        import pricing
        groups = {c["id"]: c for c in NODES["carton_die"]["detail"] if c.get("kind") == "group"}
        die = next(l for l in NODES["carton_die"]["summary"] if l.get("path") == "carton.die_cut.simple_die")
        for ticked, want in ((None, {"carton_flat"}), ([], set()), (["rotary"], {"carton_rotary"}), (["digital"], {"carton_digital_cut"}),
                             (["flat", "digital"], {"carton_flat", "carton_digital_cut"}), (["flat", "rotary", "digital"], set(groups))):
            rc = {"capability": {"materials": ["carton"], "carton_backings": ["card"]}, "carton": {"cut_methods": ticked}}
            form = pricing.card_for_form(rc)              # what the page edits: never answered = the methods it prices (flat die here)
            self.assertEqual({gid for gid, g in groups.items() if catalog.shown(g["when"], form)}, want, ticked)
            self.assertEqual(catalog.shown(die["when"], form), bool(want - {"carton_digital_cut"}), ticked)      # digital cutting needs no die
        tuck = {"design": "TUCK", "material": "carton", "backing": "card", "inner_dims": [60, 60, 150], "quantity": 5000}
        self.assertNotIn("No cutting method for mono cartons", pricing.quote(tuck, {**rc, "carton": {"cut_methods": []}})["cannot"])   # 17 Dec (F8): none ticked = a flat die assumed
        self.assertEqual(pricing.machines_assumed(pricing.full_rate_card({**rc, "carton": {"cut_methods": []}})), ["carton"])

    def test_a_corrugated_cutting_group_follows_its_machine(self):
        import catalog
        import pricing
        g = next(c for c in NODES["punching"]["detail"] if c.get("id") == "die_flat")
        on = pricing.full_rate_card({})
        off = pricing.full_rate_card({"operations": {"die_cut": {"offered": False}}})
        self.assertTrue(catalog.shown(g["when"], on, {"die_cut"}))
        self.assertFalse(catalog.shown(g["when"], off, {"die_cut"}))

    def test_no_set_once_setting_in_quotation(self):
        paths = {l["path"] for l in quote_tree.leaves(quote_tree.TREE) if l.get("path")}
        self.assertEqual(sorted(paths & set(SET_ONCE)), [])


if __name__ == "__main__":
    unittest.main()


# ---------------------------------------------------------------- Factory & capability (FACTORY_MATRIX.md, approved 15 Dec 2026)
import copy  # noqa: E402

import catalog  # noqa: E402
import pricing  # noqa: E402

FACTORY = {   # F3: the same cards, in the same order, on every tab (a card a type doesn't have is left out)
    "corrugated": ["designs", "corr_printing", "corr_finishes", "machines_corrugated", "corr_stock", "geometry", "corr_addons"],
    "carton": ["designs_carton", "carton_printing", "carton_finishes", "machines_carton", "carton_stock", "carton_line", "carton_addons"],
    "rigid": ["designs_rigid", "rigid_printing", "rigid_finishes", "rigid_make", "rigid_stock", "rigid_sheets", "rigid_addons"],
}
CARD_KIND = ["Designs", "Printing", "Finishes and effects", "Machines you run", "What you stock", "Sheets and settings", "Inserts and add-ons"]
SPLIT = {"carton.boards", "rigid.boards"}       # 16 Dec (FACTORY_FIRST F7): rigid.boards too          # D2: what you stock in Factory, its prices in Quotation (two renderers, one key)


def fsecs(view="factory"):
    return [s for s in catalog.RATE_SECTIONS if s["view"] == view]


class FactoryMatrix(unittest.TestCase):
    def test_each_tab_reads_the_same_cards_in_order(self):
        for tab, ids in FACTORY.items():
            self.assertEqual([s["id"] for s in fsecs() if s.get("tab") == tab], ids, tab)
            titles = [next(s for s in fsecs() if s["id"] == i)["title"] for i in ids]
            self.assertEqual([t if not t.endswith("designs you make") else "Designs" for t in
                              [x if "designs you make" not in x.lower() else "Designs" for x in titles]], CARD_KIND, tab)

    def test_the_shared_band_holds_no_box_type_fact(self):
        self.assertEqual([s["id"] for s in fsecs() if s.get("tab") == "common"], ["minimum_order"])

    def test_every_fact_is_asked_once(self):
        fac = [f[0] for s in fsecs() for f in s["fields"]]
        self.assertEqual(sorted({p for p in fac if fac.count(p) > 1}), [])
        quote_paths = {l["path"] for l in quote_tree.leaves(quote_tree.TREE) if l.get("path")} | {f[0] for s in fsecs("quote") for f in s["fields"]}
        self.assertEqual(sorted((set(fac) & quote_paths) - SPLIT), [])

    def test_a_machines_limit_sits_with_its_machine(self):
        where = {f[0]: s["id"] for s in fsecs() for f in s["fields"]}
        self.assertEqual(where["capability.diecut_max_mm"], "machines_corrugated")
        self.assertEqual((where["carton.folder_gluer.min_mm"], where["carton.folder_gluer.max_mm"]), ("machines_carton", "machines_carton"))
        self.assertEqual((where["rigid.machine.min_mm"], where["rigid.machine.max_mm"]), ("rigid_make", "rigid_make"))

    def test_every_machine_tick_changes_a_price_or_a_refusal(self):     # F5: no dead machine ticks
        kav = copy.deepcopy(pricing.card_for_form(dict(catalog.DEMO_MAKERS)["MK-KAVERI"]))
        kav["operations"]["window_patch"]["offered"] = True
        kav["carton"]["hand_glue_per_box"] = 0.01
        tuck = {"design": "TUCK", "material": "carton", "backing": "card", "inner_dims": [60, 60, 150], "quantity": 5000, "print_method": "none"}
        crash = {**tuck, "design": "0713"}
        window = {**tuck, "features": ["window"]}
        rsc = {"design": "0201", "material": "corrugated", "inner_dims": [300, 200, 150], "quantity": 1000, "print_method": "none"}
        mailer = {"design": "0427", "material": "corrugated", "inner_dims": [250, 180, 80], "quantity": 1000, "print_method": "none"}
        lid = {"design": "R-LID", "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art", "print_method": "none", "quantity": 1000}

        def outcome(card, spec):
            q = pricing.quote(spec, card)
            return (q["can_make"], q["selected"]["per_box"] if q["can_make"] else tuple(q["cannot"]), q["selected"]["rigid"]["make"] if q["can_make"] and "rigid" in q["selected"] else None)

        def set_(card, path, v):
            c = card
            for k in path.split(".")[:-1]:
                c = c.setdefault(k, {})
            c[path.split(".")[-1]] = v

        cases = [   # (path, on, off, spec)
            ("carton.cut_methods", ["flat"], ["digital"], tuck), ("carton.strip_offered", True, False, window),
            ("operations.window_patch.offered", True, False, window), ("carton.folder_gluer.crash_lock", True, False, crash),
            ("carton.hand_paste", True, False, tuck), ("carton.folder_gluer.offered", True, False, crash),
            ("carton.folder_gluer.corner_gluing", True, False, {**tuck, "design": "0730", "inner_dims": [80, 80, 80]}),
            ("operations.slot_crease.offered", True, False, rsc),
            ("operations.die_cut.offered", True, False, mailer), ("operations.side_glue.offered", True, False, rsc),
            ("capability.rigid.make", "hand", "machine", lid),
        ]
        for path, on, off, spec in cases:
            a, b = copy.deepcopy(kav), copy.deepcopy(kav)
            set_(a, path, on); set_(b, path, off)
            self.assertNotEqual(outcome(a, spec), outcome(b, spec), path)
        self.assertEqual({m["tick"]["path"] for m in catalog.MACHINES["carton"]} - {c[0] for c in cases}, set())   # every carton machine is in the cases

    def test_machines_you_run_is_the_same_card_on_every_tab(self):     # one list a type (catalog.MACHINES), one renderer (maker.js machineCards)
        secs = {s["tab"]: s for s in fsecs() if s["title"] == "Machines you run"}
        self.assertEqual({t_: s.get("machines") for t_, s in secs.items()}, {"corrugated": "corrugated", "carton": "carton", "rigid": "rigid"})
        self.assertIn("machineCards(sec.machines, sec.id)];", JS)          # returned as [intro, body], as every section body
        for typ, ms in catalog.MACHINES.items():
            for m in ms:
                self.assertTrue(m["label"] and m["what"] and m["used_for"], (typ, m["key"]))
                self.assertIn(m["tick"]["path"], {f[0] for s in fsecs() for f in s["fields"]} | {f"operations.{m['key']}.offered"}, (typ, m["key"]))
                for p in m["limits"]:                                   # a machine's limits are asked on its card, from its own section
                    self.assertIn(p, {f[0] for f in secs[typ]["fields"]}, (typ, p))
        drawn = {m["tick"]["path"] for ms in catalog.MACHINES.values() for m in ms} | {p for ms in catalog.MACHINES.values() for m in ms for p in m["limits"]}
        for typ, s in secs.items():                                     # nothing in a Machines section is drawn outside the cards
            self.assertEqual({f[0] for f in s["fields"]} - drawn, set(), typ)


class PrintingRowsAreShownWhereTheyPrice(unittest.TestCase):
    """15 Dec: every printing rate that moves a box type's price is on that type's tab, as its own row or as the grey "uses X" of a blank
    own row (FALLBACK). Found the offset plate unit and second pass priced on Corrugated and Rigid but asked only on Mono carton."""
    FALLBACK = {   # a type's own row -> the rate a blank one uses (shown as "uses X")
        "printing.board_offset_setup": "printing.offset_makeready", "printing.board_offset_per_1000": "printing.offset_per_1000",
        "printing.board_offset_plate": "printing.offset_plate", "printing.board_offset_extra_pass": "printing.offset_extra_pass",
        "printing.board_offset_pantone_setup": "printing.pantone_setup",
        "printing.board_offset_setup_extra": "printing.offset_makeready_extra",       # 16 Dec (MAKEREADY_EXTRA_COLOUR_MATRIX E2)
    }
    SPECS = {
        "corrugated": {"design": "0427", "material": "corrugated", "inner_dims": [250, 180, 80], "quantity": 1000, "print_method": "offset", "print_colours": 6,
                       "coverage": "full", "pantone": True},
        "carton": {"design": "TUCK", "material": "carton", "backing": "card", "inner_dims": [60, 60, 150], "quantity": 5000, "print_method": "offset",
                   "print_colours": 6, "coverage": "full", "pantone": True, "finish": "varnish"},
        "rigid": {"design": "R-LID", "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art", "print_method": "offset",
                  "print_colours": 6, "coverage": "full", "pantone": True, "finish": "varnish", "quantity": 1000},
    }

    def card(self):
        rc = copy.deepcopy(pricing.card_for_form(dict(catalog.DEMO_MAKERS)["MK-KAVERI"]))
        rc["capability"].update(offset_on_board=True, max_colours=8, press_units=4, finishes=["none", "varnish", "matte_lam"])
        for t_ in ("corrugated", "carton", "rigid"):
            rc["capability"]["finishes_by_type"][t_] = ["none", "varnish", "matte_lam"]
        rc["rigid"]["max_colours"] = 8
        for k in ("board_offset_setup", "board_offset_per_1000", "board_offset_plate", "board_offset_extra_pass"):
            rc["printing"][k] = None                     # blank own rows: their fallback must be shown
        return rc

    def tab_paths(self, tab):
        out = set()
        for n in quote_tree.TREE:
            if n["tab"] == tab or tab in (n.get("also") or []):
                for l in quote_tree._leaves(n):
                    if l.get("path"):
                        out.add(l["path"])
        own = set(out)
        out |= {self.FALLBACK[p] for p in own if p in self.FALLBACK}
        if tab == "rigid":                               # a blank rigid.print row shows the shared rate it uses
            out |= {"printing." + p.split(".", 2)[2] for p in own if p.startswith("rigid.print.")}
        return out

    def test_every_printing_rate_that_prices_a_type_is_on_its_tab(self):
        base = self.card()
        for tab, spec in self.SPECS.items():
            ref = pricing.quote(spec, base)
            self.assertTrue(ref["can_make"], (tab, ref.get("cannot")))
            drawn = self.tab_paths(tab)
            for k, v in base["printing"].items():
                if isinstance(v, dict) or isinstance(v, list) or k.startswith("_"):
                    continue
                c = copy.deepcopy(base)
                c["printing"][k] = ("m2" if v != "m2" else "plate") if k.endswith("_unit") else (not v if isinstance(v, bool) else (v or 0) * 2 + 77)
                q = pricing.quote(spec, c)
                moved = (q["can_make"], q["selected"]["landed_per_box"] if q["can_make"] else None) != (True, ref["selected"]["landed_per_box"])
                if moved:
                    self.assertIn(f"printing.{k}", drawn, f"{tab}: printing.{k} moves its price but is not on its tab")


def visible_paths(card):
    """Every Quotation path this card shows: the tree's leaves whose own condition and every parent's condition hold (shared helper)."""
    full = pricing.card_for_form(card)
    need = catalog.implied_ops(full)
    out = set()

    def walk(n, ok):
        if not n.get("kind"):
            if ok and n.get("path") and (not n.get("when") or catalog.shown(n["when"], full, need)):
                out.add(n["path"])
            return
        ok = ok and not n.get("hidden") and (not n.get("when") or catalog.shown(n["when"], full, need))
        for c in (n.get("children") or []) + (n.get("summary") or []) + (n.get("detail") or []):
            walk(c, ok)
    for n in catalog.QUOTE_TREE:
        walk(n, True)
    return out


class MachineRatesFollowTheirTick(unittest.TestCase):
    """15 Dec: a machine unticked in Factory → Machines you run takes its Quotation rates off the page (found: the folder-gluer's rates
    stayed in Mono carton → Gluing after it was unticked). Each machine in catalog.MACHINES names its rates."""

    def visible(self, card):
        return visible_paths(card)

    def set_machine(self, card, m, on):
        tk = m["tick"]
        c = card
        ks = tk["path"].split(".")
        for k in ks[:-1]:
            c = c.setdefault(k, {})
        if "member" in tk:
            cur = set(c.get(ks[-1]) or [])
            (cur.add if on else cur.discard)(tk["member"])
            c[ks[-1]] = sorted(cur) or ["digital" if tk["member"] != "digital" else "flat"]      # keep one cutter
        elif "make" in tk:
            c[ks[-1]] = tk["make"] if on else ("machine" if tk["make"] == "hand" else "hand")
        else:
            c[ks[-1]] = on

    def test_unticking_a_machine_hides_its_rates(self):
        base = pricing.card_for_form(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        base["carton"]["hand_paste"] = True
        for typ in ("carton", "rigid"):
            for m in catalog.MACHINES[typ]:
                if not m["rates"]:
                    continue
                on, off = copy.deepcopy(base), copy.deepcopy(base)
                self.set_machine(on, m, True)
                self.set_machine(off, m, False)
                if m["key"] == "crash_lock":
                    on["carton"]["folder_gluer"]["offered"] = True
                self.assertEqual(set(m["rates"]) - self.visible(on), set(), f"{m['key']} ticked: its rates should show")
                self.assertEqual(set(m["rates"]) & self.visible(off), set(), f"{m['key']} unticked: its rates should not show")


class RigidStockAndOptions(unittest.TestCase):
    """15 Dec (BUILD_RIGID_R1_R5.md): what a rigid factory stocks or offers is ticked in Factory, its prices are in Quotation.
    R1 kappa board, R2 inside linings (below), R3 bought-printed wraps, R4 die-cutters for a rigid-only factory, R5 one Sheets and settings."""
    LID = {"design": "R-LID", "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art", "print_method": "none",
           "quantity": 1000}

    def kaveri(self):
        return copy.deepcopy(pricing.card_for_form(dict(catalog.DEMO_MAKERS)["MK-KAVERI"]))

    # ---- R1: kappa board
    def test_r1_a_kappa_thickness_unticked_in_factory_is_not_offered(self):
        rc = self.kaveri()
        self.assertEqual(set(pricing.kappa_offered(rc)), {"1.5", "2.0", "2.5"})          # priced under Quotation → Board
        rc["rigid"]["boards"] = [b for b in rc["rigid"]["boards"] if not (b["kind"] == "kappa" and b["mm"] == 2.0)]   # 16 Dec: its row removed
        self.assertEqual(pricing.kappa_offered(rc), ["1.5", "2.5"])
        q = pricing.quote({**self.LID, "board_kind": "kappa", "greyboard_mm": 2.0}, rc)
        self.assertFalse(q["can_make"])
        self.assertIn("Does not stock 2 mm kappa board", q["cannot"])
        self.assertTrue(pricing.quote({**self.LID, "board_kind": "kappa", "greyboard_mm": 2.5}, rc)["can_make"])

    def test_r1_a_ticked_thickness_with_no_price_is_not_offered(self):
        rc = self.kaveri()
        rc["capability"]["rigid"]["kappa"] = ["1.5", "2.0", "2.5", "3.0"]                # 3 mm ticked, never priced
        self.assertEqual(pricing.kappa_offered(rc), ["1.5", "2.0", "2.5"])

    def test_r1_the_form_writes_out_what_is_priced_today(self):
        rc = dict(catalog.DEMO_MAKERS)["MK-KAVERI"]
        self.assertIsNone((rc.get("capability") or {}).get("rigid", {}).get("kappa"))     # a saved card never answered it
        form = pricing.card_for_form(rc)
        self.assertEqual(form["capability"]["rigid"]["kappa"], pricing.kappa_offered(pricing.full_rate_card(rc)))
        self.assertEqual(pricing.kappa_offered(form), pricing.kappa_offered(pricing.full_rate_card(rc)))      # a save keeps the offer

    def test_r1_kappa_is_ticked_in_factory_and_only_priced_in_quotation(self):       # 16 Dec (RIGID_BOARDS_MATRIX): the rows are the stock
        where = {f[0]: (s["id"], f[2]) for s in fsecs() + fsecs("quote") for f in s["fields"]}
        self.assertNotIn("capability.rigid.kappa", where)
        f = {(s["view"], f[0]): f[2] for s in fsecs() + fsecs("quote") for f in s["fields"]}
        self.assertEqual(f[("factory", "rigid.boards")], "table:rigid_boards")          # 16 Dec (FACTORY_FIRST F7): the rows in Factory
        self.assertEqual(f[("quote", "rigid.boards")], "table:rigid_board_prices")      # the ₹/kg in Quotation

    # ---- R2: inside linings
    BOOK = {"design": "R-BOOK", "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art", "closure": "magnet",
            "print_method": "none", "quantity": 1000}

    def test_r2_gold_unticked_in_factory_is_not_offered_and_its_rate_leaves_quotation(self):
        rc = self.kaveri()
        self.assertEqual(rc["capability"]["rigid"]["linings"], ["paper", "gold"])            # written out from what is priced today
        self.assertTrue(pricing.quote({**self.BOOK, "inside_wrap": "gold"}, rc)["can_make"])
        self.assertIn("rigid.inside.gold_per_m2", visible_paths(rc))
        rc["capability"]["rigid"]["linings"] = ["paper"]
        q = pricing.quote({**self.BOOK, "inside_wrap": "gold"}, rc)
        self.assertFalse(q["can_make"])
        self.assertIn("Does not offer a gold inside lining", q["cannot"])
        self.assertTrue(pricing.quote({**self.BOOK, "inside_wrap": "paper"}, rc)["can_make"])
        self.assertNotIn("rigid.inside.gold_per_m2", visible_paths(rc))
        self.assertIn("rigid.inside.paper_per_m2", visible_paths(rc))

    def test_r2_no_inside_lining_ticked_refuses_a_lined_box_and_hides_the_lining_rates(self):
        rc = self.kaveri()
        rc["capability"]["rigid"]["linings"] = []
        q = pricing.quote({**self.BOOK, "inside_wrap": "paper"}, rc)
        self.assertIn("Does not line boxes inside", q["cannot"])
        shown = visible_paths(rc)
        self.assertEqual({"rigid.inside.paper_per_m2", "rigid.inside.gold_per_m2", "rigid.inside.fit_per_shell"} & shown, set())
        self.assertIn("rigid.extras.liner_per_m2", shown)                                      # the book-box cover liner is not an inside lining

    def test_r2_a_card_that_never_answered_keeps_today_offer(self):
        rc = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        self.assertIsNone(((rc.get("capability") or {}).get("rigid") or {}).get("linings"))
        full = pricing.full_rate_card(rc)
        self.assertEqual(pricing.card_for_form(rc)["capability"]["rigid"]["linings"], pricing.rigid_inside_offered(full))
        rc["rigid"]["inside"]["gold_per_m2"] = None
        self.assertEqual(pricing.card_for_form(rc)["capability"]["rigid"]["linings"], ["paper"])

    def test_r2_gold_ticked_with_no_rate_is_needed_before_publishing(self):
        raw = {"capability": {"materials": ["rigid"], "rigid": {"linings": ["paper", "gold"]}}}
        self.assertIn("rigid.inside.gold_per_m2", [p for p, _ in catalog.onboarding_needed(raw)])
        raw["rigid"] = {"inside": {"gold_per_m2": 45}}
        self.assertNotIn("rigid.inside.gold_per_m2", [p for p, _ in catalog.onboarding_needed(raw)])
        raw["rigid"] = {"inside": {"gold_per_m2": None}}
        raw["capability"]["rigid"]["linings"] = ["paper"]
        self.assertNotIn("rigid.inside.gold_per_m2", [p for p, _ in catalog.onboarding_needed(raw)])

    def test_r2_linings_are_ticked_in_factory(self):
        where = {f[0]: (s["id"], f[2]) for s in fsecs() for f in s["fields"]}
        self.assertEqual(where["capability.rigid.linings"], ("rigid_addons", "multi:rigid_lining"))
        self.assertEqual(set(catalog.CHOICES["rigid_lining"]), {"paper", "gold"})

    # ---- R3: bought-printed wraps
    PRINT_ROWS = lambda self, shown: {p for p in shown if p.startswith("rigid.print.") or p in ("rigid.minimums.offset", "rigid.minimums.screen_card")}   # noqa: E731
    PRINTED = {"design": "R-LID", "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art", "print_method": "offset",
               "print_colours": 4, "quantity": 1000}

    def test_r3_bought_printed_wraps_take_the_printing_rates_off_the_page(self):
        rc = self.kaveri()
        self.assertIn("rigid.print.offset_per_1000", visible_paths(rc))
        self.assertTrue(self.PRINT_ROWS(visible_paths(rc)))
        rc["rigid"].update(wrap_printed="bought", printed_wrap_per_sheet=40)
        self.assertEqual(self.PRINT_ROWS(visible_paths(rc)), set())

    def test_r3_bought_with_no_sheet_price_still_prints_in_house_so_the_rows_stay(self):
        rc = self.kaveri()
        rc["rigid"].update(wrap_printed="bought", printed_wrap_per_sheet=None)
        self.assertIn("rigid.print.offset_per_1000", visible_paths(rc))          # the engine still uses them: not dead inputs

    def test_r3_the_hidden_rates_really_do_not_price_a_bought_printed_wrap(self):
        def price(card, run):
            c = copy.deepcopy(card)
            c["rigid"].setdefault("print", {})["offset_per_1000"] = run
            return pricing.quote(self.PRINTED, c)["selected"]["landed_per_box"]
        inhouse, bought = self.kaveri(), self.kaveri()
        bought["rigid"].update(wrap_printed="bought", printed_wrap_per_sheet=40)
        self.assertNotEqual(price(inhouse, 300), price(inhouse, 900))
        self.assertEqual(price(bought, 300), price(bought, 900))

    def test_r3_the_printed_sheet_price_is_needed_when_wraps_are_bought_printed(self):
        raw = {"capability": {"materials": ["rigid"]}, "rigid": {"wrap_printed": "bought"}}
        self.assertIn("rigid.printed_wrap_per_sheet", [p for p, _ in catalog.onboarding_needed(raw)])
        raw["rigid"]["printed_wrap_per_sheet"] = 40
        self.assertNotIn("rigid.printed_wrap_per_sheet", [p for p, _ in catalog.onboarding_needed(raw)])

    def test_r3_the_table_renderer_uses_the_same_condition_as_the_tree(self):
        # Rigid's Printing card is drawn by maker.js printTable, which has its own row conditions: they must match quote_tree's
        self.assertIn("rigid.wrap_printed!=bought|!rigid.printed_wrap_per_sheet", JS)
        self.assertEqual(quote_tree.RIGID_PRINTS_HERE, "rigid.wrap_printed!=bought|!rigid.printed_wrap_per_sheet")
        self.assertIn("CT + 'offset' + here", JS)
        self.assertIn("CT + 'digital' + here", JS)
        self.assertIn("CT + 'screen' + here", JS)

    def test_r3_the_card_stays_and_says_where_the_price_is(self):
        self.assertIn("Your wraps are bought printed", JS)
        self.assertEqual(catalog.shown("!rigid.printed_wrap_per_sheet", {"rigid": {"printed_wrap_per_sheet": None}}), True)      # the "is blank" token
        self.assertEqual(catalog.shown("!rigid.printed_wrap_per_sheet", {"rigid": {"printed_wrap_per_sheet": 40}}), False)

    # ---- R5: one "Sheets and settings" card for a rigid-only factory
    def home_cards(self, card, tab):
        """The Factory cards a tab draws once folded: sections whose home is the tab, minus those folded into another card (merge_into)."""
        full = pricing.card_for_form(card)
        secs = [s for s in fsecs() if catalog.section_home(s, full) == tab]
        return [s for s in secs if not (s.get("merge_into") or {}).get(tab)]

    def test_r5_a_rigid_only_factory_has_one_sheets_and_settings_card(self):
        rc = {"capability": {"materials": ["rigid"], "print_methods": ["offset"]}}
        titles = [s["title"] for s in self.home_cards(rc, "rigid")]
        self.assertEqual(titles.count("Sheets and settings"), 1, titles)
        self.assertEqual(len(titles), len(set(titles)), titles)

    def test_r5_a_factory_with_cartons_is_unchanged(self):
        kav = self.kaveri()
        for tab in ("carton", "rigid", "corrugated"):
            titles = [s["title"] for s in self.home_cards(kav, tab)]
            self.assertEqual(len(titles), len(set(titles)), (tab, titles))
        self.assertIn("carton_line", [s["id"] for s in self.home_cards(kav, "carton")])
        self.assertNotIn("carton_line", [s["id"] for s in self.home_cards(kav, "rigid")])

    def test_r5_a_folded_card_names_a_card_on_the_same_tab_and_the_page_folds_it(self):
        ids_by_tab = {}
        for s in fsecs():
            ids_by_tab.setdefault(s.get("tab"), set()).add(s["id"])
        found = 0
        for s in fsecs():
            for tab, target in (s.get("merge_into") or {}).items():
                found += 1
                self.assertIn(target, ids_by_tab[tab], (s["id"], tab, target))
        self.assertGreaterEqual(found, 1)
        self.assertIn("merge_into", JS)
