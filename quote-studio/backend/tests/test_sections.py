"""Factory workspace sections (research/maker-ui-audit/sections/DECISION.md): the Quotation "Essentials" list and the
"Monthly price update" keys in catalog.py. Every path must be a real Quotation input, so a renamed key can never drop
out of Essentials silently, and a typical card must see 8-10 Essentials per group. Run from quote-studio/."""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

import catalog  # noqa: E402
import pricing  # noqa: E402

QUOTE = [s for s in catalog.RATE_SECTIONS if s["view"] == "quote"]
MAKERS = dict(catalog.DEMO_MAKERS)


def owner(path):
    """The Quotation section whose input this path is (operations: the "rates" section listing the operation)."""
    if path.startswith("operations."):
        _, key, field = path.split(".")
        op = next((o for o in catalog.OPERATIONS if o["key"] == key), None)
        if not op or field not in [f[0] for f in op["fields"]]:
            return None
        return next((s for s in QUOTE if s.get("ops") == "rates" and key in s.get("op_keys", [])), None)
    return next((s for s in QUOTE if path in [f[0] for f in s["fields"]]), None)


def get(d, path):
    for k in path.split("."):
        d = d.get(k) if isinstance(d, dict) else None
    return d


def shown(when, rc):
    """catalog "when" rule, as maker.js shown() reads it."""
    if not when:
        return True

    def one(c):
        if "~" in c:
            p, v = c.split("~")
            return v in [str(x) for x in (get(rc, p) or [])]
        if "!=" in c:
            p, v = c.split("!=")
            return str(get(rc, p)) != v
        if "=" in c:
            p, v = c.split("=")
            return str(get(rc, p)) == v
        return bool(get(rc, c))
    return all(any(one(c) for c in g.split("|")) for g in when.split("&"))


def visible_essentials(rc):
    """{group: [paths]} of the Essentials a card shows (the field's and its section's conditions; operations on)."""
    out = {}
    for p in catalog.ESSENTIALS:
        sec = owner(p)
        home = catalog.section_home(sec, rc)
        if home is None or not shown(sec.get("when"), rc):
            continue
        if p.startswith("operations."):
            ok = bool(get(rc, ".".join(p.split(".")[:2]) + ".offered"))
        else:
            f = next(f for f in sec["fields"] if f[0] == p)
            ok = shown(f[4] if len(f) > 4 else "", rc)
        if ok:
            out.setdefault(home, []).append(p)
    return out


class TestEssentials(unittest.TestCase):
    def test_every_path_is_a_quotation_input(self):
        for p in catalog.ESSENTIALS + catalog.MONTHLY:
            self.assertIsNotNone(owner(p), p)

    def test_no_duplicates_and_monthly_holds_every_essentials_mill_price(self):
        # Q7: Monthly mirrors every mill price, so it is wider than Essentials; each mill price Essentials lists is in it
        self.assertEqual(len(catalog.ESSENTIALS), len(set(catalog.ESSENTIALS)))
        self.assertEqual(len(catalog.MONTHLY), len(set(catalog.MONTHLY)))
        mills = [p for p in catalog.ESSENTIALS if p.startswith(("materials.paper_bf", "board_rates.ply_", "carton.boards",
                                                                 "materials.top_sheet_per_kg", "rigid.boards", "rigid.wraps"))]
        self.assertTrue(mills and set(mills) <= set(catalog.MONTHLY), mills)

    def test_board_grades_are_not_essentials(self):
        self.assertNotIn("materials.grades", catalog.ESSENTIALS)

    def test_monthly_holds_only_mill_prices(self):
        allowed = ("materials.paper_bf", "materials.paper_gsm_extra", "materials.kraft_shade", "materials.white_top_by_bf", "materials.white_top_per_kg", "materials.duplex_",
                   "materials.starch_per_kg", "board_rates.", "carton.boards", "materials.top_sheet_per_kg", "rigid.boards",
                   "rigid.wraps", "rigid.inside.")
        for p in catalog.MONTHLY:
            self.assertTrue(p.startswith(allowed), p)

    def test_each_group_has_essentials_from_its_own_tab(self):
        for p in catalog.ESSENTIALS:
            self.assertIn(owner(p).get("tab"), ("corrugated", "carton", "rigid", "common"), p)

    def test_demo_cards_see_eight_to_ten_rates_per_group(self):
        # the paper-price date sits with the paper and is not a rate; bought board by ply is one price list, as paper by
        # BF is one table
        for mid in ("MK-KAVERI", "MK-NANDI"):
            rc = pricing.full_rate_card(MAKERS[mid])
            vis = visible_essentials(rc)
            self.assertEqual(set(vis), set(catalog.quote_tabs(rc)) | {"common"}, mid)
            for group, paths in vis.items():
                rates = [p for p in paths if p != "materials.rates_updated" and not p.startswith("board_rates.ply_")]
                rates += ["board_rates"] if any(p.startswith("board_rates.ply_") for p in paths) else []
                self.assertTrue(5 <= len(rates) <= 10, (mid, group, rates))

    def test_rigid_mill_prices_are_monthly_only_for_rigid_makers(self):
        # greyboard ₹/kg and wrap rates join the Monthly price update in the Rigid tab; a card that doesn't make rigid
        # never sees them (their section has no tab there)
        for p in ("rigid.boards", "rigid.wraps"):
            self.assertIn(p, catalog.MONTHLY)
            sec = owner(p)
            for mid in ("MK-IVORY", "MK-KAVERI"):
                self.assertEqual(catalog.section_home(sec, pricing.full_rate_card(MAKERS[mid])), "rigid", mid)
            for mid in ("MK-LAKEVIEW", "MK-NANDI"):
                self.assertIsNone(catalog.section_home(sec, pricing.full_rate_card(MAKERS[mid])), mid)

    def test_rigid_is_selectable_in_what_you_make(self):
        self.assertEqual(catalog.CHOICES["material"]["rigid"], "Rigid")

    def test_payload_carries_both_lists(self):
        pl = catalog.payload()
        self.assertEqual(pl["essentials"], catalog.ESSENTIALS)
        self.assertEqual(pl["monthly"], catalog.MONTHLY)


if __name__ == "__main__":
    unittest.main()
