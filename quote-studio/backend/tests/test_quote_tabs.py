"""Quotation by box type (research/maker-ui-audit/tabs/DECISION.md): the tab and section allocation, the tab rule
(= pricing.materials_offered()), "at least one type", the typed test brief, and zero price change for every demo
card x every sample quote against the code as it was before the tabs. Run from quote-studio/."""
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
import pricing  # noqa: E402

MAKERS = dict(catalog.DEMO_MAKERS)
SNAPSHOT = Path(__file__).resolve().parents[3] / "quote-studio-snapshots" / "2026-12-06-before-tabs" / "backend"
QUOTE = [s for s in catalog.RATE_SECTIONS if s["view"] == "quote"]
REMOVED_FIELDS = {"capability.uses", "capability.categories", "capability.monthly_capacity"}
# new optional inputs from research/structure/DECISION.md (items 3, 4, 8, 9); blank or 0 changes no price
STRUCTURE_FIELDS = {"materials.paper_gsm_extra", "materials.startup_m", "printing.offset_plate_unit",
                    "carton.hand_glue_per_box", "carton.die.base", "carton.die.rule_per_inch"}
# FIXES_SPEC (6 Dec 2026): new optional inputs (freight by zone, samples; blank changes no price) and the hints
# item 4 / 7 corrected (they promised what the code doesn't do, or named a second place for inward freight)
FIXES_FIELDS = {"commercial.freight.unit", "commercial.freight.local", "commercial.freight.state",
                "commercial.freight.national", "commercial.sample_inr", "commercial.sample_unit", "commercial.sample_days"}
FIXES_HELP = {"profile.phone", "carton.min_qty", "capability.max_colours", "capability.min_qty", "materials.paper_bf",
              "board_rates.ply_3", "board_rates.inward_freight_pct", "geometry.blank_allowance_mm",
              "geometry.glue_flap_mm", "other_charges"}
# TAB3_SPEC (6 Dec 2026): new optional inputs (blank / off = no price change), ply and flute ticks replaced by wall
# construction ticks, and labels, units or gates the spec changed (screen in max colours, finishing techniques, hot foil,
# bought-sheet units, take-up rows only for the flutes ticked)
TAB3_FIELDS = {"capability.flute_combos", "materials.papers_stocked", "commercial.margin_by_qty",
               "printing.screen_setup", "printing.screen_per_1000", "finishing.metallic_paper_unit",
               "finishing.metallic_paper_premium"} | {f"finishing.{x}_{y}" for x, y in (
                   ("cold_foil", "block"), ("cold_foil", "per_1000"), ("emboss", "block"), ("emboss", "per_1000"),
                   ("deboss", "block"), ("deboss", "per_1000"), ("metallic_ink", "setup"), ("metallic_ink", "per_1000"),
                   ("raised_uv", "block"), ("raised_uv", "per_1000"), ("textured", "block"), ("textured", "per_1000"))}
TAB3_REMOVED = {"capability.plies", "capability.flutes", "making.corrugation_per_kg",
                "method", "selling_rate_per_kg"}   # material consumption only (founder, 12 Dec)   # + FLOW_V2: one ladder
# RIGID_SPEC phase 2a (6 Dec 2026): the Rigid tab's inputs (read only on the rigid route; see test_rigid.py)
KRAFT_SHADE_FIELDS = {*{"materials.white_top_by_bf", "materials.duplex_per_kg", "materials.duplex_back", "materials.duplex_white_back_per_kg", "capability.white_inside", "materials.inside_paper"}, "materials.kraft_shades", "materials.kraft_shade_extra",   # kraft shade (12 Dec)
                      "making.corrugation_by_qty",           # corrugation by quantity (12 Dec)
                      "printing.digital_card_per_m2", "printing.digital_card_setup",   # print methods (12 Dec)
                      "printing.digital_white_per_m2",
                      "capability.board_make", "making.sheet_pasting_per_m2", "materials.pasting_waste_pct",   # sheet
                      "making.paster_sheets_hr", "making.pasting_unit", "making.litholam_setup",               # pasting
                      "making.litholam_setup_sheets", "capability.litholam_make"}                              # (12 Dec)
RIGID_FIELDS = {"rigid.kappa", "rigid.inside.paper_per_m2", "rigid.inside.gold_per_m2", "rigid.glue_per_m2",   # RIGID_BUILD
                "rigid.hand.labour_day_inr", "rigid.hand.minutes", "rigid.inside.fit_per_shell", "rigid.reject_pct",
                "rigid.extras.magnet_each", "rigid.extras.magnet_fit", "rigid.extras.ribbon_per_m", "rigid.extras.ribbon_fit",
                "rigid.extras.rope_handle_pair", "rigid.extras.handle_fit", "rigid.margin_pct",
                "capability.rigid.make", "capability.rigid.greyboard", "capability.rigid.wraps", "capability.rigid.closures",
                "capability.rigid.inserts", "rigid.min_qty", "rigid.greyboard", "rigid.wraps", "rigid.hand.wrap_per_shell",
                "rigid.hand.corner_stay_per_shell", "rigid.hand.board_cut_setup", "rigid.hand.board_cut_per_piece",
                "rigid.hand.assembly_per_box", "rigid.machine.setup", "rigid.machine.per_shell", "rigid.extras.magnet_pair",
                "rigid.extras.ribbon", "rigid.extras.liner_per_m2", "rigid.inserts.eva_per_m2", "rigid.inserts.foam_per_m2",
                "rigid.inserts.satin_per_box", "rigid.board_sheet_mm", "rigid.board_waste_pct", "rigid.wrap_waste_pct",
                "rigid.turn_in_mm", "rigid.lid_clear_mm", "rigid.lead_days"}
TAB3_CHANGED = {"capability.max_colours", "capability.extras", "finishing.foil_block", "finishing.foil_per_1000",
                "board_rates.ply_3", "board_rates.ply_5", "board_rates.ply_7", "board_rates.ply_9",
                "materials.takeup.E", "materials.takeup.B", "materials.takeup.C"}
FACTORY = [s for s in catalog.RATE_SECTIONS if s["view"] == "factory"]
FLUTE_OPS = {"slot_crease", "side_glue", "stitch", "tape_joint", "lock_bottom", "cutter_creaser", "slotter", "creaser", "printer_slotter", "hole_punch"}   # Q3: the slotting line machine by machine


def keys_of(tab):
    """Every rate-card path whose input sits in sections of this tab (operations as operations.<key>.<field>)."""
    out = []
    for s in QUOTE:
        if s.get("tab") != tab:
            continue
        out += [f[0] for f in s["fields"] if f[2] not in ("calibration",)]
        for k in s.get("op_keys", []):
            op = next(o for o in catalog.OPERATIONS if o["key"] == k)
            out += [f"operations.{k}.{f[0]}" for f in op["fields"]]
    return out


def numeric_leaves(rc, path):
    node = rc
    for k in path.split("."):
        if not isinstance(node, dict) or k not in node:
            return []
        node = node[k]
    if isinstance(node, bool):
        return []
    if isinstance(node, (int, float)):
        return [path]
    if isinstance(node, dict):
        return [x for k in node for x in numeric_leaves(rc, f"{path}.{k}")]
    return []


def bump(rc, path):
    rc = copy.deepcopy(rc)
    *ks, last = path.split(".")
    node = rc
    for k in ks:
        node = node[k]
    node[last] = node[last] * 1.5 + 1
    return rc


def sample(sid):
    return next(s["spec"] for s in catalog.SAMPLE_SPECS if s["id"] == sid)


# FLOW_V2 (12 Dec, other laptop): minimum orders moved to one Factory card and renamed per box type; the pricing basis,
# kraft shade premium and corrugation ladder reworded. Labels and gates only: prices are checked elsewhere.
# mono carton build (12 Dec, MONO_BUILD.md): new carton rows, and BOPP / aqueous named on the finish labels
PROFILE_FIELDS = {"profile.certifications", "profile.testing_lab", "profile.samples",
                  "capability.diecut_max_mm", "carton.folder_gluer.min_mm", "carton.folder_gluer.max_mm",
                  "rigid.machine.min_mm", "rigid.machine.max_mm"}   # profile and machine limits (13 Dec, BUILD_PLAN phase 5)
# 15 Dec (mono v5): printing.offset_per_1000 is back on the page as the Run cell of the carton printing table
Q2_REMOVED = {"materials.white_top_per_kg", "geometry.blank_allowance_mm", "finishing.foil_block",
              "finishing.foil_per_1000", "rigid.extras.magnet_each", "rigid.extras.magnet_fit", "rigid.extras.ribbon_per_m",
              "rigid.extras.ribbon_fit", "calibration.factor", "materials.rates_updated", "carton.die.base",
              "carton.die.rule_per_inch"}      # Quotation phase Q2 (13 Dec): off the page; the engine still reads saved values
Q6_FIELDS = {"finishing.soft_touch_per_m2", "finishing.thermal_per_m2", "finishing.uv_varnish_per_m2", "finishing.drip_off_per_m2",
             "rigid.inserts.velvet_per_box", "capability.extras_metallic"}   # Quotation Q6 (13 Dec): more films and coatings, velvet lining, metallic tick
TWO_HOMES = {"capability.carton_backings"}      # Fix plan T5: the litho-lam tick (Corrugated board) and the Mono carton list; gated so one shows
T7_FIELDS = {f"carton.die_cut.{k}" for k in ("die_base", "cut_per_inch", "crease_per_inch", "setup", "per_1000")} | {"step_minimums.carton_die_cut"}   # Fix plan T7: the carton line's die-cutter
T8_FIELDS = {"rigid.wrap_printed", "rigid.printed_wrap_per_sheet"} | {f"bought_inserts.{k}" for k in ("unit", "foam", "epe", "eva", "pulp", "honeycomb")}   # Fix plan T8
T5_FIELDS = {"capability.carton_backings"}      # shown on a corrugated-only card too: the litho-lam tick under Corrugated board
T5_RELABELED = {"capability.carton_backings", "materials.top_sheet_per_kg", "printing.offset_slabs"}   # litho-lam tick; top sheet price moved to Mill prices
T3_REMOVED = {"rigid.extras.handle_fit"}                                  # Fix plan T3 (13 Dec): rope handles are one fitted rate; the engine still adds a saved fitting
T3_RELABELED = {"rigid.extras.rope_handle_pair", "rigid.extras.liner_per_m2"}   # "Rope handles, fitted"; the liner moved to Wrap paper
Q6_RELABELED = {"capability.finishes", "capability.extras"}                 # now shown as groups / without metallic paper
Q4_FIELDS = {f"step_minimums.{k}" for k in ("flexo", "offset", "screen", "folder_gluer", "rigid_machine", "laminate", "varnish", "spot_uv",
                                             "foil", "emboss", "metallic_ink")}   # Quotation Q4 (13 Dec): a minimum ₹ a job per step
Q3_FIELDS = {"capability.split_big_boxes", "capability.litholam_seam"}   # Quotation Q3 (13 Dec): two engine settings get a tick box
Q2_FIELDS = {"geometry.blank_allowance_by_ply"}   # the one new field: allowance by ply
PANTONE_FIELDS = {"capability.pantone", "capability.press_units", "printing.pantone_setup", "printing.offset_extra_pass",
                 "printing.flexo_pantone_setup"}   # Pantone and press units (13 Dec, BUILD_PLAN phase 2)
MONO_FIELDS = {"capability.press_sheets_in", "printing.offset_slabs", "finishing.foil_per_sq_in",
               "finishing.foil_block_per_sq_in", "finishing.foil_min_block"}
MONO_RELABELED = {"finishing.gloss_lam_per_m2", "finishing.matte_lam_per_m2", "finishing.varnish_per_m2"}
FLOW_V2_RELABELED = {"capability.min_qty", "carton.min_qty", "rigid.min_qty", "making.min_job_value", "method",
                     "materials.kraft_shade_extra", "making.corrugation_by_qty", "selling_rate_per_kg"}

class Allocation(unittest.TestCase):
    def test_every_key_has_one_input(self):
        paths = [f[0] for s in catalog.RATE_SECTIONS for f in s["fields"] if f[0] not in TWO_HOMES]
        self.assertEqual(len(paths), len(set(paths)))
        ops = [k for s in QUOTE for k in s.get("op_keys", [])]
        self.assertEqual(sorted(ops), sorted(o["key"] for o in catalog.OPERATIONS))

    def test_quote_sections_have_a_tab(self):
        for s in QUOTE:
            self.assertIn(s.get("tab"), ("corrugated", "carton", "rigid", "common"), s["id"])
            if s.get("line"):
                self.assertEqual((s["line"], s["tab"]), ("flute", "corrugated"), s["id"])
        self.assertEqual({o["key"] for o in catalog.OPERATIONS if o.get("line") == "flute"}, FLUTE_OPS)
        self.assertEqual(set(next(s for s in QUOTE if s["id"] == "joints")["op_keys"]), FLUTE_OPS)

    def test_factory_view_is_tabbed_too(self):
        """Factory & capability: Factory profile, then What you make, then the box-type tabs, then For every box type."""
        fac = [s for s in catalog.RATE_SECTIONS if s["view"] == "factory"]
        self.assertEqual([s["id"] for s in fac[:2]], ["profile", "make"])
        self.assertEqual([s.get("tab") for s in fac[:2]], [None, None])
        self.assertEqual([f[0] for f in fac[0]["fields"]], ["profile.name", "profile.contact", "profile.phone", "profile.city", "profile.area",
                                                             "profile.pincode", "profile.years", "profile.gst",
                                                             "profile.certifications",
                                                             "profile.testing_lab", "profile.samples"])   # + phase 5 (13 Dec)
        self.assertEqual({s["id"]: s["tab"] for s in fac[2:]},
                         {"corrugated": "corrugated", "designs": "corrugated", "geometry": "corrugated", "carton_line": "carton",
                          "designs_carton": "carton", "rigid_make": "rigid", "designs_rigid": "rigid",
                          "minimum_order": "common", "capability": "common",
                          "machines_corrugated": "corrugated", "machines_common": "common"})   # dies section removed (founder, 6 Dec); V5: the machines you run (13 Dec)
        # V5 (13 Dec) reverses TAB3 item 5: whether a factory runs a machine is set once here; Quotation prices the ones ticked
        self.assertEqual({s["id"] for s in fac if s.get("op_keys")}, {"machines_corrugated", "machines_common"})
        rates = [k for s in QUOTE for k in s.get("op_keys", [])]
        self.assertEqual(sorted(rates), sorted(o["key"] for o in catalog.OPERATIONS))
        self.assertEqual(set(next(s for s in QUOTE if s["id"] == "joints")["op_keys"]), FLUTE_OPS)

    def test_factory_tab_keys_follow_the_rule(self):
        """Corrugated-tab capability never changes a card carton; carton-tab capability never changes a corrugated box."""
        rc = pricing.full_rate_card(MAKERS["MK-KAVERI"])
        card = sample("mono_carton")
        base = pricing.quote(card, rc)
        squeezed = copy.deepcopy(rc)
        squeezed["capability"].update(plies=[5], flutes=["C"], max_sheet_mm=[400, 300])
        squeezed["board_source"] = "sheets"
        for o in FLUTE_OPS:
            squeezed["operations"][o]["offered"] = False
        self.assertEqual(pricing.quote(card, squeezed)["selected"]["per_box"], base["selected"]["per_box"])
        for sid in ("plain_rsc", "flexo_mailer"):
            r2 = copy.deepcopy(rc)
            r2["capability"].update(press_max_mm=[300, 300], press_min_mm=[200, 200])
            r2["carton"]["min_qty"] = 100000
            a, b = pricing.quote(sample(sid), rc), pricing.quote(sample(sid), r2)
            self.assertEqual((a["selected"]["per_box"], a["review"]), (b["selected"]["per_box"], b["review"]), sid)

    @unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-tabs code not found")
    def test_same_fields_labels_and_gates_as_before(self):
        r = subprocess.run([sys.executable, "-c", "import json, catalog; print(json.dumps([[s.get('when')] + list(f) "
                            "for s in catalog.RATE_SECTIONS for f in s['fields']]))"],
                           capture_output=True, text=True, cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"})
        old = {f[1]: f for f in json.loads(r.stdout)}
        new = {f[0]: f for s in catalog.RATE_SECTIONS for f in s["fields"]}
        self.assertEqual(set(new) - set(old), (({"calibration.factor"} | STRUCTURE_FIELDS | FIXES_FIELDS | TAB3_FIELDS
                         | RIGID_FIELDS | KRAFT_SHADE_FIELDS | MONO_FIELDS | PANTONE_FIELDS | PROFILE_FIELDS) - Q2_REMOVED - T3_REMOVED) | Q2_FIELDS | Q3_FIELDS | Q4_FIELDS | Q6_FIELDS | T7_FIELDS | T8_FIELDS)
        # never read by the engine or the brand side: no longer asked (values kept in saved cards and the defaults)
        self.assertEqual(set(old) - set(new), REMOVED_FIELDS | TAB3_REMOVED | (T3_REMOVED & set(old)) | (Q2_REMOVED & set(old)))   # only those the old snapshot had
        for p, f in old.items():
            if p in REMOVED_FIELDS | TAB3_REMOVED | T3_REMOVED | Q2_REMOVED | TAB3_CHANGED | FLOW_V2_RELABELED | MONO_RELABELED | Q6_RELABELED | T3_RELABELED | T5_RELABELED:
                continue
            n = 3 if p in {"materials.grades"} | FIXES_HELP else 4   # grades help names the middle liners (structure 1)
            self.assertEqual(list(new[p][1:n]), f[2:n + 1], p)                # label, unit, help unchanged
            gate = "&".join(x for x in (f[0], f[5] if len(f) > 5 else "") if x)
            self.assertEqual(new[p][4] if len(new[p]) > 4 else "", gate, p)   # a section gate moved onto its fields

    def test_tab_keys_are_read_only_on_their_routes(self):
        """The allocation rule, checked on the engine: a Corrugated-tab rate never moves a card carton's price, and
        a Mono-carton-tab rate never moves a corrugated box's price (Kaveri makes all three routes)."""
        rc = pricing.full_rate_card(MAKERS["MK-KAVERI"])
        card = sample("mono_carton")
        base = pricing.quote(card, rc)["selected"]["per_box"]
        for p in [x for k in keys_of("corrugated") for x in numeric_leaves(rc, k)]:
            with self.subTest(key=p):
                self.assertEqual(pricing.quote(card, bump(rc, p))["selected"]["per_box"], base)
        self.assertEqual(pricing.quote(card, {**rc, "method": "weight"})["selected"]["per_box"], base)
        for sid in ("plain_rsc", "flexo_mailer"):
            base = pricing.quote(sample(sid), rc)["selected"]["per_box"]
            for p in [x for k in keys_of("carton") for x in numeric_leaves(rc, k)]:
                with self.subTest(sample=sid, key=p):
                    self.assertEqual(pricing.quote(sample(sid), bump(rc, p))["selected"]["per_box"], base)

    def test_common_keys_reach_both_types(self):
        rc = pricing.full_rate_card(MAKERS["MK-KAVERI"])
        for p in ("commercial.margin_pct", "operations.die_cut.per_1000"):
            for sid in ("flexo_mailer", "mono_carton"):
                self.assertNotEqual(pricing.quote(sample(sid), bump(rc, p))["selected"]["per_box"],
                                    pricing.quote(sample(sid), rc)["selected"]["per_box"], (p, sid))

    def test_samples_name_their_tab(self):
        for s in catalog.SAMPLE_SPECS:
            q = pricing.quote(s["spec"], MAKERS["MK-KAVERI"])
            self.assertEqual(s["tab"], {"corrugated": "corrugated", "litholam": "carton", "card": "carton"}[q["spec"]["route"]])
            if s["tab"] == "carton":
                self.assertEqual(s["backing"], {"litholam": "flute", "card": "card"}[q["spec"]["route"]])


class TabRule(unittest.TestCase):
    def cards(self):
        out = [rc for _, rc in catalog.DEMO_MAKERS]
        for _, rc in catalog.DEMO_MAKERS:                      # the same cards saved before materials existed
            rc = copy.deepcopy(rc)
            rc["capability"].pop("materials", None)
            rc["capability"].pop("carton_backings", None)
            out.append(rc)
        base = MAKERS["MK-KAVERI"]
        for mats, bks in ((["carton"], ["card"]), (["carton"], ["flute"]), (["carton"], ["card", "flute"]),
                          (["corrugated"], None), (["corrugated", "carton", "rigid"], ["card"]), (["corrugated", "rigid"], None)):
            rc = copy.deepcopy(base)
            rc["capability"]["materials"] = mats
            if bks is None:
                rc["capability"].pop("carton_backings", None)
            else:
                rc["capability"]["carton_backings"] = bks
            out.append(rc)
        return out

    def test_tabs_are_materials_offered(self):
        for rc in self.cards():
            for card in (rc, pricing.full_rate_card(rc)):              # as saved, and as the editor loads it
                with self.subTest(caps=card["capability"].get("materials")):
                    self.assertEqual(catalog.quote_tabs(card), pricing.materials_offered(card))    # rigid has its tab

    def test_demo_tabs(self):
        self.assertEqual(catalog.quote_tabs(MAKERS["MK-KAVERI"]), ["corrugated", "carton", "rigid"])   # demo 7
        self.assertEqual(catalog.quote_tabs(MAKERS["MK-LAKEVIEW"]), ["corrugated", "carton"])
        self.assertEqual(catalog.quote_tabs(MAKERS["MK-NANDI"]), ["corrugated"])

    def test_flute_board_moves_for_litho_lam_only(self):
        rc = copy.deepcopy(MAKERS["MK-KAVERI"])
        homes = lambda r: {s["id"]: catalog.section_home(s, r) for s in QUOTE}     # noqa: E731
        h = homes(rc)
        self.assertEqual([h[i] for i in ("board", "joints", "flexo")], ["corrugated"] * 3)      # 15 Dec (M6): geometry is a Factory section
        self.assertEqual([h[i] for i in ("carton", "offset")], ["carton"] * 2)
        self.assertEqual(h["litholam"], "corrugated")                  # T5: litho-lam sits with the corrugated printing step
        rc["capability"].update(materials=["carton"], carton_backings=["flute"])
        h = homes(rc)
        self.assertEqual([h[i] for i in ("board", "joints", "litholam")], ["carton"] * 3)
        self.assertIsNone(h["flexo"])                                  # litho-lam prints offset, never flexo
        rc["capability"]["carton_backings"] = ["card"]
        h = homes(rc)
        self.assertEqual([h[i] for i in ("board", "joints", "flexo")], [None] * 3)
        self.assertTrue(all(h[s["id"]] == "common" for s in QUOTE if s["tab"] == "common"))
        fh = {s["id"]: catalog.section_home(s, rc) for s in FACTORY}          # card only
        self.assertEqual((fh["make"], fh["corrugated"], fh["carton_line"], fh["profile"]),
                         ("top", None, "carton", "top"))
        rc["capability"]["carton_backings"] = ["flute"]
        fh = {s["id"]: catalog.section_home(s, rc) for s in FACTORY}
        self.assertEqual(fh["corrugated"], "carton")
        geo = next(s for s in catalog.RATE_SECTIONS if s["id"] == "geometry")      # 15 Dec (M6): a Factory section
        self.assertEqual(set(geo["corrugated_only"]) - {f[0] for f in geo["fields"]}, set())

    def test_payload_carries_tabs(self):
        p = json.loads(json.dumps(catalog.payload(), default=str))
        self.assertEqual(p["quote_tabs"], [["corrugated", "Corrugated"], ["carton", "Mono carton"], ["rigid", "Rigid"]])


class AtLeastOneType(unittest.TestCase):
    def test_validation(self):
        for mid, rc in catalog.DEMO_MAKERS:
            self.assertEqual(pricing.validate_rate_card(rc), [], mid)
        rc = copy.deepcopy(MAKERS["MK-KAVERI"])
        rc["capability"]["materials"] = []
        self.assertIn("capability.materials", pricing.validate_rate_card(rc))
        rc["capability"]["materials"] = ["rigid"]                                      # 15 Dec (R-D7): a rigid-only shop is allowed
        self.assertNotIn("capability.materials", pricing.validate_rate_card(rc))
        rc["capability"].update(materials=["carton"], carton_backings=[])
        self.assertIn("capability.carton_backings", pricing.validate_rate_card(rc))
        rc["capability"].update(materials=["corrugated"], carton_backings=[])      # no cartons: no way needed
        self.assertEqual(pricing.validate_rate_card(rc), [])


class TestBrief(unittest.TestCase):
    """Test and calibrate sends the box type: material, and for a mono carton its backing (card: board and GSM)."""

    def test_corrugated_brief_prices_as_before(self):
        for mid in ("MK-KAVERI", "MK-NANDI", "MK-IVORY", "MK-PRINTLOOP"):
            for pm in ("none", "flexo", "offset", "digital"):
                sp = {"style": "mailer", "inner_dims": [250, 180, 80], "quantity": 1000, "ply": 3, "flute": None,
                      "print_method": pm, "print_colours": 0 if pm == "none" else 1, "finish": "none", "insert": "none",
                      "items_per_box": 1, "strength": "standard", "design_status": "new", "features": []}
                with self.subTest(maker=mid, print=pm):
                    a, b = pricing.quote(sp, MAKERS[mid]), pricing.quote({**sp, "material": "corrugated"}, MAKERS[mid])
                    self.assertEqual(json.dumps(a, default=str), json.dumps(b, default=str))

    def test_card_carton_brief(self):
        sp = {"style": "tuck_end", "inner_dims": [60, 60, 150], "quantity": 2000, "print_method": "offset",
              "print_colours": 4, "material": "carton", "backing": "card", "carton_board": "fbb", "carton_gsm": 350,
              "flute": None}
        q = pricing.quote(sp, MAKERS["MK-KAVERI"])
        self.assertTrue(q["can_make"], q["cannot"])
        self.assertEqual((q["spec"]["route"], q["spec"]["carton_board"], q["spec"]["carton_gsm"]), ("card", "fbb", 350))
        cheaper = pricing.quote({**sp, "carton_board": "gd2", "carton_gsm": 300}, MAKERS["MK-KAVERI"])
        self.assertLess(cheaper["selected"]["per_box"], q["selected"]["per_box"])
        r = pricing.calibrate(sp, MAKERS["MK-KAVERI"], q["selected"]["per_box"] * 1.1)
        self.assertTrue(r["ok"])
        self.assertGreater(r["factor"], 1.0)
        flute = pricing.quote({**sp, "style": "mailer", "inner_dims": [309, 223, 49], "backing": "flute"}, MAKERS["MK-KAVERI"])
        self.assertEqual(flute["spec"]["route"], "litholam")
        self.assertFalse(pricing.quote(sp, MAKERS["MK-NANDI"])["can_make"])     # no carton line, no card quote


SNAP_RUNNER = r"""
import json, os, sys
sys.path.insert(0, os.getcwd())
os.environ["OPENAI_API_KEY"] = ""
import catalog, pricing
specs = json.load(sys.stdin)
out = {}
for mid, rc in catalog.DEMO_MAKERS:
    for sid, sp in specs:
        out[mid + "|" + sid] = pricing.quote(sp, rc, breaks=[500, 1000, 2000, 5000])
json.dump(out, sys.stdout, default=str)
"""


class ZeroChangeSamples(unittest.TestCase):
    """Every demo card x every sample quote prices exactly as the code before the tabs priced it."""

    @unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-tabs code not found")
    def test_demo_cards_times_samples(self):
        specs = [(s["id"], s["spec"]) for s in catalog.SAMPLE_SPECS]
        r = subprocess.run([sys.executable, "-c", SNAP_RUNNER], input=json.dumps(specs), capture_output=True, text=True,
                           cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=300)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        before = json.loads(r.stdout)
        self.assertEqual(len(before), len(catalog.DEMO_MAKERS) * len(specs))
        made = 0
        for mid, rc in catalog.DEMO_MAKERS:
            for sid, sp in specs:
                for card in (rc, pricing.full_rate_card(rc)):          # as saved, and as the editor loads and publishes it
                    now = json.loads(json.dumps(pricing.quote(sp, card, breaks=[500, 1000, 2000, 5000]), default=str))
                    now.pop("sizing", None)                    # 12 Dec: the sizing line (sheet, allowance) is new info
                    with self.subTest(maker=mid, sample=sid):
                        self.assertEqual(now, before[f"{mid}|{sid}"])
                made += bool(before[f"{mid}|{sid}"]["can_make"])
        self.assertGreater(made, 10)


if __name__ == "__main__":
    unittest.main()
