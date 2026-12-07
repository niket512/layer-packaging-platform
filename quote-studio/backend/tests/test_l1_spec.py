"""A spec typed on Box type (founder, 6 Dec 2026): "3 ply corrugated boxes in orange colour (b94508 code) 11 by 11
by 8 in" used to apply ply and size and stop on Box type, dropping the colour. Now a box is picked by rules, the
brand moves to Design, the colour becomes a one-colour print plus a factory note, and sizes echo in inches."""
import os
import unittest

os.environ.setdefault("QS_QUIET", "1")
from test_qa_fix2 import brief, say, eff, data  # noqa: E402
import ask  # noqa: E402

FOUNDER = "3 ply corrugated boxes in orange colour (b94508 code) 11 by 11 by 8 in"


class SpecOnBoxType(unittest.TestCase):
    def test_founder_message(self):
        bid = brief()
        r = say(bid, FOUNDER, "L1")
        e = eff(bid)
        self.assertEqual(e["design"], "0201")
        self.assertEqual(r["go"], {"level": "L2", "focus": None})
        self.assertEqual(e["ply"], 3)
        self.assertEqual([round(x) for x in e["inner_dims"]], [279, 279, 203])
        self.assertEqual(e["print_colours"], 1)
        self.assertEqual(e["coverage"], "full")
        labels = " | ".join(r["labels"])
        self.assertIn("Inside 11 × 11 × 8 in", labels)
        self.assertIn("#B94508", labels)
        self.assertNotIn("279.4", labels)
        self.assertTrue(any("B94508" in (u.get("text") or "") for u in data(bid).get("unmet", [])))

    def test_flat_box_is_a_mailer(self):
        bid = brief()
        r = say(bid, "3 ply box 30x22x5 cm", "L1")
        self.assertEqual(eff(bid)["design"], "0427")
        self.assertEqual(r["go"]["level"], "L2")
        self.assertIn("Inside 30 × 22 × 5 cm", r["labels"])       # in the unit they typed (QA 20)

    def test_mono_carton_is_a_tuck_end(self):
        bid = brief()
        r = say(bid, "mono carton 6x6x15 cm", "L1")
        self.assertEqual(eff(bid)["design"], "TUCK")
        self.assertEqual(r["go"]["level"], "L2")

    def test_named_box_with_size_moves_on(self):
        bid = brief()
        r = say(bid, "mailer box 30x22x5 cm", "L1")
        self.assertEqual(eff(bid)["design"], "0427")
        self.assertEqual(r["go"]["level"], "L2")

    def test_colour_words(self):
        self.assertEqual(ask._colour_of("orange colour (b94508 code)"), ("orange", "#B94508"))
        self.assertEqual(ask._colour_of("plain boxes in navy blue")[0], "navy")
        self.assertEqual(ask._colour_of("print #1a3dbf")[1], "#1A3DBF")
        self.assertEqual(ask._colour_of("candles in glass jars"), (None, None))

    def test_in_is_not_inches(self):
        bid = brief()
        r = say(bid, "plain boxes 20x20x20 cm in navy blue", "L1")
        self.assertNotIn(" in)", " | ".join(r["labels"]))

    def test_product_words_keep_the_product_path(self):
        bid = brief()
        r = say(bid, "candles in glass jars", "L1")
        self.assertEqual(r["go"]["level"], "P")



class NoRigidFieldsWithoutRigid(unittest.TestCase):
    """QA (6 Dec): the AI saved {"closure": "magnet"} for "rigid magnetic box" at Kaveri (no rigid), hiding the
    closest-boxes reply. Rigid-only fields are dropped where rigid isn't made."""
    def test_ai_closure_dropped_at_kaveri(self):
        from test_vision import Stub
        bid = brief("MK-KAVERI")
        with Stub({"set": {"closure": "magnet"}, "unmet": [{"text": "rigid magnetic box", "tag": "rigid box"}]}):
            r = say(bid, "rigid magnetic box", "L1")
        self.assertNotIn("closure", r["applied"])
        self.assertNotEqual(eff(bid).get("closure"), "magnet")


if __name__ == "__main__":
    unittest.main()
