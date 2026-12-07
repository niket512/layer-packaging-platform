"""Engine and API tests. Run from quote-studio/:  python3 -m unittest discover -s backend/tests -v"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""          # tests run the rules-only chat

import catalog  # noqa: E402
import db  # noqa: E402
import dieline  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402
import spec  # noqa: E402

LITHO = dict(catalog.DEMO_MAKERS)["MK-KAVERI"]
REF = {"style": "mailer", "inner_dims": [309, 223, 49], "ply": 3, "flute": "E", "print_method": "offset",
       "print_colours": 4, "finish": "gloss_lam", "quantity": 1000}
ACTUAL = {1000: {"box": 17, "printing": 3, "finish": 3.5}, 5000: {"box": 16.5, "printing": 1.5, "finish": 3.5},
          10000: {"box": 16, "printing": 1.4, "finish": 3.5}}


class Dieline(unittest.TestCase):
    def test_all_styles(self):
        for style in dieline.STYLES:
            for dims, fl in (([312, 226, 52], "E"), ([400, 300, 250], "B"), ([60, 40, 120], "none")):
                g = dieline.generate(style, dims, fl)
                self.assertGreater(g["cut_m"], 0)
                self.assertGreater(g["crease_m"], 0)
                self.assertLessEqual(g["net_m2"], g["blank_m2"])
                self.assertGreater(g["net_m2"], 0.4 * g["blank_m2"] if style != "mailer" else 0.2 * g["blank_m2"])
                for s in g["segments"]:
                    self.assertIn(s[4], ("cut", "crease"))

    def test_reference_mailer_fits_23x25(self):
        g = dieline.generate("mailer", [309, 223, 49], "E")
        lay = dieline.best_layout(*g["blank_mm"], 584.2, 635, 584.2, 635, gap=6, trim=8, gripper=10)
        self.assertEqual(lay["ups"], 1)

    def test_rsc_blank_formula(self):
        g = dieline.generate("rsc", [300, 200, 150], "B")
        L, W, H, t = 300, 200, 150, 3
        self.assertAlmostEqual(g["blank_mm"][0], 2 * (L + t) + 2 * (W + t) + 35, delta=1)
        self.assertAlmostEqual(g["blank_mm"][1], (H + 2 * t) + (W + 2 * t), delta=1)


class Pricing(unittest.TestCase):
    def test_reproduces_real_itemised_quote(self):
        q = pricing.quote(REF, LITHO, breaks=[1000, 5000, 10000])
        self.assertTrue(q["can_make"])
        self.assertEqual(q["layout"].get("standard_sheet_in"), [23, 25])
        for b in q["breaks"]:
            lines = {l["key"]: l["per_box"] for l in b["lines"]}
            for k, v in ACTUAL[b["qty"]].items():
                self.assertLess(abs(lines[k] / v - 1), 0.10, f"{k} at {b['qty']}: {lines[k]} vs {v}")
            # per-job wastage (set-up sheets) + 3% corrugator trim: the honest model, no flat-% shortcut. Fitted to
            # this one real quote: +6.3% at 1k (set-up sheets weigh most on short runs), within 1% at 5k and 10k
            tol = 0.07 if b["qty"] <= 1000 else 0.02
            self.assertLess(abs(b["per_box"] / sum(ACTUAL[b["qty"]].values()) - 1), tol)
            ot = {o["key"]: o["inr"] for o in b["tooling_est"]}
            self.assertLess(abs(ot["die"] / 5000 - 1), 0.10)
            self.assertEqual(ot["plates"], 3200)

    def test_price_falls_with_quantity(self):
        q = pricing.quote(REF, LITHO, breaks=[500, 1000, 5000])
        pb = [b["per_box"] for b in q["breaks"]]
        self.assertEqual(pb, sorted(pb, reverse=True))

    def test_cannot_and_review(self):
        corr = dict(catalog.DEMO_MAKERS)["MK-NANDI"]
        q = pricing.quote(REF, corr)
        self.assertFalse(q["can_make"])
        q = pricing.quote({**REF, "quantity": 100}, LITHO)
        self.assertEqual(q["status_hint"], "needs_review")

    def test_weight_method_and_tooling_spread(self):
        # die and plates are never charged (founder, 8 Dec): not as a one-time line, not spread into the box price
        rc = pricing.deep_merge(LITHO, {"method": "weight", "commercial": {"tooling": "spread"}})
        q = pricing.quote(REF, rc)
        self.assertEqual((q["selected"]["one_time"], q["selected"]["one_time_total"]), ([], 0))
        self.assertFalse(any(l["key"] == "tooling" for l in q["selected"]["lines"]))
        self.assertEqual(q["selected"]["landed_per_box"], q["selected"]["per_box"])

    def test_short_run_does_not_buy_a_giant_die(self):
        q = pricing.quote({"style": "mailer", "inner_dims": [150, 100, 50], "print_method": "flexo",
                           "print_colours": 1, "quantity": 100}, LITHO, breaks=[100])
        self.assertEqual(q["layout"]["ups"], 1)
        self.assertLess(sum(o["inr"] for o in q["selected"]["tooling_est"]), 6000)

    def test_ply_flute_and_weight_method(self):
        q = pricing.quote({"style": "rsc", "inner_dims": [300, 200, 150], "ply": 3, "flute": "BC"}, {})
        self.assertEqual(q["spec"]["flute"], "B")
        q = pricing.quote({"style": "rsc", "inner_dims": [300, 200, 150], "quantity": 1000}, {"method": "weight"})
        # priced on the whole blank rectangle (research/structure item 2); the box weight shown stays net
        blank_kg = q["geometry"]["blank_m2"] * q["board"]["kg_m2"]
        self.assertAlmostEqual(q["selected"]["per_box"], blank_kg * 70, delta=0.1)
        self.assertAlmostEqual(q["selected"]["weight_kg_box"], q["geometry"]["net_m2"] * q["board"]["kg_m2"], delta=0.001)

    def test_every_style_and_feature(self):
        rc = {"capability": {"styles": list(pricing.CUT_ROUTES)},
              "operations": {k: {"offered": True} for k in pricing.DEFAULT_RATE_CARD["operations"]}}
        for st in pricing.CUT_ROUTES:
            plain = pricing.quote({"style": st, "inner_dims": [300, 200, 150], "quantity": 1000}, rc)
            feat = pricing.quote({"style": st, "inner_dims": [300, 200, 150], "quantity": 1000,
                                  "features": ["window", "handle_holes", "vents"]}, rc)
            self.assertTrue(plain["can_make"] and feat["can_make"], st)
            if feat["geometry"]["cutouts"]:
                self.assertGreater(feat["selected"]["landed_per_box"], plain["selected"]["landed_per_box"], st)

    def test_cheapest_cutting_route(self):
        rc = {"operations": {"digital_cut": {"offered": True}}}
        small = pricing.quote({"style": "mailer", "inner_dims": [250, 180, 80], "quantity": 100}, rc, breaks=[100])
        big = pricing.quote({"style": "mailer", "inner_dims": [250, 180, 80], "quantity": 10000}, rc, breaks=[10000])
        self.assertEqual(small["route"], "digital_cut")
        self.assertEqual(big["route"], "die_cut")

    def test_operations_gate_styles(self):
        rc = {"capability": {"styles": ["crash_lock", "tuck_end"]}, "operations": {"side_glue": {"offered": False}}}
        q = pricing.quote({"style": "crash_lock", "inner_dims": [150, 80, 200]}, rc)
        self.assertIn("No lock-bottom gluing", q["cannot"])
        q = pricing.quote({"style": "mailer", "inner_dims": [250, 180, 80], "features": ["window"]},
                          {"operations": {"window_patch": {"offered": False}}})
        self.assertIn("No window patching", q["cannot"])
        self.assertEqual(pricing.styles_ready(pricing.full_rate_card(rc)), [])

    def test_bought_sheets_and_grades(self):
        base = {"style": "rsc", "inner_dims": [300, 200, 150], "quantity": 1000}
        reels = pricing.quote(base, {"board_source": "reels"})
        sheets = pricing.quote(base, {"board_source": "sheets", "board_rates": {"ply_3": 10}})
        both = pricing.quote(base, {"board_source": "both", "board_rates": {"ply_3": 10}})
        self.assertEqual(sheets["board_source"], "sheets")
        self.assertEqual(both["board_source"], "sheets")
        self.assertLess(sheets["selected"]["per_box"], reels["selected"]["per_box"])
        heavy = pricing.quote({**base, "strength": "heavy"}, {})
        self.assertGreater(heavy["selected"]["per_box"], reels["selected"]["per_box"])
        self.assertIn("22 BF", " ".join(l["role"] for l in heavy["board"]["layers"]))

    def test_repeat_order_skips_tooling(self):
        sp = {"style": "mailer", "inner_dims": [250, 180, 80], "quantity": 1000, "print_method": "flexo"}
        new = pricing.quote(sp, LITHO)
        rep = pricing.quote({**sp, "design_status": "repeat"}, LITHO)
        self.assertGreater(sum(o["inr"] for o in new["selected"]["tooling_est"]), 0)
        self.assertEqual(sum(o["inr"] for o in rep["selected"]["tooling_est"]), 0)
        self.assertEqual(new["selected"]["one_time_total"], 0)                # never charged either way
        self.assertIn("Reorder: confirm you hold the die and plates", rep["review"])

    def test_calibration(self):
        pricing.CALIBRATION_ON = True
        self.addCleanup(setattr, pricing, "CALIBRATION_ON", False)
        r = pricing.calibrate(REF, LITHO, 30.0)
        self.assertTrue(r["ok"])
        rc = pricing.deep_merge(LITHO, {"calibration": {"factor": r["factor"]}})
        q = pricing.quote(REF, rc, breaks=[1000])
        self.assertAlmostEqual(q["selected"]["per_box"], 30.0, delta=0.15)


    def test_saved_factor_ignored_while_calibration_off(self):
        rc = pricing.deep_merge(LITHO, {"calibration": {"factor": 1.5}})
        a, b = pricing.quote(REF, LITHO, breaks=[1000]), pricing.quote(REF, rc, breaks=[1000])
        self.assertEqual(a["selected"]["per_box"], b["selected"]["per_box"])


class Parser(unittest.TestCase):
    def test_free_text(self):
        up = spec.parse_text("2 glass jars of face cream, 25x18x8 cm, 1000 boxes, 2 colour logo, matte, Bengaluru 560034")
        self.assertEqual(up["product_dims"], [250, 180, 80])
        self.assertEqual(up["quantity"], 1000)
        self.assertEqual(up["print_look"], "logo")
        self.assertEqual(up["print_colours"], 2)
        self.assertEqual(up["finish"], "matte_lam")
        self.assertEqual(up["items_per_box"], 2)
        self.assertEqual(up["fragility"], "high")
        self.assertEqual(up["category"], "skincare")
        self.assertEqual(up["city"], "Bengaluru")
        self.assertEqual(up["pincode"], "560034")

    def test_no_false_categories(self):
        for t in ("We are ordering boxes during diwali", "We sell on Flipkart", "Our Facebook page", "our online store"):
            up = spec.parse_text(t)
            self.assertNotIn("category", up, t)
            self.assertNotEqual(up.get("usage"), "retail", t)

    def test_inside_and_outer(self):
        self.assertEqual(spec.parse_text("box inside 12 x 10 x 4 in")["inner_dims"], [304.8, 254.0, 101.6])
        self.assertEqual(spec.parse_text("OD 312 x 226 x 52 mm")["inner_dims"], [309, 223, 49])
        self.assertEqual(spec.parse_text("1k", "quantity")["quantity"], 1000)
        self.assertNotIn("quantity", spec.parse_text("candles in glass jars, about 800 g each"))   # a weight, not 80 boxes
        self.assertEqual(spec.parse_text("about 2000 of them")["quantity"], 2000)


def fresh_db():
    d = tempfile.mkdtemp()
    db.UPLOADS = Path(d) / "uploads"           # keep test images out of the real data/uploads
    db.init(Path(d) / "t.db")
    for mid, data in catalog.DEMO_MAKERS:
        db.maker_put(mid, data)


class Flow(unittest.TestCase):
    def setUp(self):
        fresh_db()

    def test_rules_only_conversation_to_confirmed_quote(self):
        b = server.h_brief_create(None, {})
        bid = (b["id"],)
        self.assertEqual(b["slot"], "start")
        b = server.h_brief_chat(bid, {"action": {"slot": "start", "value": "preset:skincare_glass"}})
        self.assertEqual(b["slot"], "essentials")
        self.assertIn("assumed", b["messages"][-1]["text"])
        b = server.h_brief_chat(bid, {"action": {"slot": "essentials", "value": {
            "size": {"mode": "product", "l": 6, "w": 6, "h": 5.5, "unit": "cm"}, "items": 2,
            "quantity": 1000, "look": "full"}}})
        self.assertEqual(b["slot"], "quote")                    # price after two taps
        self.assertTrue(b["estimate"]["can_make"] >= 1)
        self.assertIn("landed_min", b["estimate"])
        opts = b["messages"][-1]["options"]
        self.assertEqual(opts["kind"], "assumptions")
        mine = {a["key"]: a["assumed"] for a in opts["items"]}
        self.assertFalse(mine["quantity"])                      # confirmed in the card, even at the preset value
        self.assertFalse(mine["inner_dims"])
        self.assertTrue(mine["style"])
        self.assertEqual(b["effective"]["insert"], "none")      # never assumed, even for 2 glass jars
        b = server.h_brief_chat(bid, {"action": {"slot": "quote", "value": "change:style"}})
        items = b["messages"][-1]["options"]["items"]
        self.assertTrue(all("price" in it for it in items))
        b = server.h_brief_chat(bid, {"action": {"slot": "choose", "value": "mailer"}})
        self.assertEqual(b["fields"]["style"]["source"], "user")
        b = server.h_brief_chat(bid, {"action": {"slot": "quote", "value": "__submit__"}})
        self.assertTrue(b["quotes"])
        self.assertEqual(b["slot"], "after")
        self.assertEqual(b["effective"]["print_method"], "offset")
        qid = b["quotes"][0]["id"]
        inbox = server.h_maker_quotes(("MK-KAVERI",), None)
        self.assertTrue(any(q["id"] == qid for q in inbox))
        r = server.h_quote_action((qid,), {"action": "adjust", "lines": {"box": 20}, "note": "Board upgraded"})
        self.assertEqual(r["status"], "adjusted")
        b = server.h_brief_get(bid, None)
        self.assertEqual(b["quotes"][0]["lines"][0]["per_box"], 20)

    def test_box_type_path_asks_weight_and_typed_size_without_unit(self):
        b = server.h_brief_create(None, {})
        bid = (b["id"],)
        b = server.h_brief_chat(bid, {"action": {"slot": "start", "value": "style:rsc"}})
        o = b["messages"][-1]["options"]
        self.assertEqual(o["size"]["mode"], "inside")
        self.assertIsNotNone(o["weight"])                       # nothing tells us the weight on this path
        b = server.h_brief_create(None, {})
        bid = (b["id"],)
        b = server.h_brief_chat(bid, {"text": "candle jars 8 x 8 x 10, 1000 boxes, logo print"})
        self.assertEqual(b["slot"], "unit")
        b = server.h_brief_chat(bid, {"action": {"slot": "unit", "value": "in"}})
        self.assertEqual(b["fields"]["product_dims"]["value"], [203.2, 203.2, 254.0])
        self.assertEqual(b["slot"], "quote")                    # typed everything: straight to the price

    def test_live_preview_saves_nothing(self):
        b = server.h_brief_create(None, {})
        bid = (b["id"],)
        server.h_brief_chat(bid, {"action": {"slot": "start", "value": "style:mailer"}})
        p = server.h_brief_preview(bid, {"action": {"slot": "essentials", "value": {
            "size": {"mode": "inside", "l": 25, "w": 18, "h": 8, "unit": "cm"}, "quantity": 500, "look": "logo",
            "weight": "0.5to2"}}})
        self.assertEqual(p["geometry"]["inner_mm"], [250.0, 180.0, 80.0])
        self.assertTrue(p["estimate"]["can_make"] >= 1)
        b = server.h_brief_get(bid, None)
        self.assertNotIn("inner_dims", {k for k, f in b["fields"].items() if f["source"] == "user"})
        self.assertEqual(b["slot"], "essentials")

    def test_price_panel_reprices_and_saves(self):
        b = server.h_brief_create(None, {})
        bid = (b["id"],)
        server.h_brief_chat(bid, {"action": {"slot": "start", "value": "preset:gift_set"}})
        server.h_brief_chat(bid, {"action": {"slot": "essentials", "value": {
            "size": {"mode": "inside", "l": 7, "w": 4, "h": 4, "unit": "in"}, "quantity": 1000, "look": "full"}}})
        c = server.h_brief_config(bid, None)
        rows = {r["key"]: r for r in c["rows"]}
        self.assertEqual(rows["inner_dims"]["value"], [17.8, 10.2, 10.2])
        mailer = next(o for o in rows["style"]["options"] if o["value"] == "mailer")
        self.assertIsNotNone(mailer["price"])
        r = server.h_brief_config_set(bid, {"key": "style", "value": "mailer"})
        self.assertAlmostEqual(r["config"]["estimate"]["landed_min"], mailer["price"], places=2)
        self.assertEqual(r["brief"]["fields"]["style"]["source"], "user")
        r = server.h_brief_config_set(bid, {"key": "inner_dims", "value": {"l": 20, "w": 12, "h": 10, "unit": "cm"}})
        self.assertEqual(r["brief"]["effective"]["inner_dims"], [200.0, 120.0, 100.0])
        with self.assertRaises(server.ApiError):
            server.h_brief_config_set(bid, {"key": "style", "value": "nonsense"})

    def test_instant_quotes_per_factory_and_retired_demo_makers(self):
        db.maker_put("MK-LITHO", {"profile": {"name": "old"}})
        server.seed()
        self.assertIsNone(db.maker_get("MK-LITHO"))
        b = {"fields": {}}
        spec.set_fields(b, {"style": "mailer", "inner_dims": [250, 180, 80], "quantity": 500, "print_look": "logo"}, "user")
        e = server.estimate(spec.effective(b)[0])
        self.assertGreaterEqual(len(e["quotes"]), 4)
        prices = [q["landed_per_box"] for q in e["quotes"] if not q["below_moq"]]
        self.assertEqual(prices, sorted(prices))
        self.assertTrue(all(q["maker"]["name"] for q in e["quotes"]))
        self.assertEqual(len(e["quotes"]) + len(e["cannot"]), e["factories"])

    def test_printed_lid_and_base_is_two_trays(self):
        sp = {"style": "telescope", "inner_dims": [300, 220, 100], "quantity": 500, "print_method": "offset",
              "print_colours": 4, "finish": "matte_lam", "ply": 3, "flute": "E"}
        q = pricing.quote(sp, dict(catalog.DEMO_MAKERS)["MK-IVORY"])
        self.assertTrue(q["can_make"])
        self.assertEqual(q["geometry"]["form"], "trays")
        plain = pricing.quote({**sp, "print_method": "none", "finish": "none"}, dict(catalog.DEMO_MAKERS)["MK-NANDI"])
        self.assertIsNone(plain["geometry"]["form"])

    def test_one_factory_in_scope_recommends_what_it_makes(self):
        b = server.h_brief_create(None, {"maker": "MK-NANDI"})
        bid = (b["id"],)
        self.assertEqual(b["maker"]["id"], "MK-NANDI")
        styles = [x["value"] for x in b["messages"][-1]["options"]["styles"]]
        self.assertNotIn("tuck_end", styles)                          # only boxes Nandi makes
        server.h_brief_chat(bid, {"action": {"slot": "start", "value": "preset:skincare_glass"}})
        b = server.h_brief_chat(bid, {"action": {"slot": "essentials", "value": {
            "size": {"mode": "product", "l": 6, "w": 6, "h": 5.5, "unit": "cm"}, "items": 2,
            "quantity": 1000, "look": "full"}}})
        self.assertEqual(b["slot"], "recommend")                      # Nandi has no offset press; purpose known
        recs = b["messages"][-1]["options"]["items"]
        self.assertTrue(recs and all(r["price"] for r in recs))
        self.assertEqual(recs[0]["value"].get("print_look"), "logo")
        p = server.h_brief_preview(bid, {"action": {"slot": "recommend", "value": recs[0]["value"]}})
        self.assertTrue(p["estimate"]["can_make"])
        b = server.h_brief_chat(bid, {"action": {"slot": "recommend", "value": recs[0]["value"]}})
        self.assertEqual(b["slot"], "quote")
        self.assertEqual([q["maker"]["id"] for q in b["estimate"]["quotes"]], ["MK-NANDI"])
        self.assertAlmostEqual(b["estimate"]["landed_min"], recs[0]["price"], places=2)
        b = server.h_brief_chat(bid, {"action": {"slot": "quote", "value": "__submit__"}})
        self.assertEqual([q["maker"]["id"] for q in b["quotes"]], ["MK-NANDI"])

    def test_purpose_asked_then_switching_factory_rechecks(self):
        b = server.h_brief_create(None, {"maker": "MK-KAVERI"})
        bid = (b["id"],)
        b = server.h_brief_chat(bid, {"text": "lid and base box, full colour, 30 x 22 x 10 cm inside, 500 boxes"})
        self.assertEqual(b["slot"], "purpose")
        b = server.h_brief_chat(bid, {"action": {"slot": "purpose", "value": "gift"}})
        self.assertEqual(b["slot"], "recommend")
        self.assertTrue(b["messages"][-1]["options"]["items"])
        b = server.h_brief_patch(bid, {"maker_id": "MK-IVORY"})       # Ivory makes it as asked
        self.assertEqual(b["slot"], "quote")
        self.assertIn("Ivory Lane", b["messages"][-1]["text"])

    def test_named_box_not_made_asks_purpose_before_size(self):
        b = server.h_brief_create(None, {"maker": "MK-KAVERI"})
        bid = (b["id"],)
        b = server.h_brief_chat(bid, {"text": "I want a lid and base box"})
        self.assertEqual(b["slot"], "purpose")                         # before size and quantity
        b = server.h_brief_chat(bid, {"action": {"slot": "purpose", "value": "gift"}})
        self.assertEqual(b["slot"], "recommend")
        items = b["messages"][-1]["options"]["items"]
        self.assertTrue(items and all(r["price"] for r in items))      # priced on a typical box
        self.assertIn("typical", b["messages"][-1]["text"])
        b = server.h_brief_chat(bid, {"action": {"slot": "recommend", "value": items[0]["value"]}})
        self.assertEqual(b["slot"], "essentials")
        self.assertEqual(b["effective"]["style"], items[0]["style"])
        self.assertIsNone(b["effective"].get("inner_dims"))            # the typical size was only for pricing

    def test_dont_see_my_box_starts_from_purpose(self):
        b = server.h_brief_create(None, {"maker": "MK-NANDI"})
        bid = (b["id"],)
        styles = b["messages"][-1]["options"]["styles"]
        self.assertTrue(all("best_for" in x for x in styles))
        b = server.h_brief_chat(bid, {"action": {"slot": "start", "value": "purpose"}})
        self.assertEqual(b["slot"], "purpose")
        b = server.h_brief_chat(bid, {"action": {"slot": "purpose", "value": "bulk"}})
        self.assertEqual(b["slot"], "recommend")
        self.assertTrue(b["messages"][-1]["options"]["items"])

    def test_wrong_box_for_purpose_offers_better_or_keep(self):
        ess = {"size": {"mode": "inside", "unit": "cm", "l": 25, "w": 18, "h": 8}, "quantity": 500, "look": "logo"}
        b = server.h_brief_create(None, {"maker": "MK-LAKEVIEW"})
        bid = (b["id"],)
        b = server.h_brief_chat(bid, {"action": {"slot": "start", "value": "style:rsc"}})
        self.assertTrue(b["messages"][-1]["options"]["purpose"])      # purpose sits in the essentials card
        b = server.h_brief_chat(bid, {"action": {"slot": "essentials", "value": {**ess, "purpose": "gift"}}})
        self.assertEqual(b["slot"], "recommend")
        keep = [r for r in b["messages"][-1]["options"]["items"] if r.get("keep")]
        self.assertEqual(keep[0]["style"], "rsc")
        b = server.h_brief_chat(bid, {"action": {"slot": "recommend", "value": keep[0]["value"]}})
        self.assertEqual(b["slot"], "quote")
        b2 = server.h_brief_create(None, {"maker": "MK-LAKEVIEW"})
        server.h_brief_chat((b2["id"],), {"action": {"slot": "start", "value": "style:mailer"}})
        b2 = server.h_brief_chat((b2["id"],), {"action": {"slot": "essentials", "value": {**ess, "purpose": "courier"}}})
        self.assertEqual(b2["slot"], "quote")                          # a good fit goes straight to the price

    def test_preset_adapts_to_the_factory(self):
        b = server.h_brief_create(None, {"maker": "MK-KAVERI"})
        b = server.h_brief_chat((b["id"],), {"action": {"slot": "start", "value": "preset:gift_set"}})
        self.assertEqual(b["effective"]["style"], "mailer")           # Kaveri has no lid-and-base box

    def test_freight_zone_uses_state(self):
        self.assertEqual(pricing.freight_zone("560034", None, "590001", None), "state")     # Bengaluru → Belagavi
        self.assertEqual(pricing.freight_zone("560034", None, "600001", None), "national")
        self.assertEqual(pricing.freight_zone("560034", None, "560076", None), "local")

    def test_llm_merge_with_stub(self):
        import base64
        import chat
        import llm
        canned = {"reply": "Lovely, a serum box with your logo.",
                  "updates": {"product_name": "Vitamin C serum", "quantity": 2000, "style": "nonsense", "ply": 11},
                  "images": [{"index": 0, "kind": "logo", "description": "Orange wordmark", "updates": {}}],
                  "brand_colour": "#E8590C"}
        orig_av, orig_chat = llm.available, llm.chat_json
        llm.available, llm.chat_json = (lambda: True), (lambda msgs, **k: (canned, "stub-model"))
        try:
            b = server.h_brief_create(None, {})
            png = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 40).decode()
            b = server.h_brief_chat((b["id"],), {"text": "here is my logo", "images": [{"data_url": png}]})
        finally:
            llm.available, llm.chat_json = orig_av, orig_chat
        self.assertEqual(b["fields"]["product_name"]["value"], "Vitamin C serum")
        self.assertEqual(b["fields"]["quantity"]["value"], 2000)
        self.assertNotEqual(b["fields"].get("style", {}).get("source"), "chat")     # invalid enum dropped
        self.assertNotIn("ply", {k for k, v in b["fields"].items() if v["source"] == "chat"})
        self.assertTrue(b["assets"]["logo"].startswith("/uploads/"))
        self.assertEqual(b["brand_colour"], "#E8590C")
        self.assertTrue(b["messages"][-1]["text"].startswith("Lovely"))
        self.assertTrue(b["messages"][-1]["llm"])

    def _ready_brief(self, qty=1000):
        b = server.h_brief_create(None, {})
        bid = (b["id"],)
        server.h_brief_patch(bid, {"fields": {"style": "mailer", "inner_dims": [250, 180, 80], "quantity": qty,
                                              "print_look": "full"}})
        return bid

    def test_review_regressions(self):
        bid = self._ready_brief()
        old = server.h_brief_submit(bid, {})["quotes"][0]["id"]
        server.h_brief_patch(bid, {"fields": {"quantity": 2000}})
        server.h_brief_submit(bid, {})
        with self.assertRaises(server.ApiError) as e:                  # replaced quote can't be approved
            server.h_quote_action((old,), {"action": "approve"})
        self.assertEqual(e.exception.code, 409)
        inbox = server.h_maker_quotes(("MK-KAVERI",), None)              # factory sees the spec that was priced
        self.assertEqual(inbox[0]["brief"]["fields"]["quantity"]["value"], 2000)
        new = inbox[0]["id"]
        r = server.h_quote_action((new,), {"action": "adjust", "lines": {"box": 1}})
        b = server.h_brief_get(bid, None)["quotes"][0]
        self.assertEqual([x for x in b["breaks"] if x["qty"] == 2000][0]["per_box"], r["per_box"])
        with self.assertRaises(server.ApiError):                         # invalid edits are refused, not ignored
            server.h_brief_patch(bid, {"fields": {"quantity": 5}})
        with self.assertRaises(server.ApiError):
            server.h_brief_chat(bid, {"action": "mailer"})

    def test_bad_rate_card_does_not_break_submit(self):
        db.maker_put("MK-PRINTLOOP", {**dict(catalog.DEMO_MAKERS)["MK-PRINTLOOP"], "materials": {"wastage_pct": "oops"}})
        bid = self._ready_brief(qty=1000)
        self.assertTrue(server.h_brief_submit(bid, {})["quotes"])
        r = server.h_maker_put(("MK-NANDI",), {"data": {**dict(catalog.DEMO_MAKERS)["MK-NANDI"],
                                                       "materials": {"wastage_pct": None}}})
        self.assertEqual(r["data"]["materials"]["wastage_pct"], 5)        # cleared field keeps the default

    def test_maker_publish_rejects_bad_rate_card(self):
        with self.assertRaises(server.ApiError):
            server.h_maker_put(("MK-NANDI",), {"data": {"materials": {"kraft_per_kg": "abc"}}})


if __name__ == "__main__":
    unittest.main()
