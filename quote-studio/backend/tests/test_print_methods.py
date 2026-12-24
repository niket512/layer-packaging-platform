"""Print methods (12 Dec 2026, research/print-methods/RESEARCH.md, founder-approved):
the brand Printing row (every method that suits the route and look, ★ from spec.suggest, print_method_by keeps a
tapped method across look changes when it suits), A digital card rate, B white under colour on kraft, C litho-lam
inside print as 1-colour flexo on the inner liner (the one intended price change), D exact brand colour (Pantone),
E lead words. Zero change against quote-studio-snapshots/2026-12-12-before-kraft-shade/ for everything but C.
Run from quote-studio/backend:  QS_QUIET=1 python3 -m unittest discover -s tests -q"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["OPENAI_API_KEY"] = ""

import catalog  # noqa: E402
import db  # noqa: E402
import lead_parse as LP  # noqa: E402
import level_look  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402
import spec  # noqa: E402
from test_fixes import RSC, MAILER, saved_cards, with_  # noqa: E402
from test_kraft_shade import SNAPSHOT, run_snapshot  # noqa: E402
from test_material_layer import essentials, reference_specs  # noqa: E402

MAKERS = dict(catalog.DEMO_MAKERS)
ROOT = Path(__file__).resolve().parents[2]
INFO = {e["key"]: e for e in json.loads((ROOT / "web" / "maker" / "field_info.json").read_text())}
LITHO = {"design": "0427", "inner_dims": [250, 180, 80], "quantity": 1000, "print_method": "offset", "print_colours": 4,
         "finish": "gloss_lam", "quantity_breaks": [1000, 5000], "material": "carton", "backing": "flute"}  # 16 Dec (LITHOLAM_OFF_MATRIX): litho-lam is a mono carton on flute (corrugated offset prints on board)
ALL_PRINT = ["none", "flexo", "offset", "digital", "screen"]


def per_box(sp, rc):
    q = pricing.quote(sp, rc)
    return q["selected"]["per_box"] if q["can_make"] else None


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-change code not found")
class ZeroPriceChange(unittest.TestCase):
    def test_outside_and_non_litho_briefs_price_as_before(self):
        """Every card x every reference brief (and digital, rigid, carton) with no new field set: identical, except
        litho-lam briefs printed inside (C)."""
        cards = [rc for _m, rc in catalog.DEMO_MAKERS] + [rc for _n, rc in saved_cards()]
        extra = [{**RSC, "print_method": "digital", "print_colours": 4}, {**MAILER, "print_method": "flexo", "print_sides": "both"},
                 {**LITHO, "print_sides": "outside"}, {**MAILER, "material": "carton", "backing": "card", "print_method": "digital"}]
        js = [(sp, rc) for rc in cards for sp in reference_specs() + extra]
        before = run_snapshot([[sp, rc] for sp, rc in js])
        checked = 0
        for (sp, rc), old in zip(js, before):
            try:
                if pricing.norm_spec(sp, pricing.full_rate_card(rc)).get("route") == "litholam" and sp.get("print_sides") == "both":
                    continue
            except Exception:
                pass
            with self.subTest(spec=sp, maker=rc["profile"].get("name")):
                self.assertEqual(essentials(pricing.quote(sp, rc)), essentials(old))
            checked += 1
        self.assertGreater(checked, 1000)

    def test_litho_inside_before_and_after(self):
        """C, documented: Kaveri, 0427 mailer 250×180×80, 4-colour offset + gloss lam, 1,000. Outside only ₹37.16 both
        times; inside too was ₹42.12 + ₹11,581 tooling (offset twice), now ₹38.63 + ₹9,000 (1-colour flexo inside)."""
        rc = MAKERS["MK-KAVERI"]
        old = run_snapshot([[{**LITHO, "print_sides": s}, rc] for s in ("outside", "both")])
        out_now, both_now = (pricing.quote({**LITHO, "print_sides": s}, rc) for s in ("outside", "both"))
        self.assertEqual(essentials(out_now), essentials(old[0]))
        self.assertEqual(old[1]["selected"]["per_box"], 42.12)
        self.assertEqual(both_now["selected"]["per_box"], 38.63)
        self.assertEqual(both_now["selected"]["one_time_total"], 9000)
        ops = [r["op"] for r in both_now["selected"]["routing"]]
        self.assertIn("Flexo print inside", ops)


class Engine(unittest.TestCase):
    def test_litho_inside_needs_flexo(self):
        rc = with_(MAKERS["MK-KAVERI"], **{"capability.print_methods": ["none", "offset"]})
        q = pricing.quote({**LITHO, "print_sides": "both"}, rc)
        self.assertFalse(q["can_make"])
        self.assertIn("Inside print on litho-lam needs flexo", q["cannot"])
        self.assertTrue(pricing.quote({**LITHO, "print_sides": "outside"}, rc)["can_make"])

    def test_a_card_digital_rate(self):
        rc = with_(MAKERS["MK-KAVERI"], **{"capability.print_methods": ALL_PRINT})
        card = {**MAILER, "design": "TUCK", "material": "carton", "backing": "card", "print_method": "digital", "print_colours": 4}
        corr = {**RSC, "print_method": "digital", "print_colours": 4}
        a_card, a_corr = per_box(card, rc), per_box(corr, rc)
        rc2 = with_(rc, **{"printing.digital_card_per_m2": 200, "printing.digital_card_setup": 3000})
        self.assertGreater(per_box(card, rc2), a_card)
        self.assertEqual(per_box(corr, rc2), a_corr)                      # corrugated keeps its rate
        same = with_(rc, **{"printing.digital_card_per_m2": rc["printing"]["digital_per_m2"] if "printing" in rc and
                            "digital_per_m2" in rc["printing"] else 55})
        self.assertIsNotNone(per_box(card, same))

    def test_b_white_under_colour_on_kraft_only(self):
        rc = with_(MAKERS["MK-KAVERI"], **{"capability.print_methods": ALL_PRINT})
        kraft = {**RSC, "print_method": "digital", "print_colours": 4}
        white = {**kraft, "board_colour": "white"}
        rc2 = with_(rc, **{"printing.digital_white_per_m2": 20})
        self.assertGreater(per_box(kraft, rc2), per_box(kraft, rc))
        self.assertEqual(per_box(white, rc2), per_box(white, rc))
        flexo = {**RSC, "print_method": "flexo", "print_colours": 1}
        self.assertEqual(per_box(flexo, rc2), per_box(flexo, rc))

    def test_d_pantone(self):
        rc = with_(MAKERS["MK-KAVERI"], **{"capability.print_methods": ALL_PRINT, "capability.max_colours": 4})
        fl = {**RSC, "print_method": "flexo", "print_colours": 1}
        self.assertEqual(pricing.norm_spec({**fl, "pantone": True}, pricing.full_rate_card(rc))["print_colours"], 2)
        self.assertGreater(per_box({**fl, "pantone": True}, rc), per_box(fl, rc))
        off = {**LITHO, "print_sides": "outside"}
        self.assertEqual(pricing.norm_spec({**off, "pantone": True}, pricing.full_rate_card(rc))["print_colours"], 4)  # capped
        dig = {**RSC, "print_method": "digital", "print_colours": 4}
        self.assertEqual(per_box({**dig, "pantone": True}, rc), per_box(dig, rc))
        self.assertNotIn("pantone", pricing.norm_spec({**dig, "pantone": True}, pricing.full_rate_card(rc)))
        self.assertEqual(spec.clean("pantone", "yes"), True)

    def test_validation(self):
        bad = pricing.validate_rate_card({"printing": {"digital_card_per_m2": -1, "digital_white_per_m2": "x"}})
        self.assertIn("printing.digital_card_per_m2", bad)
        self.assertIn("printing.digital_white_per_m2", bad)
        self.assertEqual(pricing.validate_rate_card({"printing": {"digital_card_per_m2": None}}), [])


class Leads(unittest.TestCase):
    def test_e_words(self):
        for lead, method, note in (("3 ply box 10x8x4 in 1000 pcs UV print logo", "digital", "UV print"),
                                   ("mono carton 2000 pcs gravure 4 colour", "offset", "Gravure"),
                                   ("3 ply pre-print 50000 pcs 10x8x4 in", "flexo", "Pre-print"),
                                   ("duplex carton 1000 indigo print", "digital", "Indigo"),
                                   ("3 ply silk screen 1 colour 500 pcs", "screen", None)):
            f, notes, _ = LP.read(lead)
            self.assertEqual(f.get("print_method"), method, lead)
            if note:
                self.assertTrue(any(note in n for n in notes), (lead, notes))
        f, _, _ = LP.read("3 ply box 10x8x4 in 1000 pcs UV print logo")
        self.assertNotEqual(f.get("finish"), "varnish")                      # no longer a coating
        self.assertEqual(LP.read("3 ply box 10x8x4 in 1000 pcs uv coating")[0].get("finish"), "varnish")
        for lead, word in (("box 500 pcs pad printing", "Pad printing"), ("3 ply box letterpress 1000", "Letterpress")):
            f, notes, _ = LP.read(lead)
            self.assertTrue(any(word in n for n in notes), notes)


class PrintingRow(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        db.UPLOADS = Path(d) / "uploads"
        db.init(Path(d) / "t.db")
        for mid, data in catalog.DEMO_MAKERS:
            db.maker_put(mid, data)
        db.maker_put("MK-ALLPRINT", with_(MAKERS["MK-KAVERI"], **{"capability.print_methods": ALL_PRINT,
                                                                  "profile.name": "All print"}))

    def brief(self, maker, **sets):
        b = server.h_brief_create(None, {"maker": maker})
        server.h_brief_config_set((b["id"],), {"set": {"design": "0427", "inner_dims": [250, 180, 80], "quantity": 1000,
                                                       **sets}, "lite": True})
        return b["id"]

    def row(self, bid):
        g = {x["key"]: x for x in level_look.h_look((bid,), {}, server.H)["groups"]}
        return g.get("print_method")

    def test_options_by_route_and_star(self):
        r = self.row(self.brief("MK-ALLPRINT", print_look="logo"))
        self.assertEqual(r["control"], "segment")
        self.assertEqual([o["value"] for o in r["options"]], ["flexo", "digital", "screen"])
        cheapest = min(r["options"], key=lambda o: o["price"])["value"]          # 24 Dec (user): ★ = the cheapest method for this box
        self.assertEqual([o["value"] for o in r["options"] if o.get("recommended")], [cheapest])
        r = self.row(self.brief("MK-ALLPRINT", print_look="full"))
        self.assertEqual([(o["value"], o["label"]) for o in r["options"]], [("offset", "Offset"), ("digital", "Digital")])      # 16 Dec (BRAND_MATRIX D4)
        for o in r["options"]:
            self.assertTrue(2 <= len(o["hint"].split()) <= 3, o["hint"])
        self.assertIsNone(self.row(self.brief("MK-ALLPRINT", print_look="none")))

    def test_one_method_is_a_line(self):
        r = self.row(self.brief("MK-KAVERI", print_look="logo"))
        self.assertEqual(r["control"], "text")
        self.assertIn("Flexo", r["text"])

    def test_tapped_method_kept_when_it_suits(self):
        bid = self.brief("MK-ALLPRINT", print_look="logo")
        server.h_brief_config_set((bid,), {"set": {"print_method": "digital"}, "lite": True})
        server.h_brief_config_set((bid,), {"set": {"print_look": "full"}, "lite": True})
        self.assertEqual([o["value"] for o in self.row(bid)["options"] if o["current"]], ["digital"])
        server.h_brief_config_set((bid,), {"set": {"print_method": "screen", "print_look": "logo"}, "lite": True})
        server.h_brief_config_set((bid,), {"set": {"print_look": "full"}, "lite": True})
        self.assertEqual([o["value"] for o in self.row(bid)["options"] if o["current"]], ["offset"])   # ★ again

    def test_quote_a_job_methods(self):
        r = server.h_maker_test(("MK-ALLPRINT",), {"fields": {"material": "corrugated", "design": "0427",
                                                             "inner_dims": [250, 180, 80], "quantity": 1000,
                                                             "print_method": "flexo", "print_colours": 1},
                                                  "methods": ["none", "flexo", "digital", "screen"]})
        printed = [m for m in r["test"]["methods"] if m["method"] != "none"]
        self.assertEqual(r["test"]["method_star"], min(printed, key=lambda m: m["total"])["method"])      # 24 Dec: the cheapest
        self.assertEqual([m["method"] for m in r["test"]["methods"]], ["none", "flexo", "digital", "screen"])
        self.assertTrue(all(m["total"] for m in r["test"]["methods"]))


class FormAndInfo(unittest.TestCase):
    def test_fields_and_info(self):
        rows = {f[0]: f for s in catalog.RATE_SECTIONS for f in s["fields"]}
        for k in ("printing.digital_card_per_m2", "printing.digital_card_setup", "printing.digital_white_per_m2"):
            self.assertIn(k, rows)
            self.assertLessEqual(len(INFO[k]["text"].split()), 35, k)
        self.assertLessEqual(len(INFO["test.print_method"]["text"].split()), 35)


if __name__ == "__main__":
    unittest.main()
