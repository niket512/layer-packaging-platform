"""Die-cut mailers / folders (backend/dielines/mailers.py): construction checks per design. Run from quote-studio/."""
import math
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

import designs  # noqa: E402
import dieline  # noqa: E402

CODES = ["0427", "0427.1", "0401", "0404", "0418", "0421", "0426", "0429", "0462", "0471", "0476", "0747", "0885",
         "0720"]
DIMS = [250, 180, 80]


def gen(code, dims=DIMS, flute="B", features=()):
    return dieline.generate(designs.get(code)["base"], dims, flute, design=code, features=features)


def panels(g, label):
    return [p for p in g["panels"] if p[4] == label]


class Mailers(unittest.TestCase):
    def test_all_registered_with_catalogue_base(self):
        for c in CODES:
            self.assertIn(c, dieline.DESIGN_GENERATORS, c)
            self.assertEqual(dieline.DESIGN_GENERATORS[c].base, designs.get(c)["base"], c)

    def test_make_flags(self):
        want = {"0427": (0, 1, False), "0427.1": (0, 2, False), "0401": (0, 1, False), "0404": (0, 2, False),
                "0418": (0, 1, False), "0421": (0, 1, False), "0426": (0, 1, False), "0429": (0, 1, False),
                "0462": (0, 1, False), "0471": (0, 1, False), "0476": (0, 1, False), "0747": (4, 1, False),
                "0885": (0, 1, False), "0720": (1, 1, True)}
        for c, (j, pcs, lock) in want.items():
            g = gen(c)
            self.assertEqual((g["joints"], g["pieces"], g["lock_bottom"]), (j, pcs, lock), c)

    def test_0427_rolled_end_walls_and_lock_slots(self):
        g = gen("0427")
        t = g["caliper_mm"]
        ends, inner = panels(g, "End"), panels(g, "Inner end")
        self.assertEqual((len(ends), len(inner)), (2, 2))
        self.assertAlmostEqual(ends[0][2], 80 + t, places=1)          # outer wall H + t
        self.assertAlmostEqual(inner[0][2], 80 - t, places=1)         # inner wall H - t
        self.assertEqual(g["cutouts"], 4)                             # two lock slots per end, in the base
        self.assertEqual(len(panels(g, "Ear")), 4)                    # ears on front and back walls
        self.assertEqual(len(panels(g, "Dust flap")), 2)
        tuck = panels(g, "Tuck")[0]
        self.assertLessEqual(tuck[3], 80 - t + 0.1)                   # tuck no deeper than the front wall
        self.assertEqual(g["outer_mm"][0], round(250 + 4 * t, 1))     # double end walls

    def test_tuck_ears_and_lid_variants(self):
        a, b, c = gen("0427"), gen("0429"), gen("0421")
        self.assertGreater(a["net_m2"], b["net_m2"])                  # 0427 tuck carries ears, 0429 plain
        self.assertEqual(panels(c, "Dust flap"), [])                  # 0421 plain lid
        self.assertGreater(b["net_m2"], c["net_m2"])
        self.assertAlmostEqual(panels(c, "Tuck")[0][3], 0.45 * 80, places=1)

    def test_0427_1_two_blanks(self):
        g, one = gen("0427.1"), gen("0427")
        self.assertEqual(len(panels(g, "Lid back")), 1)
        self.assertGreater(g["net_m2"], one["net_m2"])                # the lid piece has its own back panel
        self.assertGreater(g["blank_mm"][0], 2 * (250 + 20))         # pieces side by side

    def test_0885_seal_flap_tear_strip(self):
        g = gen("0885")
        t = g["caliper_mm"]
        self.assertEqual(len(panels(g, "Seal flap")), 1)
        self.assertEqual(panels(g, "Tuck"), [])
        self.assertAlmostEqual(g["perf_m"], 2 * (250 + 2 * t - 2 * t) / 1000, places=2)

    def test_0418_locked_lip(self):
        g = gen("0418")
        t = g["caliper_mm"]
        self.assertAlmostEqual(panels(g, "Lid lip")[0][3], 80 + t, places=1)
        self.assertEqual(len(panels(g, "Inner lip")), 1)
        self.assertEqual(g["cutouts"], 4 + 3)                         # base slots + lip slots

    def test_0426_double_front(self):
        g = gen("0426")
        t = g["caliper_mm"]
        self.assertAlmostEqual(panels(g, "Inner front")[0][3], 80 - t, places=1)
        self.assertEqual(panels(g, "Inner end"), [])                  # single end walls
        self.assertEqual(len(panels(g, "Ear")), 4)                    # ears on the end walls
        self.assertEqual(g["cutouts"], 3)

    def test_0471_end_walls_on_back(self):
        g = gen("0471", [200, 200, 180])
        self.assertEqual(len(panels(g, "End")), 2)
        self.assertEqual(len(panels(g, "Base flap")), 2)
        self.assertEqual(g["cutouts"], 2)                             # one slot per base flap
        back = panels(g, "Back")[0]
        for e in panels(g, "End"):                                    # hinged on the back wall's ends
            self.assertAlmostEqual(e[1], back[1], places=1)
            self.assertAlmostEqual(e[3], back[3], places=1)
        tall = gen("0471", [90, 60, 160])
        self.assertTrue(any("Tuck ears left out" in n for n in tall["notes"]))

    def test_0747_glued_corners(self):
        g = gen("0747")
        self.assertEqual(len(panels(g, "Glue flap")), 4)
        self.assertEqual(len(panels(g, "Rim")), 2)
        self.assertLess(g["net_m2"], gen("0427")["net_m2"])          # single walls

    def test_chamfered_designs(self):
        p, o = gen("0462", [300, 300, 50]), gen("0476", [300, 300, 50])
        self.assertEqual(p["cutouts"], 4)                             # 2 base + 2 lid corner-wall slots
        self.assertEqual(o["cutouts"], 4)                             # 4 corner walls
        t = o["caliper_mm"]
        fw = panels(o, "Front wall")[0][2]
        self.assertAlmostEqual(fw, (300 + 2 * t) * math.sqrt(2) / (2 + math.sqrt(2)), places=0)   # regular octagon
        self.assertEqual(len(panels(p, "Lid end")), 2)
        self.assertEqual(len(panels(p, "Ear")), 2)                    # square back corners

    def test_0401_folder(self):
        g = gen("0401")
        t = g["caliper_mm"]
        flaps = panels(g, "Lid flap")
        self.assertEqual(len(flaps), 2)
        self.assertAlmostEqual(sum(f[3] for f in flaps), 180 + 3 * t, places=1)   # half-width flaps meet
        self.assertEqual(len(panels(g, "End flap")), 2)

    def test_0404_crossed_wraps(self):
        g = gen("0404")
        t = g["caliper_mm"]
        lo = 250 + 2 * t + 2
        self.assertAlmostEqual(g["crease_m"], (4 * 180 + 4 * lo) / 1000, places=2)
        self.assertEqual(g["cut_m"] > 0, True)

    def test_0720_crash_lock_hinged_lid(self):
        g = gen("0720")
        self.assertEqual(g["style"], "crash_lock")
        self.assertEqual(len(panels(g, "Lock flap")), 4)
        self.assertEqual(len(panels(g, "Inner end")), 2)
        self.assertEqual(len(panels(g, "Inner front")), 1)
        self.assertEqual(g["cutouts"], 3 + 1)                         # lip slots + bottom lock slot

    def test_window_goes_on_the_lid(self):
        for c in ["0427", "0429", "0418", "0426", "0471", "0885", "0462", "0476", "0747", "0720", "0427.1"]:
            g = gen(c, features=["window"])
            self.assertGreater(g["window_m2"], 0, c)

    def test_no_crossing_cuts(self):
        def cross(a, b, tol=0.3):
            (x1, y1, x2, y2), (x3, y3, x4, y4) = a[:4], b[:4]
            d = (x2 - x1) * (y4 - y3) - (y2 - y1) * (x4 - x3)
            if abs(d) < 1e-9:
                return False
            ta = ((x3 - x1) * (y4 - y3) - (y3 - y1) * (x4 - x3)) / d
            tb = ((x3 - x1) * (y2 - y1) - (y3 - y1) * (x2 - x1)) / d
            la, lb = math.hypot(x2 - x1, y2 - y1), math.hypot(x4 - x3, y4 - y3)
            return tol / la < ta < 1 - tol / la and tol / lb < tb < 1 - tol / lb
        for c in CODES:
            for dims in ([250, 180, 80], [90, 60, 160], [400, 300, 25], [150, 150, 150]):
                g = gen(c, dims, "BC")
                cuts = [s for s in g["segments"] if s[4] == "cut"]
                other = g["segments"]
                for i, a in enumerate(cuts):
                    for b in other:
                        if b is not a and cross(a, b):
                            self.fail(f"{c} {dims}: {a} crosses {b}")


if __name__ == "__main__":
    unittest.main()
