"""AUDIT_FIX_MATRIX_1 (17 Dec): R3 offset set-up asked only where no make-ready exists, R4 per-type print lists (B1-B4),
R7 white-top % added once on bought sheets, R25 a white-top or kraft top keeps the grade's BS while duplex lowers it."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402

MAKERS = dict(catalog.DEMO_MAKERS)
OFFSET_KEYS = ("printing.offset_makeready", "printing.offset_per_1000")


def two_type_card(carton_offset=False):
    k = copy.deepcopy(MAKERS["MK-KAVERI"])
    k["capability"]["materials"] = ["corrugated", "carton"]
    k["capability"]["print_methods"] = ["none", "offset", "digital"]
    k["capability"]["print_methods_by_type"] = {"corrugated": ["none", "offset"],
                                                "carton": ["none", "digital"] + (["offset"] if carton_offset else []), "rigid": []}
    k["printing"] = {}
    return k


def needed(k):
    return [p for p, _l in catalog.onboarding_needed(k)]


class R3Offset(unittest.TestCase):
    def test_corrugated_offset_only_asks_board_setup(self):
        n = needed(two_type_card())
        for p in OFFSET_KEYS:
            self.assertNotIn(p, n)
        self.assertIn("printing.board_offset_setup", n)

    def test_board_setup_answered_is_not_asked(self):
        k = two_type_card()
        k["printing"]["board_offset_setup"] = 300
        self.assertNotIn("printing.board_offset_setup", needed(k))

    def test_carton_offset_asks_makeready_not_board_setup(self):
        k = two_type_card(True)
        n = needed(k)
        self.assertIn("printing.offset_makeready", n)
        self.assertNotIn("printing.board_offset_setup", catalog.print_rates_needed(k, pricing.materials_offered(k)))


class R4PrintLists(unittest.TestCase):
    def test_blank_types_mean_no_print(self):                                        # B2
        k = {"capability": {"print_methods": ["none", "flexo", "offset"],
                            "print_methods_by_type": {"corrugated": ["none", "flexo"], "carton": None, "rigid": None}}}
        by = pricing.full_rate_card(k)["capability"]["print_methods_by_type"]
        self.assertEqual((by["carton"], by["rigid"]), (["none"], ["none"]))
        self.assertEqual(by["corrugated"], ["none", "flexo"])

    def test_old_card_carton_never_flexo(self):                                      # B3
        k = {"capability": {"print_methods": ["none", "flexo", "offset"]}}
        by = pricing.full_rate_card(k)["capability"]["print_methods_by_type"]
        self.assertEqual(by["carton"], ["none", "offset"])
        self.assertIn("flexo", by["corrugated"])

    def test_test_options_prints_from_type_lists(self):                              # B4
        k = copy.deepcopy(MAKERS["MK-KAVERI"])
        k["capability"]["materials"] = ["corrugated", "carton", "rigid"]
        k["capability"]["print_methods"] = ["none", "flexo", "offset", "digital"]
        k["capability"]["print_methods_by_type"] = {"corrugated": ["none", "flexo"], "carton": ["none", "digital"], "rigid": ["none", "offset"]}
        o = server.test_options(k)
        self.assertEqual(o["carton"]["prints_by_backing"]["card"], ["none", "digital"])
        self.assertEqual(o["rigid"]["prints"], ["none", "offset"])

    def test_digital_only_carton_factory_still_prices_a_tuck_end(self):              # B1
        k = copy.deepcopy(MAKERS["MK-IVORY"])
        k["capability"]["materials"] = ["carton"]
        k["capability"]["print_methods"] = ["none", "digital"]
        k["capability"]["print_methods_by_type"] = {"corrugated": [], "carton": ["digital"], "rigid": []}
        rc = pricing.full_rate_card(k)
        row = {"id": "MK-T", "data": k}
        for look in ("logo", "full"):                       # the typical look asks offset; this factory has none
            b = {"fields": {"material": {"value": "carton", "source": "user"}, "print_look": {"value": look, "source": "preset"}}, "maker_id": "MK-T"}
            price, eff = server._price_design(b, rc, row, "TUCK", "product")
            self.assertIsNotNone(price, look)
            self.assertEqual(eff.get("print_method"), "digital")       # the type's own method before plain


SHEET_SPEC = {"style": "mailer", "inner_dims": [250, 180, 80], "ply": 3, "quantity": 1000, "print_method": "none"}


def sheet_card(pct=10):
    k = copy.deepcopy(MAKERS["MK-KAVERI"])
    k["capability"]["outside_faces"] = ["kraft", "white_top", "duplex_grey"]
    k["board_source"] = "sheets"
    k["board_rates"] = {"unit": "m2", "ply_3": 30, "ply_5": 40, "white_top_pct": pct, "inward_freight_pct": 0}
    return k


class R7Sheets(unittest.TestCase):
    def test_white_colour_and_white_top_face_price_the_same(self):
        k = sheet_card()
        a = pricing.quote({**SHEET_SPEC, "board_colour": "white"}, k)
        b = pricing.quote({**SHEET_SPEC, "outside_face": "white_top"}, k)
        self.assertTrue(a["can_make"] and b["can_make"])
        self.assertEqual(a["selected"]["landed_per_box"], b["selected"]["landed_per_box"])

    def test_white_is_one_percent_step_over_kraft(self):
        k = pricing.full_rate_card(sheet_card(10))
        s = {**SHEET_SPEC, "strength": "standard", "flute": "B", "board_colour": "kraft"}

        def rate(sp):
            return pricing.sheet_board_rate(sp, k, pricing.board_build(sp, k))
        for extra in ({"board_colour": "white"}, {"outside_face": "white_top"}):
            self.assertAlmostEqual(rate({**s, **extra}) / rate(s), 1.10, delta=1e-6)


class R25Bs(unittest.TestCase):
    def test_top_paper_and_bs(self):
        # 19 Dec (BOARD_FROM_STOCK B9): a stated BS is no longer read (board has no "bs"); the BS is our estimate from the papers,
        # and a duplex top liner still counts lighter than kraft or white-top
        k = copy.deepcopy(MAKERS["MK-KAVERI"])
        k["capability"]["outside_faces"] = ["kraft", "white_top", "duplex_grey"]
        k["materials"].update(white_top_per_kg=55, duplex_grey_per_kg=48)
        k["materials"]["grades"] = copy.deepcopy(pricing.full_rate_card(k)["materials"]["grades"])
        k["materials"]["grades"]["standard"]["bs"] = {"3": 8}
        rc = pricing.full_rate_card(k)
        s = {**SHEET_SPEC, "strength": "standard", "flute": "B", "board_colour": "kraft"}

        def burst(face):
            b = pricing.board_build({**s, "outside_face": face}, rc)
            self.assertNotIn("bs", b)
            return pricing.board_metrics(b, {"outer_mm": [300, 200, 150]}, 1)["burst"]
        kraft, white, duplex = burst("kraft"), burst("white_top"), burst("duplex_grey")
        self.assertEqual((kraft, white), (6.5, 6.5))
        self.assertLess(duplex, 6.5)


if __name__ == "__main__":
    unittest.main()


class Blockers(unittest.TestCase):        # BLOCKERS_N1_R1_R2_MATRIX
    def test_n1_no_machines_still_offers_designs(self):
        k = copy.deepcopy(MAKERS["MK-KAVERI"])
        base = len(pricing.maker_designs(pricing.full_rate_card(k)))
        k["operations"] = {op: {**(v or {}), "offered": False} for op, v in pricing.full_rate_card(k)["operations"].items()}
        self.assertIn("corrugated", pricing.machines_assumed(pricing.full_rate_card(k)))
        self.assertGreater(len(pricing.maker_designs(pricing.full_rate_card(k))), 8)
        o = server.test_options(k)
        self.assertTrue(o["corrugated"]["designs"])
        self.assertGreater(base, 0)

    def test_r1_factory_merge_keeps_stock_and_rows(self):
        cur = {"carton": {"boards": {"sbs": {"offered": False, "gsm": [], "per_kg": 82}}}, "rigid": {"boards": None}}
        new = {"carton": {"boards": {"sbs": {"offered": True, "gsm": [300], "per_kg": None}}},
               "rigid": {"boards": [{"kind": "greyboard", "mm": 2, "gsm": 1200, "per_kg": None}]}}
        out = catalog.merge_part(cur, new, "factory")
        self.assertEqual((out["carton"]["boards"]["sbs"]["offered"], out["carton"]["boards"]["sbs"]["gsm"]), (True, [300]))
        self.assertEqual([(r["mm"], r["gsm"]) for r in out["rigid"]["boards"]], [(2, 1200)])
        self.assertEqual(pricing.rigid_boards(pricing.full_rate_card({"capability": {"materials": ["rigid"]}, "rigid": {"boards": out["rigid"]["boards"]}})), [])     # R1c: never ₹44

    def test_r2_marks_never_published(self):
        self.assertIn('data.pop("_confirmed", None)', open(os.path.join(os.path.dirname(__file__), "..", "server.py")).read())
