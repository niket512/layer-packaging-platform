"""The Made of switch on Box type (step 1): shown only at a factory that makes 2+ materials; a material on the
brief filters the box types (families_view) and the Design step (designs_view) to what this factory makes in it.
No material = today's lists exactly. Run from quote-studio/."""
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

import designs  # noqa: E402
import server  # noqa: E402
import spec  # noqa: E402
from test_engine import fresh_db  # noqa: E402

CARD_ONLY = {"PILLOW", "WINDOW", "SEAL", "CAKE", "MITHAI", "MULTI"}


def lists(b):
    """Every family shown and, per family, every design code shown (fits and less)."""
    fv = server.families_view(b)
    out = {}
    for f in fv["families"]:
        dv = server.designs_view(b, {"family": f["key"]})
        out[f["key"]] = [c["code"] for c in dv["fits"] + dv["less"]]
    return fv, out


class MadeOfSwitch(unittest.TestCase):
    def setUp(self):
        fresh_db()

    def brief(self, maker, material=None, source="user"):
        bid = server.h_brief_create(None, {"maker": maker})["id"]
        b = server.get_brief(bid)["data"]
        if material:
            spec.set_fields(b, {"material": material}, source)
        return b

    def test_switch_only_where_the_factory_makes_two_materials(self):
        fv = server.families_view(self.brief("MK-LAKEVIEW"))          # no rigid here: Rigid · soon
        self.assertEqual([o["value"] for o in fv["made_of"]["options"]], ["corrugated", "carton"])
        self.assertEqual([o["label"] for o in fv["made_of"]["options"]], ["Corrugated", "Mono carton"])
        self.assertNotIn("rigid", fv["made_of"])                       # 16 Dec (BRAND_MATRIX A1): no "Coming soon"
        self.assertIsNone(fv["made_of"]["current"])                  # nothing forced
        fv = server.families_view(self.brief("MK-KAVERI"))            # Kaveri makes rigid too (DEMO_VERSION 7)
        self.assertEqual([o["label"] for o in fv["made_of"]["options"]], ["Corrugated", "Mono carton", "Rigid"])
        self.assertNotIn("rigid", fv["made_of"])
        self.assertIsNone(fv["made_of"]["current"])
        self.assertIsNone(server.families_view(self.brief("MK-NANDI"))["made_of"])

    def test_no_material_is_todays_lists_exactly(self):
        for mk in ("MK-KAVERI", "MK-NANDI"):
            b = self.brief(mk)
            fv, now = lists(b)
            with mock.patch.object(server, "switch_material", lambda *_: None), \
                    mock.patch.object(server, "design_in_material", lambda *_: True):
                fv0, before = lists(b)
            self.assertEqual(now, before, mk)
            fv.pop("made_of"), fv0.pop("made_of")
            self.assertEqual(fv, fv0, mk)
        _, kav = lists(self.brief("MK-KAVERI"))
        self.assertIn("PILLOW", kav["product"])                      # both materials' designs show
        self.assertIn("0427.1", kav["mailer"])

    def test_kaveri_carton_vs_corrugated(self):
        _, alld = lists(self.brief("MK-KAVERI"))
        fv_c, carton = lists(self.brief("MK-KAVERI", "carton"))
        fv_k, corr = lists(self.brief("MK-KAVERI", "corrugated"))
        self.assertEqual(fv_c["made_of"]["current"], "carton")
        self.assertEqual(fv_k["made_of"]["current"], "corrugated")
        rc = server._scope(self.brief("MK-KAVERI"))[1]
        for codes in carton.values():
            self.assertTrue(all(server.design_in_material(c, rc, "carton") for c in codes))
        for codes in corr.values():
            self.assertTrue(all(server.design_in_material(c, rc, "corrugated") for c in codes))
        self.assertTrue(CARD_ONLY & set(carton["product"]))         # card-only cartons with Mono carton
        self.assertFalse(CARD_ONLY & {c for v in corr.values() for c in v})   # never with Corrugated
        self.assertNotIn("0427.1", carton.get("mailer", []))         # corrugated-only mailer drops out
        self.assertIn("0427.1", corr["mailer"])
        self.assertNotEqual(carton, corr)
        for lst in (carton, corr):                                   # a filter: never more than today
            for fam, codes in lst.items():
                self.assertTrue(set(codes) <= set(alld[fam]), fam)
        dv = server.designs_view(self.brief("MK-KAVERI", "carton"), {"family": "mailer"})
        self.assertGreater(dv["not_made"], 0)

    def test_mono_carton_lists_real_cartons_only(self):
        # founder (11 Dec 2026): no mailers, shipping boxes or displays that exist only laminated on corrugated
        for mk in ("MK-KAVERI", "MK-IVORY", "MK-LAKEVIEW"):
            _fv, shown = lists(self.brief(mk, "carton"))
            codes = [c for cs in shown.values() for c in cs]
            self.assertTrue(codes, mk)
            for c in codes:
                self.assertIn("card", designs.materials_of(designs.get(c)), f"{mk} {c}")
            self.assertNotIn("0201", codes)                                    # a shipping box is not a carton
            self.assertIn("TUCK", codes)
        _fv, shown = lists(self.brief("MK-KAVERI", "corrugated"))             # corrugated keeps its mailers
        self.assertIn("0427", [c for cs in shown.values() for c in cs])

    def test_only_the_brands_material_filters(self):
        self.assertIsNone(server.families_view(self.brief("MK-KAVERI", "carton", "preset"))["made_of"]["current"])
        self.assertIsNone(server.switch_material(self.brief("MK-KAVERI", "carton", "preset"),
                                                 server._scope(self.brief("MK-KAVERI"))[1]))   # our own guess: no filter
        _, chat = lists(self.brief("MK-KAVERI", "carton", "chat"))       # "mono carton" in the chat: filters
        _, user = lists(self.brief("MK-KAVERI", "carton"))
        self.assertEqual(chat, user)

    def test_single_material_factory_unchanged(self):
        _, alld = lists(self.brief("MK-NANDI"))
        fv, corr = lists(self.brief("MK-NANDI", "corrugated"))
        self.assertIsNone(fv["made_of"])
        self.assertEqual(corr, alld)

    def test_switch_codes_are_the_factorys_designs_in_that_material(self):
        sw = server.families_view(self.brief("MK-KAVERI"))["made_of"]
        by = {o["value"]: o for o in sw["options"]}
        self.assertTrue(CARD_ONLY <= set(by["carton"]["codes"]))
        self.assertFalse(CARD_ONLY & set(by["corrugated"]["codes"]))
        for o in sw["options"]:
            self.assertEqual(set(o["families"]), {designs.get(c)["family"] for c in o["codes"]})

    def test_single_material_names_it_for_step_one(self):
        self.assertEqual(server.families_view(self.brief("MK-NANDI"))["single"],
                         {"value": "corrugated", "label": "Corrugated"})
        self.assertIsNone(server.families_view(self.brief("MK-KAVERI"))["single"])     # the switch shows instead

    def test_step_two_default_box_type_is_a_made_family_with_its_best_design(self):
        for mk, mat in (("MK-KAVERI", None), ("MK-KAVERI", "carton"), ("MK-IVORY", "rigid"), ("MK-NANDI", None)):
            fv = server.families_view(self.brief(mk, mat))
            keys = {f["key"]: f for f in fv["families"]}
            self.assertIn(fv["recommended"], keys, (mk, mat))
            for f in fv["families"]:                                 # mono: the best design's carton family
                self.assertEqual(designs.carton_family(designs.get(f["best"])) if fv.get("mono")
                                 else designs.get(f["best"])["family"], f["key"])
            dv = server.designs_view(self.brief(mk, mat), {"family": fv["recommended"]})
            self.assertIn(keys[fv["recommended"]]["best"], [c["code"] for c in dv["fits"] + dv["less"]])

    def test_all_box_types_is_every_family_ranked_with_one_pick(self):
        for mk, mat in (("MK-KAVERI", None), ("MK-KAVERI", "carton"), ("MK-IVORY", "rigid"), ("MK-NANDI", None)):
            b = self.brief(mk, mat)
            _, per = lists(b)
            dv = server.designs_view(b, {"family": "all"})
            got = [c["code"] for c in dv["fits"] + dv["less"]]
            self.assertEqual(sorted(got), sorted(c for v in per.values() for c in v), (mk, mat))
            self.assertEqual(dv["family"], "all")
            self.assertEqual(sum(1 for c in dv["fits"] if c.get("recommended")), 1 if dv["fits"] else 0)
            keys = [(-c["score"], c["price"]) for c in dv["fits"]]
            self.assertEqual(keys, sorted(keys))
            self.assertTrue(all(c["family"] == designs.get(c["code"])["family"] for c in dv["fits"]))
        rc = server._scope(self.brief("MK-IVORY"))[1]
        dv = server.designs_view(self.brief("MK-IVORY", "rigid"), {"family": "all"})
        self.assertTrue(dv["fits"] and all(server.design_in_material(c["code"], rc, "rigid") for c in dv["fits"] + dv["less"]))


if __name__ == "__main__":
    unittest.main()
