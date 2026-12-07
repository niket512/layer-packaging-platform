"""Photo understanding v2 (vision.py): product first, the box as a plain-word shape mapped to this factory's designs,
"What goes in it?" chips, "Which is closest?" cards, "Like your photo" style cards, lengths read off the pack, and
what we don't make. Every model reply is stored here (no API calls); INCENSE and PLAIN are live gpt-4.1-mini replies
for the founder's carton (scratchpad imgrepro/incense.png and plain.png)."""
import os
import unittest

os.environ.setdefault("QS_QUIET", "1")
from test_vision import H, Stub, ask, brief, data, photo, server, src  # noqa: E402
import level_product as LP  # noqa: E402
import usecases  # noqa: E402
import vision  # noqa: E402


def v2(kind="box", product=None, guess=None, box=None, read="", read_from=None, **kw):
    """One image of a v2 reply."""
    im = {"kind": kind, "product": product or {"id": None, "from": None, "name": None, "count": None},
          "guess": guess or [], "material": None, "fragile": False, "size_class": None,
          "read": {"text": read, "from": read_from}, "box": box, "colour_hex": None}
    im.update(kw)
    return im


def vbox(shape, shape2=None, build="folded", trim=None, print_look="full", finish="none", board_colour="white"):
    return {"shape": shape, "shape2": shape2, "build": build, "trim": trim or [], "print_look": print_look,
            "finish": finish, "board_colour": board_colour}


# the founder's carton as today's prompt read it (6 Dec 2026): kind box, the product named, a design code as family
INCENSE_OLD = {"images": [{"kind": "box", "usecase_id": "incense_sticks", "name": "Lavender incense sticks", "count": 1,
                           "material": "paper", "fragile": False,
                           "read": {"text": "18 INCENSE STICKS 9 INCHES (≈ 23 cm)", "from": "label"},
                           "size_class": None, "box": {"family": "TUCK", "design": None, "print_look": "full",
                                                       "finish": "none", "board_colour": "white", "not_made": []},
                           "colour_hex": "#9676ac"}]}
# live replies to the v2 prompt (gpt-4.1-mini, 6 Dec 2026), as stored in reading["raw"]
INCENSE = {"images": [{"kind": "box", "product": {"id": "incense_sticks", "from": "print", "name": "Lavender incense sticks",
                                                   "count": 18}, "guess": [], "material": "paper", "fragile": False,
                       "size_class": None, "read": {"text": "9 inches (≈ 23 cm)", "from": "print"},
                       "box": {"shape": "tuck_carton", "shape2": None, "build": "folded", "trim": [], "print_look": "full",
                               "finish": "none", "board_colour": "other"}, "colour_hex": "#9f87bb"}]}
PLAIN = {"images": [{"kind": "box", "product": {"id": None, "from": None, "name": "Lavender", "count": None},
                     "guess": ["reed_diffuser", "perfume", "attar", "serum_dropper"], "material": "paper", "fragile": False,
                     "size_class": None, "read": {"text": "18", "from": "label"},
                     "box": {"shape": "tuck_carton", "shape2": None, "build": "folded", "trim": [], "print_look": "logo",
                             "finish": "none", "board_colour": "other"}, "colour_hex": "#8e6ca9"}]}


class FounderCarton(unittest.TestCase):
    def check(self, bid, r):
        self.assertEqual(r["usecase"], "incense_sticks")                       # never dropped on a box photo
        self.assertEqual(r["go"], {"level": "P", "focus": None})
        uc = data(bid)["usecase"]
        self.assertEqual(server.spec.effective(data(bid))[0]["design"], "TUCK")
        self.assertEqual(uc["photo_design"], "TUCK")
        self.assertEqual(uc["answers"]["variant"], "sticks20")                 # '9 inches' -> the 24 cm stick pack
        self.assertEqual(src(bid, "product_dims"), "photo")
        self.assertIn("Tuck-end carton", r["photo"]["line"])
        self.assertIn("like your photo", r["photo"]["line"])
        self.assertFalse(r["photo"]["choices"])

    def test_old_reply_with_a_design_code_as_family(self):
        bid = brief("MK-KAVERI")
        self.check(bid, photo(bid, INCENSE_OLD))

    def test_v2_reply(self):
        bid = brief("MK-KAVERI")
        r = photo(bid, INCENSE)
        self.check(bid, r)
        self.assertEqual(r["_calls"], 1)
        self.assertEqual(r["photo"]["line"],                                      # what was printed, not '20 sticks'
                         "Lavender incense sticks · 9 in · Tuck-end carton, full colour · like your photo")
        self.assertNotIn("count", data(bid)["usecase"].get("photo") or [])       # '18 sticks' is not 18 packs a box
        self.assertEqual(data(bid)["usecase"]["answers"].get("count", 1), 1)

    def test_plain_carton_asks_what_goes_in_with_chips_then_a_tap_opens_your_box(self):
        bid = brief("MK-KAVERI")
        r = photo(bid, PLAIN)
        self.assertNotIn("usecase", r)
        self.assertIsNone(r["go"])
        self.assertEqual(r["photo"]["line"], "Tuck-end carton · logo print · like your photo")
        self.assertEqual(r["photo"]["lead"], "What goes in it?")
        ch = r["photo"]["choices"]
        self.assertEqual([c.get("usecase") for c in ch[:4]], ["reed_diffuser", "perfume", "attar", "serum_dropper"])
        self.assertIsNone(vision.clean(PLAIN)[0]["read"])                         # '18' alone is not a size
        self.assertNotIn("Lavender", str(r["photo"]))                             # a brand name is not a product
        self.assertEqual(ch[-1], {"label": "Something else", "other": True})
        self.assertEqual(server.spec.effective(data(bid))[0]["design"], "TUCK")   # the box stays pinned
        self.assertEqual(src(bid, "design"), "photo")
        with Stub(None) as s:                                                     # the tap: no second AI call
            out = ask.h_ask((bid,), {"level": "L1", "photo": {"ask": r["ask_id"], "usecase": "perfume"}}, H)
        self.assertEqual(s.calls, 0)
        self.assertEqual(out["usecase"], "perfume")
        self.assertEqual(out["go"]["level"], "P")
        self.assertEqual(server.spec.effective(data(bid))[0]["design"], "TUCK")
        self.assertEqual(data(bid)["usecase"]["photo_design"], "TUCK")
        self.assertEqual(src(bid, "product_name"), "chat")                       # they said it, by tapping
        self.assertIn("Tuck-end carton", out["photo"]["line"])
        ask.h_undo((out["ask_id"],), {}, H)                                       # Undo goes back to the chips' state
        self.assertNotIn("usecase", data(bid))

    def test_chip_tap_must_be_one_shown(self):
        bid = brief("MK-KAVERI")
        r = photo(bid, PLAIN)
        with self.assertRaises(server.ApiError):
            ask.h_ask((bid,), {"level": "L1", "photo": {"ask": r["ask_id"], "usecase": "saree"}}, H)

    def test_chips_top_up_from_the_products_we_recommend_this_design_for(self):
        bid = brief("MK-KAVERI")
        r = photo(bid, {"images": [v2(guess=["rocket_fuel"], box=vbox("tuck_carton"))]})
        ids = [c.get("usecase") for c in r["photo"]["choices"] if c.get("usecase")]
        self.assertEqual(len(ids), 4)
        self.assertTrue(all(any(d["code"] == "TUCK" for d in usecases.get(u)["designs"]) for u in ids))


class Kinds(unittest.TestCase):
    def test_unknown_kind_keeps_the_product(self):
        bid = brief()
        r = photo(bid, {"images": [v2(kind="cake", product={"id": "mithai", "from": "item", "name": "Kaju katli"},
                                      box=vbox("lid_base", print_look="none"))]})
        self.assertEqual(r["usecase"], "mithai")
        bid = brief()
        r = photo(bid, {"images": [v2(kind="cake", product={"id": "mithai", "from": "item", "name": "Barfi"})]})
        self.assertEqual(r["usecase"], "mithai")

    def test_printed_product_name_without_an_id(self):
        bid = brief("MK-KAVERI")
        r = photo(bid, {"images": [v2(product={"id": None, "from": "print", "name": "Agarbatti"},
                                      box=vbox("tuck_carton"))]})
        self.assertEqual(r["usecase"], "incense_sticks")

    def test_box_name_alone_is_not_a_product(self):
        bid = brief()
        r = photo(bid, {"images": [v2(product={"id": None, "from": None, "name": "Shoe box"}, box=vbox("shoe_box"))]})
        self.assertNotIn("usecase", r)
        self.assertEqual(r["photo"]["lead"], "What goes in it?")


class Shapes(unittest.TestCase):
    def test_codes_and_family_labels_in_any_slot(self):
        c = vision.clean({"images": [v2(box={"shape": "TUCK"}), v2(box={"shape": "Mailer box"})]})
        self.assertEqual((c[0]["box"]["family"], c[0]["box"]["design"]), ("product", "TUCK"))
        self.assertEqual((c[1]["box"]["family"], c[1]["box"]["design"]), ("mailer", "0427"))
        c = vision.clean({"images": [{"kind": "box", "box": {"family": "0509", "design": None}},
                                     {"kind": "box", "box": {"family": "tuck", "design": None}}]})
        self.assertEqual(c[0]["box"]["design"], "0509")
        self.assertEqual(c[1]["box"]["design"], "TUCK")

    def test_shape_maps_to_a_design_this_factory_makes(self):
        allowed = ["0429", "0201"]
        box = vision.clean({"images": [v2(box=vbox("mailer"))]})[0]["box"]
        self.assertEqual(vision._pin(box, allowed)[0], "0429")                   # 0427 not made here: next mailer

    def test_unknown_shape_is_dropped(self):
        c = vision.clean({"images": [v2(box={"shape": "spaceship", "print_look": "sparkly"})]})
        self.assertIsNone(c[0]["box"])


class WhichIsClosest(unittest.TestCase):
    def test_two_families_ask_with_two_cards_and_a_tap_pins_it(self):
        bid = brief()
        r = photo(bid, {"images": [v2(box=vbox("mailer", "shipper", print_look="none", board_colour="kraft"))]})
        self.assertEqual(r["outcome"], "suggested")
        self.assertEqual(r["photo"]["lead"], "Which is closest?")
        cards = r["photo"]["choices"]
        self.assertEqual([c["design"] for c in cards], ["0427", "0201"])
        self.assertEqual([c["why"] for c in cards], ["Lid tucks front", "Flaps meet, taped"])
        self.assertTrue(all(c["art"] and c["label"] for c in cards))
        self.assertEqual(r["applied"], {})
        self.assertIsNone(src(bid, "design"))
        with Stub(None) as s:
            out = ask.h_ask((bid,), {"level": "L1", "photo": {"ask": r["ask_id"], "design": "0201"}}, H)
        self.assertEqual(s.calls, 0)
        self.assertEqual(server.spec.effective(data(bid))[0]["design"], "0201")
        self.assertEqual(src(bid, "design"), "photo")
        self.assertEqual(out["photo"]["lead"], "What goes in it?")               # then what goes in it
        with self.assertRaises(server.ApiError):
            ask.h_ask((bid,), {"level": "L1", "photo": {"ask": r["ask_id"], "design": "0300"}}, H)

    def test_same_family_does_not_ask(self):
        bid = brief()
        r = photo(bid, {"images": [v2(box=vbox("mailer", "cube_mailer"))]})
        self.assertEqual(r["outcome"], "applied")
        self.assertEqual(server.spec.effective(data(bid))[0]["design"], "0427")

    def test_a_known_product_settles_it(self):
        bid = brief("MK-KAVERI")
        r = photo(bid, {"images": [v2(product={"id": "incense_sticks", "from": "print", "name": "Incense"},
                                      box=vbox("drawer", "tuck_carton"))]})
        self.assertEqual(r["usecase"], "incense_sticks")                        # TUCK is one we recommend for it
        self.assertEqual(server.spec.effective(data(bid))[0]["design"], "TUCK")

    def test_typed_product_survives_the_tap(self):
        bid = brief("MK-KAVERI")                      # neither box is one we recommend for candles: ask
        r = photo(bid, {"images": [v2(box=vbox("drawer", "shipper"))]}, text="candles in glass jars")
        self.assertEqual(r["photo"]["lead"], "Which is closest?")
        out = ask.h_ask((bid,), {"level": "L1", "photo": {"ask": r["ask_id"], "design": "0509"}}, H)
        self.assertEqual(out["usecase"], "candle_jar")
        self.assertEqual(server.spec.effective(data(bid))[0]["design"], "0509")   # the tap pins it

    def test_a_known_product_with_one_of_its_boxes_does_not_ask(self):
        bid = brief()
        r = photo(bid, {"images": [v2(box=vbox("mailer", "shipper"))]}, text="candles in glass jars")
        self.assertEqual(r["usecase"], "candle_jar")
        self.assertEqual(server.spec.effective(data(bid))[0]["design"], "0427")

    def test_mid_funnel_asks_without_moving(self):
        bid = brief()
        ask.h_ask((bid,), {"level": "L1", "text": "mailer box"}, H)
        r = photo(bid, {"images": [v2(box=vbox("mailer", "shipper"))]}, level="L4")
        self.assertEqual(r["photo"]["lead"], "Which is closest?")
        self.assertIsNone(r["go"])
        out = ask.h_ask((bid,), {"level": "L4", "photo": {"ask": r["ask_id"], "design": "0201"}}, H)
        self.assertIsNone(out["go"])
        self.assertEqual(server.spec.effective(data(bid))[0]["design"], "0201")


class YourPhotosStyle(unittest.TestCase):
    def test_inspiration_box_is_an_extra_card_not_an_overrule(self):
        bid = brief("MK-KAVERI")
        r = photo(bid, {"images": [v2(kind="product", product={"id": "incense_sticks", "from": "item", "name": "Incense"}),
                                   v2(box=vbox("drawer", print_look="full"))]}, n=2)
        self.assertEqual(r["usecase"], "incense_sticks")
        eff = server.spec.effective(data(bid))[0]
        self.assertEqual(eff["design"], "TUCK")                                  # the product's own pick stays
        self.assertNotIn("design", r["applied"])
        uc = data(bid)["usecase"]
        self.assertEqual((uc["photo_design"], uc["photo_style"]), (None, "0509"))
        v = LP.view(data(bid), H)
        self.assertEqual(v["cards"][0]["code"], "0509")                          # first, tagged Like your photo
        self.assertTrue(v["cards"][0]["style"] and not v["cards"][0]["current"])
        self.assertEqual(sum(1 for c in v["cards"] if c["style"]), 1)
        LP.h_product_set((bid,), {"design": "0509"}, H)                          # a tap picks it
        self.assertEqual(server.spec.effective(data(bid))[0]["design"], "0509")

    def test_own_pack_is_pinned_even_when_we_would_pick_another(self):
        bid = brief("MK-KAVERI")
        r = photo(bid, {"images": [v2(product={"id": "incense_sticks", "from": "print", "name": "Incense"},
                                      box=vbox("drawer"))]})
        self.assertEqual(r["applied"]["design"], "0509")
        self.assertEqual(server.spec.effective(data(bid))[0]["design"], "0509")
        self.assertIsNone(data(bid)["usecase"]["photo_style"])

    def test_product_and_box_together_is_their_pack(self):
        bid = brief("MK-KAVERI")
        photo(bid, {"images": [v2(kind="product_and_box", product={"id": "candle_jar", "from": "item", "name": "Candle"},
                                  box=vbox("drawer"))]})
        self.assertEqual(server.spec.effective(data(bid))[0]["design"], "0509")


class Size(unittest.TestCase):
    def test_lengths_map_onto_presets(self):
        e = usecases.get("incense_sticks")
        self.assertEqual(vision.size_from_read(e, "9 inches (≈23 cm)", H), {"variant": "sticks20"})
        self.assertEqual(vision.size_from_read(e, "23 cm", H), {"variant": "sticks20"})
        self.assertEqual(vision.size_from_read(e, "4 in a box", H), {})
        self.assertEqual(vision.size_from_read(e, "60 cm", H), {})                # far from every pack

    def test_doses_counts_and_size_charts_are_not_sizes(self):
        self.assertEqual(vision._size_text("500 MG CBD, 100 MG CBD"), "")
        self.assertEqual(vision._size_text("18"), "")
        self.assertEqual(vision._size_text("18 sticks, 9 inches (≈23 cm)"), "9 inches (≈23 cm)")
        self.assertEqual(vision._size_text("S10 169 x 130 x 70; S15 200 x 160 x 80"), "")
        self.assertEqual(vision._size_text("S 30 ........ 260 x 220 x 110"), "")
        self.assertEqual(vision._size_text("24 tea bags, 48 g"), "48 g")
        c = vision.clean({"images": [v2(read="500 MG CBD")]})
        self.assertIsNone(c[0]["read"])

    def test_sketch_numbers_are_the_box_size(self):
        bid = brief()
        r = photo(bid, {"images": [v2(kind="sketch", product={"id": "kurta", "from": "print", "name": "Kurta"},
                                      box=vbox("mailer", print_look="logo", board_colour="kraft"),
                                      read="25 x 18 x 8 cm", read_from="sketch")]})
        self.assertEqual(r["usecase"], "kurta")
        self.assertTrue(r["photo"]["line"].startswith("Kurta · 25×18×8 cm box · Mailer box"))
        uc = data(bid)["usecase"]
        self.assertEqual(uc["answers"]["box_inner"], [250.0, 180.0, 80.0])
        self.assertEqual(server.spec.effective(data(bid))[0]["inner_dims"], [250.0, 180.0, 80.0])
        self.assertTrue(LP.view(data(bid), H)["photo"]["size"])

    def test_no_numbers_no_size(self):
        bid = brief("MK-KAVERI")
        photo(bid, PLAIN)
        self.assertNotEqual(src(bid, "inner_dims"), "photo")


class NotMade(unittest.TestCase):
    def nm(self, bx):
        return vision.clean({"images": [v2(box=bx)]})[0]["box"]["not_made"]

    def test_rigid_foil_velvet_ribbon(self):
        self.assertEqual(self.nm(vbox("lid_base", build="rigid")), ["rigid box"])
        self.assertEqual(self.nm(vbox("rigid")), ["rigid box"])
        self.assertEqual(self.nm(vbox("lid_base", build="rigid", trim=["velvet", "ribbon"])),
                         ["rigid box", "soft touch", "ribbon"])
        self.assertEqual(self.nm(vbox("tuck_carton", finish="foil")), ["foil"])
        self.assertEqual(self.nm(vbox("mailer", trim=["foil", "magnetic"])), ["foil", "magnetic closure"])

    def test_premium_lid_and_base_is_not_flagged(self):
        self.assertEqual(self.nm(vbox("lid_base", build="folded", print_look="full", finish="matte")), [])

    def test_rigid_gets_the_closest_line_and_chips(self):
        bid = brief()
        r = photo(bid, {"images": [v2(box=vbox("lid_base", "drawer", build="rigid", trim=["ribbon"]))]})
        self.assertEqual(r["photo"]["not_made"], "We don't make rigid boxes or ribbon. Closest: lid-and-base box.")
        self.assertEqual(server.spec.effective(data(bid))[0]["design"], "0300")  # no "Which is closest?" on not-made
        self.assertEqual(r["photo"]["lead"], "What goes in it?")
        self.assertEqual([u["tag"] for u in r["unmet"]], ["rigid box", "ribbon"])


class Rules(unittest.TestCase):
    def test_prompt_names_no_codes_or_families(self):
        p = vision.prompt()
        for word in ("0427", "TUCK", "0201", "FEFCO", "lidbase", "Product carton", "Lid and base box"):
            self.assertNotIn(word, p)
        for k in vision.SHAPES:
            self.assertIn(k, p)

    def test_every_shape_design_is_in_the_catalogue(self):
        import designs
        for k, (fam, cands, _w) in vision.SHAPES.items():
            for c in cands:
                self.assertIn(c, designs.DESIGNS, k)
                if fam:
                    self.assertEqual(designs.get(c)["family"], fam, k)
            self.assertTrue(set(vision.REASON) >= set(cands), k)

    def test_typed_words_beat_the_photo_on_the_product(self):
        bid = brief()
        r = photo(bid, INCENSE, text="candles in glass jars")
        self.assertEqual(r["usecase"], "candle_jar")
        self.assertEqual(src(bid, "product_name"), "chat")
        self.assertEqual(server.spec.effective(data(bid))[0]["print_look"], "full")   # photo wins on the look


if __name__ == "__main__":
    unittest.main()
