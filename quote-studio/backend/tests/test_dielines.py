"""Every exact design dieline, checked at several sizes and boards: sound outline, panel sizes that match the box,
plausible board area, and pricing that reads the dieline. Run from quote-studio/."""
import math
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

import catalog  # noqa: E402
import designs  # noqa: E402
import dieline  # noqa: E402
import pricing  # noqa: E402

SIZES = [[250, 180, 80], [150, 150, 150], [400, 300, 120], [90, 60, 160]]
FLUTES = ["E", "B", "BC"]
# canonical panel names → which two box dimensions their sides must be (inside size, plus board allowances)
CANON = {"Base": "LW", "Lid": "LW", "Top": "LW", "Bottom": "LW", "Front": "LH", "Back": "LH", "Side": "LH",
         "End": "WH"}


def _dims_ok(w, h, a, b, tol):
    return (abs(w - a) <= tol and abs(h - b) <= tol) or (abs(w - b) <= tol and abs(h - a) <= tol)


class ExactDielines(unittest.TestCase):
    def test_every_catalogue_design_has_an_exact_dieline(self):
        folded = {c for c, d in designs.DESIGNS.items() if not designs.rigid_only(d)}   # rigid: dielines/rigid.py
        self.assertEqual(sorted(folded - set(dieline.DESIGN_GENERATORS)), [])

    def test_registered_codes_are_catalogue_designs(self):
        for code, fn in dieline.DESIGN_GENERATORS.items():
            d = designs.get(code)
            self.assertIsNotNone(d, code)
            self.assertEqual(fn.base, d["base"], code)

    def test_every_design_at_every_size(self):
        for code in dieline.DESIGN_GENERATORS:
            for dims in SIZES:
                for fl in FLUTES:
                    with self.subTest(code=code, dims=dims, flute=fl):
                        g = dieline.generate(designs.get(code)["base"], dims, fl, design=code)
                        self.assertTrue(g["exact"])
                        self.assertEqual(g["design"], code)
                        self.assertGreater(g["cut_m"], 0)
                        self.assertGreater(g["net_m2"], 0)
                        self.assertLessEqual(g["net_m2"], g["blank_m2"] * 1.0001)
                        for x1, y1, x2, y2, k in g["segments"]:
                            self.assertIn(k, ("cut", "crease", "perf"))
                            for v, lim in ((x1, g["blank_mm"][0]), (x2, g["blank_mm"][0]), (y1, g["blank_mm"][1]), (y2, g["blank_mm"][1])):
                                self.assertGreaterEqual(v, -0.11)
                                self.assertLessEqual(v, lim + 0.11)
                        L, W, H = sorted(dims[:2], reverse=True) + [dims[2]]
                        t = g["caliper_mm"]
                        tol = 4 * t + 4
                        named = 0
                        for x, y, w, h, label in g["panels"]:
                            key = label.split(" ")[-1] if label.split(" ")[-1] in CANON else label
                            if key not in CANON or label.lower().startswith(("lid ", "inner ", "dust", "tuck", "glue")):
                                continue
                            pair = {"L": L, "W": W, "H": H}
                            a, b = pair[CANON[key][0]], pair[CANON[key][1]]
                            named += 1
                            self.assertTrue(_dims_ok(w, h, a, b, tol),
                                            f"{code} {label} is {w:.0f}×{h:.0f}, expected about {a:.0f}×{b:.0f}")
                        if designs.get(code)["family"] != "insert":
                            self.assertGreater(named, 0, f"{code}: label its base / walls with canonical names")

    def test_pricing_reads_the_dieline(self):
        rc = dict(catalog.DEMO_MAKERS)["MK-LAKEVIEW"]
        for code in dieline.DESIGN_GENERATORS:
            with self.subTest(code=code):
                q = pricing.quote({"design": code, "inner_dims": [250, 180, 80], "quantity": 1000,
                                   "print_method": "none"}, rc)
                g = dieline.generate(designs.get(code)["base"], [250, 180, 80], q["spec"]["flute"], design=code)
                self.assertAlmostEqual(q["geometry"]["net_m2"], g["net_m2"], places=4)
                self.assertFalse(any("adjusted" in n for n in q["geometry"].get("notes") or []))


if __name__ == "__main__":
    unittest.main()
