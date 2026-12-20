"""BOARD_FROM_STOCK_MATRIX section 5 (19 Dec 2026): the four strengths are ours, the board is built from the papers in stock.
B3 cheapest build from stocked kraft, B4 demo cards on the default papers, B2 old strength keys, B6 a custom BS,
decision 2 (a level no stock reaches), B9 typed grades are not read."""
import copy
import itertools
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import catalog  # noqa: E402
import pricing  # noqa: E402

STOCK = {"18": [120, 150], "22": [150, 180]}
BOX = {"style": "rsc", "inner_dims": [300, 200, 150], "quantity": 1000, "print_method": "none", "ply": 3, "flute": "B"}


def stock_card(stock=None, **extra):
    return {"board_source": "reels", "capability": {"plies": [3, 5]}, "materials": {"papers_stocked": {"kraft": stock or STOCK}}, **extra}


def papers(stock):
    return sorted({(g, int(b)) for b, gs in stock.items() for g in gs})


def rank_takeup(full):
    m = full["materials"]
    return sum(m["takeup"].get(f, 1.35) for f in ("E", "B", "C")) / 3          # the ranking take-up stock_build uses


def brute(full, stock, target, ply=3):
    """Every (top, flute, inner) combination that obeys the sense rules, as (cost per m2, bs, combo)."""
    m = full["materials"]
    tk = rank_takeup(full)
    nf = (ply - 1) // 2
    nmid = nf - 1
    out = []
    for t, f, i in itertools.product(papers(stock), repeat=3):
        if t[0] < i[0] or f[0] > i[0]:
            continue                                         # top at least as heavy as the inner; flute no heavier than the liners
        rate = lambda p: pricing.kraft_rate(m, p[1], p[0])    # noqa: E731
        cost = (t[0] * rate(t) + i[0] * rate(i) + nmid * f[0] * rate(f) + nf * f[0] * tk * rate(f)) / 1000
        bs = (t[0] * t[1] + i[0] * i[1] + nmid * f[0] * f[1] + nf * f[0] * f[1] * 0.5) / 1000
        out.append((cost, bs, (t, f, i)))
    return out


def layer_bs(board):
    """Our trade rule over a priced board's layers: GSM x BF / 1000, the flute paper at half."""
    total = 0.0
    for l in board["layers"]:
        if l["role"] == "Starch":
            continue
        flute = "medium" in l["role"].lower() or "flute" in l["role"].lower()
        total += l.get("flat_gsm", l["gsm"]) * l["bf"] / 1000 * (0.5 if flute else 1)
    return total


class B3CheapestBuild(unittest.TestCase):
    def test_medium_3_ply_is_the_cheapest_passing_combination(self):
        full = pricing.full_rate_card(stock_card())
        g = full["materials"]["grades"]["medium"]
        self.assertTrue(g.get("from_stock"))
        target = pricing.bs_target("medium", 3)
        cands = brute(full, STOCK, target)
        passing = [c for c in cands if c[1] >= target - 1e-9]
        self.assertTrue(passing)
        best_cost = min(c[0] for c in passing)
        top, flute, inner = (g["top_gsm"], g["top_bf"]), (g["medium_gsm"], g["medium_bf"]), (g["inner_gsm"], g["inner_bf"])
        mine = [c for c in cands if c[2] == (top, flute, inner)]
        self.assertEqual(len(mine), 1, "the chosen papers are a combination of the stock that obeys the sense rules")
        self.assertAlmostEqual(mine[0][0], best_cost, places=6)
        self.assertGreaterEqual(mine[0][1], target - 1e-9)

    def test_every_level_and_ply_obeys_the_sense_rules_and_the_target(self):
        full = pricing.full_rate_card(stock_card())
        for level in pricing.BS_LEVELS:
            g = full["materials"]["grades"][level]
            for ply in (3, 5, 7):
                with self.subTest(level=level, ply=ply):
                    gp = pricing.grade_at(g, ply)
                    layup = pricing.grade_layup(gp, ply)
                    self.assertGreaterEqual(gp["top_gsm"], gp["inner_gsm"])
                    self.assertLessEqual(gp["medium_gsm"], gp["inner_gsm"])
                    self.assertTrue(all(x[0] in {a for a, _ in papers(STOCK)} for x in pricing.grade_layers(gp, ply)))
                    # 5/7-ply middle liners of a stock build are the flute paper
                    if ply > 3:
                        self.assertEqual(layup[2], gp["medium_gsm"])
                    if not g.get("short", {}).get(str(ply)):
                        self.assertGreaterEqual(g["bs_est"][str(ply)], round(pricing.bs_target(level, ply), 1) - 1e-9)

    def test_a_single_paper_stocked_makes_a_symmetric_board(self):
        full = pricing.full_rate_card(stock_card({"18": [150]}))
        for level in pricing.BS_LEVELS:
            g = full["materials"]["grades"][level]
            self.assertEqual((g["top_gsm"], g["medium_gsm"], g["inner_gsm"]), (150, 150, 150), level)
            self.assertEqual((g["top_bf"], g["medium_bf"], g["inner_bf"]), (18, 18, 18), level)

    def test_the_card_prices_on_the_stock_build(self):
        q = pricing.quote({**BOX, "strength": "medium"}, stock_card())
        self.assertTrue(q["can_make"], q.get("cannot"))
        self.assertTrue(q["board"]["label"].endswith("(our estimate; the mill certificate confirms)"))
        self.assertIn("BS about", q["board"]["label"])


class B4DemoCards(unittest.TestCase):
    def test_every_demo_card_runs_the_default_papers(self):
        for mid, raw in catalog.DEMO_MAKERS:
            full = pricing.full_rate_card(raw)
            for level in pricing.BS_LEVELS:
                base = pricing.DEFAULT_RATE_CARD["materials"]["grades"][level]
                g = full["materials"]["grades"][level]
                want = {f"{k}_{x}": base[f"{k}_gsm"] if x == "gsm" else pricing.bf_listed(full["materials"]["paper_bf"], base[f"{k}_bf"])
                        for k in ("top", "medium", "inner") for x in ("gsm", "bf")}
                with self.subTest(maker=mid, level=level):
                    self.assertEqual({k: g[k] for k in want}, want)
                    self.assertFalse(g.get("from_stock"))


class B2OldStrengthKeys(unittest.TestCase):
    def test_an_old_spec_with_heavy_still_prices(self):
        for rc in ({}, stock_card()):
            q = pricing.quote({**BOX, "strength": "heavy"}, rc)
            self.assertTrue(q["can_make"], q.get("cannot"))
            self.assertGreater(q["selected"]["per_box"], 0)

    def test_targets_are_the_default_grades_bs(self):
        self.assertAlmostEqual(pricing.bs_target("standard", 3), 6.0)          # 20 Dec (decision 2): was 6.48
        for level in pricing.BS_LEVELS:
            self.assertGreaterEqual(pricing.grade_bs_est(pricing.DEFAULT_RATE_CARD["materials"]["grades"][level], 3) + 0.05,
                                    pricing.bs_target(level, 3))


class B6CustomBs(unittest.TestCase):
    def test_key_parsing(self):
        self.assertEqual(pricing.bs_of_key("bs_12"), 12)
        self.assertEqual(pricing.bs_of_key("bs_12_5"), 12.5)
        for bad in (None, "", "standard", "bs_", "bs_x", "bs_12_", "bs_12_55", "bs_0", "bs_99", "BS_12", "bs_12_5_1"):
            self.assertIsNone(pricing.bs_of_key(bad), bad)

    def test_a_custom_strength_builds_a_board_at_that_bs(self):
        strong = {"18": [150, 180], "22": [180, 200, 250]}                  # a stock that can reach BS 12 at 3-ply
        for key, want in (("bs_12", 12), ("bs_12_5", 12.5)):
            q = pricing.quote({**BOX, "strength": key}, stock_card(strong))
            self.assertTrue(q["can_make"], q.get("cannot"))
            self.assertGreaterEqual(layer_bs(q["board"]), want - 1e-9, key)

    def test_with_no_stock_the_lightest_default_that_meets_it(self):
        q = pricing.quote({**BOX, "strength": "bs_12"}, {})
        self.assertTrue(q["can_make"], q.get("cannot"))
        self.assertGreaterEqual(layer_bs(q["board"]), 12)


class Decision2ShortLevels(unittest.TestCase):
    def test_a_level_no_stock_reaches_offers_the_strongest_it_can_build(self):
        stock = {"18": [100, 120]}
        full = pricing.full_rate_card(stock_card(stock))
        g = full["materials"]["grades"]["extra_heavy"]
        self.assertTrue(g["short"].get("3") is True)
        self.assertEqual(g["short"].get("3"), True)
        best = max(c[1] for c in brute(full, stock, 0))
        self.assertAlmostEqual(g["bs_est"]["3"], round(best, 1))
        self.assertLess(g["bs_est"]["3"], pricing.bs_target("extra_heavy", 3))
        self.assertIn(f"BS {g['bs_est']['3']:g} kg/cm²", pricing.grade_label(full, "extra_heavy", 3))
        self.assertTrue(pricing.quote({**BOX, "strength": "extra_heavy"}, stock_card(stock))["can_make"])

    def test_a_level_that_is_reached_is_not_short(self):
        g = pricing.full_rate_card(stock_card())["materials"]["grades"]["standard"]
        self.assertFalse(g["short"].get("3"))


class B9TypedGradesAreNotRead(unittest.TestCase):
    def test_a_typed_standard_grade_prices_the_same_as_none(self):
        typed = {"materials": {"grades": {"standard": {"top_gsm": 300, "top_bf": 22, "medium_gsm": 200, "inner_gsm": 250}}}}
        for base in ({}, stock_card()):
            with_typed = pricing.deep_merge(base, typed)
            for ply, fl in ((3, "B"), (5, "BC")):
                sp = {**BOX, "ply": ply, "flute": fl, "strength": "standard"}
                rc0 = {**base, "capability": {"plies": [3, 5]}} if not base else base
                rc1 = pricing.deep_merge(rc0, typed)
                a, b = pricing.quote(sp, rc0), pricing.quote(sp, rc1)
                self.assertEqual(a["selected"]["per_box"], b["selected"]["per_box"], (bool(base), ply))
                self.assertEqual(a["board"]["label"], b["board"]["label"])
            self.assertNotEqual(pricing.full_rate_card(with_typed)["materials"]["grades"]["standard"]["top_gsm"], 300)

    def test_typed_custom_keys_and_stated_bs_are_dropped(self):
        full = pricing.full_rate_card({"materials": {"grades": {"custom_1": {"top_gsm": 200}, "heavy": {"bs": {"3": 30}}}}})
        self.assertEqual(sorted(full["materials"]["grades"]), sorted(pricing.BS_LEVELS))
        self.assertNotIn("bs", full["materials"]["grades"]["heavy"])

    def test_the_jobs_custom_grade_is_the_one_kept(self):
        f = {**BOX, "strength": pricing.JOB_GRADE, "custom_grade": {"top": [200, 22], "medium": [120, 18], "inner": [150, 18]}}
        q = pricing.quote(f, pricing.with_job_grade({}, f))
        self.assertTrue(q["can_make"], q.get("cannot"))
        self.assertEqual(q["board"]["layers"][0]["gsm"], 200)


class LadderSkipsIdenticalRungs(unittest.TestCase):
    def test_a_rung_whose_board_is_an_earlier_rung_is_skipped(self):
        one = pricing.full_rate_card(stock_card({"18": [150]}))          # one paper stocked: every strength is one board at a ply and flute
        default = pricing.full_rate_card({})
        for style in ("rsc", "mailer"):
            ladder = pricing.board_ladder(one, style)
            boards = [(r["ply"], r["flute"]) for r in ladder]
            self.assertEqual(len(boards), len(set(boards)), style)
            self.assertLess(len(ladder), len(pricing.board_ladder(default, style)), style)
            self.assertGreaterEqual(len(ladder), 1)


if __name__ == "__main__":
    unittest.main()


class UnpricedBf(unittest.TestCase):                 # 20 Dec (user): a BF in the factory's own list left without a price is not used
    def test_gsms_under_an_unpriced_bf_build_nothing(self):
        k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        k["materials"].update(paper_bf={"18": 38, "30": None}, paper_bf_whole=True,
                              papers_stocked={"kraft": {"18": [120, 150, 180], "30": [100, 120, 150, 180, 200]}})
        full = pricing.full_rate_card(k)
        self.assertEqual({bf for _, bf in pricing.stock_kraft(full)}, {18})
        for lv in pricing.BS_LEVELS:
            g = full["materials"]["grades"][lv]
            self.assertTrue(all(g[f] == 18 for f in ("top_bf", "medium_bf", "inner_bf")), lv)
        k["materials"]["paper_bf"]["30"] = 56                                 # priced: used
        self.assertIn(30, {bf for _, bf in pricing.stock_kraft(pricing.full_rate_card(k))})


class CustomBsNoStock(unittest.TestCase):            # 20 Dec (audit): each ply its own lightest default level that meets the BS
    def card(self):
        return copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-NANDI"])

    def test_each_ply_takes_its_own_level(self):
        full = pricing.full_rate_card(self.card())
        g = pricing.grade_of(full, "bs_12")
        self.assertGreaterEqual(pricing.grade_bs_est(g, 3), 12)
        self.assertAlmostEqual(pricing.grade_bs_est(g, 5), pricing.grade_bs_est(pricing.grade_of(full, "medium"), 5), places=1)   # 13.3, not 22.7
        self.assertAlmostEqual(pricing.grade_bs_est(g, 7), pricing.grade_bs_est(pricing.grade_of(full, "standard"), 7), places=1)  # 14.0, not 30.9
        self.assertNotIn("short", g)

    def test_beyond_every_level_is_marked_short(self):
        g = pricing.grade_of(pricing.full_rate_card(self.card()), "bs_40")
        self.assertTrue(g["short"]["3"])
        self.assertLess(pricing.grade_bs_est(g, 3), 40)

    def test_the_5_ply_price_is_the_medium_board(self):
        k = self.card()
        spec_ = {"style": "rsc", "inner_dims": [400, 300, 300], "quantity": 1000, "print_method": "none", "ply": 5, "flute": "BC"}
        p = lambda st: pricing.quote({**spec_, "strength": st}, k, breaks=[1000])["selected"]["per_box"]   # noqa: E731
        self.assertEqual(p("bs_12"), p("medium"))


class ThinStockChips(unittest.TestCase):              # 20 Dec (audit): levels with the same board are offered once
    def test_one_paper_stocked_gives_one_chip(self):
        import level_board
        k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        k["materials"]["papers_stocked"] = {"kraft": {"18": [150]}}
        full = pricing.full_rate_card(k)
        lays = {(tuple(pricing.grade_layup(pricing.grade_at(full["materials"]["grades"][lv], 3), 3)),) for lv in pricing.BS_LEVELS}
        self.assertEqual(len(lays), 1)                     # every level builds 150/150/150: one board
        self.assertIn("seen, kept = set(), []", open(os.path.join(os.path.dirname(level_board.__file__), "level_board.py")).read())


class WhiteTopKeepsStrength(unittest.TestCase):       # 20 Dec (decision 1): on a board built from stock, white-top keeps the top liner's GSM x BF
    def card(self, wt):
        k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        k["capability"]["outside_faces"] = ["kraft", "white_top"]
        k["materials"].update(white_top_per_kg=55, papers_stocked={"kraft": {"18": [120, 150, 180], "22": [150, 180, 200]}, "white_top_bf": wt})
        return k

    def top(self, k, lv):
        q = pricing.quote({"style": "rsc", "inner_dims": [300, 200, 150], "quantity": 1000, "print_method": "none", "ply": 3, "flute": "B",
                           "strength": lv, "outside_face": "white_top"}, k, breaks=[1000])
        return next(l for l in q["board"]["layers"] if l.get("paper") == "white_top" or l["role"].startswith("White-top"))

    def test_the_lightest_white_top_that_matches_the_kraft_liner(self):
        k = self.card({"16": [200, 250, 300], "22": [150, 180, 200, 230]})
        g = pricing.full_rate_card(k)["materials"]["grades"]["heavy"]
        l = self.top(k, "heavy")
        self.assertGreaterEqual(l["gsm"] * l["bf"], g["top_gsm"] * g["top_bf"])
        self.assertEqual((l["gsm"], l["bf"]), (200, 22))             # 16 BF would need 300 GSM: heavier

    def test_none_reaches_it_falls_back_to_the_stock_rule(self):
        l = self.top(self.card({"22": [150, 180]}), "heavy")
        self.assertEqual((l["gsm"], l["bf"]), (180, 22))


class StandardSix(unittest.TestCase):                 # 20 Dec (decision 2): Standard is about BS 6.0 (other plies in proportion)
    def test_targets(self):
        self.assertAlmostEqual(pricing.bs_target("standard", 3), 6.0)
        self.assertAlmostEqual(pricing.bs_target("standard", 5), 10.26 * 6.0 / 6.48, places=2)
        self.assertAlmostEqual(pricing.bs_target("medium", 3), 8.46, places=2)            # the others unchanged

    def test_no_stock_prices_on_the_default_papers_as_before(self):
        g = pricing.full_rate_card(copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-NANDI"]))["materials"]["grades"]["standard"]
        self.assertEqual((g["top_gsm"], g["medium_gsm"], g["inner_gsm"]), (150, 120, 150))


class FluteCap(unittest.TestCase):                   # 20 Dec (user): a stock-built flute paper is at most 180 GSM
    def card(self, kraft):
        k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        k["materials"]["papers_stocked"] = {"kraft": kraft}
        return pricing.full_rate_card(k)

    def test_no_flute_above_180(self):
        full = self.card({"18": [120, 140, 150], "20": [150, 180], "22": [180, 200], "24": [250]})
        for lv in pricing.BS_LEVELS:
            for ply in (3, 5, 7):
                self.assertLessEqual(pricing.grade_at(full["materials"]["grades"][lv], ply)["medium_gsm"], pricing.FLUTE_MAX_GSM, (lv, ply))

    def test_only_heavy_paper_stocked_uses_the_lightest(self):
        full = self.card({"24": [250, 300]})
        self.assertEqual(full["materials"]["grades"]["standard"]["medium_gsm"], 250)
