"""Trays and displays: FEFCO 0422, 0430, 0448, 0485, 0718, 0802, 0808, 0818, 0825, 0826, 0830, 0874.
Run from quote-studio/: QS_QUIET=1 python3 -m unittest discover -s backend/tests"""
import itertools
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

import designs  # noqa: E402
import dieline  # noqa: E402

DIMS = [250, 180, 80]
CODES = ["0422", "0430", "0448", "0485", "0718", "0802", "0808", "0818", "0825", "0826", "0830", "0874"]


def gen(code, dims=DIMS, flute="B", form=None):
    return dieline.generate(designs.get(code)["base"], dims, flute, design=code, form=form)


def panels(g, label):
    return [p for p in g["panels"] if p[4] == label]


def count(g, kind):
    return sum(1 for s in g["segments"] if s[4] == kind)


def _crosses(a, b):
    (x1, y1, x2, y2), (x3, y3, x4, y4) = a[:4], b[:4]
    d = (x2 - x1) * (y4 - y3) - (y2 - y1) * (x4 - x3)
    if abs(d) < 1e-9:
        return False
    s = ((x3 - x1) * (y4 - y3) - (y3 - y1) * (x4 - x3)) / d
    u = ((x3 - x1) * (y2 - y1) - (y3 - y1) * (x2 - x1)) / d
    return 0.02 < s < 0.98 and 0.02 < u < 0.98


class Trays(unittest.TestCase):
    def test_make_counts(self):
        want = {"0422": (0, 1), "0430": (0, 1), "0448": (0, 1), "0485": (0, 1), "0718": (4, 1), "0802": (0, 1),
                "0808": (0, 1), "0818": (1, 1), "0825": (1, 1), "0826": (0, 1), "0830": (0, 4), "0874": (0, 1)}
        for code, (joints, pieces) in want.items():
            with self.subTest(code=code):
                g = gen(code)
                self.assertEqual(g["joints"], joints)
                self.assertEqual(g["pieces"], pieces)
                self.assertFalse(g["lock_bottom"])
                self.assertTrue(g["exact"])

    def test_no_parts_overlap(self):
        """No two rule lines cross: no flap or panel is drawn on top of another, at any proportion."""
        for code in CODES:
            for dims in ([250, 180, 80], [90, 60, 160], [400, 300, 40], [300, 80, 250]):
                with self.subTest(code=code, dims=dims):
                    segs = gen(code, dims, "BC")["segments"]
                    bad = [(a, b) for a, b in itertools.combinations(segs, 2) if _crosses(a, b)]
                    self.assertEqual(bad, [])

    def test_0422_rolled_end_walls_lock_into_base(self):
        g = gen("0422")
        t = g["caliper_mm"]
        self.assertEqual(len(panels(g, "Inner end")), 2)
        self.assertEqual(g["cutouts"], 4)                      # two lock-tab slots per end wall
        self.assertEqual(len(panels(g, "Corner flap")), 4)
        flap = panels(g, "Corner flap")[0]
        self.assertAlmostEqual(flap[2], (180 + 2 * t) / 2 - t - 1, delta=0.2)   # flaps meet mid end wall

    def test_0422_beats_the_generic_tray(self):
        """The generic tray has single walls and small ears; the real 0422 has double end walls."""
        exact = gen("0422")
        generic = dieline.generate("tray", DIMS, "B")
        self.assertGreater(exact["net_m2"], generic["net_m2"] * 1.2)

    def test_0430_all_walls_double_and_more_board_than_0422(self):
        g = gen("0430")
        self.assertEqual(len(panels(g, "Inner side")), 2)
        self.assertEqual(len(panels(g, "Inner end")), 2)
        self.assertEqual(panels(g, "Inner side")[0][3], 40.0)    # rim strip half the wall
        self.assertGreater(g["net_m2"], gen("0422")["net_m2"])

    def test_0448_gussets_from_a_plain_rectangle(self):
        g = gen("0448")
        self.assertEqual(len(panels(g, "Gusset")), 4)
        self.assertEqual(g["cutouts"], 0)
        bw, bh = g["blank_mm"]
        self.assertAlmostEqual(g["net_m2"], bw * bh / 1e6, delta=0.003)   # no corner waste but four slots

    def test_0718_glued_corners_fold_flat(self):
        g = gen("0718")
        diag = [s for s in g["segments"] if s[4] == "crease" and abs(s[0] - s[2]) > 1 and abs(s[1] - s[3]) > 1]
        self.assertEqual(len(diag), 4)                          # fold-flat creases in the end walls
        self.assertEqual(len(panels(g, "Glue flap")), 4)
        self.assertGreater(g["net_m2"], gen("0448")["net_m2"])   # double long walls

    def test_0802_low_front_tall_back(self):
        g = gen("0802", [250, 180, 150])
        t = g["caliper_mm"]
        lip = panels(g, "Front lip")[0]
        back = panels(g, "Back")[0]
        self.assertAlmostEqual(lip[3], 0.45 * 150 + t, delta=0.2)
        self.assertAlmostEqual(back[3], 150 + t, delta=0.2)
        self.assertEqual(g["cutouts"], 6)                        # three tabs at the back, three at the front
        self.assertAlmostEqual(panels(gen("0802", [250, 180, 150], form="v:40"), "Front lip")[0][3], 40 + t,
                               delta=0.2)

    def test_0808_header_and_wings(self):
        g = gen("0808", [250, 180, 200])
        t = g["caliper_mm"]
        self.assertAlmostEqual(panels(g, "Header")[0][3], 200 + t, delta=0.2)
        self.assertEqual(len(panels(g, "Header wing")), 2)
        self.assertEqual(len(panels(g, "Inner end")), 2)
        self.assertEqual(g["cutouts"], 5)                        # 3 front slots, 1 per end wall

    def test_0826_easel_legs_and_slits(self):
        g = gen("0826", [200, 80, 300])
        self.assertEqual(len(panels(g, "Side wall")), 2)
        hdr, base = panels(g, "Header")[0], panels(g, "Base")[0]
        self.assertGreater(hdr[2], base[2])                      # header overhangs the tray
        leg = panels(g, "Side wall")[0]
        self.assertGreater(leg[2], base[3])                      # legs run on behind the header

    def test_0874_open_back_sloped_ends(self):
        g = gen("0874", [250, 180, 120])
        self.assertEqual(panels(g, "Back"), [])
        self.assertEqual(len(panels(g, "Inner floor")), 1)
        self.assertEqual(g["cutouts"], 4)
        self.assertEqual(g["perf_m"], 0)

    def test_0485_tear_off_perforations(self):
        g = gen("0485")
        t = g["caliper_mm"]
        lid = panels(g, "Lid")[0]
        self.assertAlmostEqual(g["perf_m"], 2 * lid[2] / 1000, delta=0.01)   # both lid side flaps
        self.assertEqual(len(panels(g, "Dust flap")), 2)
        self.assertAlmostEqual(panels(g, "Back")[0][2], 80 + t, delta=0.2)
        self.assertEqual(g["cutouts"], 10)                       # 3 front + 3 back + 2 per end wall

    def test_0818_top_band_and_closing_bottom(self):
        g = gen("0818")
        t = g["caliper_mm"]
        bottoms = panels(g, "Bottom flap")
        self.assertEqual(len(bottoms), 4)
        self.assertAlmostEqual(bottoms[0][3], (180 + t) / 2, delta=0.2)   # tapered flaps meet edge to edge
        self.assertEqual(len(panels(g, "Top band")), 4)

    def test_0825_scoop_and_lock_end(self):
        g = gen("0825")
        t = g["caliper_mm"]
        scoop = panels(g, "Scoop")[0]
        self.assertAlmostEqual(scoop[3], (250 + t) / 2, delta=0.2)
        self.assertAlmostEqual(scoop[2], 180 + t, delta=0.2)
        self.assertEqual(len(panels(g, "Lock flap")), 2)

    def test_0830_shelves_are_pieces(self):
        g = gen("0830", [400, 300, 1400])
        self.assertEqual(g["pieces"], 4)
        self.assertEqual(len(panels(g, "Shelf")), 3)
        g5 = gen("0830", [400, 300, 1400], form="shelves:5")
        self.assertEqual(g5["pieces"], 6)
        self.assertGreater(g5["net_m2"], g["net_m2"])
        self.assertEqual(len(panels(g, "End")), 2)


if __name__ == "__main__":
    unittest.main()
