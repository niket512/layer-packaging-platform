"""OFFSET_CORRUGATED_SHEET_MATRIX.md (approved 16 Dec 2026, the recommended answer on all three): corrugated board printed offset is
cut to its own layout with the corrugated sheet margins, inside the offset press's largest and smallest sheet, plus the one offset
press gripper; never the carton paper sizes or the carton margins."""
import copy
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import catalog  # noqa: E402
import pricing  # noqa: E402

JS = (Path(__file__).resolve().parents[2] / "web" / "maker" / "maker.js").read_text()
MAILER = {"design": "0427", "material": "corrugated", "inner_dims": [250, 180, 80], "quantity": 1000, "print_method": "offset", "print_colours": 4}
CARTON = {"design": "TUCK", "material": "carton", "backing": "card", "inner_dims": [80, 60, 160], "quantity": 2000, "print_method": "offset", "print_colours": 4}


def kav():
    return copy.deepcopy(pricing.card_for_form(dict(catalog.DEMO_MAKERS)["MK-KAVERI"]))


def lay(spec, rc):
    q = pricing.quote(spec, rc)
    assert q["can_make"], q["cannot"]
    return q["layout"], q


class S1OwnSheet(unittest.TestCase):
    def test_cut_to_layout_with_the_corrugated_margins(self):
        rc = kav()
        L, q = lay(MAILER, rc)
        self.assertIsNone(L.get("standard_sheet_in"))                     # never the carton paper sizes
        m = L["margins"]
        self.assertEqual((m["gap"], m["trim"]), (pricing._geo(rc, "sheet_gap_mm"), pricing._geo(rc, "sheet_trim_mm")))
        flexo, _ = lay({**MAILER, "print_method": "flexo", "print_colours": 1}, rc)
        self.assertAlmostEqual(L["sheet_mm"][0], flexo["sheet_mm"][0], delta=0.01)
        self.assertAlmostEqual(L["sheet_mm"][1], flexo["sheet_mm"][1] + pricing.offset_gripper(rc), delta=0.01)   # + the press gripper only

    def test_carton_settings_never_touch_it(self):
        rc = kav()
        a = lay(MAILER, rc)[1]["selected"]["per_box"]
        rc["capability"]["press_sheets_in"] = [[10, 10]]
        rc["carton"]["layout"].update(trim_mm=40, gap_mm=40)
        self.assertEqual(lay(MAILER, rc)[1]["selected"]["per_box"], a)


class S2PressLimits(unittest.TestCase):
    def test_refused_when_larger_than_the_press(self):
        rc = kav()
        rc["capability"]["press_max_mm"] = [500, 400]
        self.assertFalse(pricing.quote(MAILER, rc)["can_make"])
        self.assertTrue(pricing.quote({**MAILER, "print_method": "flexo", "print_colours": 1}, rc)["can_make"])

    def test_the_smallest_press_sheet(self):
        rc = kav()
        rc["capability"]["press_min_mm"] = [900, 900]
        L, _ = lay({**MAILER, "inner_dims": [100, 80, 40]}, rc)
        self.assertGreaterEqual(min(L["sheet_mm"]), 900 - 0.01)


class S3OneGripper(unittest.TestCase):
    def test_one_gripper_for_every_offset_job(self):
        rc = kav()
        rc["geometry"]["press_gripper_mm"] = 25
        self.assertEqual(lay(MAILER, rc)[0]["margins"]["gripper"], 25)
        self.assertEqual(lay(CARTON, rc)[0]["margins"]["gripper"], 25)
        flexo, _ = lay({**MAILER, "print_method": "flexo", "print_colours": 1}, rc)
        self.assertNotEqual((flexo.get("margins") or {}).get("gripper"), 25)          # flexo never reads it

    def test_a_carton_gripper_typed_before_becomes_the_press_one(self):
        raw = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        raw.setdefault("carton", {}).setdefault("layout", {})["gripper_mm"] = 14
        full = pricing.full_rate_card(raw)
        self.assertEqual(full["geometry"]["press_gripper_mm"], 14)
        self.assertIsNone(full["carton"]["layout"]["gripper_mm"])

    def test_on_the_page_for_every_offset_factory(self):
        fields = {f[0]: (s["id"], f[1], f[4] if len(f) > 4 else "") for s in catalog.RATE_SECTIONS for f in s["fields"]}
        self.assertEqual(fields["geometry.press_gripper_mm"][1:], ("Offset press gripper", "capability.print_methods~offset"))
        self.assertNotIn("carton.layout.gripper_mm", fields)
        for p in ("geometry.press_trim_mm", "geometry.press_gap_mm"):
            self.assertTrue(fields[p][1].startswith("On-flute press"), p)
        self.assertNotIn("cell('gripper', 'Gripper')", JS)
        self.assertIn("placeholder: lit(k) != null ? `uses ${num(lit(k))}` : ''", JS)       # S4: a blank carton margin shows what it uses


class CorrugatedOnly(unittest.TestCase):
    def test_a_corrugated_only_offset_factory_sets_its_press(self):      # 16 Dec (user): "are we taking it as input?"
        sec = next(x for x in catalog.RATE_SECTIONS if x["id"] == "carton_line")
        self.assertIn("corrugated", sec["also"])
        self.assertEqual(sec["merge_into"]["corrugated"], "geometry")           # inside Corrugated → Sheets and settings
        rc = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-NANDI"])
        rc["capability"]["print_methods"] = ["none", "flexo", "offset"]
        full = pricing.card_for_form(rc)
        shown = {f[0] for f in sec["fields"] if catalog.shown(f[4] if len(f) > 4 else "", full)}
        self.assertEqual(shown & {"geometry.press_gripper_mm", "capability.press_max_mm", "capability.press_min_mm"},
                         {"geometry.press_gripper_mm", "capability.press_max_mm", "capability.press_min_mm"})
        self.assertFalse(shown & {"capability.press_sheets_in", "carton.layout.trim_mm", "carton.layout.gap_mm"})   # carton rows stay away
        rc["capability"]["print_methods"] = ["none", "flexo"]
        full = pricing.card_for_form(rc)
        self.assertFalse({f[0] for f in sec["fields"] if catalog.shown(f[4] if len(f) > 4 else "", full)} & {"geometry.press_gripper_mm"})


class Working(unittest.TestCase):
    def test_the_sheet_length_sum_includes_the_press_gripper(self):
        rc = kav()
        _L, q = lay(MAILER, rc)
        drc = pricing.with_carton_die(pricing.effective_card(rc), q["spec"])
        sec = {s["title"]: s for s in pricing.debug_trace(q, q["spec"], drc)}["2 · Sheet and ups"]
        r = next(x for x in sec["rows"] if x and x[0] == "Sheet length")
        self.assertIn("gripper", r[1])
        self.assertNotIn("→", r[2])


if __name__ == "__main__":
    unittest.main()
