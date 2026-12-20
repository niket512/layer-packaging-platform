"""CONVERSION_BY_JOB_MATRIX (19 Dec): one-rate conversion rows by job type (C1): the ply row, else the mailer row for a die-cut job,
else "Conversion, all in" (C2); no E/F extra on the mailer row (C3); blank = as before (C5)."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog  # noqa: E402
import pricing  # noqa: E402

RSC = {"style": "rsc", "inner_dims": [300, 200, 150], "quantity": 1000, "print_method": "none"}
MAILER = {"design": "0427", "inner_dims": [250, 180, 80], "quantity": 1000, "print_method": "none"}


def card(**rows):
    k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-NANDI"])
    k["capability"]["flutes"] = ["E", "B", "C", "A"]
    k["capability"]["flute_combos"] = ["E", "B", "C", "BC", "EB", "EE", "BCC"]
    k["capability"]["plies"] = [3, 5, 7]
    k["board_source"] = "reels"
    k.setdefault("making", {}).update(conversion_mode="constant", conversion_per_kg=9, **rows)
    return k


def priced(spec, rc):
    q = pricing.quote(spec, rc, breaks=[spec["quantity"]])
    assert q["can_make"], q.get("cannot")
    return q


def row(q):
    c = q["selected"].get("calc") or {}
    return c.get("conv_row"), c.get("conv_rate")


ALL = dict(conversion_mailer_by_qty=[{"min_qty": 1, "value": 15}], conversion_ply5_by_qty=[{"min_qty": 1, "value": 6}],
           conversion_ply7_by_qty=[{"min_qty": 1, "value": 5}])


class ByJob(unittest.TestCase):
    def test_each_job_takes_its_row(self):                                                     # C2
        k = card(**ALL)
        self.assertEqual(row(priced({**RSC, "ply": 3, "flute": "B"}, k)), (None, 9))
        self.assertEqual(row(priced({**RSC, "ply": 5, "flute": "BC"}, k)), ("ply5", 6))
        self.assertEqual(row(priced({**RSC, "ply": 7, "flute": "BC"}, k)), ("ply7", 5))
        q = priced({**MAILER, "ply": 3, "flute": "E"}, k)
        self.assertIn(q["selected"].get("route") or q.get("route"), pricing.DIE_ROUTES)
        self.assertEqual(row(q), ("mailer", 15))

    def test_a_5_ply_mailer_without_a_5_ply_row_takes_the_mailer_row(self):                    # C2
        k = card(conversion_mailer_by_qty=[{"min_qty": 1, "value": 15}])
        self.assertEqual(row(priced({**MAILER, "ply": 5, "flute": "EB"}, k)), ("mailer", 15))

    def test_a_row_starting_above_the_quantity_falls_through(self):                              # C2
        k = card(conversion_ply5_by_qty=[{"min_qty": 5000, "value": 6}])
        self.assertEqual(row(priced({**RSC, "ply": 5, "flute": "BC"}, k)), (None, 9))
        self.assertEqual(row(priced({**RSC, "ply": 5, "flute": "BC", "quantity": 5000}, k)), ("ply5", 6))

    def test_the_rate_moves_the_price(self):
        spec = {**RSC, "ply": 5, "flute": "BC"}
        p0 = priced(spec, card())["selected"]["per_box"]
        p1 = priced(spec, card(conversion_ply5_by_qty=[{"min_qty": 1, "value": 6}]))["selected"]["per_box"]
        self.assertLess(p1, p0)

    def test_no_e_flute_extra_on_the_mailer_row(self):                                          # C3
        k = card(microflute_extra_per_kg=3, **ALL)
        split = lambda q: {r["key"]: r["per_box"] for r in q["selected"]["cost_split"]}      # noqa: E731
        self.assertNotIn("flute_extra", split(priced({**MAILER, "ply": 3, "flute": "E"}, k)))
        self.assertIn("flute_extra", split(priced({**RSC, "ply": 3, "flute": "E"}, k)))

    def test_blank_rows_change_nothing(self):                                                    # C5
        for spec in ({**RSC, "ply": 5, "flute": "BC"}, {**MAILER, "ply": 3, "flute": "E"}):
            a = priced(spec, card())["selected"]["per_box"]
            b = priced(spec, card(conversion_mailer_by_qty=None, conversion_ply5_by_qty=[], conversion_ply7_by_qty=None))["selected"]["per_box"]
            self.assertEqual(a, b)

    def test_a_bad_row_is_refused(self):
        self.assertIn("making.conversion_ply5_by_qty", pricing.validate_rate_card(card(conversion_ply5_by_qty=[{"min_qty": 1, "value": -2}])))


if __name__ == "__main__":
    unittest.main()


class ZeroRow(unittest.TestCase):                     # 20 Dec (audit): a job-type row typed 0 is blank
    def test_zero_falls_through(self):
        self.assertEqual(row(priced({**RSC, "ply": 5, "flute": "BC"}, card(conversion_ply5_by_qty=[{"min_qty": 1, "value": 0}]))), (None, 9))
