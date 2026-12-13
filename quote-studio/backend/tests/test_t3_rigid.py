"""Fix plan phase T3 (QUOTATION_FIX_PLAN_2026-12-13): rigid hand work gets a per-piece | labour-time switch, closures stay together,
rope handles are one fitted rate, the cover liner sits with the wrap paper. UI only.
Proved against quote-studio-snapshots/2026-12-13-before-t3/. Run from quote-studio/backend."""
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

SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-13-before-t3" / "backend"
JS = (ROOT / "web" / "maker" / "maker.js").read_text()
BOOK = {"design": "R-BOOK", "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art", "closure": "magnet",
        "print_method": "offset", "print_colours": 4, "finish": "matte_lam", "quantity": 1000}
HANDLES = {**BOOK, "closure": "handles", "design": "R-LID"}


def sec(i):
    return next(s for s in catalog.RATE_SECTIONS if s["id"] == i)


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-T3 code not found")
class ZeroPriceChange(unittest.TestCase):
    def test_every_card_and_brief_prices_as_before(self):
        cards = [rc for _m, rc in catalog.DEMO_MAKERS] + [rc for _n, rc in saved_cards()]
        js = [(sp, rc) for rc in cards for sp in reference_specs() + [RSC, MAILER, BOOK, HANDLES]]
        r = subprocess.run([sys.executable, "-c", SNAP_RUNNER], input=json.dumps([[sp, rc] for sp, rc in js]), capture_output=True,
                           text=True, cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=1200)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        made = 0
        for (sp, rc), old in zip(js, json.loads(r.stdout)):
            with self.subTest(spec=sp.get("design"), maker=rc["profile"].get("name")):
                self.assertEqual(essentials(pricing.quote(sp, rc)), essentials(old))
            made += bool(old.get("can_make"))
        self.assertGreater(made, 100)


class Catalog(unittest.TestCase):
    def test_closures_sit_together_and_the_liner_moved(self):
        paths = [f[0] for f in sec("rigid_extras")["fields"]]
        self.assertEqual(paths[:3], ["rigid.extras.magnet_pair", "rigid.extras.ribbon", "rigid.extras.rope_handle_pair"])
        self.assertNotIn("rigid.extras.handle_fit", paths)
        self.assertNotIn("rigid.extras.liner_per_m2", paths)
        wrap = [f[0] for f in sec("rigid_wrap")["fields"]]
        self.assertGreater(wrap.index("rigid.extras.liner_per_m2"), wrap.index("rigid.inside.paper_per_m2"))
        self.assertEqual(sec("rigid_extras")["title"], "Closures, linings and inserts")

    def test_rope_handles_are_one_fitted_rate(self):
        f = next(f for f in sec("rigid_extras")["fields"] if f[0] == "rigid.extras.rope_handle_pair")
        self.assertEqual(f[1], "Rope handles, fitted")

    def test_hand_fields_for_both_modes_exist(self):
        paths = {f[0] for f in sec("rigid_hand")["fields"]}
        for p in ("rigid.hand.wrap_per_shell", "rigid.hand.corner_stay_per_shell", "rigid.hand.assembly_per_box",
                  "rigid.hand.labour_day_inr", "rigid.hand.minutes", "rigid.hand.board_cut_setup", "rigid.hand.board_cut_per_piece",
                  "rigid.inside.fit_per_shell"):
            self.assertIn(p, paths)


class EngineStillReadsRemovedField(unittest.TestCase):
    def test_a_saved_fitting_is_still_added(self):
        for name, rc in catalog.DEMO_MAKERS:
            if name != "MK-KAVERI":
                continue
            a, b = copy.deepcopy(pricing.full_rate_card(rc)), copy.deepcopy(pricing.full_rate_card(rc))
            a["rigid"]["extras"]["handle_fit"], b["rigid"]["extras"]["handle_fit"] = 0, 5
            qa, qb = pricing.quote(HANDLES, a), pricing.quote(HANDLES, b)
            if qa["can_make"]:
                self.assertGreater(qb["selected"]["per_box"], qa["selected"]["per_box"])


class PageFiles(unittest.TestCase):
    def test_switch_and_filtering_exist(self):
        for needle in ("function handSwitch", "Per-piece rates", "Labour time", "Stop using labour time?", "const handMode",
                       "handMode() === 'labour' ? HAND_PIECE : HAND_LABOUR", "is still added" if False else "set earlier and still added"):
            self.assertIn(needle, JS)

    def test_essentials_follow_the_mode(self):
        self.assertIn("Essentials follows the hand-work mode", JS)

    def test_mode_is_the_engines_rule(self):
        # labour time exactly when a day's wage is a number (pricing.by_minutes)
        self.assertIn("typeof get(S.draft, 'rigid.hand.labour_day_inr') === 'number'", JS)


if __name__ == "__main__":
    unittest.main()
