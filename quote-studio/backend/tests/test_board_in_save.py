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
        self.assertIn("bp-change", (web / "board.js").read_text())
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
