"""A save on the Material or Look step returns the Material step's data in the same trip (founder, 12 Dec 2026: no
wait on that step), the same as GET /board."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_qa_fix2 import brief, server, H  # noqa: E402
import level_board  # noqa: E402


class BoardRidesOnTheSave(unittest.TestCase):
    def test_board_comes_back_with_the_save(self):
        bid = brief()
        out = server.h_brief_config_set((bid,), {"set": {"weight_band": "0.5-2"}, "lite": True, "board": True})
        self.assertEqual(out["board"], level_board.h_board((bid,), {}, H))
        self.assertIn("finetune", out["board"])
        plain = server.h_brief_config_set((bid,), {"set": {"weight_band": "2-7"}, "lite": True})
        self.assertNotIn("board", plain)


class ThePageUsesIt(unittest.TestCase):
    def test_pick_line_and_cache(self):
        web = Path(__file__).resolve().parents[2] / "web" / "brand"
        self.assertIn("bchange", (web / "board.js").read_text())
        self.assertIn("boardNow", (web / "board.js").read_text())
        self.assertIn("board: true", (web / "brand.js").read_text())


if __name__ == "__main__":
    unittest.main()


class ThePickFollowsTheBrand(unittest.TestCase):
    """12 Dec 2026: the Material & strength pick is one board from what the brand gave above."""

    def pick(self, **fields):
        bid = brief()
        server.h_brief_config_set((bid,), {"set": {"design": "0427", "family": "mailer", "inner_dims": [250, 200, 100],
                                                    **fields}, "lite": True})
        d = level_board.h_board((bid,), {}, H)
        r = d["recommend"]
        card = next(c for c in d["ladder"] if (c["ply"], c["flute"], c["strength"]) == (r["ply"], r["flute"], r["strength"]))
        return card

    def test_heavier_needs_a_stronger_board(self):
        light, heavy = self.pick(weight_band="0.5-2"), self.pick(weight_band="7-15")
        self.assertGreater(heavy["metrics"]["holds_kg"], light["metrics"]["holds_kg"])
        self.assertGreaterEqual(heavy["metrics"]["holds_kg"], 12)

    def test_fragile_starts_one_board_stronger(self):
        plain, fragile = self.pick(weight_band="0.5-2"), self.pick(weight_band="0.5-2", fragility="high")
        self.assertGreater(fragile["price"], plain["price"])
        self.assertNotEqual((plain["ply"], plain["flute"], plain["strength"]),
                            (fragile["ply"], fragile["flute"], fragile["strength"]))


class PackagingReviewRules(unittest.TestCase):
    """12 Dec 2026 review (engineer, UX, buyer): top of the band, courier x1.25, fragile = B flute, 5-ply EB mailers."""

    def rec(self, **fields):
        bid = brief()
        server.h_brief_config_set((bid,), {"set": {"design": "0427", "family": "mailer", "inner_dims": [250, 200, 100],
                                                    **fields}, "lite": True})
        d = level_board.h_board((bid,), {}, H)
        r = d["recommend"]
        return d, next(c for c in d["ladder"] if (c["ply"], c["flute"], c["strength"]) == (r["ply"], r["flute"], r["strength"]))

    def test_courier_box_is_chosen_for_the_top_of_its_band(self):
        d, c = self.rec(weight_band="5-7", usage="courier")
        self.assertEqual(d["want_kg"], 8.75)
        self.assertGreaterEqual(c["metrics"]["holds_kg"], 8.75)

    def test_it_is_the_cheapest_board_that_passes(self):
        d, c = self.rec(weight_band="5-7", usage="courier")
        ok = [x for x in d["ladder"] if x["metrics"]["holds_kg"] >= 8.7 and x["metrics"]["stacks"] >= d["stack_need"]]
        self.assertEqual(c["price"], min(x["price"] for x in ok))
        self.assertEqual(c["ply"], 3)                   # a heavy 3-ply, not a jump to 5-ply

    def test_over_7_kg_is_5_ply_on_eb(self):
        _, c = self.rec(weight_band="7-15")
        self.assertEqual((c["ply"], c["flute"]), (5, "EB"))

    def test_perfume_is_fragile_and_gets_b_flute_not_more_weight(self):
        d, c = self.rec(weight_band="lt0.5", usage="courier", product_name="perfume bottle")
        self.assertTrue(d["fragile"])
        self.assertEqual((c["ply"], c["flute"], c["strength"]), (3, "B", "standard"))

    def test_the_brand_saying_not_fragile_wins(self):
        d, c = self.rec(weight_band="lt0.5", product_name="perfume bottle", fragility="low")
        self.assertFalse(d["fragile"])
        self.assertEqual(c["flute"], "E")

    def test_2_7_is_split_and_old_briefs_still_read(self):
        self.assertIn("2-7", server.spec.LEGACY_BANDS)
        self.assertTrue({"2-5", "5-7"} <= set(server.spec.ENUMS["weight_band"]))
        self.assertEqual(server.spec.design_kg("2-7"), 7)
        self.assertEqual(self.rec(weight_band="2-7")[0]["want_kg"], 7)


class ThePageRePicksLikeTheServer(unittest.TestCase):
    """A weight tap re-picks the board in the page before the save is back; it must be the server's board."""

    def test_same_board(self):
        import json, shutil, subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("no node")
        js = Path(__file__).resolve().parents[2] / "web" / "brand" / "board.js"
        cases = []
        for band in ["lt0.5", "0.5-2", "2-5", "5-7", "7-15", "gt15"]:
            for usage in ["retail", "courier"]:
                for name in ["Face cream", "Perfume bottle"]:
                    bid = brief()
                    server.h_brief_config_set((bid,), {"set": {"design": "0427", "family": "mailer",
                        "inner_dims": [250, 200, 100], "weight_band": band, "usage": usage, "product_name": name}, "lite": True})
                    d = level_board.h_board((bid,), {}, H)
                    rec = next(c for c in d["ladder"] if c.get("recommended"))
                    cases.append({"ladder": d["ladder"], "band": band, "courier": usage == "courier",
                                  "need": d.get("stack_need") or 0, "fragile": d["fragile"], "want": rec["id"]})
        code = ("const m = await import(process.argv[1]); const cs = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
                "console.log(JSON.stringify(cs.map(c => (m.pickBoard(c.ladder, c) || {}).id)));")
        out = subprocess.run([node, "--input-type=module", "-e", code.replace("require('fs')", "(await import('fs'))"),
                              js.as_uri()], input=json.dumps(cases), capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout), [c["want"] for c in cases])
