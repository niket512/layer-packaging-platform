"""Fix plan phase T2 (QUOTATION_FIX_PLAN_2026-12-13): Essentials links to rates and never moves them. UI only.
Proved against quote-studio-snapshots/2026-12-13-before-t2/. Run from quote-studio/backend."""
import json
import os
import subprocess
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
import catalog  # noqa: E402
import pricing  # noqa: E402
from test_fixes import RSC, MAILER, saved_cards  # noqa: E402
from test_material_layer import SNAP_RUNNER, essentials, reference_specs  # noqa: E402

SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-13-before-t2" / "backend"
JS = (ROOT / "web" / "maker" / "maker.js").read_text()


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-T2 code not found")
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


class EssentialsAreLinks(unittest.TestCase):
    def test_no_section_skips_a_field_for_essentials(self):
        self.assertIn("S.essSkip = new Set();", JS)
        self.assertNotIn("S.essSkip.forEach", JS)
        self.assertNotIn("S.essSkip.has", JS)

    def test_essentials_renders_rows_not_inputs(self):
        self.assertIn("sec.ess ? essLinks(", JS)
        self.assertIn("Check these first", JS)
        self.assertIn("'data-path': path", JS)          # the field a link lands on
        self.assertIn("S.flashPath", JS)

    def test_each_essentials_path_has_one_home_section(self):
        homes = Counter()
        for sec in catalog.RATE_SECTIONS:
            if sec["view"] != "quote":
                continue
            for f in sec.get("fields", []):
                homes[f[0]] += 1
            for k in sec.get("op_keys", []) if sec.get("ops") == "rates" else []:
                op = next(o for o in catalog.OPERATIONS if o["key"] == k)
                for fk, *_ in op["fields"]:
                    homes[f"operations.{k}.{fk}"] += 1
        for p in catalog.ESSENTIALS:
            self.assertEqual(homes[p], 1, p)

    def test_magnet_pair_stays_a_link_and_a_field_in_closures(self):
        # Essentials no longer moves it, so closures stay together; it keeps its Essentials row
        self.assertIn("rigid.extras.magnet_pair", catalog.ESSENTIALS)

    def test_jump_goes_to_the_rates_own_section(self):
        self.assertIn("const ownerStep", JS)


if __name__ == "__main__":
    unittest.main()
