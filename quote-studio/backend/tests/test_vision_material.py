"""A box photo says clearly what the box is made of (founder, 12 Dec 2026): corrugated, mono carton or rigid, fitted to
the factory (Mono carton lists card cartons only, 11 Dec). Run from quote-studio/."""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

from test_vision import brief, data, photo  # noqa: E402
from test_vision_v2 import v2, vbox  # noqa: E402
import vision  # noqa: E402


def reading(shape, board, **kw):
    return {"images": [v2("box", box={**vbox(shape, **kw), "board": board})]}


def eff(bid, k):
    return ((data(bid).get("fields") or {}).get(k) or {}).get("value")


class FitMaterial(unittest.TestCase):
    ALL = ["0427", "TUCK", "0215", "PILLOW", "WINDOW", "CAKE", "0462"]

    def fit(self, shape, board, allowed=None, routes=("corrugated", "litholam", "card")):
        bx = {"shape": shape, "cands": list(vision.SHAPES[shape][1]), "design": vision.SHAPES[shape][1][0],
              "not_made": [vision.SHAPE_NOT_MADE[shape]] if shape in vision.SHAPE_NOT_MADE else [],
              **(vision.BOARD_MATERIAL.get(board) or {})}
        return vision.fit_material(bx, allowed or self.ALL, list(routes))

    def test_a_mailer_is_corrugated_even_read_as_thin_card(self):
        out = self.fit("mailer", "card")
        self.assertEqual((out["material"], out["design"]), ("corrugated", "0427"))

    def test_a_mailer_read_as_card_gets_no_carton_note(self):
        self.assertEqual(self.fit("mailer", "card", routes=("corrugated",))["not_made"], [])

    def test_a_mono_carton_where_no_cartons_are_made_says_so(self):
        # 12 Dec 2026: a cream box video at Lakeview (corrugated and rigid only) said "corrugated" with no word why
        out = self.fit("lid_base", "card", allowed=["0300", "0320"], routes=("corrugated", "rigid"))
        self.assertEqual((out["material"], out["design"]), ("corrugated", "0300"))
        self.assertEqual(out["not_made"], ["mono carton"])
        self.assertEqual(vision.not_made_line(out["not_made"], "lid-and-base box"),
                         "We don't make mono cartons. Closest: lid-and-base box.")

    def test_a_carton_shape_with_no_card_version_says_so(self):
        out = self.fit("lid_base", "card", allowed=["0300", "TUCK"])
        self.assertEqual((out["material"], out["not_made"]), ("corrugated", ["mono carton lid-and-base box"]))
        self.assertIn("mono carton lid-and-base boxes", vision.not_made_line(out["not_made"], None))

    def test_a_tuck_carton_on_card_is_a_mono_carton(self):
        out = self.fit("tuck_carton", "card")
        self.assertEqual((out["material"], out["backing"], out["design"]), ("carton", "card", "TUCK"))

    def test_printed_flute_is_corrugated(self):
        self.assertEqual(self.fit("mailer", "flute")["material"], "corrugated")

    def test_card_shape_on_card_leads_with_the_carton_design(self):
        out = self.fit("pizza", "card")                       # a flat hinged box in thin card: the cake box
        self.assertEqual((out["material"], out["design"]), ("carton", "CAKE"))
        self.assertEqual(self.fit("pizza", "corrugated")["design"], "0462")

    def test_carton_where_the_factory_only_laminates_is_made_on_flute(self):
        out = self.fit("tuck_carton", "card", routes=("corrugated", "litholam"))
        self.assertEqual((out["material"], out["backing"]), ("carton", "flute"))

    def test_pillow_is_made_where_the_factory_makes_it(self):
        out = self.fit("pillow", None)
        self.assertEqual((out["design"], out["material"], out["not_made"]), ("PILLOW", "carton", []))
        out = self.fit("pillow", None, allowed=["TUCK"], routes=("corrugated",))
        self.assertIn("pillow box", out["not_made"])

    def test_answer_names_the_material(self):
        self.assertEqual(vision.box_words("0427", {"material": "corrugated", "print_look": "full"}),
                         "Mailer box · corrugated · full colour")
        self.assertEqual(vision.box_words("TUCK", {"material": "carton", "print_look": "logo"}),
                         "Tuck-end carton · mono carton · logo print")
        self.assertNotIn("· rigid", vision.box_words("R-LID", {"material": "rigid"}))


class OnTheBrief(unittest.TestCase):
    def test_kaveri_tuck_carton_photo_sets_mono_carton(self):
        bid = brief("MK-KAVERI")
        r = photo(bid, reading("tuck_carton", "card", print_look="logo"))
        self.assertEqual(eff(bid, "material"), "carton")
        self.assertIn("mono carton", " ".join(r.get("labels") or [r.get("reply") or ""]).lower())

    def test_kaveri_mailer_photo_sets_corrugated(self):
        bid = brief("MK-KAVERI")
        r = photo(bid, reading("mailer", "corrugated", print_look="logo", board_colour="kraft"))
        self.assertEqual(eff(bid, "material"), "corrugated")
        self.assertIn("corrugated", " ".join(r.get("labels") or [r.get("reply") or ""]).lower())


if __name__ == "__main__":
    unittest.main()
