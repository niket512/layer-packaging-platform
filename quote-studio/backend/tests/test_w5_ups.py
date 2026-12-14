"""W5 (13 Dec): the factory sets its most ups and smallest sheet; thickness is asked with the board grades."""
import copy, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import catalog, pricing

SPEC = {"design": "0201", "inner_dims": [150, 100, 80], "quantity": 5000, "print_method": "flexo", "print_colours": 1}


def ups(**geo):
    rc = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"]); rc.setdefault("geometry", {}).update(geo)
    q = pricing.quote(SPEC, rc)
    return q["selected"]["layout"]["ups"] if "layout" in q["selected"] else q["plan"]["layout"]["ups"]


class Ups(unittest.TestCase):
    def test_defaults_unchanged(self):
        self.assertEqual(pricing.DEFAULT_RATE_CARD["geometry"]["max_ups"], 24)
        self.assertIsNone(pricing.DEFAULT_RATE_CARD["geometry"]["min_sheet_mm"])

    def test_max_ups_caps_the_layout(self):
        rc = full = pricing.full_rate_card(copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"]))
        s, _ = None, None
        for n in (1, 2):
            rc = copy.deepcopy(full); rc["geometry"]["max_ups"] = n
            geo = {"blank_mm": [500, 300]}
            lays = pricing.layout_options({"print_method": "flexo", "material": "corrugated"}, rc, geo, None)
            self.assertTrue(lays and max(l["ups"] for l in lays) <= n)

    def test_min_sheet_raises_the_sheet(self):
        rc = pricing.full_rate_card(copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"]))
        rc["geometry"]["min_sheet_mm"] = [900, 700]
        lays = pricing.layout_options({"print_method": "flexo", "material": "corrugated"}, rc, {"blank_mm": [300, 200]}, None)
        self.assertTrue(all(l["sheet_mm"][0] >= 900 and l["sheet_mm"][1] >= 700 for l in lays))


class Form(unittest.TestCase):
    def test_places(self):
        sec = {f[0]: s["id"] for s in catalog.RATE_SECTIONS for f in s["fields"]}
        self.assertEqual(sec["geometry.caliper_mm"], "board_build")
        self.assertEqual(sec["geometry.max_ups"], "geometry")
        self.assertEqual(sec["geometry.min_sheet_mm"], "geometry")        # 15 Dec (Factory matrix): Sheets and settings, next to the largest sheet


if __name__ == "__main__":
    unittest.main()
