"""The search pages for /suppliers/ (supplier_pages.py): plain HTML, robots, sitemap, the noindex rules, one address per
page, and the directory's own tools kept off the directory domain."""
import http.client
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



def _filter_href(slug):
    """The manufacturers filter a landing page's slug links to: a city, a box type, or a box type in a city."""
    if slug in sp.CITIES:
        return sp._city_filter(slug)
    for t, (tslug, _) in sp.TYPES.items():
        if slug == tslug:
            return sp._type_filter(t)
        for c in sp.CITIES:
            if slug == f"{tslug}-{c}":
                return sp._type_filter(t, c)
    raise AssertionError(slug)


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
            body = e.read().decode()
            e.close()
            return e.code, e.headers, body

    def manlink(self, path):
        """(status, Location, X-Robots-Tag, Content-Type, body) for a request that arrives on manlink.in over https."""
        port = self.srv.server_address[1]
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
        c.request("GET", path, headers={"Host": "manlink.in", "X-Forwarded-Proto": "https"})
        r = c.getresponse()
        body = r.read().decode()
        c.close()
        return r.status, r.getheader("Location"), r.getheader("X-Robots-Tag"), r.getheader("Content-Type"), body

    def test_http_and_www_go_to_one_https_address(self):
        port = self.srv.server_address[1]

        def hit(path, host, proto):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
            headers = {"Host": host} | ({"X-Forwarded-Proto": proto} if proto else {})
            c.request("GET", path, headers=headers)
            r = c.getresponse()
            r.read()
            c.close()
            return r.status, r.getheader("Location")
        self.assertEqual(hit("/suppliers/?x=1", "www.manlink.in", "https"), (301, "https://manlink.in/suppliers/?x=1"))
        self.assertEqual(hit("/suppliers/", "manlink.in", "http"), (301, "https://manlink.in/suppliers/"))
        self.assertEqual(hit("/suppliers/", "manlink.in", "https"), (301, "/"))        # the directory's one home address
        self.assertEqual(hit("/", "manlink.in", "https")[0], 200)
        self.assertEqual(hit("/suppliers/", "127.0.0.1", None)[0], 200)             # local, no proxy header: no redirect
        self.assertEqual(hit("/api/health", "manlink.in", "http")[0], 200)          # the health check stays plain

    def test_manlink_pages_name_manlink_as_their_address(self):
        status, _, _, _, hub = self.manlink("/")
        self.assertEqual(status, 200)
        self.assertIn('rel="canonical" href="https://manlink.in/"', hub)
        self.assertIn('og:url" content="https://manlink.in/"', hub)
        status, _, _, _, city = self.manlink("/suppliers/bengaluru/")
        self.assertIn('rel="canonical" href="https://manlink.in/suppliers/bengaluru/"', city)
        status, _, _, _, xml = self.manlink("/sitemap.xml")
        locs = re.findall(r"<loc>([^<]+)</loc>", xml)
        self.assertEqual(locs[0], "https://manlink.in/")
        self.assertTrue(all(u.startswith("https://manlink.in/") for u in locs))
        status, _, _, _, robots = self.manlink("/robots.txt")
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
        self.assertEqual(len(locs), 1 + len(sp._load()["landing"]) + sum(1 for s in sp._load()["landing"] if s in sp.CITIES))
        self.assertFalse(any("/suppliers/makers/" in u for u in locs))
        self.assertFalse(any("/find/" in u for u in locs))
        self.assertNotIn("<lastmod>", xml)                                          # no invented or file-time dates (M7)

    def test_hub_is_indexable_and_describes_the_directory(self):
        code, h, page = self.get("/suppliers/")
        self.assertEqual(code, 200)
        self.assertNotIn("noindex", h.get("X-Robots-Tag") or "")
        self.assertIn('rel="canonical" href="https://studio.snaplogo.in/suppliers/"', page)
        total = len(sp._load()["makers"])
        boxes = sum(m["_boxes"] for m in sp._load()["makers"])
        self.assertIn(f'data-count="all">{boxes}<', page)                           # the finder's own count (H4)
        self.assertIn(f"{boxes} of {total} listed makers list a packaging type", page)   # the same count in the description
        self.assertIn('<title>Find packaging manufacturers across India · Manlink</title>', page)
        self.assertIn('href="/manufacturers/?city=Bengaluru"', page)          # a city links to its manufacturers filter
        self.assertNotIn('href="/suppliers/bengaluru/"', page)
        self.assertIn('href="/manufacturers/?type=mailer"', page)
        self.assertIn('data-page="suppliers"', page)            # the finder itself is still there
        self.assertIn("/suppliers/app.js", page)
        self.assertIn("About this directory", page)              # the copy block under the finder (H6)

    def test_the_directory_copy_is_the_length_the_plan_asks_for(self):
        words = len(" ".join(sp.ABOUT).split())
        self.assertTrue(150 <= words <= 200, words)

    def test_the_finder_copy_makes_no_verified_claim(self):
        src = (sp.WEB / "suppliers" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("verified", src.lower())
        self.assertIn("<h1>Find packaging manufacturers across India</h1>", src)

    def test_the_tool_pages_stay_out_of_search(self):
        code, h, _ = self.get("/find/")
        self.assertEqual(h["X-Robots-Tag"], "noindex")
        code, h, _ = self.get("/manufacturers/")
        self.assertEqual(h["X-Robots-Tag"], "noindex")
        code, h, _ = self.get("/market/")
        self.assertEqual(h["X-Robots-Tag"], "noindex")

    def test_the_studio_tools_are_not_on_the_directory_domain(self):
        for path in ["/admin/", "/admin/factory/", "/console/", "/maker/", "/brand/", "/dev/art.html"]:
            status, _, robots, ctype, body = self.manlink(path)
            self.assertEqual(status, 404, path)
            self.assertEqual(robots, "noindex", path)
            self.assertIn("text/html", ctype, path)
            self.assertIn("Page not found", body, path)
        # the studio host keeps them, and keeps them out of search
        for path in ["/brand/", "/admin/", "/console/", "/maker/"]:
            code, h, _ = self.get(path)
            self.assertEqual(code, 200, path)
            self.assertEqual(h["X-Robots-Tag"], "noindex", path)
        # the pages a brand link or an ad uses on the directory domain still load
        self.assertEqual(self.manlink("/brand/track.js")[0], 200)
        self.assertEqual(self.manlink("/find/")[0], 200)

    def test_each_page_has_one_address(self):
        slug = next(m["_slug"] for m in sp._load()["makers"] if m["_indexable"])
        self.assertEqual(self.manlink("/index.html")[1], "/")
        self.assertEqual(self.manlink("/suppliers/index.html")[1], "/")
        self.assertEqual(self.manlink("/suppliers/")[1], "/")
        self.assertEqual(self.manlink("/suppliers/?gclid=abc123")[1], "/?gclid=abc123")    # ad tags survive the redirect
        self.assertEqual(self.manlink(f"/suppliers/makers/{slug}/")[0], 404)
        self.assertEqual(self.manlink("/suppliers/bengaluru")[1], "/suppliers/bengaluru/")
        self.assertEqual(self.manlink("/manufacturers/index.html")[1], "/manufacturers/")
        self.assertEqual(self.manlink("/?utm_source=x")[0], 200)                       # the home page takes tags

    def test_finder_maker_links_go_to_the_profile_or_to_a_404(self):
        slug = next(m["_slug"] for m in sp._load()["makers"] if m["_indexable"])
        self.assertEqual(self.manlink(f"/suppliers/?maker={slug}")[0], 200)     # the finder opens the profile itself
        self.assertEqual(self.manlink(f"/?maker={slug}")[0], 200)
        self.assertEqual(self.manlink("/suppliers/?maker=no-such-maker-xyz")[0], 404)
        self.assertEqual(self.manlink("/?maker=no-such-maker-xyz")[0], 404)

    def test_a_box_type_page_redirects_to_its_filter(self):
        self.assertEqual(self.manlink("/suppliers/rigid-boxes-mumbai/")[:2], (301, "/manufacturers/?type=rigid&city=Mumbai"))
        self.assertEqual(self.manlink("/suppliers/mailer-boxes/")[:2], (301, "/manufacturers/?type=mailer"))
        self.assertEqual(self.manlink("/suppliers/mailer-boxes/?gclid=abc")[1], "/manufacturers/?type=mailer&gclid=abc")
        self.assertEqual(self.manlink("/suppliers/paper-tubes/")[0], 404)          # a thin page never existed

    def test_a_type_page_still_renders_its_makers_for_the_markup_check(self):
        page_h = sp.page("/suppliers/rigid-boxes-mumbai/")
        self.assertEqual(page_h[0], 200)
        page = page_h[1]
        self.assertIn("<h1>Rigid boxes manufacturers in Mumbai</h1>", page)
        self.assertIn(f'href="{sp._esc("/manufacturers/?type=mailer&city=Mumbai")}"', page)     # a type links to its filter
        self.assertIn(f'href="{sp._esc("/manufacturers/?type=rigid&city=Bengaluru")}"', page)
        names = [m["name"] for m in sp._load()["landing"]["rigid-boxes-mumbai"]["makers"]]
        self.assertEqual(len(names), 11)
        for name in names[:3]:
            self.assertIn(f">{sp._esc(name)}</a>", page)
        ld = [json.loads(x) for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)]
        self.assertEqual({x["@type"] for x in ld}, {"BreadcrumbList", "ItemList"})
        item = next(x for x in ld if x["@type"] == "ItemList")
        self.assertEqual(item["numberOfItems"], 11)

    def test_a_city_page_lists_its_box_types_and_links_them_to_filters(self):
        code, h, page = self.get("/suppliers/mumbai/")
        self.assertEqual(code, 200)
        self.assertEqual(h["X-Robots-Tag"], "index,follow")
        self.assertIn(f'href="{sp._esc("/manufacturers/?type=rigid&city=Mumbai")}"', page)

    def test_a_city_and_a_type_page_exist_and_a_thin_one_does_not(self):
        self.assertEqual(self.get("/suppliers/bengaluru/")[0], 200)
        self.assertEqual(self.manlink("/suppliers/paper-bags/")[0], 301)        # 3 makers: the least we list
        self.assertEqual(self.manlink("/suppliers/paper-tubes/")[0], 404)       # 2 makers: thin, so no page
        self.assertNotIn("paper-tubes-mumbai", sp._load()["landing"])          # no Mumbai maker of paper tubes
        self.assertEqual(self.manlink("/suppliers/paper-tubes-mumbai/")[0], 404)

    def test_every_listed_page_is_linked_from_the_filter_page(self):
        status, _, robots, _, page = self.manlink("/manufacturers/")
        self.assertEqual(status, 200)
        self.assertEqual(robots, "noindex")
        self.assertIn('<link rel="canonical" href="https://manlink.in/manufacturers/">', page)
        self.assertIn("<h1>Find packaging manufacturers across India</h1>", page)
        boxes = sum(m["_boxes"] for m in sp._load()["makers"])
        self.assertIn(f"{boxes:,} makers with a packaging type in Bengaluru, Mumbai and Delhi NCR", page)
        profile_links = set(re.findall(r'href="/suppliers/\?maker=([a-z0-9-]+)"', page))
        self.assertGreaterEqual(len(profile_links), 24)
        for slug in sp._load()["landing"]:
            self.assertIn(f'href="{sp._esc(_filter_href(slug))}"', page, slug)

    def test_the_filter_page_takes_only_known_parameters(self):
        # a city or box type that has a page is indexed and names itself; every other filter is noindex
        status, _, robots, _, page = self.manlink("/manufacturers/?city=Mumbai")
        self.assertEqual((status, robots), (200, "index,follow"))
        self.assertIn('<link rel="canonical" href="https://manlink.in/manufacturers/?city=Mumbai">', page)
        status, _, robots, _, page = self.manlink("/manufacturers/?type=mailer&city=Mumbai&utm_source=x")
        self.assertEqual((status, robots), (200, "index,follow"))
        self.assertIn('<link rel="canonical" href="https://manlink.in/manufacturers/?type=mailer&amp;city=Mumbai">', page)
        for q in ["?type=mailer&city=Mumbai&city=Bengaluru", "?utm_source=x&utm_medium=cpc&gclid=abc",
                  "?cert=ISO&staff=11%20to%2025%20People&order=500&rating=4.5&q=box&sort=moq", "?type=mailer&sort=moq"]:
            status, _, robots, _, page = self.manlink("/manufacturers/" + q)
            self.assertEqual(status, 200, q)
            self.assertEqual(robots, "noindex", q)
            self.assertIn('<link rel="canonical" href="https://manlink.in/manufacturers/">', page, q)
        for q in ["?city=nowhere", "?city=mumbai", "?type=No%20Box", "?sort=zz", "?order=lots", "?page=2"]:
            self.assertEqual(self.manlink("/manufacturers/" + q)[0], 404, q)

    def test_the_old_maker_addresses_are_gone(self):
        data = sp._load()
        slug = next(iter(data["by_slug"]))
        self.assertEqual(self.manlink(f"/suppliers/makers/{slug}/")[0], 404)      # the old maker address is removed
        land = next(iter(data["landing"]))
        self.assertNotIn("/suppliers/makers/", self.get(f"/suppliers/{land}/")[2])
        self.assertNotIn("/suppliers/makers/", self.manlink("/manufacturers/")[4])

    def test_the_counts_agree_on_the_one_rule(self):
        mk = sp._load()["makers"]
        # the filter page keeps makers with any packaging type (app.js); the finder and the pages use the same rule
        self.assertEqual(sum(m["_boxes"] for m in mk), sum(1 for m in mk if m.get("types")))
        self.assertEqual(sum(m["_boxes"] for m in mk), 215)       # the count the audit measured on 1 January

    def test_unknown_pages_are_not_found_and_the_finder_files_still_load(self):
        code, h, body = self.get("/suppliers/makers/no-such-maker/")
        self.assertEqual(code, 404)
        self.assertIn("text/html", h["Content-Type"])
        self.assertIn("Page not found", body)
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
