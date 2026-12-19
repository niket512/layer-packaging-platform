"""EFLUTE_EXTRA_MATRIX (19 Dec): an E/F flute extra, ₹/kg on top of conversion in either mode, for a board with an E, F or G flute;
not on bought sheets; blank = no change."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import catalog  # noqa: E402
import pricing  # noqa: E402

BOX = {"style": "rsc", "inner_dims": [250, 180, 120], "quantity": 1000, "print_method": "none"}


def card(mode="pieces", extra=None, source="reels"):
    k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
    k["capability"]["flutes"] = ["E", "B", "C", "F"]
    k["capability"]["flute_combos"] = ["E", "B", "C", "F", "EB", "BC", "EE"]
    k["capability"]["plies"] = [3, 5]
    k["board_source"] = source
    k.setdefault("making", {})["conversion_mode"] = mode
    if mode == "constant":
        k["making"]["conversion_per_kg"] = 12
    k["making"]["microflute_extra_per_kg"] = extra
    return k


def sel(spec, rc):
    q = pricing.quote(spec, rc, breaks=[spec["quantity"]])
    assert q["can_make"], q.get("cannot")
    return q, q["selected"]


class Extra(unittest.TestCase):
    def test_e_board_rises_by_kg_times_extra_in_both_modes(self):                       # E2
        for mode in ("pieces", "constant"):
            with self.subTest(mode=mode):
                spec = {**BOX, "ply": 3, "flute": "E"}
                q0, s0 = sel(spec, card(mode))
                q1, s1 = sel(spec, card(mode, 2))
                self.assertEqual(q1["board"]["label"], q0["board"]["label"])
                fx = s1["calc"]["board"]["fx"] if mode == "pieces" else s1["calc"]["board_kg"] * 2
                split = {r["key"]: r["per_box"] for r in s1["cost_split"]}
                self.assertAlmostEqual(split["flute_extra"], fx / spec["quantity"], places=2)
                self.assertGreater(fx, 0)
                self.assertGreater(s1["per_box"], s0["per_box"])
                self.assertAlmostEqual(sum(split.values()) - split.get("margin", 0),
                                       sum(r["per_box"] for r in s1["cost_split"] if r["key"] != "margin"), places=6)

    def test_which_boards_pay_it(self):                                                    # E3
        for ply, flute, pays in ((3, "B", False), (3, "C", False), (5, "BC", False), (3, "E", True), (3, "F", True), (5, "EB", True), (5, "EE", True)):
            with self.subTest(flute=flute):
                spec = {**BOX, "ply": ply, "flute": flute}
                q0, s0 = sel(spec, card())
                q1, s1 = sel(spec, card(extra=2))
                self.assertEqual(q1["board"]["label"], q0["board"]["label"])
                (self.assertGreater if pays else self.assertEqual)(s1["per_box"], s0["per_box"])

    def test_bought_sheets_do_not_pay_it(self):                                            # E5
        spec = {**BOX, "ply": 3, "flute": "E"}
        _, s0 = sel(spec, card(source="sheets"))
        _, s1 = sel(spec, card(extra=2, source="sheets"))
        self.assertEqual(s1["per_box"], s0["per_box"])

    def test_blank_changes_nothing(self):                                                  # E6
        spec = {**BOX, "ply": 3, "flute": "E"}
        k = copy.deepcopy(dict(catalog.DEMO_MAKERS)["MK-KAVERI"])
        self.assertEqual(sel(spec, card(extra=None))[1]["per_box"], sel(spec, card(extra=0))[1]["per_box"])
        self.assertNotIn("flute_extra", {r["key"] for r in sel(spec, k)[1]["cost_split"]})

    def test_a_negative_extra_is_refused(self):
        self.assertIn("making.microflute_extra_per_kg", pricing.validate_rate_card(card(extra=-1)))

    def test_the_step_list_adds_up_in_one_rate(self):                                      # E7
        _, s1 = sel({**BOX, "ply": 3, "flute": "E"}, card("constant", 2))
        conv = next(r for r in s1["routing"] if r["op"].startswith("Conversion"))
        self.assertIn("E flute extra", conv["note"])


if __name__ == "__main__":
    unittest.main()
