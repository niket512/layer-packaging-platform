"""Quotation phase Q2 (QUOTATION_BUILD_PLAN_2026-12-13): inputs that added no information are off the page, and margin, lead time
and wastage each live in one place per box type. UI only: every removed key is still read by the engine when a saved card has it.
Proved against quote-studio-snapshots/2026-12-13-before-q2/. Run from quote-studio/backend."""
import copy
import json
import os
import subprocess
import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["OPENAI_API_KEY"] = ""

import catalog  # noqa: E402
import pricing  # noqa: E402
from test_fixes import RSC, MAILER, saved_cards  # noqa: E402
from test_material_layer import SNAP_RUNNER, essentials, reference_specs  # noqa: E402
from test_quote_tabs import Q2_REMOVED, TWO_HOMES  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-13-before-q2" / "backend"
MAKERS = dict(catalog.DEMO_MAKERS)
TUCK = {"design": "TUCK", "material": "carton", "backing": "card", "carton_board": "gd2", "carton_gsm": 300,
        "inner_dims": [60, 60, 150], "quantity": 2000, "print_method": "offset", "print_colours": 4}
BOOK = {"design": "R-BOOK", "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art", "closure": "magnet",
        "print_method": "offset", "print_colours": 4, "finish": "matte_lam", "quantity": 1000}


def card(name, **upd):
    rc = copy.deepcopy(pricing.full_rate_card(MAKERS[name]))
    for k, v in upd.items():
        a, *rest = k.split(".")
        d = rc[a]
        for r in rest[:-1]:
            d = d[r]
        d[rest[-1]] = v
    return rc


def per_box(spec, rc):
    q = pricing.quote(spec, rc)
    assert q["can_make"], q["cannot"]
    return q["selected"]["per_box"]


def priced(spec, rc):
    """The per-box price and the one-time charges (dies, blocks): a removed key may move either."""
    sel = pricing.quote(spec, rc)["selected"]
    return sel["per_box"], sel["one_time_total"]


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-Q2 code not found")
class ZeroPriceChange(unittest.TestCase):
    def test_every_card_and_brief_prices_as_before(self):
        cards = [rc for _m, rc in catalog.DEMO_MAKERS] + [rc for _n, rc in saved_cards()]
        js = [(sp, rc) for rc in cards for sp in reference_specs() + [RSC, MAILER, TUCK, BOOK, {**TUCK, "extras": ["foil"]}]]
        r = subprocess.run([sys.executable, "-c", SNAP_RUNNER], input=json.dumps([[sp, rc] for sp, rc in js]), capture_output=True,
                           text=True, cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=1200)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        made = 0
        for (sp, rc), old in zip(js, json.loads(r.stdout)):
            with self.subTest(spec=sp.get("design"), maker=rc["profile"].get("name")):
                self.assertEqual(essentials(pricing.quote(sp, rc)), essentials(old))
            made += bool(old.get("can_make"))
        self.assertGreater(made, 500)


class RemovedKeysStillPrice(unittest.TestCase):
    """Off the page, not out of the engine: a saved card that has the value keeps pricing with it."""
    def moves(self, spec, name, key, value):
        self.assertNotEqual(priced(spec, card(name, **{key: value})), priced(spec, card(name)), key)

    def test_offset_run(self):
        self.moves(TUCK, "MK-KAVERI", "printing.offset_per_1000", 900)

    def test_hot_foil_flat_rates(self):
        spec = {**TUCK, "extras": ["foil"]}
        self.moves(spec, "MK-KAVERI", "finishing.foil_per_1000", 5000)
        self.moves(spec, "MK-KAVERI", "finishing.foil_block", 9000)

    def test_magnet_and_ribbon_material_plus_fitting(self):
        self.moves(BOOK, "MK-KAVERI", "rigid.extras.magnet_each", 9)
        self.moves(BOOK, "MK-KAVERI", "rigid.extras.magnet_fit", 7)

    def test_carton_die(self):
        self.moves(TUCK, "MK-KAVERI", "carton.die.base", 9000)

    def test_flat_blank_allowance(self):
        self.moves(RSC, "MK-NANDI", "geometry.blank_allowance_mm", 40)

    def test_calibration_factor(self):
        old = pricing.CALIBRATION_ON                     # the product has it on; two older test files switch it off for good, so set it here
        pricing.CALIBRATION_ON = True
        self.addCleanup(setattr, pricing, "CALIBRATION_ON", old)
        self.moves(RSC, "MK-NANDI", "calibration.factor", 1.2)

    def test_white_top_flat_rate(self):
        self.moves({**RSC, "board_colour": "white"}, "MK-VRISHABHA", "materials.white_top_per_kg", 120)      # a reels factory: Nandi (both) buys white as sheets (AUDIT_FIX_MATRIX_1 C1)


class OnePlaceEach(unittest.TestCase):
    def test_no_field_is_on_the_page_twice(self):
        paths = Counter(f[0] for s in catalog.RATE_SECTIONS for f in s["fields"])
        self.assertEqual([p for p, n in paths.items() if n > 1 and p not in TWO_HOMES | {'rigid.boards'}], [])

    def test_removed_keys_are_off_the_page(self):
        paths = {f[0] for s in catalog.RATE_SECTIONS for f in s["fields"]}
        self.assertEqual(sorted(paths & Q2_REMOVED), [])
        self.assertNotIn("carton_die", [s["id"] for s in catalog.RATE_SECTIONS])
        self.assertTrue(not (set(catalog.ESSENTIALS) | set(catalog.MONTHLY)) & Q2_REMOVED)

    def test_each_type_has_one_wastage_section_and_the_scattered_keys_moved_in(self):
        where = {f[0]: (s["id"], s.get("tab")) for s in catalog.RATE_SECTIONS for f in s["fields"]}
        for p in ("materials.trim_pct", "materials.startup_m", "materials.pasting_waste_pct"):
            self.assertEqual(where[p], ("wastage_corrugated", "corrugated"), p)
        self.assertEqual(where["making.litholam_setup_sheets"], ("wastage_corrugated", "corrugated"))
        for p in ("rigid.board_waste_pct", "rigid.wrap_waste_pct", "rigid.reject_pct"):
            self.assertEqual(where[p], ("wastage_rigid", "rigid"), p)
        for tab in ("corrugated", "carton", "rigid"):
            self.assertEqual([s["id"] for s in catalog.RATE_SECTIONS if s.get("tab") == tab and s["title"] == "Wastage"], ["wastage_" + tab])

    def test_margin_and_lead_time_sit_together(self):
        where = {f[0]: s["id"] for s in catalog.RATE_SECTIONS for f in s["fields"]}
        for p in ("commercial.margin_pct", "commercial.margin_by_qty", "rigid.margin_pct", "commercial.lead.plain",
                  "commercial.lead.printed", "commercial.lead.new_die", "rigid.lead_days"):
            if p in where:
                self.assertEqual(where[p], "commercial", p)
        self.assertIn("rigid.lead_days", where)
        self.assertIn("rigid.margin_pct", where)

    def test_the_gates_did_not_move_with_the_fields(self):
        gate = {f[0]: (f[4] if len(f) > 4 else "") for s in catalog.RATE_SECTIONS for f in s["fields"]}
        for p in ("rigid.lead_days", "rigid.margin_pct", "rigid.board_waste_pct", "rigid.reject_pct"):
            self.assertEqual(gate[p], "capability.materials~rigid", p)
        kav = pricing.full_rate_card(MAKERS["MK-KAVERI"])
        nandi = pricing.full_rate_card(MAKERS["MK-NANDI"])
        self.assertIn("rigid.lead_days", catalog.visible_fields(kav, "quote"))
        self.assertNotIn("rigid.lead_days", catalog.visible_fields(nandi, "quote"))
        self.assertIn("making.litholam_setup_sheets", catalog.visible_fields(kav, "quote"))


class AllowanceByPly(unittest.TestCase):
    def test_a_ply_row_moves_the_blank_and_a_blank_row_does_not(self):
        base = per_box(RSC, card("MK-NANDI"))
        self.assertEqual(per_box(RSC, card("MK-NANDI", **{"geometry.blank_allowance_by_ply": {"3": {"length": None, "deckle": None}}})), base)
        self.assertGreater(per_box(RSC, card("MK-NANDI", **{"geometry.blank_allowance_by_ply": {"3": {"length": 60, "deckle": 60}}})), base)
        self.assertEqual(per_box({**RSC, "ply": 5, "flute": "BC"}, card("MK-NANDI", **{"geometry.blank_allowance_by_ply": {"3": {"length": 60, "deckle": 60}}})),
                         per_box({**RSC, "ply": 5, "flute": "BC"}, card("MK-NANDI")))      # the 3-ply row leaves 5-ply alone

    def test_validation(self):
        self.assertEqual(pricing.validate_rate_card({"geometry": {"blank_allowance_by_ply": {"3": {"length": 12, "deckle": None}}}}), [])
        self.assertIn("geometry.blank_allowance_by_ply.5.deckle", pricing.validate_rate_card({"geometry": {"blank_allowance_by_ply": {"5": {"deckle": -1}}}}))
        self.assertIn("geometry.blank_allowance_by_ply.7.length", pricing.validate_rate_card({"geometry": {"blank_allowance_by_ply": {"7": {"length": "x"}}}}))

    def test_the_field_is_placed_and_explained(self):
        where = {f[0]: (s["id"], f[2]) for s in catalog.RATE_SECTIONS for f in s["fields"]}
        self.assertEqual(where["geometry.blank_allowance_by_ply"], ("geometry", "table:allowance_ply"))
        info = {e["key"]: e for e in json.loads((ROOT / "web" / "maker" / "field_info.json").read_text())}
        self.assertLessEqual(len(info["geometry.blank_allowance_by_ply"]["text"].split()), 35)


class PageFiles(unittest.TestCase):
    def test_the_widgets_exist(self):
        js = (ROOT / "web" / "maker" / "maker.js").read_text()
        for needle in ("table:allowance_ply", "ownPrice: false", "The first row is your offset run"):
            self.assertIn(needle, js)


if __name__ == "__main__":
    unittest.main()
