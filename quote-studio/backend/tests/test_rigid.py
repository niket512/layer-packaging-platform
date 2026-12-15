"""Rigid boxes, phase 2a (research/material-layer/RIGID_SPEC.md): the rigid route, rate card, designs and brief fields.

The first class proves zero price change against the snapshot taken before this work
(quote-studio-snapshots/2026-12-06-before-rigid2/): every demo card (Ivory included, which now also makes rigid), the
saved-card variants of test_fixes and every card migrated by the form, times every reference brief and sample; plus
the same routes, tabs, designs and visible fields for every card that doesn't make rigid.
Run from quote-studio/:  QS_QUIET=1 python3 -m unittest discover -s backend/tests -v"""
import copy
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["OPENAI_API_KEY"] = ""

import catalog  # noqa: E402
import designs  # noqa: E402
import pricing  # noqa: E402
import spec  # noqa: E402
from test_fixes import RSC, MAILER, CARTON, saved_cards, with_  # noqa: E402
from test_material_layer import SNAP_RUNNER, essentials, reference_specs  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-06-before-rigid2" / "backend"
MAKERS = dict(catalog.DEMO_MAKERS)
IVORY = MAKERS["MK-IVORY"]
INFO = {e["key"]: e for e in json.loads((ROOT / "web" / "maker" / "field_info.json").read_text())}
KRAFT_SHADE_FIELDS = {*{"materials.white_top_by_bf", "materials.duplex_per_kg", "materials.duplex_back", "materials.duplex_white_back_per_kg", "capability.white_inside", "materials.inside_paper"}, "materials.kraft_shades", "materials.kraft_shade_extra",   # kraft shade rows (12 Dec)
                      "making.corrugation_by_qty",           # corrugation by quantity (12 Dec)
                      "printing.digital_card_per_m2", "printing.digital_card_setup",   # print methods (12 Dec)
                      "printing.digital_white_per_m2",
                      "capability.board_make", "making.sheet_pasting_per_m2", "materials.pasting_waste_pct",   # sheet
                      "making.paster_sheets_hr", "making.pasting_unit", "making.litholam_setup",               # pasting
                      "making.litholam_setup_sheets", "capability.litholam_make"}                              # (12 Dec)
RIGID = ["R-LID", "R-LIDF", "R-BOOK", "R-DRAW", "R-NECK", "R-FOLD", "R-HINGE", "R-DOOR"]   # R-FOLD: 12 Dec; R-HINGE, R-DOOR: 13 Dec
CHECK = {"inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art", "print_method": "offset", "print_colours": 4,
         "finish": "matte_lam", "quantity": 1000}

CARD_RUNNER = r"""
import json, os, sys
sys.path.insert(0, os.getcwd())
import catalog, pricing
cards = json.load(sys.stdin)
out = []
for rc in cards:
    out.append({"materials": pricing.materials_offered(rc), "routes": pricing.routes_offered(rc),
                "designs": pricing.maker_designs(rc), "tabs": catalog.quote_tabs(rc),
                "quote_fields": catalog.visible_fields(rc, "quote"), "factory_fields": catalog.visible_fields(rc, "factory")})
json.dump(out, sys.stdout, default=str)
"""


def cards():
    out = [(m, rc) for m, rc in catalog.DEMO_MAKERS] + [(n, rc) for n, rc in saved_cards()]
    return out + [(n + " · form", json.loads(json.dumps(pricing.card_for_form(rc)))) for n, rc in out]


def without_rigid(rc):
    """The card as the code before rigid read it: no rigid material, no rigid design ticks."""
    rc = copy.deepcopy(rc)
    cap = rc.get("capability") or {}
    if isinstance(cap.get("materials"), list):
        cap["materials"] = [m for m in cap["materials"] if m != "rigid"]
    if isinstance(cap.get("designs_by_material"), dict):
        cap["designs_by_material"].pop("rigid", None)
        if not cap["designs_by_material"]:
            cap.pop("designs_by_material")
    return rc


def run_snapshot(runner, payload):
    r = subprocess.run([sys.executable, "-c", runner], input=json.dumps(payload), capture_output=True, text=True,
                       cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=1200)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def q(design, rc=IVORY, **over):
    return pricing.quote({**CHECK, "design": design, **over}, rc)


def card(**paths):
    return with_(IVORY, **paths)


# FLOW_V2: one corrugation input (the quantity ladder); the minimum orders moved to one Factory card
FLOW_V2_MOVED = {"making.min_job_value", "capability.min_qty", "carton.min_qty", "rigid.min_qty"}
PROFILE_FIELDS = {"profile.certifications", "profile.testing_lab", "profile.samples",
                  "capability.diecut_max_mm", "carton.folder_gluer.min_mm", "carton.folder_gluer.max_mm",
                  "rigid.machine.min_mm", "rigid.machine.max_mm"}   # profile and machine limits (13 Dec, BUILD_PLAN phase 5)
Q2_REMOVED = {"materials.white_top_per_kg", "geometry.blank_allowance_mm", "printing.offset_per_1000", "finishing.foil_block",
              "finishing.foil_per_1000", "rigid.extras.magnet_each", "rigid.extras.magnet_fit", "rigid.extras.ribbon_per_m",
              "rigid.extras.ribbon_fit", "calibration.factor", "materials.rates_updated", "carton.die.base",
              "carton.die.rule_per_inch"}      # Quotation phase Q2 (13 Dec): off the page; the engine still reads saved values
T7_FIELDS = {f"carton.die_cut.{k}" for k in ("die_base", "cut_per_inch", "crease_per_inch", "setup", "per_1000")} | {"step_minimums.carton_die_cut"}   # Fix plan T7
T8_FIELDS = {"rigid.wrap_printed", "rigid.printed_wrap_per_sheet"} | {f"bought_inserts.{k}" for k in ("unit", "foam", "epe", "eva", "pulp", "honeycomb")}   # Fix plan T8
T5_FIELDS = {"capability.carton_backings"}     # the litho-lam tick under Corrugated board also shows on a corrugated-only card
Q6_FIELDS = {"finishing.soft_touch_per_m2", "finishing.thermal_per_m2", "finishing.uv_varnish_per_m2", "finishing.drip_off_per_m2",
             "rigid.inserts.velvet_per_box", "capability.extras_metallic"}   # Quotation Q6 (13 Dec): more films and coatings, velvet lining, metallic tick
Q6_RELABELED = {"capability.finishes", "capability.extras"}                 # now shown as groups / without metallic paper
Q4_FIELDS = {f"step_minimums.{k}" for k in ("flexo", "offset", "screen", "folder_gluer", "rigid_machine", "laminate", "varnish", "spot_uv",
                                             "foil", "emboss", "metallic_ink")}   # Quotation Q4 (13 Dec): a minimum ₹ a job per step
Q3_FIELDS = {"capability.split_big_boxes", "capability.litholam_seam", "operations.stitch.gi_per_kg", "operations.stitch.copper_per_kg",
             "operations.stitch.nickel_per_kg", "operations.stitch.pin_spacing_mm", "operations.stitch.g_per_pin"}   # Quotation Q3 (13 Dec): two engine settings get a tick box
Q2_FIELDS = {"geometry.blank_allowance_by_ply"}   # the one new field: allowance by ply
PANTONE_FIELDS = {"capability.pantone", "capability.press_units", "printing.pantone_setup", "printing.offset_extra_pass",
                 "printing.flexo_pantone_setup"}   # Pantone and press units (13 Dec, BUILD_PLAN phase 2)
MONO_FIELDS = {"capability.press_sheets_in", "printing.offset_slabs", "finishing.foil_per_sq_in",   # MONO_BUILD.md
               "finishing.foil_block_per_sq_in", "finishing.foil_min_block"}
FLOW_V2_GONE = {"making.corrugation_per_kg", "method", "selling_rate_per_kg"} | FLOW_V2_MOVED   # + material only


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-rigid code not found")
class ZeroPriceChange(unittest.TestCase):
    def test_every_card_and_brief_prices_as_before(self):
        specs = reference_specs() + [RSC, MAILER, CARTON, {**RSC, "pincode": "110001"}] + \
            [s["spec"] for s in catalog.SAMPLE_SPECS]
        js = [(sp, rc) for _n, rc in cards() for sp in specs]
        before = run_snapshot(SNAP_RUNNER, js)
        self.assertEqual(len(before), len(js))
        made = 0
        for (sp, rc), old in zip(js, before):
            with self.subTest(spec=sp, maker=rc["profile"].get("name")):
                self.assertEqual(essentials(pricing.quote(sp, rc)), essentials(old))
            made += bool(old.get("can_make"))
        self.assertGreater(made, 1000)

    def test_routes_tabs_designs_and_fields_as_before(self):
        cs = cards()
        before = run_snapshot(CARD_RUNNER, [without_rigid(rc) for _n, rc in cs])
        for (n, rc), old in zip(cs, before):
            rigid = "rigid" in pricing.materials_offered(rc)
            now = {"materials": pricing.materials_offered(rc), "routes": pricing.routes_offered(rc),
                   "designs": pricing.maker_designs(rc), "tabs": catalog.quote_tabs(rc),
                   "quote_fields": catalog.visible_fields(rc, "quote"),
                   "factory_fields": catalog.visible_fields(rc, "factory")}
            if rigid:                                  # Ivory, Kaveri: the same plus its rigid route, tab, designs and fields
                self.assertIn(rc["profile"]["name"], ("Ivory Lane Gift Boxes", "Kaveri Litho Cartons"), n)
                self.assertEqual([r for r in now["routes"] if r != "rigid"], old["routes"])
                self.assertEqual([c for c in now["designs"] if c not in RIGID], old["designs"])
                self.assertEqual([t for t in now["tabs"] if t != "rigid"], old["tabs"])
                for k in ("quote_fields", "factory_fields"):
                    self.assertEqual(sorted(p for p in now[k] if not p.startswith(("rigid.", "capability.rigid."))   # order: FLOW_V2
                                             and p not in KRAFT_SHADE_FIELDS | FLOW_V2_MOVED | MONO_FIELDS | PANTONE_FIELDS | PROFILE_FIELDS | Q2_FIELDS | Q3_FIELDS | Q4_FIELDS | Q6_FIELDS | T5_FIELDS | T7_FIELDS | T8_FIELDS),
                                      sorted(p for p in old[k] if p not in FLOW_V2_GONE | Q2_REMOVED | T5_FIELDS), n)
                continue
            for k in ("quote_fields", "factory_fields"):         # kraft shades (12 Dec) are new rows on reel cards
                now[k] = sorted(p for p in now[k] if p not in KRAFT_SHADE_FIELDS | FLOW_V2_MOVED | MONO_FIELDS | PANTONE_FIELDS | PROFILE_FIELDS | Q2_FIELDS | Q3_FIELDS | Q4_FIELDS | Q6_FIELDS | T5_FIELDS | T7_FIELDS | T8_FIELDS)
                old[k] = sorted(p for p in old[k] if p not in FLOW_V2_GONE | Q2_REMOVED | T5_FIELDS)
            with self.subTest(card=n):
                self.assertEqual(json.loads(json.dumps(now, default=str)), old)


class RigidPrices(unittest.TestCase):
    def test_spec_check_boxes_at_ivory(self):
        """RIGID_SPEC §5: 200 × 150 × 75 mm, 2 mm board, 4-colour art wrap, matte lamination, 1,000 units."""
        lid, book = q("R-LID"), q("R-BOOK", closure="magnet")
        self.assertTrue(lid["can_make"] and book["can_make"], (lid["cannot"], book["cannot"]))
        # demo recalibration (12 Dec 2026, RIGID_BUILD.md): was 40 and 60 before labour minutes, rejects, glue, margin
        self.assertAlmostEqual(lid["selected"]["per_box"], 49.9, delta=3)
        self.assertAlmostEqual(book["selected"]["per_box"], 79.2, delta=4)
        for r, lo, hi in ((lid, 35, 90), (book, 50, 150)):       # the spec's bands, per box and landed
            self.assertTrue(lo <= r["selected"]["per_box"] <= hi)
            self.assertTrue(lo <= r["selected"]["landed_per_box"] <= hi)

    def test_all_five_designs_price_and_fall_with_quantity(self):
        for d in RIGID:
            per = [q(d, quantity=n)["selected"]["per_box"] for n in (500, 1000, 2000)]
            self.assertEqual(per, sorted(per, reverse=True), d)
            self.assertTrue(30 < per[1] < 150, (d, per))

    def test_cost_split_names_the_rigid_costs_and_sums(self):
        sel = q("R-BOOK")["selected"]
        keys = [r["key"] for r in sel["cost_split"]]
        for k in ("greyboard", "wrap_paper", "hand_work", "closures", "print", "finishing", "margin"):
            self.assertIn(k, keys)
        self.assertAlmostEqual(sum(r["per_box"] for r in sel["cost_split"]), sel["per_box"], delta=0.02)

    def test_quote_shape(self):
        r = q("R-DRAW", quantity_breaks=[500, 2000])
        for k in ("breaks", "selected", "terms", "explain", "route_options", "routing", "layout", "board", "geometry"):
            self.assertIn(k, r)
        self.assertEqual(r["route"], "rigid_hand")
        self.assertEqual([b["qty"] for b in r["breaks"]], [500, 1000, 2000])
        self.assertEqual(r["geometry"]["style"], "rigid")
        self.assertIn("parts", r["geometry"]["rigid"])
        self.assertTrue(r["layout"]["ups"] >= 1 and r["layout"]["sheet_mm"])
        self.assertEqual(r["terms"]["lead_days"], 15 + IVORY["commercial"]["lead"]["new_die"])
        self.assertEqual(q("R-DRAW", design_status="repeat")["terms"]["lead_days"], 15)
        self.assertEqual(sum(o["inr"] for o in q("R-DRAW", design_status="repeat")["selected"]["one_time"]), 0)
        self.assertIn("greyboard", r["board"]["label"])

    def test_small_orders_cost_more_and_go_for_review(self):
        small, big = q("R-LID", quantity=100), q("R-LID")
        self.assertGreater(small["selected"]["per_box"], big["selected"]["per_box"])
        self.assertIn("Below your rigid MOQ of 200", small["review"])
        self.assertEqual(small["status_hint"], "needs_review")
        self.assertEqual(big["status_hint"], "auto")

    def test_machine_wins_on_long_runs(self):
        both = card(**{"capability.rigid.make": "both"})
        self.assertEqual(pricing.quote({**CHECK, "design": "R-LID", "quantity": 5000}, both)["route"], "rigid_machine")
        self.assertEqual(q("R-LID", quantity=5000)["route"], "rigid_hand")       # Ivory works by hand
        slow = card(**{"capability.rigid.make": "both", "rigid.machine.setup": 400000})
        self.assertEqual(pricing.quote({**CHECK, "design": "R-LID", "quantity": 1000}, slow)["route"], "rigid_hand")
        r = pricing.quote({**CHECK, "design": "R-LID", "quantity": 5000}, both)
        self.assertEqual({o["route"] for o in r["route_options"]}, {"rigid_hand", "rigid_machine"})

    def test_board_and_size_move_the_price(self):
        self.assertGreater(q("R-LID", greyboard_mm=2.5)["selected"]["per_box"], q("R-LID", greyboard_mm=1.5)["selected"]["per_box"])
        self.assertGreater(q("R-LID", inner_dims=[300, 220, 100])["selected"]["per_box"], q("R-LID")["selected"]["per_box"])
        lid = q("R-LID")
        self.assertGreater(q("R-LID", insert="eva")["selected"]["per_box"], lid["selected"]["per_box"])
        self.assertGreater(q("R-LID", closure="ribbon")["selected"]["per_box"], lid["selected"]["per_box"])
        self.assertLess(q("R-BOOK", closure="none")["selected"]["per_box"], q("R-BOOK")["selected"]["per_box"])

    def test_typed_zero_stays_zero(self):
        for path in ("rigid.extras.magnet_pair", "rigid.hand.assembly_per_box", "rigid.board_waste_pct",
                     "rigid.hand.corner_stay_per_shell", "rigid.inserts.satin_per_box"):
            c = card(**{path: 0})
            self.assertEqual(pricing.validate_rate_card(c), [], path)
            node = pricing.full_rate_card(c)
            for k in path.split("."):
                node = node[k]
            self.assertEqual(node, 0, path)
        zero = card(**{"rigid.extras.magnet_pair": 0, "rigid.hand.assembly_per_box": 0,
                       "rigid.hand.labour_day_inr": None})          # per-piece rates (minutes off)
        split = {r["key"]: r["per_box"] for r in pricing.quote({**CHECK, "design": "R-BOOK"}, zero)["selected"]["cost_split"]}
        self.assertNotIn("closures", split)
        per_piece = card(**{"rigid.hand.labour_day_inr": None})
        self.assertLess(split["hand_work"], {r["key"]: r["per_box"] for r in pricing.quote({**CHECK, "design": "R-BOOK"}, per_piece)
                                             ["selected"]["cost_split"]}["hand_work"])

    def test_wraps_closures_and_stock(self):
        self.assertIn("Textured paper isn't printed (foil or emboss instead)", q("R-LID", wrap="texture")["cannot"])
        plain = q("R-LID", wrap="texture", print_method="none", finish="none", extras=["foil"])
        self.assertTrue(plain["can_make"], plain["cannot"])
        self.assertIn("Does not wrap in velvet", q("R-LID", wrap="velvet", print_method="none", finish="none")["cannot"])
        self.assertEqual(q("R-LID", closure="magnet")["spec"]["closure"], "none")     # magnets: the book box only
        self.assertEqual(q("R-DRAW", closure="magnet")["spec"]["closure"], "ribbon")
        self.assertEqual(q("R-LID", greyboard_mm=3.0)["spec"]["greyboard_mm"], 2.5)        # Ivory stocks 1.5-2.5
        no_mag = card(**{"capability.rigid.closures": ["ribbon"]})
        self.assertIn("Does not fit magnets", pricing.quote({**CHECK, "design": "R-BOOK"}, no_mag)["cannot"])
        self.assertIn("Does not make satin inserts for rigid boxes",
                      pricing.quote({**CHECK, "design": "R-LID", "insert": "satin"},
                                    card(**{"capability.rigid.inserts": ["eva"]}))["cannot"])

    def test_defaults_from_the_design_and_size(self):
        s = pricing.norm_spec({"design": "R-BOOK", "inner_dims": [120, 80, 40]}, pricing.full_rate_card(IVORY))
        self.assertEqual((s["route"], s["material"], s["greyboard_mm"], s["wrap"], s["closure"]),
                         ("rigid", "rigid", 1.5, "art", "magnet"))
        self.assertEqual(pricing.norm_spec({"design": "R-DRAW", "inner_dims": [400, 300, 100]})["greyboard_mm"], 2.5)
        self.assertEqual(pricing.norm_spec({"design": "R-DRAW", "inner_dims": [250, 150, 60]})["closure"], "ribbon")
        self.assertEqual(pricing.norm_spec({"design": "R-LID", "print_method": "flexo"})["print_method"], "offset")
        self.assertEqual(pricing.norm_spec({"design": "R-LID", "insert": "partition"})["insert"], "paperboard")

    def test_too_shallow_is_refused_not_an_error(self):
        r = q("R-NECK", inner_dims=[100, 100, 30])
        self.assertFalse(r["can_make"])
        self.assertTrue(any("too shallow" in c for c in r["cannot"]), r["cannot"])


class RouteOffered(unittest.TestCase):
    def test_only_where_rigid_is_made(self):
        for mid, rc in catalog.DEMO_MAKERS:
            made = "rigid" in pricing.materials_offered(rc)
            self.assertEqual("rigid" in pricing.routes_offered(rc), made, mid)
            self.assertEqual(bool(set(RIGID) & set(pricing.maker_designs(rc))), made, mid)
            self.assertEqual(q("R-LID", rc)["can_make"], made, mid)
        self.assertEqual([m for m, rc in catalog.DEMO_MAKERS if "rigid" in pricing.materials_offered(rc)],
                         ["MK-KAVERI", "MK-IVORY"])                  # Kaveri since DEMO_VERSION 7 (the /b/kaveri demo)
        self.assertIn("Does not make rigid boxes", q("R-LID", MAKERS["MK-LAKEVIEW"])["cannot"])

    def test_kaveri_gains_only_the_rigid_route(self):
        kav = MAKERS["MK-KAVERI"]
        self.assertEqual(pricing.routes_offered(kav), ["corrugated", "litholam", "card", "rigid"])
        self.assertEqual(pricing.routes_offered(without_rigid(kav)), ["corrugated", "litholam", "card"])
        self.assertEqual([c for c in pricing.maker_designs(kav) if c not in RIGID], pricing.maker_designs(without_rigid(kav)))
        self.assertEqual(pricing.validate_rate_card(kav), [])
        for sp in [s["spec"] for s in catalog.SAMPLE_SPECS] + [RSC, MAILER, CARTON]:   # non-rigid briefs: identical
            self.assertEqual(essentials(pricing.quote(sp, kav)), essentials(pricing.quote(sp, without_rigid(kav))))

    def test_spec_check_boxes_at_kaveri(self):
        lid, book = q("R-LID", MAKERS["MK-KAVERI"]), q("R-BOOK", MAKERS["MK-KAVERI"], closure="magnet")
        for r, lo, hi in ((lid, 35, 90), (book, 50, 150)):       # RIGID_SPEC bands, per box and landed
            self.assertTrue(r["can_make"], r["cannot"])
            self.assertTrue(lo <= r["selected"]["per_box"] <= hi, r["selected"]["per_box"])
            self.assertTrue(lo <= r["selected"]["landed_per_box"] <= hi, r["selected"]["landed_per_box"])

    def test_designs_ticked_per_material(self):
        only_lid = card(**{"capability.designs_by_material": {"rigid": ["R-LID"]}})
        self.assertTrue(pricing.quote({**CHECK, "design": "R-LID"}, only_lid)["can_make"])
        self.assertIn("Does not make this rigid design (rigid magnetic book box)",
                      pricing.quote({**CHECK, "design": "R-BOOK"}, only_lid)["cannot"])
        # rigid ticks never change the folded designs: Ivory still derives them from its styles and operations
        no_rigid = copy.deepcopy(IVORY)
        no_rigid["capability"].pop("designs_by_material")
        no_rigid["capability"]["materials"] = ["corrugated", "carton"]
        self.assertEqual([c for c in pricing.maker_designs(IVORY) if c not in RIGID], pricing.maker_designs(no_rigid))
        self.assertEqual(pricing.maker_designs(IVORY)[-len(RIGID):], RIGID)

    def test_rigid_twin_and_ways(self):
        s = pricing.norm_spec({"design": "0300", "material": "rigid", "inner_dims": [200, 150, 75]}, pricing.full_rate_card(IVORY))
        self.assertEqual((s["design"], s["twin_of"], s["route"]), ("R-LID", "0300", "rigid"))
        for code, twin in (("0330", "R-LIDF"), ("0509", "R-DRAW"), ("0418", "R-BOOK"), ("0306", "R-LID")):
            self.assertEqual(designs.rigid_twin(code), twin)
        w = pricing.ways({"design": "0300", "inner_dims": [200, 150, 75], "quantity": 1000, "print_method": "offset",
                          "print_colours": 4}, IVORY)
        rigid = next(x for x in w if x["route"] == "rigid")
        self.assertEqual((rigid["design"], rigid["label"]), ("R-LID", "Rigid"))
        self.assertFalse(any(x["route"] == "rigid" for x in pricing.ways({"design": "0300", "inner_dims": [200, 150, 75]},
                                                                          MAKERS["MK-NANDI"])))
        # no twin: a rigid ask on a folded design keeps today's route
        self.assertEqual(pricing.norm_spec({"design": "0201", "material": "rigid"})["route"], "corrugated")

    def test_chat_sees_rigid_designs_only_where_made(self):
        import ask
        from types import SimpleNamespace
        H = SimpleNamespace(designs=designs, pricing=pricing, rate_card=lambda b: MAKERS.get(b.get("maker_id")))
        for mid, want in (("MK-LAKEVIEW", False), ("MK-KAVERI", True), ("MK-IVORY", True)):
            ok, no = ask._makeable_designs({"maker_id": mid}, H)
            self.assertEqual("R-BOOK" in {d["code"] for d in ok}, want, mid)
            self.assertNotIn("R-BOOK", {d["code"] for d in no})


class Validation(unittest.TestCase):
    def test_defaults_and_demo_validate(self):
        self.assertEqual(pricing.validate_rate_card({}), [])
        self.assertEqual(pricing.validate_rate_card(IVORY), [])

    def test_bad_values_are_refused(self):
        bad = {"rigid.greyboard": {"9.0": {"gsm": 900, "per_kg": 40}}, "rigid.board_sheet_mm": [0, 700],
               "rigid.boards": [{"kind": "greyboard", "mm": 9, "gsm": 900, "per_kg": 40}],             # 16 Dec: rows, 0.5–6 mm
               "rigid.wraps": {"art": {"unit": "sheet", "rate": 90}}, "rigid.turn_in_mm": 60,
               "capability.rigid.make": "robot", "capability.rigid.greyboard": ["9.0"],
               "capability.rigid.wraps": ["silk"], "capability.rigid.closures": ["zip"],
               "capability.designs_by_material": {"rigid": ["0201"]}, "rigid.hand.wrap_per_shell": {"m": -1},
               "rigid.machine.setup": "lots"}
        for path, v in bad.items():
            problems = pricing.validate_rate_card(card(**{path: v}))
            self.assertTrue(problems, path)
        self.assertIn("rigid.wraps.velvet",                         # per kg needs a GSM
                      pricing.validate_rate_card(card(**{"rigid.wraps": {"velvet": {"unit": "kg", "rate": 90, "gsm": 0}}})))

    def test_new_fields_change_nothing_elsewhere(self):
        """Rigid rates never move a corrugated or carton quote (they are read only on the rigid route)."""
        squeezed = card(**{"rigid.extras.magnet_pair": 99, "rigid.hand.wrap_per_shell": {"s": 50, "m": 50, "l": 50},
                           "rigid.greyboard": {"2.0": {"gsm": 1250, "per_kg": 400}}, "capability.rigid.make": "machine"})
        for sp in (MAILER, {"design": "0320", "inner_dims": [300, 220, 100], "quantity": 500, "print_method": "offset"}):
            self.assertEqual(essentials(pricing.quote(sp, squeezed)), essentials(pricing.quote(sp, IVORY)))


class BriefFields(unittest.TestCase):
    def test_clean_and_pricing_spec(self):
        self.assertEqual(spec.clean("greyboard_mm", "2.24"), 2.2)          # 16 Dec (RIGID_BOARDS_MATRIX R3): to 0.1 mm
        self.assertEqual(spec.clean("greyboard_mm", 2.3), 2.3)
        with self.assertRaises(ValueError):
            spec.clean("greyboard_mm", 7)                                   # 0.5–6 mm
        self.assertEqual(spec.clean("wrap", "kraft"), "kraft")
        self.assertEqual(spec.clean("closure", "magnet"), "magnet")
        self.assertEqual(spec.clean("material", "rigid"), "rigid")
        with self.assertRaises(ValueError):
            spec.clean("wrap", "silk")
        eff = {"design": "R-BOOK", "style": "telescope", "greyboard_mm": 2.0, "wrap": "art", "closure": "magnet"}
        self.assertEqual({k: spec.pricing_spec(eff)[k] for k in ("greyboard_mm", "wrap", "closure")},
                         {"greyboard_mm": 2.0, "wrap": "art", "closure": "magnet"})

    def test_other_routes_drop_rigid_fields(self):
        s = pricing.norm_spec({**MAILER, "greyboard_mm": 2, "wrap": "art", "closure": "magnet", "insert": "satin"})
        for k in pricing.RIGID_KEYS:
            self.assertNotIn(k, s)
        self.assertEqual(s["insert"], "none")

    def test_dieline_api_and_brief_geometry(self):
        import server
        g = server.h_dieline(None, {"spec": {"design": "R-BOOK", "inner_dims": [200, 150, 75]}})
        self.assertEqual(g["style"], "rigid")
        self.assertEqual(g["rigid"]["totals"]["magnet_pairs"], 1)
        self.assertEqual(g["rigid"]["board"]["style"], "rigid")
        self.assertTrue(g["segments"] and g["blank_mm"][0] > 0)
        eff = {"design": "R-LID", "style": "telescope", "inner_dims": [200, 150, 75]}
        self.assertEqual(server.geometry(eff)["design"], "R-LID")
        self.assertEqual(pricing.geometry_for(pricing.norm_spec({"design": "R-LID"}), None)["style"], "rigid")


class RateCardForm(unittest.TestCase):
    PATHS = [f[0] for s in catalog.RATE_SECTIONS if s.get("tab") == "rigid" for f in s["fields"]]

    def test_rigid_tab_only_where_rigid_is_made(self):
        self.assertEqual(catalog.quote_tabs(IVORY), ["corrugated", "carton", "rigid"])
        self.assertNotIn("rigid", catalog.quote_tabs(MAKERS["MK-LAKEVIEW"]))
        self.assertEqual(catalog.quote_tabs(MAKERS["MK-KAVERI"]), ["corrugated", "carton", "rigid"])
        vis = catalog.visible_fields(IVORY, "quote") + catalog.visible_fields(IVORY, "factory")
        for p in ("rigid.boards", "rigid.wraps", "rigid.hand.board_cut_per_piece", "capability.rigid.make", "rigid.min_qty"):      # (13 Dec: Ivory prices hand work by labour time, so the per-piece wrapping rate is not asked)
            self.assertIn(p, vis)
        self.assertNotIn("rigid.machine.setup", vis)                       # Ivory works by hand
        self.assertIn("rigid.machine.setup", catalog.visible_fields(card(**{"capability.rigid.make": "both"}), "quote"))
        for mid in ("MK-LAKEVIEW", "MK-NANDI"):
            v = catalog.visible_fields(MAKERS[mid], "quote") + catalog.visible_fields(MAKERS[mid], "factory")
            self.assertFalse([p for p in v if "rigid" in p], mid)

    def test_offset_sits_in_exactly_one_tab(self):
        sec = {s["id"]: s for s in catalog.RATE_SECTIONS}
        self.assertEqual(catalog.section_home(sec["offset"], IVORY), "carton")
        rigid_only = card(**{"capability.materials": ["corrugated", "rigid"]})
        self.assertEqual(catalog.section_home(sec["offset"], rigid_only), "rigid")
        self.assertEqual(catalog.section_home(sec["carton_line"], rigid_only), "rigid")
        self.assertIsNone(catalog.section_home(sec["offset"], MAKERS["MK-NANDI"]))

    def test_every_rigid_field_has_a_short_definition(self):
        keys = self.PATHS + ["rigid.boards", "rigid.wraps.*.gsm",
                             "rigid.wraps.*.unit", "rigid.wraps.*.rate"]
        self.assertGreaterEqual(len(self.PATHS), 25)
        for k in keys:
            self.assertIn(k, INFO, k)
            self.assertLessEqual(len(INFO[k]["text"].split()), 35, k)

    def test_designs_and_family(self):
        self.assertEqual(tuple(designs.FAMILIES)[-7:], designs.RIGID_FAMILIES)      # one family per rigid style (12 Dec; hinge and door 13 Dec)
        self.assertEqual(designs.FAMILIES["rigid_book"]["hero"], "R-BOOK")
        for c in RIGID:
            d = designs.get(c)
            self.assertIn(d["family"], designs.RIGID_FAMILIES)
            self.assertEqual((designs.materials_of(d), d["art_recipe"]["r"]), (["rigid"], "rigid"))
            self.assertEqual(pricing.design_ops(d), [])
        self.assertEqual(designs.get("R-LID")["art_recipe"]["kind"], "lid")
        pl = json.loads(json.dumps(catalog.payload(), default=str))
        self.assertEqual([s["id"] for s in pl["rigid_samples"]], ["rigid_lid", "rigid_book"])
        for s in catalog.RIGID_SAMPLE_SPECS:
            self.assertTrue(pricing.quote(s["spec"], IVORY)["can_make"], s["id"])


if __name__ == "__main__":
    unittest.main()
