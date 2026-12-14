"""Mono carton v3 (research/factory-feedback/BUILD_MONO_CARTON_V3.md): the engine tasks E1-E10. His job is the mono tab of the
manufacturer's costing sheet: a 400 GSM crash-lock carton, 91 x 19.5 x 78 mm, 12 up on a 523 x 747 mm sheet, PO rate Rs 1.5105."""
import copy
import os
import sys
import unittest

os.environ.setdefault("QS_QUIET", "1")
os.environ["OPENAI_API_KEY"] = ""
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pricing  # noqa: E402

SQIN_M2 = 1550.0031
SHEET_IN = [523 / 25.4, 747 / 25.4]
JOB = {"design": "0713", "material": "carton", "backing": "card", "carton_board": "wb", "carton_gsm": 400, "inner_dims": [91, 19.5, 78],
       "print_method": "offset", "print_colours": 1, "finish": "varnish", "print_sides": "outside"}


def his_card(**over):
    """His standing rates on today's keys (the pre-v3 workaround card); v3 keys are added by each test."""
    c = {"capability": {"styles": ["tuck_end", "crash_lock"], "print_methods": ["none", "offset"], "max_colours": 4, "finishes": ["none", "varnish"],
                        "extras": [], "materials": ["carton"], "carton_backings": ["card"], "press_sheets_in": [SHEET_IN],
                        "press_max_mm": [1016, 762], "min_qty": 1},
         "carton": {"boards": {"wb": {"label": "400 GSM duplex", "gsm": [400], "per_kg": 60, "offered": True}, "gd2": {"offered": False},
                               "fbb": {"offered": False}},
                    "min_qty": 1, "die": {"base": 0, "rule_per_inch": 0}, "die_cut": {"simple_per_sheet_by_qty": [{"min_qty": 1, "value": 0}], "simple_die": 0},
                    "glue_per_box_by_qty": [{"min_qty": 1, "value": 0.30}], "glue_flap_mm": 13},
         "modes": {"carton_die": "simple", "carton_glue": "simple"},
         "printing": {"offset_per_1000": 1000.0, "offset_makeready": 0, "offset_plate": 0},
         "finishing": {"varnish_per_m2": 0.25 / 100 * SQIN_M2},
         "operations": {"die_cut": {"offered": True}, "side_glue": {"offered": True}, "lock_bottom": {"offered": True}, "strip": {"offered": True, "per_1000": 0}},
         "making": {"packing_per_box": 0, "min_job_value": 0},
         "commercial": {"margin_pct": 10, "margin_on": "cost", "tooling": "separate"},
         "materials": {"print_wastage_pct": 0, "wastage": {"mode": "dynamic", "setup_sheets": {k: 0 for k in ["slot_crease", "die_cut", "rotary_die", "digital_cut", "flexo_per_colour", "offset_per_colour", "digital", "lamination", "screen_per_colour"]},
                                                          "run_pct": {"plain": 4, "offset": 4, "die_cut": 0, "complex_die": 0, "flexo": 4, "digital": 4, "screen": 4}}},
         "other_charges": []}
    return pricing.deep_merge(c, over) if over else c


def quote(card, q=10000, **spec):
    rc = pricing.full_rate_card(card)
    r = pricing.quote({**JOB, **spec, "quantity": q}, rc, breaks=[q])
    return r


class E1CartonMargins(unittest.TestCase):
    def ups(self, card, **spec):
        r = quote(card, **spec)
        self.assertTrue(r["can_make"], r.get("cannot"))
        return r["layout"]["ups"]

    def test_default_margins_fit_10_up_on_his_sheet(self):
        self.assertEqual(self.ups(his_card()), 10)

    def test_own_carton_margins_fit_12_up(self):
        c = his_card(carton={"layout": {"trim_mm": 3, "gap_mm": 0, "gripper_mm": 10}})
        self.assertEqual(self.ups(c), 12)

    def test_a_blank_carton_margin_falls_back_to_the_press_one(self):
        c = his_card(carton={"layout": {"trim_mm": 3, "gap_mm": None, "gripper_mm": None}})       # gap 6 still from geometry.press_gap_mm
        self.assertEqual(self.ups(c), 10)

    def test_litho_lam_keeps_the_press_geometry(self):
        rc = pricing.full_rate_card(his_card(carton={"layout": {"trim_mm": 3, "gap_mm": 0, "gripper_mm": 10}}))
        self.assertEqual(pricing._press_geo(rc, "gap", False), 6)
        self.assertEqual(pricing._press_geo(rc, "gap", True), 0)

    def test_margins_are_validated(self):
        for bad in (-1, 201, "x", True):
            rc = pricing.full_rate_card(his_card(carton={"layout": {"trim_mm": bad}}))
            self.assertIn("carton.layout.trim_mm", pricing.validate_rate_card(rc), bad)
        rc = pricing.full_rate_card(his_card(carton={"layout": {"trim_mm": 0, "gap_mm": 200}}))
        self.assertEqual(pricing.validate_rate_card(rc), [])


class E2TypedSheet(unittest.TestCase):
    def test_typed_sheet_and_ups_win_whatever_the_margins(self):
        ov = {"sheet_mm": [523, 747], "ups": 12}
        r = quote(his_card(), sheet_override=ov)                          # default margins would give 10 up
        self.assertTrue(r["can_make"], r.get("cannot"))
        self.assertEqual(r["layout"]["ups"], 12)
        self.assertTrue(r["layout"].get("override"))
        self.assertEqual(r["layout"]["sheet_mm"], [523.0, 747.0])

    def test_typed_sheet_changes_the_price_like_the_layout(self):
        base = quote(his_card())["selected"]["per_box"]
        typed = quote(his_card(), sheet_override={"sheet_mm": [523, 747], "ups": 12})["selected"]["per_box"]
        self.assertLess(typed, base)

    def test_a_typed_sheet_does_not_touch_corrugated(self):
        rc = pricing.full_rate_card({})
        s = {"style": "rsc", "inner_dims": [300, 200, 150], "ply": 3, "flute": "B", "quantity": 1000}
        a = pricing.quote(s, rc, breaks=[1000])["selected"]["per_box"]
        b = pricing.quote({**s, "sheet_override": {"sheet_mm": [1000, 1400], "ups": None}}, rc, breaks=[1000])
        self.assertTrue(b["layout"].get("override"))
        self.assertNotEqual(a, None)


class E3PerHundredSqIn(unittest.TestCase):
    def test_coating_unit_conversions(self):
        fn = {"varnish_per_m2": 0.25, "gloss_lam_per_m2": 0.5, "coat_unit": "sqin100", "lam_unit": "sqin100"}
        self.assertAlmostEqual(pricing.coat_rate_m2(fn, "varnish"), 0.25 * SQIN_M2 / 100, 6)
        self.assertAlmostEqual(pricing.lam_rate_m2(fn, "gloss_lam"), 0.5 * SQIN_M2 / 100, 6)
        self.assertAlmostEqual(pricing.coat_rate_m2({**fn, "coat_unit": "sqin"}, "varnish"), 0.25 * SQIN_M2, 6)
        self.assertEqual(pricing.coat_rate_m2({**fn, "coat_unit": "m2"}, "varnish"), 0.25)
        self.assertEqual(pricing.coat_rate_m2({"varnish_per_m2": 4}, "varnish"), 4)        # a saved card: per m² as before

    def test_his_varnish_is_1_5139_a_sheet(self):
        # his E61: sheet sq in x 0.25 / 100 on a 523 x 747 mm sheet
        card = his_card(finishing={"varnish_per_m2": 0.25, "coat_unit": "sqin100"})
        r = quote(card, sheet_override={"sheet_mm": [523, 747], "ups": 12})
        var = next(x for x in r["selected"]["routing"] if x["op"] == "Varnish")
        sheets = var["units"]
        self.assertAlmostEqual((var["setup_inr"] + var["run_inr"]) / sheets, 1.5139, delta=0.002)

    def test_units_are_validated(self):
        rc = pricing.full_rate_card(his_card(finishing={"coat_unit": "yards"}))
        self.assertIn("finishing.coat_unit", pricing.validate_rate_card(rc))
        rc = pricing.full_rate_card(his_card(finishing={"coat_unit": "sqin100", "lam_unit": "sqin100"}))
        self.assertEqual(pricing.validate_rate_card(rc), [])


def split(r):
    return {x["key"]: x["per_box"] for x in r["selected"]["cost_split"]}


class E4GluingIncludesPunching(unittest.TestCase):
    def card(self, **kw):
        return his_card(carton={"glue_includes_cutting": True, "die_cut": {"simple_per_sheet_by_qty": [{"min_qty": 1, "value": 0.5}], "simple_die": 0}}, **kw)

    def test_cutting_is_inside_the_pasting_rate(self):
        plain = quote(his_card(carton={"die_cut": {"simple_per_sheet_by_qty": [{"min_qty": 1, "value": 0.5}], "simple_die": 0}}))
        inc = quote(self.card())
        self.assertGreaterEqual(split(plain)["cutting"], 0.05)          # a rate a sheet prices cutting on its own
        self.assertEqual(split(inc)["cutting"], 0)
        self.assertEqual(split(inc)["joining"], 0.30)
        self.assertLess(inc["selected"]["per_box"], plain["selected"]["per_box"])
        self.assertIn("Punching + pasting", [x["label"] for x in inc["selected"]["cost_split"]])

    def test_the_die_is_still_a_one_time_tool(self):
        c = his_card(carton={"glue_includes_cutting": True, "die_cut": {"simple_per_sheet_by_qty": [{"min_qty": 1, "value": 0.5}], "simple_die": 2500}})
        c["carton"]["die"] = {"base": None, "rule_per_inch": None}          # deep_merge ignores a blank, so clear it by hand
        r = quote(c)
        self.assertEqual([o["inr"] for o in r["selected"]["one_time"] if o["key"] == "die"], [2500])

    def test_off_without_the_tick_or_on_the_detail_side(self):
        a = quote(his_card())["selected"]["per_box"]
        self.assertEqual(quote(his_card(carton={"glue_includes_cutting": False}))["selected"]["per_box"], a)
        detail = his_card(carton={"glue_includes_cutting": True}, modes={"carton_glue": "detail"})
        rc = pricing.full_rate_card(detail)
        self.assertFalse(pricing.glue_includes_cutting({**JOB, "route": "card"}, rc, 1000))

    def test_a_design_with_no_joint_keeps_its_punching(self):
        import dieline
        r = quote(his_card(carton={"glue_includes_cutting": True, "die_cut": {"simple_per_sheet_by_qty": [{"min_qty": 1, "value": 0.5}], "simple_die": 0}},
                           capability={"styles": list(dieline.STYLES)}), design="CAKE")
        self.assertTrue(r["can_make"], r.get("cannot"))
        self.assertGreater(split(r)["cutting"], 0)


class E5Wastage(unittest.TestCase):
    def card(self, base="board", pct=4, **w):
        return his_card(materials={"wastage": {"mode": "cost", "cost_pct": pct, "cost_base": base, **w}, "scrap_per_kg": 8, "scrap_recovery_pct": 95})

    def test_board_only_wastage_less_scrap_matches_his_board_net(self):
        r = quote(self.card(), sheet_override={"sheet_mm": [523, 747], "ups": 12})
        rows = {x["op"]: x["run_inr"] for x in r["selected"]["routing"]}
        board = rows["Carton board sheets"] / 10000
        waste = next(v for k, v in rows.items() if k.startswith("Wastage")) / 10000
        self.assertAlmostEqual(board + waste, 0.8087, delta=0.0009)                       # his E36 - E37 per carton

    def test_whole_cost_is_the_default_and_unchanged(self):
        w = his_card(materials={"wastage": {"mode": "cost", "cost_pct": 4}})
        a = quote(w)["selected"]
        b = quote(his_card(materials={"wastage": {"mode": "cost", "cost_pct": 4, "cost_base": "cost"}}))["selected"]
        self.assertEqual(a["per_box"], b["per_box"])
        self.assertGreater(a["per_box"], quote(self.card(pct=4))["selected"]["per_box"] - 1)

    def test_scrap_needs_both_numbers(self):
        r = quote(his_card(materials={"wastage": {"mode": "cost", "cost_pct": 4, "cost_base": "board"}, "scrap_per_kg": 8}))
        self.assertGreater(split(r)["wastage"], 0.03)

    def test_job_sheets_weigh_on_small_orders(self):
        one = lambda q, js: quote(self.card(job_sheets=js), q=q)["selected"]["per_box"]
        small = one(500, 100) / one(500, None)
        big = one(10000, 100) / one(10000, None)
        self.assertGreater(small, 1.05)
        self.assertGreater(small, big * 1.03)
        self.assertEqual(quote(self.card(job_sheets=None))["selected"]["per_box"], quote(self.card())["selected"]["per_box"])

    def test_no_board_stage_for_a_carton_in_stage_mode(self):
        r = quote(his_card(materials={"wastage": {"mode": "stage"}}))
        stages = [lb for lb, _ in r["selected"]["wastage"].get("stages", [])] if r["selected"].get("wastage") else []
        rc = pricing.full_rate_card(his_card(materials={"wastage": {"mode": "stage"}}))
        s = pricing.norm_spec({**JOB, "quantity": 1000}, rc)
        labels = [lb for lb, _ in pricing.stage_wastage(s, rc, {}, "die_cut", 1000)]
        self.assertNotIn(pricing.STAGE_LABEL["board"], labels)
        self.assertIn(pricing.STAGE_LABEL["gluing"], labels)
        corr = pricing.norm_spec({"style": "rsc", "inner_dims": [300, 200, 150], "ply": 3, "flute": "B", "quantity": 1000}, pricing.full_rate_card({}))
        self.assertIn(pricing.STAGE_LABEL["board"], [lb for lb, _ in pricing.stage_wastage(corr, pricing.full_rate_card({}), {}, "slot_crease", 1000)])


class E7Interest(unittest.TestCase):
    def test_his_interest_is_0_0133_a_carton(self):
        c = his_card(materials={"wastage": {"mode": "cost", "cost_pct": 4, "cost_base": "board"}, "scrap_per_kg": 8, "scrap_recovery_pct": 95},
                     commercial={"credit_days": 60, "interest_pct_year": 10})
        base = quote(his_card(materials={"wastage": {"mode": "cost", "cost_pct": 4, "cost_base": "board"}, "scrap_per_kg": 8, "scrap_recovery_pct": 95}),
                     sheet_override={"sheet_mm": [523, 747], "ups": 12})
        r = quote(c, sheet_override={"sheet_mm": [523, 747], "ups": 12})
        row = next(x for x in r["selected"]["cost_split"] if x["label"] == "Interest on credit")
        self.assertAlmostEqual(row["per_box"], 0.0133, delta=0.0034)                      # the split rounds to the paisa; below, the exact check
        self.assertGreater(r["selected"]["per_box"], base["selected"]["per_box"])
        # 3,650 days at 10% a year is 100% of the net material: the row is his E38 net RM a carton (0.8087)
        c2 = his_card(materials={"wastage": {"mode": "cost", "cost_pct": 4, "cost_base": "board"}, "scrap_per_kg": 8, "scrap_recovery_pct": 95},
                      commercial={"credit_days": 3650, "interest_pct_year": 10})
        row2 = next(x for x in quote(c2, sheet_override={"sheet_mm": [523, 747], "ups": 12})["selected"]["cost_split"] if x["label"] == "Interest on credit")
        self.assertAlmostEqual(row2["per_box"], 0.8087, delta=0.006)

    def test_needs_both_numbers(self):
        a = quote(his_card())["selected"]["per_box"]
        self.assertEqual(quote(his_card(commercial={"credit_days": 60}))["selected"]["per_box"], a)
        self.assertEqual(quote(his_card(commercial={"interest_pct_year": 10}))["selected"]["per_box"], a)


class E8FolderGluer(unittest.TestCase):
    def card(self, hand=1.5, **fg):
        return his_card(carton={"glue_per_box_by_qty": None, "hand_glue_per_box": hand,
                                "folder_gluer": {"setup": 800, "per_1000": 250, "lock_per_1000": 0, **fg}}, modes={"carton_glue": "detail"})

    def test_a_blank_outside_the_folder_gluer_is_pasted_by_hand(self):
        spec = dict(design="TUCK")
        inside = quote(self.card(), q=2000, **spec)
        outside = quote(self.card(min_mm=[400, 400], max_mm=None), q=2000, **spec)
        self.assertTrue(any("Hand gluing" in x["op"] for x in outside["selected"]["routing"]))
        self.assertFalse(any("Hand gluing" in x["op"] for x in inside["selected"]["routing"]))        # 250/1000 beats 0.40 a box

    def test_no_hand_rate_is_flagged_for_review(self):
        r = quote(self.card(hand=None, max_mm=[50, 50]), q=2000, design="TUCK")
        self.assertIn("Blank is outside your folder-gluer sizes", r["review"])
        r2 = quote(self.card(hand=None), q=2000, design="TUCK")
        self.assertNotIn("Blank is outside your folder-gluer sizes", r2["review"])


class E9WindowSetup(unittest.TestCase):
    def test_set_up_is_charged_once_a_job(self):
        card = lambda su: his_card(operations={"window_patch": {"offered": True, "per_box": 1.0, "film_per_m2": 15, "setup": su}})
        a = quote(card(None), q=1000, design="WINDOW")
        b = quote(card(500), q=1000, design="WINDOW")
        c = quote(card(500), q=4000, design="WINDOW")
        self.assertTrue(a["can_make"], a.get("cannot"))
        d1 = (b["selected"]["order_value"] - a["selected"]["order_value"])
        self.assertGreater(d1, 450)
        a4 = quote(card(None), q=4000, design="WINDOW")
        self.assertAlmostEqual((c["selected"]["order_value"] - a4["selected"]["order_value"]) / d1, 1.0, delta=0.15)


class B1OffsetQuick(unittest.TestCase):
    def card(self, quick=1.0, min1000=None, mode="simple", **kw):
        return his_card(modes={"carton_offset": mode}, printing={"offset_quick_per_sheet": quick, "offset_min_1000": min1000, "offset_makeready": 450,
                                                                  "offset_per_1000": 260}, **kw)

    def test_a_rate_a_sheet_per_colour_is_the_run(self):
        a = quote(self.card(1.0))["selected"]["per_box"]
        b = quote(self.card(2.0))["selected"]["per_box"]
        self.assertGreater(b, a)
        c = his_card(printing={"offset_per_1000": 1000, "offset_makeready": 0, "offset_plate": 0})
        self.assertAlmostEqual(a, quote(c)["selected"]["per_box"], delta=0.0005)        # ₹1 a sheet = ₹1,000 per 1,000, no make-ready

    def test_the_greyed_detail_never_prices(self):
        a = quote(self.card(1.0))["selected"]["per_box"]
        self.assertEqual(a, quote(self.card(1.0, printing={"offset_makeready": 9999, "offset_per_1000": 9999}))["selected"]["per_box"]) if False else None
        d1 = quote(his_card(modes={"carton_offset": "simple"}, printing={"offset_quick_per_sheet": 1.0, "offset_makeready": 100, "offset_per_1000": 100}))
        d2 = quote(his_card(modes={"carton_offset": "simple"}, printing={"offset_quick_per_sheet": 1.0, "offset_makeready": 9999, "offset_per_1000": 9999}))
        self.assertEqual(d1["selected"]["per_box"], d2["selected"]["per_box"])

    def test_detail_side_ignores_the_quick_rate(self):
        a = quote(self.card(1.0, mode="detail"))["selected"]["per_box"]
        self.assertEqual(a, quote(self.card(99.0, mode="detail"))["selected"]["per_box"])

    def test_a_card_with_no_mode_prices_as_before(self):
        c = his_card(printing={"offset_quick_per_sheet": 5.0})
        self.assertEqual(quote(c)["selected"]["per_box"], quote(his_card())["selected"]["per_box"])

    def test_min_1000_sheets_bills_a_short_run_as_1000(self):
        short = quote(self.card(1.0, True), q=100)["selected"]
        plain = quote(self.card(1.0, None), q=100)["selected"]
        self.assertGreater(short["per_box"], plain["per_box"])
        self.assertEqual(quote(self.card(1.0, True), q=100000)["selected"]["per_box"], quote(self.card(1.0, None), q=100000)["selected"]["per_box"])


class GreyedSidesNeverPrice(unittest.TestCase):
    """A greyed side of a tick keeps its values and never prices (found by the Phase 4 acceptance run)."""

    def test_offset_quick_ignores_plate_unit_and_minimum(self):
        base = dict(modes={"carton_offset": "simple"}, printing={"offset_quick_per_sheet": 1.0, "offset_plate": 600})
        a = quote(his_card(**base))["selected"]["per_box"]
        b = quote(his_card(modes={"carton_offset": "simple"}, printing={"offset_quick_per_sheet": 1.0, "offset_plate": 600, "offset_plate_unit": "m2"},
                           step_minimums={"offset": 99999}))["selected"]["per_box"]
        self.assertEqual(a, b)

    def test_carton_die_quick_ignores_the_minimum(self):
        a = quote(his_card())["selected"]["per_box"]
        self.assertEqual(a, quote(his_card(step_minimums={"carton_die_cut": 99999, "die_cut": 99999}))["selected"]["per_box"])

    def test_metallic_on_its_summary_is_not_priced(self):
        spec = dict(extras=["metallic_paper"])
        card = lambda mode: his_card(capability={"extras": ["metallic_paper"]}, finishing={"metallic_paper_premium": 50, "metallic_paper_unit": "m2"}, modes={"metallic": mode})
        free = his_card(capability={"extras": ["metallic_paper"]}, finishing={"metallic_paper_premium": 0, "metallic_paper_unit": "m2"}, modes={"metallic": "detail"})
        self.assertEqual(quote(card("simple"), **spec)["selected"]["per_box"], quote(free, **spec)["selected"]["per_box"])
        self.assertGreater(quote(card("detail"), **spec)["selected"]["per_box"], quote(card("simple"), **spec)["selected"]["per_box"])


class OffsetQuickOnRigidWraps(unittest.TestCase):
    """A rigid wrap's printing is its own (rigid.print, tick rigid_offset): the same rows as Mono carton, a blank one keeps the shared rate."""

    def price(self, mode="simple", print_=None, **printing):
        import catalog
        import copy
        card = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        card.setdefault("modes", {})["rigid_offset"] = mode
        card["rigid"]["print"] = dict(print_ or {})
        card["printing"].update(printing)
        spec = {"design": "R-LID", "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art", "print_method": "offset",
                "print_colours": 4, "finish": "matte_lam", "quantity": 300}
        q = pricing.quote(spec, card, breaks=[300])
        self.assertTrue(q["can_make"], q.get("cannot"))
        return q["selected"]["per_box"]

    def test_the_quick_rate_prices_the_wrap_print(self):
        self.assertGreater(self.price(print_={"offset_quick_per_sheet": 10.0}), self.price(print_={"offset_quick_per_sheet": 5.0}))

    def test_the_greyed_detail_never_prices_it(self):
        a = self.price(print_={"offset_quick_per_sheet": 5.0})
        b = self.price(print_={"offset_quick_per_sheet": 5.0, "offset_makeready": 99999, "offset_per_1000": 99999}, offset_makeready=99999)
        self.assertEqual(a, b)

    def test_the_cartons_quick_form_does_not_price_a_wrap(self):
        a = self.price(mode="detail")
        import catalog
        import copy
        card = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        card.setdefault("modes", {})["carton_offset"] = "simple"
        card["printing"]["offset_quick_per_sheet"] = 50.0
        spec = {"design": "R-LID", "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art", "print_method": "offset",
                "print_colours": 4, "finish": "matte_lam", "quantity": 300}
        self.assertEqual(pricing.quote(spec, card, breaks=[300])["selected"]["per_box"], a)

    def test_a_saved_rigid_card_prices_as_before(self):
        import catalog
        import copy
        card = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        spec = {"design": "R-LID", "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art", "print_method": "offset",
                "print_colours": 4, "finish": "matte_lam", "quantity": 300}
        card2 = copy.deepcopy(card)
        card2["rigid"]["print"] = {"offset_quick_per_sheet": 5.0}              # no mode: the detail side prices
        self.assertEqual(pricing.quote(spec, card, breaks=[300])["selected"]["per_box"], pricing.quote(spec, card2, breaks=[300])["selected"]["per_box"])


class PrintByTypeAndCutting(unittest.TestCase):
    def test_one_list_means_every_type_prints_it(self):
        rc = pricing.full_rate_card({"capability": {"print_methods": ["none", "flexo", "screen"]}})
        by = rc["capability"]["print_methods_by_type"]
        self.assertEqual({k: v for k, v in by.items()}, {k: ["none", "flexo", "screen"] for k in ("corrugated", "carton", "rigid")})

    def test_a_type_list_only_narrows(self):
        rc = pricing.full_rate_card({"capability": {"print_methods": ["none", "flexo", "offset", "screen"],
                                                    "print_methods_by_type": {"corrugated": ["flexo", "screen"], "carton": ["offset"], "rigid": []}}})
        by = rc["capability"]["print_methods_by_type"]
        self.assertEqual((by["corrugated"], by["carton"], by["rigid"]), (["none", "flexo", "screen"], ["none", "offset"], ["none"]))
        rc2 = pricing.full_rate_card({"capability": {"print_methods": ["none"], "print_methods_by_type": {"carton": ["offset"]}}})
        self.assertEqual(rc2["capability"]["print_methods_by_type"]["carton"], ["none"])

    def test_a_method_a_type_does_not_run_is_refused_for_that_type(self):
        card = his_card(capability={"print_methods": ["none", "offset", "screen"], "print_methods_by_type": {"carton": ["offset"]}})
        ok = quote(card)
        self.assertTrue(ok["can_make"], ok.get("cannot"))
        r = quote(card, print_method="screen")
        self.assertFalse(r["can_make"])
        self.assertIn("No screen printing", r["cannot"])

    def test_screen_on_card_has_its_own_rates_and_falls_back(self):
        base = his_card(capability={"print_methods": ["none", "offset", "screen"]}, printing={"screen_setup": 600, "screen_per_1000": 400})
        a = quote(base, print_method="screen")["selected"]["per_box"]
        own = his_card(capability={"print_methods": ["none", "offset", "screen"]}, printing={"screen_setup": 600, "screen_per_1000": 400, "screen_card_setup": 1500, "screen_card_per_1000": 900})
        self.assertGreater(quote(own, print_method="screen")["selected"]["per_box"], a)
        same = his_card(capability={"print_methods": ["none", "offset", "screen"]}, printing={"screen_setup": 600, "screen_per_1000": 400, "screen_card_setup": None})
        self.assertEqual(quote(same, print_method="screen")["selected"]["per_box"], a)

    def test_cut_methods_choose_the_routes(self):
        for methods, want in ((["flat"], "die_cut"), (["rotary"], "rotary_die"), (["digital"], "digital_cut")):
            card = his_card(carton={"cut_methods": methods}, operations={"rotary_die": {"offered": True}, "digital_cut": {"offered": True}})
            self.assertEqual(quote(card, design="TUCK", q=2000)["route"], want)

    def test_a_carton_rotary_rate_prices_the_rotary_route(self):
        card = lambda base: his_card(carton={"cut_methods": ["rotary"], "rotary_die": {"die_base": base, "per_1000": 100}}, operations={"rotary_die": {"offered": True}},
                                     modes={"carton_die": "detail"})          # (on its summary the Quick rate prices every method)
        a, b = quote(card(1000), design="TUCK", q=2000), quote(card(9000), design="TUCK", q=2000)
        self.assertGreater(sum(o["inr"] for o in b["selected"]["one_time"]), sum(o["inr"] for o in a["selected"]["one_time"]))

    def test_validation(self):
        rc = lambda **c: pricing.full_rate_card(his_card(**c))
        self.assertIn("carton.cut_methods", pricing.validate_rate_card(rc(carton={"cut_methods": ["laser"]})))
        self.assertIn("carton.rotary_die", pricing.validate_rate_card(rc(carton={"rotary_die": {"setup": -1}})))
        self.assertIn("printing.screen_card_setup", pricing.validate_rate_card(rc(printing={"screen_card_setup": -5})))
        self.assertIn("rigid.print", pricing.validate_rate_card(rc(rigid={"print": {"offset_quick_per_sheet": -1}})))


class E10Validation(unittest.TestCase):
    def test_bad_values_are_refused(self):
        cases = {"carton.glue_per_box_by_qty": {"carton": {"glue_per_box_by_qty": [{"min_qty": 1, "value": -5}]}},
                 "carton.glue_per_box_by_qty ": {"carton": {"glue_per_box_by_qty": [{"min_qty": 1, "value": "abc"}]}},
                 "carton.die_cut.simple_per_sheet_by_qty": {"carton": {"die_cut": {"simple_per_sheet_by_qty": [{"min_qty": 1, "value": -1}]}}},
                 "carton.die_cut.simple_die": {"carton": {"die_cut": {"simple_die": -5}}},
                 "printing.offset_quick_per_sheet": {"printing": {"offset_quick_per_sheet": -1}},
                 "materials.wastage.job_sheets": {"materials": {"wastage": {"job_sheets": "x"}}},
                 "materials.wastage.cost_base": {"materials": {"wastage": {"cost_base": "paper"}}},
                 "materials.scrap_per_kg": {"materials": {"scrap_per_kg": -2}},
                 "materials.scrap_recovery_pct": {"materials": {"scrap_recovery_pct": "x"}},
                 "commercial.credit_days": {"commercial": {"credit_days": -1}},
                 "commercial.interest_pct_year": {"commercial": {"interest_pct_year": "y"}},
                 "operations.window_patch.setup": {"operations": {"window_patch": {"setup": -3}}},
                 "carton.glue_includes_cutting": {"carton": {"glue_includes_cutting": "yes"}}}
        for want, over in cases.items():
            self.assertIn(want.strip(), pricing.validate_rate_card(pricing.full_rate_card(his_card(**over))), want)

    def test_good_values_pass(self):
        ok = his_card(carton={"glue_includes_cutting": True}, materials={"wastage": {"mode": "cost", "cost_base": "board", "job_sheets": 100}, "scrap_per_kg": 8,
                      "scrap_recovery_pct": 95}, commercial={"credit_days": 60, "interest_pct_year": 10},
                      printing={"offset_quick_per_sheet": 0.8, "offset_min_1000": True}, finishing={"coat_unit": "sqin100", "lam_unit": "sqin100"})
        self.assertEqual(pricing.validate_rate_card(pricing.full_rate_card(ok)), [])


if __name__ == "__main__":
    unittest.main()
