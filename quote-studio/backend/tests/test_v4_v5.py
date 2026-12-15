"""V4 (the repeats go) and V5 (machine ticks move to Factory & capability). Markup/wiring checks; both were driven in headless Chrome (see the report)."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JS = (ROOT / "web" / "maker" / "maker.js").read_text()
CAT = (ROOT / "backend" / "catalog.py").read_text()


def fn(name):
    a = JS.index(f"function {name}(")
    return JS[a:a + re.search(r"\n}\n", JS[a:]).end()]


class V4(unittest.TestCase):
    def test_also_card_and_curve_step_are_off(self):
        self.assertNotIn("alsoCard(tab)", fn("rateView"))
        self.assertIn("const QUOTE_CURVE = false;", JS)
        self.assertIn("(QUOTE_CURVE || s.special !== 'curve')", fn("buildSteps"))

    def test_two_point_check_moved_to_the_live_card(self):
        self.assertIn("'Check against two of your prices →'", JS[JS.index("const livePreview"):])
        self.assertIn("livecheck", JS)

    def test_footer_only_for_first_setup(self):
        sc = fn("stepCard")
        self.assertIn("(!everPublished() && typicalOf(st).n > 0) || need().length > 0", sc)
        self.assertIn("showFoot ? el('div', { class: 'stfoot' }, nudge, btn) : null", sc)


class V5(unittest.TestCase):
    def test_factory_has_the_machine_sheets(self):
        self.assertIn('"id": "machines_corrugated", "view": "factory"', CAT)
        self.assertIn('"id": "machines_carton", "view": "factory"', CAT)      # 15 Dec (Factory matrix): one machines card per box type
        self.assertIn('"ops": "toggle"', CAT)

    def test_toggles_show_the_machines_designs_need_or_already_ticked(self):
        self.assertIn("S.cat.machines[type].filter(m => type !== 'corrugated' || !(m.key === 'window_patch' && carton))", fn("machineCards"))     # 16 Dec (user): every machine shows

    def test_quotation_prices_only_ticked_machines_with_no_tick(self):
        o = fn("opsRates")
        self.assertIn("list = list.filter(o => ops[o.key]?.offered);", o)
        self.assertIn("asRows ? null : el('label', { class: 'toggle small opswitch'", o)
        self.assertIn("S.tab === 'carton' ? 'machines_carton' : 'machines_corrugated'", o)      # 15 Dec (Factory matrix): each type's own Machines card
        self.assertIn("Tick the machines you run under", o)


if __name__ == "__main__":
    unittest.main()
