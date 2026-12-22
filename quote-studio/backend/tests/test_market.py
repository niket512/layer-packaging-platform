"""22 Dec (user): the marketplace. Only published, listed, non-demo factories; the union card shows an option where any factory
offers it; the top list ranks exact matches first and its prices are each factory's own."""
import copy, os, sys, unittest
os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog, market, pricing

DM = dict(catalog.DEMO_MAKERS)


class FakeDB:
    def __init__(self, rows):
        self.rows = rows

    def makers(self, active_only=False):
        return [r for r in self.rows if r["active"] or not active_only]


def row(mid, data, slug, active=1, published=True):
    return {"id": mid, "slug": slug, "active": active, "rates_set_at": 1 if published else None, "updated": 1, "data": data}


class Published(unittest.TestCase):
    def test_only_published_listed_real_factories(self):
        a = row("MK-A", copy.deepcopy(DM["MK-KAVERI"]), "a")
        b = row("MK-B", copy.deepcopy(DM["MK-IVORY"]), "b", published=False)
        t = row("MK-T", {**copy.deepcopy(DM["MK-NANDI"]), "profile": {"name": "Test Peenya Corrugators"}}, "updated-factory")
        h = row("MK-H", {**copy.deepcopy(DM["MK-FOLDWELL"]), "listing": {"market_hidden": True}}, "h")
        demo = row("MK-KAVERI", copy.deepcopy(DM["MK-KAVERI"]), "kaveri")
        self.assertEqual([r["id"] for r in market.published(FakeDB([a, b, t, h, demo]))], ["MK-A"])

    def test_demo_only_database_keeps_every_active_factory(self):
        rows = [row(mid, copy.deepcopy(d), mid.lower()) for mid, d in catalog.DEMO_MAKERS[:3]]
        self.assertEqual(len(market.published(FakeDB(rows))), 3)


class Union(unittest.TestCase):
    def test_lists_united_ticks_any_limits_widened(self):
        a = {"capability": {"print_methods": ["flexo"], "max_sheet_mm": [1200, 900], "min_qty": 500}, "operations": {"strip": {"offered": False}}}
        b = {"capability": {"print_methods": ["offset"], "max_sheet_mm": [1000, 1400], "min_qty": 300}, "operations": {"strip": {"offered": True}}}
        u = market._merge(a, b)
        self.assertEqual(u["capability"]["print_methods"], ["flexo", "offset"])
        self.assertEqual(u["capability"]["max_sheet_mm"], [1200, 1400])
        self.assertEqual(u["capability"]["min_qty"], 300)
        self.assertTrue(u["operations"]["strip"]["offered"])


class Lowest(unittest.TestCase):
    def test_lowest_is_the_cheapest_factory(self):
        rows = [row("MK-A", copy.deepcopy(DM["MK-KAVERI"]), "a"), row("MK-B", copy.deepcopy(DM["MK-VRISHABHA"]), "b")]
        sp = {"design": "0201", "style": "rsc", "inner_dims": [300, 250, 200], "quantity": 1000, "print_method": "none", "ply": 3, "flute": "B"}
        own = [pricing.quote(sp, r["data"], None, breaks=[1000]) for r in rows]
        want = min(q["selected"]["landed_per_box"] for q in own if q["can_make"])
        self.assertEqual(market.lowest(FakeDB(rows), sp, [1000]), want)


if __name__ == "__main__":
    unittest.main()


class States(unittest.TestCase):
    def test_state_from_pincode_and_directory_filter(self):
        import server
        ka = copy.deepcopy(DM["MK-KAVERI"]); ka.setdefault("profile", {})["pincode"] = "560091"
        mh = copy.deepcopy(DM["MK-VRISHABHA"]); mh.setdefault("profile", {})["pincode"] = "400072"
        rows = [row("MK-A", ka, "a"), row("MK-B", mh, "b")]
        dbx = FakeDB(rows)
        self.assertEqual(market.state_of(rows[0]), "KA")
        d = market.directory(dbx, server.H)
        self.assertEqual({m["state"] for m in d["makers"]}, {"KA", "MH"})
        self.assertEqual({s["code"] for s in d["states"]}, {"KA", "MH"})
        only = market.directory(dbx, server.H, "MH")
        self.assertEqual([m["id"] for m in only["makers"]], ["MK-B"])
        self.assertEqual(only["state"], "MH")
        self.assertEqual(market.directory(dbx, server.H, "ALL")["state"], None)
