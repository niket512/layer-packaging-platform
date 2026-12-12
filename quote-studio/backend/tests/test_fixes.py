"""research/structure/FIXES_SPEC.md (founder-approved 6 Dec 2026): groups A (small fixes 1-9, 10a, 10b), B (landed cost,
priced samples, outer shipper for mono cartons) and C (13-15). The first class proves zero price change against the
snapshot taken before this work (quote-studio-snapshots/2026-12-06-before-fixes/), saved cards included: a card with
both cutting rates keeps their sum, a per-job card with its own print wastage keeps it, inward freight is unchanged.
Run from quote-studio/:  QS_QUIET=1 python3 -m unittest discover -s backend/tests -v"""
import copy
import csv
import json
import os
import re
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
import pricing  # noqa: E402
import server  # noqa: E402
from test_material_layer import SNAP_RUNNER, essentials, reference_specs  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-06-before-fixes" / "backend"
MAKERS = dict(catalog.DEMO_MAKERS)
WEB = ROOT / "web"
MAILER = {"style": "mailer", "inner_dims": [250, 180, 80], "ply": 3, "flute": "E", "quantity": 5000}
RSC = {"style": "rsc", "inner_dims": [300, 200, 150], "ply": 3, "flute": "B", "quantity": 1000}
CARTON = {"design": "TUCK", "material": "carton", "backing": "card", "carton_board": "gd2", "carton_gsm": 300,
          "inner_dims": [60, 60, 150], "print_method": "offset", "print_colours": 4, "quantity": 2000}


def with_(rc, **paths):
    """A copy of a card with dotted paths set: with_(rc, **{"operations.slot_crease.per_kg": 2})."""
    rc = copy.deepcopy(rc)
    for p, v in paths.items():
        ks = p.split(".")
        node = rc
        for k in ks[:-1]:
            node = node.setdefault(k, {})
        node[ks[-1]] = v
    return rc


def saved_cards():
    """Cards as factories saved them before this work, with the settings the fixes touch."""
    nandi, kaveri, fold = MAKERS["MK-NANDI"], MAKERS["MK-KAVERI"], MAKERS["MK-FOLDWELL"]
    return [
        ("both cutting rates", with_(nandi, **{"operations.slot_crease.per_kg": 2, "operations.die_cut.per_kg": 1.5})),
        ("both, digital", with_(MAKERS["MK-PRINTLOOP"], **{"operations.digital_cut.per_kg": 3})),
        ("own print wastage", with_(kaveri, **{"materials.print_wastage_pct": 4})),
        ("inward freight 5%", with_(fold, **{"board_rates.inward_freight_pct": 5})),
        ("die held, same ups", with_(nandi, dies=[{"id": "D1", "design": "0427", "inner_mm": [250, 180, 80], "flute": "E",
                                                   "ups": 2, "kind": "flat"}])),
        ("early freight shape", with_(nandi, **{"commercial.freight": {"mode": "per_kg", "national": 12}})),
    ]


def jobs():
    out = []
    specs = reference_specs()
    for _mid, rc in catalog.DEMO_MAKERS:
        for sp in specs:
            out.append((sp, rc))
        for sp in specs[::7]:                       # with a pincode: still ex-works (no zone rate on any demo card)
            out.append(({**sp, "pincode": "110001"}, rc))
    for _name, rc in saved_cards():
        for sp in specs[::3] + [RSC, MAILER, {**RSC, "pincode": "600001"}]:
            out.append((sp, rc))
    return out


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-fixes code not found")
class ZeroPriceChange(unittest.TestCase):
    """Every reference brief at every demo factory, and on the saved-card variants above, prices exactly as the
    pre-fixes engine priced it: same can-make, reasons, routes, lines, cost split, tooling, terms and lead time."""

    def test_reference_briefs_and_saved_cards_price_as_before(self):
        js = jobs()
        r = subprocess.run([sys.executable, "-c", SNAP_RUNNER], input=json.dumps(js), capture_output=True, text=True,
                           cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=900)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        before = json.loads(r.stdout)
        self.assertEqual(len(before), len(js))
        made = 0
        for (sp, rc), old in zip(js, before):
            new = pricing.quote(sp, rc)
            with self.subTest(spec=sp, maker=rc["profile"]["name"]):
                self.assertEqual(essentials(new), essentials(old))
            made += bool(old.get("can_make"))
        self.assertGreater(made, 400)


class A1PairFields(unittest.TestCase):
    def test_a_zero_or_missing_half_is_refused(self):
        for bad in ([0, 1400], [2000, 0], [2000], "x", [None, 1400]):
            self.assertIn("capability.max_sheet_mm", pricing.validate_rate_card({"capability": {"max_sheet_mm": bad}}))
        self.assertNotIn("capability.max_sheet_mm", pricing.validate_rate_card({"capability": {"max_sheet_mm": [2200, 1600]}}))
        self.assertIn("capability.press_max_mm", pricing.validate_rate_card({"capability": {"press_max_mm": [1016, 0]}}))

    def test_the_form_keeps_the_last_value_for_a_blank_half(self):
        js = (WEB / "maker" / "maker.js").read_text()
        self.assertNotIn("change([Number(a.value), Number(b.value)])", js)
        self.assertIn("Enter both sizes. Until then we keep", js)


class FreshDb(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        db.UPLOADS = Path(d) / "uploads"
        db.init(Path(d) / "t.db")
        for mid, data in catalog.DEMO_MAKERS:
            db.maker_put(mid, data)

    def brief(self, maker, **sets):
        b = server.h_brief_create(None, {"maker": maker})
        server.h_brief_config_set((b["id"],), {"set": sets, "lite": True})
        return b["id"]

    def set_card(self, mid, **paths):
        db.maker_put(mid, with_(MAKERS[mid], **paths))


class A2Gst(FreshDb):
    def test_estimate_carries_the_factorys_gst(self):
        bid = self.brief("MK-NANDI", style="rsc", inner_dims=[300, 200, 150], quantity=1000, print_look="none")
        self.assertEqual(server.h_brief_get((bid,), None)["estimate"]["gst_pct"], 5)
        self.set_card("MK-NANDI", **{"commercial.gst_pct": 12})
        self.assertEqual(server.h_brief_get((bid,), None)["estimate"]["gst_pct"], 12)

    def test_brand_screens_no_longer_hard_code_5_percent(self):
        for f in ("look.js", "brand.js"):
            js = (WEB / "brand" / f).read_text()
            self.assertIsNone(re.search(r"['`\"][^'`\"]*GST 5%", js), f)
        self.assertIn("gst_pct", (WEB / "brand" / "brand.js").read_text())


class A3Dies(unittest.TestCase):
    def die(self, ups):
        return with_(MAKERS["MK-NANDI"], dies=[{"id": "D1", "design": "0427", "inner_mm": [250, 180, 80], "flute": "E",
                                                "ups": ups, "kind": "flat"}])

    def test_a_held_die_is_used_whatever_its_ups(self):
        free = pricing.quote({**MAILER, "quantity": 20000}, MAKERS["MK-NANDI"])     # no die held: the engine's own pick
        for ups in (1, 2, 3):
            if ups == free["layout"]["ups"]:
                continue
            for qty in (1000, 5000, 20000):
                q = pricing.quote({**MAILER, "quantity": qty}, self.die(ups))
                with self.subTest(ups=ups, qty=qty):
                    self.assertEqual(q["die_reuse"]["id"], "D1")
                    self.assertEqual(q["layout"]["ups"], ups)                      # laid out at the die's ups
                    die = next(o for o in q["selected"]["tooling_est"] if o["key"] == "die")
                    self.assertEqual(die["inr"], 0)
                    for b in q["breaks"]:                                          # every price break too
                        self.assertEqual(next(o for o in b["tooling_est"] if o["key"] == "die")["inr"], 0)

    def test_the_old_rule_would_have_charged_it(self):
        """Before: the layout went to the cheapest ups and a die with other ups was charged again."""
        free = pricing.quote({**MAILER, "quantity": 20000}, MAKERS["MK-NANDI"])
        other = 1 if free["layout"]["ups"] != 1 else 2
        self.assertNotEqual(free["layout"]["ups"], other)
        self.assertEqual(pricing.quote({**MAILER, "quantity": 20000}, self.die(other))["layout"]["ups"], other)

    def test_the_die_info_explains_the_rule(self):
        info = {e["key"]: e for e in json.loads((WEB / "maker" / "field_info.json").read_text())}
        self.assertIn("die's ups", info["dies.ups"]["text"])


class A4Hints(unittest.TestCase):
    def test_hints_promise_only_what_the_code_does(self):
        helps = {f[0]: f[3] for s in catalog.RATE_SECTIONS for f in s["fields"]}
        self.assertNotIn("sent here", helps["profile.phone"])
        self.assertNotIn("not auto-quoted", helps["capability.min_qty"])
        self.assertIn("Below your MOQ", helps["capability.min_qty"])
        self.assertIn("Standard", helps["board_rates.ply_3"])
        self.assertNotIn("first grade row", helps["board_rates.ply_3"])
        self.assertIn("slotted", helps["geometry.blank_allowance_mm"].lower())
        self.assertIn("Slotted boxes only", helps["geometry.glue_flap_mm"])

    def test_plate_unit_follows_the_choice(self):
        js = (WEB / "maker" / "maker.js").read_text()
        self.assertIn("if (path === 'printing.offset_plate') return get(S.draft, 'printing.offset_plate_unit') === 'm2' ? '₹/m²'", js)


class A5WastageFallback(unittest.TestCase):
    def test_the_workspace_offers_simple_wastage_only(self):
        # 7 Dec 2026: one board %, and its own % for print and for finishing; no per-job tables or mode switch
        js = (WEB / "maker" / "maker.js").read_text()
        block = js[js.index("function wastageBlock()"):js.index("// ---------------------------------------------------------------- designs")]
        for p in ("materials.wastage_pct", "materials.print_wastage_pct", "materials.finish_wastage_pct"):
            self.assertIn(p, block)
        for gone in ("setup_sheets", "run_pct", "Per job", "wastage.mode"):
            self.assertNotIn(gone, block)


class A6CuttingBasis(unittest.TestCase):
    def setUp(self):
        self.rc = pricing.full_rate_card(with_(MAKERS["MK-NANDI"], **{"operations.slot_crease.per_kg": 2}))

    def price(self, basis):
        self.rc["operations"]["slot_crease"]["basis"] = basis
        q = pricing.quote(RSC, self.rc)
        self.assertEqual(q["route"], "slot_crease")
        return next(r for r in q["selected"]["cost_split"] if r["key"] == "cutting")["per_box"]

    def test_a_choice_not_a_sum(self):
        both, sheets, kg = self.price(None), self.price("sheets"), self.price("kg")
        self.assertGreater(both, sheets)
        self.assertGreater(both, kg)
        self.rc["operations"]["slot_crease"]["per_kg"] = 0
        self.assertEqual(self.price("sheets"), self.price(None))         # per_kg 0: the old sum is the sheet rate

    def test_kg_basis_drops_the_sheet_rate(self):
        self.rc["operations"]["slot_crease"].update(per_1000=0)
        a = self.price("kg")
        self.rc["operations"]["slot_crease"].update(per_1000=9999)
        self.assertEqual(self.price("kg"), a)

    def test_basis_is_validated_and_has_info(self):
        self.assertIn("operations.die_cut.basis", pricing.validate_rate_card({"operations": {"die_cut": {"basis": "box"}}}))
        self.assertEqual(pricing.validate_rate_card({"operations": {"die_cut": {"basis": "kg"}}}), [])
        info = {e["key"] for e in json.loads((WEB / "maker" / "field_info.json").read_text())}
        self.assertTrue({f"operations.{k}.basis" for k in pricing.CUT_BASIS_OPS} <= info)

    def test_the_form_shows_a_one_time_note_for_both(self):
        js = (WEB / "maker" / "maker.js").read_text()
        self.assertIn("Quotes keep the sum until you pick one", js)
        self.assertIn("cutNoteKey", js)


class A7Redundancies(unittest.TestCase):
    def test_inward_freight_has_one_place(self):
        helps = {f[0]: f[3] for s in catalog.RATE_SECTIONS for f in s["fields"]}
        self.assertNotIn("freight in", helps["other_charges"])
        self.assertIn("Board and paper", helps["other_charges"])
        self.assertIn("delivered", helps["materials.paper_bf"])
        self.assertEqual(sum("inward" in p for p in helps), 1)

    def test_finishing_wastage_is_its_own(self):
        sp = {"design": "0427", "inner_dims": [309, 223, 49], "print_method": "offset", "print_colours": 4,
              "finish": "gloss_lam", "quantity": 1000}
        base = pricing.quote(sp, MAKERS["MK-KAVERI"])["selected"]["per_box"]
        blank = with_(MAKERS["MK-KAVERI"], **{"materials.finish_wastage_pct": None})
        self.assertEqual(pricing.quote(sp, blank)["selected"]["per_box"], base, "blank: the print sheets, as before")
        more = with_(MAKERS["MK-KAVERI"], **{"materials.finish_wastage_pct": 25})
        self.assertGreater(pricing.quote(sp, more)["selected"]["per_box"], base)
        self.assertEqual(pricing.validate_rate_card(with_(MAKERS["MK-KAVERI"], **{"materials.finish_wastage_pct": -1})),
                         ["materials.finish_wastage_pct"])

    def test_a_saved_print_wastage_still_prices(self):
        rc = with_(MAKERS["MK-KAVERI"], **{"materials.print_wastage_pct": 4})
        sp = {"design": "0427", "inner_dims": [309, 223, 49], "print_method": "offset", "print_colours": 4,
              "finish": "gloss_lam", "quantity": 1000}
        self.assertNotEqual(pricing.quote(sp, rc)["selected"]["per_box"], pricing.quote(sp, MAKERS["MK-KAVERI"])["selected"]["per_box"])


class A8OffsetColours(unittest.TestCase):
    def test_offset_jobs_respect_max_colours(self):
        sp = {"design": "0427", "inner_dims": [309, 223, 49], "print_method": "offset", "print_colours": 6, "quantity": 1000}
        self.assertIn("Prints up to 4 colours", pricing.quote(sp, MAKERS["MK-KAVERI"])["cannot"])
        self.assertTrue(pricing.quote({**sp, "print_colours": 4}, MAKERS["MK-KAVERI"])["can_make"])
        self.assertTrue(pricing.quote(sp, MAKERS["MK-IVORY"])["can_make"])            # 6-colour press
        nandi = pricing.quote(sp, MAKERS["MK-NANDI"])["cannot"]                       # no offset: one reason, not two
        self.assertNotIn("Prints up to 2 colours", nandi)


class A9BoxTypes(unittest.TestCase):
    def test_micro_flute_sits_under_mono_carton(self):
        path = ROOT / "research" / "box-types" / "box_types_tagged.csv"
        if not path.exists():
            self.skipTest("research folder not shipped")
        rows = list(csv.DictReader(path.open(newline="")))
        mf = [r for r in rows if r["material_class"] == "micro-flute"]
        self.assertTrue(mf)
        for r in mf:
            self.assertEqual((r["family"], r["backing"], r["family_label"]), ("mono carton", "flute", "Mono carton · on flute"))
        for r in rows:
            if r["material_class"] == "folding carton":
                self.assertEqual((r["family"], r["backing"]), ("mono carton", "card"))
        self.assertIn("Mono carton · on flute", (path.parent / "README.md").read_text())


class A10SaveBar(unittest.TestCase):
    def test_pinned_above_the_tab_heads_and_cells_marked_alone(self):
        css = (WEB / "maker" / "maker.css").read_text()
        z = max(int(x) for x in re.findall(r"\.savebar\.sticky \{[^}]*z-index: (\d+)", css))
        tab = int(re.search(r"\.tabhead \{[^}]*z-index: (\d+)", css).group(1))
        self.assertGreater(z, tab)
        self.assertIn(".savebar .dtext { display: none; }", css)          # phone: Discard as an icon
        js = (WEB / "maker" / "maker.js").read_text()
        self.assertIn("!unit.startsWith('table:') && S.errPaths.some", js)
        self.assertIn("cellBad(`${path}.${key}.${f}`)", js)


class FreightOn(unittest.TestCase):
    """Freight is off since 7 Dec 2026 (pricing.FREIGHT_ON); the zone engine is kept and tested switched on."""
    def setUp(self):
        self._was = pricing.FREIGHT_ON
        pricing.FREIGHT_ON = True

    def tearDown(self):
        pricing.FREIGHT_ON = self._was


class FreightOff(unittest.TestCase):
    def test_quotes_are_ex_works(self):
        rc = with_(MAKERS["MK-KAVERI"], **{"commercial.freight.local": 5, "profile.pincode": "560001"})
        t = pricing.quote({"style": "mailer", "inner_dims": [250, 180, 80], "quantity": 1000, "pincode": "560058"}, rc)["terms"]
        self.assertIsNone(t["freight"])
        self.assertFalse(server.freight_offered(rc))

    def test_no_reorder_discount(self):
        sp = {"style": "mailer", "inner_dims": [250, 180, 80], "quantity": 1000, "design_status": "repeat"}
        rc = with_(MAKERS["MK-KAVERI"], **{"commercial.repeat_discount_pct": 10})
        self.assertEqual(pricing.quote(sp, rc)["selected"]["per_box"],
                         pricing.quote(sp, MAKERS["MK-KAVERI"])["selected"]["per_box"])


class B10LandedCost(FreightOn):
    RC = with_(MAKERS["MK-NANDI"], **{"commercial.freight": {"unit": "kg", "local": 2, "state": 4, "national": 9}})

    def test_freight_by_zone(self):
        for pin, zone, rate in (("560001", "local", 2), ("570001", "state", 4), ("110001", "national", 9)):
            q = pricing.quote({**RSC, "pincode": pin}, self.RC)
            t, sel = q["terms"], q["selected"]
            self.assertEqual(t["freight_zone"], zone)
            self.assertEqual(t["freight"], round(rate * sel["weight_kg_total"]))
            self.assertEqual(t["total_before_gst"], round(sel["order_value"] + sel["one_time_total"] + t["freight"]))
            self.assertIn("estimate", t["freight_basis"])

    def test_per_box_and_typed_zero(self):
        rc = with_(self.RC, **{"commercial.freight.unit": "box", "commercial.freight.national": 0.5})
        q = pricing.quote({**RSC, "pincode": "110001"}, rc)
        self.assertEqual(q["terms"]["freight"], round(0.5 * 1000))
        z = pricing.quote({**RSC, "pincode": "110001"}, with_(self.RC, **{"commercial.freight.national": 0}))
        self.assertEqual(z["terms"]["freight"], 0)                          # typed 0: free delivery, said so

    def test_blank_zone_or_no_pincode_is_ex_works(self):
        q = pricing.quote({**RSC, "pincode": "110001"}, with_(self.RC, **{"commercial.freight.national": None}))
        self.assertIsNone(q["terms"]["freight"])
        self.assertIn("at actuals", q["terms"]["freight_basis"])
        self.assertIsNone(pricing.quote(RSC, self.RC)["terms"]["freight"])
        self.assertNotIn("freight_rate", pricing.quote(RSC, self.RC)["terms"])

    def test_rates_are_validated(self):
        self.assertIn("commercial.freight.local", pricing.validate_rate_card({"commercial": {"freight": {"local": -1}}}))
        self.assertIn("commercial.freight.unit", pricing.validate_rate_card({"commercial": {"freight": {"unit": "tonne"}}}))
        self.assertEqual(pricing.validate_rate_card(self.RC), [])

    def test_readme_no_longer_claims_freight_is_always_priced(self):
        self.assertNotIn("Freight is priced by pincode zone; GST is 5%.", (ROOT / "README.md").read_text())

    def test_review_line_and_late_warning_in_the_brand_page(self):
        js = (WEB / "brand" / "look.js").read_text()
        self.assertIn("after your date", js)
        self.assertIn("% advance", js)
        self.assertIn("valid ${t.validity_days} days", js)
        self.assertIn("t.freight != null", js)


class B10Server(FreshDb):
    def setUp(self):
        super().setUp()
        self._was = pricing.FREIGHT_ON
        pricing.FREIGHT_ON = True                   # the zone engine, switched on (it is off since 7 Dec 2026)
        self.addCleanup(setattr, pricing, "FREIGHT_ON", self._was)

    def test_freight_offered_and_needed_in_days_reach_review(self):
        self.set_card("MK-NANDI", **{"commercial.freight": {"unit": "kg", "national": 9}})
        bid = self.brief("MK-NANDI", style="rsc", inner_dims=[300, 200, 150], quantity=1000, print_look="none",
                         pincode="110001", needed_in_days=3)
        import level_look
        rv = level_look.h_review((bid,), {}, server.H)
        self.assertTrue(rv["estimate"]["freight_offered"])
        self.assertEqual(rv["needed_in_days"], 3)
        self.assertGreater(rv["estimate"]["quotes"][0]["terms"]["freight"], 0)


class B11Samples(FreshDb):
    def test_sample_terms(self):
        self.assertNotIn("sample", pricing.quote(RSC, MAKERS["MK-NANDI"])["terms"])          # blank: not offered
        rc = with_(MAKERS["MK-NANDI"], **{"commercial.sample_inr": 150, "commercial.sample_days": 5})
        self.assertEqual(pricing.quote(RSC, rc)["terms"]["sample"], {"inr": 150, "unit": "box", "days": 5})
        free = with_(MAKERS["MK-NANDI"], **{"commercial.sample_inr": 0})
        self.assertEqual(pricing.quote(RSC, free)["terms"]["sample"]["inr"], 0)             # typed 0 = free

    def test_sample_request_is_stored_apart_and_shows_in_the_inbox(self):
        bid = self.brief("MK-NANDI", style="rsc", inner_dims=[300, 200, 150], quantity=1000, print_look="none")
        with self.assertRaises(server.ApiError):                                          # not offered
            server.h_brief_submit((bid,), {"sample": True})
        self.set_card("MK-NANDI", **{"commercial.sample_inr": 150, "commercial.sample_days": 5})
        server.h_brief_submit((bid,), {})                                                 # the order
        v = server.h_brief_submit((bid,), {"sample": True})                               # then a sample first
        live = [q for q in v["quotes"]]
        self.assertEqual(len(live), 2)
        smp = next(q for q in live if q.get("sample_request"))
        self.assertEqual((smp["sample_request"]["inr"], smp["sample_request"]["days"]), (150, 5))
        self.assertEqual(smp["status"], "needs_review")
        inbox = server.h_maker_quotes(("MK-NANDI",), None)
        self.assertTrue(any(q.get("sample_request") for q in inbox))
        v = server.h_brief_submit((bid,), {})                                             # resend: the sample stays
        self.assertTrue(any(q.get("sample_request") for q in v["quotes"]))
        self.assertEqual(sum(1 for q in v["quotes"] if not q.get("sample_request")), 1)


class B12OuterShipper(FreshDb):
    def carton(self, mid="MK-KAVERI", **extra):
        return self.brief(mid, design="TUCK", material="carton", backing="card", inner_dims=[60, 60, 150], quantity=2000,
                          print_look="full", usage="courier", **extra)

    def test_offered_and_priced_on_the_corrugated_route(self):
        import level_look
        bid = self.carton()
        rv = level_look.h_review((bid,), {}, server.H)
        opts = rv["shipper"]["options"]
        self.assertEqual([o["n"] for o in opts], [1, 2, 4, 6])
        one = opts[0]
        self.assertEqual(one["qty"], 2000)
        self.assertTrue(all(a > b for a, b in zip(one["inner_mm"], [60, 60, 150])))    # holds the carton
        self.assertIn("3-ply", one["board"])
        self.assertGreater(one["per_box"], 0)
        self.assertEqual(opts[1]["qty"], 1000)

    def test_added_shipper_rides_on_the_quote(self):
        bid = self.carton(outer_shipper=2)
        v = server.h_brief_get((bid,), None)
        sh = v["estimate"]["quotes"][0]["shipper"]
        self.assertEqual(sh["n"], 2)
        v = server.h_brief_submit((bid,), {})
        q = v["quotes"][0]
        self.assertEqual(q["shipper"]["n"], 2)
        sel = q
        self.assertEqual(q["terms"]["total_before_gst"],
                         round(sel["per_box"] * sel["qty"] + sel["one_time_total"] + sh["total"]))
        line = q["lines"][0]                                                  # the factory adjusts: the shipper stays in
        adj = server.h_quote_action((q["id"],), {"action": "adjust", "lines": {line["key"]: line["per_box"] + 1}})
        self.assertEqual(adj["terms"]["total_before_gst"],
                         round(adj["per_box"] * adj["qty"] + adj["one_time_total"] + sh["total"]))

    def test_not_for_retail_cartons_and_a_note_without_corrugated(self):
        import level_look
        rv = level_look.h_review((self.brief("MK-KAVERI", design="TUCK", material="carton", backing="card",
                                             inner_dims=[60, 60, 150], quantity=2000, print_look="full",
                                             usage="retail"),), {}, server.H)
        self.assertIsNone(rv["shipper"])
        self.set_card("MK-KAVERI", **{"capability.materials": ["carton"]})               # cartons only
        rv = level_look.h_review((self.carton(),), {}, server.H)
        self.assertEqual(rv["shipper"]["note"], "Needs an outer shipper by courier")
        self.assertEqual(rv["shipper"]["options"], [])


class C13to15(unittest.TestCase):
    def test_desktop_review_keeps_the_pane_tabs(self):
        # round 2 (6 Dec 2026): the right pane keeps 3D | Dieline | Spec | Quotes on Review; Review drops its own 3D
        css = (WEB / "brand" / "brand.css").read_text()
        self.assertNotIn("body.at-review .workpane .tabs", css)
        self.assertNotIn("rv-pane", css + (WEB / "brand" / "brand.js").read_text() + (WEB / "brand" / "look.js").read_text())
        self.assertIn("ctx.isPhone", (WEB / "brand" / "look.js").read_text())

    def test_phone_step_3_rows_are_one_line(self):
        # 12 Dec 2026: the board, its colour and the packed weight are one line each with Change, so no fold is needed
        js = (WEB / "brand" / "board.js").read_text()
        self.assertNotIn("'More options'", js)
        self.assertIn("oneLine('6', 'Board colour'", js)

    def test_tablet_chips_are_44px(self):
        css = (WEB / "brand" / "brand.css").read_text()
        block = css[css.index("/* C15 tablet"):]
        self.assertIn(".chip, .bopt", block)
        self.assertIn("min-height: 44px", block)


class NewFieldInfo(unittest.TestCase):
    NEW = ["commercial.freight.unit", "commercial.freight.local", "commercial.freight.state", "commercial.freight.national",
           "commercial.sample_inr", "commercial.sample_unit", "commercial.sample_days"] + \
          [f"operations.{k}.basis" for k in pricing.CUT_BASIS_OPS]

    def test_every_new_field_has_a_plain_definition(self):
        info = {e["key"]: e for e in json.loads((WEB / "maker" / "field_info.json").read_text())}
        for k in self.NEW:
            self.assertIn(k, info)
            words = len(info[k]["text"].split())
            self.assertLessEqual(words, 35, k)
            self.assertNotIn("\n", info[k]["text"])

    def test_new_cost_fields_default_blank_and_change_no_price(self):
        cm = pricing.DEFAULT_RATE_CARD["commercial"]
        self.assertTrue(all(cm["freight"][z] is None for z in pricing.FREIGHT_ZONES))
        self.assertIsNone(cm["sample_inr"])
        self.assertIsNone(cm["sample_days"])
        self.assertTrue(all(pricing.DEFAULT_RATE_CARD["operations"][k]["basis"] is None for k in pricing.CUT_BASIS_OPS))


if __name__ == "__main__":
    unittest.main()
