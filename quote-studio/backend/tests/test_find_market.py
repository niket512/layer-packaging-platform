"""The box marketplace at /find/ (find_market.py), against the demo factories."""
import base64
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from unittest import mock
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import analytics  # noqa: E402
import db  # noqa: E402
import designs  # noqa: E402
import find_market  # noqa: E402
import find_report  # noqa: E402
import llm  # noqa: E402
import pricing  # noqa: E402
import server  # noqa: E402


class FindMarket(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.configure()
        db.init()
        server.seed()
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def call(self, path, body=None, headers=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data, {"Content-Type": "application/json", **(headers or {})})
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.headers, r.read()

    def test_page_is_served_unlisted_and_can_be_framed_by_the_site(self):
        headers, page = self.call("/find/")
        self.assertIn(b"app.js", page)
        self.assertIn("https://snaplogo.in", headers["Content-Security-Policy"])
        self.assertEqual(headers["X-Robots-Tag"], "noindex")

    def test_its_files_are_asked_for_together_and_kept(self):
        page = self.call("/find/")[1].decode()
        for name in ("/find/app.js", "/find/model.js", "/find/track.js", "/shared/boxart.js"):
            self.assertRegex(page, f'<link rel="modulepreload" href="{name}\\?v=\\w+">')
            self.assertIn(f'"{name}": "{name}?v=', page)
        self.assertLess(page.index('type="importmap"'), page.index('rel="modulepreload"'))
        src = page.split('<script type="module" src="')[1].split('"')[0]
        self.assertIn("immutable", self.call(src)[0]["Cache-Control"])
        for kind in ("rigid", "corrugated", "carton"):               # the first screen is there before the app is
            self.assertRegex(page, f'data-act="browse"[^>]* data-v="{kind}"')
        self.assertEqual(page.count('class="boxart"'), 3)
        self.assertIn("Discover manufacturers with AI and get instant quotes", page)

    def test_manufacturers_first_page(self):
        page = self.call("/", headers={"Host": "manlink.in", "X-Forwarded-Proto": "https"})[1].decode()
        for name in ("/directory/app.min.js", "/find/card.js", "/find/share.js"):
            self.assertIn(f'"{name}": "{name}?v=', page)
        self.assertIn('data-page="suppliers"', page)
        self.assertIn("immutable", self.call(page.split('<script type="module" src="')[1].split('"')[0])[0]["Cache-Control"])

    def test_options(self):
        materials = json.loads(self.call("/api/find/options")[1])["materials"]
        self.assertIn("corrugated", materials)
        self.assertIn("rigid", materials)

    def test_recommends_a_box_and_the_factories_that_can_make_it_with_no_money(self):
        raw = self.call("/api/find/recommend",
                        {"text": "1,000 boxes for soy candles sent by courier, delivered to Pune"})[1]
        out = json.loads(raw)
        self.assertEqual(out["spec"]["material"], "corrugated")
        self.assertTrue(all(p.get("why") for p in out["parts"]))
        self.assertTrue(any(m["can"] for m in out["makers"]))
        self.assertTrue(all(m["why"] for m in out["makers"] if not m["can"]))
        for word in (b'"per_box"', b'price', b'_inr', "₹".encode()):
            self.assertNotIn(word, raw)

    def test_each_listed_maker_quotes_from_its_own_rate_card_and_there_is_no_general_figure(self):
        said = {"design": "0427", "material": "corrugated", "inner_dims": [200, 150, 60], "quantity": 1000,
                "print_look": "logo"}                              # what the factory's own page asks, nothing more
        ask = lambda body: json.loads(self.call("/api/find/quotes", body)[1])
        card = {**next(r for r in db.makers() if r["slug"] == "kaveri")["data"]}
        card.pop("_demo_version", None)
        real = {"id": "MK-TESTSVT", "slug": "svt-prints", "active": 1, "rates_set_at": 1, "updated": 1,
                "data": {**card, "profile": {**card["profile"], "name": "SVT Prints", "demo": False}}}
        with mock.patch.object(server.market, "published", lambda _db: []):
            self.assertEqual(ask({"fields": said}), {"quotes": []})     # nobody's card: no price at all
        other = {**real, "slug": "someone-else"}
        get = server.db.maker_get
        with mock.patch.object(server.market, "published", lambda _db: [real, other]), \
                mock.patch.object(server.db, "maker_get", lambda i: real if i == real["id"] else get(i)):
            out = ask({"fields": said})["quotes"]
        self.assertEqual([q["maker"] for q in out], [find_market.QUOTING["svt-prints"]])
        self.assertEqual(set(out[0]), {"maker", "per_box", "order", "one_time", "priced", "gst_pct", "lead_days",
                                       "min_qty", "below_min", "basis"})                 # no rates, no cost lines
        brief = {"fields": {}, "assets": {}}                       # the same price the factory's own page works out
        with mock.patch.object(server.db, "maker_get", lambda _id: real):
            server.set_scope(brief, real["id"])
        server.spec.set_fields(brief, said, "user")
        eff, _ = server.spec.effective(brief)
        want = server.pricing.quote(server.spec.pricing_spec(eff), real["data"], breaks=[1000])["selected"]["landed_per_box"]
        self.assertEqual(out[0]["per_box"], want)
        self.assertIn(f"{eff['print_method']} print", out[0]["priced"])      # no method asked: theirs, and it says which
        # our recommended board is priced where their card can, and left out where it can't
        with mock.patch.object(server.market, "published", lambda _db: [real]), \
                mock.patch.object(server.db, "maker_get", lambda _id: real):
            plain = ask({"fields": said})["quotes"][0]
            thick = ask({"fields": said, "prefer": {"ply": 5}})["quotes"][0]
            unknown = ask({"fields": said, "prefer": {"print_method": "no_such_press"}})["quotes"][0]
        self.assertIn("5-ply", thick["priced"])
        self.assertGreater(thick["per_box"], plain["per_box"])
        self.assertEqual(unknown, plain)
        for bad in ({"fields": {**said, "quantity": 0}}, {"fields": {**said, "inner_dims": [1, 1]}},
                    {"fields": {k: v for k, v in said.items() if k != "print_look"}}, {"spec": said}):
            with self.assertRaises(urllib.error.HTTPError):
                self.call("/api/find/quotes", bad)

    def test_the_makers_who_can_quote_are_on_the_list(self):
        listed = json.loads((Path(__file__).resolve().parents[2] / "web/find/makers.json").read_text())["makers"]
        names = {m["id"]: m["name"] for m in listed}
        self.assertTrue(names[find_market.QUOTING["svt-prints"]].startswith("SVT Prints"))
        self.assertTrue(names[find_market.QUOTING["ascella"]].startswith("Ascella"))

    def test_real_makers_can_be_asked_for_anything_the_studio_knows(self):
        cat = json.loads(self.call("/api/find/catalogue")[1])
        self.assertIn("soft_touch", cat["finishes"])
        self.assertIn("magnet_ribbon", cat["materials"]["rigid"]["closure"])
        raw = self.call("/api/find/recommend",
                        {"text": "300 rigid gift hamper boxes", "any_maker": True,
                         "fields": {"material": "rigid", "closure": "magnet_ribbon", "finish": "soft_touch"}})[1]
        out = json.loads(raw)
        self.assertEqual((out["spec"]["closure"], out["spec"]["finish"]), ("magnet_ribbon", "soft_touch"))
        self.assertEqual((out["makers"], out["limits"], out["scarce"]), ([], [], {}))     # the page matches them
        self.assertIn(out["spec"]["print_method"], cat["materials"]["rigid"]["prints"])
        for word in (b'"per_box"', b'price', b'_inr', "₹".encode()):
            self.assertNotIn(word, raw)
    def test_a_plain_card_carton_is_sized_to_its_item_and_a_cushioned_box_keeps_its_room(self):
        ask = lambda f: json.loads(self.call("/api/find/recommend", {
            "text": "2000 boxes for a 30 ml serum bottle", "any_maker": True, "fields": f,
            "answers": {"my_dims": [38, 38, 114]}})[1])
        why = lambda o: next(p["why"] for p in o["parts"] if p["key"] == "inner_dims")
        carton = ask({"material": "carton"})
        self.assertEqual(carton["spec"]["inner_dims"], [42, 42, 118])          # 2 mm a side, no holder to leave room for
        self.assertIn("2 mm on every side so it slides in", why(carton))
        boxed = ask({"material": "corrugated"})
        self.assertGreater(boxed["spec"]["inner_dims"][0], 60)
        self.assertIn("cushion", why(boxed))

    def test_their_own_paper_layers_are_shown_as_typed_and_priced_on_the_makers_card(self):
        own = {"top": [200, 22], "medium": [200, 20], "inner": [150, 18]}
        heavy = {"top": [300, 30], "medium": [180, 30], "inner": [300, 30]}
        ask = lambda f: json.loads(self.call("/api/find/recommend", {
            "text": "boxes for soy candles", "any_maker": True,
            "fields": {"material": "corrugated", "design": "0427", "ply": 3, **f}})[1])
        start = ask({})["layers"]                                    # what a combination starts from
        self.assertEqual([(x["key"], x["gsm"], x["bf"]) for x in start],
                         [("top", 150, 18), ("medium", 120, 18), ("inner", 150, 18)])
        out = ask({"strength": "custom_job", "custom_grade": own})
        board = next(p for p in out["parts"] if p["key"] == "board")
        self.assertIn("Top liner 200/22 · Flute paper 200/20 · Inner liner 150/18", board["spec"])
        self.assertIn("priced as 180", board["why"])
        self.assertEqual([x["gsm"] for x in out["layers"]], [200, 200, 150])     # as typed, not as capped

        card = {**next(r for r in db.makers() if r["slug"] == "kaveri")["data"]}
        card.pop("_demo_version", None)
        real = {"id": "MK-TESTSVT", "slug": "svt-prints", "active": 1, "rates_set_at": 1, "updated": 1,
                "data": {**card, "profile": {**card["profile"], "name": "SVT Prints", "demo": False}}}
        said = {"design": "0427", "material": "corrugated", "inner_dims": [200, 150, 60], "quantity": 1000,
                "print_look": "logo", "ply": 3}
        get = server.db.maker_get
        with mock.patch.object(server.market, "published", lambda _db: [real]), \
                mock.patch.object(server.db, "maker_get", lambda i: real if i == real["id"] else get(i)):
            price = lambda f: json.loads(self.call("/api/find/quotes", {"fields": {**said, **f}})[1])["quotes"][0]["per_box"]
            self.assertGreater(price({"strength": "custom_job", "custom_grade": heavy}), price({}))
        for bad in ({"top": [900, 18], "medium": [120, 18], "inner": [150, 18]}, {"top": [150, 18]}, None):
            for path in ("/api/find/recommend", "/api/find/quotes"):
                with self.assertRaises(urllib.error.HTTPError):
                    self.call(path, {"text": "soy candles", "fields": {**said, "strength": "custom_job", "custom_grade": bad}})

    def test_the_board_names_its_paper_weights_its_built_flute_and_a_custom_strength(self):
        ask = lambda f: json.loads(self.call("/api/find/recommend", {
            "text": "boxes for soy candles", "any_maker": True,
            "fields": {"material": "corrugated", "design": "0427", **f}})[1])
        board = lambda o: next(p for p in o["parts"] if p["key"] == "board")
        out = ask({})
        self.assertIn(" / ".join(f"{x['gsm']:g}" for x in out["layers"]), board(out)["spec"])   # the boxes to type over
        self.assertNotIn("Standard", board(out)["why"])                  # no grade is named: the weights are
        pasted = ask({"material": "carton", "backing": "flute", "design": "TUCK"})["layers"]
        self.assertEqual([x["key"] for x in pasted if not x.get("hidden")], ["medium", "inner"])
        five = ask({"ply": 5})
        self.assertEqual(len(five["spec"]["flute"]), 2)                  # the flute as built, so the list can show it
        self.assertIn(five["spec"]["flute"], board(five)["value"])
        own = ask({"strength": "bs_12_5"})
        self.assertIn("BS 12.5", board(own)["spec"])
        self.assertIn("your burst strength of 12.5", board(own)["why"])
        self.assertEqual(ask({"material": "rigid", "design": "R-LID", "insert": "eva"})["spec"]["insert"], "eva")
        self.assertIn("insert", find_market.INPUTS)                      # a rigid box's holder is in its instant quote

    def test_a_tap_on_a_maker_is_counted_and_our_own_is_not(self):
        def tap(n, how, internal=False):
            self.call("/api/events", {"anon_id": f"a-brand000{n}", "internal": internal, "events": [
                {"event_id": f"find-{n}-{how}", "name": "maker_contact", "path": "find",
                 "props": {"maker": "Test Boxes", "maker_id": 1, "how": how}}]})
        tap(1, "whatsapp")
        tap(2, "whatsapp")
        tap(2, "website")
        tap(3, "call", internal=True)
        rows = analytics.funnel({})["q11_find_contacts"]
        self.assertEqual([(r["maker"], r["whatsapp"], r["calls"], r["website"], r["brands"]) for r in rows],
                         [("Test Boxes", 2, 0, 1, 2)])

    def test_the_admin_page_counts_visits_taps_suppliers_and_contacts(self):
        def send(who, events, internal=False):
            self.call("/api/events", {"anon_id": f"a-visitor-{who}", "session_id": f"f-visit-{who}", "internal": internal,
                                      "events": [{"event_id": f"find-{who}-{i}-{name}", "name": name, "path": "find", "props": props}
                                                 for i, (name, props) in enumerate(events)]},
                      headers={"User-Agent": "Mozilla/5.0 (iPhone) Mobile"})
        def counts():
            return find_report.report({"days": "0"})["totals"]
        before, was = counts(), analytics.funnel({})["totals"]
        shown = {"ids": [1, 2], "quoting": [2], "box_no": 7, "box": "Corrugated", "design": "0427", "qty": 1000}
        send("one", [("find_visit", {"from": "snaplogo.in"}), ("find_click", {"act": "design", "v": "0427"}),
                     ("find_click", {"act": "match"}), ("find_shown", shown), ("find_shown", {**shown, "ids": [3], "quoting": []}),
                     ("find_click", {"act": "profile", "v": "2"}), ("maker_contact", {"maker_id": 2, "how": "whatsapp"})])
        send("ours", [("find_visit", {}), ("maker_contact", {"maker_id": 1, "how": "whatsapp"})], internal=True)
        after = find_report.report({"days": "0"})
        more = {k: after["totals"][k] - before[k] for k in before}
        self.assertEqual(more, {"visitors": 1, "visits": 1, "started": 1, "saw_suppliers": 1, "contacted": 1, "clicks": 3,
                                "lists": 1, "shown": 3, "profiles": 1, "whatsapp": 1, "call": 0, "website": 0,
                                "wa_tapped": 1, "wa_opened": 1})
        two = next(s for s in after["suppliers"] if s["id"] == 2)
        self.assertEqual((two["shown"] >= 1, two["instant"] >= 1, two["profile"] >= 1, two["whatsapp"] >= 1), (True,) * 4)
        visit = next(j for j in after["journeys"] if j["source"] == "snaplogo.in")
        self.assertEqual(visit["device"], "mobile")
        self.assertIn("Recommend suppliers", [s["text"] for s in visit["steps"]])
        self.assertIn(f"WhatsApp → {two['name']}", [s["text"] for s in visit["steps"]])
        # the box studio's own numbers don't move
        now = analytics.funnel({})["totals"]
        self.assertEqual([now[k] for k in ("visitors", "sessions", "events")], [was[k] for k in ("visitors", "sessions", "events")])

    def test_a_small_copy_of_a_makers_photo_comes_from_the_same_host(self):
        photos = [p for m in json.loads(find_report.MAKERS_FILE.read_text())["makers"] for p in m.get("photos") or []]
        small = [p for p in photos if p.get("small")]
        self.assertGreater(len(small), len(photos) * 0.8)        # cards load these: the full pictures are megabytes
        for p in small:
            self.assertEqual(urlsplit(p["small"]).netloc, urlsplit(p["url"]).netloc)
            self.assertTrue(p["small"].startswith("https://"))

    def test_how_long_the_page_was_on_screen_is_counted_by_source(self):
        def send(who, *events):
            self.call("/api/events", {"anon_id": f"a-stay-{who}", "session_id": f"f-stay-{who}", "events": [
                {"event_id": f"stay-{who}-{i}", "name": name, "path": "find", "props": {**props, "page": "suppliers"}}
                for i, (name, props) in enumerate(events)]}, headers={"User-Agent": "Mozilla/5.0 (iPhone) Mobile"})
        arrive = lambda **more: ("find_visit", {"source": "stay-test", "timed": 1, **more})
        on = lambda seconds, load="a", **more: ("find_time", {"load": load, "seconds": seconds, **more})
        studio = analytics.funnel({})["totals"]
        send("tagged", ("find_visit", {"source": "stay-test", "campaign": "reel-a", "timed": 1}), on(12),
             ("maker_contact", {"how": "whatsapp", "maker_id": 1}))
        send("quick", arrive())                                              # gone before the first mark
        send("reads", arrive(), on(3), on(10, scrolled=True, touched=True), on(14, scrolled=True, touched=True))
        send("twice", arrive(), on(20), on(45, "b"))                         # two loads of one visit add up
        send("unseen", arrive(hidden=1))
        send("untimed", ("find_visit", {"source": "stay-test"}))             # from before time was measured
        d = find_report.report({"days": "0", "page": "suppliers"})
        row = next(r for r in d["stay"] if r["source"] == "stay-test")
        self.assertEqual(row, {"source": "stay-test", "visits": 4, "never": 1, "bands": [1, 0, 1, 0, 1],
                               "touched": 1, "scrolled": 1, "tapped": 0, "opened": 0})
        ad = next(r for r in d["stay"] if r["source"] == "stay-test · reel-a")      # a tagged link has a row of its own
        self.assertEqual((ad["visits"], ad["bands"], ad["tapped"], ad["opened"]), (1, [0, 0, 1, 0, 0], 1, 1))
        self.assertIn({"name": "stay-test · reel-a", "visits": 1}, d["sources"])
        seen = sorted((j["seconds"] for j in d["journeys"] if j["source"] == "stay-test"), key=lambda s: -1 if s is None else s)
        self.assertEqual(seen, [None, 0, 0, 14, 65])
        self.assertEqual([analytics.funnel({})["totals"][k] for k in ("visitors", "sessions", "events")],
                         [studio[k] for k in ("visitors", "sessions", "events")])

    def test_each_whatsapp_tap_says_whether_whatsapp_opened(self):
        def send(who, *events):
            self.call("/api/events", {"anon_id": f"a-wa-{who}", "session_id": f"f-wa-{who}", "events": [
                {"event_id": f"wa-{who}-{i}", "name": name, "path": "find", "props": {**props, "page": "suppliers"}}
                for i, (name, props) in enumerate(events)]}, headers={"User-Agent": "Mozilla/5.0 (iPhone) Mobile"})
        arrive = ("find_visit", {"source": "wa-test", "timed": 1})
        tap = lambda maker: ("find_click", {"act": "ask", "v": str(maker)})
        before = find_report.report({"days": "0", "page": "suppliers"})["totals"]
        send("sent", arrive, tap(1), ("maker_contact", {"how": "whatsapp", "maker_id": 1}), tap(2))
        send("left", arrive, tap(2))
        send("looked", arrive)
        d = find_report.report({"days": "0", "page": "suppliers"})
        self.assertEqual([d["totals"][k] - before[k] for k in ("visits", "wa_tapped", "wa_opened")], [3, 2, 1])
        rows = sorted((r["opened"] for r in d["whatsapp"] if r["source"] == "wa-test"))
        self.assertEqual(rows, [False, False, True])                 # one row a visit and maker
        said = sorted(str(j["whatsapp"]) for j in d["journeys"] if j["source"] == "wa-test")
        self.assertEqual(said, ["None", "opened", "tapped"])
        row = next(r for r in d["stay"] if r["source"] == "wa-test")
        self.assertEqual((row["visits"], row["tapped"], row["opened"]), (3, 2, 1))

    def test_a_tap_on_a_box_picture_is_named(self):
        self.call("/api/events", {"anon_id": "a-tiles", "session_id": "f-tiles", "events": [
            {"event_id": "tiles-0", "name": "find_click", "path": "find", "props": {"act": "tab", "v": "rigid", "page": "suppliers"}}]},
            headers={"User-Agent": "Mozilla/5.0"})
        said = {c["what"] for c in find_report.report({"days": "0", "page": "suppliers"})["clicks"]}
        self.assertIn("Picked a box on the first screen: rigid", said)

    def test_the_suppliers_page_is_counted_apart(self):
        def totals(**q):
            return find_report.report({"days": "0", **q})["totals"]
        mine, theirs = totals(page="suppliers"), totals()
        self.call("/api/events", {"anon_id": "a-suppliers-1", "session_id": "f-suppliers-1", "events": [
            {"event_id": "find-sup-1", "name": "find_click", "path": "find", "props": {"act": "ask", "v": "2", "page": "suppliers"}}]},
            headers={"User-Agent": "Mozilla/5.0"})
        self.assertEqual(totals(page="suppliers")["clicks"] - mine["clicks"], 1)
        self.assertEqual(totals()["clicks"], theirs["clicks"])

    def test_the_admin_page_says_which_question_stops_people_in_the_whatsapp_panel(self):
        def send(who, *events):
            self.call("/api/events", {"anon_id": f"a-panel-{who}", "session_id": f"f-panel-{who}", "events": [
                {"event_id": f"panel-{who}-{i}", "name": name, "path": "find", "props": {**props, "page": "suppliers"}}
                for i, (name, props) in enumerate(events)]}, headers={"User-Agent": "Mozilla/5.0"})
        ask = ("find_click", {"act": "ask", "v": "2"})
        clicks = find_report.report({"days": "0", "page": "suppliers"})["totals"]["clicks"]
        send("gives-up", ask, ("find_click", {"act": "blocked", "v": "size print"}), ("find_click", {"act": "left", "v": "size"}))
        send("gets-there", ask, ("find_click", {"act": "blocked", "v": "size"}),
             ("maker_contact", {"maker_id": 2, "how": "whatsapp"}))
        send("changes-mind", ask, ("find_click", {"act": "left", "v": ""}))
        d = find_report.report({"days": "0", "page": "suppliers"})
        rows = {s["what"]: (s["tapped"], s["closed"], s["stopped"]) for s in d["stops"]}
        self.assertEqual(rows, {"Size": (2, 1, 1), "Print": (1, 0, 1), "All answered, not sent": (0, 1, 1)})
        self.assertEqual(d["stops"][0]["what"], "Size")
        self.assertEqual(d["totals"]["clicks"] - clicks, 3)                    # only the three that opened the panel
        steps = [s["text"] for j in d["journeys"] for s in j["steps"]]
        self.assertIn("Tapped Open WhatsApp, still needed: size, print", steps)
        self.assertIn("Closed the WhatsApp panel with everything filled", steps)
        self.assertEqual(find_report.report({"days": "0"})["stops"], [])         # /find/ has no such panel

    def test_a_tap_with_no_visit_is_a_tap_but_not_a_visit(self):
        before = find_report.report({"days": "0"})["totals"]
        self.call("/api/events", {"anon_id": "a-before-visits", "events": [
            {"event_id": "find-before-1", "name": "maker_contact", "path": "find", "props": {"maker_id": 1, "how": "call"}}]},
            headers={"User-Agent": "Mozilla/5.0"})
        after = find_report.report({"days": "0"})["totals"]
        self.assertEqual({k: after[k] - before[k] for k in ("call", "visits", "visitors", "contacted")},
                         {"call": 1, "visits": 0, "visitors": 0, "contacted": 0})

    def test_bots_are_not_counted(self):
        before = find_report.report({"days": "0"})["totals"]["visits"]
        self.call("/api/events", {"anon_id": "a-crawler-1", "session_id": "f-crawler-1", "events": [
            {"event_id": "find-crawler-1", "name": "find_visit", "path": "find", "props": {}}]},
            headers={"User-Agent": "Googlebot/2.1"})
        self.assertEqual(find_report.report({"days": "0"})["totals"]["visits"], before)


    def test_a_typed_message_is_read_like_files_and_needs_a_message(self):
        sent = []

        def fake(messages, **_kw):
            sent.append(messages[0]["content"])
            return ({"what": "Incense stick carton box", "material": "carton", "design": "TUCK", "type": "mono",
                     "print": "full colour", "for": "18 incense sticks", "quantity": None,
                     "size_mm": [230, 60, 60], "size_printed": True}, "test-model")
        with mock.patch.object(llm, "available", return_value=True), mock.patch.object(llm, "chat_json", fake):
            r = json.loads(self.call("/api/find/read", {"text": "lavender incense box, 18 sticks, full colour"})[1])["read"]
            with self.assertRaises(urllib.error.HTTPError):
                self.call("/api/find/read", {"text": "   "})
        self.assertIn("lavender incense box", sent[0][1]["text"])
        self.assertEqual((r["material"], r["design"], r["type"], r["print"]), ("carton", "TUCK", "mono", "full colour"))
        self.assertEqual(r["size_mm"], [230.0, 60.0, 60.0])          # typed numbers count, as the note says
        self.assertIsNone(r["quantity"])                             # "18 sticks" is not a number of boxes
        with mock.patch.object(llm, "available", return_value=False):
            self.assertEqual(json.loads(self.call("/api/find/read", {"text": "a box"})[1]), {"read": None, "why": "off"})

    def test_a_brands_own_files_are_read_once_and_only_plain_facts_come_back(self):
        pdf = "data:application/pdf;base64," + base64.b64encode(b"%PDF-1.4 test").decode()
        sent = []

        def fake(messages, **_kw):
            sent.append(messages[0]["content"])
            return ({"what": "Rigid box, call +91 98450 12345", "type": "rigid", "size_mm": [294.9, 210.8, 76.2],
                     "size_printed": True, "size_is": "outside", "paper": "170 gsm art paper", "finish": "not stated",
                     "print": "see www.example.com", "quantity": "lots", "price": 90}, "test-model")
        with mock.patch.object(llm, "available", return_value=True), mock.patch.object(llm, "chat_json", fake):
            r = json.loads(self.call("/api/find/read", {"files": [{"name": "die.pdf", "data_url": pdf}]})[1])["read"]
        self.assertEqual(sent[0][1]["type"], "file")
        self.assertEqual((r["type"], r["size_mm"], r["paper"]), ("rigid", [294.9, 210.8, 76.2], "170 gsm art paper"))
        self.assertEqual((r["what"], r["print"], r["finish"], r["quantity"]), ("Rigid box, call", "see", None, None))
        self.assertNotIn("price", r)

        guessed = find_market._clean_read({"type": "castle", "size_mm": [10, 10, 10], "size_printed": False}, True)
        self.assertEqual((guessed["type"], guessed["size_mm"]), (None, None))
        sketch = {"size_mm": [140, 115, 55], "size_printed": True}          # no PDF: the brand types the size
        self.assertIsNone(find_market._clean_read(sketch, False)["size_mm"])
        # a design and material are kept only where the studio's own lists agree on them
        for said, kept in ((("R-LID", "corrugated"), ("R-LID", "rigid")), (("0217", "carton"), ("0217", "carton")),
                           (("0217", None), ("0217", None)), (("castle", "carton"), (None, "carton")),
                           (("0930", "wood"), (None, None))):
            out = find_market._read_design(SimpleNamespace(designs=designs, pricing=pricing), *said)
            self.assertEqual(out, kept, said)
        with mock.patch.object(llm, "available", return_value=False):
            off = self.call("/api/find/read", {"files": [{"data_url": pdf}]})[1]
            self.assertEqual(json.loads(off), {"read": None, "why": "off"})
        exe = "data:application/pdf;base64," + base64.b64encode(b"MZ not a pdf").decode()
        for bad in ([], [{"data_url": exe}], [{"data_url": "data:text/html;base64,PGI+"}], [{"data_url": pdf}] * 5):
            with self.assertRaises(urllib.error.HTTPError):
                self.call("/api/find/read", {"files": bad})


if __name__ == "__main__":
    unittest.main()
