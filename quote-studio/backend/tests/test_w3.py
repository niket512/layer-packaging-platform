"""13 Dec: unticking Mono carton stops its fields being asked; punching = make-ready + run + segregation, by quantity; the debug formula."""
import copy
import unittest
from pathlib import Path

import catalog
import pricing

MAKERS = dict(catalog.DEMO_MAKERS)
JS = (Path(__file__).resolve().parents[2] / "web" / "maker" / "maker.js").read_text()


class CartonUntick(unittest.TestCase):
    def test_a_saved_backing_does_not_keep_carton_fields_asked(self):
        rc = copy.deepcopy(MAKERS["MK-LAKEVIEW"])
        rc["capability"]["carton_backings"] = ["card", "flute"]
        rc["capability"]["materials"] = ["corrugated"]                 # Mono carton unticked; its backing list is still saved
        need = [p for p, _ in catalog.onboarding_needed(rc)]
        self.assertNotIn("materials.top_sheet_per_kg", need)
        self.assertFalse(catalog.shown("capability.carton_backings~flute", rc))

    def test_retick_brings_them_back(self):
        rc = copy.deepcopy(MAKERS["MK-LAKEVIEW"])
        rc["capability"].update(materials=["corrugated", "carton"], carton_backings=["card", "flute"])
        self.assertTrue(catalog.shown("capability.carton_backings~flute", rc))

    def test_page_uses_the_same_rule(self):
        self.assertIn("p === 'capability.carton_backings' && !madeTypes().includes('carton') ? []", JS)


class Punching(unittest.TestCase):
    SP = {"design": "0427", "inner_dims": [250, 180, 80], "quantity": 1000, "print_method": "none"}

    def test_segregation_adds_and_blank_is_as_before(self):
        rc = copy.deepcopy(MAKERS["MK-KAVERI"])
        a = pricing.quote(self.SP, rc)["selected"]["per_box"]
        rc["operations"]["die_cut"]["segregation_per_1000"] = 200
        self.assertAlmostEqual(pricing.quote(self.SP, rc)["selected"]["per_box"] - a, 0.2, delta=0.05)

    def test_make_ready_and_segregation_tier_by_quantity(self):
        self.assertEqual(pricing.QTY_RATE_PATHS["operations.die_cut.setup"], "boxes")
        self.assertEqual(pricing.QTY_RATE_PATHS["operations.die_cut.segregation_per_1000"], "boxes")
        labels = [f[1] for f in next(o for o in catalog.OPERATIONS if o["key"] == "die_cut")["fields"]]
        for l in ("Make-ready", "Punching run", "Segregation"):
            self.assertIn(l, labels)


class Formula(unittest.TestCase):
    def test_steps(self):                     # 13 Dec: the steps now come from the engine (pricing.debug_trace), as equations
        import copy, server
        rc = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        s, _ = server.test_brief({"design": "0201", "inner_dims": [300, 200, 150], "quantity": 1000, "print_method": "flexo", "print_colours": 1}, rc)
        q = pricing.quote(s, rc)
        titles = [x["title"] for x in pricing.debug_trace(q, q["spec"], pricing.full_rate_card(rc))]
        self.assertEqual(titles, ["Variables used", "Costing by node", "1 · Box size", "2 · Sheet and ups", "3 · Board per m²", "4 · Sheets", "5 · Material cost",          # 16 Dec (PRICE_WORKING_MATRIX W1): one title on every box type
                                  "6 · Cost of each step", "7 · Margin and price", "8 · Order"])

    def test_corrugation_and_machines_are_conversion(self):
        for k in ("corrugation", "cutting", "joining", "sheet_pasting"):
            self.assertIn(f"{k}: 'conv'", JS)


if __name__ == "__main__":
    unittest.main()
