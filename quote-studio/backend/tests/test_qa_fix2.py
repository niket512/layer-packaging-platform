"""Brand-side QA fix list, Group 2 (6 Dec 2026, research/qa/FIX_LIST.md items 15-21): the product path, the chat
and photos. Photo replies are stored model replies (no API calls): MAILER_KRAFT and SHIPPER are the live gpt-4.1-mini
replies from the QA run (asks 262 and 258)."""
import os
import unittest

os.environ.setdefault("QS_QUIET", "1")
from test_vision import H, Stub, ask, data, photo, server  # noqa: E402
from test_look_ask import fresh_db  # noqa: E402
import level_product as LP  # noqa: E402


def v2box(shape, shape2, print_look, board_colour, board, guess, size_class=None, colour=None):
    return {"images": [{"kind": "box", "product": {"id": None, "from": None, "name": None, "count": None},
                        "guess": guess, "material": "paper", "fragile": False, "size_class": size_class,
                        "read": {"text": "", "from": None},
                        "box": {"shape": shape, "shape2": shape2, "build": "folded", "trim": [], "print_look": print_look,
                                "finish": "none", "board_colour": board_colour, "board": board},
                        "colour_hex": colour}]}


MAILER_KRAFT = v2box("mailer", "cube_mailer", "full", "kraft", "flute",
                     ["subscription_box", "gift_hamper", "cosmetics_kit", "skincare_kit"])
SHIPPER = v2box("shipper", "snap_bottom", "logo", "white", "corrugated", ["tshirt", "shoes", "handbag", "gift_hamper"],
                size_class="shoebox", colour="#1a3dbf")


def brief(maker="MK-KAVERI"):
    fresh_db()
    ask._last.clear()
    return server.h_brief_create(None, {"maker": maker})["id"]


def say(bid, text, level="P"):
    ask._last.clear()
    return ask.h_ask((bid,), {"level": level, "text": text}, H)


def eff(bid):
    return server.spec.effective(data(bid))[0]


def src(bid, k):
    return ((data(bid).get("fields") or {}).get(k) or {}).get("source")


def config(bid, sets):
    return server.h_brief_config_set((bid,), {"set": sets, "lite": True})


def bar(bid):
    return server.cheapest(eff(bid), "MK-KAVERI")


class UndoAndLooksRight(unittest.TestCase):          # item 15
    def test_undo_of_a_typed_size_puts_the_product_size_back(self):
        bid = brief()
        say(bid, "candles in glass jars", "L1")
        start = eff(bid)
        r = say(bid, "box size 25 x 18 x 8 cm")
        self.assertEqual(eff(bid)["inner_dims"], [250.0, 180.0, 80.0])
        ask.h_undo((r["ask_id"],), {}, H)
        self.assertEqual(eff(bid)["inner_dims"], start["inner_dims"])
        self.assertEqual(eff(bid)["product_dims"], start["product_dims"])
        self.assertNotIn("box_inner", data(bid)["usecase"]["answers"])

    def test_looks_right_after_undo_keeps_size_and_price(self):
        bid = brief()
        say(bid, "candles in glass jars", "L1")
        price = bar(bid)
        dims = eff(bid)["inner_dims"]
        r = say(bid, "box size 25 x 18 x 8 cm")
        ask.h_undo((r["ask_id"],), {}, H)
        config(bid, {"design": eff(bid)["design"]})          # "Looks right, continue"
        self.assertEqual(eff(bid)["inner_dims"], dims)
        self.assertAlmostEqual(bar(bid), price, places=2)

    def test_same_design_again_keeps_the_size(self):
        bid = brief()
        config(bid, {"design": "0427"})
        config(bid, {"inner_dims": [300, 200, 100]})
        server.get_brief(bid)["data"]                         # (source user; the next set confirms the design)
        b = data(bid)
        b["fields"]["inner_dims"]["source"] = "preset"        # a size we assumed, not the brand's
        server.db.brief_put(bid, b)
        config(bid, {"design": "0427"})
        self.assertEqual(eff(bid)["inner_dims"], [300, 200, 100])
        config(bid, {"design": "0471"})                       # a new design still gets its typical size
        self.assertNotEqual(eff(bid)["inner_dims"], [300, 200, 100])


class PhotoPinsTheBox(unittest.TestCase):             # item 16
    def test_box_photo_after_looks_right_pins_the_design(self):
        bid = brief()
        say(bid, "candles in glass jars", "L1")
        config(bid, {"design": eff(bid)["design"]})          # "Looks right": the cube mailer is now the brand's
        self.assertEqual(src(bid, "design"), "user")
        r = photo(bid, MAILER_KRAFT, level="L4")
        self.assertEqual(r["applied"]["design"], "0427")
        self.assertEqual(eff(bid)["design"], "0427")
        self.assertEqual(eff(bid)["family"], "mailer")
        self.assertEqual(src(bid, "design"), "photo")
        cur = [c for c in LP.view(data(bid), H)["cards"] if c["current"]]
        self.assertEqual(cur[0]["code"], "0427")
        self.assertTrue(cur[0]["photo"])                      # "★ Recommended · like your photo"
        ask.h_undo((r["ask_id"],), {}, H)
        self.assertEqual(eff(bid)["design"], "0471")

    def test_which_is_closest_tap_pins_the_design(self):
        bid = brief()
        say(bid, "candles in glass jars", "L1")
        r = photo(bid, SHIPPER, level="L4")
        self.assertEqual(r["photo"]["lead"], "Which is closest?")
        code = r["photo"]["choices"][0]["design"]
        ask._last.clear()
        r2 = ask.h_ask((bid,), {"level": "L4", "photo": {"ask": r["ask_id"], "design": code}}, H)
        self.assertEqual(r2["applied"]["design"], code)
        self.assertEqual(eff(bid)["design"], code)

    def test_card_tap_after_photo_wins_and_stays(self):
        bid = brief()
        say(bid, "candles in glass jars", "L1")
        photo(bid, MAILER_KRAFT, level="P")
        self.assertEqual(eff(bid)["design"], "0427")
        LP.h_product_set((bid,), {"design": "0471"}, H)
        LP.h_product_set((bid,), {"answers": {"weight": "0.5-2"}}, H)
        self.assertEqual(eff(bid)["design"], "0471")

    def test_typed_box_after_photo_stays_on_an_answer_change(self):
        bid = brief()
        say(bid, "candles in glass jars", "L1")
        photo(bid, MAILER_KRAFT, level="P")
        say(bid, "standard shipping box")
        self.assertEqual(eff(bid)["design"], "0201")
        LP.h_product_set((bid,), {"answers": {"weight": "0.5-2"}}, H)
        self.assertEqual(eff(bid)["design"], "0201")


class SelectedCardPrice(unittest.TestCase):           # item 17
    def check(self, bid):
        v = LP.view(data(bid), H)
        cur = [c for c in v["cards"] if c["current"]][0]
        self.assertAlmostEqual(cur["price"], round(bar(bid), 2), places=2)
        return v

    def test_card_follows_chat_changes(self):
        bid = brief()
        say(bid, "candles in glass jars", "L1")
        self.check(bid)
        for t in ("5 ply", "2000 boxes", "add my logo"):
            say(bid, t)
            self.check(bid)

    def test_board_and_quantity_from_the_chat_survive_an_answer_tap(self):
        bid = brief()
        say(bid, "candles in glass jars", "L1")
        say(bid, "5 ply")
        say(bid, "2000 boxes")
        LP.h_product_set((bid,), {"answers": {"weight": "0.5-2"}}, H)
        self.assertEqual(eff(bid)["ply"], 5)
        self.assertEqual(eff(bid)["quantity"], 2000)
        self.check(bid)


class Sizes(unittest.TestCase):                       # item 18
    def test_typed_size_is_the_brands_own(self):
        bid = brief()
        say(bid, "candles in glass jars", "L1")
        say(bid, "box size 25 x 18 x 8 cm")
        q = [q for q in LP.view(data(bid), H)["questions"] if q["key"] == "box_inner"][0]
        self.assertTrue(q["own"])
        self.assertIsNone(q["reason"])
        LP.h_product_set((bid,), {"answers": {"weight": "0.5-2"}}, H)   # another answer keeps it
        self.assertEqual(eff(bid)["inner_dims"], [250.0, 180.0, 80.0])
        LP.h_product_set((bid,), {"answers": {"box_inner": None}}, H)   # "Use typical"
        q = [q for q in LP.view(data(bid), H)["questions"] if q["key"] == "box_inner"][0]
        self.assertFalse(q["own"])
        self.assertNotEqual(eff(bid)["inner_dims"], [250.0, 180.0, 80.0])

    def test_bare_size_on_your_box_is_the_box_size(self):
        bid = brief()
        say(bid, "candles in glass jars", "L1")
        r = say(bid, "25x18x8 cm")
        self.assertEqual(r["applied"].get("inner_dims"), [250.0, 180.0, 80.0])
        self.assertFalse(r["unmet"])
        self.assertEqual(eff(bid)["inner_dims"], [250.0, 180.0, 80.0])

    def test_bare_size_on_the_box_path_is_unchanged(self):
        bid = brief()
        config(bid, {"design": "0427"})
        r = say(bid, "my candle jar is 8x8x9 cm", "L3")
        self.assertNotIn("inner_dims", r["applied"])


class Logo(unittest.TestCase):                        # item 20
    def test_add_my_logo_keeps_full_colour(self):
        bid = brief()
        say(bid, "candles in glass jars", "L1")
        config(bid, {"print_look": "full"})
        r = say(bid, "add my logo", "L4")
        self.assertEqual(eff(bid)["print_look"], "full")
        self.assertNotIn("print_look", r["applied"])
        self.assertIn("Full colour", r["reply"])
        self.assertTrue(r["logo_pick"])                       # no logo yet: the answer offers the upload

    def test_logo_only_still_changes_it(self):
        bid = brief()
        say(bid, "candles in glass jars", "L1")
        config(bid, {"print_look": "full"})
        say(bid, "just my logo, one colour", "L4")
        self.assertEqual(eff(bid)["print_look"], "logo")


class Cards(unittest.TestCase):
    def test_selected_card_is_first(self):           # item 20, face cream
        bid = brief()
        say(bid, "mono carton for face cream", "L1")
        cards = LP.view(data(bid), H)["cards"]
        self.assertTrue(cards[0]["current"])

    def test_rigid_offers_the_closest_boxes(self):   # item 20, rigid magnetic box
        bid = brief("MK-LAKEVIEW")                    # Kaveri makes rigid since demo 7; Lakeview doesn't
        r = say(bid, "rigid magnetic box", "L1")
        self.assertIn("doesn't make rigid boxes", r["reply"])         # rigid phase 2c: not "coming soon"
        self.assertTrue(r["suggestions"])
        self.assertLessEqual(len(r["suggestions"]), 3)
        for sg in r["suggestions"]:
            self.assertIn("design", sg["set"])
            self.assertGreater(sg["price"], 0)
        self.assertFalse(r["applied"])
        self.assertNotIn("design", data(bid).get("fields") or {})


if __name__ == "__main__":
    unittest.main()
