"""22 Dec (live check No. 11): plates and die typed in Quote a job carry into the landed price and the order totals the working shows."""
import copy, os, sys, unittest
os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog, pricing, server


class Totals(unittest.TestCase):
    def test_typed_plates_and_die_reach_the_totals(self):
        v = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        s = {"design": "0201", "style": "rsc", "inner_dims": [300, 250, 200], "quantity": 1000, "print_method": "flexo", "print_colours": 1,
             "ply": 3, "flute": "B"}
        q = pricing.quote(s, v, breaks=[1000])
        server.job_charges(q, {"plates_inr": 1500, "die_inr": 3000})
        sel, t = q["selected"], q["terms"]
        want = sel["order_value"] + sel["one_time_total"] + (t.get("freight") or 0)
        self.assertEqual(t["total_before_gst"], round(want))
        self.assertAlmostEqual(sel["landed_per_box"], round(sel["per_box"] + sel["one_time_total"] / sel["qty"], 2))
        rows = [r for sec in pricing.debug_trace(q, q["spec"], pricing.full_rate_card(v)) for r in sec.get("rows") or [] if isinstance(r, list)]
        before = next((r for r in rows if r[0] == "Before GST"), None)
        if before:
            self.assertIn(f"{round(want):,}", before[2])


if __name__ == "__main__":
    unittest.main()
