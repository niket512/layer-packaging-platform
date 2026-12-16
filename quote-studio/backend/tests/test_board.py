"""L3 board step: ladders, meters and the /board endpoint. Run from quote-studio/:
python3 -m unittest discover -s backend/tests -v"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

import catalog  # noqa: E402
import db  # noqa: E402
import dieline  # noqa: E402
import level_board  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402

MAKERS = dict(catalog.DEMO_MAKERS)


def fresh_db():
    d = tempfile.mkdtemp()
    db.UPLOADS = Path(d) / "uploads"
    db.init(Path(d) / "t.db")
    for mid, data in catalog.DEMO_MAKERS:
        db.maker_put(mid, data)


def brief(maker, **fields):
    b = server.h_brief_create(None, {"maker": maker})
    sets = {"style": "mailer", "inner_dims": [250, 180, 80], "quantity": 1000, "print_look": "logo", **fields}
    server.h_brief_config_set((b["id"],), {"set": sets, "lite": True})
    return b["id"]


def board(bid):
    return level_board.h_board((bid,), None, server.H)


def metrics(ply, flute, strength, kg=1.5, style="mailer", dims=(250, 180, 80)):
    rc = pricing.full_rate_card({})
    s = pricing.norm_spec({"style": style, "inner_dims": list(dims), "ply": ply, "flute": flute, "strength": strength})
    geo = dieline.generate(style, s["inner_dims"], s["flute"], pricing.CALIPER_7PLY if ply == 7 else None)
    return pricing.board_metrics(pricing.board_build(s, rc), geo, kg)


class Metrics(unittest.TestCase):
    def test_reference_points(self):
        m = metrics(3, "B", "standard")
        self.assertAlmostEqual(m["ect"], 5.8, delta=0.1)              # standard 3-ply B ≈ 5.8 kN/m
        self.assertAlmostEqual(m["holds_kg"], 5, delta=0.6)          # standard 3-ply ≈ 5 kg
        self.assertAlmostEqual(metrics(3, "B", "heavy")["holds_kg"], 15, delta=1.5)
        self.assertAlmostEqual(metrics(5, "BC", "standard")["holds_kg"], 15, delta=1.5)
        self.assertEqual(metrics(3, "E", "standard")["print"], "crisp")
        self.assertEqual(metrics(3, "C", "standard")["print"], "bold")

    def test_monotonic_with_grade_and_ply(self):
        grades = ["standard", "medium", "heavy", "extra_heavy"]
        for ply, flute in ((3, "B"), (5, "BC")):
            ms = [metrics(ply, flute, g) for g in grades]
            for key in ("holds_kg", "burst", "ect", "bct_kg"):
                vals = [m[key] for m in ms]
                self.assertEqual(vals, sorted(vals), (ply, key))
                self.assertLess(vals[0], vals[-1])
        for g in grades:
            a, b, c = metrics(3, "C", g), metrics(5, "BC", g), metrics(7, "BC", g)
            for key in ("holds_kg", "ect", "bct_kg", "stacks"):
                self.assertLessEqual(a[key], b[key], (g, key))
                self.assertLessEqual(b[key], c[key], (g, key))

    def test_heavier_product_stacks_less(self):
        self.assertGreater(metrics(3, "B", "standard", kg=1)["stacks"], metrics(3, "B", "standard", kg=12)["stacks"])

    def test_white_top_sheets_cost_more_without_changing_kraft(self):
        rc = pricing.full_rate_card(MAKERS["MK-FOLDWELL"])
        s = pricing.norm_spec({"style": "mailer", "board_colour": "kraft"})
        bd = pricing.board_build(s, rc)
        kraft = pricing.sheet_board_rate(s, rc, bd)
        sw = {**s, "board_colour": "white"}
        white = pricing.sheet_board_rate(sw, rc, pricing.board_build(sw, rc))       # 17 Dec (AUDIT_FIX_MATRIX_1 C1): the white board, priced at kraft × the % once
        self.assertAlmostEqual(white / kraft, 1.08, places=3)
        old = pricing.full_rate_card({**MAKERS["MK-FOLDWELL"]})
        old["board_rates"].pop("white_top_pct")                         # a card without the key: no uplift
        self.assertAlmostEqual(pricing.sheet_board_rate(sw, old, pricing.board_build(sw, old)), kraft)


class Ladder(unittest.TestCase):
    def test_only_what_the_factory_makes(self):
        for mid, card in catalog.DEMO_MAKERS:
            rc = pricing.full_rate_card(card)
            for style in ("mailer", "rsc", "tuck_end", "telescope"):
                opts = pricing.board_options(rc, style)
                for r in pricing.board_ladder(rc, style):
                    self.assertIn(r["ply"], rc["capability"]["plies"], (mid, style))
                    self.assertIn(r["flute"], pricing.FLUTES_FOR_PLY[r["ply"]])
                    self.assertIn(r["flute"], opts["flutes"][r["ply"]], (mid, style))
                    if "reels" in pricing.board_sources(rc):
                        self.assertTrue(set(pricing._flutes(r["ply"], r["flute"])) <= set(rc["capability"]["flutes"]))
        ivory = pricing.board_ladder(pricing.full_rate_card(MAKERS["MK-IVORY"]), "mailer")   # 3-ply only
        self.assertEqual({r["ply"] for r in ivory}, {3})
        cartons = pricing.board_ladder(pricing.full_rate_card(MAKERS["MK-NANDI"]), "tuck_end")
        self.assertEqual({r["ply"] for r in cartons}, {3})                                  # product cartons: 3-ply

    def test_double_wall_never_on_3_ply(self):
        for _, card in catalog.DEMO_MAKERS:
            rc = pricing.full_rate_card(card)
            for st in ("mailer", "rsc", "tray"):
                for p, fl in pricing.board_options(rc, st)["flutes"].items():
                    self.assertTrue(all((len(f) == 2) == (p > 3) for f in fl))


class Endpoint(unittest.TestCase):
    def setUp(self):
        fresh_db()

    def check_board(self, d):
        self.assertTrue(d["ladder"])
        self.assertEqual(sum(c["current"] for c in d["ladder"]), 1)
        self.assertEqual(sum(c["recommended"] for c in d["ladder"]), 1)
        cur = next(c for c in d["ladder"] if c["current"])
        self.assertEqual(cur["price"], d["price"])
        for group in (d["ladder"], d["colour"], *d["finetune"].values()):
            for o in group:
                self.assertIsNotNone(o["price"])
                self.assertAlmostEqual(o["delta"], o["price"] - d["price"], places=2)
        for c in d["ladder"]:
            self.assertEqual(c["caliper_mm"], pricing.board_caliper(c["ply"], c["flute"]))
            self.assertTrue({"holds_kg", "stacks", "burst", "ect", "bct_kg", "print"} <= set(c["metrics"]))
            self.assertEqual(sum(l["role"] == "liner" for l in c["layers"]), (c["ply"] + 1) // 2)

    def test_mailer_at_a_corrugated_plant(self):
        d = board(brief("MK-NANDI"))
        self.check_board(d)
        self.assertEqual([c["id"] for c in d["ladder"]], ["light", "everyday", "sturdy", "strong"])
        self.assertEqual({o["value"] for o in d["colour"]}, {"kraft", "white"})
        self.assertGreater(next(o for o in d["colour"] if o["value"] == "white")["delta"], 0)
        prices = [c["price"] for c in d["ladder"]]
        self.assertLess(prices[0], prices[-1])

    def test_recommended_holds_the_product(self):
        for mid, extra in (("MK-NANDI", {"weight_band": "2-7"}), ("MK-LAKEVIEW", {"weight_band": "0.5-2"}),
                           ("MK-NANDI", {"style": "rsc", "inner_dims": [400, 300, 300], "weight_band": "7-15",
                                         "stacking": "medium"})):
            d = board(brief(mid, **extra))
            self.check_board(d)
            rec = next(c for c in d["ladder"] if c["recommended"])
            self.assertGreaterEqual(rec["metrics"]["holds_kg"], d["product_kg"], (mid, extra))
            self.assertGreaterEqual(rec["metrics"]["stacks"], d["stack_need"], (mid, extra))

    def test_factory_limits_hide_options(self):
        d = board(brief("MK-IVORY", print_look="none"))           # 3-ply only, no 5-ply card or chip
        self.check_board(d)
        self.assertEqual({c["ply"] for c in d["ladder"]}, {3})
        self.assertEqual([o["value"] for o in d["finetune"]["plies"]], [3])
        d = board(brief("MK-FOLDWELL"))                              # buys sheets: E/B/C, 5-ply only as BC
        self.check_board(d)
        self.assertTrue(all(c["flute"] in ("E", "B", "C") for c in d["ladder"]))

    def test_corrugated_offset_keeps_board_colour(self):          # 16 Dec (L1): offset prints on the board's own liner, so its colour shows
        d = board(brief("MK-KAVERI", print_look="full"))
        self.check_board(d)
        self.assertFalse(d["litholam"])
        self.assertTrue(d["colour"])

    def test_on_flute_hides_board_colour(self):
        d = board(brief("MK-KAVERI", material="carton", backing="flute", print_look="full"))
        self.check_board(d)
        self.assertTrue(d["litholam"])
        self.assertEqual(d["colour"], [])
        self.assertTrue(all(c["metrics"]["print"] == "crisp" for c in d["ladder"]))
        self.assertTrue(d["made_of"].get("carton", {}).get("boards"))           # M3: the printed sheet's board and GSM are asked

    def test_users_own_board_gets_a_card(self):
        bid = brief("MK-NANDI", ply=5, flute="BC", strength="standard")
        d = board(bid)
        self.check_board(d)
        cur = next(c for c in d["ladder"] if c["current"])
        self.assertEqual((cur["ply"], cur["flute"], cur["strength"]), (5, "BC", "standard"))

    def test_needs_a_factory(self):
        b = server.h_brief_create(None, {})
        with self.assertRaises(server.ApiError):
            board(b["id"])

    def test_route_is_registered(self):
        self.assertTrue(any(rx == r"/api/briefs/([\w-]+)/board" for _, rx, _ in level_board.ROUTES))


if __name__ == "__main__":
    unittest.main()
