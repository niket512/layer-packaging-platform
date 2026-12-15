"""Fix plan phase T5 (QUOTATION_FIX_PLAN_2026-12-13): litho-lam sits with the corrugated printing step. The factory-screen tick is under
Corrugated board; the Quotation section, its top sheet price and its set-up sheets row follow; offset shows beside it. UI only.
Proved against quote-studio-snapshots/2026-12-13-before-t5/. Run from quote-studio/backend."""
import copy
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
import catalog  # noqa: E402
import pricing  # noqa: E402
from test_fixes import RSC, MAILER, saved_cards  # noqa: E402
from test_material_layer import SNAP_RUNNER, essentials, reference_specs  # noqa: E402

SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-13-before-t5" / "backend"
JS = (ROOT / "web" / "maker" / "maker.js").read_text()
SEC = {s["id"]: s for s in catalog.RATE_SECTIONS}
DEMOS = dict(catalog.DEMO_MAKERS)
MAILER_LITHO = {"style": "mailer", "inner_dims": [309, 223, 49], "ply": 3, "flute": "E", "print_method": "offset", "print_colours": 4,
                "finish": "gloss_lam", "quantity": 1000, "material": "carton", "backing": "flute"}


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-T5 code not found")
class ZeroPriceChange(unittest.TestCase):
    def test_every_card_and_brief_prices_as_before(self):
        cards = [rc for _m, rc in catalog.DEMO_MAKERS] + [rc for _n, rc in saved_cards()]
        js = [(sp, rc) for rc in cards for sp in reference_specs() + [RSC, MAILER, MAILER_LITHO]]
        r = subprocess.run([sys.executable, "-c", SNAP_RUNNER], input=json.dumps([[sp, rc] for sp, rc in js]), capture_output=True,
                           text=True, cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=1200)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        made = 0
        for (sp, rc), old in zip(js, json.loads(r.stdout)):
            with self.subTest(spec=sp.get("design") or sp.get("style"), maker=rc["profile"].get("name")):
                self.assertEqual(essentials(pricing.quote(sp, rc)), essentials(old))
            made += bool(old.get("can_make"))
        self.assertGreater(made, 100)


class Homes(unittest.TestCase):
    def homes(self, rc):
        return {i: catalog.section_home(SEC[i], rc) for i in ("litholam", "wastage_corrugated", "board", "offset")}

    def test_litho_lam_is_in_the_corrugated_tab_for_a_corrugated_factory(self):
        h = self.homes(pricing.card_for_form(DEMOS["MK-KAVERI"]))
        self.assertEqual((h["litholam"], h["wastage_corrugated"], h["offset"]), ("corrugated", "corrugated", "carton"))

    def test_litho_only_factory_keeps_it_in_mono_carton(self):
        rc = copy.deepcopy(pricing.card_for_form(DEMOS["MK-KAVERI"]))
        rc["capability"].update(materials=["carton"], carton_backings=["flute"])
        h = self.homes(rc)
        self.assertEqual((h["litholam"], h["wastage_corrugated"], h["board"]), ("carton", "carton", "carton"))

    def test_card_only_factory_has_no_litho_lam(self):
        rc = copy.deepcopy(pricing.card_for_form(DEMOS["MK-KAVERI"]))
        rc["capability"].update(materials=["carton"], carton_backings=["card"])
        self.assertIsNone(self.homes(rc)["litholam"])

    def test_the_top_sheet_price_and_setup_sheets_moved(self):
        where = {f[0]: s["id"] for s in catalog.RATE_SECTIONS for f in s["fields"]}
        self.assertNotIn("materials.top_sheet_per_kg", where)                 # 16 Dec: never read, so never asked
        self.assertEqual(where["making.litholam_setup_sheets"], "wastage_corrugated")
        self.assertEqual(SEC["litholam"]["title"], "Litho-lam (offset top sheet)")


class FactoryTick(unittest.TestCase):
    def fields(self, rc):
        return [f[0] + "@" + s["id"] for s in catalog.RATE_SECTIONS if s["view"] == "factory" for f in s["fields"]
                if f[0] == "capability.carton_backings" and catalog.shown(f[4] if len(f) > 4 else "", rc)]

    def test_one_control_shows_at_a_time(self):
        kav = pricing.card_for_form(DEMOS["MK-KAVERI"])
        self.assertEqual(self.fields(kav), ["capability.carton_backings@make"])     # 16 Dec (M1): Card / On flute, for any carton factory
        nan = pricing.card_for_form(DEMOS["MK-NANDI"])
        self.assertEqual(self.fields(nan), [])                        # no mono cartons: not asked
        rc = copy.deepcopy(kav)
        rc["capability"].update(materials=["carton"], carton_backings=["flute"])
        self.assertEqual(self.fields(rc), ["capability.carton_backings@make"])      # no corrugated: the What you make list holds it

    def test_the_not_contains_gate(self):
        rc = pricing.card_for_form(DEMOS["MK-KAVERI"])
        self.assertTrue(catalog.shown("capability.materials!~foo", rc))
        self.assertFalse(catalog.shown("capability.materials!~corrugated", rc))


class PageFiles(unittest.TestCase):
    def test_page_markers(self):
        for needle in ("backing_tick:", "!~", "const ALSO_CORRUGATED", "'litholam', 'offset'"):
            self.assertIn(needle, JS)
        for gone in ("Litho-lam is printed offset", "Tick litho-lam under Corrugated board"):       # 16 Dec: stale since litho-lam left corrugated
            self.assertNotIn(gone, JS)


if __name__ == "__main__":
    unittest.main()
