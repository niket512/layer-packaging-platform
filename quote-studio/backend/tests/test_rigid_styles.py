"""Rigid hinged-lid (R-HINGE) and double-door (R-DOOR) boxes (BUILD_PLAN_2026-12-13 phase 4). The six older rigid designs
must price exactly as before (checked against quote-studio-snapshots/2026-12-13-before-rigid-styles/); the new two sit where
a rigid maker would put them. Run from quote-studio/backend."""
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
import server  # noqa: E402
from dielines import rigid  # noqa: E402
from test_fixes import saved_cards  # noqa: E402
from test_material_layer import SNAP_RUNNER, essentials  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-13-before-rigid-styles" / "backend"
OLD = ["R-LID", "R-LIDF", "R-BOOK", "R-DRAW", "R-NECK", "R-FOLD"]
MAKERS = dict(catalog.DEMO_MAKERS)


def spec(code, **kw):
    return {"design": code, "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art",
            "print_method": "offset", "print_colours": 4, "finish": "matte_lam", "quantity": 1000, **kw}


def per_box(name, code, **kw):
    q = pricing.quote(spec(code, **kw), pricing.full_rate_card(MAKERS[name]))
    assert q["can_make"], q["cannot"]
    return q["selected"]["per_box"]


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-hinge code not found")
class ZeroPriceChange(unittest.TestCase):
    def test_the_six_older_rigid_designs_price_as_before(self):
        cards = [rc for n, rc in catalog.DEMO_MAKERS if n in ("MK-KAVERI", "MK-IVORY")] + [rc for _n, rc in saved_cards()]
        js = []
        for rc in cards:
            for c in OLD:
                for extra in ({}, {"closure": "ribbon"}, {"quantity": 300}, {"greyboard_mm": 3.0, "wrap": "kraft"}, {"inner_dims": [300, 220, 100]}):
                    js.append((spec(c, **extra), rc))
        r = subprocess.run([sys.executable, "-c", SNAP_RUNNER], input=json.dumps([[sp, rc] for sp, rc in js]), capture_output=True,
                           text=True, cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=1200)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        before, made = json.loads(r.stdout), 0
        for (sp, rc), old in zip(js, before):
            with self.subTest(spec=sp["design"], maker=rc["profile"].get("name")):
                self.assertEqual(essentials(pricing.quote(sp, rc)), essentials(old))
            made += bool(old.get("can_make"))
        self.assertGreater(made, 20)


class Prices(unittest.TestCase):
    def test_hinge_sits_between_the_full_lid_box_and_the_book_box(self):
        for n in ("MK-KAVERI", "MK-IVORY"):
            self.assertTrue(per_box(n, "R-LIDF") < per_box(n, "R-HINGE") < per_box(n, "R-BOOK"), n)

    def test_double_door_costs_more_than_the_book_box(self):
        for n in ("MK-KAVERI", "MK-IVORY"):
            self.assertGreater(per_box(n, "R-DOOR"), per_box(n, "R-BOOK"), n)
            self.assertGreater(per_box(n, "R-DOOR", closure="magnet"), per_box(n, "R-DOOR", closure="ribbon"), n)   # 2 pairs vs a ribbon

    def test_report_the_new_prices(self):
        prices = {n: {c: per_box(n, c) for c in ("R-HINGE", "R-DOOR")} for n in ("MK-KAVERI", "MK-IVORY")}
        self.assertEqual(set(prices), {"MK-KAVERI", "MK-IVORY"})   # printed in the build log

    def test_magnets_only_where_there_is_a_flap_or_doors(self):
        rc = pricing.full_rate_card(MAKERS["MK-KAVERI"])
        for code, want in (("R-DOOR", "magnet"), ("R-HINGE", "none"), ("R-BOOK", "magnet"), ("R-LIDF", "none")):
            self.assertEqual(pricing.norm_spec(spec(code), rc)["closure"], want, code)
        self.assertEqual(pricing.norm_spec(spec("R-HINGE", closure="magnet"), rc)["closure"], "none")


class Geometry(unittest.TestCase):
    def test_hinge_is_the_full_lid_box_plus_a_strip(self):
        h, f = (rigid.rigid_geometry(c, [200, 150, 75], 2.0) for c in ("R-HINGE", "R-LIDF"))
        self.assertEqual([p["name"] for p in h["parts"]], ["Base", "Lid", "Hinge strip"])
        self.assertEqual(h["totals"]["greyboard_m2"], f["totals"]["greyboard_m2"])
        self.assertEqual(h["totals"]["board_pieces"], f["totals"]["board_pieces"])
        # 17 Dec (AUDIT_FIX R9): the strip is plain paper (the liner line), not a wrap: never printed, laminated or die-cut
        self.assertEqual(h["totals"]["wrap_m2"], f["totals"]["wrap_m2"])
        self.assertGreater(h["totals"]["liner_m2"], f["totals"]["liner_m2"])
        self.assertEqual(h["totals"]["magnet_pairs"], 0)

    def test_door_has_two_door_boards_and_a_magnet_pair_on_each(self):
        d = rigid.rigid_geometry("R-DOOR", [200, 150, 75], 2.0, closure="magnet")
        b = rigid.rigid_geometry("R-BOOK", [200, 150, 75], 2.0, closure="magnet")
        door = [p for p in d["parts"] if p["name"] == "Cover door"][0]
        spine = [p for p in d["parts"] if p["name"] == "Cover spine"][0]
        back = [p for p in d["parts"] if p["name"] == "Cover back"][0]
        self.assertEqual((door["count"], spine["count"]), (2, 2))       # 17 Dec (AUDIT_FIX R11): a spine each end, the doors meet in the middle
        self.assertEqual(door["board_mm"][0] * 2 + rigid.DOOR_MEET, back["board_mm"][0])
        self.assertEqual((d["totals"]["magnet_pairs"], b["totals"]["magnet_pairs"]), (2, 1))
        self.assertEqual(d["totals"]["board_pieces"], b["totals"]["board_pieces"] + 2)
        ribbon = rigid.rigid_geometry("R-DOOR", [200, 150, 75], 2.0, closure="ribbon")
        self.assertEqual(ribbon["totals"]["magnet_pairs"], 0)

    def test_dielines_are_drawn_and_serialise(self):
        for c in ("R-HINGE", "R-DOOR"):
            r = rigid.rigid_geometry(c, [200, 150, 75], 2.0, closure="magnet" if c == "R-DOOR" else None)
            json.dumps(r)
            self.assertGreater(len(r["dielines"]["wrap"]["segments"]), 8)
            self.assertGreater(len(r["dielines"]["board"]["segments"]), 8)


class Wiring(unittest.TestCase):
    def test_families_designs_and_twins(self):
        self.assertEqual(designs.get("R-HINGE")["family"], "rigid_hinge")
        self.assertEqual(designs.get("R-DOOR")["family"], "rigid_door")
        self.assertEqual(set(server.FOLDED_OF), set(pricing.RIGID_DESIGNS))
        self.assertEqual({c for c in pricing.RIGID_DESIGNS if designs.family_holds("rigid", designs.get(c))}, set(pricing.RIGID_DESIGNS))
        for c in ("R-HINGE", "R-DOOR"):
            self.assertEqual(designs.materials_of(designs.get(c)), ["rigid"])
            self.assertEqual(designs.get(c)["art_recipe"], {"r": "rigid", "kind": c[2:].lower()})

    def test_the_two_demo_factories_make_them_and_the_version_moved(self):
        self.assertGreaterEqual(catalog.DEMO_VERSION, 9)
        for n in ("MK-KAVERI", "MK-IVORY"):
            rc = pricing.full_rate_card(MAKERS[n])
            self.assertTrue({"R-HINGE", "R-DOOR"} <= set(pricing.rigid_designs(rc)))
            mins = rc["rigid"]["hand"]["minutes"]
            self.assertEqual((mins["R-HINGE"], mins["R-DOOR"]), (15, 28))

    def test_a_factory_that_does_not_tick_them_does_not_make_them(self):
        rc = copy.deepcopy(MAKERS["MK-KAVERI"])
        rc["capability"]["designs_by_material"]["rigid"] = OLD
        q = pricing.quote(spec("R-DOOR"), pricing.full_rate_card(rc))
        self.assertFalse(q["can_make"])
        self.assertTrue(any("rigid design" in c for c in q["cannot"]), q["cannot"])


if __name__ == "__main__":
    unittest.main()
