"""Catalogue designs (L2), box families (L1) and the visual-flow writes. Run from quote-studio/."""
import copy
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

import catalog  # noqa: E402
import designs  # noqa: E402
import dieline  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402
import spec  # noqa: E402
from test_engine import fresh_db  # noqa: E402

RECIPES = {"slotted", "mailer", "carton", "telescope", "tray", "sleeve", "folder", "bliss", "wrap", "shipper", "insert", "prism",
           "rigid"}    # rigid: boxart.js draws it with thick walls (until then it falls back to slotted)
MAKERS = dict(catalog.DEMO_MAKERS)
BASE_SPEC = {"inner_dims": [250, 180, 80], "quantity": 1000, "print_method": "flexo", "print_colours": 1}


def price(code_or_style, maker="MK-LAKEVIEW", **over):
    sp = {**BASE_SPEC, **over}
    if code_or_style in dieline.STYLES:
        sp["style"] = code_or_style
    else:
        sp["design"] = code_or_style
    return pricing.quote(sp, MAKERS[maker])


class Catalogue(unittest.TestCase):
    def test_records_are_complete(self):
        self.assertGreaterEqual(len(designs.DESIGNS), 50)
        for d in designs.DESIGNS.values():
            self.assertIn(d["family"], list(designs.FAMILIES) + ["insert"], d["code"])
            self.assertIn(d["base"], dieline.STYLES, d["code"])
            self.assertGreater(d["adj"]["area"], 0)
            self.assertGreater(d["adj"]["rule"], 0)
            self.assertIn(d["art_recipe"]["r"], RECIPES, d["code"])
            self.assertEqual(set(d["use"]), set(designs.USES), d["code"])
            self.assertTrue(set(d["shape"]) <= set(designs.SHAPES), d["code"])

    def test_each_family_has_its_hero_and_base_codes_exist(self):
        for fam in designs.FAMILIES.values():
            self.assertIn(fam["hero"], designs.DESIGNS)
        for st, code in designs.BASE_CODE.items():
            self.assertEqual(designs.get(code)["base"], st)

    def test_every_design_is_made_by_some_demo_factory(self):
        for d in designs.DESIGNS.values():
            if d["family"] == "insert":
                continue
            ok = any(price(d["code"], m)["can_make"] for m in MAKERS)
            self.assertTrue(ok, d["code"])

    def test_lookup_codes_and_names(self):
        self.assertEqual(designs.lookup("0427"), "0427")
        self.assertEqual(designs.lookup("FEFCO 0201"), "0201")
        self.assertEqual(designs.lookup("a pizza box please"), "0462")
        self.assertEqual(designs.lookup("RSC"), "0201")
        self.assertIsNone(designs.lookup("spaceship"))


class DesignPricing(unittest.TestCase):
    def test_base_code_prices_like_its_style(self):
        for st, code in designs.BASE_CODE.items():
            if code in dieline.DESIGN_GENERATORS:      # drawn exactly now: its own dieline, not the generic style
                continue
            a, b = price(st), price(code)
            if a["can_make"]:
                self.assertAlmostEqual(a["selected"]["landed_per_box"], b["selected"]["landed_per_box"], places=2, msg=code)

    def test_bigger_blank_costs_more(self):
        single, double = price("0422"), price("0430")           # 0430: all four walls double
        self.assertGreater(double["geometry"]["net_m2"], single["geometry"]["net_m2"])
        self.assertGreater(double["selected"]["rank_per_box"], single["selected"]["rank_per_box"])   # die included

    def test_die_cut_design_needs_a_die(self):
        rc = copy.deepcopy(MAKERS["MK-LAKEVIEW"])
        full = pricing.full_rate_card(rc)
        for r in ("die_cut", "rotary_die", "digital_cut"):
            full["operations"][r]["offered"] = False
        full["operations"]["slot_crease"]["offered"] = True
        self.assertTrue(pricing.quote({**BASE_SPEC, "style": "rsc"}, full)["can_make"])
        self.assertFalse(pricing.quote({**BASE_SPEC, "design": "0212"}, full)["can_make"])   # flip-lid, die-cut

    def test_design_notes_name_the_approximation(self):
        approx = [c for c in designs.DESIGNS if c not in dieline.DESIGN_GENERATORS and designs.get(c)["family"] != "insert"
                  and c != designs.BASE_CODE.get(designs.get(c)["base"])]
        for c in approx[:3]:                                    # still priced from a base dieline: says so
            q = price(c)
            if q["can_make"]:
                self.assertTrue(any(f"FEFCO {c}" in n for n in q["geometry"]["notes"]), c)
        for c in list(dieline.DESIGN_GENERATORS)[:5]:           # drawn exactly: no approximation note
            self.assertFalse(any("adjusted" in n for n in price(c)["geometry"].get("notes") or []), c)

    def test_fit_ranks_by_use_weight_and_size(self):
        d = designs.get("0201")
        s_bulk, why_bulk = designs.fit(d, "bulk", "cube", "7-15", [400, 300, 250])
        s_gift, _ = designs.fit(d, "gift", "round", "lt0.5", [100, 100, 60])
        self.assertGreater(s_bulk, s_gift)
        self.assertIsNone(why_bulk)
        _, why = designs.fit(designs.get("0427"), "courier", None, "gt15", None)
        self.assertIn("kg", why)


class VisualFlow(unittest.TestCase):
    def setUp(self):
        fresh_db()

    def brief(self, maker="MK-NANDI"):
        return server.h_brief_create(None, {"maker": maker})["id"]

    def test_families_hide_what_the_factory_cannot_make(self):
        bid = self.brief("MK-FOLDWELL")
        fv = server.families_view(server.get_brief(bid)["data"])
        keys = {f["key"] for f in fv["families"]}
        self.assertIn("mailer", keys)
        self.assertNotIn("shipping", keys)                      # a mailer specialist without a slotter line
        for f in fv["families"]:
            self.assertGreater(f["from_price"], 0)
            self.assertIn(f["start"], designs.DESIGNS)

    def test_one_tap_on_a_family_gives_a_price(self):
        bid = self.brief()
        fam = server.families_view(server.get_brief(bid)["data"])["families"][0]
        r = server.h_brief_config_set((bid,), {"set": {"family": fam["key"]}, "lite": True,
                                               "assume": {"design": fam["start"], "inner_dims": fam["dims"],
                                                          "quantity": 1000, "print_look": "logo"}})
        b = r["brief"]
        self.assertEqual(b["effective"]["design"], fam["start"])
        self.assertEqual(b["fields"]["design"]["source"], "preset")       # shown as assumed
        self.assertGreater(b["estimate"]["landed_min"], 0)

    def test_design_sets_style_and_family_and_a_new_family_drops_it(self):
        bid = self.brief()
        b = server.h_brief_config_set((bid,), {"set": {"design": "0306", "inner_dims": [300, 200, 110], "quantity": 500,
                                                       "print_look": "none"}, "lite": True})["brief"]
        self.assertEqual(b["effective"]["style"], "telescope")
        self.assertEqual(b["effective"]["family"], "lidbase")
        b = server.h_brief_config_set((bid,), {"set": {"family": "mailer"}, "lite": True})["brief"]
        self.assertNotIn("design", b["fields"])
        b = server.h_brief_config_set((bid,), {"set": {"design": "0427"}, "lite": True})["brief"]
        b = server.h_brief_config_set((bid,), {"set": {"style": "rsc"}, "lite": True})["brief"]
        self.assertNotIn("design", b["fields"])                 # a style picked directly replaces the design

    def test_designs_ranked_and_priced(self):
        bid = self.brief()
        server.h_brief_config_set((bid,), {"set": {"family": "shipping", "usage": "bulk", "weight_band": "7-15",
                                                   "inner_dims": [400, 300, 250]}, "lite": True})
        dv = server.designs_view(server.get_brief(bid)["data"], {})
        self.assertEqual(dv["family"], "shipping")
        self.assertTrue(dv["fits"])
        scores = [c["score"] for c in dv["fits"]]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertTrue(dv["fits"][0].get("recommended"))             # our pick carries the tag and its reason
        self.assertNotIn("Best match", [c.get("badge") for c in dv["fits"]])
        self.assertFalse(dv["fits"][0].get("badge"))                  # never "Lowest price" on the recommended card
        self.assertEqual(sum(1 for c in dv["fits"] if c.get("recommended")), 1)
        for c in dv["fits"] + dv["less"]:
            self.assertGreater(c["price"], 0)
        self.assertTrue(all(c["why_not"] for c in dv["less"]))

    def test_preset_maps_to_a_design(self):
        bid = self.brief()
        b = server.h_brief_config_set((bid,), {"preset": "skincare_glass", "lite": True})["brief"]
        self.assertEqual(b["effective"]["design"], "0427")
        self.assertEqual(b["effective"]["family"], "mailer")

    def test_print_route_follows_the_factory(self):
        bid = self.brief("MK-PRINTLOOP")                        # digital only
        b = server.h_brief_config_set((bid,), {"set": {"design": "0427", "inner_dims": [250, 180, 80],
                                                       "quantity": 1000, "print_look": "logo"}, "lite": True})["brief"]
        self.assertEqual(b["effective"]["print_method"], "digital")
        self.assertTrue(b["estimate"]["can_make"])

    def test_preview_with_set_saves_nothing(self):
        bid = self.brief()
        before = server.get_brief(bid)["data"]
        r = server.h_brief_preview((bid,), {"set": {"design": "0427", "inner_dims": [250, 180, 80], "quantity": 1000,
                                                     "print_look": "logo"}})
        self.assertGreater(r["estimate"]["landed_min"], 0)
        self.assertEqual(server.get_brief(bid)["data"].get("fields"), before.get("fields"))


class PriceRange(unittest.TestCase):
    def setUp(self):
        fresh_db()

    def test_range_narrows_to_the_final_price(self):
        bid = server.h_brief_create(None, {"maker": "MK-NANDI"})["id"]
        step = lambda body: server.h_brief_config_set((bid,), {**body, "lite": True})["brief"]["estimate"]
        e = step({"set": {"family": "mailer"}, "assume": {"design": "0427", "inner_dims": [300, 220, 90],
                                                       "quantity": 1000, "print_look": "logo"}})
        widths = [e["range"]["high"] - e["range"]["low"]]
        self.assertLessEqual(e["range"]["low"], e["landed_min"])
        self.assertGreaterEqual(e["range"]["high"], e["landed_min"])
        for body in ({"set": {"design": "0427"}}, {"set": {"inner_dims": [300, 220, 90]}}, {"set": {"quantity": 1000}},
                     {"set": {"print_look": "logo"}}, {"set": {"ply": 3, "strength": "standard"}}):
            e = step(body)
            widths.append(e["range"]["high"] - e["range"]["low"])
        self.assertEqual(widths, sorted(widths, reverse=True))          # never widens as values are confirmed
        self.assertTrue(e["range"]["final"])
        self.assertEqual(e["range"]["low"], e["landed_min"])


if __name__ == "__main__":
    unittest.main()
