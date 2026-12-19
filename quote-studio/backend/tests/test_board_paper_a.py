"""Corrugated board and paper, Agent A (12 Dec 2026, research/factory-feedback/CORRUGATED_A_BUILD.md):
C4 BF list saved whole (merge trap fixed; new cards 16/18/20/22/24, Extra heavy at 24 BF), C3 white-top by BF and
duplex's own ₹/kg, C2 white inside, C5 BS per grade and ply. Zero price change is proved against
quote-studio-snapshots/2026-12-12-before-corrugated-A/.
Run from quote-studio/backend:  QS_QUIET=1 python3 -m unittest discover -s tests -q"""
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
from test_fixes import RSC, MAILER, saved_cards, with_  # noqa: E402
from test_material_layer import SNAP_RUNNER, essentials, reference_specs  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-12-before-corrugated-A" / "backend"
MAKERS = dict(catalog.DEMO_MAKERS)
INFO = {e["key"]: e for e in json.loads((ROOT / "web" / "maker" / "field_info.json").read_text())}


def run_snapshot(payload):
    r = subprocess.run([sys.executable, "-c", SNAP_RUNNER], input=json.dumps(payload), capture_output=True, text=True,
                       cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=1200)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def reels(rc):
    return with_(rc, **{"board_source": "reels"})


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-corrugated-A code not found")
class ZeroPriceChange(unittest.TestCase):
    def test_every_card_and_brief_prices_as_before(self):
        cards = [rc for _m, rc in catalog.DEMO_MAKERS] + [rc for _n, rc in saved_cards()]
        js = []
        for rc in cards:
            for sp in reference_specs() + [RSC, MAILER, {**RSC, "ply": 5}, {**RSC, "board_colour": "white"}]:
                js.append((sp, rc))
                js.append(({**sp, "inside_colour": "white"}, rc))         # not offered = brown inside, today's price
        before = run_snapshot([[sp if "inside_colour" not in sp else {k: v for k, v in sp.items() if k != "inside_colour"}, rc]
                               for sp, rc in js])
        made = 0
        for (sp, rc), old in zip(js, before):
            with self.subTest(spec=sp, maker=rc["profile"].get("name")):
                self.assertEqual(essentials(pricing.quote(sp, rc)), essentials(old))
                if sp is js[0][0]:
                    pass
            made += bool(old.get("can_make"))
        self.assertGreater(made, 500)

    def test_form_round_trip_keeps_prices(self):
        """A card saved back from the workspace (BF list written out whole) prices exactly as before."""
        for _m, rc in catalog.DEMO_MAKERS:
            form = pricing.card_for_form(rc)
            self.assertTrue(form["materials"]["paper_bf_whole"])
            for sp in (RSC, MAILER, {**RSC, "ply": 5, "flute": "BC", "strength": "extra_heavy"}):
                self.assertEqual(essentials(pricing.quote(sp, form)), essentials(pricing.quote(sp, rc)))


class BfList(unittest.TestCase):
    def test_old_card_merges_new_card_replaces(self):
        old = pricing.full_rate_card({"materials": {"paper_bf": {"18": 40}}})
        self.assertEqual(old["materials"]["paper_bf"], {"16": 36, "18": 40, "20": 41, "22": 44, "25": 48})
        whole = pricing.full_rate_card({"materials": {"paper_bf": {"18": 40, "24": 47}, "paper_bf_whole": True}})
        self.assertEqual(whole["materials"]["paper_bf"], {"18": 40, "24": 47})
        self.assertEqual(pricing.validate_rate_card({"materials": {"paper_bf": {"18": 40, "24": 47}, "paper_bf_whole": True}}), [])
        self.assertIn("materials.paper_bf.50", pricing.validate_rate_card({"materials": {"paper_bf": {"50": 40}, "paper_bf_whole": True}}))

    def test_new_card_defaults(self):
        d = pricing.new_card_papers({})
        self.assertEqual(d["materials"]["paper_bf"], {b: None for b in ("14", "16", "18", "20", "22", "24", "26", "28", "30", "35")})   # 20 Dec: 14 to 35; N3: the BF rows, prices left for the factory
        eh = pricing.full_rate_card(d)["materials"]["grades"]["extra_heavy"]
        # 19 Dec (BOARD_FROM_STOCK B9): the new card's typed Extra heavy 24 BF is not read: the strength keeps its default 25 BF
        # (the new card's BF rows have no prices yet, so 25 stays listed)
        self.assertEqual((eh["top_bf"], eh["inner_bf"]), (25, 25))
        self.assertEqual(pricing.full_rate_card({})["materials"]["grades"]["extra_heavy"]["top_bf"], 25)   # old cards
        mine = pricing.new_card_papers({"materials": {"paper_bf": {"18": 39}}})
        self.assertEqual(mine["materials"]["paper_bf"], {"18": 39})

    def test_unlisted_bf_note(self):
        rc = reels(with_(MAKERS["MK-NANDI"], **{"materials.paper_bf": {"16": 36, "18": 38, "20": 41, "22": 44, "24": 47},
                                                 "materials.paper_bf_whole": True}))
        full = pricing.full_rate_card(rc)
        b = pricing.board_build(pricing.norm_spec({**RSC, "strength": "extra_heavy"}, full), full)
        # 19 Dec (BOARD_FROM_STOCK B4): the default papers' BFs are snapped to the card's listed BFs up front, so Extra heavy runs 24 BF, no note
        self.assertEqual(b["layers"][0]["bf"], 24)
        self.assertNotIn("25 BF priced at your 24 BF rate", b.get("bf_notes", []))


class WhiteTopDuplex(unittest.TestCase):
    def setUp(self):
        self.rc = reels(MAKERS["MK-NANDI"])

    def top(self, rc, **sp):
        full = pricing.full_rate_card(rc)
        return pricing.board_build(pricing.norm_spec({**RSC, **sp}, full), full)["layers"][0]["per_kg"]

    def test_white_top_by_bf(self):
        flat = self.top(self.rc, board_colour="white")
        self.assertEqual(self.top(with_(self.rc, **{"materials.white_top_by_bf": {"99": 70}}), board_colour="white"), flat)
        bf = pricing.full_rate_card(self.rc)["materials"]["grades"]["standard"]["top_bf"]
        self.assertEqual(self.top(with_(self.rc, **{"materials.white_top_by_bf": {str(bf): 61}}), board_colour="white"), 61)

    def test_duplex_own_rate(self):
        # 19 Dec (BOARD_FROM_STOCK B9): the duplex outside comes from outside_face in the spec, not a grade's top_paper
        rc = with_(self.rc, **{"capability.outside_faces": ["kraft", "duplex_grey", "duplex_white"]})
        grey, white = {"outside_face": "duplex_grey"}, {"outside_face": "duplex_white"}
        self.assertEqual(self.top(rc, **grey), 0)                                # 16 Dec (C4): blank = no price, never the hidden top sheet's
        full = pricing.full_rate_card(rc)
        self.assertIn("No price for duplex paper", pricing.quote({**RSC, **grey}, full)["cannot"])
        self.assertEqual(self.top(with_(rc, **{"materials.duplex_per_kg": 41}), **grey), 41)
        wb = with_(rc, **{"materials.duplex_per_kg": 41, "materials.duplex_back": "white", "materials.duplex_white_back_per_kg": 55})
        self.assertEqual(self.top(wb, **white), 55)
        self.assertEqual(self.top(with_(rc, **{"materials.duplex_per_kg": 41, "materials.top_sheet_per_kg": 90}), **grey), 41)


class WhiteInside(unittest.TestCase):
    def setUp(self):
        self.rc = reels(with_(MAKERS["MK-NANDI"], **{"capability.white_inside": True,
                                                     "materials.kraft_shades": ["natural", "golden"],
                                                     "materials.kraft_shade_extra": {"golden": 1.5}}))

    def layers(self, rc, **sp):
        full = pricing.full_rate_card(rc)
        return pricing.board_build(pricing.norm_spec({**RSC, **sp}, full), full)

    def test_inner_liner_priced_as_paper_middles_kraft(self):
        b = self.layers(self.rc, ply=5, flute="BC", inside_colour="white", kraft_shade="golden")
        liners = [l for l in b["layers"] if "takeup" not in l and l["role"] != "Starch"]
        self.assertEqual(liners[-1]["paper"], "white_top")
        self.assertTrue(liners[1]["role"].startswith("Kraft liner"))           # middle stays kraft, no shade
        self.assertNotIn("shade", liners[1])
        self.assertEqual(liners[0].get("shade"), "golden")                    # shade on the top only
        d = self.layers(with_(self.rc, **{"materials.inside_paper": "duplex", "materials.duplex_per_kg": 43}), inside_colour="white")
        self.assertEqual(d["layers"][-2]["per_kg"], 43)

    def test_costs_more_and_only_where_offered(self):
        a = pricing.quote(RSC, self.rc)["selected"]["per_box"]
        b = pricing.quote({**RSC, "inside_colour": "white"}, self.rc)["selected"]["per_box"]
        self.assertGreater(b, a)
        off = reels(MAKERS["MK-NANDI"])
        self.assertNotIn("inside_colour", pricing.norm_spec({**RSC, "inside_colour": "white"}, pricing.full_rate_card(off)))
        sh = with_(self.rc, **{"board_source": "sheets"})
        self.assertGreater(pricing.quote({**RSC, "inside_colour": "white"}, sh)["selected"]["per_box"],
                           pricing.quote(RSC, sh)["selected"]["per_box"])


class BurstStrength(unittest.TestCase):
    def test_estimate_label_and_lead_pick(self):
        rc = pricing.full_rate_card(reels(MAKERS["MK-NANDI"]))
        g = rc["materials"]["grades"]["medium"]
        est = pricing.grade_bs_est(g, 3)
        self.assertGreater(est, 5)
        # 19 Dec (BOARD_FROM_STOCK B9): a stated BS is not read (the label carries our estimate, 8.5 for Medium)
        rc2 = pricing.full_rate_card(with_(reels(MAKERS["MK-NANDI"]), **{"materials.grades.medium.bs": {"3": 8}}))
        self.assertTrue(pricing.grade_label(rc2, "medium", 3).startswith("BS 8.5 kg/cm² · "))
        self.assertEqual(pricing.grade_label(rc, "medium", 3), pricing.grade_label(rc, "medium"))
        pick = pricing.grade_for_bs(rc, est, 3)
        self.assertIsNotNone(pick)
        s = pricing.norm_spec({**RSC, "bs": 999}, rc)
        self.assertEqual(s["strength"], "standard")                           # nothing reaches it: unchanged

    def test_metrics_use_factory_bs_and_warning(self):
        rc = with_(reels(MAKERS["MK-NANDI"]), **{"materials.grades.standard.bs": {"3": 40}})
        # 19 Dec (BOARD_FROM_STOCK B9): a stated BS is not read: no warning, no validation, the burst is our estimate
        self.assertFalse(pricing.bs_warnings(rc))
        full = pricing.full_rate_card(rc)
        b = pricing.board_build(pricing.norm_spec(RSC, full), full)
        self.assertEqual(pricing.board_metrics(b, {"outer_mm": [300, 200, 150]}, 1)["burst"], 6.5)
        self.assertEqual([p for p in pricing.validate_rate_card(with_(rc, **{"materials.grades.standard.bs": {"3": -1}})) if "grades" in p], [])

    def test_suggest(self):
        sug = pricing.suggest_papers(reels(MAKERS["MK-NANDI"]), 8, 3)
        self.assertTrue(sug)
        self.assertTrue(all(x["est"] >= 8 for x in sug))
        self.assertEqual(sug, sorted(sug, key=lambda x: (x["inr_m2"], x["est"])))


class Form(unittest.TestCase):
    def test_rows_and_info(self):
        rows = {f[0]: f for s in catalog.RATE_SECTIONS for f in s["fields"]}
        for k in ("materials.white_top_by_bf", "materials.duplex_per_kg", "materials.duplex_back",
                  "materials.duplex_white_back_per_kg", "capability.white_inside", "materials.inside_paper"):
            self.assertIn(k, rows)
            self.assertLessEqual(len(INFO[k]["text"].split()), 35, k)
        self.assertIn("materials.grades.*.bs", INFO)
        vis = catalog.visible_fields(reels(MAKERS["MK-NANDI"]), "quote")
        self.assertNotIn("materials.inside_paper", vis)
        self.assertIn("materials.inside_paper",
                      catalog.visible_fields(with_(reels(MAKERS["MK-NANDI"]), **{"capability.white_inside": True}), "quote"))


if __name__ == "__main__":
    unittest.main()
