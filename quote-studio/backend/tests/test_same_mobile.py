"""22 Dec (user): one mobile, two factories, only when the admin says so (allow_same_phone); by default a duplicate is refused
and the refusal names the factory that has it."""
import os, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

import db  # noqa: E402
import server  # noqa: E402


class SameMobile(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        db.UPLOADS = Path(d) / "uploads"
        db.init(Path(d) / "t.db")

    def test_refused_unless_allowed(self):
        a = server.h_admin_maker_create(None, {"name": "Ascella India", "phone": "9741006357"})
        with self.assertRaises(server.ApiError) as e:
            server.h_admin_maker_create(None, {"name": "Ascella (ours)", "phone": "9741006357"})
        self.assertEqual(e.exception.code, 409)
        self.assertEqual(e.exception.extra["existing"]["id"], a["id"])
        with self.assertRaises(server.ApiError):
            server.h_admin_maker_create(None, {"name": "Ascella (ours)", "phone": "9741006357", "allow_same_phone": "yes"})   # only a real true
        b = server.h_admin_maker_create(None, {"name": "Ascella (ours)", "phone": "9741006357", "allow_same_phone": True})
        self.assertNotEqual(a["id"], b["id"])


if __name__ == "__main__":
    unittest.main()


class MarketHidden(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        db.UPLOADS = Path(d) / "uploads"
        db.init(Path(d) / "t.db")

    def test_hide_survives_a_rating_edit_and_shows_again(self):
        import market
        a = server.h_admin_maker_create(None, {"name": "Our SVT", "phone": "9164813254"})
        out = server.h_admin_maker_update([a["id"]], {"market_hidden": True})
        self.assertTrue(out["market_hidden"])
        server.h_admin_maker_update([a["id"]], {"google_rating": "4.4", "google_reviews": "12"})
        row = db.maker_get(a["id"])
        self.assertTrue(row["data"]["listing"]["market_hidden"])
        self.assertFalse(market._listed(row))
        self.assertFalse(server.h_admin_maker_update([a["id"]], {"market_hidden": False})["market_hidden"])
        self.assertTrue(market._listed(db.maker_get(a["id"])))
