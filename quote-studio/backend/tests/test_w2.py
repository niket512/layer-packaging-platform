"""13 Dec: offset printed straight on corrugated board, allowance per side by design family, die punching name, debug formula."""
import copy
import unittest
from pathlib import Path

import catalog
import pricing

MAKERS = dict(catalog.DEMO_MAKERS)
JS = (Path(__file__).resolve().parents[2] / "web" / "maker" / "maker.js").read_text()
OFF = {"design": "0427", "inner_dims": [200, 150, 60], "quantity": 1000, "print_method": "offset", "print_colours": 4}      # (fits the offset press)


def card(**cap):
    rc = copy.deepcopy(MAKERS["MK-KAVERI"])
    rc["capability"].update(cap)
    return rc


class OffsetOnBoard(unittest.TestCase):
    def test_offset_with_the_chip_ticked_prints_on_board(self):              # 16 Dec (C1/C2): never litho-lam on corrugated
        self.assertEqual(pricing.quote(OFF, MAKERS["MK-KAVERI"])["spec"]["route"], "corrugated")

    def test_on_offset_stays_on_corrugated_with_no_top_sheet_or_pasting(self):
        q = pricing.quote({**OFF, "material": "corrugated"}, card(offset_on_board=True))
        self.assertTrue(q["can_make"], q.get("cannot"))
        self.assertEqual(q["spec"]["route"], "corrugated")
        keys = {r["key"] for r in q["selected"]["cost_split"]}
        self.assertNotIn("pasting", keys)

    def test_own_rates_change_the_price(self):
        base = card(offset_on_board=True)
        a = pricing.quote({**OFF, "material": "corrugated"}, base)["selected"]["per_box"]
        base["printing"]["board_offset_per_1000"] = 900
        b = pricing.quote({**OFF, "material": "corrugated"}, base)["selected"]["per_box"]
        self.assertGreater(b, a)


class FamilyAllowance(unittest.TestCase):
    MAIL = {"design": "0427", "inner_dims": [250, 180, 80], "quantity": 1000, "print_method": "none"}

    def test_blank_is_todays_thickness(self):
        rc = MAKERS["MK-KAVERI"]
        self.assertIsNone(pricing.family_allowance(rc, pricing.norm_spec(self.MAIL, pricing.full_rate_card(rc))))

    def test_a_family_value_changes_the_outside_and_the_blank(self):
        rc = copy.deepcopy(MAKERS["MK-KAVERI"])
        a = pricing.quote(self.MAIL, rc)
        rc.setdefault("geometry", {}).setdefault("allowance_by_family", {})["mailer"] = {"3": 5}
        b = pricing.quote(self.MAIL, rc)
        self.assertNotEqual(a["geometry"]["outer_mm"], b["geometry"]["outer_mm"])
        self.assertNotEqual(a["selected"]["per_box"], b["selected"]["per_box"])

    def test_slotted_boxes_ignore_it(self):
        rc = copy.deepcopy(MAKERS["MK-KAVERI"])
        rc.setdefault("geometry", {})["allowance_by_family"] = {f: {"3": 9} for f in ("mailer", "tray", "tuck", "sleeve")}
        sp = {"design": "0201", "inner_dims": [300, 200, 150], "quantity": 1000, "print_method": "none"}
        self.assertEqual(pricing.quote(sp, rc)["selected"]["per_box"], pricing.quote(sp, MAKERS["MK-KAVERI"])["selected"]["per_box"])


class Rest(unittest.TestCase):
    def test_die_punching_name_and_place(self):
        self.assertEqual(next(o for o in catalog.OPERATIONS if o["key"] == "die_cut")["label"], "Die punching (flat die)")
        sec = next(s for s in catalog.RATE_SECTIONS if s["id"] == "machines_corrugated")
        self.assertIn("die_cut", sec["op_keys"])

    def test_debug_formula_on_quote_a_job(self):
        # 13 Dec: the working is shown as equations inside "How this price is built" (pricing.debug_trace)
        self.assertNotIn("formulaBox(", JS)
        self.assertIn("q.debug_by_qty", JS)
        self.assertIn("'How this price is built'", JS)


if __name__ == "__main__":
    unittest.main()
