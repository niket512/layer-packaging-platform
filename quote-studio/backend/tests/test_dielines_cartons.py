"""Product cartons (backend/dielines/cartons.py) and interior fitments (backend/dielines/inserts.py).
Run from quote-studio/: QS_QUIET=1 python3 -m unittest discover -s backend/tests"""
import math
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

import designs  # noqa: E402
import dieline  # noqa: E402

CARTONS = ["TUCK", "0215", "0240", "0443", "0713", "0717", "0730", "0886"]
INSERTS = ["0901", "0912", "0930", "0933", "0942", "0952", "0954", "0955"]


def gen(code, dims=(250, 180, 80), flute="B", form=None, features=()):
    return dieline.generate(designs.get(code)["base"], list(dims), flute, design=code, form=form, features=features)


def panels(g, label):
    return [p for p in g["panels"] if p[4] == label]


class Registered(unittest.TestCase):
    def test_all_codes_registered_on_their_catalogue_base(self):
        for code in CARTONS + INSERTS:
            with self.subTest(code=code):
                self.assertIn(code, dieline.DESIGN_GENERATORS)
                self.assertEqual(dieline.DESIGN_GENERATORS[code].base, designs.get(code)["base"])

    def test_sound_at_odd_sizes(self):
        for code in CARTONS + INSERTS:
            for dims in ([300, 200, 30], [120, 120, 40], [500, 120, 200], [60, 60, 60]):
                for fl in ("none", "E", "BC"):
                    with self.subTest(code=code, dims=dims, flute=fl):
                        g = gen(code, dims, fl)
                        self.assertGreater(g["net_m2"], 0)
                        self.assertLessEqual(g["net_m2"], g["blank_m2"] * 1.0001)
                        for s in g["segments"]:
                            self.assertGreaterEqual(min(s[:4]), -0.11)


class Cartons(unittest.TestCase):
    def test_tuck_reverse_tuck_end(self):
        g = gen("TUCK")
        self.assertEqual((g["joints"], g["lock_bottom"], g["pieces"]), (1, False, 1))
        ends = panels(g, "End")
        self.assertEqual(len(ends), 2)
        self.assertAlmostEqual(ends[0][2], 180 + 3.0)            # W + t, the narrow panels are End, not Side
        lids = panels(g, "Lid")
        self.assertEqual(len(lids), 2)                           # one at each end
        body_top = panels(g, "Front")[0][1]
        self.assertTrue(any(p[1] < body_top for p in lids) and any(p[1] > body_top for p in lids))
        flat = gen("TUCK", (300, 200, 20), "BC")
        tuck = panels(flat, "Tuck")[0]
        self.assertLessEqual(tuck[3], 0.6 * (20 + 7.0) + 0.1)    # tuck limited by the panel it goes into
        self.assertTrue(any("Tuck depth" in n for n in flat["notes"]))

    def test_0215_snap_bottom(self):
        g = gen("0215")
        self.assertEqual((g["joints"], g["lock_bottom"]), (1, False))
        flaps = panels(g, "Lock flap")
        self.assertEqual(len(flaps), 4)
        self.assertGreater(flaps[0][3], (180 + 3) / 2)           # flaps overlap past the centre
        self.assertEqual(len(panels(g, "Lid")), 1)
        self.assertEqual(len(panels(g, "Dust flap")), 2)

    def test_0240_header_with_euro_slots(self):
        g, base = gen("0240"), gen("0215")
        self.assertEqual(g["cutouts"], 2)                        # slot through both header layers
        self.assertEqual(len(panels(g, "Header")), 1)
        self.assertGreater(g["net_m2"], base["net_m2"])
        hdr = panels(g, "Header")[0]
        self.assertGreaterEqual(hdr[3], 35)

    def test_0443_folder_no_glue(self):
        g = gen("0443", (270, 90, 220))
        self.assertEqual((g["joints"], g["pieces"]), (0, 1))
        self.assertFalse(panels(g, "Glue flap"))
        self.assertEqual(len(panels(g, "End")), 2)
        self.assertEqual(len(panels(g, "Inner end")), 2)          # double-wall ends
        self.assertEqual(len(panels(g, "Dust flap")), 4)
        self.assertEqual(len(panels(g, "Tuck")), 1)

    def test_0713_crash_lock(self):
        g = gen("0713")
        self.assertEqual((g["joints"], g["lock_bottom"]), (1, True))
        flaps = panels(g, "Lock flap")
        PW = 180 + 3.0
        deep = [f for f in flaps if f[3] > PW / 2 + 1]
        half = [f for f in flaps if abs(f[3] - PW / 2) < 0.2]
        self.assertEqual((len(deep), len(half)), (2, 2))          # L flaps lock past W/2, W flaps W/2
        base = dieline.generate("crash_lock", [250, 180, 80], "B")
        self.assertFalse([p for p in base["panels"] if p[4] == "End"])   # the base generator mislabels these

    def test_0717_bottle_carrier(self):
        g = gen("0717", (240, 160, 200))
        self.assertEqual((g["joints"], g["lock_bottom"]), (1, True))
        self.assertEqual(g["cutouts"], 5)                        # three hand holes, two lock squares
        self.assertEqual(len(panels(g, "Handle")), 2)
        self.assertEqual(len(panels(g, "Centre handle")), 1)
        self.assertGreater(g["blank_mm"][1], 200 + 70)           # handle stands above the box
        self.assertGreater(g["net_m2"], gen("0713", (240, 160, 200))["net_m2"])

    def test_0730_hexagon(self):
        g = gen("0730", (200, 173.2, 150), "E")
        self.assertEqual((g["joints"], g["lock_bottom"]), (1, True))
        walls = panels(g, "Wall")
        self.assertEqual(len(walls), 6)
        for w in walls:                                          # regular when W = 0.866 L
            self.assertAlmostEqual(w[2], walls[0][2], delta=1.0)
        lid = panels(g, "Lid")[0]
        self.assertAlmostEqual(lid[2], 201.5, delta=0.2)
        self.assertAlmostEqual(lid[3], 174.7, delta=0.2)

    def test_0886_ecom(self):
        g = gen("0886")
        self.assertEqual((g["joints"], g["lock_bottom"]), (1, True))
        self.assertGreater(g["perf_m"], 0)                       # tear zip
        self.assertEqual(g["cutouts"], 1)                        # slot for the bottom tab
        self.assertEqual(len(panels(g, "Seal flap")), 1)
        self.assertEqual(len(panels(g, "Inner flap")), 1)
        deepest = max(p[3] for p in panels(g, "Lock flap"))
        self.assertGreater(deepest, 180 + 3.0)                   # long flap spans the base, plus its tab

    def test_windows_land_on_front(self):
        for code in ("TUCK", "0215", "0713"):
            g = gen(code, features=("window",))
            self.assertEqual(g["cutouts"], 1, code)


class Inserts(unittest.TestCase):
    def test_0901_pad(self):
        g = gen("0901")
        self.assertEqual((g["joints"], g["pieces"], g["crease_m"]), (0, 1, 0))
        self.assertAlmostEqual(g["net_m2"], 247 * 177 / 1e6, places=4)

    def test_0912_inner_tray(self):
        g = gen("0912")
        self.assertEqual(g["joints"], 0)
        self.assertEqual(len(panels(g, "Corner flap")), 4)
        self.assertAlmostEqual(g["outer_mm"][2], 32.0)           # 40 % of the box height
        self.assertGreater(g["net_m2"], gen("0901")["net_m2"])

    def test_0930_cross(self):
        g = gen("0930")
        self.assertEqual((g["pieces"], g["joints"]), (2, 0))
        self.assertEqual([p[2] for p in panels(g, "Long strip")], [247.0])
        self.assertEqual([p[2] for p in panels(g, "Short strip")], [177.0])

    def test_0933_grid_honours_cells(self):
        g = gen("0933", form="cells:3x2")
        self.assertEqual(g["pieces"], 1 + 2)
        self.assertEqual(g["form"], "cells:3x2")
        default = gen("0933")
        self.assertEqual(default["form"], "cells:4x3")
        big = gen("0933", form="cells:6x4")
        self.assertGreater(big["net_m2"], g["net_m2"])
        self.assertGreater(big["cut_m"], g["cut_m"])
        self.assertEqual(gen("0933", form="cells:x")["form"], default["form"])

    def test_0942_end_cushion(self):
        g = gen("0942", (400, 300, 160))
        self.assertEqual(g["joints"], 2)
        self.assertEqual(len(panels(g, "Tube wall")), 8)
        plat = panels(g, "Platform")[0]
        self.assertAlmostEqual(plat[2], 297 - 2 * 40, places=1)
        self.assertEqual(round(g["crease_m"], 2), round(10 * 397 / 1000, 2))

    def test_0952_bridge_holes(self):
        g = gen("0952", form="cells:4x1")
        self.assertEqual(g["cutouts"], 4)
        legs = panels(g, "Leg")
        self.assertEqual(len(legs), 2)
        self.assertAlmostEqual(legs[0][2], 80 - 3.0)
        self.assertLess(g["net_m2"], g["blank_m2"])                 # holes stripped out

    def test_0954_platform_holder(self):
        g = gen("0954")
        self.assertEqual(g["joints"], 0)
        self.assertGreater(g["cutouts"], 0)
        self.assertAlmostEqual(panels(g, "Leg")[0][2], 77.0)
        self.assertEqual(len(panels(g, "Skirt")), 3)

    def test_0955_riser(self):
        g = gen("0955")
        self.assertEqual((g["cutouts"], g["joints"]), (0, 0))
        self.assertLess(g["outer_mm"][2], 80)
        self.assertEqual(len(panels(g, "Riser wall")), 4)

    def test_features_do_not_cut_inserts(self):
        g = gen("0933", features=("window", "handle_holes", "vents"))
        self.assertEqual(g["cutouts"], 0)


if __name__ == "__main__":
    unittest.main()
