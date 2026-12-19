"""Fix plan phase T6 (QUOTATION_FIX_PLAN_2026-12-13): a new factory starts with empty GSM lists and taps suggestions; a saved factory
keeps its lists. A carton board with no GSM is simply not offered. Proved against quote-studio-snapshots/2026-12-13-before-t6/."""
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

SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-13-before-t6" / "backend"
JS = (ROOT / "web" / "maker" / "maker.js").read_text()
DEMOS = dict(catalog.DEMO_MAKERS)
TUCK = {"design": "TUCK", "material": "carton", "backing": "card", "carton_board": "gd2", "carton_gsm": 300,
        "inner_dims": [60, 60, 150], "quantity": 2000, "print_method": "offset", "print_colours": 4}


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-T6 code not found")
class ZeroPriceChange(unittest.TestCase):
    def test_every_card_and_brief_prices_as_before(self):
        cards = [rc for _m, rc in catalog.DEMO_MAKERS] + [rc for _n, rc in saved_cards()]
        js = [(sp, rc) for rc in cards for sp in reference_specs() + [RSC, MAILER, TUCK]]
        r = subprocess.run([sys.executable, "-c", SNAP_RUNNER], input=json.dumps([[sp, rc] for sp, rc in js]), capture_output=True,
                           text=True, cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=1200)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        for (sp, rc), old in zip(js, json.loads(r.stdout)):
            with self.subTest(spec=sp.get("design") or sp.get("style"), maker=rc["profile"].get("name")):
                self.assertEqual(essentials(pricing.quote(sp, rc)), essentials(old))


class EmptyStockPricesTheSame(unittest.TestCase):
    def test_an_empty_papers_stocked_does_not_change_a_price(self):
        for name in ("MK-NANDI", "MK-KAVERI"):
            rc = copy.deepcopy(pricing.full_rate_card(DEMOS[name]))
            a = pricing.quote(RSC, rc)
            rc["materials"]["papers_stocked"] = {"kraft": {}, "white_top": [], "duplex": [], "prices": {}}
            b = pricing.quote(RSC, rc)
            self.assertEqual(essentials(a), essentials(b), name)

    def test_the_card_validates_with_empty_stock(self):
        rc = copy.deepcopy(pricing.full_rate_card(DEMOS["MK-NANDI"]))
        rc["materials"]["papers_stocked"] = {"kraft": {}, "white_top": [], "duplex": [], "prices": {}}
        self.assertEqual(pricing.validate_rate_card(rc), [])


class BoardsWithNoGsm(unittest.TestCase):
    def card(self):
        rc = copy.deepcopy(pricing.full_rate_card(DEMOS["MK-KAVERI"]))
        return rc

    def test_an_unoffered_board_may_have_no_gsm(self):
        rc = self.card()
        rc["carton"]["boards"]["sbs"].update(gsm=[], offered=False)
        self.assertEqual(pricing.validate_rate_card(rc), [])
        self.assertNotIn("sbs", pricing.carton_boards(rc))

    def test_an_offered_board_still_needs_a_gsm(self):
        rc = self.card()
        rc["carton"]["boards"]["fbb"].update(gsm=[], offered=True)
        self.assertIn("carton.boards.fbb.gsm", pricing.validate_rate_card(rc))

    def test_no_board_offered_means_the_carton_cannot_be_made(self):
        rc = self.card()
        for b in rc["carton"]["boards"].values():
            b.update(gsm=[], offered=False)
        q = pricing.quote(TUCK, rc)
        self.assertFalse(q["can_make"])
        self.assertIn("No carton board offered", q["cannot"])

    def test_a_saved_own_price_per_gsm_still_applies(self):
        rc = self.card()
        a = pricing.quote(TUCK, rc)["selected"]["per_box"]
        rc["carton"]["boards"]["gd2"]["gsm_prices"] = {"300": 90}
        b = pricing.quote(TUCK, rc)["selected"]["per_box"]
        self.assertGreater(b, a)


class PageFiles(unittest.TestCase):
    def test_markers(self):
        for needle in ("function blankFirst", "everPublished() || f['blank_' + what]", "class: 'gsuggest'", "suggest: fresh",
                       "ownPrice: false", "Tap the GSMs you stock. A board with no GSM is not offered yet.",   # 15 Dec (D2): prices in Quotation
                       "Tick a GSM for", "No GSMs ticked.",
                       # 20 Dec (GSM_ALL_ON): a new factory and a new BF start with every GSM on; All / None on each row
                       "map(b => [b, [...KRAFT_QUICK]])", "[b]: [...KRAFT_QUICK] });      // A2", "const allNone = ", "Light kraft (under 140 GSM)"):
            self.assertIn(needle, JS)


if __name__ == "__main__":
    unittest.main()
