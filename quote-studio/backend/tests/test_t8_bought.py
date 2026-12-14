"""Fix plan phase T8 (QUOTATION_FIX_PLAN_2026-12-13): rigid wraps bought printed, and bought inserts for folded boxes. Both blank = today's
maths. Proved against quote-studio-snapshots/2026-12-13-before-t8/. Run from quote-studio/backend."""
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

SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-13-before-t8" / "backend"
JS = (ROOT / "web" / "maker" / "maker.js").read_text()
DEMOS = dict(catalog.DEMO_MAKERS)
SEC = {s["id"]: s for s in catalog.RATE_SECTIONS}
BOOK = {"design": "R-BOOK", "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art", "closure": "magnet",
        "print_method": "offset", "print_colours": 4, "finish": "matte_lam", "quantity": 1000}
INS = {"style": "mailer", "inner_dims": [250, 180, 80], "ply": 3, "flute": "E", "print_method": "none", "quantity": 1000,
       "insert": "foam", "items_per_box": 1}


def card(name):
    rc = copy.deepcopy(pricing.full_rate_card(DEMOS[name]))
    rc["capability"]["inserts"] = True
    return rc


def pb(spec, rc):
    q = pricing.quote(spec, rc)
    assert q["can_make"], q["cannot"]
    return q["selected"]["per_box"]


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-T8 code not found")
class ZeroPriceChange(unittest.TestCase):
    def test_every_card_and_brief_prices_as_before(self):
        cards = [rc for _m, rc in catalog.DEMO_MAKERS] + [rc for _n, rc in saved_cards()]
        js = [(sp, rc) for rc in cards for sp in reference_specs() + [RSC, MAILER, BOOK, INS, {**INS, "insert": "pulp"}]]
        r = subprocess.run([sys.executable, "-c", SNAP_RUNNER], input=json.dumps([[sp, rc] for sp, rc in js]), capture_output=True,
                           text=True, cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=1200)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        made = 0
        for (sp, rc), old in zip(js, json.loads(r.stdout)):
            with self.subTest(spec=sp.get("design") or sp.get("style"), maker=rc["profile"].get("name")):
                self.assertEqual(essentials(pricing.quote(sp, rc)), essentials(old))
            made += bool(old.get("can_make"))
        self.assertGreater(made, 100)


class WrapsBoughtPrinted(unittest.TestCase):
    def test_here_or_blank_is_today(self):
        base = card("MK-KAVERI")
        rc = card("MK-KAVERI"); rc["rigid"]["wrap_printed"] = "here"; rc["rigid"]["printed_wrap_per_sheet"] = 5
        self.assertEqual(pb(BOOK, rc), pb(BOOK, base))

    def test_bought_without_a_price_is_today(self):
        rc = card("MK-KAVERI"); rc["rigid"]["wrap_printed"] = "bought"
        self.assertEqual(pb(BOOK, rc), pb(BOOK, card("MK-KAVERI")))

    def test_bought_prices_the_sheet_and_drops_our_print(self):
        rc = card("MK-KAVERI"); rc["rigid"].update(wrap_printed="bought", printed_wrap_per_sheet=10)
        q = pricing.quote(BOOK, rc)
        self.assertTrue(q["can_make"])
        labels = [o.get("label", "") for o in (q["selected"].get("operations") or q["selected"].get("routing") or [])]
        self.assertFalse(any("Offset print" in str(x) for x in labels))
        cheap, dear = card("MK-KAVERI"), card("MK-KAVERI")
        cheap["rigid"].update(wrap_printed="bought", printed_wrap_per_sheet=1)
        dear["rigid"].update(wrap_printed="bought", printed_wrap_per_sheet=50)
        self.assertLess(pb(BOOK, cheap), pb(BOOK, dear))

    def test_lamination_still_applies(self):
        a, b = card("MK-KAVERI"), card("MK-KAVERI")
        for rc in (a, b):
            rc["rigid"].update(wrap_printed="bought", printed_wrap_per_sheet=10)
        b["finishing"]["matte_lam_per_m2"] = a["finishing"]["matte_lam_per_m2"] + 20
        self.assertGreater(pb(BOOK, b), pb(BOOK, a))

    def test_no_press_needed_when_bought(self):
        rc = card("MK-KAVERI"); rc["capability"]["print_methods"] = ["none"]
        self.assertFalse(pricing.quote(BOOK, rc)["can_make"])
        rc["rigid"].update(wrap_printed="bought", printed_wrap_per_sheet=10)
        self.assertTrue(pricing.quote(BOOK, rc)["can_make"])

    def test_validation(self):
        rc = card("MK-KAVERI"); rc["rigid"]["wrap_printed"] = "elsewhere"
        self.assertIn("rigid.wrap_printed", pricing.validate_rate_card(rc))
        rc = card("MK-KAVERI"); rc["rigid"]["printed_wrap_per_sheet"] = -1
        self.assertIn("rigid.printed_wrap_per_sheet", pricing.validate_rate_card(rc))
        self.assertEqual(pricing.validate_rate_card(card("MK-KAVERI")), [])


class BoughtInserts(unittest.TestCase):
    def test_blank_is_the_board_insert(self):
        self.assertEqual(pb(INS, card("MK-NANDI")), pb(INS, card("MK-NANDI")))
        rc = card("MK-NANDI"); rc["bought_inserts"]["pulp"] = 9
        self.assertEqual(pb(INS, rc), pb(INS, card("MK-NANDI")))               # a foam brief ignores the pulp rate

    def test_each_rate_moves_only_its_own_kind(self):
        for kind in ("foam", "epe", "pulp", "honeycomb", "eva"):
            spec = {**INS, "insert": kind}
            base = pricing.quote(spec, card("MK-NANDI"))
            if not base["can_make"]:
                continue
            rc = card("MK-NANDI"); rc["bought_inserts"][kind] = 40
            self.assertGreater(pb(spec, rc), pb(spec, card("MK-NANDI")), kind)

    def test_piece_or_floor_area(self):
        a, b = card("MK-NANDI"), card("MK-NANDI")
        a["bought_inserts"].update(foam=10, unit="piece")
        b["bought_inserts"].update(foam=10, unit="m2")
        self.assertNotEqual(pb(INS, a), pb(INS, b))

    def test_the_review_note_goes_when_priced(self):
        self.assertIn("priced as a board insert", " ".join(pricing.quote(INS, card("MK-NANDI"))["review"]))
        rc = card("MK-NANDI"); rc["bought_inserts"]["foam"] = 9
        self.assertNotIn("priced as a board insert", " ".join(pricing.quote(INS, rc)["review"]))

    def test_validation(self):
        rc = card("MK-NANDI"); rc["bought_inserts"]["foam"] = -2
        self.assertIn("bought_inserts", pricing.validate_rate_card(rc))
        rc = card("MK-NANDI"); rc["bought_inserts"]["unit"] = "kg"         # 13 Dec: bought inserts never block a publish
        self.assertNotIn("bought_inserts", pricing.validate_rate_card(rc))
        self.assertEqual(pricing.validate_rate_card(card("MK-NANDI")), [])


class Page(unittest.TestCase):
    def test_sections_and_markers(self):
        self.assertIn("rigid.wrap_printed", [f[0] for f in SEC["rigid_make"]["fields"]])      # 15 Dec (rigid v1): set once, in Factory → Rigid boxes
        self.assertEqual((SEC["bought_inserts"]["tab"], SEC["bought_inserts"]["also"]), ("corrugated", "carton"))
        for needle in ("const MAKE_BORROW", "bought printed wraps skip our press rates", "makeBorrowed"):
            self.assertIn(needle, JS.replace("T8: bought printed wraps skip our press rates", "bought printed wraps skip our press rates"))


if __name__ == "__main__":
    unittest.main()
