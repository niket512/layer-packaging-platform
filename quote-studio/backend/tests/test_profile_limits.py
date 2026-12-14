"""Factory profile and machine limits (BUILD_PLAN_2026-12-13 phase 5): certifications, testing lab, samples,
and the largest/smallest sheet or box each machine takes. Information only: nothing here reaches a price. Proved against
quote-studio-snapshots/2026-12-13-before-profile/ and by filling every field in and pricing again. Run from quote-studio/backend."""
import copy
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["OPENAI_API_KEY"] = ""

import catalog  # noqa: E402
import pricing  # noqa: E402
from test_fixes import RSC, MAILER, saved_cards  # noqa: E402
from test_material_layer import SNAP_RUNNER, essentials, reference_specs  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-13-before-profile" / "backend"
INFO = {e["key"]: e for e in json.loads((ROOT / "web" / "maker" / "field_info.json").read_text())}
NEW = ("profile.certifications", "profile.testing_lab", "profile.samples",
       "capability.diecut_max_mm", "carton.folder_gluer.min_mm", "carton.folder_gluer.max_mm",
       "rigid.machine.min_mm", "rigid.machine.max_mm")
RIGID = {"design": "R-LID", "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art",
         "print_method": "offset", "print_colours": 4, "finish": "matte_lam", "quantity": 1000}
TUCK = {"design": "TUCK", "material": "carton", "backing": "card", "carton_board": "gd2", "carton_gsm": 300,
        "inner_dims": [60, 60, 150], "quantity": 2000, "print_method": "offset", "print_colours": 4}


def filled(rc):
    """A card with every new field set."""
    rc = copy.deepcopy(rc)
    rc["profile"].update(certifications=["fsc", "iso9001", "food"], testing_lab=True, samples=["plotter", "printed"])
    rc["capability"]["diecut_max_mm"] = [1400, 1000]
    rc["carton"]["folder_gluer"].update(min_mm=[60, 120], max_mm=[800, 1000])
    rc["rigid"]["machine"].update(min_mm=[60, 60], max_mm=[500, 400])
    return rc


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-profile code not found")
class ZeroPriceChange(unittest.TestCase):
    def test_every_card_and_brief_prices_as_before(self):
        cards = [rc for _m, rc in catalog.DEMO_MAKERS] + [rc for _n, rc in saved_cards()]
        js = [(sp, rc) for rc in cards for sp in reference_specs() + [RSC, MAILER, TUCK, RIGID]]
        r = subprocess.run([sys.executable, "-c", SNAP_RUNNER], input=json.dumps([[sp, rc] for sp, rc in js]), capture_output=True,
                           text=True, cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=1200)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        made = 0
        for (sp, rc), old in zip(js, json.loads(r.stdout)):
            with self.subTest(spec=sp.get("design"), maker=rc["profile"].get("name")):
                self.assertEqual(essentials(pricing.quote(sp, rc)), essentials(old))
            made += bool(old.get("can_make"))
        self.assertGreater(made, 500)


class InformationOnly(unittest.TestCase):
    def test_filling_every_field_in_moves_no_price(self):
        for name, rc in catalog.DEMO_MAKERS:
            base, full = pricing.full_rate_card(rc), pricing.full_rate_card(filled(pricing.full_rate_card(rc)))
            for sp in reference_specs() + [RSC, MAILER, TUCK, RIGID]:
                with self.subTest(maker=name, spec=sp.get("design")):
                    self.assertEqual(essentials(pricing.quote(sp, full)), essentials(pricing.quote(sp, base)))

    def test_values_survive_the_rate_card_merge(self):
        rc = pricing.full_rate_card(filled(pricing.full_rate_card({})))
        self.assertTrue(rc["profile"]["testing_lab"])
        self.assertEqual(rc["profile"]["certifications"], ["fsc", "iso9001", "food"])
        self.assertEqual(rc["carton"]["folder_gluer"]["max_mm"], [800, 1000])
        self.assertEqual(rc["rigid"]["machine"]["min_mm"], [60, 60])
        self.assertEqual(rc["capability"]["diecut_max_mm"], [1400, 1000])

    def test_blank_by_default(self):
        d = pricing.full_rate_card({})
        self.assertEqual((d["profile"]["certifications"],
                          d["profile"]["testing_lab"], d["profile"]["samples"]), ([], False, []))
        for v in (d["capability"]["diecut_max_mm"], d["carton"]["folder_gluer"]["min_mm"], d["carton"]["folder_gluer"]["max_mm"],
                  d["rigid"]["machine"]["min_mm"], d["rigid"]["machine"]["max_mm"]):
            self.assertIsNone(v)
        self.assertEqual(pricing.validate_rate_card({}), [])
        self.assertEqual(pricing.validate_rate_card(filled(pricing.full_rate_card({}))), [])


class Validation(unittest.TestCase):
    def bad(self, **parts):
        return pricing.validate_rate_card(parts)

    def test_sizes_are_two_positive_numbers(self):
        self.assertIn("capability.diecut_max_mm", self.bad(capability={"diecut_max_mm": [0, 900]}))
        self.assertIn("capability.diecut_max_mm", self.bad(capability={"diecut_max_mm": [900]}))
        self.assertIn("capability.diecut_max_mm", self.bad(capability={"diecut_max_mm": "big"}))
        self.assertIn("carton.folder_gluer.min_mm", self.bad(carton={"folder_gluer": {"min_mm": [-1, 5]}}))
        self.assertIn("carton.folder_gluer.max_mm", self.bad(carton={"folder_gluer": {"max_mm": [True, 5]}}))
        self.assertIn("rigid.machine.min_mm", self.bad(rigid={"machine": {"min_mm": [5, "x"]}}))
        self.assertIn("rigid.machine.max_mm", self.bad(rigid={"machine": {"max_mm": [5]}}))
        self.assertEqual(self.bad(rigid={"machine": {"max_mm": [500, 400]}}), [])

    def test_profile_values(self):
        self.assertIn("profile.certifications", self.bad(profile={"certifications": ["fsc", "halal"]}))
        self.assertIn("profile.samples", self.bad(profile={"samples": ["email"]}))
        self.assertIn("profile.testing_lab", self.bad(profile={"testing_lab": "yes"}))
        self.assertEqual(self.bad(profile={"testing_lab": True, "samples": ["none"]}), [])


class Fields(unittest.TestCase):
    def test_placement_and_explanations(self):
        where = {f[0]: (s["id"], s.get("tab"), s["view"]) for s in catalog.RATE_SECTIONS for f in s["fields"]}
        for k in ("profile.certifications", "profile.testing_lab", "profile.samples"):
            self.assertEqual(where[k], ("profile", None, "factory"), k)
        self.assertEqual(where["capability.diecut_max_mm"], ("machines_corrugated", "corrugated", "factory"))   # 15 Dec (Factory matrix F4): with its machine
        self.assertEqual(where["carton.folder_gluer.min_mm"], ("machines_carton", "carton", "factory"))
        self.assertEqual(where["carton.folder_gluer.max_mm"], ("machines_carton", "carton", "factory"))
        self.assertEqual(where["rigid.machine.min_mm"], ("rigid_make", "rigid", "factory"))      # 15 Dec (rigid v1): set once, in Factory → Rigid boxes
        self.assertEqual(where["rigid.machine.max_mm"], ("rigid_make", "rigid", "factory"))
        for k in NEW:
            self.assertIn(k, INFO, k)
            self.assertLessEqual(len(INFO[k]["text"].split()), 35, k)

    def test_choices_for_the_new_pickers(self):
        ch = catalog.payload()["choices"]
        self.assertEqual(set(ch["certification"]), {"fsc", "iso9001", "food", "pharma", "other"})
        self.assertEqual(set(ch["sample"]), {"plotter", "printed", "none"})

    def test_machine_limits_show_only_with_their_machine(self):
        kav = pricing.full_rate_card(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])        # card cartons; rigid boxes by hand
        self.assertEqual(kav["capability"]["rigid"]["make"], "hand")
        shown = catalog.visible_fields(kav, "factory")
        for k in ("carton.folder_gluer.min_mm", "carton.folder_gluer.max_mm"):
            self.assertIn(k, catalog.visible_fields(kav, "factory"), k)
        for k in ("rigid.machine.min_mm", "rigid.machine.max_mm"):                  # no machine line: no limits asked
            self.assertNotIn(k, shown, k)
        for make in ("machine", "both"):
            line = copy.deepcopy(kav)
            line["capability"]["rigid"]["make"] = make
            shown = catalog.visible_fields(line, "factory")
            for k in ("rigid.machine.min_mm", "rigid.machine.max_mm"):
                self.assertIn(k, shown, (make, k))
        flexo = pricing.full_rate_card(dict(catalog.DEMO_MAKERS)["MK-NANDI"])        # corrugated only
        self.assertNotIn("carton.folder_gluer.min_mm", catalog.visible_fields(flexo, "factory"))
        self.assertIn("capability.diecut_max_mm", catalog.visible_fields(flexo, "factory"))


if __name__ == "__main__":
    unittest.main()
