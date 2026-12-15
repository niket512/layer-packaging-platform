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


class Overhang(unittest.TestCase):                                     # 17 Dec (RIGID_WRAPS O1-O5)
    def test_factory_overhang_grows_the_cover(self):
        k = card()
        a = per_box(pricing.quote(BOOK, k))
        k.setdefault("rigid", {})["cover_overhang_dep_mm"] = 8
        b = per_box(pricing.quote(BOOK, k))
        self.assertGreater(b, a)
        g = pricing.rigid_geometry_for({**BOOK, "greyboard_mm": 2.0}, k)
        back = next(p for p in g["parts"] if p["name"] == "Cover back")
        g0 = pricing.rigid_geometry_for({**BOOK, "greyboard_mm": 2.0}, card())
        back0 = next(p for p in g0["parts"] if p["name"] == "Cover back")
        self.assertEqual(back["board_mm"][0] - back0["board_mm"][0], 5)              # depth +5 mm
        self.assertEqual(per_box(pricing.quote(LID, k)), per_box(pricing.quote(LID, card())))      # no cover: unchanged

    def test_blank_is_today(self):                                      # O5
        k = card(); k.setdefault("rigid", {}).update(cover_overhang_len_mm=3, cover_overhang_dep_mm=3)
        self.assertEqual(per_box(pricing.quote(BOOK, k)), per_box(pricing.quote(BOOK, card())))

    def test_quote_a_job_changes_this_job_only(self):                  # O2
        k = card()
        jc = server.job_card(k, {"cover_overhang": {"len": 10}})
        self.assertGreater(per_box(pricing.quote(BOOK, jc)), per_box(pricing.quote(BOOK, k)))
        self.assertNotIn("cover_overhang_len_mm", k.get("rigid") or {})

    def test_hinge_play_widens_the_cover_wrap(self):                  # H1 / H2
        k = card()
        a = per_box(pricing.quote(BOOK, k))
        k.setdefault("rigid", {})["hinge_play_mm"] = 3
        self.assertGreater(per_box(pricing.quote(BOOK, k)), a)
        self.assertGreater(per_box(pricing.quote(BOOK, server.job_card(card(), {"cover_overhang": {"hinge": 3}}))), a)
        k["rigid"]["hinge_play_mm"] = 1
        self.assertEqual(per_box(pricing.quote(BOOK, k)), a)                  # blank / 1 mm = today

    def test_out_of_range_refused(self):
        k = card(); k.setdefault("rigid", {})["cover_overhang_len_mm"] = 40
        self.assertIn("rigid.cover_overhang_len_mm", pricing.validate_rate_card(k))


class Six(unittest.TestCase):                                          # 17 Dec (RIGID_SIX_MATRIX K1-K6)
    def test_each_value_moves_its_design_only(self):
        for d, key, v in (("R-LID", "lid_depth_min_mm", 60), ("R-BOOK", "liner_inset_mm", 10), ("R-DRAW", "ribbon_pull_mm", 300),
                          ("R-NECK", "neck_show_mm", 20), ("R-HINGE", "hinge_strip_mm", 80)):
            k = card()
            k["capability"]["rigid"].setdefault("closures", ["magnet", "ribbon", "handles"])
            if key == "ribbon_pull_mm":                                    # ribbon length counts when ribbon is priced per metre (In detail)
                k.setdefault("rigid", {}).setdefault("extras", copy.deepcopy(pricing.full_rate_card(k)["rigid"]["extras"]))["ribbon_per_m"] = 20
                k.setdefault("modes", {})["rigid_closures"] = "detail"
            sp = {**LID, "design": d, "inner_dims": [200, 150, 120]}
            a = per_box(pricing.quote(sp, k))
            k.setdefault("rigid", {})[key] = v
            self.assertNotEqual(per_box(pricing.quote(sp, k)), a, (d, key))
            other = {**LID, "design": "R-LIDF" if d != "R-LIDF" else "R-BOOK", "inner_dims": [200, 150, 120]}
            if key not in ("lid_depth_min_mm", "ribbon_pull_mm"):
                self.assertEqual(per_box(pricing.quote(other, k)), per_box(pricing.quote(other, card())), (d, key))

    def test_blank_is_today_and_bad_refused(self):
        k = card(); k.setdefault("rigid", {}).update(lid_depth_min_mm=20, lid_depth_pct=30, liner_inset_mm=3)
        self.assertEqual(per_box(pricing.quote({**LID, "design": "R-BOOK"}, k)), per_box(pricing.quote({**LID, "design": "R-BOOK"}, card())))
        k["rigid"]["lid_depth_pct"] = 500
        self.assertIn("rigid.lid_depth_pct", pricing.validate_rate_card(k))

    def test_note_lists_the_designs_own(self):
        raw = {"capability": {"materials": ["rigid"]}}
        book = [a["path"] for a in catalog.assumptions(raw, "rigid", "R-BOOK")]
        lid = [a["path"] for a in catalog.assumptions(raw, "rigid", "R-LID")]
        self.assertIn("rigid.liner_inset_mm", book)
        self.assertNotIn("rigid.lid_clear_mm", book)
        self.assertIn("rigid.lid_depth_min_mm", lid)
        self.assertNotIn("rigid.liner_inset_mm", lid)


if __name__ == "__main__":
    unittest.main()
