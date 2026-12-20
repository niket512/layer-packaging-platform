"""P0 (13 Dec): the manufacturer's e flute tab ("costing sheet all in one-1.xlsx") as a fixture.

1. The reference formulas, written out in plain arithmetic, reproduce his rates (500's cell shows 33.76 because his
   wastage formula counts basic twice; the intended value is 19.08). This test passes now: it pins the target.
2. The engine, given his inputs in the summaries and his sheet size, must reproduce them. It cannot yet: the summary
   paths are built in P1 and the sheet override in P3. Marked expectedFailure; phase P4 removes the mark.
"""
import copy, os, sys, unittest
os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pricing

EXPECTED = {500: 19.08, 1000: 15.57, 10000: 6.11, 100000: 5.24}

# his rows: ups, sheet D x L (mm), conversion ₹/kg ("con cost"), print ₹ a sheet, punching ₹ a sheet, wastage %, profit %
ROWS = {
    500:    dict(ups=1, D=300, L=534, conv=20, print_sheet=4200 / 500, punch=2, waste=10, profit=20),
    1000:   dict(ups=1, D=300, L=534, conv=17, print_sheet=4200 / 1000, punch=4, waste=10, profit=17),
    10000:  dict(ups=2, D=570, L=534, conv=12, print_sheet=1.6, punch=2, waste=3, profit=12),
    100000: dict(ups=2, D=570, L=534, conv=10, print_sheet=1.6, punch=1, waste=2, profit=10),
}
TOP_RATE, FLUTE_RATE, BOTTOM_RATE = 42, 38, 38      # GY 18 BF top, natural 16 BF flute and bottom, ₹/kg
TOP_GSM, FLUTE_GSM, BOTTOM_GSM, TAKEUP = 150, 120, 150, 1.25


def reference_rate(q):
    """His sheet: paper (area x GSM, flute x take-up) + conversion ₹/kg x weight + print + punching, all a sheet, ÷ ups;
    then wastage % and profit % of that basic, added."""
    r = ROWS[q]
    area_cm2 = (r["D"] / 10) * (r["L"] / 10)
    w = [area_cm2 * g / 1e7 for g in (TOP_GSM, FLUTE_GSM * TAKEUP, BOTTOM_GSM)]
    paper = w[0] * TOP_RATE + w[1] * FLUTE_RATE + w[2] * BOTTOM_RATE
    basic = (paper + sum(w) * r["conv"] + r["print_sheet"] + r["punch"]) / r["ups"]
    return basic * (1 + r["waste"] / 100 + r["profit"] / 100)


class Reference(unittest.TestCase):
    def test_his_formulas_give_his_rates(self):
        for q, want in EXPECTED.items():
            self.assertAlmostEqual(reference_rate(q), want, delta=0.01, msg=q)


def slabs(key, by_qty):
    return [{"min_qty": q, key: v} for q, v in by_qty.items()]


def his_card():
    """His inputs, as the summaries take them (P1): quantity slabs by key, the nodes on summary, plus the paper and grade."""
    return {
        "materials": {"paper_bf": {"16": 38, "18": 42},
                      "grades": {"standard": {"top_gsm": 150, "top_bf": 18, "medium_gsm": 120, "medium_bf": 16, "inner_gsm": 150, "inner_bf": 16}},
                      "wastage": {"mode": "cost", "cost_by_qty": slabs("pct", {1: 10, 1000: 10, 10000: 3, 100000: 2})}},
        "capability": {"flutes": ["E"], "plies": [3], "print_methods": ["none", "flexo"], "styles": ["mailer"]},
        "making": {"conversion_mode": "constant", "conversion_includes_cutting": False, "packing_per_box": 0,
                   "conversion_by_qty": slabs("value", {1: 20, 1000: 17, 10000: 12, 100000: 10})},
        "printing": {"flexo_per_1000": 400, "flexo_makeready": 0, "flexo_plate_per_cm2": 0},     # his ₹0.40 a colour a sheet; plates and make-ready inside
        "step_minimums": {"flexo": 4200},                                                      # his ₹4,200 a job
        "operations": {"die_cut": {"simple_per_sheet_by_qty": slabs("value", {1: 2, 1000: 4, 10000: 2, 100000: 1}), "simple_die": 0}},
        "commercial": {"margin_on": "basic", "margin_pct": 20, "margin_by_qty": slabs("margin_pct", {1: 20, 1000: 17, 10000: 12, 100000: 10})},
        "modes": {"paper_extras": "simple", "punching": "simple", "packing": "simple"},     # the rest are on detail
    }


def his_stocked():
    """His card with the papers he runs stocked (18 BF 150 GSM; 16 BF 120 and 150 GSM), as a factory gives them since 19 Dec."""
    rc = copy.deepcopy(his_card())
    rc["materials"]["papers_stocked"] = {"kraft": {"18": [150], "16": [120, 150]}}
    return rc


class Engine(unittest.TestCase):
    # 20 Dec (decision 2): un-skipped. His typed grade is not read (19 Dec, BOARD_FROM_STOCK); with his papers stocked his 18/16 BF board
    # (BS 6.06) meets Standard (6.0) and is built again (the 18 BF on the inner liner, the same cost)
    # (old 19.08/15.57/6.11/5.24 -> now 19.33/15.82/6.32/5.45 on the default papers; 19.66/16.11/6.55/5.65 with his papers stocked, since
    #  the build picks the cheapest mix that meets the BS)
    # (P4, 13 Dec: the summary paths exist since P1 and the sheet override since P3, so the mark is gone)
    def test_the_engine_reproduces_his_rates(self):
        for q, want in EXPECTED.items():
            r = ROWS[q]
            spec = {"design": "0885", "inner_dims": [210.82, 160.02, 55.88], "quantity": q, "print_method": "flexo", "print_colours": 2,
                    "print_sides": "both", "ply": 3, "flute": "E",
                    "sheet_override": {"sheet_mm": [r["D"], r["L"]], "ups": r["ups"]}}
            got = pricing.quote(spec, his_stocked(), breaks=[q])["selected"]["per_box"]
            self.assertAlmostEqual(got, want, delta=0.02, msg=q)


if __name__ == "__main__":
    unittest.main()
