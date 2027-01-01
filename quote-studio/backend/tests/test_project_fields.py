"""The project questions are preloaded per packaging kind, and per type for a kind that has types (boxes).
A new category fails here until it has its questions, and a new type fails until it has its own."""
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import project_fields as P  # noqa: E402

WEB = Path(__file__).resolve().parents[2] / "web" / "shared"
DATA = json.loads((WEB / "project-questions.json").read_text(encoding="utf-8"))
CATS = [c["key"] for c in json.loads((WEB / "categories.json").read_text(encoding="utf-8"))["categories"]]
ALLOWED = ("text", "number", "choice", "dimensions", "select", "multi")


class ApiError(Exception):
    def __init__(self, status, msg):
        super().__init__(msg)
        self.status = status


def H():
    return SimpleNamespace(ApiError=ApiError)


def every_list():
    """(label, optional fields) for each kind without types, and for each type of a kind with types."""
    for kind in CATS:
        if kind in P.TYPES:
            for t in P.TYPES[kind]:
                yield f"{kind}/{t['key']}", P.TYPE_QUESTIONS.get(kind, {}).get(t["key"], [])
        else:
            yield kind, P.QUESTIONS.get(kind, [])


class EveryKindHasQuestions(unittest.TestCase):
    def test_each_category_has_its_own_questions(self):
        missing = [k for k in CATS if k not in P.TYPES and k not in P.QUESTIONS]
        self.assertEqual(missing, [], "add these kinds to web/shared/project-questions.json")

    def test_each_type_has_its_own_questions(self):
        for kind, types in P.TYPES.items():
            for t in types:
                self.assertTrue(P.TYPE_QUESTIONS.get(kind, {}).get(t["key"]), f"{kind}/{t['key']} needs questions")

    def test_no_orphan_kinds_or_types(self):
        self.assertEqual([k for k in P.QUESTIONS if k not in CATS], [])
        self.assertEqual([k for k in P.TYPES if k not in CATS], [])
        for kind, types in P.TYPES.items():
            self.assertEqual(set(P.TYPE_QUESTIONS.get(kind, {})), {t["key"] for t in types}, kind)


class Shape(unittest.TestCase):
    def test_required_two_come_first_for_every_kind_and_type(self):
        for kind in CATS:
            for t in [x["key"] for x in P.TYPES.get(kind, [])] or [None]:
                fields = P.questions_for(kind, t)
                self.assertEqual([f["key"] for f in fields[:2]], ["item", "qty"], f"{kind}/{t}")

    def test_two_required_and_up_to_five_optional(self):
        for label, optional in every_list():
            self.assertLessEqual(len(optional), 5, label)
            self.assertGreaterEqual(len(optional), 3, label)

    def test_keys_unique_and_choices_have_options(self):
        for label, items in every_list():
            keys = [f["key"] for f in items]
            self.assertEqual(len(keys), len(set(keys)), label)
            for f in items:
                self.assertIn(f["type"], ALLOWED, label)
                if f["type"] in ("choice", "select", "multi"):
                    self.assertGreaterEqual(len(f["options"]), 2, label)
                    self.assertLessEqual(len(f["options"]), 10, label)
                    self.assertEqual(len(f["options"]), len(set(f["options"])), label)

    def test_labels_and_hints_are_short(self):
        for label, items in every_list():
            for f in items:
                self.assertLessEqual(len(f["label"]), 60, f"{label}: {f['label']}")
                self.assertLessEqual(len(f.get("hint", "")), 60, f"{label}: {f.get('hint')}")


class Items(unittest.TestCase):
    def test_every_kind_has_a_what_goes_in_it_list(self):
        for kind in CATS:
            opts = DATA["items"].get(kind)
            self.assertTrue(opts, kind)
            self.assertTrue(2 <= len(opts) <= 10, kind)
            self.assertEqual(len(opts), len(set(opts)), kind)


class Route(unittest.TestCase):
    def test_returns_the_kinds_questions_without_a_model(self):
        out = P.fields_route(None, {"kind": "other"}, H())
        self.assertEqual(out["source"], "preloaded")
        self.assertEqual([f["key"] for f in out["fields"]][:2], ["item", "qty"])

    def test_a_pouch_type_returns_its_own_questions(self):
        out = P.fields_route(None, {"kind": "pouches", "type": "sachet"}, H())
        self.assertIn("barrier", [f["key"] for f in out["fields"]])
        self.assertNotIn("seal", [f["key"] for f in out["fields"]])

    def test_a_kind_with_types_needs_a_type(self):
        with self.assertRaises(ApiError):
            P.fields_route(None, {"kind": "boxes"}, H())

    def test_a_box_type_returns_its_own_questions(self):
        out = P.fields_route(None, {"kind": "boxes", "type": "corrugated"}, H())
        self.assertEqual([t["key"] for t in out["types"]], ["rigid", "corrugated", "monocarton"])
        self.assertIn("ply", [f["key"] for f in out["fields"]])
        self.assertNotIn("board", [f["key"] for f in out["fields"]])

    def test_unknown_kind_is_refused(self):
        with self.assertRaises(ApiError):
            P.fields_route(None, {"kind": "spaceships"}, H())


if __name__ == "__main__":
    unittest.main()
