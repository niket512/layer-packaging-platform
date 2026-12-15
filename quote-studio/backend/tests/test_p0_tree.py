"""P0 (13 Dec): Quotation as a tree, as data. Every input Quotation takes today has exactly one place in it, the base
structure (three box types and the "for every box type" band) is intact, and nothing is drawn differently yet."""
import json, os, sys, unittest
os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import catalog, pricing, quote_tree

TREE = catalog.QUOTE_TREE
RETIRED = set(catalog.QUOTE_TREE_RETIRED)
# the wastage block is a special section, not a list of fields: its keys are inputs too
WASTAGE_KEYS = ["materials.wastage.setup_sheets", "materials.wastage.run_pct", "materials.wastage_pct", "materials.print_wastage_pct",
                "materials.finish_wastage_pct", "materials.lamination_wastage_pct", "materials.wastage.cost_pct", "materials.wastage.mode"]


def today():
    """Every input path Quotation shows today."""
    out = []
    for s in catalog.RATE_SECTIONS:
        if s["view"] != "quote":
            continue
        out += [f[0] for f in s["fields"]]
        for k in s.get("op_keys") or []:
            o = next(o for o in catalog.OPERATIONS if o["key"] == k)
            out += [f"operations.{k}.{f[0]}" for f in o["fields"]]
    return set(out) | set(WASTAGE_KEYS)


def placed():
    """path -> how many times the tree places it (a leaf, or a node's mode key)."""
    n = {}
    for leaf in quote_tree.leaves(TREE):
        n[leaf["path"]] = n.get(leaf["path"], 0) + 1
    for node in quote_tree.nodes(TREE):
        if node.get("mode"):
            n[node["mode"]["path"]] = n.get(node["mode"]["path"], 0) + 1
    return n


class Coverage(unittest.TestCase):
    def test_every_input_has_exactly_one_place(self):
        n = placed()
        missing = sorted(p for p in today() if p not in RETIRED and n.get(p, 0) == 0)
        twice = sorted(p for p, c in n.items() if c > 1)
        self.assertEqual(missing, [], "inputs Quotation takes today that the tree does not place")
        self.assertEqual(twice, [], "inputs placed more than once")

    def test_retired_inputs_have_no_place(self):
        n = placed()
        self.assertEqual(sorted(p for p in RETIRED if n.get(p)), [])

    def test_a_path_not_in_quotation_today_is_marked_new(self):
        t = today()
        for leaf in quote_tree.leaves(TREE):
            self.assertEqual(bool(leaf.get("new")), leaf["path"] not in t, leaf["path"])

    def test_the_count_we_report(self):
        self.assertEqual(len(today() - RETIRED), sum(1 for p in placed() if p in today()))


class Structure(unittest.TestCase):
    def test_the_three_box_types_and_the_band_are_all_there(self):
        tabs = {n["tab"] for n in TREE}
        self.assertEqual(tabs, {t for t, _ in catalog.QUOTE_TABS} | {"common"})
        for t in ("corrugated", "carton", "rigid", "common"):
            self.assertTrue([n for n in TREE if n["tab"] == t], t)

    def test_a_nested_node_stays_in_its_tab(self):
        def walk(n, tab):
            self.assertEqual(n["tab"], tab, n["id"])
            for c in (n["summary"] + n["detail"]) if n["kind"] == "tick" else n["children"]:
                if "kind" in c:
                    walk(c, tab)
        for n in TREE:
            walk(n, n["tab"])

    def test_node_ids_are_unique(self):
        ids = [n["id"] for n in quote_tree.nodes(TREE)]
        self.assertEqual(len(ids), len(set(ids)), [i for i in ids if ids.count(i) > 1])

    def test_a_tick_has_a_summary_or_a_note_and_a_detail(self):
        for n in quote_tree.nodes(TREE):
            if n["kind"] == "tick":
                self.assertTrue(n["summary"] or n["note"], n["id"])
                self.assertTrue(n["detail"], n["id"])
            else:
                self.assertTrue(n["children"], n["id"])

    def test_the_tree_nests_at_least_three_levels(self):
        def depth(n):
            kids = [c for c in ((n["summary"] + n["detail"]) if n["kind"] == "tick" else n["children"]) if "kind" in c]
            return 1 + max((depth(c) for c in kids), default=0)
        self.assertGreaterEqual(max(depth(n) for n in TREE), 3)

    def test_quantity_rows_are_numbers(self):
        for leaf in quote_tree.leaves(TREE):
            if leaf["qty"]:
                self.assertTrue(leaf["unit"] and not leaf["unit"].startswith("table:"), leaf["path"])

    def test_modes_point_at_existing_keys(self):
        want = {"making.conversion_mode": ({"constant", "pieces"}, "conversion_mode"),
                "materials.wastage.mode": ({"cost", "stage"}, None), "commercial.tooling": ({"separate", "spread"}, "tooling"),
                "carton.wastage.mode": ({None, "sheets"}, None),          # 15 Dec: the carton's wastage in sheets (blank = the shared %)
                "rigid.wastage.mode": ({None, "sheets"}, None)}           # 15 Dec (PANEL_MATRIX 8.2): the same for rigid boxes
        for n in quote_tree.nodes(TREE):
            if n.get("mode"):
                vals, choice = want[n["mode"]["path"]]
                self.assertEqual({n["mode"]["simple"], n["mode"]["detail"]}, vals, n["id"])
                if choice:
                    self.assertTrue(vals <= set(catalog.CHOICES[choice]), n["id"])

    def test_json_safe(self):
        json.dumps(TREE)

    def test_conditions_evaluate_on_every_demo_card(self):
        for _mid, d in catalog.DEMO_MAKERS:
            full = pricing.card_for_form(d)
            for n in quote_tree.nodes(TREE):
                if n.get("when"):
                    catalog.shown(n["when"], full)
            for leaf in quote_tree.leaves(TREE):
                if leaf.get("when"):
                    catalog.shown(leaf["when"], full)

    def test_today_s_sections_are_untouched(self):
        # P0 draws nothing differently: the form still reads RATE_SECTIONS, with the three tabs and the common band
        self.assertEqual({s.get("tab") for s in catalog.RATE_SECTIONS if s["view"] == "quote"} - {None},
                         {"corrugated", "carton", "rigid", "common"})
        self.assertEqual([t for t, _ in catalog.QUOTE_TABS], ["corrugated", "carton", "rigid"])


class Defaults(unittest.TestCase):
    def test_quantity_columns(self):
        self.assertEqual(catalog.QTY_COLUMNS_DEFAULT, [1, 1000, 5000, 10000])


if __name__ == "__main__":
    unittest.main()
