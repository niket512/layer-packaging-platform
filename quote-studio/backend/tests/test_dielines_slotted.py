"""Slotted cartons drawn exactly (backend/dielines/slotted.py): joints, pieces, lock bottoms, key dimensions and
sanity relations between designs. Run from quote-studio/."""
import math
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

import designs  # noqa: E402
import dieline  # noqa: E402

CODES = "0200 0201 0202 0203 0210 0212 0216 0217 0222 0409 0610 0621 0711 0715 0887".split()
DIMS = [250, 180, 80]


def gen(code, dims=DIMS, flute="B", features=(), form=None):
    return dieline.generate(designs.get(code)["base"], dims, flute, design=code, features=features, form=form)


def labels(g, name):
    return [p for p in g["panels"] if p[4] == name]


class SlottedDielines(unittest.TestCase):
    def test_all_registered_with_catalogue_base(self):
        for c in CODES:
            self.assertIn(c, dieline.DESIGN_GENERATORS, c)
            self.assertEqual(dieline.DESIGN_GENERATORS[c].base, designs.get(c)["base"], c)

    def test_joints_pieces_lock_bottom(self):
        want = {"0200": (1, 1, False), "0201": (1, 1, False), "0202": (1, 1, False), "0203": (1, 1, False),
                "0210": (1, 1, False), "0212": (1, 1, False), "0216": (1, 1, False), "0217": (1, 1, False),
                "0222": (1, 1, False), "0409": (0, 1, False), "0610": (2, 3, False), "0621": (2, 2, False),
                "0711": (1, 1, True), "0715": (1, 1, True), "0887": (1, 1, False)}
        for c, (j, p, lb) in want.items():
            g = gen(c)
            self.assertEqual((g["joints"], g["pieces"], g["lock_bottom"]), (j, p, lb), c)

    def test_0200_open_top(self):
        L, W, H = DIMS
        g, t = gen("0200"), 3.0
        self.assertAlmostEqual(g["blank_mm"][1], H + t + (W + 2 * t) / 2, delta=0.2)    # one fold, ½W flaps
        self.assertLess(g["net_m2"], gen("0201")["net_m2"])

    def test_0201_is_the_base_rsc(self):
        base = dieline.generate("rsc", DIMS, "B")
        g = gen("0201")
        self.assertEqual(g["net_m2"], base["net_m2"])
        self.assertEqual(g["blank_mm"], base["blank_mm"])

    def test_0202_overlap_and_0203_full_flaps(self):
        L, W, H = DIMS
        t = 3.0
        rsc, ovl, full = gen("0201"), gen("0202"), gen("0203")
        o = min(max(20.0, 0.15 * W), 60.0)
        self.assertAlmostEqual(ovl["blank_mm"][1], H + 2 * t + (W + 2 * t + o), delta=0.2)
        self.assertAlmostEqual(full["blank_mm"][1], H + 2 * t + 2 * (W + t), delta=0.2)  # FOL flaps = W
        self.assertLess(rsc["net_m2"], ovl["net_m2"])
        self.assertLess(ovl["net_m2"], full["net_m2"])

    def test_0210_0212_tuck_lids(self):
        g10, g12 = gen("0210"), gen("0212")
        self.assertEqual((len(labels(g10, "Lid")), len(labels(g10, "Bottom")), len(labels(g10, "Tuck"))), (1, 1, 2))
        self.assertEqual((len(labels(g12, "Lid")), len(labels(g12, "Tuck"))), (1, 1))
        self.assertEqual(len(labels(g10, "Dust flap")), 4)
        flat = gen("0210", [300, 250, 25])                         # tuck clamped inside a shallow wall
        for p in labels(flat, "Tuck"):
            self.assertLessEqual(p[3], 0.8 * 25 + 0.1)
        self.assertIn("Tuck depth limited by the panel", flat["notes"])

    def test_0216_snap_bottom(self):
        g = gen("0216")
        self.assertEqual(len(labels(g, "Lock flap")), 4)
        self.assertGreater(g["cut_m"], gen("0201")["cut_m"])     # shaped bottom flaps need more cutting

    def test_0217_0222_handles(self):
        L, W, H = DIMS
        g17, g22 = gen("0217"), gen("0222")
        self.assertEqual(g17["cutouts"], 4)                       # 2 hand holes + 2 gable slots
        self.assertEqual(g22["cutouts"], 6)                       # 2 hand holes + 4 flap slits
        hh = min(max(40.0, 0.4 * W), 70.0)
        self.assertAlmostEqual(g17["outer_mm"][2], H + 6 + hh, delta=0.2)
        for p in labels(g17, "Handle") + labels(g22, "Handle"):
            self.assertAlmostEqual(p[3], hh, delta=0.2)
        self.assertEqual(gen("0217", features=["handle_holes"])["cutouts"], 4)  # holes are built in, not doubled
        self.assertEqual(g22["panels"][0][4], "End")              # glue flap on the end wall

    def test_0409_hinged_lid(self):
        L, W, H = DIMS
        t = 3.0
        g = gen("0409")
        self.assertAlmostEqual(g["blank_mm"][0], 3 * H + 2 * W + 7 * t, delta=0.2)      # no glue flap
        self.assertEqual([len(labels(g, n)) for n in ("Front", "Base", "Back", "Lid", "End")], [1, 1, 1, 1, 2])

    def test_0610_bliss(self):
        L, W, H = DIMS
        g = gen("0610")
        ends = labels(g, "End")
        self.assertEqual(len(ends), 2)
        for p in ends:
            self.assertEqual((p[2], p[3]), (W, H))
        self.assertEqual(len(labels(g, "Glue flap")), 8)

    def test_0621_long_box(self):
        g = gen("0621", [800, 150, 150])
        self.assertEqual(len(labels(g, "End")), 4)
        self.assertEqual(len(labels(g, "Side")), 2)
        self.assertEqual(len(labels(g, "Post")), 2)

    def test_0711_crash_lock(self):
        L, W, H = DIMS
        g = gen("0711")
        diag = [s for s in g["segments"] if s[4] == "crease" and abs(abs(s[2] - s[0]) - abs(s[3] - s[1])) < 0.3
                and abs(s[2] - s[0]) > 10]
        self.assertEqual(len(diag), 2)                            # 45-degree glue folds on the long-wall flaps
        t = 3.0
        self.assertAlmostEqual(g["blank_mm"][1], (W + 2 * t) / 2 + H + 2 * t + 0.63 * W + t, delta=0.2)

    def test_0715_dividers(self):
        g, plain = gen("0715"), gen("0711")
        self.assertEqual(len(labels(g, "Divider")), 4)
        self.assertEqual(g["cutouts"], 2)                         # interlocking slots in the cross dividers
        self.assertGreater(g["net_m2"], plain["net_m2"])
        self.assertTrue(any("3 x 2" in n for n in gen("0715", form="cells:4x3")["notes"][1:]))

    def test_0887_self_seal(self):
        L, W, H = DIMS
        t = 3.0
        g = gen("0887")
        self.assertAlmostEqual(g["perf_m"], 2 * (L + t - 4) / 1000, delta=0.01)   # zip tear strip: two perf lines
        self.assertEqual(gen("0887", features=["tear_strip"])["perf_m"], g["perf_m"])
        self.assertEqual(labels(g, "Bottom flap")[0][3], W + 2 * t)              # full bottom flap
        self.assertEqual(len(labels(g, "Seal strip")), 2)
        self.assertTrue(any("adhesive" in n for n in g["notes"]))

    def test_all_sizes_sound(self):
        for c in CODES:
            for dims in ([400, 300, 30], [60, 40, 30], [100, 100, 400], [1000, 150, 150]):
                for fl in ("E", "BC", "none"):
                    with self.subTest(code=c, dims=dims, flute=fl):
                        g = gen(c, dims, fl)
                        self.assertGreater(g["net_m2"], 0)
                        self.assertLessEqual(g["net_m2"], g["blank_m2"] * 1.0001)
                        self.assertTrue(all(p[2] > 0 and p[3] > 0 for p in g["panels"]))
                        self.assertTrue(all(math.isfinite(v) for s in g["segments"] for v in s[:4]))


if __name__ == "__main__":
    unittest.main()
