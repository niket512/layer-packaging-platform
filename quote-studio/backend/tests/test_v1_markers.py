"""Phase V1 (SONNET_PLAN_UI_V5): no coloured cells. A needed answer has a * after its label; a changed, unpublished row has a dot before its label;
a typical rate is only the grey placeholder. Layout/markup only: the same classes (start-needed, edited) are still set, so counts and "Next needed"
work as before. Run from quote-studio/backend: QS_QUIET=1 python3 -m unittest discover -s tests -q"""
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


class Needed(unittest.TestCase):
    def test_star_after_the_label_not_a_pill(self):
        fi = fn("fieldInput")
        self.assertIn("class: 'req', 'aria-label': 'needed'", fi)
        self.assertIn("(head.querySelector('label') || head).append(needTag)", fi)
        self.assertNotIn("needtag", fi)
        self.assertNotIn("'Needed')", fi)

    def test_classes_the_counts_use_are_kept(self):
        fi = fn("fieldInput")
        self.assertIn("node.classList.add('start-needed')", fi)
        self.assertIn("node.classList.remove('start-needed')", fi)
        self.assertIn("needTag?.remove()", fi)                          # answering clears the star
        self.assertIn("const reqEmpty", fi)                              # an empty required profile answer gets one too

    def test_no_amber_or_yellow_cells_left(self):
        # (the "2 needed" count badge on a section head is not a cell, so its colour is not listed)
        for needle in ("#FEF9C3", "#FFFBF2", "#E8A33D", "#d98a00", ".needtag", ".typtag"):
            self.assertNotIn(needle, CSS, needle)
        self.assertIn(".req {", CSS)


class Typical(unittest.TestCase):
    def test_no_typical_tag_anywhere(self):
        self.assertNotIn("typtag", JS)
        self.assertIn("`Typical ${d}`", JS)                              # the grey placeholder stays
        self.assertIn("function looksRight", JS)                         # and so does "Looks right" (V4 limits it to the first setup)


class Edited(unittest.TestCase):
    def test_dot_not_fill(self):
        self.assertIn(".field.row.edited::before", CSS)
        self.assertIn(".bfrow.edited::before", CSS)
        self.assertIn("border-radius: 50%; background: var(--ask)", CSS)  # the same amber as a step head's unpublished dot
        self.assertIn("node.classList.toggle('edited'", fn("fieldInput"))

    def test_table_rows_are_tracked_by_their_keys_in_the_card(self):
        self.assertGreaterEqual(JS.count("'data-rk'"), 10)
        self.assertIn("function paintRowEdits(", JS)
        self.assertIn("paintRowEdits(v);", JS)                           # after a render
        self.assertIn("paintRowEdits(host);", JS)                        # after the tables that redraw themselves
        self.assertIn("getArr(S.server?.data, k)", JS)

    def test_a_new_factorys_empty_cell_is_not_an_edit(self):
        self.assertIn("if (!everPublished() && blankVal(now)) return false;", JS)

    def test_a_new_factorys_empty_bf_price_is_not_an_error(self):
        bf = fn("paperBfEditor")
        self.assertIn("A BF left blank is not used until you price it.", bf)        # 20 Dec (user; said once): never an error, before or after the first publish
        self.assertNotIn("v == null && flag", bf)


if __name__ == "__main__":
    unittest.main()
