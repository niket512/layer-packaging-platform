"""Phase V2 (SONNET_PLAN_UI_V5): grey headings. A column header row (lighter grey, small capitals) over each run of plain rows and inside the small
tables; a grey title band over each table. Layout only: the labels (and so the info-button keys) are unchanged. Run from quote-studio/backend:
QS_QUIET=1 python3 -m unittest discover -s tests -q"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JS = (ROOT / "web" / "maker" / "maker.js").read_text()
CSS = (ROOT / "web" / "maker" / "maker.css").read_text()


def fn(name):
    a = JS.index(f"function {name}(")
    m = re.search(r"\n}\n", JS[a:])
    return JS[a:a + m.end()]


class Headers(unittest.TestCase):
    def test_helper_and_tokens(self):
        self.assertIn("const sheetHeadRow = (cols, cls = '') =>", JS)
        self.assertIn("--sheet-title: #ECEEF2; --sheet-head: #F6F7F4;", CSS)

    def test_one_header_per_run_of_rows_right_above_the_first_row(self):
        rg = fn("rowsGrid")
        self.assertIn("first?.before(sheetHeadRow(rowsHeadCols(), ", rg)              # 16 Dec: a choice row counts as a row; never above a table with its own header
        self.assertIn("c.matches('.field.row, .field.chiprow')", rg)
        self.assertIn("'Answer'", JS)                                   # Factory & capability says Answer, the rate tabs say Rate
        self.assertIn("'Item', S.view === 'factory' ? 'Answer' : 'Rate', 'Unit'", JS)

    def test_every_rows_grid_is_built_by_it(self):
        self.assertNotIn("el('div', { class: 'formgrid rows' }", JS)
        self.assertNotIn("class: 'formgrid' + (gridView() ? ' rows' : '')", JS)
        for fnname, needle in (("secBody", "rowsGrid(fields(sec.fields))"), ("monthlyCard", "rowsGrid(list.map"), ("wastageRows", "rowsGrid(setRows)"),
                               ("opsRates", "rowsGrid(kids, 'opgrid')")):
            self.assertIn(needle, fn(fnname), fnname)

    def test_small_tables_get_their_own_headers(self):
        fi = fn("fieldInput")
        self.assertIn("g.prepend(sheetHeadRow(TABLE_HEADS[unit]))", fi)           # (V3: only the named small tables; the grades editor holds other grids)
        self.assertIn("sheetTable ? ' sheettable' : ''", fi)
        self.assertIn("sheetHeadRow(['Grade', 'Price', 'Unit', ''], 'bfhead')", fn("paperBfEditor"))
        for unit in ("table:white_top_bf", "table:gsm_extra", "table:shade_extra", "table:caliper", "table:rigid_bands", "table:rigid_minutes"):
            self.assertIn(f"'{unit}':", JS, unit)

    def test_title_band_and_older_headers_share_the_grey(self):
        for sel in (".formgrid.rows > .field.sheettable > .lrow", ".formgrid.rows .rtable .rrow.head", ".formgrid.rows .others .orow.head"):
            self.assertIn(sel, CSS, sel)
        self.assertIn("background: var(--sheet-title)", CSS)

    def test_phone_hides_the_row_header_but_keeps_the_table_ones(self):
        self.assertIn(".sheethead { display: none; }", CSS)
        self.assertIn(".formgrid.rows .bfrows > .sheethead, .formgrid.rows .bfgrid > .sheethead { display: grid;", CSS)


if __name__ == "__main__":
    unittest.main()
