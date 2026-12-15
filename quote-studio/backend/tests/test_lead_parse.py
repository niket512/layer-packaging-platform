"""Lead reading for "Quote a job" (lead_parse.py, POST /api/makers/<id>/leads/read): factory shorthand read by rules
into the test form's own fields, AI only when asked (phones and emails masked, stubbed here: no live AI), photos via
vision.read / clean, and the per-factory AI caps in budget.py (rules still read when capped)."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import budget  # noqa: E402
import catalog  # noqa: E402
import db  # noqa: E402
import lead_parse as LP  # noqa: E402
import llm  # noqa: E402
import maker_api  # noqa: E402
import server  # noqa: E402

IN = 25.4

# (lead as factories receive it, fields expected; inner_dims compared to 0.1 mm)
LEADS = [
    ("3ply 12*10*6 120gsm 16bf natural 1 clr 5000pc",
     {"material": "corrugated", "ply": 3, "inner_dims": [12 * IN, 10 * IN, 6 * IN], "board_colour": "kraft",
      "print_method": "flexo", "print_colours": 1, "quantity": 5000,
      "board": {"top_gsm": 120, "medium_gsm": 120, "inner_gsm": 120, "top_bf": 16, "medium_bf": 16, "inner_bf": 16}}),
    ("3 ply ka box 12x10x6 inch 5000 pcs chahiye",
     {"material": "corrugated", "ply": 3, "inner_dims": [12 * IN, 10 * IN, 6 * IN], "quantity": 5000}),
    ("3 ply 11x11x8 in, orange print, 2000 pcs",
     {"material": "corrugated", "ply": 3, "inner_dims": [11 * IN, 11 * IN, 8 * IN], "print_method": "flexo",
      "print_colours": 1, "quantity": 2000}),
    ("Need mailer box 300x200x150mm, E flute, 2 colour print, 1000/2000/5000",
     {"material": "corrugated", "design": "0427", "flute": "E", "inner_dims": [300, 200, 150], "print_method": "flexo",
      "print_colours": 2, "quantity": 1000, "quantity_breaks": [2000, 5000]}),
    ("L 30 W 20 H 15 cm 5 ply BC flute 150/120/150 gsm BF 18 qty 5k",
     {"material": "corrugated", "ply": 5, "flute": "BC", "inner_dims": [300, 200, 150], "quantity": 5000,
      "board": {"top_gsm": 150, "medium_gsm": 120, "inner_gsm": 150, "top_bf": 18, "medium_bf": 18, "inner_bf": 18}}),
    ("mono carton 300 gsm fbb 6x6x15 cm 4 colour gloss lamination spot uv 10,000 pcs",
     {"material": "carton", "backing": "card", "design": "TUCK", "carton_board": "fbb", "carton_gsm": 300,
      "inner_dims": [60, 60, 150], "print_method": "offset", "print_colours": 4, "finish": "gloss_lam",
      "extras": ["spot_uv"], "quantity": 10000}),
    ("rigid magnetic box 2mm greyboard 8x6x3 inch art paper gold foil 500 pcs",
     {"material": "rigid", "design": "R-BOOK", "closure": "magnet", "greyboard_mm": 2.0, "wrap": "art",
      "inner_dims": [8 * IN, 6 * IN, 3 * IN], "extras": ["foil"], "quantity": 500}),
    ("outer size 16x12x10 inch 5 ply brown box plain 2000 nos",          # outside: 7 mm BC wall off each side
     {"material": "corrugated", "design": "0201", "ply": 5, "board_colour": "kraft", "print_method": "none",
      "print_colours": 0, "quantity": 2000, "inner_dims": [16 * IN - 14, 12 * IN - 14, 10 * IN - 14]}),
    ("Hi sir, requirement of corrugated box. Size: 45*30*30 cm. 7 ply. BF 22. Qty 1 lakh. Rate?",
     {"material": "corrugated", "design": "0201", "ply": 7, "inner_dims": [450, 300, 300], "quantity": 100000,
      "board": {"top_bf": 22, "medium_bf": 22, "inner_bf": 22}}),
    ("Dear Sir, We need 3 Ply Corrugated Box Size 18 x 12 x 12 Inch Quantity 2000 Nos. Printing: 2 Colour.",
     {"material": "corrugated", "design": "0201", "ply": 3, "inner_dims": [18 * IN, 12 * IN, 12 * IN],
      "quantity": 2000, "print_method": "flexo", "print_colours": 2}),
    ("Bhai 5 ply ka carton chahiye 20x16x14 inch, 3000 pc, bina printing, BF 20, rate batao",
     {"material": "corrugated", "ply": 5, "inner_dims": [20 * IN, 16 * IN, 14 * IN], "quantity": 3000,
      "print_method": "none", "print_colours": 0}),
    ("Pizza box 10x10x1.5 inch E flute 1+0 clr 5k",
     {"material": "corrugated", "design": "0462", "flute": "E", "inner_dims": [10 * IN, 10 * IN, 1.5 * IN],
      "print_method": "flexo", "print_colours": 1, "quantity": 5000}),
    ("tuck end carton duplex 350 gsm 50x50x120 mm 4c matt lam 20000 pcs",
     {"material": "carton", "backing": "card", "design": "TUCK", "carton_board": "gd2", "carton_gsm": 350,
      "inner_dims": [50, 50, 120], "print_method": "offset", "print_colours": 4, "finish": "matte_lam",
      "quantity": 20000}),
    ("Required 5 ply box OD 600x400x400 mm, 180/150/150/150/180 GSM, 22/18/18/18/22 BF, 500 pcs, repeat order",
     {"material": "corrugated", "ply": 5, "inner_dims": [586, 386, 386], "quantity": 500, "design_status": "repeat",
      "board": {"top_gsm": 180, "medium_gsm": 150, "middle_gsm": 150, "inner_gsm": 180, "top_bf": 22, "medium_bf": 18,
                "middle_bf": 18, "inner_bf": 22}}),
    ("3 ply e flute mailer 9x6x3 inch white, full print 4 colour both side, 1000 2000 5000",
     {"material": "corrugated", "design": "0427", "ply": 3, "flute": "E", "board_colour": "white",
      "inner_dims": [9 * IN, 6 * IN, 3 * IN], "print_method": "flexo", "print_colours": 4, "print_sides": "both",
      "coverage": "full", "quantity": 1000, "quantity_breaks": [2000, 5000]}),
    ("IndiaMART Enquiry: Looking for Corrugated Shipping Box. Quantity: 10000 Piece. Size: 14 x 10 x 8 inch. "
     "Ply: 5 Ply. Printing: Without Printing.",
     {"material": "corrugated", "design": "0201", "ply": 5, "inner_dims": [14 * IN, 10 * IN, 8 * IN],
      "quantity": 10000, "print_method": "none"}),
    ("RSC box 3 ply B flute 400*300*200 mm kraft 150/120/150 1 colour flexo logo 1000 nos",
     {"material": "corrugated", "design": "0201", "ply": 3, "flute": "B", "inner_dims": [400, 300, 200],
      "board_colour": "kraft", "print_method": "flexo", "print_colours": 1, "coverage": "logo", "quantity": 1000}),
    ("5 ply B/C 24x18x18 inch master carton 2 clr both side 1500 pcs",
     {"material": "corrugated", "design": "0201", "ply": 5, "flute": "BC", "inner_dims": [24 * IN, 18 * IN, 18 * IN],
      "print_method": "flexo", "print_colours": 2, "print_sides": "both", "quantity": 1500}),
    ("Crash lock bottom mono carton 4x4x6 inch, SBS 300gsm, CMYK + varnish, qty 25k",
     {"material": "carton", "design": "0713", "carton_board": "sbs", "carton_gsm": 300,
      "inner_dims": [4 * IN, 4 * IN, 6 * IN], "print_method": "offset", "print_colours": 4, "finish": "varnish",
      "quantity": 25000}),
    ("Top bottom box 3 ply 10 into 8 into 4 inch, 2000 pcs, 1 colour, handle holes",
     {"material": "corrugated", "design": "0320", "ply": 3, "inner_dims": [10 * IN, 8 * IN, 4 * IN],
      "quantity": 2000, "print_colours": 1, "features": ["handle_holes"]}),
    ("Hamper box rigid with ribbon, 12x10x4 inch, texture paper, 300 pcs",
     {"material": "rigid", "design": "R-LID", "closure": "ribbon", "wrap": "texture",
      "inner_dims": [12 * IN, 10 * IN, 4 * IN], "quantity": 300}),
    ("Litho lam e flute mailer 250x180x80 mm 4 colour offset matte lamination 3000 pcs",
     {"material": "carton", "backing": "flute", "design": "0427", "flute": "E", "inner_dims": [250, 180, 80],
      "print_method": "offset", "print_colours": 4, "finish": "matte_lam", "quantity": 3000}),
    ("box size inner 30x20x10 cm, 3 ply, partition required, 6 bottles per box, 2000 qty",
     {"material": "corrugated", "ply": 3, "inner_dims": [300, 200, 100], "insert": "partition", "items_per_box": 6,
      "quantity": 2000}),
    ("Need 5 hazar box, 3 ply, size 8x8x8 inch, red and black print",
     {"material": "corrugated", "ply": 3, "inner_dims": [8 * IN, 8 * IN, 8 * IN], "quantity": 5000,
      "print_colours": 2, "print_method": "flexo"}),
    ('Shipper 3ply 14"x10"x4" brown 2 clr 2,000/5,000 pcs rate @ 12 per pc',
     {"material": "corrugated", "design": "0201", "ply": 3, "inner_dims": [14 * IN, 10 * IN, 4 * IN],
      "board_colour": "kraft", "print_colours": 2, "quantity": 2000, "quantity_breaks": [5000]}),
    ("drawer box rigid 1.5 mm board 120x90x40 mm velvet 1000",
     {"material": "rigid", "design": "R-DRAW", "greyboard_mm": 1.5, "wrap": "velvet", "inner_dims": [120, 90, 40]}),
    ("7 ply heavy export carton 600x500x400 mm, 2 sides print, air holes, 800 boxes",
     {"material": "corrugated", "design": "0201", "ply": 7, "inner_dims": [600, 500, 400], "print_sides": "both",
      "features": ["vents"], "quantity": 800}),
    ("12x10x6 in 3 ply 5000",                                                  # a bare number: the quantity
     {"material": "corrugated", "ply": 3, "inner_dims": [12 * IN, 10 * IN, 6 * IN], "quantity": 5000}),
    ("size 10 x 8 x 4 inch, delivery Bhiwandi 421302 by 12/12/2026, 2000 box",   # pincode and date are not qty
     {"inner_dims": [10 * IN, 8 * IN, 4 * IN], "quantity": 2000}),
    ("Need 500 corrugated boxes for my candles, 3 layer, size 4x4x5 inch, logo on top",
     {"material": "corrugated", "design": "0201", "ply": 3, "quantity": 500, "coverage": "logo",
      "inner_dims": [4 * IN, 4 * IN, 5 * IN]}),
    ("Required: Monocarton, 1000 2000 qty, Size 2x2x6 inch, 4 colour, UV",
     {"material": "carton", "design": "TUCK", "quantity": 1000, "quantity_breaks": [2000], "print_colours": 4,
      "finish": "varnish", "inner_dims": [2 * IN, 2 * IN, 6 * IN]}),
]


def same(test, got, want, lead):
    for k, v in want.items():
        test.assertIn(k, got, f"{k} missing for: {lead}  -> {got}")
        if k == "inner_dims":
            for a, b in zip(got[k], v):
                test.assertAlmostEqual(a, b, delta=0.11, msg=f"{k} for: {lead}")
        else:
            test.assertEqual(got[k], v, f"{k} for: {lead}")


def fresh_db():
    d = tempfile.mkdtemp()
    db.UPLOADS = Path(d) / "uploads"
    db.init(Path(d) / "t.db")
    for mid, data in catalog.DEMO_MAKERS:
        db.maker_put(mid, data)


def route():
    return next(fn for meth, rx, fn in maker_api.ROUTES if meth == "POST" and rx.endswith("/leads/read"))


def call(mid, body):
    return route()((mid,), body, server.H)


class TestRules(unittest.TestCase):
    def test_leads(self):
        self.assertGreaterEqual(len(LEADS), 25)
        for lead, want in LEADS:
            fields, _notes, _size = LP.read(lead)
            same(self, fields, want, lead)

    def test_fields_are_test_form_names(self):
        allowed = {"material", "design", "style", "inner_dims", "ply", "flute", "strength", "board_colour", "kraft_shade", "backing",
                   "carton_board", "carton_gsm", "greyboard_mm", "wrap", "closure", "print_method", "print_colours",
                   "print_sides", "coverage", "finish", "extras", "insert", "features", "items_per_box", "quantity",
                   "quantity_breaks", "design_status", "board",
                   "pincode", "city", "pantone", "inside_colour", "needed_in_days", "sample",      # Q1: the order terms
                   "inner_dims_typed"}                   # 16 Dec (UNITS_MATRIX U3): the size as typed, shown back exactly
        for lead, _ in LEADS:
            fields, _, _ = LP.read(lead)
            self.assertLessEqual(set(fields), allowed, lead)
            for k, v in fields.items():          # every value passes the test route's own check
                if k not in ("board", "inner_dims_typed"):        # (the typed size is checked by the test route itself: test_units)
                    self.assertTrue(server._field_ok(k, v), f"{k}={v} for {lead}")

    def test_today_failure_is_fixed(self):
        """research B: spec.parse_text read only the ply of this lead."""
        f, notes, size = LP.read("3ply 12*10*6 120gsm 16bf 1 clr 5000pc")
        self.assertEqual((f["ply"], f["print_colours"], f["quantity"]), (3, 1, 5000))
        self.assertEqual(f["board"]["top_gsm"], 120)
        self.assertEqual(size["unit"], "in")
        self.assertTrue(size.get("assumed_unit"))
        self.assertTrue(any("inches" in n for n in notes))
        self.assertNotIn("product_dims", f)

    def test_unitless_carton_is_cm_and_big_is_mm(self):
        f, _, s = LP.read("mono carton 6x6x15 4 colour")
        self.assertEqual((f["inner_dims"], s["unit"]), ([60, 60, 150], "cm"))
        f, _, s = LP.read("3 ply 300x200x150 2000 pcs")
        self.assertEqual((f["inner_dims"], s["unit"]), ([300, 200, 150], "mm"))

    def test_price_is_not_quantity(self):
        f, _, _ = LP.read("3 ply 10x8x4 inch, rate rs 12 per pc, 3000 pcs")
        self.assertEqual(f["quantity"], 3000)

    def test_missing(self):
        f, _, _ = LP.read("3ply 12*10*6 120gsm 16bf 1 clr 5000pc")
        self.assertEqual(LP.missing(f), ["design"])
        self.assertEqual(LP.missing({}), list(LP.REQUIRED))

    def test_mask(self):
        t, m = LP.mask("call me 9876543210 or +91 98200 12345, 022-2345 6789, mail ravi.k@abc.co.in. 1000/2000 pcs")
        self.assertTrue(m)
        for s in ("9876543210", "98200", "2345 6789", "ravi.k@abc.co.in"):
            self.assertNotIn(s, t)
        self.assertIn("1000/2000 pcs", t)
        self.assertEqual(LP.mask("3 ply 12x10x6 5000 pcs")[1], False)

    def test_phone_never_read_as_quantity(self):
        f, _, _ = LP.read(LP.mask("3 ply 12x10x6 inch 9876543210 2000 pcs")[0])
        self.assertEqual(f["quantity"], 2000)


class StubAI:
    """llm.key / llm.chat_json replaced: no network. The stub counts toward budget like the real chat_json."""
    def __init__(self, reply, key="sk-test"):
        self.reply, self.key, self.calls = reply, key, []

    def __enter__(self):
        self.orig = llm.key, llm.chat_json
        llm.key = lambda: self.key

        def chat(messages, max_tokens=600, timeout=60, temperature=None):
            photo = llm._has_image(messages)
            capped = budget.take(photo)
            if capped:
                raise llm.LLMError(f"ai_cap: daily {capped} cap reached")
            self.calls.append(messages)
            llm.LAST.clear()
            llm.LAST.update(model="gpt-4.1-mini", usage={"prompt_tokens": 1000, "completion_tokens": 100})
            return (self.reply(messages) if callable(self.reply) else self.reply), "gpt-4.1-mini"
        llm.chat_json = chat
        return self

    def __exit__(self, *a):
        llm.key, llm.chat_json = self.orig


PNG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="


class TestRoute(unittest.TestCase):
    def setUp(self):
        fresh_db()
        self.env = {k: os.environ.get(k) for k in ("AI_CAP_MAKER_DAY", "AI_CAP_MAKER_PHOTOS_DAY", "AI_CAP_MAKERS_DAY")}

    def tearDown(self):
        for k, v in self.env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_rules_only_no_ai_call(self):
        with StubAI({"fields": {"design": "0201"}}) as s:
            r = call("MK-KAVERI", {"text": "3ply 12*10*6 120gsm 16bf natural 1 clr 5000pc"})
        self.assertEqual(s.calls, [])                       # ai not asked: never called
        self.assertEqual(set(r) >= {"fields", "read", "ai", "missing", "notes", "masked", "cost_inr", "capped"}, True)
        self.assertEqual(r["missing"], ["design"])
        self.assertEqual(r["ai"], [])
        self.assertEqual((r["cost_inr"], r["capped"], r["masked"]), (0, False, False))
        self.assertIn("strength", r["fields"])             # nearest grade from 120 GSM / 16 BF
        self.assertIn("strength", r["read"])
        fields = {k: v for k, v in r["fields"].items() if k != "board"}
        q = server.h_maker_test(("MK-KAVERI",), {"fields": {**fields, "design": "0201"}})
        self.assertTrue(q["can_make"])                     # the read prices on the existing test route

    def test_ai_fills_only_missing_and_masks(self):
        seen = {}

        def reply(messages):
            seen["text"] = messages[-1]["content"]
            seen["prompt"] = messages[0]["content"]
            return {"fields": {"design": "0201", "quantity": 99999, "material": "rigid"}}
        with StubAI(reply) as s:
            r = call("MK-KAVERI", {"text": "3ply 12*10*6 120gsm 16bf 1 clr 5000pc, call 9876543210 or a@b.com",
                                   "ai": True})
        self.assertEqual(len(s.calls), 1)
        self.assertNotIn("9876543210", seen["text"])
        self.assertNotIn("a@b.com", seen["text"])
        self.assertTrue(r["masked"])
        self.assertEqual(r["ai"], ["design"])              # quantity and material were read by rules: kept
        self.assertEqual((r["fields"]["design"], r["fields"]["quantity"], r["fields"]["material"]),
                         ("0201", 5000, "corrugated"))
        self.assertEqual(r["missing"], [])
        self.assertGreater(r["cost_inr"], 0)
        self.assertIn("- design:", seen["prompt"])
        self.assertNotIn("- quantity:", seen["prompt"])

    def test_ai_junk_is_dropped(self):
        with StubAI({"fields": {"design": "XYZ", "inner_dims": [1, 2]}}):
            r = call("MK-KAVERI", {"text": "box chahiye 5000 pcs", "ai": True})
        self.assertNotIn("design", r["fields"])
        self.assertNotIn("inner_dims", r["fields"])
        self.assertEqual(r["ai"], [])

    def test_no_key_rules_still_read(self):
        with StubAI({}, key="") as s:
            r = call("MK-KAVERI", {"text": "3 ply 12x10x6 inch 5000 pcs", "ai": True})
        self.assertEqual(s.calls, [])
        self.assertEqual(r["fields"]["quantity"], 5000)
        self.assertFalse(r["capped"])

    def test_factory_cap_rules_still_read(self):
        os.environ["AI_CAP_MAKER_DAY"] = "2"
        with StubAI({"fields": {"design": "0427"}}) as s:
            for _ in range(2):
                r = call("MK-KAVERI", {"text": "3 ply 12x10x6 inch 5000 pcs", "ai": True})
                self.assertFalse(r["capped"])
            r = call("MK-KAVERI", {"text": "3 ply 12x10x6 inch 5000 pcs", "ai": True})
            self.assertTrue(r["capped"])
            self.assertEqual(r["fields"]["quantity"], 5000)      # rules still read
            self.assertNotIn("design", r["fields"])
            self.assertEqual(len(s.calls), 2)
            r = call("MK-NANDI", {"text": "3 ply 12x10x6 inch 5000 pcs", "ai": True})   # another factory: its own pool
            self.assertFalse(r["capped"])
        self.assertEqual(budget.maker_usage("MK-KAVERI")["calls"], 2)
        self.assertEqual(budget.usage()["calls"], 0)              # brand-side global cap untouched

    def test_all_factories_cap(self):
        os.environ["AI_CAP_MAKERS_DAY"] = "1"
        with StubAI({"fields": {"design": "0427"}}):
            self.assertFalse(call("MK-KAVERI", {"text": "3 ply 5000 pcs", "ai": True})["capped"])
            self.assertTrue(call("MK-NANDI", {"text": "3 ply 5000 pcs", "ai": True})["capped"])

    def test_photo_maps_to_fields(self):
        reply = {"images": [{"kind": "box", "box": {"shape": "mailer", "print_look": "logo", "board_colour": "white"},
                             "read": {"text": "30 x 20 x 10 cm", "from": "label"}}]}
        with StubAI(reply) as s:
            r = call("MK-KAVERI", {"text": "3 ply, 2000 pcs", "images": [{"data_url": PNG}]})
        self.assertEqual(len(s.calls), 1)
        f = r["fields"]
        self.assertEqual((f["design"], f["inner_dims"], f["board_colour"], f["quantity"], f["ply"]),
                         ("0427", [300, 200, 100], "white", 2000, 3))
        self.assertIn("design", r["ai"])
        self.assertNotIn("quantity", r["ai"])
        self.assertTrue(any("printed in the photo" in n for n in r["notes"]))

    def test_photo_without_printed_numbers_gives_no_size(self):
        reply = {"images": [{"kind": "box", "box": {"shape": "shipper", "print_look": "none"}}]}
        with StubAI(reply):
            r = call("MK-KAVERI", {"images": [{"data_url": PNG}]})
        self.assertNotIn("inner_dims", r["fields"])
        self.assertEqual((r["fields"]["design"], r["fields"]["print_method"]), ("0201", "none"))

    def test_photo_cap(self):
        os.environ["AI_CAP_MAKER_PHOTOS_DAY"] = "1"
        reply = {"images": [{"kind": "box", "box": {"shape": "mailer"}}]}
        with StubAI(reply):
            self.assertFalse(call("MK-KAVERI", {"images": [{"data_url": PNG}]})["capped"])
            r = call("MK-KAVERI", {"text": "3 ply 2000 pcs", "images": [{"data_url": PNG}]})
        self.assertTrue(r["capped"])
        self.assertEqual(r["fields"]["quantity"], 2000)

    def test_bad_requests(self):
        for body in ({}, {"text": ""}, {"images": [{"data_url": "data:application/pdf;base64,AAAA"}]},
                     {"images": [{"data_url": PNG}] * 4}, {"text": 5}):
            with self.assertRaises(server.ApiError):
                call("MK-KAVERI", body)
        with self.assertRaises(server.ApiError):
            call("MK-NOPE", {"text": "3 ply"})

    def test_long_text_truncated(self):
        r = call("MK-KAVERI", {"text": "3 ply 12x10x6 inch 5000 pcs " + "x" * 3000})
        self.assertEqual(r["fields"]["quantity"], 5000)
        self.assertTrue(any("2,000" in n for n in r["notes"]))

    def test_route_is_admin_gated(self):
        self.assertTrue(server.admin_route("POST", "/api/makers/MK-KAVERI/leads/read"))


if __name__ == "__main__":
    unittest.main()
