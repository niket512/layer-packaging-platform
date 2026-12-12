"""L4 look groups, the review step and the "Describe it" ask (rules only, no API key).
Run from quote-studio/:  QS_QUIET=1 python3 -m unittest discover -s backend/tests -v"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""          # force the rules fallback

import ask  # noqa: E402
import catalog  # noqa: E402
import db  # noqa: E402
import level_look  # noqa: E402
import llm  # noqa: E402
import server  # noqa: E402

H = server.H
ask.MIN_GAP = 0                            # tests fire asks back to back


def fresh_db():
    d = tempfile.mkdtemp()
    db.UPLOADS = Path(d) / "uploads"
    db.init(Path(d) / "t.db")
    for mid, data in catalog.DEMO_MAKERS:
        db.maker_put(mid, data)


def brief(maker, **extra):
    b = server.h_brief_create(None, {"maker": maker})
    sets = {"style": "mailer", "inner_dims": [250, 180, 80], "quantity": 1000, "print_look": "logo", **extra}
    server.h_brief_config_set((b["id"],), {"set": sets, "lite": True})
    return b["id"]


def look(bid):
    return level_look.h_look((bid,), {}, H)


def do_ask(bid, level, text):
    return ask.h_ask((bid,), {"level": level, "text": text}, H)


def ids(groups, key):
    g = next((g for g in groups if g["key"] == key), None)
    return [o["value"] for o in g["options"]] if g else []


class Look(unittest.TestCase):
    def setUp(self):
        fresh_db()
        self.assertFalse(llm.available())

    def test_groups_hide_what_the_factory_cannot_do(self):
        nandi = look(brief("MK-NANDI"))              # flexo only, no finishes or extras
        keys = [g["key"] for g in nandi["groups"]]
        self.assertNotIn("full", ids(nandi["groups"], "print_look"))
        self.assertNotIn("finish", keys)
        self.assertNotIn("extras", keys)
        self.assertIn("print_look:full", [n["id"] for n in nandi["not_offered"]])
        ivory = look(brief("MK-IVORY"))              # offset, laminates, spot UV and foil
        self.assertIn("matte_lam", ids(ivory["groups"], "finish"))
        self.assertEqual(sorted(ids(ivory["groups"], "extras")), ["foil", "spot_uv"])
        for g in nandi["groups"] + ivory["groups"]:
            for o in g["options"]:
                self.assertIsNotNone(o["price"], o["id"])     # every shown option is priced by the engine
                self.assertTrue(o["id"].startswith(g["key"] + ":"))
        cur = [o for o in nandi["groups"][0]["options"] if o["current"]]
        self.assertEqual(len(cur), 1)
        self.assertEqual(cur[0]["price"], nandi["base"])

    def test_curve_one_point_per_step_and_falling_price(self):
        q = look(brief("MK-KAVERI"))["quantity"]
        self.assertEqual([c["qty"] for c in q["curve"]], q["steps"])
        self.assertIn(1000, q["steps"])
        self.assertIn(q["moq"], q["steps"])
        landed = [c["landed_per_box"] for c in q["curve"]]
        self.assertEqual(landed, sorted(landed, reverse=True))
        self.assertTrue(all(a > b for a, b in zip(landed, landed[1:])))
        self.assertTrue(all(c["days"] > 0 for c in q["curve"]))
        self.assertTrue(q["curve"][0]["below_moq"])

    def test_review_quantity_chips(self):
        """Review's chips (SPEC 3): priced all-in, at or above the factory's minimum, none picked until the brand picks."""
        b = server.h_brief_create(None, {"maker": "MK-KAVERI"})
        server.h_brief_config_set((b["id"],), {"set": {"design": "0427"}, "lite": True,
                                               "assume": {"inner_dims": [250, 180, 80], "quantity": 1000, "print_look": "logo"}})
        q = level_look.h_review((b["id"],), {}, H)["quantity"]
        moq = q["moq"]
        self.assertEqual(moq, 500)                                    # Kaveri's corrugated minimum
        self.assertEqual([c["qty"] for c in q["chips"]], [x for x in level_look.QTY_CHIPS if x >= moq])
        self.assertFalse(q["picked"])
        self.assertIsNone(q["current"])
        self.assertFalse(any(c["on"] for c in q["chips"]))            # nothing pre-selected
        landed = [c["landed_per_box"] for c in q["chips"]]
        self.assertTrue(all(p > 0 for p in landed))
        self.assertEqual(landed, sorted(landed, reverse=True))
        self.assertEqual(q["from"], min(landed))
        e = server.estimate(server.spec.effective(db.brief_get(b["id"])["data"])[0], "MK-KAVERI")
        self.assertEqual(next(c for c in q["chips"] if c["qty"] == 1000)["landed_per_box"], e["landed_min"])
        server.h_brief_config_set((b["id"],), {"set": {"quantity": 1500}, "lite": True})     # the brand's own number
        q = level_look.h_review((b["id"],), {}, H)["quantity"]
        self.assertTrue(q["picked"])
        self.assertEqual((q["current"], q["custom"]["qty"]), (1500, 1500))
        self.assertFalse(any(c["on"] for c in q["chips"]))
        server.h_brief_config_set((b["id"],), {"set": {"quantity": 2000}, "lite": True})
        q = level_look.h_review((b["id"],), {}, H)["quantity"]
        self.assertIsNone(q["custom"])
        self.assertEqual([c["qty"] for c in q["chips"] if c["on"]], [2000])

    def test_review_groups_sources_and_levels(self):
        bid = brief("MK-NANDI")
        r = level_look.h_review((bid,), {}, H)
        titles = [c["title"] for c in r["cards"]]
        self.assertEqual(titles, ["Design", "Size", "Board", "Look & order"])
        rows = {x["key"]: x for c in r["cards"] for x in c["rows"]}
        self.assertEqual(rows["quantity"]["source"], "user")
        self.assertEqual(rows["ply"]["source"], "suggested")
        self.assertEqual(rows["ply"]["label"], "Board")             # ply and flute are one row
        self.assertEqual(rows["ply"]["tag"], "rec")
        self.assertNotIn("flute", rows)
        self.assertEqual(rows["quantity"]["tag"], None)              # the brand's own value: no tag
        self.assertEqual(rows["print_look"]["level"], "L4")
        self.assertNotIn("finish", rows)                              # "No finish" is an empty row
        self.assertNotIn("design_status", rows)                       # always "new" on a first brief
        self.assertGreater(r["assumed"], 0)
        self.assertTrue(r["estimate"]["can_make"])


class Ask(unittest.TestCase):
    def setUp(self):
        fresh_db()

    def test_rules_map_codes_names_finish_and_strength(self):
        r = do_ask(brief("MK-NANDI"), "L2", "0427")
        self.assertEqual(r["engine"], "rules")
        self.assertEqual(r["applied"].get("design"), "0427")
        self.assertTrue(r["before"])
        r = do_ask(brief("MK-NANDI"), "L2", "a pizza box")
        self.assertEqual(r["applied"].get("design"), "0462")
        r = do_ask(brief("MK-KAVERI"), "L4", "matte finish please")
        self.assertEqual(r["applied"], {"finish": "matte_lam"})
        self.assertEqual(r["brief"]["fields"]["finish"]["source"], "chat")
        r = do_ask(brief("MK-NANDI"), "L4", "matte finish")            # Nandi has no laminates
        self.assertEqual(r["applied"], {})
        self.assertEqual(r["unmet"][0]["kind"], "not_offered")
        r = do_ask(brief("MK-NANDI"), "L3", "stronger")
        self.assertEqual(r["outcome"] in ("applied", "found_but_missed"), True)
        self.assertTrue({"strength", "ply"} & set(r["applied"]))

    def test_changes_any_field_from_any_level(self):
        bid = brief("MK-NANDI", design="0427")
        r = do_ask(bid, "L4", "make it 5 ply")
        self.assertEqual(r["applied"].get("ply"), 5)
        self.assertIn("L3", [j["level"] for j in r["jump"]])
        r = do_ask(bid, "L4", "change the size to 20x15x8 cm")
        self.assertEqual(r["applied"].get("inner_dims"), [200.0, 150.0, 80.0])
        r = do_ask(bid, "L4", "use a pizza box instead")
        self.assertEqual(r["applied"].get("design"), "0462")
        r = do_ask(bid, "L4", "show other designs")
        self.assertEqual(r["go"]["level"], "L2")
        r = do_ask(bid, "L4", "go back to shipping cartons")
        self.assertEqual(r["applied"].get("family"), "shipping")
        self.assertEqual(r["go"]["level"], "L2")
        self.assertNotIn("design", r["brief"]["fields"])          # the mailer design went with the old family

    def test_what_i_am_packing_picks_a_family_and_design(self):
        bid = server.h_brief_create(None, {"maker": "MK-NANDI"})["id"]
        r = do_ask(bid, "L1", "candles in glass jars")          # a product we know: the product path
        self.assertEqual(r["usecase"], "candle_jar")
        self.assertEqual(r["go"]["level"], "P")
        f = r["brief"]["fields"]
        self.assertEqual(f["category"]["value"], "candles")
        self.assertEqual(f["fragility"]["value"], "high")
        self.assertIn(f["family"]["value"], H.designs.FAMILIES)
        self.assertEqual(f["design"]["source"], "preset")             # shown as Recommended
        self.assertTrue(r["brief"]["estimate"]["can_make"])
        r = do_ask(server.h_brief_create(None, {"maker": "MK-NANDI"})["id"], "L1", "500 boxes for chocolates")
        self.assertEqual(r["brief"]["effective"]["quantity"], 500)       # their number wins over the typical one
        self.assertEqual(r["brief"]["fields"]["category"]["value"], "food")

    def test_never_prices_and_logs_every_ask(self):
        bid = brief("MK-NANDI")
        texts = ["magnetic closure", "how much for gold foil?", "₹10 a box would be nice", "tear strip"]
        for t in texts:
            r = do_ask(bid, "L4", t)
            self.assertNotRegex(r["reply"], r"₹|\bRs\.?\s*\d")
            for s in r["suggestions"]:
                self.assertNotIn("price", s)
        self.assertEqual(ask._clean_reply("That will cost Rs 12 per box"), "")
        rows = db.asks(brief=bid)
        self.assertEqual(len(rows), len(texts))
        mag = next(a for a in rows if a["text"] == "magnetic closure")
        self.assertEqual(mag["outcome"], "unmet")               # we say we don't have it; nothing is swapped in
        self.assertEqual(mag["unmet_kind"], "not_in_catalogue")
        self.assertEqual(mag["tag"], "magnetic closure")
        b = server.get_brief(bid)["data"]
        self.assertFalse(b.get("unmet"))                        # outside Review it is not a note for the factory
        out = ask.h_asks((), {}, H)
        self.assertIn("magnetic closure", [g["tag"] for g in out["groups"]])
        inbox = ask.h_maker_asks(("MK-NANDI",), {}, H)["asks"]
        self.assertTrue(any(a["text"] == "magnetic closure" for a in inbox))
        upd = ask.h_ask_patch((str(mag["id"]),), {"status": "reviewed", "resolution": "ask Nandi"}, H)
        self.assertEqual(upd["status"], "reviewed")

    def test_undo_restores_fields(self):
        bid = brief("MK-KAVERI")
        r = do_ask(bid, "L4", "gloss finish")
        self.assertEqual(r["applied"], {"finish": "gloss_lam"})
        u = ask.h_undo((str(r["ask_id"]),), {}, H)
        self.assertNotIn("finish", server.get_brief(bid)["data"]["fields"])
        self.assertEqual(u["brief"]["effective"]["finish"], "none")

    def test_routes_are_loaded(self):
        paths = [r[1] for r in server.ROUTES]
        for p in (r"/api/briefs/([\w-]+)/look", r"/api/briefs/([\w-]+)/review", r"/api/briefs/([\w-]+)/ask",
                  r"/api/asks", r"/api/makers/([\w-]+)/asks", r"/api/asks/(\d+)"):
            self.assertIn(p, paths)


class Cheaper(unittest.TestCase):
    def test_something_cheaper_offers_priced_savings(self):
        fresh_db()
        bid = server.h_brief_create(None, {"maker": "MK-KAVERI"})["id"]
        server.h_brief_config_set((bid,), {"set": {"design": "0427", "inner_dims": [250, 180, 80], "quantity": 1000,
                                                   "print_look": "full", "finish": "gloss_lam"}, "lite": True})
        import ask
        ask._last.clear()
        r = ask.h_ask((bid,), {"level": "L4", "text": "something cheaper"}, server.H)
        self.assertTrue(r["suggestions"])
        self.assertFalse(r["unmet"])
        savings = [s["saving"] for s in r["suggestions"]]
        self.assertEqual(savings, sorted(savings, reverse=True))
        self.assertTrue(all(x > 0 for x in savings))


if __name__ == "__main__":
    unittest.main()


class NotMade(unittest.TestCase):
    """A specific ask the factory doesn't make: say so plainly, change nothing, log it (a note only on Review)."""
    def setUp(self):
        fresh_db()
        self.bid = server.h_brief_create(None, {"maker": "MK-KAVERI"})["id"]
        server.h_brief_config_set((self.bid,), {"set": {"family": "mailer", "design": "0427"}, "lite": True,
                                                "assume": {"inner_dims": [250, 180, 80], "quantity": 1000, "print_look": "logo"}})
        ask._last.clear()

    def test_magnetic_closure_is_declined_plainly(self):
        r = ask.h_ask((self.bid,), {"level": "L2", "text": "magnetic closure"}, server.H)
        self.assertFalse(r["applied"])
        self.assertFalse(r["suggestions"])
        self.assertRegex(r["not_made"], r"doesn't offer magnetic closure")
        self.assertNotIn("note", r["reply"])
        self.assertEqual(server.get_brief(self.bid)["data"]["fields"]["design"]["value"], "0427")

    def test_mixed_ask_applies_what_we_have_and_names_the_rest(self):
        r = ask.h_ask((self.bid,), {"level": "L2", "text": "a hexagon gift box with a ribbon"}, server.H)
        self.assertEqual(r["applied"].get("design"), "0730")
        self.assertEqual(r["not_made_short"], "No ribbon here")

    def test_on_review_it_becomes_a_note(self):
        r = ask.h_ask((self.bid,), {"level": "review", "text": "magnetic closure"}, server.H)
        self.assertTrue(r["noted"])
        b = server.get_brief(self.bid)["data"]
        self.assertTrue(any(u["tag"] == "magnetic closure" for u in b["unmet"]))

    def test_box_wording(self):
        long, short = ask._not_made([{"text": "pillow box", "tag": "pillow"}], {"maker_name": "Kaveri"}, "L1")
        self.assertEqual(long, "Kaveri doesn't make pillow boxes.")
        self.assertEqual(short, "No pillow box here")


class ApplyClosest(unittest.TestCase):

    def test_breakage_adds_protection(self):
        fresh_db()
        bid = server.h_brief_create(None, {"maker": "MK-KAVERI"})["id"]
        ask._last.clear()
        r = ask.h_ask((bid,), {"level": "L1", "text": "my candles keep breaking in courier"}, server.H)
        eff = r["brief"]["effective"]
        self.assertEqual(eff.get("fragility"), "high")
        self.assertEqual(eff.get("insert") or "none", "none")             # inserts are not offered in the brand flows

