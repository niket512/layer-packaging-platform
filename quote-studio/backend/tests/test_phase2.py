"""Phase 2 (before sharing the link): the browser tracker's contract with the server, name and phone on Send, the
locked /b/<slug> page and the iframe fixes. The browser side is driven end to end with Playwright by hand
(docs/publishing/HANDOFF.md, Step 2); these tests pin what the server and the static files promise.
Run from quote-studio/:  QS_QUIET=1 python3 -m unittest discover -s backend/tests -v"""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_publish import HttpCase  # noqa: E402  (also sets sys.path and the env)

import db  # noqa: E402
import server  # noqa: E402
import track  # noqa: E402

WEB = Path(__file__).resolve().parents[2] / "web"
BRAND = WEB / "brand"
ANON, SESS = "a-0123456789abcdef", "s-0123456789abcdef"


def brand_sources():
    return {p.name: p.read_text() for p in sorted(BRAND.glob("*.js"))}


class TrackerContract(unittest.TestCase):
    """The event names the front end sends are the ones the server accepts, and never the server's own."""

    def names_sent(self):
        out = {}
        for name, src in brand_sources().items():
            for m in re.finditer(r"""\btrack\(\s*'([a-z_]+)'""", src):
                out.setdefault(m.group(1), set()).add(name)
        return out

    def test_every_client_event_is_on_the_allowlist(self):
        sent = self.names_sent()
        self.assertTrue(sent, "no track('…') calls found in web/brand")
        unknown = {n: sorted(f) for n, f in sent.items() if n not in track.CLIENT_EVENTS}
        self.assertEqual(unknown, {}, "events the server would drop")
        self.assertFalse(set(sent) & track.SERVER_EVENTS, "the browser must not send the server's own events")

    def test_the_launch_events_are_all_sent(self):
        # r4_instrumentation.md section 5 "Launch", plus the Phase 2 list in HANDOFF.md
        need = {"session_start", "step_view", "step_complete", "path_switch", "choice", "price_shown", "view",
                "ask_sent", "ask_suggestion_tap", "ask_undo", "photo_upload", "logo_upload", "cant_make",
                "factory_switch", "error", "idle", "active", "page_hidden", "send_click", "contact_shown"}
        self.assertEqual(need - set(self.names_sent()), set())

    def test_tracker_loads_first_and_keeps_text_and_contacts_out(self):
        src = brand_sources()
        first_import = re.search(r"^import .*$", src["brand.js"], re.M).group(0)
        self.assertIn("./track.js", first_import, "track.js must wrap fetch before any API call")
        t = src["track.js"]
        for h in ("X-Anon-Id", "X-Session-Id", "X-Internal", "sendBeacon", "visibilitychange", "keepalive"):
            self.assertIn(h, t)
        self.assertIn("QS_LINK", t)                            # adopts the /b/<slug> visitor id
        ask = src["ask.js"]
        sent = re.search(r"track\('ask_sent', \{([^}]*)\}", ask).group(1)
        self.assertNotIn("text:", sent)                        # the length, never the words
        look = src["look.js"]
        for m in re.finditer(r"track\('([a-z_]+)', \{([^}]*)\}", look):
            self.assertNotRegex(m.group(2), r"\b(name|phone)\b", m.group(1))
        self.assertNotRegex(look, r"localStorage|sessionStorage")   # the phone is never kept in the browser

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_brand_scripts_parse(self):
        for p in sorted(BRAND.glob("*.js")):
            r = subprocess.run(["node", "--check", str(p)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f"{p.name}: {r.stderr}")

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_phone_rule_matches_the_server(self):
        src = (BRAND / "look.js").read_text()
        rx = re.search(r"export const phoneOk = s => /(.+?)/\.test", src).group(1)
        strip = re.search(r"const PHONE_DIGITS = s => String\(s \|\| ''\)\.replace\(/(.+?)/g", src).group(1)
        samples = ["9876543210", "+91 98765 43210", "098765-43210", "(+91) 98765.43210", "919876543210",
                   "12345", "5876543210", "98765432101", "+44 7911 123456", "", "98765 4321a"]
        js = ("const re=/" + rx + "/, st=/" + strip + "/g;"
              "console.log(JSON.stringify(" + json.dumps(samples) + ".map(s=>re.test(String(s).replace(st,'')))))")
        got = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
        want = []
        for s in samples:
            try:
                server.clean_contact({"name": "A", "phone": s})
                want.append(True)
            except server.ApiError:
                want.append(False)
        self.assertEqual(dict(zip(samples, got)), dict(zip(samples, want)))


class LockedLink(HttpCase):
    def test_link_page_hides_the_picker_and_keeps_the_logo_on_the_link(self):
        code, _, page = self.req("GET", "/b/kaveri?internal=1")
        page = page.decode()
        self.assertEqual(code, 200)
        self.assertIn('<a class="logo" href="/b/kaveri">', page)
        self.assertNotIn('<a class="logo" href="/">', page)
        self.assertIn('data-maker-slug="kaveri"', page)
        css = (BRAND / "brand.css").read_text()
        self.assertIn("html[data-maker-slug] .top .factory", css)   # hidden before any script runs
        code, _, plain = self.req("GET", "/brand/")
        self.assertIn('<a class="logo" href="/">', plain.decode())    # the demo page keeps its picker and logo

    def test_new_box_uses_an_in_page_confirm(self):
        src = (BRAND / "brand.js").read_text()
        self.assertNotRegex(src, r"(?<![\w.])confirm\(\s*['\"`]")             # no native confirm(): it breaks in the iframe
        self.assertIn("confirmIn(", src)

    def test_tracker_is_served_as_javascript(self):
        code, h, body = self.req("GET", "/brand/track.js")
        self.assertEqual(code, 200)
        self.assertTrue(h["Content-Type"].startswith(("application/javascript", "text/javascript")))
        self.assertIn(b"export function track", body)


class TrackerOverHttp(HttpCase):
    def test_ids_from_headers_stamp_the_brief_and_server_events(self):
        hdr = {"X-Anon-Id": ANON, "X-Session-Id": SESS, "X-Internal": "1", "Referer": self.base + "/b/kaveri"}
        code, b = self.jreq("POST", "/api/briefs", {"maker": "MK-KAVERI", "link": "kaveri", "via": "lp/studio/kaveri"}, hdr)
        self.assertEqual(code, 200)
        row = db.brief_get(b["id"])
        self.assertEqual((row["visitor_id"], row["session_id"], row["maker_slug"], row["internal"]), (ANON, SESS, "kaveri", 1))
        ev = db.rows("select * from events where name='brief_created'")[0]
        self.assertEqual((ev["visitor_id"], ev["session_id"], ev["internal"]), (ANON, SESS, 1))

    def test_a_beacon_batch_is_accepted_and_retries_are_ignored(self):
        batch = {"anon_id": ANON, "session_id": SESS, "internal": True,
                 "attribution": {"utm_source": "google", "utm_campaign": "boxes", "via": "lp/studio/kaveri"},
                 "events": [{"event_id": "e-000001", "name": "session_start", "ts": 1764936000123, "step": "L1", "path": "box",
                             "props": {"utm_source": "google", "viewport": "390x844"}},
                            {"event_id": "e-000002", "name": "step_view", "step": "L1", "path": "box", "props": {"index": 0, "via": "load"}},
                            {"event_id": "e-000003", "name": "choice", "step": "L1", "path": "box",
                             "props": {"field": "family", "value": "mailer", "prev_source": "none", "source": "tap"}},
                            {"event_id": "e-000004", "name": "page_hidden", "props": {"last_step": "L1", "ms_on_step": 900}}]}
        raw = json.dumps(batch).encode()
        code, h, _ = self.req("POST", "/api/events", raw=raw, headers={"Content-Type": "application/json"})
        self.assertEqual((code, h["X-Events-Accepted"], h["X-Events-Dropped"]), (204, "4", "0"))
        code, h, _ = self.req("POST", "/api/events", raw=raw)                  # the same batch again (a retry)
        self.assertEqual((code, h["X-Events-Accepted"], h["X-Events-Dropped"]), (204, "0", "4"))
        v = db.rows("select * from visitors where id=?", (ANON,))[0]
        self.assertEqual((v["utm_source"], v["utm_campaign"], v["via"], v["internal"]), ("google", "boxes", "lp/studio/kaveri", 1))

    def test_the_funnel_counts_tracked_sessions_only_with_internal(self):
        self.test_a_beacon_batch_is_accepted_and_retries_are_ignored()
        _, out = self.jreq("GET", "/api/admin/funnel?since=2020-01-01&internal=1")
        self.assertEqual(out["totals"]["sessions"], 1)
        self.assertIn({"path": "box", "step": "L1", "sessions": 1}, out["funnel"])
        _, out = self.jreq("GET", "/api/admin/funnel?since=2020-01-01")
        self.assertEqual(out["totals"]["sessions"], 0)


class SendWithContact(HttpCase):
    def ready(self):
        code, b = self.jreq("POST", "/api/briefs", {"maker": "MK-KAVERI"})
        self.jreq("POST", f"/api/briefs/{b['id']}/config", {"set": {"style": "mailer", "inner_dims": [250, 180, 80],
                                                                    "quantity": 1000, "print_look": "logo"}, "lite": True})
        return b["id"]

    def test_review_shows_the_saved_contact_masked(self):
        bid = self.ready()
        _, rv = self.jreq("GET", f"/api/briefs/{bid}/review")
        self.assertIsNone(rv["contact"])
        code, _ = self.jreq("POST", f"/api/briefs/{bid}/submit", {"contact": {"name": "Asha R", "phone": "+91 98765 43210"}})
        self.assertEqual(code, 200)
        _, rv = self.jreq("GET", f"/api/briefs/{bid}/review")
        self.assertEqual(rv["contact"], {"name": "Asha R", "phone_end": "3210"})
        self.assertNotIn("9876543210", json.dumps(rv))                 # the full number never goes back out

    def test_require_contact_then_a_resend_reuses_it(self):
        os.environ["REQUIRE_CONTACT"] = "1"
        bid = self.ready()
        code, out = self.jreq("POST", f"/api/briefs/{bid}/submit", {})
        self.assertEqual((code, out["missing"]), (400, ["contact"]))
        code, _ = self.jreq("POST", f"/api/briefs/{bid}/submit", {"contact": {"name": "Asha", "phone": "9876543210"}})
        self.assertEqual(code, 200)
        self.jreq("POST", f"/api/briefs/{bid}/config", {"set": {"quantity": 2000}, "lite": True})
        code, out = self.jreq("POST", f"/api/briefs/{bid}/submit", {})      # "Send the update": no form again
        self.assertEqual(code, 200)
        sent = db.rows("select props from events where name='quote_sent' order by ts")
        self.assertEqual([json.loads(r["props"])["contact_captured"] for r in sent], [True, True])
        self.assertEqual(len(db.contacts_for_brief(bid)), 1)


if __name__ == "__main__":
    unittest.main()
