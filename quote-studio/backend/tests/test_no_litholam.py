"""LITHOLAM_OFF_MATRIX.md (approved 16 Dec 2026, the recommended answer on all six): corrugated never goes the litho-lam route (L1);
a mono carton is made as Card or On flute, whichever the factory ticks (L2); every number an on-flute carton prices on is on the
factory's page: its printed sheet is the brief's carton board and GSM, its pasting is a Mono carton card, the print asked is priced (L3)."""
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
MAILER = {"design": "0427", "material": "corrugated", "inner_dims": [250, 180, 80], "quantity": 1000, "print_method": "offset", "print_colours": 4}
FLUTE = {"design": "TUCK", "material": "carton", "backing": "flute", "inner_dims": [150, 100, 200], "quantity": 2000, "print_method": "offset",
         "print_colours": 4, "carton_board": "gd2", "carton_gsm": 300}


def card(mid):
    return copy.deepcopy(pricing.card_for_form(dict(catalog.DEMO_MAKERS)[mid]))


def roles(q):
    return [l["role"] for l in (q.get("board") or {}).get("layers") or []]


def per_box(q):
    assert q["can_make"], q["cannot"]
    return q["selected"]["per_box"]


class L1CorrugatedHasNoLithoLam(unittest.TestCase):
    def test_offset_prints_straight_on_the_board_where_the_chip_is_ticked(self):
        k = card("MK-KAVERI")                                   # ticks "Offset on board" for corrugated; the old row is unticked
        self.assertIn("offset", pricing.print_methods_for(k, "corrugated"))
        q = pricing.quote(MAILER, k)
        self.assertEqual((q["spec"]["route"], q["spec"]["print_method"]), ("corrugated", "offset"))
        self.assertNotIn("Printed top sheet", roles(q))
        self.assertIn("liner", roles(q)[0], roles(q))
        self.assertIn("Offset print on board", [r["op"] for r in q["selected"]["routing"]])

    def test_a_factory_without_offset_for_corrugated_is_refused(self):
        q = pricing.quote(MAILER, card("MK-NANDI"))
        self.assertEqual(q["spec"]["route"], "corrugated")
        self.assertIn("No offset printing", q["cannot"])

    def test_the_old_row_changes_nothing_and_is_not_asked(self):
        k = card("MK-KAVERI")
        a = per_box(pricing.quote(MAILER, k))
        k["capability"]["offset_on_board"] = not k["capability"].get("offset_on_board")
        self.assertEqual(per_box(pricing.quote(MAILER, k)), a)
        fields = {f[0] for s in catalog.RATE_SECTIONS for f in s["fields"]}
        self.assertNotIn("capability.offset_on_board", fields)

    def test_no_corrugated_quote_prices_a_printed_sheet(self):
        for mid, raw in catalog.DEMO_MAKERS:
            for pm in ("none", "flexo", "offset", "digital"):
                q = pricing.quote({**MAILER, "print_method": pm}, raw)
                if q["spec"]["route"] == "corrugated":
                    self.assertNotIn("Printed top sheet", roles(q), (mid, pm))


class L2CardOrOnFlute(unittest.TestCase):
    def test_factory_offers_both(self):
        self.assertEqual(set(catalog.CHOICES["backing"]), {"card", "flute"})

    def test_the_ticks_decide_the_routes(self):
        k = card("MK-KAVERI")
        self.assertIn("litholam", pricing.routes_offered(k))
        k["capability"]["carton_backings"] = ["card"]
        self.assertNotIn("litholam", pricing.routes_offered(k))
        import server
        self.assertNotIn("flute", (server.test_options(k).get("carton") or {}).get("backings") or [])

    def test_quote_a_job_never_defaults_to_on_flute(self):
        self.assertNotIn("to.backings[0] || 'flute'", JS)
        self.assertIn("Tick Card or On flute under Factory → Mono carton", JS)


class L3OnFluteIsVisible(unittest.TestCase):
    def test_the_printed_sheet_is_the_briefs_carton_board(self):
        k = card("MK-KAVERI")
        q = pricing.quote(FLUTE, k)
        self.assertEqual(q["spec"]["route"], "litholam")
        top = q["board"]["layers"][0]
        self.assertEqual((top["role"], top["gsm"], top["per_kg"]), ("Printed top sheet", 300, k["carton"]["boards"]["gd2"]["per_kg"]))
        a = per_box(q)
        r = copy.deepcopy(k); r["materials"].update(top_sheet_gsm=999, top_sheet_per_kg=999)
        self.assertEqual(per_box(pricing.quote(FLUTE, r)), a)              # the hidden values are never read
        r = copy.deepcopy(k); r["carton"]["boards"]["gd2"].update(per_kg=90, price_by="one")      # 17 Dec (PRICE_BASIS): on one rate
        self.assertGreater(per_box(pricing.quote(FLUTE, r)), a)            # the factory's own board price is

    def test_the_briefs_board_and_gsm_are_kept(self):
        q = pricing.quote({**FLUTE, "carton_board": "fbb", "carton_gsm": 350}, card("MK-KAVERI"))
        self.assertEqual((q["spec"].get("carton_board"), q["spec"].get("carton_gsm")), ("fbb", 350))
        self.assertEqual(q["board"]["layers"][0]["gsm"], 350)

    def test_the_print_asked_is_the_print_priced(self):
        k = card("MK-KAVERI")
        q = pricing.quote({**FLUTE, "print_method": "none"}, k)
        self.assertEqual(q["spec"]["print_method"], "none")
        self.assertTrue(q["can_make"], q["cannot"])
        self.assertFalse(any("print" in r["op"].lower() for r in q["selected"]["routing"]))
        self.assertIn("Printed top sheet", roles(q))                       # still the carton board, pasted on flute (unprinted)
        self.assertEqual(pricing.quote({**FLUTE, "print_method": "flexo"}, k)["spec"]["print_method"], "flexo")

    def test_pasting_is_a_mono_carton_card(self):
        n = {x["id"]: x for x in quote_tree.nodes(quote_tree.TREE)}["carton_flute_paste"]
        self.assertEqual((n["tab"], n["kind"], n["title"]), ("carton", "tick", "Pasting onto flute"))
        self.assertEqual([l["path"] for l in n["summary"]], ["making.litholam_per_box_by_qty"])
        full = {l["path"] for l in quote_tree._leaves({"kind": "group", "children": n["detail"]})}
        for p in ("making.pasting_unit", "making.pasting_per_m2", "making.litholam_setup", "step_minimums.litholam"):
            self.assertIn(p, full)
        k = card("MK-KAVERI")
        v = visible_paths(k)
        for p in ("making.pasting_per_m2", "making.litholam_setup"):
            self.assertIn(p, v)
        k["capability"]["carton_backings"] = ["card"]
        self.assertNotIn("making.pasting_per_m2", visible_paths(k))
        for p in ("making.pasting_unit", "making.pasting_per_m2", "making.litholam_setup"):
            self.assertNotIn(p, quote_tree.RETIRED)

    def test_quick_pasting_a_carton(self):
        k = card("MK-KAVERI")
        k.setdefault("modes", {})["carton_flute_paste"] = "simple"
        k["making"]["litholam_per_box_by_qty"] = [{"min_qty": 1, "value": 1.5}]
        q = pricing.quote(FLUTE, k)
        r = {x["op"]: x for x in q["selected"]["routing"]}["Paste onto flute"]
        self.assertEqual((r["setup_inr"], r["run_inr"]), (0, round(1.5 * 2000)))

    def test_pasting_minimum(self):
        k = card("MK-KAVERI")
        k.setdefault("step_minimums", {})["litholam"] = 50000
        q = pricing.quote(FLUTE, k)
        r = {x["op"]: x for x in q["selected"]["routing"]}["Paste onto flute"]
        self.assertEqual(r["setup_inr"] + r["run_inr"], 50000)

    def test_no_hidden_value_prices_an_on_flute_carton(self):
        k = card("MK-KAVERI")
        a = per_box(pricing.quote(FLUTE, k))
        for path in ("materials.top_sheet_gsm", "materials.top_sheet_per_kg", "capability.offset_on_board"):
            r = copy.deepcopy(k); d = r
            for x in path.split(".")[:-1]:
                d = d[x]
            d[path.split(".")[-1]] = 777 if "top_sheet" in path else True
            self.assertEqual(per_box(pricing.quote(FLUTE, r)), a, path)


class Others(unittest.TestCase):
    def test_duplex_never_takes_the_hidden_top_sheet_price(self):
        m = {"duplex_per_kg": None, "top_sheet_per_kg": 46}
        self.assertIsNone(pricing.duplex_rate(m))
        raw = {"capability": {"materials": ["corrugated"]}, "materials": {"papers_stocked": {"kraft": {}, "white_top": [], "duplex": [200]}}}
        self.assertNotIn("materials.duplex_per_kg", catalog.own_rates_needed(raw))      # 16 Dec (user): stocked but no duplex face or grade: not needed
        raw["capability"]["outside_faces"] = ["kraft", "duplex_grey"]
        self.assertIn("materials.duplex_grey_per_kg", catalog.own_rates_needed(raw))      # 16 Dec (DUPLEX_KINDS): each back its own price
        # 19 Dec (BOARD_FROM_STOCK B9): a typed grade with a duplex top is not read, so it no longer asks for a duplex price
        raw["capability"]["outside_faces"] = ["kraft"]
        raw["materials"]["grades"] = {"g": {"top_gsm": 250, "top_paper": "duplex_white"}}
        self.assertNotIn("materials.duplex_white_back_per_kg", catalog.own_rates_needed(raw))
        raw["capability"]["outside_faces"] = ["kraft", "duplex_white"]
        self.assertIn("materials.duplex_white_back_per_kg", catalog.own_rates_needed(raw))

    def test_no_page_asks_for_the_old_top_sheet_price(self):              # 16 Dec (user): "always taking 46 ... changing it is not affecting"
        fields = {f[0] for s in catalog.RATE_SECTIONS for f in s["fields"]}
        for lst in (fields, catalog.MONTHLY, catalog.ESSENTIALS, catalog.START_NEEDED):
            self.assertNotIn("materials.top_sheet_per_kg", lst)
        self.assertNotIn("function duplexRate", JS)
        self.assertIn("...dupKinds.map(([k, t, flatP]) => row(t, k, null, get(S.draft, flatP)))", JS)      # 16 Dec (DUPLEX_KINDS M1): a row for each back

    def test_quote_a_job_prices_the_outside_paper_picked(self):
        import server
        raw = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        f = {**MAILER, "print_method": "flexo", "print_colours": 1, "ply": 3, "strength": "standard", "outside_face": "white_top"}
        sp, _ = server.test_brief(f, raw)
        self.assertEqual(sp.get("outside_face"), "white_top")
        self.assertEqual(roles(pricing.quote(sp, raw))[0], "White-top liner")
        raw["capability"]["outside_faces"] = ["kraft", "duplex_grey"]
        a = per_box(pricing.quote(server.test_brief({**f, "outside_face": "duplex_grey"}, {**raw, "materials": {**raw["materials"], "duplex_per_kg": 50}})[0],
                                  {**raw, "materials": {**raw["materials"], "duplex_per_kg": 50}}))
        r2 = {**raw, "materials": {**raw["materials"], "duplex_per_kg": 70}}
        self.assertGreater(per_box(pricing.quote(server.test_brief({**f, "outside_face": "duplex_grey"}, r2)[0], r2)), a)

    def test_courier_no_longer_steers_a_mono_carton(self):
        import spec
        s = spec.suggest({"material": "carton", "usage": "courier", "design": "TUCK"}, None, ["corrugated", "litholam", "card"])
        self.assertEqual(s["backing"][0], "card")

    def test_texts(self):
        import server
        import spec
        self.assertNotIn("litho", spec.ENUMS["print_method"]["offset"].lower())
        self.assertNotIn("litho", server.PRINT_WORD["offset"].lower())
        self.assertNotIn("litho-lam or digital", (Path(spec.__file__)).read_text())


if __name__ == "__main__":
    unittest.main()
