"""The search pages for /suppliers/ (supplier_pages.py): plain HTML, robots, sitemap, and the noindex rules."""
import json
import os
import re
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import db  # noqa: E402
import server  # noqa: E402
import supplier_pages as sp  # noqa: E402


class SupplierPages(unittest.TestCase):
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

    def get(self, path):
        try:
            with urllib.request.urlopen(self.base + path, timeout=60) as r:
                return r.status, r.headers, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read().decode()

    def test_http_and_www_go_to_one_https_address(self):
        import http.client
        port = self.srv.server_address[1]
        def hit(path, host, proto):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
            headers = {"Host": host} | ({"X-Forwarded-Proto": proto} if proto else {})
            c.request("GET", path, headers=headers)
            r = c.getresponse(); r.read(); c.close()
            return r.status, r.getheader("Location")
        self.assertEqual(hit("/suppliers/?x=1", "www.manlink.in", "https"), (301, "https://manlink.in/suppliers/?x=1"))
        self.assertEqual(hit("/suppliers/", "manlink.in", "http"), (301, "https://manlink.in/suppliers/"))
        self.assertEqual(hit("/suppliers/", "manlink.in", "https")[0], 200)
        self.assertEqual(hit("/suppliers/", "127.0.0.1", None)[0], 200)             # local, no proxy header: no redirect
        self.assertEqual(hit("/api/health", "manlink.in", "http")[0], 200)          # the health check stays plain

    def test_manlink_pages_name_manlink_as_their_address(self):
        import http.client
        port = self.srv.server_address[1]
        def fetch(path):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
            c.request("GET", path, headers={"Host": "manlink.in", "X-Forwarded-Proto": "https"})
            r = c.getresponse(); body = r.read().decode(); c.close()
            return r.status, body
        status, hub = fetch("/")
        self.assertEqual(status, 200)
        self.assertIn('rel="canonical" href="https://manlink.in/"', hub)
        self.assertIn('og:url" content="https://manlink.in/"', hub)
        status, city = fetch("/suppliers/bengaluru/")
        self.assertIn('rel="canonical" href="https://manlink.in/suppliers/bengaluru/"', city)
        status, xml = fetch("/sitemap.xml")
        locs = re.findall(r"<loc>([^<]+)</loc>", xml)
        self.assertEqual(locs[0], "https://manlink.in/")
        self.assertTrue(all(u.startswith("https://manlink.in/") for u in locs))
        status, robots = fetch("/robots.txt")
        self.assertIn("Sitemap: https://manlink.in/sitemap.xml", robots)
        # the studio address keeps its own pages
        self.assertIn('rel="canonical" href="https://studio.snaplogo.in/suppliers/"', self.get("/suppliers/")[2])

    def test_robots_and_sitemap_are_served(self):
        code, h, body = self.get("/robots.txt")
        self.assertEqual(code, 200)
        self.assertIn("text/plain", h["Content-Type"])
        self.assertIn("Allow: /suppliers/", body)
        self.assertIn("Sitemap: https://studio.snaplogo.in/sitemap.xml", body)
        code, h, xml = self.get("/sitemap.xml")
        self.assertEqual(code, 200)
        self.assertIn("application/xml", h["Content-Type"])
        locs = re.findall(r"<loc>([^<]+)</loc>", xml)
        self.assertIn("https://studio.snaplogo.in/suppliers/", locs)
        self.assertEqual(len(locs), len(set(locs)))
        self.assertEqual(len(locs), 1 + len(sp._load()["landing"]) + sum(m["_indexable"] for m in sp._load()["makers"]))
        self.assertFalse(any("/find/" in u for u in locs))

    def test_hub_is_indexable_and_describes_the_directory(self):
        code, h, page = self.get("/suppliers/")
        self.assertEqual(code, 200)
        self.assertNotIn("noindex", h.get("X-Robots-Tag") or "")
        self.assertIn('rel="canonical" href="https://studio.snaplogo.in/suppliers/"', page)
        shown = sum(1 for m in sp._load()["makers"] if any(t in m["types"] for t in sp.TYPES))
        self.assertIn(f'data-count="all">{shown}<', page)                 # the finder's own count, not the research total
        self.assertIn(f"{shown} box makers in Bengaluru", page)
        self.assertIn('href="/suppliers/bengaluru/"', page)
        self.assertIn('href="/suppliers/mailer-boxes/"', page)
        self.assertIn('data-page="suppliers"', page)            # the finder itself is still there
        self.assertIn("/suppliers/app.js", page)

    def test_the_tool_pages_stay_out_of_search(self):
        code, h, _ = self.get("/find/")
        self.assertEqual(h["X-Robots-Tag"], "noindex")
        code, h, _ = self.get("/manufacturers/")
        self.assertEqual(h["X-Robots-Tag"], "noindex")

    def test_a_landing_page_lists_its_makers_and_links_on(self):
        code, h, page = self.get("/suppliers/rigid-boxes-mumbai/")
        self.assertEqual(code, 200)
        self.assertEqual(h["X-Robots-Tag"], "index,follow")
        self.assertIn("<h1>Rigid boxes manufacturers in Mumbai</h1>", page)
        self.assertIn("<title>Rigid boxes manufacturers in Mumbai · Manlink</title>", page)
        self.assertIn('rel="canonical" href="https://studio.snaplogo.in/suppliers/rigid-boxes-mumbai/"', page)
        self.assertIn('href="/suppliers/mailer-boxes-mumbai/"', page)
        self.assertIn('href="/suppliers/rigid-boxes-bengaluru/"', page)
        names = [m["name"] for m in sp._load()["landing"]["rigid-boxes-mumbai"]["makers"]]
        self.assertEqual(len(names), 11)
        for name in names[:3]:
            self.assertIn(f">{sp._esc(name)}</a>", page)
        ld = [json.loads(x) for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)]
        self.assertEqual({x["@type"] for x in ld}, {"BreadcrumbList", "ItemList"})
        item = next(x for x in ld if x["@type"] == "ItemList")
        self.assertEqual(item["numberOfItems"], 11)

    def test_a_city_and_a_type_page_exist_and_a_thin_one_does_not(self):
        self.assertEqual(self.get("/suppliers/bengaluru/")[0], 200)
        self.assertEqual(self.get("/suppliers/paper-bags/")[0], 200)            # 3 makers: the least we list
        self.assertEqual(self.get("/suppliers/paper-tubes/")[0], 404)           # 2 makers: thin, so no page
        self.assertNotIn("paper-tubes-mumbai", sp._load()["landing"])          # no Mumbai maker of paper tubes
        self.assertEqual(self.get("/suppliers/paper-tubes-mumbai/")[0], 404)

    def test_a_maker_page_is_indexed_only_with_a_real_about(self):
        data = sp._load()
        indexed = next(m for m in data["makers"] if m["_indexable"])
        code, h, page = self.get(f"/suppliers/makers/{indexed['_slug']}/")
        self.assertEqual(code, 200)
        self.assertEqual(h["X-Robots-Tag"], "index,follow")
        self.assertIn(f"<h1>{sp._esc(indexed['name'])}</h1>", page)
        self.assertIn(f'href="/suppliers/?maker={indexed["_slug"]}"', page)
        thin = next((m for m in data["makers"] if not m["_indexable"]), None)
        if thin is not None:
            self.assertEqual(self.get(f"/suppliers/makers/{thin['_slug']}/")[1]["X-Robots-Tag"], "noindex,follow")

    def test_unknown_pages_are_not_found_and_the_finder_files_still_load(self):
        self.assertEqual(self.get("/suppliers/makers/no-such-maker/")[0], 404)
        self.assertEqual(self.get("/suppliers/no-such-page/")[0], 404)
        code, h, js = self.get("/suppliers/app.js")
        self.assertEqual(code, 200)
        self.assertIn("javascript", h["Content-Type"])

    def test_names_are_escaped_and_the_maker_slug_matches_the_finder(self):
        self.assertEqual(sp._esc('<a href="x">&'), "&lt;a href=&quot;x&quot;&gt;&amp;")
        self.assertEqual(sp._slug("Art Print Pack Bengaluru"), "art-print-pack-bengaluru")
        self.assertEqual(sp._slug("Integrated Packaging Solution (Boxwale) Mumbai"),
                         "integrated-packaging-solution-boxwale-mumbai")
        self.assertEqual(len({m["_slug"] for m in sp._load()["makers"]}), len(sp._load()["makers"]))

    def test_the_pages_never_print_a_phone_number(self):
        code, _, page = self.get("/suppliers/bengaluru/")
        for m in sp._load()["makers"]:
            phone = str(m.get("phone") or "").strip()
            if len(phone) >= 8:
                self.assertNotIn(phone, page)


if __name__ == "__main__":
    unittest.main()
