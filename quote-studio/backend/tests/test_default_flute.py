"""20 Dec (phone bug): a brief's default flute is one the factory in scope makes at that ply (its nearest), so a factory that runs
only E-flute still lists and prices its shipping carton; with no factory in scope the default is as before."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog  # noqa: E402
import pricing  # noqa: E402
import spec  # noqa: E402


def e_only():
    k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
    k["capability"].update(flutes=["E"], plies=[3], flute_combos=["E"])
    return k


def default_flute(fields, flutes=None):
    b = {"fields": {}, **({"maker_flutes": flutes} if flutes is not None else {})}
    spec.set_fields(b, fields, "user")
    return spec.effective(b)[0].get("flute")


class DefaultFlute(unittest.TestCase):
    def test_an_e_only_factory_gets_e_on_its_shipping_carton(self):
        k = e_only()
        fl = pricing.flutes_by_ply(pricing.full_rate_card(k))
        self.assertEqual(fl, {"3": ["E"]})
        f = default_flute({"design": "0201", "inner_dims": [300, 200, 150]}, fl)
        self.assertEqual(f, "E")
        q = pricing.quote({"design": "0201", "inner_dims": [300, 200, 150], "quantity": 1000, "print_method": "none", "ply": 3, "flute": f}, k)
        self.assertTrue(q["can_make"], q.get("cannot"))

    def test_without_a_factory_the_default_is_as_before(self):
        self.assertEqual(default_flute({"design": "0201", "inner_dims": [300, 200, 150]}), "B")

    def test_a_flute_the_factory_makes_is_kept(self):
        fl = {"3": ["E", "B", "C"]}
        self.assertEqual(default_flute({"design": "0201", "inner_dims": [300, 200, 150]}, fl), "B")

    def test_the_brands_own_flute_is_never_changed(self):
        self.assertEqual(default_flute({"design": "0201", "inner_dims": [300, 200, 150], "flute": "C"}, {"3": ["E"]}), "C")


if __name__ == "__main__":
    unittest.main()


class SlottedJoints(unittest.TestCase):               # 20 Dec (decision 5): RSC, HSC and FOL glued, stitched or taped
    def test_a_stitch_only_factory_quotes_the_rsc(self):
        self.assertEqual(pricing.joint_ops_for({"design": "0201", "style": "rsc"}), ["side_glue", "stitch", "tape_joint"])
        k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-NANDI"])
        k["operations"]["side_glue"]["offered"] = False
        k["operations"]["tape_joint"]["offered"] = False
        k["operations"]["stitch"]["offered"] = True
        for code in ("0201", "0200", "0203"):
            with self.subTest(code=code):
                q = pricing.quote({"design": code, "inner_dims": [300, 200, 150], "quantity": 1000, "print_method": "none", "ply": 3, "flute": "B"}, k)
                self.assertTrue(q["can_make"], q.get("cannot"))
