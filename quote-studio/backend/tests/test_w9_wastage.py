"""W9 (13 Dec): wastage as one % of the box cost, added after every cost and before margin."""
import copy, os, sys, unittest
os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import catalog, pricing, server

SPEC = {"design": "0201", "inner_dims": [300, 200, 150], "quantity": 1000, "print_method": "flexo", "print_colours": 1}


def run(mode, pct=None, qty=1000):
    rc = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
    w = rc.setdefault("materials", {}).setdefault("wastage", {})
    w["mode"] = mode
    if pct is not None:
        w["cost_pct"] = pct
    s, _ = server.test_brief({**SPEC, "quantity": qty}, rc)
    return pricing.quote(s, rc, breaks=[qty]), rc


class CostWastage(unittest.TestCase):
    def test_no_wastage_sheets(self):
        q, _ = run("cost", 5)
        self.assertEqual(q["selected"]["sheets"], 1000)                      # the net sheets: nothing added for set-up or running
        self.assertEqual(q["selected"]["wastage"]["mode"], "cost")

    def test_the_percentage_of_cost_is_added_before_margin(self):
        q0, _ = run("cost", 0)
        q5, _ = run("cost", 5)
        cs0 = {r["key"]: r["per_box"] for r in q0["selected"]["cost_split"]}
        cs5 = {r["key"]: r["per_box"] for r in q5["selected"]["cost_split"]}
        cost = sum(v for k, v in cs0.items() if k != "margin")
        self.assertAlmostEqual(cs5["wastage"], cost * 0.05, delta=0.02)
        self.assertNotIn("wastage", cs0)
        self.assertGreater(q5["selected"]["per_box"], q0["selected"]["per_box"])
        # margin sits on the cost including wastage
        self.assertAlmostEqual(cs5["margin"], (cost + cs5["wastage"]) * 0.12, delta=0.03)

    def test_a_bigger_percentage_costs_more(self):
        self.assertLess(run("cost", 3)[0]["selected"]["per_box"], run("cost", 8)[0]["selected"]["per_box"])

    def test_trim_and_startup_are_not_used(self):
        rc = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        rc.setdefault("materials", {})["wastage"] = {"mode": "cost", "cost_pct": 5}
        s, _ = server.test_brief(SPEC, rc)
        base = pricing.quote(s, rc)["selected"]["per_box"]
        rc["materials"].update(trim_pct=9, startup_m=500, print_wastage_pct=20)
        self.assertEqual(pricing.quote(s, rc)["selected"]["per_box"], base)

    def test_other_modes_unchanged(self):
        self.assertEqual(run("dynamic")[0]["selected"]["sheets"], 1060)

    def test_debug_working_shows_it(self):
        q, rc = run("cost", 5)
        d = pricing.debug_trace(q, q["spec"], pricing.full_rate_card(rc))
        rows = {r[0]: r for x in d for r in x.get("rows", [])}
        self.assertTrue(any(k.startswith("Wastage (5% of cost)") for k in rows))
        self.assertEqual(rows["Price a box"][2], f"₹{q['selected']['per_box']:,.2f}")
        v = {r[0]: r for x in d for r in x.get("vars", [])}
        self.assertIn("Wastage", v)
        self.assertNotIn("Run waste", v)


class Form(unittest.TestCase):
    def test_other_wastage_sections_hide(self):
        rc = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        before = set(catalog.visible_fields(rc))
        rc["materials"]["wastage"]["mode"] = "cost"
        after = set(catalog.visible_fields(rc))
        self.assertIn("materials.trim_pct", before)
        self.assertNotIn("materials.trim_pct", after)

    def test_new_factories_start_on_one_percentage(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "server.py"), encoding="utf-8").read()
        self.assertIn('{"mode": "cost", "cost_pct": 5}', src)


if __name__ == "__main__":
    unittest.main()
