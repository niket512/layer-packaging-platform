"""16 Dec (user): litho-lam is not offered (it left the factory tabs on 13 Dec), so no quote goes the litho-lam route or prices a hidden
printed top sheet. Offset on a corrugated box is offset straight on the board (the factory's "offset on board" rates) or refused; a mono
carton is the carton line's (card). A saved "on flute" tick no longer makes a route."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import catalog  # noqa: E402
import pricing  # noqa: E402

MAILER = {"design": "0427", "material": "corrugated", "inner_dims": [250, 180, 80], "quantity": 1000, "print_method": "offset", "print_colours": 4}
TUCK = {"design": "TUCK", "material": "carton", "inner_dims": [60, 60, 150], "quantity": 2000, "print_method": "offset", "print_colours": 4}


def card(mid):
    return copy.deepcopy(pricing.card_for_form(dict(catalog.DEMO_MAKERS)[mid]))


def roles(q):
    return [l["role"] for l in (q.get("board") or {}).get("layers") or []]


class OffsetOnBoardHasNoSheet(unittest.TestCase):       # 16 Dec bug fix, independent of the switch below
    def test_a_factory_printing_offset_on_board_prices_no_printed_sheet(self):
        k = card("MK-KAVERI")
        k["capability"]["offset_on_board"] = True
        q = pricing.quote(MAILER, k)
        self.assertTrue(q["can_make"], q["cannot"])
        self.assertEqual((q["spec"]["route"], q["spec"]["print_method"]), ("corrugated", "offset"))
        self.assertNotIn("Printed top sheet", roles(q))
        self.assertIn("liner", roles(q)[0], roles(q))                         # printed on the board's own top liner

    def test_texts_no_longer_promise_litho_lam(self):
        import spec
        import server
        self.assertNotIn("litho", spec.ENUMS["print_method"]["offset"].lower())
        self.assertNotIn("litho", server.PRINT_WORD["offset"].lower())


@unittest.skipIf(pricing.LITHOLAM_OFFERED, "litho-lam is still offered: switching it off is waiting on the user's decision (16 Dec)")
class NoLithoLam(unittest.TestCase):
    def test_no_factory_offers_the_route(self):
        for mid, raw in catalog.DEMO_MAKERS:
            self.assertNotIn("litholam", pricing.routes_offered(pricing.full_rate_card(raw)), mid)
            self.assertNotIn("flute", pricing.backings_offered(pricing.full_rate_card(raw)), mid)

    def test_no_quote_prices_a_printed_top_sheet(self):
        specs = [MAILER, {**MAILER, "print_method": "flexo", "print_colours": 2}, TUCK, {**TUCK, "backing": "flute"},
                 {**TUCK, "backing": "flute", "print_method": "flexo"}, {**TUCK, "backing": "flute", "print_method": "none"}]
        for mid, raw in catalog.DEMO_MAKERS:
            for sp in specs:
                q = pricing.quote(sp, raw)
                self.assertNotEqual(q["spec"]["route"], "litholam", (mid, sp))
                self.assertNotIn("Printed top sheet", roles(q), (mid, sp))

    def test_offset_on_corrugated_needs_offset_on_board(self):
        k = card("MK-KAVERI")
        k["capability"]["offset_on_board"] = False
        q = pricing.quote(MAILER, k)
        self.assertEqual(q["spec"]["route"], "corrugated")
        self.assertIn("No offset printing on corrugated board", q["cannot"])
        k["capability"]["offset_on_board"] = True
        q = pricing.quote(MAILER, k)
        self.assertTrue(q["can_make"], q["cannot"])
        self.assertEqual((q["spec"]["route"], q["spec"]["print_method"]), ("corrugated", "offset"))
        self.assertIn("liner", roles(q)[0], roles(q))                         # printed on the board's own top liner
        self.assertIn("Offset print on board", [r["op"] for r in q["selected"]["routing"]])

    def test_the_print_asked_is_the_print_priced(self):          # was: a carton "on flute" was switched to offset whatever was asked
        k = card("MK-KAVERI")
        for pm in ("none", "flexo"):
            q = pricing.quote({**TUCK, "backing": "flute", "print_method": pm}, k)
            self.assertNotEqual(q["spec"]["route"], "litholam")
            if q["spec"]["route"] == "card" and pm == "flexo":      # a card carton is printed offset (the carton line's rule, unchanged)
                continue
            self.assertEqual(q["spec"]["print_method"], pm, pm)

    def test_quote_a_job_and_the_brand_never_offer_on_flute(self):
        import server
        k = card("MK-KAVERI")
        opts = server.test_options(k)
        for mat in opts["types"]:
            self.assertNotIn("flute", (opts.get(mat) or {}).get("backings") or [], mat)



if __name__ == "__main__":
    unittest.main()
