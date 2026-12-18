"""Factory workspace rework: board grades per layer, 9-ply, dynamic wastage, designs the factory makes,
existing dies, ex-works freight and the maker_api endpoints.
Run from quote-studio/:  QS_QUIET=1 python3 -m unittest discover -s backend/tests -v"""
import base64
import copy
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

import catalog  # noqa: E402
import db  # noqa: E402
import level_board  # noqa: E402
import maker_api  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402
import spec  # noqa: E402

H = server.H
NANDI = dict(catalog.DEMO_MAKERS)["MK-NANDI"]
MAILER = {"design": "0427", "inner_dims": [250, 180, 80], "quantity": 1000, "ply": 3, "flute": "E"}
NEW_WASTE = {"wastage": copy.deepcopy(pricing.DEFAULT_RATE_CARD["materials"]["wastage"])}


def fresh_db():
    d = tempfile.mkdtemp()
    db.UPLOADS = Path(d) / "uploads"
    db.init(Path(d) / "t.db")
    for mid, data in catalog.DEMO_MAKERS:
        db.maker_put(mid, data)


def data_url(mime, raw):
    return f"data:{mime};base64," + base64.b64encode(raw).decode()


def die_line(q):
    return next(o for o in q["selected"]["one_time"] if o["key"] == "die")


class Grades(unittest.TestCase):
    def test_legacy_liner_keys_keep_their_price(self):
        # 19 Dec (BOARD_FROM_STOCK B9): typed grades (old liner_gsm keys or new top/inner keys) are not read; both price as the strength is built
        old = {"materials": {"grades": {"heavy": {"liner_gsm": 230, "liner_bf": 25, "medium_gsm": 150, "medium_bf": 20}}}}
        new = {"materials": {"grades": {"heavy": {"top_gsm": 230, "top_bf": 25, "inner_gsm": 230, "inner_bf": 25,
                                                  "medium_gsm": 150, "medium_bf": 20}}}}
        g = pricing.full_rate_card(old)["materials"]["grades"]["heavy"]
        self.assertEqual((g["top_gsm"], g["inner_gsm"], g["top_bf"], g["inner_bf"]), (200, 200, 22, 22))
        self.assertNotIn("liner_gsm", g)
        sp = {**MAILER, "strength": "heavy"}
        self.assertEqual(pricing.quote(sp, old)["selected"]["landed_per_box"],
                         pricing.quote(sp, new)["selected"]["landed_per_box"])
        self.assertEqual(pricing.quote(sp, old)["selected"]["landed_per_box"],
                         pricing.quote(sp, {})["selected"]["landed_per_box"])

    def test_top_and_inner_liner_differ(self):
        # 19 Dec (BOARD_FROM_STOCK B9): a typed "export" grade is gone; the same board is typed for one job (Quote a job custom grade)
        f = {**MAILER, "ply": 5, "flute": "BC", "strength": pricing.JOB_GRADE,
             "custom_grade": {"top": [200, 28], "medium": [150, 20], "middle": [150, 18], "medium2": [150, 20], "inner": [150, 18]}}
        q = pricing.quote(f, pricing.with_job_grade({}, f))
        liners = [l for l in q["board"]["layers"] if "Kraft liner" in l["role"]]
        self.assertEqual([l["gsm"] for l in liners], [200, 150, 150])
        self.assertEqual(liners[0]["bf"], 28)
        self.assertIn("200/150/150 gsm", q["board"]["label"].lower())         # grades are named by their papers
        std = pricing.quote({**MAILER, "ply": 5, "flute": "BC"}, {})
        self.assertGreater(q["selected"]["landed_per_box"], std["selected"]["landed_per_box"])

    def test_any_number_of_grades_and_unknown_grade_falls_back(self):
        # 19 Dec (BOARD_FROM_STOCK B9): typed grade keys (g0..g7) are not read: the four strengths are all a factory offers
        rc = pricing.full_rate_card({"materials": {"grades": {f"g{i}": {"top_gsm": 120 + 10 * i} for i in range(8)}}})
        self.assertEqual(len(pricing.grades_offered(rc)), 4)
        self.assertEqual(pricing.norm_spec({"strength": "nope"}, rc)["strength"], "standard")
        self.assertEqual(pricing.norm_spec({"strength": "g3"}, rc)["strength"], "standard")

    def test_top_paper(self):
        # 19 Dec (BOARD_FROM_STOCK B9): a white-top / duplex outside comes from outside_face in the spec, not a grade's top_paper
        for face, rate_key in (("white_top", "white_top_per_kg"), ("duplex_grey", "duplex_grey_per_kg")):     # 16 Dec (C4): duplex at its own price
            rc = pricing.full_rate_card({"capability": {"outside_faces": ["kraft", face]}, "materials": {"duplex_grey_per_kg": 41}})
            b = pricing.board_build(pricing.norm_spec({**MAILER, "outside_face": face}, rc), rc)
            self.assertEqual(b["layers"][0]["per_kg"], rc["materials"][rate_key])
            self.assertEqual(pricing.board_layers(b)[0]["colour"], "white")

    def test_spec_accepts_factory_grade_keys(self):
        self.assertEqual(spec.clean("strength", "custom_1"), "custom_1")
        self.assertEqual(spec.clean("strength", "heavy"), "heavy")
        with self.assertRaises(ValueError):
            spec.clean("strength", "Not a key!")

    def test_validation_checks_custom_grades(self):
        # 19 Dec (BOARD_FROM_STOCK B9): typed grades are not validated any more (nothing reads them): they pass
        self.assertEqual(pricing.validate_rate_card({"materials": {"grades": {"x": {"top_gsm": 20}, "Bad Key": {}}}}), [])


class BoardLevel(unittest.TestCase):
    def setUp(self):
        fresh_db()
        rc = copy.deepcopy(NANDI)
        rc["capability"]["plies"] = [3, 5, 7, 9]
        db.maker_put("MK-GRADE", rc)

    def _brief(self, **sets):
        b = server.h_brief_create(None, {"maker": "MK-GRADE"})
        server.h_brief_config_set((b["id"],), {"set": {"design": "0201", "inner_dims": [400, 300, 300],
                                                       "quantity": 1000, **sets}, "lite": True})
        return server.get_brief(b["id"])["data"]

    def test_l3_lists_factory_grades_with_gsm(self):
        # 19 Dec (BOARD_FROM_STOCK B2): the four strengths only (a typed "export" grade is gone); labels carry BS and papers
        v = level_board.board_view(self._brief(), H)
        g = {o["value"]: o for o in v["finetune"]["grades"]}
        self.assertEqual(list(g), ["standard", "medium", "heavy", "extra_heavy"])
        self.assertEqual(g["standard"]["label"], "BS 6.5 kg/cm² · 150/120/150 GSM")
        self.assertIn("BF 18", g["standard"]["desc"])
        self.assertIsNotNone(g["standard"]["price"])

    def test_l3_offers_9_ply(self):
        v = level_board.board_view(self._brief(), H)
        plies = {o["value"]: o for o in v["finetune"]["plies"]}
        self.assertIn(9, plies)
        self.assertEqual(plies[9]["wall"], "Quad wall")
        v9 = level_board.board_view(self._brief(ply=9, flute="BC", strength="standard"), H)
        self.assertEqual(v9["board"]["caliper_mm"], pricing.CALIPER_9PLY)
        # named at its ply (research/structure item 1): the whole layup; 19 Dec (BOARD_FROM_STOCK): now with its BS
        self.assertEqual(v9["board"]["grade"], "9-ply · BS 17.8 kg/cm² · 150/120/150/120/150/120/150/120/150 GSM")


class NinePly(unittest.TestCase):
    RC = {"capability": {"plies": [3, 5, 7, 9], "styles": ["rsc"]}}
    SP = {"style": "rsc", "inner_dims": [500, 400, 400], "ply": 9, "flute": "BC", "quantity": 500}

    def test_board_and_caliper(self):
        s = pricing.norm_spec(self.SP)
        self.assertEqual(s["ply"], 9)
        self.assertEqual(pricing.norm_spec({**self.SP, "flute": "E"})["flute"], "BC")
        self.assertEqual(pricing.default_flute("rsc", [500, 400, 400], 9), "BC")
        q = pricing.quote(self.SP, self.RC)
        self.assertTrue(q["can_make"], q["cannot"])
        layers = q["board"]["layers"]
        self.assertEqual(sum("liner" in l["role"].lower() for l in layers), 5)
        self.assertEqual(sum("takeup" in l for l in layers), 4)
        self.assertEqual(q["geometry"]["caliper_mm"], pricing.CALIPER_9PLY)
        q7 = pricing.quote({**self.SP, "ply": 7}, {"capability": {"plies": [7], "styles": ["rsc"]}})
        self.assertGreater(q["selected"]["per_box"], q7["selected"]["per_box"])
        self.assertEqual(spec.clean("ply", 9), 9)

    def test_factory_without_9_ply_cannot(self):
        q = pricing.quote(self.SP, {"capability": {"plies": [3, 5, 7], "styles": ["rsc"]}})
        self.assertIn("Does not make 9-ply board", q["cannot"])

    def test_options_and_ladder(self):
        rc = pricing.full_rate_card({**self.RC, "capability": {**self.RC["capability"], "flutes": ["B", "C"]}})
        self.assertIn(9, pricing.board_options(rc, "rsc")["plies"])
        self.assertIn(9, [r["ply"] for r in pricing.board_ladder(rc, "rsc")])


class Wastage(unittest.TestCase):
    def test_old_card_keeps_flat_pct(self):
        rc = {"materials": {"wastage_pct": 7}}
        q = pricing.quote({**MAILER, "quantity": 2000}, rc)
        sel = q["selected"]
        self.assertEqual(sel["wastage"]["mode"], "flat")
        self.assertEqual(sel["sheets"], math.ceil(2000 / q["layout"]["ups"] * 1.07))
        self.assertTrue(any("Wastage: 7%" in line for line in q["explain"]))

    def test_dynamic_setup_and_running(self):
        rc = {"materials": NEW_WASTE, "capability": {"print_methods": ["none", "flexo"], "max_colours": 3,
                                                     "finishes": ["none", "gloss_lam"]}}
        sp = {**MAILER, "print_method": "flexo", "print_colours": 2, "finish": "gloss_lam"}
        q = pricing.quote(sp, rc)
        w = q["selected"]["wastage"]
        ss = NEW_WASTE["wastage"]["setup_sheets"]
        self.assertEqual(w["mode"], "dynamic")
        self.assertEqual(w["setup_sheets"], ss[q["route"]] + 2 * ss["flexo_per_colour"] + ss["lamination"])
        rp = NEW_WASTE["wastage"]["run_pct"]
        self.assertAlmostEqual(w["run_pct"], rp["flexo"] + rp[w["die"]])
        self.assertEqual(q["selected"]["sheets"],
                         math.ceil(1000 / q["layout"]["ups"] * (1 + w["run_pct"] / 100)) + w["setup_sheets"])
        text = f"Wastage: {w['setup_sheets']} set-up sheets + {w['run_pct']:g}% running"
        self.assertTrue(any(text in line for line in q["explain"]))
        self.assertIn(text, q["routing"][0]["note"])
        self.assertTrue(any("set-up sheets" in r["note"] for r in q["routing"][1:]))
        q1 = pricing.quote({**sp, "print_colours": 1}, rc)
        self.assertEqual(q["selected"]["sheets"] - q1["selected"]["sheets"], ss["flexo_per_colour"])

    def test_plain_slotted_and_complex_die(self):
        rc = {"materials": NEW_WASTE}
        q = pricing.quote({"style": "rsc", "inner_dims": [300, 200, 150], "quantity": 1000}, rc)
        w = q["selected"]["wastage"]
        self.assertEqual(q["route"], "slot_crease")
        self.assertEqual((w["setup_sheets"], w["run_pct"]), (10, 2.0))
        geo = {"rule_m": 3, "blank_m2": 0.3, "cutouts": 2, "perf_m": 0}
        self.assertTrue(pricing.complex_die(geo))
        self.assertFalse(pricing.complex_die({**geo, "cutouts": 0}))
        self.assertTrue(pricing.complex_die({**geo, "cutouts": 0, "rule_m": 9}))


class DesignsAndUses(unittest.TestCase):
    def test_designs_list_is_honoured(self):
        rc = {"capability": {"styles": ["mailer", "rsc"], "designs": ["0201"]}}
        q = pricing.quote(MAILER, rc)
        self.assertFalse(q["can_make"])
        self.assertTrue(any(c.startswith("Does not make this design") for c in q["cannot"]))
        self.assertTrue(pricing.quote({**MAILER, "design": "0201", "inner_dims": [300, 200, 150]}, rc)["can_make"])
        self.assertTrue(pricing.quote(MAILER, {"capability": {"styles": ["mailer"]}})["can_make"])   # no list: old card

    def test_maker_uses_and_designs(self):
        u = pricing.maker_uses({"capability": {"uses": ["gift", "courier", "bogus"], "categories": ["food"]}})
        self.assertEqual(u, {"uses": ["courier", "gift"], "categories": ["food"]})
        self.assertEqual(pricing.maker_uses({})["uses"], list(pricing.USES))
        derived = pricing.maker_designs(NANDI)
        self.assertIn("0201", derived)
        self.assertEqual(pricing.maker_designs({"capability": {"designs": ["0427", "XXXX"]}}), ["0427"])


class Dies(unittest.TestCase):
    RC = {"capability": {"styles": ["mailer"]},
          "dies": [{"id": "DIE-AAAA", "design": "0427", "inner_mm": [182, 248, 81], "flute": "E", "ups": None}]}

    def test_existing_die_not_charged(self):
        q = pricing.quote(MAILER, self.RC)
        self.assertEqual(q["die_reuse"]["id"], "DIE-AAAA")
        d = die_line(q)
        self.assertEqual(d["inr"], 0)
        self.assertTrue(d["existing"])
        self.assertIn("existing", d["label"])
        self.assertIn("Uses your existing die DIE-AAAA", q["notes"])
        new = pricing.quote(MAILER, {"capability": {"styles": ["mailer"]}})
        self.assertGreater(die_line(new)["inr"], 0)
        self.assertNotIn("die_reuse", new)
        self.assertLess(q["terms"]["lead_days"], new["terms"]["lead_days"] + 1)

    def test_die_must_match(self):
        far = copy.deepcopy(self.RC)
        far["dies"][0]["inner_mm"] = [250, 184, 80]                           # 4 mm off on one side
        self.assertNotIn("die_reuse", pricing.quote(MAILER, far))
        other = copy.deepcopy(self.RC)
        other["dies"][0]["design"] = "0426"
        self.assertNotIn("die_reuse", pricing.quote(MAILER, other))
        thick = copy.deepcopy(self.RC)
        thick["dies"][0]["flute"] = "C"                                        # 4 mm board vs 1.5 mm
        self.assertNotIn("die_reuse", pricing.quote(MAILER, thick))
        close = copy.deepcopy(self.RC)
        close["dies"][0]["flute"] = "F"                                        # 1.0 mm vs 1.5 mm: within 1 mm
        self.assertIn("die_reuse", pricing.quote(MAILER, close))
        ups = copy.deepcopy(self.RC)
        ups["dies"][0]["ups"] = 7                                              # laid out for another sheet
        self.assertNotIn("die_reuse", pricing.quote(MAILER, ups))


class Freight(unittest.TestCase):
    def test_early_freight_shape_stays_ex_works(self):
        """A card saved with the early {"mode": ...} freight shape was never priced: it still prices ex-works.
        (FIXES_SPEC B10 added zone rates with a new shape, tested in test_fixes.py.)"""
        q = pricing.quote({**MAILER, "pincode": "600001"}, {"profile": {"pincode": "560058"},
                                                            "commercial": {"freight": {"mode": "per_kg", "national": 12}}})
        t, sel = q["terms"], q["selected"]
        self.assertIsNone(t["freight"])
        self.assertIn("at actuals", t["freight_basis"])
        self.assertIn("dispatch", t["freight_basis"])
        self.assertEqual(t["total_before_gst"], round(sel["order_value"] + sel["one_time_total"]))
        self.assertTrue(all(pricing.DEFAULT_RATE_CARD["commercial"]["freight"][z] is None for z in pricing.FREIGHT_ZONES))


class MakerApi(unittest.TestCase):
    def setUp(self):
        fresh_db()

    def test_design_file_upload(self):
        pdf = data_url("application/pdf", b"%PDF-1.4\n%fake\n")
        r = maker_api.h_file_add(("MK-NANDI",), {"name": "C:\\docs\\our-boxes.pdf", "data_url": pdf}, H)
        f = r["data"]["capability"]["design_files"][-1]
        self.assertEqual((f["name"], f["status"]), ("our-boxes.pdf", "new"))
        self.assertTrue((db.UPLOADS / f["url"].split("/")[-1]).is_file())
        png = data_url("image/png", b"\x89PNG\r\n\x1a\n" + b"0" * 20)
        r = maker_api.h_file_add(("MK-NANDI",), {"name": "box.png", "data_url": png}, H)
        self.assertEqual(len(r["data"]["capability"]["design_files"]), 2)
        for bad in (data_url("application/pdf", b"not a pdf"), data_url("text/plain", b"hi"), "nonsense"):
            with self.assertRaises(server.ApiError):
                maker_api.h_file_add(("MK-NANDI",), {"name": "x", "data_url": bad}, H)
        orig = maker_api.MAX_FILE
        maker_api.MAX_FILE = 10
        try:
            with self.assertRaises(server.ApiError):
                maker_api.h_file_add(("MK-NANDI",), {"name": "big.pdf", "data_url": pdf}, H)
        finally:
            maker_api.MAX_FILE = orig

    def test_dies_add_and_delete(self):
        pdf = data_url("application/pdf", b"%PDF-1.4\n")
        r = maker_api.h_die_add(("MK-FOLDWELL",), {"design": "0427", "inner_mm": [250, 180, 80], "flute": "e",
                                                   "ups": "2", "client": "Acme", "file": {"name": "d.pdf",
                                                                                          "data_url": pdf}}, H)
        die = r["data"]["dies"][-1]
        self.assertTrue(die["id"].startswith("DIE-"))
        self.assertEqual((die["flute"], die["ups"], die["kind"]), ("E", 2, "flat"))
        self.assertTrue(die["file_url"].startswith("/uploads/"))
        for bad in ({"design": "nope", "inner_mm": [1, 2, 3]}, {"design": "0427", "inner_mm": [250, 180]},
                    {"design": "0427", "inner_mm": [250, 180, 80], "ups": 0},
                    {"design": "0427", "inner_mm": [250, 180, 80], "flute": "Z"}):
            with self.assertRaises(server.ApiError):
                maker_api.h_die_add(("MK-FOLDWELL",), bad, H)
        r = maker_api._die_delete(("MK-FOLDWELL", die["id"]), {}, H)
        self.assertEqual(r["data"]["dies"], [])
        with self.assertRaises(server.ApiError):
            maker_api._die_delete(("MK-FOLDWELL", die["id"]), {}, H)

    def test_designs_for_maker(self):
        r = maker_api.h_designs(("MK-VRISHABHA",), {}, H)                     # slotter only, no die-cutting
        self.assertEqual(r["mode"], "derived")
        rows = {d["code"]: d for f in r["families"] for d in f["designs"]}
        self.assertTrue(rows["0201"]["can_make"])
        self.assertFalse(rows["0427"]["can_make"])
        self.assertEqual(rows["0427"]["why"], "Needs die-cutting")
        for k in ("code", "name", "summary", "art_recipe", "art_dims", "base", "cut", "can_make", "why"):
            self.assertIn(k, rows["0201"])

    def test_routes_registered(self):
        paths = {(m, rx) for m, rx, _ in maker_api.ROUTES}
        self.assertIn(("POST", r"/api/makers/([\w-]+)/files"), paths)
        self.assertIn(("DELETE", r"/api/makers/([\w-]+)/dies/([\w-]+)"), paths)
        self.assertIn(("GET", r"/api/makers/([\w-]+)/designs"), paths)


if __name__ == "__main__":
    unittest.main()
