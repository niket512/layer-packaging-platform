"""Factory workspace test report (7 Dec 2026): every flute the factory ticks can be quoted, the routing adds up to
the cost (paper, packing, board cutting, folder-gluer set-up once), stripping is cost and not margin, demo factories
price on the one wastage % the workspace shows, extras are named properly, and requests carry what was priced."""
import os
import unittest

os.environ.setdefault("QS_QUIET", "1")
import sys  # noqa: E402
from pathlib import Path  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_publish import HttpCase  # noqa: E402
import catalog  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402


def test_quote(fields):
    return server.h_maker_test(["MK-KAVERI"], {"fields": fields})


MAILER = {"material": "corrugated", "design": "0427", "inner_dims": [250, 180, 80], "quantity": 1000,
          "print_method": "flexo", "print_colours": 1}


class Flutes(unittest.TestCase):
    def test_every_ticked_flute_is_offered(self):            # bug 2: a C-flute or BC mailer could not be quoted
        o = server.test_options(server.get_maker("MK-KAVERI")["data"])
        b = o["corrugated"]["boards"]["mailer"]
        self.assertIn("C", b["flutes"][3])
        self.assertIn("BC", b["flutes"][5])
        self.assertNotIn("C", b["usual"][3])                  # still marked unusual for a mailer
        for ply, fl in ((3, "C"), (5, "BC")):
            q = test_quote({**MAILER, "ply": ply, "flute": fl})
            self.assertTrue(q["can_make"])
            self.assertEqual(q["spec"]["flute"], fl)


class RoutingAddsUp(unittest.TestCase):
    JOBS = [
        {"material": "corrugated", "style": "rsc", "inner_dims": [300, 200, 150], "quantity": 1000, "ply": 3,
         "flute": "B", "print_method": "none"},
        {**MAILER, "ply": 5, "flute": "EB"},
        {"material": "carton", "backing": "card", "style": "tuck_end", "inner_dims": [60, 60, 150], "quantity": 2000,
         "print_method": "offset", "print_colours": 4, "finish": "matte_lam"},
        {"material": "rigid", "design": "R-LID", "inner_dims": [200, 150, 60], "quantity": 500, "greyboard_mm": 2,
         "wrap": "art", "print_method": "offset", "print_colours": 4},
    ]

    def test_routing_total_is_the_cost(self):                # bug 7: paper, packing and board cutting were missing
        for f in self.JOBS:
            q = test_quote(f)
            qty = q["selected"]["qty"]
            cost = sum(c["per_box"] for c in q["selected"]["cost_split"]
                       if c["key"] not in ("margin", "min_job", "tooling")) * qty
            routing = sum(r["setup_inr"] + r["run_inr"] for r in q["routing"])
            self.assertAlmostEqual(routing, cost, delta=qty * 0.02 + 10, msg=f)

    def test_folder_gluer_run_leaves_out_set_up(self):       # bug 8: Run already held the set-up
        q = test_quote(self.JOBS[2])
        fg = next(r for r in q["routing"] if r["op"].startswith("Folder-gluer"))
        jc = next(c for c in q["selected"]["cost_split"] if c["key"] == "joining")["per_box"] * q["selected"]["qty"]
        self.assertAlmostEqual(fg["setup_inr"] + fg["run_inr"], jc, delta=5)

    def test_stripping_is_cost_not_margin(self):
        q = test_quote({**MAILER, "ply": 3, "flute": "E"})
        rows = {c["key"]: c["per_box"] for c in q["selected"]["cost_split"]}
        strip = next((r for r in q["routing"] if r["op"] == "Strip cut-outs"), None)
        if strip:
            self.assertGreaterEqual(rows["cutting"] * q["selected"]["qty"], strip["run_inr"] - 5)


class Wastage(unittest.TestCase):
    def test_demo_factories_use_the_one_percent(self):       # bug 6: the 5% setting was ignored
        for mid, d in catalog.DEMO_MAKERS:
            self.assertEqual(d["materials"]["wastage"]["mode"], "flat", mid)
        q = test_quote({**MAILER, "ply": 3, "flute": "E"})
        self.assertIn("5%", q["selected"]["wastage"]["text"])

    def test_press_sheets_read_width_first(self):            # bug 14: max and min in one orientation
        cap = pricing.DEFAULT_RATE_CARD["capability"]
        mx, mn = cap["press_max_mm"], cap["press_min_mm"]
        self.assertEqual(mx[0] > mx[1], mn[0] > mn[1])


class Names(unittest.TestCase):
    def test_spot_uv_is_named(self):                         # bug 15: "Spot Uv requested"
        self.assertEqual(pricing.extra_name("spot_uv"), "Spot UV")
        self.assertEqual(pricing.extra_name("cold_foil"), "Cold foil")


class RequestCarriesWhatWasPriced(HttpCase):
    def test_factory_quote_has_the_priced_spec(self):        # bugs 3, 4: the Brief panel lists what was priced
        _, b = self.jreq("POST", "/api/briefs", {"maker": "MK-KAVERI"})
        bid = b["id"]
        self.jreq("POST", f"/api/briefs/{bid}/config", {"set": {"design": "R-LID", "inner_dims": [120, 120, 40],
                                                               "quantity": 500, "print_look": "full", "finish": "matte_lam"}, "lite": True})
        code, out = self.jreq("POST", f"/api/briefs/{bid}/submit", {"contact": {"name": "Asha R", "phone": "9876543210"}})
        self.assertEqual(code, 200, out)
        q = next(x for x in server.h_maker_quotes(["MK-KAVERI"], None) if x["brief_id"] == bid)
        self.assertEqual(q["spec"]["route"], "rigid")
        self.assertEqual(q["spec"]["finish"], "matte_lam")
        self.assertIn("greyboard_mm", q["spec"])
        self.assertEqual((q["one_time"], q["landed_per_box"]), ([], q["per_box"]))     # no die or plates priced (8 Dec)
        server.h_quote_action([q["id"]], {"action": "adjust", "die_inr": 4000})          # the factory types its die price
        a = next(x for x in server.h_maker_quotes(["MK-KAVERI"], None) if x["brief_id"] == bid)
        self.assertEqual([(o["key"], o["inr"]) for o in a["one_time"]], [("die", 4000)])
        self.assertEqual(a["terms"]["total_before_gst"], round(a["per_box"] * a["qty"]) + 4000
                         + ((a.get("shipper") or {}).get("total") or 0))

if __name__ == "__main__":
    unittest.main()
