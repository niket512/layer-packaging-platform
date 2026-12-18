"""Box studio, 8 Dec 2026: when a brand types something the factory doesn't make, say so plainly with what it does
make. Also the words the studio now reads (rigid, mono carton, art card, 9-ply, offset / flexo), "300 gsm" never
being read as FEFCO 0300, and Quote a job's board grade label at 5-ply."""
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_publish import HttpCase  # noqa: E402
import ask  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402
import spec  # noqa: E402


def card(mid):
    return pricing.full_rate_card(server.get_maker(mid)["data"])


class Words(unittest.TestCase):
    def test_new_words(self):
        p = spec.parse_text
        self.assertEqual(p("make it a rigid box")["material"], "rigid")
        self.assertEqual({k: v for k, v in p("mono carton on art card").items() if k in ("material", "carton_board")},
                         {"material": "carton", "carton_board": "art"})
        self.assertEqual(p("9 ply please")["ply"], 9)
        self.assertEqual(p("tuck box")["style"], "tuck_end")
        self.assertEqual(p("4 colour offset print")["print_method"], "offset")
        self.assertEqual(p("flexo 2 colour")["print_method"], "flexo")
        self.assertNotIn("print_method", p("a digital camera, 1000 boxes"))       # a product, not a print method
        self.assertNotIn("material", p("printed E-flute"))                       # litho-lam words stay with ask.py

    def test_300_gsm_is_not_fefco_0300(self):
        o = {"code": "0300", "label": "Lid-and-base box", "aliases": []}
        for t in ("art card 300 gsm", "300 x 200 x 100", "300 boxes", "300 pcs"):
            self.assertLess(ask._score(ask._norm(t), o), ask.APPLY_AT, t)
        self.assertGreaterEqual(ask._score(ask._norm("the 300 please"), o), ask.APPLY_AT)


class NotMade(unittest.TestCase):
    def test_plain_lines(self):
        nm = pricing.not_made
        self.assertEqual(nm(card("MK-PRINTLOOP"), "ply", 5, {}), "doesn't make 5-ply board. They make 3-ply")
        self.assertEqual(nm(card("MK-NANDI"), "material", "carton", {}),
                         "doesn't make mono cartons. They make corrugated boxes")
        self.assertEqual(nm(card("MK-PRINTLOOP"), "print_method", "offset", {}),
                         "doesn't print offset (full colour, litho-laminated). They print digitally")
        self.assertEqual(nm(card("MK-PRINTLOOP"), "extras", ["foil"], {}), "doesn't do hot foil")
        self.assertEqual(nm(card("MK-NANDI"), "extras", ["spot_uv"], {}), "doesn't do spot UV")
        self.assertTrue(nm(card("MK-KAVERI"), "carton_board", "art", {"material": "carton"}).startswith(
            "doesn't stock Art card (C1S/C2S). Their boards: Grey-back duplex"))
        self.assertIsNone(nm(card("MK-KAVERI"), "ply", 5, {}))
        self.assertIsNone(nm(card("MK-PRINTLOOP"), "flute", "C", {"ply": 3}))   # bought as sheets: C is stocked

    def test_flutes_follow_the_engine(self):
        rc = card("MK-PRINTLOOP")                    # buys sheets: what sheet suppliers stock
        self.assertEqual(pricing.flutes_made(rc, 3), ["E", "B", "C"])
        self.assertIn("A-flute", pricing.not_made(rc, "flute", "A", {"ply": 3}))
        q = pricing.quote({"style": "rsc", "inner_dims": [300, 200, 200], "quantity": 1000, "ply": 3, "flute": "A",
                           "print_method": "none"}, server.get_maker("MK-PRINTLOOP")["data"])
        self.assertFalse(q["can_make"])
        self.assertIn("No A-flute", q["cannot"])


class StudioReplies(HttpCase):
    def ask(self, maker, sets, text, level="L3"):
        bid = server.h_brief_create(None, {"maker": maker})["id"]
        server.h_brief_config_set((bid,), {"set": sets, "lite": True})
        ask._last.clear()
        return ask.h_ask((bid,), {"level": level, "text": text}, server.H)

    BASE = dict(design="0201", inner_dims=[300, 200, 200], quantity=2000, print_look="logo")

    def test_says_it_plainly_and_sets_nothing(self):
        cases = [("MK-NANDI", "9 ply please", "Nandi Board & Box doesn't make 9-ply board. They make 3-ply, 5-ply and 7-ply."),
                 ("MK-NANDI", "gloss lamination", "Nandi Board & Box doesn't do gloss lamination."),
                 ("MK-NANDI", "spot uv", "Nandi Board & Box doesn't do spot UV."),
                 ("MK-NANDI", "full colour offset print", "Nandi Board & Box doesn't print offset (full colour, "
                                                          "litho-laminated). They print flexo."),
                 ("MK-PRINTLOOP", "add foil stamping", "Printloop Short Run doesn't do hot foil.")]
        for maker, text, want in cases:
            r = self.ask(maker, self.BASE if maker == "MK-NANDI" else {**self.BASE, "design": "0427"}, text)
            self.assertEqual(r["reply"], want, text)
            self.assertEqual(r["applied"], {}, text)

    def test_art_card_at_a_factory_without_it(self):
        r = self.ask("MK-IVORY", dict(design="TUCK", inner_dims=[60, 60, 150], quantity=3000, print_look="logo"),
                     "art card 300 gsm")
        self.assertTrue(r["reply"].startswith("Ivory Lane Gift Boxes doesn't stock Art card"), r["reply"])
        self.assertNotIn("design", r["applied"])                              # never FEFCO 0300

    def test_one_line_per_thing(self):
        r = self.ask("MK-IVORY", dict(design="TUCK", inner_dims=[60, 60, 150], quantity=3000, print_look="logo"),
                     "spot uv and embossing")
        self.assertEqual(r["reply"], "Done: spot UV. Ivory Lane Gift Boxes doesn't do emboss.")


class QuoteAJobGradeLabel(unittest.TestCase):
    def test_5_ply_label_shows_its_layup(self):
        o = server.test_options(server.get_maker("MK-KAVERI")["data"])
        g = next(x for x in o["types"][0]["grades"] if x["key"] == "standard") if isinstance(o.get("types"), list) and \
            isinstance(o["types"][0], dict) and "grades" in o["types"][0] else next(
            x for x in o["corrugated"]["grades"] if x["key"] == "standard")
        self.assertRegex(g["by_ply"]["5"], r"^BS [\d.]+ kg/cm² · 150/120/150/120/150 GSM")     # 19 Dec (BOARD_FROM_STOCK B7): BS first, no ply
        self.assertRegex(g["by_ply"]["3"], r"^BS [\d.]+ kg/cm² · 150/120/150 GSM")


if __name__ == "__main__":
    unittest.main()
