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
    def test_steps(self):
        for t in ("1 · Size and sheet", "2 · Sheets", "3 · Each step", "4 · Per box", "5 · Order"):
            self.assertIn(t, JS)
        self.assertIn("...splitGroups(parts.filter(r => r.key !== 'margin'), S.testType)", JS)       # conversion grouped as on a costing sheet

    def test_corrugation_and_machines_are_conversion(self):
        for k in ("corrugation", "cutting", "joining", "sheet_pasting"):
            self.assertIn(f"{k}: 'conv'", JS)


if __name__ == "__main__":
    unittest.main()
