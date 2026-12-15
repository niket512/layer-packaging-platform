"""PRICE_WORKING_MATRIX.md (approved 16 Dec 2026, the recommended answer on both): "How this price is built" has one structure on every
box type. Rigid shows each part, and the wrap cutters and making options it compared."""
import copy
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import catalog  # noqa: E402
import pricing  # noqa: E402
import quote_tree  # noqa: E402

SERVER = (Path(__file__).resolve().parents[1] / "server.py").read_text()
SPECS = {
    "corrugated": {"design": "0427", "material": "corrugated", "inner_dims": [250, 180, 80], "print_method": "flexo", "print_colours": 2},
    "carton": {"design": "TUCK", "material": "carton", "backing": "card", "inner_dims": [60, 60, 150], "print_method": "offset", "print_colours": 4,
               "finish": "matte_lam"},
    "rigid": {"design": "R-BOOK", "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art", "closure": "magnet",
              "print_method": "offset", "print_colours": 4, "finish": "matte_lam"},
}
ORDER = ["Variables used", "Costing by node", "1 · Box size", "2 · Sheet and ups", "3 · Board per m²", "4 · Sheets", "5 · Material cost",
         "6 · Cost of each step", "7 · Margin and price", "8 · Order"]


def kaveri():
    return copy.deepcopy(pricing.card_for_form(dict(catalog.DEMO_MAKERS)["MK-KAVERI"]))


def working(typ, q=1000, rc=None):
    rc = rc or kaveri()
    out = pricing.quote({**SPECS[typ], "quantity": q}, rc)
    assert out["can_make"], out["cannot"]
    drc = pricing.with_carton_die(pricing.effective_card(rc), out["spec"])
    return out, {s_["title"]: s_ for s_ in pricing.debug_trace(out, out["spec"], drc)}, rc


def money(x):
    return float(re.sub(r"[^\d.]", "", x))


def row(sec, label):
    return next(r for r in sec["rows"] if r[0] == label)


class Structure(unittest.TestCase):
    def test_the_same_sections_in_the_same_order(self):
        for typ in SPECS:
            _o, w, _rc = working(typ)
            self.assertEqual(list(w), ORDER, typ)

    def test_no_section_reports_an_error(self):
        for typ in SPECS:
            _o, w, _rc = working(typ)
            self.assertNotIn("Debug", w, typ)

    def test_rigid_gets_its_working_on_quote_a_job(self):
        self.assertNotIn('(q.get("spec") or {}).get("route") != "rigid"', SERVER)


class EveryNumberAddsUp(unittest.TestCase):
    def test_cost_of_each_step_and_the_price(self):
        for typ in SPECS:
            for q in (300, 1000, 5000):
                out, w, _rc = working(typ, q)
                sel = out["selected"]
                steps = w["6 · Cost of each step"]["rows"]
                total = next(r for r in steps if r[0] in ("Total cost", "Cost before wastage"))
                parts = [money(r[2]) for r in steps if r[0] not in ("Total cost", "Cost before wastage", "Cost a box", "Basic a box")
                         and str(r[2]).startswith("₹")]           # the rows of what the engine compared aren't costs
                self.assertAlmostEqual(sum(parts), money(total[2]), delta=len(parts), msg=(typ, q))
                price = row(w["7 · Margin and price"], "Price a box")
                self.assertAlmostEqual(money(price[2]), sel["per_box"], delta=0.011, msg=(typ, q))
                self.assertAlmostEqual(money(row(w["8 · Order"], "Before GST")[2]), out["terms"]["total_before_gst"], delta=1, msg=(typ, q))


class CartonBoard(unittest.TestCase):
    def test_board_per_m2_from_gsm_and_rupees_a_kg(self):
        rc = kaveri()
        rc["modes"]["carton_board"] = "detail"
        rc["carton"].update(sheeting_per_kg=4, board_freight_pct=5)
        out, w, _rc = working("carton", rc=rc)
        b = out["board"]
        want = (b["gsm"] / 1000 * b["layers"][0]["per_kg"] + b["kg_m2"] * 4) * 1.05
        got = money(row(w["3 · Board per m²"], "Board price")[2])
        self.assertAlmostEqual(got, want, delta=0.01)
        mat = w["5 · Material cost"]["rows"][0]
        self.assertAlmostEqual(money(mat[2]), out["selected"]["calc"]["board"]["material"], delta=1)

    def test_costing_by_node_lists_the_cartons_own_cards(self):
        _o, w, _rc = working("carton")
        titles = [r[0] for r in w["Costing by node"]["rows"]]
        own = {n["title"] for n in quote_tree.TREE if n["tab"] == "carton"}
        self.assertTrue(titles and set(titles) <= own, titles)
        self.assertNotIn("Conversion", titles)

    def test_ups_tried_names_each_sheet(self):
        _o, w, _rc = working("carton")
        ups = row(w["2 · Sheet and ups"], "Ups tried (landed ₹ a box, tooling spread)")
        self.assertRegex(ups[1], r"\d+ up on \d+ × \d+ mm ₹")


class Rigid(unittest.TestCase):
    def test_one_row_a_part(self):
        out, w, _rc = working("rigid")
        names = [p["name"] for p in out["layout"]["parts"]]
        size = " ".join(r[0] for r in w["1 · Box size"]["rows"])
        for n in names:
            self.assertIn(n, size)
        sheets = " ".join(r[0] for r in w["4 · Sheets"]["rows"])
        for p in out["layout"]["parts"]:
            if p["board"]:
                self.assertIn(p["name"], sheets)

    def test_greyboard_cost_traces_to_the_card(self):
        out, w, rc = working("rigid")
        c = out["selected"]["calc"]
        gb = row(w["5 · Material cost"], "Greyboard")
        want = c["board_kg"] * c["gb_per_kg"] * c["bwaste"] * (1 + c["board_freight_pct"] / 100)
        self.assertAlmostEqual(money(gb[2]), want, delta=1)
        self.assertIn("kg", gb[1])

    def test_the_wrap_cutters_and_making_options_it_compared(self):
        rc = kaveri()
        rc["rigid"]["cut_methods"] = ["board", "flat", "digital"]
        _o, w, _rc = working("rigid", rc=rc)
        cut = row(w["6 · Cost of each step"], "Wrap cutting (cheapest)")
        self.assertIn("flat die", cut[1])
        self.assertIn("digital cutter", cut[1])
        rc["capability"]["rigid"]["make"] = "both"
        _o, w, _rc = working("rigid", rc=rc)
        mk = row(w["6 · Cost of each step"], "Making (cheaper)")
        self.assertIn("hand", mk[1])
        self.assertIn("machine line", mk[1])

    def test_costing_by_node_lists_rigids_own_cards(self):
        _o, w, _rc = working("rigid")
        titles = [r[0] for r in w["Costing by node"]["rows"]]
        own = {n["title"] for n in quote_tree.TREE if n["tab"] == "rigid"}
        self.assertTrue(titles and set(titles) <= own, titles)

    def test_the_working_never_changes_a_price(self):
        rc = kaveri()
        a = pricing.quote({**SPECS["rigid"], "quantity": 1000}, rc)["selected"]["per_box"]
        working("rigid", rc=rc)
        self.assertEqual(pricing.quote({**SPECS["rigid"], "quantity": 1000}, rc)["selected"]["per_box"], a)


if __name__ == "__main__":
    unittest.main()
