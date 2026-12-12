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
