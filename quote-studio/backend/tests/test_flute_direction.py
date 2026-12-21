"""22 Dec (AUDIT_MATHS D1): a slotted box made off the corrugator lays with its flutes up the box: the blank's W+H side across
the deckle and the reel. Bought fixed sheets and cartons keep both ways."""
import copy, os, sys, unittest
os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog, pricing, dieline

DM = dict(catalog.DEMO_MAKERS)


def rsc(dims, ply=3, flute="B"):
    return {"design": "0201", "style": "rsc", "inner_dims": dims, "quantity": 1000, "print_method": "none", "ply": ply, "flute": flute}


class FluteDirection(unittest.TestCase):
    def setUp(self):
        self.v = copy.deepcopy(DM["MK-VRISHABHA"])
        self.v["capability"].update(corr_sheets_mode="reels", reel_choice="rule", reel_plus_in=1, reel_min_in=24, reel_max_in=48)

    def test_big_7ply_on_reels_lays_flutes_up(self):
        r = pricing.quote(rsc([750, 370, 258], 7, "BCB"), self.v, breaks=[1000])
        self.assertTrue(r["layout"]["rotated"])
        self.assertLess(r["layout"]["reel_mm"], 30 * pricing.MM_PER_IN)          # was a 34" reel, made in 4 pieces
        self.assertAlmostEqual(r["selected"]["per_box"], 104.6, delta=0.6)       # was 139.94 (+33%)

    def test_deckle_side_is_width_plus_height(self):
        r = pricing.quote(rsc([300, 250, 200]), self.v, breaks=[1000])
        bw, bh = r["geometry"]["blank_mm"]
        self.assertTrue(r["layout"]["rotated"])
        self.assertLess(r["layout"]["sheet_mm"][0], bw)                          # the long 2(L+W) side runs along the machine

    def test_one_way_layouts(self):
        both = dieline.layouts(1147, 462, 2400, 1500)
        up = dieline.layouts(1147, 462, 2400, 1500, rotations=(True,))
        self.assertTrue(all(l["rotated"] for l in up))
        self.assertTrue(any(not l["rotated"] for l in both))

    def test_fixed_bought_sheets_unchanged(self):
        k = copy.deepcopy(DM["MK-VRISHABHA"])
        k["capability"].update(corr_sheets_mode="fixed", corr_sheets_in=[[50, 40]])
        self.assertFalse(pricing._flutes_up(rsc([300, 250, 200]), k))


if __name__ == "__main__":
    unittest.main()
