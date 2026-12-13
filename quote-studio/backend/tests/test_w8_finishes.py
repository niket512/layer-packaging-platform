"""W8 (13 Dec): food-grade coating, UV matte coating and PET lamination; water-based coating is the aqueous varnish."""
import copy, os, sys, unittest
os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import catalog, pricing, spec

SPEC = {"design": "0427", "inner_dims": [250, 180, 80], "quantity": 1000, "print_method": "flexo", "print_colours": 1}


def price(finish, rate):
    rc = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
    rc.setdefault("capability", {})["finishes"] = sorted(set((pricing.full_rate_card(rc)["capability"].get("finishes") or []) + [finish]))
    rc.setdefault("finishing", {})[f"{finish}_per_m2"] = rate
    q = pricing.quote({**SPEC, "finish": finish}, rc)
    return q


class Finishes(unittest.TestCase):
    def test_names(self):
        for k, v in {"food_grade": "Food-grade coating", "uv_matte": "UV matte coating", "pet_lam": "PET lamination"}.items():
            self.assertEqual(spec.ENUMS["finish"][k], v)
        self.assertEqual(catalog.CHOICES["finish"]["varnish"], "Water-based coating (aqueous varnish)")

    def test_priced_when_rated(self):
        base = pricing.quote(SPEC, dict(catalog.DEMO_MAKERS)["MK-KAVERI"])["selected"]["per_box"]
        for f in ("food_grade", "uv_matte", "pet_lam"):
            q = price(f, 10)
            self.assertTrue(q["can_make"], f)
            self.assertGreater(q["selected"]["per_box"], base, f)
            self.assertIn(pricing.FINISH_LABEL[f], [r["op"] for r in q["routing"]])

    def test_not_quotable_without_a_rate(self):
        for f in ("food_grade", "uv_matte", "pet_lam"):
            self.assertEqual(pricing.finish_missing_rate({"finish": f}, pricing.full_rate_card({})), pricing.FINISH_LABEL[f])

    def test_rate_rows(self):
        paths = {fl[0] for s in catalog.RATE_SECTIONS for fl in s["fields"]}
        for f in ("food_grade", "uv_matte", "pet_lam"):
            self.assertIn(f"finishing.{f}_per_m2", paths)


if __name__ == "__main__":
    unittest.main()
