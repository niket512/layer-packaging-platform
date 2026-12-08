"""Quote a job, 8 Dec 2026: the size can be the box's outside (buyers often give it). The inside is the outside less
what this factory's own board adds, shown under the price and in the quote text."""
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_publish import HttpCase  # noqa: E402
import maker_jobs  # noqa: E402
import server  # noqa: E402

RSC = dict(material="corrugated", design="0201", inner_dims=[300, 200, 200], quantity=1000, ply=3, flute="B",
           print_method="flexo", print_colours=1)


class OutsideSize(HttpCase):
    def rc(self, mid="MK-KAVERI"):
        return server.get_maker(mid)["data"]

    def test_inside_is_unchanged(self):
        sp, a = server.test_brief({**RSC, "dims_side": "inside"}, self.rc())
        self.assertEqual(sp["inner_dims"], [300, 200, 200])
        self.assertNotIn("inner_dims", [x["key"] for x in a])

    def test_board_is_taken_off(self):
        for f, want in ((RSC, [294, 194, 194]),                                            # B-flute: 3 mm a wall
                        ({**RSC, "ply": 5, "flute": "BC", "inner_dims": [400, 300, 300]}, [386, 286, 286]),
                        (dict(material="carton", backing="card", design="TUCK", inner_dims=[60, 60, 150], quantity=3000,
                              print_method="offset", print_colours=4), [59.1, 59.1, 149.1])):
            sp, a = server.test_brief({**f, "dims_side": "outside"}, self.rc())
            self.assertEqual(sp["inner_dims"], want, f)
            self.assertEqual(a[0]["key"], "inner_dims")
            self.assertTrue(a[0]["why"].startswith("Outside "), a[0]["why"])

    def test_priced_box_is_the_size_asked(self):
        q = server.h_maker_test(("MK-KAVERI",), {"fields": {**RSC, "dims_side": "outside"}})
        self.assertTrue(q["can_make"])
        self.assertEqual([round(x) for x in q["geometry"]["outer_mm"]], [300, 200, 200])
        inside = server.h_maker_test(("MK-KAVERI",), {"fields": RSC})
        self.assertLess(q["selected"]["per_box"], inside["selected"]["per_box"])      # a smaller box costs less

    def test_rigid_outside(self):
        f = dict(material="rigid", design="R-LID", inner_dims=[200, 150, 80], quantity=500, dims_side="outside")
        q = server.h_maker_test(("MK-IVORY",), {"fields": f})
        if q["can_make"]:
            self.assertTrue(all(abs(o - w) <= 1 for o, w in zip(q["geometry"]["outer_mm"], [200, 150, 80])),
                            q["geometry"]["outer_mm"])

    def test_quote_text_says_both(self):
        q = server.h_maker_test(("MK-KAVERI",), {"fields": {**RSC, "dims_side": "outside"}})
        t = maker_jobs.quote_text(maker_jobs.snapshot(q), maker_name="Kaveri")
        self.assertIn("300×200×200 mm outside (294×194×194 mm inside)", t)
        t = maker_jobs.quote_text(maker_jobs.snapshot(server.h_maker_test(("MK-KAVERI",), {"fields": RSC})))
        self.assertIn("300×200×200 mm inside", t)

    def test_bad_values(self):
        with self.assertRaises(server.ApiError):
            server.test_brief({**RSC, "dims_side": "middle"}, self.rc())
        with self.assertRaises(server.ApiError):
            server.test_brief({**RSC, "inner_dims": [22, 22, 22], "ply": 5, "flute": "BC", "dims_side": "outside"},
                              self.rc())


if __name__ == "__main__":
    unittest.main()
