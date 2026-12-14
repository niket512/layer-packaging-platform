"""W6 (13 Dec): Quote a job's debug formula is the engine's own working, for every corrugated and carton reference job."""
import copy, os, re, sys, unittest
os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catalog, pricing, server
from test_material_layer import reference_specs

FIELDS = {"inner_dims", "quantity", "design", "style", "print_method", "print_colours", "coverage", "finish", "board_colour", "ply",
          "flute", "strength", "insert", "items_per_box", "features", "extras", "material"}


class Debug(unittest.TestCase):
    def test_every_reference_job(self):
        n = 0
        for mid, rc0 in catalog.DEMO_MAKERS:
            for sp in reference_specs():
                rc = copy.deepcopy(rc0)
                s, _ = server.test_brief({k: v for k, v in sp.items() if k in FIELDS}, rc)
                q = pricing.quote(s, rc)
                if not q["can_make"] or q["spec"]["route"] == "rigid":
                    continue
                d = pricing.debug_trace(q, q["spec"], pricing.with_carton_die(pricing.full_rate_card(rc), q["spec"]))
                titles = [x["title"] for x in d]
                self.assertNotIn("Debug", titles, (mid, sp, d))
                price = [r for x in d for r in x.get("rows", []) if r[0] == "Price a box"]
                self.assertEqual(price[0][2], f"₹{q['selected']['per_box']:,.2f}", (mid, sp))
                n += 1
        self.assertGreater(n, 20)

    def test_each_quantity_has_its_own_working(self):       # 13 Dec: toggles in How this price is built
        rc = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        s, _ = server.test_brief({"design": "0201", "inner_dims": [300, 200, 150], "quantity": 1000, "print_method": "flexo", "print_colours": 1}, rc)
        q = pricing.quote(s, rc, breaks=[1000, 5000, 20000])
        drc = pricing.full_rate_card(rc)
        for b in q["breaks"]:
            rows = {r[0]: r for x in pricing.debug_trace(q, q["spec"], drc, b) for r in x.get("rows", [])}
            self.assertEqual(rows["Price a box"][2], f"₹{b['per_box']:,.2f}")
            self.assertEqual(rows["Ups"][2], str((b.get("plan") or {}).get("ups") or q["layout"]["ups"]))
            self.assertIn(f"{b['qty']:,} boxes", rows["Net sheets"][1])

    def test_variables_say_where_each_comes_from(self):      # 13 Dec: Variables used
        rc = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        s, _ = server.test_brief({"design": "0201", "inner_dims": [300, 200, 150], "quantity": 1000, "print_method": "flexo", "print_colours": 1}, rc)
        q = pricing.quote(s, rc)
        d = pricing.debug_trace(q, q["spec"], pricing.full_rate_card(rc))
        mine = copy.deepcopy(rc); mine.setdefault("materials", {})["trim_pct"] = 4
        server._debug_sources(d, mine)
        v = {r[0]: r for r in d[0]["vars"]}
        self.assertEqual(d[0]["title"], "Variables used")
        self.assertTrue(v["Qty"][3].startswith("The job"))
        self.assertTrue(v["Trim %"][3].startswith("Your input"))
        self.assertTrue(v["Gap"][3].startswith("Our typical value"))
        self.assertIn("Factory & capability › ", v["Gap"][3])         # 15 Dec (panel matrix M6): set once, in Factory

    def test_brand_view_has_no_working(self):
        self.assertNotIn("debug", pricing.quote({"design": "0201", "inner_dims": [300, 200, 150], "quantity": 1000},
                                                 dict(catalog.DEMO_MAKERS)["MK-KAVERI"]))


if __name__ == "__main__":
    unittest.main()
