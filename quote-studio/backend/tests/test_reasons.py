"""Reasons next to our recommendations (backend/reasons.py) and the copy-review backend changes.
Run from quote-studio/:  QS_QUIET=1 python3 -m unittest discover -s backend/tests -v"""
import os
import unittest

os.environ.setdefault("QS_QUIET", "1")
from test_look_ask import fresh_db, server, ask, H, brief, do_ask  # noqa: E402
import catalog  # noqa: E402
import designs  # noqa: E402
import level_board  # noqa: E402
import level_look  # noqa: E402
import level_product as LP  # noqa: E402
import pricing  # noqa: E402
import reasons  # noqa: E402
import spec  # noqa: E402
import usecases  # noqa: E402


def ok(t, r):
    t.assertLessEqual(len(r), reasons.MAX_CHARS, r)
    t.assertLessEqual(reasons.words(r), reasons.MAX_WORDS, r)


def product_brief(maker, text):
    fresh_db()
    ask._last.clear()
    bid = server.h_brief_create(None, {"maker": maker})["id"]
    ask.h_ask((bid,), {"level": "L1", "text": text}, H)
    return bid


class Grammar(unittest.TestCase):
    def test_words_count_a_number_with_its_unit_as_one(self):
        self.assertEqual(reasons.words("for 500 g–2 kg"), 2)
        self.assertEqual(reasons.words("+20 mm a side"), 3)
        self.assertEqual(reasons.words("stacks 6 high"), 3)
        self.assertEqual(reasons.words("best fit, cheapest"), 3)

    def test_a_reason_over_the_limit_is_dropped_not_cut(self):
        self.assertIsNone(reasons.fit("for very heavy export loads"))
        self.assertIsNone(reasons.fit("x" * 23))
        self.assertEqual(reasons.fit("for glass"), "for glass")

    def test_every_reason_for_every_use_case_and_factory_fits(self):
        """All use cases x all factories: every reason is at most 22 characters and 3 words."""
        n = 0
        for e in usecases.load():
            for _mid, data in catalog.DEMO_MAKERS:
                rc = pricing.full_rate_card(data)
                prints = [m for m in rc["capability"]["print_methods"] if m != "none"]
                fx = usecases.fields(e)
                br = {"fields": {k: {"value": v, "source": "preset"} for k, v in fx.items() if k in spec.FIELDS},
                      "maker_prints": prints}
                br["fields"]["product_name"]["source"] = "chat"
                eff, _ = spec.effective(br)
                f = {**br["fields"], **{k: {"value": v[0], "source": "suggested"} for k, v in spec.effective(br)[1].items()}}
                uc = {"id": e["id"], "answers": usecases.resolve(e)}
                for relaxed in (False, True):
                    for k in spec.FIELDS:
                        if k in eff:
                            r = reasons.field_reason(k, eff[k], eff, f, {**uc, "print_note": "x" if relaxed else None})
                            if r:
                                ok(self, r)
                                n += 1
                for look in ("none", "logo", "full"):
                    for r in (reasons.look_reason({**eff, "print_look": look}),
                              reasons.colour_reason({**eff, "print_look": look}, "kraft"),
                              reasons.colour_reason({**eff, "print_look": look}, "white")):
                        if r:
                            ok(self, r)
                for ply in (3, 5, 7):
                    for r in (reasons.ply_reason(eff, ply), reasons.board_reason({**eff, "ply": ply}),
                              *(reasons.flute_reason(eff, fl, ply) for fl in ("E", "B", "C", "F"))):
                        if r:
                            ok(self, r)
                for g in ("standard", "medium", "heavy"):
                    r = reasons.strength_reason(eff, g)
                    if r:
                        ok(self, r)
                for d in e["designs"]:
                    for cheapest in (False, True):
                        r = reasons.design_reason(designs.get(d["code"]), eff, cheapest)
                        if r:
                            ok(self, r)
                for d in designs.in_family(eff.get("family") or "mailer"):
                    r = reasons.design_reason(d, eff)
                    if r:
                        ok(self, r)
                s = reasons.summary(eff, designs.get(eff["design"])["name"], fields=f)
                self.assertLessEqual(len(s.split()), 20, s)
        self.assertGreater(n, 1000)

    def test_every_recommended_value_has_a_reason_and_the_brands_own_none(self):
        # founder, Dec 9: a "★ Recommended" always says why, in plain facts
        eff = {"print_look": "logo", "finish": "none", "print_sides": "outside", "ply": 3, "weight_band": "0.5-2"}
        for k in ("print_method", "print_colours", "coverage", "print_sides", "finish", "insert", "quantity_breaks",
                  "design_status"):
            r = reasons.field_reason(k, eff.get(k, "x"), eff, {})
            self.assertTrue(r, k)
            self.assertEqual(r, reasons.fit(r), k)                     # within 3 words, 22 characters
        self.assertEqual(reasons.field_reason("finish", "none", eff, {}), "lowest cost")
        self.assertEqual(reasons.field_reason("print_sides", "outside", eff, {}), "lowest cost")
        self.assertIsNone(reasons.field_reason("ply", 3, eff, {"ply": {"value": 3, "source": "user"}}))
        self.assertIsNone(reasons.field_tag("ply", eff, {"ply": {"value": 3, "source": "chat"}}))
        self.assertEqual(reasons.field_tag("quantity", eff, {}), "typical")
        self.assertEqual(reasons.field_tag("ply", eff, {}), "rec")

    def test_examples_from_the_copy_review(self):
        cand = {"product_name": "Candle in a glass jar", "category": "candles", "weight_band": "0.5-2",
                "fragility": "high", "usage": "gift", "shape": "round", "ply": 3, "flute": "B",
                "strength": "standard", "print_look": "full"}
        self.assertEqual(reasons.design_reason(designs.get("0476"), {"usage": "gift", "shape": "round"}),
                         "for round jars")
        self.assertEqual(reasons.ply_reason(cand, 3), "for 500 g–2 kg")
        self.assertEqual(reasons.flute_reason(cand, "B"), "for glass")
        self.assertEqual(reasons.strength_reason(cand, "standard"), "rated for 500 g–2 kg")
        self.assertEqual(reasons.look_reason({"usage": "courier"}, "logo"), "lowest-cost print")
        self.assertEqual(reasons.board_reason(cand), "for glass")
        self.assertEqual(reasons.typical_for({"category": "skincare", "product_name": "Skincare in a glass jar"}),
                         "typical for skincare")
        self.assertEqual(reasons.size_reason({"product_dims": [80, 80, 90], "fragility": "high"}), "+20 mm a side")
        self.assertEqual(reasons.summary(cand, "Cube mailer"), "Cube mailer, 3-ply for glass, full colour for gifting.")
        tee = {"weight_band": "lt0.5", "ply": 3, "print_look": "logo", "print_colours": 1, "usage": "courier"}
        self.assertEqual(reasons.summary(tee, "Mailer box (FEFCO 0427)"),
                         "Mailer box, 3-ply for under 500 g, 1-colour logo, lowest-cost print.")
        self.assertEqual(reasons.summary({**cand, "print_look": "logo"}, "Cube mailer", relaxed=True),
                         "Cube mailer, 3-ply for glass, logo print (full colour won't fit).")
        self.assertEqual(reasons.summary({"ply": 3, "print_look": "logo"}, "Mailer box"),
                         "Mailer box, 3-ply, 1-colour logo, lowest-cost print.")

    def test_summary_drops_look_reason_then_board_reason_over_20_words(self):
        long_name = " ".join(["Long"] * 14) + " box"
        s = reasons.summary({"ply": 3, "weight_band": "lt0.5", "print_look": "full", "usage": "gift"}, long_name)
        self.assertLessEqual(len(s.split()), 20)
        self.assertNotIn("for gifting", s)
        s = reasons.summary({"ply": 3, "print_look": "logo", "fragility": "high", "flute": "B",
                             "product_name": "jar"}, " ".join(["Long"] * 14), relaxed=True)
        self.assertIn("full colour won't fit", s)                      # the relaxed clause is never dropped

    def test_picks_order_by_swing_and_never_quantity(self):
        eff = {"design": "0427", "print_look": "logo", "ply": 3, "flute": "E"}
        p = reasons.picks({"quantity": 0.9, "board": 0.1, "print": 0.5, "design": 0.3, "size": 0.2}, eff)
        self.assertEqual([x["part"] for x in p], ["print", "design", "size"])
        self.assertEqual([x["text"] for x in p], ["logo print", "mailer box", "typical size"])
        self.assertEqual(p[0]["go"], ["L4", "look"])
        self.assertEqual(reasons.pick_text("board", eff), "3-ply E")
        # a rigid box or a mono carton never reads as a ply (the brief's made_of merged in, as brief_view does)
        self.assertEqual(reasons.pick_text("board", {**eff, "route": "rigid", "greyboard_mm": 2.0}), "2 mm greyboard")
        self.assertEqual(reasons.pick_text("board", {**eff, "route": "card", "carton_gsm": 350,
                                                     "text": "Mono carton · 350 GSM grey-back duplex"}), "350 GSM grey-back duplex")


class BoxPath(unittest.TestCase):
    def setUp(self):
        fresh_db()

    def test_brief_view_carries_tag_and_reason_for_our_values(self):
        bid = brief("MK-NANDI", weight_band="0.5-2")
        v = server.brief_view(server.get_brief(bid))
        self.assertEqual(v["fields"]["ply"]["tag"], "rec")
        self.assertEqual(v["fields"]["ply"]["reason"], "for 500 g–2 kg")
        self.assertTrue(v["fields"]["ply"]["why"])                     # the long sentence stays for the chat
        self.assertNotIn("tag", v["fields"]["quantity"])               # the brand set it: no tag
        self.assertEqual(v["fields"]["finish"]["reason"], "lowest cost")   # no finish: the cheapest choice, said so

    def test_price_range_swings_and_sidebar_picks(self):
        bid = server.h_brief_create(None, {"maker": "MK-NANDI"})["id"]
        server.h_brief_config_set((bid,), {"set": {"family": "mailer"}, "lite": True,
                                           "assume": {"design": "0427", "inner_dims": [300, 220, 90],
                                                      "quantity": 1000, "print_look": "logo"}})
        v = server.brief_view(server.get_brief(bid))
        rg = v["estimate"]["range"]
        self.assertEqual(set(rg["swings"]), set(rg["pending"]))
        picks = v["estimate"]["picks"]
        self.assertTrue(1 <= len(picks) <= 3)
        self.assertNotIn("quantity", [p["part"] for p in picks])
        sw = [rg["swings"][p["part"]] for p in picks]
        self.assertEqual(sw, sorted(sw, reverse=True))

    def test_design_cards_one_recommended_with_reason(self):
        bid = server.h_brief_create(None, {"maker": "MK-NANDI"})["id"]
        server.h_brief_config_set((bid,), {"set": {"family": "mailer", "usage": "gift", "shape": "round"}, "lite": True})
        dv = server.designs_view(server.get_brief(bid)["data"], {})
        rec = [c for c in dv["fits"] if c.get("recommended")]
        self.assertEqual(len(rec), 1)
        self.assertIs(rec[0], dv["fits"][0])
        self.assertTrue(rec[0]["reason"])
        ok(self, rec[0]["reason"])
        if any(c.get("badge") == "Lowest price" for c in dv["fits"]):
            self.assertNotEqual(rec[0]["reason"], "best fit, cheapest")

    def test_filter_change_repoints_our_design_to_the_best_match(self):
        """Fix 1: while the design is our pick, the selected card follows the ranking."""
        bid = server.h_brief_create(None, {"maker": "MK-NANDI"})["id"]
        server.h_brief_config_set((bid,), {"set": {"family": "mailer"}, "lite": True,
                                           "assume": {"design": "0427", "quantity": 1000, "print_look": "logo"}})
        b = server.h_brief_config_set((bid,), {"set": {"usage": "gift"}, "lite": True})["brief"]
        b = server.h_brief_config_set((bid,), {"set": {"shape": "round"}, "lite": True})["brief"]
        dv = server.designs_view(server.get_brief(bid)["data"], {})
        self.assertEqual(b["fields"]["design"]["source"], "preset")
        self.assertEqual(b["effective"]["design"], dv["fits"][0]["code"])
        server.h_brief_config_set((bid,), {"set": {"design": "0427"}, "lite": True})          # the brand's own pick stays
        b = server.h_brief_config_set((bid,), {"set": {"fragility": "low"}, "lite": True})["brief"]
        self.assertEqual(b["effective"]["design"], "0427")

    def test_gift_gets_full_colour_before_the_brand_picks_a_look(self):
        """Fix 3: the assumed print look follows the purpose (spec.TYPICAL)."""
        self.assertEqual(server.typical_look({"usage": "gift"}), "full")
        self.assertEqual(server.typical_look({"usage": "courier"}), "logo")
        self.assertEqual(server.typical_look({}), "logo")
        self.assertEqual(server.h_catalog(None, None)["typical"]["retail"]["print_look"], "full")
        self.assertEqual(server.typical_look({"usage": "gift"}, {"maker_prints": ["flexo"]}), "logo")
        bid = server.h_brief_create(None, {"maker": "MK-NANDI"})["id"]     # flexo only: a gift box still prices
        server.h_brief_config_set((bid,), {"set": {"usage": "gift", "family": "mailer"}, "lite": True,
                                           "assume": {"design": "0427", "print_look": "full", "quantity": 1000}})
        b = server.get_brief(bid)["data"]
        self.assertEqual(b["fields"]["print_look"]["value"], "logo")
        self.assertTrue(server.designs_view(b, {})["fits"])
        fam = server.families_view(b)["families"]
        self.assertIn("shipping", [f["key"] for f in fam])

    def test_fragile_small_box_gets_b_flute(self):
        """Fix 5: the box path picks B for a fragile product, like the product path."""
        _, sug = spec.effective({"fields": {"design": {"value": "0427", "source": "user"},
                                            "fragility": {"value": "high", "source": "user"},
                                            "inner_dims": {"value": [200, 150, 100], "source": "user"}}})
        self.assertEqual(sug["flute"][0], "B")
        _, sug = spec.effective({"fields": {"design": {"value": "0427", "source": "user"},
                                            "inner_dims": {"value": [200, 150, 100], "source": "user"}}})
        self.assertEqual(sug["flute"][0], "E")

    def test_board_chips_carry_reasons_and_no_hedges(self):
        d = level_board.h_board((brief("MK-NANDI", weight_band="0.5-2"),), None, H)
        ply = next(o for o in d["finetune"]["plies"] if o["recommended"])
        self.assertEqual(ply["reason"], "for 500 g–2 kg")
        self.assertTrue(ply["desc"].startswith("Up to "))
        grade = next(o for o in d["finetune"]["grades"] if o["recommended"])
        self.assertNotIn("on 3-ply", grade["desc"])
        self.assertNotIn("disclaimer", d)
        self.assertNotIn("reasons", d["recommend"])
        self.assertTrue(all("why" not in c for c in d["ladder"]))
        self.assertFalse(any("Priced" in n for n in d["notes"]))
        d = level_board.h_board((brief("MK-NANDI"),), None, H)            # weight unset: no note (the weight row is right there)
        self.assertEqual(d["notes"], [])

    def test_look_tile_recommends_our_print_look(self):
        bid = server.h_brief_create(None, {"maker": "MK-NANDI"})["id"]
        server.h_brief_config_set((bid,), {"set": {"family": "mailer"}, "lite": True,
                                           "assume": {"design": "0427", "inner_dims": [300, 220, 90], "quantity": 1000,
                                                      "print_look": "logo"}})
        g = level_look.h_look((bid,), {}, H)["groups"][0]
        logo = next(o for o in g["options"] if o["value"] == "logo")
        self.assertTrue(logo["recommended"])
        self.assertEqual(logo["reason"], "lowest-cost print")
        self.assertNotIn("line", g)
        g = level_look.h_look((brief("MK-NANDI"),), {}, H)["groups"][0]   # the brand chose it: no tag
        self.assertFalse(any(o.get("recommended") for o in g["options"]))

    def test_review_rows_merge_and_hide(self):
        bid = brief("MK-NANDI", design="0427")
        rows = {x["key"]: x for c in level_look.h_review((bid,), {}, H)["cards"] for x in c["rows"]}
        self.assertNotIn("family", rows)
        self.assertEqual(rows["design"]["text"], "Mailer box")
        self.assertEqual(rows["print_look"]["label"], "Print")
        self.assertEqual(rows["print_look"]["text"], "Logo, 1 colour")
        self.assertNotIn("print_colours", rows)
        self.assertNotIn("why", rows["ply"])

    def test_chat_copy(self):
        r = do_ask(brief("MK-NANDI"), "L4", "matte finish")
        self.assertNotIn("price may change", r["reply"])


class ProductPathReasons(unittest.TestCase):
    def test_presets_are_ours_and_answers_are_theirs(self):
        """Fix 6: the entry's defaults are preset (Typical), what the brand said or tapped is chat."""
        bid = product_brief("MK-KAVERI", "candles in glass jars")
        f = server.get_brief(bid)["data"]["fields"]
        self.assertEqual(f["product_name"]["source"], "chat")
        for k in ("usage", "weight_band", "fragility", "product_dims", "items_per_box"):
            self.assertEqual(f[k]["source"], "preset", k)
        bid = product_brief("MK-KAVERI", "4 candles in 200 ml jars per box")
        f = server.get_brief(bid)["data"]["fields"]
        self.assertEqual(f["items_per_box"]["source"], "chat")
        self.assertEqual(f["product_dims"]["source"], "chat")
        self.assertEqual(f["usage"]["source"], "preset")
        LP.h_product_set((bid,), {"answers": {"fragility": "low"}}, H)
        f = server.get_brief(bid)["data"]["fields"]
        self.assertEqual(f["fragility"]["source"], "chat")
        self.assertEqual(f["items_per_box"]["source"], "chat")       # earlier answers stay theirs

    def test_view_summary_size_reason_and_weight_sum(self):
        bid = product_brief("MK-KAVERI", "candles in glass jars")
        v = LP.view(server.get_brief(bid)["data"], H)
        self.assertEqual(v["summary"], "Cube mailer, 3-ply for glass, full colour for gifting.")
        q = {x["key"]: x for x in v["questions"]}
        self.assertEqual(q["box_inner"]["reason"], "fits 1 jar")
        self.assertEqual(q["weight"]["typical_text"], "≈ 430 g")

    def test_board_recommendation_follows_the_product(self):
        """Fix 2: the ★ on Board options is the board "Your box" chose."""
        bid = product_brief("MK-KAVERI", "candles in glass jars")
        b = server.get_brief(bid)["data"]
        d = level_board.h_board((bid,), None, H)
        eff, _ = spec.effective(b)
        rec = next(o for o in d["finetune"]["flutes"] if o["recommended"])
        self.assertEqual(rec["value"], eff["flute"])
        self.assertEqual(rec["reason"], "for glass")


if __name__ == "__main__":
    unittest.main()


class ReviewLines(unittest.TestCase):
    """Review as three lines (BOX / BOARD / LOOK & ORDER) with joining words, and each value's jump target."""

    def _lines(self, bid):
        r = level_look.h_review((bid,), {}, H)
        return r, {ln["key"]: ln for ln in r["lines"]}

    def test_box_path_lines_phrases_and_targets(self):
        bid = brief("MK-KAVERI", design="0427")
        r, ln = self._lines(bid)
        self.assertEqual([x["key"] for x in r["lines"]], ["box", "board", "look"])
        self.assertEqual([x["label"] for x in r["lines"]], ["Box", "Board", "Look & order"])
        rows = {x["key"]: x for x in r["lines"][0]["rows"] + r["lines"][1]["rows"] + r["lines"][2]["rows"]}
        self.assertEqual(ln["box"]["rows"][0]["key"], "design")           # the box name leads
        self.assertTrue(rows["inner_dims"]["phrase"].endswith("in inside"))
        self.assertEqual((rows["inner_dims"]["level"], rows["inner_dims"]["focus"]), ("L3", "size"))
        self.assertEqual((rows["quantity"]["level"], rows["quantity"]["focus"]), ("review", "quantity"))   # Review's chips
        self.assertEqual((rows["design"]["level"], rows["design"]["focus"]), ("L2", "design"))
        self.assertEqual((rows["ply"]["level"], rows["ply"]["focus"]), ("L3", "ply"))
        self.assertEqual(rows["print_look"]["level"], "L4")
        self.assertIn("GSM", rows["strength"]["phrase"])
        self.assertEqual(rows["quantity"]["phrase"], rows["quantity"]["text"])
        self.assertIn(rows["board_colour"]["phrase"], ("brown kraft", "white top"))
        self.assertIsInstance(r["recommended"], bool)
        # the old cards stay for other screens, with the same rows
        self.assertEqual(sum(len(c["rows"]) for c in r["cards"]), sum(len(x["rows"]) for x in r["lines"]))  # no product here

    def test_no_finish_shows_only_where_the_factory_offers_one(self):
        bid = brief("MK-IVORY", design="0427")             # laminates: "no finish" is a choice
        server.h_brief_patch((bid,), {"fields": {"print_look": "full"}})
        rows = {x["key"]: x for ln in level_look.h_review((bid,), {}, H)["lines"] for x in ln["rows"]}
        if "finish" in rows:
            self.assertEqual(rows["finish"]["phrase"], "no finish")
        self.assertEqual(rows["print_sides"]["phrase"], "printed outside")
        rows = {x["key"]: x for ln in level_look.h_review((brief("MK-NANDI"),), {}, H)["lines"] for x in ln["rows"]}
        self.assertNotIn("finish", rows)                     # Nandi has none

    def test_product_path_jumps_to_your_box_and_names_the_product(self):
        bid = product_brief("MK-KAVERI", "candles in glass jars")
        r, ln = self._lines(bid)
        box = ln["box"]["rows"]
        keys = [x["key"] for x in box]
        self.assertEqual(keys[:2], ["design", "items_per_box"])      # the product and its count are one value
        self.assertEqual(keys[2], "usage")
        rows = {x["key"]: x for x in box}
        self.assertTrue(rows["items_per_box"]["phrase"].startswith("for candles"))
        self.assertTrue(rows["items_per_box"]["phrase"].endswith(", 1 per box"))
        self.assertEqual((rows["items_per_box"]["level"], rows["items_per_box"]["focus"]), ("P", "items_per_box"))
        self.assertEqual(rows["design"]["level"], "P")
        self.assertEqual((rows["inner_dims"]["level"], rows["inner_dims"]["focus"]), ("P", "size"))
        self.assertEqual(rows["usage"]["phrase"], "as a gift")
        q = next(x for x in ln["look"]["rows"] if x["key"] == "quantity")
        self.assertEqual((q["level"], q["focus"]), ("review", "quantity"))      # Review's chips (SPEC 3)
        self.assertEqual(ln["board"]["rows"][0]["level"], "L3")

    def test_optional_values_get_a_phrase(self):
        bid = brief("MK-KAVERI", design="0427")
        server.h_brief_patch((bid,), {"fields": {"pincode": "560001", "needed_in_days": 12}})
        opt = {o["key"]: o for o in level_look.h_review((bid,), {}, H)["optional"]}
        self.assertEqual(opt["pincode"]["phrase"], "deliver to 560001")
        self.assertEqual(opt["needed_in_days"]["phrase"], "needed in 12 days")
        self.assertNotIn("phrase", opt["artwork"])


class NoBareRecommended(unittest.TestCase):
    """Founder, Dec 9: every '★ Recommended' on Material & size, Look & order and the design cards says why."""

    def setUp(self):
        fresh_db()

    def test_every_recommended_option_has_a_reason(self):
        def bare(x, path=""):
            out = []
            if isinstance(x, dict):
                if x.get("recommended") is True and ("value" in x or "code" in x) and not x.get("reason") \
                        and ".ladder" not in path:
                    out.append(path)
                for k, v in x.items():
                    out += bare(v, f"{path}.{k}")
            elif isinstance(x, list):
                for i, v in enumerate(x):
                    out += bare(v, f"{path}[{i}]")
            return out
        for mk, _ in catalog.DEMO_MAKERS:
            for extra in ({}, {"print_look": "full"}, {"weight_band": "2-7", "usage": "bulk"}):
                bid = brief(mk, **extra)
                for name, got in (("board", level_board.h_board((bid,), None, H)),
                                  ("look", level_look.h_look((bid,), {}, H)),
                                  ("designs", server.designs_view(server.get_brief(bid)["data"], {}))):
                    self.assertEqual(bare(got), [], f"{mk} {extra} {name}")
