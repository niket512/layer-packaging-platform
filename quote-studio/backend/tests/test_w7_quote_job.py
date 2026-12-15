"""W7 (13 Dec): Quote a job follows the factory changes: offset on board, triple wall, BS on grades."""
import copy, os, sys, unittest
os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import catalog, pricing, server

JS = open(os.path.join(os.path.dirname(__file__), "..", "..", "web", "maker", "maker.js"), encoding="utf-8").read()


def card(**cap):
    rc = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
    rc.setdefault("capability", {}).update(cap)
    return rc


class QuoteJob(unittest.TestCase):
    def test_offset_only_when_printed_on_board(self):
        self.assertIn("offset", server.test_options(card())["corrugated"]["prints"])                       # 16 Dec (C1): the chip decides
        self.assertNotIn("offset", server.test_options(card(print_methods=["none", "flexo"]))["corrugated"]["prints"])
        self.assertNotIn("offset", server.test_options(card(print_methods=["none", "flexo"], offset_on_board=True))["corrugated"]["prints"])

    def test_offset_on_board_prices(self):
        rc = card(offset_on_board=True)
        s, _ = server.test_brief({"design": "0427", "inner_dims": [250, 180, 80], "quantity": 1000, "print_method": "offset",
                                  "print_colours": 4, "material": "corrugated"}, rc)
        q = pricing.quote(s, rc)
        self.assertTrue(q["can_make"])
        self.assertIn("Offset print on board", [r["op"] for r in q["routing"]])

    def test_grades_name_their_bs(self):
        g = server.test_options(card())["corrugated"]["grades"][0]["by_ply"]["3"]
        self.assertIn("BS", g)

    def test_labels(self):
        self.assertIn("offset: 'Offset on board'", JS)
        self.assertIn("(triple wall)", JS)
        self.assertNotIn("m === 'offset' ? 'Litho-lam'", JS)


if __name__ == "__main__":
    unittest.main()
