"""Phase T4 (SONNET_PLAN_UI_REDESIGN v4): Monthly prices takes its mill prices as the same grid rows as Quotation, says "Last changed" once in the
heading, has no badge or intro line, shows what the new prices do to the quotes (the new price and the change, no old price), and uses the standard
save bar ("N cells edited · Publish N changes"). Same inputs, same saved data. Run from quote-studio/backend:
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


class Monthly(unittest.TestCase):
    def test_rows_mode_covers_quotation_and_monthly(self):
        self.assertIn("const gridView = () => S.view === 'quote' || S.view === 'monthly' || S.view === 'factory';", JS)
        self.assertIn("const asRow = rowOK && gridView();", JS)
        self.assertIn("const bulkBar = gridView() && bfs.length", JS)

    def test_view_has_no_badge_intro_or_own_publish_row(self):
        mv, mc = fn("monthlyView"), fn("monthlyCard")
        self.assertNotIn("Update when mill prices move", mv + mc)
        self.assertNotIn("Your mill prices. Change what moved", mv + mc)
        self.assertNotIn("mfoot", mv + mc)
        self.assertNotIn("monthlyFoot", JS)
        self.assertNotIn("Publish new prices", JS)
        self.assertIn("savebar('monthly')", mv)
        self.assertIn("`Last changed ${last}`", mv)

    def test_rows_and_same_fields(self):
        mc = fn("monthlyCard")
        self.assertIn("el('div', { class: 'formgrid rows' }, list.map(m => {", mc)
        self.assertIn("fieldInput(...m.f)", mc)                         # the same fields, from the same list (S.cat.monthly)
        self.assertIn("monthlyEffectSoon", mc)

    def test_effect_shows_new_price_and_change_only(self):
        ef = fn("monthlyEffect")
        self.assertNotIn("' → '", ef)
        self.assertIn("deltaText(d)", ef)
        self.assertIn("pricePublished(smp, qty)", ef)                   # the change is still measured against what is published

    def test_updated_date_is_said_once(self):
        self.assertIn("upd && S.view !== 'monthly' ?", JS)

    def test_save_bar_for_monthly(self):
        sb = fn("savebar")
        self.assertIn("(view === 'monthly' ? ' monthly' : '')", sb)
        self.assertIn(".savebar.monthly .pricebar { display: none; }", CSS)

    def test_other_tabs_unchanged(self):
        self.assertIn("function monthlyOn()", JS)
        self.assertIn("monthlyPaths()", JS)


if __name__ == "__main__":
    unittest.main()
