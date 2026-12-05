"""The quotation-math fixes agreed in the 2026-12-05 debate (correctness, simplicity, optimisation)."""
import os
import unittest

os.environ.setdefault("QS_QUIET", "1")
import catalog  # noqa: E402
import pricing  # noqa: E402
import spec  # noqa: E402

MK = dict(catalog.DEMO_MAKERS)
MAILER = dict(style="mailer", design="0427", inner_dims=[250, 180, 80], ply=3, flute="E", strength="standard",
              print_method="flexo", print_colours=1, quantity=1000)


class MathFixes(unittest.TestCase):
    def test_breaks_replan_their_layout(self):
        q = pricing.quote(MAILER, MK["MK-KAVERI"], breaks=[1000, 50000])
        big = next(b for b in q["breaks"] if b["qty"] == 50000)
        self.assertGreater(big["plan"]["ups"], q["selected"]["wastage"].get("ups", 1) if False else 1)

    def test_bought_sheets_scale_by_paper_cost_not_weight(self):
        rc = pricing.full_rate_card(MK["MK-NANDI"])
        s = pricing.norm_spec(dict(style="rsc", inner_dims=[500, 400, 400], ply=5, flute="BC", strength="heavy",
                                   print_method="none", quantity=1000), rc)
        heavy = pricing.board_build(s, rc)
        std = pricing.board_build({**s, "strength": "standard"}, rc)
        ratio = pricing.sheet_board_rate(s, rc, heavy) / pricing.sheet_board_rate({**s, "strength": "standard"}, rc, std)
        self.assertAlmostEqual(ratio, heavy["corr_inr_m2"] / std["corr_inr_m2"], places=3)
        self.assertGreater(ratio, heavy["grade_factor"])          # stronger paper costs more per kg, not only more kg

    def test_cautious_board_by_load(self):
        sg = spec.suggest({"weight_band": "7-15", "stacking": "medium", "usage": "bulk", "style": "rsc"})
        self.assertEqual((sg["ply"][0], sg["strength"][0]), (5, "standard"))   # was 5-ply extra heavy

    def test_litholam_counts_one_glue_line_less(self):
        rc = pricing.full_rate_card(MK["MK-KAVERI"])
        s = pricing.norm_spec({**MAILER, "print_method": "offset", "print_colours": 4}, rc)
        starch = next(l for l in pricing.board_build(s, rc)["layers"] if l["role"] == "Starch")
        self.assertEqual(starch["gsm"], rc["materials"]["starch_gsm"] * 1)

    def test_stale_paper_prices_are_flagged(self):
        rc = {**MK["MK-KAVERI"], "materials": {**MK["MK-KAVERI"].get("materials", {}), "rates_updated": "2026-01-01"}}
        q = pricing.quote(MAILER, rc)
        self.assertGreater(q["rates_age_days"], 30)
        self.assertTrue(any("refresh" in x for x in q["explain"]))


if __name__ == "__main__":
    unittest.main()
