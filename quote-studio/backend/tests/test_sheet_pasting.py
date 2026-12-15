"""Sheet pasting (12 Dec 2026, research/sheet-pasting/RESEARCH.md, founder: pasting rate blank by default):
capability.board_make (auto | single_facer), making.sheet_pasting_per_m2 per pasted layer, materials.pasting_waste_pct,
making.paster_sheets_hr (lead time only); litho-lam: making.pasting_unit (m2 | sheet), making.litholam_setup,
making.litholam_setup_sheets, capability.litholam_make (machine | hand, lead time only).
Zero change against quote-studio-snapshots/2026-12-12-before-sheet-pasting/ for every default, and for a single-facer
card with the rate blank (price; the paster pass adds machine hours only).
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
SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-12-before-sheet-pasting" / "backend"
MAKERS = dict(catalog.DEMO_MAKERS)
INFO = {e["key"]: e for e in json.loads((ROOT / "web" / "maker" / "field_info.json").read_text())}
REELS = with_(MAKERS["MK-NANDI"], **{"board_source": "reels"})
LITHO = {"design": "0427", "inner_dims": [250, 180, 80], "quantity": 1000, "print_method": "offset", "print_colours": 4,
         "material": "carton", "backing": "flute"}  # 16 Dec (LITHOLAM_OFF_MATRIX): litho-lam is a mono carton on flute (corrugated offset prints on board)


def run_snapshot(payload):
    r = subprocess.run([sys.executable, "-c", SNAP_RUNNER], input=json.dumps(payload), capture_output=True, text=True,
                       cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=1200)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def split(q, key):
    return next((r["per_box"] for r in q["selected"]["cost_split"] if r["key"] == key), 0)


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-sheet-pasting code not found")
class ZeroPriceChange(unittest.TestCase):
    def test_defaults_price_as_before(self):
        cards = [rc for _m, rc in catalog.DEMO_MAKERS] + [rc for _n, rc in saved_cards()] + [REELS]
        js = [(sp, rc) for rc in cards for sp in reference_specs() + [RSC, MAILER, {**RSC, "ply": 5}, LITHO]]
        before = run_snapshot([[sp, rc] for sp, rc in js])
        for (sp, rc), old in zip(js, before):
            with self.subTest(spec=sp, maker=rc["profile"].get("name")):
                self.assertEqual(essentials(pricing.quote(sp, rc)), essentials(old))

    def test_single_facer_with_blank_rate_keeps_the_price(self):
        sf = with_(REELS, **{"capability.board_make": "single_facer"})
        sps = [RSC, {**RSC, "ply": 5}, MAILER, LITHO]
        before = run_snapshot([[sp, REELS] for sp in sps])
        for sp, old in zip(sps, before):
            new = pricing.quote(sp, sf)
            self.assertEqual(new["can_make"], old["can_make"], sp)
            self.assertEqual([b["per_box"] for b in new.get("breaks") or []], [b["per_box"] for b in old.get("breaks") or []], sp)


class Engine(unittest.TestCase):
    def test_layers_waste_and_split(self):
        sf = with_(REELS, **{"capability.board_make": "single_facer", "making.sheet_pasting_per_m2": 1})
        q3, q5 = pricing.quote(RSC, sf), pricing.quote({**RSC, "ply": 5}, sf)
        self.assertGreater(split(q3, "sheet_pasting"), 0)
        a3 = q3["selected"]["layout"]["sheet_m2"] if "layout" in q3["selected"] else None
        self.assertAlmostEqual(split(q5, "sheet_pasting") / split(q3, "sheet_pasting"), 2, delta=0.35)   # 2 layers vs 1
        ops = {r["op"]: r for r in q3["selected"]["routing"]}
        self.assertEqual(ops["Paste board"]["machine"], "paster")
        w = pricing.quote(RSC, with_(sf, **{"materials.pasting_waste_pct": 3}))
        self.assertGreater(split(w, "paper"), split(q3, "paper"))
        self.assertIsNone(a3)

    def test_litholam_pastes_one_fewer_layer(self):
        sf = with_(MAKERS["MK-KAVERI"], **{"board_source": "reels", "capability.board_make": "single_facer"})
        s = pricing.norm_spec(LITHO, pricing.full_rate_card(sf))
        self.assertEqual(pricing.paste_lines(s, pricing.full_rate_card(sf)), 0)
        self.assertEqual(pricing.paste_lines({**s, "ply": 5}, pricing.full_rate_card(sf)), 1)

    def test_speed_is_lead_time_only(self):
        sf = with_(REELS, **{"capability.board_make": "single_facer", "making.sheet_pasting_per_m2": 1})
        slow = with_(sf, **{"making.paster_sheets_hr": 200})
        a, b = pricing.quote(RSC, sf)["selected"], pricing.quote(RSC, slow)["selected"]
        self.assertEqual(a["per_box"], b["per_box"])
        self.assertGreater(b["machine_hours"], a["machine_hours"])

    def test_litholam_basis_setup_sheets_and_hand(self):
        k = MAKERS["MK-KAVERI"]
        base = pricing.quote(LITHO, k)["selected"]
        per_sheet = pricing.quote(LITHO, with_(k, **{"making.pasting_unit": "sheet", "making.pasting_per_m2": 2}))["selected"]
        self.assertNotEqual(split({"selected": per_sheet}, "pasting"), split({"selected": base}, "pasting"))
        su = pricing.quote(LITHO, with_(k, **{"making.litholam_setup": 1000}))["selected"]
        self.assertAlmostEqual(split({"selected": su}, "pasting") - split({"selected": base}, "pasting"), 1.0, delta=0.02)
        ss = pricing.quote(LITHO, with_(k, **{"making.litholam_setup_sheets": 30}))["selected"]
        self.assertGreater(ss["sheets"], base["sheets"])
        hand = pricing.quote(LITHO, with_(k, **{"capability.litholam_make": "hand"}))["selected"]
        self.assertEqual(hand["per_box"], base["per_box"])
        self.assertGreater(hand["machine_hours"], base["machine_hours"])

    def test_bought_sheets_unaffected(self):
        fold = MAKERS["MK-FOLDWELL"]
        sf = with_(fold, **{"capability.board_make": "single_facer", "making.sheet_pasting_per_m2": 2})
        self.assertEqual(essentials(pricing.quote(RSC, sf)), essentials(pricing.quote(RSC, fold)))

    def test_validation(self):
        bad = pricing.validate_rate_card({"capability": {"board_make": "x", "litholam_make": "y"},
                                          "making": {"pasting_unit": "z", "sheet_pasting_per_m2": -1, "paster_sheets_hr": 0},
                                          "materials": {"pasting_waste_pct": -2}})
        for k in ("capability.board_make", "capability.litholam_make", "making.pasting_unit", "making.sheet_pasting_per_m2",
                  "making.paster_sheets_hr", "materials.pasting_waste_pct"):
            self.assertIn(k, bad)


class Form(unittest.TestCase):
    def test_rows_gates_and_info(self):
        rows = {f[0]: f for s in catalog.RATE_SECTIONS for f in s["fields"]}
        self.assertNotIn("capability.board_make", rows)                 # (13 Dec: "How you make board" is no longer asked; a card that holds single_facer keeps it)
        self.assertIn("making.sheet_pasting_per_m2", catalog.ESSENTIALS)
        self.assertNotIn("making.sheet_pasting_per_m2", catalog.visible_fields(REELS, "quote"))
        sf = with_(REELS, **{"capability.board_make": "single_facer"})
        for k in ("making.sheet_pasting_per_m2", "materials.pasting_waste_pct", "making.paster_sheets_hr"):
            self.assertIn(k, catalog.visible_fields(sf, "quote"))
        for k in ("capability.board_make", "making.sheet_pasting_per_m2", "materials.pasting_waste_pct", "making.paster_sheets_hr",
                  "making.pasting_unit", "making.litholam_setup", "making.litholam_setup_sheets", "capability.litholam_make"):
            self.assertLessEqual(len(INFO[k]["text"].split()), 35, k)


if __name__ == "__main__":
    unittest.main()
