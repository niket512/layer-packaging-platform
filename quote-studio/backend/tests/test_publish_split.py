"""22 Dec (live check N1): what each page's publish keeps. Factory edits (rigid board rows, rigid cutting, papers stocked) go with
Publish factory; a stocked paper's own GSM prices go with Publish prices; the catalog sends the split so the page counts edits alike."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog  # noqa: E402

CUR = {"materials": {"papers_stocked": {"kraft": {"16": [120]}, "prices": {"duplex": {"300": 50}}}},
       "rigid": {"cut_methods": None, "boards": []}, "making": {"conversion_mode": "constant"}}
NEW = {"materials": {"papers_stocked": {"kraft": {"16": [120], "24": [120, 150]}, "prices": {"duplex": {"300": 55}}}},
       "rigid": {"cut_methods": ["board", "guillotine"], "boards": [{"kind": "greyboard", "mm": 2, "gsm": 1200, "per_kg": 40}]},
       "making": {"conversion_mode": "by_job"}}


class Split(unittest.TestCase):
    def test_factory_publish_takes_factory_edits_only(self):
        out = catalog.merge_part(CUR, NEW, "factory")
        self.assertEqual(out["materials"]["papers_stocked"]["kraft"], NEW["materials"]["papers_stocked"]["kraft"])
        self.assertEqual(out["rigid"]["cut_methods"], ["board", "guillotine"])
        self.assertEqual([(r["kind"], r["mm"]) for r in out["rigid"]["boards"]], [("greyboard", 2)])
        self.assertEqual(out["materials"]["papers_stocked"]["prices"], {"duplex": {"300": 50}})     # Quotation's, not published here
        self.assertEqual(out["making"]["conversion_mode"], "constant")

    def test_prices_publish_takes_stocked_prices(self):
        out = catalog.merge_part(CUR, NEW, "quote")
        self.assertEqual(out["materials"]["papers_stocked"]["prices"], {"duplex": {"300": 55}})
        self.assertEqual(out["materials"]["papers_stocked"]["kraft"], {"16": [120]})
        self.assertIsNone(out["rigid"]["cut_methods"])
        self.assertEqual(out["making"]["conversion_mode"], "by_job")

    def test_views(self):
        self.assertEqual(catalog.path_view("materials.papers_stocked.kraft"), "factory")
        self.assertEqual(catalog.path_view("materials.papers_stocked.prices.duplex"), "quote")
        self.assertEqual(catalog.path_view("rigid.cut_methods"), "factory")

    def test_catalog_sends_split(self):
        p = catalog.payload()
        self.assertIn("rigid.cut_methods", p["factory_paths"])
        self.assertEqual(p["quote_subpaths"], ["materials.papers_stocked.prices"])


if __name__ == "__main__":
    unittest.main()
