"""Phase N4 (SONNET_PLAN_LOCAL_AND_NEW_FACTORY): the new-factory progress line. The server lists what the draft still has to answer;
the page shows the count, a jump to the next one, a badge per section, a Publish label and Essentials with the needed rows first."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_publish import HttpCase, Env  # noqa: E402  (also sets sys.path and the env)
from test_n3_publish_block import answered, new_raw  # noqa: E402

import catalog  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
JS = (ROOT / "web" / "maker" / "maker.js").read_text()
CSS = (ROOT / "web" / "maker" / "maker.css").read_text()
KEY = "admin-secret-123"
ADMIN = {"X-Admin-Key": KEY}


class Status(unittest.TestCase):
    def test_a_fresh_card_has_a_count_and_a_list(self):
        st = catalog.onboarding_status(new_raw())
        self.assertGreater(st["total"], 10)
        self.assertEqual(len(st["needed"]), st["total"] - 2)             # the admin already gave the name and the mobile
        self.assertEqual(st["needed"][0]["path"], "profile.contact")      # in page order: the profile first

    def test_answers_shrink_the_list_to_nothing(self):
        st = catalog.onboarding_status(answered(new_raw()))
        self.assertEqual((st["needed"], st["total"] > 0), ([], True))

    def test_the_carton_list_is_only_counted_with_mono_cartons(self):
        raw = answered(new_raw())
        self.assertNotIn("capability.carton_backings", [x["path"] for x in catalog.onboarding_status(raw)["needed"]])
        raw["capability"]["materials"] = ["corrugated", "carton"]       # 16 Dec (M1): a carton factory says Card, On flute or both
        self.assertIn("capability.carton_backings", [x["path"] for x in catalog.onboarding_status(raw)["needed"]])


class Endpoint(HttpCase):
    def test_the_endpoint_answers_for_a_draft_and_saves_nothing(self):
        with Env(ADMIN_KEY=KEY):
            code, f = self.jreq("POST", "/api/admin/makers", {"name": "Domi Packaging", "phone": "98765 43212"}, ADMIN)
            code, h, _ = self.req("POST", "/api/f/login", {"slug": f["slug"], "password": f["new_password"]})
            me = {"Cookie": h["Set-Cookie"].split(";", 1)[0]}
            code, out = self.jreq("POST", f"/api/makers/{f['id']}/onboarding", {"data": new_raw()}, me)
            self.assertEqual(code, 200)
            self.assertTrue(out["needed"])
            code, out2 = self.jreq("POST", f"/api/makers/{f['id']}/onboarding", {"data": answered(new_raw())}, me)
            self.assertEqual(out2["needed"], [])
            _, m = self.jreq("GET", f"/api/makers/{f['id']}", headers=me)
            self.assertFalse(m["rates_set"], "asking never publishes")
            self.assertEqual(self.jreq("POST", "/api/makers/MK-KAVERI/onboarding", {"data": {}}, me)[0], 403)     # only its own factory


class Page(unittest.TestCase):
    def test_markers(self):
        for needle in ("function refreshOnboarding", "function onbBar", "function goNextNeeded", "function paintOnboarding", "'needbadge'",
                       "`Fill ${mine.length} more to publish ${partName(viewPart())}`", "wrap.append(onbBar())", "if (S.onb) paintOnboarding();",
                       "const rank = f =>", "needrow"):
            self.assertIn(needle, JS)
        for needle in (".onbbar.on", ".needbadge", ".essrow.needrow"):
            self.assertIn(needle, CSS)

    def test_a_published_factory_never_sees_it(self):
        i = JS.index("function onbBar()")
        head = JS[i:i + 260]       # 22 Dec: a published factory sees only what brands can't order (problemLines), never the progress line
        self.assertIn("if (everPublished() || !S.onb) {", head)
        self.assertIn("problemLines()", head)
        self.assertIn("return box; }", head)


if __name__ == "__main__":
    unittest.main()
