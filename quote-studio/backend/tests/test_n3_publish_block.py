"""Phase N3 (SONNET_PLAN_LOCAL_AND_NEW_FACTORY): a new factory stores its needed numbers blank and cannot publish until they are in; check
fields stay blank and price on our typical value; a factory that has published is never blocked. Run from quote-studio/backend:
QS_QUIET=1 python3 -m unittest discover -s tests -q"""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_publish import HttpCase, Env  # noqa: E402  (also sets sys.path and the env)

import catalog  # noqa: E402
import pricing  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
JS = (ROOT / "web" / "maker" / "maker.js").read_text()
KEY = "admin-secret-123"
ADMIN = {"X-Admin-Key": KEY}
RSC = {"design": "0201", "material": "corrugated", "inner_dims": [300, 200, 150], "quantity": 1000, "ply": 3, "flute": "B", "print_method": "none"}


def new_raw():
    raw = {"profile": {"name": "Domi", "phone": "+919876543210"}}
    pricing.new_card_papers(raw)
    return raw


def answered(raw):
    """What the page sends once the factory has typed every needed answer of a corrugated factory on reels."""
    raw = copy.deepcopy(raw)
    raw["profile"].update(contact="Ravi", city="Pune", pincode="411001")
    raw["materials"]["paper_bf"] = {"16": 36, "18": 38, "20": 41, "22": 44, "24": 47}
    raw["materials"]["starch_per_kg"] = 30
    raw["making"] = {"corrugation_by_qty": [{"min_qty": 1, "per_kg": 8}]}
    raw["commercial"] = {"margin_pct": 15, "charges_tools": True}           # 15 Dec (Factory matrix D3): plates and die, every type
    raw["capability"] = {"materials": ["corrugated"], "flute_combos": ["B"], "board_make": "auto", "print_methods": ["none", "flexo"],
                         "finishes": ["none"], "inserts": True, "max_colours": 2,
                         "finishes_by_type": {"corrugated": ["none"]}, "inserts_by_type": {"corrugated": ["partition"]},   # D1: per box type
                         "max_sheet_mm": [1600, 1200],                 # 16 Dec (SHEETS_MATRIX decision 2): the largest sheet is the factory's own
                         "outside_faces": ["kraft"], "inside_faces": ["kraft"], "corr_sheets_mode": "range"}     # 16 Dec (DUPLEX_KINDS): a new factory's papers start as brown kraft; 17 Dec: sheets
    raw.setdefault("geometry", {})["min_sheet_mm"] = [300, 200]
    raw["board_source"] = "reels"
    return raw


class Rules(unittest.TestCase):
    def test_a_new_card_stores_the_bf_rows_without_prices_and_still_prices(self):
        raw = new_raw()
        self.assertEqual(raw["materials"]["paper_bf"], {b: None for b in ("14", "16", "18", "20", "22", "24", "26", "28", "30", "35")})
        q = pricing.quote(RSC, raw)
        self.assertTrue(q["can_make"])                                   # a blank prices on our typical values
        self.assertGreater(q["breaks"][0]["per_box"], 0)

    def test_a_corrugation_row_with_no_rate_prices_on_the_default(self):
        raw = new_raw()
        raw["making"] = {"corrugation_by_qty": [{"min_qty": 1, "per_kg": None}]}
        a = pricing.quote(RSC, raw)["breaks"][0]["per_box"]
        self.assertEqual(a, pricing.quote(RSC, new_raw())["breaks"][0]["per_box"])

    def test_the_needed_list_for_a_fresh_card(self):
        need = {p for p, _ in catalog.onboarding_needed(new_raw())}
        for p in ("profile.contact", "profile.city", "profile.pincode", "materials.paper_bf", "commercial.margin_pct",
                  "capability.max_sheet_mm", "geometry.min_sheet_mm", "capability.corr_sheets_mode"):      # 17 Dec: the sheets are needed
            self.assertIn(p, need, p)
        for p in ("materials.starch_per_kg", "making.corrugation_by_qty", "capability.flute_combos", "board_source"):     # assumed when blank
            self.assertNotIn(p, need, p)
        self.assertNotIn("board_rates.ply_3", need)                      # only when it buys sheets
        self.assertNotIn("carton.boards", need)                          # only when it makes mono cartons on card

    def test_once_answered_nothing_is_needed(self):
        self.assertEqual(catalog.onboarding_needed(answered(new_raw())), [])

    def test_each_answer_is_checked(self):
        for path, bad in (("commercial.margin_pct", None), ("profile.city", " "), ("materials.paper_bf", {"16": None, "18": None})):     # 20 Dec: one BF priced is enough; none priced is still needed
            raw = answered(new_raw())
            d = raw
            ks = path.split(".")
            for k in ks[:-1]:
                d = d[k]
            d[ks[-1]] = bad
            self.assertIn(path, {p for p, _ in catalog.onboarding_needed(raw)}, path)

    def test_sheets_and_cartons_add_their_own_needed_prices(self):
        raw = answered(new_raw())
        raw["board_source"] = "sheets"
        self.assertIn("board_rates.ply_3", {p for p, _ in catalog.onboarding_needed(raw)})
        raw = answered(new_raw())
        raw["capability"]["materials"] = ["corrugated", "carton"]
        raw["capability"]["carton_backings"] = ["card"]
        self.assertIn("carton.boards", {p for p, _ in catalog.onboarding_needed(raw)})
        raw["carton"] = {"boards": {"gd2": {"offered": True, "per_kg": 40, "gsm": [300]}}}
        self.assertNotIn("carton.boards", {p for p, _ in catalog.onboarding_needed(raw)})

    def test_the_blank_list_names_what_the_page_blanks(self):
        bl = {".".join(ks): repl for ks, repl in catalog.blank_paths(new_raw())}
        self.assertEqual(bl["materials.paper_bf"], {b: None for b in ("14", "16", "18", "20", "22", "24", "26", "28", "30", "35")})
        self.assertEqual(bl["making.corrugation_by_qty"], [{"min_qty": 1, "per_kg": None}])
        for p in ("commercial.margin_pct", "materials.starch_per_kg", "printing.flexo_makeready", "operations.die_cut.setup"):
            self.assertIn(p, bl, p)
        self.assertNotIn("commercial.margin_pct", {".".join(k) for k, _ in catalog.blank_paths(answered(new_raw()))})


class Server(HttpCase):
    def make(self):
        code, f = self.jreq("POST", "/api/admin/makers", {"name": "Domi Packaging", "phone": "98765 43211"}, ADMIN)
        self.assertEqual(code, 200, f)
        return f

    def signin(self, f):
        code, h, body = self.req("POST", "/api/f/login", {"slug": f["slug"], "password": f["new_password"]})
        self.assertEqual(code, 200, body)
        return {"Cookie": h["Set-Cookie"].split(";", 1)[0]}

    def test_get_lists_the_blank_numbers_until_the_first_publish(self):
        with Env(ADMIN_KEY=KEY):
            f = self.make()
            me = self.signin(f)
            code, m = self.jreq("GET", f"/api/makers/{f['id']}", headers=me)
            self.assertIn(["commercial", "margin_pct"], [ks for ks, _ in m["blank"]])
            self.assertEqual(m["data"]["commercial"]["margin_pct"], 15, "the form still carries our typical value")

    def test_a_first_publish_is_refused_with_the_list_then_accepted(self):
        with Env(ADMIN_KEY=KEY):
            f = self.make()
            me = self.signin(f)
            _, m = self.jreq("GET", f"/api/makers/{f['id']}", headers=me)
            data = answered(new_raw())
            data["profile"]["name"] = "Domi Packaging"
            blank = copy.deepcopy(data)
            blank["commercial"]["margin_pct"] = None
            blank["materials"]["paper_bf"] = {k: None for k in blank["materials"]["paper_bf"]}      # 20 Dec: none priced (one is enough)
            code, out = self.jreq("PUT", f"/api/makers/{f['id']}", {"data": blank, "first_publish": True}, me)
            self.assertEqual(code, 400)
            self.assertEqual(sorted(out["fields"]), ["commercial.margin_pct", "materials.paper_bf"])
            self.assertIn("Margin", out["error"])
            code, out = self.jreq("PUT", f"/api/makers/{f['id']}", {"data": data, "first_publish": True}, me)
            self.assertEqual((code, out["rates_set"]), (200, True), out)
            self.assertNotIn("blank", out, "after the first publish nothing is blank")

    def test_only_the_pages_first_publish_is_checked(self):
        with Env(ADMIN_KEY=KEY):
            f = self.make()
            me = self.signin(f)
            _, m = self.jreq("GET", f"/api/makers/{f['id']}", headers=me)
            code, out = self.jreq("PUT", f"/api/makers/{f['id']}", {"data": m["data"]}, me)      # an API client, no flag: as before
            self.assertEqual(code, 200, out)

    def test_a_published_factory_is_never_blocked(self):
        with Env(ADMIN_KEY=KEY):
            code, m = self.jreq("GET", "/api/makers/MK-KAVERI", headers=ADMIN)
            data = m["data"]
            data["commercial"]["margin_pct"] = None            # a published factory may clear a field: the old rules apply
            code, out = self.jreq("PUT", "/api/makers/MK-KAVERI", {"data": data}, ADMIN)
            self.assertEqual(code, 200, out)


class Page(unittest.TestCase):
    def test_markers(self):
        for needle in ("function blankifyNewCard", "function publishPayload", "const hasBlankLeaf", "{ data: publishPayload(), part, first_publish: !everPublished() }",
                       "o.textContent = 'Choose…'", "setp(S.draft, p, get(S.cat.rate_card_defaults, p)); confirmPath(p);"):
            self.assertIn(needle, JS)


if __name__ == "__main__":
    unittest.main()
