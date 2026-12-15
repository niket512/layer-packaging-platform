"""Material layer (P0 + P1): zero price change for every existing brief, materials on the rate card and the
brief, the mono-carton route and its price band. Run from quote-studio/."""
import copy
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

import catalog  # noqa: E402
import designs  # noqa: E402
import dieline  # noqa: E402
import pricing  # noqa: E402

MAKERS = dict(catalog.DEMO_MAKERS)
SNAPSHOT = Path(__file__).resolve().parents[3] / "quote-studio-snapshots" / "2026-12-06-before-material-layer" / "backend"
# The demo factories as they were before the material layer (Kaveri now also makes mono cartons; for the
# zero-change check its card is taken without the new keys, which is what a saved card looks like).
NEW_KEYS = ("carton",)


def old_card(rc):
    rc = copy.deepcopy(rc)
    for k in NEW_KEYS:
        rc.pop(k, None)
    (rc.get("capability") or {}).pop("materials", None)
    (rc.get("capability") or {}).pop("carton_backings", None)
    return rc


def reference_specs():
    """A broad set of briefs as they were priced before: every demo factory, designs from every family, every
    print method, finishes, inserts, features, reorders and several quantities."""
    codes = ["0427", "0471", "0885", "0886", "0713", "TUCK", "0215", "0240", "0201", "0203", "0200", "0300", "0306",
             "0320", "0503", "0509", "0422", "0802", "0730", "0217", "0462", "0610"]
    looks = [{"print_method": "none"},
             {"print_method": "flexo", "print_colours": 1, "coverage": "logo"},
             {"print_method": "flexo", "print_colours": 2, "coverage": "partial"},
             {"print_method": "offset", "print_colours": 4, "finish": "gloss_lam", "board_colour": "white"},
             {"print_method": "digital", "print_colours": 4, "finish": "matte_lam"}]
    sizes = [[250, 180, 80], [60, 60, 150], [400, 300, 250]]
    out = []
    for i, code in enumerate(codes):
        for j, look in enumerate(looks):
            dims = sizes[(i + j) % len(sizes)]
            q = [300, 1000, 5000][(i + 2 * j) % 3]
            out.append({"design": code, "inner_dims": dims, "quantity": q, **look})
    out += [
        {"style": "rsc", "inner_dims": [300, 200, 150], "ply": 5, "flute": "BC", "strength": "heavy", "quantity": 2000},
        {"style": "rsc", "inner_dims": [500, 400, 400], "ply": 7, "quantity": 500, "print_method": "flexo",
         "print_colours": 3},
        {"design": "0427", "inner_dims": [309, 223, 49], "ply": 3, "flute": "E", "print_method": "offset",
         "print_colours": 4, "finish": "gloss_lam", "quantity": 1000, "board_colour": "white"},
        {"design": "0427", "inner_dims": [250, 180, 80], "quantity": 1000, "insert": "partition", "items_per_box": 4},
        {"design": "TUCK", "inner_dims": [80, 80, 200], "quantity": 2000, "features": ["window"],
         "print_method": "offset", "extras": ["spot_uv"]},
        {"design": "0201", "inner_dims": [300, 200, 200], "quantity": 1000, "design_status": "repeat"},
        {"design": "0713", "inner_dims": [100, 100, 220], "quantity": 3000, "print_method": "flexo",
         "print_colours": 2, "features": ["handle_holes"]},
        {"design": "0320", "inner_dims": [300, 220, 100], "quantity": 500, "print_method": "offset", "extras": ["foil"]},
    ]
    return out


SNAP_RUNNER = r"""
import json, os, sys
sys.path.insert(0, os.getcwd())
os.environ["OPENAI_API_KEY"] = ""
import pricing
jobs = json.load(sys.stdin)
out = []
for spec, rc in jobs:
    try:
        out.append(pricing.quote(spec, rc))
    except Exception as e:
        out.append({"error": str(e)})
json.dump(out, sys.stdout, default=str)
"""


def essentials(q):
    """What a brand or factory sees of a quote: can it make it, why not, the price lines, tooling, sheets,
    weight, cost split, route and lead time."""
    if "error" in q:
        return q
    out = {"can_make": q["can_make"], "cannot": q["cannot"], "review": q["review"]}
    if q["can_make"]:
        out.update(route=q["route"], board_source=q["board_source"], ups=q["layout"]["ups"],
                   sheet=q["layout"]["sheet_mm"], terms=q["terms"], explain=q["explain"],
                   geometry={k: q["geometry"][k] for k in ("blank_mm", "net_m2", "outer_mm", "rule_m", "caliper_mm")},
                   breaks=[{k: b[k] for k in ("qty", "sheets", "lines", "per_box", "cost_split", "order_value",
                                              "one_time", "one_time_total", "landed_per_box", "weight_kg_box",
                                              "machine_hours")} for b in q["breaks"]])
    return json.loads(json.dumps(out, default=str))


class ZeroPriceChange(unittest.TestCase):
    """Every reference brief at every demo factory prices exactly as the snapshot's engine priced it."""

    @unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-material-layer code not found")
    def test_reference_briefs_price_as_before(self):
        jobs = []
        for mid, rc in catalog.DEMO_MAKERS:
            for sp in reference_specs():
                jobs.append((sp, old_card(rc)))
        r = subprocess.run([sys.executable, "-c", SNAP_RUNNER], input=json.dumps(jobs), capture_output=True,
                           text=True, cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=600)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        before = json.loads(r.stdout)
        self.assertEqual(len(before), len(jobs))
        made = 0
        for (sp, rc), old in zip(jobs, before):
            # today's engine, with the factory's card as it is saved and as it is now (Kaveri also makes cartons)
            for card in (rc, MAKERS[next(m for m, r_ in catalog.DEMO_MAKERS if old_card(r_) == rc)]):
                new = pricing.quote(sp, card)
                with self.subTest(spec=sp, maker=rc["profile"]["name"]):
                    self.assertEqual(essentials(new), essentials(old))
            made += bool(old.get("can_make"))
        self.assertGreater(made, 300)             # the set really prices, not just "can't make"

    def test_old_brief_without_material_is_derived(self):
        # 16 Dec (LITHOLAM_OFF_MATRIX C1): an old offset brief is offset printed on the board where the factory prints offset on
        # corrugated, else (no carton line) a mono carton on flute
        k = pricing.full_rate_card(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        s = pricing.norm_spec({"design": "0427", "print_method": "offset"}, k)
        self.assertEqual((s["material"], s["backing"], s["route"]), ("corrugated", None, "corrugated"))
        k["capability"]["print_methods_by_type"]["corrugated"] = ["none", "flexo"]
        k["capability"]["carton_backings"] = ["flute"]
        s = pricing.norm_spec({"design": "0427", "print_method": "offset"}, k)
        self.assertEqual((s["material"], s["backing"], s["route"]), ("carton", "flute", "litholam"))
        s = pricing.norm_spec({"design": "0427", "print_method": "flexo"})
        self.assertEqual((s["material"], s["backing"], s["route"]), ("corrugated", None, "corrugated"))
        self.assertNotIn("carton_gsm", s)


class RateCardDefaults(unittest.TestCase):
    def test_old_cards_derive_materials(self):
        self.assertEqual(pricing.materials_offered(old_card(MAKERS["MK-NANDI"])), ["corrugated"])
        self.assertEqual(pricing.materials_offered(old_card(MAKERS["MK-KAVERI"])), ["corrugated", "carton"])
        self.assertEqual(pricing.routes_offered(old_card(MAKERS["MK-KAVERI"])), ["corrugated", "litholam"])
        self.assertEqual(pricing.routes_offered(MAKERS["MK-KAVERI"]), ["corrugated", "litholam", "card", "rigid"])  # demo 7
        self.assertEqual(pricing.routes_offered(old_card(MAKERS["MK-IVORY"])), ["corrugated", "litholam"])
        self.assertEqual(pricing.routes_offered(MAKERS["MK-IVORY"]), ["corrugated", "litholam", "rigid"])   # rigid 2a
        for mid, rc in catalog.DEMO_MAKERS:
            self.assertEqual(pricing.validate_rate_card(rc), [], mid)
            self.assertEqual(pricing.validate_rate_card(old_card(rc)), [], mid)

    def test_new_cost_fields_take_zero_and_zero_stays_zero(self):
        rc = copy.deepcopy(MAKERS["MK-KAVERI"])
        rc["carton"]["folder_gluer"] = {"setup": 0, "per_1000": 0, "lock_per_1000": 0}
        rc["carton"]["boards"]["gd2"]["per_kg"] = 0
        rc["carton"]["min_qty"] = 0
        rc["carton"]["glue_flap_mm"] = 0
        self.assertEqual(pricing.validate_rate_card(rc), [])
        full = pricing.full_rate_card(rc)
        self.assertEqual(full["carton"]["folder_gluer"]["setup"], 0)
        self.assertEqual(full["carton"]["boards"]["gd2"]["per_kg"], 0)
        self.assertEqual(full["carton"]["glue_flap_mm"], 0)
        q = pricing.quote({"design": "TUCK", "material": "carton", "backing": "card", "carton_board": "gd2", "inner_dims": [60, 60, 150],
                           "quantity": 2000, "print_method": "offset"}, rc)
        self.assertTrue(q["can_make"], q["cannot"])
        split = {r["key"]: r["per_box"] for r in q["selected"]["cost_split"]}
        self.assertNotIn("carton_board", split)         # ₹0 board is left out of the split
        self.assertEqual(split["joining"], 0)
        self.assertNotIn("Below your carton MOQ", " ".join(q["review"]))

    def test_bad_values_are_named(self):
        rc = copy.deepcopy(MAKERS["MK-KAVERI"])
        rc["carton"]["boards"]["gd2"]["per_kg"] = -1
        rc["carton"]["boards"]["wb"]["gsm"] = [300, 9000]
        rc["capability"]["materials"] = ["corrugated", "plastic"]
        rc["capability"]["carton_backings"] = ["card", "glass"]
        bad = pricing.validate_rate_card(rc)
        self.assertIn("carton.boards.gd2.per_kg", bad)
        self.assertIn("carton.boards.wb.gsm", bad)
        self.assertIn("capability.materials", bad)
        self.assertIn("capability.carton_backings", bad)


TUCK_SMALL = {"design": "TUCK", "material": "carton", "backing": "card", "carton_board": "gd2", "carton_gsm": 300,
              "inner_dims": [60, 60, 150], "print_method": "offset", "print_colours": 4}


class MonoCarton(unittest.TestCase):
    def test_small_tuck_carton_lands_in_the_research_band(self):
        """₹6–15 a small reverse-tuck mono carton at 1,000 to 5,000 (research/box-types, IndiaMART duplex bands).
        The box price (die and plates on their own lines, as carton quotes in India state them) sits in the band;
        landed with a new die and plates spread over the order it stays sane at 5,000."""
        q = pricing.quote({**TUCK_SMALL, "quantity": 1000}, MAKERS["MK-KAVERI"], breaks=[1000, 2000, 5000])
        self.assertTrue(q["can_make"], q["cannot"])
        self.assertEqual(q["board_source"], "carton")
        by = {b["qty"]: b for b in q["breaks"]}
        for n in (1000, 2000, 5000):
            self.assertGreaterEqual(by[n]["per_box"], 2.5, n)
            self.assertLessEqual(by[n]["per_box"], 15, n)
        self.assertGreaterEqual(by[1000]["per_box"], 5)
        self.assertLessEqual(by[5000]["landed_per_box"], 15)
        self.assertGreater(by[1000]["per_box"], by[5000]["per_box"])
        ops = [r["op"] for r in by[1000]["routing"]]
        self.assertIn("Offset print", ops)
        self.assertNotIn("Litho-laminate to flute", ops)
        self.assertTrue(any(o.startswith("Folder-gluer") for o in ops))
        keys = {r["key"] for r in by[1000]["cost_split"]}
        self.assertIn("carton_board", keys)
        self.assertNotIn("corrugation", keys)
        self.assertNotIn("pasting", keys)

    def test_carton_is_cheaper_than_corrugated_at_volume(self):
        rc = MAKERS["MK-KAVERI"]
        carton = pricing.quote({**TUCK_SMALL, "quantity": 5000}, rc)
        corr = pricing.quote({**TUCK_SMALL, "material": "corrugated", "print_method": "flexo", "print_colours": 1,
                              "quantity": 5000}, rc)
        lam = pricing.quote({**TUCK_SMALL, "backing": "flute", "quantity": 5000}, rc)
        self.assertTrue(carton["can_make"] and corr["can_make"] and lam["can_make"])
        self.assertLess(carton["selected"]["landed_per_box"], lam["selected"]["landed_per_box"])

    def test_heavier_board_costs_more_and_is_thicker(self):
        rc = MAKERS["MK-KAVERI"]
        a = pricing.quote({**TUCK_SMALL, "carton_gsm": 250, "quantity": 2000}, rc)
        b = pricing.quote({**TUCK_SMALL, "carton_gsm": 350, "quantity": 2000}, rc)
        c = pricing.quote({**TUCK_SMALL, "carton_board": "fbb", "carton_gsm": 350, "quantity": 2000}, rc)
        self.assertLess(a["selected"]["per_box"], b["selected"]["per_box"])
        self.assertLess(b["selected"]["per_box"], c["selected"]["per_box"])
        self.assertLess(a["geometry"]["caliper_mm"], b["geometry"]["caliper_mm"])

    def test_flexo_on_a_carton_is_printed_offset(self):
        s = pricing.norm_spec({**TUCK_SMALL, "print_method": "flexo", "print_colours": 2},
                              pricing.full_rate_card(MAKERS["MK-KAVERI"]))
        self.assertEqual((s["print_method"], s["print_colours"]), ("offset", 2))

    def test_factories_without_cartons_cannot(self):
        q = pricing.quote({**TUCK_SMALL, "quantity": 2000}, MAKERS["MK-NANDI"])
        self.assertFalse(q["can_make"])
        self.assertIn("Does not make mono cartons", q["cannot"])
        q = pricing.quote({**TUCK_SMALL, "design": "0201", "quantity": 2000}, MAKERS["MK-KAVERI"])
        self.assertEqual(q["spec"]["route"], "litholam")   # a shipping box isn't made in card: on flute instead

    def test_board_offered_and_gsm_snap(self):
        rc = copy.deepcopy(MAKERS["MK-KAVERI"])
        s = pricing.norm_spec({**TUCK_SMALL, "carton_board": "sbs", "carton_gsm": 320}, pricing.full_rate_card(rc))
        self.assertIn(s["carton_board"], pricing.carton_boards(pricing.full_rate_card(rc)))
        self.assertIn(s["carton_gsm"], pricing.full_rate_card(rc)["carton"]["boards"][s["carton_board"]]["gsm"])

    def test_carton_moq_goes_to_review(self):
        q = pricing.quote({**TUCK_SMALL, "quantity": 600}, MAKERS["MK-KAVERI"])
        self.assertTrue(any("carton MOQ of" in r for r in q["review"]), q["review"])

    def test_carton_only_designs(self):
        only = [c for c, d in designs.DESIGNS.items() if designs.carton_only(d)]
        self.assertEqual(len(only), 6)
        for code in only:
            self.assertIn(code, dieline.DESIGN_GENERATORS, code)
            d = designs.get(code)
            q = pricing.quote({"design": code, "inner_dims": designs.typical_dims(code), "quantity": 2000,
                               "print_method": "offset"}, MAKERS["MK-KAVERI"])
            self.assertTrue(q["can_make"], (code, q["cannot"]))
            self.assertEqual((q["spec"]["material"], q["spec"]["route"]), ("carton", "card"), code)
            self.assertLess(q["selected"]["landed_per_box"], 40, code)
            self.assertFalse(pricing.quote({"design": code, "inner_dims": [150, 100, 60], "quantity": 2000},
                                           MAKERS["MK-NANDI"])["can_make"], code)
            self.assertIn(d["art_recipe"]["r"], {"carton", "pillow", "mailer", "telescope", "tray"}, code)

    def test_ways_lists_what_the_factory_makes(self):
        ws = pricing.ways({"design": "TUCK", "inner_dims": [60, 60, 150], "quantity": 5000, "print_method": "offset",
                           "print_colours": 4}, MAKERS["MK-KAVERI"])
        routes = [w["route"] for w in ws]
        self.assertIn("card", routes)
        self.assertIn("litholam", routes)
        self.assertEqual(ws, sorted(ws, key=lambda w: w["landed_per_box"]))
        self.assertEqual([w["route"] for w in pricing.ways({"design": "0427", "inner_dims": [250, 180, 80]},
                                                              MAKERS["MK-NANDI"])], ["corrugated"])



class BrandFlow(unittest.TestCase):
    """Made of on the brief: rules pick it, the chat's words set it, Review and the board step show it."""

    def setUp(self):
        from test_engine import fresh_db
        fresh_db()
        import server
        self.server = server

    def brief(self, maker, **sets):
        bid = self.server.h_brief_create(None, {"maker": maker})["id"]
        if sets:
            self.server.h_brief_config_set((bid,), {"set": sets, "lite": True})
        return bid

    def data(self, bid):
        return self.server.get_brief(bid)["data"]

    def test_board_step_made_of_row(self):
        import level_board
        bid = self.brief("MK-KAVERI", design="TUCK", inner_dims=[60, 60, 150], quantity=2000, print_look="logo")
        v = level_board.board_view(self.data(bid), self.server.H)
        vals = [o["value"] for o in v["made_of"]["options"]]
        self.assertEqual(vals, ["corrugated", "carton", "rigid"])
        self.assertFalse(next(o for o in v["made_of"]["options"] if o["value"] == "rigid").get("soon"))  # Kaveri makes rigid
        lv = self.brief("MK-LAKEVIEW", design="TUCK", inner_dims=[60, 60, 150], quantity=2000, print_look="logo")
        lvo = level_board.board_view(self.data(lv), self.server.H)["made_of"]["options"]
        self.assertNotIn("rigid", [o["value"] for o in lvo])       # 16 Dec (BRAND_MATRIX A1): only the box types it makes; no "Soon"
        self.assertEqual(sum(o.get("recommended", False) for o in v["made_of"]["options"]), 1)
        self.server.h_brief_config_set((bid,), {"set": {"material": "carton", "backing": "card"}, "lite": True})
        v = level_board.board_view(self.data(bid), self.server.H)
        self.assertEqual([o["value"] for o in v["made_of"]["backing"]], ["card", "flute"])
        self.assertTrue(v["made_of"]["carton"]["boards"] and v["made_of"]["carton"]["gsm"])
        self.assertEqual(v["ladder"], [])                       # no corrugated cards on a card carton
        for o in v["made_of"]["options"] + v["made_of"]["backing"] + v["made_of"]["carton"]["boards"]:
            if o.get("reason"):
                self.assertLessEqual(len(o["reason"]), 22)
                self.assertLessEqual(len(o["reason"].split()), 3)

    def test_one_material_collapses(self):
        import level_board
        bid = self.brief("MK-NANDI", design="0427", inner_dims=[250, 180, 80], quantity=1000, print_look="logo")
        mo = level_board.board_view(self.data(bid), self.server.H)["made_of"]
        self.assertEqual(mo["single"], "Corrugated")

    def test_light_retail_product_is_recommended_a_mono_carton(self):
        bid = self.brief("MK-KAVERI", design="TUCK", inner_dims=[60, 60, 150], quantity=2000, print_look="full",
                         usage="retail", weight_band="lt0.5")
        eff = self.server.spec.effective(self.data(bid))[0]
        self.assertEqual((eff["material"], eff["backing"], eff["print_method"]), ("carton", "card", "offset"))
        bid = self.brief("MK-KAVERI", design="TUCK", inner_dims=[60, 60, 150], quantity=2000, print_look="full",
                         usage="courier")
        eff = self.server.spec.effective(self.data(bid))[0]
        self.assertNotEqual((eff.get("material"), eff.get("backing")), ("carton", "card"))

    def test_saved_brief_without_factory_routes_is_unchanged(self):
        """Briefs saved before the material layer have no maker_routes: no material is suggested, so they keep
        today's price."""
        bid = self.brief("MK-KAVERI", design="TUCK", inner_dims=[60, 60, 150], quantity=2000, print_look="full",
                         usage="retail", weight_band="lt0.5")
        b = self.data(bid)
        b.pop("maker_routes")
        eff = self.server.spec.effective(b)[0]
        self.assertIsNone(eff.get("material"))

    def test_chat_words_set_material(self):
        import ask
        cases = [("make it a mono carton", ("carton", "card")), ("duplex box please", ("carton", "card")),
                 ("laminated box", ("carton", "flute")), ("printed E-flute", ("carton", "flute"))]
        for text, want in cases:
            bid = self.brief("MK-KAVERI", design="TUCK", inner_dims=[60, 60, 150], quantity=2000, print_look="logo")
            ask.h_ask((bid,), {"level": "L3", "text": text}, self.server.H)
            eff = self.server.spec.effective(self.data(bid))[0]
            self.assertEqual((eff.get("material"), eff.get("backing")), want, text)
        bid = self.brief("MK-KAVERI", design="TUCK", inner_dims=[60, 60, 150], quantity=2000, print_look="logo")
        r = ask.h_ask((bid,), {"level": "L3", "text": "gloss laminated finish"}, self.server.H)
        self.assertEqual(r["applied"], {"finish": "gloss_lam"})     # "laminated" alone is still the film
        bid = self.brief("MK-LAKEVIEW", design="TUCK", inner_dims=[60, 60, 150], quantity=2000, print_look="logo")
        r = ask.h_ask((bid,), {"level": "L1", "text": "rigid box"}, self.server.H)
        self.assertEqual(r["reply"], "Lakeview Packaging doesn't make rigid boxes.")   # rigid phase 2c
        bid = self.brief("MK-NANDI", design="0427", inner_dims=[250, 180, 80], quantity=1000, print_look="logo")
        r = ask.h_ask((bid,), {"level": "L3", "text": "duplex box please"}, self.server.H)
        self.assertEqual(r["reply"], "Nandi Board & Box doesn't make mono cartons. They make corrugated boxes.")   # 8 Dec

    def test_review_board_line(self):
        import level_look
        bid = self.brief("MK-KAVERI", design="TUCK", inner_dims=[60, 60, 150], quantity=2000, print_look="logo",
                         material="carton", backing="card")
        r = level_look.h_review((bid,), None, self.server.H)
        board = next(ln for ln in r["lines"] if ln["key"] == "board")
        texts = [x["text"] for x in board["rows"]]
        self.assertEqual(texts[0], "Mono carton")
        self.assertRegex(texts[1], r"^\d+ GSM grey-back duplex$")
        self.assertEqual(len(texts), 2)                           # no ply, strength or board colour


if __name__ == "__main__":
    unittest.main()
