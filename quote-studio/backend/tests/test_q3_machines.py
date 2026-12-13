"""Quotation phase Q3 (QUOTATION_BUILD_PLAN_2026-12-13): engine-only corrugated inputs get a Quotation field: the slotting line machine
by machine (with each machine's largest sheet), the hole punch, stitching wire, and two tick boxes (long boxes in pieces, a litho-lam
seam). Page work only: every price is proved unchanged against quote-studio-snapshots/2026-12-13-before-q3/. Run from quote-studio/backend."""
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
import pricing  # noqa: E402
from test_fixes import RSC, MAILER, saved_cards  # noqa: E402
from test_material_layer import SNAP_RUNNER, essentials, reference_specs  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-13-before-q3" / "backend"
INFO = {e["key"]: e for e in json.loads((ROOT / "web" / "maker" / "field_info.json").read_text())}
MACHINES = ("cutter_creaser", "slotter", "creaser", "printer_slotter")
MAKERS = dict(catalog.DEMO_MAKERS)
BIG = {"design": "0201", "inner_dims": [900, 600, 500], "quantity": 500, "print_method": "none", "ply": 3, "flute": "B"}


def card(name="MK-NANDI", **upd):
    rc = copy.deepcopy(pricing.full_rate_card(MAKERS[name]))
    for k, v in upd.items():
        d = rc
        *path, last = k.split(".")
        for p in path:
            d = d[p]
        d[last] = v
    return rc


def per_box(spec, rc):
    q = pricing.quote(spec, rc)
    assert q["can_make"], q["cannot"]
    return q["selected"]["per_box"]


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-Q3 code not found")
class ZeroPriceChange(unittest.TestCase):
    def test_every_card_and_brief_prices_as_before(self):
        cards = [rc for _m, rc in catalog.DEMO_MAKERS] + [rc for _n, rc in saved_cards()]
        js = [(sp, rc) for rc in cards for sp in reference_specs() + [RSC, MAILER, BIG, {**RSC, "features": ["handle_holes"]}]]
        r = subprocess.run([sys.executable, "-c", SNAP_RUNNER], input=json.dumps([[sp, rc] for sp, rc in js]), capture_output=True,
                           text=True, cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=1200)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        made = 0
        for (sp, rc), old in zip(js, json.loads(r.stdout)):
            with self.subTest(spec=sp.get("design"), maker=rc["profile"].get("name")):
                self.assertEqual(essentials(pricing.quote(sp, rc)), essentials(old))
            made += bool(old.get("can_make"))
        self.assertGreater(made, 500)


class Machines(unittest.TestCase):
    def test_each_machine_and_the_punch_is_an_operation_in_the_joints_section(self):
        ops = {o["key"]: o for o in catalog.OPERATIONS}
        joints = next(s for s in catalog.RATE_SECTIONS if s["id"] == "joints")["op_keys"]
        for k in MACHINES + ("hole_punch",):
            self.assertIn(k, ops, k)
            self.assertIn(k, joints, k)
            self.assertEqual(ops[k].get("line"), "flute", k)
            self.assertIn("setup", [f[0] for f in ops[k]["fields"]], k)
        for k in MACHINES:
            self.assertIn("max_sheet_mm", [f[0] for f in ops[k]["fields"]], k)
        self.assertEqual(len(joints), len(set(joints)))

    def test_they_come_with_slotted_designs_only(self):
        nandi = catalog.implied_ops(pricing.full_rate_card(MAKERS["MK-NANDI"]))
        self.assertTrue(set(MACHINES + ("hole_punch",)) <= nandi)
        card_only = {"capability": {"materials": ["carton"], "carton_backings": ["card"], "styles": ["tuck_end"], "designs": ["TUCK"],
                                    "designs_by_material": {"carton": ["TUCK"]}}}
        self.assertFalse(set(MACHINES) & catalog.implied_ops(pricing.full_rate_card(card_only)))

    def test_ticking_a_machine_opens_that_route_and_a_blank_card_still_slots_as_today(self):
        base = per_box(RSC, card())
        combined_off = card(**{"operations.slot_crease.offered": False, "operations.slotter.offered": True, "operations.creaser.offered": True})
        self.assertTrue(pricing.route_offered(combined_off["operations"], "slot_crease"))
        self.assertNotEqual(per_box(RSC, combined_off), base)       # slotter + creaser are separate passes at their own rates
        nothing = card(**{"operations.slot_crease.offered": False})
        self.assertFalse(pricing.route_offered(nothing["operations"], "slot_crease"))
        self.assertEqual(per_box(RSC, card(**{"operations.slotter.offered": False})), base)

    def test_a_machines_largest_sheet_is_validated_and_limits_the_route(self):
        self.assertIn("operations.slotter.max_sheet_mm", pricing.validate_rate_card({"operations": {"slotter": {"max_sheet_mm": [0, 900]}}}))
        self.assertIn("operations.creaser.max_sheet_mm", pricing.validate_rate_card({"operations": {"creaser": {"max_sheet_mm": [900]}}}))
        self.assertEqual(pricing.validate_rate_card({"operations": {"slotter": {"max_sheet_mm": [1800, 1200]}}}), [])
        rc = card(**{"operations.slot_crease.offered": False, "operations.slotter.offered": True, "operations.slotter.max_sheet_mm": [600, 500]})
        self.assertEqual(sorted(pricing.route_max_sheet(rc, "slot_crease")), [500, 600])

    def test_the_punch_runs_the_basis_switch_like_the_other_cuts(self):
        self.assertIn("hole_punch", pricing.CUT_BASIS_OPS)
        self.assertIn("operations.hole_punch.basis", pricing.validate_rate_card({"operations": {"hole_punch": {"basis": "pieces"}}}))


class StitchingWire(unittest.TestCase):
    def test_wire_rates_add_to_a_stitched_joint_and_blank_is_today(self):
        base_ops = {"operations.side_glue.offered": False, "operations.stitch.offered": True}
        plain = per_box(RSC, card(**base_ops))
        self.assertGreater(per_box(RSC, card(**base_ops, **{"operations.stitch.gi_per_kg": 90})), plain)
        self.assertGreater(per_box(RSC, card(**base_ops, **{"operations.stitch.gi_per_kg": 90, "operations.stitch.g_per_pin": 0.5})),
                           per_box(RSC, card(**base_ops, **{"operations.stitch.gi_per_kg": 90})))

    def test_validation(self):
        for f, v in (("gi_per_kg", -1), ("copper_per_kg", "x"), ("pin_spacing_mm", 0), ("g_per_pin", True)):
            self.assertIn(f"operations.stitch.{f}", pricing.validate_rate_card({"operations": {"stitch": {f: v}}}), f)
        self.assertEqual(pricing.validate_rate_card({"operations": {"stitch": {"gi_per_kg": 80, "nickel_per_kg": 140, "pin_spacing_mm": 40, "g_per_pin": 0.3}}}), [])

    def test_the_five_fields_are_on_the_stitch_card(self):
        fields = [f[0] for o in catalog.OPERATIONS if o["key"] == "stitch" for f in o["fields"]]
        for f in ("gi_per_kg", "copper_per_kg", "nickel_per_kg", "pin_spacing_mm", "g_per_pin"):
            self.assertIn(f, fields)


class Settings(unittest.TestCase):
    def test_long_boxes_in_pieces_follows_the_tick(self):
        on = pricing.quote(BIG, card("MK-KAVERI"))
        off = pricing.quote(BIG, card("MK-KAVERI", **{"capability.split_big_boxes": False}))
        self.assertTrue(on["can_make"])
        self.assertFalse(off["can_make"])

    def test_the_two_ticks_are_placed_with_the_right_defaults(self):
        where = {f[0]: (s["id"], f[2]) for s in catalog.RATE_SECTIONS for f in s["fields"]}
        self.assertEqual(where["capability.split_big_boxes"], ("geometry", "bool"))
        self.assertEqual(where["capability.litholam_seam"], ("litholam", "bool"))
        d = pricing.full_rate_card({})["capability"]
        self.assertEqual((d["split_big_boxes"], d["litholam_seam"]), (True, False))


class Explained(unittest.TestCase):
    def test_every_new_field_has_a_short_explanation(self):
        keys = ["capability.split_big_boxes", "capability.litholam_seam"]
        for o in catalog.OPERATIONS:
            if o["key"] in MACHINES + ("hole_punch",):
                keys += [f"operations.{o['key']}.offered", f"operations.{o['key']}.basis"] + [f"operations.{o['key']}.{f[0]}" for f in o["fields"]]
            if o["key"] == "stitch":
                keys += [f"operations.stitch.{f}" for f in ("gi_per_kg", "copper_per_kg", "nickel_per_kg", "pin_spacing_mm", "g_per_pin")]
        for k in keys:
            self.assertIn(k, INFO, k)
            self.assertLessEqual(len(INFO[k]["text"].split()), 35, k)


class PageFiles(unittest.TestCase):
    def test_the_switch_and_the_filtering_exist(self):
        js = (ROOT / "web" / "maker" / "maker.js").read_text()
        for needle in ("function slotSwitch", "one combined rate", "machine by machine", "const SLOT_MACH", "slotMode()"):
            self.assertIn(needle, js)
        self.assertIn("?? get(S.cat.rate_card_defaults, path)", js)     # a tick box shows today's default on a card saved before it


if __name__ == "__main__":
    unittest.main()
