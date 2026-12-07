"""Dies upload: read a factory's list of dies from a .csv or .xlsx file, check every row, and say which rows
can be added (the preview). Standard library only: csv for .csv, zipfile + xml.etree for .xlsx (shared strings
and the first sheet). Used by maker_api's POST /api/makers/<id>/dies/import; never imports server.

Template columns: design code, inside L mm, inside W mm, inside H mm, flute, ups, notes.
A row becomes the same body the single-add form posts ({design, inner_mm, flute, ups, note}); maker_api runs it
through clean_die, so an imported die has exactly the shape pricing.match_die reads.
"""
import base64
import csv
import io
import re
import xml.etree.ElementTree as ET
import zipfile

import designs
import dieline

COLUMNS = ["design code", "inside L mm", "inside W mm", "inside H mm", "flute", "ups", "notes"]
EXAMPLE = [["0427", 250, 180, 80, "E", 2, "Mailer for a skincare client"],
           ["0201", 300, 200, 150, "B", 1, ""]]
MAX_FILE = 2 * 1024 * 1024           # a die list is a few KB; 2 MB is generous
MAX_ROWS = 500
MAX_XML = 20 * 1024 * 1024           # uncompressed size cap per xlsx part (zip bomb guard)
DIM_MIN, DIM_MAX, UPS_MAX = 5, 1500, 48
XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


class DieFileError(ValueError):
    """A file we cannot read at all (wrong type, broken, too big). The message is shown to the factory."""


# ---------------------------------------------------------------- template

def template_csv():
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\r\n")
    w.writerow(COLUMNS)
    w.writerows(EXAMPLE)
    return out.getvalue()


def _col(i):
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def _esc(v):
    return (str(v).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))


def template_xlsx():
    """A one-sheet workbook with the header and two example rows. Text cells are inline strings (design codes
    stay text, so 0427 keeps its zero); sizes and ups are numbers."""
    rows = []
    for r, vals in enumerate([COLUMNS] + EXAMPLE, start=1):
        cells = []
        for c, v in enumerate(vals):
            ref = f"{_col(c)}{r}"
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                cells.append(f'<c r="{ref}"><v>{v}</v></c>')
            else:
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{_esc(v)}</t></is></c>')
        rows.append(f'<row r="{r}">{"".join(cells)}</row>')
    sheet = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             f'<worksheet xmlns="{NS["m"]}"><cols><col min="1" max="1" width="14" customWidth="1"/>'
             '<col min="2" max="4" width="13" customWidth="1"/><col min="5" max="6" width="8" customWidth="1"/>'
             '<col min="7" max="7" width="36" customWidth="1"/></cols>'
             f'<sheetData>{"".join(rows)}</sheetData></worksheet>')
    parts = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
        'officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<workbook xmlns="{NS["m"]}" xmlns:r="{REL_NS}"><sheets>'
        '<sheet name="Dies" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
        'worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
        "xl/worksheets/sheet1.xml": sheet,
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in parts.items():
            z.writestr(name, text)
    return buf.getvalue()


def template(kind):
    """{name, data_url} for the download link."""
    if kind == "csv":
        raw, mime, ext = ("﻿" + template_csv()).encode("utf-8"), "text/csv", "csv"
    else:
        raw, mime, ext = template_xlsx(), XLSX_MIME, "xlsx"
    return {"name": f"dies-template.{ext}", "data_url": f"data:{mime};base64," + base64.b64encode(raw).decode()}


# ---------------------------------------------------------------- reading the file into a table of strings

def decode_upload(f):
    """{name, data_url} → (name, raw bytes). Any mime type is accepted; the content decides."""
    if not isinstance(f, dict):
        raise DieFileError("Upload a .xlsx or .csv file")
    m = re.match(r"data:([^;,]*)(?:;[^,]*)?;base64,(.*)$", str(f.get("data_url") or ""), re.S)
    if not m:
        raise DieFileError("Upload a .xlsx or .csv file")
    if len(m.group(2)) > MAX_FILE * 4 // 3 + 8:
        raise DieFileError("The file is larger than 2 MB")
    try:
        raw = base64.b64decode(re.sub(r"\s", "", m.group(2)), validate=True)
    except (ValueError, base64.binascii.Error):
        raise DieFileError("The file data is not valid")
    return str(f.get("name") or ""), raw


def read_table(name, raw):
    """Rows of cell strings from a .csv or .xlsx file (by content: a zip is xlsx, anything else is text)."""
    if len(raw) > MAX_FILE:
        raise DieFileError("The file is larger than 2 MB")
    if raw.startswith(b"PK\x03\x04"):
        return read_xlsx(raw)
    if raw.startswith(b"\xd0\xcf\x11\xe0") or name.lower().endswith(".xls"):
        raise DieFileError("This is an old .xls file. Save it as .xlsx or .csv and upload again")
    ext = name.lower().rsplit(".", 1)[-1] if "." in name else ""
    if b"\x00" in raw[:4096] or raw.startswith((b"%PDF", b"\x89PNG", b"\xff\xd8")) or \
            ext not in ("", "csv", "txt", "tsv"):
        raise DieFileError("Upload a .xlsx or .csv file")
    return read_csv(raw)


def read_csv(raw):
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    return [[c.strip() for c in row] for row in csv.reader(io.StringIO(text), dialect)]


def _part(z, name):
    try:
        info = z.getinfo(name)
    except KeyError:
        return None
    if info.file_size > MAX_XML:
        raise DieFileError("The spreadsheet is too large")
    return z.read(name)


def _first_sheet(z):
    """Path of the workbook's first sheet (workbook.xml + its rels), else xl/worksheets/sheet1.xml."""
    try:
        wb = ET.fromstring(_part(z, "xl/workbook.xml") or b"")
        rels = ET.fromstring(_part(z, "xl/_rels/workbook.xml.rels") or b"")
        sheet = wb.find("m:sheets/m:sheet", NS)
        rid = sheet.get(f"{{{REL_NS}}}id")
        for rel in rels:
            if rel.get("Id") == rid:
                t = rel.get("Target", "").lstrip("/")
                return t if t.startswith("xl/") else "xl/" + t
    except (ET.ParseError, AttributeError):
        pass
    return "xl/worksheets/sheet1.xml"


def _ref_col(ref):
    letters = re.match(r"[A-Z]+", ref or "")
    if not letters:
        return None
    n = 0
    for ch in letters.group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def _num_text(v):
    """'250' stays, '250.0' → '250', '2.5E2' → '250'; anything else unchanged."""
    try:
        x = float(v)
    except (TypeError, ValueError):
        return v
    return str(int(x)) if x == int(x) else repr(x)


def read_xlsx(raw):
    try:
        z = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile:
        raise DieFileError("The .xlsx file is damaged. Save it again and upload")
    with z:
        shared = []
        ss = _part(z, "xl/sharedStrings.xml")
        try:
            if ss:
                for si in ET.fromstring(ss).findall("m:si", NS):
                    shared.append("".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t")))
            sheet = _part(z, _first_sheet(z)) or _part(z, "xl/worksheets/sheet1.xml")
            if sheet is None:
                raise DieFileError("No sheet found in the .xlsx file")
            root = ET.fromstring(sheet)
        except ET.ParseError:
            raise DieFileError("The .xlsx file is damaged. Save it again and upload")
    rows = []
    for row in root.iter(f"{{{NS['m']}}}row"):
        cells = {}
        nxt = 0
        for c in row.findall("m:c", NS):
            i = _ref_col(c.get("r"))
            i = nxt if i is None else i
            nxt = i + 1
            t = c.get("t")
            v = c.find("m:v", NS)
            if t == "inlineStr":
                val = "".join(x.text or "" for x in c.iter(f"{{{NS['m']}}}t"))
            elif v is None:
                val = ""
            elif t == "s":
                try:
                    val = shared[int(v.text)]
                except (TypeError, ValueError, IndexError):
                    val = ""
            elif t in ("str", "e", "b"):
                val = v.text or ""
            else:
                val = _num_text(v.text or "")
            if i < 64:
                cells[i] = str(val).strip()
        r = row.get("r")
        if r and r.isdigit():                       # keep blank rows in place so row numbers match Excel
            while len(rows) < int(r) - 1:
                rows.append([])
        rows.append([cells.get(i, "") for i in range(max(cells) + 1)] if cells else [])
        if len(rows) > MAX_ROWS + 50:
            break
    return rows


# ---------------------------------------------------------------- rows → die bodies, with plain errors

FIELDS = ("design", "L", "W", "H", "flute", "ups", "note")


def _field(header):
    h = re.sub(r"[^a-z]+", " ", str(header).lower()).split()
    if not h:
        return None
    if "design" in h or "code" in h or "style" in h or "fefco" in h:
        return "design"
    if "flute" in h:
        return "flute"
    if "ups" in h or h == ["up"]:
        return "ups"
    if "note" in h or "notes" in h or "remarks" in h or "remark" in h:
        return "note"
    for key, words in (("L", ("l", "length", "len")), ("W", ("w", "width", "breadth", "b")),
                       ("H", ("h", "height", "depth", "ht"))):
        if any(x in h for x in words):
            return key
    if "size" in h or "dimensions" in h or "lxwxh" in "".join(h):
        return "size"
    return None


def _columns(table):
    """(index of the first data row, {field: column}) from the header row, or the template order."""
    for i, row in enumerate(table[:10]):
        cols = {}
        for j, cell in enumerate(row):
            f = _field(cell)
            if f and f not in cols:
                cols[f] = j
        if "design" in cols and len(cols) >= 2:
            return i + 1, cols
    return 0, dict(zip(FIELDS, range(7)))


def design_code(v):
    """A typed design code ('0427', '427' after Excel drops the zero, '0427.1', 'FEFCO 0201', 'tuck end') →
    a catalogue code, or None."""
    t = re.sub(r"(?i)fefco", "", str(v or "")).strip()
    if not t:
        return None
    if re.fullmatch(r"\d{1,4}(\.\d+)?", t):
        whole, _, frac = t.partition(".")
        code = whole.zfill(4) + ("." + frac if frac and frac.strip("0") else "")
        if designs.get(code):
            return code
    hit = designs.get(t) or designs.get(t.upper())
    return hit["code"] if hit else designs.lookup(t)


def _number(v):
    t = str(v or "").strip().lower().replace(",", "")
    t = re.sub(r"\s*mm$", "", t)
    try:
        return float(t)
    except ValueError:
        return None


def parse_rows(table):
    """[{row, design, design_name, inner_mm, flute, ups, note, errors}] for every non-blank data row.
    row is the line number in the file (1 = the header in the template)."""
    start, cols = _columns(table)
    out = []
    for i, cells in enumerate(table[start:], start=start + 1):
        get = lambda f: cells[cols[f]].strip() if f in cols and cols[f] < len(cells) else ""  # noqa: E731
        if not any(str(c).strip() for c in cells):
            continue
        if len(out) >= MAX_ROWS:
            out.append({"row": i, "errors": [f"Only the first {MAX_ROWS} dies are read. Split the file"],
                        "design": None, "inner_mm": None, "flute": None, "ups": None, "note": ""})
            break
        errs = []
        raw_design = get("design")
        code = design_code(raw_design)
        if not raw_design:
            errs.append("Design code is missing")
        elif not code:
            errs.append(f"Unknown design code “{raw_design[:20]}”")
        L, W, Hh = get("L"), get("W"), get("H")
        if not (L or W or Hh) and get("size"):
            parts = re.split(r"\s*[x×*]\s*", get("size").lower().replace("mm", "").strip())
            L, W, Hh = (parts + ["", "", ""])[:3]
        dims = []
        for name, v in (("L", L), ("W", W), ("H", Hh)):
            x = _number(v)
            if v == "":
                errs.append(f"Inside {name} is missing")
            elif x is None:
                errs.append(f"Inside {name} “{v[:12]}” is not a number")
            elif not DIM_MIN <= x <= DIM_MAX:
                errs.append(f"Inside {name} must be {DIM_MIN} to {DIM_MAX} mm")
            dims.append(round(x, 1) if x is not None else None)
        fl = re.sub(r"(?i)\s*-?\s*flute$", "", get("flute")).strip().upper() or None
        if fl and (fl not in dieline.CALIPER or fl == "NONE"):
            errs.append(f"Unknown flute “{fl[:8]}”")
        u = get("ups")
        ups = 1 if u == "" else _number(u)
        if ups is None or ups != int(ups) or not 1 <= ups <= UPS_MAX:
            errs.append(f"Ups must be a whole number from 1 to {UPS_MAX}")
            ups = None
        d = designs.get(code) if code else None
        out.append({"row": i, "design": code, "design_name": d["name"] if d else None,
                    "inner_mm": dims if None not in dims else None, "flute": fl,
                    "ups": int(ups) if ups is not None else None,
                    "note": re.sub(r"\s+", " ", get("note")).strip()[:300], "errors": errs})
    return out


# ---------------------------------------------------------------- duplicates

def die_key(d):
    """Two dies are the same die when design, flute and inside size (whole mm, L and W in either order) match."""
    try:
        dims = [round(float(x)) for x in d["inner_mm"]][:3]
    except (KeyError, TypeError, ValueError):
        return None
    if len(dims) != 3:
        return None
    return (str(d.get("design")), tuple(sorted(dims[:2])), dims[2], str(d.get("flute") or "").upper())


def mark_duplicates(rows, existing):
    """Sets row['duplicate'] to the id of a die already held, or 'row N' for an earlier row in the same file."""
    held = {}
    for d in existing or []:
        if isinstance(d, dict):
            k = die_key(d)
            if k and k not in held:
                held[k] = d.get("id") or "a die you hold"
    seen = {}
    for r in rows:
        r["duplicate"] = None
        if r["errors"]:
            continue
        k = die_key(r)
        if k in held:
            r["duplicate"] = held[k]
        elif k in seen:
            r["duplicate"] = f"row {seen[k]}"
        else:
            seen[k] = r["row"]
    return rows


def preview(f, existing):
    """{name, rows, ready, errors, duplicates} for an uploaded {name, data_url}. Raises DieFileError."""
    name, raw = decode_upload(f)
    rows = mark_duplicates(parse_rows(read_table(name, raw)), existing)
    if not rows:
        raise DieFileError("No dies found in the file. Use the template's columns")
    return {"name": re.split(r"[\\/]", name)[-1][:120], "rows": rows,
            "ready": sum(1 for r in rows if not r["errors"] and not r["duplicate"]),
            "errors": sum(1 for r in rows if r["errors"]),
            "duplicates": sum(1 for r in rows if r["duplicate"])}
