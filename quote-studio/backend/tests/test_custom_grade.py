"""CUSTOM_GRADE_MATRIX.md (approved 16 Dec 2026, the recommended answer on all five): Quote a job prices a board grade typed for one job,
through exactly the path a saved grade takes, from the factory's own paper rates; nothing in Quotation changes unless asked."""
import copy
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import catalog  # noqa: E402
import maker_jobs  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402

JS = (Path(__file__).resolve().parents[2] / "web" / "maker" / "maker.js").read_text()
JG = pricing.JOB_GRADE
MAILER = {"material": "corrugated", "design": "0427", "inner_dims": [250, 180, 80], "quantity": 1000, "print_method": "flexo", "print_colours": 1}


def raw(mid="MK-KAVERI"):
    return copy.deepcopy(dict(catalog.DEMO_MAKERS)[mid])


def price(fields, rc):
    card = server.job_card(rc, fields)
    sp, _ = server.test_brief(fields, card)
    q = pricing.quote(sp, card)
    assert q["can_make"], q["cannot"]
    return q, card


def custom_of(rc, key, ply):
    g = pricing.grade_of(pricing.full_rate_card(rc), key)
    return {"from": key, **pricing.grade_values(g, ply)}


class G1SameAsASavedGrade(unittest.TestCase):
    def test_every_saved_grade_typed_in_prices_the_same(self):
        for mid in ("MK-KAVERI", "MK-NANDI", "MK-LAKEVIEW"):
            rc = raw(mid)
            full = pricing.full_rate_card(rc)
            for key in pricing.grades_offered(full):
                for ply in [p for p in (3, 5, 7) if p in (full["capability"].get("plies") or [3])]:
                    flute = {3: "B", 5: "BC", 7: "BCB"}[ply]
                    f = {**MAILER, "ply": ply, "flute": flute, "strength": key}
                    try:
                        a, _ = price(f, rc)
                    except AssertionError:
                        continue
                    b, card = price({**f, "strength": JG, "custom_grade": custom_of(rc, key, ply)}, rc)
                    self.assertEqual(b["selected"]["per_box"], a["selected"]["per_box"], (mid, key, ply))
                    self.assertEqual([round(l["per_kg"], 4) for l in b["board"]["layers"]], [round(l["per_kg"], 4) for l in a["board"]["layers"]])

    def test_a_white_top_grade_with_its_own_5_ply_papers(self):
        rc = raw("MK-NANDI")
        rc.setdefault("materials", {}).setdefault("grades", {})["custom_9"] = {"label": "WT", "top_paper": "white_top", "inner_paper": "kraft",
            "top_gsm": 170, "top_bf": 20, "medium_gsm": 120, "medium_bf": 16, "inner_gsm": 140, "inner_bf": 18, "middle_gsm": 110, "middle_bf": 16,
            "ply5": {"medium_gsm": 100, "medium2_gsm": 112, "medium2_bf": 18, "inner_gsm": 150}}
        for ply, fl in ((3, "B"), (5, "BC"), (7, "BCB")):
            f = {**MAILER, "ply": ply, "flute": fl, "strength": "custom_9", "board_colour": "white"}
            a, _ = price(f, rc)
            b, _ = price({**f, "strength": JG, "custom_grade": custom_of(rc, "custom_9", ply)}, rc)
            self.assertEqual(a["selected"]["per_box"], b["selected"]["per_box"], ply)

    def test_the_factorys_card_is_never_changed(self):
        rc = raw()
        before = copy.deepcopy(rc)
        price({**MAILER, "ply": 3, "strength": JG, "custom_grade": {"from": "standard", "top": [180, 22], "medium": [120, 18], "inner": [150, 22]}}, rc)
        self.assertEqual(rc, before)
        self.assertNotIn(JG, pricing.grades_offered(pricing.full_rate_card(rc)))


class G2OnlyTheFactorysRates(unittest.TestCase):
    F = {**MAILER, "ply": 3, "strength": JG, "custom_grade": {"from": "standard", "top": [180, 22], "medium": [120, 18], "inner": [150, 22]}}

    def test_a_paper_rate_moves_it(self):
        rc = raw()
        a = price(self.F, rc)[0]["selected"]["per_box"]
        r2 = raw(); r2.setdefault("materials", {}).setdefault("paper_bf", dict(pricing.full_rate_card(rc)["materials"]["paper_bf"]))
        r2["materials"]["paper_bf"]["22"] = 60
        self.assertGreater(price(self.F, r2)[0]["selected"]["per_box"], a)

    def test_heavier_papers_cost_more(self):
        rc = raw()
        a = price(self.F, rc)[0]["selected"]["per_box"]
        heavy = copy.deepcopy(self.F); heavy["custom_grade"]["top"] = [250, 22]
        self.assertGreater(price(heavy, rc)[0]["selected"]["per_box"], a)

    def test_named_and_shown(self):
        q, card = price(self.F, raw())
        self.assertEqual(q["board"]["grade_label"], "180/120/150 GSM")          # user, 16 Dec: named by its papers, never "Custom" (it reaches the brand)


class G3RowsByPly(unittest.TestCase):
    def test_each_ply_has_its_own_rows(self):
        self.assertEqual([k for k, _ in pricing.job_rows(3)], ["top", "medium", "inner"])
        self.assertEqual([k for k, _ in pricing.job_rows(5)], ["top", "medium", "middle", "medium2", "inner"])
        self.assertEqual([k for k, _ in pricing.job_rows(7)], ["top", "medium", "middle", "medium2", "middle2", "inner"])
        opts = server.test_options(raw())
        self.assertEqual(opts["job_grade"], JG)
        self.assertEqual(set(opts["corrugated"]["grades"][0]["values"]["3"]), {"top", "medium", "inner"})

    def test_a_missing_row_is_named(self):
        with self.assertRaises(server.ApiError) as e:
            server.job_card(raw(), {**MAILER, "ply": 5, "strength": JG, "custom_grade": {"top": [180, 22], "medium": [120, 18], "inner": [150, 22]}})
        self.assertIn("Middle liner", e.exception.args[-1] if e.exception.args else str(e.exception))


class Q4Limits(unittest.TestCase):
    def test_out_of_range_prices_nothing_and_names_the_row(self):
        for bad in ([40, 22], [180, 60], [None, 22]):
            f = {**MAILER, "ply": 3, "strength": JG, "custom_grade": {"top": bad, "medium": [120, 18], "inner": [150, 22]}}
            with self.assertRaises(server.ApiError) as e:
                server.job_card(raw(), f)
            self.assertIn("Top liner", str(e.exception.args))
        self.assertIn("if (!jobGradeOk(t)) return;", JS)


class Q5UnlistedBF(unittest.TestCase):
    def test_priced_at_the_next_listed_bf_and_said(self):
        rc = raw()
        f = {**MAILER, "ply": 3, "strength": JG, "custom_grade": {"top": [180, 23], "medium": [120, 18], "inner": [150, 25]}}
        q, card = price(f, rc)
        same = price({**f, "custom_grade": {"top": [180, 25], "medium": [120, 18], "inner": [150, 25]}}, rc)[0]
        self.assertEqual(q["selected"]["per_box"], same["selected"]["per_box"])
        drc = pricing.with_carton_die(pricing.effective_card(card), q["spec"])
        sec = next(s for s in pricing.debug_trace(q, q["spec"], drc) if s["title"] == "3 · Board per m²")
        self.assertIn(["BF not in your list", "23 BF priced at your 25 BF rate", "next listed BF up"], sec["rows"])


class Q7Q8OtherBoards(unittest.TestCase):
    def test_bought_sheets(self):
        rc = raw("MK-NANDI")
        full = pricing.full_rate_card(rc)
        rc.setdefault("capability", {})["board_source"] = "sheets"
        rc.setdefault("board_rates", {}).update(unit="kg", ply_3=45)
        f = {**MAILER, "ply": 3, "flute": "B", "print_method": "none", "print_colours": 0}
        a = price({**f, "strength": "standard"}, rc)[0]["selected"]["per_box"]
        b = price({**f, "strength": JG, "custom_grade": custom_of(rc, "standard", 3)}, rc)[0]["selected"]["per_box"]
        self.assertEqual(a, b)
        heavy = custom_of(rc, "standard", 3); heavy["top"] = [250, heavy["top"][1]]
        self.assertGreater(price({**f, "strength": JG, "custom_grade": heavy}, rc)[0]["selected"]["per_box"], a)

    def test_on_flute_carton(self):
        f = {"material": "carton", "backing": "flute", "design": "TUCK", "inner_dims": [150, 100, 200], "quantity": 2000, "print_method": "offset",
             "print_colours": 4, "carton_board": "gd2", "carton_gsm": 300, "ply": 3, "flute": "E"}
        rc = raw()
        a = price({**f, "strength": "standard"}, rc)[0]
        b = price({**f, "strength": JG, "custom_grade": custom_of(rc, "standard", 3)}, rc)[0]
        self.assertEqual(b["spec"]["route"], "litholam")
        self.assertEqual(a["selected"]["per_box"], b["selected"]["per_box"])
        self.assertIn("!flute || k === 'medium' || k === 'inner'", JS)

    def test_quote_a_job_sends_an_on_flute_cartons_grade(self):          # the flute board's ply, flute and grade reach the engine
        self.assertIn("if (type === 'carton' && t.backing === 'card') return f;", JS)


class Q10Strength(unittest.TestCase):
    def test_holds_is_returned_for_any_grade(self):
        self.assertIn('q["test"]["holds_kg"] = pricing.board_metrics(', (Path(server.__file__)).read_text())
        self.assertIn("Board holds up to", JS)


class Q11Q12Q13Jobs(unittest.TestCase):
    def test_saved_with_the_job_and_tagged(self):
        self.assertIn("if (f.custom_grade && typeof f.custom_grade === 'object') t.custom_grade", JS)
        q, _ = price({**MAILER, "ply": 3, "strength": JG, "custom_grade": {"top": [180, 22], "medium": [120, 18], "inner": [150, 22]}}, raw())
        snap = maker_jobs.snapshot(q)
        self.assertIn("Custom grade", maker_jobs.summary(snap))
        self.assertIn("180/120/150 GSM", maker_jobs.board_text(snap))
        self.assertNotIn("Custom", maker_jobs.board_text(snap))

    def test_save_as_a_grade_adds_one_grade_with_these_values(self):
        self.assertIn("'Save as a grade'", JS)
        self.assertIn("setp(S.draft, `${path}.custom_${n}`, g);", JS)
        rc = raw()                                     # what the button writes prices the same as the custom grade
        cg = {"from": "standard", "top": [180, 22], "medium": [120, 18], "inner": [150, 22]}
        a = price({**MAILER, "ply": 3, "strength": JG, "custom_grade": cg}, rc)[0]["selected"]["per_box"]
        base = pricing.grade_of(pricing.full_rate_card(rc), "standard")
        rc.setdefault("materials", {}).setdefault("grades", {})["custom_1"] = {"label": "Sample", "top_paper": base.get("top_paper", "kraft"),
            "inner_paper": base.get("inner_paper", "kraft"), "top_gsm": 180, "top_bf": 22, "medium_gsm": 120, "medium_bf": 18, "inner_gsm": 150, "inner_bf": 22}
        self.assertEqual(price({**MAILER, "ply": 3, "strength": "custom_1"}, rc)[0]["selected"]["per_box"], a)


class BrandSide(unittest.TestCase):
    def test_brands_never_see_it(self):
        import spec
        with self.assertRaises(ValueError):
            spec.clean("strength", "custom job")
        self.assertNotIn(JG, pricing.grades_offered(pricing.full_rate_card(raw())))


if __name__ == "__main__":
    unittest.main()
