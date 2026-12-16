"""Rigid box geometry (phase 1): backend/dielines/rigid.py. Spec: research/material-layer/RIGID_SPEC.md §1.
Run from quote-studio/backend: QS_QUIET=1 python3 -m unittest discover -s tests -q"""
import math
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

import dieline  # noqa: E402
from dielines import rigid  # noqa: E402
from dielines.rigid import rigid_geometry as rg  # noqa: E402

SIZES = [[200, 150, 75], [120, 90, 50], [400, 300, 150]]
CODES = list(rigid.DESIGNS)


def part(r, name):
    return next(p for p in r["parts"] if p["name"] == name)


def shell_board(l_in, w_in, d_in, t):
    l, w, h = l_in + 2 * t, w_in + 2 * t, d_in + t
    return [l + 2 * h, w + 2 * h], l * w + 2 * h * (l + w)


class Shells(unittest.TestCase):
    def test_lid_base_sizes(self):
        for L, W, H in SIZES:
            for t in (1.5, 2.0, 3.0):
                with self.subTest(dims=(L, W, H), t=t):
                    r = rg("R-LID", [L, W, H], greyboard_mm=t)
                    base, lid = part(r, "Base"), part(r, "Lid")
                    size, net = shell_board(L, W, H, t)
                    self.assertEqual(base["board_mm"], [round(v, 1) for v in size])
                    self.assertAlmostEqual(base["board_net_m2"], net / 1e6, places=4)
                    self.assertEqual(base["wrap_mm"], [round(size[0] + 30, 1), round(size[1] + 30, 1)])
                    # lid inside clears base outside by 2 × 1 mm; partial depth max(20, 0.3 H)
                    self.assertAlmostEqual(lid["inside_mm"][0], base["outside_mm"][0] + 2, places=1)
                    self.assertAlmostEqual(lid["inside_mm"][1], base["outside_mm"][1] + 2, places=1)
                    self.assertAlmostEqual(lid["inside_mm"][2], max(20, 0.3 * H), places=1)
                    self.assertEqual(r["outer_mm"], [round(L + 4 * t + 2, 1), round(W + 4 * t + 2, 1), round(H + 2 * t, 1)])
                    self.assertEqual(r["totals"]["wrapped_pieces"], 2)
                    self.assertEqual(r["totals"]["board_pieces"], 2)

    def test_full_lid_reaches_the_table(self):
        for L, W, H in SIZES:
            r = rg("R-LIDF", [L, W, H], greyboard_mm=2)
            base, lid = part(r, "Base"), part(r, "Lid")
            self.assertEqual(lid["outside_mm"][2], round(base["outside_mm"][2] + 2, 1))   # + lid top
            self.assertAlmostEqual(lid["inside_mm"][2], base["outside_mm"][2], places=1)
            self.assertGreater(r["totals"]["greyboard_m2"], rg("R-LID", [L, W, H])["totals"]["greyboard_m2"])

    def test_partial_lid_never_deeper_than_base(self):
        r = rg("R-LID", [100, 80, 15], greyboard_mm=1.5, turn_in_mm=10)
        self.assertLessEqual(part(r, "Lid")["inside_mm"][2], part(r, "Base")["outside_mm"][2])

    def test_wrap_net_matches_construction(self):
        # wrap net = blank − 4 corner squares + corner tabs, minus the mitre triangles
        L, W, H, t, T, a = 200, 150, 75, 2.0, 15.0, 10.0
        p = part(rg("R-LID", [L, W, H], greyboard_mm=t), "Base")
        l, w, h = L + 2 * t, W + 2 * t, H + t
        net = (l + 2 * h + 2 * T) * (w + 2 * h + 2 * T) - 4 * (h + T) ** 2 + 4 * a * h - 8 * T * T / 2
        self.assertAlmostEqual(p["wrap_net_m2"], net / 1e6, places=4)
        self.assertEqual(p["corner_tab_mm"], a)

    def test_l_is_the_longer_side(self):
        a, b = rg("R-LID", [150, 200, 75]), rg("R-LID", [200, 150, 75])
        self.assertEqual(a["inner_mm"], [200, 150, 75])
        self.assertEqual(a["totals"], b["totals"])


class Book(unittest.TestCase):
    def test_cover_boards(self):
        for L, W, H in SIZES:
            for t in (1.5, 2.5):
                with self.subTest(dims=(L, W, H), t=t):
                    r = rg("R-BOOK", [L, W, H], greyboard_mm=t)
                    Lt, Wt, Ht = L + 2 * t, W + 2 * t, H + t
                    back, spine, front, wrap = (part(r, n) for n in ("Cover back", "Cover spine", "Cover front", "Cover wrap"))
                    self.assertEqual(back["board_mm"], [round(Wt + 3, 1), round(Lt + 6, 1)])
                    self.assertEqual(front["board_mm"], back["board_mm"])
                    self.assertEqual(spine["board_mm"], [round(Ht + 2 * t, 1), round(Lt + 6, 1)])   # H + 3t
                    g = 2 * t + 1
                    span = 2 * (Wt + 3) + (Ht + 2 * t) + 2 * g
                    self.assertEqual(wrap["hinge_gap_mm"], round(g, 1))
                    self.assertEqual(wrap["wrap_mm"], [round(span + 30, 1), round(Lt + 6 + 30, 1)])
                    self.assertEqual(wrap["liner_mm"], [round(span - 6, 1), round(Lt + 6 - 6, 1)])
                    self.assertLess(wrap["wrap_net_m2"], wrap["wrap_m2"])            # corner cuts
                    self.assertEqual(r["totals"]["board_pieces"], 4)
                    self.assertEqual(r["totals"]["wrapped_pieces"], 2)              # tray + cover
                    self.assertGreater(r["totals"]["liner_m2"], 0)

    def test_magnet_and_ribbon(self):
        r = rg("R-BOOK", [200, 150, 75])
        self.assertEqual(r["totals"]["magnet_pairs"], 1)
        m = r["fittings"][0]
        self.assertEqual(m["type"], "magnet_pair")
        lid = m["at"][0]
        wb = part(r, "Cover front")["board_mm"][0]
        self.assertAlmostEqual(lid["x_mm"], part(r, "Cover front")["board_mm"][1] / 2, places=1)
        self.assertLessEqual(lid["y_mm"] + m["dia_mm"] / 2, wb - 3)                  # wholly on the board, inboard of the edge
        self.assertEqual(r["dielines"]["board"]["cutouts"], 1)                      # magnet recess drawn
        rb = rg("R-BOOK", [200, 150, 75], closure="ribbon")
        self.assertEqual(rb["totals"]["magnet_pairs"], 0)
        self.assertEqual(rb["totals"]["ribbon_mm"], 2 * rigid.RIBBON_TIE)
        self.assertEqual(rb["dielines"]["board"]["cutouts"], 0)
        self.assertEqual(rg("R-BOOK", [200, 150, 75], closure="none")["fittings"], [])


class Drawer(unittest.TestCase):
    def test_sleeve_fits_tray(self):
        for L, W, H in SIZES:
            for t in (1.5, 2.0):
                with self.subTest(dims=(L, W, H), t=t):
                    r = rg("R-DRAW", [L, W, H], greyboard_mm=t)
                    tray, sl = part(r, "Drawer"), part(r, "Sleeve")
                    Lt, Wt, Ht = tray["outside_mm"]
                    self.assertAlmostEqual(sl["inside_mm"][1], Wt + 2, places=1)
                    self.assertAlmostEqual(sl["inside_mm"][2], Ht + 2, places=1)
                    self.assertEqual(sl["inside_mm"][0], Lt)
                    wo, ho = Wt + 2 + 2 * t, Ht + 2 + 2 * t
                    self.assertEqual(sl["board_mm"], [round(2 * (wo + ho), 1), round(Lt, 1)])
                    self.assertEqual(sl["wrap_mm"], [round(2 * (wo + ho) + 15, 1), round(Lt + 30, 1)])
                    self.assertEqual(r["outer_mm"], [round(Lt, 1), round(wo, 1), round(ho, 1)])
                    self.assertEqual(r["totals"]["ribbon_mm"], rigid.RIBBON_PULL)
        self.assertEqual(rg("R-DRAW", [200, 150, 75], pull="none")["fittings"], [])


class Neck(unittest.TestCase):
    def test_neck_band_and_fit(self):
        for L, W, H in ([150, 150, 120], [200, 150, 75], [100, 80, 200]):
            with self.subTest(dims=(L, W, H)):
                t = 2.0
                r = rg("R-NECK", [L, W, H], greyboard_mm=t)
                base, neck, lid = part(r, "Base"), part(r, "Neck"), part(r, "Lid")
                depth = max(20, 0.3 * H)
                self.assertEqual(neck["inside_mm"], [L, W, H])
                self.assertEqual(base["inside_mm"][:2], neck["outside_mm"][:2])           # collar glued inside the base
                self.assertAlmostEqual(lid["inside_mm"][0], neck["outside_mm"][0] + 2, places=1)
                self.assertAlmostEqual(lid["inside_mm"][2], depth, places=1)
                self.assertAlmostEqual(neck["proud_mm"], depth + 8, places=1)
                # floor t + base inside + band + lid depth = t + H: the band shows exactly 8 mm
                self.assertAlmostEqual(t + base["inside_mm"][2] + 8 + depth, t + H, places=1)
                self.assertEqual(neck["board_mm"], [round(2 * (L + W) + 8 * t, 1), round(H, 1)])
                self.assertEqual(r["totals"]["wrapped_pieces"], 3)

    def test_too_shallow(self):
        with self.assertRaises(ValueError):
            rg("R-NECK", [150, 150, 40])


class Effects(unittest.TestCase):
    def test_thickness_grows_board_and_weight(self):
        for code in CODES:
            with self.subTest(code=code):
                a, b = rg(code, [200, 150, 75], greyboard_mm=1.5), rg(code, [200, 150, 75], greyboard_mm=3.0)
                self.assertGreater(b["totals"]["greyboard_m2"], a["totals"]["greyboard_m2"])
                self.assertGreater(b["totals"]["greyboard_kg"], a["totals"]["greyboard_kg"])
                self.assertGreater(b["totals"]["wrap_m2"], a["totals"]["wrap_m2"])

    def test_turn_in_grows_wrap_only(self):
        for code in CODES:
            with self.subTest(code=code):
                a, b = rg(code, [200, 150, 75], turn_in_mm=10), rg(code, [200, 150, 75], turn_in_mm=20)
                self.assertEqual(a["totals"]["greyboard_m2"], b["totals"]["greyboard_m2"])
                self.assertGreater(b["totals"]["wrap_m2"], a["totals"]["wrap_m2"])
                for pa, pb in zip(a["parts"], b["parts"]):
                    if pa["wrap_mm"] and pa["kind"] in ("shell", "cover_wrap"):
                        self.assertAlmostEqual(pb["wrap_mm"][0] - pa["wrap_mm"][0], 20, places=1)
                        self.assertAlmostEqual(pb["wrap_mm"][1] - pa["wrap_mm"][1], 20, places=1)

    def test_kg_from_gsm_or_density(self):
        r = rg("R-LID", [200, 150, 75], greyboard_mm=2.0)
        self.assertEqual(r["totals"]["board_gsm"], 1250)
        self.assertAlmostEqual(r["totals"]["greyboard_kg"], r["totals"]["greyboard_m2"] * 1.25, places=3)
        r2 = rg("R-LID", [200, 150, 75], greyboard_mm=2.0, board_gsm=1400, wrap_gsm=128)
        self.assertAlmostEqual(r2["totals"]["greyboard_kg"], r2["totals"]["greyboard_m2"] * 1.4, places=3)
        self.assertAlmostEqual(r2["totals"]["wrap_kg"], r2["totals"]["wrap_m2"] * 0.128, places=3)
        r3 = rg("R-LID", [200, 150, 75], greyboard_mm=2.0, density_kg_m3=700)
        self.assertEqual(r3["totals"]["board_gsm"], 1400)

    def test_totals_add_up(self):
        for code in CODES:
            r = rg(code, [200, 150, 75])
            tot = r["totals"]
            self.assertAlmostEqual(tot["greyboard_m2"], sum(p["board_m2"] * p["count"] for p in r["parts"]), places=3)
            self.assertAlmostEqual(tot["wrap_m2"], sum(p["wrap_m2"] * p["count"] for p in r["parts"]), places=3)
            self.assertLessEqual(tot["greyboard_net_m2"], tot["greyboard_m2"])
            self.assertLessEqual(tot["wrap_net_m2"], tot["wrap_m2"])
            for p in r["parts"]:
                if p["wrapped"]:
                    self.assertIn(p["wrap_band"], ("s", "m", "l"))

    def test_spec_reference_box(self):
        # RIGID_SPEC §5: 200×150×75, 2 mm: board ≈ ₹9.4 at ₹42/kg + 8% waste → ≈ 0.21 kg of blanks
        kg = rg("R-LID", [200, 150, 75], greyboard_mm=2.0)["totals"]["greyboard_kg"]
        self.assertTrue(0.18 < kg < 0.25, kg)


class Dielines(unittest.TestCase):
    def test_same_shape_as_dieline_generate(self):
        ref = dieline.generate("telescope", [200, 150, 75], "B", design="0300")
        for code in CODES:
            for size in SIZES:
                r = rg(code, size)
                for which, geo in r["dielines"].items():
                    with self.subTest(code=code, size=size, which=which):
                        self.assertEqual(set(geo), set(ref))
                        self.assertEqual(geo["style"], "rigid")
                        self.assertEqual(geo["design"], code)
                        self.assertGreater(len(geo["segments"]), 8)
                        kinds = {s[4] for s in geo["segments"]}
                        self.assertLessEqual(kinds, {"cut", "crease", "perf"})
                        self.assertIn("cut", kinds)
                        w, h = geo["blank_mm"]
                        for x1, y1, x2, y2, _ in geo["segments"]:
                            for x, y in ((x1, y1), (x2, y2)):
                                self.assertTrue(-0.2 <= x <= w + 0.2 and -0.2 <= y <= h + 0.2)
                        for x, y, pw, ph, label in geo["panels"]:
                            self.assertTrue(label and pw > 0 and ph > 0)
                        self.assertLessEqual(geo["net_m2"], geo["blank_m2"] + 1e-4)

    def test_pieces_and_nets_match_parts(self):
        for code in CODES:
            r = rg(code, [200, 150, 75])
            board = sum(p["board_net_m2"] * p["count"] for p in r["parts"])
            self.assertAlmostEqual(r["dielines"]["board"]["net_m2"], board, places=3)
            self.assertEqual(r["dielines"]["board"]["pieces"],
                             sum(p["count"] if p["kind"] == "fold_board" else 1 for p in r["parts"] if p["board_mm"] and p["kind"] != "board")
                             + (1 if code in ("R-BOOK", "R-FOLD", "R-DOOR") else 0))     # R-FOLD: its 5 base boards drawn apart (AUDIT_FIX R12)

    def test_not_in_the_catalogue_registry(self):
        for code in CODES:
            self.assertNotIn(code, dieline.DESIGN_GENERATORS)


class Invalid(unittest.TestCase):
    def test_bad_inputs(self):
        bad = [
            dict(design="R-XYZ", inner_mm=[200, 150, 75]),
            dict(design="R-LID", inner_mm=[200, 150]),
            dict(design="R-LID", inner_mm="200x150x75"),
            dict(design="R-LID", inner_mm=[200, "abc", 75]),
            dict(design="R-LID", inner_mm=[200, 150, float("nan")]),
            dict(design="R-LID", inner_mm=[0, 150, 75]),
            dict(design="R-LID", inner_mm=[-200, 150, 75]),
            dict(design="R-LID", inner_mm=[2000, 150, 75]),
            dict(design="R-LID", inner_mm=[200, 150, 75], greyboard_mm=0.3),      # 16 Dec: 0.5–6 mm
            dict(design="R-LID", inner_mm=[200, 150, 75], greyboard_mm=7),
            dict(design="R-LID", inner_mm=[200, 150, 75], turn_in_mm=2),
            dict(design="R-LID", inner_mm=[200, 150, 75], turn_in_mm=60),
            dict(design="R-LID", inner_mm=[200, 150, 75], lid_clear_mm=-1),
            dict(design="R-LID", inner_mm=[30, 25, 40], turn_in_mm=20),         # turn-in wider than half the shell
            dict(design="R-LID", inner_mm=[200, 150, 75], closure="magnet"),     # only R-BOOK takes a closure
            dict(design="R-BOOK", inner_mm=[200, 150, 75], closure="velcro"),
            dict(design="R-DRAW", inner_mm=[200, 150, 75], pull="knob"),
            dict(design="R-LID", inner_mm=[200, 150, 75], board_gsm=0),
        ]
        for kw in bad:
            with self.subTest(**{k: str(v) for k, v in kw.items()}):
                with self.assertRaises(ValueError):
                    rg(**kw)

    def test_turn_in_deeper_than_wall(self):
        with self.assertRaises(ValueError):
            rg("R-LID", [200, 150, 12], greyboard_mm=1.5, turn_in_mm=30)

    def test_edges_of_range_work(self):
        for code in CODES:
            for t in (1.5, 3.0):
                rg(code, [400, 300, 150], greyboard_mm=t, turn_in_mm=5)
                rg(code, [400, 300, 150], greyboard_mm=t, turn_in_mm=40)
        self.assertEqual(sorted(rigid.designs()), sorted(CODES))


if __name__ == "__main__":
    unittest.main()
