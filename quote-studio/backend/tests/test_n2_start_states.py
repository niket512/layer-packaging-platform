"""Phase N2 (SONNET_PLAN_LOCAL_AND_NEW_FACTORY): every field has one starting state for a new factory: needed, check, once or
optional. Run from quote-studio/backend: QS_QUIET=1 python3 -m unittest discover -s tests -q"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import catalog
import quote_tree  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
JS = (ROOT / "web" / "maker" / "maker.js").read_text()
CSS = (ROOT / "web" / "maker" / "maker.css").read_text()
STATES = {"needed", "check", "once", "optional"}


def all_paths():
    out = set()
    for sec in catalog.RATE_SECTIONS:
        out |= {f[0] for f in sec["fields"]}
        for k in sec.get("op_keys") or []:
            op = next(o for o in catalog.OPERATIONS if o["key"] == k)
            out |= {f"operations.{k}.{fk}" for fk, *_ in op["fields"]}
    return out


class Catalog(unittest.TestCase):
    def test_every_field_has_exactly_one_state(self):
        m = catalog.start_map()
        self.assertEqual(set(m), all_paths() | {l["path"] for l in quote_tree.leaves(catalog.QUOTE_TREE)})      # + the tree's summary rows (13 Dec)
        self.assertTrue(set(m.values()) <= STATES)

    def test_the_founders_decisions(self):
        m = catalog.start_map()
        self.assertEqual(m["commercial.margin_pct"], "needed")                       # margin: needed
        for p in ("materials.paper_bf", "board_rates.ply_3", "board_rates.ply_5", "making.conversion_per_kg",
                  "carton.boards", "rigid.boards", "rigid.wraps"):
            self.assertEqual(m[p], "needed", p)                                        # mill prices: needed
        for p in ("materials.starch_per_kg", "making.corrugation_by_qty"):            # 17 Dec (FACTORY_SCREEN_MATRIX section 2): assumed, shown in Quote a job
            self.assertNotEqual(m[p], "needed", p)

    def test_the_set_once_sections_start_as_once(self):
        m = catalog.start_map()
        for sec in catalog.RATE_SECTIONS:
            if sec.get("collapsed") and sec["view"] == "quote":
                for f in sec["fields"]:
                    if f[0] not in catalog.START_NEEDED | catalog.START_OPTIONAL:
                        self.assertEqual(m[f[0]], "once", f[0])

    def test_a_blank_by_default_field_is_optional_and_a_typical_rate_is_check(self):
        m = catalog.start_map()
        for p in ("profile.area", "rigid.margin_pct", "commercial.freight.local", "step_minimums.flexo", "carton.hand_glue_per_box"):
            self.assertEqual(m[p], "optional", p)
        for p in ("printing.flexo_makeready", "operations.die_cut.setup", "carton.folder_gluer.per_1000", "commercial.gst_pct",
                  "making.packing_per_box", "finishing.gloss_lam_per_m2"):
            self.assertEqual(m[p], "check", p)

    def test_the_payload_carries_it(self):
        self.assertEqual(catalog.payload()["start"], catalog.start_map())


class Page(unittest.TestCase):
    def test_markers(self):
        for needle in ("const startOf = ", "const isConfirmed", "const unconfirmed = ", "'req'", "start-needed", "function looksRight",
                       "`Typical ${d}`", "'confirmed'"):
            self.assertIn(needle, JS)
        self.assertIn(".req", CSS)

    def test_only_a_factory_that_has_not_published_sees_it(self):
        i = JS.index("const startOf = ")
        self.assertIn("everPublished()) return null;", JS[i:JS.index("\n};", i)])


if __name__ == "__main__":
    unittest.main()
