"""MAKEREADY_EXTRA_COLOUR_MATRIX.md (16 Dec 2026): print set-up = first colour + each extra colour × (colours − 1), per side; a blank
extra rate is the first colour's, so nothing saved moves."""
import copy
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import catalog  # noqa: E402
import pricing  # noqa: E402
import quote_tree  # noqa: E402

JS = (Path(__file__).resolve().parents[2] / "web" / "maker" / "maker.js").read_text()
CORR = {"design": "0427", "material": "corrugated", "inner_dims": [250, 180, 80], "print_method": "offset", "print_colours": 4, "quantity": 1000}
FLEXO = {**CORR, "print_method": "flexo", "print_colours": 3}
CARTON = {"design": "TUCK", "material": "carton", "backing": "card", "inner_dims": [60, 60, 150], "print_method": "offset", "print_colours": 4, "quantity": 1000}
RIGID = {"design": "R-BOOK", "material": "rigid", "inner_dims": [200, 150, 60], "greyboard_mm": 2.0, "wrap": "art", "closure": "magnet",
         "print_method": "offset", "print_colours": 4, "finish": "matte_lam", "quantity": 1000}


def kav():
    return copy.deepcopy(pricing.card_for_form(dict(catalog.DEMO_MAKERS)["MK-KAVERI"]))


def setup(spec, rc, op_word):
    q = pricing.quote(spec, rc)
    assert q["can_make"], q["cannot"]
    r = next(x for x in q["selected"]["routing"] if op_word in x["op"])
    return r, q


class X1Split(unittest.TestCase):
    def test_first_plus_extra(self):
        for spec, word, keys in ((CORR, "Offset print on board", ("offset_makeready", "offset_makeready_extra")),
                                 (FLEXO, "Flexo print", ("flexo_makeready", "flexo_makeready_extra")),
                                 (CARTON, "Offset print", ("offset_makeready", "offset_makeready_extra"))):
            rc = kav()
            rc["printing"].update({keys[0]: 800, keys[1]: 300})
            r, _q = setup(spec, rc, word)
            n = spec["print_colours"]
            self.assertEqual(r["setup_inr"], 800 + (n - 1) * 300, spec)
            self.assertEqual(r["setup_how"], f"₹800 first + {n - 1} × ₹300")

    def test_two_sides_each_pay_their_first(self):
        tot, how = pricing.makeready(800, 300, 4, 2)
        self.assertEqual(tot, 2 * (800 + 3 * 300))
        self.assertEqual(pricing.makeready(800, 300, 1)[0], 800)

    def test_rigid_wrap(self):
        rc = kav()
        rc.setdefault("rigid", {}).setdefault("print", {}).update(offset_makeready=700, offset_makeready_extra=200)
        r, _q = setup(RIGID, rc, "Offset print")
        self.assertEqual(r["setup_inr"], 700 + 3 * 200)
        rc["rigid"]["print"]["offset_makeready_extra"] = None                     # E4: its own first only = per colour at its first
        rc["printing"]["offset_makeready_extra"] = 50
        self.assertEqual(setup(RIGID, rc, "Offset print")[0]["setup_inr"], 4 * 700)


class X2BlankIsToday(unittest.TestCase):
    def test_blank_prices_as_before(self):
        for spec, word, key in ((CORR, "Offset print on board", "offset_makeready"), (FLEXO, "Flexo print", "flexo_makeready"), (CARTON, "Offset print", "offset_makeready")):
            rc = kav()
            r, _q = setup(spec, rc, word)
            self.assertEqual(r["setup_inr"], spec["print_colours"] * pricing.full_rate_card(rc)["printing"][key])
            self.assertIsNone(r.get("setup_how"))

    def test_board_offset_fallbacks(self):
        rc = kav()
        rc["printing"].update(offset_makeready_extra=100)                         # both board rates blank: the offset press's two
        self.assertEqual(setup(CORR, rc, "Offset print on board")[0]["setup_inr"], 400 + 3 * 100)
        rc["printing"].update(board_offset_setup=800)                             # its own first, no own extra: the same as its first
        self.assertEqual(setup(CORR, rc, "Offset print on board")[0]["setup_inr"], 4 * 800)
        rc["printing"].update(board_offset_setup_extra=300)
        self.assertEqual(setup(CORR, rc, "Offset print on board")[0]["setup_inr"], 800 + 3 * 300)


class Working(unittest.TestCase):
    def test_the_step_shows_the_split_and_adds_up(self):
        rc = kav()
        rc["printing"].update(offset_makeready=800, offset_makeready_extra=300)
        r, q = setup(CARTON, rc, "Offset print")
        drc = pricing.with_carton_die(pricing.effective_card(rc), q["spec"])
        steps = {x[0]: x for x in {s["title"]: s for s in pricing.debug_trace(q, q["spec"], drc)}["6 · Cost of each step"]["rows"]}
        self.assertIn("set-up ₹800 first + 3 × ₹300 = ₹1,700", steps["Offset print"][1])


class Page(unittest.TestCase):
    def test_fields_and_table(self):
        fields = {f[0] for s in catalog.RATE_SECTIONS for f in s["fields"]}
        for p in ("printing.offset_makeready_extra", "printing.flexo_makeready_extra", "printing.board_offset_setup_extra"):
            self.assertIn(p, fields)
        paths = {l["path"] for l in quote_tree.leaves(catalog.QUOTE_TREE)}
        self.assertIn("rigid.print.offset_makeready_extra", paths)
        self.assertIn("{ k: 'readyx', title: 'Each extra colour ₹' }", JS)
        self.assertIn("MAKEREADY_EXTRA_COLOUR_MATRIX X2", JS)
        self.assertIn("borrows ? (typeof sharedX === 'number' ? sharedX : sharedF)", JS)      # a blank borrowed rate shows the number it uses


if __name__ == "__main__":
    unittest.main()
