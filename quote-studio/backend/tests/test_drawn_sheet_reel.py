"""22 Dec (live check No. 7): Quote a job sends its drawn sheet (sheet_override); on reels that sheet still pays the reel strip,
so the factory's own price equals the brand's for the same job."""
import copy, os, sys, unittest
os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog, pricing

DM = dict(catalog.DEMO_MAKERS)


class DrawnSheet(unittest.TestCase):
    def setUp(self):
        self.v = copy.deepcopy(DM["MK-VRISHABHA"])
        self.v["capability"].update(corr_sheets_mode="reels", reel_choice="rule", reel_plus_in=1, reel_min_in=24, reel_max_in=48)

    def test_drawn_sheet_pays_the_reel_strip(self):
        s = {"design": "0201", "style": "rsc", "inner_dims": [300, 250, 200], "quantity": 1000, "print_method": "none", "ply": 3, "flute": "B"}
        brand = pricing.quote(s, self.v, breaks=[1000])
        lay = brand["layout"]
        self.assertGreater(lay["reel_factor"], 1)
        ov = {"sheet_mm": lay["sheet_mm"], "ups": lay.get("ups"), "rotated": lay.get("rotated")}
        mine = pricing.quote({**s, "sheet_override": ov}, self.v, breaks=[1000])
        self.assertAlmostEqual(mine["layout"].get("reel_factor") or 1, lay["reel_factor"], places=4)
        self.assertAlmostEqual(mine["selected"]["per_box"], brand["selected"]["per_box"], delta=0.01)


if __name__ == "__main__":
    unittest.main()
