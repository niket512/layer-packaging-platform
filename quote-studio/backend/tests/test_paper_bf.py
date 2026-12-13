"""Kraft prices by BF: the factory's own list. It can add a BF, remove one, and a blank or bad BF is flagged."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pricing  # noqa: E402

RSC = {"style": "rsc", "inner_dims": [300, 200, 150], "ply": 3, "flute": "B", "quantity": 1000}


def bfs(rc):
    return pricing.full_rate_card(rc)["materials"]["paper_bf"]


class PaperBf(unittest.TestCase):
    def test_new_card_has_the_usual_bfs(self):
        self.assertEqual(list(bfs({})), ["16", "18", "20", "22", "25"])

    def test_added_and_removed_bfs_are_kept(self):
        rc = {"materials": {"paper_bf": {"18": 38, "28": 52, "30": 55}, "paper_bf_whole": True}}   # the form saves the list whole
        self.assertEqual(bfs(rc), {"18": 38, "28": 52, "30": 55})
        self.assertEqual(pricing.validate_rate_card(rc), [])

    def test_a_grade_prices_at_its_bf_or_the_next_one_up(self):
        rc = {"materials": {"paper_bf": {"18": 40, "28": 60}}}
        layers = pricing.quote(RSC, rc)["board"]["layers"]
        self.assertEqual(layers[0]["per_kg"], 40)                          # standard grade: 18 BF liner
        self.assertEqual(pricing._bf_rate({"18": 40, "28": 60}, 22), 60)   # 22 BF: the next BF listed above

    def test_old_card_keeps_the_defaults(self):     # 12 Dec: only a list saved whole replaces them
        self.assertEqual(bfs({"materials": {"paper_bf": {"16": None, "18": 39}}}), {"16": 36, "18": 39, "20": 41, "22": 44, "25": 48})

    def test_bad_bfs_are_flagged(self):              # a bad BF is flagged; a BF row with no price is refused too (13 Dec: no silent fallback to another BF)
        bad = pricing.validate_rate_card({"materials": {"paper_bf": {"18": 38, "30": None, "abc": 1, "50": 3, "20": -1},
                                                        "paper_bf_whole": True}})
        self.assertEqual(sorted(set(bad)), sorted(["materials.paper_bf.abc", "materials.paper_bf.50", "materials.paper_bf.20", "materials.paper_bf.30"]))


if __name__ == "__main__":
    unittest.main()
