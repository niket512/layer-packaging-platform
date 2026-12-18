"""Structure changes (research/structure/DECISION.md): N-layer grades, weight pricing on the blank, same-flute double
wall, the courier slab, and the new optional fields (plate unit, carton die, hand gluing, corrugator start-up,
extra for light paper). Zero change against the code before this work, except the intended weight-method change.
Run from quote-studio/."""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["OPENAI_API_KEY"] = ""

import catalog  # noqa: E402
import db  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402
from test_material_layer import essentials, reference_specs  # noqa: E402

SNAPSHOT = Path(__file__).resolve().parents[3] / "quote-studio-snapshots" / "2026-12-06-before-structure" / "backend"
MAKERS = dict(catalog.DEMO_MAKERS)
TEST_BOX = {"style": "rsc", "inner_dims": [400, 300, 250], "ply": 5, "flute": "BC", "quantity": 2000}  # 5PLY.md


def ply_specs():
    """Every style in the harness at 3, 5, 7 and 9-ply, plain and flexo, plus the sample quotes."""
    out = []
    for i, st in enumerate(pricing.CUT_ROUTES):
        for ply in (3, 5, 7, 9):
            out.append({"style": st, "inner_dims": [[300, 200, 150], [250, 180, 80], [500, 400, 400]][i % 3],
                        "ply": ply, "quantity": [500, 1000, 3000][(i + ply) % 3],
                        "strength": ["standard", "medium", "heavy", "extra_heavy"][(i + ply) % 4],
                        **({"print_method": "flexo", "print_colours": 2} if (i + ply) % 2 else {})})
    out.append({**TEST_BOX})
    out.append({**TEST_BOX, "strength": "heavy"})
    return out + [s["spec"] for s in catalog.SAMPLE_SPECS]


SPECS = reference_specs() + ply_specs()

SNAP_RUNNER = r"""
import json, os, sys
sys.path.insert(0, os.getcwd())
os.environ["OPENAI_API_KEY"] = ""
import pricing
req = json.load(sys.stdin)
out = []
for spec, rc in req["jobs"]:
    try:
        out.append(pricing.quote(spec, rc))
    except Exception as e:
        out.append({"error": str(e)})
full = {k: pricing.full_rate_card(rc) for k, rc in req["cards"].items()}
json.dump({"quotes": out, "full": full}, sys.stdout, default=str)
"""


def with_middle_as(rc, layer_of):
    """The card with every grade's middle liners written out (layer_of: 'inner' or 'medium')."""
    rc = copy.deepcopy(rc)
    full = pricing.full_rate_card(rc)
    gr = rc.setdefault("materials", {}).setdefault("grades", {})
    for k, g in full["materials"]["grades"].items():
        gr.setdefault(k, {})
        for lay in ("middle", "middle2"):
            gr[k][f"{lay}_gsm"] = g[f"{layer_of}_gsm"]
            gr[k][f"{lay}_bf"] = g[f"{layer_of}_bf"]
    return rc


def blank_fields(rc):
    """The new optional inputs written blank / 0, as a factory that never touched them would save them."""
    rc = copy.deepcopy(rc)
    m = rc.setdefault("materials", {})
    m["paper_gsm_extra"] = {"lt120": 0, "lt140": 0}
    m["startup_m"] = 0
    rc.setdefault("printing", {})["offset_plate_unit"] = "plate"
    c = rc.setdefault("carton", {})
    c["hand_glue_per_box"] = None
    c["die"] = {"base": None, "rule_per_inch": None}
    return rc


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-structure code not found")
class ZeroChange(unittest.TestCase):
    """Every demo card x every reference brief prices exactly as before, except weight-method cards."""

    @classmethod
    def setUpClass(cls):
        cls.jobs = [(sp, rc) for _mid, rc in catalog.DEMO_MAKERS for sp in SPECS]
        cls.weight_jobs = [(sp, {**rc, "method": "weight"}) for _mid, rc in catalog.DEMO_MAKERS for sp in SPECS[::3]]
        req = {"jobs": cls.jobs + cls.weight_jobs, "cards": {m: rc for m, rc in catalog.DEMO_MAKERS}}
        r = subprocess.run([sys.executable, "-c", SNAP_RUNNER], input=json.dumps(req), capture_output=True, text=True,
                           cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=900)
        assert r.returncode == 0, r.stderr[-2000:]
        out = json.loads(r.stdout)
        cls.before = out["quotes"][:len(cls.jobs)]
        cls.before_weight = out["quotes"][len(cls.jobs):]
        cls.old_full = out["full"]                     # drafts saved by the old maker page (the full card)

    def test_material_cards_price_as_before(self):
        made = 0
        for (sp, rc), old in zip(self.jobs, self.before):
            for card in (rc, blank_fields(rc), with_middle_as(rc, "inner"),
                         self.old_full[next(m for m, r_ in catalog.DEMO_MAKERS if r_ is rc)]):
                with self.subTest(spec=sp, maker=rc["profile"]["name"]):
                    self.assertEqual(essentials(pricing.quote(sp, card)), essentials(old))
            made += bool(old.get("can_make"))
        self.assertGreater(made, 300)                   # the comparison covers real prices, not only refusals
        self.assertTrue(any(sp.get("ply") in (7, 9) and old.get("can_make") for (sp, _), old in zip(self.jobs, self.before)))

    def test_board_metrics_and_3ply_labels_unchanged(self):
        for (sp, rc), old in zip(self.jobs, self.before):
            if not old.get("can_make"):
                continue
            new = pricing.quote(sp, rc)
            self.assertEqual(json.loads(json.dumps(new["board"], default=str)), old["board"])
            if new["spec"]["ply"] == 3 and new["spec"]["route"] != "card":
                full = pricing.full_rate_card(rc)
                for g in pricing.grades_offered(full):
                    self.assertEqual(pricing.grade_label(full, g, 3), pricing.grade_label(full, g))

    def test_weight_method_prices_the_blank(self):
        """The intended change: by weight, the whole blank rectangle is priced; the box weight shown stays net."""
        moved = 0
        for (sp, rc), old in zip(self.weight_jobs, self.before_weight):
            new = pricing.quote(sp, rc)
            with self.subTest(spec=sp, maker=rc["profile"]["name"]):
                self.assertEqual(new["can_make"], old["can_make"])
                if not old["can_make"]:
                    continue
                for nb, ob in zip(new["breaks"], old["breaks"]):
                    self.assertEqual(nb["weight_kg_box"], ob["weight_kg_box"])          # net weight, unchanged
                    nrow = {r["key"]: r["per_box"] for r in nb["cost_split"]}
                    orow = {r["key"]: r["per_box"] for r in ob["cost_split"]}
                    if new["spec"]["route"] == "card":                          # cartons price on material
                        self.assertEqual(nb["per_box"], ob["per_box"])
                        continue
                    geo = new["geometry"]
                    want = orow["weight"] * geo["blank_m2"] / geo["net_m2"]
                    self.assertAlmostEqual(nrow["weight"], want, delta=0.011 * geo["blank_m2"] / geo["net_m2"] + 0.005)
                    full = pricing.full_rate_card(rc)
                    exact = geo["blank_m2"] * new["board"]["kg_m2"] * full["selling_rate_per_kg"] / \
                        (1 + full["commercial"]["margin_pct"] / 100)
                    self.assertAlmostEqual(nrow["weight"], exact, delta=0.006)
                    moved += nrow["weight"] > orow["weight"]
        self.assertGreater(moved, 50)


LISTED = ["0427", "0201", "TUCK", "0713", "0215", "0471", "0320"]      # a saved single design list (old card)


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-structure code not found")
class DesignsByMaterial(unittest.TestCase):
    """Designs ticked per box type: old cards with one list keep exactly what they offered and its prices."""

    def test_old_list_cards_price_as_before(self):
        cards = [{**copy.deepcopy(rc), "capability": {**rc["capability"], "designs": LISTED}} for _m, rc in catalog.DEMO_MAKERS]
        jobs = [(sp, rc) for rc in cards for sp in reference_specs() + [s["spec"] for s in catalog.SAMPLE_SPECS]]
        r = subprocess.run([sys.executable, "-c", SNAP_RUNNER], input=json.dumps({"jobs": jobs, "cards": {}}),
                           capture_output=True, text=True, cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=900)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        before = json.loads(r.stdout)["quotes"]
        for (sp, rc), old in zip(jobs, before):
            full = pricing.full_rate_card(rc)                      # the draft the maker page now saves
            for card in (rc, full):
                with self.subTest(spec=sp, maker=rc["profile"]["name"]):
                    self.assertEqual(essentials(pricing.quote(sp, card)), essentials(old))
        rigid = {"R-LID", "R-LIDF", "R-BOOK", "R-DRAW", "R-NECK", "R-FOLD", "R-HINGE", "R-DOOR"}   # Kaveri also makes rigid (demo 8)
        self.assertEqual(set(pricing.maker_designs(cards[0])) - rigid, set(LISTED))

    def test_split_follows_design_materials(self):
        by = pricing.split_designs(LISTED)
        self.assertIn("TUCK", by["carton"])
        for c in by["corrugated"]:
            self.assertIn("corrugated", pricing.designs.materials_of(pricing.designs.get(c)))
        for c in by["carton"]:
            self.assertTrue({"card", "litholam"} & set(pricing.designs.materials_of(pricing.designs.get(c))))

    def test_offered_only_where_ticked(self):
        rc = copy.deepcopy(MAKERS["MK-KAVERI"])
        rc["capability"]["designs_by_material"] = {"corrugated": ["0427"], "carton": ["TUCK"]}
        corr = {"design": "0427", "inner_dims": [250, 180, 80], "quantity": 1000}
        self.assertTrue(pricing.quote(corr, rc)["can_make"])
        self.assertFalse(pricing.quote({**corr, "material": "carton", "backing": "flute", "print_method": "offset"}, rc)["can_make"])
        card = next(s["spec"] for s in catalog.SAMPLE_SPECS if s["id"] == "mono_carton")      # TUCK on card
        self.assertTrue(pricing.quote(card, rc)["can_make"])
        rc["capability"]["designs_by_material"]["carton"] = ["0427"]
        q = pricing.quote(card, rc)
        self.assertFalse(q["can_make"])
        self.assertTrue(any("as mono carton" in c or "this design" in c for c in q["cannot"]))
        self.assertEqual(set(pricing.maker_designs(rc)) - {"R-LID", "R-LIDF", "R-BOOK", "R-DRAW", "R-NECK", "R-FOLD", "R-HINGE", "R-DOOR"}, {"0427"})
        self.assertEqual(pricing.validate_rate_card(rc), [])
        self.assertIn("capability.designs_by_material", pricing.validate_rate_card({"capability": {"designs_by_material": {"x": []}}}))


class Grades(unittest.TestCase):
    G = {"top_gsm": 150, "top_bf": 22, "medium_gsm": 120, "medium_bf": 18, "inner_gsm": 140, "inner_bf": 20}

    def test_fallback_chain(self):
        g = self.G
        self.assertEqual(pricing.grade_layers(g, 3), [(150, 22), (140, 20)])
        self.assertEqual(pricing.grade_layers(g, 5), [(150, 22), (140, 20), (140, 20)])          # middle = inner
        g2 = {**g, "middle_gsm": 100, "middle_bf": 16}
        self.assertEqual(pricing.grade_layers(g2, 7), [(150, 22), (100, 16), (100, 16), (140, 20)])   # 2nd = middle
        g3 = {**g2, "middle2_gsm": 110, "middle2_bf": None}
        self.assertEqual(pricing.grade_layers(g3, 7), [(150, 22), (100, 16), (110, 16), (140, 20)])
        self.assertEqual(pricing.grade_layers(g3, 9), [(150, 22), (100, 16), (110, 16), (110, 16), (140, 20)])

    def test_new_card_default_prices(self):
        rc = with_middle_as({}, "medium")
        q = pricing.quote(TEST_BOX, rc)
        self.assertEqual(q["board"]["gsm"], 788)
        self.assertEqual(q["selected"]["per_box"], 41.16)                 # 42.69 → 42.96 on the default card (research/board-layers/5PLY.md);
        #                                                       per corrugator sheet again (Kasif, 12 Dec)
        self.assertEqual(pricing.quote(TEST_BOX, {})["selected"]["per_box"], 42.69)
        self.assertEqual(pricing.quote({**TEST_BOX, "strength": "heavy"}, rc)["selected"]["per_box"], 56.58)
        full = pricing.full_rate_card(rc)
        for ply in (3, 5, 7, 9):
            b = pricing.board_build(pricing.norm_spec({**TEST_BOX, "ply": ply}, full), full)
            self.assertEqual(b["grade_factor"], 1.0, ply)                 # standard scales sheets by 1 at every ply

    def test_labels(self):
        rc = pricing.full_rate_card(with_middle_as({}, "medium"))
        # 19 Dec (BOARD_FROM_STOCK): labels now start with the BS ("BS x kg/cm² · "); a new card's middle liners (= the flute paper) are kept
        self.assertEqual(pricing.grade_label(rc, "standard", 3), "BS 6.5 kg/cm² · 150/120/150 GSM")
        self.assertEqual(pricing.grade_label(rc, "standard", 5), "5-ply · BS 9.7 kg/cm² · 150/120/120/120/150 GSM")
        self.assertEqual(pricing.grade_text(rc["materials"]["grades"]["heavy"], 5), "200/150/150/150/200 GSM · BF 22/20")

    def test_norm_grade_does_not_inherit_middle(self):
        # 19 Dec (BOARD_FROM_STOCK B9): typed grades (a custom "mine", an old liner_gsm card) are not read; the strengths carry no middle liner
        rc = pricing.full_rate_card({"materials": {"grades": {"standard": {"middle_gsm": 100, "middle_bf": 16},
                                                              "mine": {"top_gsm": 200}}}})
        self.assertNotIn("mine", rc["materials"]["grades"])
        self.assertNotIn("middle_gsm", rc["materials"]["grades"]["standard"])
        self.assertNotIn("middle_gsm", rc["materials"]["grades"]["medium"])
        old = pricing.full_rate_card({"materials": {"liner_gsm": 170, "medium_gsm": 110}})
        self.assertEqual(old["materials"]["grades"]["standard"]["inner_gsm"], 150)
        self.assertNotIn("middle_gsm", old["materials"]["grades"]["standard"])

    def test_validation(self):
        ok = {"materials": {"grades": {"standard": {"middle_gsm": 110, "middle_bf": 18, "middle2_gsm": None}}}}
        self.assertEqual(pricing.validate_rate_card(ok), [])
        # 19 Dec (BOARD_FROM_STOCK B9): typed middle liners are not validated (nothing reads them): even bad ones pass
        for bad in (0, 40, 900, True, "x"):
            rc = {"materials": {"grades": {"standard": {"middle_gsm": bad}}}}
            self.assertEqual([p for p in pricing.validate_rate_card(rc) if "grades" in p], [], bad)
        rc = {"materials": {"grades": {"heavy": {"middle2_bf": 60}}}, "capability": {"plies": [3]}}
        self.assertEqual([p for p in pricing.validate_rate_card(rc) if "grades" in p], [])
        self.assertEqual(pricing.quote({"style": "rsc", "inner_dims": [300, 200, 150]},
                                       {"capability": {"plies": [3]}, **ok})["selected"]["per_box"],
                         pricing.quote({"style": "rsc", "inner_dims": [300, 200, 150]}, {"capability": {"plies": [3]}})
                         ["selected"]["per_box"])                         # 3-ply ignores the middle liner


class NewCard(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        db.UPLOADS = Path(d) / "uploads"
        db.init(Path(d) / "t.db")

    def test_create_writes_middle_equal_to_flute_paper(self):
        r = server.h_maker_create(None, {"name": "New box co"})
        saved = db.maker_get(r["id"])["data"]["materials"]["grades"]
        for k, base in pricing.DEFAULT_RATE_CARD["materials"]["grades"].items():
            for lay in ("middle", "middle2"):
                self.assertEqual(saved[k][f"{lay}_gsm"], base["medium_gsm"], k)
                self.assertEqual(saved[k][f"{lay}_bf"], base["medium_bf"], k)
        # a new card prices with one wastage % of the box cost (13 Dec; before that per-job wastage gave 40.39, simple 5% of sheets 41.43)
        self.assertEqual(db.maker_get(r["id"])["data"]["materials"]["wastage"], {"mode": "cost", "cost_pct": 5})
        # 13 Dec (P2): a new factory starts on every summary. 15 Dec (panel matrix): 38.30 -> 38.47: Packing is its own card (₹0.15 a box typical)
        # instead of starting "inside conversion" (₹0); a saved card on that side keeps ₹0 (pricing.RETIRED_TICKS)
        self.assertEqual(pricing.quote(TEST_BOX, db.maker_get(r["id"])["data"])["selected"]["per_box"], 38.47)
        self.assertEqual(pricing.quote(TEST_BOX, {"materials": {"wastage": {"mode": "dynamic"}}})["selected"]["per_box"],
                         41.9)
        self.assertEqual(pricing.validate_rate_card(db.maker_get(r["id"])["data"]), [])

    def test_create_keeps_a_given_flute_paper(self):
        r = server.h_maker_create(None, {"data": {"materials": {"grades": {"standard": {"medium_gsm": 100}}}}})
        g = db.maker_get(r["id"])["data"]["materials"]["grades"]["standard"]
        self.assertEqual((g["middle_gsm"], g["medium_gsm"]), (100, 100))


class SameFlute(unittest.TestCase):
    def rc(self, flutes, plies=(3, 5, 7)):
        return pricing.full_rate_card({"capability": {"flutes": list(flutes), "plies": list(plies),
                                                      "styles": ["rsc", "mailer", "tray"]}})

    def test_offered_only_without_a_mixed_pair(self):
        self.assertEqual(pricing.board_flutes(self.rc("EBC"), "rsc", 5), ["EB", "BC"])
        self.assertEqual(pricing.board_flutes(self.rc("BC"), "rsc", 7), ["BC"])
        self.assertEqual(pricing.board_flutes(self.rc("B"), "rsc", 5), ["BB"])
        self.assertEqual(pricing.board_flutes(self.rc("C"), "rsc", 7), ["CC"])
        self.assertEqual(pricing.board_flutes(self.rc("E"), "mailer", 5), ["EE"])
        self.assertEqual(pricing.board_flutes(self.rc("EC"), "mailer", 5), ["EE"])

    def test_caliper_and_layers(self):
        rc = self.rc("B")
        q = pricing.quote({"style": "rsc", "inner_dims": [300, 200, 150], "ply": 5, "flute": "BB"}, rc)
        self.assertTrue(q["can_make"], q["cannot"])
        self.assertEqual(q["geometry"]["caliper_mm"], 6.0)
        self.assertEqual([l["role"][:6] for l in q["board"]["layers"] if "flute" in l["role"]], ["B-flut", "B-flut"])
        q7 = pricing.quote({"style": "rsc", "inner_dims": [300, 200, 150], "ply": 7, "flute": "BB"}, rc)
        self.assertTrue(q7["can_make"], q7["cannot"])                    # _flutes: B, B, B (not "BB" three times)
        self.assertEqual(sum("flute" in l["role"] for l in q7["board"]["layers"]), 3)
        self.assertEqual(pricing.board_ladder(self.rc("E"), "mailer")[-1]["flute"], "EE")


class Courier(unittest.TestCase):
    def test_rounds_up(self):
        c = pricing.courier_slab([206, 186, 74], 200)                     # 0.57 kg by volume
        self.assertEqual(c["volume_kg"], 0.57)
        self.assertEqual(c["kg"], 1.0)
        self.assertEqual(pricing.courier_slab([100, 100, 100], 1010)["kg"], 1.5)
        self.assertEqual(pricing.courier_slab([100, 100, 100], 0)["kg"], 0.5)

    def test_trim_hint(self):
        c = pricing.courier_slab([206, 186, 74], 200, [200, 180, 68])
        self.assertEqual(c["trim"]["side"], "height")
        self.assertEqual(c["trim"]["kg"], 0.5)
        o = [206, 186, 74 - c["trim"]["mm"]]
        self.assertLessEqual(o[0] * o[1] * o[2] / 1e3 / 5000, 0.5)
        self.assertIsNone(pricing.courier_slab([206, 186, 74], 200, [200, 180, 68], [200, 180, 66])["trim"])  # too tight
        self.assertIsNone(pricing.courier_slab([206, 186, 74], 700)["trim"])          # weight bills 1 kg anyway

    def test_real_thickness(self):
        c = pricing.courier_for({"style": "rsc", "inner_dims": [300, 200, 150], "ply": 5, "flute": "BC"})
        self.assertEqual(c["outer_mm"][0], 314.0)                          # 300 + 2 × 7 mm, not + 6
        self.assertGreater(c["box_g"], 0)


class OptionalFields(unittest.TestCase):
    KAVERI = MAKERS["MK-KAVERI"]
    CARTON = next(s["spec"] for s in catalog.SAMPLE_SPECS if s["id"] == "mono_carton")

    def price(self, sp, rc, q=None):
        return pricing.quote({**sp, "quantity": q} if q else sp, rc, breaks=[q] if q else None)["selected"]

    def test_plate_unit(self):
        rc = copy.deepcopy(self.KAVERI)
        rc["printing"] = {**rc["printing"], "offset_plate": 400, "offset_plate_unit": "m2"}
        q = pricing.quote(self.CARTON, rc)
        plates = next(o for o in q["selected"]["one_time"] if o["key"] == "plates")
        self.assertEqual(plates["inr"], round(4 * 400 * q["layout"]["sheet_m2"]))
        self.assertIn("printing.offset_plate_unit", pricing.validate_rate_card({"printing": {"offset_plate_unit": "x"}}))

    def test_carton_die(self):
        base = pricing.quote(self.CARTON, self.KAVERI)
        die0 = next(o for o in base["selected"]["one_time"] if o["key"] == "die")["inr"]
        rc = copy.deepcopy(self.KAVERI)
        rc["carton"]["die"] = {"base": 500, "rule_per_inch": None}
        die1 = next(o for o in pricing.quote(self.CARTON, rc)["selected"]["one_time"] if o["key"] == "die")["inr"]
        self.assertEqual(die1, die0 - (1200 - 500))                    # only the fixed part moved
        rc["carton"]["die"] = {"base": 0, "rule_per_inch": 8}
        q = pricing.quote(self.CARTON, rc)
        rule_in = sum(q["geometry"][k + "_m"] for k in ("cut", "crease", "perf")) * pricing.INCH
        die2 = next(o for o in q["selected"]["one_time"] if o["key"] == "die")["inr"]
        self.assertEqual(die2, round(q["layout"]["ups"] * rule_in * 8))
        litho = next(s["spec"] for s in catalog.SAMPLE_SPECS if s["id"] == "litho_mailer")   # card route only
        self.assertEqual(pricing.quote(litho, rc)["selected"], pricing.quote(litho, self.KAVERI)["selected"])

    def test_hand_gluing(self):
        rc = copy.deepcopy(self.KAVERI)
        rc["carton"]["hand_glue_per_box"] = 0.25               # machine: ₹700 set-up + ₹0.22 a box
        small, big = self.price(self.CARTON, rc, 1000), self.price(self.CARTON, rc, 50000)
        self.assertTrue(any(r["op"].startswith("Hand gluing") for r in small["routing"]))        # set-up saved
        self.assertTrue(any(r["op"].startswith("Folder-gluer") for r in big["routing"]))         # machine cheaper
        self.assertLess(small["per_box"], self.price(self.CARTON, self.KAVERI, 1000)["per_box"])
        lock = {**self.CARTON, "design": "0713"}                    # auto-bottom: always the folder-gluer
        self.assertTrue(pricing.quote(lock, rc)["can_make"])
        self.assertFalse(any(r["op"].startswith("Hand") for r in self.price(lock, rc, 1000)["routing"]))

    def test_startup_metres(self):
        rc = copy.deepcopy(MAKERS["MK-VRISHABHA"])
        rc["materials"]["wastage"] = {"mode": "dynamic"}     # start-up metres apply with per-job wastage only
        rc["capability"]["max_sheet_mm"] = [1100, 500]       # one blank a sheet both ways: start-up board on a wide
        #                                                       sheet can tip the plan to a narrower one (8 Dec)
        sp = {"style": "rsc", "inner_dims": [300, 200, 150], "quantity": 1000}
        base = pricing.quote(sp, rc)
        rc["materials"]["startup_m"] = 25
        q = pricing.quote(sp, rc)
        self.assertGreater(q["selected"]["per_box"], base["selected"]["per_box"])
        m2 = 25 * min(q["layout"]["sheet_mm"]) / 1000
        paper = lambda x: next(r["per_box"] for r in x["selected"]["cost_split"] if r["key"] == "paper")
        self.assertAlmostEqual((paper(q) - paper(base)) * 1000, m2 * (q["board"]["inr_m2"] - 16 / 1000 * 30) * 1.03,
                               delta=12)
        flat = {**rc, "materials": {**rc["materials"], "wastage": {"mode": "flat"}}}
        self.assertEqual(pricing.quote(sp, flat)["selected"]["per_box"],
                         pricing.quote(sp, {**flat, "materials": {**flat["materials"], "startup_m": 0}})["selected"]["per_box"])

    def test_light_paper_extra(self):
        sp = {"style": "rsc", "inner_dims": [300, 200, 150], "quantity": 1000}
        rc = {"materials": {"paper_gsm_extra": {"lt120": 0, "lt140": 2}}}
        b = pricing.quote(sp, rc)["board"]
        flute = next(l for l in b["layers"] if "flute" in l["role"])
        liner = next(l for l in b["layers"] if l["role"].startswith("Kraft liner"))
        self.assertEqual(flute["per_kg"], 38 + 2)                       # 120 GSM flat: the 120–139 cell
        self.assertEqual(liner["per_kg"], 38)                           # 150 GSM: no extra
        self.assertGreater(pricing.quote(sp, rc)["selected"]["per_box"], pricing.quote(sp, {})["selected"]["per_box"])


class Display(unittest.TestCase):
    def test_brand_five_ply_label(self):
        import level_board
        d = tempfile.mkdtemp()
        db.UPLOADS = Path(d) / "uploads"
        db.init(Path(d) / "t.db")
        for mid, data in catalog.DEMO_MAKERS:
            db.maker_put(mid, data)
        bid = db.brief_insert({"maker_id": "MK-NANDI", "fields": {k: {"value": v, "source": "user"} for k, v in
                               {"style": "rsc", "inner_dims": [300, 200, 150], "ply": 5, "flute": "BC",
                                "quantity": 1000}.items()}})
        v = level_board.board_view(db.brief_get(bid)["data"], server.H)
        self.assertTrue(v["board"]["grade"].startswith("5-ply · BS 10.3 kg/cm² · 150/120/150/120/150 GSM"), v["board"]["grade"])
        self.assertTrue(v["board"]["gsm_text"].startswith("5-ply · "), v["board"]["gsm_text"])
        self.assertTrue(all(o["label"].startswith("5-ply · ") for o in v["finetune"]["grades"]))
        bv = server.brief_view(db.brief_get(bid))
        self.assertTrue(bv["fields"]["strength"]["text"].startswith("5-ply · "))
        self.assertGreaterEqual(bv["courier"]["kg"], 0.5)


if __name__ == "__main__":
    unittest.main()
