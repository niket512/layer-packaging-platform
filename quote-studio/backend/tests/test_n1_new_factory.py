"""Phase N1 (SONNET_PLAN_LOCAL_AND_NEW_FACTORY): a factory is "new" until its first publish. The server already records that
(rates_set); the page now uses it instead of "has a phone or a city". Run from quote-studio/backend:
QS_QUIET=1 python3 -m unittest discover -s tests -q"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_publish import HttpCase, Env  # noqa: E402  (also sets sys.path and the env)

ROOT = Path(__file__).resolve().parents[2]
JS = (ROOT / "web" / "maker" / "maker.js").read_text()
KEY = "admin-secret-123"
ADMIN = {"X-Admin-Key": KEY}


class ServerSignal(HttpCase):
    def make(self, name="Domi Packaging", phone="98765 43211"):
        code, f = self.jreq("POST", "/api/admin/makers", {"name": name, "phone": phone}, ADMIN)
        self.assertEqual(code, 200, f)
        return f

    def signin(self, f):
        code, h, body = self.req("POST", "/api/f/login", {"slug": f["slug"], "password": f["new_password"]})
        self.assertEqual(code, 200, body)
        return {"Cookie": h["Set-Cookie"].split(";", 1)[0]}

    def test_an_admin_created_factory_is_new_until_it_publishes(self):
        with Env(ADMIN_KEY=KEY):
            f = self.make()
            self.assertEqual(f["phone"], "+919876543211", "the admin always sets a mobile number")
            me = self.signin(f)
            code, m = self.jreq("GET", f"/api/makers/{f['id']}", headers=me)
            self.assertEqual((code, m["rates_set"]), (200, False))
            self.assertTrue(m["data"]["profile"]["phone"], "yet its profile carries a phone: the old page test called this returning")
            code, m = self.jreq("PUT", f"/api/makers/{f['id']}", {"data": m["data"]}, me)
            self.assertEqual((code, m["rates_set"]), (200, True))
            code, again = self.jreq("GET", f"/api/makers/{f['id']}", headers=me)
            self.assertTrue(again["rates_set"])

    def test_demos_ship_set_so_they_are_never_new(self):
        with Env(ADMIN_KEY=KEY):
            code, m = self.jreq("GET", "/api/makers/MK-KAVERI", headers=ADMIN)
            self.assertEqual((code, m["rates_set"]), (200, True))


class Page(unittest.TestCase):
    def test_everpublished_follows_the_server(self):
        i = JS.index("function everPublished()")
        body = JS[i:JS.index("\n}\n", i)]
        self.assertIn("typeof S.server?.rates_set === 'boolean'", body)
        self.assertIn("return S.server.rates_set || !!flow().published;", body)
        self.assertIn("sd.profile?.phone", body)         # the old test stays as the fallback for an older server

    def test_the_publish_path_keeps_the_browser_flag(self):
        self.assertIn("f.published = true;", JS)


if __name__ == "__main__":
    unittest.main()
