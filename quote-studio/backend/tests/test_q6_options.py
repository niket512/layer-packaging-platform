"""Quotation phase Q6 (QUOTATION_BUILD_PLAN_2026-12-13): the option lists are regrouped without losing a saved value: finishes become
lamination and coating (soft-touch, thermal, UV varnish and drip-off are new, quotable only when priced), rigid closures and inserts
split into closure / add-ons and insert / lining (velvet is new), metallic paper becomes a material, food board its own group, the
speciality wrap folds into one choice. Every old value prices as before: proved against quote-studio-snapshots/2026-12-13-before-q6/.
Run from quote-studio/backend."""
import copy
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["OPENAI_API_KEY"] = ""

import catalog  # noqa: E402
import level_look  # noqa: E402,F401
import pricing  # noqa: E402
import server  # noqa: E402
import spec  # noqa: E402
from test_engine import fresh_db  # noqa: E402
from test_fixes import RSC, MAILER, saved_cards  # noqa: E402
from test_material_layer import SNAP_RUNNER, essentials, reference_specs  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT.parent / "quote-studio-snapshots" / "2026-12-13-before-q6" / "backend"
INFO = {e["key"]: e for e in json.loads((ROOT / "web" / "maker" / "field_info.json").read_text())}
MAKERS = dict(catalog.DEMO_MAKERS)
TUCK = {"design": "TUCK", "material": "carton", "backing": "card", "carton_board": "gd2", "carton_gsm": 300,
        "inner_dims": [60, 60, 150], "print_method": "offset", "print_colours": 4, "quantity": 2000}
BOOK = {"design": "R-BOOK", "material": "rigid", "inner_dims": [200, 150, 75], "greyboard_mm": 2.0, "wrap": "art", "closure": "magnet",
        "print_method": "offset", "print_colours": 4, "finish": "matte_lam", "quantity": 1000}
NEW_FINISH = {"soft_touch": "soft_touch_per_m2", "thermal": "thermal_per_m2", "uv_varnish": "uv_varnish_per_m2", "drip_off": "drip_off_per_m2"}


def kaveri(**upd):
    rc = copy.deepcopy(pricing.full_rate_card(MAKERS["MK-KAVERI"]))
    for k, v in upd.items():
        d = rc
        *path, last = k.split(".")
        for p in path:
            d = d[p]
        d[last] = v
    return rc


def quote(spec_, rc):
    return pricing.quote(spec_, rc, breaks=[spec_.get("quantity") or 1000])


def offers(rc, *finishes):
    rc = copy.deepcopy(rc)
    rc["capability"]["finishes"] = list(rc["capability"]["finishes"]) + [f for f in finishes if f not in rc["capability"]["finishes"]]
    for f in finishes:
        if f in NEW_FINISH:
            rc["finishing"][NEW_FINISH[f]] = {"soft_touch": 14, "thermal": 12, "uv_varnish": 6, "drip_off": 9}[f]
    return rc


@unittest.skipUnless(SNAPSHOT.exists(), "snapshot of the pre-Q6 code not found")
class ZeroPriceChange(unittest.TestCase):
    def test_every_old_value_prices_as_before(self):
        cards = [rc for _m, rc in catalog.DEMO_MAKERS] + [rc for _n, rc in saved_cards()]
        specs = reference_specs() + [RSC, MAILER, BOOK]
        for f in ("none", "gloss_lam", "matte_lam", "varnish"):
            specs += [{**TUCK, "finish": f}, {**BOOK, "finish": f}]
        specs += [{**TUCK, "carton_board": "pe"}, {**TUCK, "extras": ["metallic_paper"]}, {**BOOK, "insert": "satin"}, {**BOOK, "closure": "handles"},
                  {**BOOK, "wrap": "speciality"}, {**BOOK, "wrap": "texture"}, {**BOOK, "insert": "eva"}]
        js = [(sp, rc) for rc in cards for sp in specs]
        r = subprocess.run([sys.executable, "-c", SNAP_RUNNER], input=json.dumps([[sp, rc] for sp, rc in js]), capture_output=True,
                           text=True, cwd=str(SNAPSHOT), env={**os.environ, "QS_QUIET": "1"}, timeout=1200)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        made = 0
        for (sp, rc), old in zip(js, json.loads(r.stdout)):
            with self.subTest(spec=(sp.get("design"), sp.get("finish"), sp.get("insert"), sp.get("wrap")), maker=rc["profile"].get("name")):
                self.assertEqual(essentials(pricing.quote(sp, rc)), essentials(old))
            made += bool(old.get("can_make"))
        self.assertGreater(made, 500)


class Finishes(unittest.TestCase):
    def test_a_new_finish_is_not_quotable_until_the_factory_prices_it(self):
        rc = kaveri()
        for f in NEW_FINISH:
            q = quote({**TUCK, "finish": f}, rc)
            self.assertFalse(q["can_make"], f)
        for f, key in NEW_FINISH.items():
            ticked = copy.deepcopy(rc)
            ticked["capability"]["finishes"].append(f)
            q = quote({**TUCK, "finish": f}, ticked)                       # ticked, no rate: still not quotable
            self.assertFalse(q["can_make"], f)
            self.assertTrue(any("no rate given" in c for c in q["cannot"]), q["cannot"])
            self.assertTrue(quote({**TUCK, "finish": f}, offers(rc, f))["can_make"], f)

    def test_the_new_finishes_price_per_m2_on_the_right_step(self):
        rc = offers(kaveri(), *NEW_FINISH)
        base = quote({**TUCK, "finish": "none"}, rc)["selected"]["per_box"]
        for f in NEW_FINISH:
            sel = quote({**TUCK, "finish": f}, rc)["selected"]
            self.assertGreater(sel["per_box"], base, f)
            step = [r for r in sel["routing"] if pricing.FINISH_LABEL[f] in r["op"]]
            self.assertTrue(step, f)
            self.assertEqual(step[0]["machine"], "laminate" if f in pricing.LAMINATIONS else "varnish", f)
        # dearer rate, dearer box
        dearer = copy.deepcopy(rc)
        dearer["finishing"]["soft_touch_per_m2"] = 40
        self.assertGreater(quote({**TUCK, "finish": "soft_touch"}, dearer)["selected"]["per_box"],
                           quote({**TUCK, "finish": "soft_touch"}, rc)["selected"]["per_box"])

    def test_a_film_carries_lamination_set_up_sheets_and_a_coating_does_not(self):
        rc = offers(kaveri(), "soft_touch", "thermal", "uv_varnish")
        for f in ("soft_touch", "thermal"):
            wp = quote({**TUCK, "finish": f}, rc)["selected"]["wastage"]
            self.assertIn("lamination", json.dumps(wp), f)
        self.assertNotIn("lamination", json.dumps(quote({**TUCK, "finish": "uv_varnish"}, rc)["selected"]["wastage"]))

    def test_the_laminate_and_varnish_minimums_cover_the_new_films_and_coatings(self):
        rc = offers(kaveri(), "soft_touch", "uv_varnish")
        for f, key in (("soft_touch", "laminate"), ("uv_varnish", "varnish")):
            lifted = copy.deepcopy(rc)
            lifted["step_minimums"] = {key: 90000}
            self.assertGreater(quote({**TUCK, "finish": f, "quantity": 300}, lifted)["selected"]["per_box"],
                               quote({**TUCK, "finish": f, "quantity": 300}, rc)["selected"]["per_box"], f)

    def test_rigid_wraps_take_the_new_films_too(self):
        rc = offers(kaveri(), "soft_touch")
        self.assertTrue(quote({**BOOK, "finish": "soft_touch"}, rc)["can_make"])
        self.assertFalse(quote({**BOOK, "finish": "thermal"}, offers(kaveri()))["can_make"])

    def test_the_validator_checks_the_new_rates(self):
        for k in NEW_FINISH.values():
            self.assertIn(f"finishing.{k}", pricing.validate_rate_card({"finishing": {k: -1}}), k)
            self.assertEqual(pricing.validate_rate_card({"finishing": {k: 7}}), [])
        self.assertEqual(pricing.validate_rate_card({"finishing": {"soft_touch_per_m2": None}}), [])


class BrandSideUnchanged(unittest.TestCase):
    def test_the_chat_still_offers_its_four_finishes_and_no_velvet(self):
        sl = spec.options("finish", {}) if hasattr(spec, "options") else None
        self.assertEqual(spec.BRAND_CHAT_FINISHES, ("none", "matte_lam", "gloss_lam", "varnish"))
        self.assertIn("soft_touch", spec.ENUMS["finish"])                  # known to the engine and the maker's Quote a job
        self.assertIn("velvet", spec.ENUMS["insert"])

    def test_chat_chip_lists(self):
        import inspect
        src = inspect.getsource(spec)
        self.assertIn('chips("finish", only=BRAND_CHAT_FINISHES)', src)
        self.assertIn('only=[k for k in ENUMS["insert"] if k != "velvet"]', src)

    def test_quote_a_job_offers_a_finish_only_when_the_factory_lists_it(self):
        fresh_db()
        o = server.h_maker_test_options(("MK-KAVERI",), {})
        self.assertNotIn("soft_touch", o["finishes"])
        self.assertIn("matte_lam", o["finishes"])


class Velvet(unittest.TestCase):
    def test_a_velvet_lining_needs_the_capability_and_a_rate(self):
        rc = kaveri()
        q = quote({**BOOK, "insert": "velvet"}, rc)
        self.assertFalse(q["can_make"])
        ticked = copy.deepcopy(rc)
        ticked["capability"]["rigid"]["inserts"] = list(ticked["capability"]["rigid"]["inserts"]) + ["velvet"]
        q = quote({**BOOK, "insert": "velvet"}, ticked)
        self.assertFalse(q["can_make"])
        self.assertIn("No rate for a velvet lining", q["cannot"])
        ticked["rigid"]["inserts"]["velvet_per_box"] = 11
        priced = quote({**BOOK, "insert": "velvet"}, ticked)
        self.assertTrue(priced["can_make"])
        self.assertGreater(priced["selected"]["per_box"], quote({**BOOK, "insert": "none"}, ticked)["selected"]["per_box"])

    def test_a_velvet_lining_is_dropped_on_a_folded_box_like_satin(self):
        s = pricing.norm_spec({**TUCK, "insert": "velvet"}, kaveri())
        self.assertEqual(s["insert"], "none")

    def test_the_rate_is_validated(self):
        self.assertIn("rigid.inserts.velvet_per_box", pricing.validate_rate_card({"rigid": {"inserts": {"velvet_per_box": -3}}}))


class Regrouped(unittest.TestCase):
    def test_the_groups_cover_real_choices_and_the_lists_keep_their_keys(self):
        for name, groups in catalog.CHOICE_GROUPS.items():
            keys = [k for _t, ks in groups for k in ks]
            self.assertEqual(len(keys), len(set(keys)), name)
            for k in keys:
                self.assertIn(k, catalog.CHOICES[name], (name, k))
        self.assertEqual(set(catalog.CHOICES["rigid_closure"]), {"magnet", "ribbon", "handles"})        # the saved list's keys
        self.assertEqual(set(catalog.CHOICES["finish"]) - set(spec.ENUMS["finish"]), set())
        self.assertEqual(catalog.payload()["choice_groups"], catalog.CHOICE_GROUPS)

    def test_the_three_pickers_are_groups(self):
        unit = {f[0]: f[2] for s in catalog.RATE_SECTIONS for f in s["fields"]}
        self.assertEqual(unit["capability.finishes_by_type.corrugated"], "groups:finish")      # 15 Dec: per box type
        self.assertEqual(unit["capability.rigid.closures"], "groups:rigid_closure")
        self.assertEqual(unit["capability.rigid.inserts"], "groups:rigid_insert")
        self.assertEqual(unit["capability.extras_by_type.corrugated"], "multi:extras_effects")

    def test_metallic_paper_is_a_material_not_an_effect(self):
        self.assertNotIn("metallic_paper", catalog.CHOICES["extras_effects"])
        self.assertIn("metallic_paper", catalog.CHOICES["extras"])                   # still a valid brief extra
        where = {f[0]: (s["id"], s.get("tab")) for s in catalog.RATE_SECTIONS for f in s["fields"]}
        for k in ("finishing.metallic_paper_unit", "finishing.metallic_paper_premium"):
            self.assertEqual(where[k], ("carton", "carton"), k)
        self.assertEqual(where["capability.extras_metallic"], ("carton_finishes", "carton"))     # 16 Dec (FACTORY_FIRST F9): the offer tick in Factory
        rc = kaveri(**{"capability.extras": ["spot_uv", "metallic_paper"], "finishing.metallic_paper_premium": 9})
        self.assertGreater(quote({**TUCK, "extras": ["metallic_paper"]}, rc)["selected"]["per_box"],
                           quote({**TUCK}, rc)["selected"]["per_box"])

    def test_the_speciality_wrap_choice_stays_valid_for_saved_cards(self):
        self.assertIn("speciality", catalog.CHOICES["rigid_wrap"])
        self.assertIn("coloured or textured", catalog.CHOICES["rigid_wrap"]["texture"])
        rc = kaveri(**{"capability.rigid.wraps": ["art", "speciality"]})
        plain = {**BOOK, "wrap": "speciality", "print_method": "none", "print_colours": 0, "finish": "none"}      # coloured paper: foil only
        self.assertTrue(quote(plain, rc)["can_make"], quote(plain, rc)["cannot"])

    def test_the_food_board_is_still_a_board_row(self):
        self.assertIn("pe", catalog.payload()["rate_card_defaults"]["carton"]["boards"])

    def test_every_new_field_is_explained(self):
        for k in ("finishing.soft_touch_per_m2", "finishing.thermal_per_m2", "finishing.uv_varnish_per_m2", "finishing.drip_off_per_m2",
                  "rigid.inserts.velvet_per_box", "capability.extras_metallic"):
            self.assertIn(k, INFO, k)
            self.assertLessEqual(len(INFO[k]["text"].split()), 35, k)

    def test_the_page_has_the_widgets(self):
        js = (ROOT / "web" / "maker" / "maker.js").read_text()
        for needle in ("unit.startsWith('groups:')", "extra_tick:", "Food contact: PE-coated board", "unit === 'multi:rigid_wrap' && k === 'speciality'",
                       "members the picker doesn't list stay"):
            self.assertIn(needle, js)


if __name__ == "__main__":
    unittest.main()
