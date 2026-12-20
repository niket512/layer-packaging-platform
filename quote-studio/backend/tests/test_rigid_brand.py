"""Rigid boxes, brand side (RIGID_SPEC phase 2c): the Made of switch and chip are real where rigid is made, rigid twins,
the Board rows (thickness, wrap, closure, insert) priced and recommended by rules, the Review line, chat words and
photos routed to rigid at Ivory and to "doesn't make rigid boxes" + closest boxes at Lakeview (Kaveri makes rigid since demo 7). Run from quote-studio/."""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""
os.environ.setdefault("QS_QUIET", "1")

import ask  # noqa: E402
import designs  # noqa: E402
import level_board  # noqa: E402
import level_look  # noqa: E402
import level_product as LP  # noqa: E402
import server  # noqa: E402
import spec  # noqa: E402
ALL_RIGID = ["R-LID", "R-LIDF", "R-BOOK", "R-DRAW", "R-NECK", "R-FOLD", "R-HINGE", "R-DOOR"]   # R-FOLD (collapsible): 12 Dec 2026; hinged lid and double door: 13 Dec
from test_engine import fresh_db  # noqa: E402

H = server.H


def new(maker, **fields):
    bid = server.h_brief_create(None, {"maker": maker})["id"]
    if fields:
        server.h_brief_config_set((bid,), {"set": fields, "lite": True})
    return bid


def data(bid):
    return server.get_brief(bid)["data"]


def eff(bid):
    return spec.effective(data(bid))[0]


def say(bid, text, level="L1"):
    ask._last.clear()
    return ask.h_ask((bid,), {"level": level, "text": text}, H)


def tap(bid, **fields):
    return server.h_brief_config_set((bid,), {"set": fields, "lite": True})


class MadeOf(unittest.TestCase):
    def setUp(self):
        fresh_db()

    def test_switch_is_real_at_ivory_and_soon_elsewhere(self):
        fv = server.families_view(data(new("MK-IVORY")))
        opts = {o["value"]: o for o in fv["made_of"]["options"]}
        self.assertEqual(list(opts), ["corrugated", "carton", "rigid"])
        self.assertNotIn("rigid", fv["made_of"])                       # no "Rigid · soon" where it is made
        self.assertEqual(opts["rigid"]["families"], list(designs.RIGID_FAMILIES))   # one per rigid style (12 Dec)
        self.assertEqual(set(opts["rigid"]["codes"]), set(ALL_RIGID))
        self.assertEqual(opts["rigid"]["swaps"]["0300"], "R-LID")      # step 1 keeps a box that has a rigid twin
        self.assertEqual(opts["rigid"]["swaps"]["0509"], "R-DRAW")
        self.assertIn("rigid_lid", [f["key"] for f in fv["families"]])
        kav = server.families_view(data(new("MK-LAKEVIEW")))
        self.assertNotIn("rigid", kav["made_of"])                      # 16 Dec (BRAND_MATRIX A1): no "Coming soon"
        self.assertNotIn("rigid", [o["value"] for o in kav["made_of"]["options"]])
        self.assertNotIn("Rigid box", kav["not_made"])                 # not listed as noise where it isn't made
        self.assertFalse(set(designs.RIGID_FAMILIES) & {f["key"] for f in kav["families"]})
        self.assertFalse({"Rigid magnetic box", "Rigid lid and base"} & set(kav["not_made"]))
        kv = server.families_view(data(new("MK-KAVERI")))               # the /b/kaveri demo makes rigid (demo 7)
        kopts = {o["value"]: o for o in kv["made_of"]["options"]}
        self.assertEqual(list(kopts), ["corrugated", "carton", "rigid"])
        self.assertNotIn("rigid", kv["made_of"])
        self.assertEqual(set(kopts["rigid"]["codes"]), set(ALL_RIGID))
        self.assertIn("rigid_fold", [f["key"] for f in kv["families"]])

    def test_rigid_filters_box_type_and_design(self):
        bid = new("MK-IVORY")
        tap(bid, material="rigid")
        b = data(bid)
        self.assertEqual(eff(bid)["family"], "rigid")                  # no box yet: Rigid opens the Rigid box family
        fv = server.families_view(b)
        self.assertEqual([f["key"] for f in fv["families"]], list(designs.RIGID_FAMILIES))
        self.assertEqual(fv["made_of"]["current"], "rigid")
        dv = server.designs_view(b, {"family": "rigid"})                # the umbrella: every rigid style
        self.assertEqual({c["code"] for c in dv["fits"] + dv["less"]}, set(ALL_RIGID))
        dv = server.designs_view(b, {"family": "rigid_lid"})
        self.assertEqual({c["code"] for c in dv["fits"] + dv["less"]}, {"R-LID", "R-LIDF"})

    def test_board_chip_priced_with_twin_never_recommended(self):
        bid = new("MK-IVORY", design="0300", inner_dims=[200, 150, 75], quantity=1000, print_look="full")
        v = level_board.board_view(data(bid), H)
        rg = next(o for o in v["made_of"]["options"] if o["value"] == "rigid")
        self.assertFalse(rg.get("soon"))
        self.assertFalse(rg["recommended"])                            # rigid only when the brand pins it
        self.assertEqual(rg["twin"], "R-LID")
        b2 = data(bid)
        server.apply_set(b2, {"material": "rigid"})
        self.assertAlmostEqual(rg["price"], server.cheapest(spec.effective(b2)[0], "MK-IVORY"), places=2)
        self.assertGreater(rg["price"], v["price"])                    # a rigid box costs more than a folded one
        kav = level_board.board_view(data(new("MK-LAKEVIEW", design="TUCK", inner_dims=[60, 60, 150])), H)
        self.assertNotIn("rigid", [o["value"] for o in kav["made_of"]["options"]])      # 16 Dec (BRAND_MATRIX A1): no "Soon"


class Twins(unittest.TestCase):
    def setUp(self):
        fresh_db()

    def test_rigid_swaps_to_the_twin_and_back(self):
        for folded, twin in (("0300", "R-LID"), ("0330", "R-LIDF"), ("0509", "R-DRAW"), ("0418", "R-BOOK"),
                             ("0306", "R-LID")):
            bid = new("MK-IVORY", design=folded, inner_dims=[200, 150, 75])
            tap(bid, material="rigid")
            e = eff(bid)
            self.assertEqual((e["design"], e["family"]), (twin, designs.get(twin)["family"]), folded)
            self.assertEqual(e["inner_dims"], [200, 150, 75])           # same box, same size
            self.assertEqual(server.brief_view(server.get_brief(bid))["made_of"]["route"], "rigid")
        bid = new("MK-IVORY", design="0300", inner_dims=[200, 150, 75])
        tap(bid, material="rigid")
        tap(bid, material="corrugated")
        self.assertEqual(eff(bid)["design"], "0300")                    # back to the folded box
        self.assertEqual(eff(bid)["inner_dims"], [200, 150, 75])

    def test_swap_keeps_the_design_source(self):
        bid = new("MK-IVORY")
        b = data(bid)
        server.apply_set(b, {"design": "0300"}, "preset")
        server.apply_set(b, {"material": "rigid"})
        self.assertEqual(b["fields"]["design"], {**b["fields"]["design"], "value": "R-LID", "source": "preset"})
        self.assertEqual(b["fields"]["material"]["source"], "user")

    def test_no_swap_without_rigid(self):
        bid = new("MK-LAKEVIEW", design="0300")
        b = data(bid)
        before = dict(b["fields"])
        server.apply_set(b, {"material": "corrugated"})
        self.assertEqual(b["fields"]["design"], before["design"])
        self.assertIsNone(server.material_swap("0300", "rigid", H.rate_card(b)))


class BoardRows(unittest.TestCase):
    def setUp(self):
        fresh_db()

    def rows(self, bid):
        v = level_board.board_view(data(bid), H)
        return v, {r["key"]: r for r in v["rigid"]["rows"]}

    def test_rows_priced_by_trial_with_rules(self):
        bid = new("MK-IVORY", design="R-BOOK", inner_dims=[200, 150, 75], quantity=1000, print_look="full")
        v, rows = self.rows(bid)
        self.assertEqual(list(rows), ["greyboard_mm", "wrap", "closure", "magnet_pairs", "insert"])     # 17 Dec (RIGID_WRAPS M1): magnet pairs
        self.assertEqual(v["ladder"], [])
        self.assertEqual([o["value"] for o in rows["greyboard_mm"]["options"]], [1.5, 2.0, 2.5])
        rec = next(o for o in rows["greyboard_mm"]["options"] if o["recommended"])
        self.assertEqual((rec["value"], rec["reason"], rec["current"]), (2.0, "for this size", True))   # ≤300 mm: 2 mm
        self.assertEqual(next(o for o in rows["wrap"]["options"] if o["recommended"])["reason"], "prints full colour")
        # the book box's magnet, or (20 Dec) the magnet with a ribbon pull where the factory offers both
        self.assertEqual([o["value"] for o in rows["closure"]["options"]], ["magnet", "magnet_ribbon"])
        b = data(bid)
        for r in rows.values():
            for o in r["options"]:
                b2 = data(bid)
                server.apply_set(b2, o["set"])
                self.assertAlmostEqual(o["price"], server.cheapest(spec.effective(b2)[0], "MK-IVORY"), places=2,
                                       msg=str(o["set"]))
        thin, thick = rows["greyboard_mm"]["options"][0], rows["greyboard_mm"]["options"][-1]
        self.assertLess(thin["price"], thick["price"])
        self.assertTrue(all(o["delta"] is not None for o in rows["insert"]["options"]))
        self.assertIsNotNone(b)

    def test_wrap_gsm_and_magnet_rows(self):                           # 17 Dec (RIGID_WRAPS W5 / M1)
        import db
        r = db.maker_get("MK-IVORY"); d = r["data"]
        d.setdefault("capability", {}).setdefault("rigid", {})["wrap_gsms"] = {"art": [128, 157]}
        db.maker_put("MK-IVORY", d, r["active"])
        bid = new("MK-IVORY", design="R-BOOK", inner_dims=[200, 150, 75], quantity=1000, print_look="full")
        _v, rows = self.rows(bid)
        self.assertEqual([o["value"] for o in rows["wrap_gsm"]["options"]], [128, 157])
        self.assertEqual([o["value"] for o in rows["magnet_pairs"]["options"]], [1, 2, 3, 4, 5, 6])
        heavy, two = rows["wrap_gsm"]["options"][1], rows["magnet_pairs"]["options"][1]
        self.assertGreater(heavy["price"], rows["wrap_gsm"]["options"][0]["price"])
        self.assertGreater(two["price"], rows["magnet_pairs"]["options"][0]["price"])
        for o in (heavy, two):                                          # each chip's price is the price the brand then gets
            b2 = data(bid)
            server.apply_set(b2, o["set"])
            self.assertAlmostEqual(o["price"], server.cheapest(spec.effective(b2)[0], "MK-IVORY"), places=2, msg=str(o["set"]))

    def test_closure_valid_per_design_and_insert_for_jewellery(self):
        bid = new("MK-IVORY", design="R-LID", inner_dims=[120, 90, 40], quantity=1000, category="jewellery")
        _v, rows = self.rows(bid)
        self.assertEqual([o["value"] for o in rows["closure"]["options"]], ["none", "ribbon", "handles"])   # magnets: flap only
        rec = next(o for o in rows["greyboard_mm"]["options"] if o["recommended"])
        self.assertEqual((rec["value"], rec["reason"]), (1.5, "for small boxes"))
        ins = next(o for o in rows["insert"]["options"] if o["recommended"])
        self.assertEqual((ins["value"], ins["reason"]), ("eva", "holds it still"))
        self.assertFalse(ins["current"])                               # an add-on: recommended, never assumed
        tap(bid, insert="eva")
        _v, rows = self.rows(bid)
        self.assertTrue(next(o for o in rows["insert"]["options"] if o["value"] == "eva")["current"])

    def test_wrap_by_look(self):
        bid = new("MK-IVORY", design="R-LID", inner_dims=[200, 150, 75], print_look="none", extras=["foil"])
        _v, rows = self.rows(bid)
        self.assertEqual(next(o for o in rows["wrap"]["options"] if o["recommended"])["value"], "texture")
        bid = new("MK-IVORY", design="R-LID", inner_dims=[200, 150, 75], board_colour="kraft")
        _v, rows = self.rows(bid)
        self.assertEqual(next(o for o in rows["wrap"]["options"] if o["recommended"])["reason"], "unbleached paper")


class ReviewLine(unittest.TestCase):
    def setUp(self):
        fresh_db()

    def test_board_line_courier_note_and_price(self):
        bid = new("MK-IVORY", design="R-BOOK", inner_dims=[200, 150, 75], quantity=1000, print_look="full",
                  finish="matte_lam", usage="courier")
        r = level_look.h_review((bid,), None, H)
        board = next(ln for ln in r["lines"] if ln["key"] == "board")
        self.assertEqual([x["key"] for x in board["rows"]], ["material", "greyboard_mm", "wrap", "closure"])
        self.assertEqual([x["phrase"] for x in board["rows"]],
                         ["Rigid", "2 mm greyboard", "printed art wrap, matte lam", "magnet"])
        self.assertEqual(r["board_text"], "Rigid · 2 mm greyboard · printed art wrap, matte lam · magnet")
        self.assertTrue(all(x["level"] == "L3" for x in board["rows"]))
        self.assertNotIn("finish", [x["key"] for ln in r["lines"] for x in ln["rows"]])   # it reads in the wrap
        self.assertIn("outer carton", r["shipper"]["note"])
        bv = server.brief_view(server.get_brief(bid))
        self.assertEqual(bv["made_of"]["text"], r["board_text"])
        self.assertAlmostEqual(r["estimate"]["landed_min"], level_board.board_view(data(bid), H)["price"], places=2)
        self.assertNotIn("corrugated", " ".join(x["phrase"] for x in board["rows"]).lower())

    def test_folded_review_unchanged(self):
        bid = new("MK-IVORY", design="0300", inner_dims=[200, 150, 75], quantity=1000, print_look="full")
        r = level_look.h_review((bid,), None, H)
        keys = [x["key"] for ln in r["lines"] for x in ln["rows"]]
        self.assertFalse(set(keys) & {"greyboard_mm", "wrap", "closure", "insert"})
        self.assertIsNone(r["board_text"])


class Chat(unittest.TestCase):
    def setUp(self):
        fresh_db()

    def test_rigid_magnetic_box_at_ivory(self):
        bid = new("MK-IVORY")
        r = say(bid, "rigid magnetic box")
        self.assertEqual(r["applied"].get("design"), "R-BOOK")
        self.assertEqual(eff(bid)["material"], "rigid")
        self.assertFalse(r["unmet"])                                   # rigid and magnet are ours here
        self.assertEqual(r["labels"], ["Rigid magnetic book box"])

    def test_rigid_at_kaveri_sets_nothing_and_offers_closest(self):
        bid = new("MK-LAKEVIEW")
        r = say(bid, "rigid magnetic box")
        self.assertEqual(r["reply"], "Lakeview Packaging doesn't make rigid boxes.")
        self.assertFalse(r["applied"])
        self.assertTrue(r["suggestions"])
        self.assertTrue(all(not s["set"]["design"].startswith("R-") for s in r["suggestions"]))
        f = data(bid).get("fields") or {}
        self.assertNotIn("family", f)
        self.assertNotIn("material", f)

    def test_ai_cannot_set_a_family_the_factory_doesnt_make(self):
        bid = new("MK-LAKEVIEW")
        b = data(bid)
        shown, no, screen = ask.shown_all("L1", b, H)
        raw = {"matches": [], "set": {"family": "rigid"}, "unmet": [{"text": "rigid magnetic box"}], "go": None}
        res = ask.resolve(raw, "L1", b, H, shown, no, screen, None)
        self.assertNotIn("family", res["applied"])                     # QA: no "Box family Rigid box" where not made
        ok = ask.resolve({**raw, "set": {"family": "mailer"}}, "L1", b, H, shown, no, screen, None)
        self.assertEqual(ok["applied"].get("family"), "mailer")

    def test_rigid_word_opens_the_family_and_words_set_rows(self):
        bid = new("MK-IVORY")
        r = say(bid, "rigid")
        self.assertEqual(r["go"], {"level": "L2", "focus": None})
        self.assertEqual((eff(bid)["family"], eff(bid)["material"]), ("rigid", "rigid"))
        bid = new("MK-IVORY", design="R-LID", inner_dims=[200, 150, 75])
        r = say(bid, "kraft paper wrap", "L3")
        self.assertEqual(eff(bid).get("wrap"), "kraft")
        r = say(bid, "add a ribbon", "L3")
        self.assertEqual(eff(bid).get("closure"), "ribbon")
        self.assertFalse(r["unmet"])
        r = say(bid, "eva foam insert", "L3")
        self.assertEqual(eff(bid).get("insert"), "eva")                # a rigid box keeps its insert

    def test_rigid_twin_from_chat_on_a_folded_box(self):
        bid = new("MK-IVORY", design="0300", inner_dims=[200, 150, 75])
        say(bid, "make it a rigid box", "L3")
        self.assertEqual((eff(bid)["design"], eff(bid)["material"]), ("R-LID", "rigid"))

    def test_book_and_hamper_words_stay_products_where_rigid_isnt_made(self):
        r = say(new("MK-LAKEVIEW"), "book box")
        self.assertEqual(r.get("usecase"), "books")
        r = say(new("MK-IVORY"), "book box")
        self.assertEqual(r["applied"].get("design"), "R-BOOK")


class ProductPath(unittest.TestCase):
    def setUp(self):
        fresh_db()

    def test_jewellery_rigid_magnetic_at_ivory(self):
        bid = new("MK-IVORY")
        r = say(bid, "jewellery box rigid magnetic")
        self.assertEqual(r.get("usecase"), "jewellery")
        e = eff(bid)
        self.assertEqual((e["design"], e["material"]), ("R-BOOK", "rigid"))
        cards = LP.view(data(bid), H)["cards"]
        self.assertTrue(cards and all(c["code"].startswith("R-") for c in cards))
        self.assertTrue(cards[0]["current"])
        v = level_board.board_view(data(bid), H)
        self.assertTrue(v["rigid"]["rows"])
        summ = LP.view(data(bid), H)["summary"]
        self.assertIn("mm greyboard", summ)
        self.assertNotIn("ply", summ)                                  # no corrugated words on a rigid box

    def test_rigid_product_at_kaveri_notes_it(self):
        bid = new("MK-LAKEVIEW")
        r = say(bid, "jewellery box rigid magnetic")
        self.assertEqual(r.get("usecase"), "jewellery")
        self.assertFalse(eff(bid)["design"].startswith("R-"))
        self.assertEqual(r["not_made_short"], "No rigid boxes here")
        self.assertNotEqual(eff(bid).get("material"), "rigid")


class Photos(unittest.TestCase):
    def test_rigid_photo_routes_to_rigid_at_ivory(self):
        import vision
        from test_vision import brief, photo
        from test_vision_v2 import v2, vbox
        bid = brief("MK-IVORY")
        r = photo(bid, {"images": [v2(box=vbox("lid_base", build="rigid", trim=["magnetic"]))]})
        e = eff(bid)
        self.assertEqual((e["design"], e.get("material")), ("R-BOOK", "rigid"))
        self.assertFalse(r["photo"]["not_made"])
        bid = brief("MK-IVORY")
        photo(bid, {"images": [v2(box=vbox("drawer", build="rigid", trim=["ribbon"]))]})
        e = eff(bid)
        self.assertEqual((e["design"], e.get("closure")), ("R-DRAW", "ribbon"))
        box = vision.rigid_box({"shape": "rigid", "family": None, "cands": ["0300"], "not_made": ["rigid box"]},
                               ["0300", "R-LID", "R-BOOK", "R-LIDF"])
        self.assertEqual(box["cands"], ["R-BOOK", "R-LID", "R-LIDF"])
        bid = brief("MK-LAKEVIEW")                                       # elsewhere: not made, closest folded box
        r = photo(bid, {"images": [v2(box=vbox("lid_base", build="rigid"))]})
        self.assertIn("We don't make rigid boxes", r["photo"]["not_made"] or r["photo"]["line"])
        self.assertNotEqual(eff(bid).get("material"), "rigid")


if __name__ == "__main__":
    unittest.main()
