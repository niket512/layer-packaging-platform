"""Phase V3 (SONNET_PLAN_UI_V5): the inputs that were still the old widgets, as sheet tables. Board grades are one table; the kraft shades and their premium
are one table with a Stocked tick; the wrap paper's "priced per" is one select; a size pair is a row; the Factory tick lists are label | chips rows;
carton boards and the papers you stock are bordered with a grey header. Layout only: the same paths and handlers. The page was driven in headless
Chrome (see the phase report). Run from quote-studio/backend: QS_QUIET=1 python3 -m unittest discover -s tests -q"""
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


class Grades(unittest.TestCase):
    def test_one_table_with_two_header_rows_and_fixed_columns(self):
        g = fn("gradesEditor")
        self.assertIn("el('table', { class: 'gtable'", g)                  # 14 Dec: a grade is a row again; a new grade is a new row
        self.assertIn("paperSel(layer, 'o')", g)    # a paper on the top and the inner liner
        self.assertIn("paperSel(layer, 'i')", g)
        self.assertIn("copyGrade", g)
        self.assertIn("'gtablewrap'", g)                                   # scrolls inside its own box on a phone
        self.assertIn("const gradeLines =", g)               # a grade is named by its papers, not "Standard"

    def test_same_edits_same_paths(self):
        g = fn("gradesEditor")
        for needle in ("edit(key, `${layer}_${what}`, numOrNull(e.target.value))", "edit(key, 'offered', e.target.checked)",
                       "const addGrade = () =>", "const remove = key =>", "bsRow(path, key, g, val, plies)"):
            self.assertIn(needle, g, needle)

    def test_each_grade_is_tracked_for_the_edit_dot(self):
        self.assertIn("tbody.grade[data-key=", fn("gradesEditor"))
        self.assertIn(".gtable tbody.edited td.gnm::before", CSS)

    def test_middle_liner_columns_only_when_made(self):
        g = fn("gradesEditor")
        self.assertIn("...mids.map(([layer, title]) => [layer, { layer, title: midTitle(layer, title), legacy: null, mid: true }])", g)


class Shades(unittest.TestCase):
    def test_shades_are_one_table(self):
        fi = fn("fieldInput")
        self.assertIn("unit === 'table:kraft_shades' && gridView()", fi)    # the chips row is not drawn on its own in the sheet tabs
        self.assertNotIn("setp(S.draft, 'materials.kraft_shades', Object.keys(ch).filter(x => cur.has(x)))", fi)      # 16 Dec (FACTORY_FIRST F3): no stock tick in Quotation
        self.assertIn("'bfgrid shades'", fi)
        self.assertIn("'table:shade_extra': ['Shade you stock', 'Extra', 'Unit']", JS)

    def test_the_premium_follows_the_golden_outside_paper(self):      # 16 Dec (FACTORY_FIRST F3): no stock tick in Quotation
        fi = fn("fieldInput")
        self.assertIn("const stocked = Array.isArray(outs) ? SHADE_FACES.filter(k => outs.includes(k))", fi)      # 20 Dec (K1): golden, black, coloured
        self.assertNotIn("'aria-label': `Stock ${(ch[k] || k)} kraft`", fi)


class Others(unittest.TestCase):
    def test_wrap_priced_per_is_a_select(self):
        w = fn("rigidWraps")
        self.assertIn("el('select', { class: 'wunitsel'", w)
        self.assertIn("rigidPut(path, r.k, 'unit', e.target.value); draw();", w)
        self.assertNotIn("class: 'seg wunit'", w)

    def test_size_pair_is_a_row(self):
        fi = fn("fieldInput")
        self.assertIn("rowOK = true;\n    input = el('div', { class: 'pairwrap' }", fi)
        self.assertIn("Enter both sizes. Until then we keep", fi)             # the keep-the-last-value rule is untouched
        self.assertIn(".field.row > .pairwrap", CSS)

    def test_tick_lists_are_label_and_chips_rows(self):
        fi = fn("fieldInput")
        self.assertIn("const chipRow = gridView() && (unit.startsWith('multi:') || unit.startsWith('groups:') || unit === 'combos');", fi)
        self.assertIn("(chipRow ? ' chiprow' : '')", fi)
        self.assertIn(".formgrid.rows > .field.chiprow", CSS)

    def test_carton_boards_and_papers_have_a_grey_header(self):
        self.assertIn(".formgrid.rows .cbrow.head", CSS)
        self.assertIn(".formgrid.rows .psgroup", CSS)

    def test_the_grades_editors_other_grids_get_no_generic_header(self):
        self.assertIn("if (g && TABLE_HEADS[unit] && !g.querySelector(':scope > .sheethead'))", fn("fieldInput"))


if __name__ == "__main__":
    unittest.main()
