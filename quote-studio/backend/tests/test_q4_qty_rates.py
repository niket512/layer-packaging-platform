"""Quotation phase Q4 (QUOTATION_BUILD_PLAN_2026-12-13): a factory can tier any run rate by quantity and give a step a minimum
charge. Both blank = today's maths, proved against quote-studio-snapshots/2026-12-13-before-q4/. Run from quote-studio/backend."""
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
SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-13-before-q4" / "backend"
INFO = {e["key"]: e for e in json.loads((ROOT / "web" / "maker" / "field_info.json").read_text())}
MAKERS = dict(catalog.DEMO_MAKERS)
TUCK = {"design": "TUCK", "material": "carton", "backing": "card", "carton_board": "gd2", "carton_gsm": 300,
        "inner_dims": [60, 60, 150], "print_method": "offset", "print_colours": 4}
BOOK = {"design": "R-BOOK", "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art", "closure": "magnet",
        "print_method": "offset", "print_colours": 4, "finish": "matte_lam"}
FLEXO = {**RSC, "print_method": "flexo", "print_colours": 1}


def card(name="MK-KAVERI", qty_rates=None, minimums=None, **upd):
    rc = copy.deepcopy(pricing.full_rate_card(MAKERS[name]))
    for k, v in upd.items():
        d = rc
        *path, last = k.split(".")
        for p in path:
            d = d[p]
        d[last] = v
    if qty_rates:
        rc["qty_rates"] = qty_rates
    if minimums:
        rc["step_minimums"] = minimums
    return rc


def sel(spec, rc, qty):
    q = pricing.quote({**spec, "quantity": qty}, rc, breaks=[qty])
    assert q["can_make"], q["cannot"]
    return q["selected"]


def total(spec, rc, qty):
    s = sel(spec, rc, qty)
    return round(s["per_box"] * qty + s["one_time_total"], 2)


def tier(path, start, rate):
    return {path: [{"min_qty": start, "rate": rate}]}


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-Q4 code not found")
class ZeroPriceChange(unittest.TestCase):
    def test_every_card_and_brief_prices_as_before(self):
        cards = [rc for _m, rc in catalog.DEMO_MAKERS] + [rc for _n, rc in saved_cards()]
        js = [(sp, rc) for rc in cards for sp in reference_specs() + [RSC, MAILER, TUCK, BOOK, FLEXO, {**TUCK, "extras": ["foil"]}]]
        r = subprocess.run([sys.executable, "-c", SNAP_RUNNER], input=json.dumps([[sp, rc] for sp, rc in js]), capture_output=True,
                           text=True, cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=1200)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        made = 0
        for (sp, rc), old in zip(js, json.loads(r.stdout)):
            with self.subTest(spec=sp.get("design"), maker=rc["profile"].get("name")):
                self.assertEqual(essentials(pricing.quote(sp, rc)), essentials(old))
            made += bool(old.get("can_make"))
        self.assertGreater(made, 500)


class Tiers(unittest.TestCase):
    def test_a_die_cut_tier_counts_sheets_not_boxes(self):
        """Kaveri die-cut run ₹600 → ₹500 per 1,000 sheets from 5,000 sheets."""
        rc = card(qty_rates=tier("operations.die_cut.per_1000", 5000, 500))
        base = card()
        # 20,000 TUCK boxes run 3,525 sheets (under 5,000): the rate has not dropped yet
        self.assertEqual(total(TUCK, rc, 20000), total(TUCK, base, 20000))
        # 60,000 boxes run 10,425 sheets: from the break
        self.assertLess(total(TUCK, rc, 60000), total(TUCK, base, 60000))
        cut = [r for r in sel(TUCK, rc, 60000)["routing"] if "Die-cut" in r["op"]][0]
        self.assertEqual(cut["run_inr"], round(10425 * 500 / 1000))

    def test_a_finishing_tier_counts_boxes(self):
        spec = {**TUCK, "finish": "matte_lam"}
        rc = card(qty_rates=tier("finishing.matte_lam_per_m2", 5000, 1))
        base = card()
        self.assertEqual(total(spec, rc, 2000), total(spec, base, 2000))
        self.assertLess(total(spec, rc, 10000), total(spec, base, 10000))

    def test_a_flexo_run_tier_counts_press_sheets(self):
        rc = card("MK-NANDI", qty_rates=tier("printing.flexo_per_1000", 3000, 150))
        base = card("MK-NANDI")
        self.assertEqual(total(FLEXO, rc, 1000), total(FLEXO, base, 1000))
        self.assertLess(total(FLEXO, rc, 30000), total(FLEXO, base, 30000))

    def test_a_folder_gluer_tier_counts_boxes(self):
        rc = card(qty_rates=tier("carton.folder_gluer.per_1000", 10000, 100))
        base = card()
        self.assertEqual(total(TUCK, rc, 5000), total(TUCK, base, 5000))
        self.assertLess(total(TUCK, rc, 40000), total(TUCK, base, 40000))

    def test_a_rigid_machine_tier_counts_boxes(self):
        kw = {"capability.rigid.make": "machine"}
        rc = card(qty_rates=tier("rigid.machine.per_shell", 2000, 0.2), **kw)
        base = card(**kw)
        self.assertEqual(total(BOOK, rc, 500), total(BOOK, base, 500))
        self.assertLess(total(BOOK, rc, 5000), total(BOOK, base, 5000))

    def test_the_second_tier_takes_over_above_the_first(self):
        rows = [{"min_qty": 5000, "rate": 500}, {"min_qty": 20000, "rate": 400}]
        rc = card(qty_rates={"finishing.matte_lam_per_m2": [{"min_qty": 5000, "rate": 2}, {"min_qty": 20000, "rate": 1}]})
        spec = {**TUCK, "finish": "matte_lam"}
        mid, high = total(spec, rc, 10000), total(spec, rc, 40000)
        self.assertLess(high / 40000, mid / 10000)
        del rows

    def test_the_original_card_is_never_changed(self):
        rc = card(qty_rates=tier("operations.die_cut.per_1000", 5000, 500))
        before = json.dumps(rc, sort_keys=True)
        sel(TUCK, rc, 60000)
        self.assertEqual(json.dumps(rc, sort_keys=True), before)

    def test_every_tierable_rate_is_a_number_on_the_default_card(self):
        d = pricing.full_rate_card({})
        for path, basis in pricing.QTY_RATE_PATHS.items():
            node = d
            for k in path.split("."):
                node = node[k]
            self.assertIsInstance(node, (int, float), path)
            self.assertIn(basis, ("boxes", "sheets", "psheets"), path)


class Minimums(unittest.TestCase):
    def test_a_minimum_lifts_only_small_jobs(self):
        rc = card(minimums={"die_cut": 4000})
        base = card()
        small, big = (500, 60000)
        self.assertGreater(total(TUCK, rc, small), total(TUCK, base, small))
        cut = [r for r in sel(TUCK, rc, small)["routing"] if "Die-cut" in r["op"]][0]
        self.assertIn("minimum applied", cut["note"])
        self.assertEqual(cut["setup_inr"] + cut["run_inr"], 4000)
        self.assertEqual(total(TUCK, rc, big), total(TUCK, base, big))                 # already above it
        cut_big = [r for r in sel(TUCK, rc, big)["routing"] if "Die-cut" in r["op"]][0]
        self.assertNotIn("minimum applied", cut_big["note"])

    def test_each_step_can_carry_one(self):
        cases = [("flexo", "MK-NANDI", FLEXO, 300), ("offset", "MK-KAVERI", TUCK, 300), ("folder_gluer", "MK-KAVERI", TUCK, 300),
                 ("laminate", "MK-KAVERI", {**TUCK, "finish": "matte_lam"}, 300), ("slot_crease", "MK-NANDI", RSC, 300)]
        for key, name, spec, qty in cases:
            with self.subTest(step=key):
                self.assertGreater(total(spec, card(name, minimums={key: 50000}), qty), total(spec, card(name), qty))

    def test_the_rigid_machine_line_minimum(self):
        kw = {"capability.rigid.make": "machine"}
        self.assertGreater(total(BOOK, card(minimums={"rigid_machine": 60000}, **kw), 200), total(BOOK, card(**kw), 200))

    def test_a_blank_or_zero_minimum_changes_nothing(self):
        base = total(TUCK, card(), 500)
        self.assertEqual(total(TUCK, card(minimums={"die_cut": None, "flexo": 0}), 500), base)

    def test_the_slotting_line_minimum_covers_the_whole_line(self):
        kw = {"operations.slot_crease.offered": False, "operations.slotter.offered": True, "operations.creaser.offered": True}
        rc = card("MK-NANDI", minimums={"slot_crease": 80000}, **kw)
        self.assertGreater(total(RSC, rc, 300), total(RSC, card("MK-NANDI", **kw), 300))


class Validation(unittest.TestCase):
    def bad(self, **p):
        return pricing.validate_rate_card(p)

    def test_good_tiers_pass(self):
        self.assertEqual(self.bad(qty_rates=tier("operations.die_cut.per_1000", 5000, 500), step_minimums={"die_cut": 3000, "flexo": None}), [])
        self.assertEqual(self.bad(qty_rates={"operations.die_cut.per_1000": []}), [])

    def test_bad_tiers_are_refused(self):
        p = "operations.die_cut.per_1000"
        for rows in ([{"min_qty": 5000, "rate": 5}, {"min_qty": 5000, "rate": 4}], [{"min_qty": 9000, "rate": 5}, {"min_qty": 5000, "rate": 4}],
                     [{"min_qty": 0, "rate": 5}], [{"min_qty": 5000, "rate": -1}], [{"min_qty": 5000, "rate": "x"}], [{"min_qty": 2.5, "rate": 3}],
                     "oops", [5000]):
            self.assertIn(f"qty_rates.{p}", self.bad(qty_rates={p: rows}), rows)

    def test_an_unknown_rate_or_step_is_refused(self):
        self.assertIn("qty_rates.printing.offset_plate", self.bad(qty_rates=tier("printing.offset_plate", 5000, 100)))   # a plate is not a run rate (offset_per_1000 became tierable in T7)
        self.assertIn("qty_rates.making.corrugation_per_kg", self.bad(qty_rates=tier("making.corrugation_per_kg", 5000, 6)))
        self.assertIn("step_minimums.polish", self.bad(step_minimums={"polish": 100}))
        self.assertIn("step_minimums.die_cut", self.bad(step_minimums={"die_cut": -5}))
        self.assertIn("step_minimums.flexo", self.bad(step_minimums={"flexo": "x"}))
        self.assertIn("qty_rates", self.bad(qty_rates=[1, 2]))

    def test_the_form_round_trip_keeps_them(self):
        rc = card(qty_rates=tier("operations.die_cut.per_1000", 5000, 500), minimums={"die_cut": 3000})
        form = pricing.card_for_form(rc)
        self.assertEqual(form["qty_rates"], rc["qty_rates"])
        self.assertEqual(form["step_minimums"], {**rc["step_minimums"], "rigid_die_cut": 3000})     # 15 Dec: written out as Rigid's own minimum
        self.assertEqual(pricing.validate_rate_card(form), [])
        self.assertEqual(total(TUCK, form, 60000), total(TUCK, rc, 60000))


class PageAndCatalog(unittest.TestCase):
    def test_the_page_gets_the_tierable_rates(self):
        pl = catalog.payload()
        self.assertEqual(pl["qty_rate_paths"], pricing.QTY_RATE_PATHS)
        self.assertEqual(pl["min_steps"], list(pricing.MIN_STEPS))

    def test_every_new_field_and_control_is_explained(self):
        keys = ["qty_rates", "qty_rates[].min_qty", "qty_rates[].rate"] + [f"step_minimums.{k}" for k in pricing.MIN_STEPS if k not in ("rotary_die_x",)]
        for k in keys:
            self.assertIn(k, INFO, k)
            self.assertLessEqual(len(INFO[k]["text"].split()), 35, k)

    def test_the_minimum_fields_sit_in_their_step_sections(self):
        where = {f[0]: s["id"] for s in catalog.RATE_SECTIONS for f in s["fields"]}
        for k, sec in (("flexo", "flexo"), ("offset", "offset"), ("screen", "screen"), ("folder_gluer", "folder"), ("rigid_machine", "rigid_machine"),
                       ("laminate", "finishing"), ("varnish", "finishing"), ("spot_uv", "finishing"), ("foil", "finishing"),
                       ("emboss", "finishing"), ("metallic_ink", "finishing")):
            self.assertEqual(where[f"step_minimums.{k}"], sec, k)

    def test_the_page_has_the_controls(self):
        js = (ROOT / "web" / "maker" / "maker.js").read_text()
        for needle in ("function withTiers", "By quantity", "function stepMin", "step_minimums.slot_crease", "c.flat"):
            self.assertIn(needle, js)


if __name__ == "__main__":
    unittest.main()
