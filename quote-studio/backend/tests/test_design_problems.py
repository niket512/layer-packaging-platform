"""22 Dec (live check No. 3, No. 4): the Factory page warns before publish about a box type with no design ticked, and about ticked
designs a step the factory unticked makes impossible (0427 without stripping)."""
import copy, os, sys, unittest
os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog

DM = dict(catalog.DEMO_MAKERS)


class DesignProblems(unittest.TestCase):
    def test_demo_factories_are_clean(self):
        for mid in ("MK-KAVERI", "MK-IVORY", "MK-VRISHABHA"):
            self.assertEqual(catalog.design_problems(DM[mid]), [], mid)

    def test_no_carton_design(self):
        v = copy.deepcopy(DM["MK-IVORY"])
        v["capability"]["designs_by_material"]["carton"] = []
        msgs = [p["message"] for p in catalog.design_problems(v)]
        self.assertTrue(any(m.startswith("Mono carton is ticked but none of its designs are") for m in msgs), msgs)

    def test_mailer_without_stripping_is_still_made(self):
        v = copy.deepcopy(DM["MK-KAVERI"])
        v["operations"]["strip"]["offered"] = False
        p = [x for x in catalog.design_problems(v) if x["material"] == "corrugated"]
        self.assertEqual(len(p), 1)
        self.assertNotIn("(0427)", p[0]["message"])      # 24 Dec (user): a mailer's lock slots are cut by the die: no stripping tick
        self.assertIn("(0217)", p[0]["message"])         # a hand-hole still needs it
        self.assertIn("strip cut-outs", p[0]["message"])

    def test_onboarding_status_carries_them(self):
        self.assertEqual(catalog.onboarding_status(DM["MK-KAVERI"])["problems"], [])


if __name__ == "__main__":
    unittest.main()
