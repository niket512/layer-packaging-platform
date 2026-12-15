"""Phase T3 (SONNET_PLAN_UI_REDESIGN v4): Quotation without the repeats (no Essentials step, "On this page", "What needs attention" strip,
progress strip, intro or lead lines) and one clear save bar ("N cells edited · Publish N changes", or "N needed · Next needed · Fill N more to
publish" before the first publish; no view-switch button). Factory & capability and Monthly prices keep their strips until T4/T5.
Run from quote-studio/backend: QS_QUIET=1 python3 -m unittest discover -s tests -q"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JS = (ROOT / "web" / "maker" / "maker.js").read_text()


def fn(name):
    a = JS.index(f"function {name}(")
    m = re.search(r"\n}\n", JS[a:])
    return JS[a:a + m.end()]


class QuotationIsClean(unittest.TestCase):
    def test_essentials_is_off_in_one_place(self):
        self.assertIn("const QUOTE_ESSENTIALS = false;", JS)
        self.assertIn("if (QUOTE_ESSENTIALS && ess[g]?.length) ordered.unshift({ id: 'ess-' + g", JS)

    def test_rateview_skips_the_repeats_for_quotation_only(self):
        rv = fn("rateView")
        self.assertIn("const sheet = view === 'quote' || view === 'factory';", rv)
        self.assertIn("const [nav, jump] = sheet ? [null, null] : stepNav(R);", rv)
        self.assertIn("sheet ? null : el('p', { class: 'lead' }, lead)].filter(Boolean)", rv)         # append(null) prints "null"
        self.assertIn("if (!sheet) { if (R.ret) wrap.append(attention(R)); else wrap.append(onbBar()); }", rv)
        self.assertIn("tab && !sheet ? el('p', { class: 'muted small tabintro' }", rv)
        self.assertIn("sheet ? null : el('p', { class: 'muted small' }, COMMON_INTRO[view])", rv)
        self.assertIn("...[nav, live].filter(Boolean)", rv)

    def test_monthly_view_has_no_such_strips(self):                 # (Factory & capability joined Quotation in T5)
        self.assertNotIn("attention(R)", fn("monthlyView") + fn("monthlyCard"))

    def test_section_intros_off_in_the_grid_tabs(self):
        self.assertIn("intro && !gridView() ? el('p', { class: 'muted small intro' }, intro) : null", JS)

    def test_no_view_switch_button(self):
        sb = fn("savebar")
        self.assertNotIn("viewswitch", sb)
        self.assertNotIn("Quotation →", sb)
        self.assertNotIn("← Factory & capability", sb)


class SaveBar(unittest.TestCase):
    def test_published_factory_counts_edited_cells(self):
        self.assertIn("function editedCount()", JS)
        self.assertIn("new Set(['materials.rates_updated'])", JS)       # the page's own date stamp is not an edit
        sbs = fn("savebarState")
        self.assertIn("cell${c === 1 ? '' : 's'} edited", sbs)
        self.assertIn("'Published'", sbs)
        pn = fn("publishNodes")
        self.assertIn("`Publish ${partName(part)} (${c} change${c === 1 ? '' : 's'})`", pn)

    def test_new_factory_shows_needed_and_next_needed(self):
        sn = fn("stateNodes")
        self.assertIn("`${here} needed`", sn)                       # 17 Dec: this page's own count
        self.assertIn("onclick: goNextNeeded", sn)
        self.assertIn("Every needed answer is in", sn)
        po = fn("paintOnboarding")
        self.assertIn("document.querySelector('.savebar[data-rate] .state')?.replaceChildren(...stateNodes())", po)
        self.assertIn("`Fill ${mine.length} more to publish ${partName(viewPart())}`", po)

    def test_publish_and_discard_still_do_what_they_did(self):
        sb = fn("savebar")
        self.assertIn("onclick: publish", sb)
        self.assertIn("onclick: discard", sb)
        self.assertIn("'Reset'", sb)
        self.assertIn("first_publish", (ROOT / "web" / "shared" / "api.js").read_text())

    def test_errors_still_show_in_the_bar(self):
        sn = fn("stateNodes")
        self.assertIn("needs' : 's need'} a fix", sn)
        self.assertIn("Go to first →", sn)


class OtherTabsUntouched(unittest.TestCase):
    def test_nav_markup_and_views(self):
        html = (ROOT / "web" / "maker" / "index.html").read_text()
        self.assertIn('<span>Factory &amp; capability</span>', html)
        self.assertIn('<span>Monthly prices</span>', html)
        self.assertIn('<span>Quote requests</span>', html)
        self.assertIn("const VIEWS = ['factory', 'quote', 'monthly', 'test', 'designs', 'inbox'];", JS)


if __name__ == "__main__":
    unittest.main()
