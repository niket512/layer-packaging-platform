"""The box a brand sends from the marketplace: the page WhatsApp links at /find/r/<token> (find_share.py)."""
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
from pathlib import Path

os.environ.setdefault("DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import db  # noqa: E402
import find_share  # noqa: E402
import server  # noqa: E402

BOX = {"rows": [["Box", "Mailer <script>"], ["Quantity", "1,000"]], "words": ["for soy candles"],
       "spec": {"design": "0427", "style": "mailer", "material": "corrugated", "inner_dims": [200, 150, 60],
                "ply": 3, "flute": "E"}}


def as_file(name, raw, mime):
    return {"name": name, "data_url": f"data:{mime};base64,{base64.b64encode(raw).decode()}"}


class FindShare(unittest.TestCase):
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

    def setUp(self):
        find_share._made.clear()

    def call(self, path, body=None, headers=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data, {"Content-Type": "application/json", **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, r.headers, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read()

    def share(self, box=BOX):
        code, _, raw = self.call("/api/find/share", box)
        self.assertEqual(code, 200, raw)
        return json.loads(raw)

    def test_the_page_holds_their_details_and_dieline_and_is_not_listed(self):
        out = self.share()
        self.assertTrue(out["url"].endswith("/find/r/" + out["token"]))
        code, headers, page = self.call("/find/r/" + out["token"])
        self.assertEqual(code, 200)
        self.assertEqual(headers["X-Robots-Tag"], "noindex")
        self.assertIn(b"Mailer &lt;script&gt;", page)
        self.assertNotIn(b"Mailer <script>", page)
        for text in (b"1,000", b"for soy candles", b"<h2>Dieline</h2>"):
            self.assertIn(text, page)
        self.assertNotIn("₹".encode(), page)                 # each maker's quote stays in their own message
        code, headers, svg = self.call(f"/find/r/{out['token']}/dieline.svg")
        self.assertEqual((code, headers["Content-Type"]), (200, "image/svg+xml"))
        self.assertIn(b'mm" height="', svg)

    def test_no_drawing_without_a_size(self):
        out = self.share({"rows": BOX["rows"]})
        self.assertNotIn(b"Dieline</h2>", self.call("/find/r/" + out["token"])[2])
        self.assertEqual(self.call(f"/find/r/{out['token']}/dieline.svg")[0], 404)

    def test_their_files_are_on_the_page_and_a_video_plays_in_ranges(self):
        token = self.share()["token"]
        video = b"\x00\x00\x00\x18ftypmp42" + b"0123456789" * 20
        for f in (as_file("sample.pdf", b"%PDF-1.4 test", "application/pdf"),
                  as_file("front.png", b"\x89PNG test", "image/png"), as_file("demo.mp4", video, "video/mp4")):
            code, _, raw = self.call(f"/api/find/share/{token}/file", f)
            self.assertEqual(code, 200, raw)
        page = self.call("/find/r/" + token)[2].decode()
        for name in ("sample.pdf", "front.png", "demo.mp4"):
            self.assertIn(name, page)
        url = page.split('<video controls playsinline preload="metadata" src="')[1].split('"')[0]
        code, headers, part = self.call(url, headers={"Range": "bytes=4-11"})
        self.assertEqual((code, part, headers["Content-Range"]), (206, b"ftypmp42", f"bytes 4-11/{len(video)}"))
        self.assertEqual(self.call(url)[2], video)

    def test_only_real_pictures_pdfs_and_videos_are_kept_and_no_more_than_four(self):
        token = self.share()["token"]
        path = f"/api/find/share/{token}/file"
        for bad in (as_file("x.html", b"<script>", "text/html"), as_file("x.svg", b"<svg/>", "image/svg+xml"),
                    as_file("x.png", b"<script>", "image/png"), as_file("x.mp4", b"<script>", "video/mp4")):
            self.assertEqual(self.call(path, bad)[0], 400, bad["name"])
        png = as_file("a.png", b"\x89PNG test", "image/png")
        self.assertEqual([self.call(path, png)[0] for _ in range(5)], [200, 200, 200, 200, 400])

    def test_unknown_links_and_empty_boxes(self):
        self.assertEqual(self.call("/find/r/" + "a" * 22)[0], 404)
        self.assertEqual(self.call("/api/find/share/" + "a" * 22 + "/file",
                                   as_file("a.png", b"\x89PNG", "image/png"))[0], 404)
        self.assertEqual(self.call("/api/find/share", {"rows": []})[0], 400)


if __name__ == "__main__":
    unittest.main()
