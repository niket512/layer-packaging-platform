"""The reading decides the city, the pouch and the wrap of a typed message: no word list does."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import find_market  # noqa: E402


class ReadingRouting(unittest.TestCase):
    def test_city_comes_from_the_reading_only_when_it_is_a_known_place(self):
        out = find_market._clean_read({"city": "Bengaluru"}, False)
        self.assertEqual(out["city"], "Bengaluru")
        self.assertIsNone(find_market._clean_read({"city": "Pune"}, False)["city"])
        self.assertIsNone(find_market._clean_read({}, False)["city"])

    def test_pouch_is_true_only_when_the_reading_says_so(self):
        self.assertTrue(find_market._clean_read({"pouch": True}, False)["pouch"])
        self.assertFalse(find_market._clean_read({"pouch": "yes"}, False)["pouch"])
        self.assertFalse(find_market._clean_read({}, False)["pouch"])

    def test_wrap_must_be_a_known_wrap(self):
        self.assertEqual(find_market._clean_read({"wrap": "kraft"}, False)["wrap"], "kraft")
        self.assertIsNone(find_market._clean_read({"wrap": "glitter"}, False)["wrap"])

    def test_pizza_message_keeps_the_city_and_the_food_type(self):
        # material is only filled with the designs list (H); without it the type and city still come through
        out = find_market._clean_read({"what": "pizza box", "material": "corrugated", "type": "food", "city": "Bengaluru"}, False)
        self.assertEqual((out["city"], out["type"]), ("Bengaluru", "food"))


if __name__ == "__main__":
    unittest.main()
