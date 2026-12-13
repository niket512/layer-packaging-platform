"""P1 (13 Dec): tick-node modes, quantity slabs and the summary pricing paths. A saved card prices exactly as before; a
node on its summary stands in for its detail without ever overwriting the factory's own values."""
import copy, math, os, sys, unittest
os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catalog, pricing, server, quote_tree
import test_p0_parity_mfr as P

SPEC = {"design": "0201", "inner_dims": [300, 200, 150], "quantity": 1000, "print_method": "flexo", "print_colours": 1}
MAILER = {"design": "0427", "inner_dims": [250, 180, 80], "quantity": 1000, "print_method": "flexo", "print_colours": 1}


def card(**over):
    rc = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
    for path, v in over.items():
        node = rc
        ks = path.split("__")
        for k in ks[:-1]:
            node = node.setdefault(k, {})
        node[ks[-1]] = v
    return rc


def quote(rc, spec=SPEC, q=None):
    sp = {**spec, **({"quantity": q} if q else {})}
    s, _ = server.test_brief(sp, rc)
    return pricing.quote(s, rc, breaks=[sp["quantity"]])


def split(out):
    return {r["key"]: r["per_box"] for r in out["selected"]["cost_split"]}


def slabs(key, by_qty):
    return [{"min_qty": q, key: v} for q, v in by_qty.items()]


class Modes(unittest.TestCase):
    def test_a_saved_card_is_all_detail(self):
        for mid, d in catalog.DEMO_MAKERS:
            m = pricing.full_rate_card(d)["modes"]
            self.assertEqual({k for k, v in m.items() if v == "simple"} - {"tooling", "rigid_hand"}, set(), mid)     # tooling mirrors "separate"; rigid hand follows the day's wage

    def test_every_tick_node_has_a_mode(self):
        self.assertEqual(set(pricing.full_rate_card({})["modes"]), set(quote_tree.TICK_IDS))

    def test_mirrors_follow_the_existing_keys(self):
        f = lambda **o: pricing.full_rate_card(card(**o))["modes"]
        self.assertEqual(f(making__conversion_mode="constant")["conversion"], "simple")
        self.assertEqual(f(making__conversion_mode="pieces")["conversion"], "detail")
        self.assertEqual(f(materials__wastage={"mode": "cost"})["wastage"], "simple")
        self.assertEqual(f(materials__wastage={"mode": "dynamic"})["wastage"], "detail")
        self.assertEqual(f(commercial__tooling="spread")["tooling"], "detail")

    def test_the_effective_card_is_the_full_card_when_nothing_is_on_summary(self):
        raw = card()
        self.assertEqual(pricing.effective_card(raw), pricing.full_rate_card(raw))

    def test_pricing_never_changes_the_factorys_own_card(self):
        raw = card(modes={k: "simple" for k in pricing.STATIC_SIMPLE}, geometry__sheet_trim_mm=30, making__packing_per_box=0.5)
        before = copy.deepcopy(raw)
        quote(raw)
        self.assertEqual(raw, before)
        # the form still shows the detail values greyed, not our standard ones
        self.assertEqual(pricing.card_for_form(raw)["geometry"]["sheet_trim_mm"], 30)
        self.assertEqual(pricing.card_for_form(raw)["making"]["packing_per_box"], 0.5)

    def test_quantity_columns_default(self):
        self.assertEqual(pricing.full_rate_card({})["qty_columns"], [1, 1000, 5000, 10000])


class ConversionByQuantity(unittest.TestCase):
    def test_the_slab_at_the_quantity_prices(self):
        slabbed = card(making__conversion_mode="constant", making__conversion_by_qty=slabs("value", {1: 20, 1000: 17}))
        for q, rate in ((500, 20), (1000, 17), (5000, 17)):
            one = card(making__conversion_mode="constant", making__conversion_per_kg=rate)
            self.assertEqual(quote(slabbed, q=q)["selected"]["per_box"], quote(one, q=q)["selected"]["per_box"], q)

    def test_blank_slabs_use_the_one_rate(self):
        a = card(making__conversion_mode="constant", making__conversion_per_kg=14, making__conversion_by_qty=None)
        b = card(making__conversion_mode="constant", making__conversion_per_kg=14, making__conversion_by_qty=[])
        self.assertEqual(quote(a)["selected"]["per_box"], quote(b)["selected"]["per_box"])

    def test_punching_outside_conversion_on_a_die_route(self):
        inside = card(making__conversion_mode="constant", making__conversion_per_kg=14)
        outside = card(making__conversion_mode="constant", making__conversion_per_kg=14, making__conversion_includes_cutting=False)
        self.assertNotIn("cutting", split(quote(inside, MAILER)))
        self.assertIn("cutting", split(quote(outside, MAILER)))

    def test_a_slotted_box_keeps_its_slotting_inside_conversion(self):
        inside = card(making__conversion_mode="constant", making__conversion_per_kg=14)
        outside = card(making__conversion_mode="constant", making__conversion_per_kg=14, making__conversion_includes_cutting=False)
        self.assertEqual(quote(inside)["selected"]["per_box"], quote(outside)["selected"]["per_box"])

    def test_the_steps_add_up_under_one_rate(self):
        rc = card(making__conversion_mode="constant", making__conversion_per_kg=14)
        out = quote(rc)
        steps = sum(r["setup_inr"] + r["run_inr"] for r in out["selected"]["routing"])
        cost = out["selected"]["cost_split"]
        pre = sum(r["per_box"] for r in cost if r["key"] != "margin") * out["selected"]["qty"]
        self.assertAlmostEqual(steps, pre, delta=out["selected"]["qty"] * 0.02)


class SummaryRows(unittest.TestCase):
    def test_punching_a_sheet_by_quantity(self):
        rc = card(modes={"punching": "simple"}, operations__die_cut={"simple_per_sheet_by_qty": slabs("value", {1: 2, 1000: 4})})
        for q, rate in ((500, 2), (1000, 4)):
            sel = quote(rc, MAILER, q)["selected"]
            row = next(r for r in sel["routing"] if r["op"] == "Die-cut and crease")
            self.assertEqual(row["setup_inr"], 0)
            self.assertEqual(row["run_inr"], round(sel["sheets"] * rate))
            self.assertFalse([o for o in sel["one_time"] if "die" in o["label"].lower() and o["inr"]], "die is inside the sheet rate")

    def test_the_die_one_time_when_given(self):
        rc = card(modes={"punching": "simple"}, operations__die_cut={"simple_per_sheet_by_qty": slabs("value", {1: 2}), "simple_die": 3000})
        dies = [o for o in quote(rc, MAILER)["selected"]["one_time"] if "die" in o["label"].lower()]
        self.assertEqual([o["inr"] for o in dies], [3000])

    def test_a_flat_die_when_the_die_cost_is_on_its_summary(self):
        rc = card(modes={"die_cost": "simple"}, operations__die_cut={"die_flat": 2500})
        dies = [o for o in quote(rc, MAILER)["selected"]["one_time"] if "die" in o["label"].lower()]
        self.assertEqual([o["inr"] for o in dies], [2500])

    def test_a_blank_summary_leaves_the_detail_rates(self):
        on = card(modes={"punching": "simple"})
        self.assertEqual(quote(on, MAILER)["selected"]["per_box"], quote(card(), MAILER)["selected"]["per_box"])

    def test_one_joint_rate_by_quantity(self):
        rc = card(modes={"joining": "simple"}, making__joint_per_box=slabs("value", {1: 0.9, 5000: 0.5}))
        for q, rate in ((1000, 0.9), (6000, 0.5)):
            sel = quote(rc, SPEC, q)["selected"]
            row = next(r for r in sel["routing"] if r["machine"] in ("glue", "stitch", "tape", "lockbottom"))
            self.assertAlmostEqual(row["run_inr"] / q / rate, 1, delta=0.01)

    def test_printing_a_sheet_per_colour_with_a_minimum(self):
        rc = card(modes={"printing": "simple"}, printing__simple={"per_sheet_by_qty": slabs("value", {1: 0.4}), "min_job": 4200})
        small = quote(rc, SPEC, 500)["selected"]
        big = quote(rc, SPEC, 100000)["selected"]
        pr = lambda sel: next(r for r in sel["routing"] if r["op"] == "Print")
        self.assertEqual(pr(small)["run_inr"], 4200)                              # minimum applied: plates and make-ready inside it
        self.assertEqual(pr(big)["run_inr"], round(big["print_sheets"] * 1 * 1 * 0.4) if "print_sheets" in big else round(big["sheets"] * 0.4))
        self.assertFalse([o for o in small["one_time"] if "plate" in o["label"].lower()])

    def test_wastage_percent_by_quantity(self):
        rc = card(materials__wastage={"mode": "cost", "cost_pct": 5, "cost_by_qty": slabs("pct", {1: 10, 5000: 3})})
        for q, pct in ((1000, 10), (5000, 3)):
            out = quote(rc, SPEC, q)
            self.assertEqual(out["selected"]["wastage"]["cost_pct"], pct)
        self.assertEqual(quote(card(materials__wastage={"mode": "cost", "cost_pct": 5}), SPEC, 1000)["selected"]["wastage"]["cost_pct"], 5)

    def test_margin_and_wastage_both_on_basic(self):
        mk = lambda on: card(materials__wastage={"mode": "cost", "cost_pct": 10}, commercial__margin_pct=20, commercial__margin_on=on)
        basic, cost = quote(mk("basic")), quote(mk("cost"))
        sp = split(basic)
        b = sum(v for k, v in sp.items() if k not in ("margin", "wastage"))
        self.assertAlmostEqual(basic["selected"]["per_box"], b * 1.30, delta=0.03)            # basic × (1 + 20% + 10%)
        self.assertAlmostEqual(cost["selected"]["per_box"], b * 1.10 * 1.20, delta=0.03)      # margin on cost + wastage
        self.assertLess(basic["selected"]["per_box"], cost["selected"]["per_box"])


class StaticNodes(unittest.TestCase):
    def eff(self, node, **over):
        return pricing.effective_card(card(modes={node: "simple"}, **over))

    def test_paper_extras(self):
        e = self.eff("paper_extras", materials__takeup={"E": 2.0, "B": 2.0}, materials__starch_gsm=20)
        self.assertEqual(e["materials"]["starch_gsm"], 0)
        self.assertEqual(e["materials"]["takeup"], pricing.DEFAULT_RATE_CARD["materials"]["takeup"])

    def test_slotting_is_one_pass(self):
        e = self.eff("slotting", operations__slotter={"offered": True}, operations__creaser={"offered": True})
        self.assertFalse(any(e["operations"][k]["offered"] for k in ("cutter_creaser", "slotter", "creaser", "printer_slotter")))

    def test_stitching_has_no_wire(self):
        e = self.eff("stitching", operations__stitch={"per_box": 0.8, "gi_per_kg": 90})
        self.assertIsNone(e["operations"]["stitch"]["gi_per_kg"])
        self.assertEqual(e["operations"]["stitch"]["per_box"], 0.8)

    def test_sheet_size_is_ours(self):
        e = self.eff("sheet_size", geometry__sheet_trim_mm=30, geometry__sheet_gap_mm=12, geometry__max_ups=2)
        d = pricing.DEFAULT_RATE_CARD["geometry"]
        self.assertEqual((e["geometry"]["sheet_trim_mm"], e["geometry"]["sheet_gap_mm"], e["geometry"]["max_ups"]),
                         (d["sheet_trim_mm"], d["sheet_gap_mm"], d["max_ups"]))
        self.assertEqual(e["geometry"]["caliper_mm"], pricing.full_rate_card(card())["geometry"]["caliper_mm"])      # thickness stays

    def test_packing_print_waste_minimums_foil_charges_delivery(self):
        self.assertEqual(self.eff("packing", making__packing_per_box=0.5)["making"]["packing_per_box"], 0)
        self.assertIsNone(self.eff("print_waste", materials__print_wastage_pct=4)["materials"]["print_wastage_pct"])
        self.assertIsNone(self.eff("finish_minimums", step_minimums={"varnish": 900})["step_minimums"]["varnish"])
        self.assertIsNone(self.eff("hot_foil", finishing__foil_per_sq_in=3)["finishing"]["foil_per_sq_in"])
        self.assertEqual(self.eff("other_charges", other_charges=[{"name": "x", "basis": "job", "inr": 5}])["other_charges"], [])
        e = self.eff("delivery", commercial__freight={"unit": "kg", "local": 2, "state": 3, "national": 4}, commercial__sample_inr=500)
        self.assertEqual((e["commercial"]["freight"]["local"], e["commercial"]["sample_inr"]), (None, None))

    def test_a_node_left_on_detail_is_never_touched(self):
        raw = card(geometry__sheet_trim_mm=30, making__packing_per_box=0.5)
        e = pricing.effective_card(raw)
        self.assertEqual((e["geometry"]["sheet_trim_mm"], e["making"]["packing_per_box"]), (30, 0.5))


class StructureMatchesHisSheet(unittest.TestCase):
    """His rate = (paper + conversion + print + punching, all a sheet, ÷ ups) × (1 + wastage% + profit%). On whatever sheet the
    engine lays the job on (P3 lets him type his own), the engine must follow that same arithmetic."""
    def test_engine_follows_his_formula_on_its_own_sheet(self):
        rc = P.his_card()
        for q in (500, 1000, 10000, 100000):
            r = P.ROWS[q]
            spec = {"design": "0885", "inner_dims": [210.82, 160.02, 55.88], "quantity": q, "print_method": "flexo", "print_colours": 2,
                    "print_sides": "both", "ply": 3, "flute": "E"}
            out = pricing.quote(spec, copy.deepcopy(rc), breaks=[q])
            self.assertTrue(out["can_make"], out.get("cannot"))
            sel = out["selected"]
            lay = (sel.get("plan") or {}).get("layout") or out["layout"]
            sheets = math.ceil(q / lay["ups"])
            area_cm2 = (lay["sheet_mm"][0] / 10) * (lay["sheet_mm"][1] / 10)
            w = [area_cm2 * g / 1e7 for g in (P.TOP_GSM, P.FLUTE_GSM * P.TAKEUP, P.BOTTOM_GSM)]
            paper = w[0] * P.TOP_RATE + w[1] * P.FLUTE_RATE + w[2] * P.BOTTOM_RATE
            rates = {500: 2, 1000: 4, 10000: 2, 100000: 1}
            total = sheets * (paper + sum(w) * r["conv"] + rates[q]) + max(sheets * 2 * 2 * 0.40, 4200)
            want = total / q * (1 + r["waste"] / 100 + r["profit"] / 100)
            self.assertAlmostEqual(sel["per_box"], want, delta=0.03, msg=q)


class DebugView(unittest.TestCase):
    def test_the_equations_add_up_and_name_the_side(self):
        rc = P.his_card()
        for q in (500, 1000, 10000, 100000):
            spec = {"design": "0885", "inner_dims": [210.82, 160.02, 55.88], "quantity": q, "print_method": "flexo", "print_colours": 2,
                    "print_sides": "both", "ply": 3, "flute": "E"}
            out = pricing.quote(spec, copy.deepcopy(rc), breaks=[q])
            d = pricing.debug_trace(out, out["spec"], pricing.effective_card(rc))
            rows = {r[0]: r for x in d for r in x.get("rows", [])}
            self.assertEqual(rows["Price a box"][2], f"₹{out['selected']['per_box']:,.2f}")
            basic = float(rows["Basic a box"][2].replace("₹", "").replace(",", ""))
            r = P.ROWS[q]
            self.assertAlmostEqual(basic * (1 + r["waste"] / 100 + r["profit"] / 100), out["selected"]["per_box"], delta=0.03, msg=q)
            self.assertIn("Wastage", rows)
            node = {x[0]: x[2] for x in next(s for s in d if s["title"] == "Costing by node")["rows"]}
            self.assertEqual((node["Conversion"], node["Printing"], node["Punching"], node["Wastage"], node["Slotting and creasing"]),
                             ("summary", "summary", "summary", "summary", "detail"))


if __name__ == "__main__":
    unittest.main()
