"""Board grades as an Excel sheet: download, edit, upload (sheets.py)."""
import base64
import io
import json
import os
import sys
import unittest
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pricing  # noqa: E402
import sheets  # noqa: E402

DEFAULTS = pricing.DEFAULT_RATE_CARD["materials"]["grades"]


def edit_sheet(data, fn):
    """Rewrite sheet1 of an .xlsx through fn(xml) -> xml, as Excel would after an edit."""
    src = zipfile.ZipFile(io.BytesIO(data))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for n in src.namelist():
            b = src.read(n)
            z.writestr(n, fn(b.decode()) if n == "xl/worksheets/sheet1.xml" else b)
    return out.getvalue()


class GradeSheet(unittest.TestCase):
    def test_round_trip_keeps_every_grade(self):
        got, errs = sheets.read_grades("g.xlsx", sheets.grades_xlsx(DEFAULTS), DEFAULTS)
        self.assertEqual(errs, [])
        self.assertEqual(set(got), set(DEFAULTS))
        for k, g in DEFAULTS.items():
            self.assertEqual({**g, "offered": True}, got[k])

    def test_an_edited_number_and_a_hidden_grade(self):
        x = sheets.grades_xlsx(DEFAULTS)
        x = edit_sheet(x, lambda s: s.replace('<c r="C2"><v>150</v></c>', '<c r="C2"><v>170</v></c>')
                       .replace('<c r="M5" t="inlineStr"><is><t>Yes</t></is></c>', '<c r="M5" t="inlineStr"><is><t>No</t></is></c>'))
        got, errs = sheets.read_grades("g.xlsx", x, DEFAULTS)
        self.assertEqual(errs, [])
        self.assertEqual(got["standard"]["top_gsm"], 170)
        self.assertFalse(got["extra_heavy"]["offered"])

    def test_csv_with_a_new_grade_and_a_bad_row(self):
        head = ",".join(t for t, _ in sheets.COLUMNS)
        rows = [head,
                "Standard,Kraft,150,18,120,18,150,18,,,,,Yes",
                "Medium,Kraft,180,20,140,18,180,20,,,,,Yes",
                "Heavy-duty,Kraft,200,22,150,20,200,22,,,,,Yes",
                "Extra heavy-duty,Kraft,250,25,180,22,250,25,,,,,Yes",
                "Export,White-top kraft,230,25,150,22,230,25,,,,,Yes",
                "Broken,Kraft,9000,18,120,18,150,18,,,,,Yes"]
        got, errs = sheets.read_grades("g.csv", "\n".join(rows).encode(), DEFAULTS)
        self.assertIn("export", got)
        self.assertEqual(got["export"]["top_paper"], "white_top")
        self.assertEqual(len(errs), 1)
        self.assertIn("Broken", errs[0])
        # what we read is a valid rate card
        card = json.loads(json.dumps(pricing.DEFAULT_RATE_CARD))
        card["materials"]["grades"] = got
        self.assertEqual(pricing.validate_rate_card(card), [])

    def test_inner_and_new_top_papers_round_trip(self):
        g = {**DEFAULTS, "medium": {**DEFAULTS["medium"], "top_paper": "duplex_grey", "inner_paper": "white_top"}}
        got, errs = sheets.read_grades("g.xlsx", sheets.grades_xlsx(g), g)
        self.assertEqual(errs, [])
        self.assertEqual((got["medium"]["top_paper"], got["medium"]["inner_paper"]), ("duplex_grey", "white_top"))
        self.assertNotIn("inner_paper", got["standard"])                          # kraft is the default: not written

    def test_wrong_header_says_so(self):
        got, errs = sheets.read_grades("g.csv", b"a,b,c\n1,2,3\n", DEFAULTS)
        self.assertEqual(got, {})
        self.assertIn("first row", errs[0])

    def test_routes_return_base64_xlsx(self):
        class H:
            class ApiError(Exception):
                def __init__(self, code, msg): super().__init__(msg)
            get_maker = staticmethod(lambda mid: {"id": mid})
        r = sheets.h_sheet(["MK-1"], {"grades": DEFAULTS}, H)
        data = base64.b64decode(r["file"])
        self.assertTrue(data.startswith(b"PK"))
        back = sheets.h_read(["MK-1"], {"name": "g.xlsx", "file": r["file"], "current": DEFAULTS}, H)
        self.assertEqual(back["count"], 4)


if __name__ == "__main__":
    unittest.main()
