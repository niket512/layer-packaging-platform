"""Design pictures (BUILD_PLAN_2026-12-13 phase 1): no two designs on one factory tab share a drawing recipe, so
nothing looks alike in a list. Pricing never reads art_recipe, so this guards the picture data only. Run from quote-studio/."""
import json
import os
import sys
import unittest
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

import designs  # noqa: E402

NOT_ON_FLUTE = {"shipping", "mailer", "lidbase", "insert"}      # as web/maker/maker.js CARTON_NOT_ON_FLUTE


def tab_designs(tab):
    out = []
    for d in designs.DESIGNS.values():
        m = designs.materials_of(d)
        if tab == "corrugated" and "corrugated" in m:
            out.append(d)
        elif tab == "rigid" and "rigid" in m:
            out.append(d)
        elif tab == "carton" and not d.get("carton_hidden") and (
                "card" in m or ("litholam" in m and d["family"] not in NOT_ON_FLUTE)):
            out.append(d)
    return out


class Art(unittest.TestCase):
    def test_every_design_has_a_recipe(self):
        for d in designs.DESIGNS.values():
            self.assertTrue((d.get("art_recipe") or {}).get("r"), d["code"])

    def test_no_two_designs_on_a_tab_share_a_picture(self):
        for tab in ("corrugated", "carton", "rigid"):
            seen = defaultdict(list)
            for d in tab_designs(tab):
                seen[json.dumps(d["art_recipe"], sort_keys=True)].append(d["code"])
            same = [v for v in seen.values() if len(v) > 1]
            self.assertEqual(same, [], f"{tab}: same picture {same}")


if __name__ == "__main__":
    unittest.main()
