"""Quotation phase Q7 (QUOTATION_BUILD_PLAN_2026-12-13): each box-type tab reads like a costing sheet (mill prices, what the box is made
of, making in route order, printing, wastage, quantity, set once) and Monthly prices mirrors every mill price without taking any
out of Quotation. Order and placement only: every price is proved unchanged against quote-studio-snapshots/2026-12-13-before-q7/.
Run from quote-studio/backend."""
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
from test_sections import owner  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-13-before-q7" / "backend"
MAKERS = dict(catalog.DEMO_MAKERS)
TUCK = {"design": "TUCK", "material": "carton", "backing": "card", "carton_board": "gd2", "carton_gsm": 300,
        "inner_dims": [60, 60, 150], "print_method": "offset", "print_colours": 4, "quantity": 2000, "finish": "matte_lam"}
BOOK = {"design": "R-BOOK", "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art", "closure": "magnet",
        "print_method": "offset", "print_colours": 4, "finish": "matte_lam", "quantity": 1000}

ORDER = {
    "corrugated": ["board", "board_build", "conversion", "sheet_pasting", "joints", "bought_inserts", "board_offset", "flexo", "digital", "screen", "litholam", "wastage_corrugated", "curve_corrugated"],      # 15 Dec (M6): geometry is in Factory
    "carton": ["carton", "carton_cutter", "folder", "offset", "digital_card", "screen_card", "wastage_carton", "curve_carton"],
    "rigid": ["rigid_board", "rigid_wrap", "rigid_print", "rigid_extras", "rigid_hand", "rigid_machine", "wastage_rigid", "curve_rigid"],
}


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-Q7 code not found")
class ZeroPriceChange(unittest.TestCase):
    def test_every_card_and_brief_prices_as_before(self):
        cards = [rc for _m, rc in catalog.DEMO_MAKERS] + [rc for _n, rc in saved_cards()]
        js = [(sp, rc) for rc in cards for sp in reference_specs() + [RSC, MAILER, TUCK, BOOK]]
        r = subprocess.run([sys.executable, "-c", SNAP_RUNNER], input=json.dumps([[sp, rc] for sp, rc in js]), capture_output=True,
                           text=True, cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=1200)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        for (sp, rc), old in zip(js, json.loads(r.stdout)):
            with self.subTest(spec=sp.get("design"), maker=rc["profile"].get("name")):
                self.assertEqual(essentials(pricing.quote(sp, rc)), essentials(old))


class SectionOrder(unittest.TestCase):
    def test_each_tab_reads_in_costing_sheet_order(self):
        for tab, ids in ORDER.items():
            self.assertEqual([s["id"] for s in catalog.RATE_SECTIONS if s["view"] == "quote" and s.get("tab") == tab], ids, tab)

    def test_mill_prices_come_first_and_set_once_comes_last(self):
        for tab, ids in ORDER.items():
            secs = {s["id"]: s for s in catalog.RATE_SECTIONS if s["view"] == "quote" and s.get("tab") == tab}
            if False:                                                                    # 15 Dec (panel matrix M6): every tab's set-once rows are in Factory
                self.assertTrue(secs[ids[-1]].get("collapsed"), tab)                    # set once, collapsed
                self.assertEqual([i for i in ids if secs[i].get("collapsed")], [ids[-1]], tab)
            self.assertLess(ids.index("wastage_" + tab), ids.index("curve_" + tab))      # wastage, then quantity
        self.assertEqual(catalog.RATE_SECTIONS[[s["id"] for s in catalog.RATE_SECTIONS].index("board")]["title"], "Mill prices")
        self.assertEqual(next(s for s in catalog.RATE_SECTIONS if s["id"] == "carton")["title"], "Mill prices")

    def test_the_mill_price_fields_sit_in_the_first_section(self):
        where = {f[0]: s["id"] for s in catalog.RATE_SECTIONS for f in s["fields"]}
        for p in ("materials.paper_bf", "materials.paper_gsm_extra", "materials.kraft_shades", "materials.white_top_by_bf",
                  "materials.duplex_per_kg", "materials.starch_per_kg", "board_rates.ply_3", "board_rates.inward_freight_pct"):
            self.assertEqual(where[p], "board", p)
        self.assertEqual(where["carton.boards"], "carton")
        self.assertNotIn("materials.top_sheet_per_kg", where)   # 16 Dec: never read since litho-lam left corrugated, so never asked
        for p in ("rigid.boards",):           # 16 Dec (RIGID_BOARDS_MATRIX): one rows table
            self.assertEqual(where[p], "rigid_board", p)
        for p in ("rigid.wraps", "rigid.inside.paper_per_m2", "rigid.inside.gold_per_m2"):
            self.assertEqual(where[p], "rigid_wrap", p)

    def test_the_board_build_and_the_corrugator_have_their_own_steps(self):
        where = {f[0]: s["id"] for s in catalog.RATE_SECTIONS for f in s["fields"]}
        for p in ("capability.white_inside", "materials.inside_paper"):      # 19 Dec (BOARD_FROM_STOCK B1): the Board grades table is gone; papers stocked: Factory → What you stock (D2)
            self.assertEqual(where[p], "board_build", p)
        self.assertEqual(where["making.corrugation_by_qty"], "sheet_pasting")
        self.assertEqual(next(s for s in catalog.RATE_SECTIONS if s["id"] == "sheet_pasting")["title"], "Corrugating and pasting")

    def test_no_field_was_lost_or_doubled(self):
        paths = [f[0] for s in catalog.RATE_SECTIONS for f in s["fields"] if f[0] not in ("capability.carton_backings", "carton.boards", "rigid.boards")]
        self.assertEqual(len(paths), len(set(paths)))


class MonthlyMirror(unittest.TestCase):
    def test_the_list_holds_every_mill_price_once(self):
        m = catalog.MONTHLY
        self.assertEqual(len(m), len(set(m)))
        for p in ("materials.paper_bf", "materials.paper_gsm_extra", "materials.kraft_shade_extra",
                  "materials.white_top_by_bf", "materials.white_top_per_kg", "materials.duplex_grey_per_kg", "materials.duplex_white_back_per_kg",
                  "materials.starch_per_kg", "board_rates.unit", "board_rates.ply_3", "board_rates.ply_9", "board_rates.inward_freight_pct",
                  "carton.boards", "rigid.boards", "rigid.wraps",
                  "rigid.inside.paper_per_m2", "rigid.inside.gold_per_m2"):
            self.assertIn(p, m, p)
        self.assertNotIn("materials.top_sheet_per_kg", m)          # 16 Dec (user): editing it moved nothing
        for p in ("materials.kraft_shades", "materials.duplex_back"):      # 16 Dec (FACTORY_FIRST F3, F4): stock, chosen in Factory
            self.assertNotIn(p, m)
        for p in m:
            self.assertIsNotNone(owner(p), p)

    def test_every_monthly_price_is_also_in_quotation_for_every_card_that_sees_it(self):
        for name, rc in catalog.DEMO_MAKERS:
            full = pricing.full_rate_card(rc)
            visible = set(catalog.visible_fields(full, "quote"))
            for p in catalog.MONTHLY:
                sec = owner(p)
                f = next(f for f in sec["fields"] if f[0] == p)
                if catalog.section_home(sec, full) and catalog.shown(f[4] if len(f) > 4 else "", full):
                    self.assertIn(p, visible, (name, p))

    def test_monthly_no_longer_takes_prices_out_of_the_quotation_page(self):
        js = (ROOT / "web" / "maker" / "maker.js").read_text()
        i = js.index("S.essSkip = new Set(")
        line = js[i:js.index("\n", i)]
        self.assertNotIn("mon.map", line)
        self.assertIn("a mirror", js)

    def test_monthly_demands_a_reason_for_nothing_else(self):
        self.assertNotIn("making.corrugation_by_qty", catalog.MONTHLY)             # a conversion rate, not a mill price
        self.assertNotIn("commercial.margin_pct", catalog.MONTHLY)


class EssentialsStay(unittest.TestCase):
    def test_essentials_is_unchanged_and_first(self):
        self.assertEqual(len(catalog.ESSENTIALS), len(set(catalog.ESSENTIALS)))
        self.assertEqual(catalog.payload()["essentials"], catalog.ESSENTIALS)
        self.assertEqual(catalog.payload()["monthly"], catalog.MONTHLY)


if __name__ == "__main__":
    unittest.main()
