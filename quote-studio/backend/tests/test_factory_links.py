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

    def token_of(self, f):
        return f["workspace_link"].rsplit("/", 1)[1]

    def test_only_the_admin_key_lists_and_creates_factories(self):
        with Env(ADMIN_KEY=KEY):
            self.assertEqual(self.jreq("GET", "/api/admin/makers")[0], 401)
            self.assertEqual(self.jreq("POST", "/api/admin/makers", {"name": "X Packers", "phone": "9876543210"})[0], 401)
            f = self.make()
            self.assertEqual((f["name"], f["phone"], f["rates_set"]), ("Shree Ganesh Packers", "+919876543210", False))
            self.assertRegex(f["workspace_link"], r"^/f/[A-Za-z0-9_-]{20,}$")
            code, rows = self.jreq("GET", "/api/admin/makers", headers=ADMIN)
            self.assertEqual(code, 200)
            self.assertIn(f["id"], [r["id"] for r in rows])
            self.assertTrue(next(r for r in rows if r["id"] == "MK-KAVERI")["rates_set"], "demo factories ship priced")

    def test_create_checks_name_phone_and_duplicates(self):
        with Env(ADMIN_KEY=KEY):
            code, out = self.jreq("POST", "/api/admin/makers", {"name": "A", "phone": "9876543210"}, ADMIN)
            self.assertEqual((code, out["field"]), (400, "name"))
            code, out = self.jreq("POST", "/api/admin/makers", {"name": "Good Name", "phone": "12345"}, ADMIN)
            self.assertEqual((code, out["field"]), (400, "phone"))
            self.make(phone="+91 98765 43210")
            code, out = self.jreq("POST", "/api/admin/makers", {"name": "Other", "phone": "09876543210"}, ADMIN)
            self.assertEqual(code, 409)

    def test_the_private_link_opens_only_its_own_factory(self):
        with Env(ADMIN_KEY=KEY):
            f = self.make()
            tok = {"X-Maker-Token": self.token_of(f)}
            code, h, page = self.req("GET", f["workspace_link"])
            self.assertEqual(code, 200)
            self.assertIn(b"window.QS_MAKER=", page)
            self.assertEqual(h["Referrer-Policy"], "no-referrer")
            self.assertEqual(self.jreq("GET", f"/api/makers/{f['id']}", headers=tok)[0], 200)
            self.assertEqual(self.jreq("GET", f"/api/makers/{f['id']}/quotes", headers=tok)[0], 200)
            self.assertEqual(self.jreq("GET", "/api/makers/MK-KAVERI", headers=tok)[0], 403)
            self.assertEqual(self.jreq("PUT", "/api/makers/MK-KAVERI", {"data": {}}, tok)[0], 403)
            self.assertEqual(self.jreq("GET", "/api/admin/makers", headers=tok)[0], 403)
            self.assertEqual(self.jreq("GET", "/api/console", headers=tok)[0], 403)
            self.assertEqual(self.jreq("POST", "/api/price", {"maker_id": "MK-KAVERI", "spec": {}}, tok)[0], 403)
            _, mine = self.jreq("GET", "/api/makers", headers=tok)
            self.assertEqual([m["id"] for m in mine], [f["id"]])
            self.assertEqual(self.jreq("GET", "/api/makers/MK-KAVERI", headers={"X-Maker-Token": "x" * 32})[0], 401)
            self.assertEqual(self.req("GET", "/f/" + "x" * 32)[0], 404)

    def test_a_new_link_retires_the_old_one_and_pause_closes_it(self):
        with Env(ADMIN_KEY=KEY):
            f = self.make()
            old = self.token_of(f)
            _, g = self.jreq("POST", f"/api/admin/makers/{f['id']}", {"rotate": True}, ADMIN)
            self.assertNotEqual(self.token_of(g), old)
            self.assertEqual(self.req("GET", f"/f/{old}")[0], 404)
            self.assertEqual(self.jreq("GET", f"/api/makers/{f['id']}", headers={"X-Maker-Token": old})[0], 401)
            self.assertEqual(self.req("GET", g["workspace_link"])[0], 200)
            self.jreq("POST", f"/api/admin/makers/{f['id']}", {"active": False}, ADMIN)
            self.assertEqual(self.req("GET", g["workspace_link"])[0], 404)

    def test_the_brand_link_opens_after_the_first_publish(self):
        with Env(ADMIN_KEY=KEY):
            f = self.make()
            tok = {"X-Maker-Token": self.token_of(f)}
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
        for bit in (f"Ref: {bid}", "Quantity: 1,000", "Studio price: Rs", "From: Asha R, +919876543210"):
            self.assertIn(bit, text)

    def test_no_phone_no_whatsapp(self):
        row = db.maker_get("MK-KAVERI")
        row["data"].setdefault("profile", {})["phone"] = ""
        db.maker_put("MK-KAVERI", row["data"])
        _, b = self.jreq("POST", "/api/briefs", {"maker": "MK-KAVERI"})
        self.jreq("POST", f"/api/briefs/{b['id']}/config", {"set": {"style": "mailer", "inner_dims": [250, 180, 80],
                                                                   "quantity": 1000, "print_look": "logo"}, "lite": True})
        _, bv = self.jreq("GET", f"/api/briefs/{b['id']}")
        self.assertFalse(bv["maker"]["whatsapp"])
        _, out = self.jreq("POST", f"/api/briefs/{b['id']}/submit", {})
        self.assertIsNone(out["whatsapp"])

    def test_wa_number(self):
        for raw, want in (("+91 98765 43210", "919876543210"), ("09876543210", "919876543210"), ("9876543210", "919876543210"),
                          ("12345", None), ("", None), (None, None)):
            self.assertEqual(server.wa_number(raw), want, raw)


class Migration4(unittest.TestCase):
    def test_existing_factories_get_tokens_and_count_as_priced(self):
        import json
        import sqlite3
        import tempfile
        d = Path(tempfile.mkdtemp())
        path = d / "v3.db"
        db.UPLOADS = d / "uploads"
        db.init(path)
        c = sqlite3.connect(path)
        c.execute("pragma user_version=3")
        c.execute("update makers set access_token=null, rates_set_at=null")
        c.execute("insert into makers (id, data, active, created, updated, slug) values (?,?,?,?,?,?)",
                  ("MK-OLD", json.dumps({"profile": {"name": "Old"}}), 1, 5, 9, "old"))
        c.commit()
        c.close()
        db.init(path)
        r = db.maker_get("MK-OLD")
        self.assertRegex(r["access_token"], r"^[A-Za-z0-9_-]{20,}$")
        self.assertEqual(r["rates_set_at"], 9)
        self.assertEqual(db.maker_by_token(r["access_token"])["id"], "MK-OLD")


if __name__ == "__main__":
    unittest.main()
