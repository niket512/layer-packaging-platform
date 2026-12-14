"""Board grades as an Excel sheet (founder, Dec 2026: the grade editor was too cluttered).

The factory downloads its grades as grades.xlsx, edits them in Excel or Google Sheets, and uploads the file;
we read it back into the rate card's materials.grades. Only the standard library: an .xlsx is a zip of XML files.
A .csv saved from Excel is read too.

POST /api/makers/<id>/grades/sheet  {grades}        -> {name, file: base64 .xlsx}
POST /api/makers/<id>/grades/read   {name, file}    -> {grades, count, errors}
"""
import base64
import csv
import io
import re
import zipfile
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

# column title, grade key ("" = the row's id, "offered" = Yes/No); middle liners are optional (5, 7, 9-ply)
COLUMNS = [("Grade", "label"), ("Top paper", "top_paper"),
           ("Top liner GSM", "top_gsm"), ("Top liner BF", "top_bf"),
           ("Flute paper GSM", "medium_gsm"), ("Flute paper BF", "medium_bf"),
           ("Inner liner GSM", "inner_gsm"), ("Inner liner BF", "inner_bf"),
           ("Middle liner GSM", "middle_gsm"), ("Middle liner BF", "middle_bf"),
           ("2nd middle liner GSM", "middle2_gsm"), ("2nd middle liner BF", "middle2_bf"),
           ("Offered", "offered"), ("Inner paper", "inner_paper")]
PAPERS = {"kraft": "Kraft", "golden": "Golden kraft", "white_top": "White-top kraft", "duplex": "Duplex",
          "duplex_grey": "Duplex, grey back", "duplex_white": "Duplex, white back"}      # top paper; "duplex" = an old card's one duplex back
INNER_PAPERS = {k: PAPERS[k] for k in ("kraft", "white_top", "duplex_grey", "duplex_white")}
FIXED = ["standard", "medium", "heavy", "extra_heavy"]
MAX_ROWS = 40


# ---------------------------------------------------------------- write
def _cell(ref, v):
    if v is None or v == "":
        return f'<c r="{ref}"/>'
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return f'<c r="{ref}"><v>{v:g}</v></c>'
    return f'<c r="{ref}" t="inlineStr"><is><t>{escape(str(v))}</t></is></c>'


def _col(i):
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def grades_xlsx(grades):
    """The grades as a one-sheet .xlsx (bytes): one row per grade, header in bold, columns sized."""
    rows = [[t for t, _ in COLUMNS]]
    keys = [k for k in FIXED if k in grades] + [k for k in grades if k not in FIXED]
    for k in keys:
        g = grades.get(k) or {}
        row = []
        for _, f in COLUMNS:
            if f == "label":
                row.append(g.get("label") or k.replace("_", " ").capitalize())
            elif f == "top_paper":
                row.append(PAPERS.get(g.get("top_paper") or "kraft", "Kraft"))
            elif f == "inner_paper":
                row.append(INNER_PAPERS.get(g.get("inner_paper") or "kraft", "Kraft"))
            elif f == "offered":
                row.append("No" if g.get("offered") is False else "Yes")
            else:
                v = g.get(f)
                if v is None and f in ("top_gsm", "inner_gsm"):
                    v = g.get("liner_gsm")
                if v is None and f in ("top_bf", "inner_bf"):
                    v = g.get("liner_bf")
                row.append(v)
        rows.append(row)
    xml_rows = "".join(
        f'<row r="{r + 1}">' + "".join(
            (_cell(f"{_col(c)}{r + 1}", v) if r else
             f'<c r="{_col(c)}1" t="inlineStr" s="1"><is><t>{escape(v)}</t></is></c>') for c, v in enumerate(row)) + "</row>"
        for r, row in enumerate(rows))
    cols = "".join(f'<col min="{i + 1}" max="{i + 1}" width="{20 if i < 2 else 15}" customWidth="1"/>' for i in range(len(COLUMNS)))
    sheet = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
             '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
             f'<cols>{cols}</cols><sheetData>{xml_rows}</sheetData></worksheet>')
    files = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            '</Types>',
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>',
        "xl/workbook.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheets><sheet name="Board grades" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            '</Relationships>',
        "xl/styles.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
            '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
            '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
            '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs>'
            '</styleSheet>',
        "xl/worksheets/sheet1.xml": sheet,
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in files.items():
            z.writestr(name, text)
    return buf.getvalue()


# ---------------------------------------------------------------- read
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
R_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def _ref_col(ref):
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def _xlsx_rows(data):
    """The first sheet's rows as lists of strings (shared and inline strings, numbers as written)."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = set(z.namelist())
        shared = []
        if "xl/sharedStrings.xml" in names:
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
                shared.append("".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t")))
        sheet = "xl/worksheets/sheet1.xml"
        try:                                       # the workbook's first sheet, wherever it is stored
            wb = ET.fromstring(z.read("xl/workbook.xml"))
            first = wb.find("m:sheets/m:sheet", NS)
            rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
            for rel in rels:
                if rel.get("Id") == first.get(R_NS):
                    t = rel.get("Target").lstrip("/")
                    sheet = t if t.startswith("xl/") else "xl/" + t
        except (KeyError, AttributeError, ET.ParseError):
            pass
        root = ET.fromstring(z.read(sheet))
    out = []
    for row in root.iter(f"{{{NS['m']}}}row"):
        cells = {}
        for c in row.findall("m:c", NS):
            t, v = c.get("t"), c.find("m:v", NS)
            if t == "s" and v is not None:
                val = shared[int(v.text)]
            elif t == "inlineStr":
                val = "".join(x.text or "" for x in c.iter(f"{{{NS['m']}}}t"))
            else:
                val = v.text if v is not None else ""
            cells[_ref_col(c.get("r"))] = (val or "").strip()
        if cells:
            out.append([cells.get(i, "") for i in range(max(cells) + 1)])
    return out


def _num(s):
    try:
        f = float(str(s).replace(",", "").strip())
    except ValueError:
        return None
    return int(f) if f == int(f) else round(f, 2)


def _key(label, taken):
    k = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")[:30] or "grade"
    k = {"heavy_duty": "heavy", "extra_heavy_duty": "extra_heavy"}.get(k, k)
    base, n = k, 2
    while k in taken:
        k, n = f"{base}_{n}", n + 1
    return k


def read_grades(name, data, current=None):
    """Grades from an uploaded .xlsx or .csv: ({key: grade}, [problems]). Rows with a grade name are kept; the
    four base grades keep their keys (matched by name, else by order), so brands' picks stay valid."""
    if (name or "").lower().endswith(".csv") or not data.startswith(b"PK"):
        text = data.decode("utf-8-sig", errors="replace")
        rows = [[c.strip() for c in r] for r in csv.reader(io.StringIO(text))]
    else:
        rows = _xlsx_rows(data)
    rows = [r for r in rows if any(r)]
    if not rows:
        return {}, ["The sheet is empty."]
    want = {t.lower(): f for t, f in COLUMNS}
    head = [want.get(h.strip().lower()) for h in rows[0]]
    if "label" not in head or "top_gsm" not in head:
        return {}, ["Keep the first row as downloaded: the column names tell us which number is which."]
    current = current or {}
    by_label = {(g.get("label") or k).strip().lower(): k for k, g in current.items() if isinstance(g, dict)}
    grades, errors, taken = {}, [], set()
    for i, r in enumerate(rows[1:MAX_ROWS + 1], start=2):
        vals = {f: (r[c] if c < len(r) else "") for c, f in enumerate(head) if f}
        label = vals.get("label", "").strip()
        if not label:
            continue
        g = {"label": label[:40]}
        paper = vals.get("top_paper", "").strip().lower()
        g["top_paper"] = next((k for k, t in PAPERS.items() if paper in (k, t.lower())), "kraft")
        inner = vals.get("inner_paper", "").strip().lower()
        inner = next((k for k, t in INNER_PAPERS.items() if inner in (k, t.lower())), "kraft")
        if inner != "kraft":
            g["inner_paper"] = inner
        bad = []
        for f in ("top_gsm", "top_bf", "medium_gsm", "medium_bf", "inner_gsm", "inner_bf",
                  "middle_gsm", "middle_bf", "middle2_gsm", "middle2_bf"):
            raw = vals.get(f, "")
            if raw == "":
                continue
            v = _num(raw)
            lo, hi = (60, 500) if f.endswith("gsm") else (10, 45)
            if v is None or not lo <= v <= hi:
                bad.append(f"{dict((b, a) for a, b in COLUMNS)[f]} {raw!r} (use {lo}–{hi})")
                continue
            g[f] = v
        missing = [t for t, f in COLUMNS[2:8] if f not in g]
        if bad or missing:
            errors.append(f"Row {i} ({label}): " + "; ".join(bad + ([f"fill in {', '.join(missing)}"] if missing else [])))
            continue
        g["offered"] = vals.get("offered", "yes").strip().lower() not in ("no", "n", "false", "0")
        key = by_label.get(label.lower())
        if key and "inner_paper" not in head and (current.get(key) or {}).get("inner_paper", "kraft") != "kraft":
            g["inner_paper"] = current[key]["inner_paper"]          # a sheet downloaded before inner papers existed keeps them
        if not key or key in taken:
            key = _key(label, taken | set(FIXED))
        taken.add(key)
        grades[key] = g
    # the four base grades always exist: unmatched ones take the first new rows, in order
    for fk in FIXED:
        if fk in grades:
            continue
        spare = next((k for k in grades if k not in FIXED), None)
        if spare:
            grades[fk] = grades.pop(spare)
        elif fk in current:
            grades[fk] = current[fk]
    if not grades:
        errors.insert(0, "No grade rows found under the header.")
    return grades, errors


# ---------------------------------------------------------------- routes
def h_sheet(m, body, H):
    H.get_maker(m[0])
    grades = (body or {}).get("grades")
    if not isinstance(grades, dict):
        raise H.ApiError(400, "grades must be an object")
    return {"name": "board-grades.xlsx", "file": base64.b64encode(grades_xlsx(grades)).decode()}


def h_read(m, body, H):
    H.get_maker(m[0])
    body = body or {}
    try:
        data = base64.b64decode(str(body.get("file") or "").split(",")[-1], validate=False)
    except ValueError:
        raise H.ApiError(400, "Couldn't read that file")
    if not data or len(data) > 2 * 1024 * 1024:
        raise H.ApiError(400, "Upload the grades sheet (.xlsx or .csv, under 2 MB)")
    try:
        grades, errors = read_grades(body.get("name") or "", data, body.get("current") or {})
    except (zipfile.BadZipFile, ET.ParseError, KeyError, ValueError, IndexError):
        raise H.ApiError(400, "Couldn't read that sheet. Upload the .xlsx you downloaded, or save it as .csv.")
    return {"grades": grades, "count": len(grades), "errors": errors[:12]}


ROUTES = [
    ("POST", r"/api/makers/([\w-]+)/grades/sheet", h_sheet),
    ("POST", r"/api/makers/([\w-]+)/grades/read", h_read),
]
