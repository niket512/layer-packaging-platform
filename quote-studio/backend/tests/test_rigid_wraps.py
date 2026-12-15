"""RIGID_WRAPS_MATRIX (17 Dec): wrap papers in several GSMs (W), magnet pairs by number (M), corner and sleeve overlaps (C)."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402

LID = {"design": "R-LID", "material": "rigid", "inner_dims": [200, 150, 75], "quantity": 1000, "wrap": "art"}
BOOK = {**LID, "design": "R-BOOK", "closure": "magnet"}


def card():
    k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
    k["capability"].setdefault("rigid", {})["wraps"] = ["art"]
    return k


def per_box(q):
    return q["selected"]["per_box"]


class Wraps(unittest.TestCase):
    def test_gsm_picked_moves_weight_and_price(self):                  # W3
        k = card()
        k["capability"]["rigid"]["wrap_gsms"] = {"art": [128, 157]}
        a = pricing.quote(LID, k)
        b = pricing.quote({**LID, "wrap_gsm": 157}, k)
        self.assertGreater(per_box(b), per_box(a))
        self.assertEqual(pricing.wrap_row(pricing.full_rate_card(k), {"wrap": "art"})["gsm"], 128)      # the lightest by default

    def test_by_gsm_rate(self):                                         # W2
        k = card()
        k["capability"]["rigid"]["wrap_gsms"] = {"art": [128, 157]}
        k.setdefault("rigid", {}).setdefault("wraps", copy.deepcopy(pricing.full_rate_card(k)["rigid"]["wraps"]))
        k["rigid"]["wraps"]["art"]["gsm_rates"] = {"157": 200}
        self.assertEqual(pricing.wrap_row(pricing.full_rate_card(k), {"wrap": "art", "wrap_gsm": 157})["rate"], 200)
        k["capability"]["rigid"]["wrap_gsms"] = {"art": [157]}                # one GSM: the one rate, as before
        self.assertNotEqual(pricing.wrap_row(pricing.full_rate_card(k), {"wrap": "art", "wrap_gsm": 157})["rate"], 200)

    def test_old_card_as_before(self):                                  # W6
        self.assertEqual(per_box(pricing.quote({**LID, "wrap_gsm": 157}, card())), per_box(pricing.quote(LID, card())))


class Magnets(unittest.TestCase):
    def test_pairs_asked_are_priced(self):                              # M1 / M2
        a = pricing.quote(BOOK, card())
        b = pricing.quote({**BOOK, "magnet_pairs": 3}, card())
        self.assertGreater(per_box(b), per_box(a))
        self.assertEqual(per_box(pricing.quote({**BOOK, "magnet_pairs": 1}, card())), per_box(a))      # the design's own count

    def test_no_magnets_on_a_lid_and_base(self):
        self.assertEqual(per_box(pricing.quote({**LID, "magnet_pairs": 3}, card())), per_box(pricing.quote(LID, card())))


class Overlaps(unittest.TestCase):
    def test_corner_overlap_is_cut_from_the_corner_notch(self):        # C1: the paper bought doesn't change, the paper on the box does
        from dielines import rigid as R
        a, b = (R.rigid_geometry("R-LID", [200, 150, 75], 2.0, corner_tab_mm=t) for t in (10, 20))
        self.assertEqual(a["totals"]["wrap_m2"], b["totals"]["wrap_m2"])
        self.assertGreater(b["totals"]["wrap_net_m2"], a["totals"]["wrap_net_m2"])

    def test_sleeve_overlap_moves_the_drawer_price(self):              # C2 / C4
        k = card()
        dr = {**LID, "design": "R-DRAW"}
        a = per_box(pricing.quote(dr, k))
        k.setdefault("rigid", {})["sleeve_overlap_mm"] = 35
        self.assertGreater(per_box(pricing.quote(dr, k)), a)
        self.assertEqual(per_box(pricing.quote(LID, k)), per_box(pricing.quote(LID, card())))      # a lid and base has no sleeve

    def test_bad_values_refused(self):
        k = card(); k.setdefault("rigid", {}).update(corner_tab_mm=99, sleeve_overlap_mm=-1)
        bad = pricing.validate_rate_card(k)
        self.assertIn("rigid.corner_tab_mm", bad)
        self.assertIn("rigid.sleeve_overlap_mm", bad)

    def test_assumed_in_the_quote_note(self):                           # C5
        labels = [a["label"] for a in catalog.assumptions({"capability": {"materials": ["rigid"]}}, "rigid")]
        self.assertIn("Corner overlap", labels)


if __name__ == "__main__":
    unittest.main()
