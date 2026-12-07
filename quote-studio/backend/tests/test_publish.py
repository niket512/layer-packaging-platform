"""Publishing readiness: migrations, ids, slugs, the admin key, /b/<slug>, events, the funnel, AI caps, contacts,
the fresh demo database. Most tests go through a real HTTP server on a free port.
Run from quote-studio/:  QS_QUIET=1 python3 -m unittest discover -s backend/tests -v"""
import json
import os
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

os.environ["OPENAI_API_KEY"] = ""
os.environ.setdefault("QS_QUIET", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import analytics  # noqa: E402
import ask  # noqa: E402
import budget  # noqa: E402
import catalog  # noqa: E402
import db  # noqa: E402
import llm  # noqa: E402
import server  # noqa: E402
import track  # noqa: E402

ask.MIN_GAP = 0
BROWSER = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148"
ENV_KEYS = ("ADMIN_KEY", "FRAME_ANCESTORS", "REQUIRE_CONTACT", "SEED_ONLY_DEMO", "AI_CAP_VISITOR_DAY",
            "AI_CAP_VISITOR_PHOTOS_DAY", "AI_CAP_GLOBAL_DAY", "OPENAI_API_KEY", "OPENAI_BASE_URL", "HOST")


def fresh_db():
    d = tempfile.mkdtemp()
    db.UPLOADS = Path(d) / "uploads"
    db.init(Path(d) / "t.db")
    server.seed()
    return Path(d)


class Env:
    """Set env vars for one test and put them back."""
    def __init__(self, **kv):
        self.kv, self.old = kv, {}

    def __enter__(self):
        for k, v in self.kv.items():
            self.old[k] = os.environ.get(k)
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = str(v)
        return self

    def __exit__(self, *a):
        for k, v in self.old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


class HttpCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self):
        self.saved = {k: os.environ.get(k) for k in ENV_KEYS}
        for k in ENV_KEYS:
            os.environ.pop(k, None)
        os.environ["OPENAI_API_KEY"] = ""
        self.dir = fresh_db()

    def tearDown(self):
        for k, v in self.saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def req(self, method, path, body=None, headers=None, raw=None):
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        headers = {"User-Agent": BROWSER, **(headers or {})}            # urllib's own UA counts as a bot
        r = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        if data is not None:
            r.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(r, timeout=20) as resp:
                text = resp.read()
                return resp.status, dict(resp.headers), text
        except urllib.error.HTTPError as e:
            with e:
                return e.code, dict(e.headers), e.read()

    def jreq(self, method, path, body=None, headers=None):
        code, h, text = self.req(method, path, body, headers)
        return code, (json.loads(text) if text else None)


# ---------------------------------------------------------------- database

class Migrations(unittest.TestCase):
    def test_legacy_database_upgrades_in_place(self):
        d = Path(tempfile.mkdtemp())
        path = d / "old.db"
        c = sqlite3.connect(path)                     # the schema as it was before versioned migrations
        c.executescript(db.SCHEMA)
        c.execute("insert into makers values (?,?,?,?,?)", ("MK-KAVERI", json.dumps({"profile": {"name": "Kaveri"}}), 1, 1, 1))
        c.execute("insert into makers values (?,?,?,?,?)", ("MK-3F2A1B", json.dumps({"profile": {"name": "Shree Ganesh Packers"}}), 1, 1, 1))
        c.execute("insert into briefs values (?,?,?,?,?,?)", ("BR-ABC123", "s1", "submitted", "{}", 10, 20))
        c.execute("insert into briefs values (?,?,?,?,?,?)", ("BR-DEF456", "", "draft", "{}", 10, 10))
        c.commit()
        c.close()
        db.UPLOADS = d / "uploads"
        db.init(path)
        self.assertEqual(db.schema_version(), db.VERSION)
        self.assertEqual(db.maker_get("MK-KAVERI")["slug"], "kaveri")
        self.assertEqual(db.maker_get("MK-3F2A1B")["slug"], "shree-ganesh-packers")
        b = db.brief_get("BR-ABC123")
        self.assertEqual((b["internal"], b["session_id"], b["sent_at"], b["first_action_at"]), (1, "s1", 20, 20))
        self.assertIsNone(db.brief_get("BR-DEF456")["first_action_at"])
        for t in ("visitors", "events", "contacts", "ai_usage", "meta"):
            self.assertEqual(db.rows(f"select count(*) n from {t}")[0]["n"], 0)
        self.assertIn("latency_ms", db._cols(sqlite3.connect(path), "asks"))
        db.init(path)                                 # idempotent
        self.assertEqual(db.schema_version(), db.VERSION)
        db.brief_put("BR-DEF456", {"x": 1})          # old short ids keep working
        self.assertEqual(db.brief_get("BR-DEF456")["data"], {"x": 1})

    def test_ids_are_long_and_inserts_never_overwrite(self):
        fresh_db()
        self.assertRegex(db.new_id("BR"), r"^BR-[0-9A-F]{12}$")
        first = db.brief_insert({"a": 1})
        real, seq = db.new_id, iter([first, "BR-000000000002"])
        db.new_id = lambda prefix: next(seq)
        try:
            second = db.brief_insert({"a": 2})       # the first id collides: retried, not overwritten
        finally:
            db.new_id = real
        self.assertEqual(second, "BR-000000000002")
        self.assertEqual(db.brief_get(first)["data"], {"a": 1})
        q1 = db.quote_insert(first, "MK-KAVERI", "estimate", {"x": 1})
        self.assertNotEqual(q1, db.quote_insert(first, "MK-KAVERI", "estimate", {"x": 2}))

    def test_slugs(self):
        fresh_db()
        self.assertEqual(db.maker_get("MK-KAVERI")["slug"], "kaveri")
        self.assertEqual(db.maker_by_slug("kaveri")["id"], "MK-KAVERI")
        mid = db.maker_insert({"profile": {"name": "Kaveri"}})
        self.assertEqual(db.maker_get(mid)["slug"], "kaveri-2")          # name clash: numbered
        with self.assertRaises(ValueError):
            db.maker_set_slug(mid, "kaveri")
        with self.assertRaises(ValueError):
            db.maker_set_slug(mid, "x")
        self.assertEqual(db.maker_set_slug(mid, "Kaveri Two"), "kaveri-two")


class FreshDemoDb(unittest.TestCase):
    def test_seed_only_demo_archives_once(self):
        d = Path(tempfile.mkdtemp())
        db.configure(d)
        db.init()
        server.seed()
        db.brief_insert({"old": True})
        with Env(SEED_ONLY_DEMO="1"):
            backup = server.fresh_demo_db()
            server.seed()
            self.assertTrue(backup and backup.exists())
            self.assertEqual(len(db.briefs()), 0)
            self.assertEqual({r["id"] for r in db.makers()}, {m for m, _ in catalog.DEMO_MAKERS})
            db.brief_insert({"new": True})
            self.assertIsNone(server.fresh_demo_db())          # restart with the switch still on keeps data
            self.assertEqual(len(db.briefs()), 1)
        with Env(SEED_ONLY_DEMO=None):
            self.assertIsNone(server.fresh_demo_db())
        db.configure(None)

    def test_public_host_needs_admin_key(self):
        with Env(HOST="0.0.0.0", ADMIN_KEY=None):
            with self.assertRaises(SystemExit):
                server.main()


# ---------------------------------------------------------------- HTTP

class AdminKey(HttpCase):
    def test_admin_routes_need_the_key(self):
        os.environ["ADMIN_KEY"] = "test-key-123"
        for method, path, body in (("GET", "/api/console", None), ("GET", "/api/asks", None),
                                   ("GET", "/api/makers/MK-KAVERI", None),
                                   ("PUT", "/api/makers/MK-KAVERI", {"data": {}}),
                                   ("POST", "/api/makers", {"name": "X"}), ("GET", "/api/makers/MK-KAVERI/quotes", None),
                                   ("GET", "/api/admin/funnel", None), ("POST", "/api/price", {}),
                                   ("POST", "/api/quotes/QT-1/action", {}), ("PATCH", "/api/asks/1", {})):
            code, out = self.jreq(method, path, body)
            self.assertEqual(code, 401, path)
            self.assertTrue(out["admin"])
        self.assertEqual(self.jreq("GET", "/api/console", headers={"X-Admin-Key": "wrong"})[0], 401)
        self.assertEqual(self.jreq("GET", "/api/console", headers={"X-Admin-Key": "test-key-123"})[0], 200)
        self.assertEqual(self.jreq("GET", "/api/console?key=test-key-123")[0], 200)
        self.assertEqual(self.jreq("GET", "/api/admin/funnel", headers={"Authorization": "Bearer test-key-123"})[0], 200)

    def test_brand_routes_stay_public(self):
        os.environ["ADMIN_KEY"] = "test-key-123"
        code, makers = self.jreq("GET", "/api/makers")
        self.assertEqual(code, 200)
        self.assertEqual(next(m for m in makers if m["id"] == "MK-KAVERI")["slug"], "kaveri")
        code, b = self.jreq("POST", "/api/briefs", {"maker": "MK-KAVERI"})
        self.assertEqual(code, 200)
        self.assertEqual(self.jreq("GET", f"/api/briefs/{b['id']}")[0], 200)
        self.assertEqual(self.jreq("GET", "/api/catalog")[0], 200)
        code, h = self.jreq("GET", "/api/health")
        self.assertEqual(set(h), {"ok", "llm", "model"})                  # no counts without the key
        code, h = self.jreq("GET", "/api/health", headers={"X-Admin-Key": "test-key-123"})
        self.assertIn("briefs", h)
        self.assertEqual(h["schema"], db.VERSION)

    def test_no_key_configured_is_local_and_open(self):
        self.assertEqual(self.jreq("GET", "/api/console")[0], 200)

    def test_maker_slug_can_be_changed(self):
        code, m = self.jreq("GET", "/api/makers/MK-NANDI")
        code, out = self.jreq("PUT", "/api/makers/MK-NANDI", {"data": m["data"], "slug": "nandi-boxes"})
        self.assertEqual((code, out["slug"]), (200, "nandi-boxes"))
        code, out = self.jreq("PUT", "/api/makers/MK-NANDI", {"data": m["data"], "slug": "kaveri"})
        self.assertEqual(code, 400)


class BrandLink(HttpCase):
    def test_b_slug_serves_the_studio_locked_to_the_factory(self):
        code, h, page = self.req("GET", "/b/kaveri?utm_source=google&utm_campaign=boxes&gclid=G1&via=lp"
                                        "&ref=https%3A%2F%2Fwww.google.com%2F&landing=%2Flp%2Fstudio%2Fkaveri")
        page = page.decode()
        self.assertEqual(code, 200)
        self.assertIn('window.QS_LINK={"slug": "kaveri", "maker": "MK-KAVERI"', page)
        self.assertIn('data-maker-slug="kaveri"', page)
        self.assertIn("/brand/brand.css", page)                       # the brand studio, unchanged
        self.assertIn("frame-ancestors 'self' https://snaplogo.in", h["Content-Security-Policy"])
        self.assertNotIn("X-Frame-Options", h)
        self.assertIn("qs_vid=", h["Set-Cookie"])
        vid = h["Set-Cookie"].split("qs_vid=")[1].split(";")[0]
        v = db.rows("select * from visitors where id=?", (vid,))[0]
        self.assertEqual((v["utm_source"], v["utm_campaign"], v["gclid"], v["via"], v["referrer"], v["landing_path"]),
                         ("google", "boxes", "G1", "lp", "https://www.google.com/", "/lp/studio/kaveri"))
        # a second visit with other params keeps the first touch
        self.req("GET", "/b/kaveri?utm_source=facebook", headers={"Cookie": f"qs_vid={vid}"})
        self.assertEqual(db.rows("select utm_source from visitors where id=?", (vid,))[0]["utm_source"], "google")
        # the brief made from that page is attributed to the link and the visitor
        code, b = self.jreq("POST", "/api/briefs", {"maker": "MK-KAVERI", "session": "abc123xyz"},
                            headers={"Cookie": f"qs_vid={vid}", "Referer": self.base + "/b/kaveri?via=lp"})
        row = db.brief_get(b["id"])
        self.assertEqual((row["maker_slug"], row["visitor_id"], row["internal"], row["first_action_at"]),
                         ("kaveri", vid, 0, None))
        self.assertEqual(row["data"]["link"], {"slug": "kaveri", "via": "lp"})
        names = [e["name"] for e in db.rows("select name from events order by ts")]
        self.assertEqual(names.count("link_open"), 2)
        self.assertIn("brief_created", names)

    def test_frame_ancestors_env_and_unknown_slug(self):
        os.environ["FRAME_ANCESTORS"] = "'self' https://example.org"
        code, h, _ = self.req("GET", "/b/kaveri")
        self.assertEqual(h["Content-Security-Policy"], "frame-ancestors 'self' https://example.org")
        code, h, _ = self.req("GET", "/brand/")
        self.assertEqual(h["Content-Security-Policy"], "frame-ancestors 'self' https://example.org")
        code, h, _ = self.req("GET", "/maker/")
        self.assertEqual(h["Content-Security-Policy"], "frame-ancestors 'self'")      # the workspace is not framed
        self.assertEqual(self.req("GET", "/b/nobody")[0], 404)

    def test_internal_flag_from_the_link(self):
        code, h, _ = self.req("GET", "/b/kaveri?internal=1")
        vid = h["Set-Cookie"].split("qs_vid=")[1].split(";")[0]
        self.assertEqual(db.rows("select internal from visitors where id=?", (vid,))[0]["internal"], 1)
        code, b = self.jreq("POST", "/api/briefs", {"maker": "MK-KAVERI"}, headers={"Cookie": f"qs_vid={vid}"})
        self.assertEqual(db.brief_get(b["id"])["internal"], 1)


class Events(HttpCase):
    def batch(self, events, **kw):
        return self.req("POST", "/api/events", {"anon_id": "anon-visitor-1", "session_id": "sess-0001",
                                                "events": events, **kw})

    def test_ingest_contract(self):
        code, h, body = self.batch([
            {"event_id": "e-000001", "name": "session_start", "props": {"utm_source": "google", "via": "lp"}},
            {"event_id": "e-000002", "name": "step_view", "step": "L1"},
            {"event_id": "e-000003", "name": "made_up"},                    # not on the allowlist
            {"event_id": "e-000004", "name": "quote_sent"},                 # server-only: refused from the browser
            {"name": "step_view"},                                          # no id
            {"event_id": "e-000005", "name": "choice", "props": {"x": "y" * 3000}},
        ])
        self.assertEqual((code, body), (204, b""))
        self.assertEqual((h["X-Events-Accepted"], h["X-Events-Dropped"]), ("3", "3"))
        code, h, _ = self.batch([{"event_id": "e-000002", "name": "step_view", "step": "L1"}])    # a retry
        self.assertEqual((code, h["X-Events-Accepted"]), (204, "0"))
        ev = {e["id"]: e for e in db.rows("select * from events")}
        self.assertEqual(set(ev), {"c-e-000001", "c-e-000002", "c-e-000005"})
        self.assertTrue(json.loads(ev["c-e-000005"]["props"])["_truncated"])
        self.assertEqual(ev["c-e-000002"]["session_id"], "sess-0001")
        v = db.rows("select * from visitors where id='anon-visitor-1'")[0]
        self.assertEqual((v["utm_source"], v["via"], v["internal"]), ("google", "lp", 0))

    def test_bad_batches(self):
        self.assertEqual(self.req("POST", "/api/events", raw=b"not json")[0], 400)
        self.assertEqual(self.req("POST", "/api/events", {"events": "x"})[0], 400)
        code, h, _ = self.batch([{"event_id": f"e-{i:06d}", "name": "idle"} for i in range(130)])
        self.assertEqual((code, h["X-Events-Accepted"], h["X-Events-Dropped"]), (204, "100", "30"))
        self.assertEqual(self.req("POST", "/api/events", raw=b"x" * (300 * 1024))[0], 413)

    def test_internal_is_sticky(self):
        self.batch([{"event_id": "e-100001", "name": "idle"}], internal=True)
        self.batch([{"event_id": "e-100002", "name": "idle"}])
        self.assertEqual([e["internal"] for e in db.rows("select internal from events order by id")], [1, 1])

    def test_step_view_raises_step_reached(self):
        code, b = self.jreq("POST", "/api/briefs", {"maker": "MK-KAVERI"})
        self.batch([{"event_id": "e-200001", "name": "step_view", "step": "L3", "brief_id": b["id"]},
                    {"event_id": "e-200002", "name": "step_view", "step": "L2", "brief_id": b["id"]}])
        row = db.brief_get(b["id"])
        self.assertEqual((row["step_reached"], row["visitor_id"], row["session_id"]), ("L3", "anon-visitor-1", "sess-0001"))


class Funnel(HttpCase):
    def test_events_posted_show_in_the_funnel(self):
        """End to end: two sessions walk the steps, one sends; the funnel endpoint returns the counts."""
        os.environ["ADMIN_KEY"] = "funnel-key"
        key = {"X-Admin-Key": "funnel-key"}
        code, b1 = self.jreq("POST", "/api/briefs", {"maker": "MK-KAVERI"}, headers={"X-Anon-Id": "anon-aaaa1", "X-Session-Id": "sess-aaaa1"})
        code, b2 = self.jreq("POST", "/api/briefs", {"maker": "MK-KAVERI"}, headers={"X-Anon-Id": "anon-bbbb2", "X-Session-Id": "sess-bbbb2"})
        t = int(time.time() * 1000) - 60000         # client clocks in ms; far-off clocks get server time
        for anon, sess, bid, steps in (("anon-aaaa1", "sess-aaaa1", b1["id"], ["L1", "L2", "L3", "L4", "review"]),
                                       ("anon-bbbb2", "sess-bbbb2", b2["id"], ["L1", "L2"])):
            evs = [{"event_id": f"{sess}-start", "name": "session_start", "ts": t,
                    "props": {"utm_source": "google", "utm_campaign": "mailers"}}]
            evs += [{"event_id": f"{sess}-{s}", "name": "step_view", "step": s, "path": "box", "brief_id": bid,
                     "ts": t + 1000 * (i + 1)} for i, s in enumerate(steps)]
            evs += [{"event_id": f"{sess}-c1", "name": "choice", "brief_id": bid, "ts": t + 9000,
                     "props": {"field": "print_look", "prev_source": "preset", "source": "recommended_accepted"}},
                    {"event_id": f"{sess}-sc", "name": "step_complete", "step": "L1", "ts": t + 9500,
                     "props": {"ms_on_step": 4000 if anon.endswith("1") else 8000}},
                    {"event_id": f"{sess}-p", "name": "price_shown", "ts": t + 9800,
                     "props": {"kind": "range", "low": 20, "high": 30}}]
            code, _h, _ = self.req("POST", "/api/events", {"anon_id": anon, "session_id": sess, "events": evs})
            self.assertEqual(code, 204)
        # session 1 sends: the server logs quote_sent itself, with the contact
        self.jreq("POST", f"/api/briefs/{b1['id']}/config", {"set": {"style": "mailer", "inner_dims": [250, 180, 80],
                                                                     "quantity": 1000, "print_look": "logo"}, "lite": True},
                  headers={"X-Anon-Id": "anon-aaaa1", "X-Session-Id": "sess-aaaa1"})
        code, sent = self.jreq("POST", f"/api/briefs/{b1['id']}/submit",
                               {"contact": {"name": "Asha", "phone": "+91 98765 43210"}},
                               headers={"X-Anon-Id": "anon-aaaa1", "X-Session-Id": "sess-aaaa1"})
        self.assertEqual(code, 200, sent)
        self.assertEqual(self.jreq("GET", "/api/admin/funnel")[0], 401)
        code, f = self.jreq("GET", "/api/admin/funnel?since=2020-01-01", headers=key)
        self.assertEqual(code, 200)
        tot = f["totals"]
        self.assertEqual((tot["visitors"], tot["sessions"], tot["briefs"], tot["briefs_active"], tot["briefs_sent"],
                          tot["contacts"]), (2, 2, 2, 1, 1, 1))
        fun = {r["step"]: r["sessions"] for r in f["funnel"]}
        self.assertEqual(fun, {"L1": 2, "L2": 2, "L3": 1, "L4": 1, "review": 1})
        self.assertEqual(f["drop_off"], [{"step": "L2", "sessions": 1}])
        self.assertEqual(f["time_on_step"], [{"step": "L1", "n": 2, "median_ms": 6000, "p75_ms": 7000}])
        self.assertEqual(f["choices"], [{"field": "print_look", "prev_source": "preset",
                                         "source": "recommended_accepted", "n": 2}])
        self.assertEqual(f["attribution"]["first_touch"][0]["visitors"], 2)
        self.assertEqual(f["attribution"]["first_touch"][0]["sent"], 1)
        self.assertEqual({r["sent"]: r["sessions"] for r in f["price_at_exit"]}, {1: 1, 0: 1})
        self.assertEqual(f["paths"], [{"path": "box", "switched": 0, "sessions": 2, "sent": 1}])
        self.assertEqual(f["steps_reached"][0]["step"], "review")
        # our own testing stays out unless asked for
        self.req("POST", "/api/events", {"anon_id": "anon-cccc3", "session_id": "sess-cccc3", "internal": True,
                                         "events": [{"event_id": "int-000001", "name": "step_view", "step": "L1"}]})
        code, f = self.jreq("GET", "/api/admin/funnel", headers=key)
        self.assertEqual({r["step"]: r["sessions"] for r in f["funnel"]}["L1"], 2)
        code, f = self.jreq("GET", "/api/admin/funnel?internal=1", headers=key)
        self.assertEqual({r["step"]: r["sessions"] for r in f["funnel"]}["L1"], 3)
        self.assertEqual(self.jreq("GET", "/api/admin/funnel?since=yesterday", headers=key)[0], 400)

    def test_every_query_runs_on_an_empty_database(self):
        qs = analytics.queries()
        self.assertGreaterEqual(len(qs), 14)
        out = analytics.funnel({})
        self.assertEqual(out["totals"]["briefs"], 0)
        self.assertEqual(out["errors"], {"sessions_with_error": 0, "dropped_within_60s": 0})


class SendAndContact(HttpCase):
    def ready(self):
        code, b = self.jreq("POST", "/api/briefs", {"maker": "MK-KAVERI"})
        self.jreq("POST", f"/api/briefs/{b['id']}/config", {"set": {"style": "mailer", "inner_dims": [250, 180, 80],
                                                                    "quantity": 1000, "print_look": "logo"}, "lite": True})
        return b["id"]

    def test_contact_validation_and_storage(self):
        bid = self.ready()
        self.assertIsNotNone(db.brief_get(bid)["first_action_at"])            # a tap is a real action
        code, out = self.jreq("POST", f"/api/briefs/{bid}/submit", {"contact": {"name": "Asha", "phone": "12345"}})
        self.assertEqual((code, out["field"]), (400, "phone"))
        # the box studio asks only the WhatsApp number (no name, founder 7 Dec); a name sent anyway is kept, tidied
        code, out = self.jreq("POST", f"/api/briefs/{bid}/submit", {"contact": {"phone": "098765-43210"}})
        self.assertEqual(code, 200)
        self.assertEqual([(c["name"], c["phone"]) for c in db.contacts_for_brief(bid)], [("", "+919876543210")])
        row = db.brief_get(bid)
        self.assertTrue(row["sent_at"])
        ev = db.rows("select props from events where name='quote_sent'")
        self.assertTrue(json.loads(ev[0]["props"])["contact_captured"])
        self.assertEqual(db.rows("select count(*) n from events where name='contact_submitted'")[0]["n"], 1)

    def test_number_is_optional(self):
        bid = self.ready()                             # an empty number: sent, nothing kept
        code, _ = self.jreq("POST", f"/api/briefs/{bid}/submit", {"contact": {"phone": "  "}})
        self.assertEqual(code, 200)
        self.assertEqual(db.contacts_for_brief(bid), [])

    def test_require_contact_switch(self):
        os.environ["REQUIRE_CONTACT"] = "1"
        bid = self.ready()
        code, out = self.jreq("POST", f"/api/briefs/{bid}/submit")
        self.assertEqual((code, out["missing"]), (400, ["contact"]))
        os.environ.pop("REQUIRE_CONTACT")
        self.assertEqual(self.jreq("POST", f"/api/briefs/{bid}/submit")[0], 200)        # off by default

    def test_an_ask_is_an_action_and_an_event(self):
        bid = self.ready()
        db.brief_cols(bid, first_action_at=None)
        code, out = self.jreq("POST", f"/api/briefs/{bid}/ask", {"level": "L3", "text": "make it 5 ply"})
        self.assertEqual(code, 200, out)
        row = db.brief_get(bid)
        self.assertEqual(row["step_reached"], "L3")
        self.assertIsNotNone(row["first_action_at"])
        ev = db.rows("select step, props from events where name='ask'")
        self.assertEqual((ev[0]["step"], json.loads(ev[0]["props"])["engine"]), ("L3", "rules"))
        self.assertIsNotNone(db.rows("select latency_ms from asks")[0]["latency_ms"])
        code, _ = self.jreq("POST", f"/api/briefs/{bid}/preview", {"set": {"quantity": 2000}})
        self.assertEqual(code, 200)

    def test_page_load_brief_is_not_an_action(self):
        code, b = self.jreq("POST", "/api/briefs", {"maker": "MK-KAVERI"})
        self.jreq("GET", f"/api/briefs/{b['id']}/families")
        self.jreq("POST", f"/api/briefs/{b['id']}/designs", {"family": "mailer"})
        self.assertIsNone(db.brief_get(b["id"])["first_action_at"])

    def test_errors_are_logged(self):
        code, b = self.jreq("POST", "/api/briefs", {"maker": "MK-KAVERI"})
        self.assertEqual(self.jreq("POST", f"/api/briefs/{b['id']}/submit")[0], 400)   # still needs a size
        e = db.rows("select brief_id, props from events where name='server_error'")
        self.assertEqual(e[0]["brief_id"], b["id"])
        self.assertEqual(json.loads(e[0]["props"])["status"], 400)


# ---------------------------------------------------------------- AI caps

class FakeOpenAI(BaseHTTPRequestHandler):
    calls = 0

    def log_message(self, *a):
        pass

    def do_POST(self):
        FakeOpenAI.calls += 1
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        content = json.dumps({"reply": "Here you go", "matches": [], "set": {}, "unmet": [], "go": None})
        out = json.dumps({"choices": [{"message": {"content": content}}],
                          "usage": {"prompt_tokens": 1000, "completion_tokens": 100}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)


class Device(unittest.TestCase):
    def test_ua_class(self):
        self.assertEqual(track.ua_class(BROWSER), "mobile")
        self.assertEqual(track.ua_class("Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) Safari/605"), "desktop")
        self.assertEqual(track.ua_class("Mozilla/5.0 (iPad; CPU OS 17_0) Safari"), "tablet")
        self.assertEqual(track.ua_class("UptimeRobot/2.0"), "bot")
        self.assertEqual(track.ua_class(""), "bot")


class Budget(unittest.TestCase):
    def setUp(self):
        fresh_db()

    def test_caps_per_visitor_photos_and_global(self):
        with Env(AI_CAP_VISITOR_DAY="2", AI_CAP_VISITOR_PHOTOS_DAY="1", AI_CAP_GLOBAL_DAY="3"):
            track.begin({"X-Anon-Id": "anon-cap-1"}, "/api/briefs/BR-X/ask")
            try:
                self.assertIsNone(budget.take(photo=True))
                self.assertEqual(budget.take(photo=True), "visitor_photos")
                self.assertIsNone(budget.take())
                self.assertEqual(budget.take(), "visitor")
                self.assertEqual(track.ctx()["capped"], "visitor_photos")       # logged once per request
            finally:
                track.end()
            track.begin({"X-Anon-Id": "anon-cap-2"}, "/api/briefs/BR-Y/ask")
            try:
                self.assertIsNone(budget.take())
                self.assertEqual(budget.take(), "global")
            finally:
                track.end()
            self.assertEqual(budget.usage()["calls"], 3)
            self.assertEqual(db.rows("select count(*) n from events where name='ai_capped'")[0]["n"], 2)
        with Env(AI_CAP_GLOBAL_DAY="0"):                 # 0 switches a cap off
            self.assertIsNone(budget.take())

    def test_over_the_cap_the_ask_answers_with_rules(self):
        fake = ThreadingHTTPServer(("127.0.0.1", 0), FakeOpenAI)
        threading.Thread(target=fake.serve_forever, daemon=True).start()
        FakeOpenAI.calls = 0
        try:
            with Env(OPENAI_API_KEY="sk-test-not-real", OPENAI_BASE_URL=f"http://127.0.0.1:{fake.server_address[1]}",
                     AI_CAP_VISITOR_DAY="1"):
                outs = []
                for n in range(2):
                    b = server.h_brief_create(None, {"maker": "MK-KAVERI"})
                    track.begin({"X-Anon-Id": "anon-cap-9"}, f"/api/briefs/{b['id']}/ask")
                    try:
                        outs.append(ask.h_ask((b["id"],), {"level": "L1", "text": "zqx wobble flarn"}, server.H))
                    finally:
                        track.end()
                self.assertEqual([o["engine"] for o in outs], ["llm", "rules"])
                self.assertEqual(FakeOpenAI.calls, 1)
                a = db.rows("select engine, model, cost_inr, latency_ms from asks order by id")
                self.assertGreater(a[0]["cost_inr"], 0)                     # 1000 in / 100 out tokens
                self.assertIsNotNone(a[0]["latency_ms"])
                self.assertEqual(a[1]["engine"], "rules")
                capped = db.rows("select props from events where name='ai_capped'")
                self.assertEqual(json.loads(capped[0]["props"])["scope"], "visitor")
                asks = [json.loads(r["props"]) for r in db.rows("select props from events where name='ask' order by ts")]
                self.assertEqual(asks[1]["capped"], "visitor")
        finally:
            fake.shutdown()
            fake.server_close()


if __name__ == "__main__":
    unittest.main()
