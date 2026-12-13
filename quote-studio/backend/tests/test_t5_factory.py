"""Phase T5 (SONNET_PLAN_UI_REDESIGN v4): Factory & capability takes its answers as the same grid rows, with no "On this page", attention strip,
progress strip, intro lines or lead; a required profile answer that is still empty is an amber "Needed" cell; the designs pickers and chips are
unchanged; the same save bar. Run from quote-studio/backend: QS_QUIET=1 python3 -m unittest discover -s tests -q"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JS = (ROOT / "web" / "maker" / "maker.js").read_text()


def fn(name):
    a = JS.index(f"function {name}(")
    m = re.search(r"\n}\n", JS[a:])
    return JS[a:a + m.end()]


class Factory(unittest.TestCase):
    def test_factory_is_a_grid_view(self):
        self.assertIn("const gridView = () => S.view === 'quote' || S.view === 'monthly' || S.view === 'factory';", JS)
        self.assertIn("class: 'formgrid' + (gridView() ? ' rows' : '')", JS)

    def test_no_strips_or_intros_on_factory(self):
        rv = fn("rateView")
        self.assertIn("const sheet = view === 'quote' || view === 'factory';", rv)
        self.assertIn("el('div', { class: 'bandhead' }, el('h2', { id: 'bh-top' }, 'Your factory'))", rv)
        self.assertNotIn("Who you are, and the box types you make.", JS)
        self.assertIn("view === 'quote' ? madeLine() : sheet ? null :", rv)
        self.assertNotIn("What you make, for whom, and how. Set it once", JS)

    def test_required_empty_profile_answer_is_a_needed_cell(self):
        fi = fn("fieldInput")
        self.assertIn("const reqEmpty = !unconf && gridView() && path.startsWith('profile.') && missing().some(([p]) => p === path);", fi)
        self.assertIn("(unconf && st === 'needed') || reqEmpty", fi)
        self.assertIn("node.classList.remove('start-needed')", fi)          # typing an answer clears it

    def test_chips_and_pickers_unchanged(self):
        fi = fn("fieldInput")
        self.assertIn("unit.startsWith('multi:')", fi)
        self.assertIn("unit.startsWith('groups:')", fi)
        self.assertIn("unit === 'mm×mm'", fi)                              # the size pairs stay as they were
        self.assertIn("function designsView()", JS)
        self.assertIn("function designsBlock(", JS)

    def test_nav_markup_unchanged(self):
        html = (ROOT / "web" / "maker" / "index.html").read_text()
        for label in ("Factory &amp; capability", "Quotation", "Monthly prices", "Quote a job", "Quote requests"):
            self.assertIn(f"<span>{label}</span>", html)


if __name__ == "__main__":
    unittest.main()
