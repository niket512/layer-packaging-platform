"""Videos in the chat (founder, 12 Dec 2026): the browser reads 4 frames onto one picture; the server keeps the
video flag, tells the photo reader the picture is video frames, keeps it with the box as a video, and the visitor
timeline says a video was uploaded."""
import base64
import sys
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ask  # noqa: E402
import factory_report  # noqa: E402
import vision  # noqa: E402

JPEG = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff\xe0" + b"0" * 64).decode()


class _Err(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)


class _DB:
    def __init__(self, d):
        self.UPLOADS = d
        self.n = 0

    def new_id(self, p):
        self.n += 1
        return f"{p}{self.n}"


class VideoFrames(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.H = types.SimpleNamespace(ApiError=_Err, db=_DB(Path(self.tmp.name)))

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_video_flag_is_kept(self):
        out = ask._save_images([{"data_url": JPEG, "name": "box.mp4", "video": {"secs": 12.6, "frames": 4}},
                                {"data_url": JPEG, "name": "a.jpg"}], "B1", self.H)
        self.assertEqual(out[0]["video"], {"secs": 12, "frames": 4})
        self.assertNotIn("video", out[1])
        bad = ask._save_images([{"data_url": JPEG, "video": {"secs": "x"}}], "B1", self.H)
        self.assertEqual(bad[0]["video"]["secs"], 0)

    def test_kept_with_the_box_as_a_video(self):
        b = {}
        ask.keep_images(b, [{"url": "/uploads/v.jpg", "video": {"secs": 3, "frames": 4}}, {"url": "/uploads/p.jpg"}])
        self.assertEqual([i["kind"] for i in b["assets"]["images"]], ["video", "chat"])

    def test_the_reader_is_told_it_is_video_frames(self):
        sent = {}

        def chat_json(msgs, **_):
            sent["content"] = msgs[1]["content"]
            return {"images": [{"kind": "box"}]}
        H = types.SimpleNamespace(llm=types.SimpleNamespace(available=lambda: True, chat_json=chat_json, LAST={}))
        vision.read([{"data_url": JPEG, "video": {"secs": 5}}, {"data_url": JPEG}], "", H)
        texts = [c["text"] for c in sent["content"] if c["type"] == "text"]
        self.assertTrue(any(t.startswith("Photo 1 is 4 frames") for t in texts), texts)
        self.assertFalse(any(t.startswith("Photo 2 is") for t in texts))
        self.assertEqual(sum(c["type"] == "image_url" for c in sent["content"]), 2)

    def test_the_timeline_says_video(self):
        line = lambda p: factory_report._describe_event({"name": "photo_upload", "props": p}, {})  # noqa: E731
        self.assertEqual(line({"video": True, "secs": 14})[1], "Uploaded a 14 s video")
        self.assertEqual(line({"video": True})[1], "Uploaded a video")
        self.assertEqual(line({})[1], "Uploaded a photo")


class TheBrowserReadsIt(unittest.TestCase):
    def test_chat_accepts_videos(self):
        web = Path(__file__).resolve().parents[2] / "web"
        js = (web / "brand" / "ask.js").read_text()
        self.assertIn("video/*", js)
        self.assertIn("readVideo", js)
        self.assertIn("export function readVideo", (web / "shared" / "util.js").read_text())


if __name__ == "__main__":
    unittest.main()
