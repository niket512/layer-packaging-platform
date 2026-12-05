"""Lid-and-base (telescope) and sleeve dielines: FEFCO 0300, 0306, 0307, 0310, 0312, 0320, 0330, 0503, 0509.
Run from quote-studio/: QS_QUIET=1 python3 -m unittest discover -s backend/tests"""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

import dieline  # noqa: E402

DIMS = [250, 180, 80]
L, W, H = DIMS


def gen(code, dims=DIMS, flute="B", form=None):
    base = "sleeve" if code.startswith("05") else "telescope"
    return dieline.generate(base, dims, flute, design=code, form=form)


def panels(g, label):
    return [p for p in g["panels"] if p[4] == label]


def short_side(p):
    return min(p[2], p[3])


class Telescope(unittest.TestCase):
    def test_make_counts(self):
        want = {"0300": (2, 2), "0306": (2, 2), "0307": (0, 2), "0310": (3, 3), "0312": (2, 2), "0320": (2, 2),
                "0330": (0, 2), "0503": (1, 1), "0509": (1, 2)}
        for code, (joints, pieces) in want.items():
            with self.subTest(code=code):
                g = gen(code)
                self.assertEqual(g["joints"], joints)
                self.assertEqual(g["pieces"], pieces)
                self.assertFalse(g["lock_bottom"])
                self.assertTrue(g["exact"])

    def test_lid_clears_base(self):
        for code in ("0300", "0306", "0307", "0310", "0312"):
            with self.subTest(code=code):
                g = gen(code)
                t = g["caliper_mm"]
                lid = panels(g, "Lid")[0]
                self.assertGreaterEqual(max(lid[2], lid[3]), L + 3 * t + 1)    # inside L + 2t + clearance, + t
                self.assertGreaterEqual(min(lid[2], lid[3]), W + 3 * t + 1)

    def test_lid_depths(self):
        t = 3.0
        full = short_side(panels(gen("0300"), "Lid side")[0])
        self.assertAlmostEqual(full, H + 2 * t, places=1)                         # 0300 lid covers the base
        shallow = short_side(panels(gen("0306"), "Lid side")[0])
        self.assertLess(shallow, 0.5 * H)                                         # 0306 shoe-box lid is shallow
        self.assertAlmostEqual(short_side(panels(gen("0306"), "Side")[0]), H + t, places=1)
        lid0320 = short_side(panels(gen("0320"), "Lid side")[0])
        self.assertAlmostEqual(lid0320, H + 2 * t, places=1)                      # both halves full depth
        cap = short_side(panels(gen("0310"), "Lid side")[0])
        self.assertLess(cap, H)

    def test_0306_lid_flaps_on_side_walls(self):
        g = gen("0306")
        x, y, w, h, _ = panels(g, "Lid")[0]
        # lid flap hinges: vertical creases on the floor's end lines, outside the floor's y range
        hinges = [s for s in g["segments"] if s[4] == "crease" and s[0] == s[2] and abs(s[0] - x) < 0.2
                  and max(s[1], s[3]) <= y + 0.2]
        self.assertTrue(hinges)
        bx, by, bw, bh, _ = panels(g, "Base")[0]
        # base flap hinges: horizontal creases on the floor's side lines, outside the floor's x range
        hinges = [s for s in g["segments"] if s[4] == "crease" and s[1] == s[3] and abs(s[1] - by) < 0.2
                  and max(s[0], s[2]) <= bx + 0.2]
        self.assertTrue(hinges)

    def test_0307_lock_corners(self):
        g, g0 = gen("0307"), gen("0300")
        self.assertEqual(g["joints"], 0)
        self.assertGreater(g["cut_m"], g0["cut_m"])                               # hooks and slits
        self.assertLess(g["net_m2"], g0["net_m2"])                                # ears smaller than flaps
        tall = gen("0307", [90, 60, 160])
        self.assertTrue(any("shortened" in n for n in tall["notes"]))

    def test_0310_tube_and_caps(self):
        g = gen("0310")
        sides = panels(g, "Side")
        self.assertEqual(len(sides), 2)
        self.assertAlmostEqual(short_side(sides[0]), H, places=1)                  # tube is H high
        self.assertEqual(len(panels(g, "Base")), 1)
        self.assertEqual(len(panels(g, "Lid")), 1)

    def test_0312_body_has_bottom_flaps(self):
        g = gen("0312")
        t = g["caliper_mm"]
        self.assertAlmostEqual(short_side(panels(g, "Side")[0]), H + 2 * t, places=1)
        self.assertGreater(g["blank_mm"][1] if g["blank_mm"][1] < g["blank_mm"][0] else g["blank_mm"][0],
                           H + 2 * t + (W + 2 * t) / 2 - 1)

    def test_0320_corrects_base_generator(self):
        g = gen("0320")
        old = dieline.generate("telescope", DIMS, "B")                            # base generator: shallow lid
        self.assertGreater(g["net_m2"], old["net_m2"])
        trays = gen("0320", form="trays")
        self.assertEqual(trays["form"], "trays")
        self.assertEqual(len(panels(trays, "Lid")), 1)
        self.assertIsNone(g["form"])

    def test_trays_form(self):
        for code in ("0300", "0306", "0307", "0310", "0312", "0330"):
            with self.subTest(code=code):
                self.assertEqual(gen(code, form="trays")["form"], "trays")
                self.assertIsNone(gen(code)["form"])

    def test_0330_double_walls(self):
        g, g0 = gen("0330"), gen("0300")
        self.assertGreater(g["net_m2"], g0["net_m2"] * 1.15)
        self.assertEqual(len(panels(g, "Inner side")), 2)
        self.assertEqual(len(panels(g, "Inner lid end")), 2)
        self.assertGreaterEqual(g["cutouts"], 8)                                  # lock-tab slots in both floors
        self.assertEqual(g["joints"], 0)

    def test_0503_wraps_w_by_h(self):
        g = gen("0503")
        t = g["caliper_mm"]
        gl = 20 + t
        self.assertAlmostEqual(g["blank_mm"][0], gl + 2 * (W + t) + 2 * (H + t), places=0)
        self.assertAlmostEqual(g["blank_mm"][1], L, places=0)
        self.assertAlmostEqual(short_side(panels(g, "Side")[0]), H + t, places=1)
        old = dieline.generate("sleeve", DIMS, "B")                               # base generator wraps L × W
        self.assertGreater(g["net_m2"], old["net_m2"])

    def test_0509_drawer(self):
        g = gen("0509")
        t = g["caliper_mm"]
        ends = panels(g, "End")
        self.assertEqual(len(ends), 2)
        self.assertAlmostEqual(short_side(ends[0]), H + t, places=1)
        self.assertEqual(len(panels(g, "Inner top")), 2)
        sl = panels(g, "Side")[0]
        self.assertAlmostEqual(short_side(sl), H + 3 * t + 2, places=1)           # sleeve clears the inner piece
        self.assertGreater(g["net_m2"], gen("0503")["net_m2"])

    def test_big_boxes_fit_a_sheet(self):
        for code in ("0300", "0306", "0307", "0310", "0312", "0320", "0330", "0503", "0509"):
            with self.subTest(code=code):
                bw, bh = sorted(gen(code, [400, 300, 120])["blank_mm"])
                self.assertLessEqual(bw, 1400)
                self.assertLessEqual(bh, 2000)


if __name__ == "__main__":
    unittest.main()
