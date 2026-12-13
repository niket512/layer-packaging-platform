"""Phase Q2 (SONNET_PLAN_UI_REDESIGN): the Quote a job form sends the new fields, the options tell the page what this factory offers,
a video's flag reaches the reader. The page itself was driven in headless Chrome (see the phase report). Run from quote-studio/backend:
QS_QUIET=1 python3 -m unittest discover -s tests -q"""
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_publish import HttpCase, Env  # noqa: E402,F401  (sets sys.path and the env)

import catalog  # noqa: E402
import lead_parse  # noqa: E402
import server  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
JS = (ROOT / "web" / "maker" / "maker.js").read_text()
MAKERS = dict(catalog.DEMO_MAKERS)
NEW_KEYS = ["pantone", "foil_sq_in", "inside_colour", "board_kind", "inside_wrap", "pincode", "city", "needed_in_days", "sample", "artwork"]


class Options(unittest.TestCase):
    def test_rigid_offers_kind_and_lining(self):
        o = server.test_options(MAKERS["MK-IVORY"])["rigid"]
        self.assertEqual(o["board_kinds"][0], "greyboard")
        self.assertEqual(o["insides"][0], "none")
        self.assertIn("paper", o["insides"])

    def test_white_inside_follows_the_factory(self):
        rc = json.loads(json.dumps(MAKERS["MK-NANDI"]))
        self.assertFalse(server.test_options(rc)["corrugated"]["white_inside"])
        rc.setdefault("capability", {})["white_inside"] = True
        self.assertTrue(server.test_options(rc)["corrugated"]["white_inside"])

    def test_kappa_only_when_priced(self):
        rc = json.loads(json.dumps(MAKERS["MK-IVORY"]))
        rc.setdefault("rigid", {})["kappa"] = {}
        self.assertEqual(server.test_options(rc)["rigid"]["board_kinds"], ["greyboard"])


class VideoFlag(unittest.TestCase):
    class H:
        class ApiError(Exception):
            pass

    def test_video_flag_survives(self):
        url = "data:image/jpeg;base64,AAAA"
        out = lead_parse._images({"images": [{"data_url": url, "video": True}, {"data_url": url}]}, self.H)
        self.assertEqual(out[0], {"data_url": url, "video": True})
        self.assertEqual(out[1], {"data_url": url})


class PageWiring(unittest.TestCase):
    def test_form_keys_carry_the_new_fields(self):
        keys = re.search(r"const FORM_KEYS = \[(.*?)\];", JS, re.S).group(1)
        for k in NEW_KEYS:
            self.assertIn(f"'{k}'", keys, k)

    def test_testfields_sends_only_when_set(self):
        body = re.search(r"function testFields\(\) \{(.*?)\n\}\n", JS, re.S).group(1)
        for k in ("pantone", "pincode", "city", "needed_in_days", "sample", "artwork", "foil_sq_in", "board_kind", "inside_wrap", "inside_colour"):
            self.assertIn(k, body, k)
        self.assertIn("orderCan(t).pantone && t.pantone", body)      # only with flexo or offset ink
        self.assertIn("orderCan(t).foil", body)                      # only with foil on a rigid or card carton

    def test_composer_has_video_and_speak(self):
        self.assertIn("readVideo", JS)
        self.assertIn("video: true", JS)
        self.assertIn("SpeechRecognition", JS)
        self.assertIn("const speakBtns = SPEECH ?", JS)               # the button exists only where the browser can listen

    def test_new_fields_have_info(self):
        info = {e["key"] for e in json.loads((ROOT / "web" / "maker" / "field_info.json").read_text())}
        for k in ("test.pantone", "test.foil_sq_in", "test.inside_colour", "test.board_kind", "test.inside_wrap", "test.deliver",
                  "test.needed_in_days", "test.sample", "test.artwork", "test.coating", "test.video", "test.speak"):
            self.assertIn(k, info, k)

    def test_brand_side_untouched(self):
        self.assertNotIn("readVideo", (ROOT / "web" / "maker" / "jobs.js").read_text())


if __name__ == "__main__":
    unittest.main()
