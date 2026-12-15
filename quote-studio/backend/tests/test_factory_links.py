"""SaaS factory links: the admin page makes a factory (name + mobile) with a private workspace link /f/<token>; that
link opens only its own factory; its brand link /b/<slug> opens once it publishes its rates; Send opens WhatsApp to it.
Run from quote-studio/:  QS_QUIET=1 python3 -m unittest discover -s backend/tests -v"""
import sys
import unittest
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_publish import HttpCase, Env  # noqa: E402  (also sets sys.path and the env)

import db  # noqa: E402
import server  # noqa: E402

KEY = "admin-secret-123"
ADMIN = {"X-Admin-Key": KEY}


class FactoryLinks(HttpCase):
    def make(self, name="Shree Ganesh Packers", phone="98765 43210"):
        code, f = self.jreq("POST", "/api/admin/makers", {"name": name, "phone": phone}, ADMIN)
        self.assertEqual(code, 200, f)
        return f

    def signin(self, f, pw=None):
        code, h, body = self.req("POST", "/api/f/login", {"slug": f["slug"], "password": pw or f["new_password"]})
        self.assertEqual(code, 200, body)
        sc = h["Set-Cookie"]
        self.assertIn("HttpOnly", sc)
        self.assertIn("SameSite=Lax", sc)
        return {"Cookie": sc.split(";", 1)[0]}

    def test_only_the_admin_key_lists_and_creates_factories(self):
        with Env(ADMIN_KEY=KEY):
            self.assertEqual(self.jreq("GET", "/api/admin/makers")[0], 401)
            self.assertEqual(self.jreq("POST", "/api/admin/makers", {"name": "X Packers", "phone": "9876543210"})[0], 401)
            f = self.make()
            self.assertEqual((f["name"], f["phone"], f["rates_set"], f["password"]),
                             ("Shree Ganesh Packers", "+919876543210", False, "starting"))
            self.assertEqual((f["workspace_link"], f["brand_link"]), ("/f/shree-ganesh-packers", "/b/shree-ganesh-packers"))
            self.assertRegex(f["new_password"], r"^[a-z2-9]{5}-[a-z2-9]{5}$")
            code, rows = self.jreq("GET", "/api/admin/makers", headers=ADMIN)
            self.assertEqual(code, 200)
            row = next(r for r in rows if r["id"] == f["id"])
            self.assertNotIn("new_password", row, "the password is shown once, on create")
            self.assertTrue(next(r for r in rows if r["id"] == "MK-KAVERI")["rates_set"], "demo factories ship priced")
            self.assertNotIn(f["new_password"], str(db.maker_get(f["id"])), "only the hash is stored")

    def test_create_checks_name_phone_and_duplicates(self):
        with Env(ADMIN_KEY=KEY):
            code, out = self.jreq("POST", "/api/admin/makers", {"name": "A", "phone": "9876543210"}, ADMIN)
            self.assertEqual((code, out["field"]), (400, "name"))
            code, out = self.jreq("POST", "/api/admin/makers", {"name": "Good Name", "phone": "12345"}, ADMIN)
            self.assertEqual((code, out["field"]), (400, "phone"))
            self.make(phone="+91 98765 43210")
            code, out = self.jreq("POST", "/api/admin/makers", {"name": "Other", "phone": "09876543210"}, ADMIN)
            self.assertEqual(code, 409)

    def test_the_link_asks_for_the_password_then_opens_only_its_factory(self):
        with Env(ADMIN_KEY=KEY):
            f = self.make()
            code, h, page = self.req("GET", f["workspace_link"])
            self.assertEqual(code, 200)
            self.assertIn(b"Shree Ganesh Packers", page)
            self.assertIn(b'type="password"', page)
            self.assertNotIn(b"QS_MAKER", page)
            self.assertEqual(self.jreq("GET", f"/api/makers/{f['id']}")[0], 401)
            code, out = self.jreq("POST", "/api/f/login", {"slug": f["slug"], "password": "wrong-pass"})
            self.assertEqual((code, out["field"]), (401, "password"))
            me = self.signin(f)
            code, h, page = self.req("GET", f["workspace_link"], headers=me)
            self.assertIn(b"window.QS_MAKER=", page)
            self.assertEqual(h["Referrer-Policy"], "no-referrer")
            self.assertEqual(self.jreq("GET", f"/api/makers/{f['id']}", headers=me)[0], 200)
            self.assertEqual(self.jreq("GET", f"/api/makers/{f['id']}/quotes", headers=me)[0], 200)
            self.assertEqual(self.jreq("GET", "/api/makers/MK-KAVERI", headers=me)[0], 403)
            self.assertEqual(self.jreq("PUT", "/api/makers/MK-KAVERI", {"data": {}}, me)[0], 403)
            self.assertEqual(self.jreq("GET", "/api/admin/makers", headers=me)[0], 403)
            self.assertEqual(self.jreq("GET", "/api/console", headers=me)[0], 403)
            self.assertEqual(self.jreq("POST", "/api/price", {"maker_id": "MK-KAVERI", "spec": {}}, me)[0], 403)
            _, mine = self.jreq("GET", "/api/makers", headers=me)
            self.assertEqual([m["id"] for m in mine], [f["id"]])
            # Kaveri's page with Shree Ganesh's session: Kaveri's sign-in, not its workspace
            code, _, page = self.req("GET", "/f/kaveri", headers=me)
            self.assertNotIn(b"QS_MAKER", page)
            self.assertEqual(self.req("GET", "/f/no-such-factory")[0], 404)
            code, h, _ = self.req("POST", "/api/f/logout", {}, me)
            self.assertIn("Max-Age=0", h["Set-Cookie"])
            self.assertEqual(self.jreq("GET", f"/api/makers/{f['id']}", headers=me)[0], 401)

    def test_the_factory_changes_its_password_and_other_devices_sign_out(self):
        with Env(ADMIN_KEY=KEY):
            f = self.make()
            phone, laptop = self.signin(f), self.signin(f)
            code, out = self.jreq("POST", "/api/f/password", {"current": "nope-nope", "new": "brand-new-pass"}, phone)
            self.assertEqual((code, out["field"]), (400, "current"))
            code, out = self.jreq("POST", "/api/f/password", {"current": f["new_password"], "new": "short"}, phone)
            self.assertEqual((code, out["field"]), (400, "new"))
            code, h, _ = self.req("POST", "/api/f/password", {"current": f["new_password"], "new": "brand-new-pass"}, phone)
            self.assertEqual(code, 200)
            phone = {"Cookie": h["Set-Cookie"].split(";", 1)[0]}          # this device stays signed in
            self.assertEqual(self.jreq("GET", f"/api/makers/{f['id']}", headers=phone)[0], 200)
            self.assertEqual(self.jreq("GET", f"/api/makers/{f['id']}", headers=laptop)[0], 401)
            self.assertEqual(self.jreq("POST", "/api/f/login", {"slug": f["slug"], "password": f["new_password"]})[0], 401)
            self.signin(f, "brand-new-pass")
            _, rows = self.jreq("GET", "/api/admin/makers", headers=ADMIN)
            self.assertEqual(next(r for r in rows if r["id"] == f["id"])["password"], "changed by factory")
            self.assertEqual(self.jreq("POST", "/api/f/password", {"current": "x", "new": "yyyyyyyy"})[0], 401)

    def test_one_browser_signed_in_to_two_factories(self):
        """16 Dec (user): signing in to a second factory broke the first's open tab (403 "This link opens only your own
        factory" on publish, sidebar stuck on Unpublished). Each factory's sign-in now stays."""
        with Env(ADMIN_KEY=KEY):
            a, b = self.make("Alpha Packers", "9000000001"), self.make("Beta Boxes", "9000000002")
            jar = self.signin(a)
            code, h, _ = self.req("POST", "/api/f/login", {"slug": b["slug"], "password": b["new_password"]}, jar)
            self.assertEqual(code, 200)
            jar = {"Cookie": h["Set-Cookie"].split(";", 1)[0]}
            for f in (a, b):
                code, cur = self.jreq("GET", f"/api/makers/{f['id']}", headers=jar)
                self.assertEqual(code, 200)
                self.assertEqual(self.jreq("PUT", f"/api/makers/{f['id']}", {"data": cur["data"]}, jar)[0], 200)
                self.assertIn(b"window.QS_MAKER=", self.req("GET", f["workspace_link"], headers=jar)[2])
            self.assertEqual(self.jreq("GET", "/api/makers/MK-KAVERI", headers=jar)[0], 403)        # still only its own factories
            _, mine = self.jreq("GET", "/api/makers", headers=jar)
            self.assertEqual(sorted(m["id"] for m in mine), sorted([a["id"], b["id"]]))
            # signing in to A again replaces A's session, B's stays
            code, h, _ = self.req("POST", "/api/f/login", {"slug": a["slug"], "password": a["new_password"]}, jar)
            jar = {"Cookie": h["Set-Cookie"].split(";", 1)[0]}
            self.assertEqual(len(jar["Cookie"].split("=", 1)[1].split(".")), 2)
            # A changes its password: A stays signed in on this browser, and so does B
            code, h, _ = self.req("POST", "/api/f/password", {"current": a["new_password"], "new": "alpha-new-pass", "maker": a["id"]}, jar)
            self.assertEqual(code, 200)
            jar = {"Cookie": h["Set-Cookie"].split(";", 1)[0]}
            for f in (a, b):
                self.assertEqual(self.jreq("GET", f"/api/makers/{f['id']}", headers=jar)[0], 200)
            # A signs out: B stays
            code, h, _ = self.req("POST", "/api/f/logout", {"maker": a["id"]}, jar)
            jar = {"Cookie": h["Set-Cookie"].split(";", 1)[0]}
            self.assertEqual(self.jreq("GET", f"/api/makers/{a['id']}", headers=jar)[0], 403)
            self.assertEqual(self.jreq("GET", f"/api/makers/{b['id']}", headers=jar)[0], 200)
            # an old page's sign-out (no factory named) signs out of all
            code, h, _ = self.req("POST", "/api/f/logout", {}, jar)
            self.assertIn("Max-Age=0", h["Set-Cookie"])
            self.assertEqual(self.jreq("GET", f"/api/makers/{b['id']}", headers=jar)[0], 401)

    def test_a_password_change_with_two_sign_ins_needs_the_factory_named(self):
        with Env(ADMIN_KEY=KEY):
            a, b = self.make("Alpha Packers", "9000000001"), self.make("Beta Boxes", "9000000002")
            jar = self.signin(a)
            _, h, _ = self.req("POST", "/api/f/login", {"slug": b["slug"], "password": b["new_password"]}, jar)
            jar = {"Cookie": h["Set-Cookie"].split(";", 1)[0]}
            self.assertEqual(self.jreq("POST", "/api/f/password", {"current": a["new_password"], "new": "alpha-new-pass"}, jar)[0], 401)
            self.assertEqual(self.jreq("POST", "/api/f/password", {"current": a["new_password"], "new": "alpha-new-pass", "maker": "MK-KAVERI"}, jar)[0], 401)

    def test_admin_reset_and_pause(self):
        with Env(ADMIN_KEY=KEY):
            f = self.make()
            me = self.signin(f)
            _, g = self.jreq("POST", f"/api/admin/makers/{f['id']}", {"reset_password": True}, ADMIN)
            self.assertNotEqual(g["new_password"], f["new_password"])
            self.assertEqual(self.jreq("GET", f"/api/makers/{f['id']}", headers=me)[0], 401, "a reset signs out")
            me = self.signin(f, g["new_password"])
            self.jreq("POST", f"/api/admin/makers/{f['id']}", {"active": False}, ADMIN)
            self.assertEqual(self.req("GET", f["workspace_link"], headers=me)[0], 404)
            self.assertEqual(self.jreq("GET", f"/api/makers/{f['id']}", headers=me)[0], 401)

    def test_admin_renames_relinks_and_deletes(self):
        with Env(ADMIN_KEY=KEY):
            f = self.make()
            me = self.signin(f)
            url = f"/api/admin/makers/{f['id']}"
            self.assertEqual(self.jreq("POST", url, {"name": "Shree Ganesh Cartons"}, me)[0], 403, "a factory is not admin")
            _, g = self.jreq("POST", url, {"name": "Shree Ganesh Cartons"}, ADMIN)
            self.assertEqual(g["name"], "Shree Ganesh Cartons")
            code, g = self.jreq("POST", url, {"slug": "ganesh-cartons"}, ADMIN)
            self.assertEqual(code, 200, g)
            self.assertEqual((g["slug"], g["workspace_link"], g["brand_link"]), ("ganesh-cartons", "/f/ganesh-cartons", "/b/ganesh-cartons"))
            self.assertEqual(self.req("GET", f["workspace_link"])[0], 404, "the old link stops working")
            self.assertEqual(self.req("GET", "/f/ganesh-cartons")[0], 200)
            code, out = self.jreq("POST", url, {"slug": "kaveri"}, ADMIN)
            self.assertEqual((code, out.get("field")), (400, "slug"), "taken by another factory")
            self.assertEqual(self.jreq("POST", url, {"slug": "x"}, ADMIN)[0], 400)
            self.assertEqual(self.jreq("DELETE", url, headers=me)[0], 403)
            self.assertEqual(self.jreq("DELETE", url, headers=ADMIN)[0], 200)
            self.assertIsNone(db.maker_get(f["id"]))
            self.assertEqual(self.jreq("GET", f"/api/makers/{f['id']}", headers=me)[0], 401, "its sign-ins are gone")
            self.assertEqual(self.jreq("DELETE", url, headers=ADMIN)[0], 404)

    def test_a_deleted_demo_factory_stays_deleted(self):
        with Env(ADMIN_KEY=KEY):
            self.assertEqual(self.jreq("DELETE", "/api/admin/makers/MK-LAKEVIEW", headers=ADMIN)[0], 200)
            server.seed()
            self.assertIsNone(db.maker_get("MK-LAKEVIEW"))
            self.assertIsNotNone(db.maker_get("MK-KAVERI"))
        db.meta_set("deleted_demo_makers", "")
        server.seed()

    def test_wrong_passwords_are_throttled(self):
        with Env(ADMIN_KEY=KEY):
            f = self.make()
            for _ in range(8):
                self.assertEqual(self.jreq("POST", "/api/f/login", {"slug": f["slug"], "password": "wrong-pass"})[0], 401)
            self.assertEqual(self.jreq("POST", "/api/f/login", {"slug": f["slug"], "password": f["new_password"]})[0], 429)

    def test_a_factory_with_no_password_cannot_sign_in(self):
        code, out = self.jreq("POST", "/api/f/login", {"slug": "kaveri", "password": "anything1"})
        self.assertEqual(code, 403)

    def test_the_brand_link_opens_after_the_first_publish(self):
        with Env(ADMIN_KEY=KEY):
            f = self.make()
            tok = self.signin(f)
            self.assertEqual(self.req("GET", f["brand_link"])[0], 404)
            _, pub = self.jreq("GET", "/api/makers")
            self.assertNotIn(f["id"], [m["id"] for m in pub], "brands don't see a factory before its rates")
            _, m = self.jreq("GET", f"/api/makers/{f['id']}", headers=tok)
            self.assertEqual((m["rates_set"], m["brand_link"]), (False, None))
            code, m = self.jreq("PUT", f"/api/makers/{f['id']}", {"data": m["data"]}, tok)
            self.assertEqual(code, 200, m)
            self.assertEqual((m["rates_set"], m["brand_link"]), (True, f["brand_link"]))
            self.assertEqual(self.req("GET", f["brand_link"])[0], 200)
            _, pub = self.jreq("GET", "/api/makers")
            self.assertIn(f["id"], [m["id"] for m in pub])

    def test_send_opens_whatsapp_to_the_factory(self):
        code, b = self.jreq("POST", "/api/briefs", {"maker": "MK-KAVERI"})
        bid = b["id"]
        self.jreq("POST", f"/api/briefs/{bid}/config", {"set": {"style": "mailer", "inner_dims": [250, 180, 80],
                                                               "quantity": 1000, "print_look": "logo"}, "lite": True})
        row = db.maker_get("MK-KAVERI")
        row["data"].setdefault("profile", {})["phone"] = "+91 90000 00001"
        db.maker_put("MK-KAVERI", row["data"])
        _, bv = self.jreq("GET", f"/api/briefs/{bid}")
        self.assertTrue(bv["maker"]["whatsapp"])
        code, out = self.jreq("POST", f"/api/briefs/{bid}/submit", {"contact": {"name": "Asha R", "phone": "9876543210"}})
        self.assertEqual(code, 200, out)
        url = out["whatsapp"]["url"]
        self.assertTrue(url.startswith("https://wa.me/919000000001?text="), url)
        text = unquote(url.split("text=", 1)[1])
        for bit in (f"Ref: {bid}", "Quantity: 1,000", "Box price: Rs", "(one-time)", "Order total: Rs", "Inside size:",
                    "Box: Mailer box", "Print:", "From: Asha R", "working days after artwork approval"):      # 16 Dec (BRAND_MATRIX F1, F2)
            self.assertIn(bit, text)
        self.assertNotIn("Studio price", text)
        self.assertNotIn("9876543210", text)                    # sent from the brand's own WhatsApp: no need to repeat it
        _, rv = self.jreq("GET", f"/api/briefs/{bid}/review")      # Review keeps the link to open WhatsApp again
        self.assertEqual(rv["whatsapp"]["url"], url)

    def test_whatsapp_links_the_full_specification(self):
        _, b = self.jreq("POST", "/api/briefs", {"maker": "MK-KAVERI"})
        bid = b["id"]
        self.jreq("POST", f"/api/briefs/{bid}/config", {"set": {"style": "mailer", "inner_dims": [250, 180, 80],
                                                               "quantity": 1000, "print_look": "logo"}, "lite": True})
        _, out = self.jreq("POST", f"/api/briefs/{bid}/submit", {"contact": {"phone": "9876543210"}})
        wa = out["whatsapp"]
        self.assertIn(f"Full specification: {self.base}/s/", wa["text"])
        path = wa["spec_url"][len(self.base):]
        code, _, page = self.req("GET", path)
        page = page.decode()
        self.assertEqual(code, 200)
        for bit in (bid, "Mailer box", "Inside size", "250 × 180 × 80 mm", "Outside size", "1,000 boxes",
                    "Box price", "one-time", "Order total", "Kaveri Litho Cartons", 'class="dl"'):      # 16 Dec (BRAND_MATRIX F1)
            self.assertIn(bit, page)
        self.assertNotIn("9876543210", page)                  # never the brand's number
        _, again = self.jreq("GET", f"/api/briefs/{bid}/review")  # the same page on every send
        self.assertEqual(again["whatsapp"]["spec_url"], wa["spec_url"])
        self.assertEqual(self.req("GET", "/s/" + "x" * 22)[0], 404)

    def test_spec_page_leaves_out_a_guessed_size(self):
        _, b = self.jreq("POST", "/api/briefs", {"maker": "MK-KAVERI"})
        bid = b["id"]
        self.jreq("POST", f"/api/briefs/{bid}/config", {"set": {"style": "mailer", "quantity": 1000,
                                                               "print_look": "logo"}, "lite": True})
        row = db.brief_get(bid)
        row["data"]["fields"].setdefault("inner_dims", {"value": [250, 180, 80]})["source"] = "suggested"
        row["data"]["fields"]["inner_dims"]["value"] = [250, 180, 80]
        db.brief_put(bid, row["data"])
        code, out = self.jreq("POST", f"/api/briefs/{bid}/submit", {})
        self.assertEqual(code, 200, out)
        page = self.req("GET", out["whatsapp"]["spec_url"][len(self.base):])[2].decode()
        self.assertNotIn("Inside size", page)
        self.assertNotIn("Outside size", page)
        self.assertNotIn('class="dl"', page)

    def test_no_phone_still_opens_whatsapp(self):
        row = db.maker_get("MK-KAVERI")
        row["data"].setdefault("profile", {})["phone"] = ""
        db.maker_put("MK-KAVERI", row["data"])
        _, b = self.jreq("POST", "/api/briefs", {"maker": "MK-KAVERI"})
        self.jreq("POST", f"/api/briefs/{b['id']}/config", {"set": {"style": "mailer", "inner_dims": [250, 180, 80],
                                                                   "quantity": 1000, "print_look": "logo"}, "lite": True})
        _, bv = self.jreq("GET", f"/api/briefs/{b['id']}")
        self.assertTrue(bv["maker"]["whatsapp"])            # the button still reads "WhatsApp <factory>"
        self.assertFalse(bv["maker"]["whatsapp_direct"])
        _, out = self.jreq("POST", f"/api/briefs/{b['id']}/submit", {})
        wa = out["whatsapp"]                                  # no number: WhatsApp opens with the message, the brand picks the chat
        self.assertFalse(wa["direct"])
        self.assertTrue(wa["url"].startswith("https://wa.me/?text="), wa["url"])
        self.assertIn(f"Ref: {b['id']}", wa["text"])

    def test_wa_number(self):
        for raw, want in (("+91 98765 43210", "919876543210"), ("09876543210", "919876543210"), ("9876543210", "919876543210"),
                          ("12345", None), ("", None), (None, None)):
            self.assertEqual(server.wa_number(raw), want, raw)


class Passwords(unittest.TestCase):
    def test_hash_and_check(self):
        import maker_auth
        h = maker_auth.hash_password("secret-pass")
        self.assertTrue(h.startswith("pbkdf2_sha256$"))
        self.assertTrue(maker_auth.check_password("secret-pass", h))
        self.assertFalse(maker_auth.check_password("secret-pasS", h))
        self.assertFalse(maker_auth.check_password("x", None))
        self.assertNotEqual(maker_auth.hash_password("secret-pass"), h, "salted")


if __name__ == "__main__":
    unittest.main()
