"""The image layer (vision.py): a photo in the chat becomes a product, a box look, or both. llm.chat_json is stubbed
with fixture JSON for every case in IMAGE_DECISION.md section 8; no API calls."""
import base64
import os
import unittest

os.environ.setdefault("QS_QUIET", "1")
from test_look_ask import fresh_db, server, ask  # noqa: E402
import level_product as LP  # noqa: E402
import llm  # noqa: E402
import vision  # noqa: E402

H = server.H
PNG = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 40).decode()


def img(**kw):
    """One image of the model's reply, with the schema's empty defaults."""
    base = {"kind": "product", "usecase_id": None, "name": "", "count": None, "material": None, "fragile": False,
            "read": {"text": "", "from": None}, "size_class": None, "box": None, "colour_hex": None}
    return {**base, **kw}


def box(**kw):
    return {"family": None, "design": None, "print_look": None, "finish": None, "board_colour": None,
            "not_made": [], **kw}


FIX = {
    "label": {"images": [img(usecase_id="candle_jar", name="Candle jars", count=4, material="glass", fragile=True,
                             read={"text": "300 ml", "from": "label"})]},
    "no_label": {"images": [img(usecase_id="candle_jar", name="Candle jars", count=1, material="glass")]},
    "product_box": {"images": [img(kind="product_and_box", usecase_id="candle_jar", name="Candle jar", material="glass",
                                   box=box(family="mailer", design="0471", print_look="full", finish="matte_lam",
                                           board_colour="white"))]},
    "box_only": {"images": [img(kind="box", name="Mailer box",
                                box=box(family="mailer", design="0427", print_look="full", finish="matte_lam"))]},
    "rigid": {"images": [img(kind="box", name="Gift box",
                             box=box(family=None, design=None, print_look="full", not_made=["Rigid box", "laser cut"]))]},
    "lidbase": {"images": [img(kind="box", name="Gift box", box=box(family="lidbase", print_look="logo"))]},
    "screenshot": {"images": [img(kind="screenshot", usecase_id="candle_jar", name="Soy candle",
                                  read={"text": "100ml", "from": "listing"})]},
    "irrelevant": {"images": [img(kind="other", name="Dog")]},
    "two": {"images": [img(usecase_id="candle_jar", name="Candle jars", material="glass"),
                       img(usecase_id="tshirt", name="T-shirts", material="fabric")]},
    "serum": {"images": [img(usecase_id="serum_dropper", name="Serum bottle", material="glass",
                             read={"text": "30 ml", "from": "label"})]},
    "candle_100": {"images": [img(usecase_id="candle_jar", name="Candle jars", material="glass",
                                  read={"text": "100 ml", "from": "label"})]},
    "invalid": {"images": [img(kind="product", usecase_id="rocket_fuel", name="")]},
    "bad_design": {"images": [img(kind="box", box=box(family="mailer", design="9999", print_look="sparkly"))]},
    "unlisted": {"images": [img(name="Ceramic planter", material="ceramic", size_class="book")]},
    "logo": {"images": [img(kind="logo", name="Logo", colour_hex="#E8590C")]},
}


class Stub:
    """llm.available / llm.chat_json replaced for the test; counts the calls."""
    def __init__(self, reply=None, raises=None, key=True):
        self.reply, self.raises, self.key, self.calls = reply, raises, key, 0

    def __enter__(self):
        self.orig = llm.available, llm.chat_json

        def chat(msgs, **k):
            self.calls += 1
            if self.raises:
                raise self.raises
            return self.reply, "stub-model"
        llm.available, llm.chat_json = (lambda: self.key), chat
        return self

    def __exit__(self, *a):
        llm.available, llm.chat_json = self.orig


def brief(maker="MK-LAKEVIEW"):
    fresh_db()
    ask._last.clear()
    return server.h_brief_create(None, {"maker": maker})["id"]


def photo(bid, fixture=None, text="", level="L1", n=1, **stub):
    ask._last.clear()
    with Stub(FIX.get(fixture) if isinstance(fixture, str) else fixture, **stub) as s:
        r = ask.h_ask((bid,), {"level": level, "text": text, "images": [{"data_url": PNG}] * n}, H)
    r["_calls"] = s.calls
    return r


def data(bid):
    return server.get_brief(bid)["data"]


def src(bid, k):
    return ((data(bid).get("fields") or {}).get(k) or {}).get("source")


class Product(unittest.TestCase):
    def test_label_sets_size_count_and_fragile_from_the_photo(self):
        bid = brief()
        r = photo(bid, "label")
        self.assertEqual(r["_calls"], 1)
        self.assertEqual(r["usecase"], "candle_jar")
        self.assertEqual(r["go"]["level"], "P")
        self.assertEqual(r["photo"]["line"], "300 ml candle jars · 4 per box · from your photo")
        uc = data(bid)["usecase"]
        self.assertEqual(uc["answers"]["variant"], "300ml")
        self.assertEqual(uc["answers"]["count"], 4)
        for k in ("product_dims", "items_per_box", "fragility", "product_name"):
            self.assertEqual(src(bid, k), "photo", k)
        v = LP.view(data(bid), H)
        self.assertTrue(v["photo"]["product"] and v["photo"]["size"] and v["photo"]["count"])
        self.assertIn("variant", uc["photo"])           # the read size, though the row is no longer shown
        self.assertTrue(v["summary"].startswith("From your photo: "))
        self.assertEqual(r["photo"]["change"], {"level": "P", "focus": "product_dims"})

    def test_no_label_keeps_the_typical_size(self):
        bid = brief()
        r = photo(bid, "no_label")
        self.assertEqual(r["photo"]["line"], "Candle jars · from your photo · size typical")
        uc = data(bid)["usecase"]
        self.assertEqual(uc["answers"]["variant"], "200ml")             # the preset
        self.assertEqual(src(bid, "product_dims"), "preset")            # size never set without read
        self.assertEqual(src(bid, "product_name"), "photo")
        self.assertNotIn("variant", uc["photo"])
        v = LP.view(data(bid), H)
        self.assertNotIn("variant", uc["photo"])

    def test_screenshot_reads_the_listing(self):
        bid = brief()
        r = photo(bid, "screenshot")
        self.assertEqual(data(bid)["usecase"]["answers"]["variant"], "100ml")
        self.assertTrue(r["photo"]["line"].startswith("100 ml soy candle"))

    def test_nearest_printed_size(self):
        import usecases
        e = usecases.get("candle_jar")
        self.assertEqual(vision.size_from_read(e, "180 ML", H), {"variant": "200ml"})
        self.assertEqual(vision.size_from_read(e, "280ml", H), {"variant": "300ml"})
        self.assertEqual(vision.size_from_read(e, "2 litre", H), {})          # too far from any preset
        self.assertEqual(vision.size_from_read(e, "8 x 8 x 9 cm", H), {"my_dims": [80.0, 80.0, 90.0]})
        self.assertEqual(vision.size_from_read(e, "", H), {})

    def test_unlisted_product_is_estimated(self):
        bid = brief()
        r = photo(bid, "unlisted")
        self.assertEqual(r["usecase"], LP.GENERIC_ID)
        self.assertEqual(r["photo"]["line"], "Ceramic planter · size estimated")
        uc = data(bid)["usecase"]
        self.assertTrue(uc["estimated"])
        self.assertEqual(uc["answers"]["variant"], "book")
        self.assertEqual(data(bid)["fields"]["fragility"]["value"], "high")
        self.assertNotEqual(src(bid, "product_dims"), "photo")             # a size class is not a read size

    def test_undo_restores_the_brief(self):
        bid = brief()
        r = photo(bid, "label")
        ask.h_undo((r["ask_id"],), {}, H)
        self.assertNotIn("usecase", data(bid))
        self.assertIsNone(src(bid, "product_name"))

    def test_tap_makes_the_answer_theirs(self):
        bid = brief()
        photo(bid, "label")
        LP.h_product_set((bid,), {"answers": {"variant": "100ml", "box_inner": None, "my_dims": None}}, H)
        uc = data(bid)["usecase"]
        self.assertNotIn("variant", uc["photo"])
        self.assertEqual(src(bid, "product_dims"), "chat")
        self.assertEqual(src(bid, "product_name"), "photo")             # the product still came from the photo


class Boxes(unittest.TestCase):
    def test_product_and_box_pins_the_design_and_look(self):
        bid = brief()
        r = photo(bid, "product_box")
        self.assertEqual(r["usecase"], "candle_jar")
        eff = server.spec.effective(data(bid))[0]
        self.assertEqual(eff["design"], "0471")
        self.assertEqual(src(bid, "design"), "photo")
        self.assertEqual(eff["print_look"], "full")
        self.assertEqual(src(bid, "print_look"), "photo")
        self.assertEqual(src(bid, "finish"), "photo")
        self.assertIn("like your photo", r["photo"]["line"])
        self.assertTrue(r["photo"]["line"].startswith("Candle jar · size typical · Cube mailer, full colour"))
        v = LP.view(data(bid), H)
        card = next(c for c in v["cards"] if c["current"])
        self.assertTrue(card["photo"])
        import reasons
        self.assertEqual(reasons.field_reason("design", "0471", eff, data(bid)["fields"]), "like your photo")
        # an answer tap re-sizes the box but keeps the box like their photo
        LP.h_product_set((bid,), {"answers": {"count": 2}}, H)
        self.assertEqual(server.spec.effective(data(bid))[0]["design"], "0471")

    def test_box_only_stays_in_the_use_case_funnel_then_asks_what_goes_in(self):
        bid = brief()
        r = photo(bid, "box_only")
        self.assertNotIn("usecase", r)
        self.assertIsNone(r["go"])                                     # no trip to box types: it waits for the product
        self.assertEqual(r["photo"]["line"], "Mailer box · full colour, matte · like your photo")
        self.assertEqual(r["photo"]["lead"], "What goes in it?")                  # tap chips, never a dead end
        self.assertEqual(r["photo"]["choices"][-1], {"label": "Something else", "other": True})
        self.assertEqual(src(bid, "design"), "photo")
        self.assertEqual(data(bid)["fields"]["finish"]["value"], "matte_lam")
        # they type what goes in it: the product path keeps the box from their photo
        ask._last.clear()
        out = ask.h_ask((bid,), {"level": "L1", "text": "candles in glass jars"}, H)
        self.assertEqual(out["usecase"], "candle_jar")
        self.assertEqual(server.spec.effective(data(bid))[0]["design"], "0427")
        self.assertEqual(data(bid)["usecase"]["photo_design"], "0427")
        self.assertEqual(src(bid, "print_look"), "photo")

    def test_box_photo_for_the_product_on_screen(self):
        bid = brief()
        ask.h_ask((bid,), {"level": "L1", "text": "4 candles in 300ml jars per box"}, H)
        r = photo(bid, "box_only", level="P")
        self.assertEqual(r["usecase"], "candle_jar")
        uc = data(bid)["usecase"]
        full = server.spec.effective(data(bid))[0]["print_look"] == "full"     # only claimed when this factory can
        self.assertEqual(r["photo"]["line"], "Mailer box · " + ("full colour, " if full else "") + "matte · like your photo")
        self.assertEqual((uc["answers"]["variant"], uc["answers"]["count"]), ("300ml", 4))     # their answers stay
        self.assertEqual(uc["photo_design"], "0427")
        self.assertEqual(src(bid, "product_dims"), "chat")

    def test_style_we_dont_make(self):
        bid = brief()
        r = photo(bid, "rigid")
        self.assertEqual(r["photo"]["not_made"], "We don't make rigid boxes. Closest: lid-and-base box.")
        self.assertEqual(server.spec.effective(data(bid))[0]["design"], "0300")
        self.assertEqual([u["tag"] for u in r["unmet"]], ["rigid box"])         # 'laser cut' isn't on our list
        a = H.db.ask_get(r["ask_id"])
        self.assertEqual(a["tag"], "rigid box")                                  # logged for our demand data
        self.assertEqual(a["unmet_kind"], "not_in_catalogue")

    def test_family_this_factory_doesnt_make(self):
        bid = brief("MK-KAVERI")                                                  # no lid-and-base boxes here
        r = photo(bid, "lidbase")
        self.assertEqual(r["photo"]["line"], "We don't make lid and base boxes.")
        self.assertEqual(r["unmet"][0]["kind"], "not_offered")

    def test_invalid_design_falls_back_to_the_family_hero(self):
        bid = brief()
        r = photo(bid, "bad_design")
        self.assertEqual(server.spec.effective(data(bid))[0]["design"], "0427")   # mailer's main design
        self.assertNotIn("print_look", r["applied"])                              # 'sparkly' dropped


    def test_labels_and_names_are_accepted(self):
        out = vision.clean({"images": [img(kind="box", box=box(family="Mailer box", design="0471 Cube mailer"))]})
        self.assertEqual((out[0]["box"]["family"], out[0]["box"]["design"]), ("mailer", "0471"))

    def test_look_without_a_box_style_waits_for_the_product(self):
        bid = brief()
        r = photo(bid, {"images": [img(kind="box", box=box(print_look="full", finish="none", board_colour="white"))]})
        self.assertEqual(r["photo"]["line"], "Full colour, white board · like your photo")
        self.assertEqual(r["photo"]["lead"], "What goes in it?")
        self.assertIsNone(r["go"])
        self.assertEqual(src(bid, "print_look"), "photo")
        ask._last.clear()
        ask.h_ask((bid,), {"level": "L1", "text": "candles in glass jars"}, H)
        self.assertEqual(src(bid, "print_look"), "photo")             # the photo wins on the look


class Mixed(unittest.TestCase):
    def test_two_products_ask_which_then_pick_without_a_new_call(self):
        bid = brief()
        r = photo(bid, "two", n=2)
        self.assertEqual(r["photo"]["line"], "Which one is this box for?")
        self.assertEqual([c["label"] for c in r["photo"]["choices"]], ["Candle jars", "T-shirts"])
        self.assertNotIn("usecase", data(bid))
        with Stub(None) as s:
            out = ask.h_ask((bid,), {"level": "L1", "photo": {"ask": r["ask_id"], "pick": 1}}, H)
        self.assertEqual(s.calls, 0)
        self.assertEqual(out["usecase"], "tshirt")
        self.assertEqual(src(bid, "product_name"), "photo")

    def test_typed_words_beat_the_photo(self):
        bid = brief()
        r = photo(bid, "serum", text="candles in 300 ml jars")
        self.assertEqual(r["usecase"], "candle_jar")                 # the product they typed, not the serum shown
        self.assertEqual(data(bid)["usecase"]["answers"]["variant"], "300ml")
        self.assertEqual(src(bid, "product_name"), "chat")
        self.assertNotEqual(src(bid, "product_dims"), "photo")

    def test_typed_numbers_beat_the_printed_ones(self):
        bid = brief()
        photo(bid, "candle_100", text="candles in 300 ml jars")
        self.assertEqual(data(bid)["usecase"]["answers"]["variant"], "300ml")
        self.assertEqual(src(bid, "product_dims"), "chat")
        self.assertEqual(src(bid, "fragility"), "photo")              # glass, from the photo

    def test_logo_is_noted_for_the_factory(self):
        bid = brief()
        r = photo(bid, "logo")
        self.assertEqual(r["photo"]["line"], "Logo noted")
        self.assertIn("#e8590c", data(bid)["fields"]["notes"]["value"])


class Failures(unittest.TestCase):
    def test_irrelevant_photo(self):
        bid = brief()
        before = dict(data(bid).get("fields") or {})
        r = photo(bid, "irrelevant")
        self.assertEqual(r["reply"], vision.NOT_SEEN)
        self.assertTrue(r["photo"]["fail"])
        self.assertEqual(r["applied"], {})
        self.assertEqual(data(bid).get("fields") or {}, before)

    def test_invalid_id_is_dropped(self):
        bid = brief()
        r = photo(bid, "invalid")
        self.assertEqual(r["reply"], vision.NOT_SEEN)
        self.assertNotIn("usecase", data(bid))

    def test_junk_json(self):
        bid = brief()
        r = photo(bid, raises=llm.LLMError("model did not return JSON"))
        self.assertEqual(r["reply"], vision.NOT_SEEN)
        r = photo(bid, {"answer": "a candle"})                       # JSON, but not our shape
        self.assertEqual(r["reply"], vision.NOT_SEEN)
        r = photo(bid, ["not", "an", "object"])
        self.assertEqual(r["reply"], vision.NOT_SEEN)

    def test_no_key_keeps_the_photo(self):
        bid = brief()
        r = photo(bid, "label", key=False)
        self.assertEqual(r["_calls"], 0)
        self.assertEqual(r["reply"], vision.NO_KEY)
        a = H.db.ask_get(r["ask_id"])
        self.assertTrue(a["images"] and a["images"][0].startswith("/uploads/"))
        self.assertTrue((H.db.UPLOADS / a["images"][0].split("/")[-1]).exists())
        # with words typed, the words carry on alone (the text product path)
        r = photo(bid, "label", text="candles in glass jars", key=False)
        self.assertEqual(r.get("usecase"), "candle_jar")

    def test_timeout(self):
        bid = brief()
        r = photo(bid, raises=TimeoutError("The read operation timed out"))
        self.assertEqual(r["reply"], vision.NOT_SEEN)
        r = photo(bid, raises=llm.LLMError("network: timed out"), text="candles in glass jars")
        self.assertEqual(r.get("usecase"), "candle_jar")             # the words still work

    def test_size_never_set_without_read(self):
        for fx in ("no_label", "product_box", "unlisted", "two"):
            bid = brief()
            photo(bid, fx, n=2 if fx == "two" else 1)
            self.assertNotEqual(src(bid, "product_dims"), "photo", fx)
            self.assertNotIn("variant", (data(bid).get("usecase") or {}).get("photo") or [], fx)

    def test_later_steps_use_the_photo_too_and_stay_put(self):
        bid = brief()
        ask.h_ask((bid,), {"level": "L1", "text": "mailer box"}, H)
        r = photo(bid, "label", level="L4")                           # mid-funnel: the image layer reads it
        self.assertIn("photo", r)
        self.assertIsNone(r["go"])                                     # the brand stays on Look & order
        self.assertEqual(r["brief"]["usecase"]["id"], "candle_jar")

    def test_300_ml_is_a_size_not_fefco_0300(self):
        self.assertEqual(ask._alias_code(H, "candles in 300 ml jars"), (None, False))
        self.assertEqual(ask._alias_code(H, "fefco 0300")[0], "0300")


class BoxThenKnownProduct(unittest.TestCase):
    def test_box_photo_after_a_typed_product_opens_your_box(self):
        bid = brief()
        b = server.get_brief(bid)
        server.spec.set_fields(b["data"], {"product_name": "Candles in glass jars"}, "chat")
        server.db.brief_put(bid, b["data"])
        r = photo(bid, "box_only")
        self.assertEqual(r.get("usecase"), "candle_jar")            # the use-case funnel, with the photo's box pinned


class Clean(unittest.TestCase):
    def test_only_known_values_survive(self):
        out = vision.clean({"images": [{"kind": "spaceship", "usecase_id": "other_product", "count": "lots",
                                        "material": "unobtainium", "read": {"text": "large", "from": "vibes"},
                                        "size_class": "huge", "box": {"family": "mailer", "design": "0201",
                                                                      "finish": "chrome", "not_made": ["ribbon bow"]},
                                        "colour_hex": "orange"}]})
        im = out[0]
        self.assertEqual(im["kind"], "box")                          # an unknown kind with a box is a box photo
        self.assertIsNone(im["usecase_id"])                          # the generic entry is never a model answer
        self.assertIsNone(im["count"])
        self.assertIsNone(im["material"])
        self.assertIsNone(im["read"])                                # no number: nothing read
        self.assertIsNone(im["size_class"])
        self.assertIsNone(im["box"]["design"])                       # 0201 is a shipping carton, not a mailer
        self.assertIsNone(im["box"]["finish"])
        self.assertEqual(im["box"]["not_made"], ["ribbon"])
        self.assertIsNone(im["colour_hex"])
        self.assertIsNone(vision.clean({"images": "x"}))
        self.assertIsNone(vision.clean("junk"))


if __name__ == "__main__":
    unittest.main()
