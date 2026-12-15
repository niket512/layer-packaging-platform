"""QA round of 7 Dec 2026: no print drops its extras, typed details are the brand's, sizes keep their unit, the
smallest box, gibberish, artwork files and design cut-outs priced as part of the box."""
import base64
import os
import unittest

os.environ.setdefault("QS_QUIET", "1")
from test_qa_fix2 import brief, say, eff, data, src, config, H  # noqa: E402
import ask  # noqa: E402
import server  # noqa: E402
import spec  # noqa: E402
import spec_share  # noqa: E402


class NoPrint(unittest.TestCase):
    def test_no_print_drops_the_print_extras(self):          # QA 1
        bid = brief()
        config(bid, {"style": "mailer", "inner_dims": [250, 180, 80], "quantity": 1000, "print_look": "full",
                     "print_sides": "both", "finish": "varnish", "extras": ["spot_uv"]})
        config(bid, {"print_look": "none"})
        e, f = eff(bid), data(bid)["fields"]
        self.assertEqual((e["print_sides"], e["finish"], e["extras"]), ("outside", "none", []))
        for k in ("print_sides", "finish", "extras"):
            self.assertNotIn(k, f)
        est = server.estimate(e, "MK-KAVERI")
        lines = {l["key"] for l in est["quotes"][0]["lines"]}
        self.assertFalse(lines & {"finish", "printing"}, lines)

    def test_plain_rigid_keeps_its_foil(self):
        e = spec.effective({"fields": {"design": {"value": "R-LID", "source": "user"},
                                       "print_look": {"value": "none", "source": "user"},
                                       "extras": {"value": ["foil", "spot_uv"], "source": "user"}}})[0]
        self.assertEqual(e["extras"], ["foil"])


class TypedDetails(unittest.TestCase):
    def test_product_message_keeps_size_print_finish_quantity(self):   # QA 4
        bid = brief()
        r = say(bid, "500 boxes, 20 x 15 x 10 cm, for perfume bottles, full colour print, gloss finish", "L1")
        e = eff(bid)
        self.assertEqual(e["inner_dims"], [200, 150, 100])
        self.assertEqual((e["print_look"], e["finish"], e["quantity"]), ("full", "gloss_lam", 500))
        for k in ("inner_dims", "print_look", "finish", "quantity"):
            self.assertEqual(src(bid, k), "chat", k)
        self.assertIn("box 20 × 15 × 10 cm inside", r["labels"])        # QA 20: in the unit they typed

    def test_plain_brown_no_print(self):
        bid = brief()
        say(bid, "200 mailer boxes, plain brown, no print", "L1")
        e = eff(bid)
        self.assertEqual((e["print_look"], e["board_colour"]), ("none", "kraft"))
        self.assertFalse(any("#7A4E2D" in (u.get("text") or "").upper() for u in data(bid).get("unmet") or []))

    def test_weight_in_grams(self):
        self.assertEqual(ask._stated("shipping box for 600 g product", server.H).get("weight_band"), "0.5-2")

    def test_size_after_for_my_product_is_the_products(self):
        self.assertNotIn("inner_dims", ask._stated("box for my bottle, 5 x 5 x 12 cm", server.H))

    def test_gibberish_asks_back(self):                        # QA 19
        bid = brief()
        r = say(bid, "asdfgh qwerty", "L1")
        self.assertEqual(r["outcome"], "unclear")
        self.assertIn("didn't catch", r["reply"])
        self.assertNotIn("offer", r["reply"])
        self.assertFalse(ask.gibberish("pillow box"))
        self.assertFalse(ask.gibberish("डिब्बा 20 सेमी"))

    def test_hello_asks_back(self):                            # QA 9 Dec: "doesn't offer hi"
        bid = brief()
        r = say(bid, "hi", "L1")
        self.assertEqual(r["outcome"], "unclear")
        self.assertNotIn("offer", r["reply"])
        self.assertIn("What goes in the box", r["reply"])
        for t in ("hello?", "Thanks!", "good morning", "test"):
            self.assertTrue(ask.chatter(t), t)
        for t in ("hi, 500 mailer boxes", "box for candles", "help me pick a box", "no print"):
            self.assertFalse(ask.chatter(t), t)

    def test_a_quantity_is_not_a_box_style_code(self):         # QA 9 Dec: "300 shipping boxes" -> FEFCO 0300
        bid = brief()
        r = say(bid, "300 shipping boxes for 2 kg of rice bags, 12x8x6 inch, logo print in one colour", "L1")
        self.assertNotIn("lid-and-base", r["reply"].lower())
        self.assertFalse([u for u in r["unmet"] if "0300" in (u.get("id") or "")])
        self.assertEqual(r["applied"].get("quantity"), 300)


class Sizes(unittest.TestCase):
    def test_smallest_box(self):                              # QA 7
        with self.assertRaises(ValueError):
            spec.clean("inner_dims", [5, 5, 5])
        self.assertEqual(spec.clean("inner_dims", [20, 20, 20]), [20, 20, 20])
        self.assertEqual(spec.clean("product_dims", [5, 5, 5]), [5, 5, 5])   # a ring is small; its box is not

    def test_no_rounding(self):                               # QA 8
        self.assertEqual(spec.clean("inner_dims", [100.5, 80.25, 40.125]), [100.5, 80.25, 40.125])     # 16 Dec (UNITS_MATRIX U2): not even 0.01 mm

    def test_unit(self):                                      # QA 20
        self.assertEqual(spec.unit_in("20 x 15 x 10 सेमी का डिब्बा"), "cm")
        self.assertEqual(spec.unit_in("8x6x4 inch"), "in")
        self.assertEqual(spec.size_text([200, 150, 100], "cm"), "20 × 15 × 10 cm")
        self.assertEqual(spec.size_text([203.2, 152.4, 101.6]), "8 × 6 × 4 in")


class Pricing(unittest.TestCase):
    def test_design_cutouts_are_part_of_the_box(self):        # QA 12
        e = spec.effective({"fields": {"design": {"value": "0885", "source": "user"},
                                       "inner_dims": {"value": [203, 152, 102], "source": "user"},
                                       "quantity": {"value": 50000, "source": "user"},
                                       "print_look": {"value": "none", "source": "user"}}})[0]
        est = server.estimate(e, "MK-KAVERI")
        keys = {l["key"] for l in est["quotes"][0]["lines"]}
        self.assertNotIn("features", keys)


class ArtworkFiles(unittest.TestCase):
    def test_pdf_attached_and_linked(self):                   # QA 21
        bid = brief()
        pdf = "data:application/pdf;base64," + base64.b64encode(b"%PDF-1.4 test").decode()
        out = server.h_brief_file((bid,), {"name": "logo.pdf", "data_url": pdf})
        self.assertEqual(out["files"][0]["name"], "logo.pdf")
        with self.assertRaises(server.ApiError):
            server.h_brief_file((bid,), {"name": "fake.pdf", "data_url": "data:application/pdf;base64,"
                                         + base64.b64encode(b"<svg onload=x>").decode()})
        with self.assertRaises(server.ApiError):
            server.h_brief_file((bid,), {"name": "art.svg", "data_url": "data:image/svg+xml;base64,PHN2Zz4="})
        config(bid, {"style": "mailer", "inner_dims": [250, 180, 80], "quantity": 1000, "print_look": "logo"})
        server.h_brief_submit((bid,), {})
        token = data(bid)["spec_token"]
        code, page = spec_share.page(token)
        self.assertEqual(code, 200)
        self.assertIn("logo.pdf", page.decode())


class ChatPhotosOnTheSpec(unittest.TestCase):
    PNG = ("data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")

    def test_a_chat_photo_reaches_the_spec_page_and_its_pdf(self):     # founder, 12 Dec 2026
        bid = brief()
        ask._last.clear()
        ask.h_ask((bid,), {"level": "L1", "text": "this is my product", "images": [{"data_url": self.PNG, "name": "p.png"}]}, H)
        imgs = data(bid)["assets"]["images"]
        self.assertEqual(len(imgs), 1)
        self.assertTrue(imgs[0]["url"].startswith("/uploads/"))
        config(bid, {"style": "mailer", "inner_dims": [250, 180, 80], "quantity": 1000, "print_look": "logo"})
        server.h_brief_submit((bid,), {})
        code, page = spec_share.page(data(bid)["spec_token"])
        self.assertEqual(code, 200)
        html = page.decode()
        self.assertIn("Logo and pictures", html)
        self.assertIn(f'src="{imgs[0]["url"]}"', html)
        self.assertNotIn('loading="lazy"', html)                        # printed to PDF straight away: no lazy load

    def test_kept_once_and_capped(self):
        b = {"assets": {}}
        many = [{"url": f"/uploads/x{i}.png"} for i in range(15)]
        ask.keep_images(b, many[:2])
        ask.keep_images(b, many)                                         # repeats are not added twice
        self.assertEqual([i["url"] for i in b["assets"]["images"]], [m["url"] for m in many[3:]])


if __name__ == "__main__":
    unittest.main()
