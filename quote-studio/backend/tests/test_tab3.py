"""research/structure/TAB3_SPEC.md (founder-approved 6 Dec 2026): papers stocked (GSM chips with optional own ₹/kg),
wall construction ticks, screen printing, finishing techniques, operations implied by designs, lamination wastage,
MOQ-wise margin, "% of cost" other charges, carton GSM prices, and the dynamic Quotation (one visibility rule).
The first class proves zero price change against the snapshot taken before this work
(quote-studio-snapshots/2026-12-06-before-tab3/): every demo card x every reference brief, the saved-card variants of
test_fixes, and every card migrated to explicit flute ticks (card_for_form), with the same offered board set.
Run from quote-studio/:  QS_QUIET=1 python3 -m unittest discover -s backend/tests -v"""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["OPENAI_API_KEY"] = ""

import catalog  # noqa: E402
import db  # noqa: E402
import level_look  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402
from test_fixes import RSC, MAILER, CARTON, saved_cards, with_  # noqa: E402
from test_material_layer import SNAP_RUNNER, essentials, reference_specs  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-06-before-tab3" / "backend"
MAKERS = dict(catalog.DEMO_MAKERS)
INFO = {e["key"]: e for e in json.loads((ROOT / "web" / "maker" / "field_info.json").read_text())}
STYLES = ["rsc", "hsc", "fol", "telescope", "mailer", "tray", "tuck_end", "crash_lock", "sleeve"]

BOARD_RUNNER = r"""
import json, os, sys
sys.path.insert(0, os.getcwd())
import pricing
cards, styles = json.load(sys.stdin)
json.dump([{st: pricing.board_options(pricing.full_rate_card(rc), st) for st in styles} for rc in cards], sys.stdout, default=str)
"""


def cards():
    """Every demo card and saved variant as saved (old: no flute ticks), and the same card migrated (explicit ticks,
    derived paper stock), as the workspace now saves it."""
    out = [(m, rc) for m, rc in catalog.DEMO_MAKERS] + [(n, rc) for n, rc in saved_cards()]
    out += [("Foldwell (sheets, E only)", with_(MAKERS["MK-FOLDWELL"], **{"capability.flutes": ["E"]})),
            ("Nandi (reels, E only)", with_(MAKERS["MK-NANDI"], **{"capability.flutes": ["E"], "board_source": "reels"})),
            ("Nandi (reels, B only)", with_(MAKERS["MK-NANDI"], **{"capability.flutes": ["B"], "board_source": "reels"})),
            ("Nandi (E and C)", with_(MAKERS["MK-NANDI"], **{"capability.flutes": ["E", "C"], "board_source": "reels"}))]
    return out + [(n + " · migrated", migrated(rc)) for n, rc in out]


def migrated(rc):
    full = pricing.card_for_form(rc)
    assert isinstance(full["capability"]["flute_combos"], list)
    return json.loads(json.dumps(full))


def jobs():
    specs = reference_specs()
    out = []
    for _n, rc in cards():
        for sp in specs:
            out.append((sp, rc))
        for sp in [RSC, MAILER, CARTON, {**RSC, "pincode": "110001"}, {**RSC, "ply": 7}]:
            out.append((sp, rc))
        if "flute_combos" not in rc["capability"]:
            # combinations the old brand side never offered (same flute twice beside a mixed pair, EB at a sheet
            # buyer): an old card still takes them as before; a migrated card offers exactly its ticks (test below)
            for sp in [{**RSC, "ply": 5, "flute": "BB"}, {**MAILER, "ply": 5, "flute": "EE"}, {**MAILER, "ply": 5, "flute": "EB"}]:
                out.append((sp, rc))
    return out


def run_snapshot(runner, payload):
    r = subprocess.run([sys.executable, "-c", runner], input=json.dumps(payload), capture_output=True, text=True,
                       cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=1200)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-Tab-3 code not found")
class ZeroPriceChange(unittest.TestCase):
    def test_every_card_and_brief_prices_as_before(self):
        js = jobs()
        before = run_snapshot(SNAP_RUNNER, js)
        self.assertEqual(len(before), len(js))
        made = 0
        for (sp, rc), old in zip(js, before):
            # the snapshot saw the card without the new keys, so it priced it on its own defaults
            with self.subTest(spec=sp, maker=rc["profile"].get("name"), migrated="flute_combos" in rc["capability"]):
                self.assertEqual(essentials(pricing.quote(sp, rc)), essentials(old))
            made += bool(old.get("can_make"))
        self.assertGreater(made, 1400)

    def test_offered_board_set_is_unchanged_after_migration(self):
        cs = cards()
        before = run_snapshot(BOARD_RUNNER, [[rc for _n, rc in cs if "flute_combos" not in rc["capability"]], STYLES])
        old_cards = [(n, rc) for n, rc in cs if "flute_combos" not in rc["capability"]]
        for (n, rc), want in zip(old_cards, before):
            for card in (rc, migrated(rc)):
                got = json.loads(json.dumps({st: pricing.board_options(pricing.full_rate_card(card), st) for st in STYLES},
                                            default=str))
                with self.subTest(card=n, migrated=card is not rc):
                    self.assertEqual(got, want)

    def test_saved_carton_lists_keep_their_prices(self):
        """A comma-list era carton board (gsm as a list, no chip prices) is untouched by the form copy."""
        kav = MAKERS["MK-KAVERI"]
        self.assertEqual(pricing.card_for_form(kav)["carton"]["boards"]["gd2"]["gsm"], [250, 300, 350, 400])
        self.assertNotIn("gsm_prices", pricing.card_for_form(kav)["carton"]["boards"]["gd2"])


class NewFieldsDefaultAndZero(unittest.TestCase):
    def test_defaults_change_nothing_and_validate(self):
        rc = pricing.full_rate_card({})
        self.assertIsNone(rc["materials"]["lamination_wastage_pct"])
        self.assertEqual(rc["commercial"]["margin_by_qty"], [])
        self.assertIsNone(rc["capability"]["flute_combos"])
        self.assertEqual(pricing.validate_rate_card({}), [])

    def test_typed_zero_stays_zero(self):
        for path in ("printing.screen_setup", "printing.screen_per_1000", "finishing.emboss_block",
                     "finishing.metallic_paper_premium", "materials.lamination_wastage_pct"):
            card = with_(MAKERS["MK-KAVERI"], **{path: 0})
            self.assertEqual(pricing.validate_rate_card(card), [], path)
            node = pricing.full_rate_card(card)
            for k in path.split("."):
                node = node[k]
            self.assertEqual(node, 0, path)
        self.assertEqual(pricing.validate_rate_card(with_(MAKERS["MK-NANDI"], **{"commercial.margin_by_qty":
                                                                                  [{"min_qty": 5000, "margin_pct": 0}]})), [])

    def test_bad_values_are_refused(self):
        bad = {"materials.lamination_wastage_pct": -1, "commercial.margin_by_qty": [{"min_qty": 0, "margin_pct": 5}],
               "capability.flute_combos": ["XYZ"], "finishing.metallic_paper_unit": "sheet",
               "materials.papers_stocked": {"kraft": {"18": [900]}}}
        for p, v in bad.items():
            self.assertTrue(pricing.validate_rate_card(with_(MAKERS["MK-NANDI"], **{p: v})), p)
        self.assertEqual(pricing.full_rate_card(with_(MAKERS["MK-NANDI"], **{"capability.flute_combos": []}))["capability"]["flute_combos"], ["B", "BC"])   # 17 Dec (F5): walls left blank are assumed


class WallConstruction(unittest.TestCase):
    def test_ticks_are_exactly_what_is_offered(self):
        rc = with_(MAKERS["MK-NANDI"], **{"capability.flute_combos": ["E", "B", "BB", "AB", "ABC", "BBC"]})
        opts = pricing.board_options(pricing.full_rate_card(rc), "rsc")
        self.assertEqual(opts["flutes"], {3: ["E", "B"], 5: ["BB", "AB"], 7: ["ABC", "BBC"]})
        self.assertEqual(pricing.board_options(pricing.full_rate_card(rc), "mailer")["flutes"], {3: ["E", "B"]})    # BB/AB aren't mailer boards
        self.assertFalse(pricing.quote({**RSC, "ply": 5, "flute": "BC"}, rc)["can_make"])
        self.assertTrue(pricing.quote({**RSC, "ply": 5, "flute": "AB"}, rc)["can_make"])

    def test_thickness_and_take_up_per_flute(self):
        rc = with_(MAKERS["MK-NANDI"], **{"capability.flute_combos": ["AB", "ABC", "BBC"]})
        for ply, fl, cal in ((5, "AB", 7.5), (7, "ABC", 12.0), (7, "BBC", 10.0)):
            q = pricing.quote({**RSC, "ply": ply, "flute": fl}, rc)
            self.assertTrue(q["can_make"], (fl, q["cannot"]))
            self.assertEqual(q["geometry"]["caliper_mm"], cal)
            meds = [l for l in q["board"]["layers"] if "takeup" in l]
            self.assertEqual([l["role"][0] for l in meds], list(fl))
            self.assertEqual([l["takeup"] for l in meds], [pricing.full_rate_card(rc)["materials"]["takeup"][f] for f in fl])

    def test_migrated_card_refuses_only_what_it_never_offered(self):
        nandi = migrated(MAKERS["MK-NANDI"])
        self.assertNotIn("BB", nandi["capability"]["flute_combos"])            # BC can be made: BB was never offered
        self.assertNotIn("BB", pricing.board_options(pricing.full_rate_card(MAKERS["MK-NANDI"]), "rsc")["flutes"][5])
        self.assertIn("Does not make BB board", pricing.quote({**RSC, "ply": 5, "flute": "BB"}, nandi)["cannot"])

    def test_old_seven_ply_keeps_its_code(self):
        self.assertEqual(pricing.combo_key(7, "BC"), "BCC")
        self.assertEqual(pricing.COMBO_SPEC["BCC"], (7, "BC"))
        self.assertIn("BCC", pricing.derived_combos(MAKERS["MK-NANDI"]))


class ScreenPrinting(unittest.TestCase):
    def card(self, **extra):
        return with_(MAKERS["MK-NANDI"], **{"capability.print_methods": ["none", "flexo", "screen"], **extra})

    def test_priced_from_its_rates(self):
        sp = {**RSC, "print_method": "screen", "print_colours": 2}
        a = pricing.quote(sp, self.card())
        self.assertTrue(a["can_make"], a["cannot"])
        self.assertIn("Screen print", [r["op"] for r in a["selected"]["routing"]])
        b = pricing.quote(sp, self.card(**{"printing.screen_per_1000": 800}))
        self.assertGreater(b["selected"]["per_box"], a["selected"]["per_box"])
        z = pricing.quote(sp, self.card(**{"printing.screen_per_1000": 0, "printing.screen_setup": 0}))
        self.assertEqual(next(l for l in z["selected"]["cost_split"] if l["key"] == "print")["per_box"], 0)

    def test_off_by_default_and_colour_limit(self):
        self.assertIn("No screen printing", pricing.quote({**RSC, "print_method": "screen"}, MAKERS["MK-NANDI"])["cannot"])
        self.assertIn("Prints up to 2 colours",
                      pricing.quote({**RSC, "print_method": "screen", "print_colours": 3}, self.card())["cannot"])


class FinishingTechniques(unittest.TestCase):
    def test_each_extra_prices_with_its_block(self):
        base = pricing.quote({**MAILER, "print_method": "flexo"}, MAKERS["MK-NANDI"])["selected"]
        for x, (_lab, _m, block, run, _t) in pricing.FINISH_EXTRAS.items():
            q = pricing.quote({**MAILER, "print_method": "flexo", "extras": [x]}, MAKERS["MK-NANDI"])["selected"]
            with self.subTest(extra=x):
                self.assertGreater(q["per_box"], base["per_box"])
                if not block.endswith("_setup"):
                    self.assertIn(block, [o["key"] for o in q["one_time"]])
        mp = pricing.quote({**MAILER, "extras": ["metallic_paper"]}, MAKERS["MK-NANDI"])["selected"]
        kg = pricing.quote({**MAILER, "extras": ["metallic_paper"]},
                           with_(MAKERS["MK-NANDI"], **{"finishing.metallic_paper_unit": "kg"}))["selected"]
        self.assertGreater(mp["per_box"], kg["per_box"])        # ₹30 a kg of ~150 g paper < ₹30 a m²

    def test_hints_are_two_or_three_words(self):
        for k, h in list(level_look.EXTRA_HINT.items()) + list(level_look.METHOD_HINT.items()):
            self.assertTrue(2 <= len(h.replace(",", "").split()) <= 3, (k, h))
        self.assertEqual(set(level_look.EXTRA_LABEL), set(pricing.EXTRAS))


class OwnPricesAndStock(unittest.TestCase):
    def test_paper_stock_derives_from_grades_and_warns(self):
        rc = MAKERS["MK-NANDI"]
        ps = pricing.derived_papers(rc)
        self.assertIn(150, ps["kraft"]["18"])
        self.assertEqual(pricing.stock_warnings(with_(rc, **{"materials.papers_stocked": ps})), [])
        w = pricing.stock_warnings(with_(rc, **{"materials.papers_stocked": {"kraft": {"18": [120]}}}))
        # 19 Dec (BOARD_FROM_STOCK B3/B9): the strengths are built from the stocked kraft, so no grade can name a kraft paper it lacks
        self.assertFalse(any("kraft isn't" in x["text"] and "white-top" not in x["text"] for x in w))
        self.assertEqual(pricing.full_rate_card(with_(rc, **{"materials.papers_stocked": {"kraft": {"18": [120]}}}))
                         ["materials"]["grades"]["standard"]["top_gsm"], 120)

    def test_kraft_chip_price_replaces_bf_and_band(self):
        rc = with_(MAKERS["MK-NANDI"], **{"board_source": "reels", "materials.paper_gsm_extra": {"lt120": 0, "lt140": 3}})
        b0 = pricing.board_build(pricing.norm_spec(RSC, pricing.full_rate_card(rc)), pricing.full_rate_card(rc))
        med = next(l for l in b0["layers"] if "takeup" in l)
        self.assertEqual(med["per_kg"], 37 + 3)                         # 18 BF + the 120–139 GSM band
        own = with_(rc, **{"materials.papers_stocked": {"kraft": {"18": [120, 150]}, "prices": {"kraft": {"18": {"120": 39}}}}})
        b1 = pricing.board_build(pricing.norm_spec(RSC, pricing.full_rate_card(own)), pricing.full_rate_card(own))
        self.assertEqual(next(l for l in b1["layers"] if "takeup" in l)["per_kg"], 39)     # not 39 + 3
        self.assertEqual(b1["layers"][0]["per_kg"], 37)                   # 150 GSM liner: no chip price, BF price

    def test_carton_gsm_price(self):
        kav = MAKERS["MK-KAVERI"]
        a = pricing.quote(CARTON, kav)["selected"]["per_box"]
        b = pricing.quote(CARTON, with_(kav, **{"carton.boards.gd2.gsm_prices": {"300": 50}}))["selected"]["per_box"]
        c = pricing.quote(CARTON, with_(kav, **{"carton.boards.gd2.gsm_prices": {"350": 50}}))["selected"]["per_box"]
        self.assertGreater(b, a)
        self.assertEqual(c, a)                                           # another GSM's price leaves 300 GSM alone


class Commercial(unittest.TestCase):
    def test_margin_slabs(self):
        rc = with_(MAKERS["MK-NANDI"], **{"commercial.margin_by_qty": [{"min_qty": 2000, "margin_pct": 5}]})
        q = pricing.quote({**RSC, "quantity": 1000}, rc, breaks=[1000, 2000, 5000])
        base = pricing.quote({**RSC, "quantity": 1000}, MAKERS["MK-NANDI"], breaks=[1000, 2000, 5000])
        self.assertEqual(q["breaks"][0]["per_box"], base["breaks"][0]["per_box"])      # below the slab: 15%
        self.assertLess(q["breaks"][1]["per_box"], base["breaks"][1]["per_box"])
        self.assertEqual(pricing.margin_for(rc["commercial"], 5000), 5)

    def test_other_charge_percent_of_cost(self):
        rc = with_(MAKERS["MK-NANDI"], other_charges=[{"name": "Misc", "basis": "pct", "inr": 10}])
        a = pricing.quote(RSC, MAKERS["MK-NANDI"])["selected"]
        b = pricing.quote(RSC, rc)["selected"]
        cost = sum(r["per_box"] for r in a["cost_split"] if r["key"] not in ("margin", "min_job", "tooling"))
        misc = next(r for r in b["cost_split"] if r["label"] == "Misc")["per_box"]
        self.assertAlmostEqual(misc, cost * 0.10, delta=0.02)
        self.assertEqual(pricing.validate_rate_card(rc), [])

    def test_lamination_wastage(self):
        sp = {**MAILER, "print_method": "flexo", "finish": "gloss_lam"}
        card = with_(MAKERS["MK-KAVERI"], **{"capability.print_methods": ["none", "flexo", "offset"]})
        a = pricing.quote(sp, card)["selected"]
        b = pricing.quote(sp, with_(card, **{"materials.lamination_wastage_pct": 20}))["selected"]
        self.assertGreater(b["per_box"], a["per_box"])
        lam = lambda s: next(r for r in s["routing"] if "lamination" in r["op"])["units"]  # noqa: E731
        self.assertGreater(lam(b), lam(a))


class DynamicQuotation(unittest.TestCase):
    """One visibility rule (catalog.shown / maker.js shown): unticked capabilities hide their Quotation inputs, ticking
    shows them again; hidden values are kept and prices don't move."""

    def vis(self, rc):
        return set(catalog.visible_fields(rc))

    def test_print_methods_and_finishes(self):
        kav = MAKERS["MK-KAVERI"]
        on = self.vis(kav)
        self.assertTrue({"printing.offset_plate", "printing.flexo_makeready", "finishing.gloss_lam_per_m2"} <= on)
        off = self.vis(with_(kav, **{"capability.print_methods": ["none", "flexo"], "capability.materials": ["corrugated"]}))
        self.assertFalse({"printing.offset_plate", "printing.offset_per_1000"} & off)
        self.assertNotIn("printing.screen_setup", on)
        self.assertIn("printing.screen_setup", self.vis(with_(kav, **{"capability.print_methods": ["none", "screen"]})))
        part = self.vis(with_(kav, **{"capability.finishes": ["none", "gloss_lam"], "capability.extras": ["emboss"]}))
        self.assertIn("finishing.gloss_lam_per_m2", part)
        self.assertFalse({"finishing.matte_lam_per_m2", "finishing.spot_uv_block"} & part)
        self.assertTrue({"finishing.emboss_block", "finishing.emboss_per_1000"} <= part)

    def test_box_types_board_source_and_plies(self):
        kav = MAKERS["MK-KAVERI"]
        no_corr = self.vis(with_(kav, **{"capability.materials": ["carton"], "capability.carton_backings": ["card"]}))
        self.assertFalse({"materials.paper_bf", "printing.flexo_makeready", "making.corrugation_by_qty"} & no_corr)
        self.assertIn("carton.boards", no_corr)
        no_card = self.vis(with_(kav, **{"capability.carton_backings": ["flute"]}))
        self.assertFalse({"carton.boards", "carton.folder_gluer.setup"} & no_card)
        self.assertIn("making.pasting_per_m2", no_card)
        sheets = self.vis(with_(MAKERS["MK-NANDI"], board_source="sheets"))
        self.assertFalse({"materials.paper_bf", "materials.starch_per_kg", "materials.takeup.E", "materials.trim_pct"} & sheets)
        self.assertIn("board_rates.ply_3", sheets)
        reels = self.vis(with_(MAKERS["MK-NANDI"], board_source="reels"))
        self.assertNotIn("board_rates.ply_3", reels)
        three = self.vis(with_(MAKERS["MK-NANDI"], **{"capability.flute_combos": ["E", "B"], "capability.plies": [3],
                                                      "capability.flutes": ["E", "B"]}))     # as the form writes them
        self.assertFalse({"board_rates.ply_5", "board_rates.ply_7", "materials.takeup.C", "materials.takeup.A"} & three)
        self.assertEqual(catalog.caliper_rows(with_(MAKERS["MK-NANDI"], **{"capability.flute_combos": ["E", "BC", "ABC"]})),
                         ["E", "BC", "ABC"])

    def test_operations_follow_the_designs(self):
        nandi = with_(MAKERS["MK-NANDI"], **{"capability.designs_by_material": {"corrugated": ["0201"], "carton": []}})
        v = self.vis(nandi)
        self.assertIn("operations.slot_crease.setup", v)
        self.assertNotIn("operations.die_cut.setup", v)                  # no die-cut design ticked
        self.assertFalse(catalog.shown("need:die_cut|need:rotary_die", nandi))   # so no "Dies you hold" step
        mail = with_(nandi, **{"capability.designs_by_material": {"corrugated": ["0201", "0427"], "carton": []}})
        self.assertIn("operations.die_cut.setup", self.vis(mail))
        self.assertTrue(catalog.shown("need:die_cut", mail))
        lock = with_(MAKERS["MK-KAVERI"], **{"capability.designs_by_material": {"corrugated": ["0713"], "carton": []}})
        self.assertIn("lock_bottom", catalog.implied_ops(lock))
        # prices never follow the visibility: the hidden die-cut rate still prices a die-cut brief
        self.assertEqual(pricing.quote(MAILER, MAKERS["MK-NANDI"])["selected"]["per_box"],
                         pricing.quote(MAILER, with_(MAKERS["MK-NANDI"], **{"capability.designs": None}))["selected"]["per_box"])

    def test_hidden_values_are_kept_and_prices_hold(self):
        kav = MAKERS["MK-KAVERI"]
        off = with_(kav, **{"capability.print_methods": ["none", "flexo"]})
        self.assertEqual(pricing.full_rate_card(off)["printing"]["offset_per_1000"], 260)
        self.assertEqual(pricing.quote(RSC, off)["selected"]["per_box"], pricing.quote(RSC, kav)["selected"]["per_box"])

    def test_js_rule_matches(self):
        js = (ROOT / "web" / "maker" / "maker.js").read_text()
        self.assertIn("if (c.startsWith('need:')) return impliedOps().has(c.slice(5));", js)
        self.assertIn("more: false", js)
        self.assertNotIn("Not run at your factory", js)


class FieldInfoAndPlacement(unittest.TestCase):
    NEW = ["capability.flute_combos", "materials.papers_stocked", "materials.papers_stocked.prices",
           "carton.boards.*.gsm_prices", "materials.lamination_wastage_pct", "printing.screen_setup",
           "printing.screen_per_1000", "commercial.margin_by_qty", "finishing.metallic_paper_unit",
           "finishing.metallic_paper_premium", "materials.wastage.setup_sheets.screen_per_colour",
           "materials.wastage.run_pct.screen"] + [f"finishing.{a}_{b}" for a in ("cold_foil", "emboss", "deboss", "raised_uv",
                                                                                   "textured") for b in ("block", "per_1000")]

    def test_every_new_field_has_a_short_definition(self):
        for k in self.NEW:
            self.assertIn(k, INFO, k)
            self.assertLessEqual(len(INFO[k]["text"].split()), 35, k)

    def test_placement(self):
        where = {f[0]: s["id"] for s in catalog.RATE_SECTIONS for f in s["fields"]}
        self.assertEqual(where["capability.flute_combos"], "corr_stock")            # 15 Dec (Factory matrix): What you stock
        self.assertEqual(where["materials.papers_stocked"], "corr_stock")
        self.assertEqual(where["printing.screen_setup"], "screen")
        ids = [s["id"] for s in catalog.RATE_SECTIONS]
        self.assertEqual(ids.index("screen"), ids.index("digital") + 1)   # next to Digital
        self.assertEqual(where["commercial.margin_by_qty"], "commercial")
        self.assertEqual(where["finishing.emboss_block"], "finishing")
        self.assertFalse({"joints_on", "ops"} & set(ids))                 # "Operations you run" removed
        self.assertIn("pct", pricing.OTHER_BASIS)

    def test_new_offset_card_gets_four_colours(self):
        d = tempfile.mkdtemp()
        db.UPLOADS = Path(d) / "uploads"
        db.init(Path(d) / "t.db")
        r = server.h_maker_create(None, {"name": "New", "data": {"capability": {"print_methods": ["none", "offset"]}}})
        self.assertEqual(r["data"]["capability"]["max_colours"], 4)
        r = server.h_maker_create(None, {"name": "Flexo"})
        self.assertEqual(r["data"]["capability"]["max_colours"], 2)
        self.assertEqual(pricing.full_rate_card(MAKERS["MK-NANDI"])["capability"]["max_colours"], 2)   # saved: unchanged


class BrandSide(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        db.UPLOADS = Path(d) / "uploads"
        db.init(Path(d) / "t.db")
        for mid, data in catalog.DEMO_MAKERS:
            db.maker_put(mid, data)

    def look(self, maker, **sets):
        b = server.h_brief_create(None, {"maker": maker})
        server.h_brief_config_set((b["id"],), {"set": {"style": "mailer", "inner_dims": [250, 180, 80], "quantity": 1000,
                                                       "print_look": "logo", **sets}, "lite": True})
        return level_look.h_look((b["id"],), {}, server.H)

    def test_only_ticked_touches_and_screen(self):
        g = {x["key"]: x for x in self.look("MK-NANDI")["groups"]}
        self.assertNotIn("extras", g)
        # Printing row (12 Dec, research/print-methods): any factory with 2+ suitable methods, not only screen
        pm = pricing.full_rate_card(MAKERS["MK-NANDI"])["capability"]["print_methods"]
        self.assertTrue(set(o["value"] for o in g.get("print_method", {}).get("options", [])) <= set(pm))
        db.maker_put("MK-NANDI", with_(MAKERS["MK-NANDI"], **{"capability.extras": ["emboss"],
                                                              "capability.print_methods": ["none", "flexo", "screen"]}))
        g = {x["key"]: x for x in self.look("MK-NANDI")["groups"]}
        self.assertEqual([o["value"] for o in g["extras"]["options"]], ["emboss"])
        self.assertEqual(g["extras"]["options"][0]["hint"], "Raised to touch")
        self.assertEqual([o["value"] for o in g["print_method"]["options"]], ["flexo", "screen"])


if __name__ == "__main__":
    unittest.main()
