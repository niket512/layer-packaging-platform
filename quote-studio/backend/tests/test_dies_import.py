"""Dies upload (Tab 3 item 6): .csv and .xlsx parsing with the standard library, row checks, duplicates,
the template download and saving through POST /api/makers/<id>/dies/import.
Run from quote-studio/backend:  QS_QUIET=1 python3 -m unittest discover -s tests -q"""
import base64
import io
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

import catalog  # noqa: E402
import db  # noqa: E402
import dies_import as DI  # noqa: E402
import maker_api  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402

H = server.H
MID = "MK-NANDI"


def fresh_db():
    d = tempfile.mkdtemp()
    db.UPLOADS = Path(d) / "uploads"
    db.init(Path(d) / "t.db")
    for mid, data in catalog.DEMO_MAKERS:
        db.maker_put(mid, data)


def as_file(name, raw, mime="application/octet-stream"):
    return {"name": name, "data_url": f"data:{mime};base64," + base64.b64encode(raw).decode()}


def tiny_xlsx(rows, shared=True):
    """A minimal workbook: text cells as shared strings (or inline), numbers as numbers."""
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    strings, xml_rows = [], []
    for r, vals in enumerate(rows, start=1):
        cells = []
        for c, v in enumerate(vals):
            ref = "ABCDEFG"[c] + str(r)
            if v is None:
                continue
            if isinstance(v, (int, float)):
                cells.append(f'<c r="{ref}"><v>{v}</v></c>')
            elif shared:
                strings.append(v)
                cells.append(f'<c r="{ref}" t="s"><v>{len(strings) - 1}</v></c>')
            else:
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{v}</t></is></c>')
        xml_rows.append(f'<row r="{r}">{"".join(cells)}</row>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/worksheets/sheet1.xml",
                   f'<worksheet xmlns="{ns}"><sheetData>{"".join(xml_rows)}</sheetData></worksheet>')
        if shared:
            sis = "".join(f"<si><t>{s}</t></si>" for s in strings)
            z.writestr("xl/sharedStrings.xml", f'<sst xmlns="{ns}">{sis}</sst>')
    return buf.getvalue()


HEADER = ["design code", "inside L mm", "inside W mm", "inside H mm", "flute", "ups", "notes"]


class Parsing(unittest.TestCase):
    def test_csv(self):
        raw = ("design code,inside L mm,inside W mm,inside H mm,flute,ups,notes\n"
               "0427,250,180,80,E,2,Skincare mailer\n"
               "\n"
               "201,300,200,150,b,,\n").encode()
        rows = DI.parse_rows(DI.read_table("dies.csv", raw))
        self.assertEqual(len(rows), 2)
        a, b = rows
        self.assertEqual((a["row"], a["design"], a["inner_mm"], a["flute"], a["ups"], a["note"], a["errors"]),
                         (2, "0427", [250, 180, 80], "E", 2, "Skincare mailer", []))
        self.assertEqual((b["row"], b["design"], b["flute"], b["ups"], b["errors"]), (4, "0201", "B", 1, []))

    def test_csv_semicolon_and_bom(self):
        raw = "﻿Design;L;W;H;Flute;Ups;Notes\nTUCK;60;60;150;E;4;x\n".encode("utf-8")
        rows = DI.parse_rows(DI.read_table("dies.csv", raw))
        self.assertEqual((rows[0]["design"], rows[0]["inner_mm"], rows[0]["ups"]), ("TUCK", [60, 60, 150], 4))

    def test_xlsx_shared_and_inline_strings(self):
        for shared in (True, False):
            raw = tiny_xlsx([HEADER, ["0427", 250, 180, 80, "E", 2, "Mailer"], [427.1, 200, 150, 50, "B", 1, None]],
                            shared)
            rows = DI.parse_rows(DI.read_table("dies.xlsx", raw))
            self.assertEqual([r["errors"] for r in rows], [[], []], shared)
            self.assertEqual(rows[0]["inner_mm"], [250, 180, 80])
            self.assertEqual(rows[1]["design"], "0427.1")      # Excel stored the code as a number
            self.assertEqual(rows[1]["note"], "")

    def test_number_dropped_zero(self):
        raw = tiny_xlsx([HEADER, [201, 300, 200, 150, "C", 1, None]])
        self.assertEqual(DI.parse_rows(DI.read_table("d.xlsx", raw))[0]["design"], "0201")

    def test_template_round_trip(self):
        for kind in ("csv", "xlsx"):
            t = DI.template(kind)
            raw = base64.b64decode(t["data_url"].split(",", 1)[1])
            rows = DI.parse_rows(DI.read_table(t["name"], raw))
            self.assertEqual([r["design"] for r in rows], ["0427", "0201"], kind)
            self.assertTrue(all(not r["errors"] for r in rows), kind)
        self.assertTrue(DI.template("xlsx")["data_url"].startswith("data:" + DI.XLSX_MIME))

    def test_bad_files(self):
        with self.assertRaises(DI.DieFileError):
            DI.read_table("x.xlsx", b"PK\x03\x04not really a zip")
        with self.assertRaises(DI.DieFileError):
            DI.read_table("old.xls", b"\xd0\xcf\x11\xe0" + b"\0" * 100)
        with self.assertRaises(DI.DieFileError):
            DI.preview(as_file("empty.csv", b"design code,inside L mm\n"), [])


class BadRows(unittest.TestCase):
    def test_each_error_is_named(self):
        raw = ("design code,inside L mm,inside W mm,inside H mm,flute,ups,notes\n"
               "9999,250,180,80,E,1,\n"         # unknown design
               "0427,abc,180,80,E,1,\n"         # not a number
               "0427,250,180,2000,E,1,\n"       # out of range
               "0427,250,,80,E,1,\n"            # missing
               "0427,250,180,80,Q,1,\n"         # unknown flute
               "0427,250,180,80,E,0,\n"         # ups < 1
               "0427,250,180,80,E,1.5,\n"       # ups not whole
               ",250,180,80,E,1,\n"             # no design
               "0427,250,180,80,E,1,ok\n").encode()
        rows = DI.parse_rows(DI.read_table("d.csv", raw))
        errs = [r["errors"] for r in rows]
        self.assertIn("Unknown design code “9999”", errs[0])
        self.assertIn("Inside L “abc” is not a number", errs[1])
        self.assertIn("Inside H must be 5 to 1500 mm", errs[2])
        self.assertIn("Inside W is missing", errs[3])
        self.assertIn("Unknown flute “Q”", errs[4])
        self.assertTrue(errs[5] and "Ups" in errs[5][0])
        self.assertTrue(errs[6] and "Ups" in errs[6][0])
        self.assertIn("Design code is missing", errs[7])
        self.assertEqual(errs[8], [])
        self.assertEqual([r["row"] for r in rows], list(range(2, 11)))


class Duplicates(unittest.TestCase):
    def test_against_held_and_within_file(self):
        held = [{"id": "DIE-1", "design": "0427", "inner_mm": [180, 250, 80], "flute": "E"}]
        raw = ("design code,inside L mm,inside W mm,inside H mm,flute,ups,notes\n"
               "0427,250,180,80,E,2,\n"         # same as DIE-1 (L and W swapped)
               "0427,250,180,80,B,1,\n"         # other flute: new
               "0427,250,180,80,B,1,\n"         # same as the row above
               "0427,251,180,80,E,1,\n").encode()   # 1 mm longer: new
        out = DI.preview(as_file("d.csv", raw), held)
        self.assertEqual([r["duplicate"] for r in out["rows"]], ["DIE-1", None, "row 3", None])
        self.assertEqual((out["ready"], out["duplicates"], out["errors"]), (2, 2, 0))


class Route(unittest.TestCase):
    def setUp(self):
        fresh_db()

    def call(self, body):
        return maker_api.h_dies_import([MID], body, H)

    def test_template_download(self):
        for kind, mime in (("xlsx", DI.XLSX_MIME), ("csv", "text/csv")):
            t = self.call({"template": kind})
            self.assertEqual(t["name"], f"dies-template.{kind}")
            self.assertTrue(t["data_url"].startswith(f"data:{mime};base64,"))

    def test_preview_saves_nothing_then_save_adds_once(self):
        before = len(db.maker_get(MID)["data"].get("dies") or [])
        raw = tiny_xlsx([HEADER, ["0427", 250, 180, 80, "E", 2, "Mailer"], ["0201", 300, 200, 150, "B", None, None],
                         ["nope", 1, 2, 3, None, None, None]])
        p = self.call({"file": as_file("dies.xlsx", raw, DI.XLSX_MIME)})
        self.assertEqual((p["ready"], p["errors"]), (2, 1))
        self.assertEqual(len(db.maker_get(MID)["data"].get("dies") or []), before)
        good = [{k: r[k] for k in ("design", "inner_mm", "flute", "ups", "note")} for r in p["rows"] if not r["errors"]]
        out = self.call({"save": True, "rows": good + [{"design": "nope", "inner_mm": [1, 2, 3]}]})
        self.assertEqual(out["import"], {"added": 2, "skipped": 1})
        dies = out["data"]["dies"]
        self.assertEqual(len(dies), before + 2)
        new = dies[-2]
        # same shape as the single-add form (clean_die) plus id / added
        self.assertEqual({k: new[k] for k in ("design", "inner_mm", "flute", "ups", "kind", "client", "note")},
                         {"design": "0427", "inner_mm": [250.0, 180.0, 80.0], "flute": "E", "ups": 2, "kind": "flat",
                          "client": "", "note": "Mailer"})
        self.assertTrue(new["id"].startswith("DIE"))
        again = self.call({"save": True, "rows": good})       # the same file twice adds nothing
        self.assertEqual(again["import"], {"added": 0, "skipped": 2})
        p2 = self.call({"file": as_file("dies.xlsx", raw)})
        self.assertEqual((p2["ready"], p2["duplicates"]), (0, 2))

    def test_imported_die_skips_the_die_charge(self):
        sp = {"design": "0427", "inner_dims": [250, 180, 80], "quantity": 1000, "ply": 3, "flute": "E"}
        rc = pricing.full_rate_card(db.maker_get(MID)["data"])
        self.assertIsNone(pricing.match_die(pricing_spec(sp, rc), rc, "die_cut"))
        self.call({"save": True, "rows": [{"design": "0427", "inner_mm": [250, 180, 80], "flute": "E", "ups": 2}]})
        rc = pricing.full_rate_card(db.maker_get(MID)["data"])
        self.assertIsNotNone(pricing.match_die(pricing_spec(sp, rc), rc, "die_cut"))

    def test_bad_requests(self):
        with self.assertRaises(H.ApiError):
            self.call({})
        with self.assertRaises(H.ApiError):
            self.call({"file": {"name": "x.pdf", "data_url": "data:application/pdf;base64,JVBERi0="}})


def pricing_spec(sp, rc):
    """The spec shape match_die reads (style, inner_dims, ply, flute)."""
    return {**sp, "style": "mailer"}


if __name__ == "__main__":
    unittest.main()
