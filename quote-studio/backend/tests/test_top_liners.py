"""TOP_PAPERS_MATRIX Part 2 (17 Dec): a grade's top / inner liner in every paper offered (G1), picked from stock when blank (G3),
priced and weighed on it (G4), changeable for one job in Quote a job (G7); old cards price as before (G6)."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402

SPEC = {"style": "rsc", "inner_dims": [250, 180, 80], "ply": 3, "quantity": 1000, "print_method": "none"}


def card(stock=None, cells=None, faces=("kraft", "white_top", "duplex_grey")):
    k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
    k["capability"]["outside_faces"] = list(faces)
    k["materials"].update(white_top_per_kg=55, duplex_grey_per_kg=48)
    if stock is not None:
        k["materials"]["papers_stocked"] = stock
    k["materials"]["grades"] = copy.deepcopy(pricing.full_rate_card(k)["materials"]["grades"])
    for g in k["materials"]["grades"].values():
        g.update(top_paper="kraft", top_gsm=150, top_bf=18)
        if cells:
            g["top_by_paper"] = copy.deepcopy(cells)
    return k


def top(q):
    return next(l for l in q["board"]["layers"] if l.get("paper"))


class Liners(unittest.TestCase):
    def test_blank_cell_picks_the_lightest_stocked_at_or_above(self):              # G3
        k = card({"kraft": {"18": [150]}, "white_top_bf": {"18": [180, 200]}})
        l = top(pricing.quote({**SPEC, "outside_face": "white_top"}, k))
        self.assertEqual((l["gsm"], l["bf"]), (180, 18))

    def test_a_grade_cell_is_no_longer_read(self):                                   # 17 Dec (JOB_LINER L6): the stock rule, the same for every grade
        k = card({"white_top_bf": {"18": [180, 200]}}, {"white_top": {"gsm": 200, "bf": 22}})
        l = top(pricing.quote({**SPEC, "outside_face": "white_top"}, k))
        self.assertEqual((l["gsm"], l["bf"]), (180, 18))

    def test_the_job_liner_wins_for_this_job_only(self):                            # JOB_LINER L3: kraft and white-top, grade unchanged
        k = card({"white_top_bf": {"18": [180, 200]}})
        for face, cell in (("white_top", {"gsm": 200, "bf": 22}), ("kraft", {"gsm": 230, "bf": 24})):
            j = pricing.with_job_liners(k, {"outside_face": face, "top_liner": cell})
            q = pricing.quote({**SPEC, "outside_face": face}, j)
            l = top(q) if face != "kraft" else q["board"]["layers"][0]
            self.assertEqual((l["gsm"], l["bf"]), (cell["gsm"], cell["bf"]), face)
            self.assertNotIn("job_liners", k.get("materials") or {})

    def test_duplex_from_stock_moves_weight_and_band(self):                          # G3 / G4
        k = card({"duplex_grey": [300]})
        k["materials"]["duplex_grey_by_gsm"] = {"250_350": 46}
        q = pricing.quote({**SPEC, "outside_face": "duplex_grey"}, k)
        l = top(q)
        self.assertEqual((l["gsm"], l["per_kg"]), (300, 46))
        q0 = pricing.quote({**SPEC, "outside_face": "duplex_grey"}, card())
        self.assertGreater(q["board"]["kg_m2"], q0["board"]["kg_m2"])               # heavier paper, heavier board

    def test_old_card_prices_as_before(self):                                        # G6
        l = top(pricing.quote({**SPEC, "outside_face": "white_top"}, card()))
        self.assertEqual((l["gsm"], l["bf"]), (150, 18))

    def test_bad_cells_are_refused(self):
        k = card(cells={"duplex_grey": {"gsm": 300, "bf": 18}, "white_top": {"gsm": 9999}})
        bad = pricing.validate_rate_card(k)
        self.assertTrue(any(b.endswith("top_by_paper.duplex_grey.bf") for b in bad), bad)
        self.assertTrue(any(b.endswith("top_by_paper.white_top.gsm") for b in bad), bad)

    def test_quote_a_job_changes_this_job_only(self):                                # G7
        k = card({"white_top_bf": {"18": [180]}})
        f = {"outside_face": "white_top", "top_liner": {"gsm": 250, "bf": 22}}
        jc = server.job_card(k, f)
        l = top(pricing.quote({**SPEC, "outside_face": "white_top"}, jc))
        self.assertEqual((l["gsm"], l["bf"]), (250, 22))
        self.assertNotIn("top_by_paper", k["materials"]["grades"]["standard"])       # the factory's card is untouched


if __name__ == "__main__":
    unittest.main()
