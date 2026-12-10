"""Per-factory tracking (GET /api/admin/makers/<id>/tracking, page /admin/factory/?id=<id>).
Run from quote-studio/:  QS_QUIET=1 python3 -m unittest discover -s backend/tests -v"""
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

import catalog  # noqa: E402
import db  # noqa: E402
import factory_report  # noqa: E402
import server  # noqa: E402

N = [0]


def ev(name, vid, sid, props=None, bid=None, step=None, ts=None, internal=0, source="client"):
    N[0] += 1
    db.ex("insert into events (id, visitor_id, session_id, brief_id, name, step, path, props, ts, received, source, internal) "
          "values (?,?,?,?,?,?,?,?,?,?,?,?)", (f"e-{N[0]:06d}", vid, sid, bid, name, step, None, json.dumps(props or {}),
                                              ts or time.time(), db.now(), source, internal))


def visitor(vid, ua="desktop", internal=0, **attrs):
    db.ex("insert into visitors (id, ua_class, first_seen, last_seen, internal, utm_source, via, referrer) values (?,?,?,?,?,?,?,?)",
          (vid, ua, db.now(), db.now(), internal, attrs.get("utm_source"), attrs.get("via"), attrs.get("referrer")))


class FactoryReport(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        db.UPLOADS = Path(d) / "uploads"
        db.init(Path(d) / "t.db")
        for mid, data in catalog.DEMO_MAKERS:
            db.maker_put(mid, data)
        t = time.time() - 600
        # a brand from Instagram who chatted, picked a quantity and sent the request
        visitor("v-insta01", utm_source="instagram", via="b/kaveri")
        bid = db.brief_insert({"maker_id": "MK-KAVERI", "link": {"slug": "kaveri", "via": None}, "fields": {
            "quantity": {"value": 2000, "source": "user"}, "style": {"value": "mailer", "source": "chat"},
            "ply": {"value": 3, "source": "preset"}}}, session="s-insta01", visitor_id="v-insta01",
            session_id="s-insta01", maker_slug="kaveri", step_reached="review")
        db.brief_cols(bid, first_action_at=db.now())
        aid = db.ex("insert into asks (brief_id, maker_id, level, text, outcome, created) values (?,?,?,?,?,?)",
                    (bid, "MK-KAVERI", "L1", "1000 mailer boxes for candles", "applied", db.now()))
        ev("link_open", "v-insta01", None, {"slug": "kaveri", "ua_class": "desktop", "utm_source": "instagram",
                                           "utm_campaign": "dec"}, ts=t, source="server")
        ev("session_start", "v-insta01", "s-insta01", {"maker": "MK-KAVERI", "link": "kaveri"}, ts=t + 1)
        ev("step_view", "v-insta01", "s-insta01", {}, bid, "L1", ts=t + 2)
        ev("ask", "v-insta01", "s-insta01", {"ask_id": aid, "outcome": "applied"}, bid, "L1", ts=t + 3, source="server")
        ev("choice", "v-insta01", "s-insta01", {"field": "design", "value": "0427", "source": "chat"}, bid, "L2", ts=t + 4)
        ev("choice", "v-insta01", "s-insta01", {"field": "quantity", "value": "2000", "source": "tap"}, bid, "L4", ts=t + 5)
        for i in range(3):
            ev("price_shown", "v-insta01", "s-insta01", {"kind": "single", "unit": 11 + i, "qty": 2000, "total": 22000}, bid, ts=t + 6 + i)
        ev("step_view", "v-insta01", "s-insta01", {}, bid, "review", ts=t + 10)
        ev("quote_sent", "v-insta01", "s-insta01", {"qty": 2000, "landed": 11.4}, bid, "review", ts=t + 11, source="server")
        ev("page_hidden", "v-insta01", "s-insta01", {"last_step": "review"}, bid, ts=t + 12)
        ev("page_hidden", "v-insta01", "s-insta01", {"last_step": "review", "active_ms": 9000}, bid, ts=t + 12.5)
        db.contact_add(bid, "", "+919876543210")
        self.bid = bid
        # a website visitor who only looked
        visitor("v-web00001", via="lp/studio/kaveri")
        ev("link_open", "v-web00001", None, {"slug": "kaveri", "ua_class": "mobile", "via": "lp/studio/kaveri",
                                            "referrer": "https://www.google.com/"}, ts=t + 20, source="server")
        ev("session_start", "v-web00001", "s-web00001", {"maker": "MK-KAVERI", "link": "kaveri"}, ts=t + 21)
        # noise: a bot, our own testing, another factory
        ev("link_open", "v-bot00001", None, {"slug": "kaveri", "ua_class": "bot"}, ts=t + 30, source="server")
        visitor("v-us000001", internal=1)
        ev("link_open", "v-us000001", None, {"slug": "kaveri", "ua_class": "desktop"}, ts=t + 31, internal=1, source="server")
        ev("session_start", "v-us000001", "s-us000001", {"maker": "MK-KAVERI"}, ts=t + 32, internal=1)
        ev("link_open", "v-nandi001", None, {"slug": "nandi", "ua_class": "desktop"}, ts=t + 33, source="server")
        ev("session_start", "v-nandi001", "s-nandi001", {"maker": "MK-NANDI"}, ts=t + 34)

    def test_totals_and_links(self):
        r = factory_report.report("MK-KAVERI", {})
        t = r["totals"]
        self.assertEqual((t["link_opens"], t["bot_opens"], t["sessions"], t["quote_requests"], t["contacts"]), (2, 1, 2, 1, 1))
        self.assertEqual(t["reached_review"], 1)
        links = {(x["link"], x["source"]): x for x in r["links"]}
        self.assertEqual(links[("Studio link /b/kaveri", "instagram")]["sent"], 1)
        self.assertEqual(links[("Studio link /b/kaveri", "instagram")]["campaign"], "dec")
        self.assertIn(("Website snaplogo.in/lp/studio/kaveri", "google.com"), links)

    def test_internal_included_on_request(self):
        r = factory_report.report("MK-KAVERI", {"internal": "1"})
        self.assertEqual((r["totals"]["link_opens"], r["totals"]["sessions"]), (3, 3))

    def test_details_only_the_brands_own_values(self):
        r = factory_report.report("MK-KAVERI", {})
        self.assertEqual(len(r["details"]), 1)
        b = r["details"][0]
        self.assertEqual(b["status"], "sent")
        keys = {f["key"]: f["value"] for f in b["fields"]}
        self.assertEqual(keys.get("quantity"), "2,000")
        self.assertNotIn("ply", keys)                                  # our preset, not the brand's
        self.assertEqual(b["contact"]["phone"], "+919876543210")

    def test_journey_reads_as_a_story(self):
        r = factory_report.report("MK-KAVERI", {})
        j = next(x for x in r["journeys"] if x["outcome"] == "Sent a quote request")
        texts = [l["text"] for l in j["lines"]]
        self.assertTrue(texts[0].startswith("Opened Studio link /b/kaveri · from instagram"))
        self.assertIn("Typed in chat: “1000 mailer boxes for candles” → applied", texts)
        self.assertIn("Set Design: Mailer box (FEFCO 0427) (typed in chat)", texts)
        self.assertIn("Set Quantity: 2,000", texts)
        self.assertEqual(sum(1 for x in texts if x.startswith("Saw price")), 1)      # a run of prices: the latest
        self.assertEqual(sum(1 for x in texts if x.startswith("Left the page")), 1)
        self.assertTrue(any(x.startswith("Sent the quote request: 2,000 boxes") for x in texts))

    def test_viewed_says_how_the_brand_got_there(self):
        line = lambda via: factory_report._describe_event({"name": "step_view", "step": "L1", "props": {"via": via}}, {})[1]
        self.assertEqual(line("back_button"), "Viewed Made of (back button)")       # Back, not the page moving by itself
        self.assertEqual(line("stepper"), "Viewed Made of (tapped the stepper)")
        self.assertEqual(line("something_new"), "Viewed Made of")                  # an unknown reason: just the step
        self.assertEqual(line(None), "Viewed Made of")

    def test_other_factory_and_window(self):
        r = factory_report.report("MK-NANDI", {})
        self.assertEqual((r["totals"]["link_opens"], r["totals"]["sessions"]), (1, 1))
        with self.assertRaises(ValueError):
            factory_report.report("MK-KAVERI", {"days": "soon"})
        with self.assertRaises(LookupError):
            factory_report.report("MK-NOPE", {})

    def test_route_needs_admin(self):
        self.assertTrue(server.admin_route("GET", "/api/admin/makers/MK-KAVERI/tracking"))
        self.assertEqual(server.STATIC["/admin/factory/"], "admin/factory.html")


if __name__ == "__main__":
    unittest.main()
