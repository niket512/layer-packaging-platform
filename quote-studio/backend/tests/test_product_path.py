"""The product path ("Your box"): a product we know switches the brief to it; answers re-size the box."""
import os
import unittest

os.environ.setdefault("QS_QUIET", "1")
from test_look_ask import fresh_db, server, ask  # noqa: E402
import level_product as LP  # noqa: E402


def brief():
    fresh_db()
    ask._last.clear()
    return server.h_brief_create(None, {"maker": "MK-KAVERI"})["id"]


def say(bid, text, level="L1"):
    ask._last.clear()
    return ask.h_ask((bid,), {"level": level, "text": text}, server.H)


class ProductPath(unittest.TestCase):
    def test_use_case_switches_and_reads_answers(self):
        bid = brief()
        r = say(bid, "4 candles in 200 ml jars per box")
        self.assertEqual(r["usecase"], "candle_jar")
        self.assertEqual(r["go"]["level"], "P")
        b = server.get_brief(bid)["data"]
        self.assertEqual(b["usecase"]["answers"]["count"], 4)
        v = LP.view(b, server.H)
        self.assertTrue(v["cards"])
        self.assertTrue(v["cards"][0]["current"])
        self.assertIn("4 × 200 ml jars", v["packed_for"])
        self.assertTrue(v["summary"].endswith("."))
        self.assertNotIn("fits", v)                                   # the summary replaced the fits line

    def test_named_box_stays_on_box_path(self):
        bid = brief()
        r = say(bid, "mailer box for candles")
        self.assertIsNone(r.get("usecase"))

    def test_answer_resizes_and_undo_restores(self):
        bid = brief()
        r = say(bid, "candles in glass jars")
        small = server.spec.effective(server.get_brief(bid)["data"])[0]["inner_dims"]
        out = LP.h_product_set((bid,), {"answers": {"count": 4}}, server.H)
        big = out["brief"]["effective"]["inner_dims"]
        self.assertGreater(big[0] * big[1], small[0] * small[1])
        ask.h_undo((r["ask_id"],), {}, server.H)
        self.assertNotIn("usecase", server.get_brief(bid)["data"])

    def test_picked_box_survives_an_answer_change(self):
        bid = brief()
        say(bid, "candles in glass jars")
        LP.h_product_set((bid,), {"design": "0427"}, server.H)
        out = LP.h_product_set((bid,), {"answers": {"variant": "300ml"}}, server.H)
        self.assertEqual(out["brief"]["effective"]["design"], "0427")

    def test_leave_keeps_the_answers(self):
        bid = brief()
        say(bid, "I sell t-shirts online")
        out = LP.h_product_leave((bid,), {}, server.H)
        self.assertIsNone(out["brief"]["usecase"])
        self.assertEqual(out["brief"]["fields"]["category"]["value"], "apparel")

    def test_answers_from_text(self):
        import usecases
        e = usecases.get("candle_jar")
        self.assertEqual(LP.answers_from_text(e, "box of 6 candles, 300 ml"), {"variant": "300ml", "count": 6})


class OwnNumbers(unittest.TestCase):
    """The facts line: a brand's own box size, packed weight and fragility win over our estimate."""
    def test_box_inside_and_weight_override(self):
        bid = brief()
        say(bid, "gift hampers for diwali")
        out = LP.h_product_set((bid,), {"answers": {"box_inner": [400, 300, 150], "packed_g": 3200}}, server.H)
        eff = out["brief"]["effective"]
        self.assertEqual([round(x) for x in eff["inner_dims"]], [400, 300, 150])
        # 3.2 kg packed: the 2-5 kg band since 2-7 was split at 5 kg (12 Dec 2026)
        self.assertEqual(eff["weight_band"], "2-5")
        v = out["product"]
        self.assertTrue(v["facts"]["own"]["box"])
        self.assertEqual(next(q for q in v["questions"] if q["key"] == "weight")["value"], "2-5")

    def test_changing_the_jar_drops_a_typed_box(self):
        bid = brief()
        say(bid, "candles in glass jars")
        LP.h_product_set((bid,), {"answers": {"box_inner": [300, 300, 300]}}, server.H)
        out = LP.h_product_set((bid,), {"answers": {"variant": "300ml", "box_inner": None}}, server.H)
        self.assertLess(out["brief"]["effective"]["inner_dims"][0], 300)

    def test_card_asks_size_box_and_weight_not_count(self):
        bid = brief()
        say(bid, "candles in glass jars")
        v = LP.view(server.get_brief(bid)["data"], server.H)
        keys = [q["key"] for q in v["questions"]]
        self.assertEqual(keys, ["box_inner", "weight"])     # box size asked directly; no pack size, no count
        self.assertEqual(v["questions"][1]["value"], "lt0.5")

    def test_fragile_toggle_steps_up_board_for_heavy_glass(self):
        bid = brief()
        say(bid, "custom boxes for my handmade diyas")
        out = LP.h_product_set((bid,), {"answers": {"fragility": "high", "packed_g": 2500}}, server.H)
        self.assertEqual(out["brief"]["effective"]["fragility"], "high")
        self.assertGreaterEqual(out["brief"]["effective"]["ply"], 5)


class MidFunnel(unittest.TestCase):
    """Chat on Look & order or Review uses what the brand says about its product, and the brand stays put."""
    def test_new_size_on_look_and_order_updates_in_place(self):
        bid = brief()
        say(bid, "4 candles in 200 ml jars per box")
        r = say(bid, "actually they are 300 ml jars", level="L4")
        self.assertIsNone(r["go"])
        a = server.get_brief(bid)["data"]["usecase"]["answers"]
        self.assertEqual((a["variant"], a["count"]), ("300ml", 4))      # the count they gave earlier stays

    def test_ordinary_edits_mid_funnel_are_not_hijacked(self):
        bid = brief()
        say(bid, "candles in glass jars")
        r = say(bid, "make it 5 ply", level="L4")
        self.assertIsNone(r.get("usecase"))


class Unlisted(unittest.TestCase):
    def test_incense_is_listed(self):
        bid = brief()
        r = say(bid, "Box for incense stick")
        self.assertEqual(r["usecase"], "incense_sticks")

    def test_unlisted_product_gets_the_product_path_not_box_types(self):
        bid = brief()                                    # no AI key in tests: "Your product" with a size question
        r = say(bid, "custom boxes for my handmade diyas")
        self.assertEqual(r["usecase"], "other_product")
        self.assertEqual(r["go"]["level"], "P")
        v = LP.view(server.get_brief(bid)["data"], server.H)
        self.assertEqual(v["label"], "Handmade diyas")
        self.assertEqual(v["questions"][0]["key"], "box_inner")
        self.assertTrue(v["cards"])

    def test_generic_is_never_matched_by_words(self):
        import usecases
        self.assertNotIn("other_product", [e["id"] for e, _ in usecases.find("your product something else")])


if __name__ == "__main__":
    unittest.main()
