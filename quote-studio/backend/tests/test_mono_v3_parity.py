"""Mono carton v3: his costing sheet rebuilt ONLY from the new v3 keys must price his job at his PO rate (mono+e flute!E69 = Rs 1.5105):
a 400 GSM crash-lock carton, 91 x 19.5 x 78 mm, 1 colour, varnish, 12 up on his 523 x 747 mm sheet."""
import os
import sys
import unittest

os.environ.setdefault("QS_QUIET", "1")
os.environ["OPENAI_API_KEY"] = ""
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pricing  # noqa: E402

SHEET_IN = [523 / 25.4, 747 / 25.4]
JOB = {"design": "0713", "material": "carton", "backing": "card", "carton_board": "wb", "carton_gsm": 400, "inner_dims": [91, 19.5, 78],
       "print_method": "offset", "print_colours": 1, "finish": "varnish", "print_sides": "outside"}


def v3_card(margin=10):
    return {"capability": {"styles": ["tuck_end", "crash_lock"], "print_methods": ["none", "offset"], "max_colours": 4, "finishes": ["none", "varnish"],
                           "extras": [], "materials": ["carton"], "carton_backings": ["card"], "press_sheets_in": [SHEET_IN],
                           "press_max_mm": [1016, 762], "min_qty": 1},
            "carton": {"boards": {"wb": {"label": "400 GSM duplex", "gsm": [400], "per_kg": 60, "offered": True}, "gd2": {"offered": False},
                                  "fbb": {"offered": False}},
                       "min_qty": 1, "glue_per_box_by_qty": [{"min_qty": 1, "value": 0.30}], "glue_includes_cutting": True, "glue_flap_mm": 13,
                       "layout": {"trim_mm": 3, "gap_mm": 0, "gripper_mm": 10},
                       "die_cut": {"simple_per_sheet_by_qty": [{"min_qty": 1, "value": 0}], "simple_die": 0}},
            "modes": {"carton_glue": "simple", "carton_die": "simple"},
            "printing": {"offset_per_1000": 1000, "offset_makeready": 0, "offset_plate": 0},   # ₹1 a sheet, one colour = ₹1,000 per 1,000; no make-ready or plate on a running contract
            "finishing": {"varnish_per_m2": 0.25, "coat_unit": "sqin100"},           # ₹0.25 per 100 sq in
            "operations": {"die_cut": {"offered": True}, "side_glue": {"offered": True}, "lock_bottom": {"offered": True}, "strip": {"offered": True}},
            "making": {"packing_per_box": 0},
            "commercial": {"margin_pct": margin, "margin_on": "cost", "tooling": "separate", "credit_days": 60, "interest_pct_year": 10},
            "materials": {"wastage": {"mode": "cost", "cost_pct": 4, "cost_base": "board"}, "scrap_per_kg": 8, "scrap_recovery_pct": 95},
            "other_charges": [{"name": "Transport and go-down", "basis": "kg", "inr": round(2.5 * 0.96 / 1.10, 4)}]}     # ₹2.5/kg of net board, his profit excludes it


def price(card, q=10000):
    r = pricing.quote({**JOB, "quantity": q}, pricing.full_rate_card(card), breaks=[q])
    assert r["can_make"], r.get("cannot")
    return r


class Parity(unittest.TestCase):
    def test_his_job_prices_at_his_po_rate(self):
        r = price(v3_card())
        self.assertEqual(r["layout"]["ups"], 12)
        self.assertAlmostEqual(r["selected"]["per_box"], 1.5105, delta=0.0105)

    def test_with_his_return_on_material_in_the_margin(self):
        # his ROI (10% a year for 60 days on the material) is part of the margin %, as the model says: 10% + 0.9%
        r = price(v3_card(10.9))
        self.assertAlmostEqual(r["selected"]["per_box"], 1.5105, delta=0.0055)

    def test_every_line_is_where_the_model_puts_it(self):
        labels = {x["label"] for x in price(v3_card())["selected"]["cost_split"]}
        for want in ("Carton board", "Punching + pasting", "Print", "Finishing", "Wastage", "Transport and go-down", "Interest on credit", "Margin"):
            self.assertIn(want, labels)

    def test_a_blank_new_card_has_no_hidden_fixed_costs(self):
        r = price(v3_card(), q=500)
        self.assertEqual(r["selected"]["one_time_total"], 0)          # no plate, no die: he doesn't charge them on a running contract


if __name__ == "__main__":
    unittest.main()
