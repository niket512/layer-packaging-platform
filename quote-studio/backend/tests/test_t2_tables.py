"""Phase T2 (SONNET_PLAN_UI_REDESIGN v4): Quotation's tables read like its rows: kraft by BF with a bulk change, small tables as label | cell | unit,
operations as one block each with their rates as rows (greyed while "I run this" is off), wastage as rows, bordered rigid/other tables.
Layout only: the editors keep their paths and handlers. Run from quote-studio/backend: QS_QUIET=1 python3 -m unittest discover -s tests -q"""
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


class Editors(unittest.TestCase):
    def test_bf_bulk_changes_the_draft_as_it_is_now(self):
        bf = fn("paperBfEditor")
        self.assertIn("const bulk = d =>", bf)
        self.assertIn("{ ...(get(S.draft, path) || {}) }", bf)        # not the copy taken when the table was drawn (a typed price would be lost)
        self.assertIn("[[-1, '−₹1'], [1, '+₹1']]", bf)
        self.assertIn("gridView() && bfs.length", bf)                   # Quotation and Monthly prices only
        self.assertIn("t[k] != null", bf)                              # an empty BF stays empty
        self.assertIn("save(t)", bf)

    def test_every_editor_still_writes_the_same_paths(self):
        bf = fn("paperBfEditor")
        self.assertIn("setp(S.draft, 'materials.paper_bf_whole', true)", bf)
        self.assertIn("oninput: e => { const t = { ...(get(S.draft, path) || {}) }; t[bf] = numOrNull(e.target.value); save(t);", bf)

    def test_operations_are_blocks_of_rows(self):
        ops = fn("opsRates")
        self.assertIn("const asRows = gridView();", ops)
        self.assertIn("asRows ? rowsGrid(kids, 'opgrid')", ops)
        self.assertIn("querySelectorAll('input, select, button').forEach(i => { i.disabled = true; })", ops)   # greyed while "I run this" is off
        self.assertIn(".filter(Boolean)", ops)                          # no stray null in the list
        self.assertIn("onchange: e => toggle(o, e.target.checked)", ops)

    def test_other_views_keep_the_old_operation_cards(self):
        ops = fn("opsRates")
        self.assertIn("!on && !asRows ?", ops)                           # Factory & capability still explains an operation that is off

    def test_no_stray_null_above_the_slotting_rates(self):
        self.assertIn("const sw = slotSwitch(); if (sw) body.append(sw);", JS)
        self.assertNotIn("body.append(slotSwitch())", JS)

    def test_wastage_is_rows(self):
        w = fn("wastageRows")
        self.assertIn("const asRows = gridView();", w)
        self.assertIn("'field' + (asRows ? ' row' : '')", w)
        self.assertIn("asRows ? rowsGrid(setRows) : el('div', { class: 'formgrid three' }, setRows)", w)

    def test_cutting_run_is_a_row(self):
        self.assertIn("class: 'field cutrun' + (gridView() ? ' row' : '')", JS)

    def test_plain_helpers_unchanged(self):
        self.assertIn("function gradesEditor(path)", JS)
        self.assertIn("function qtySlabs(path, c)", JS)
        self.assertIn("function otherCharges(path)", JS)


class Css(unittest.TestCase):
    def test_tables_in_rows_mode(self):
        for sel in (".formgrid.rows .bfrow", ".formgrid.rows .bfcell", ".formgrid.rows .rtable", ".formgrid.rows .others",
                    ".formgrid.rows .tiers", ".field.row.cutrun", ".opcard.offop .opgrid", ".bfbar .bulk"):
            self.assertIn(sel, CSS, sel)

    def test_phone_widths(self):
        self.assertIn(".formgrid.rows .bfrow { grid-template-columns: minmax(0, 1fr) 100px 68px 36px; }", CSS)


if __name__ == "__main__":
    unittest.main()
