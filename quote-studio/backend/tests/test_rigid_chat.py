"""Rigid chat and photo routing, the gaps left after test_rigid_brand.py: every rigid word ("magnet box",
"shoulder neck box", "luxury box" ...) routes to material rigid + its R-* design at Ivory, and to "doesn't make rigid
boxes" + up to 3 closest boxes at Lakeview with no family or material set; the AI's stored replies can't set a rigid
family, design or material where rigid isn't made; a photo of a rigid drawer / neck box keeps that shape. No live AI."""
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""
os.environ.setdefault("QS_QUIET", "1")

import ask  # noqa: E402
import designs  # noqa: E402
import server  # noqa: E402
import vision  # noqa: E402
from test_engine import fresh_db  # noqa: E402
from test_rigid_brand import data, eff, new, say  # noqa: E402

H = server.H

AT_IVORY = {"rigid box": "R-LID", "magnetic box": "R-BOOK", "magnet box": "R-BOOK", "book box": "R-BOOK",
            "hamper box": "R-LIDF", "rigid drawer box": "R-DRAW", "shoulder neck box": "R-NECK",
            "rigid magnetic box": "R-BOOK"}
OPEN_FAMILY = ("rigid", "luxury box")               # no one design: the Rigid box family opens (L2)
NO_RIGID = ("rigid", "rigid box", "magnetic box", "magnet box", "luxury box", "rigid drawer box",
             "shoulder neck box", "rigid magnetic box")


class Words(unittest.TestCase):
    def setUp(self):
        fresh_db()

    def test_each_word_routes_to_its_rigid_design_at_ivory_and_kaveri(self):
        for (w, code), mk in [(x, m) for x in AT_IVORY.items() for m in ("MK-IVORY", "MK-KAVERI")]:   # Kaveri: demo 7
            with self.subTest(w=w, maker=mk):
                bid = new(mk)
                say(bid, w)
                e = eff(bid)
                self.assertEqual((e["design"], e.get("material"), e.get("family")), (code, "rigid", designs.get(code)["family"]))

    def test_generic_words_open_the_rigid_family_at_ivory(self):
        for w in OPEN_FAMILY:
            with self.subTest(w=w):
                bid = new("MK-IVORY")
                r = say(bid, w)
                self.assertEqual(r["go"], {"level": "L2", "focus": None})
                self.assertEqual((eff(bid)["family"], eff(bid)["material"]), ("rigid", "rigid"))

    def test_each_word_is_not_made_with_closest_boxes_where_rigid_isnt_made(self):
        for w in NO_RIGID:
            with self.subTest(w=w):
                bid = new("MK-LAKEVIEW")
                r = say(bid, w)
                self.assertTrue(r["reply"].startswith("Lakeview Packaging doesn't make rigid boxes."), r["reply"])
                self.assertFalse(r["applied"])
                self.assertTrue(1 <= len(r["suggestions"]) <= 3)
                self.assertTrue(all(not s["set"]["design"].startswith("R-") for s in r["suggestions"]))
                f = data(bid).get("fields") or {}
                self.assertNotIn("family", f)
                self.assertNotIn("material", f)
                self.assertNotIn("design", f)


class StoredAI(unittest.TestCase):
    """The AI's reply (stored, not live) at Lakeview (no rigid): whatever it names, no rigid family, design or material lands."""
    def setUp(self):
        fresh_db()

    def _with(self, maker, text, reply):
        bid = new(maker)
        with mock.patch.object(H.llm, "available", return_value=True), \
                mock.patch.object(ask, "_llm", return_value=(reply, "stored")):
            r = say(bid, text)
        return bid, r

    def test_no_rigid_factory_rigid_magnetic_box(self):
        replies = [
            {"matches": [{"id": "family:rigid", "confidence": 0.9}], "set": {"family": "rigid"},
             "unmet": [{"text": "rigid magnetic box", "tag": "rigid box"}], "go": "L2", "reply": "Rigid box it is."},
            {"matches": [{"id": "design:R-BOOK", "confidence": 0.95}], "set": {"material": "rigid"},
             "unmet": [], "go": None, "reply": "Magnetic book box."},
            {"matches": [{"id": "material:rigid", "confidence": 0.9}], "set": {},
             "unmet": [{"text": "magnet box", "tag": "magnetic box"}], "go": None, "reply": ""},
        ]
        for raw in replies:
            with self.subTest(raw=raw["matches"]):
                bid, r = self._with("MK-LAKEVIEW", "rigid magnetic box", raw)
                f = data(bid).get("fields") or {}
                self.assertNotIn("family", f)
                self.assertNotIn("material", f)
                self.assertNotIn("design", f)
                self.assertEqual(r["reply"], "Lakeview Packaging doesn't make rigid boxes.")
                self.assertTrue(r["suggestions"])

    def test_ivory_ai_reply_still_routes(self):
        raw = {"matches": [{"id": "design:R-BOOK", "confidence": 0.95}], "set": {}, "unmet": [], "go": None,
               "reply": "Magnetic book box."}
        bid, r = self._with("MK-IVORY", "a premium flap box that snaps shut", raw)
        self.assertEqual((eff(bid)["design"], eff(bid)["material"]), ("R-BOOK", "rigid"))


class Photo(unittest.TestCase):
    ALLOWED = ["0300", "0509", "R-LID", "R-BOOK", "R-LIDF", "R-DRAW", "R-NECK"]

    def test_shape_rigid_default_and_what_was_read(self):
        box = vision._clean_box({"shape": "rigid", "build": "rigid"}, vision._not_made_names())
        out = vision.rigid_box(box, self.ALLOWED)
        self.assertEqual(out["cands"][:3], ["R-BOOK", "R-LID", "R-LIDF"])
        self.assertEqual(out["material"], "rigid")
        self.assertNotIn("rigid box", out["not_made"])
        box = vision._clean_box({"shape": "rigid", "shape2": "drawer", "build": "rigid"}, vision._not_made_names())
        self.assertEqual(vision.rigid_box(box, self.ALLOWED)["design"], "R-DRAW")       # drawer read
        box = vision._clean_box({"shape": "drawer", "build": "rigid"}, vision._not_made_names())
        self.assertEqual(vision.rigid_box(box, self.ALLOWED)["design"], "R-DRAW")
        box = vision._clean_box({"shape": "rigid", "shape2": "neck", "build": "rigid"}, vision._not_made_names())
        self.assertEqual(vision.rigid_box(box, self.ALLOWED)["design"], "R-NECK")       # neck read
        box = vision._clean_box({"shape": "neck"}, vision._not_made_names())
        self.assertEqual(vision.rigid_box(box, self.ALLOWED)["design"], "R-NECK")
        folded = [c for c in self.ALLOWED if not c.startswith("R-")]
        self.assertEqual(vision._pin(vision.rigid_box(box, folded), folded)[:2], ("0300", "0300"))   # closest, not made
        self.assertIn("rigid box", box["not_made"])

    def test_trims_at_rigid_and_folded_factories(self):
        nm = vision._not_made_names()
        box = vision._clean_box({"shape": "rigid", "build": "rigid", "trim": ["ribbon", "velvet"]}, nm)
        out = vision.rigid_box(box, self.ALLOWED)
        self.assertEqual(out["design"], "R-BOOK")
        self.assertIn("soft touch", out["not_made"])               # velvet: still not made (no velvet wrap offered)
        self.assertIn("ribbon", out["not_made"])                   # a book box closes with magnets
        box = vision._clean_box({"shape": "lid_base", "build": "rigid", "trim": ["ribbon"]}, nm)
        out = vision.rigid_box(box, self.ALLOWED)
        self.assertEqual((out["design"], out.get("closure")), ("R-LID", "ribbon"))
        self.assertNotIn("ribbon", out["not_made"])
        folded = [c for c in self.ALLOWED if not c.startswith("R-")]
        box = vision._clean_box({"shape": "rigid", "build": "rigid", "trim": ["ribbon"]}, nm)
        out = vision.rigid_box(box, folded)                        # no rigid here: unchanged, all still "not made"
        self.assertEqual(out, box)
        self.assertIn("rigid box", out["not_made"])
        self.assertIn("ribbon", out["not_made"])


if __name__ == "__main__":
    unittest.main()
