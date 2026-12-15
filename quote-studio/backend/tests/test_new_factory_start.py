"""NEW_FACTORY_START_MATRIX (16 Dec): a new factory starts with nothing ticked for printing, finishes, inserts, mono carton cutting and
the rigid wraps / closures / inserts, for every box type; "None" is an answer; Quote a job follows "Colours at most 0"."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402

LISTS = ["capability.print_methods_by_type." + t for t in ("corrugated", "carton", "rigid")] \
    + ["capability.finishes_by_type." + t for t in ("corrugated", "carton", "rigid")] \
    + ["capability.inserts_by_type." + t for t in ("corrugated", "carton")] \
    + ["capability.rigid.wraps", "capability.rigid.closures", "capability.rigid.inserts", "carton.cut_methods",
       "capability.carton_backings"]


def blanked(raw):
    return {".".join(p): v for p, v in catalog.blank_paths(raw)}


class StartsBlank(unittest.TestCase):
    def test_every_box_types_lists_start_blank(self):
        b = blanked({"profile": {"name": "New"}})          # nothing chosen yet: a type ticked later must start blank too
        for p in LISTS:
            self.assertIn(p, b, p)
            want = [] if p in ("capability.rigid.closures", "capability.rigid.inserts") else None     # 17 Dec (F7): untouched = None
            self.assertEqual(b[p], want, p)

    def test_a_list_the_factory_saved_is_kept(self):
        raw = {"capability": {"finishes_by_type": {"corrugated": ["none", "gloss_lam"]}, "inserts_by_type": {"carton": []},
                              "rigid": {"closures": []}}, "carton": {"cut_methods": ["flat"]}}
        b = blanked(raw)
        for p in ("capability.finishes_by_type.corrugated", "capability.inserts_by_type.carton", "capability.rigid.closures", "carton.cut_methods"):
            self.assertNotIn(p, b, p)

    def test_an_old_single_print_list_is_not_blanked(self):
        b = blanked({"capability": {"print_methods": ["none", "offset"]}})
        self.assertFalse(any(p.startswith("capability.print_methods_by_type") for p in b))


class NoneIsAnAnswer(unittest.TestCase):
    def met(self, path, v):
        raw = {}
        d = raw
        ks = path.split(".")
        for k in ks[:-1]:
            d = d.setdefault(k, {})
        d[ks[-1]] = v
        return catalog._met(path, raw)

    def test_none_answers_and_blank_does_not(self):
        for path, none in (("capability.finishes_by_type.corrugated", ["none"]), ("capability.print_methods_by_type.carton", ["none"]),
                           ("capability.inserts_by_type.corrugated", []), ("capability.rigid.closures", []), ("capability.rigid.inserts", [])):
            self.assertTrue(self.met(path, none), path)
            self.assertFalse(self.met(path, None), path)

    def test_a_types_blank_printing_is_needed_though_another_type_prints(self):
        raw = {"capability": {"print_methods": ["none", "flexo"], "print_methods_by_type": {"corrugated": ["none", "flexo"], "carton": None}}}
        self.assertFalse(catalog._met("capability.print_methods_by_type.carton", raw))
        self.assertTrue(catalog._met("capability.print_methods_by_type.carton", {"capability": {"print_methods": ["none", "offset"]}}))     # an old card

    def test_rigid_wraps_need_one(self):
        self.assertFalse(self.met("capability.rigid.wraps", []))
        self.assertTrue(self.met("capability.rigid.wraps", ["art"]))

    def test_none_prices_as_offering_none(self):
        rc = pricing.full_rate_card({"capability": {"materials": ["rigid"], "rigid": {"closures": [], "inserts": []},
                                                    "inserts_by_type": {"corrugated": [], "carton": []}}})
        self.assertEqual(pricing.rigid_closures(rc), [])
        self.assertEqual(pricing.rigid_inserts(rc), [])
        self.assertEqual(rc["capability"]["inserts_by_type"]["corrugated"], [])


class QuoteAJob(unittest.TestCase):
    def test_zero_colours_stays_zero(self):
        self.assertEqual(server.test_options({"capability": {"max_colours": 0}})["max_colours"], 0)
        self.assertEqual(server.test_options({"capability": {"max_colours": 3}})["max_colours"], 3)
        self.assertEqual(server.test_options({})["max_colours"], pricing.full_rate_card({})["capability"]["max_colours"] or 4)


class PageRules(unittest.TestCase):
    JS = open(os.path.join(os.path.dirname(__file__), "..", "..", "web", "maker", "maker.js")).read()

    def test_none_chips_and_no_auto_ticks_for_new_factories(self):
        for unit in ("multi:print_method_corr", "multi:print_method_card", "multi:print_method_rigid", "groups:finish",
                     "multi:insert_kind", "groups:rigid_closure", "groups:rigid_insert"):
            self.assertIn(f"'{unit}': [", self.JS)
        self.assertIn("RIGID_TICK_DEFAULTS[tickPath] && everPublished()) seedRigidTicks()", self.JS)
        self.assertIn("k === 'carton' && cur.has(k) && everPublished()", self.JS)
        self.assertIn("const noColour = o.max_colours === 0", self.JS)


if __name__ == "__main__":
    unittest.main()
