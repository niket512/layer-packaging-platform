"""22 Dec (user, live check No. 12): a Quote a job custom grade's flute paper is capped at 180 GSM, as a board built from stock is,
and the grade's name says so."""
import copy, os, sys, unittest
os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog, pricing

DM = dict(catalog.DEMO_MAKERS)


def card(medium):
    f = {"strength": pricing.JOB_GRADE, "ply": 3, "custom_grade": {"top": [180, 20], "medium": [medium, 18], "inner": [140, 18]}}
    return pricing.with_job_grade(copy.deepcopy(DM["MK-VRISHABHA"]), f)["materials"]["grades"][pricing.JOB_GRADE]


class FluteCap(unittest.TestCase):
    def test_typed_200_is_priced_at_180(self):
        g = card(200)
        self.assertEqual(g["medium_gsm"], 180)
        self.assertIn("200", g["label"])
        self.assertIn("180", g["label"])

    def test_at_or_under_the_cap_is_kept(self):
        g = card(150)
        self.assertEqual(g["medium_gsm"], 150)
        self.assertEqual(g["label"], "Custom grade")
        self.assertNotIn("_capped", g)


if __name__ == "__main__":
    unittest.main()
