"""Use-case database (usecases.json) and its helpers. Run from quote-studio/backend: python3 -m unittest discover -s tests"""
import itertools
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import designs  # noqa: E402
import pricing  # noqa: E402
import spec  # noqa: E402
import usecases  # noqa: E402

ENTRIES = usecases.load()
CLEAR = set(spec.CLEARANCE)
DESIGN_FAMILIES = set(designs.FAMILIES)          # boxes only: insert designs (09xx) are not a box to suggest


def all_answers(e):
    """Every combination of answers the entry's questions allow."""
    qs = e["questions"]
    opts = [[(q["key"], o["id"] if isinstance(o, dict) else o) for o in q["options"]] for q in qs]
    return [dict(c) for c in itertools.product(*opts)]


class Data(unittest.TestCase):
    def test_count_and_unique_ids(self):
        ids = [e["id"] for e in ENTRIES]
        self.assertGreaterEqual(len(ids), 55)
        self.assertEqual(len(ids), len(set(ids)))

    def test_enums_exist(self):
        for e in ENTRIES:
            with self.subTest(e["id"]):
                for key in ("category", "shape", "fragility", "usage", "print_look", "insert", "strength"):
                    self.assertIn(e[key], spec.ENUMS[key], key)
                self.assertIn(e["ply"], spec.ENUMS["ply"])
                self.assertIn(e["flute"], spec.ENUMS["flute"])
                self.assertIn(e["clearance"], CLEAR)
                self.assertTrue(10 <= e["quantity"] <= 1_000_000)
                for f in e.get("features", []):
                    self.assertIn(f, spec.FEATURES)

    def test_designs_exist_and_suit(self):
        for e in ENTRIES:
            with self.subTest(e["id"]):
                self.assertTrue(2 <= len(e["designs"]) <= 3)
                codes = [d["code"] for d in e["designs"]]
                self.assertEqual(len(codes), len(set(codes)))
                f = usecases.fields(e)
                for d in e["designs"]:
                    rec = designs.get(d["code"])
                    self.assertIsNotNone(rec, d["code"])
                    self.assertIn(rec["family"], DESIGN_FAMILIES, d["code"])
                    self.assertTrue(d["why"] and len(d["why"].split()) <= 4, d["why"])
                    _score, why = designs.fit(rec, f["usage"], e["shape"], f["weight_band"], f["inner_dims"])
                    self.assertIsNone(why, f"{d['code']}: {why}")
                first = designs.get(codes[0])          # best first: suits the shape and how it ships
                self.assertGreaterEqual(first["shape"].get(e["shape"], 0), 2)
                self.assertGreaterEqual(first["use"].get(f["usage"], 0), 2)
                self.assertEqual(f["design"], codes[0])

    def test_board_matches_first_design(self):
        for e in ENTRIES:
            d = designs.get(e["designs"][0]["code"])
            kind = pricing.BOARD_KIND[d["base"]]
            self.assertIn((e["ply"], e["flute"]), pricing.DESIGN_BOARD[kind], e["id"])

    def test_questions(self):
        for e in ENTRIES:
            with self.subTest(e["id"]):
                qs = e["questions"]
                self.assertTrue(1 <= len(qs) <= 3)
                self.assertEqual(qs[0]["key"], "variant")
                for q in qs:
                    ids = [o["id"] if isinstance(o, dict) else o for o in q["options"]]
                    self.assertIn(q["default"], ids, q["key"])
                    self.assertEqual(len(ids), len(set(ids)))
                    for o in q["options"]:
                        for k, v in (o.get("sets") or {}).items() if isinstance(o, dict) else ():
                            self.assertEqual(spec.clean(k, v), v, k)
                cq = usecases.question(e, "count")
                if cq:
                    self.assertTrue(all(isinstance(n, int) and 1 <= n <= 48 for n in cq["options"]))
                    for n in cq["options"]:
                        lay = usecases.layout(e, n)
                        self.assertGreaterEqual(lay[0] * lay[1] * lay[2], n)

    def test_dims_positive(self):
        for e in ENTRIES:
            for o in usecases.question(e, "variant")["options"]:
                with self.subTest(f"{e['id']}/{o['id']}"):
                    self.assertEqual(len(o["product_dims_mm"]), 3)
                    self.assertTrue(all(x > 0 for x in o["product_dims_mm"]))
                    self.assertGreater(o["weight_g"], 0)
            for a in all_answers(e):
                dims = usecases.inner_dims(e, a)
                self.assertTrue(all(5 <= x <= 1500 for x in dims), (e["id"], a, dims))

    def test_glass_is_fragile_with_insert(self):
        for e in ENTRIES:
            text = (e["label"] + " " + " ".join(o["label"] for o in usecases.question(e, "variant")["options"])).lower()
            if re.search(r"\bglass\b", text):
                self.assertEqual(e["fragility"], "high", e["id"])
                self.assertNotEqual(e["insert"], "none", e["id"])

    def test_sources(self):
        for e in ENTRIES:
            self.assertTrue(e["source"].strip(), e["id"])


class Sizing(unittest.TestCase):
    def test_inner_dims_grow_with_count(self):
        for e in ENTRIES:
            cq = usecases.question(e, "count")
            if not cq:
                continue
            with self.subTest(e["id"]):
                prev = None
                for n in sorted(cq["options"]):
                    d = usecases.inner_dims(e, {"count": n})
                    vol = d[0] * d[1] * d[2]
                    if prev is not None:
                        self.assertGreater(vol, prev)
                    prev = vol

    def test_inner_dims_add_clearance(self):
        e = usecases.get("candle_jar")
        c = spec.CLEARANCE["high"]
        self.assertEqual(usecases.inner_dims(e, {"variant": "200ml", "count": 1}), [75 + 2 * c, 75 + 2 * c, 85 + 2 * c])
        self.assertEqual(usecases.inner_dims(e, {"variant": "200ml", "count": 4}),
                         [150 + 2 * c, 150 + 2 * c, 85 + 2 * c])
        self.assertEqual(usecases.inner_dims(e, {"variant": "200ml", "count": 5}),   # no layout listed: 3 x 2 grid
                         [225 + 2 * c, 150 + 2 * c, 85 + 2 * c])

    def test_weight_band_and_board_step_up(self):
        e = usecases.get("protein_tub")
        light = usecases.fields(e, {"variant": "1kg", "count": 1})
        heavy = usecases.fields(e, {"variant": "2kg", "count": 4})
        self.assertEqual(light["weight_band"], "0.5-2")
        self.assertEqual((light["ply"], light["flute"]), (3, "B"))
        self.assertEqual(heavy["weight_band"], "7-15")
        self.assertEqual(heavy["ply"], 5)
        self.assertEqual(heavy["design"], "0201")          # the cube mailer is built for up to 6 kg

    def test_bad_answers_fall_back_to_defaults(self):
        e = usecases.get("candle_jar")
        self.assertEqual(usecases.resolve(e, {"variant": "9l", "count": "x", "nope": 1}), usecases.defaults(e))
        self.assertEqual(usecases.count(e, {"count": "5"}), 5)

    def test_allowed_designs(self):
        e = usecases.get("candle_jar")
        self.assertEqual(usecases.fields(e, allowed={"0427", "0201"})["design"], "0427")
        self.assertNotIn("design", usecases.fields(e, allowed={"0201"}))

    def test_sets_from_answers(self):
        e = usecases.get("dry_fruits")
        self.assertEqual(usecases.fields(e)["usage"], "courier")
        g = usecases.fields(e, {"use": "gift"})
        self.assertEqual((g["usage"], g["print_look"]), ("gift", "full"))


class Find(unittest.TestCase):
    def top(self, text):
        r = usecases.find(text)
        return r[0][0]["id"] if r else None

    def test_examples(self):
        self.assertEqual(self.top("candles in glass jars"), "candle_jar")
        self.assertEqual(self.top("I sell t-shirts online"), "tshirt")

    def test_more(self):
        for text, uid in [("we make pickles", "pickles"), ("silk sarees", "saree"), ("whey protein 1kg", "protein_tub"),
                          ("coffee beans", "coffee_pouch"), ("scented candle tins", "candle_tin"),
                          ("handmade soap", "soap_bar"), ("dog treats", "pet_food"), ("kurtis", "kurta"),
                          ("A2 ghee", "ghee"), ("wireless earbuds", "earbuds"), ("gift box for jewellery", "jewellery")]:
            self.assertEqual(self.top(text), uid, text)

    def test_ranked_and_empty(self):
        r = usecases.find("candles in glass jars")
        self.assertEqual([s for _e, s in r], sorted((s for _e, s in r), reverse=True))
        self.assertEqual(usecases.find(""), [])
        self.assertEqual(usecases.find("quarterly tax filing"), [])


class Fields(unittest.TestCase):
    def test_fields_pass_set_fields(self):
        for e in ENTRIES:
            for a in all_answers(e):
                with self.subTest(f"{e['id']} {a}"):
                    f = usecases.fields(e, a)
                    for k in f:
                        self.assertIn(k, spec.FIELDS)
                    brief = {}
                    changed = spec.set_fields(brief, f, "preset")
                    self.assertEqual(set(changed), set(f))        # nothing was rejected by spec.clean
                    eff, _sug = spec.effective(brief)
                    self.assertEqual(eff["style"], designs.get(f["design"])["base"])
                    self.assertEqual(eff["inner_dims"], f["inner_dims"])

    def test_required_keys(self):
        need = {"category", "product_name", "shape", "fragility", "usage", "weight_band", "inner_dims", "product_dims",
                "items_per_box", "insert", "print_look", "quantity", "ply", "flute", "design"}
        for e in ENTRIES:
            self.assertLessEqual(need, set(usecases.fields(e)), e["id"])


if __name__ == "__main__":
    unittest.main()
