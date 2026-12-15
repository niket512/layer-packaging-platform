"""UPS_EDIT_MATRIX.md (approved 16 Dec 2026, the recommended answer on all three): in Quote a job the factory sets its own
across × along (and, if it likes, its sheet) for one quote; ours is prefilled; a layout that doesn't fit still prices, flagged."""
import copy
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import catalog  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402

JS = (Path(__file__).resolve().parents[2] / "web" / "maker" / "maker.js").read_text()
RAW = dict(catalog.DEMO_MAKERS)["MK-KAVERI"]
SPECS = {
    "corrugated": {"material": "corrugated", "design": "0427", "inner_dims": [150, 100, 60], "quantity": 2000, "print_method": "flexo", "print_colours": 1},
    "corr_offset": {"material": "corrugated", "design": "0427", "inner_dims": [150, 100, 60], "quantity": 2000, "print_method": "offset", "print_colours": 4},
    "card": {"design": "TUCK", "material": "carton", "backing": "card", "inner_dims": [60, 60, 150], "print_method": "offset", "print_colours": 4, "quantity": 2000},
    "flute": {"design": "TUCK", "material": "carton", "backing": "flute", "inner_dims": [60, 60, 150], "print_method": "offset", "print_colours": 4,
              "carton_board": "gd2", "carton_gsm": 300, "quantity": 2000},
}
RIGID = {"design": "R-BOOK", "material": "rigid", "inner_dims": [200, 150, 60], "greyboard_mm": 2.0, "wrap": "art", "closure": "magnet",
         "print_method": "offset", "print_colours": 4, "finish": "matte_lam", "quantity": 1000}


def priced(fields):
    sp, _ = server.test_brief(fields, RAW)
    q = pricing.quote(sp, RAW)
    assert q["can_make"], q["cannot"]
    return q


class E1OursFirst(unittest.TestCase):
    def test_typing_ours_back_gives_our_price(self):
        for name, f in SPECS.items():
            q = priced(f)
            L = q["layout"]
            ours = {"cols": L["cols"], "rows": L["rows"], "rotated": L["rotated"], **({"sheet_mm": L["sheet_mm"]} if L.get("standard_sheet_in") else {})}
            for ov in (ours, {**ours, "sheet_mm": L["sheet_mm"]}):           # as the form prefills it; and with the sheet typed
                q2 = priced({**f, "sheet_override": ov})
                self.assertEqual(q2["selected"]["per_box"], q["selected"]["per_box"], (name, ov))
                self.assertTrue(q2["layout"]["own_ups"] and q2["layout"]["fits"])

    def test_the_form_opens_on_ours(self):
        self.assertIn("num_(ov?.cols ?? lay.cols, 'Blanks across')", JS)
        self.assertIn("const typed = ov ? ov.sheet_mm : lay.standard_sheet_in ? lay.sheet_mm : null;", JS)
        self.assertIn("checked: !!(ov ? ov.rotated : lay.rotated)", JS)
        self.assertIn("placeholder: lenIn(lay.sheet_mm[0], unit)", JS)


class E2TheirsPrices(unittest.TestCase):
    def test_their_ups_price_the_quote_and_the_working_adds_up(self):
        f = SPECS["corrugated"]
        q = priced({**f, "sheet_override": {"cols": 2, "rows": 1, "rotated": False}})
        L = q["layout"]
        self.assertEqual((L["ups"], L["sheet_mm"]), (2, L["need_mm"]))
        drc = pricing.with_carton_die(pricing.effective_card(pricing.card_for_form(RAW)), q["spec"])
        rows = {r[0]: r for r in {s["title"]: s for s in pricing.debug_trace(q, q["spec"], drc)}["2 · Sheet and ups"]["rows"] if r}
        self.assertIn("Ups (yours)", rows)
        self.assertNotIn("→", rows["Sheet width"][2])


class E3Fit(unittest.TestCase):
    def test_a_layout_that_does_not_fit_prices_amber_and_flagged(self):
        q = priced({**SPECS["corrugated"], "sheet_override": {"cols": 3, "rows": 2, "rotated": False, "sheet_mm": [900, 600]}})
        L = q["layout"]
        self.assertFalse(L["fits"])
        self.assertEqual(L["short_mm"], [round(L["need_mm"][0] - 900, 1), round(L["need_mm"][1] - 600, 1)])
        self.assertEqual(q["status_hint"], "needs_review")
        self.assertIn("priced on the sheet the blanks need", q["review"][-1])
        self.assertIn("short on the width", JS)
        self.assertEqual(L["sheet_mm"], L["need_mm"])                       # 16 Dec (user): never priced on less board than the blanks take
        self.assertEqual(L["typed_sheet_mm"], [900, 600])
        need_only = priced({**SPECS["corrugated"], "sheet_override": {"cols": 3, "rows": 2, "rotated": False}})
        self.assertEqual(q["selected"]["per_box"], need_only["selected"]["per_box"])
        bigger = priced({**SPECS["corrugated"], "sheet_override": {"cols": 3, "rows": 2, "rotated": False, "sheet_mm": [1300, 900]}})
        self.assertEqual(bigger["layout"]["sheet_mm"], [1300, 900])                # a bigger typed sheet is theirs to use

    def test_bad_input_is_ignored(self):
        for ov in ({"cols": 0, "rows": 2}, {"cols": 2.5, "rows": 1}, {"cols": 50, "rows": 50}, {"cols": 2, "rows": 1, "sheet_mm": [10, 10]}):
            self.assertIsNone(server._clean_sheet_override(ov), ov)


class TooBigForTheMachine(unittest.TestCase):           # 16 Dec (user): "yes add that check"
    def test_refused_on_every_type(self):
        for name, ov in (("corrugated", {"cols": 5, "rows": 2, "rotated": False}), ("corr_offset", {"cols": 3, "rows": 2, "rotated": False}),
                         ("card", {"cols": 6, "rows": 2, "rotated": False}), ("card", {"cols": 2, "rows": 1, "rotated": False, "sheet_mm": [2000, 500]})):
            sp, _ = server.test_brief({**SPECS[name], "sheet_override": ov}, RAW)
            q = pricing.quote(sp, RAW)
            self.assertFalse(q["can_make"], (name, ov))
            self.assertRegex(q["cannot"][0], r"the largest you can run is [\d.]+ × [\d.]+ mm", (name, ov))
        sp, _ = server.test_brief({**RIGID, "sheet_override": {"parts": {"Base": {"board": {"cols": 5, "rows": 4, "rotated": False}}}}}, RAW)
        q = pricing.quote(sp, RAW)
        self.assertFalse(q["can_make"])
        self.assertIn("Your Base board layout needs", q["cannot"][0])

    def test_a_refused_layout_has_a_way_back(self):
        self.assertIn("}, 'Use our layout') : null));", JS)

    def test_inside_the_machine_still_prices(self):
        q = priced({**SPECS["corrugated"], "sheet_override": {"cols": 3, "rows": 2, "rotated": False}})
        self.assertNotIn("too_big", q["layout"])


class U5EveryType(unittest.TestCase):
    def test_rigid_parts(self):
        q = priced(RIGID)
        parts = {}
        for p in q["selected"]["calc"]["parts"]:
            parts[p["name"]] = {k: {"cols": p[k]["cols"], "rows": p[k]["rows"], "rotated": p[k]["rotated"],
                                    **({"sheet_mm": p[k]["sheet_mm"]} if p[k].get("standard_sheet_in") else {})} for k in ("board", "wrap") if p.get(k)}
        self.assertEqual(priced({**RIGID, "sheet_override": {"parts": parts}})["selected"]["per_box"], q["selected"]["per_box"])
        first = next(iter(parts))
        q2 = priced({**RIGID, "sheet_override": {"parts": {first: {"board": {"cols": 1, "rows": 1, "rotated": False, "sheet_mm": [100, 100]}}}}})
        self.assertEqual(q2["status_hint"], "needs_review")
        q3 = priced({**RIGID, "sheet_override": {"parts": {first: {"board": {"cols": 1, "rows": 1, "rotated": False}}}}})
        self.assertEqual(q2["selected"]["per_box"], q3["selected"]["per_box"])      # the small typed sheet prices as the sheet the piece needs
        self.assertIn("if (rigid && q.selected?.calc?.parts) host.append(rigidLayoutControl(q));", JS)

    def test_on_flute_and_every_type_send_it(self):
        self.assertIn("if (t.sheet_override) f.sheet_override = t.sheet_override;", JS)
        self.assertIn("if (q.layout && !rigid && q.layout.sheet_mm) host.append(sheetControl(q));", JS)


class U3Why(unittest.TestCase):
    def test_info_shows_the_quotes_own_working(self):
        self.assertIn("/^(Ups|Sheet width|Sheet length|Ups tried)/", JS)
        self.assertIn("We pick the layout that uses the least board a box", JS)


if __name__ == "__main__":
    unittest.main()
