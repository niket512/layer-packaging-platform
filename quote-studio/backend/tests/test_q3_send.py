"""Phase Q3 (SONNET_PLAN_UI_REDESIGN): a job keeps the customer's WhatsApp number (checked, kept private), the quote text
carries delivery / freight, needed-in and sample only when asked, and the page's Send on WhatsApp builds a wa.me link.
Run from quote-studio/backend: QS_QUIET=1 python3 -m unittest tests.test_q3_send -v"""
import copy
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_maker_jobs import Base, FORM, LEAD, route, server, MJ, db  # noqa: E402

import catalog  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
JOBS_JS = (ROOT / "web" / "maker" / "jobs.js").read_text()
MAKER_JS = (ROOT / "web" / "maker" / "maker.js").read_text()


class Phone(Base):
    def test_clean_phone(self):
        self.assertEqual(MJ.clean_phone("98765 43210"), "919876543210")
        self.assertEqual(MJ.clean_phone("+91 98765-43210"), "919876543210")
        self.assertEqual(MJ.clean_phone("09876543210"), "919876543210")
        self.assertEqual(MJ.clean_phone("+971 50 123 4567"), "971501234567")
        self.assertEqual(MJ.clean_phone(""), "")
        self.assertEqual(MJ.clean_phone(None), "")
        for bad in ("12345", "98765", "9876543210123456", "abcdefghij"):
            with self.assertRaises(MJ.JobError):
                MJ.clean_phone(bad)

    def test_round_trip(self):
        j = self.make(customer_phone="98765 43210")
        self.assertEqual(j["customer_phone"], "919876543210")
        full = route("GET", f"/api/makers/MK-KAVERI/jobs/{j['id']}")
        self.assertEqual(full["customer_phone"], "919876543210")
        p = route("PATCH", f"/api/makers/MK-KAVERI/jobs/{j['id']}", {"customer_phone": "9123456780"})
        self.assertEqual(p["customer_phone"], "919123456780")
        p = route("PATCH", f"/api/makers/MK-KAVERI/jobs/{j['id']}", {"name": "Renamed"})
        self.assertEqual(p["customer_phone"], "919123456780")            # untouched when not sent
        p = route("PATCH", f"/api/makers/MK-KAVERI/jobs/{j['id']}", {"customer_phone": ""})
        self.assertEqual(p["customer_phone"], "")                        # cleared

    def test_bad_number_is_a_400(self):
        with self.assertRaises(server.ApiError) as e:
            self.make(customer_phone="123")
        self.assertEqual(e.exception.code, 400)
        j = self.make()
        with self.assertRaises(server.ApiError):
            route("PATCH", f"/api/makers/MK-KAVERI/jobs/{j['id']}", {"customer_phone": "12"})

    def test_job_without_a_number_is_as_before(self):
        j = self.make()
        self.assertEqual(j["customer_phone"], "")

    def test_number_stays_out_of_the_share_page_the_text_and_snaplogo(self):
        j = self.make(customer_phone="9123456789")           # (not the number inside the lead text itself)
        jid = j["id"]
        url = route("POST", f"/api/makers/MK-KAVERI/jobs/{jid}/share")["url"]
        token = url.rsplit("/", 1)[1]
        self.assertNotIn("9123456789", str(MJ.share_page(token)))
        text = route("POST", "/api/makers/MK-KAVERI/quote-text", {"form": FORM, "result": self.result})["text"]
        self.assertNotIn("9123456789", text)
        route("POST", f"/api/makers/MK-KAVERI/jobs/{jid}/to-snaplogo")
        self.assertNotIn("9123456789", json.dumps(db.briefs(), default=str))


def priced(fields, over=None):
    rc = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
    for path, v in (over or {}).items():
        d = rc
        *head, last = path.split(".")
        for p in head:
            d = d.setdefault(p, {})
        d[last] = v
    return server.h_maker_test(["MK-KAVERI"], {"fields": fields, "data": rc})


class QuoteText(Base):
    def text(self, result):
        return MJ.quote_text(MJ.snapshot(result))

    def test_plain_job_text_is_unchanged(self):
        t = self.text(self.result)
        self.assertNotIn("Needed in", t)
        self.assertNotIn("sample requested", t)
        self.assertNotIn("Delivery to", t)
        self.assertNotIn("Freight to", t)
        self.assertIn("ex-works", t)                                      # the one old word on freight

    def test_needed_in_and_sample_only_when_set(self):
        t = self.text(priced({**FORM, "needed_in_days": 10, "sample": "printed"}))
        self.assertIn("Needed in 10 days · printed sample requested", t)
        t = self.text(priced({**FORM, "sample": "none", "needed_in_days": 0}))
        self.assertNotIn("Needed in", t)
        self.assertNotIn("sample requested", t)

    def test_delivery_ex_works_when_no_zone_rate(self):
        t = self.text(priced({**FORM, "pincode": "110001"}))
        self.assertIn("Delivery to 110001: ex-works, freight at actuals", t)
        self.assertEqual(t.count("ex-works"), 1)                          # said once

    def test_freight_amount_when_zone_rate_is_set(self):
        r = priced({**FORM, "pincode": "110001"}, {"commercial.freight": {"unit": "box", "local": 1.0, "state": 2.0, "national": 4.0}})
        t = self.text(r)
        self.assertRegex(t, r"Freight to 110001: ₹[\d,]+ extra \(estimate, confirmed at dispatch\)")
        self.assertNotIn("freight included", t)
        self.assertNotIn("ex-works", t)

    def test_city_reads_as_the_place(self):
        t = self.text(priced({**FORM, "city": "Pune"}))
        self.assertIn("Delivery to Pune", t)

    def test_old_snapshots_still_write(self):
        snap = MJ.snapshot(self.result)
        for k in ("order",):
            snap.pop(k, None)
        snap["terms"].pop("freight", None)
        self.assertIn("ex-works", MJ.quote_text(snap))


class Page(unittest.TestCase):
    def test_jobs_js_sends_on_whatsapp_without_the_server(self):
        self.assertIn("https://wa.me/", JOBS_JS)
        self.assertIn("encodeURIComponent(text)", JOBS_JS)
        self.assertIn("customer_phone", JOBS_JS)
        for old in ("Share link", "'PDF'", "to-snaplogo", "renderJobs", "Can't take this job"):
            self.assertIn(old, JOBS_JS, old)                              # Aniket's buttons and the jobs list stay

    def test_phone_check_matches_the_server(self):
        self.assertIn("d.length < 10 || d.length > 13", JOBS_JS)
        self.assertIn("'91' + d", JOBS_JS)

    def test_maker_keeps_the_typed_name_and_number(self):
        self.assertIn("jobPhone", MAKER_JS)
        self.assertIn("onField", MAKER_JS)
        self.assertIn("full.customer_phone", MAKER_JS)

    def test_brand_side_untouched(self):
        self.assertNotIn("customer_phone", (ROOT / "web" / "brand" / "ask.js").read_text())


if __name__ == "__main__":
    unittest.main()
