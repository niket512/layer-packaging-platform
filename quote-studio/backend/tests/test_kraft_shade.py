"""Kraft shade (12 Dec 2026, research/kraft-shade/RESEARCH.md): materials.kraft_shades (natural always, golden when
ticked) and materials.kraft_shade_extra (₹/kg over natural on the visible kraft liners: top and inner; middle liners and
flute stay natural; never white-top, duplex or the litho-lam top sheet). Brief field kraft_shade (natural | golden).
The first class proves zero price change against quote-studio-snapshots/2026-12-12-before-kraft-shade/: every demo
card and saved variant x every reference brief, also with an explicit natural shade and with golden on a card that
doesn't stock it.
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
import lead_parse as LP  # noqa: E402
import pricing  # noqa: E402
import spec  # noqa: E402
from test_fixes import RSC, MAILER, saved_cards, with_  # noqa: E402
from test_material_layer import SNAP_RUNNER, essentials, reference_specs  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-12-before-kraft-shade" / "backend"
MAKERS = dict(catalog.DEMO_MAKERS)
INFO = {e["key"]: e for e in json.loads((ROOT / "web" / "maker" / "field_info.json").read_text())}
GOLD = {"materials.kraft_shades": ["natural", "golden"], "materials.kraft_shade_extra": {"golden": 1.5}}


def run_snapshot(payload):
    r = subprocess.run([sys.executable, "-c", SNAP_RUNNER], input=json.dumps(payload), capture_output=True, text=True,
                       cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=1200)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def jobs():
    cards = [rc for _m, rc in catalog.DEMO_MAKERS] + [rc for _n, rc in saved_cards()]
    out = []
    for rc in cards:
        for sp in reference_specs() + [RSC, MAILER, {**RSC, "ply": 5}, {**RSC, "ply": 7}]:
            out.append((sp, rc, sp))
            out.append(({**sp, "kraft_shade": "natural"}, rc, sp))       # natural = today's price
            out.append(({**sp, "kraft_shade": "golden"}, rc, sp))        # golden not stocked = natural
    return out


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-kraft-shade code not found")
class ZeroPriceChange(unittest.TestCase):
    def test_every_card_and_brief_prices_as_before(self):
        js = jobs()
        before = run_snapshot([[old_sp, rc] for _sp, rc, old_sp in js])
        made = 0
        for (sp, rc, _o), old in zip(js, before):
            with self.subTest(spec=sp, maker=rc["profile"].get("name")):
                self.assertEqual(essentials(pricing.quote(sp, rc)), essentials(old))
            made += bool(old.get("can_make"))
        self.assertGreater(made, 1000)

    def test_golden_extra_zero_is_no_change(self):
        rc = with_(MAKERS["MK-NANDI"], **{"board_source": "reels", "materials.kraft_shades": ["natural", "golden"]})
        for sp in (RSC, MAILER):
            self.assertEqual(essentials(pricing.quote({**sp, "kraft_shade": "golden"}, rc)),
                             essentials(pricing.quote(sp, rc)))


class Engine(unittest.TestCase):
    def setUp(self):
        self.rc = with_(MAKERS["MK-NANDI"], **{"board_source": "reels", **GOLD})

    def layers(self, sp, rc=None):
        rc = pricing.full_rate_card(rc or self.rc)
        return pricing.board_build(pricing.norm_spec(sp, rc), rc)["layers"]

    def test_extra_on_top_and_inner_liners_only(self):
        nat = self.layers({**RSC, "ply": 5, "flute": "BC"})
        gold = self.layers({**RSC, "ply": 5, "flute": "BC", "kraft_shade": "golden"})
        diff = [round(g["per_kg"] - n["per_kg"], 3) for n, g in zip(nat, gold)]
        liners = [i for i, l in enumerate(nat) if l["role"].startswith("Kraft liner")]
        self.assertEqual([diff[i] for i in liners], [1.5, 0, 1.5])            # top, middle, inner
        self.assertTrue(all(d == 0 for i, d in enumerate(diff) if i not in liners))   # flutes, starch

    def test_stacks_on_light_band_and_chip_price(self):
        # 19 Dec (BOARD_FROM_STOCK B9): the 130 GSM top liner is typed for one job (a custom grade), not in a Quotation grade
        job = {**RSC, "strength": pricing.JOB_GRADE, "custom_grade": {"top": [130, 18], "medium": [120, 18], "inner": [150, 18]}}
        rc = with_(self.rc, **{"materials.paper_gsm_extra": {"lt120": 0, "lt140": 2}})
        top = lambda r, sh: self.layers({**job, "kraft_shade": sh}, pricing.with_job_grade(r, job))[0]["per_kg"]
        self.assertAlmostEqual(top(rc, "golden") - top(rc, "natural"), 1.5)
        chip = with_(rc, **{"materials.papers_stocked": {"kraft": {"18": [130, 120, 150]}, "prices": {"kraft": {"18": {"130": 50}}}}})
        self.assertEqual(top(chip, "natural"), 50)                            # the chip replaces base + band
        self.assertEqual(top(chip, "golden"), 51.5)                           # the shade extra still adds

    def test_saved_premium_does_not_apply_to_unstocked_shade(self):
        rc = with_(self.rc, **{"materials.kraft_shades": ["natural"]})
        self.assertEqual(self.layers({**RSC, "kraft_shade": "golden"}, rc), self.layers(RSC, rc))

    def test_white_litho_and_card_ignore_the_shade(self):
        for sp in ({**RSC, "board_colour": "white"}, {**MAILER, "print_method": "offset", "print_colours": 4}):
            self.assertEqual(essentials(pricing.quote({**sp, "kraft_shade": "golden"}, self.rc)),
                             essentials(pricing.quote(sp, self.rc)))
        self.assertNotIn("kraft_shade", pricing.norm_spec({**RSC, "board_colour": "white", "kraft_shade": "golden"},
                                                          pricing.full_rate_card(self.rc)))

    def test_golden_costs_more_and_bought_sheets_follow(self):
        a = pricing.quote(RSC, self.rc)["selected"]["per_box"]
        b = pricing.quote({**RSC, "kraft_shade": "golden"}, self.rc)["selected"]["per_box"]
        self.assertGreater(b, a)
        self.assertLess(b, a * 1.05)
        sheets = with_(self.rc, **{"board_source": "sheets"})
        s0 = pricing.quote(RSC, sheets)["selected"]["per_box"]
        s1 = pricing.quote({**RSC, "kraft_shade": "golden"}, sheets)["selected"]["per_box"]
        self.assertGreaterEqual(s1, s0)

    def test_validation(self):
        self.assertEqual(pricing.validate_rate_card(self.rc), [])
        bad = pricing.validate_rate_card({"materials": {"kraft_shades": ["pink"], "kraft_shade_extra": {"golden": -1, "pink": 2}}})
        self.assertIn("materials.kraft_shades", bad)
        self.assertIn("materials.kraft_shade_extra.golden", bad)
        self.assertIn("materials.kraft_shade_extra.pink", bad)
        self.assertEqual(pricing.kraft_shades(MAKERS["MK-NANDI"]), ["natural"])
        self.assertEqual(pricing.kraft_shades(self.rc), ["natural", "golden"])


class BriefAndForm(unittest.TestCase):
    def test_brief_field(self):
        self.assertEqual(spec.clean("kraft_shade", "golden"), "golden")
        with self.assertRaises(ValueError):
            spec.clean("kraft_shade", "pink")
        self.assertIn("kraft_shade", spec.pricing_spec({"kraft_shade": "golden"}))

    def test_rate_card_rows_and_info(self):
        rows = {f[0]: f for s in catalog.RATE_SECTIONS for f in s["fields"]}
        self.assertEqual(rows["materials.kraft_shades"][2], "table:kraft_shades")
        self.assertIn("capability.outside_faces~golden", rows["materials.kraft_shade_extra"][4])   # 16 Dec (FACTORY_FIRST F3): golden is chosen in Factory, then priced
        self.assertIn("materials.kraft_shade_extra", catalog.MONTHLY)
        reels = with_(MAKERS["MK-NANDI"], **{"board_source": "reels"})
        vis = catalog.visible_fields(reels, "quote")
        self.assertIn("materials.kraft_shades", vis)
        self.assertNotIn("materials.kraft_shade_extra", vis)                  # 16 Dec (FACTORY_FIRST F3): only with golden offered
        self.assertIn("materials.kraft_shade_extra", catalog.visible_fields(with_(reels, **GOLD), "quote"))
        self.assertNotIn("materials.kraft_shades", catalog.visible_fields(MAKERS["MK-FOLDWELL"], "quote"))  # sheets
        for k in ("materials.kraft_shades", "materials.kraft_shade_extra", "test.kraft_shade"):
            self.assertLessEqual(len(INFO[k]["text"].split()), 35, k)

    def test_lead_words(self):
        for lead, want in (("3 ply golden kraft box 12x10x6 inch 5000 pcs", "golden"), ("3ply GY 12*10*6 1000pc", "golden"),
                           ("5 ply NS box 400x300x250mm 2000", "natural"), ("3 ply brown kraft box 10x8x4 in 1000", "natural"),
                           ("3 ply box, golden sample first, 10x8x4 in 1000", None)):
            self.assertEqual(LP.read(lead)[0].get("kraft_shade"), want, lead)


if __name__ == "__main__":
    unittest.main()
