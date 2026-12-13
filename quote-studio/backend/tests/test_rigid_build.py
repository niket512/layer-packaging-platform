"""Rigid build (12 Dec 2026, research/factory-feedback/RIGID_BUILD.md): rigid families, R-FOLD, kappa, speciality wraps,
inside lining, handles, labour minutes, rejects, glue, rigid margin, foil by area; blank fields keep today's math."""
import copy
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

import catalog  # noqa: E402
import designs  # noqa: E402
import pricing  # noqa: E402

MK = dict(catalog.DEMO_MAKERS)
BASE = {"material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art", "print_method": "offset",
        "print_colours": 4, "finish": "matte_lam", "quantity": 1000}


def pb(rc, **o):
    r = pricing.quote({**BASE, "design": "R-LID", **o}, rc)
    return r["selected"]["per_box"] if r["can_make"] else None


def bare(rc):
    """The demo card with every new rigid field blank: the pre-build math."""
    rc = copy.deepcopy(rc)
    r = rc["rigid"]
    for k in ("margin_pct", "reject_pct", "glue_per_m2", "kappa", "inside"):
        r.pop(k, None)
    r["hand"].pop("labour_day_inr", None)
    r["hand"].pop("minutes", None)
    return rc


class Families(unittest.TestCase):
    def test_one_family_per_style_and_fold(self):
        fams = {c: designs.get(c)["family"] for c in pricing.RIGID_DESIGNS}
        self.assertEqual(fams, {"R-LID": "rigid_lid", "R-LIDF": "rigid_lid", "R-BOOK": "rigid_book",
                                "R-DRAW": "rigid_drawer", "R-NECK": "rigid_neck", "R-FOLD": "rigid_fold",
                                "R-HINGE": "rigid_hinge", "R-DOOR": "rigid_door"})
        self.assertEqual(len(designs.in_family("rigid")), 8)          # the umbrella
        self.assertTrue(designs.family_holds("rigid", designs.get("R-FOLD")))
        self.assertNotIn("rigid", designs.materials_of(designs.get("PILLOW")))   # R8: a pillow box is never rigid

    def test_fold_has_two_magnet_pairs_and_costs_more_than_book(self):
        g = pricing.rigid_geometry_for(pricing.norm_spec({**BASE, "design": "R-FOLD"}, pricing.full_rate_card(MK["MK-KAVERI"])))
        self.assertEqual(g["totals"]["magnet_pairs"], 2)
        self.assertGreater(pb(MK["MK-KAVERI"], design="R-FOLD"), pb(MK["MK-KAVERI"], design="R-BOOK"))


class Variables(unittest.TestCase):
    def test_blank_fields_price_as_before(self):
        """The recalibration lives only in the new fields: blank them and the old numbers return."""
        self.assertAlmostEqual(pb(bare(MK["MK-IVORY"])), 40.44, places=2)
        self.assertAlmostEqual(pb(bare(MK["MK-KAVERI"]), design="R-DRAW", inner_dims=[200, 150, 60], closure="ribbon"),
                               46.49, places=2)

    def test_recalibrated_drawer_in_trade_band(self):
        r = pricing.quote({**BASE, "design": "R-DRAW", "inner_dims": [200, 150, 60], "closure": "ribbon"}, MK["MK-KAVERI"])
        self.assertTrue(62 <= r["selected"]["per_box"] <= 110)
        self.assertIn("rejection", {x["key"] for x in r["selected"]["cost_split"]})

    def test_new_options_move_the_price(self):
        k = MK["MK-KAVERI"]
        base = pb(k)
        self.assertGreater(pb(k, board_kind="kappa"), base)
        self.assertGreater(pb(k, inside_wrap="paper"), base)
        self.assertGreater(pb(k, inside_wrap="gold"), pb(k, inside_wrap="paper"))
        self.assertGreater(pb(k, closure="handles"), base)
        plain = dict(print_method="none", finish="none")
        self.assertGreater(pb(k, wrap="leather", **plain), pb(k, wrap="texture", **plain))
        self.assertIsNotNone(pb(k, wrap="speciality", **plain))
        self.assertIsNone(pb(bare(MK["MK-KAVERI"]), board_kind="kappa"))            # no kappa rates: cannot

    def test_per_sheet_wrap_rate(self):
        self.assertAlmostEqual(pricing.wrap_m2_rate({"unit": "sheet", "rate": 70, "sheet_in": [20, 30]}), 180.84, places=1)

    def test_foil_by_area(self):
        k = copy.deepcopy(MK["MK-KAVERI"])
        k["finishing"] = {**k.get("finishing", {}), "foil_per_sq_in": 0.5}
        self.assertGreater(pb(k, extras=["foil"], foil_sq_in=30), pb(k, extras=["foil"]))

    def test_validation(self):
        self.assertEqual(pricing.validate_rate_card(MK["MK-KAVERI"]), [])
        bad = copy.deepcopy(MK["MK-KAVERI"])
        bad["rigid"]["wraps"]["speciality"]["sheet_in"] = [0, 30]
        self.assertIn("rigid.wraps.speciality", pricing.validate_rate_card(bad))
