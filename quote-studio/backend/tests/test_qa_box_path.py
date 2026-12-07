"""Brand QA fix list, group 1 (research/qa/FIX_LIST.md): factory switch, box type size, design cards priced at the
size the pick applies, one range for the selected design. Run from quote-studio/."""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENAI_API_KEY"] = ""

import designs  # noqa: E402
import server  # noqa: E402
from test_engine import fresh_db  # noqa: E402


def cfg(bid, **body):
    return server.h_brief_config_set([bid], {"lite": True, **body})["brief"]


def tap_family(bid, b, key):
    """What brand.js chooseFamily sends: the family, plus the tile's start design and typical values as assumptions."""
    f = next(x for x in server.families_view(server.get_brief(bid)["data"])["families"] if x["key"] == key)
    e = b["effective"]
    assume = {"design": f["start"], **({} if e.get("inner_dims") or e.get("product_dims") else {"inner_dims": f["dims"]}),
              **({} if e.get("quantity") else {"quantity": 1000}), **({} if e.get("print_look") else {"print_look": "logo"})}
    return cfg(bid, set={"family": key}, assume=assume), f


def tap_design(bid, b, code):
    e = b["effective"]
    assume = {**({} if e.get("inner_dims") or e.get("product_dims") else {"inner_dims": [250, 180, 80]}),
              **({} if e.get("quantity") else {"quantity": 1000}), **({} if e.get("print_look") else {"print_look": "logo"})}
    return cfg(bid, set={"design": code}, assume=assume)


class BoxPath(unittest.TestCase):
    def setUp(self):
        fresh_db()

    def new(self, maker):
        b = server.h_brief_create(None, {"maker": maker})
        return b["id"], b

    # 2. a new box type opens at its own typical size, the price its tile showed; a second tap changes nothing
    def test_new_box_type_opens_at_its_typical_size(self):
        bid, b = self.new("MK-PRINTLOOP")
        b, _ = tap_family(bid, b, "mailer")
        b = cfg(bid, set={"design": b["effective"]["design"]})       # Continue
        b, f = tap_family(bid, b, "product")
        code = b["effective"]["design"]
        self.assertEqual(b["effective"]["inner_dims"], designs.typical_dims(code))
        self.assertTrue(b["estimate"]["can_make"])
        again = tap_design(bid, b, code)
        self.assertEqual(again["estimate"]["landed_min"], b["estimate"]["landed_min"])

    def test_own_size_is_kept_across_box_types(self):
        bid, b = self.new("MK-KAVERI")
        b, _ = tap_family(bid, b, "mailer")
        b = cfg(bid, set={"inner_dims": [120, 90, 60]})
        b, _ = tap_family(bid, b, "product")
        self.assertEqual(b["effective"]["inner_dims"], [120, 90, 60])

    # 3. every design card is priced at the size the pick applies (and can be made there)
    def test_card_price_is_the_pick_price(self):
        for mk in ("MK-ROTALINE", "MK-VRISHABHA", "MK-KAVERI"):
            bid, b = self.new(mk)
            b, _ = tap_family(bid, b, "shipping")
            dv = server.designs_view(server.get_brief(bid)["data"], {"family": "shipping"})
            for c in dv["fits"] + dv["less"]:
                b = tap_design(bid, b, c["code"])
                self.assertTrue(b["estimate"]["can_make"], (mk, c["code"]))
                self.assertAlmostEqual(b["estimate"]["landed_min"], c["price"], places=2, msg=(mk, c["code"]))
            self.assertNotIn("0621", [c["code"] for c in dv["fits"] + dv["less"]], mk)   # 70 cm long: too big here

    # 10. the selected design card shows the sidebar's range; a tile's range doesn't move when it is tapped
    def test_one_range_for_the_selected_design(self):
        bid, b = self.new("MK-KAVERI")
        before = {f["key"]: (f["price_low"], f["price_high"]) for f in server.families_view(server.get_brief(bid)["data"])["families"]}
        b, _ = tap_family(bid, b, "mailer")
        after = {f["key"]: (f["price_low"], f["price_high"]) for f in server.families_view(server.get_brief(bid)["data"])["families"]}
        self.assertEqual(before, after)
        dv = server.designs_view(server.get_brief(bid)["data"], {"family": "mailer"})
        sel = next(c for c in dv["fits"] + dv["less"] if c["current"])
        rg = b["estimate"]["range"]
        self.assertEqual((sel["price_low"], sel["price_high"]), (rg["low"], rg["high"]))

    # 1. a factory switch drops what the new factory can't make; the brand lands on the earliest step to choose
    def test_factory_switch_drops_what_it_cannot_make(self):
        bid, b = self.new("MK-KAVERI")
        b, _ = tap_family(bid, b, "sleeve")
        b = server.h_brief_patch([bid], {"maker_id": "MK-VRISHABHA"})
        self.assertIn("family", b["changed"])
        self.assertIsNone(b["effective"].get("family"))
        self.assertIsNone(b["effective"].get("design"))
        bid, b = self.new("MK-NANDI")
        b, _ = tap_family(bid, b, "mailer")
        b = tap_design(bid, b, "0471")
        b = server.h_brief_patch([bid], {"maker_id": "MK-VRISHABHA"})
        self.assertEqual(b["effective"].get("family"), "mailer")      # Vrishabha makes mailers, not this one
        self.assertIsNone(b["effective"].get("design"))
        fam = [f["key"] for f in server.families_view(server.get_brief(bid)["data"])["families"]]
        self.assertIn("mailer", fam)

    def test_factory_switch_keeps_what_it_can_make(self):
        bid, b = self.new("MK-KAVERI")
        b, _ = tap_family(bid, b, "mailer")
        code = b["effective"]["design"]
        b = server.h_brief_patch([bid], {"maker_id": "MK-NANDI"})
        self.assertEqual(b["effective"]["design"], code)
        self.assertTrue(b["estimate"]["can_make"])

    def test_factory_switch_drops_a_material_it_does_not_make(self):
        bid, b = self.new("MK-KAVERI")
        b, _ = tap_family(bid, b, "product")
        b = cfg(bid, set={"material": "carton"})
        self.assertEqual(b["effective"]["material"], "carton")
        b = server.h_brief_patch([bid], {"maker_id": "MK-VRISHABHA"})
        self.assertIn("material", b["changed"])
        self.assertNotEqual(b["effective"].get("material"), "carton")


if __name__ == "__main__":
    unittest.main()
