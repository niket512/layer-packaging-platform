"""Factory location, GSTIN and the admin-entered Google rating shown at the top of the brand studio.
Run from quote-studio/:  QS_QUIET=1 python3 -m unittest discover -s backend/tests -v"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

import catalog  # noqa: E402
import db  # noqa: E402
import server  # noqa: E402


class Listing(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        db.UPLOADS = Path(d) / "uploads"
        db.init(Path(d) / "t.db")
        for mid, data in catalog.DEMO_MAKERS:
            db.maker_put(mid, data)

    def meta(self, mid):
        return server.maker_meta(db.maker_get(mid))

    def test_admin_sets_and_clears_rating(self):
        out = server.h_admin_maker_update(["MK-NANDI"], {"google_rating": "4.26", "google_reviews": "1,204",
                                                          "maps_url": "https://maps.app.goo.gl/xyz"})
        self.assertEqual(out["google"], {"rating": 4.3, "reviews": 1204, "url": "https://maps.app.goo.gl/xyz"})
        self.assertEqual(self.meta("MK-NANDI")["google"]["rating"], 4.3)
        server.h_admin_maker_update(["MK-NANDI"], {"google_rating": ""})
        self.assertIsNone(self.meta("MK-NANDI")["google"])

    def test_rating_validated(self):
        for body in ({"google_rating": "6"}, {"google_rating": "0.5"}, {"google_rating": "good"},
                     {"google_rating": 4, "google_reviews": -1}, {"google_rating": 4, "maps_url": "javascript:alert(1)"},
                     {"google_rating": 4, "maps_url": "https://evil.example/maps"},
                     {"google_rating": 4, "maps_url": "https://maps.app.goo.gl.evil.example/x"}):
            with self.assertRaises(server.ApiError, msg=body):
                server.h_admin_maker_update(["MK-NANDI"], body)
        self.assertIsNone(self.meta("MK-NANDI")["google"])

    def test_factory_save_keeps_admin_rating_and_cannot_set_it(self):
        server.h_admin_maker_update(["MK-NANDI"], {"google_rating": 4.1, "google_reviews": 30})
        data = server.h_maker_get(["MK-NANDI"], None)["data"]
        data["listing"] = {"google_rating": 5, "google_reviews": 9999}
        data["profile"]["gst"] = " 29abcde1234f1z5 "
        server.h_maker_put(["MK-NANDI"], {"data": data})
        m = self.meta("MK-NANDI")
        self.assertEqual(m["google"], {"rating": 4.1, "reviews": 30, "url": None})
        self.assertEqual(m["gstin"], "29ABCDE1234F1Z5")
        self.assertEqual((m["area"], m["city"]), ("Bommasandra", "Bengaluru"))
        data = server.h_maker_get(["MK-KAVERI"], None)["data"]
        server.h_maker_put(["MK-KAVERI"], {"data": {**data, "listing": {"google_rating": 5}}})
        self.assertIsNone(self.meta("MK-KAVERI")["google"])

    def test_half_typed_gstin_hidden(self):
        self.assertIsNone(server.clean_gstin("29ABCDE12"))
        self.assertIsNone(server.clean_gstin(""))

    def test_admin_row_and_route(self):
        server.h_admin_maker_update(["MK-KAVERI"], {"google_rating": 4.6})
        row = server.admin_maker_row(db.maker_get("MK-KAVERI"))
        self.assertEqual((row["google"]["rating"], row["area"]), (4.6, "Peenya"))
        self.assertTrue(server.admin_route("POST", "/api/admin/makers/MK-KAVERI"))


if __name__ == "__main__":
    unittest.main()
