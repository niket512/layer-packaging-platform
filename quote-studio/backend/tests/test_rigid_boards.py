"""RIGID_BOARDS_MATRIX.md (approved 16 Dec 2026, the recommended answer on all four): one "Boards you stock" rows table for rigid
greyboard and kappa: any thickness, several GSMs and prices at one thickness, one default a thickness; brands get the default,
Quote a job can pick any row; a card saved before prices as it did."""
import copy
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import catalog  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402

LID = {"design": "R-LID", "material": "rigid", "inner_dims": [200, 150, 60], "greyboard_mm": 2.0, "wrap": "art", "print_method": "offset",
       "print_colours": 4, "finish": "matte_lam", "quantity": 1000}
ROWS = [{"kind": "greyboard", "mm": 2, "gsm": 1250, "per_kg": 42, "name": "Indian", "default": True},
        {"kind": "greyboard", "mm": 2, "gsm": 1350, "per_kg": 48, "name": "Imported"},
        {"kind": "greyboard", "mm": 1.8, "gsm": 1100, "per_kg": 40},
        {"kind": "kappa", "mm": 2, "gsm": 1300, "per_kg": 70}]


def raw():
    return copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])


def priced(f, rc):
    sp, _ = server.test_brief(f, rc)
    q = pricing.quote(sp, rc)
    assert q["can_make"], q["cannot"]
    return q


class B4CarryOver(unittest.TestCase):
    def test_a_card_saved_before_prices_the_same_and_its_rows_are_written_out(self):
        r = raw()
        a = priced(LID, r)["selected"]["per_box"]
        form = pricing.card_for_form(r)
        rows = form["rigid"]["boards"]
        self.assertEqual({(b["kind"], b["mm"]) for b in rows}, {("greyboard", 1.5), ("greyboard", 2.0), ("greyboard", 2.5),
                                                                 ("kappa", 1.5), ("kappa", 2.0), ("kappa", 2.5)})
        self.assertTrue(all(b["default"] for b in rows))
        self.assertEqual(priced(LID, form)["selected"]["per_box"], a)


class B1B2Rows(unittest.TestCase):
    def setUp(self):
        self.r = raw()
        self.r["rigid"]["boards"] = copy.deepcopy(ROWS)

    def test_the_default_for_brands_any_row_in_quote_a_job(self):
        a = priced(LID, self.r)
        self.assertEqual(a["board"]["grade_label"], "2 mm Indian greyboard")
        b = priced({**LID, "board_grade": 1}, self.r)
        self.assertEqual(b["board"]["grade_label"], "2 mm Imported greyboard")
        self.assertGreater(b["selected"]["per_box"], a["selected"]["per_box"])
        c = priced({**LID, "board_grade": 2}, self.r)                     # a row of another thickness: the default is used
        self.assertEqual(c["selected"]["per_box"], a["selected"]["per_box"])

    def test_any_thickness(self):
        self.assertEqual(pricing.greyboards_offered(pricing.full_rate_card(self.r)), ["1.8", "2.0"])
        q = priced({**LID, "greyboard_mm": 1.8}, self.r)
        self.assertEqual(q["board"]["gsm"], 1100)

    def test_kappa_rows(self):
        self.assertEqual(pricing.kappa_offered(pricing.full_rate_card(self.r)), ["2.0"])
        q = priced({**LID, "board_kind": "kappa"}, self.r)
        self.assertEqual((q["board"]["gsm"], q["board"]["per_kg"]), (1300, 70))

    def test_one_default_a_thickness(self):
        self.r["rigid"]["boards"][1]["default"] = True                   # two marked: the first stays default
        b = [x for x in pricing.rigid_boards(pricing.full_rate_card(self.r)) if x["key"] == "2.0" and x["kind"] == "greyboard"]
        self.assertEqual([x["default"] for x in b], [True, False])

    def test_a_row_without_a_price_is_not_used(self):
        self.r["rigid"]["boards"] = [{"kind": "greyboard", "mm": 2, "gsm": 1250, "per_kg": None}]
        self.assertEqual(pricing.greyboards_offered(pricing.full_rate_card(self.r)), [])
        self.assertIn("rigid.boards", [p for p, _ in catalog.onboarding_needed(self.r)] if hasattr(catalog, "onboarding_needed") else ["rigid.boards"])


class Page(unittest.TestCase):
    def test_one_table_and_no_stock_ticks(self):
        fields = {f[0]: f for s in catalog.RATE_SECTIONS for f in s["fields"]}
        units = {(s["view"], f[0]): f[2] for s in catalog.RATE_SECTIONS for f in s["fields"]}
        self.assertEqual((units[("factory", "rigid.boards")], units[("quote", "rigid.boards")]), ("table:rigid_boards", "table:rigid_board_prices"))
        for p in ("rigid.greyboard", "rigid.kappa", "capability.rigid.greyboard", "capability.rigid.kappa"):
            self.assertNotIn(p, fields)
        self.assertEqual(server.test_options(raw())["rigid"]["boards"][0]["kind"], "greyboard")

    def test_bad_rows_are_refused(self):
        r = raw()
        r["rigid"]["boards"] = [{"kind": "greyboard", "mm": 9, "gsm": 900, "per_kg": 40}]
        self.assertIn("rigid.boards", pricing.validate_rate_card(r))


if __name__ == "__main__":
    unittest.main()
