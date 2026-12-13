"""Phase Q1 (SONNET_PLAN_UI_REDESIGN): Quote a job accepts the fields the engine already prices (foil area, white
inside, pantone, pincode/freight, rigid board and lining) and reads them from a lead. A blank form prices as before.
Run from quote-studio/backend: QS_QUIET=1 python3 -m unittest discover -s tests -q"""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_publish import HttpCase, Env  # noqa: E402,F401  (sets sys.path and the env)

import catalog  # noqa: E402
import lead_parse  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402
import spec  # noqa: E402

MAKERS = dict(catalog.DEMO_MAKERS)
BASE = {"material": "corrugated", "design": "0201", "inner_dims": [300, 200, 150], "quantity": 1000, "ply": 3, "flute": "B",
        "print_method": "flexo", "print_colours": 1}


def card(mk, **over):
    rc = copy.deepcopy(MAKERS[mk])
    for path, v in over.items():
        d = rc
        *head, last = path.split(".")
        for p in head:
            d = d.setdefault(p, {})
        d[last] = v
    return rc


def price(rc, fields):
    sp, _ = server.test_brief(fields, rc)
    q = pricing.quote(sp, rc)
    if not q.get("can_make"):
        return None, q, sp
    return q["selected"]["per_box"], q, sp


class FieldsAccepted(unittest.TestCase):
    def test_field_checks(self):
        self.assertEqual(spec.clean("foil_sq_in", "12.34"), 12.3)
        self.assertEqual(spec.clean("inside_colour", "White"), "white")
        for k, v in (("foil_sq_in", 0), ("foil_sq_in", 500), ("inside_colour", "green")):
            with self.assertRaises(ValueError):
                spec.clean(k, v)
        self.assertIn("foil_sq_in", spec.FIELDS)
        self.assertIn("inside_colour", spec.FIELDS)

    def test_brand_chat_unchanged(self):
        # a brief the brand chat builds never carries the two new keys, so its pricing spec is the same keys as before
        sp = spec.pricing_spec({"design": "0201", "inner_dims": [300, 200, 150], "quantity": 1000})
        self.assertNotIn("foil_sq_in", sp)
        self.assertNotIn("inside_colour", sp)


class BlankIsUnchanged(unittest.TestCase):
    def test_blank_new_fields_same_price(self):
        for mk in MAKERS:
            rc = MAKERS[mk]
            f = {**BASE, "print_method": "none", "print_colours": 0}
            a, _, _ = price(rc, f)
            if a is None:
                continue
            b, _, _ = price(rc, {**f, "foil_sq_in": "", "inside_colour": "", "pincode": "", "pantone": None, "sample": "",
                                 "needed_in_days": None, "artwork": ""})
            self.assertEqual(a, b, mk)


class EachFieldPricesWhereEngineApplies(unittest.TestCase):
    def test_white_inside(self):
        rc = card("MK-NANDI", **{"capability.white_inside": True, "board_source": "reels"})
        brown, _, _ = price(rc, BASE)
        white, _, sp = price(rc, {**BASE, "inside_colour": "white"})
        self.assertEqual(sp.get("inside_colour"), "white")
        self.assertGreater(white, brown)
        # a factory that does not offer white inside: ignored, same price
        off = card("MK-NANDI", **{"capability.white_inside": False})
        self.assertEqual(price(off, BASE)[0], price(off, {**BASE, "inside_colour": "white"})[0])

    def test_pantone(self):
        rc = MAKERS["MK-KAVERI"]
        plain, _, _ = price(rc, BASE)
        pan, _, sp = price(rc, {**BASE, "pantone": True})
        self.assertTrue(sp.get("pantone"))
        self.assertGreaterEqual(pan, plain)
        f = {**BASE, "print_method": "none", "print_colours": 0}
        self.assertEqual(price(rc, f)[0], price(rc, {**f, "pantone": True})[0])      # plain box: nothing to match

    def test_foil_area_on_rigid(self):
        rc = card("MK-KAVERI", **{"finishing.foil_per_sq_in": 4})       # foil by area is on only when the factory sets it
        rigid = {"material": "rigid", "design": "R-LID", "inner_dims": [200, 150, 60], "quantity": 500, "greyboard_mm": 2,
                 "wrap": "art", "print_method": "offset", "print_colours": 4, "extras": ["foil"]}
        small, _, s1 = price(rc, {**rigid, "foil_sq_in": 2})
        big, _, s2 = price(rc, {**rigid, "foil_sq_in": 20})
        self.assertEqual(s1.get("foil_sq_in"), 2.0)
        self.assertGreater(big, small)
        # a factory that prices foil per impression: the area changes nothing
        flat = MAKERS["MK-KAVERI"]
        self.assertEqual(price(flat, {**rigid, "foil_sq_in": 2})[0], price(flat, {**rigid, "foil_sq_in": 20})[0])

    def test_pincode_adds_freight_when_zones_set(self):
        rc = card("MK-KAVERI", **{"commercial.freight": {"unit": "box", "local": 1.0, "state": 2.0, "national": 4.0}})
        _, q0, _ = price(rc, BASE)
        _, q1, _ = price(rc, {**BASE, "pincode": "110001"})
        self.assertIsNone(q0["terms"].get("freight"))
        self.assertTrue(q1["terms"].get("freight"))
        # no zone rates: ex-works, no line
        _, q2, _ = price(MAKERS["MK-KAVERI"], {**BASE, "pincode": "110001"})
        self.assertFalse(q2["terms"].get("freight"))

    def test_rigid_board_and_lining_accepted(self):
        rc = MAKERS["MK-KAVERI"]
        rigid = {"material": "rigid", "design": "R-LID", "inner_dims": [200, 150, 60], "quantity": 500, "greyboard_mm": 2, "wrap": "art"}
        a, _, _ = price(rc, rigid)
        b, _, sp = price(rc, {**rigid, "inside_wrap": "paper", "board_kind": "kappa"})
        self.assertEqual(sp.get("inside_wrap"), "paper")
        self.assertEqual(sp.get("board_kind"), "kappa")
        self.assertNotEqual(a, b)


class TestResponseCarriesOrderTerms(unittest.TestCase):
    def test_words_only(self):
        src = (Path(__file__).resolve().parents[1] / "server.py").read_text()
        self.assertIn('q["test"]["order"]', src)


READS = [
    ("need 500 mailer boxes 12x10x6 inch 3 ply, deliver to 560058", {"pincode": "560058"}),
    ("5000 boxes 12*10*6 3ply, pincode 110001", {"pincode": "110001"}),
    ("3 ply 12x10x6 inch 1000 pcs. Deliver to 560058. Need in 10 days", {"pincode": "560058"}),      # a full stop after it
    ("1000 pcs RSC 300x200x150 mm, dispatch to Pune", {"city": "Pune"}),
    ("3 ply box 12x10x6 inch 2000 pcs flexo 1 colour pantone green", {"pantone": True}),
    ("2000 boxes 3 ply 12x10x6 inch exact brand colour match", {"pantone": True}),
    ("3 ply 12x10x6 inch 1000 pcs white inside", {"inside_colour": "white"}),
    ("1000 pcs 12x10x6 in 3ply, inside white", {"inside_colour": "white"}),
    ("1000 boxes 12x10x6 inch 3 ply need in 10 days", {"needed_in_days": 10}),
    ("1000 boxes 12x10x6 inch 3 ply need in 2 weeks", {"needed_in_days": 14}),
    ("urgent 1000 boxes 12x10x6 inch 3 ply", {"needed_in_days": 7}),
    ("1000 boxes 12x10x6 inch 3 ply printed sample first", {"sample": "printed"}),
    ("1000 boxes 12x10x6 inch 3 ply send sample", {"sample": "plain"}),
]


class LeadReadsOrderTerms(unittest.TestCase):
    def test_reads(self):
        for text, want in READS:
            f, _n, _s = lead_parse.read(text)
            for k, v in want.items():
                self.assertEqual(f.get(k), v, f"{text!r} -> {k}: {f}")

    def test_quantity_not_confused_by_pincode(self):
        f, _n, _s = lead_parse.read("deliver to 560058, 3 ply 12x10x6 inch, 2000 pcs")
        self.assertEqual(f.get("quantity"), 2000)
        self.assertEqual(f.get("pincode"), "560058")

    def test_plain_lead_reads_none_of_them(self):
        f, _n, _s = lead_parse.read("3 ply box 12x10x6 inch 1000 pcs")
        for k in ("pincode", "city", "pantone", "inside_colour", "needed_in_days", "sample"):
            self.assertNotIn(k, f)

    def test_ai_keys_cover_new_terms(self):
        for k in lead_parse.AI_OPTIONAL:
            self.assertIn(k, lead_parse.AI_KEYS)


if __name__ == "__main__":
    unittest.main()
