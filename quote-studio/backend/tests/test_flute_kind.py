"""A typed flute makes the box corrugated on the read, so a follow-up like "a flute box" switches the page's box type."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import find_market  # noqa: E402


class FluteKind(unittest.TestCase):
    def test_spec_reads_the_flute_and_ply(self):
        self.assertEqual(find_market._spec_of("a flute box manufacturer"), "A-flute")
        self.assertEqual(find_market._spec_of("3-ply E-flute mailer for 500 units"), "E-flute 3-ply")
        self.assertEqual(find_market._spec_of("rigid box for gifts"), "")
        self.assertEqual(find_market._spec_of("a flute player's box"), "")      # "a" is the article here, not a flute

    def test_flute_makes_the_read_corrugated(self):
        out = find_market._flute_kind("a flute box manufacturer", {"material": None, "design": None, "what": None, "board": None})
        self.assertEqual(out["material"], "corrugated")
        self.assertEqual(out["board"], "A-flute")
        self.assertEqual(out["what"], "A-flute corrugated box")

    def test_a_named_box_is_not_changed(self):
        out = find_market._flute_kind("E-flute mailer", {"material": "rigid", "design": None, "what": "rigid box", "board": None})
        self.assertEqual(out["material"], "rigid")
        out = find_market._flute_kind("E-flute mailer", {"material": None, "design": "0462", "what": None, "board": None})
        self.assertIsNone(out["material"])

    def test_no_flute_no_change(self):
        out = find_market._flute_kind("rigid box for luxury goods", {"material": None, "design": None, "what": None, "board": None})
        self.assertIsNone(out["material"])
        self.assertIsNone(out["what"])


if __name__ == "__main__":
    unittest.main()
