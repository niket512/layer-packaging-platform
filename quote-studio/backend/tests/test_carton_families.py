"""Mono carton families regrouped (BUILD_PLAN_2026-12-13 phase 3): one axis (how the carton closes or forms), nothing on the
carton tab that is not a mono carton. Groups and hidden flags only: every price and every factory's ticked list is proved
unchanged against quote-studio-snapshots/2026-12-13-before-carton-families/. Run from quote-studio/backend."""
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
from test_design_art import tab_designs  # noqa: E402
from test_fixes import RSC, MAILER, saved_cards  # noqa: E402
from test_material_layer import SNAP_RUNNER, essentials, reference_specs  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-13-before-carton-families" / "backend"

FAMILIES = {
    "c_tuck": {"TUCK", "MULTI"}, "c_lock": {"0215"}, "c_crash": {"0713"}, "c_seal": {"SEAL"}, "c_sleeve": {"0503"},
    "c_pillow": {"PILLOW"}, "c_gable": {"0217", "0222", "0717"}, "c_hanger": {"0240"}, "c_traylid": {"CAKE"},
    "c_lidbase": {"MITHAI"}, "c_opentray": {"0422", "0430", "0448", "0718"}, "c_display": {"0802", "0808", "0826", "0874"},
    "c_shape": {"0730"},
}
CORRUGATED_ONLY = {"0443", "0485", "0818", "0825", "0830"}


class Families(unittest.TestCase):
    def test_the_carton_tab_is_exactly_the_families_above(self):
        tab = {d["code"]: designs.carton_family(d) for d in tab_designs("carton")}
        self.assertEqual(set(tab.values()), set(FAMILIES))
        self.assertEqual({k: {c for c, f in tab.items() if f == k} for k in FAMILIES}, FAMILIES)

    def test_every_family_has_a_design_and_a_hero_in_it(self):
        self.assertEqual(list(designs.CARTON_FAMILIES), list(FAMILIES))
        for k, f in designs.CARTON_FAMILIES.items():
            self.assertTrue(designs.in_carton_family(k), k)
            self.assertIn(f["hero"], FAMILIES[k], k)

    def test_no_design_is_in_two_families(self):
        seen = [d["code"] for k in designs.CARTON_FAMILIES for d in designs.in_carton_family(k)]
        self.assertEqual(len(seen), len(set(seen)))

    def test_corrugated_only_designs_are_off_the_carton_tab_but_still_corrugated(self):
        on_tab = {d["code"] for d in tab_designs("carton")}
        on_corrugated = {d["code"] for d in tab_designs("corrugated")}
        for c in CORRUGATED_ONLY | {"0509", "WINDOW"}:
            self.assertNotIn(c, on_tab, c)
            self.assertIsNone(designs.carton_family(designs.get(c)), c)
        for c in CORRUGATED_ONLY | {"0509"}:
            self.assertIn(c, on_corrugated, c)

    def test_catalog_hands_the_maker_page_the_new_groups(self):
        cat = catalog.payload()
        self.assertEqual([f["key"] for f in cat["carton_families"]], list(FAMILIES))
        by = {d["code"]: d for d in cat["designs"]}
        self.assertEqual(by["0730"]["carton_family"], "c_shape")
        self.assertTrue(by["0830"]["carton_hidden"])
        self.assertNotIn("carton_family", by["0830"])


RUNNER = """
import json, sys
sys.path.insert(0, ".")
import catalog, pricing
print(json.dumps({n: pricing.maker_designs(rc) for n, rc in catalog.DEMO_MAKERS}))
"""


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-regroup code not found")
class ZeroChange(unittest.TestCase):
    def snap(self, code, payload=None):
        r = subprocess.run([sys.executable, "-c", code], input=json.dumps(payload) if payload is not None else None,
                           capture_output=True, text=True, cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=1200)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        return json.loads(r.stdout)

    def test_every_factory_makes_the_same_designs(self):
        now = {n: [c for c in pricing.maker_designs(rc) if c not in ("R-HINGE", "R-DOOR")]     # the rigid styles added after the snapshot
               for n, rc in catalog.DEMO_MAKERS}
        self.assertEqual(now, self.snap(RUNNER))

    def test_every_price_is_unchanged_including_hidden_designs(self):
        cards = [rc for _m, rc in catalog.DEMO_MAKERS] + [rc for _n, rc in saved_cards()]
        extra = [{**RSC, "design": c} for c in sorted(CORRUGATED_ONLY | {"0509", "WINDOW", "0730", "MITHAI", "0422"})]
        js = [(sp, rc) for rc in cards for sp in reference_specs() + [RSC, MAILER] + extra]
        before = self.snap(SNAP_RUNNER, [[sp, rc] for sp, rc in js])
        made = 0
        for (sp, rc), old in zip(js, before):
            with self.subTest(spec=sp.get("design"), maker=rc["profile"].get("name")):
                self.assertEqual(essentials(pricing.quote(sp, rc)), essentials(old))
            made += bool(old.get("can_make"))
        self.assertGreater(made, 500)


if __name__ == "__main__":
    unittest.main()
