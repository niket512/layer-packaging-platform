"""The manufacturers directory's pages (manufacturer_pages.py, /manufacturers/): the filter page as plain HTML, the filter
addresses that search may index, robots and the sitemap, the old directory addresses, and the studio's tools kept off
the directory domain."""
import http.client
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
import manufacturer_pages as mp  # noqa: E402


def _filter_href(slug):
    """The filter address a landing page's slug links to: a city, a box type, or a box type in a city."""
    if slug in mp.CITIES:
        return mp._city_filter(slug)
    for t, (tslug, _) in mp.TYPES.items():
        if slug == tslug:
            return mp._type_filter(t)
        for c in mp.CITIES:
            if slug == f"{tslug}-{c}":
                return mp._type_filter(t, c)
    raise AssertionError(slug)


class ManufacturerPages(unittest.TestCase):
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
        self.assertEqual(hit("/suppliers/", "manlink.in", "https"), (301, "/"))                # the old address: the directory home
        self.assertEqual(hit("/", "manlink.in", "https")[0], 200)                              # the directory home
        self.assertEqual(hit("/suppliers/", "127.0.0.1", None), (301, "https://manlink.in/"))   # the studio sends it to manlink.in
        self.assertEqual(hit("/api/health", "manlink.in", "http")[0], 200)                     # the health check stays plain

    def test_manlink_pages_name_manlink_as_their_address(self):
        self.assertEqual(self.manlink("/")[0], 200)
        self.assertEqual(self.manlink("/?utm_source=x")[0], 200)
        self.assertIn('rel="canonical" href="https://manlink.in/"', self.manlink("/")[4])
        self.assertEqual(self.manlink("/suppliers/bengaluru/")[:2], (301, "/manufacturers/?city=Bengaluru"))
        status, _, robots_h, _, page = self.manlink("/manufacturers/")
        self.assertEqual(status, 200)
        self.assertIn('rel="canonical" href="https://manlink.in/manufacturers/"', page)
        status, _, _, _, xml = self.manlink("/sitemap.xml")
        locs = re.findall(r"<loc>([^<]+)</loc>", xml)
        self.assertEqual(locs[0], "https://manlink.in/")
        self.assertTrue(all(u.startswith("https://manlink.in/") for u in locs))
        status, _, _, _, robots = self.manlink("/robots.txt")
        self.assertIn("Sitemap: https://manlink.in/sitemap.xml", robots)
        # the studio address names its own pages
        self.assertIn('rel="canonical" href="https://studio.snaplogo.in/manufacturers/"', self.get("/manufacturers/")[2])

    def test_robots_and_sitemap_are_served(self):
        code, h, body = self.get("/robots.txt")
        self.assertEqual(code, 200)
        self.assertIn("text/plain", h["Content-Type"])
        self.assertIn("Allow: /manufacturers/", body)
        self.assertNotIn("/suppliers", body)
        self.assertIn("Sitemap: https://studio.snaplogo.in/sitemap.xml", body)
        code, h, xml = self.get("/sitemap.xml")
        self.assertEqual(code, 200)
        self.assertIn("application/xml", h["Content-Type"])
        locs = re.findall(r"<loc>([^<]+)</loc>", xml)
        self.assertIn("https://studio.snaplogo.in/manufacturers/", locs)
        self.assertFalse(any("/suppliers" in u for u in locs))
        self.assertEqual(len(locs), len(set(locs)))
        self.assertEqual(len(locs), 1 + len(mp._load()["landing"]))
        self.assertFalse(any("/find/" in u for u in locs))
        built = mp._load()["built"]                                                 # the data's own build date, never a file time (M7)
        self.assertEqual(xml.count("<lastmod>" + built + "</lastmod>"), len(locs))
        self.assertRegex(built, r"^\d{4}-\d{2}-\d{2}$")

    def test_the_plain_filter_page_has_a_description(self):
        status, _, robots, _, page = self.manlink("/manufacturers/")
        self.assertEqual(status, 200)
        self.assertRegex(page, r'<meta name="description" content="\d[\d,]* makers with a packaging type')

    def test_the_directory_serves_llms_txt_and_only_there(self):
        status, _, _, ctype, body = self.manlink("/llms.txt")
        self.assertEqual(status, 200)
        self.assertTrue(ctype.startswith("text/plain"))
        self.assertIn("# Manlink", body)
        self.assertIn("https://manlink.in/manufacturers/?city=Bengaluru", body)
        self.assertEqual(self.get("/llms.txt")[0], 404)                           # the studio host has no such file

    def test_the_directory_sends_hsts(self):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=60)
        c.request("GET", "/", headers={"Host": "manlink.in", "X-Forwarded-Proto": "https"})
        r = c.getresponse()
        r.read()
        c.close()
        self.assertEqual(r.getheader("Strict-Transport-Security"), "max-age=31536000")

    def test_the_home_has_one_about_section_and_minified_assets(self):
        page = self.manlink("/")[4]
        self.assertEqual(page.count("About this directory</h2>"), 1)                   # the directory copy the server adds, once
        self.assertIn("/directory/app.min.js", page)
        self.assertNotIn('rel="modulepreload" href="/find/', page)               # the bundle includes the modules

    def test_the_home_loads_the_light_list_and_fetches_details_on_a_profile(self):
        import json
        page = self.manlink("/")[4]
        self.assertIn("/manufacturers/makers-list.json", page)
        self.assertNotIn("/manufacturers/makers-all.json", page)           # the whole record is 750 KB; the home does not load it
        web = Path(__file__).resolve().parents[2] / "web" / "manufacturers"
        light = json.loads((web / "makers-list.json").read_text(encoding="utf-8"))["makers"]
        full = json.loads((web / "makers-details.json").read_text(encoding="utf-8"))
        self.assertEqual(len(light), len(mp._load()["makers"]))
        self.assertTrue(all(set(m.get("details") or {}) <= {"about", "certs", "staff", "capacity"} for m in light))
        self.assertEqual(len(full), len(light))

    def test_the_filter_page_is_indexable_and_describes_the_directory(self):
        code, h, page = self.get("/manufacturers/")
        self.assertEqual(code, 200)
        self.assertEqual(h["X-Robots-Tag"], "index,follow")
        self.assertIn('rel="canonical" href="https://studio.snaplogo.in/manufacturers/"', page)
        boxes = sum(m["_boxes"] for m in mp._load()["makers"])
        self.assertIn(f"{boxes:,} makers with a packaging type in Bengaluru, Mumbai and Delhi NCR", page)
        self.assertIn('<title>Packaging manufacturers by city and type · Manlink</title>', page)
        self.assertIn('href="/manufacturers/?city=Bengaluru"', page)          # a city links to its filter
        self.assertIn('href="/manufacturers/?type=mailer"', page)
        self.assertIn("/shared/makers.min.css", page)                         # the minified copies, as the home page loads
        self.assertIn("/manufacturers/app.min.js", page)
        self.assertIn("/manufacturers/makers-all.json", page)
        self.assertNotIn("/suppliers", page)

    def test_the_finder_copy_makes_no_verified_claim(self):
        src = (mp.WEB / "manufacturers" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("verified", src.lower())
        self.assertIn("<h1>Find packaging manufacturers across India</h1>", src)

    def test_the_tool_pages_stay_out_of_search(self):
        code, h, _ = self.get("/find/")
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
        self.assertEqual(self.manlink("/project/")[0], 200)

    def test_the_old_directory_addresses_go_to_the_filter_page_or_are_gone(self):
        self.assertEqual(self.manlink("/suppliers/index.html")[1], "/")
        self.assertEqual(self.manlink("/suppliers/")[1], "/")
        self.assertEqual(self.manlink("/suppliers/?gclid=abc123")[1], "/?gclid=abc123")    # ad tags survive
        self.assertEqual(self.manlink("/suppliers/?maker=any-maker")[1], "/?maker=any-maker")   # an old profile link
        self.assertEqual(self.manlink("/index.html")[1], "/")
        self.assertEqual(self.manlink("/manufacturers/index.html")[1], "/manufacturers/")
        self.assertEqual(self.manlink("/suppliers/bengaluru")[1], "/manufacturers/?city=Bengaluru")
        for path in ["/suppliers/app.js", "/suppliers/makers-all.json", "/suppliers/project.html",
                     "/suppliers/makers/any-maker/", "/suppliers/maker-card.js"]:
            self.assertEqual(self.manlink(path)[0], 404, path)

    def test_the_directory_home_and_its_profiles(self):
        status, _, _, _, page = self.manlink("/")
        self.assertEqual(status, 200)
        self.assertIn('rel="canonical" href="https://manlink.in/"', page)
        self.assertIn('data-page="suppliers"', page)
        self.assertIn("/directory/app.min.js", page)
        self.assertNotIn('rel="preconnect" href="https://fonts.googleapis.com"', page)
        self.assertNotIn('rel="preconnect" href="https://lh3.googleusercontent.com"', page)     # a hint to an origin root that is not a page (Rank Math broken-link check)
        slug = next(m["_slug"] for m in mp._load()["makers"] if m["_boxes"])
        self.assertEqual(self.manlink(f"/?maker={slug}")[0], 200)                 # a profile opens from its link
        self.assertEqual(self.manlink("/?maker=no-such-maker-xyz")[0], 404)
        self.assertEqual(self.manlink("/directory/")[1], "/")
        port = self.srv.server_address[1]
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
        c.request("GET", "/directory/", headers={"Host": "studio.snaplogo.in"})
        r = c.getresponse(); r.read(); c.close()
        self.assertEqual(r.status, 404)                                           # the studio host has no directory home
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
        c.request("GET", "/suppliers/?maker=" + slug, headers={"Host": "studio.snaplogo.in"})
        r = c.getresponse(); r.read(); c.close()
        self.assertEqual((r.status, r.getheader("Location")), (301, "https://manlink.in/?maker=" + slug))

    def test_a_box_type_page_redirects_to_its_filter(self):
        self.assertEqual(self.manlink("/suppliers/rigid-boxes-mumbai/")[:2], (301, "/manufacturers/?type=rigid&city=Mumbai"))
        self.assertEqual(self.manlink("/suppliers/mailer-boxes/")[:2], (301, "/manufacturers/?type=mailer"))
        self.assertEqual(self.manlink("/suppliers/mailer-boxes/?gclid=abc")[1], "/manufacturers/?type=mailer&gclid=abc")
        self.assertEqual(self.manlink("/suppliers/paper-tubes/")[0], 404)          # a thin page never existed

    def test_a_city_and_a_type_page_exist_and_a_thin_one_does_not(self):
        self.assertEqual(self.manlink("/suppliers/bengaluru/")[0], 301)
        self.assertEqual(self.manlink("/suppliers/paper-bags/")[0], 301)        # 3 makers: the least we list
        self.assertEqual(self.manlink("/suppliers/paper-tubes/")[0], 404)       # 2 makers: thin, so no page
        self.assertNotIn("paper-tubes-mumbai", mp._load()["landing"])          # no Mumbai maker of paper tubes
        self.assertEqual(self.manlink("/suppliers/paper-tubes-mumbai/")[0], 404)

    def test_a_type_in_a_city_is_a_filter_page_that_lists_its_makers(self):
        code, h, page = self.get("/manufacturers/?type=rigid&city=Mumbai")
        self.assertEqual(code, 200)
        self.assertEqual(h["X-Robots-Tag"], "index,follow")
        self.assertIn("<h1>Find rigid boxes manufacturers in Mumbai</h1>", page)
        self.assertIn('rel="canonical" href="https://studio.snaplogo.in/manufacturers/?type=rigid&amp;city=Mumbai"', page)
        names = [m["name"] for m in mp._load()["landing"]["rigid-boxes-mumbai"]["makers"]]
        self.assertEqual(len(names), 11)
        for name in names:
            self.assertIn(f'<div class="nm">{mp._esc(name)}</div>', page)

    def test_every_listed_page_is_linked_from_the_filter_page(self):
        status, _, robots, _, page = self.manlink("/manufacturers/")
        self.assertEqual(status, 200)
        self.assertEqual(robots, "index,follow")                                    # the page itself is for search
        self.assertIn('<link rel="canonical" href="https://manlink.in/manufacturers/">', page)
        self.assertIn("<h1>Find packaging manufacturers across India</h1>", page)
        boxes = sum(m["_boxes"] for m in mp._load()["makers"])
        self.assertIn(f"{boxes:,} makers with a packaging type in Bengaluru, Mumbai and Delhi NCR", page)
        self.assertGreaterEqual(len(re.findall(r'<div class="nm">', page)), 24)
        for slug in mp._load()["landing"]:
            self.assertIn(f'href="{mp._esc(_filter_href(slug))}"', page, slug)
        self.assertNotIn("/suppliers", page)

    def test_the_filter_page_takes_only_known_parameters(self):
        # a city, a box type or both, that has a page, is indexed and names itself; every other filter is noindex
        status, _, robots, _, page = self.manlink("/manufacturers/?city=Mumbai")
        self.assertEqual((status, robots), (200, "index,follow"))
        self.assertIn('<link rel="canonical" href="https://manlink.in/manufacturers/?city=Mumbai">', page)
        status, _, robots, _, page = self.manlink("/manufacturers/?type=mailer&city=Mumbai&utm_source=x")
        self.assertEqual((status, robots), (200, "index,follow"))
        self.assertIn('<link rel="canonical" href="https://manlink.in/manufacturers/?type=mailer&amp;city=Mumbai">', page)
        status, _, robots, _, page = self.manlink("/manufacturers/?utm_source=x&utm_medium=cpc&gclid=abc")
        self.assertEqual((status, robots), (200, "index,follow"))                    # ad tags are not a filter
        self.assertIn('<link rel="canonical" href="https://manlink.in/manufacturers/">', page)
        for q in ["?type=mailer&city=Mumbai&city=Bengaluru",
                  "?cert=ISO&staff=11%20to%2025%20People&order=500&rating=4.5&q=box&sort=moq", "?type=mailer&sort=moq"]:
            status, _, robots, _, page = self.manlink("/manufacturers/" + q)
            self.assertEqual(status, 200, q)
            self.assertEqual(robots, "noindex", q)
            self.assertIn('<link rel="canonical" href="https://manlink.in/manufacturers/">', page, q)
        for q in ["?city=nowhere", "?city=mumbai", "?type=No%20Box", "?sort=zz", "?order=lots", "?page=2"]:
            self.assertEqual(self.manlink("/manufacturers/" + q)[0], 404, q)

    def test_the_counts_agree_on_the_one_rule(self):
        mk = mp._load()["makers"]
        # the filter page keeps makers with any packaging type (app.js); the pages use the same rule
        self.assertEqual(sum(m["_boxes"] for m in mk), sum(1 for m in mk if m.get("types")))
        self.assertEqual(sum(m["_boxes"] for m in mk), 215)       # the count the audit measured on 1 January

    def test_unknown_pages_are_not_found(self):
        code, h, body = self.get("/suppliers/makers/no-such-maker/")
        self.assertEqual(code, 404)
        self.assertIn("text/html", h["Content-Type"])
        self.assertIn("Page not found", body)
        self.assertEqual(self.get("/suppliers/no-such-page/")[0], 404)
        self.assertEqual(self.get("/suppliers/app.js")[0], 404)

    def test_names_are_escaped(self):
        self.assertEqual(mp._esc('<a href="x">&'), "&lt;a href=&quot;x&quot;&gt;&amp;")

    def test_the_pages_never_print_a_phone_number(self):
        code, _, page = self.get("/manufacturers/?city=Bengaluru")
        for m in mp._load()["makers"]:
            phone = str(m.get("phone") or "").strip()
            if len(phone) >= 8:
                self.assertNotIn(phone, page)


if __name__ == "__main__":
    unittest.main()
