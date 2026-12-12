"""Trade names (catalog.TRADE_NAMES): the common word for a field, shown in brackets beside its official label.
Run from quote-studio/backend:  QS_QUIET=1 python3 -m unittest discover -s tests -q"""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

import catalog  # noqa: E402


class TradeNames(unittest.TestCase):
    def setUp(self):
        self.fields = {f[0]: f[1] for s in catalog.RATE_SECTIONS for f in s["fields"]}

    def test_every_key_is_a_rate_card_field(self):
        self.assertEqual([k for k in catalog.TRADE_NAMES if k not in self.fields], [])

    def test_flexo_plate_is_stereo(self):
        self.assertEqual(catalog.TRADE_NAMES["printing.flexo_plate_per_cm2"], "stereo")
        self.assertEqual(self.fields["printing.flexo_plate_per_cm2"], "Flexo plate")

    def test_short_and_not_the_label_itself(self):
        for path, alias in catalog.TRADE_NAMES.items():
            with self.subTest(path=path):
                self.assertLessEqual(len(alias), 25)
                self.assertNotEqual(alias.lower(), self.fields[path].lower())

    def test_payload_carries_them(self):
        self.assertEqual(catalog.payload()["trade_names"], catalog.TRADE_NAMES)


if __name__ == "__main__":
    unittest.main()
