"""Pantone and offset press units (BUILD_PLAN_2026-12-13 phase 2): a factory can say it prints Pantone, what a Pantone ink
costs to set up, how many colour units its press has and what a second pass costs. Every new field is blank by default, so
prices are proved unchanged against quote-studio-snapshots/2026-12-13-before-pantone/. Run from quote-studio/backend."""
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
SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-13-before-pantone" / "backend"
INFO = {e["key"]: e for e in json.loads((ROOT / "web" / "maker" / "field_info.json").read_text())}
NEW_FIELDS = ("capability.pantone", "capability.press_units", "printing.pantone_setup", "printing.offset_extra_pass",
              "printing.flexo_pantone_setup")
TUCK = {"design": "TUCK", "material": "carton", "backing": "card", "carton_board": "gd2", "carton_gsm": 300,
        "inner_dims": [60, 60, 150], "quantity": 2000, "print_method": "offset", "print_colours": 4}


def kaveri(**upd):
    rc = copy.deepcopy(pricing.full_rate_card(dict(catalog.DEMO_MAKERS)["MK-KAVERI"]))
    for k, v in upd.items():
        a, b = k.split(".")
        rc[a][b] = v
    return rc


def run_snapshot(payload):
    r = subprocess.run([sys.executable, "-c", SNAP_RUNNER], input=json.dumps(payload), capture_output=True, text=True,
                       cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=1200)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-Pantone code not found")
class ZeroPriceChange(unittest.TestCase):
    def test_every_card_and_brief_prices_as_before(self):
        cards = [rc for _m, rc in catalog.DEMO_MAKERS] + [rc for _n, rc in saved_cards()]
        js = []
        for rc in cards:
            for sp in reference_specs() + [RSC, MAILER, TUCK, {**TUCK, "print_colours": 3}]:
                js.append((sp, rc))
                js.append(({**sp, "pantone": True}, rc))             # an exact brand colour, the new fields blank
        before = run_snapshot([[sp, rc] for sp, rc in js])
        made = 0
        for (sp, rc), old in zip(js, before):
            with self.subTest(spec=sp, maker=rc["profile"].get("name")):
                self.assertEqual(essentials(pricing.quote(sp, rc)), essentials(old))
            made += bool(old.get("can_make"))
        self.assertGreater(made, 500)


class Pantone(unittest.TestCase):
    def per_box(self, sp, rc):
        return pricing.quote(sp, rc)["selected"]["per_box"]

    def test_setup_is_charged_once_per_job(self):
        sp = {**TUCK, "pantone": True}
        base = self.per_box(sp, kaveri())
        with_setup = self.per_box(sp, kaveri(**{"printing.pantone_setup": 1500}))
        self.assertGreater(with_setup, base)
        self.assertEqual(self.per_box(TUCK, kaveri(**{"printing.pantone_setup": 1500})), self.per_box(TUCK, kaveri()))  # no Pantone asked
        # once a job, not per box: twice the boxes, half the extra a box
        big = {**sp, "quantity": 4000}
        d4 = self.per_box(big, kaveri(**{"printing.pantone_setup": 1500})) - self.per_box(big, kaveri())
        self.assertAlmostEqual(d4 * 2, with_setup - base, delta=0.02)

    def test_second_pass_when_colours_exceed_press_units(self):
        sp = {**TUCK, "pantone": True}                                  # 4 colours + Pantone = 5, on a press that takes up to 5
        five = {"capability.max_colours": 5, "printing.pantone_setup": 1500}
        one_pass = self.per_box(sp, kaveri(**five))
        units4 = self.per_box(sp, kaveri(**five, **{"capability.press_units": 4}))
        self.assertEqual(units4, one_pass)                              # a pass costs nothing until a rate is given
        priced = self.per_box(sp, kaveri(**five, **{"capability.press_units": 4, "printing.offset_extra_pass": 1200}))
        setup_only = one_pass - self.per_box(sp, kaveri(**{"capability.max_colours": 5}))
        self.assertAlmostEqual(priced - one_pass, setup_only * 1200 / 1500, delta=0.01)    # same margin on the pass
        units5 = self.per_box(sp, kaveri(**five, **{"capability.press_units": 5, "printing.offset_extra_pass": 1200}))
        self.assertEqual(units5, one_pass)                              # five units: one pass, no extra

    def test_pass_count_and_lead_time(self):
        self.assertEqual([pricing.press_passes(c, u) for c, u in ((4, 4), (5, 4), (8, 4), (4, None), (6, 6), (7, 6))],
                         [1, 2, 2, 1, 1, 2])
        sp = {**TUCK, "pantone": True}
        rc = kaveri(**{"capability.max_colours": 5})
        days = lambda r: pricing.quote(sp, r)["terms"]["lead_days"]
        self.assertEqual(days(kaveri(**{"capability.max_colours": 5, "capability.press_units": 4})), days(rc) + 1)
        self.assertEqual(days(kaveri(**{"capability.max_colours": 5, "capability.press_units": 5})), days(rc))

    def test_flexo_pantone_setup(self):
        sp = {"design": "0427", "inner_dims": [250, 180, 80], "quantity": 1000, "print_method": "flexo", "print_colours": 1,
              "pantone": True}
        rc = pricing.full_rate_card(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        rc2 = copy.deepcopy(rc)
        rc2["printing"]["flexo_pantone_setup"] = 800
        self.assertGreater(pricing.quote(sp, rc2)["selected"]["per_box"], pricing.quote(sp, rc)["selected"]["per_box"])
        self.assertEqual(pricing.quote({**sp, "pantone": False}, rc2)["selected"]["per_box"],
                         pricing.quote({**sp, "pantone": False}, rc)["selected"]["per_box"])

    def test_review_line_when_the_factory_says_no(self):
        sp = {**TUCK, "pantone": True}
        line = "Exact brand colour requested: you don't print Pantone"
        self.assertNotIn(line, pricing.quote(sp, kaveri())["review"])                          # not said: nothing
        self.assertNotIn(line, pricing.quote(sp, kaveri(**{"capability.pantone": True}))["review"])
        no = pricing.quote(sp, kaveri(**{"capability.pantone": False}))
        self.assertIn(line, no["review"])
        self.assertTrue(no["can_make"])                                                         # a review line, never a block
        self.assertNotIn(line, pricing.quote(TUCK, kaveri(**{"capability.pantone": False}))["review"])

    def test_bad_values_are_rejected(self):
        for k, v in (("printing.pantone_setup", -1), ("printing.offset_extra_pass", "x"), ("printing.flexo_pantone_setup", True)):
            a, b = k.split(".")
            self.assertIn(k, pricing.validate_rate_card({a: {b: v}}))
        self.assertIn("capability.press_units", pricing.validate_rate_card({"capability": {"press_units": -2}}))
        self.assertEqual(pricing.validate_rate_card({"capability": {"press_units": 4, "pantone": True}}), [])


class Fields(unittest.TestCase):
    def test_fields_are_placed_and_explained(self):
        where = {f[0]: (s["id"], s.get("tab")) for s in catalog.RATE_SECTIONS for f in s["fields"]}
        self.assertEqual(where["capability.max_colours_by_method.corrugated"], ("corr_printing", "corrugated"))     # 17 Dec (F3): colours and Pantone per print method
        self.assertEqual(where["capability.press_units"], ("carton_line", "carton"))
        self.assertEqual(where["printing.pantone_setup"], ("offset", "carton"))
        self.assertEqual(where["printing.offset_extra_pass"], ("offset", "carton"))
        self.assertEqual(where["printing.flexo_pantone_setup"], ("flexo", "corrugated"))
        for k in NEW_FIELDS:
            self.assertIn(k, INFO, k)
            self.assertLessEqual(len(INFO[k]["text"].split()), 35, k)

    def test_pantone_setup_shows_only_when_pantone_is_ticked(self):
        rc = kaveri()
        rc["capability"]["pantone"] = None
        shown = lambda r: catalog.visible_fields(r, "quote")
        self.assertNotIn("printing.pantone_setup", shown(rc))
        rc["capability"]["pantone"] = True
        self.assertIn("printing.pantone_setup", shown(rc))
        self.assertIn("printing.offset_extra_pass", shown(rc))


if __name__ == "__main__":
    unittest.main()
