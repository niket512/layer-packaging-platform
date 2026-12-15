"""FACTORY_SCREEN_MATRIX (17 Dec): Save draft (F1), Factory and Quotation published separately (F11), what each page needs, the
assumptions a quote rests on (N2), colours and Pantone per print method (F3)."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_publish import HttpCase, Env  # noqa: E402

import catalog  # noqa: E402
import pricing  # noqa: E402

KEY = "admin-secret-123"
ADMIN = {"X-Admin-Key": KEY}


def factory_answers(d):
    d = copy.deepcopy(d)
    d["profile"].update(contact="Ravi", city="Pune", pincode="411001")
    c = d["capability"]
    c.update(materials=["corrugated"], max_sheet_mm=[1600, 1200], corr_sheets_mode="range")
    d.setdefault("geometry", {})["min_sheet_mm"] = [300, 200]
    return d


def price_answers(d):
    d = copy.deepcopy(d)
    d["materials"]["paper_bf"] = {k: 32 for k in (d["materials"].get("paper_bf") or {"18": 0, "20": 0})}
    d.setdefault("commercial", {}).update(margin_pct=12, charges_tools=True)
    d.setdefault("making", {})["conversion_per_kg"] = 12
    return d


class Publish(HttpCase):
    def new(self):
        code, f = self.jreq("POST", "/api/admin/makers", {"name": "Screen Test", "phone": "9000012345"}, ADMIN)
        self.assertEqual(code, 200, f)
        code, h, _ = self.req("POST", "/api/f/login", {"slug": f["slug"], "password": f["new_password"]})
        me = {"Cookie": h["Set-Cookie"].split(";", 1)[0]}
        code, card = self.jreq("GET", f"/api/makers/{f['id']}", headers=me)
        d = copy.deepcopy(card["data"])
        for p, v in card.get("blank") or []:
            o = d
            for k in p[:-1]:
                o = o.setdefault(k, {}) if not isinstance(o.get(k), dict) else o[k]
            o[p[-1]] = v
        return f, me, d

    def test_factory_publishes_on_its_own_then_prices_open_the_brand_link(self):
        with Env(ADMIN_KEY=KEY):
            f, me, d = self.new()
            code, out = self.jreq("PUT", f"/api/makers/{f['id']}", {"data": price_answers(d), "part": "quote"}, me)
            self.assertEqual(code, 400)                                       # prices before the factory: refused
            self.assertIn("Factory", out["error"])
            fd = factory_answers(d)
            code, out = self.jreq("PUT", f"/api/makers/{f['id']}", {"data": fd, "part": "factory"}, me)
            self.assertEqual(code, 200, out)
            self.assertFalse(out["rates_set"])                                # brands see nothing yet
            self.assertIn("factory", out["published_parts"])
            self.assertEqual(out["data"]["profile"]["city"], "Pune")
            code, out = self.jreq("PUT", f"/api/makers/{f['id']}", {"data": price_answers(fd), "part": "quote"}, me)
            self.assertEqual(code, 200, out)
            self.assertTrue(out["rates_set"])
            self.assertEqual(out["data"]["commercial"]["margin_pct"], 12)

    def test_a_page_publish_never_changes_the_other_page(self):
        with Env(ADMIN_KEY=KEY):
            f, me, d = self.new()
            fd = factory_answers(d)
            self.jreq("PUT", f"/api/makers/{f['id']}", {"data": fd, "part": "factory"}, me)
            code, out = self.jreq("PUT", f"/api/makers/{f['id']}", {"data": price_answers(fd), "part": "quote"}, me)
            draft = copy.deepcopy(out["data"])
            draft["profile"]["city"] = "Mumbai"                                # a Factory edit
            draft["commercial"]["margin_pct"] = 20                            # a Quotation edit
            code, out = self.jreq("PUT", f"/api/makers/{f['id']}", {"data": draft, "part": "quote"}, me)
            self.assertEqual((out["data"]["profile"]["city"], out["data"]["commercial"]["margin_pct"]), ("Pune", 20))
            code, out = self.jreq("PUT", f"/api/makers/{f['id']}", {"data": draft, "part": "factory"}, me)
            self.assertEqual((out["data"]["profile"]["city"], out["data"]["commercial"]["margin_pct"]), ("Mumbai", 20))

    def test_hidden_blank_prices_for_a_box_type_not_made_never_refuse(self):
        with Env(ADMIN_KEY=KEY):
            f, me, d = self.new()
            fd = factory_answers(d)
            self.jreq("PUT", f"/api/makers/{f['id']}", {"data": fd, "part": "factory"}, me)
            q = price_answers(fd)
            for t in ("1.5", "2.0"):
                q.setdefault("rigid", {}).setdefault("greyboard", {}).setdefault(t, {"gsm": 950})["per_kg"] = None
            code, out = self.jreq("PUT", f"/api/makers/{f['id']}", {"data": q, "part": "quote"}, me)
            self.assertEqual(code, 200, out)                                   # corrugated only: the rigid rows are hidden
            self.assertTrue(out["rates_set"])

    def test_save_draft_comes_back_on_the_link(self):
        with Env(ADMIN_KEY=KEY):
            f, me, d = self.new()
            d["profile"]["city"] = "Nashik"
            code, out = self.jreq("POST", f"/api/makers/{f['id']}/draft", {"data": d}, me)
            self.assertEqual(code, 200, out)
            code, card = self.jreq("GET", f"/api/makers/{f['id']}", headers=me)
            self.assertEqual(card["draft"]["data"]["profile"]["city"], "Nashik")
            self.assertFalse(card["rates_set"])                               # a draft is never live


class Rules(unittest.TestCase):
    def test_factory_needed_only_on_its_page(self):
        raw = {"capability": {"materials": ["corrugated"]}}
        self.assertTrue(all(catalog.path_view(p) == "factory" for p, _ in catalog.needed_for_part(raw, "factory")))
        self.assertIn("commercial.margin_pct", [p for p, _ in catalog.needed_for_part(raw, "quote")])

    def test_assumptions_listed_for_the_quote(self):
        raw = {"capability": {"materials": ["corrugated"], "flute_combos": []}, "operations": {k: {"offered": False} for k in catalog.CORR_CUTTERS + catalog.CORR_JOINERS}}
        labels = [a["label"] for a in catalog.assumptions(raw, "corrugated")]
        for want in ("Your corrugated board", "Wall construction", "Machines you run", "Glue flap"):
            self.assertIn(want, labels)

    def test_unanswered_stays_unanswered_on_the_form(self):
        raw = {"capability": {"materials": ["rigid"], "flute_combos": []}, "published_parts": {"factory": 1}}
        f = pricing.card_for_form(raw)
        self.assertEqual((f["capability"]["flute_combos"], f["rigid"]["cut_methods"], f["capability"]["rigid"]["make"]), ([], None, None))
        labels = [a["label"] for a in catalog.assumptions(f, "rigid")]
        self.assertIn("Cutting machines", labels)
        self.assertIn("Made by", labels)
        self.assertEqual(pricing.full_rate_card(f)["rigid"]["cut_methods"], ["board", "flat"])        # priced as before

    def test_no_cutter_ticked_is_assumed_for_rigid_and_flute_cartons(self):
        rg = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        rg["capability"]["materials"] = ["rigid"]
        rg.setdefault("rigid", {})["cut_methods"] = []
        self.assertIn("rigid", pricing.machines_assumed(pricing.full_rate_card(rg)))
        q = pricing.quote({"design": "R-LID", "material": "rigid", "inner_dims": [200, 150, 75], "quantity": 1000}, rg)
        self.assertTrue(q["can_make"], q.get("cannot"))
        self.assertIn("Cutting machines", [a["label"] for a in catalog.assumptions(rg, "rigid")])
        fc = {"capability": {"materials": ["carton"], "carton_backings": ["flute"]}, "operations": {k: {"offered": False} for k in pricing.CORR_CUT_OPS}}
        self.assertIn("flute_carton", pricing.machines_assumed(pricing.full_rate_card(fc)))
        self.assertIn("Die punching, cartons on flute", [a["label"] for a in catalog.assumptions(fc, "carton")])

    def test_colours_and_pantone_per_method(self):
        k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        k["capability"]["max_colours_by_method"] = {"corrugated": {"flexo": 2}}
        rsc = {"style": "rsc", "inner_dims": [250, 180, 80], "ply": 3, "quantity": 2000, "print_method": "flexo"}
        self.assertTrue(pricing.quote({**rsc, "print_colours": 2}, k)["can_make"])
        self.assertIn("Prints up to 2 colours", pricing.quote({**rsc, "print_colours": 3}, k)["cannot"])
        k["capability"]["max_colours_by_method"] = {"corrugated": {"flexo": "x"}}
        self.assertIn("capability.max_colours_by_method", pricing.validate_rate_card(k))


if __name__ == "__main__":
    unittest.main()
