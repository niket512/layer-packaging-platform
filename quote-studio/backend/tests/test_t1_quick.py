"""Fix plan phase T1 (QUOTATION_FIX_PLAN_2026-12-13): GSM chip padding, no "Same price for every BF", slotting as one combined
rate only (machine by machine kept for a card already set up that way), "By quantity" only in the step sections. UI only.
Proved against quote-studio-snapshots/2026-12-13-before-t1/. Run from quote-studio/backend."""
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

SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-13-before-t1" / "backend"
JS = (ROOT / "web" / "maker" / "maker.js").read_text()
CSS = (ROOT / "web" / "maker" / "maker.css").read_text()


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-T1 code not found")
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


class PageFiles(unittest.TestCase):
    def test_white_top_fill_is_gone(self):
        self.assertNotIn("Same price for every BF", JS)
        self.assertNotIn("Fill all", JS)

    def test_gsm_chip_has_padding(self):
        rule = [l for l in CSS.splitlines() if l.startswith(".gtap.static")][0]
        self.assertNotIn("padding: 0;", rule)
        self.assertIn("padding: 0 10px", rule)

    def test_slot_switch_only_for_machine_cards(self):
        self.assertIn("if (mode === 'combined') return null", JS)
        self.assertNotIn("Use one combined rate instead", JS)                  # 16 Dec (FACTORY_FIRST F10): machines are switched in Factory
        self.assertIn("Change your slotting machines in Factory → Machines you run", JS)
        self.assertNotIn("[['combined', 'One combined rate'], ['machines', 'Machine by machine']]", JS)

    def test_by_quantity_is_off_in_essentials_and_monthly(self):
        self.assertIn("if (tiersOff && !tiers().length) return node;", JS)
        self.assertGreaterEqual(JS.count("tiersOff = true") + JS.count("tiersOff = !!sec.ess"), 2)

    def test_no_demo_is_in_machine_mode(self):
        for name, rc in catalog.DEMO_MAKERS:
            ops = rc.get("operations", {})
            self.assertFalse(any(ops.get(k, {}).get("offered") for k in ("cutter_creaser", "slotter", "creaser", "printer_slotter")), name)


if __name__ == "__main__":
    unittest.main()
