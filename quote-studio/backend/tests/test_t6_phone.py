"""Phase T6 (SONNET_PLAN_UI_REDESIGN v4): the phone pass. A rate row is two short lines (label, then cell with its unit), a cutting run's
per-sheet / per-kg switch stacks, a wide table scrolls inside its own box, and the last CSS block wins over the earlier phone rules. CSS only.
The page was swept at 390 px in headless Chrome (see the phase report). Run from quote-studio/backend:
QS_QUIET=1 python3 -m unittest discover -s tests -q"""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CSS = (ROOT / "web" / "maker" / "maker.css").read_text()
HTML = (ROOT / "web" / "maker" / "index.html").read_text()


def phone_block():
    a = CSS.rindex("/* T6: on a phone a rate is two short lines")
    return CSS[a:]


class Phone(unittest.TestCase):
    def test_the_phone_block_is_last(self):
        self.assertTrue(CSS.rstrip().endswith("}"))
        self.assertIn("@media (max-width: 560px)", phone_block())

    def test_row_is_label_then_cell_and_unit(self):
        pb = phone_block()
        self.assertIn(".field.row { grid-template-columns: minmax(0, 1fr) auto; }", pb)
        self.assertIn(".field.row > .lrow { grid-column: 1 / -1;", pb)
        self.assertIn(".field.row .unit em { grid-column: 2;", pb)

    def test_cutting_run_stacks(self):
        pb = phone_block()
        self.assertIn(".field.row.cutrun > .cutbasis { grid-column: 1 / -1;", pb)
        self.assertIn("white-space: nowrap", pb)

    def test_wide_tables_scroll_in_their_own_box(self):
        pb = phone_block()
        self.assertIn(".formgrid.rows .others { overflow-x: auto; }", pb)
        self.assertIn("min-width: 480px", pb)

    def test_short_label_tables_stay_on_one_line(self):
        self.assertIn(".formgrid.rows .bfrow { grid-template-columns: minmax(0, 1fr) 100px 68px 36px; }", CSS)
        self.assertIn(".formgrid.rows .bfcell { grid-template-columns: minmax(0, 1fr) 100px 68px; }", CSS)

    def test_tab_row_and_nav_untouched(self):
        for label in ("Factory &amp; capability", "Quotation", "Monthly prices", "Quote a job", "Quote requests"):
            self.assertIn(f"<span>{label}</span>", HTML)
        self.assertNotIn("--navh: 58px", CSS)                     # no bottom bar (that was U1, reverted)


if __name__ == "__main__":
    unittest.main()
