"""W4 (13 Dec): conversion charged in pieces or as one ₹/kg; per-design allowance worked out, not asked; inserts optional."""
import copy, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import catalog, pricing

SPEC = {"design": "0201", "inner_dims": [300, 200, 150], "quantity": 1000, "print_method": "flexo", "print_colours": 1}


def card(mode=None, rate=None):
    rc = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
    if mode:
        rc.setdefault("making", {}).update(conversion_mode=mode, conversion_per_kg=rate)
    return rc


def split(rc):
    return {r["key"]: r["per_box"] for r in pricing.quote(SPEC, rc)["selected"]["cost_split"]}


class Conversion(unittest.TestCase):
    def test_pieces_is_unchanged(self):
        self.assertEqual(pricing.quote(SPEC, card())["selected"]["per_box"],
                         pricing.quote(SPEC, card("pieces", 14))["selected"]["per_box"])

    def test_one_rate_replaces_the_pieces(self):
        sp = split(card("constant", 14))
        self.assertIn("conversion", sp)
        for k in pricing.CONV_PIECES:
            self.assertNotIn(k, sp)
        self.assertIn("paper", sp)

    def test_one_rate_scales(self):
        self.assertLess(split(card("constant", 10))["conversion"], split(card("constant", 20))["conversion"])

    def test_blank_rate_falls_back_to_pieces(self):
        self.assertEqual(split(card("constant", None)), split(card()))


class Form(unittest.TestCase):
    def test_fields(self):
        paths = {f[0] for s in catalog.RATE_SECTIONS for f in s["fields"]}
        self.assertIn("making.conversion_mode", paths)
        self.assertIn("making.conversion_per_kg", paths)
        self.assertNotIn("geometry.allowance_by_family", paths)
        sec = next(s for s in catalog.RATE_SECTIONS if s["id"] == "sheet_pasting")      # asked first, where corrugation is priced
        self.assertEqual([f[0] for f in sec["fields"][:2]], ["making.conversion_mode", "making.conversion_per_kg"])     # worked out from the dieline, not asked
        self.assertIn("geometry.caliper_mm", paths)                 # thickness is asked, and feeds the dieline


if __name__ == "__main__":
    unittest.main()
