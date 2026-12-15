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


class BoardInTheBox(unittest.TestCase):
    def test_the_area_in_one_box_is_shown_and_adds_up(self):              # 16 Dec (user): "where does 0.1747 m² come from?"
        for typ in ("corrugated", "carton"):
            for dims in ([200, 150, 60], [250, 180, 80]):
                rc = kaveri()
                out = pricing.quote({**SPECS[typ], "inner_dims": dims, "quantity": 1000}, rc)
                drc = pricing.with_carton_die(pricing.effective_card(rc), out["spec"])
                w = {x["title"]: x for x in pricing.debug_trace(out, out["spec"], drc)}
                r = row(w["1 · Box size"], "Board in the box (die outline)")
                blank, cut = [float(x) for x in re.findall(r"[\d.]+", r[1])[:2]]
                net = money(r[2])
                self.assertAlmostEqual(blank - cut, net, delta=0.0002, msg=(typ, dims))
                self.assertAlmostEqual(blank, money(row(w["1 · Box size"], "Blank area")[2]), delta=0.0001)
                self.assertAlmostEqual(net, out["geometry"]["net_m2"], delta=0.0001)
                if typ == "corrugated":
                    self.assertIn(f"{net:.4f} m² board in the box (section 1)", row(w["3 · Board per m²"], "Board in one box")[1])


class SheetSums(unittest.TestCase):
    def test_every_sheet_row_adds_up_or_says_why_it_is_bigger(self):      # 16 Dec (user): "509 mm → 519, why?" (the 10 mm press gripper)
        for std in (True, False):
            rc = kaveri()
            if not std:
                rc["capability"]["press_sheets_in"] = []
            for typ in ("corrugated", "carton"):
                for L in range(80, 300, 23):
                    out = pricing.quote({**SPECS[typ], "inner_dims": [L, 0.6 * L, 1.2 * L], "quantity": 1000}, rc)
                    if not out["can_make"]:
                        continue
                    drc = pricing.with_carton_die(pricing.effective_card(rc), out["spec"])
                    sec = {x["title"]: x for x in pricing.debug_trace(out, out["spec"], drc)}["2 · Sheet and ups"]
                    for i, lab in ((0, "Sheet width"), (1, "Sheet length")):
                        r = row(sec, lab)
                        terms = re.findall(r"[\d.,]+", r[1])
                        if "→" in r[2]:
                            self.assertRegex(r[2], r"\((your [\d.]+ × [\d.]+ in sheet|your smallest sheet)\)", (std, typ, L, r))
                        else:
                            self.assertAlmostEqual(money(r[2]), out["layout"]["sheet_mm"][i], delta=0.2, msg=(std, typ, L, r))
                        if typ == "carton" and i == 1:
                            self.assertIn("gripper", r[1], r)


class DieSeparate(unittest.TestCase):                    # DIE_SEPARATE_MATRIX (approved 16 Dec 2026)
    def rc(self):
        rc = kaveri()
        rc["carton"]["cut_methods"] = ["flat", "rotary", "digital"]
        return rc

    def test_methods_compared_as_orders_beside_the_price(self):
        for q in (300, 2000):
            out, w, _rc = working("carton", q, self.rc())
            rows = [r for r in w["7 · Margin and price"]["rows"] if r[0].startswith("Cutting: ")]
            self.assertGreaterEqual(len(rows), 2)
            names = [r[0] for r in w["7 · Margin and price"]["rows"]]
            self.assertEqual(names.index(rows[0][0]), names.index("Price a box") + 1)          # right after the price
            used = [r for r in rows if "(used" in r[0]]
            self.assertEqual(len(used), 1)
            self.assertEqual(money(used[0][2]), min(money(r[2]) for r in rows))
            sel = out["selected"]
            self.assertAlmostEqual(money(used[0][2]), sel["per_box"] * sel["qty"] + sel["one_time_total"], delta=1)
            for r in rows:                                                                      # price a box × boxes + one-time = order
                nums = [float(x.replace(",", "")) for x in re.findall(r"₹([\d,.]+)", r[1])]
                boxes = float(re.search(r"× ([\d,]+) boxes", r[1]).group(1).replace(",", ""))
                self.assertAlmostEqual(nums[0] * boxes + sum(nums[1:]), money(r[2]), delta=len(nums) + 1, msg=r)
        self.assertFalse(any(r and r[0].startswith("Cutting route") for r in working("carton", 300, self.rc())[1]["2 · Sheet and ups"]["rows"]))

    def test_no_tooling_spread_a_box_on_the_factory_screens(self):
        js = (Path(__file__).resolve().parents[2] / "web" / "maker" / "maker.js").read_text()
        self.assertNotIn("With die, plates", js)
        self.assertNotIn("landed per box", (Path(__file__).resolve().parents[1] / "pricing.py").read_text())
        out, w, _rc = working("corrugated", 1000)
        one = [r for r in w["8 · Order"]["rows"] if r[1].startswith("one-time")]
        self.assertAlmostEqual(sum(money(r[2]) for r in one), out["selected"]["one_time_total"], delta=len(one))


class BoardPriceSum(unittest.TestCase):
    def test_the_board_price_row_is_its_own_sum(self):      # 16 Dec (user): "where is this 0.673 coming from?"
        flute = {"design": "TUCK", "material": "carton", "backing": "flute", "inner_dims": [60, 60, 150], "print_method": "offset",
                 "print_colours": 4, "carton_board": "gd2", "carton_gsm": 300}
        for spec in (SPECS["corrugated"], flute, {**SPECS["corrugated"], "strength": "heavy"}, {**SPECS["corrugated"], "ply": 5, "flute": "BC"}):
            rc = kaveri()
            out = pricing.quote({**spec, "quantity": 1000}, rc)
            drc = pricing.with_carton_die(pricing.effective_card(rc), out["spec"])
            r = row({x["title"]: x for x in pricing.debug_trace(out, out["spec"], drc)}["3 · Board per m²"], "Board price")
            self.assertNotIn("×", r[1], r)
            self.assertAlmostEqual(sum(float(x) for x in r[1].split(" + ")), money(r[2]), delta=0.002, msg=r)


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
        ups = row(w["2 · Sheet and ups"], "Ups tried (order total)")          # 16 Dec (DIE_SEPARATE_MATRIX P4): never tooling spread a box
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

    def test_every_size_shows_its_sum_on_every_design(self):          # §7: each part's outside, board and wrap rows add up to its size
        from dielines import rigid as rgeo
        rc = kaveri()
        for d in rgeo.DESIGNS:
            sp = {**SPECS["rigid"], "design": d, "inner_dims": [200, 150, 60], "closure": "magnet" if d in rgeo.FLAP_DESIGNS else "none"}
            out = pricing.quote({**sp, "quantity": 1000}, rc)
            self.assertTrue(out["can_make"], (d, out.get("cannot")))
            drc = pricing.with_carton_die(pricing.effective_card(rc), out["spec"])
            rows = {r[0]: r for r in next(x for x in pricing.debug_trace(out, out["spec"], drc) if x["title"] == "1 · Box size")["rows"]}
            for p in out["selected"]["calc"]["parts"]:
                self.assertTrue(p["how"], (d, p["name"]))
                for r in p["how"]:
                    self.assertIn(r[0], rows, (d, r[0]))
                    for part_sum in r[1].split(" · "):      # every "a + b − c × d = e" in the row recomputes
                        if "=" not in part_sum or "max(" in part_sum or "÷" in part_sum:
                            continue
                        lhs, res = part_sum.rsplit("=", 1)
                        toks = re.findall(r"\d+(?:\.\d+)?|[+−×]", lhs.split(":")[-1])
                        if len(toks) < 3 or not re.match(r"^\s*\d", res):
                            continue
                        terms, sign, prod, op = [], 1, None, None      # + − × with × first
                        for t_ in toks:
                            if t_ in "+−×":
                                if t_ == "×":
                                    op = "×"
                                else:
                                    terms.append(sign * prod); prod, sign, op = None, (1 if t_ == "+" else -1), None
                            else:
                                prod = float(t_) if prod is None or op != "×" else prod * float(t_)
                        terms.append(sign * prod)
                        self.assertAlmostEqual(sum(terms), float(re.match(r"\s*([\d.]+)", res).group(1)), delta=0.11, msg=(d, part_sum))
                sizes = {"outside": p.get("outside_mm"), "board": p.get("board_mm"), "wrap blank": p.get("wrap_mm")}
                for key, val in sizes.items():
                    hit = [r for r in p["how"] if r[0].endswith(key)]
                    if hit and val:
                        self.assertTrue(hit[0][2].startswith(" × ".join(f"{round(v, 1):g}" for v in val[:2])), (d, p["name"], key, hit[0][2], val))

    def test_every_sheet_row_adds_up_to_the_sheet_it_used(self):
        rc = kaveri()
        out, w, _rc = working("rigid", rc=rc)
        for r in w["2 · Sheet and ups"]["rows"]:
            if not isinstance(r, list) or "across" not in r[1]:
                continue
            wid = float(re.search(r"width [^=]+= ([\d.]+)", r[1]).group(1))
            lng = float(re.search(r"length [^=]+= ([\d.]+)", r[1]).group(1))
            sw, sh = [float(x.replace(",", "")) for x in re.search(r"on ([\d,.]+) × ([\d,.]+) mm", r[2]).groups()]
            self.assertLessEqual(wid, sw + 0.6, r)
            self.assertLessEqual(lng, sh + 0.6, r)
            if "fits your" not in r[1]:                     # cut to the layout: the sums are the sheet
                self.assertAlmostEqual(wid, sw, delta=0.6, msg=r)
                self.assertAlmostEqual(lng, sh, delta=0.6, msg=r)

    def test_the_working_never_changes_a_price(self):
        rc = kaveri()
        a = pricing.quote({**SPECS["rigid"], "quantity": 1000}, rc)["selected"]["per_box"]
        working("rigid", rc=rc)
        self.assertEqual(pricing.quote({**SPECS["rigid"], "quantity": 1000}, rc)["selected"]["per_box"], a)


if __name__ == "__main__":
    unittest.main()
