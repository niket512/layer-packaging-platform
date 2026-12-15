"""Fix plan phase T4 (QUOTATION_FIX_PLAN_2026-12-13): every Quotation tab lists the printing methods its box type uses; digital and
screen leave "For every box type"; Offset ticked with no carton or rigid tab gets a note. UI only.
Proved against quote-studio-snapshots/2026-12-13-before-t4/. Run from quote-studio/backend."""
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

SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-13-before-t4" / "backend"
JS = (ROOT / "web" / "maker" / "maker.js").read_text()
SEC = {s["id"]: s for s in catalog.RATE_SECTIONS}
DEMOS = dict(catalog.DEMO_MAKERS)


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-T4 code not found")
class ZeroPriceChange(unittest.TestCase):
    def test_every_card_and_brief_prices_as_before(self):
        cards = [rc for _m, rc in catalog.DEMO_MAKERS] + [rc for _n, rc in saved_cards()]
        js = [(sp, rc) for rc in cards for sp in reference_specs() + [RSC, MAILER]]
        r = subprocess.run([sys.executable, "-c", SNAP_RUNNER], input=json.dumps([[sp, rc] for sp, rc in js]), capture_output=True,
                           text=True, cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=1200)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        for (sp, rc), old in zip(js, json.loads(r.stdout)):
            with self.subTest(spec=sp.get("design"), maker=rc["profile"].get("name")):
                self.assertEqual(essentials(pricing.quote(sp, rc)), essentials(old))


class Homes(unittest.TestCase):
    def test_digital_and_screen_left_the_common_tab(self):
        for i in ("digital", "screen"):
            self.assertEqual(SEC[i]["tab"], "corrugated")
            self.assertEqual(SEC[i]["also"], ["carton", "rigid"])

    def test_a_corrugated_factory_gets_digital_and_screen_in_its_own_tab(self):
        rc = pricing.card_for_form(DEMOS["MK-NANDI"])
        for i in ("digital", "screen"):
            self.assertEqual(catalog.section_home(SEC[i], rc), "corrugated")

    def test_a_carton_only_or_rigid_only_factory_still_sees_them(self):
        base = pricing.card_for_form(DEMOS["MK-KAVERI"])
        import copy
        for keep, expect in (("carton", "carton"), ("rigid", "rigid")):
            rc = copy.deepcopy(base)
            rc["capability"]["materials"] = [keep]
            if keep == "carton":
                rc["capability"]["carton_backings"] = ["card"]
            for i in ("digital", "screen"):
                self.assertEqual(catalog.section_home(SEC[i], rc), expect, (keep, i))

    def test_printing_sections_are_not_in_for_every_box_type(self):
        self.assertNotIn("digital", [s["id"] for s in catalog.RATE_SECTIONS if s.get("tab") == "common"])


class PageFiles(unittest.TestCase):
    def test_printing_group_and_borrowed_sections(self):
        for needle in ("const PRINT_ORDER", "const PRINT_BORROW", "borrowedFrom", "'Printing'", "printing: true"):
            self.assertIn(needle, JS)
        self.assertIn("carton: ['screen'], rigid: ['offset', 'digital_card']", JS)

    def test_offset_note(self):
        self.assertNotIn("Tick litho-lam under Corrugated board", JS)         # 16 Dec: corrugated offset prints on the board on its own
        self.assertIn("title: 'Offset press', intro: 'Prints corrugated board offset.", JS)

    def test_the_rigid_hand_off_no_longer_repeats_printing(self):
        self.assertNotIn("'Offset printing', `${r(g('printing.offset_plate'))}", JS)


if __name__ == "__main__":
    unittest.main()
