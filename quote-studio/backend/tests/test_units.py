"""UNITS_MATRIX.md (approved 16 Dec 2026, the recommended answer on all four): every calculation in mm; a size is converted once,
exactly, where it comes in, never rounded before it is priced; it is shown back exactly as typed; inches on screen (mm-norm lengths
as "mm (in)")."""
import os
import re
import unittest
from pathlib import Path

os.environ.setdefault("QS_QUIET", "1")
from test_look_ask import fresh_db, server, ask  # noqa: E402
import lead_parse  # noqa: E402
import level_product as LP  # noqa: E402
import pricing  # noqa: E402
import spec  # noqa: E402
import vision  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
JS = (ROOT / "web" / "maker" / "maker.js").read_text()
UTIL = (ROOT / "web" / "shared" / "util.js").read_text()
PRODUCT = (ROOT / "web" / "brand" / "product.js").read_text()
BOARD = (ROOT / "web" / "brand" / "board.js").read_text()
EXACT = [12.25 * 25.4, 10 * 25.4, 6.33 * 25.4]          # 311.15, 254, 160.782


def new_brief():
    fresh_db()
    ask._last.clear()
    return server.h_brief_create(None, {"maker": "MK-KAVERI"})["id"]


def close(a, b):
    return all(abs(x - y) < 1e-6 for x, y in zip(a, b))


class U2ExactOnEveryPath(unittest.TestCase):
    def test_saved_sizes_are_not_rounded(self):
        self.assertEqual(spec.clean("inner_dims", EXACT), [round(x, 6) for x in EXACT])

    def test_the_brand_size_form(self):
        bid = new_brief()
        server.h_brief_config_set((bid,), {"set": {"inner_dims": {"l": 12.25, "w": 10, "h": 6.33, "unit": "in"}}, "lite": True})
        b = server.get_brief(bid)["data"]
        self.assertTrue(close(b["fields"]["inner_dims"]["value"], EXACT))
        self.assertEqual(b["typed"]["inner_dims"], {"values": [12.25, 10.0, 6.33], "unit": "in"})

    def test_the_product_page(self):
        bid = new_brief()
        ask._last.clear()
        ask.h_ask((bid,), {"level": "L1", "text": "candles in glass jars"}, server.H)
        LP.h_product_set((bid,), {"answers": {"box_inner": {"values": [12.25, 10, 6.33], "unit": "in"}}}, server.H)
        b = server.get_brief(bid)["data"]
        self.assertTrue(close(spec.effective(b)[0]["inner_dims"], EXACT))
        self.assertEqual(b["typed"]["inner_dims"]["values"], [12.25, 10.0, 6.33])

    def test_the_chat(self):
        up = spec.parse_text("box size 12.25 x 10 x 6.33 inch")
        self.assertTrue(close(up["inner_dims"], EXACT))
        self.assertEqual(up["_typed"]["inner_dims"], {"values": [12.25, 10.0, 6.33], "unit": "in"})
        out = spec.parse_text("outside 12 x 10 x 6 inch")["inner_dims"]
        self.assertTrue(close(out, [304.8 - 3, 254 - 3, 152.4 - 3]))                  # two walls of the default board, exactly

    def test_a_pasted_lead(self):
        f = lead_parse.read("3 ply box 12.25x10x6.33 inch 5000 pcs")[0]
        self.assertTrue(close(f["inner_dims"], EXACT))
        self.assertEqual(f["inner_dims_typed"], {"values": [12.25, 10.0, 6.33], "unit": "in"})

    def test_a_photo_label(self):
        self.assertTrue(close(vision._dims_mm("size 12.25 x 10 x 6.33 in"), EXACT))

    def test_quote_a_job(self):
        import catalog
        raw = dict(catalog.DEMO_MAKERS)["MK-KAVERI"]
        f = {"material": "corrugated", "design": "0427", "inner_dims": [311.2, 254, 160.8], "quantity": 1000, "print_method": "none",
             "inner_dims_typed": {"values": [12.25, 10, 6.33], "unit": "in"}}
        sp, _ = server.test_brief(f, raw)
        self.assertTrue(close(sp["inner_dims"], EXACT))                                # the typed size wins, converted once on the server
        self.assertIn("t[k] = v === '' ? '' : Number(v) * (inch ? MM_IN : 1);", JS)    # the form keeps exact mm too
        self.assertNotIn("Math.round(Number(v) * (inch ? MM_IN : 1) * 10) / 10", JS)

    def test_brand_forms_send_what_was_typed(self):
        self.assertNotIn("Math.round(parseFloat(i.value) * 25.4)", PRODUCT)
        self.assertIn("box_inner: t", PRODUCT)
        self.assertIn("unit } }, 'Size')", BOARD)


class U3ShownAsTyped(unittest.TestCase):
    def test_size_text(self):
        t = {"values": [12.25, 10, 6.33], "unit": "in"}
        self.assertEqual(spec.size_text(EXACT, "in", t), "12.25 × 10 × 6.33 in")
        self.assertEqual(spec.size_text(EXACT, "in", {"inner_dims": t}), "12.25 × 10 × 6.33 in")
        self.assertEqual(spec.size_text([311, 254, 152.4], "in"), "12.24 × 10 × 6 in")          # U4: not typed: 2 decimals
        self.assertEqual(spec.size_text([311.15, 254, 152.4], "cm"), "31.1 × 25.4 × 15.2 cm")

    def test_a_changed_size_drops_the_typed_numbers(self):
        bid = new_brief()
        server.h_brief_config_set((bid,), {"set": {"inner_dims": {"l": 12.25, "w": 10, "h": 6.33, "unit": "in"}}, "lite": True})
        server.h_brief_config_set((bid,), {"set": {"inner_dims": [300, 250, 150]}, "lite": True})
        b = server.get_brief(bid)["data"]
        self.assertNotIn("inner_dims", b.get("typed") or {})
        self.assertNotIn("inner_dims", server.brief_view(server.get_brief(bid))["typed"])

    def test_pages_show_typed_sizes(self):
        self.assertIn("export const typedFor", UTIL)
        self.assertIn("setTypedSource(() => S.brief?.typed)", (ROOT / "web" / "brand" / "brand.js").read_text())
        self.assertIn("if (ty) f.inner_dims_typed = ty;", JS)


class U1EngineInMm(unittest.TestCase):
    def test_no_engine_module_converts_a_box_size(self):
        for name in ("pricing.py", "dieline.py", "level_board.py", "level_look.py", "quote_tree.py"):
            src = (ROOT / "backend" / name).read_text()
            hits = [ln for ln in src.splitlines() if re.search(r"(?<![\d.])25\.4(?![\d])|39\.37", ln) and "MM_PER_IN = 25.4" not in ln]
            self.assertEqual(hits, [], name)
        for p in (ROOT / "backend" / "dielines").glob("*.py"):
            self.assertNotRegex(p.read_text(), r"(?<![\d.])25\.4(?![\d])|39\.37", p.name)

    def test_the_per_inch_rates_use_the_exact_constant(self):
        self.assertAlmostEqual(pricing.INCH, 39.37007874, places=7)


class U5Display(unittest.TestCase):
    def test_mm_norm_lengths_carry_inches(self):
        self.assertIn("export const mmIn = mm => `${numTxt(mm, 1)} mm (${numTxt(mm / 25.4, 2)} in)`;", UTIL)
        self.assertIn("withIn(o.desc)", BOARD)
        self.assertIn("to.greyboards.map(g => [g, mmIn(g)])", JS)

    def test_inches_by_default_and_the_working_in_mm_with_inches(self):
        self.assertIn("t.unit = t.unit === 'mm' ? 'mm' : 'in';", JS)
        self.assertIn("x.title === '1 · Box size' ? withInches(r[2]) : r[2]", JS)
        self.assertIn("lenNum = mm => (DRAW.unit === 'mm' ? numTxt(mm, 1) : numTxt(mm / 25.4, 2))", UTIL)


if __name__ == "__main__":
    unittest.main()
