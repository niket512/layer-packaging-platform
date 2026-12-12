"""The maker form's ⓘ text: web/maker/field_info.json must be an exact copy of the approved
research/maker-ui-audit/field_info_v3.json (the one source of truth). Regenerate with
cp research/maker-ui-audit/field_info_v3.json web/maker/field_info.json"""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "research" / "maker-ui-audit" / "field_info_v3.json"
WEB = ROOT / "web" / "maker" / "field_info.json"


class FieldInfo(unittest.TestCase):
    def test_web_copy_matches_source(self):
        if not SRC.exists():
            self.skipTest("research folder not shipped")
        self.assertEqual(SRC.read_bytes(), WEB.read_bytes(),
                         "web/maker/field_info.json is stale: copy research/maker-ui-audit/field_info_v3.json over it")

    def test_entries_are_complete(self):
        entries = json.loads(WEB.read_text())
        keys = [e["key"] for e in entries]
        self.assertEqual(len(keys), len(set(keys)))
        for e in entries:
            self.assertTrue(e.get("label") and e.get("text"), e["key"])          # one plain paragraph each


if __name__ == "__main__":
    unittest.main()
