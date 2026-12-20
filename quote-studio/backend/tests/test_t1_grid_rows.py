"""Phase T1 (SONNET_PLAN_UI_REDESIGN v4): a plain rate in the Quotation tab is one grid row (label | cell | unit); the help line moves behind the
label's ⓘ; a cell shows edited (yellow), needed (amber) or typical; Enter moves to the next cell and a pasted column fills down. The page was
driven in headless Chrome (see the phase report); here the wiring is checked. Run from quote-studio/backend: QS_QUIET=1 python3 -m unittest discover -s tests -q"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JS = (ROOT / "web" / "maker" / "maker.js").read_text()
CSS = (ROOT / "web" / "maker" / "maker.css").read_text()
HTML = (ROOT / "web" / "maker" / "index.html").read_text()


def field_input():
    a = JS.index("function fieldInput(")
    return JS[a:JS.index("// Q4: \"By quantity\" under a run rate", a)]


class Rows(unittest.TestCase):
    def test_only_plain_inputs_become_rows(self):
        fi = field_input()
        marked = re.findall(r"\} else (?:if \(([^\n]*?)\) )?\{[^\n]*\n\s+rowOK = true;", fi)
        got = " | ".join(marked)
        for kind in ("backing_tick:", "extra_tick:", "'bool'", "SELECTS.includes(unit)", "'press_units'", "'colours'", "'sizes_in'", "'yes_no'", "'spot_uv_unit'"):
            self.assertIn(kind, got, kind)
        self.assertEqual(len(marked), 11)                           # those eight (15 Dec: the Yes / No pair), free text, the plain number; 20 Dec: spot UV unit
        for no in ("multi:", "groups:", "mm×mm", "table:", "calibration", "combos", "'date'"):
            self.assertNotIn(no, got, f"{no} must stay as it was")

    def test_the_three_rate_tabs_use_rows(self):                 # (T4 added Monthly prices, T5 Factory)
        fi = field_input()
        self.assertIn("const asRow = rowOK && gridView();", fi)
        self.assertIn("const gridView = () => S.view === 'quote' || S.view === 'monthly' || S.view === 'factory';", JS)
        self.assertIn("(gridView() ? rowsGrid(fields(sec.fields))", JS)          # (V2: rowsGrid builds 'formgrid rows' with its header)

    def test_help_moves_behind_the_info_button(self):
        fi = field_input()
        self.assertIn("const foldHelp = gridView() && !!help && !warnHelp;", fi)         # (T4: tables too; a warning about the typed value stays)
        self.assertIn("if (foldHelp && !INFO[infoKey(path)]) INFO[path] = { key: path, label, text: help };", fi)
        self.assertIn("help && !foldHelp ? el('div', { class: 'help' }, help) : null", fi)

    def test_cell_states(self):
        fi = field_input()
        self.assertIn("node.classList.toggle('edited'", fi)
        self.assertIn("get(S.server?.data, path)", fi)
        self.assertIn("(!unconf || isConfirmed(path))", fi)         # a still-unanswered cell is not "edited"
        self.assertIn("box.placeholder = `your ", fi)               # needed: "your ₹/kg"
        self.assertIn("start-needed", fi)
        self.assertNotIn("typtag", fi)                              # V1: no TYPICAL tag; the grey placeholder says it

    def test_edited_listener_runs_after_the_confirm_listeners(self):
        fi = field_input()
        self.assertLess(fi.index("if (unconf) {  "), fi.index("if (asRow) {  "))

    def test_keys(self):
        self.assertIn("e.key !== 'Enter'", JS)
        self.assertIn("e.shiftKey ? -1 : 1", JS)
        self.assertIn("document.addEventListener('paste'", JS)

    def test_saved_values_use_the_same_handlers(self):
        fi = field_input()                                          # the layout changed, not what an input does
        self.assertIn("oninput: e => change(numOrNull(e.target.value))", fi)
        self.assertIn("onchange: e => change(e.target.value, true)", fi)

    def test_css_and_font(self):
        for sel in (".formgrid.rows", ".field.row"):
            self.assertIn(sel, CSS, sel)
        self.assertIn("Red+Hat+Mono", HTML)

    def test_nav_and_other_views_untouched(self):
        self.assertIn('<button data-view="monthly" hidden>', HTML)
        self.assertIn('<span>Factory &amp; capability</span>', HTML)
        self.assertIn('class="side-note"', HTML)


if __name__ == "__main__":
    unittest.main()
